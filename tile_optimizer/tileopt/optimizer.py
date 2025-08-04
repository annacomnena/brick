"""
优化器模块

实现参数空间搜索和优化调度：
1. 网格搜索（穷举遍历）
2. 随机搜索
3. 遗传算法（可选）
4. 多进程并行优化
"""

import numpy as np
import math
import random
import time
import traceback
import queue
import logging
from typing import List, Dict, Tuple, Optional, Callable, Any
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing as mp
from shapely.geometry import Polygon as ShapelyPolygon

from .tiling_algorithms import simulate_layout, TileLayout
from .evaluation import evaluate_layout_quality, EvaluationMetrics
from .geometry_utils import polygon_area
from .params import OptimizationParams

# 尝试从新的 gpu 子包中导入
try:
    from .gpu.gpu_optimizer import GpuOptimizer, GPU_ENABLED
except (ImportError, ModuleNotFoundError):
    GpuOptimizer = None
    GPU_ENABLED = False

logger = logging.getLogger(__name__)

# 导入 app.py 中定义的异常，或者在这里重新定义一个
# 为了解耦，我们在这里定义一个本地的异常
class TaskCancelledError(Exception):
    """当任务被取消时，在优化器内部使用的异常"""
    pass


class OptimizationResult:
    """优化结果类"""
    
    def __init__(self):
        self.best_params = {}
        self.best_metrics = None
        self.best_layout = None
        # self.all_results = [] # 移除 all_results，因为它导致内存问题
        self.optimization_time = 0.0
        self.total_evaluated = 0
        self.status = 'completed' # 新增状态字段: completed, cancelled, failed
        
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'best_params': self.best_params,
            'best_metrics': self.best_metrics.to_dict() if self.best_metrics else None,
            'optimization_time': self.optimization_time,
            'total_evaluated': self.total_evaluated,
            # 'top_10_results': self.all_results[:10] if self.all_results else [] # 移除
        }


def generate_parameter_grid(opt_params: OptimizationParams) -> List[Dict]:
    """
    生成参数网格
    
    Args:
        opt_params: 优化参数对象
    
    Returns:
        参数组合列表
    """
    param_grid = []
    
    # 生成各维度的取值
    angles = np.linspace(opt_params.angle_range[0], opt_params.angle_range[1], 
                        opt_params.angle_steps)
    offset_xs = np.linspace(opt_params.offset_x_range[0], opt_params.offset_x_range[1], 
                           opt_params.offset_x_steps)
    offset_ys = np.linspace(opt_params.offset_y_range[0], opt_params.offset_y_range[1],
                           opt_params.offset_y_steps)
    
    # 如果 gap_min 和 gap_max 相等，则只使用一个值
    if math.isclose(opt_params.gap_min, opt_params.gap_max):
        gaps = [opt_params.gap_min]
    else:
        gaps = np.linspace(opt_params.gap_min, opt_params.gap_max,
                           opt_params.gap_steps)
    
    # 生成所有组合
    for angle in angles:
        for offset_x in offset_xs:
            for offset_y in offset_ys:
                for gap in gaps:
                    params = {
                        'tile_width': float(opt_params.tile_width),
                        'tile_height': float(opt_params.tile_height),
                        'angle': float(angle),
                        'offset_x': float(offset_x),
                        'offset_y': float(offset_y),
                        'gap': float(gap),
                        'clip_engine': opt_params.clip_engine
                    }
                    param_grid.append(params)
    
    return param_grid


def worker(task_queue, result_queue, stop_event):
    """
    工作进程函数，从任务队列获取任务并将结果放入结果队列
    
    Args:
        task_queue: 任务队列，包含待评估的参数组合
        result_queue: 结果队列，用于返回评估结果
        stop_event: 多进程事件，用于通知工作进程停止
    """
    while not stop_event.is_set():
        try:
            # 从任务队列获取任务
            task = task_queue.get(timeout=0.2)
            
            # 检查是否为停止信号
            if task == 'STOP':
                break
                
            # 执行参数评估，现在传递 stop_event
            result = evaluate_single_params(task, stop_event=stop_event)
            result_queue.put(result)
            
        except queue.Empty:
            # 队列为空，继续检查停止信号
            continue
        except Exception as e:
            # 将错误信息放入结果队列
            logger.error(f"Worker process error: {e}", exc_info=True)
            error_result = {'error': f'Worker process error: {str(e)}'}
            result_queue.put(error_result)
            break


