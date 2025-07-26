"""
网格生成器模块

支持规则网格和自适应网格生成，为砖块铺装提供基础网格结构。
包含方向场引导的自适应网格生成算法。
"""

import numpy as np
import math
from typing import List, Dict, Tuple, Optional, Union, Generator
from .geometry_utils import (
    is_point_in_poly, polygon_bounds, create_rectangle_bounds, distance_point_to_point
)
from .direction_field import DirectionField, create_boundary_field
from shapely.geometry import Polygon as ShapelyPolygon

class GridCell:
    """网格单元类"""
    
    def __init__(self, centroid: Tuple[float, float], bounds: List[Tuple[float, float]], 
                 width: float, height: float, angle: float = 0.0):
        self.centroid = centroid
        self.bounds = bounds  # 四个角点坐标
        self.width = width
        self.height = height
        self.angle = angle  # 旋转角度（弧度）
        self.type = 'regular'  # 'regular', 'partial', 'cut'
        
    def to_dict(self) -> Dict:
        """转换为字典格式"""
        return {
            'centroid': self.centroid,
            'bounds': self.bounds,
            'width': self.width,
            'height': self.height,
            'angle': self.angle,
            'type': self.type
        }


def generate_regular_grid(polygon: List[Tuple[float, float]],
                         tile_width: float, tile_height: float,
                         gap: float = 0.0,
                         offset_x: float = 0.0, offset_y: float = 0.0,
                         angle: float = 0.0,
                         target_shapely_polygon: Optional[ShapelyPolygon] = None) -> Generator[GridCell, None, None]:
    """
    生成规则矩形网格
    
    Args:
        polygon: 目标多边形顶点列表
        tile_width, tile_height: 砖块尺寸
        gap: 砖缝间隙
        offset_x, offset_y: 起始偏移
        angle: 网格旋转角度（弧度）
    
    Returns:
        网格单元列表
    
    Raises:
        ValueError: 当输入参数无效时
        RuntimeError: 当网格生成失败时
    """
    # 输入校验
    if not isinstance(polygon, list) or len(polygon) < 3:
        raise ValueError("多边形至少需要3个顶点")
    
    # 校验多边形顶点
    for i, vertex in enumerate(polygon):
        if not isinstance(vertex, (tuple, list)) or len(vertex) != 2:
            raise ValueError(f"顶点{i}必须为包含2个元素的元组或列表")
        try:
            x, y = float(vertex[0]), float(vertex[1])
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError(f"顶点{i}坐标必须为有效的数值")
        except (TypeError, ValueError) as e:
            raise ValueError(f"顶点{i}坐标无效: {e}")
    
    # 校验网格参数
    try:
        tile_width = float(tile_width)
        tile_height = float(tile_height)
        gap = float(gap)
        offset_x = float(offset_x)
        offset_y = float(offset_y)
        angle = float(angle)
        
        if tile_width <= 0 or tile_height <= 0:
            raise ValueError("网格单元尺寸必须为正数")
        
        if gap < 0:
            raise ValueError("间隙不能为负数")
            
        if not all(math.isfinite(x) for x in [tile_width, tile_height, gap, offset_x, offset_y, angle]):
            raise ValueError("所有参数必须为有效的数值")
            
    except (TypeError, ValueError) as e:
        raise ValueError(f"网格参数无效: {e}")
    
    try:
        # 计算多边形边界框
        min_x, min_y, max_x, max_y = polygon_bounds(polygon)
        
        # 考虑旋转的扩展边界
        if angle != 0:
            # 精确计算旋转后的边界框
            min_x, min_y, max_x, max_y = _calculate_rotated_bounds(
                min_x, min_y, max_x, max_y, angle, tile_width, tile_height
            )
        
        # 网格步长
        step_x = tile_width + gap
        step_y = tile_height + gap
        
        # 修正偏移量，确保其值在 [0, step) 范围内，防止起始点超出边界
        if step_x > 0:
            offset_x = offset_x % step_x
        if step_y > 0:
            offset_y = offset_y % step_y
        
        # 起始点
        start_x = min_x + offset_x
        start_y = min_y + offset_y
        
    except Exception as e:
        raise RuntimeError(f"网格边界计算失败: {e}")
    
    
    try:
        # 如果没有提供预计算的Shapely对象，则在这里创建
        if target_shapely_polygon is None:
            target_shapely_polygon = ShapelyPolygon(polygon)

        # 生成网格点
        y = start_y
        row_count = 0
        max_rows = int((max_y - start_y) / step_y) + 100  # 防止无限循环
        
        while y <= max_y and row_count < max_rows:
            x = start_x
            col_count = 0
            max_cols = int((max_x - start_x) / step_x) + 100  # 防止无限循环
            
            while x <= max_x and col_count < max_cols:
                try:
                    # 创建网格单元
                    cell = create_grid_cell(x, y, tile_width, tile_height, angle)
                    
                    # 检查网格单元是否与多边形相交
                    if cell_intersects_polygon(cell, polygon, target_shapely_polygon):
                        yield cell
                        
                except Exception as cell_error:
                    # 记录单个网格单元创建失败，但继续处理其他单元
                    print(f"警告: 网格单元创建失败 ({x}, {y}): {cell_error}")
                
                x += step_x
                col_count += 1
                
            y += step_y
            row_count += 1
            
    except Exception as e:
        raise RuntimeError(f"网格生成过程中发生错误: {e}")
    


