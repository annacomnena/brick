# -*- coding: utf-8 -*-
"""
Operation: Translate coordinates between coordinate systems (e.g., WCS, UCS)
"""
import pythoncom
import win32com.client
from ..utils import _unwrap_com_error

def execute(points: list, from_type: int, to_type: int, prog_id: str, doc_name: str = None) -> dict:
    """
    将点列表从一个坐标系转换到另一个坐标系。
    遵循“按需创建，用后即弃”的COM管理模式。

    Args:
        points (list): 要转换的点的列表。
        from_type (int): 源坐标系 (例如 constants.AC_WCS)。
        to_type (int): 目标坐标系 (例如 constants.AC_UCS)。
        prog_id (str): 要连接的特定AutoCAD版本的ProgID。
        doc_name (str, optional): 目标文档的名称。如果为None，则使用当前活动文档。

    Returns:
        dict: 包含操作结果的字典。
    """
    if not points:
        return {'success': True, 'points': [], 'message': '没有提供点'}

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
            
        util = doc.Utility
        result = []
        for pt in points:
            # Ensure point is 3D for the TranslateCoordinates method
            pt3d = (pt[0], pt[1], pt[2]) if len(pt) > 2 else (pt[0], pt[1], 0.0)
            vpt = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, pt3d)
            
            # The last argument 'False' means the displacement vector is 0,0,0
            # We are translating coordinates, not displacing them.
            converted = util.TranslateCoordinates(vpt, from_type, to_type, False)
            result.append(list(converted))
            
        return {'success': True, 'points': result}
    except pythoncom.com_error as e:
        error_info = _unwrap_com_error(e)
        print(f"转换坐标时发生COM错误: {error_info['message']}")
        return {'success': False, 'error': '转换坐标时发生COM错误', 'details': error_info}
    except Exception as e:
        print(f"转换坐标时发生未知错误: {e}")
        return {'success': False, 'error': f'转换坐标时发生未知错误: {str(e)}'}
    finally:
        pythoncom.CoUninitialize()