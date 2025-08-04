"""
精确砖块裁切算法

完全重新设计的裁切算法，基于几何原理而非Shapely交集操作。
确保裁切后的砖块边界与目标多边形边界完美贴合。
"""

import math
from typing import List, Tuple, Optional, Dict
from shapely.geometry import Polygon
from shapely.ops import unary_union, snap


def precise_clip_tile(tile_bounds: List[Tuple[float, float]], 
                     polygon: List[Tuple[float, float]],
                     snap_tolerance: float = 1e-6) -> Optional[Dict]:
    """
    精确裁切砖块算法（改进版）
    
    使用 Shapely 增强交点计算、边界吸附与凸包排序。
    
    Args:
        tile_bounds: 砖块的4个顶点坐标（矩形，逆时针顺序）
        polygon: 目标多边形顶点列表
        snap_tolerance: 吸附容差值
    
    Returns:
        裁切结果字典，包含裁切后的边界顶点
    """
    if len(tile_bounds) != 4:
        raise ValueError("砖块必须是4个顶点的矩形")
    
    if len(polygon) < 3:
        raise ValueError("多边形至少需要3个顶点")
    
    tile_poly = Polygon(tile_bounds)
    target_poly = Polygon(polygon)

    # 提前检查是否相交
    if not tile_poly.intersects(target_poly):
        return None

    # 计算交集（几何裁切）
    clipped = tile_poly.intersection(target_poly)

    if clipped.is_empty:
        return None

    # 若为多多边形，合并为一个几何体
    if clipped.geom_type == 'MultiPolygon':
        clipped = unary_union(clipped.geoms)
    
    # 吸附边界以去除视觉偏移
    snapped = snap(clipped, target_poly.boundary, snap_tolerance)
    
    # 简化几何体，但使用更小的容差避免过度简化
    final = snapped.simplify(snap_tolerance/10)

    if final.area < tile_poly.area * 0.01:
        return None

    # 确保输出是 Polygon 类型
    if final.geom_type != 'Polygon' or final.is_empty:
        return None

    return {
        'type': 'cut',
        'bounds': list(final.exterior.coords),
        'area': final.area,
        'cut_ratio': final.area / tile_poly.area
    }


# 保留原有函数以维持向后兼容性，但标记为已弃用
def precise_clip_tile_old(tile_bounds: List[Tuple[float, float]], 
                          polygon: List[Tuple[float, float]]) -> Optional[Dict]:
    """
    精确裁切砖块算法
    
    Args:
        tile_bounds: 砖块的4个顶点坐标（矩形，逆时针顺序）
        polygon: 目标多边形顶点列表
    
    Returns:
        裁切结果字典，包含裁切后的边界顶点
    """
    if len(tile_bounds) != 4:
        raise ValueError("砖块必须是4个顶点的矩形")
    
    if len(polygon) < 3:
        raise ValueError("多边形至少需要3个顶点")
    
    print(f"[PRECISE_CLIP] 开始裁切砖块")
    print(f"[PRECISE_CLIP] 砖块顶点: {tile_bounds}")
    print(f"[PRECISE_CLIP] 多边形顶点数: {len(polygon)}")
    
    # 步骤1: 计算所有交点
    intersection_points = find_all_intersections(tile_bounds, polygon)
    print(f"[PRECISE_CLIP] 找到交点数: {len(intersection_points)}")
    
    # 步骤2: 分类砖块顶点
    tile_inside_points = []
    for point in tile_bounds:
        if is_point_in_poly(point[0], point[1], polygon):
            tile_inside_points.append(point)
    print(f"[PRECISE_CLIP] 砖块内部顶点数: {len(tile_inside_points)}")
    
    # 步骤3: 分类多边形顶点
    polygon_inside_points = []
    for point in polygon:
        if is_point_in_rectangle(point, tile_bounds):
            polygon_inside_points.append(point)
    print(f"[PRECISE_CLIP] 多边形内部顶点数: {len(polygon_inside_points)}")
    
    # 步骤4: 收集所有边界点
    all_boundary_points = []
    all_boundary_points.extend(intersection_points)
    all_boundary_points.extend(tile_inside_points)
    all_boundary_points.extend(polygon_inside_points)
    
    if len(all_boundary_points) < 3:
        print(f"[PRECISE_CLIP] 边界点不足，无法形成多边形")
        return None
    
    # 步骤5: 去除重复点
    unique_points = remove_duplicate_points(all_boundary_points)
    print(f"[PRECISE_CLIP] 去重后边界点数: {len(unique_points)}")
    
    if len(unique_points) < 3:
        return None
    
    # 步骤6: 按逆时针顺序排序
    sorted_points = sort_points_counterclockwise(unique_points)
    print(f"[PRECISE_CLIP] 最终边界点数: {len(sorted_points)}")
    
    # 计算面积
    clipped_area = calculate_polygon_area(sorted_points)
    original_area = calculate_rectangle_area(tile_bounds)
    
    print(f"[PRECISE_CLIP] 裁切面积: {clipped_area}, 原始面积: {original_area}")
    
    if clipped_area < original_area * 0.01:  # 面积太小
        return None
    
    return {
        'type': 'cut',
        'bounds': sorted_points,
        'area': clipped_area,
        'cut_ratio': clipped_area / original_area
    }


