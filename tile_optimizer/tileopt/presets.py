"""
预设参数模块

提供常用的砖块规格、优化参数预设和默认配置。
"""

import math
from typing import Dict, List, Tuple, Optional
from .params import OptimizationParams


# 常用砖块规格（单位：厘米）
TILE_PRESETS = {
    # 标准瓷砖规格
    "300x600": {"width": 30.0, "height": 60.0, "name": "标准瓷砖 300×600mm"},
    "400x800": {"width": 40.0, "height": 80.0, "name": "大规格瓷砖 400×800mm"},
    "600x600": {"width": 60.0, "height": 60.0, "name": "正方形瓷砖 600×600mm"},
    "800x800": {"width": 80.0, "height": 80.0, "name": "大正方形瓷砖 800×800mm"},
    "200x1000": {"width": 20.0, "height": 100.0, "name": "木纹砖 200×1000mm"},
    "150x900": {"width": 15.0, "height": 90.0, "name": "木纹砖 150×900mm"},
    
    # 石材规格
    "600x900": {"width": 60.0, "height": 90.0, "name": "石材板 600×900mm"},
    "800x1200": {"width": 80.0, "height": 120.0, "name": "大石材板 800×1200mm"},
    "1000x2000": {"width": 100.0, "height": 200.0, "name": "超大石材板 1000×2000mm"},
    
    # 小规格砖
    "100x100": {"width": 10.0, "height": 10.0, "name": "马赛克砖 100×100mm"},
    "200x200": {"width": 20.0, "height": 20.0, "name": "小瓷砖 200×200mm"},
    "300x300": {"width": 30.0, "height": 30.0, "name": "中瓷砖 300×300mm"},
    
    # 异形砖
    "hexagon_200": {"width": 20.0, "height": 17.3, "name": "六角砖 200mm", "shape": "hexagon"},
    "diamond_300": {"width": 30.0, "height": 30.0, "name": "菱形砖 300mm", "shape": "diamond"},
}


# 砖缝间隙预设（单位：厘米）
GAP_PRESETS = {
    "无缝": 0.0,
    "细缝": 0.1,
    "标准缝": 0.2,
    "宽缝": 0.3,
    "超宽缝": 0.5,
}


# 优化参数预设
OPTIMIZATION_PRESETS = {
    "快速": {
        "angle_steps": 9,      # 20度间隔
        "offset_x_steps": 5,
        "offset_y_steps": 5,
        "gap_steps": 2,
        "description": "快速优化，参数组合少，速度快"
    },
    
    "标准": {
        "angle_steps": 18,     # 10度间隔
        "offset_x_steps": 10,
        "offset_y_steps": 10,
        "gap_steps": 3,
        "description": "标准优化，平衡速度和精度"
    },
    
    "精细": {
        "angle_steps": 36,     # 5度间隔
        "offset_x_steps": 20,
        "offset_y_steps": 20,
        "gap_steps": 5,
        "description": "精细优化，参数密集，结果更优"
    },
    
    "极致": {
        "angle_steps": 90,     # 2度间隔
        "offset_x_steps": 30,
        "offset_y_steps": 30,
        "gap_steps": 6,
        "description": "极致优化，最高精度，耗时较长"
    }
}


# 评估权重预设
WEIGHT_PRESETS = {
    "平衡": {
        "waste_ratio": 0.3,
        "full_tile_ratio": 0.25,
        "coverage_ratio": 0.25,
        "complexity_score": 0.2,
        "description": "各指标平衡权重"
    },
    
    "节约材料": {
        "waste_ratio": 0.5,
        "full_tile_ratio": 0.2,
        "coverage_ratio": 0.2,
        "complexity_score": 0.1,
        "description": "优先考虑材料节约"
    },
    
    "施工简单": {
        "waste_ratio": 0.2,
        "full_tile_ratio": 0.4,
        "coverage_ratio": 0.2,
        "complexity_score": 0.2,
        "description": "优先考虑施工简单"
    },
    
    "覆盖优先": {
        "waste_ratio": 0.2,
        "full_tile_ratio": 0.2,
        "coverage_ratio": 0.5,
        "complexity_score": 0.1,
        "description": "优先考虑覆盖完整"
    },
    
    "整砖优先": {
        "waste_ratio": 0.25,
        "full_tile_ratio": 0.45,
        "coverage_ratio": 0.2,
        "complexity_score": 0.1,
        "description": "优先使用整砖"
    }
}


