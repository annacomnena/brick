import os
import json
import queue
import time
import logging
from threading import Thread
from queue import Queue, Empty
import multiprocessing as mp

import numpy as np
from shapely.geometry import Polygon as ShapelyPolygon

from tile_optimizer.tileopt.optimizer import TileOptimizer, TaskCancelledError, evaluate_single_params
from tile_optimizer.tileopt.geometry_utils import polygon_bounds, wcs_to_ucs_np
from tile_optimizer.tileopt.evaluation import generate_evaluation_report
from tile_optimizer.web_api.models import OptimizationTask, OptimizationResultItem
from tile_optimizer.web_api import db

logger = logging.getLogger(__name__)

# 这些变量将在 app 创建时被注入
app = None
tasks = {}
tasks_lock = None
optimizer = None

def init_optimization_service(app_instance, tasks_dict, lock, optimizer_instance):
    """注入 app 上下文和全局变量"""
    global app, tasks, tasks_lock, optimizer
    app = app_instance
    tasks = tasks_dict
    tasks_lock = lock
    optimizer = optimizer_instance

def run_optimization_task(task_id, polygon, origin, angle, opt_params, method, **kwargs):
    """在后台线程中运行优化的目标函数"""
    with app.app_context():
        logger.info(f"--- [BACKEND] Starting Optimization Task ---")
        logger.info(f"Task ID: {task_id}")
        logger.info(f"Method: {method}")
        logger.info(f"--- [BACKEND] End of Input Data ---")

        result_queue = Queue()
        progress_queue = queue.Queue()
        signal_dir = os.path.join(app.instance_path, 'signals')
        stop_signal_file = os.path.join(signal_dir, f"{task_id}.stop")

        def progress_callback(overall_progress, total_params, best_score, stage, stage_progress):
            with tasks_lock:
                if tasks.get(task_id, {}).get('stop_requested', False):
                    raise TaskCancelledError("Task cancellation requested by user.")
            progress_info = {
                'overall_progress': overall_progress,
                'total_params': total_params,
                'best_score': best_score,
                'stage': stage,
                'stage_progress': stage_progress
            }
            progress_queue.put(progress_info)

        def result_callback_to_queue(result_item: dict):
            result_queue.put(result_item)

        try:
            task = OptimizationTask.query.get(task_id)
            task.status = 'running'
            task.message = '优化计算已开始'
            db.session.commit()

            polygon_ucs = wcs_to_ucs_np(np.array(polygon), origin, angle).tolist()

            with tasks_lock:
                stop_event = tasks.get(task_id, {}).get('stop_event')

            kwargs['progress_callback'] = progress_callback
            kwargs['result_callback'] = result_callback_to_queue
            kwargs['stop_event'] = stop_event

            opt_thread = Thread(target=optimizer.optimize, args=(polygon_ucs, opt_params, method), kwargs=kwargs)
            opt_thread.daemon = True
            opt_thread.start()

            items_to_commit = []
            BATCH_SIZE = 50
            last_signal_check = time.time()

            while opt_thread.is_alive() or not result_queue.empty() or not progress_queue.empty():
                current_time = time.time()
                if current_time - last_signal_check > 1.0:
                    if os.path.exists(stop_signal_file):
                        logger.warning(f"Stop signal file found for task {task_id}. Triggering stop.")
                        with tasks_lock:
                            if task_id in tasks:
                                tasks[task_id]['stop_requested'] = True
                                if tasks[task_id].get('stop_event'):
                                    tasks[task_id]['stop_event'].set()
                        try:
                            os.remove(stop_signal_file)
                        except OSError as e:
                            logger.error(f"Error removing signal file {stop_signal_file}: {e}")
                    last_signal_check = current_time

                progress_updated = False
                try:
                    while not progress_queue.empty():
                        progress_info = progress_queue.get_nowait()
                        task = OptimizationTask.query.get(task_id)
                        if task:
                            task.status = 'running'
                            task.progress = (progress_info['overall_progress'] / progress_info['total_params']) * 100 if progress_info['total_params'] > 0 else 0
                            task.stage = progress_info.get('stage', 'unknown')
                            task.stage_progress = progress_info.get('stage_progress', 0) * 100
                            task.current_best_score = progress_info['best_score']
                            stage_map = {'scanline': '1/2: 网格生成', 'clipping': '2/2: 边缘裁切'}
                            stage_name = stage_map.get(task.stage, '初始化')
                            task.message = f"阶段 {stage_name} ({task.stage_progress:.0f}%)"
                            progress_updated = True
                except queue.Empty:
                    pass

                if progress_updated:
                    db.session.commit()

                try:
                    result_item = result_queue.get(timeout=0.1)
                    metrics_data = result_item.get('metrics', {})
                    params_data = result_item.get('params', {})
                    db_item = OptimizationResultItem(
                        task_id=task_id,
                        score=result_item.get('score', 0.0),
                        waste_ratio=metrics_data.get('waste_ratio'),
                        full_tile_ratio=metrics_data.get('full_tile_ratio'),
                        coverage_ratio=metrics_data.get('coverage_ratio'),
                        complexity_score=metrics_data.get('complexity_score'),
                        efficiency_score=metrics_data.get('efficiency_score'),
                        params_json=json.dumps(params_data)
                    )
                    items_to_commit.append(db_item)
                    if len(items_to_commit) >= BATCH_SIZE:
                        db.session.add_all(items_to_commit)
                        db.session.commit()
                        items_to_commit = []
                except Empty:
                    db.session.commit()
                    continue

            if items_to_commit:
                db.session.add_all(items_to_commit)
                db.session.commit()

            with tasks_lock:
                if tasks.get(task_id, {}).get('stop_requested', False):
                    raise TaskCancelledError("Task cancelled after final evaluation.")

            logger.info(f"优化完成，结果已在过程中实时写入数据库。")

            task = OptimizationTask.query.get(task_id)
            best_db_result = task.results.order_by(db.desc(OptimizationResultItem.score)).first()

            if best_db_result:
                best_params_dict = json.loads(best_db_result.params_json)
                min_x, min_y, _, _ = polygon_bounds(polygon)
                origin_wcs = (min_x, min_y)
                angle_wcs = 0.0
                polygon_ucs_np = wcs_to_ucs_np(np.array(polygon), origin, angle)
                shapely_polygon = ShapelyPolygon(polygon_ucs_np.tolist())
                eval_weights = opt_params.eval_weights
                re_eval_result = evaluate_single_params(
                    (polygon_ucs.tolist(), shapely_polygon, best_params_dict, eval_weights, origin_wcs, angle_wcs)
                )
                re_eval_metrics_obj = re_eval_result['metrics_obj']
                task.best_params_json = json.dumps(best_params_dict)
                task.final_report = generate_evaluation_report(re_eval_metrics_obj, f"Web API 优化结果 ({method})")

            task.status = 'completed'
            task.message = '优化完成'
            task.total_evaluated = task.results.count()
            db.session.commit()
            logger.info("任务状态已更新为完成。")

        except TaskCancelledError as e:
            logger.warning(f"Task {task_id} cancelled: {e}")
            task = OptimizationTask.query.get(task_id)
            if task:
                task.status = 'cancelled'
                task.message = '任务已被用户取消'
                db.session.commit()
        except Exception as e:
            import traceback
            traceback.print_exc()
            logger.error(f"An error occurred in optimization task {task_id}: {e}", exc_info=True)
            task = OptimizationTask.query.get(task_id)
            if task:
                task.status = 'failed'
                task.message = str(e)
                db.session.commit()
        finally:
            with tasks_lock:
                if task_id in tasks:
                    del tasks[task_id]