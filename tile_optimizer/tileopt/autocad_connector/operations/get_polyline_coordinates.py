# -*- coding: utf-8 -*-
"""
Operation: Get the coordinates of a polyline by its ObjectID
"""
import pythoncom
from ..utils import _unwrap_com_error

def execute(object_id: int, prog_id: str) -> dict:
    """
    通过ObjectID检索特定多段线的顶点坐标。
    遵循“按需创建，用后即弃”的COM管理模式。

    Args:
        object_id (int): 多段线实体的ObjectID。
        prog_id (str): 要连接的特定AutoCAD版本的ProgID。

    Returns:
        dict: 包含操作结果的字典。
    """
    pythoncom.CoInitialize()
    try:
        import win32com.client
        try:
            acad_app = win32com.client.GetActiveObject(prog_id)
        except pythoncom.com_error as e:
            return {'success': False, 'error': f'无法获取 {prog_id} 的活动对象', 'details': _unwrap_com_error(e)}

        doc = acad_app.ActiveDocument
        if not doc:
            return {'success': False, 'error': '没有活动文档'}

        obj = doc.ObjectIDToObject(object_id)
        if not (obj and hasattr(obj, 'Coordinates')):
            return {'success': False, 'error': f'找不到ID为 {object_id} 的对象或对象没有坐标属性'}

        coords = list(obj.Coordinates)
        polyline_type = obj.ObjectName
        
        parsed_coords = []
        # Handle 2D Polylines (LWPOLYLINE)
        if polyline_type == "AcDbPolyline":
            if len(coords) % 2 != 0:
                coords = coords[:len(coords) - (len(coords) % 2)]
            for i in range(0, len(coords), 2):
                parsed_coords.append([coords[i], coords[i+1], 0.0]) # Add Z=0
        # Handle 3D Polylines
        elif polyline_type == "AcDb3dPolyline":
            if len(coords) % 3 != 0:
                coords = coords[:len(coords) - (len(coords) % 3)]
            for i in range(0, len(coords), 3):
                parsed_coords.append([coords[i], coords[i+1], coords[i+2]])
        # Fallback for other types (e.g., AcDb2dPolyline)
        else:
            # Assume 3D coordinates as a safe default
            if len(coords) % 3 != 0:
                coords = coords[:len(coords) - (len(coords) % 3)]
            for i in range(0, len(coords), 3):
                parsed_coords.append([coords[i], coords[i+1], coords[i+2]])
        
        return {'success': True, 'data': parsed_coords}
    except pythoncom.com_error as e:
        error_info = _unwrap_com_error(e)
        print(f"获取坐标时发生COM错误: {error_info['message']}")
        return {'success': False, 'error': '获取坐标时发生COM错误', 'details': error_info}
    except Exception as e:
        print(f"获取坐标时发生未知错误: {e}")
        return {'success': False, 'error': f'获取坐标时发生未知错误: {str(e)}'}
    finally:
        pythoncom.CoUninitialize()