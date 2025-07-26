# -*- coding: utf-8 -*-
"""
Operation: Get the active selection set
"""
import pythoncom
import win32com.client
from ..utils import _unwrap_com_error

def execute(prog_id: str) -> dict:
    """
    获取当前活动文档的选择集信息。
    此操作在一个独立的COM上下文中执行。

    Args:
        prog_id (str): 要连接的AutoCAD实例的ProgID。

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
            return {'success': True, 'data': [], 'message': '没有活动文档'}
        
        # 使用 PickfirstSelectionSet 获取在运行命令前已选择的对象
        pickfirst_sel = doc.PickfirstSelectionSet
        if pickfirst_sel.Count == 0:
            return {'success': True, 'data': [], 'message': '没有预选的对象'}

        selection_info_list = []
        for obj in pickfirst_sel:
            # 检查对象是否是我们关心的几何类型
            if hasattr(obj, 'ObjectName'):
                # 我们关心多段线、圆、弧等
                supported_types = ['AcDbPolyline', 'AcDbCircle', 'AcDbArc']
                if obj.ObjectName in supported_types:
                    selection_info_list.append({
                        'object_id': obj.ObjectID,
                        'object_name': obj.ObjectName,
                        'layer': obj.Layer,
                        'closed': getattr(obj, 'Closed', False) # 对多段线有效
                    })

        return {'success': True, 'data': selection_info_list}

    except pythoncom.com_error as e:
        error_info = _unwrap_com_error(e)
        print(f"获取选择集时发生COM错误: {error_info['message']}")
        return {'success': False, 'error': '获取选择集时发生COM错误', 'details': error_info}
    except Exception as e:
        print(f"获取选择集时发生未知错误: {e}")
        return {'success': False, 'error': f'获取选择集时发生未知错误: {str(e)}'}
    finally:
        pythoncom.CoUninitialize()