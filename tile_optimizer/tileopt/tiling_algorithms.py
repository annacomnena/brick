"""
铺砖算法模块

实现核心的砖块铺装算法，包括：
1. simulate_layout - 基于网格的砖块布局模拟
2. clip_edge_tile - 边缘砖块裁切
3. paving_layout - 顺边界推进算法
"""

import numpy as np
import math
from typing import List, Dict, Tuple, Optional, Union
from .geometry_utils import (
    is_point_in_poly, polygon_area, segment_intersection, 
    polygon_bounds, distance_point_to_line, create_rectangle_bounds
)
from .grid_generator import GridCell, generate_regular_grid
from shapely.geometry import Polygon as ShapelyPolygon


class TileLayout:
    """砖块布局结果类 (V2 - 内存优化)"""
    
    def __init__(self, origin: Tuple[float, float] = (0.0, 0.0), angle: float = 0.0,
                 tile_width: float = 0.0, tile_height: float = 0.0):
        # 使用列表临时存储，最后转换为NumPy数组
        self._full_tiles_buffer = []
        self.np_full_tiles = np.empty((0, 3), dtype=np.float32) # (centroid_x, centroid_y, angle)
        
        # V3优化: 不再存储裁切砖块列表，只存储统计数据
        self.cut_tiles_area = 0.0 # 裁切砖块总面积
        self.total_area = 0.0     # 总面积
        self.waste_area = 0.0     # 浪费面积
        self.complexity = 0       # 复杂度（裁切块数量）
        
        # 布局元数据
        self.origin = origin      # 原始多边形在WCS中的原点 (单位: cm)
        self.angle = angle        # 原始多边形在WCS中的旋转角度 (弧度)
        self.tile_width = tile_width
        self.tile_height = tile_height

    def add_full_tile(self, centroid: Tuple[float, float], angle: float):
        """添加完整砖块的核心信息到缓冲区"""
        self._full_tiles_buffer.append([centroid[0], centroid[1], angle])

    def add_cut_tile(self, tile: Dict):
        """
        V3优化: 添加裁切砖块时，只更新统计数据，不存储对象本身。
        """
        self.cut_tiles_area += tile.get('area', 0.0)
        self.complexity += 1

    def finalize(self):
        """将缓冲区数据转换为NumPy数组，在布局模拟结束时调用"""
        if self._full_tiles_buffer:
            self.np_full_tiles = np.array(self._full_tiles_buffer, dtype=np.float32)
            self._full_tiles_buffer = [] # 清空缓冲区

    def get_full_tile_count(self) -> int:
        """获取完整砖块数量"""
        return self.np_full_tiles.shape[0]

    def get_cut_tile_count(self) -> int:
        """获取裁切砖块数量"""
        return self.complexity

    def get_total_tiles(self) -> int:
        """获取砖块总数"""
        return self.get_full_tile_count() + self.get_cut_tile_count()

    def get_full_tile_ratio(self) -> float:
        """获取整砖比例"""
        total = self.get_total_tiles()
        if total == 0:
            return 0.0
        return self.get_full_tile_count() / total

    def get_full_tile_at(self, index: int) -> Dict:
        """根据索引获取一个完整砖块的完整字典信息（动态计算）"""
        if index >= self.get_full_tile_count():
            raise IndexError("Tile index out of range.")
        
        centroid_x, centroid_y, angle = self.np_full_tiles[index].astype(float)
        
        return {
            'type': 'full',
            'centroid': (centroid_x, centroid_y),
            'bounds': create_rectangle_bounds(centroid_x, centroid_y, self.tile_width, self.tile_height, angle),
            'width': self.tile_width,
            'height': self.tile_height,
            'area': self.tile_width * self.tile_height,
            'angle': angle
        }

    def to_dict(self) -> Dict:
        """转换为与旧版兼容的字典格式（用于评估和摘要）"""
        # 注意：这个方法不生成完整的砖块列表，以保持轻量
        return {
            'total_area': self.total_area,
            'waste_area': self.waste_area,
            'complexity': self.complexity,
            'total_tiles': self.get_total_tiles(),
            'full_tile_ratio': self.get_full_tile_ratio(),
            'origin': self.origin,
            'angle': self.angle
        }

    def to_full_dict(self) -> Dict:
        """生成包含所有砖块详细几何信息的完整字典（用于渲染和导出）"""
        full_tiles_list = [self.get_full_tile_at(i) for i in range(self.get_full_tile_count())]
        
        # V3优化: 由于不再存储裁切砖块的几何信息，这里返回一个空列表。
        # 这是为了在处理极大面积时保持内存稳定的必要权衡。
        cut_tiles_list = []

        return {
            'full_tiles': full_tiles_list,
            'cut_tiles': cut_tiles_list,
            **self.to_dict() # 合并其他元数据
        }


