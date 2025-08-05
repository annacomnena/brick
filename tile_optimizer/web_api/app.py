"""
砖块铺装优化系统 Web API 服务器

提供 RESTful API 接口，支持前端调用后端优化算法
"""

from flask import Flask, request, jsonify, send_file, after_this_request
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
import json
import os
import sys
import tempfile
import uuid
import numpy as np
from datetime import datetime
from typing import Dict, List, Any
from threading import Lock, Thread
import queue
import logging
import ezdxf # 用于生成DXF文件, 可能需要安装: pip install ezdxf
from ezdxf.enums import TextEntityAlignment

# 修正 sys.path，使其指向项目根目录 (g:/code/brick)
# 这样 'from tile_optimizer.web_api...' 这样的绝对导入才能正常工作
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, project_root)

# 现在使用绝对导入
from tile_optimizer.web_api.logging_config import setup_logging
from tile_optimizer.tileopt.optimizer import TileOptimizer, TaskCancelledError, evaluate_single_params
from tile_optimizer.tileopt.tiling_algorithms import simulate_layout
from tile_optimizer.tileopt.evaluation import generate_evaluation_report
from tile_optimizer.tileopt.presets import get_tile_presets, get_weight_presets, get_scenario_presets, get_optimization_params
from tile_optimizer.tileopt.params import OptimizationParams
from tile_optimizer.tileopt.geometry_utils import polygon_bounds, wcs_to_ucs_np
from tile_optimizer.tileopt.autocad_connector.manager import AutoCADConnection
from tile_optimizer.tileopt.cad_interface import CADInterface
from tile_optimizer.tileopt import cad_interface as cad_interface_module
from shapely.geometry import Polygon as ShapelyPolygon
# 导入 multiprocessing 以修复在 run_optimization_task 中可能出现的引用错误
import multiprocessing as mp


# 在创建 app 实例之前设置日志
# 使用绝对路径来定位 logging.json
logging_config_path = os.path.join(os.path.dirname(__file__), 'logging.json')
setup_logging(default_path=logging_config_path)

app = Flask(__name__)
logger = logging.getLogger(__name__)
CORS(app)  # 允许跨域请求

# 配置
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB 最大文件大小
UPLOAD_FOLDER = tempfile.mkdtemp()
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(os.path.dirname(__file__), 'optimizer.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --- 数据库模型定义 ---
class OptimizationTask(db.Model):
    """优化任务表"""
    id = db.Column(db.String(36), primary_key=True)
    status = db.Column(db.String(20), nullable=False, default='pending')
    message = db.Column(db.String(200), nullable=True)
    progress = db.Column(db.Float, default=0)
    current_best_score = db.Column(db.Float, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # 新增：分阶段进度字段
    stage = db.Column(db.String(50), nullable=True, default='initializing') # e.g., 'scanline', 'clipping'
    stage_progress = db.Column(db.Float, default=0) # Progress within the current stage (0-100)

    # 最终结果的摘要信息
    final_report = db.Column(db.Text, nullable=True)
    optimization_time = db.Column(db.Float, nullable=True)
    total_evaluated = db.Column(db.Integer, nullable=True)
    best_params_json = db.Column(db.Text, nullable=True)
    polygon_json = db.Column(db.Text, nullable=False)
    
    results = db.relationship('OptimizationResultItem', backref='task', lazy='dynamic', cascade="all, delete-orphan")

    def to_dict(self):
        return {
            'id': self.id,
            'status': self.status,
            'message': self.message,
            'progress': self.progress,
            'current_best_score': self.current_best_score,
            'created_at': self.created_at.isoformat(),
            'stage': self.stage,
            'stage_progress': self.stage_progress,
        }

class OptimizationResultItem(db.Model):
    """单条优化结果记录表"""
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.String(36), db.ForeignKey('optimization_task.id'), nullable=False, index=True)
    
    # 核心指标
    score = db.Column(db.Float, nullable=False, index=True)
    waste_ratio = db.Column(db.Float)
    full_tile_ratio = db.Column(db.Float)
    coverage_ratio = db.Column(db.Float)
    complexity_score = db.Column(db.Float)
    efficiency_score = db.Column(db.Float)
    
    # 优化参数 (以JSON格式存储)
    params_json = db.Column(db.Text, nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'score': self.score,
            'metrics': {
                'waste_ratio': self.waste_ratio,
                'full_tile_ratio': self.full_tile_ratio,
                'coverage_ratio': self.coverage_ratio,
                'complexity_score': self.complexity_score,
                'efficiency_score': self.efficiency_score,
            },
            'params': json.loads(self.params_json)
        }

class CustomTilePreset(db.Model):
    """自定义砖块规格预设表"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    width = db.Column(db.Float, nullable=False)
    height = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "name": self.name,
            "width": self.width,
            "height": self.height,
        }

# 全局优化器实例
optimizer = TileOptimizer()

# 异步任务存储
tasks = {}
tasks_lock = Lock()

# --- AutoCAD 连接器延迟加载 ---
_acad_conn = None
_acad_lock = Lock()

def get_acad_conn():
    """获取单例的AutoCADConnection实例"""
    global _acad_conn
    if _acad_conn is None:
        with _acad_lock:
            if _acad_conn is None:
                print("[ACAD_CONN_FACTORY] Creating new AutoCADConnection instance.")
                _acad_conn = AutoCADConnection()
    return _acad_conn

# --- API Endpoints ---

@app.route('/api/health', methods=['GET'])
def health_check():
    """健康检查接口"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0'
    })

