from flask import Blueprint, jsonify, request
import logging
from typing import Dict, Any

from tile_optimizer.web_api.services.autocad_service import get_acad_conn
from tile_optimizer.web_api.utils.tessellation import _resolve_tessellation_params, tessellate_polyline_from_bulge
from tile_optimizer.web_api.models import OptimizationResultItem
from tile_optimizer.web_api import db
from tile_optimizer.tileopt.geometry_utils import polygon_bounds, wcs_to_ucs_np
from tile_optimizer.tileopt.tiling_algorithms import simulate_layout
from tile_optimizer.tileopt.cad_interface import CADInterface
from tile_optimizer.tileopt import cad_interface as cad_interface_module
from shapely.geometry import Polygon as ShapelyPolygon
import numpy as np
import json

autocad_bp = Blueprint('autocad', __name__, url_prefix='/api/autocad')
logger = logging.getLogger(__name__)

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

@autocad_bp.route('/versions', methods=['GET'])
def get_autocad_versions():
    """获取系统中所有可用的AutoCAD版本"""
    try:
        conn = get_acad_conn()
        versions = conn.get_versions()
        return jsonify({'success': True, 'versions': versions})
    except Exception as e:
        logger.error(f'获取AutoCAD版本列表失败: {str(e)}', exc_info=True)
        return jsonify({'success': False, 'error': f'获取AutoCAD版本列表失败: {str(e)}'}), 500

@autocad_bp.route('/connect', methods=['POST'])
def connect_to_autocad():
    """连接到指定的AutoCAD版本"""
    try:
        data = request.get_json() or {}
        prog_id = data.get('prog_id')
        conn = get_acad_conn()
        success = conn.connect(prog_id=prog_id)
        status_data = _get_full_autocad_status()
        if success:
            return jsonify({
                'success': True,
                'message': f"成功连接到 {conn._current_prog_id}",
                'status': status_data
            })
        else:
            return jsonify({
                'success': False, 'message': '连接失败，请确保AutoCAD正在运行或已安装指定版本',
                'status': status_data
            }), 400
    except Exception as e:
        logger.error(f'连接AutoCAD时发生异常: {str(e)}', exc_info=True)
        return jsonify({
            'success': False, 'message': f'连接AutoCAD时发生异常: {str(e)}',
            'status': _get_full_autocad_status()
        }), 500

@autocad_bp.route('/status', methods=['GET'])
def get_autocad_status():
    """获取AutoCAD连接状态"""
    try:
        return jsonify(_get_full_autocad_status())
    except Exception as e:
        logger.error(f"获取AutoCAD状态时发生服务器内部错误: {e}", exc_info=True)
        return jsonify({
            'success': False, 'connected': False,
            'message': '获取AutoCAD状态时发生服务器内部错误',
            'error': str(e)
        }), 500

@autocad_bp.route('/documents', methods=['GET'])
def get_autocad_documents():
    """获取当前AutoCAD实例中所有打开的文档列表"""
    try:
        conn = get_acad_conn()
        docs_info = conn.get_documents()
        return jsonify(docs_info)
    except Exception as e:
        logger.error(f'获取AutoCAD文档列表时发生服务器内部错误: {str(e)}', exc_info=True)
        return jsonify({'success': False, 'error': f'获取AutoCAD文档列表时发生服务器内部错误: {str(e)}'}), 500

@autocad_bp.route('/documents/set_active', methods=['POST'])
def set_active_autocad_document():
    """设置AutoCAD中的活动文档"""
    try:
        data = request.get_json()
        if not data or 'doc_name' not in data:
            return jsonify({'success': False, 'error': '请求体中缺少 doc_name'}), 400
        doc_name = data['doc_name']
        conn = get_acad_conn()
        result = conn.set_active_document(doc_name)
        status_data = _get_full_autocad_status()
        if result.get('success'):
            return jsonify({
                'success': True,
                'message': f'文档 "{doc_name}" 已成功激活',
                'status': status_data
            })
        else:
            return jsonify({
                'success': False,
                'error': result.get('error', '设置活动文档失败'),
                'status': status_data
            }), 400
    except Exception as e:
        logger.error(f'设置活动文档时发生服务器内部错误: {str(e)}', exc_info=True)
        return jsonify({'success': False, 'error': f'设置活动文档时发生服务器内部错误: {str(e)}'}), 500

