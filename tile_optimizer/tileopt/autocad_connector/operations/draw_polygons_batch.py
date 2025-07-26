# tile_optimizer/autocad_connector/operations/draw_polygons_batch.py
from typing import List, Tuple
import pythoncom
import win32com.client
from ..utils import _unwrap_com_error

def execute(polygons_vertices: List[List[Tuple[float, float]]], prog_id: str, layer_name: str = "0", closed: bool = True) -> dict:
    """
    在当前活动文档的模型空间中批量绘制多个多边形。
    此操作将所有绘制合并到一次COM调用中，以提高性能。

    Args:
        polygons_vertices (List[List[Tuple[float, float]]]): 多个多边形的顶点列表的列表。
        prog_id (str): 要连接的特定AutoCAD版本的ProgID。
        layer_name (str, optional): 绘制多边形的图层名称。默认为 "0"。
        closed (bool, optional): 是否闭合多边形。默认为 True。

    Returns:
        dict: 包含操作结果的字典，成功时包含成功绘制的数量。
    """
    if not polygons_vertices:
        return {'success': True, 'drawn_count': 0, 'message': '没有提供任何多边形进行绘制'}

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
        drawn_count = 0
        
        # 进入循环，在同一个COM上下文中批量绘制
        for vertices in polygons_vertices:
            if not vertices or len(vertices) < 2:
                continue

            try:
                points = []
                for x, y in vertices:
                    points.extend([float(x), float(y), 0.0])
                
                point_array = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, points)
                
                polyline = model_space.AddPolyline(point_array)
                polyline.Layer = layer_name
                
                if closed:
                    polyline.Closed = True
                
                drawn_count += 1
            except Exception:
                # 如果单个多边形绘制失败，跳过它继续绘制下一个
                continue
        
        return {'success': True, 'drawn_count': drawn_count}
    except pythoncom.com_error as e:
        error_info = _unwrap_com_error(e)
        print(f"批量绘制多边形时发生COM错误: {error_info['message']}")
        return {'success': False, 'error': '批量绘制多边形时发生COM错误', 'details': error_info}
    except Exception as e:
        print(f"批量绘制多边形时发生未知错误: {e}")
        return {'success': False, 'error': f'批量绘制多边形时发生未知错误: {str(e)}'}
    finally:
        pythoncom.CoUninitialize()