@app.route('/api/geometry-engine', methods=['GET'])
def get_geometry_engine():
    """获取当前几何引擎信息（简化版，始终报告核心引擎可用）"""
    try:
        # 获取默认优化参数中的裁切引擎
        opt_params = OptimizationParams()
        current_engine = opt_params.clip_engine
        
        # 始终报告核心引擎为可用，将检查责任交给运行时
        engine_availability = {
            'pythonocc': True,
            'pyclipper': True,
            'shapely': True,
            'precise': True,
            'naive': True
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
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/status', methods=['GET'])
def get_system_status():
    """获取系统状态，特别是 GPU 是否可用"""
    try:
        # 从新的、隔离的GPU模块路径导入GPU_ENABLED标志
        from tileopt.gpu.gpu_optimizer import GPU_ENABLED
    except (ImportError, ModuleNotFoundError):
        GPU_ENABLED = False
        
    return jsonify({
        'success': True,
        'data': {
            'gpu_enabled': GPU_ENABLED
        }
    })

@app.route('/api/presets', methods=['GET'])
def get_presets():
    """获取所有预设参数，包括自定义的"""
    try:
        # 1. 从 presets.py 获取静态预设
        static_tiles = get_tile_presets()
        
        # 2. 从数据库获取自定义预设
        custom_tiles_query = CustomTilePreset.query.order_by(CustomTilePreset.created_at.desc()).all()
        custom_tiles = {
            f"custom_{preset.id}": preset.to_dict() for preset in custom_tiles_query
        }
        
        # 3. 合并两者
        all_tiles = {**custom_tiles, **static_tiles}

        return jsonify({
            'success': True,
            'data': {
                'tiles': all_tiles,
                'weights': get_weight_presets(),
                'scenarios': get_scenario_presets()
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/presets/tile', methods=['POST'])
def add_tile_preset():
    """添加一个新的自定义砖块规格预设"""
    try:
        data = request.get_json()
        if not data or 'name' not in data or 'width' not in data or 'height' not in data:
            return jsonify({'success': False, 'error': '缺少必需参数: name, width, height'}), 400

        name = data['name']
        width = float(data['width'])
        height = float(data['height'])

        # 检查名称是否已存在
        if CustomTilePreset.query.filter_by(name=name).first():
            return jsonify({'success': False, 'error': f'名称 "{name}" 已存在'}), 409

        new_preset = CustomTilePreset(name=name, width=width, height=height)
        db.session.add(new_preset)
        db.session.commit()

        return jsonify({'success': True, 'message': '预设已成功保存', 'data': new_preset.to_dict()}), 201

    except (ValueError, TypeError):
        return jsonify({'success': False, 'error': '无效的数据格式，width和height必须是数字'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

def run_optimization_task(task_id, polygon, origin, angle, opt_params, method, **kwargs):
    """在后台线程中运行优化的目标函数"""
    with app.app_context():  # 为整个后台线程创建一个新的、独立的 Flask 应用上下文
        import numpy as np
        from queue import Queue, Empty
        import multiprocessing as mp
        import time

        logger.info(f"--- [BACKEND] Starting Optimization Task ---")
        logger.info(f"Task ID: {task_id}")
        logger.info(f"Method: {method}")
        logger.info(f"--- [BACKEND] End of Input Data ---")

        # 使用线程安全的队列来解耦数据库写入和优化器回调
        result_queue = Queue()

        # 创建进度更新队列
        progress_queue = queue.Queue()

        # 获取信号文件路径
        signal_dir = os.path.join(app.instance_path, 'signals')
        stop_signal_file = os.path.join(signal_dir, f"{task_id}.stop")

        def progress_callback(overall_progress, total_params, best_score, stage, stage_progress):
            with tasks_lock:
                if tasks.get(task_id, {}).get('stop_requested', False):
                    raise TaskCancelledError("Task cancellation requested by user.")

            # 将包含阶段信息的完整进度字典放入队列
            progress_info = {
                'overall_progress': overall_progress,
                'total_params': total_params,
                'best_score': best_score,
                'stage': stage,
                'stage_progress': stage_progress
            }
            progress_queue.put(progress_info)

        def result_callback_to_queue(result_item: Dict):
            """将结果放入队列，不直接操作数据库"""
            result_queue.put(result_item)

        try:
            task = OptimizationTask.query.get(task_id)
            task.status = 'running'
            task.message = '优化计算已开始'
            db.session.commit()

            polygon_ucs = wcs_to_ucs_np(np.array(polygon), origin, angle).tolist()

            # 从内存中的 tasks 字典获取 stop_event
            with tasks_lock:
                stop_event = tasks.get(task_id, {}).get('stop_event')

            kwargs['progress_callback'] = progress_callback
            kwargs['result_callback'] = result_callback_to_queue
            kwargs['stop_event'] = stop_event # 将停止事件传递给优化器

            # 在一个单独的线程中运行优化器，这样主线程可以处理队列
            opt_thread = Thread(target=optimizer.optimize, args=(polygon_ucs, opt_params, method), kwargs=kwargs)
            opt_thread.daemon = True
            opt_thread.start()

            items_to_commit = []
            BATCH_SIZE = 50  # 每50条结果提交一次数据库

            last_signal_check = time.time()

            while opt_thread.is_alive() or not result_queue.empty() or not progress_queue.empty():
                # 新增：检查文件系统信号
                current_time = time.time()
                if current_time - last_signal_check > 1.0: # 每秒检查一次
                    if os.path.exists(stop_signal_file):
                        logger.warning(f"Stop signal file found for task {task_id}. Triggering stop.")
                        with tasks_lock:
                            if task_id in tasks:
                                tasks[task_id]['stop_requested'] = True
                                if tasks[task_id].get('stop_event'):
                                    tasks[task_id]['stop_event'].set()
                        # 删除信号文件，避免重复触发
                        try:
                            os.remove(stop_signal_file)
                        except OSError as e:
                            logger.error(f"Error removing signal file {stop_signal_file}: {e}")
                    last_signal_check = current_time

                # 处理进度更新队列
                progress_updated = False
                try:
                    while not progress_queue.empty():
                        progress_info = progress_queue.get_nowait()
                        task = OptimizationTask.query.get(task_id)
                        if task:
                            task.status = 'running'
                            
                            # 更新总进度
                            task.progress = (progress_info['overall_progress'] / progress_info['total_params']) * 100 if progress_info['total_params'] > 0 else 0
                            
                            # 更新阶段性进度
                            task.stage = progress_info.get('stage', 'unknown')
                            task.stage_progress = progress_info.get('stage_progress', 0) * 100
                            
                            # 更新最佳分数
                            task.current_best_score = progress_info['best_score']
                            
                            # 更新用户友好的消息
                            stage_map = {'scanline': '1/2: 网格生成', 'clipping': '2/2: 边缘裁切'}
                            stage_name = stage_map.get(task.stage, '初始化')
                            task.message = f"阶段 {stage_name} ({task.stage_progress:.0f}%)"
                            
                            progress_updated = True
                except queue.Empty:
                    pass

                # 如果有进度更新，立即提交
                if progress_updated:
                    db.session.commit()

                # 处理结果队列
                try:
                    result_item = result_queue.get(timeout=0.1)
                    # result_item 现在已经是精简后的字典，直接使用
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
                    # 队列为空是正常情况，提交一次进度和数据
                    db.session.commit()
                    continue

            # 提交剩余的结果
            if items_to_commit:
                db.session.add_all(items_to_commit)
                db.session.commit()

            # 优化线程已结束，获取最终结果
            with tasks_lock:
                if tasks.get(task_id, {}).get('stop_requested', False):
                    raise TaskCancelledError("Task cancelled after final evaluation.")

            print(f"优化完成，结果已在过程中实时写入数据库。")

            # 从数据库中查询最佳结果来更新任务摘要
            task = OptimizationTask.query.get(task_id)
            best_db_result = task.results.order_by(db.desc(OptimizationResultItem.score)).first()

            if best_db_result:
                # 重新模拟布局以获取 best_metrics 和 best_layout
                best_params_dict = json.loads(best_db_result.params_json)

                # 重新计算原始多边形在WCS中的原点和角度
                min_x, min_y, _, _ = polygon_bounds(polygon)
                origin_wcs = (min_x, min_y)
                angle_wcs = 0.0  # 假设输入多边形不旋转

                # 重新执行 evaluate_single_params 来获取完整的 metrics 和 layout
                # 需要 ShapelyPolygon 对象
                polygon_ucs_np = wcs_to_ucs_np(np.array(polygon), origin, angle)
                shapely_polygon = ShapelyPolygon(polygon_ucs_np.tolist())
                eval_weights = opt_params.eval_weights  # 使用优化时的评估权重

                re_eval_result = evaluate_single_params(
                    (polygon_ucs, shapely_polygon, best_params_dict, eval_weights, origin_wcs, angle_wcs)
                )

                # 从 re_eval_result 中提取原始的 metrics 对象用于报告
                re_eval_metrics_obj = re_eval_result['metrics_obj']
                re_eval_layout_summary = re_eval_result['layout_summary']
 
                task.best_params_json = json.dumps(best_params_dict)
                task.final_report = generate_evaluation_report(re_eval_metrics_obj, f"Web API 优化结果 ({method})")
                # 可以在这里存储 re_eval_layout_summary 到 task 表的某个字段，如果需要的话

            task.status = 'completed'
            task.message = '优化完成'
            # task.optimization_time = result.optimization_time # 这个值无法直接从线程获得
            task.total_evaluated = task.results.count()

            db.session.commit()
            print("任务状态已更新为完成。")

        except TaskCancelledError as e:
            print(f"Task {task_id} cancelled: {e}")
            task = OptimizationTask.query.get(task_id)
            if task:
                task.status = 'cancelled'
                task.message = '任务已被用户取消'
                db.session.commit()
        except Exception as e:
            import traceback
            traceback.print_exc()
            task = OptimizationTask.query.get(task_id)
            if task:
                task.status = 'failed'
                task.message = str(e)
                db.session.commit()
        finally:
            # 清理内存中的任务标志
            with tasks_lock:
                if task_id in tasks:
                    del tasks[task_id]

@app.route('/api/optimize/start', methods=['POST'])
def start_optimization():
    """启动异步铺装优化"""
    try:
        data = request.get_json()
        if not data or 'polygon' not in data:
            return jsonify({'success': False, 'error': '缺少必需参数: polygon'}), 400

        # 如果前端没有提供 tile_preset，则使用默认值以提高容错性
        tile_preset = data.get('tile_preset', '300x600')
        print(f"[BACKEND] Using tile_preset: {tile_preset} (defaulted if not provided)")
        
        # 从前端接收到的数据单位是米，转换为厘米进行内部计算
        polygon_m = data['polygon']
        if not isinstance(polygon_m, list) or len(polygon_m) < 3:
            return jsonify({'success': False, 'error': '多边形至少需要3个顶点'}), 400
        
        polygon_cm = [[coord * 100 for coord in point] for point in polygon_m]
        
        # 计算原始坐标系信息
        min_x, min_y, _, _ = polygon_bounds(polygon_cm)
        origin = (min_x, min_y)
        angle = 0.0 # 假设输入多边形不旋转

        tile_preset = data['tile_preset']
        weight_preset = '平衡' # 硬编码为“平衡”，作为默认的综合得分计算依据
        method = data.get('method', 'grid')
        max_iterations = data.get('max_iterations', 100)
        
        # 获取优化预设和自定义参数
        optimization_preset = data.get('optimization_preset', '标准')
        custom_params = data.get('custom_params')

        weight_presets = get_weight_presets()

        # --- 砖块预设处理 (同时支持静态和自定义) ---
        # 1. 获取所有可用预设
        static_tile_presets = get_tile_presets()
        custom_tiles_query = CustomTilePreset.query.order_by(CustomTilePreset.created_at.desc()).all()
        custom_tile_presets = {
            f"custom_{preset.id}": {
                "name": preset.name,
                "width": preset.width,
                "height": preset.height
            }
            for preset in custom_tiles_query
        }
        all_tile_presets = {**static_tile_presets, **custom_tile_presets}

        # 2. 校验预设是否存在
        if tile_preset not in all_tile_presets:
            return jsonify({'success': False, 'error': f'未知的砖块预设: {tile_preset}'}), 400

        # 3. 获取砖块尺寸
        tile_info = all_tile_presets[tile_preset]
        tile_width_cm = tile_info['width']
        tile_height_cm = tile_info['height']
        
        # 4. 根据优化模式获取基础参数
        # 注意：我们传递一个虚拟的静态 'tile_preset' 来获取基础参数对象，
        # 然后用我们从数据库或静态配置中得到的真实尺寸覆盖它。
        dummy_static_preset = next(iter(static_tile_presets)) # 获取任意一个静态预设作为虚拟值

        # 4. 根据优化模式获取基础参数
        opt_params = get_optimization_params(
            preset_name=optimization_preset if optimization_preset != 'custom' else '标准',
            tile_preset=dummy_static_preset
        )
        logger.info(f"Using base optimization level: {optimization_preset}")

        # 5. 应用自定义参数
        if custom_params:
            for key, value in custom_params.items():
                if hasattr(opt_params, key):
                    setattr(opt_params, key, value)
            logger.info(f"Applied custom parameters: {custom_params}")

        # 6. 显式处理 clip_engine，使其可以独立于 custom_params 传递
        clip_engine = data.get('clip_engine')
        if clip_engine:
            opt_params.clip_engine = clip_engine
            logger.info(f"Overriding clip_engine with direct parameter: '{clip_engine}'")

        # 6. 覆盖真实的砖块尺寸、评估权重和砖缝设置
        opt_params.tile_width = tile_width_cm
        opt_params.tile_height = tile_height_cm
        opt_params.eval_weights = weight_presets[weight_preset]
        
        # 处理灵活的砖缝参数
        gap_mode = data.get('gap_mode', 'fixed')
        if gap_mode == 'range':
            opt_params.gap_min = data.get('gap_min', 0.5)
            opt_params.gap_max = data.get('gap_max', 2.0)
            logger.info(f"Using gap range: {opt_params.gap_min}cm to {opt_params.gap_max}cm")
        else: # fixed mode
            fixed_gap = data.get('gap', 1.0)
            opt_params.gap_min = fixed_gap
            opt_params.gap_max = fixed_gap
            logger.info(f"Using fixed gap: {fixed_gap}cm")

        logger.info(f"Using tile size (WxH cm): {tile_width_cm}x{tile_height_cm}")
        
        # 修正参数处理逻辑
        # 1. `method` 严格遵循用户的UI选择
        method = data.get('method', 'grid')
        
        # 2. `kwargs` 用于存放方法特定的参数
        kwargs = {}
        
        # 3. 如果方法是 'random'，则从预设中获取 `num_samples`
        if method == 'random':
            # 需要从 presets.py 中获取预设字典
            from tile_optimizer.tileopt.presets import SCENARIO_PRESETS
            preset_key = optimization_preset if optimization_preset != 'custom' else '标准'
            preset_values = SCENARIO_PRESETS.get(preset_key, {})
            # 如果用户选择了自定义模式，但方法是随机，则使用一个合理的默认值
            kwargs['num_samples'] = preset_values.get('num_samples', 2000)

        task_id = str(uuid.uuid4())
        
        # 新增：确保信号目录存在，并清理旧的信号文件
        signal_dir = os.path.join(app.instance_path, 'signals')
        os.makedirs(signal_dir, exist_ok=True)
        stop_signal_file = os.path.join(signal_dir, f"{task_id}.stop")
        if os.path.exists(stop_signal_file):
            os.remove(stop_signal_file)
            logger.info(f"Removed stale signal file for new task: {stop_signal_file}")

        # 1. 在数据库中创建任务
        new_task = OptimizationTask(
            id=task_id,
            message='任务已创建，等待启动',
            polygon_json=json.dumps(polygon_cm)
        )
        db.session.add(new_task)
        db.session.commit()

        # 2. 在内存中设置停止事件和标志
        with tasks_lock:
            tasks[task_id] = {
                'stop_requested': False,
                'stop_event': mp.Event() # 为每个任务创建一个独立的停止事件
            }
        
        thread = Thread(target=run_optimization_task, args=(task_id, polygon_cm, origin, angle, opt_params, method), kwargs=kwargs)
        thread.daemon = True
        thread.start()
        
        return jsonify({'success': True, 'task_id': task_id})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/optimize/status/<task_id>', methods=['GET'])
def get_optimization_status(task_id):
    """获取优化任务的状态"""
    task = OptimizationTask.query.get(task_id)
    if not task:
        return jsonify({'success': False, 'error': '未找到任务'}), 404
    
    # 为了与前端兼容，返回一个类似内存字典的结构
    task_data = task.to_dict()
    
    # 如果任务已完成，附带摘要信息
    if task.status == 'completed':
        task_data['result_summary'] = {
            'optimization_time': task.optimization_time,
            'total_evaluated': task.total_evaluated,
            'best_params': json.loads(task.best_params_json) if task.best_params_json else {},
        }

    return jsonify({'success': True, 'task': task_data})

@app.route('/api/optimize/result/<task_id>', methods=['GET'])
def get_optimization_result(task_id):
    """获取优化任务的结果摘要"""
    task = OptimizationTask.query.get(task_id)
    if not task:
        return jsonify({'success': False, 'error': '未找到任务'}), 404
    if task.status != 'completed':
        return jsonify({'success': False, 'error': '任务尚未完成', 'status': task.status}), 202
    
    # 从数据库中的最佳结果和报告构建一个与旧接口兼容的返回对象
    # 注意：这里不包含 layout，因为那需要重新计算，代价很高。
    # 前端应主要依赖 /results 接口获取数据。
    best_params = json.loads(task.best_params_json) if task.best_params_json else {}
    
    # 查找最佳结果对应的指标
    best_result_item = task.results.order_by(db.desc(OptimizationResultItem.score)).first()
    
    result_data = {
        'metrics': best_result_item.to_dict().get('metrics') if best_result_item else {},
        'parameters': best_params,
        'layout': {}, # 布局信息太大，不在此处返回
        'report': task.final_report,
        'optimization_time': task.optimization_time,
        'total_evaluated': task.total_evaluated,
        'all_results_count': task.results.count()
    }
    
    return jsonify({'success': True, 'data': result_data})

@app.route('/api/optimize/results/<task_id>', methods=['GET'])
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

        # 构建基础查询
        query = OptimizationResultItem.query.filter_by(task_id=task_id)

        # 动态排序
        # 定义可以直接排序的列
        direct_sort_columns = [
            'score', 'waste_ratio', 'full_tile_ratio', 'coverage_ratio',
            'complexity_score', 'efficiency_score', 'id', 'task_id'
        ]
        # 定义存储在 params_json 中，需要特殊处理的列
        json_sort_columns = [
            'angle', 'offset_x', 'offset_y', 'gap', 'tile_width', 'tile_height', 'tile_gap'
        ]

        print(f"DEBUG: Received sort_by: {sort_by}, order: {order}")
        
        if sort_by in direct_sort_columns:
            sort_column = getattr(OptimizationResultItem, sort_by)
            print(f"DEBUG: Sorting by direct column: {sort_by}")
        elif sort_by in json_sort_columns:
            # 对于 JSON 字段，使用 SQLAlchemy 的 JSON 操作符进行排序，并转换为浮点数进行数值排序
            # 增加一个检查，确保 JSON 字段存在且可转换为浮点数
            sort_column = db.cast(
                db.func.json_extract(OptimizationResultItem.params_json, f'$.{sort_by}'),
                db.Float
            )
            print(f"DEBUG: Sorting by JSON column: {sort_by}")
        else:
            print(f"DEBUG: Invalid sort_by key: {sort_by}")
            return jsonify({'success': False, 'error': f'无效的排序键: {sort_by}'}), 400
        
        if order == 'ascend':
            query = query.order_by(db.asc(sort_column))
            print(f"DEBUG: Order: ASC")
        else:
            query = query.order_by(db.desc(sort_column))
            print(f"DEBUG: Order: DESC")
        
        # 打印最终的SQL查询（仅用于调试，生产环境不建议）
        # print(f"DEBUG: SQL Query: {query.statement.compile(dialect=db.engine.dialect)}")

        # 执行分页查询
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
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'获取结果时发生服务器内部错误: {str(e)}'}), 500


@app.route('/api/optimize/stop/<task_id>', methods=['POST'])
def stop_optimization(task_id):
    """请求停止一个正在运行的优化任务"""
    # 1. 从数据库获取任务状态，数据库是唯一可信源
    db_task = OptimizationTask.query.get(task_id)

    if not db_task:
        return jsonify({'success': False, 'error': '未找到任务'}), 404

    # 2. 检查任务是否处于可取消状态
    if db_task.status not in ['running', 'pending']:
        return jsonify({
            'success': False,
            'error': f'任务当前状态为 {db_task.status}，无法取消'
        }), 400

    # 3. 在内存中设置停止标志和事件
    with tasks_lock:
        if task_id in tasks:
            # 快乐路径：任务在内存中，直接设置事件
            tasks[task_id]['stop_requested'] = True
            if tasks[task_id].get('stop_event'):
                tasks[task_id]['stop_event'].set() # 触发事件
            logger.info(f"Stop event set in memory for task {task_id}.")
        else:
            # 恢复路径：任务不在内存中（可能服务已重启），创建信号文件
            logger.warning(f"Task {task_id} not in memory. Creating stop signal file.")
            signal_dir = os.path.join(app.instance_path, 'signals')
            os.makedirs(signal_dir, exist_ok=True)
            stop_signal_file = os.path.join(signal_dir, f"{task_id}.stop")
            with open(stop_signal_file, 'w') as f:
                f.write('stop')
            logger.info(f"Stop signal file created: {stop_signal_file}")

    # 4. 更新数据库中的状态，以便UI可以立即反映“正在取消”
    db_task.status = 'cancelling'
    db_task.message = '正在取消任务...'
    db.session.commit()
    
    print(f"Task {task_id} cancellation requested and status updated in DB.")
    
    return jsonify({'success': True, 'message': '任务取消请求已发送'})

@app.route('/api/autocad/versions', methods=['GET'])
def get_autocad_versions():
    """获取系统中所有可用的AutoCAD版本"""
    try:
        conn = get_acad_conn()
        versions = conn.get_versions()
        return jsonify({
            'success': True,
            'versions': versions
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'获取AutoCAD版本列表失败: {str(e)}'
        }), 500

def _get_full_autocad_status() -> Dict[str, Any]:
    """Helper to get a comprehensive, flat status dictionary."""
    conn = get_acad_conn()
    is_connected = conn.is_connected()
    if not is_connected:
        return {
            'success': True, 'connected': False, 'message': '未连接到AutoCAD',
            'prog_id': None, 'documents': [], 'active_document': None
        }
    docs_result = conn.get_documents()
    if docs_result.get('success'):
        active_doc = docs_result.get('active_document')
        status_message = f"已连接到 {conn._current_prog_id}。活动文档: {active_doc['name'] if active_doc else '无'}"
        return {
            'success': True, 'connected': True, 'message': status_message,
            'prog_id': conn._current_prog_id, 'documents': docs_result.get('documents', []),
            'active_document': active_doc
        }
    else:
        status_message = f"已连接到 {conn._current_prog_id}，但获取文档列表失败。"
        return {
            'success': False, 'connected': True, 'message': status_message,
            'prog_id': conn._current_prog_id, 'documents': [], 'active_document': None,
            'error': docs_result.get('error', '未知错误'), 'details': docs_result.get('details')
        }

@app.route('/api/autocad/connect', methods=['POST'])
def connect_to_autocad():
    """连接到指定的AutoCAD版本"""
    try:
        data = request.get_json() or {}
        prog_id = data.get('prog_id')
        conn = get_acad_conn()
        success = conn.connect(prog_id=prog_id)
        if success:
            status_data = _get_full_autocad_status()
            return jsonify({
                'success': True,
                'message': f"成功连接到 {conn._current_prog_id}",
                'status': status_data
            })
        else:
            return jsonify({
                'success': False, 'message': '连接失败，请确保AutoCAD正在运行或已安装指定版本',
                'status': {
                    'success': False, 'connected': False, 'message': '连接失败',
                    'documents': [], 'active_document': None
                }
            }), 400
    except Exception as e:
        return jsonify({
            'success': False, 'message': f'连接AutoCAD时发生异常: {str(e)}',
            'status': {
                 'success': False, 'connected': False, 'message': f'连接时发生异常: {str(e)}',
                 'documents': [], 'active_document': None
            }
        }), 500

@app.route('/api/autocad/status', methods=['GET'])
def get_autocad_status():
    """获取AutoCAD连接状态"""
    try:
        status_data = _get_full_autocad_status()
        return jsonify(status_data)
    except Exception as e:
        print(f"[API ERROR] Failed to get AutoCAD status: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False, 'connected': False,
            'message': '获取AutoCAD状态时发生服务器内部错误',
            'error': str(e)
        }), 500

@app.route('/api/autocad/documents', methods=['GET'])
def get_autocad_documents():
    """获取当前AutoCAD实例中所有打开的文档列表"""
    try:
        conn = get_acad_conn()
        docs_info = conn.get_documents()
        return jsonify(docs_info)
    except Exception as e:
        print(f"[API ERROR] Failed to get AutoCAD documents: {e}")
        return jsonify({
            'success': False,
            'error': f'获取AutoCAD文档列表时发生服务器内部错误: {str(e)}'
        }), 500

@app.route('/api/autocad/documents/set_active', methods=['POST'])
def set_active_autocad_document():
    """设置AutoCAD中的活动文档"""
    try:
        data = request.get_json()
        if not data or 'doc_name' not in data:
            return jsonify({'success': False, 'error': '请求体中缺少 doc_name'}), 400
        doc_name = data['doc_name']
        conn = get_acad_conn()
        result = conn.set_active_document(doc_name)
        if result.get('success'):
            status_data = _get_full_autocad_status()
            return jsonify({
                'success': True,
                'message': f'文档 "{doc_name}" 已成功激活',
                'status': status_data
            })
        else:
            status_data = _get_full_autocad_status()
            return jsonify({
                'success': False,
                'error': result.get('error', '设置活动文档失败'),
                'status': status_data
            }), 400
    except Exception as e:
        print(f"[API ERROR] Failed to set active AutoCAD document: {e}")
        return jsonify({
            'success': False,
            'error': f'设置活动文档时发生服务器内部错误: {str(e)}'
        }), 500

@app.route('/api/autocad/get_selection', methods=['POST'])
def get_autocad_selection():
    """从AutoCAD获取选中的几何体区域"""
    try:
        conn = get_acad_conn()
        if not conn.is_connected():
            return jsonify({'success': False, 'error': 'AutoCAD未连接'}), 400
        data = request.get_json() or {}
        max_angle_deg = float(data.get('max_angle_deg', 10.0))
        max_length = float(data.get('max_length', 100.0))
        # 新增：可选几何返回模式（"tessellated" | "bulge"），默认与旧逻辑保持一致
        geometry_mode = data.get('geometry_mode', 'tessellated')
        selection_result = conn.get_active_selection()
        if not selection_result.get('success'):
            return jsonify({
                'success': False, 'error': selection_result.get('error', '获取选中对象失败'),
                'details': selection_result.get('details')
            }), 400
        selection_list = selection_result.get('data', [])
        if not selection_list:
            message = selection_result.get('message', '没有在AutoCAD中选择任何支持的几何体')
            return jsonify({'success': False, 'error': message, 'details': selection_result}), 400
        selected_obj = selection_list[0]
        object_id = selected_obj.get('object_id')
        if not object_id:
             return jsonify({'success': False, 'error': '选择的对象无效或没有ObjectID'}), 400
        # 根据几何返回模式分支
        if geometry_mode == 'bulge':
            # 直接从AutoCAD获取多段线顶点与bulge数据
            bulge_result = conn.get_polyline_bulge_data(object_id=object_id)
            if not bulge_result.get('success'):
                return jsonify({
                    'success': False,
                    'error': bulge_result.get('error', '无法获取多段线的顶点与弧信息'),
                    'details': bulge_result.get('details')
                }), 400

            poly_data = bulge_result.get('data', {})
            vertices = poly_data.get('vertices')
            bulges = poly_data.get('bulges')
            is_closed = poly_data.get('closed') or poly_data.get('is_closed')

            if not vertices:
                 return jsonify({'success': False, 'error': '获取到的多段线顶点为空'}), 400

            selected_obj['vertex_count'] = len(vertices)
            selected_obj['geometry_mode'] = 'bulge'

            return jsonify({
                'success': True,
                'data': {
                    'polyline': {
                        'vertices': vertices,
                        'bulges': bulges,
                        'is_closed': bool(is_closed),
                    },
                    'info': selected_obj
                }
            })
        else:
            # 默认：保留原有的三角剖分/折线化返回
            coords_result = conn.tessellate_object(
                object_id=object_id, max_angle_deg=max_angle_deg, max_length=max_length
            )
            if not coords_result.get('success'):
                return jsonify({
                    'success': False, 'error': coords_result.get('error', '无法获取选中几何体的顶点'),
                    'details': coords_result.get('details')
                }), 400
            tessellation_data = coords_result.get('data', {})
            coordinates = tessellation_data.get('vertices')
            stats = tessellation_data.get('stats')
            if not coordinates:
                 return jsonify({'success': False, 'error': '获取到的顶点为空'}), 400
            selected_obj['vertex_count'] = len(coordinates)
            selected_obj['geometry_mode'] = 'tessellated'
            if stats:
                selected_obj['tessellation_stats'] = stats
            return jsonify({
                'success': True,
                'data': {
                    'polygon': coordinates,
                    'info': selected_obj
                }
            })
    except Exception as e:
        print(f"[API ERROR] Failed to get selection: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': f'获取选中区域时发生服务器内部错误: {str(e)}'
        }), 500

@app.route('/api/autocad/draw_layout', methods=['POST'])
def draw_layout_in_cad():
    """根据单个结果项的ID，即时生成其布局并回写到AutoCAD。"""
    import numpy as np
    try:
        data = request.get_json()
        item_id = data.get('result_item_id')
        print(f"[DEBUG] draw_layout_in_cad: Received result_item_id: {item_id}")
        if not item_id:
            return jsonify({'success': False, 'error': '请求中缺少 result_item_id'}), 400

        # 1. 检查AutoCAD连接状态
        conn = get_acad_conn()
        is_connected = conn.is_connected()
        print(f"[DEBUG] draw_layout_in_cad: AutoCAD connected status: {is_connected}")
        if not is_connected:
            return jsonify({'success': False, 'error': 'AutoCAD未连接，请先连接'}), 400

        # 2. 从数据库获取数据
        item = OptimizationResultItem.query.get(item_id)
        if not item:
            return jsonify({'success': False, 'error': '未找到指定的结果项'}), 404
        
        task = item.task
        polygon_cm = json.loads(task.polygon_json)
        params = json.loads(item.params_json)
        
        # 3. 即时重新生成布局
        min_x, min_y, _, _ = polygon_bounds(polygon_cm)
        origin = (min_x, min_y)
        angle = 0.0
        polygon_ucs = wcs_to_ucs_np(np.array(polygon_cm), origin, angle).tolist()
        shapely_polygon = ShapelyPolygon(polygon_ucs)
        # 直接调用 simulate_layout 来获取完整的 TileLayout 对象
        layout = simulate_layout(polygon_ucs, params, shapely_polygon, origin=origin, angle_wcs=angle)

        # 4. 调用CADInterface执行绘制
        # 使用全局连接器实例来初始化高级接口，以复用连接
        cad_api = CADInterface(acad_conn=conn)

        if cad_api.create_new_document():
            if cad_api.draw_layout(layout, polygon_ucs):
                return jsonify({'success': True, 'message': '布局已成功绘制到AutoCAD的新文档中'})
            else:
                return jsonify({'success': False, 'error': '在AutoCAD中绘制布局失败'}), 500
        else:
            return jsonify({'success': False, 'error': '无法在AutoCAD中创建新文档'}), 500

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'回写到AutoCAD时发生服务器内部错误: {str(e)}'}), 500

