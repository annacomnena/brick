# -*- coding: utf-8 -*-
"""
Operation: Connect to AutoCAD
"""
import pythoncom
import win32com.client


import time

def execute(manager, prog_id: str = None) -> bool:
    """
    连接到指定的AutoCAD实例，具有内置的重试逻辑以提高稳定性。
    
    此操作遵循“按需创建，用后即弃”的原则，在独立的COM上下文中执行。
    它首先尝试附加到正在运行的AutoCAD实例(`GetActiveObject`)，如果失败，
    则尝试启动一个新的实例(`Dispatch`)。连接成功后，它会进行多次尝试
    以确保AutoCAD已准备好接收命令，这有助于处理“被呼叫方拒绝接收呼叫”
    (RPC_E_CALL_REJECTED)的常见COM错误。

    Args:
        manager: AutoCADConnection管理器实例。
        prog_id (str): 必须提供的、目标AutoCAD版本的ProgID。

    Returns:
        bool: 如果成功连接并确认AutoCAD已准备就绪，则返回True，否则返回False。
    """
    pythoncom.CoInitialize()
    try:
        manager._shutdown = False  # Reset shutdown flag on new connection attempt
        
        if not prog_id:
            print("[CONN ERROR] Connection failed: No ProgID provided.")
            return False
        
        print(f"[CONN DEBUG] Attempting to connect to ProgID: {prog_id}")
        
        acad_app = None
        try:
            # 优先尝试连接到正在运行的实例
            acad_app = win32com.client.GetActiveObject(prog_id)
            print(f"[CONN DEBUG] Successfully attached to running AutoCAD: {acad_app.Version}")
        except pythoncom.com_error:
            print(f"[CONN INFO] GetActiveObject failed for {prog_id}. Attempting to start a new instance...")
            try:
                acad_app = win32com.client.Dispatch(prog_id)
                print(f"[CONN DEBUG] Successfully dispatched a new instance of {prog_id}.")
            except pythoncom.com_error as dispatch_error:
                print(f"[CONN ERROR] Failed to dispatch {prog_id}. Dispatch Error: {dispatch_error}")
                return False

        if not acad_app:
            return False

        # 确保AutoCAD可见并尝试获取活动文档，增加重试逻辑
        max_retries = 10
        retry_delay = 1  # seconds
        for i in range(max_retries):
            try:
                acad_app.Visible = True
                # 仅访问以确认连接，不保存任何对象
                _ = acad_app.ActiveDocument.Name
                print(f"[CONN DEBUG] Connection check successful. Active document: {_}")
                return True
            except pythoncom.com_error as e:
                if hasattr(e, 'hresult') and e.hresult == -2147418111:  # RPC_E_CALL_REJECTED
                    print(f"[CONN WARN] AutoCAD is busy. Retrying in {retry_delay}s... ({i+1}/{max_retries})")
                    time.sleep(retry_delay)
                else:
                    print(f"[CONN ERROR] An unexpected COM error occurred: {e}")
                    return False
        
        print("[CONN ERROR] Failed to connect after multiple retries. AutoCAD may be unresponsive.")
        return False
    finally:
        pythoncom.CoUninitialize()