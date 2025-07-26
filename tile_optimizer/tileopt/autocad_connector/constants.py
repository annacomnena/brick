# -*- coding: utf-8 -*-

"""
此模块包含autocad_connector的常量。
"""

# 静态AutoCAD版本列表，用于替代动态注册表扫描
# 格式为: (显示名称, ProgID)
STATIC_ACAD_VERSIONS = [
    {"name": "AutoCAD (通用)", "prog_id": "AutoCAD.Application"},
    {"name": "AutoCAD 2025", "prog_id": "AutoCAD.Application.25"},
    {"name": "AutoCAD 2024", "prog_id": "AutoCAD.Application.24.3"},
    {"name": "AutoCAD 2023", "prog_id": "AutoCAD.Application.24.2"},
    {"name": "AutoCAD 2022", "prog_id": "AutoCAD.Application.24.1"},
    {"name": "AutoCAD 2021", "prog_id": "AutoCAD.Application.24.0"},
    {"name": "AutoCAD 2020", "prog_id": "AutoCAD.Application.23.1"},
    {"name": "AutoCAD 2019", "prog_id": "AutoCAD.Application.23"},
    {"name": "AutoCAD 2018", "prog_id": "AutoCAD.Application.22"},
]