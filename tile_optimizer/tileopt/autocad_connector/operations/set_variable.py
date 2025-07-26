# Ref/autocad_connector/operations/set_variable.py
from typing import Any
import pythoncom
import win32com.client
from ..utils import _unwrap_com_error

def execute(var_name: str, value: Any, prog_id: str) -> dict:
    """
    设置AutoCAD系统变量。
    遵循“按需创建，用后即弃”的COM管理模式。

    Args:
        var_name (str): 系统变量的名称。
        value (Any): 要设置的值。
        prog_id (str): 要连接的特定AutoCAD版本的ProgID。

    Returns:
        dict: 包含操作结果的字典。
    """
    if not var_name:
        return {'success': False, 'error': '未提供 var_name'}

    pythoncom.CoInitialize()
    try:
        try:
            acad_app = win32com.client.GetActiveObject(prog_id)
        except pythoncom.com_error as e:
            return {'success': False, 'error': f'无法获取 {prog_id} 的活动对象', 'details': _unwrap_com_error(e)}

        doc = acad_app.ActiveDocument
        if not doc:
            return {'success': False, 'error': f"设置变量 '{var_name}' 失败: 没有活动文档"}
            
        doc.SetVariable(var_name, value)
        return {'success': True, 'message': f"成功将变量 '{var_name}' 设置为 '{value}'"}
    except pythoncom.com_error as e:
        error_info = _unwrap_com_error(e)
        print(f"设置变量 '{var_name}' 时发生COM错误: {error_info['message']}")
        return {'success': False, 'error': f"设置变量 '{var_name}' 时发生COM错误", 'details': error_info}
    except Exception as e:
        print(f"设置变量 '{var_name}' 时发生未知错误: {e}")
        return {'success': False, 'error': f"设置变量 '{var_name}' 时发生未知错误: {str(e)}"}
    finally:
        pythoncom.CoUninitialize()