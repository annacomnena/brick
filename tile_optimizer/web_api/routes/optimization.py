from flask import Blueprint, jsonify, request
from threading import Thread
import uuid
import os
import json
import logging
import multiprocessing as mp

from tile_optimizer.tileopt.presets import get_tile_presets, get_weight_presets, get_optimization_params
from tile_optimizer.tileopt.params import OptimizationParams
from tile_optimizer.tileopt.geometry_utils import polygon_bounds
from tile_optimizer.web_api.models import OptimizationTask, OptimizationResultItem, CustomTilePreset
from tile_optimizer.web_api.utils.tessellation import _resolve_tessellation_params, tessellate_polyline_from_bulge
from tile_optimizer.web_api.services.optimization_service import run_optimization_task
from tile_optimizer.web_api import db

optimization_bp = Blueprint('optimization', __name__, url_prefix='/api/optimize')
logger = logging.getLogger(__name__)

# 这些变量将在 app 创建时被注入
tasks = {}
tasks_lock = None

def init_optimization_routes(tasks_dict, lock):
    """注入全局变量"""
    global tasks, tasks_lock
    tasks = tasks_dict
    tasks_lock = lock

@optimization_bp.route('/start', methods=['POST'])
def start_optimization():
    """启动异步铺装优化"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': '缺少请求体'}), 400

        geometry_input = data.get('geometry_input', 'polygon')
        tile_preset = data.get('tile_preset', '300x600')
        logger.info(f"[BACKEND] Using tile_preset: {tile_preset} (defaulted if not provided)")
        
        requested_clip_engine = data.get('clip_engine')

        polygon_cm = None
        bulge_source = None
        tess_requested = data.get('tessellation')

        if geometry_input == 'polygon':
            if 'polygon' not in data:
                return jsonify({'success': False, 'error': '缺少必需参数: polygon'}), 400
            polygon_m = data['polygon']
            if not isinstance(polygon_m, list) or len(polygon_m) < 3:
                return jsonify({'success': False, 'error': '多边形至少需要3个顶点'}), 400
            polygon_cm = [[coord * 100 for coord in point] for point in polygon_m]
        elif geometry_input == 'bulge':
            bulge = data.get('polyline_bulge') or {}
            vertices_m = bulge.get('vertices')
            bulges = bulge.get('bulges')
            is_closed = bool(bulge.get('closed', True))
            if not isinstance(vertices_m, list) or len(vertices_m) < 2:
                return jsonify({'success': False, 'error': 'bulge多段线需要至少2个顶点'}), 400
            vertices_cm = [[coord * 100 for coord in pt] for pt in vertices_m]
            max_angle_deg, max_length = _resolve_tessellation_params(tess_requested, fallback_angle=1.0, fallback_length=2.0)
            poly_pts, stats = tessellate_polyline_from_bulge(
                vertices=vertices_cm,
                bulges=bulges,
                is_closed=is_closed,
                max_angle_deg=max_angle_deg,
                max_length=max_length
            )
            if len(poly_pts) >= 2 and poly_pts[0] == poly_pts[-1]:
                poly_pts = poly_pts[:-1]
            if len(poly_pts) < 3:
                return jsonify({'success': False, 'error': '折线化后的多边形顶点不足3个'}), 400
            polygon_cm = poly_pts
            bulge_source = {
                'vertices_cm': vertices_cm,
                'bulges': bulges,
                'closed': is_closed,
                'tessellation_resolved': {
                    'max_angle_deg': max_angle_deg,
                    'max_length': max_length
                }
            }
        else:
            return jsonify({'success': False, 'error': f'未知的 geometry_input: {geometry_input}'}), 400

        min_x, min_y, _, _ = polygon_bounds(polygon_cm)
        origin = (min_x, min_y)
        angle = 0.0

        weight_preset = '平衡'
        method = data.get('method', 'grid')
        
        optimization_preset = data.get('optimization_preset', '标准')
        custom_params = data.get('custom_params')

        weight_presets = get_weight_presets()

        static_tile_presets = get_tile_presets()
        custom_tiles_query = CustomTilePreset.query.order_by(CustomTilePreset.created_at.desc()).all()
        custom_tile_presets = {f"custom_{preset.id}": preset.to_dict() for preset in custom_tiles_query}
        all_tile_presets = {**static_tile_presets, **custom_tile_presets}

        if tile_preset not in all_tile_presets:
            return jsonify({'success': False, 'error': f'未知的砖块预设: {tile_preset}'}), 400

        tile_info = all_tile_presets[tile_preset]
        tile_width_cm = tile_info['width']
        tile_height_cm = tile_info['height']
        
        dummy_static_preset = next(iter(static_tile_presets))

        opt_params = get_optimization_params(
            preset_name=optimization_preset if optimization_preset != 'custom' else '标准',
            tile_preset=dummy_static_preset
        )
        logger.info(f"Using base optimization level: {optimization_preset}")

        if custom_params:
            for key, value in custom_params.items():
                if hasattr(opt_params, key):
                    setattr(opt_params, key, value)
            logger.info(f"Applied custom parameters: {custom_params}")

        if requested_clip_engine:
            opt_params.clip_engine = requested_clip_engine
            logger.info(f"Overriding clip_engine with direct parameter: '{requested_clip_engine}'")

        opt_params.tile_width = tile_width_cm
        opt_params.tile_height = tile_height_cm
        opt_params.eval_weights = weight_presets[weight_preset]
        
        gap_mode = data.get('gap_mode', 'fixed')
        if gap_mode == 'range':
            opt_params.gap_min = data.get('gap_min', 0.5)
            opt_params.gap_max = data.get('gap_max', 2.0)
            logger.info(f"Using gap range: {opt_params.gap_min}cm to {opt_params.gap_max}cm")
        else:
            fixed_gap = data.get('gap', 1.0)
            opt_params.gap_min = fixed_gap
            opt_params.gap_max = fixed_gap
            logger.info(f"Using fixed gap: {fixed_gap}cm")

        logger.info(f"Using tile size (WxH cm): {tile_width_cm}x{tile_height_cm}")
        
        kwargs = {}
        if method == 'random':
            from tile_optimizer.tileopt.presets import SCENARIO_PRESETS
            preset_key = optimization_preset if optimization_preset != 'custom' else '标准'
            preset_values = SCENARIO_PRESETS.get(preset_key, {})
            kwargs['num_samples'] = preset_values.get('num_samples', 2000)

        task_id = str(uuid.uuid4())
        
        app = request.environ['werkzeug.request'].app
        signal_dir = os.path.join(app.instance_path, 'signals')
        os.makedirs(signal_dir, exist_ok=True)
        stop_signal_file = os.path.join(signal_dir, f"{task_id}.stop")
        if os.path.exists(stop_signal_file):
            os.remove(stop_signal_file)
            logger.info(f"Removed stale signal file for new task: {stop_signal_file}")

        new_task = OptimizationTask(
            id=task_id,
            message='任务已创建，等待启动',
            polygon_json=json.dumps(polygon_cm)
        )
        db.session.add(new_task)
        db.session.commit()

        try:
            meta_dir = os.path.join(app.instance_path, 'task_meta')
            os.makedirs(meta_dir, exist_ok=True)
            input_meta = {
                'geometry_input': geometry_input,
                'clip_engine': opt_params.clip_engine,
                'tessellation': {'requested': tess_requested},
            }
            if bulge_source is not None:
                input_meta['bulge_source'] = bulge_source
            with open(os.path.join(meta_dir, f"{task_id}.json"), 'w', encoding='utf-8') as fmeta:
                json.dump(input_meta, fmeta, ensure_ascii=False)
        except Exception as meta_err:
            logger.warning(f"持久化任务输入元数据失败（忽略，不影响优化）：{meta_err}")

        with tasks_lock:
            tasks[task_id] = {
                'stop_requested': False,
                'stop_event': mp.Event()
            }
        
        thread = Thread(target=run_optimization_task, args=(task_id, polygon_cm, origin, angle, opt_params, method), kwargs=kwargs)
        thread.daemon = True
        thread.start()
        
        return jsonify({'success': True, 'task_id': task_id})
    except Exception as e:
        logger.error(f"启动优化任务时发生错误: {str(e)}", exc_info=True)
        return jsonify({'success': False, 'error': str(e)}), 500

@optimization_bp.route('/status/<task_id>', methods=['GET'])
def get_optimization_status(task_id):
    """获取优化任务的状态"""
    task = OptimizationTask.query.get(task_id)
    if not task:
        return jsonify({'success': False, 'error': '未找到任务'}), 404
    
    task_data = task.to_dict()
    
    if task.status == 'completed':
        task_data['result_summary'] = {
            'optimization_time': task.optimization_time,
            'total_evaluated': task.total_evaluated,
            'best_params': json.loads(task.best_params_json) if task.best_params_json else {},
        }

    return jsonify({'success': True, 'task': task_data})

@optimization_bp.route('/result/<task_id>', methods=['GET'])
def get_optimization_result(task_id):
    """获取优化任务的结果摘要"""
    task = OptimizationTask.query.get(task_id)
    if not task:
        return jsonify({'success': False, 'error': '未找到任务'}), 404
    if task.status != 'completed':
        return jsonify({'success': False, 'error': '任务尚未完成', 'status': task.status}), 202
    
    best_params = json.loads(task.best_params_json) if task.best_params_json else {}
    
    best_result_item = task.results.order_by(db.desc(OptimizationResultItem.score)).first()
    
    result_data = {
        'metrics': best_result_item.to_dict().get('metrics') if best_result_item else {},
        'parameters': best_params,
        'layout': {},
        'report': task.final_report,
        'optimization_time': task.optimization_time,
        'total_evaluated': task.total_evaluated,
        'all_results_count': task.results.count()
    }
    
    return jsonify({'success': True, 'data': result_data})

@optimization_bp.route('/results/<task_id>', methods=['GET'])
def get_all_optimization_results(task_id):
    """从数据库获取一个任务的所有结果，支持分页和排序"""
    try:
        task = OptimizationTask.query.get(task_id)
        if not task or task.status != 'completed':
            return jsonify({'success': False, 'error': '任务未完成或未找到'}), 404

        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 20, type=int)
        sort_by = request.args.get('sort_by', 'score', type=str)
        order = request.args.get('order', 'descend', type=str)

        query = OptimizationResultItem.query.filter_by(task_id=task_id)

        direct_sort_columns = [
            'score', 'waste_ratio', 'full_tile_ratio', 'coverage_ratio',
            'complexity_score', 'efficiency_score', 'id', 'task_id'
        ]
        json_sort_columns = [
            'angle', 'offset_x', 'offset_y', 'gap', 'tile_width', 'tile_height', 'tile_gap'
        ]

        if sort_by in direct_sort_columns:
            sort_column = getattr(OptimizationResultItem, sort_by)
        elif sort_by in json_sort_columns:
            sort_column = db.cast(
                db.func.json_extract(OptimizationResultItem.params_json, f'$.{sort_by}'),
                db.Float
            )
        else:
            return jsonify({'success': False, 'error': f'无效的排序键: {sort_by}'}), 400
        
        if order == 'ascend':
            query = query.order_by(db.asc(sort_column))
        else:
            query = query.order_by(db.desc(sort_column))
        
        pagination = query.paginate(page=page, per_page=limit, error_out=False)
        paginated_results = [item.to_dict() for item in pagination.items]

        return jsonify({
            'success': True,
            'data': {
                'results': paginated_results,
                'total': pagination.total,
                'page': pagination.page,
                'limit': pagination.per_page,
                'sort_by': sort_by,
                'order': order
            }
        })
    except Exception as e:
        logger.error(f"获取优化结果时发生错误: {str(e)}", exc_info=True)
        return jsonify({'success': False, 'error': f'获取结果时发生服务器内部错误: {str(e)}'}), 500

@optimization_bp.route('/stop/<task_id>', methods=['POST'])
def stop_optimization(task_id):
    """请求停止一个正在运行的优化任务"""
    db_task = OptimizationTask.query.get(task_id)

    if not db_task:
        return jsonify({'success': False, 'error': '未找到任务'}), 404

    if db_task.status not in ['running', 'pending']:
        return jsonify({'success': False, 'error': f'任务当前状态为 {db_task.status}，无法取消'}), 400

    with tasks_lock:
        if task_id in tasks:
            tasks[task_id]['stop_requested'] = True
            if tasks[task_id].get('stop_event'):
                tasks[task_id]['stop_event'].set()
            logger.info(f"Stop event set in memory for task {task_id}.")
        else:
            logger.warning(f"Task {task_id} not in memory. Creating stop signal file.")
            app = request.environ['werkzeug.request'].app
            signal_dir = os.path.join(app.instance_path, 'signals')
            os.makedirs(signal_dir, exist_ok=True)
            stop_signal_file = os.path.join(signal_dir, f"{task_id}.stop")
            with open(stop_signal_file, 'w') as f:
                f.write('stop')
            logger.info(f"Stop signal file created: {stop_signal_file}")

    db_task.status = 'cancelling'
    db_task.message = '正在取消任务...'
    db.session.commit()
    
    logger.info(f"Task {task_id} cancellation requested and status updated in DB.")
    
    return jsonify({'success': True, 'message': '任务取消请求已发送'})