def simulate_layout(polygon: List[Tuple[float, float]],
                   params: Dict,
                   shapely_polygon: Optional[ShapelyPolygon] = None,
                   origin: Tuple[float, float] = (0.0, 0.0),
                   angle_wcs: float = 0.0) -> TileLayout:
    """
    基于网格的砖块布局模拟
    
    Args:
        polygon: 目标多边形顶点列表 (通常在UCS中，即已平移到原点)
        params: 参数字典
        shapely_polygon: (可选) 预计算的Shapely多边形对象以提高性能
        origin: (可选) 原始多边形在WCS中的原点
        angle_wcs: (可选) 原始多边形在WCS中的旋转角度
    
    Returns:
        TileLayout: 布局结果
    """
    # 提取参数
    tile_width = params.get('tile_width', 300)
    tile_height = params.get('tile_height', 600)
    gap = params.get('gap', 2)
    offset_x = params.get('offset_x', 0)
    offset_y = params.get('offset_y', 0)
    angle = params.get('angle', 0)
    clip_engine = params.get('clip_engine', 'naive')

    # 如果没有提供预计算的Shapely对象，则创建一个
    if shapely_polygon is None:
        shapely_polygon = ShapelyPolygon(polygon)
    
    # 生成网格
    grid_cells_generator = generate_regular_grid(
        polygon, tile_width, tile_height, gap, offset_x, offset_y, angle,
        target_shapely_polygon=shapely_polygon
    )
    
    layout = TileLayout(origin=origin, angle=angle_wcs,
                        tile_width=tile_width, tile_height=tile_height)
    
    # 处理每个网格单元
    for cell in grid_cells_generator:
        # 检查是否为完整砖块
        if is_cell_fully_inside(cell, polygon):
            # 添加完整砖块的核心信息
            layout.add_full_tile(cell.centroid, cell.angle)
        else:
            # 边缘砖块，需要裁切
            cut_tile = clip_edge_tile(cell, polygon, engine=clip_engine)
            if cut_tile and cut_tile.get('area', 0) > 0:
                layout.add_cut_tile(cut_tile)
    
    # 结束时，将缓冲区转换为NumPy数组
    layout.finalize()

    # 计算总面积
    full_tiles_area = layout.get_full_tile_count() * tile_width * tile_height
    layout.total_area = full_tiles_area + layout.cut_tiles_area
    
    return layout


def is_cell_fully_inside(cell: GridCell, polygon: List[Tuple[float, float]]) -> bool:
    """
    检查网格单元是否完全在多边形内部
    
    Args:
        cell: 网格单元
        polygon: 多边形顶点列表
    
    Returns:
        True表示完全在内部
    """
    # 检查所有角点是否都在多边形内
    for px, py in cell.bounds:
        if not is_point_in_poly(px, py, polygon):
            return False
    return True


def clip_edge_tile(cell: GridCell, polygon: List[Tuple[float, float]], 
                   engine: str = 'naive') -> Optional[Dict]:
    """
    裁切边缘砖块
    
    Args:
        cell: 网格单元
        polygon: 多边形顶点列表
        engine: 裁切引擎 ('shapely', 'naive', 'clipperd')
    
    Returns:
        裁切后的砖块信息，如果面积太小则返回None
    """
    if engine == 'shapely':
        return clip_with_shapely(cell, polygon)
    elif engine == 'clipperd':
        return clip_with_clipperd(cell, polygon)
    else:
        return clip_naive(cell, polygon)