def create_grid_cell(center_x: float, center_y: float, 
                    width: float, height: float, angle: float = 0.0) -> GridCell:
    """
    创建单个网格单元
    
    Args:
        center_x, center_y: 中心点坐标
        width, height: 单元尺寸
        angle: 旋转角度（弧度）
    
    Returns:
        网格单元对象
    """
    # 使用统一的几何工具函数计算边界点
    bounds = create_rectangle_bounds(center_x, center_y, width, height, angle)
    
    return GridCell(
        centroid=(center_x, center_y),
        bounds=bounds,
        width=width,
        height=height,
        angle=angle
    )


def cell_intersects_polygon(cell: GridCell, target_polygon: List[Tuple[float, float]],
                            target_shapely_polygon: Optional[ShapelyPolygon] = None) -> bool:
    """
    使用Shapely检查网格单元是否与多边形相交，更精确。
    
    Args:
        cell: 网格单元
        target_polygon: 目标多边形顶点列表 (用于旧的is_point_in_poly)
        target_shapely_polygon: 预先创建的Shapely多边形对象（为了性能）
    
    Returns:
        True表示相交
    """
    # 为了性能，调用者应该预先创建Shapely多边形
    if target_shapely_polygon is None:
        target_shapely_polygon = ShapelyPolygon(target_polygon)

    # 创建网格单元的Shapely多边形
    cell_polygon = ShapelyPolygon(cell.bounds)
    
    # 使用Shapely进行精确的相交判断
    return cell_polygon.intersects(target_shapely_polygon)