@autocad_bp.route('/get_selection', methods=['POST'])
def get_autocad_selection():
    """从AutoCAD获取选中的几何体区域"""
    try:
        conn = get_acad_conn()
        if not conn.is_connected():
            return jsonify({'success': False, 'error': 'AutoCAD未连接'}), 400
        data = request.get_json() or {}
        
        geometry_mode = data.get('geometry_mode', 'tessellated')
        tess_cfg = data.get('tessellation') or {}
        
        selection_result = conn.get_active_selection()
        if not selection_result.get('success'):
            return jsonify(selection_result), 400
        
        selection_list = selection_result.get('data', [])
        if not selection_list:
            return jsonify({'success': False, 'error': '没有在AutoCAD中选择任何支持的几何体'}), 400
            
        selected_obj = selection_list[0]
        object_id = selected_obj.get('object_id')
        if not object_id:
             return jsonify({'success': False, 'error': '选择的对象无效或没有ObjectID'}), 400

        if geometry_mode == 'bulge':
            bulge_result = conn.get_polyline_bulge_data(object_id=object_id)
            if not bulge_result.get('success'):
                return jsonify(bulge_result), 400

            poly_data = bulge_result.get('data', {})
            vertices = poly_data.get('vertices')
            if not vertices:
                 return jsonify({'success': False, 'error': '获取到的多段线顶点为空'}), 400

            selected_obj['vertex_count'] = len(vertices)
            selected_obj['geometry_mode'] = 'bulge'

            response_data = {
                'polyline': poly_data,
                'info': selected_obj
            }
            
            if data.get('preview_tessellate'):
                resolved_angle_deg, resolved_max_len = _resolve_tessellation_params(
                    tess_cfg, fallback_angle=1.0, fallback_length=2.0
                )
                preview_points, stats = tessellate_polyline_from_bulge(
                    vertices, poly_data.get('bulges'), bool(poly_data.get('closed')), resolved_angle_deg, resolved_max_len
                )
                response_data['preview_polygon'] = preview_points
                selected_obj['tessellation_stats'] = stats
                selected_obj['preview_tessellated'] = True
            
            return jsonify({'success': True, 'data': response_data})
        else:
            max_angle_deg, max_length = _resolve_tessellation_params(tess_cfg, fallback_angle=1.0, fallback_length=2.0)
            coords_result = conn.tessellate_object(
                object_id=object_id, max_angle_deg=max_angle_deg, max_length=max_length
            )
            if not coords_result.get('success'):
                return jsonify(coords_result), 400
            
            tessellation_data = coords_result.get('data', {})
            coordinates = tessellation_data.get('vertices')
            if not coordinates:
                 return jsonify({'success': False, 'error': '获取到的顶点为空'}), 400
                 
            selected_obj['vertex_count'] = len(coordinates)
            selected_obj['geometry_mode'] = 'tessellated'
            if tessellation_data.get('stats'):
                selected_obj['tessellation_stats'] = tessellation_data.get('stats')
                
            return jsonify({
                'success': True,
                'data': {
                    'polygon': coordinates,
                    'info': selected_obj
                }
            })
    except Exception as e:
        logger.error(f'获取选中区域时发生服务器内部错误: {str(e)}', exc_info=True)
        return jsonify({'success': False, 'error': f'获取选中区域时发生服务器内部错误: {str(e)}'}), 500

@autocad_bp.route('/draw_layout', methods=['POST'])
def draw_layout_in_cad():
    """根据单个结果项的ID，即时生成其布局并回写到AutoCAD。"""
    try:
        data = request.get_json()
        item_id = data.get('result_item_id')
        if not item_id:
            return jsonify({'success': False, 'error': '请求中缺少 result_item_id'}), 400

        conn = get_acad_conn()
        if not conn.is_connected():
            return jsonify({'success': False, 'error': 'AutoCAD未连接，请先连接'}), 400

        item = OptimizationResultItem.query.get(item_id)
        if not item:
            return jsonify({'success': False, 'error': '未找到指定的结果项'}), 404
        
        task = item.task
        polygon_cm = json.loads(task.polygon_json)
        params = json.loads(item.params_json)
        
        min_x, min_y, _, _ = polygon_bounds(polygon_cm)
        origin = (min_x, min_y)
        angle = 0.0
        polygon_ucs = wcs_to_ucs_np(np.array(polygon_cm), origin, angle).tolist()
        shapely_polygon = ShapelyPolygon(polygon_ucs)
        layout = simulate_layout(polygon_ucs, params, shapely_polygon, origin=origin, angle_wcs=angle)

        cad_api = CADInterface(acad_conn=conn)

        if cad_api.create_new_document():
            if cad_api.draw_layout(layout, polygon_ucs):
                return jsonify({'success': True, 'message': '布局已成功绘制到AutoCAD的新文档中'})
            else:
                return jsonify({'success': False, 'error': '在AutoCAD中绘制布局失败'}), 500
        else:
            return jsonify({'success': False, 'error': '无法在AutoCAD中创建新文档'}), 500

    except Exception as e:
        logger.error(f'回写到AutoCAD时发生服务器内部错误: {str(e)}', exc_info=True)
        return jsonify({'success': False, 'error': f'回写到AutoCAD时发生服务器内部错误: {str(e)}'}), 500