def clip_naive(cell: GridCell, polygon: List[Tuple[float, float]]) -> Optional[Dict]:
    """
    简单的裁切算法（基于点采样）
    
    Args:
        cell: 网格单元
        polygon: 多边形顶点列表
    
    Returns:
        裁切结果
    """
    # 在砖块内部采样点
    sample_points = []
    inside_points = []
    
    # 获取砖块边界
    min_x = min(p[0] for p in cell.bounds)
    max_x = max(p[0] for p in cell.bounds)
    min_y = min(p[1] for p in cell.bounds)
    max_y = max(p[1] for p in cell.bounds)
    
    # 采样密度
    samples_per_side = 10
    dx = (max_x - min_x) / samples_per_side
    dy = (max_y - min_y) / samples_per_side
    
    for i in range(samples_per_side + 1):
        for j in range(samples_per_side + 1):
            x = min_x + i * dx
            y = min_y + j * dy
            
            # 检查点是否在砖块内（简化为矩形）
            if min_x <= x <= max_x and min_y <= y <= max_y:
                sample_points.append((x, y))
                
                # 检查是否在多边形内
                if is_point_in_poly(x, y, polygon):
                    inside_points.append((x, y))
    
    if not inside_points:
        return None
    
    # 估算裁切面积
    total_samples = len(sample_points)
    inside_samples = len(inside_points)
    
    if total_samples == 0:
        return None
    
    full_area = cell.width * cell.height
    cut_area = full_area * (inside_samples / total_samples)
    
    # 如果裁切面积太小，忽略
    min_area_ratio = 0.1  # 最小面积比例
    if cut_area < full_area * min_area_ratio:
        return None
    
    # 计算裁切边界（简化）
    if inside_points:
        xs, ys = zip(*inside_points)
        cut_bounds = [
            (min(xs), min(ys)),
            (max(xs), min(ys)),
            (max(xs), max(ys)),
            (min(xs), max(ys))
        ]
    else:
        cut_bounds = cell.bounds
    
    return {
        'type': 'cut',
        'centroid': cell.centroid,
        'bounds': cut_bounds,
        'original_bounds': cell.bounds,
        'area': cut_area,
        'angle': cell.angle,
        'cut_ratio': cut_area / full_area
    }


def clip_with_shapely(cell: GridCell, polygon: List[Tuple[float, float]],
                      target_shapely_polygon: Optional[ShapelyPolygon] = None) -> Optional[Dict]:
    """
    使用Shapely库进行精确裁切
    
    Args:
        cell: 网格单元
        polygon: 多边形顶点列表
        target_shapely_polygon: (可选) 预计算的Shapely多边形对象
    
    Returns:
        裁切结果
    """
    try:
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        
        # 使用预计算的Shapely对象或创建新的
        target_poly = target_shapely_polygon if target_shapely_polygon else Polygon(polygon)
        cell_poly = Polygon(cell.bounds)
        
        # 计算交集
        intersection = target_poly.intersection(cell_poly)
        
        if intersection.is_empty:
            return None
        
        # 获取交集面积
        cut_area = intersection.area
        full_area = cell.width * cell.height
        
        # 检查最小面积
        min_area_ratio = 0.1
        if cut_area < full_area * min_area_ratio:
            return None
        
        # 获取交集边界
        if hasattr(intersection, 'exterior'):
            cut_bounds = list(intersection.exterior.coords[:-1])  # 去掉重复的最后一个点
        else:
            # 处理多个几何体的情况
            cut_bounds = cell.bounds
        
        # V3优化: 不再返回 'geometry'，因为它是一个大的Shapely对象
        return {
            'type': 'cut',
            'centroid': cell.centroid,
            'bounds': cut_bounds,
            'original_bounds': cell.bounds,
            'area': cut_area,
            'angle': cell.angle,
            'cut_ratio': cut_area / full_area
        }
        
    except ImportError:
        # Shapely未安装，回退到简单算法
        return clip_naive(cell, polygon)
    except Exception as e:
        # 其他错误，回退到简单算法
        print(f"Shapely裁切失败: {e}")
        return clip_naive(cell, polygon)


