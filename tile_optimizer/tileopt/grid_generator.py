"""
网格生成器模块

支持规则网格和自适应网格生成，为砖块铺装提供基础网格结构。
包含方向场引导的自适应网格生成算法。
"""

import numpy as np
import math
import logging
from typing import List, Dict, Tuple, Optional, Union, Generator, Callable
from collections import deque
from .geometry_utils import (
    is_point_in_poly,
    polygon_bounds,
    create_rectangle_bounds,
    distance_point_to_point,
    rotate_point,
    rotate_polygon_around_center
)
from .direction_field import DirectionField, create_boundary_field
from .geometry_adapter import get_geometry_adapter, OCCAdapter

# Import the new scanline scheduler
from .geom_occ.occ_scanline import scanline_fill_face_dual
from .geom_occ.occ_utils import to_world_cs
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
                         angle: float = 0.0) -> Generator[GridCell, None, None]:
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
        
        # 网格步长
        step_x = tile_width + gap
        step_y = tile_height + gap
        
        # 修正偏移量，确保其值在 [0, step) 范围内，防止起始点超出边界
        if step_x > 0:
            offset_x = offset_x % step_x
        if step_y > 0:
            offset_y = offset_y % step_y
        
        # 计算多边形中心，用于坐标旋转
        center_x = sum(v[0] for v in polygon) / len(polygon)
        center_y = sum(v[1] for v in polygon) / len(polygon)

        # 起始点
        start_x = min_x + offset_x
        start_y = min_y + offset_y
        
    except Exception as e:
        raise RuntimeError(f"网格边界计算失败: {e}")
    
    
    try:
        adapter = get_geometry_adapter('pythonocc')
        target_occ_polygon = adapter.create_polygon(polygon)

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
                    # 计算当前网格中心点在世界坐标系中的位置
                    if angle != 0.0:
                        world_x, world_y = rotate_point((x, y), (center_x, center_y), angle)
                    else:
                        world_x, world_y = x, y

                    # 创建网格单元（其自身形状已通过 angle 参数旋转）
                    cell = create_grid_cell(world_x, world_y, tile_width, tile_height, angle)
                    
                    # 使用适配器检查网格单元是否与多边形相交
                    cell_occ_object = adapter.create_rectangle(
                        center=cell.centroid,
                        width=cell.width,
                        height=cell.height,
                        angle=cell.angle
                    )
                    if adapter.intersects(cell_occ_object, target_occ_polygon):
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


def generate_regular_grid_for_shapely_pyclipper(polygon: List[Tuple[float, float]],
                                                 tile_width: float, tile_height: float,
                                                 gap: float = 0.0,
                                                 offset_x: float = 0.0, offset_y: float = 0.0,
                                                 angle: float = 0.0) -> Generator[GridCell, None, None]:
    """
    生成规则矩形网格 (Shapely/Pyclipper 版本) - V3 修复旋转BUG

    采用"反向旋转"策略，将求交问题转换为轴对齐问题，以正确处理旋转。
    此版本将所有旋转逻辑内聚到函数内部，不再依赖调用者。
    """
    # --- 1. 输入校验 ---
    if not isinstance(polygon, list) or len(polygon) < 3:
        raise ValueError("多边形至少需要3个顶点")
    # (其他校验保持不变) ...

    # --- 2. 计算旋转中心和反向旋转后的多边形 ---
    try:
        # 2.1. 计算原始多边形的质心，作为唯一的旋转中心
        original_polygon_obj = ShapelyPolygon(polygon)
        centroid = original_polygon_obj.centroid
        rotation_center = (centroid.x, centroid.y)

        # 2.2. 如果有旋转角度，则将原始多边形进行“反向旋转”，得到一个用于生成轴对齐网格的多边形
        if angle != 0.0:
            polygon_for_grid_coords = rotate_polygon_around_center(polygon, -angle)
            polygon_for_grid = ShapelyPolygon(polygon_for_grid_coords)
        else:
            polygon_for_grid_coords = polygon
            polygon_for_grid = original_polygon_obj

        # 2.3. 在“反向旋转”后的坐标系中计算边界框
        min_x, min_y, max_x, max_y = polygon_for_grid.bounds

        # 网格步长
        step_x = tile_width + gap
        step_y = tile_height + gap

        # --- V4 FIX: 扩大迭代范围并修正起点计算逻辑 ---
        # 为了捕捉到所有可能与边界相交的砖块，我们需要在一个比多边形
        # 边界框更大的范围内生成网格点。
        iter_min_x = min_x - tile_width
        iter_max_x = max_x + tile_width
        iter_min_y = min_y - tile_height
        iter_max_y = max_y + tile_height

        # 修正偏移量，使其成为网格的“相位”，独立于多边形位置
        phase_x = offset_x % step_x if step_x > 0 else 0
        phase_y = offset_y % step_y if step_y > 0 else 0

        # 计算循环的真实起点。这需要找到第一个大于等于迭代起点的网格线。
        # n_start * step_x + phase_x >= iter_min_x
        # n_start >= (iter_min_x - phase_x) / step_x
        if step_x > 0:
            n_start_x = math.floor((iter_min_x - phase_x) / step_x)
            start_x = phase_x + n_start_x * step_x
        else:
            start_x = iter_min_x

        if step_y > 0:
            n_start_y = math.floor((iter_min_y - phase_y) / step_y)
            start_y = phase_y + n_start_y * step_y
        else:
            start_y = iter_min_y

    except Exception as e:
        raise RuntimeError(f"网格边界计算失败: {e}")

    # --- 3. 生成轴对齐网格并测试 ---
    try:
        y = start_y
        while y <= iter_max_y:
            x = start_x
            while x <= iter_max_x:
                try:
                    # 在轴对齐空间中创建砖块
                    cell_bounds_aligned = create_rectangle_bounds(x, y, tile_width, tile_height, 0.0)
                    cell_polygon_aligned = ShapelyPolygon(cell_bounds_aligned)

                    # 在轴对齐空间中进行高效的相交测试
                    if polygon_for_grid.intersects(cell_polygon_aligned):
                        
                        # 将轴对齐坐标系中的点 (x, y) 旋转回原始世界坐标系
                        # 使用步骤 2.1 中计算的原始质心作为旋转中心
                        if angle != 0.0:
                            world_cx, world_cy = rotate_point((x, y), rotation_center, angle)
                        else:
                            world_cx, world_cy = x, y

                        # 使用世界坐标和原始角度创建最终的 GridCell
                        final_cell = create_grid_cell(
                            center_x=world_cx,
                            center_y=world_cy,
                            width=tile_width,
                            height=tile_height,
                            angle=angle
                        )
                        yield final_cell

                except Exception as cell_error:
                    logging.warning(f"网格单元创建失败 ({x}, {y}): {cell_error}")

                x += step_x
            y += step_y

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


