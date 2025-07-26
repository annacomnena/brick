# 异步优化任务停止功能深度分析

## 1. 问题描述

当前系统中，前端的“停止”按钮无法及时、可靠地中止正在后台运行的优化计算任务。尽管前端API请求成功发送，后端也标记了任务为“正在取消”，但实际的计算进程并未立即终止，而是会继续运行直到当前批次的任务完成，导致用户体验不佳，且无法有效控制计算资源。

## 2. 相关系统架构

停止功能的实现涉及以下三个核心组件：

1.  **前端 (`OptimizePage.tsx`)**: 用户界面，包含“停止”按钮。点击后，通过`api.ts`调用后端的 `/api/optimize/stop/<task_id>` 接口。
2.  **Web API (`app.py`)**: 基于 Flask 的后端服务器。
    *   维护一个全局的任务字典 `tasks`，用于跟踪每个优化任务的状态。
    *   `/stop` 接口接收到请求后，会将对应任务的 `stop_requested` 标志位设为 `True`。
    *   通过一个 `progress_callback` 函数将取消信号传递给优化器。
3.  **优化器 (`optimizer.py`)**: 核心计算模块。
    *   使用 Python 的 `concurrent.futures.ProcessPoolExecutor` 来并行执行大量的 `evaluate_single_params` 计算任务。
    *   `evaluate_single_params` 函数在独立的子进程中运行，负责对单个参数组合进行完整的布局模拟和评估，这是主要的耗时部分。

## 3. 预期与实际的取消流程

### 预期的取消流程

1.  用户点击“停止”按钮。
2.  前端调用 `/api/optimize/stop/<task_id>`。
3.  `app.py` 将 `tasks[task_id]['stop_requested']` 设置为 `True`。
4.  `optimizer.py` 的主循环在下一次迭代时，通过 `progress_callback` 检测到 `stop_requested` 为 `True`。
5.  `progress_callback` 抛出 `TaskCancelledError` 异常。
6.  `optimizer.py` 的主循环捕获该异常，中断循环，并终止 `ProcessPoolExecutor`。
7.  任务被标记为 `cancelled`，流程结束。

### 实际遇到的问题（根本原因分析）

我之前的修复尝试（在 `as_completed` 中加入 `timeout`）未能解决问题，这指向了一个更深层次的原因：**主进程无法有效控制已经开始运行的子进程的生命周期**。

`ProcessPoolExecutor` 的设计是为了方便地管理一组工作进程，但它在“强制中断正在执行的任务”方面能力有限。

1.  **`future.result()` 的阻塞性**: 这是问题的核心。主进程的循环 `for future in as_completed(...)` 会在 `future.result()` 处被阻塞，直到一个子进程**主动完成**其 `evaluate_single_params` 函数并返回结果。如果这个函数因为复杂的几何计算（尤其是在C++扩展部分）而长时间运行，主进程就只能等待，无法执行任何其他代码，包括检查取消标志。

2.  **`timeout` 机制的局限性**: 我尝试加入 `timeout`，让 `as_completed` 不再无限期等待。理论上，这会让主循环有机会在超时后跳出等待，去检查取消标志。但它依然无法解决**正在运行的那个子进程**。即使主进程决定要取消，那个正在埋头苦算的子进程也不会收到任何通知，它会继续运行直到自然结束。

3.  **`future.cancel()` 的无效性**: 调用 `future.cancel()` 方法仅对**尚未开始运行**的任务有效。对于已经从队列中取出并分配给一个工作进程的任务，`cancel()` 调用会失败并返回 `False`。

**结论**: 问题根源在于，我们采用的 `ProcessPoolExecutor` 模型，使得主进程（API服务器）与工作子进程（执行计算）之间是“单向”通信。主进程可以分配任务给子进程，但一旦任务开始，就几乎失去了对子进程的控制权，无法从外部强制其中断。

## 4. 下一步解决方案探讨

为了彻底解决此问题，我们需要采用更强力的进程控制手段。以下是几种可能的方案，按推荐程度排序：

### 方案 A: 手动管理进程与队列 (推荐)

放弃 `ProcessPoolExecutor`，回归到使用更底层的 `multiprocessing.Process` 和 `multiprocessing.Queue`。