def clip_with_clipperd(cell: GridCell, polygon: List[Tuple[float, float]]) -> Optional[Dict]:
    """
    使用ClipperD库进行高性能裁切
    
    Args:
        cell: 网格单元
        polygon: 多边形顶点列表
    
    Returns:
        裁切结果
    """
    # TODO: 实现ClipperD接口
    # 目前回退到简单算法
    return clip_naive(cell, polygon)


def paving_layout(polygon: List[Tuple[float, float]], 
                 tile_width: float, tile_height: float,
                 start_edge: Optional[List[Tuple[float, float]]] = None) -> TileLayout:
    """
    顺边界推进铺装算法
    
    Args:
        polygon: 目标多边形
        tile_width, tile_height: 砖块尺寸
        start_edge: 起始边界（可选）
    
    Returns:
        铺装布局结果
    """
    layout = TileLayout()
    
    # 如果未指定起始边界，使用多边形的第一条边
    if start_edge is None:
        start_edge = [polygon[0], polygon[1]]
    
    # 初始化前缘
    front_edges = [start_edge]
    placed_tiles = []
    
    max_iterations = 1000  # 防止无限循环
    iteration = 0
    
    while front_edges and iteration < max_iterations:
        iteration += 1
        new_front_edges = []
        
        for edge in front_edges:
            # 沿当前边界推进
            new_tiles, new_edges = advance_along_edge(
                edge, tile_width, tile_height, polygon, placed_tiles
            )
            
            # 添加新砖块
            for tile in new_tiles:
                layout.add_full_tile(tile)
                placed_tiles.append(tile)
            
            # 更新前缘
            new_front_edges.extend(new_edges)
        
        # 合并和清理前缘
        front_edges = merge_front_edges(new_front_edges)
        
        # 检查终止条件
        if not new_front_edges:
            break
    
    return layout


def advance_along_edge(edge: List[Tuple[float, float]], 
                      tile_width: float, tile_height: float,
                      polygon: List[Tuple[float, float]],
                      existing_tiles: List[Dict]) -> Tuple[List[Dict], List[List[Tuple[float, float]]]]:
    """
    沿边界推进一步
    
    Args:
        edge: 当前边界
        tile_width, tile_height: 砖块尺寸
        polygon: 目标多边形
        existing_tiles: 已放置的砖块
    
    Returns:
        (新砖块列表, 新前缘边界列表)
    """
    new_tiles = []
    new_edges = []
    
    # 简化实现：沿边界方向放置砖块
    p1, p2 = edge
    
    # 计算边界方向和法向量
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    edge_length = math.sqrt(dx*dx + dy*dy)
    
    if edge_length < 1e-6:
        return new_tiles, new_edges
    
    # 单位方向向量
    dir_x = dx / edge_length
    dir_y = dy / edge_length
    
    # 法向量（向内）
    normal_x = -dir_y
    normal_y = dir_x
    
    # 沿边界放置砖块
    num_tiles = int(edge_length / tile_width)
    
    for i in range(num_tiles):
        # 砖块中心位置
        t = (i + 0.5) * tile_width / edge_length
        center_x = p1[0] + t * dx + normal_x * tile_height / 2
        center_y = p1[1] + t * dy + normal_y * tile_height / 2
        
        # 检查位置是否有效
        if is_point_in_poly(center_x, center_y, polygon):
            # 检查是否与已有砖块重叠
            if not overlaps_existing_tiles(center_x, center_y, tile_width, tile_height, existing_tiles):
                # 创建砖块
                tile = {
                    'type': 'full',
                    'centroid': (center_x, center_y),
                    'bounds': create_tile_bounds(center_x, center_y, tile_width, tile_height),
                    'area': tile_width * tile_height,
                    'angle': math.atan2(dir_y, dir_x)
                }
                new_tiles.append(tile)
                
                # 创建新前缘
                new_edge_start = (center_x + normal_x * tile_height / 2, 
                                center_y + normal_y * tile_height / 2)
                new_edge_end = (center_x + normal_x * tile_height / 2 + dir_x * tile_width,
                              center_y + normal_y * tile_height / 2 + dir_y * tile_width)
                new_edges.append([new_edge_start, new_edge_end])
    
    return new_tiles, new_edges


