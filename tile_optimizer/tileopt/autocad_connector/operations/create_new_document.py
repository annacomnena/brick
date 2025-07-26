# Ref/autocad_connector/operations/create_new_document.py
import pythoncom
import win32com.client
from ..utils import _unwrap_com_error

def execute(prog_id: str) -> dict:
    """
    在AutoCAD中创建一个新文档。
    遵循“按需创建，用后即弃”的COM管理模式。

    Args:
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

        # 创建新文档
        doc = acad_app.Documents.Add()
        # 激活新文档，确保后续操作在此文档上进行
        doc.Activate()
        return {'success': True, 'message': f"成功创建并激活新文档 '{doc.Name}'"}
    except pythoncom.com_error as e:
        error_info = _unwrap_com_error(e)
        print(f"创建新文档时发生COM错误: {error_info['message']}")
        return {'success': False, 'error': '创建新文档时发生COM错误', 'details': error_info}
    except Exception as e:
        print(f"创建新文档时发生未知错误: {e}")
        return {'success': False, 'error': f'创建新文档时发生未知错误: {str(e)}'}
    finally:
        pythoncom.CoUninitialize()