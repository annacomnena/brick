# -*- coding: utf-8 -*-
"""
AutoCAD COM连接器的辅助工具函数
"""
import contextlib
import winreg
import win32com.client
import re
from typing import List, Dict
from .constants import STATIC_ACAD_VERSIONS

@contextlib.contextmanager
def fast_mode(doc):
    """
    一个上下文管理器，可以临时关闭AutoCAD的某些功能以提高批量操作的性能。
    它会关闭重绘、命令回显，并将所有操作标记为一个单一的撤销步骤。

    用法:
        with fast_mode(doc):
            # ... 在此执行批量的AutoCAD操作 ...
    """
    # 备份原始设置
    original_settings = {
        "REGENMODE": doc.GetVariable("REGENMODE"),
        "CMDECHO": doc.GetVariable("CMDECHO"),
    }
    
    try:
        # 应用高性能设置
        doc.SetVariable("REGENMODE", 0)  # 关闭自动重绘
        doc.SetVariable("CMDECHO", 0)    # 关闭命令回显
        doc.StartUndoMark()              # 开始一个撤销块
        yield
    finally:
        # 恢复原始设置
        doc.EndUndoMark()
        for key, value in original_settings.items():
            try:
                doc.SetVariable(key, value)
            except Exception as e:
                print(f"[fast_mode WARN] 无法恢复设置 '{key}': {e}")
        doc.Regen(0)  # acActiveViewport，强制重绘一次以显示最终结果

def is_point_in_polygon(px: float, py: float, vertices: list) -> bool:
    """
    使用射线法（Ray Casting Algorithm）并结合边界检查，测试一个点是否在给定的多边形内部或边界上。
    
    Args:
        px (float): 测试点的X坐标。
        py (float): 测试点的Y坐标。
        vertices (list): 多边形的顶点列表，格式为 [(x1, y1), (x2, y2), ...]。

    Returns:
        bool: 如果点在多边形内部或边界上，则返回 True，否则返回 False。
    """
    n = len(vertices)
    if n < 3:
        return False

    # 首先，检查点是否在多边形的边界上
    for i in range(n):
        p1 = vertices[i]
        p2 = vertices[(i + 1) % n]
        # 检查点是否与顶点重合
        if (px == p1[0] and py == p1[1]) or (px == p2[0] and py == p2[1]):
            return True
        # 检查点是否在线段上
        if p1[1] == p2[1] == py:  # 水平线段
            if min(p1[0], p2[0]) <= px <= max(p1[0], p2[0]):
                return True
        if p1[0] == p2[0] == px:  # 垂直线段
            if min(p1[1], p2[1]) <= py <= max(p1[1], p2[1]):
                return True
        # 对于斜线
        if (p2[1] - p1[1]) * (px - p1[0]) == (py - p1[1]) * (p2[0] - p1[0]):
             if min(p1[0], p2[0]) <= px <= max(p1[0], p2[0]) and \
                min(p1[1], p2[1]) <= py <= max(p1[1], p2[1]):
                return True

    # 然后，使用射线法检查点是否在内部
    inside = False
    p1x, p1y = vertices[0]
    for i in range(n + 1):
        p2x, p2y = vertices[i % n]
        if py > min(p1y, p2y):
            if py <= max(p1y, p2y):
                if px <= max(p1x, p2x):
                    if p1y != p2y:
                        xinters = (py - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                        if p1x == p2x or px < xinters: # 使用 < 而不是 <= 来避免重复计算边界
                            inside = not inside
        p1x, p1y = p2x, p2y
        
    return inside


def scan_for_autocad_versions() -> List[Dict[str, str]]:
    """
    返回一个硬编码的静态AutoCAD版本列表。

    这取代了动态注册表扫描，以提高稳定性和可预测性，
    避免因注册表问题导致的版本发现失败。

    Returns:
        List[Dict[str, str]]: 包含可用AutoCAD版本的列表，每个元素包含:
            - name: 用户友好的版本名称 (如 "AutoCAD 2025")
            - prog_id: COM ProgID (如 "AutoCAD.Application.25")
    """
    print("[SCANNER INFO] Returning static AutoCAD version list.")
    return STATIC_ACAD_VERSIONS

def _unwrap_com_error(e) -> dict:
    """
    增强的COM错误解析器。
    
    解析pythoncom.com_error，提取HRESULT、消息和详细描述，
    并为已知的HRESULT提供用户友好的解释。

    Args:
        e (pythoncom.com_error): 捕获到的COM异常。

    Returns:
        dict: 包含错误码、消息和详细描述的字典。
    """
    hresult = getattr(e, 'hresult', 0)
    message = str(e)
    description = ""
    
    known_errors = {
        -2147418111: "RPC_E_CALL_REJECTED: 被呼叫方拒绝接收呼叫。通常意味着AutoCAD正忙于执行其他命令或处于模态对话框中。",
        -2147221005: "INVALID_CLASS_STRING: 无效的类字符串。通常意味着请求的AutoCAD版本 (ProgID) 未安装或未正确注册。",
        -2147023174: "RPC_S_SERVER_UNAVAILABLE: RPC服务器不可用。通常意味着AutoCAD进程已崩溃或被终止。",
        -2147467262: "E_NOINTERFACE: 找不到接口。通常是COM组件损坏或版本不匹配。",
        -2147352567: "EXCEPTION_IN_SERVER: 远程过程调用失败。AutoCAD内部执行命令时发生未知错误。"
    }

    if hasattr(e, 'excepinfo') and isinstance(e.excepinfo, (list, tuple)) and len(e.excepinfo) > 2:
        description = e.excepinfo[2] or ""

    return {
        'hresult': hresult,
        'message': known_errors.get(hresult, message),
        'description': description
    }