def create_tile_bounds(center_x: float, center_y: float, 
                      width: float, height: float, angle: float = 0.0) -> List[Tuple[float, float]]:
    """
    创建砖块边界点（已弃用，请使用geometry_utils.create_rectangle_bounds）
    
    Args:
        center_x, center_y: 中心点
        width, height: 砖块尺寸
        angle: 旋转角度
    
    Returns:
        边界点列表
    """
    # 使用统一的几何工具函数
    return create_rectangle_bounds(center_x, center_y, width, height, angle)


def overlaps_existing_tiles(center_x: float, center_y: float, 
                           width: float, height: float, 
                           existing_tiles: List[Dict]) -> bool:
    """
    检查是否与已有砖块重叠
    
    Args:
        center_x, center_y: 新砖块中心
        width, height: 新砖块尺寸
        existing_tiles: 已有砖块列表
    
    Returns:
        True表示重叠
    """
    try:
        from shapely.geometry import Polygon
        
        # 创建新砖块的多边形
        new_tile_bounds = create_tile_bounds(center_x, center_y, width, height, 0.0)
        new_tile_polygon = Polygon(new_tile_bounds)
        
        if not new_tile_polygon.is_valid:
            # 如果新砖块多边形无效，使用备用方法
            return _overlaps_existing_tiles_fallback(center_x, center_y, width, height, existing_tiles)
        
        # 检查与每个已有砖块的重叠
        for tile in existing_tiles:
            if 'bounds' in tile and tile['bounds']:
                try:
                    existing_polygon = Polygon(tile['bounds'])
                    if existing_polygon.is_valid and new_tile_polygon.intersects(existing_polygon):
                        # 检查是否为真正的重叠（不仅仅是边界相切）
                        intersection = new_tile_polygon.intersection(existing_polygon)
                        if hasattr(intersection, 'area') and intersection.area > 1e-6:  # 容差值
                            return True
                except Exception:
                    # 如果创建或检查失败，跳过这个砖块
                    continue
        
        return False
        
    except ImportError:
        # 如果shapely不可用，使用备用方法
        return _overlaps_existing_tiles_fallback(center_x, center_y, width, height, existing_tiles)
    except Exception:
        # 其他异常，使用备用方法
        return _overlaps_existing_tiles_fallback(center_x, center_y, width, height, existing_tiles)


def _overlaps_existing_tiles_fallback(center_x: float, center_y: float, 
                                     width: float, height: float, 
                                     existing_tiles: List[Dict]) -> bool:
    """
    重叠检测的备用实现（不依赖shapely）
    使用改进的矩形重叠检测算法
    """
    # 计算新砖块的边界
    half_width = width / 2
    half_height = height / 2
    new_left = center_x - half_width
    new_right = center_x + half_width
    new_top = center_y + half_height
    new_bottom = center_y - half_height
    
    for tile in existing_tiles:
        if 'centroid' in tile:
            tx, ty = tile['centroid']
            # 假设已有砖块也是相同尺寸（简化处理）
            tile_half_width = width / 2  # 可以改为从 tile 中获取实际尺寸
            tile_half_height = height / 2
            
            existing_left = tx - tile_half_width
            existing_right = tx + tile_half_width
            existing_top = ty + tile_half_height
            existing_bottom = ty - tile_half_height
            
            # 检查矩形重叠
            if not (new_right <= existing_left or new_left >= existing_right or 
                   new_top <= existing_bottom or new_bottom >= existing_top):
                return True
    
    return False