*   **实现**:
    1.  创建一个输入队列 `task_queue` 和一个输出队列 `result_queue`。
    2.  手动创建并启动一个固定数量的 `multiprocessing.Process` 工作进程。每个进程的目标函数是一个循环，不断从 `task_queue` 获取任务，执行 `evaluate_single_params`，然后将结果放入 `result_queue`。
    3.  `app.py` 的主优化线程负责将所有参数组合放入 `task_queue`，然后从 `result_queue` 中收集结果。
*   **如何取消**:
    1.  当收到取消请求时，主优化线程停止向 `task_queue` 添加新任务。
    2.  然后，它会遍历所有手动创建的 `Process` 对象，并直接调用 `process.terminate()` 方法。这个方法会向子进程发送 `SIGTERM` 信号，强制中断它，无论它正在做什么。
*   **优点**: 控制力最强，最可靠的取消方式。
*   **缺点**: 实现比 `ProcessPoolExecutor` 复杂，需要手动管理进程生命周期和队列。

### 方案 B: 使用共享的取消事件 (Event)

改造 `evaluate_single_params` 函数，使其能够感知取消信号。

*   **实现**:
    1.  创建一个 `multiprocessing.Event` 对象，名为 `cancel_event`。
    2.  将这个 `event` 对象作为参数传递给 `ProcessPoolExecutor` 的每一个 `evaluate_single_params` 任务。
    3.  修改 `evaluate_single_params` 内部的逻辑，在计算的关键步骤之间（如果可能的话）检查 `cancel_event.is_set()`。如果事件被设置，函数就提前返回或抛出异常。
*   **如何取消**:
    1.  收到取消请求后，主进程调用 `cancel_event.set()`。
*   **优点**: 比方案A简单，代码侵入性较低。
*   **缺点**: **可行性存疑**。如果 `evaluate_single_params` 的主要耗时部分是在一个无法分割的、由C++库执行的原子操作中，那么在函数内部添加检查点是无效的。这很可能是我们当前面临的情况。

### 方案 C: 按 PID 强制终止 (不推荐，作为最后手段)

在任务开始时记录所有工作进程的 PID。

*   **实现**:
    1.  在 `ProcessPoolExecutor` 创建后，设法获取其所有工作进程的 PID 并存储起来。
    2.  当收到取消请求时，主进程遍历存储的 PID 列表，并使用 `os.kill` (Linux/macOS) 或 `subprocess.run(['taskkill', '/F', '/PID', str(pid)])` (Windows) 来强制杀死进程。
*   **优点**: 简单粗暴，一定有效。
*   **缺点**: 非常危险。强制杀死进程可能导致资源泄露、共享内存损坏或其他僵尸进程问题。这是一种非常不优雅的方案，应尽量避免。

**综合建议**: 我建议采用 **方案 A**。虽然它需要重构 `optimizer.py` 中的部分代码，但它提供了最稳定和最可靠的进程控制能力，能从根本上解决“无法停止”的问题。

---

## 方案A: 手动管理进程与队列 - 详细实施计划

本节将详细阐述重构 `optimizer.py` 以手动管理进程的具体步骤和代码结构。

### 1. 核心组件

我们将引入以下 `multiprocessing` 模块的核心组件：

*   `mp.Process`: 用于创建和管理单个工作进程。我们将能持有每个进程的对象，从而可以调用 `p.terminate()`。
*   `mp.Queue`: 用于在主进程和工作进程之间安全地传递数据。我们将需要两个队列：
    *   `task_queue`: 主进程向此队列放入待处理的参数任务。
    *   `result_queue`: 工作进程将计算结果放入此队列，供主进程回收。
*   `mp.Manager`: 虽然 `mp.Queue` 可以直接使用，但为了更好的兼容性和未来的扩展性（例如需要共享更复杂的数据结构），通过 `Manager` 创建队列是更稳健的做法。

### 2. 新的代码结构

#### a. 新的 `worker` 函数

我们将创建一个新的、作为进程靶点的 `worker` 函数。此函数将取代 `ProcessPoolExecutor` 对 `evaluate_single_params` 的隐式调用。

