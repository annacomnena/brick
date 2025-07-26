# Ref/autocad_connector/operations/draw_polygon.py
from typing import List, Tuple, Optional
import pythoncom
import win32com.client
from ..utils import _unwrap_com_error

def execute(vertices: List[Tuple[float, float]], prog_id: str, layer_name: str = "0", closed: bool = True) -> dict:
    """
    在当前活动文档的模型空间中绘制一个多边形（作为多段线）。
    遵循“按需创建，用后即弃”的COM管理模式。

    Args:
        vertices (List[Tuple[float, float]]): 多边形的顶点列表 (2D)。
        prog_id (str): 要连接的特定AutoCAD版本的ProgID。
        layer_name (str, optional): 绘制多边形的图层名称。默认为 "0"。
        closed (bool, optional): 是否闭合多边形。默认为 True。

    Returns:
        dict: 包含操作结果的字典，成功时包含 object_id。
    """
    if not vertices:
        return {'success': False, 'error': '未提供顶点'}

    pythoncom.CoInitialize()
    try:
        try:
            acad_app = win32com.client.GetActiveObject(prog_id)
        except pythoncom.com_error as e:
            return {'success': False, 'error': f'无法获取 {prog_id} 的活动对象', 'details': _unwrap_com_error(e)}

        doc = acad_app.ActiveDocument
        if not doc:
            return {'success': False, 'error': '没有活动文档'}
        
        model_space = doc.ModelSpace

        # 转换为AutoCAD坐标格式 (一个包含x,y,z坐标的扁平列表)
        points = []
        for x, y in vertices:
            points.extend([float(x), float(y), 0.0])
        
        point_array = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, points)
        
        polyline = model_space.AddPolyline(point_array)
        polyline.Layer = layer_name
        
        if closed:
            polyline.Closed = True
        
        return {'success': True, 'object_id': polyline.ObjectID}
    except pythoncom.com_error as e:
        error_info = _unwrap_com_error(e)
        print(f"绘制多边形时发生COM错误: {error_info['message']}")
        return {'success': False, 'error': '绘制多边形时发生COM错误', 'details': error_info}
    except Exception as e:
        print(f"绘制多边形时发生未知错误: {e}")
        return {'success': False, 'error': f'绘制多边形时发生未知错误: {str(e)}'}
    finally:
        pythoncom.CoUninitialize()