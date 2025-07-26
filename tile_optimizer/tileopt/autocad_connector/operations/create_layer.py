# Ref/autocad_connector/operations/create_layer.py
import pythoncom
import win32com.client
from ..utils import _unwrap_com_error

def execute(layer_name: str, prog_id: str, color: int = 7, line_type: str = "Continuous") -> dict:
    """
    在当前活动文档中创建或获取一个图层。
    遵循“按需创建，用后即弃”的COM管理模式。

    Args:
        layer_name (str): 要创建或使用的图层名称。
        prog_id (str): 要连接的特定AutoCAD版本的ProgID。
        color (int, optional): 图层颜色索引 (ACI)。默认为 7。
        line_type (str, optional): 图层线型。默认为 "Continuous"。

    Returns:
        dict: 包含操作结果的字典。
    """
    if not layer_name:
        return {'success': False, 'error': '未提供 layer_name'}

    pythoncom.CoInitialize()
    try:
        try:
            acad_app = win32com.client.GetActiveObject(prog_id)
        except pythoncom.com_error as e:
            return {'success': False, 'error': f'无法获取 {prog_id} 的活动对象', 'details': _unwrap_com_error(e)}

        doc = acad_app.ActiveDocument
        if not doc:
            return {'success': False, 'error': '没有活动文档'}

        layers = doc.Layers
        
        # 检查图层是否已存在
        for layer in layers:
            if layer.Name.lower() == layer_name.lower():
                return {'success': True, 'message': f"图层 '{layer_name}' 已存在"}
        
        # 创建新图层
        new_layer = layers.Add(layer_name)
        new_layer.Color = color
        # TODO: 如果线型不存在，需要先加载
        new_layer.Linetype = line_type
        
        return {'success': True, 'message': f"成功创建图层 '{layer_name}'"}
    except pythoncom.com_error as e:
        error_info = _unwrap_com_error(e)
        print(f"创建图层 '{layer_name}' 时发生COM错误: {error_info['message']}")
        return {'success': False, 'error': '创建图层时发生COM错误', 'details': error_info}
    except Exception as e:
        print(f"创建图层 '{layer_name}' 时发生未知错误: {e}")
        return {'success': False, 'error': f'创建图层时发生未知错误: {str(e)}'}
    finally:
        pythoncom.CoUninitialize()