**伪代码:**
```python
def worker(task_queue, result_queue):
    """
    工作进程的目标函数。
    在一个无限循环中运行，直到收到一个特殊的“毒丸”信号。
    """
    # 每个工作进程都有自己的 evaluate_single_params 函数上下文
    from .optimizer import evaluate_single_params

    for args in iter(task_queue.get, 'STOP'):
        try:
            # args 是 (polygon, shapely_polygon, params, eval_weights) 元组
            result = evaluate_single_params(args)
            result_queue.put(result)
        except Exception as e:
            # 即使子进程出错，也报告错误，而不是让它崩溃
            result_queue.put({'error': str(e), 'traceback': traceback.format_exc()})
    
    # print(f"工作进程 {os.getpid()} 收到停止信号，正常退出。")
```
**关键点**:
*   `iter(task_queue.get, 'STOP')` 是一个优雅的写法。它会持续阻塞并从队列中获取任务，直到获取到的任务是 `'STOP'` 字符串（我们称之为“毒丸”），循环便会自然终止。

#### b. 重构 `grid_search_optimization` (和 `random_search_optimization`)

这两个主要的优化函数将经历最大的变化。它们将不再使用 `with ProcessPoolExecutor(...)` 上下文管理器。

**伪代码:**
```python
def grid_search_optimization(polygon, opt_params, progress_callback=None):
    
    manager = mp.Manager()
    task_queue = manager.Queue()
    result_queue = manager.Queue()
    
    # 1. 启动工作进程池
    workers = []
    num_workers = opt_params.max_workers or mp.cpu_count()
    for _ in range(num_workers):
        p = mp.Process(target=worker, args=(task_queue, result_queue))
        p.daemon = True # 设置为守护进程，主进程退出时它们也会退出
        workers.append(p)
        p.start()

    result = OptimizationResult()
    all_results = []
    best_score = -1.0

    try:
        # 2. 填充任务队列
        param_grid = generate_parameter_grid(opt_params)
        total_params = len(param_grid)
        shapely_polygon = ShapelyPolygon(polygon)
        eval_args = [(polygon, shapely_polygon, params, opt_params.eval_weights) for params in param_grid]
        for args in eval_args:
            task_queue.put(args)

        # 3. 主循环：收集结果并处理取消
        completed = 0
        while completed < total_params:
            # 3a. 检查取消信号 (这是关键)
            if progress_callback:
                # 这个回调可能会抛出 TaskCancelledError
                progress_callback(completed, total_params, best_score)

            # 3b. 从结果队列获取结果 (非阻塞或短时阻塞)
            try:
                res = result_queue.get(timeout=0.5) # 等待0.5秒
                if isinstance(res, dict) and 'error' in res:
                    print(f"一个工作进程遇到错误: {res['error']}")
                else:
                    params, metrics, layout = res
                    # ... (更新 best_score, result.best_params 等)
                
                completed += 1

            except queue.Empty: # Python 3.x 中是 queue.Empty
                # 队列为空是正常情况，说明工作进程正在计算
                # 这给了我们一个喘息的机会来检查其他事情，例如取消
                continue

    except TaskCancelledError as e:
        print(f"捕获到任务取消信号: {e}")
        result.status = 'cancelled'
        # **核心取消逻辑在这里**
        # 不需要再向队列发送'STOP'，因为我们要立即终止
    
    finally:
        # 4. 清理工作进程
        print("开始清理工作进程...")
        for p in workers:
            if p.is_alive():
                p.terminate() # 强制终止
                p.join(timeout=1.0) # 等待一小段时间确保进程已关闭
        print("所有工作进程已清理。")

    # ... (排序结果, 返回 result)
    return result
```

### 3. 新的取消流程如何工作

1.  当用户点击停止，`app.py` 中的 `progress_callback` 在下一次被调用时会抛出 `TaskCancelledError`。
2.  `grid_search_optimization` 的主 `while` 循环会捕获这个异常。
3.  `except TaskCancelledError` 块被执行，但它什么也不做，直接进入 `finally` 块。
4.  **`finally` 块是关键**。无论循环是正常完成还是因异常退出，它都会被执行。
5.  在 `finally` 块中，代码会遍历 `workers` 列表中的每一个 `Process` 对象。
6.  `p.terminate()` 被调用。这是一个非常直接的命令，操作系统会向该子进程发送 `SIGTERM` 信号，使其立即停止执行，无论它当时正在计算什么。
7.  `p.join()` 确保主进程会等待子进程完全终结，回收其资源。

这个模型通过持有对每个子进程的直接引用，并使用 `terminate()` 方法，绕过了 `ProcessPoolExecutor` 的限制，从而实现了可靠、即时的任务取消。