@app.route('/api/export/dxf', methods=['POST'])
def export_to_dxf():
    """
    根据单个结果项的ID，即时生成其布局并导出为DXF文件。
    使用 after_this_request 确保在文件发送完成后再清理临时文件。
    """
    import numpy as np
    
    temp_file_path = None
    try:
        data = request.get_json()
        item_id = data.get('result_item_id')
        if not item_id:
            return jsonify({'success': False, 'error': '请求中缺少 result_item_id'}), 400

        # 1. 从数据库获取所需数据
        item = OptimizationResultItem.query.get(item_id)
        if not item:
            return jsonify({'success': False, 'error': '未找到指定的结果项'}), 404
        
        task = item.task
        polygon_cm = json.loads(task.polygon_json)
        params = json.loads(item.params_json)
        
        # 2. 即时重新生成布局
        min_x, min_y, _, _ = polygon_bounds(polygon_cm)
        origin = (min_x, min_y)
        angle = 0.0
        polygon_ucs = wcs_to_ucs_np(np.array(polygon_cm), origin, angle).tolist()
        shapely_polygon = ShapelyPolygon(polygon_ucs)
        layout = simulate_layout(polygon_ucs, params, shapely_polygon, origin=origin, angle_wcs=angle)

        # 3. 使用安全的 NamedTemporaryFile 创建临时文件
        # delete=False 确保在 with 语句块结束后文件不会被自动删除
        with tempfile.NamedTemporaryFile(suffix=".dxf", delete=False) as temp_f:
            temp_file_path = temp_f.name
        
        logger.debug(f"Attempting to export DXF to temporary file: {temp_file_path}")

        # 4. 使用独立的导出函数生成DXF文件
        if cad_interface_module.export_layout_to_dxf(layout, polygon_ucs, temp_file_path):
            
            # 5. 注册一个在请求结束后执行的清理函数
            @after_this_request
            def cleanup(response):
                try:
                    if temp_file_path and os.path.exists(temp_file_path):
                        os.remove(temp_file_path)
                        logger.info(f"Successfully removed temporary DXF file: {temp_file_path}")
                except OSError as e:
                    logger.error(f"Error removing temporary DXF file {temp_file_path}: {e}")
                return response

            # 6. 发送文件
            logger.info(f"Sending DXF file {temp_file_path} to client.")
            return send_file(
                temp_file_path,
                mimetype='application/vnd.dxf',
                as_attachment=True,
                download_name=f"layout_result_{item_id}.dxf"
            )
        else:
            logger.error(f"Failed to generate DXF file at {temp_file_path}")
            # 如果生成失败，也要清理临时文件
            if temp_file_path and os.path.exists(temp_file_path):
                os.remove(temp_file_path)
            return jsonify({'success': False, 'error': '在服务器端生成DXF文件失败'}), 500

    except Exception as e:
        # 如果在文件发送前发生异常，也需要确保清理临时文件
        if temp_file_path and os.path.exists(temp_file_path):
            os.remove(temp_file_path)
            logger.warning(f"Removed temporary file {temp_file_path} due to an exception.")
        
        import traceback
        traceback.print_exc()
        logger.error(f"An exception occurred during DXF export: {e}", exc_info=True)
        return jsonify({'success': False, 'error': f'导出DXF文件时发生服务器内部错误: {str(e)}'}), 500


