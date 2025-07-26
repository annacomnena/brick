# Ref/autocad_connector/operations/regen.py
import pythoncom
import win32com.client
from ..utils import _unwrap_com_error

def execute(prog_id: str, regen_type: int = 0) -> dict:
    """
    在当前活动文档中执行Regen（重生成）命令。
    遵循“按需创建，用后即弃”的COM管理模式。

    Args:
        prog_id (str): 要连接的特定AutoCAD版本的ProgID。
        regen_type (int, optional): 重生成类型。默认为 0 (acActiveViewport)。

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
            
        doc.Regen(regen_type)
        return {'success': True, 'message': '文档已成功重生成'}
    except pythoncom.com_error as e:
        error_info = _unwrap_com_error(e)
        print(f"重生成文档时发生COM错误: {error_info['message']}")
        return {'success': False, 'error': '重生成文档时发生COM错误', 'details': error_info}
    except Exception as e:
        print(f"重生成文档时发生未知错误: {e}")
        return {'success': False, 'error': f'重生成文档时发生未知错误: {str(e)}'}
    finally:
        pythoncom.CoUninitialize()