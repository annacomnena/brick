"""
评估指标计算模块

计算砖块铺装方案的各项指标：
1. 材料浪费率
2. 整砖铺设比例
3. 施工复杂度
4. 综合评分
"""

import math
from typing import Dict, List, Tuple, Optional
from .tiling_algorithms import TileLayout
from .geometry_utils import polygon_area


class EvaluationMetrics:
    """评估指标类"""
    
    def __init__(self):
        self.waste_ratio = 0.0          # 浪费率
        self.full_tile_ratio = 0.0      # 整砖比例
        self.complexity_score = 0.0     # 复杂度评分
        self.coverage_ratio = 0.0       # 覆盖率
        self.efficiency_score = 0.0     # 效率评分
        self.composite_score = 0.0      # 综合评分
        
        # 详细统计
        self.total_area = 0.0
        self.covered_area = 0.0
        self.full_tile_area = 0.0
        self.cut_tile_area = 0.0
        self.waste_area = 0.0
        
        self.total_tiles = 0
        self.full_tiles = 0
        self.cut_tiles = 0
        
    def to_dict(self) -> Dict:
        """转换为字典格式"""
        return {
            'waste_ratio': self.waste_ratio,
            'full_tile_ratio': self.full_tile_ratio,
            'complexity_score': self.complexity_score,
            'coverage_ratio': self.coverage_ratio,
            'efficiency_score': self.efficiency_score,
            'composite_score': self.composite_score,
            'statistics': {
                'total_area': self.total_area,
                'covered_area': self.covered_area,
                'full_tile_area': self.full_tile_area,
                'cut_tile_area': self.cut_tile_area,
                'waste_area': self.waste_area,
                'total_tiles': self.total_tiles,
                'full_tiles': self.full_tiles,
                'cut_tiles': self.cut_tiles
            }
        }


def calc_metrics(layout: TileLayout, target_polygon: List[Tuple[float, float]],
                 tile_width: float, tile_height: float) -> EvaluationMetrics:
    """
    计算布局方案的评估指标

    Args:
        layout: 砖块布局结果
        target_polygon: 目标多边形
        tile_width, tile_height: 标准砖块尺寸

    Returns:
        评估指标对象

    Raises:
        ValueError: 当输入参数无效时
        RuntimeError: 当计算过程中发生错误时
    """
    # 输入校验
    if not layout:
        raise ValueError("布局对象不能为空")
    
    if not target_polygon or len(target_polygon) < 3:
        raise ValueError("目标多边形至少需要3个顶点")
    
    try:
        tile_width = float(tile_width)
        tile_height = float(tile_height)
        if tile_width <= 0 or tile_height <= 0:
            raise ValueError("砖块尺寸必须为正数")
    except (TypeError, ValueError) as e:
        raise ValueError(f"砖块尺寸参数无效: {e}")

    try:
        metrics = EvaluationMetrics()
        
        # 计算目标区域面积
        target_area = polygon_area(target_polygon)
        if target_area <= 0:
            raise ValueError("目标区域面积必须为正数")
        metrics.total_area = target_area
        
        # 统计砖块信息
        try:
            metrics.total_tiles = layout.get_total_tiles()
        except Exception:
            # 模拟对象可能没有这个方法
            metrics.total_tiles = 0

        # 使用新的接口获取砖块数量
        metrics.full_tiles = layout.get_full_tile_count()
        metrics.cut_tiles = layout.get_cut_tile_count()
        
        # 计算面积统计
        standard_tile_area = tile_width * tile_height
        
        # 使用新的方式计算面积
        metrics.full_tile_area = metrics.full_tiles * standard_tile_area
        metrics.cut_tile_area = sum(tile.get('area', 0) for tile in layout.cut_tiles)
        metrics.covered_area = metrics.full_tile_area + metrics.cut_tile_area
        
        # 改进的浪费面积计算
        cut_tile_waste = 0.0
        for tile in layout.cut_tiles:
            # 裁切砖的浪费面积 = 整砖面积 - 实际使用面积
            used_area = tile.get('area', 0)
            cut_tile_waste += max(0, standard_tile_area - used_area)
        
        metrics.waste_area = cut_tile_waste
        
        # 计算各项指标
        total_material_area = metrics.full_tile_area + (metrics.cut_tiles * standard_tile_area)
        metrics.waste_ratio = calc_waste_ratio(metrics.waste_area, total_material_area)
        metrics.full_tile_ratio = calc_full_tile_ratio(metrics.full_tiles, metrics.total_tiles)
        metrics.coverage_ratio = calc_coverage_ratio(metrics.covered_area, target_area)
        metrics.complexity_score = calc_complexity_score(metrics.cut_tiles, metrics.total_tiles)
        metrics.efficiency_score = calc_efficiency_score(metrics)
        
        return metrics
        
    except Exception as e:
        raise RuntimeError(f"评估指标计算失败: {e}")


