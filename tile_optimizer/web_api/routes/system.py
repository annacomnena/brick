from flask import Blueprint, jsonify
from datetime import datetime
import logging

from tile_optimizer.tileopt.params import OptimizationParams
from tile_optimizer.web_api.models import OptimizationTask, OptimizationResultItem
from tile_optimizer.web_api import db

system_bp = Blueprint('system', __name__, url_prefix='/api')
logger = logging.getLogger(__name__)

@system_bp.route('/health', methods=['GET'])
def health_check():
    """健康检查接口"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0'
    })

@system_bp.route('/geometry-engine', methods=['GET'])
def get_geometry_engine():
    """获取当前几何引擎信息"""
    try:
        opt_params = OptimizationParams()
        current_engine = opt_params.clip_engine
        engine_availability = {
            'pythonocc': True, 'pyclipper': True, 'shapely': True,
            'precise': True, 'naive': True
        }
        return jsonify({
            'success': True,
            'data': {
                'current_engine': current_engine,
                'engine_availability': engine_availability,
                'engine_descriptions': {
                    'pythonocc': 'OpenCascade (高精度)',
                    'pyclipper': 'Pyclipper (高性能)',
                    'shapely': 'Shapely (标准)',
                    'precise': 'Precise (备用)',
                    'naive': 'Naive (调试)'
                }
            }
        })
    except Exception as e:
        logger.error("Failed to get geometry engine info", exc_info=True)
        return jsonify({'success': False, 'error': str(e)}), 500

@system_bp.route('/status', methods=['GET'])
def get_system_status():
    """获取系统状态，特别是 GPU 是否可用"""
    try:
        from tileopt.gpu.gpu_optimizer import GPU_ENABLED
    except (ImportError, ModuleNotFoundError):
        GPU_ENABLED = False
    return jsonify({
        'success': True,
        'data': {'gpu_enabled': GPU_ENABLED}
    })

@system_bp.route('/tasks', methods=['GET'])
def get_tasks():
    """获取所有优化任务的列表"""
    try:
        tasks = OptimizationTask.query.order_by(OptimizationTask.created_at.desc()).all()
        task_list = []
        for task in tasks:
            result_count = task.results.count()
            best_score = 0.0
            if result_count > 0:
                best_result = task.results.order_by(OptimizationResultItem.score.desc()).first()
                best_score = best_result.score if best_result else 0.0
            task_list.append({
                'id': task.id,
                'created_at': task.created_at.isoformat() + 'Z',
                'status': task.status,
                'result_count': result_count,
                'best_score': round(best_score, 3),
                'message': task.message or ''
            })
        return jsonify({'success': True, 'tasks': task_list})
    except Exception as e:
        logger.error(f'获取任务列表时发生错误: {str(e)}', exc_info=True)
        return jsonify({'success': False, 'error': f'获取任务列表时发生错误: {str(e)}'}), 500

@system_bp.route('/task/<task_id>', methods=['DELETE'])
def delete_task(task_id):
    """删除一个指定的优化任务"""
    try:
        task = OptimizationTask.query.get(task_id)
        if not task:
            return jsonify({'success': False, 'error': '未找到指定的任务'}), 404
        if task.status == 'running':
            return jsonify({'success': False, 'error': '无法删除正在运行的任务，请先停止任务'}), 400
        
        db.session.delete(task)
        db.session.commit()
        return jsonify({'success': True, 'message': '任务及其关联的结果已成功删除'})
    except Exception as e:
        db.session.rollback()
        logger.error(f'删除任务时发生错误: {str(e)}', exc_info=True)
        return jsonify({'success': False, 'error': f'删除任务时发生错误: {str(e)}'}), 500