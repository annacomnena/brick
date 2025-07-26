# 砖块布局优化算法 GPU 加速方案

## 1. 背景与动机

当前的砖块布局优化算法 (`optimizer.py`) 采用多进程 CPU 并行计算，对每个参数组合进行独立的模拟和评估。虽然此方法实现了并行化，但存在以下瓶颈：

- **高昂的进程切换开销**: 为每个参数组合启动和管理进程会带来显著的开销。
- **计算粒度过大**: 每个 CPU 核心一次只能处理一个参数组合，无法充分利用现代硬件的大规模并行计算能力。
- **Python 解释器开销**: 核心的几何计算（如 `simulate_layout` 和 `evaluate_layout_quality`）在 Python 层面逐个调用，性能受限于 GIL 和解释器。

为了实现数量级的性能提升，我们提议将计算密集型部分迁移到 GPU 上执行。

## 2. 核心思路与架构设计

我们将利用 GPU 的大规模并行处理能力，将成千上万个参数组合作为一个“批次” (Batch) 发送到 GPU，在 GPU 上并行完成所有模拟和评估，最后仅将最佳结果返回 CPU。

### 技术选型

- **Numba**: 一个开源的 JIT (Just-In-Time) 编译器，可以将 Python 和 NumPy 代码转换为快速的机器码。其 `cuda.jit` 功能使我们能够用 Python 编写在 NVIDIA GPU 上运行的高性能 CUDA 内核。
- **CuPy**: 一个实现了与 NumPy 兼容接口的 GPU 数组库。它允许我们轻松地在 GPU 上执行类似 NumPy 的操作，并高效地管理 GPU 内存。

### 架构对比

```mermaid
graph TD
    subgraph "当前 CPU 架构"
        A[参数生成器] --> B{任务队列};
        B --> C1[CPU 核心 1: evaluate_single_params];
        B --> C2[CPU 核心 2: evaluate_single_params];
        B --> C3[CPU 核心 N: evaluate_single_params];
        C1 --> D{结果队列};
        C2 --> D;
        C3 --> D;
        D --> E[寻找最佳结果];
    end

    subgraph "新 GPU 架构"
        F[参数批次生成器] --> G[GPU 内存];
        G -- 参数批次 & 多边形数据 --> H[GPU Kernel: simulate_and_evaluate_batch];
        H -- 整个批次的评估分数 --> I[GPU 内存];
        I --> J[从 GPU 传回最佳分数];
        J --> K[寻找最佳结果];
    end

    style C1 fill:#f9f,stroke:#333,stroke-width:2px
    style C2 fill:#f9f,stroke:#333,stroke-width:2px
    style C3 fill:#f9f,stroke:#333,stroke-width:2px
    style H fill:#9cf,stroke:#333,stroke-width:2px
```

## 3. 实施计划 (TODO List)

1.  **[ ] 环境准备**: 在项目中添加 GPU 相关依赖（如 `numba`, `cupy`），并更新 `requirements.txt`。
2.  **[ ] 重构几何工具函数**: 识别 `geometry_utils.py` 中被核心算法依赖的函数，并创建不依赖 `shapely`、可被 Numba 编译的 GPU 版本。
3.  **[ ] 开发 GPU 核心计算内核**: 创建一个名为 `gpu_simulate_and_evaluate_batch` 的 Numba GPU 内核。此内核将在 GPU 上并行处理一批参数，完成布局模拟和质量评估。
4.  **[ ] 创建 GPU 优化器模块**: 新建 `gpu_optimizer.py` 文件，用于管理数据到 GPU 的传输、调用计算内核以及从 GPU取回结果。
5.  **[ ] 整合新的优化路径**: 修改 `optimizer.py`，添加如 `grid_gpu` 和 `random_gpu` 的新优化方法，**为用户提供明确的计算引擎选项**，并调用新的 GPU 优化器。
6.  **[ ] 实现自动回退机制**: 确保在用户选择 GPU 但环境不兼容时，系统能**自动、无缝地**回退到对应的 CPU 实现，并向用户提供清晰的提示。
7.  **[ ] 编写基准测试**: 扩展 `benchmark.py`，加入对 GPU 实现的性能测试，以量化加速效果并验证结果的正确性。
8.  **[ ] 编写技术文档**: 更新项目文档，说明新的 GPU 加速功能、环境配置要求以及性能对比结果。

## 4. 关键挑战与解决方案

- **几何库依赖**: `shapely` 库无法直接在 Numba GPU 内核中使用。
    - **解决方案**: 我们需要将核心的几何运算（如点在多边形内判断、线段相交、多边形裁切）用纯 Python/NumPy 实现，以便 Numba 可以进行 JIT 编译。这将是本次重构最核心的工作。
- **数据传输开销**: CPU 和 GPU 之间的数据传输（PCIe 带宽）是潜在的瓶颈。
    - **解决方案**: 采用批处理（Batch Processing）的方式，一次性传输大量数据到 GPU，在 GPU 上完成所有计算，最后只将最终结果（如最佳分数和参数）传回 CPU，从而最小化传输次数。
- **GPU 内存管理**: 大规模的几何计算可能会消耗大量 GPU 显存。
    - **解决方案**: 优化数据结构，只在 GPU 上存储必要的几何信息。合理设置批处理的大小，以在计算效率和显存占用之间取得平衡。

## 5. 用户可选的计算引擎与自动回退

为了提供最大的灵活性和兼容性，我们将把 GPU 加速作为一个用户可选项，而不是强制替代。

- **API层面**: `optimizer.py` 中的 `perform_optimization` 函数将接受新的 `method` 参数，例如 `grid_cpu` (或 `grid`) 和 `grid_gpu`。这为调用方提供了明确的选择。
- **UI层面**: (建议) 前端界面可以添加一个计算引擎的切换开关（如 "CPU" / "GPU (推荐)"），允许用户根据自己的硬件情况进行选择。
- **自动回退**: 如果用户选择了 `..._gpu` 方法，但后端检测到没有兼容的 GPU 环境（或缺少 `numba`/`cupy` 依赖），系统将不会报错退出。相反，它会自动执行相应的 CPU 版本，并可以在返回结果中附加一条通知，如 `{"status": "success", "notice": "GPU not available, fell back to CPU execution."}`。

这种设计确保了：
1.  **用户控制**: 拥有 GPU 的高级用户可以主动选择以获取最高性能。
2.  **普遍可用性**: 没有 GPU 的用户仍然可以使用软件的全部功能。
3.  **健壮性**: 软件不会因为环境问题而崩溃。