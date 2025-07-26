# -*- coding: utf-8 -*-
"""
Operation: Add points to the model space
"""
import pythoncom
import win32com.client
import array
from ..utils import _unwrap_com_error

def execute(points: list, prog_id: str, doc_name: str = None) -> dict:
    """
    向指定文档的模型空间中添加一系列点。
    遵循“按需创建，用后即弃”的COM管理模式。

    Args:
        points (list): 点的列表，例如 [[x1, y1, z1], [x2, y2, z2], ...]。
        prog_id (str): 要连接的特定AutoCAD版本的ProgID。
        doc_name (str, optional): 目标文档的名称。如果为None，则使用当前活动文档。

    Returns:
        dict: 包含操作结果的字典。
    """
    if not points:
        return {'success': True, 'added_count': 0, 'message': '没有提供点'}

    pythoncom.CoInitialize()
    try:
        try:
            acad_app = win32com.client.GetActiveObject(prog_id)
        except pythoncom.com_error as e:
            return {'success': False, 'error': f'无法获取 {prog_id} 的活动对象', 'details': _unwrap_com_error(e)}

        if doc_name:
            try:
                doc = acad_app.Documents.Item(doc_name)
            except Exception:
                return {'success': False, 'error': f"找不到名为 '{doc_name}' 的文档"}
        else:
            doc = acad_app.ActiveDocument
        
        if not doc:
            return {'success': False, 'error': '没有可用的活动文档'}

        model_space = doc.ModelSpace
        added_count = 0
        failed_points = []
        
        for pt in points:
            try:
                # Method 1: Use VARIANT, generally reliable
                com_point = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, pt)
                model_space.AddPoint(com_point)
                added_count += 1
            except Exception:
                try:
                    # Method 2: Fallback using array.array
                    com_point_arr = array.array('d', pt)
                    model_space.AddPoint(com_point_arr)
                    added_count += 1
                except Exception as e2:
                    failed_points.append({'point': pt, 'error': str(e2)})
        
        if failed_points:
            return {'success': False, 'error': '部分点添加失败', 'added_count': added_count, 'failures': failed_points}
            
        return {'success': True, 'added_count': added_count}
    except pythoncom.com_error as e:
        error_info = _unwrap_com_error(e)
        print(f"添加点时发生COM错误: {error_info['message']}")
        return {'success': False, 'error': '添加点时发生COM错误', 'details': error_info}
    except Exception as e:
        print(f"添加点时发生未知错误: {e}")
        return {'success': False, 'error': f'添加点时发生未知错误: {str(e)}'}
    finally:
        pythoncom.CoUninitialize()