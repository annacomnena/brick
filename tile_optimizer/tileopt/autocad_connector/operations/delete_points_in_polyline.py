# -*- coding: utf-8 -*-
"""
Operation: Delete all AcDbPoint objects inside a given closed polyline.
"""
import pythoncom
import math
import win32com.client
from .. import utils
from ..utils import _unwrap_com_error

def execute(pline_vertices: list, coord_mode: str, point_layer: str, prog_id: str) -> dict:
    """
    删除给定闭合多段线边界内的所有AcDbPoint对象。
    遵循“按需创建，用后即弃”的COM管理模式，并内联了UCS获取逻辑。

    Args:
        pline_vertices (list): 边界多段线的顶点。
        coord_mode (str): 顶点的坐标系 ("WCS" 或 "UCS")。
        point_layer (str): 如果指定，则仅删除此图层上的点。
        prog_id (str): 要连接的特定AutoCAD版本的ProgID。

    Returns:
        dict: 包含操作结果的字典。
    """
    pythoncom.CoInitialize()
    try:
        try:
            acad_app = win32com.client.GetActiveObject(prog_id)
        except pythoncom.com_error as e:
            return {'success': False, 'error': f'无法获取 {prog_id} 的活动对象', 'details': _unwrap_com_error(e)}

        doc = acad_app.ActiveDocument
        if not doc:
            return {'success': False, 'error': '没有活动文档'}
            
        ms = doc.ModelSpace

        # 创建点的静态列表，以避免在实时集合上删除时出现问题
        point_entities = [ent for ent in ms if getattr(ent, "ObjectName", "") == "AcDbPoint"]
        if not point_entities:
            return {'success': True, 'deleted_count': 0, 'message': '在模型空间中没有找到点对象'}

        verts_xy = [(v[0], v[1]) for v in pline_vertices]
        if not verts_xy:
            return {'success': False, 'error': '提供的多段线顶点无效'}

        # 如果需要，处理UCS坐标转换
        if coord_mode.upper() == "UCS":
            try:
                # 内联获取UCS的逻辑
                vp = doc.ActiveViewport
                origin = vp.GetUCSOrigin()
                x_axis = vp.GetUCSXAxis()
                y_axis = vp.GetUCSYAxis()
                ux_len = math.sqrt(sum(t * t for t in x_axis)) or 1.0
                uy_len = math.sqrt(sum(t * t for t in y_axis)) or 1.0
            except Exception:
                print("[DEL POINTS WARN] 无法从视口获取UCS，将回退到WCS。")
                coord_mode = "WCS"

        deleted_count = 0
        failed_deletions = []
        for ent in point_entities:
            try:
                # Layer filtering
                if point_layer and getattr(ent, "Layer", "").lower() != point_layer.lower():
                    continue

                # Get point coordinates and transform if in UCS mode
                x, y, z = ent.Coordinates
                if coord_mode.upper() == "UCS" and 'origin' in locals():
                    rel = (x - origin[0], y - origin[1], z - origin[2])
                    px = (rel[0] * x_axis[0] + rel[1] * x_axis[1] + rel[2] * x_axis[2]) / ux_len
                    py = (rel[0] * y_axis[0] + rel[1] * y_axis[1] + rel[2] * y_axis[2]) / uy_len
                else:
                    px, py = x, y

                # Check if the point is inside the polygon and delete
                if utils.is_point_in_polygon(px, py, verts_xy):
                    ent.Delete()
                    deleted_count += 1
            except Exception as e:
                handle = getattr(ent, 'Handle', 'N/A')
                failed_deletions.append({'handle': handle, 'error': str(e)})
                continue
        
        if failed_deletions:
            return {'success': False, 'error': '部分点删除失败', 'deleted_count': deleted_count, 'failures': failed_deletions}
                
        return {'success': True, 'deleted_count': deleted_count}
    except pythoncom.com_error as e:
        error_info = _unwrap_com_error(e)
        print(f"删除点时发生COM错误: {error_info['message']}")
        return {'success': False, 'error': '删除点时发生COM错误', 'details': error_info}
    except Exception as e:
        print(f"删除点时发生未知错误: {e}")
        return {'success': False, 'error': f'删除点时发生未知错误: {str(e)}'}
    finally:
        pythoncom.CoUninitialize()