def evaluate_single_params(args: Tuple, stop_event: Optional[mp.Event] = None) -> Dict:
    """
    评估单个参数组合（用于多进程）
    
    Args:
        args: (polygon, shapely_polygon, params, eval_weights, origin, angle) 元组
        stop_event: 用于检查任务是否被取消的事件
    
    Returns:
        包含参数、评估指标和布局摘要的字典
    """
    polygon, shapely_polygon, params, eval_weights, origin, angle = args
    
    try:
        logger.debug(f"Evaluating params: {params}")

        # 执行布局模拟，并传递 stop_event
        layout = simulate_layout(
            polygon,
            params,
            shapely_polygon,
            origin=origin,
            angle_wcs=angle,
            stop_event=stop_event # 传递停止事件
        )
        
        # [DEBUG] 打印布局结果
        total_placed_tiles = layout.get_total_tiles()
        logger.debug(f"Layout simulation done. Placed {total_placed_tiles} tiles.")
        if total_placed_tiles == 0:
            logger.debug(f"No tiles were placed for params: {params}")

        # 计算评估指标
        metrics = evaluate_layout_quality(
            layout, polygon,
            params['tile_width'], params['tile_height'],
            eval_weights
        )
        
        # [DEBUG] 打印评估指标
        if metrics.composite_score == 0 and total_placed_tiles > 0:
             logger.warning(f"Score is 0 despite placing tiles. Metrics: {metrics.to_dict()}")
        elif total_placed_tiles > 0:
             logger.debug(f"Metrics: {metrics.to_dict()}")

        # 返回精简后的结果，同时包含 metrics 对象和它的字典形式
        return {
            'params': params,
            'metrics_obj': metrics, # 保留原始对象
            'metrics': metrics.to_dict(), # 转换为字典，用于序列化
            'score': metrics.composite_score,
            'layout_summary': { # 只保留布局的摘要信息
                'total_tiles': layout.get_total_tiles(),
                'full_tile_ratio': layout.get_full_tile_ratio(),
                'total_area': layout.total_area,
                'waste_area': layout.waste_area,
                'complexity': layout.complexity
            }
        }
        
    except TaskCancelledError:
        # 如果是任务取消，则静默地返回一个可识别的标记
        return {'status': 'cancelled'}
    except Exception as e:
        # 返回失败结果并打印详细堆栈，便于排查类型错误等问题
        logger.error(f"Parameter evaluation failed for params: {params}. Error: {e}", exc_info=True)
        # 返回一个包含错误信息的字典
        return {
            'params': params,
            'metrics': EvaluationMetrics().to_dict(), # 空指标
            'score': 0.0,
            'error': str(e),
            'layout_summary': {}
        }


