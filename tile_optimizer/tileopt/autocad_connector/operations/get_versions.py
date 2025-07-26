# -*- coding: utf-8 -*-
"""
获取可用AutoCAD版本列表的操作
"""
from ..utils import scan_for_autocad_versions
from typing import List, Dict


def execute(manager) -> List[Dict[str, str]]:
    """
    获取系统中所有可用的AutoCAD版本。
    
    Args:
        manager: AutoCAD连接管理器实例（此操作不需要使用）
        
    Returns:
        List[Dict[str, str]]: 包含可用AutoCAD版本的列表，每个元素包含:
            - name: 用户友好的版本名称 (如 "AutoCAD 2025")
            - prog_id: COM ProgID (如 "AutoCAD.Application.25")
    """
    return scan_for_autocad_versions()
