# -*- coding: utf-8 -*-
"""
Operation: Get the active document object.
"""
import pythoncom
import win32com.client
from ..utils import _unwrap_com_error

def execute(prog_id: str) -> object:
    """
    获取当前活动文档的COM对象。
    这对于需要直接操作文档对象的高级测试或操作很有用。

    Args:
        prog_id (str): 要连接的AutoCAD实例的ProgID。

    Returns:
        object: ActiveDocument的COM对象，如果失败则返回None。
    """
    pythoncom.CoInitialize()
    try:
        try:
            acad_app = win32com.client.GetActiveObject(prog_id)
            return acad_app.ActiveDocument
        except pythoncom.com_error as e:
            # 这个错误是预期的，如果无法获取对象，我们不打印错误，而是静默返回None
            return None
    finally:
        pythoncom.CoUninitialize()