def calc_waste_ratio(waste_area: float, total_material_area: float) -> float:
    """
    计算材料浪费率
    
    Args:
        waste_area: 浪费面积
        total_material_area: 总材料面积
    
    Returns:
        浪费率 (0-1)
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验
    try:
        waste_area = float(waste_area)
        total_material_area = float(total_material_area)
    except (TypeError, ValueError):
        raise ValueError("面积参数必须为数值类型")
    
    if waste_area < 0:
        raise ValueError("浪费面积不能为负数")
    
    if total_material_area < 0:
        raise ValueError("总材料面积不能为负数")
    
    if total_material_area == 0:
        return 0.0 if waste_area == 0 else 1.0  # 特殊情况处理
    
    ratio = waste_area / total_material_area
    return max(0.0, min(1.0, ratio))


def calc_full_tile_ratio(full_tiles: int, total_tiles: int) -> float:
    """
    计算整砖比例
    
    Args:
        full_tiles: 整砖数量
        total_tiles: 总砖块数量
    
    Returns:
        整砖比例 (0-1)
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验
    try:
        full_tiles = int(full_tiles)
        total_tiles = int(total_tiles)
    except (TypeError, ValueError):
        raise ValueError("砖块数量必须为整数类型")
    
    if full_tiles < 0:
        raise ValueError("整砖数量不能为负数")
    
    if total_tiles < 0:
        raise ValueError("总砖块数量不能为负数")
    
    if full_tiles > total_tiles:
        raise ValueError("整砖数量不能超过总砖块数量")
    
    if total_tiles == 0:
        return 0.0
    
    ratio = full_tiles / total_tiles
    return max(0.0, min(1.0, ratio))


def calc_coverage_ratio(covered_area: float, target_area: float) -> float:
    """
    计算覆盖率
    
    Args:
        covered_area: 已覆盖面积
        target_area: 目标面积
    
    Returns:
        覆盖率 (0-1)
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验
    try:
        covered_area = float(covered_area)
        target_area = float(target_area)
    except (TypeError, ValueError):
        raise ValueError("面积参数必须为数值类型")
    
    if covered_area < 0:
        raise ValueError("已覆盖面积不能为负数")
    
    if target_area < 0:
        raise ValueError("目标面积不能为负数")
    
    if target_area == 0:
        return 1.0 if covered_area == 0 else 0.0  # 特殊情况处理
    
    if target_area <= 0:
        return 0.0
    ratio = covered_area / target_area
    # 覆盖率可能超过100%（重叠情况），但一般不限制上限
    return max(0.0, ratio)


def calc_complexity_score(cut_tiles: int, total_tiles: int) -> float:
    """
    计算施工复杂度评分
    
    Args:
        cut_tiles: 裁切砖块数量
        total_tiles: 总砖块数量
    
    Returns:
        复杂度评分 (0-1, 越低越好)
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验
    try:
        cut_tiles = int(cut_tiles)
        total_tiles = int(total_tiles)
    except (TypeError, ValueError):
        raise ValueError("砖块数量必须为整数类型")
    
    if cut_tiles < 0:
        raise ValueError("裁切砖数量不能为负数")
    
    if total_tiles < 0:
        raise ValueError("总砖块数量不能为负数")
    
    if cut_tiles > total_tiles:
        raise ValueError("裁切砖数量不能超过总砖块数量")
    
    if total_tiles == 0:
        return 0.0  # 没有砖块时复杂度为0
    
    # 基础复杂度：裁切砖比例
    cut_ratio = cut_tiles / total_tiles
    
    # 非线性变换：裁切砖越多，复杂度增长越快
    complexity = cut_ratio ** 0.7  # 指数可调整
    
    return max(0.0, min(1.0, complexity))


def calc_efficiency_score(metrics: EvaluationMetrics) -> float:
    """
    计算效率评分（综合考虑覆盖率和浪费率）
    
    Args:
        metrics: 评估指标对象
    
    Returns:
        效率评分 (0-1, 越高越好)
    """
    # 效率 = 覆盖率 * (1 - 浪费率)
    efficiency = metrics.coverage_ratio * (1.0 - metrics.waste_ratio)
    
    return max(0.0, min(1.0, efficiency))