# 应用场景预设
SCENARIO_PRESETS = {
    "住宅客厅": {
        "tile_preset": "600x600",
        "gap_preset": "标准缝",
        "optimization_preset": "标准",
        "weight_preset": "平衡",
        "description": "住宅客厅铺装，注重美观和实用"
    },
    
    "商业空间": {
        "tile_preset": "800x800",
        "gap_preset": "细缝",
        "optimization_preset": "精细",
        "weight_preset": "节约材料",
        "description": "商业空间铺装，注重成本控制"
    },
    
    "卫生间": {
        "tile_preset": "300x600",
        "gap_preset": "标准缝",
        "optimization_preset": "标准",
        "weight_preset": "施工简单",
        "description": "卫生间铺装，注重防水和施工"
    },
    
    "厨房": {
        "tile_preset": "300x300",
        "gap_preset": "细缝",
        "optimization_preset": "标准",
        "weight_preset": "平衡",
        "description": "厨房铺装，注重清洁和美观"
    },
    
    "外墙": {
        "tile_preset": "400x800",
        "gap_preset": "宽缝",
        "optimization_preset": "精细",
        "weight_preset": "整砖优先",
        "description": "外墙铺装，注重耐久和美观"
    },
    
    "地下车库": {
        "tile_preset": "600x600",
        "gap_preset": "标准缝",
        "optimization_preset": "快速",
        "weight_preset": "节约材料",
        "description": "地下车库铺装，注重成本和效率"
    }
}


def get_tile_preset(preset_name: str) -> Dict:
    """
    获取砖块规格预设
    
    Args:
        preset_name: 预设名称
    
    Returns:
        砖块规格字典
    """
    return TILE_PRESETS.get(preset_name, TILE_PRESETS["300x600"])


def get_optimization_params(preset_name: str = "标准", 
                          tile_preset: str = "300x600",
                          custom_params: Optional[Dict] = None) -> OptimizationParams:
    """
    获取优化参数对象
    
    Args:
        preset_name: 优化预设名称
        tile_preset: 砖块规格预设名称
        custom_params: 自定义参数覆盖
    
    Returns:
        优化参数对象
    """
    # 获取基础参数
    opt_preset = OPTIMIZATION_PRESETS.get(preset_name, OPTIMIZATION_PRESETS["标准"])
    tile_spec = get_tile_preset(tile_preset)
    
    # 创建参数对象
    params = OptimizationParams()
    
    # 设置砖块尺寸
    params.tile_width = tile_spec["width"]
    params.tile_height = tile_spec["height"]
    
    # 设置搜索参数
    params.angle_steps = opt_preset["angle_steps"]
    params.offset_x_steps = opt_preset["offset_x_steps"]
    params.offset_y_steps = opt_preset["offset_y_steps"]
    params.gap_steps = opt_preset["gap_steps"]
    
    # 设置搜索范围
    params.offset_x_range = (0, tile_spec["width"])
    params.offset_y_range = (0, tile_spec["height"])
    
    # 应用自定义参数
    if custom_params:
        for key, value in custom_params.items():
            if hasattr(params, key):
                setattr(params, key, value)
    
    return params


def get_scenario_config(scenario_name: str) -> Dict:
    """
    获取应用场景配置
    
    Args:
        scenario_name: 场景名称
    
    Returns:
        场景配置字典
    """
    scenario = SCENARIO_PRESETS.get(scenario_name, SCENARIO_PRESETS["住宅客厅"])
    
    # 构建完整配置
    config = {
        "scenario": scenario_name,
        "description": scenario["description"],
        "tile_spec": get_tile_preset(scenario["tile_preset"]),
        "gap": GAP_PRESETS[scenario["gap_preset"]],
        "optimization": OPTIMIZATION_PRESETS[scenario["optimization_preset"]],
        "weights": WEIGHT_PRESETS[scenario["weight_preset"]]
    }
    
    return config


