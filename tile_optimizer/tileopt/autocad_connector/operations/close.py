# -*- coding: utf-8 -*-
"""
Operation: Close the connection
"""
import pythoncom

def execute(manager):
    """
    关闭连接器并清除会话状态。

    此操作会设置关闭标志以终止后台COM线程，并清除当前会话的ProgID。
    它不会退出AutoCAD应用程序本身。

    Args:
        manager: AutoCADConnection 管理器实例。
    """
    # 设置关闭标志以优雅地停止后台线程
    manager._shutdown = True
    # 清除当前会话的ProgID，有效地“断开”连接
    manager._current_prog_id = None
    
    print("[ACAD_CONN INFO] Connection session cleared and shutdown initiated.")
    return "连接会话已清除。"