def calc_composite_score(metrics: EvaluationMetrics, weights: Optional[Dict[str, float]] = None) -> float:
    """
    计算综合评分
    
    Args:
        metrics: 评估指标对象
        weights: 权重字典，包含各指标的权重
    
    Returns:
        综合评分 (0-1, 越高越好)
    
    Raises:
        ValueError: 当输入参数无效时
        RuntimeError: 当计算过程中发生错误时
    """
    # 输入校验
    if not isinstance(metrics, EvaluationMetrics):
        raise ValueError("评估指标必须为EvaluationMetrics类型")
    
    # 默认权重
    if weights is None:
        weights = {
            'coverage_ratio': 0.30,
            'waste_ratio': 0.25,
            'full_tile_ratio': 0.25,
            'complexity_score': 0.20
        }
    
    # 权重校验
    if not isinstance(weights, dict):
        raise ValueError("权重必须为字典类型")
    
    # 检查权重值的有效性
    valid_keys = {'coverage_ratio', 'waste_ratio', 'full_tile_ratio', 'complexity_score'}
    
    # 创建一个新的、只包含有效键的权重字典
    filtered_weights = {}
    for key in valid_keys:
        if key in weights:
            try:
                value = float(weights[key])
                if value < 0:
                    raise ValueError(f"权重值不能为负数: {key}={value}")
                filtered_weights[key] = value
            except (TypeError, ValueError) as e:
                raise ValueError(f"权重值必须为非负数值: {key}={weights[key]}, 错误: {e}")

    # 检查权重总和
    total_weight = sum(filtered_weights.values())
    if abs(total_weight - 1.0) > 1e-6:
        raise ValueError(f"权重总和必须为1.0，当前为{total_weight}")
    
    try:
        # 计算加权平均分
        # 注意：浪费率和复杂度需要反向计算（越低越好）
        score = (
            metrics.coverage_ratio * filtered_weights.get('coverage_ratio', 0.0) +
            (1 - metrics.waste_ratio) * filtered_weights.get('waste_ratio', 0.0) +
            metrics.full_tile_ratio * filtered_weights.get('full_tile_ratio', 0.0) +
            (1 - metrics.complexity_score) * filtered_weights.get('complexity_score', 0.0)
        )
        
        # 归一化权重
        if total_weight > 1e-9: # 避免除以零
            score = score / total_weight
        
        # 保存综合评分
        metrics.composite_score = max(0.0, min(1.0, score))
        
        return metrics.composite_score
        
    except Exception as e:
        raise RuntimeError(f"综合评分计算失败: {e}")


def evaluate_layout_quality(layout: TileLayout, target_polygon: List[Tuple[float, float]], 
                           tile_width: float, tile_height: float,
                           weights: Optional[Dict[str, float]] = None) -> EvaluationMetrics:
    """
    评估布局方案质量（完整评估流程）
    
    Args:
        layout: 砖块布局结果
        target_polygon: 目标多边形
        tile_width, tile_height: 标准砖块尺寸
        weights: 评分权重
    
    Returns:
        完整的评估指标
    
    Raises:
        ValueError: 当输入参数无效时
        RuntimeError: 当评估过程中发生错误时
    """
    try:
        # 计算基础指标
        metrics = calc_metrics(layout, target_polygon, tile_width, tile_height)
        
        # 特殊情况处理：零面积或空布局
        if metrics.total_area == 0:
            print("警告: 目标区域面积为零，评估结果可能不准确")
            # 设置默认评分
            metrics.composite_score = 0.0
            return metrics
        
        if metrics.total_tiles == 0:
            print("警告: 没有砖块在布局中，评估结果可能不准确")
            # 设置默认评分
            metrics.composite_score = 0.0
            return metrics
        
        # 计算综合评分
        calc_composite_score(metrics, weights)
        
        return metrics
        
    except Exception as e:
        raise RuntimeError(f"布局质量评估失败: {e}")


def compare_layouts(layouts: List[Tuple[TileLayout, str]], 
                   target_polygon: List[Tuple[float, float]], 
                   tile_width: float, tile_height: float,
                   weights: Optional[Dict[str, float]] = None) -> List[Tuple[EvaluationMetrics, str]]:
    """
    比较多个布局方案
    
    Args:
        layouts: 布局方案列表，每个元素为 (layout, description)
        target_polygon: 目标多边形
        tile_width, tile_height: 标准砖块尺寸
        weights: 评分权重
    
    Returns:
        评估结果列表，按综合评分降序排列
    """
    results = []
    
    for layout, description in layouts:
        metrics = evaluate_layout_quality(layout, target_polygon, tile_width, tile_height, weights)
        results.append((metrics, description))
    
    # 按综合评分降序排列
    results.sort(key=lambda x: x[0].composite_score, reverse=True)
    
    return results