def grid_search_optimization(polygon: List[Tuple[float, float]],
                           opt_params: OptimizationParams,
                           progress_callback: Optional[Callable] = None,
                           result_callback: Optional[Callable] = None,
                           stop_event: Optional[mp.Event] = None) -> OptimizationResult:
    """
    网格搜索优化（使用手动管理的进程池）
    
    Args:
        polygon: 目标多边形
        opt_params: 优化参数
        progress_callback: 进度回调函数
    
    Returns:
        优化结果
    """
    start_time = time.time()
    
    # 生成参数网格
    param_grid = generate_parameter_grid(opt_params)
    total_params = len(param_grid)
    
    logger.info(f"Starting grid search optimization with {total_params} parameter combinations.")
    
    result = OptimizationResult()
    result.total_evaluated = total_params
    
    # 确定工作进程数
    max_workers = opt_params.max_workers or mp.cpu_count()
    
    # 为了性能，预先创建Shapely多边形对象
    shapely_polygon = ShapelyPolygon(polygon)
    
    # 预计算原点，避免在每个工作进程中重复计算
    bounds = shapely_polygon.bounds
    origin = (bounds[0], bounds[1])
    
    # 创建管理器、队列和停止事件
    manager = mp.Manager()
    task_queue = manager.Queue()
    result_queue = manager.Queue()
    # 如果外部没有提供 stop_event，则在此处创建一个，以支持从外部取消
    if stop_event is None:
        stop_event = mp.Event()
    
    # 启动工作进程池
    workers = []
    for _ in range(max_workers):
        p = mp.Process(target=worker, args=(task_queue, result_queue, stop_event))
        p.daemon = True  # 设置为守护进程，主进程退出时它们也会退出
        workers.append(p)
        p.start()
    
    # 多进程执行
    best_score = -1.0
    # all_results = [] # 不再在内存中累积所有结果
    
    try:
        # 填充任务队列
        # 传递给工作进程的元组现在包含6个元素，与 `evaluate_single_params` 的解包匹配
        eval_args = [(polygon, shapely_polygon, params, opt_params.eval_weights, origin, params['angle']) for params in param_grid]
        for args in eval_args:
            task_queue.put(args)
        
        # 主循环：收集结果并处理取消
        completed = 0
        
        while completed < total_params:
            # 检查取消信号（这是关键）
            if progress_callback:
                # 简化进度报告，不再包含分阶段信息
                progress_callback(
                    completed,
                    total_params,
                    best_score,
                    stage='running', # 统一阶段名称
                    stage_progress=(completed / total_params) if total_params > 0 else 0
                )

            # 从结果队列获取结果（非阻塞或短时阻塞）
            try:
                res = result_queue.get(timeout=0.1)
                
                if res.get('status') == 'cancelled':
                    logger.info("Worker reported cancellation, stopping.")
                    stop_event.set() # 确保所有其他工作进程也停止
                    break

                if isinstance(res, dict) and 'error' in res:
                    logger.error(f"A worker process encountered an error: {res['error']}")
                    completed += 1
                    continue
                
                # res 现在是一个字典，直接使用
                # params, metrics, layout = res # 旧的解包方式
                
                result_item = res # res 已经是我们需要的 result_item 格式
                
                # 通过回调函数处理单个结果
                if result_callback:
                    try:
                        result_callback(result_item)
                    except Exception as e:
                        logger.error(f"Result callback failed: {e}", exc_info=True)

                # 更新最佳结果
                # 注意：metrics 现在是字典，需要访问 'composite_score'
                if result_item['score'] > best_score:
                    best_score = result_item['score']
                    result.best_params = result_item['params']
                    # best_metrics 和 best_layout 不再直接存储在 OptimizationResult 中
                    # 它们将通过 result_callback 传递给外部，或在任务结束时重新计算
                
                completed += 1
                
                # 打印进度
                if completed % max(1, total_params // 20) == 0:
                    progress = completed / total_params * 100
                    logger.info(f"Progress: {progress:.1f}% ({completed}/{total_params}), "
                                f"Current best score: {best_score:.3f}")
                
            except queue.Empty:
                continue
                
    except TaskCancelledError as e:
        logger.info(f"Task cancellation signal received: {e}")
        result.status = 'cancelled'
        stop_event.set() # 确保所有工作进程都会收到停止信号
        
    finally:
        logger.info("Cleaning up worker processes...")
        # 发送停止信号给所有工作进程
        for _ in range(len(workers)):
            try:
                task_queue.put('STOP', timeout=0.1)
            except queue.Full:
                pass
        
        for p in workers:
            p.join(timeout=2.0) # 等待进程正常退出
            if p.is_alive():
                logger.warning(f"Worker process {p.pid} did not exit gracefully, terminating.")
                p.terminate()
                p.join(timeout=1.0)
        logger.info("All worker processes have been cleaned up.")
    
    result.optimization_time = time.time() - start_time
    
    logger.info(f"Grid search finished in {result.optimization_time:.2f} seconds.")
    logger.info(f"Best score: {best_score:.3f}")
    
    return result


def random_search_optimization(polygon: List[Tuple[float, float]],
                             opt_params: OptimizationParams,
                             num_samples: int = 1000,
                             progress_callback: Optional[Callable] = None,
                             result_callback: Optional[Callable] = None,
                             stop_event: Optional[mp.Event] = None) -> OptimizationResult:
    """
    随机搜索优化（使用手动管理的进程池）
    
    Args:
        polygon: 目标多边形
        opt_params: 优化参数
        num_samples: 采样数量
        progress_callback: 进度回调函数
    
    Returns:
        优化结果
    """
    start_time = time.time()
    
    logger.info(f"Starting random search optimization with {num_samples} samples.")
    
    result = OptimizationResult()
    result.total_evaluated = num_samples
    
    # 生成随机参数
    random_params = generate_random_params(opt_params, num_samples)
    
    # 确定工作进程数
    max_workers = opt_params.max_workers or mp.cpu_count()
    
    # 为了性能，预先创建Shapely多边形对象
    shapely_polygon = ShapelyPolygon(polygon)
    
    # 预计算原点，避免在每个工作进程中重复计算
    bounds = shapely_polygon.bounds
    origin = (bounds[0], bounds[1])
    
    # 创建管理器、队列和停止事件
    manager = mp.Manager()
    task_queue = manager.Queue()
    result_queue = manager.Queue()
    # 如果外部没有提供 stop_event，则在此处创建一个，以支持从外部取消
    if stop_event is None:
        stop_event = mp.Event()
    
    # 启动工作进程池
    workers = []
    for _ in range(max_workers):
        p = mp.Process(target=worker, args=(task_queue, result_queue, stop_event))
        p.daemon = True  # 设置为守护进程，主进程退出时它们也会退出
        workers.append(p)
        p.start()
    
    # 多进程执行
    best_score = -1.0
    # all_results = [] # 不再在内存中累积所有结果
    
    try:
        # 填充任务队列
        # 传递给工作进程的元组现在包含6个元素，与 `evaluate_single_params` 的解包匹配
        eval_args = [(polygon, shapely_polygon, params, opt_params.eval_weights, origin, params['angle']) for params in random_params]
        for args in eval_args:
            task_queue.put(args)
        
        # 主循环：收集结果并处理取消
        completed = 0
        while completed < num_samples:
            # 检查取消信号（这是关键）
            if progress_callback:
                # 简化进度报告
                progress_callback(
                    completed,
                    num_samples,
                    best_score,
                    stage='running',
                    stage_progress=(completed / num_samples) if num_samples > 0 else 0
                )
            
            # 从结果队列获取结果（非阻塞或短时阻塞）
            try:
                res = result_queue.get(timeout=0.1)
                
                if res.get('status') == 'cancelled':
                    logger.info("Worker reported cancellation, stopping.")
                    stop_event.set()
                    break

                if isinstance(res, dict) and 'error' in res:
                    logger.error(f"A worker process encountered an error: {res['error']}")
                    completed += 1
                    continue
                
                # res 现在是一个字典，直接使用
                # params, metrics, layout = res # 旧的解包方式
                
                result_item = res # res 已经是我们需要的 result_item 格式
                
                # 通过回调函数处理单个结果
                if result_callback:
                    try:
                        result_callback(result_item)
                    except Exception as e:
                        logger.error(f"Result callback failed: {e}", exc_info=True)

                # 更新最佳结果
                # 注意：metrics 现在是字典，需要访问 'composite_score'
                if result_item['score'] > best_score:
                    best_score = result_item['score']
                    result.best_params = result_item['params']
                    # best_metrics 和 best_layout 不再直接存储在 OptimizationResult 中
                
                completed += 1
                
                # 打印进度
                if completed % max(1, num_samples // 20) == 0:
                    progress = completed / num_samples * 100
                    logger.info(f"Progress: {progress:.1f}% ({completed}/{num_samples}), "
                                f"Current best score: {best_score:.3f}")
                
            except queue.Empty:
                continue
                
    except TaskCancelledError as e:
        logger.info(f"Task cancellation signal received: {e}")
        result.status = 'cancelled'
        stop_event.set()
        
    finally:
        logger.info("Cleaning up worker processes...")
        for _ in range(len(workers)):
            try:
                task_queue.put('STOP', timeout=0.1)
            except queue.Full:
                pass
        
        for p in workers:
            p.join(timeout=2.0)
            if p.is_alive():
                logger.warning(f"Worker process {p.pid} did not exit gracefully, terminating.")
                p.terminate()
                p.join(timeout=1.0)
        logger.info("All worker processes have been cleaned up.")
    
    result.optimization_time = time.time() - start_time
    
    logger.info(f"Random search finished in {result.optimization_time:.2f} seconds.")
    logger.info(f"Best score: {best_score:.3f}")
    
    return result


def generate_random_params(opt_params: OptimizationParams, num_samples: int) -> List[Dict]:
    """
    生成随机参数样本
    
    Args:
        opt_params: 优化参数
        num_samples: 样本数量
    
    Returns:
        随机参数列表
    """
    random_params = []
    
    for _ in range(num_samples):
        params = {
            'tile_width': float(opt_params.tile_width),
            'tile_height': float(opt_params.tile_height),
            'angle': float(random.uniform(*opt_params.angle_range)),
            'offset_x': float(random.uniform(*opt_params.offset_x_range)),
            'offset_y': float(random.uniform(*opt_params.offset_y_range)),
            'gap': float(random.uniform(opt_params.gap_min, opt_params.gap_max)),
            'clip_engine': opt_params.clip_engine
        }
        random_params.append(params)
    
    return random_params


def genetic_search_optimization(polygon: List[Tuple[float, float]], 
                              opt_params: OptimizationParams,
                              population_size: int = 50,
                              generations: int = 20,
                              mutation_rate: float = 0.1,
                              progress_callback: Optional[Callable] = None) -> OptimizationResult:
    """
    遗传算法优化（可选实现）
    
    Args:
        polygon: 目标多边形
        opt_params: 优化参数
        population_size: 种群大小
        generations: 进化代数
        mutation_rate: 变异率
        progress_callback: 进度回调函数
    
    Returns:
        优化结果
    """
    start_time = time.time()
    
    print(f"开始遗传算法优化，种群大小: {population_size}, 进化代数: {generations}")
    
    result = OptimizationResult()
    
    # 初始化种群
    population = generate_random_params(opt_params, population_size)
    
    best_score = -1.0
    all_results = []
    
    for generation in range(generations):
        # 评估当前种群
        generation_results = []
        
        for params in population:
            layout = simulate_layout(polygon, params)
            metrics = evaluate_layout_quality(
                layout, polygon, 
                params['tile_width'], params['tile_height'], 
                opt_params.eval_weights
            )
            
            generation_results.append((params, metrics, layout))
            
            # 更新最佳结果
            if metrics.composite_score > best_score:
                best_score = metrics.composite_score
                result.best_params = params
                result.best_metrics = metrics
                result.best_layout = layout
        
        # 记录结果
        for params, metrics, layout in generation_results:
            result_item = {
                'params': params,
                'score': metrics.composite_score,
                'metrics': metrics.to_dict(),
                'generation': generation
            }
            all_results.append(result_item)
        
        # 选择、交叉、变异
        population = evolve_population(generation_results, opt_params, mutation_rate)
        
        print(f"第 {generation + 1} 代完成，最佳评分: {best_score:.3f}")
        
        # 进度回调
        if progress_callback:
            # 使用新的回调格式，对于遗传算法，我们只有一个阶段 'evolving'
            progress_callback(
                generation + 1,
                generations,
                best_score,
                stage='evolving',
                stage_progress=((generation + 1) / generations) if generations > 0 else 0
            )
    
    # 排序结果
    all_results.sort(key=lambda x: x['score'], reverse=True)
    result.all_results = all_results
    result.total_evaluated = len(all_results)
    
    result.optimization_time = time.time() - start_time
    
    print(f"遗传算法完成，耗时: {result.optimization_time:.2f}秒")
    print(f"最佳评分: {best_score:.3f}")
    
    return result


def evolve_population(generation_results: List[Tuple], 
                     opt_params: OptimizationParams, 
                     mutation_rate: float) -> List[Dict]:
    """
    进化种群（选择、交叉、变异）
    
    Args:
        generation_results: 当前代的评估结果
        opt_params: 优化参数
        mutation_rate: 变异率
    
    Returns:
        新一代种群
    """
    # 按适应度排序
    generation_results.sort(key=lambda x: x[1].composite_score, reverse=True)
    
    population_size = len(generation_results)
    elite_size = population_size // 4  # 保留前25%的精英
    
    new_population = []
    
    # 保留精英
    for i in range(elite_size):
        new_population.append(generation_results[i][0])
    
    # 动态计算锦标赛大小（根据种群规模调整）
    tournament_k = max(2, population_size // 20)  # 最小为2，约为种群的5%
    
    # 生成新个体
    while len(new_population) < population_size:
        # 选择父母（锦标赛选择）
        parent1 = tournament_selection(generation_results, tournament_k)
        parent2 = tournament_selection(generation_results, tournament_k)
        
        # 交叉
        child = crossover_params(parent1[0], parent2[0], opt_params)
        
        # 变异
        if random.random() < mutation_rate:
            child = mutate_params(child, opt_params)
        
        new_population.append(child)
    
    return new_population


def tournament_selection(generation_results: List[Tuple], tournament_size: int) -> Tuple:
    """
    锦标赛选择
    
    Args:
        generation_results: 评估结果列表
        tournament_size: 锦标赛大小
    
    Returns:
        选中的个体
    """
    tournament = random.sample(generation_results, min(tournament_size, len(generation_results)))
    return max(tournament, key=lambda x: x[1].composite_score)


def crossover_params(parent1: Dict, parent2: Dict, opt_params: OptimizationParams) -> Dict:
    """
    参数交叉（改进版本，支持多种交叉策略）
    
    Args:
        parent1, parent2: 父母参数
        opt_params: 优化参数
    
    Returns:
        子代参数
    """
    child = {}
    
    # 继承固定参数
    child['tile_width'] = float(opt_params.tile_width)
    child['tile_height'] = float(opt_params.tile_height)
    child['clip_engine'] = opt_params.clip_engine
    
    # 随机选择交叉策略
    crossover_method = random.choice(['uniform', 'arithmetic', 'single_point'])
    
    variable_params = ['angle', 'offset_x', 'offset_y', 'gap']
    
    if crossover_method == 'uniform':
        # 均匀交叉：每个参数独立地从父母中选择
        for param in variable_params:
            child[param] = float(random.choice([parent1[param], parent2[param]]))
    
    elif crossover_method == 'arithmetic':
        # 算术交叉：参数值的加权平均
        alpha = random.uniform(0.2, 0.8)  # 交叉权重
        for param in variable_params:
            child[param] = float(alpha * parent1[param] + (1 - alpha) * parent2[param])
            # 确保参数在有效范围内
            child[param] = _clamp_param_value(child[param], param, opt_params)
    
    elif crossover_method == 'single_point':
        # 单点交叉：在参数列表中选择一个分割点
        crossover_point = random.randint(1, len(variable_params) - 1)
        for i, param in enumerate(variable_params):
            if i < crossover_point:
                child[param] = float(parent1[param])
            else:
                child[param] = float(parent2[param])
    
    return child


def _clamp_param_value(value: float, param_name: str, opt_params: OptimizationParams) -> float:
    """
    将参数值限制在有效范围内
    
    Args:
        value: 参数值
        param_name: 参数名称
        opt_params: 优化参数对象
    
    Returns:
        限制后的参数值
    """
    if param_name == 'angle':
        return max(opt_params.angle_range[0], min(opt_params.angle_range[1], value))
    elif param_name == 'offset_x':
        return max(opt_params.offset_x_range[0], min(opt_params.offset_x_range[1], value))
    elif param_name == 'offset_y':
        return max(opt_params.offset_y_range[0], min(opt_params.offset_y_range[1], value))
    elif param_name == 'gap':
        return max(opt_params.gap_min, min(opt_params.gap_max, value))
    else:
        return value


def mutate_params(params: Dict, opt_params: OptimizationParams) -> Dict:
    """
    参数变异（改进版本，支持多种变异策略）
    
    Args:
        params: 原始参数
        opt_params: 优化参数
    
    Returns:
        变异后的参数
    """
    mutated = params.copy()
    
    # 随机选择变异策略
    mutation_method = random.choice(['gaussian', 'uniform', 'boundary', 'polynomial'])
    
    # 随机选择一个或多个参数进行变异
    variable_params = ['angle', 'offset_x', 'offset_y', 'gap']
    
    # 有一定概率同时变异多个参数
    if random.random() < 0.3:  # 30%概率变异多个参数
        params_to_mutate = random.sample(variable_params, random.randint(2, len(variable_params)))
    else:
        params_to_mutate = [random.choice(variable_params)]
    
    for param_name in params_to_mutate:
        current_value = params[param_name]
        param_range = _get_param_range(param_name, opt_params)
        
        if mutation_method == 'gaussian':
            # 高斯变异：在当前值附近按正态分布变异
            range_size = param_range[1] - param_range[0]
            sigma = range_size * 0.1  # 标准差为范围的10%
            new_value = current_value + random.gauss(0, sigma)
            
        elif mutation_method == 'uniform':
            # 均匀变异：在全范围内随机选择
            new_value = random.uniform(*param_range)
            
        elif mutation_method == 'boundary':
            # 边界变异：设置为边界值或在边界附近变异
            if random.random() < 0.5:
                new_value = random.choice(param_range)  # 选择边界值
            else:
                # 在边界附近变异
                boundary = random.choice(param_range)
                range_size = param_range[1] - param_range[0]
                offset = random.uniform(-range_size * 0.1, range_size * 0.1)
                new_value = boundary + offset
                
        elif mutation_method == 'polynomial':
            # 多项式变异：使用多项式分布进行变异
            eta = 20.0  # 分布参数
            range_size = param_range[1] - param_range[0]
            
            # 将当前值正规化到[0,1]范围
            normalized_value = (current_value - param_range[0]) / range_size
            
            u = random.random()
            if u <= 0.5:
                delta = (2 * u) ** (1 / (eta + 1)) - 1
            else:
                delta = 1 - (2 * (1 - u)) ** (1 / (eta + 1))
            
            # 转换回实际范围
            new_normalized = normalized_value + delta * 0.1  # 限制变异幅度
            new_value = param_range[0] + new_normalized * range_size
        
        # 确保参数在有效范围内
        mutated[param_name] = float(_clamp_param_value(new_value, param_name, opt_params))
    
    return mutated


def _get_param_range(param_name: str, opt_params: OptimizationParams) -> Tuple[float, float]:
    """
    获取参数的取值范围
    
    Args:
        param_name: 参数名称
        opt_params: 优化参数对象
    
    Returns:
        参数范围元组
    """
    if param_name == 'angle':
        return opt_params.angle_range
    elif param_name == 'offset_x':
        return opt_params.offset_x_range
    elif param_name == 'offset_y':
        return opt_params.offset_y_range
    elif param_name == 'gap':
        return (opt_params.gap_min, opt_params.gap_max)
    else:
        return (0.0, 1.0)  # 默认范围


class TileOptimizer:
    def __init__(self):
        pass

    def optimize(self, polygon: List[Tuple[float, float]],
                 opt_params: OptimizationParams,
                 method: str = 'grid',
                 **kwargs) -> OptimizationResult:
        return perform_optimization(polygon, opt_params, method, **kwargs)


def grid_search_gpu(polygon: List[Tuple[float, float]],
                    opt_params: OptimizationParams,
                    **kwargs) -> OptimizationResult:
    """
    使用 GPU 加速的网格搜索优化。
    """
    start_time = time.time()
    
    # 1. 生成参数网格
    param_grid = generate_parameter_grid(opt_params)
    total_params = len(param_grid)
    print(f"开始 GPU 网格搜索，总参数组合数: {total_params}")

    # 将参数字典列表转换为 NumPy 数组以便传输
    # 注意：顺序必须与 GPU 内核中的访问顺序一致
    param_array = np.array([
        [p['angle'], p['offset_x'], p['offset_y'], p['gap']] for p in param_grid
    ], dtype=np.float32)

    # 2. 执行 GPU 批量评估
    gpu_optimizer = GpuOptimizer(
        polygon=polygon,
        tile_width=opt_params.tile_width,
        tile_height=opt_params.tile_height,
        params_list=param_array,
        eval_weights=opt_params.eval_weights
    )
    scores = gpu_optimizer.run()['scores']
    gpu_optimizer.cleanup()

    # 3. 找到最佳结果
    best_idx = np.argmax(scores)
    best_score = scores[best_idx]
    best_params = param_grid[best_idx]

    # 4. 填充结果对象
    result = OptimizationResult()
    result.best_params = best_params
    result.total_evaluated = total_params
    result.optimization_time = time.time() - start_time
    
    # 注意：为了获取 best_metrics 和 best_layout，我们需要用找到的最佳参数
    # 在 CPU 上重新运行一次模拟。这是因为我们的 GPU 内核目前只返回了分数。
    # 这是一个常见的设计模式，以避免从 GPU 传回大量几何数据。
    print("使用最佳参数在 CPU 上重新运行以获取详细布局...")
    final_layout = simulate_layout(polygon, best_params)
    result.best_metrics = evaluate_layout_quality(
        final_layout, polygon,
        best_params['tile_width'], best_params['tile_height'],
        opt_params.eval_weights
    )
def random_search_gpu(polygon: List[Tuple[float, float]],
                      opt_params: OptimizationParams,
                      num_samples: int = 1000,
                      **kwargs) -> OptimizationResult:
    """
    使用 GPU 加速的随机搜索优化。
    """
    start_time = time.time()

    # 1. 生成随机参数
    random_params = generate_random_params(opt_params, num_samples)
    print(f"开始 GPU 随机搜索，采样数量: {num_samples}")

    param_array = np.array([
        [p['angle'], p['offset_x'], p['offset_y'], p['gap']] for p in random_params
    ], dtype=np.float32)

    # 2. 执行 GPU 批量评估
    gpu_optimizer = GpuOptimizer(
        polygon=polygon,
        tile_width=opt_params.tile_width,
        tile_height=opt_params.tile_height,
        params_list=param_array,
        eval_weights=opt_params.eval_weights
    )
    scores = gpu_optimizer.run()['scores']
    gpu_optimizer.cleanup()

    # 3. 找到最佳结果
    best_idx = np.argmax(scores)
    best_score = scores[best_idx]
    best_params = random_params[best_idx]

    # 4. 填充结果对象
    result = OptimizationResult()
    result.best_params = best_params
    result.total_evaluated = num_samples
    result.optimization_time = time.time() - start_time
    
    # 在 CPU 上重新运行以获取详细布局
    print("使用最佳参数在 CPU 上重新运行以获取详细布局...")
    final_layout = simulate_layout(polygon, best_params)
    result.best_metrics = evaluate_layout_quality(
        final_layout, polygon,
        best_params['tile_width'], best_params['tile_height'],
        opt_params.eval_weights
    )
    result.best_layout = final_layout

    print(f"GPU 随机搜索完成，耗时: {result.optimization_time:.2f}秒")
    print(f"最佳评分: {best_score:.3f}")
    
    return result
    result.best_layout = final_layout

    print(f"GPU 网格搜索完成，耗时: {result.optimization_time:.2f}秒")
    print(f"最佳评分: {best_score:.3f}")
    
    return result


def perform_optimization(polygon: List[Tuple[float, float]],
                        opt_params: OptimizationParams,
                        method: str = 'grid',
                        result_callback: Optional[Callable] = None, # 透传回调
                        **kwargs) -> OptimizationResult:
    """
    执行优化（统一接口）
    
    Args:
        polygon: 目标多边形
        opt_params: 优化参数
        method: 优化方法 ('grid', 'random', 'genetic')
        **kwargs: 方法特定参数
    
    Returns:
        优化结果
    """
    print(f"目标多边形面积: {polygon_area(polygon):.2f} cm²")
    print(f"优化方法: {method}")
    print(f"砖块尺寸: {opt_params.tile_width} × {opt_params.tile_height} cm")
    
    # 将 result_callback 传递给具体的优化函数
    if method == 'grid':
        return grid_search_optimization(polygon, opt_params, result_callback=result_callback, **kwargs)
    elif method == 'random':
        return random_search_optimization(polygon, opt_params, result_callback=result_callback, **kwargs)
    elif method == 'genetic':
        # 注意：遗传算法尚未修改为支持回调，如果使用会报错或行为不一致
        return genetic_search_optimization(polygon, opt_params, **kwargs)
    elif method == 'grid_gpu':
        if not GPU_ENABLED:
            print("警告: GPU 环境不可用，自动回退到 CPU 网格搜索。")
            return grid_search_optimization(polygon, opt_params, result_callback=result_callback, **kwargs)
        return grid_search_gpu(polygon, opt_params, **kwargs)
    elif method == 'random_gpu':
        if not GPU_ENABLED:
            print("警告: GPU 环境不可用，自动回退到 CPU 随机搜索。")
            return random_search_optimization(polygon, opt_params, result_callback=result_callback, **kwargs)
        return random_search_gpu(polygon, opt_params, **kwargs)
    else:
        raise ValueError(f"未知的优化方法: {method}")