@app.route('/api/tasks', methods=['GET'])
def get_tasks():
    """获取所有优化任务的列表，按创建时间降序排列"""
    try:
        # 查询所有任务，按创建时间降序排列
        tasks = OptimizationTask.query.order_by(OptimizationTask.created_at.desc()).all()
        
        task_list = []
        for task in tasks:
            # 获取该任务的结果数量
            result_count = task.results.count()
            
            # 获取最佳得分（如果有结果的话）
            best_score = 0.0
            if result_count > 0:
                best_result = task.results.order_by(OptimizationResultItem.score.desc()).first()
                best_score = best_result.score if best_result else 0.0
            
            task_info = {
                'id': task.id,
                'created_at': task.created_at.isoformat() + 'Z',  # 添加Z表示UTC时间
                'status': task.status,
                'result_count': result_count,
                'best_score': round(best_score, 3),  # 保留3位小数
                'message': task.message or ''
            }
            task_list.append(task_info)
        
        return jsonify({
            'success': True,
            'tasks': task_list
        })
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'获取任务列表时发生错误: {str(e)}'}), 500


@app.route('/api/task/<task_id>', methods=['DELETE'])
def delete_task(task_id):
    """删除一个指定的优化任务及其所有关联的结果项"""
    try:
        # 查找任务
        task = OptimizationTask.query.get(task_id)
        if not task:
            return jsonify({
                'success': False,
                'error': '未找到指定的任务'
            }), 404
        
        # 检查任务是否正在运行
        if task.status == 'running':
            return jsonify({
                'success': False,
                'error': '无法删除正在运行的任务，请先停止任务'
            }), 400
        
        # 删除任务（会自动级联删除关联的结果项，因为设置了 cascade="all, delete-orphan"）
        db.session.delete(task)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '任务及其关联的结果已成功删除'
        })
    
    except Exception as e:
        db.session.rollback()
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'删除任务时发生错误: {str(e)}'}), 500