def create_custom_tile_preset(width: float, height: float, name: str,
                              shape: str = "rectangle") -> Dict:
    """
    创建自定义砖块规格
    
    Args:
        width, height: 砖块尺寸（厘米）
        name: 规格名称
        shape: 砖块形状
    
    Returns:
        砖块规格字典
    """
    return {
        "width": width,
        "height": height,
        "name": name,
        "shape": shape
    }


def get_tile_presets() -> Dict:
    return TILE_PRESETS

def get_weight_presets() -> Dict:
    return WEIGHT_PRESETS

def get_scenario_presets() -> Dict:
    return SCENARIO_PRESETS

def list_available_presets() -> Dict[str, List[str]]:
    """
    列出所有可用的预设
    
    Returns:
        预设分类字典
    """
    return {
        "砖块规格": list(TILE_PRESETS.keys()),
        "砖缝间隙": list(GAP_PRESETS.keys()),
        "优化参数": list(OPTIMIZATION_PRESETS.keys()),
        "评估权重": list(WEIGHT_PRESETS.keys()),
        "应用场景": list(SCENARIO_PRESETS.keys())
    }


def get_preset_description(category: str, preset_name: str) -> str:
    """
    获取预设描述
    
    Args:
        category: 预设分类
        preset_name: 预设名称
    
    Returns:
        预设描述
    """
    presets_map = {
        "砖块规格": TILE_PRESETS,
        "优化参数": OPTIMIZATION_PRESETS,
        "评估权重": WEIGHT_PRESETS,
        "应用场景": SCENARIO_PRESETS
    }
    
    preset_dict = presets_map.get(category, {})
    preset = preset_dict.get(preset_name, {})
    
    return preset.get("description", preset.get("name", "无描述"))


def validate_tile_size(width: float, height: float) -> Tuple[bool, str]:
    """
    验证砖块尺寸的合理性
    
    Args:
        width, height: 砖块尺寸
    
    Returns:
        (是否有效, 错误信息)
    """
    if width <= 0 or height <= 0:
        return False, "砖块尺寸必须大于0"
    
    if width > 300 or height > 300:
        return False, "砖块尺寸过大（>300cm）"
    
    if width < 5 or height < 5:
        return False, "砖块尺寸过小（<5cm）"
    
    # 检查长宽比
    ratio = max(width, height) / min(width, height)
    if ratio > 20:
        return False, "砖块长宽比过大（>20:1）"
    
    return True, ""


def recommend_optimization_preset(polygon_area: float, tile_area: float) -> str:
    """
    根据区域和砖块面积推荐优化预设
    
    Args:
        polygon_area: 多边形面积（平方厘米）
        tile_area: 砖块面积（平方厘米）
    
    Returns:
        推荐的优化预设名称
    """
    # 估算砖块数量
    estimated_tiles = polygon_area / tile_area
    
    if estimated_tiles < 100:
        return "精细"  # 砖块少，可以用精细优化
    elif estimated_tiles < 500:
        return "标准"  # 中等数量，用标准优化
    elif estimated_tiles < 2000:
        return "快速"  # 砖块多，用快速优化
    else:
        return "快速"  # 砖块很多，必须用快速优化


def get_recommended_config(polygon_area: float, scenario: str = "住宅客厅") -> Dict:
    """
    获取推荐配置
    
    Args:
        polygon_area: 多边形面积（平方毫米）
        scenario: 应用场景
    
    Returns:
        推荐配置字典
    """
    # 获取场景基础配置
    config = get_scenario_config(scenario)
    
    # 计算砖块面积
    tile_spec = config["tile_spec"]
    tile_area = tile_spec["width"] * tile_spec["height"]
    
    # 推荐优化预设
    recommended_opt = recommend_optimization_preset(polygon_area, tile_area)
    
    # 更新配置
    config["optimization"] = OPTIMIZATION_PRESETS[recommended_opt]
    config["recommended_optimization"] = recommended_opt
    config["estimated_tiles"] = int(polygon_area / tile_area)
    
    return config


# 默认配置
DEFAULT_CONFIG = get_scenario_config("住宅客厅")