def find_all_intersections(tile_bounds: List[Tuple[float, float]], 
                          polygon: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    """
    找到砖块边界与多边形边界的所有交点
    """
    intersections = []
    
    # 砖块的4条边
    tile_edges = [
        (tile_bounds[i], tile_bounds[(i + 1) % 4])
        for i in range(4)
    ]
    
    # 多边形的所有边
    polygon_edges = [
        (polygon[i], polygon[(i + 1) % len(polygon)])
        for i in range(len(polygon))
    ]
    
    # 计算每对边的交点
    for tile_edge in tile_edges:
        for polygon_edge in polygon_edges:
            intersection = segment_intersection(
                tile_edge[0], tile_edge[1],
                polygon_edge[0], polygon_edge[1]
            )
            if intersection is not None:
                intersections.append(intersection)
    
    return intersections


def is_point_in_rectangle(point: Tuple[float, float], 
                         rect_bounds: List[Tuple[float, float]]) -> bool:
    """
    判断点是否在矩形内部（支持旋转矩形）
    使用向量叉积方法判断点是否在凸多边形内部
    """
    x, y = point
    n = len(rect_bounds)
    
    # 对于每条边，检查点是否在边的左侧（逆时针顺序）
    for i in range(n):
        x1, y1 = rect_bounds[i]
        x2, y2 = rect_bounds[(i + 1) % n]
        
        # 计算向量叉积
        cross_product = (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)
        
        # 如果点在边的右侧（叉积 < 0），则不在矩形内部
        if cross_product < 0:
            return False
    
    return True


def remove_duplicate_points(points: List[Tuple[float, float]], 
                           tolerance: float = 1e-6) -> List[Tuple[float, float]]:
    """
    去除重复的点
    """
    unique_points = []
    
    for point in points:
        is_duplicate = False
        for existing_point in unique_points:
            if (abs(point[0] - existing_point[0]) < tolerance and 
                abs(point[1] - existing_point[1]) < tolerance):
                is_duplicate = True
                break
        
        if not is_duplicate:
            unique_points.append(point)
    
    return unique_points


def sort_points_counterclockwise(points: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    """
    将点按逆时针顺序排序
    """
    # 计算中心点
    center_x = sum(p[0] for p in points) / len(points)
    center_y = sum(p[1] for p in points) / len(points)
    
    # 按极角排序
    def polar_angle(point):
        return math.atan2(point[1] - center_y, point[0] - center_x)
    
    return sorted(points, key=polar_angle)


def calculate_polygon_area(vertices: List[Tuple[float, float]]) -> float:
    """
    使用鞋带公式计算多边形面积
    """
    if len(vertices) < 3:
        return 0.0
    
    area = 0.0
    n = len(vertices)
    
    for i in range(n):
        j = (i + 1) % n
        area += vertices[i][0] * vertices[j][1]
        area -= vertices[j][0] * vertices[i][1]
    
    return abs(area) / 2.0


def calculate_rectangle_area(rect_bounds: List[Tuple[float, float]]) -> float:
    """
    计算矩形面积
    """
    if len(rect_bounds) != 4:
        return 0.0
    
    # 计算相邻两边的长度
    width = ((rect_bounds[1][0] - rect_bounds[0][0]) ** 2 + 
             (rect_bounds[1][1] - rect_bounds[0][1]) ** 2) ** 0.5
    
    height = ((rect_bounds[3][0] - rect_bounds[0][0]) ** 2 + 
              (rect_bounds[3][1] - rect_bounds[0][1]) ** 2) ** 0.5
    
    return width * height
