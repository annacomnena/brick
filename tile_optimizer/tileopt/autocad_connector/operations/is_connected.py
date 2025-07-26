# -*- coding: utf-8 -*-
"""
Operation: Check if connected to AutoCAD
"""
import pythoncom
import win32com.client

def execute(prog_id: str) -> bool:
    """
    检查与特定AutoCAD实例的连接状态。
    采用“按需初始化、用后即弃”的COM上下文管理模式。

    Args:
        prog_id (str): 要检查的特定AutoCAD版本的ProgID。

    Returns:
        bool: 如果连接到指定的AutoCAD实例，则为True，否则为False。
    """
    pythoncom.CoInitialize()
    try:
        if not prog_id:
            return False
        win32com.client.GetActiveObject(prog_id)
        return True
    except pythoncom.com_error:
        # 如果GetActiveObject失败，说明没有正在运行的实例，即未连接
        return False
    except Exception:
        # 其他任何异常也视为未连接
        return False
    finally:
        pythoncom.CoUninitialize()