def generate_evaluation_report(metrics: dict, description: str = "") -> str:
    """
    生成评估报告

    Args:
        metrics: 评估指标 (字典)
        description: 方案描述

    Returns:
        格式化的评估报告
    """
    report = []

    if description:
        report.append(f"方案描述: {description}")
        report.append("=" * 50)

    # 从 metrics 字典中安全地获取 'statistics' 子字典
    stats = metrics.get('statistics', {})

    report.append("评估指标:")
    report.append(f"  综合评分: {metrics.get('composite_score', 0):.3f}")
    report.append(f"  材料浪费率: {metrics.get('waste_ratio', 0):.1%}")
    report.append(f"  整砖比例: {metrics.get('full_tile_ratio', 0):.1%}")
    report.append(f"  覆盖率: {metrics.get('coverage_ratio', 0):.1%}")
    report.append(f"  复杂度评分: {metrics.get('complexity_score', 0):.3f}")
    report.append(f"  效率评分: {metrics.get('efficiency_score', 0):.3f}")

    report.append("\n详细统计:")
    report.append(f"  目标面积: {stats.get('total_area', 0):.2f} cm²")
    report.append(f"  覆盖面积: {stats.get('covered_area', 0):.2f} cm²")
    report.append(f"  整砖面积: {stats.get('full_tile_area', 0):.2f} cm²")
    report.append(f"  裁切砖面积: {stats.get('cut_tile_area', 0):.2f} cm²")
    report.append(f"  浪费面积: {stats.get('waste_area', 0):.2f} cm²")

    report.append("\n砖块统计:")
    report.append(f"  总砖块数: {stats.get('total_tiles', 0)}")
    report.append(f"  整砖数: {stats.get('full_tiles', 0)}")
    report.append(f"  裁切砖数: {stats.get('cut_tiles', 0)}")

    return "\n".join(report)


def check_quality_thresholds(metrics: EvaluationMetrics, 
                           thresholds: Optional[Dict[str, float]] = None) -> Dict[str, bool]:
    """
    检查质量阈值
    
    Args:
        metrics: 评估指标
        thresholds: 质量阈值字典
    
    Returns:
        各指标是否达标的字典
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验
    if not isinstance(metrics, EvaluationMetrics):
        raise ValueError("评估指标必须为EvaluationMetrics类型")
    
    # 默认阈值（基于原型计划的目标）
    if thresholds is None:
        thresholds = {
            'max_waste': 0.10,
            'min_full_tile_ratio': 0.85,
            'min_coverage': 0.95,
            'max_complexity': 0.20
        }
    
    # 阈值校验
    if not isinstance(thresholds, dict):
        raise ValueError("阈值必须为字典类型")
    
    # 检查阈值值的有效性
    valid_threshold_keys = {
        'max_waste', 'min_full_tile_ratio',
        'min_coverage', 'max_complexity'
    }
    
    for key, value in thresholds.items():
        if key not in valid_threshold_keys:
            print(f"警告: 未知的阈值键: {key}")
            continue
        
        try:
            value = float(value)
            if not (0 <= value <= 1):
                raise ValueError(f"阈值应在[0,1]范围内: {key}={value}")
            thresholds[key] = value
        except (TypeError, ValueError):
            print(f"警告: 阈值必须为数值: {key}={value}")
            raise ValueError(f"阈值必须为数值: {key}={value}")
    
    results = {}
    
    try:
        # 检查各项指标
        results['waste_ratio_ok'] = metrics.waste_ratio <= thresholds.get('max_waste', 1.0)
        results['full_tile_ratio_ok'] = metrics.full_tile_ratio >= thresholds.get('min_full_tile_ratio', 0.0)
        results['coverage_ratio_ok'] = metrics.coverage_ratio >= thresholds.get('min_coverage', 0.0)
        results['complexity_ok'] = metrics.complexity_score <= thresholds.get('max_complexity', 1.0)
        
        # 特殊情况处理
        if metrics.total_area == 0 or metrics.total_tiles == 0:
            print("警告: 零面积或空布局，质量检查结果可能不准确")
            # 对于特殊情况，设置为不达标
            for key in results:
                results[key] = False
        
        # 综合达标情况
        results['all_ok'] = all(results.values())
        
        return results
        
    except Exception as e:
        print(f"警告: 质量阈值检查失败: {e}")
        # 返回安全的默认结果
        return {
            'waste_ratio_ok': False,
            'full_tile_ratio_ok': False,
            'coverage_ratio_ok': False,
            'complexity_ok': False,
            'all_ok': False
        }