@app.route('/api/result/layout', methods=['POST'])
def get_result_layout():
    """根据单条结果的ID，即时生成并返回其详细布局"""
    import numpy as np
    try:
        data = request.get_json()
        item_id = data.get('item_id')
        if not item_id:
            return jsonify({'success': False, 'error': '缺少 item_id'}), 400

        # 1. 获取结果项及其关联的任务
        item = OptimizationResultItem.query.get(item_id)
        if not item:
            return jsonify({'success': False, 'error': '未找到结果项'}), 404
        
        task = item.task
        
        # 2. 加载所需数据
        polygon = json.loads(task.polygon_json)
        params = json.loads(item.params_json)
        print(f"[DEBUG] get_result_layout: Received item_id: {item_id}")
        print(f"[DEBUG] get_result_layout: Loaded params: {params}")

        # 2.1. 允许在重新生成布局时覆盖裁切引擎
        # 这对于调试和比较不同引擎对同一结果的影响非常有用
        requested_engine = data.get('clip_engine')
        if requested_engine:
            params['clip_engine'] = requested_engine
            print(f"[DEBUG] get_result_layout: Overriding clip_engine to '{requested_engine}' for re-generation.")

        # 3. 调用核心函数重新生成布局
        min_x, min_y, _, _ = polygon_bounds(polygon)
        origin = (min_x, min_y)
        angle = 0.0
        polygon_ucs = wcs_to_ucs_np(np.array(polygon), origin, angle).tolist()
        shapely_polygon = ShapelyPolygon(polygon_ucs)

        print("[DEBUG] get_result_layout: Calling simulate_layout...")
        # 直接调用 simulate_layout 来获取完整的 TileLayout 对象
        layout = simulate_layout(polygon_ucs, params, shapely_polygon, origin=origin, angle_wcs=angle)
        print(f"[DEBUG] get_result_layout: simulate_layout returned. Layout has {layout.get_total_tiles()} tiles.")

        # 4. 序列化并返回布局数据
        layout_dict = layout.to_full_dict()
        print("[DEBUG] get_result_layout: Layout successfully serialized to dict.")

        return jsonify({'success': True, 'layout': layout_dict})

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'生成布局时发生服务器内部错误: {str(e)}'}), 500


