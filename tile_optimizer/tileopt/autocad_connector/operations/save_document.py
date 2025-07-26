# Ref/autocad_connector/operations/save_document.py
from typing import Optional
import os
import pythoncom
import win32com.client
from ..utils import _unwrap_com_error

def execute(prog_id: str, file_path: Optional[str] = None) -> dict:
    """
    保存当前活动文档。如果提供了路径，则为“另存为”。
    遵循“按需创建，用后即弃”的COM管理模式。

    Args:
        prog_id (str): 要连接的特定AutoCAD版本的ProgID。
        file_path (Optional[str], optional): 保存文档的路径。如果为None，则保存当前文档。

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

        if file_path:
            # 确保目录存在
            dir_name = os.path.dirname(file_path)
            if dir_name:
                os.makedirs(dir_name, exist_ok=True)
            # 另存为
            doc.SaveAs(file_path)
            return {'success': True, 'message': f'文档另存为: {file_path}'}
        else:
            # 保存
            doc.Save()
            return {'success': True, 'message': '文档已保存'}
        
    except pythoncom.com_error as e:
        error_info = _unwrap_com_error(e)
        print(f"保存文档时发生COM错误: {error_info['message']}")
        return {'success': False, 'error': '保存文档时发生COM错误', 'details': error_info}
    except Exception as e:
        print(f"保存文档时发生未知错误: {e}")
        return {'success': False, 'error': f'保存文档时发生未知错误: {str(e)}'}
    finally:
        pythoncom.CoUninitialize()