def generate_grid_from_polygons_occ(
    outer_polygon: List[Tuple[float, float]],
    inner_polygons: Optional[List[List[Tuple[float, float]]]] = None,
    spec: object = None,  # Using object as a placeholder for the real GridSpec class
    progress_callback: Optional[Callable] = None
) -> Generator[GridCell, None, None]:
    log = logging.getLogger(__name__)
    log.debug(f"Generating grid for outer_polygon: {outer_polygon}")
    if inner_polygons:
        log.debug(f"with inner_polygons: {inner_polygons}")
    """
    Generates a grid of cells based on an outer polygon and optional inner polygons (holes)
    using the robust OCC-based dual-engine scanline algorithm.

    This is the new primary entry point for grid generation.

    :param outer_polygon: A list of (x, y) tuples defining the outer boundary.
    :param inner_polygons: A list of lists of (x, y) tuples, each defining a hole.
    :param spec: A GridSpec object containing all parameters for grid generation.
    :return: A generator yielding GridCell objects.
    """
    adapter = OCCAdapter()

    # 1. Convert input polygons to OCC wires
    try:
        outer_wire = adapter.create_wire(outer_polygon)
        inner_wires = [adapter.create_wire(p) for p in inner_polygons] if inner_polygons else []
    except Exception as e:
        log.error(f"Failed to create OCC wires from input polygons. Outer: {outer_polygon}, Inner: {inner_polygons}", exc_info=True)
        raise ValueError(f"Failed to create OCC wires from input polygons: {e}")

    # 2. Build the final OCC face with holes
    try:
        target_face = adapter.create_face(outer_wire, inner_wires)
    except Exception as e:
        log.error(f"Failed to build OCC face from wires. Outer: {outer_polygon}, Inner: {inner_polygons}", exc_info=True)
        raise RuntimeError(f"Failed to build OCC face from wires: {e}")

    # 3. Call the dual-engine scanline filler
    # The spec object is passed directly as it contains all necessary parameters.
    grid_indices_generator = scanline_fill_face_dual(target_face, spec, progress_callback=progress_callback)

    # 4. Convert grid indices back to GridCell objects
    # This requires a function to convert (i, j) indices to world coordinates,
    # which should be part of the GridSpec or a utility function.
    
    trsf = to_world_cs(spec)

    for i, j in grid_indices_generator:
        # Calculate center point in grid coordinate system
        cx_grid = (i + 0.5) * spec.cell_w + spec.offset_x
        cy_grid = (j + 0.5) * spec.cell_h + spec.offset_y
        
        # Transform center point to world coordinate system
        pnt_grid = adapter.create_point(cx_grid, cy_grid)
        pnt_world = adapter.transform_point(pnt_grid, trsf)
        cx_world, cy_world, _ = adapter.get_point_coordinates(pnt_world)

        # 由于在坐标变换阶段已经包含了旋转信息，此处若再将
        # `spec.angle` 传入 `create_grid_cell` 将导致边界再被旋转一次。
        # 为避免“双重旋转”，此处仅使用 0 作为 bounds 计算的角度，
        # 然后再单独记录原始角度。
        cell = create_grid_cell(
            center_x=cx_world,
            center_y=cy_world,
            width=spec.cell_w,
            height=spec.cell_h,
            angle=0.0  # 避免重复旋转
        )
        # 持续保留网格方向信息，供后续算法/渲染使用
        cell.angle = spec.angle
        yield cell