@app.cli.command('init-db')
def init_db_command():
    """创建数据库表"""
    with app.app_context():
        db.create_all()
    print('Initialized the database.')

if __name__ == '__main__':
    # 在应用启动时，确保所有数据库表都已创建
    with app.app_context():
        db.create_all()
        print("Database tables checked/created.")

    print("砖块铺装优化系统 Web API 服务器启动中...")
    print(f"上传目录: {UPLOAD_FOLDER}")
    print("API 接口:")
    print("  GET  /api/health          - 健康检查")
    print("  GET  /api/presets         - 获取预设参数")
    print("  POST /api/optimize/start  - 启动优化")
    print("  POST /api/optimize/stop/<id>  - 停止优化")
    print("  GET /api/optimize/status/<id> - 获取优化状态")
    print("  GET /api/optimize/result/<id> - 获取优化结果（摘要）")
    print("  GET /api/optimize/results/<id> - 获取全量分页结果")
    print("  GET  /api/tasks           - 获取所有任务列表")
    print("  DELETE /api/task/<id>     - 删除指定任务")
    print("  POST /api/export/dxf        - 导出结果为DXF文件")
    print("  GET  /api/autocad/versions - 获取AutoCAD版本列表")
    print("  POST /api/autocad/connect - 连接到指定AutoCAD版本")
    print("  GET  /api/autocad/status  - 获取AutoCAD状态")
    print("  POST /api/autocad/get_selection - 获取AutoCAD选中区域")
    print("\n服务器地址: http://localhost:5001")
    
    app.run(host='0.0.0.0', port=5001, debug=True)