def generate_adaptive_grid(polygon: List[Tuple[float, float]],
                          tile_width: float,
                          tile_height: float,
                          direction_field: Optional[DirectionField] = None) -> Generator[GridCell, None, None]:
    """
    生成自适应网格
    
    Args:
        polygon: 多边形顶点列表
        tile_width, tile_height: 基础网格尺寸
        direction_field: 方向场对象，用于控制网格方向和密度
    
    Returns:
        网格单元列表
    
    Raises:
        ValueError: 当输入参数无效时
        RuntimeError: 当网格生成失败时
    """
    # 输入校验
    if not isinstance(polygon, list) or len(polygon) < 3:
        raise ValueError("多边形至少需要3个顶点")
    
    # 校验多边形顶点
    for i, vertex in enumerate(polygon):
        if not isinstance(vertex, (tuple, list)) or len(vertex) != 2:
            raise ValueError(f"顶点{i}必须为包含2个元素的元组或列表")
        try:
            x, y = float(vertex[0]), float(vertex[1])
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError(f"顶点{i}坐标必须为有效的数值")
        except (TypeError, ValueError) as e:
            raise ValueError(f"顶点{i}坐标无效: {e}")
    
    # 校验网格参数
    try:
        tile_width = float(tile_width)
        tile_height = float(tile_height)
        
        if tile_width <= 0 or tile_height <= 0:
            raise ValueError("网格单元尺寸必须为正数")
        
        if not (math.isfinite(tile_width) and math.isfinite(tile_height)):
            raise ValueError("网格尺寸必须为有效的数值")
            
    except (TypeError, ValueError) as e:
        raise ValueError(f"网格参数无效: {e}")
    
    try:
        # 如果没有密度场，使用规则网格
        if direction_field is None:
            # Since generate_regular_grid is now a generator, we can yield from it.
            yield from generate_regular_grid(polygon, tile_width, tile_height)
            return
        
        # 计算多边形边界框
        min_x, min_y, max_x, max_y = polygon_bounds(polygon)
        
        # 如果没有提供方向场，创建默认的边界方向场
        if direction_field is None:
            direction_field = create_boundary_field(polygon, smoothing_factor=1.0, cache_resolution=30)
        
        # 基础采样步长
        base_step = min(tile_width, tile_height) * 0.6
        
        
        # 生成自适应网格
        y = min_y
        row_count = 0
        
        while y <= max_y and row_count < 1000:  # 防止无限循环
            x = min_x
            col_count = 0
            
            while x <= max_x and col_count < 1000:  # 防止无限循环
                # 检查点是否在多边形内
                if is_point_in_poly(x, y, polygon):
                    try:
                        # 根据方向场获取密度和方向
                        density = direction_field.get_density(x, y)
                        direction = direction_field.get_direction(x, y)
                        
                        # 根据密度调整网格单元尺寸
                        density_factor = max(0.5, min(1.5, density))  # 限制密度因子范围
                        current_width = tile_width * density_factor
                        current_height = tile_height * density_factor
                        
                        # 创建带方向的网格单元
                        cell = create_grid_cell(x, y, current_width, current_height, direction)
                        
                        # 验证单元是否与多边形相交
                        if cell_intersects_polygon(cell, polygon):
                            yield cell
                            
                    except Exception as cell_error:
                        print(f"警告: 自适应网格单元创建失败 ({x}, {y}): {cell_error}")
                
                # 根据密度调整采样步长
                try:
                    local_density = direction_field.get_density(x, y)
                    # 密度高的地方采样更密集
                    adaptive_step = base_step / max(0.5, local_density)
                    x += adaptive_step
                except:
                    x += base_step
                    
                col_count += 1
                
            y += base_step
            row_count += 1
            
    except Exception as e:
        raise RuntimeError(f"自适应网格生成过程中发生错误: {e}")
    


