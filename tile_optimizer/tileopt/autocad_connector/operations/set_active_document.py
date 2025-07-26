# -*- coding: utf-8 -*-
"""
此操作用于在AutoCAD中设置活动文档。
"""
from typing import Dict, Any

# pylint: disable=import-error


import time
from ..utils import _unwrap_com_error

def execute(doc_name: str, prog_id: str) -> Dict[str, Any]:
    """
    在AutoCAD应用程序中设置指定的文档为活动文档。
    遵循“按需创建，用后即弃”的COM管理模式，并包含短暂延迟以确保AutoCAD完成操作。

    Args:
        doc_name (str): 要激活的文档的名称 (例如 'Drawing1.dwg')。
        prog_id (str): 用于连接的AutoCAD程序的ProgID。

    Returns:
        一个字典，包含操作是否成功以及成功或错误信息。
    """
    import pythoncom
    import win32com.client

    if not doc_name:
        return {'success': False, 'error': '未提供要激活的文档名称'}
    
    if not prog_id:
        return {'success': False, 'error': '未提供ProgID，无法执行操作'}

    pythoncom.CoInitialize()
    try:
        try:
            acad_app = win32com.client.GetActiveObject(prog_id)
        except pythoncom.com_error:
            return {'success': False, 'error': f'无法使用ProgID "{prog_id}" 连接到正在运行的AutoCAD实例'}

        # 查找具有指定名称的文档
        target_doc = None
        for doc in acad_app.Documents:
            if doc.Name.lower() == doc_name.lower():
                target_doc = doc
                break
        
        if target_doc:
            # 激活文档
            target_doc.Activate()
            
            # 等待AutoCAD处理切换
            time.sleep(0.5)

            # 再次确认活动文档是否为目标文档
            if acad_app.ActiveDocument.Name.lower() == doc_name.lower():
                return {
                    'success': True,
                    'message': f'文档 "{doc_name}" 已被激活。'
                }
            else:
                return {
                    'success': False,
                    'error': f'尝试激活文档 "{doc_name}" 后，活动文档并未改变。'
                }
        else:
            return {
                'success': False,
                'error': f'未在AutoCAD中找到名为 "{doc_name}" 的打开文档。'
            }
            
    except pythoncom.com_error as e:
        error_message = f"激活AutoCAD文档时发生COM错误: {_unwrap_com_error(e)}"
        print(error_message)
        return {'success': False, 'error': error_message}
    except Exception as e:
        error_message = f"激活AutoCAD文档时发生未知错误: {str(e)}"
        print(error_message)
        return {'success': False, 'error': error_message}
    finally:
        pythoncom.CoUninitialize()