def merge_front_edges(edges: List[List[Tuple[float, float]]]) -> List[List[Tuple[float, float]]]:
    """
    合并前缘边界，消除重叠和间隙
    
    Args:
        edges: 边界列表，每个边界为点的列表
    
    Returns:
        合并后的边界列表
    """
    if not edges or len(edges) == 0:
        return []
    
    if len(edges) == 1:
        return edges
    
    try:
        from shapely.geometry import LineString, MultiLineString
        from shapely.ops import linemerge
        
        # 将边界转换为LineString对象
        line_strings = []
        for edge in edges:
            if len(edge) >= 2:
                try:
                    line = LineString(edge)
                    if line.is_valid and not line.is_empty:
                        line_strings.append(line)
                except Exception:
                    # 如果创建LineString失败，跳过这个边界
                    continue
        
        if not line_strings:
            return edges  # 如果没有有效的线段，返回原始数据
        
        # 使用shapely进行线段合并
        if len(line_strings) == 1:
            merged = line_strings[0]
        else:
            # 创建MultiLineString并合并
            multi_line = MultiLineString(line_strings)
            merged = linemerge(multi_line)
        
        # 将合并结果转换回点列表格式
        result = []
        
        if hasattr(merged, 'geoms'):  # MultiLineString
            for line in merged.geoms:
                if hasattr(line, 'coords'):
                    coords = list(line.coords)
                    if len(coords) >= 2:
                        result.append(coords)
        elif hasattr(merged, 'coords'):  # LineString
            coords = list(merged.coords)
            if len(coords) >= 2:
                result.append(coords)
        else:
            # 如果合并失败，返回原始数据
            return edges
        
        return result if result else edges
        
    except ImportError:
        # 如果shapely不可用，使用简化的共线合并算法
        return _merge_edges_fallback(edges)
    except Exception as e:
        print(f"边界合并失败，使用原始数据: {e}")
        return edges


def _merge_edges_fallback(edges: List[List[Tuple[float, float]]]) -> List[List[Tuple[float, float]]]:
    """
    边界合并的备用实现（不依赖shapely）
    简化版本：连接端点相近的边界
    """
    if not edges or len(edges) <= 1:
        return edges
    
    # 容差值
    tolerance = 1e-6
    
    def points_close(p1: Tuple[float, float], p2: Tuple[float, float]) -> bool:
        """判断两点是否足够接近"""
        return abs(p1[0] - p2[0]) < tolerance and abs(p1[1] - p2[1]) < tolerance
    
    # 复制边界列表
    remaining_edges = [list(edge) for edge in edges if len(edge) >= 2]
    merged_edges = []
    
    while remaining_edges:
        # 取第一个边界作为起始
        current_edge = remaining_edges.pop(0)
        merged = True
        
        # 尝试与其他边界合并
        while merged:
            merged = False
            for i, other_edge in enumerate(remaining_edges):
                # 检查是否可以连接
                if points_close(current_edge[-1], other_edge[0]):
                    # 当前边界的末端连接到其他边界的起端
                    current_edge.extend(other_edge[1:])  # 避免重复点
                    remaining_edges.pop(i)
                    merged = True
                    break
                elif points_close(current_edge[-1], other_edge[-1]):
                    # 当前边界的末端连接到其他边界的末端（需要反转）
                    current_edge.extend(reversed(other_edge[:-1]))
                    remaining_edges.pop(i)
                    merged = True
                    break
                elif points_close(current_edge[0], other_edge[-1]):
                    # 其他边界的末端连接到当前边界的起端
                    current_edge = other_edge + current_edge[1:]
                    remaining_edges.pop(i)
                    merged = True
                    break
                elif points_close(current_edge[0], other_edge[0]):
                    # 其他边界的起端连接到当前边界的起端（需要反转其中一个）
                    current_edge = list(reversed(other_edge[1:])) + current_edge
                    remaining_edges.pop(i)
                    merged = True
                    break
        
        merged_edges.append(current_edge)
    
    return merged_edges
