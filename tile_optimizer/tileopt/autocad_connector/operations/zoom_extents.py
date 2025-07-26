# Ref/autocad_connector/operations/zoom_extents.py
import pythoncom
import win32com.client
from ..utils import _unwrap_com_error

def execute(prog_id: str) -> dict:
    """
    执行“缩放至范围”(Zoom Extents)命令。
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
            
        acad_app.ZoomExtents()
        return {'success': True, 'message': '已成功执行缩放至范围'}
    except pythoncom.com_error as e:
        error_info = _unwrap_com_error(e)
        print(f"执行 ZoomExtents 时发生COM错误: {error_info['message']}")
        return {'success': False, 'error': '执行 ZoomExtents 时发生COM错误', 'details': error_info}
    except Exception as e:
        print(f"执行 ZoomExtents 时发生未知错误: {e}")
        return {'success': False, 'error': f'执行 ZoomExtents 时发生未知错误: {str(e)}'}
    finally:
        pythoncom.CoUninitialize()