def optimize_grid_layout(grid_cells: List[GridCell],
                        polygon: List[Tuple[float, float]]) -> List[GridCell]:
    """
    优化网格布局，减少重叠和间隙
    
    Args:
        grid_cells: 初始网格单元列表
        polygon: 目标多边形
    
    Returns:
        优化后的网格单元列表
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验
    if not isinstance(grid_cells, list):
        raise ValueError("网格单元必须为列表")
    
    if not polygon or len(polygon) < 3:
        raise ValueError("多边形至少需要3个顶点")
    
    if not grid_cells:
        return []
    
    print(f"[GRID_OPT] 开始优化 {len(grid_cells)} 个网格单元")
    
    # 第1步：检测和移除重叠单元
    optimized_cells = _remove_overlapping_cells(grid_cells)
    print(f"[GRID_OPT] 移除重叠后剩余 {len(optimized_cells)} 个单元")
    
    # 第2步：调整位置优化覆盖
    optimized_cells = _adjust_cell_positions(optimized_cells, polygon)
    print(f"[GRID_OPT] 位置调整后有 {len(optimized_cells)} 个单元")
    
    # 第3步：填充间隙（可选）
    if len(optimized_cells) > 0:
        filled_cells = _fill_gaps(optimized_cells, polygon)
        print(f"[GRID_OPT] 间隙填充后有 {len(filled_cells)} 个单元")
        optimized_cells = filled_cells
    
    print(f"[GRID_OPT] 优化完成，最终 {len(optimized_cells)} 个单元")
    return optimized_cells


def _calculate_rotated_bounds(min_x: float, min_y: float, max_x: float, max_y: float, 
                             angle: float, tile_width: float, tile_height: float) -> Tuple[float, float, float, float]:
    """
    精确计算旋转后的边界框
    
    Args:
        min_x, min_y, max_x, max_y: 原始边界框
        angle: 旋转角度（弧度）
        tile_width, tile_height: 砖块尺寸（用于额外边距）
    
    Returns:
        旋转后的边界框 (min_x, min_y, max_x, max_y)
    """
    # 计算原始边界框的四个角点
    corners = [
        (min_x, min_y),  # 左下
        (max_x, min_y),  # 右下
        (max_x, max_y),  # 右上
        (min_x, max_y)   # 左上
    ]
    
    # 计算旋转中心（边界框中心）
    center_x = (min_x + max_x) / 2
    center_y = (min_y + max_y) / 2
    
    # 旋转每个角点
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    
    rotated_corners = []
    for x, y in corners:
        # 平移到原点
        dx = x - center_x
        dy = y - center_y
        
        # 旋转
        new_x = dx * cos_a - dy * sin_a
        new_y = dx * sin_a + dy * cos_a
        
        # 平移回去
        rotated_corners.append((new_x + center_x, new_y + center_y))
    
    # 计算旋转后的边界框
    rotated_xs = [corner[0] for corner in rotated_corners]
    rotated_ys = [corner[1] for corner in rotated_corners]
    
    new_min_x = min(rotated_xs)
    new_max_x = max(rotated_xs)
    new_min_y = min(rotated_ys)
    new_max_y = max(rotated_ys)
    
    # 添加额外边距以确保完全覆盖（考虑砖块尺寸）
    margin = max(tile_width, tile_height) * 0.5
    
    return (
        new_min_x - margin,
        new_min_y - margin,
        new_max_x + margin,
        new_max_y + margin
    )


def _remove_overlapping_cells(grid_cells: List[GridCell]) -> List[GridCell]:
    """
    移除重叠的网格单元
    
    Args:
        grid_cells: 网格单元列表
    
    Returns:
        移除重叠后的网格单元列表
    """
    if not grid_cells:
        return []
    
    # 简化策略：按中心点距离检测重叠
    non_overlapping = []
    overlap_threshold = 10.0  # 最小距离阈值
    
    for cell in grid_cells:
        is_overlapping = False
        cx, cy = cell.centroid
        
        for existing_cell in non_overlapping:
            ex, ey = existing_cell.centroid
            distance = distance_point_to_point((cx, cy), (ex, ey))
            
            if distance < overlap_threshold:
                is_overlapping = True
                break
        
        if not is_overlapping:
            non_overlapping.append(cell)
    
    return non_overlapping


def _adjust_cell_positions(grid_cells: List[GridCell], polygon: List[Tuple[float, float]]) -> List[GridCell]:
    """
    调整网格单元位置优化覆盖
    
    Args:
        grid_cells: 网格单元列表
        polygon: 目标多边形
    
    Returns:
        调整后的网格单元列表
    """
    # 简化实现：保持原有位置，但检查是否仍在多边形内
    adjusted_cells = []
    
    for cell in grid_cells:
        cx, cy = cell.centroid
        
        # 检查中心点是否在多边形内
        if is_point_in_poly(cx, cy, polygon):
            adjusted_cells.append(cell)
        else:
            # 尝试微调位置（简化版本）
            adjustment_offsets = [
                (5, 0), (-5, 0), (0, 5), (0, -5),
                (3, 3), (-3, 3), (3, -3), (-3, -3)
            ]
            
            adjusted = False
            for dx, dy in adjustment_offsets:
                new_cx, new_cy = cx + dx, cy + dy
                if is_point_in_poly(new_cx, new_cy, polygon):
                    # 创建调整后的单元
                    new_bounds = create_rectangle_bounds(new_cx, new_cy, cell.width, cell.height, cell.angle)
                    adjusted_cell = GridCell(
                        centroid=(new_cx, new_cy),
                        bounds=new_bounds,
                        width=cell.width,
                        height=cell.height,
                        angle=cell.angle
                    )
                    adjusted_cells.append(adjusted_cell)
                    adjusted = True
                    break
            
            # 如果无法调整，则丢弃该单元
            if not adjusted:
                continue
    
    return adjusted_cells


def _fill_gaps(grid_cells: List[GridCell], polygon: List[Tuple[float, float]]) -> List[GridCell]:
    """
    填充网格间隙
    
    Args:
        grid_cells: 现有网格单元列表
        polygon: 目标多边形
    
    Returns:
        填充后的网格单元列表
    """
    if not grid_cells:
        return []
    
    # 简化实现：不进行间隙填充，直接返回原列表
    # 在实际应用中，可以实现更复杂的间隙检测和填充算法
    return grid_cells
