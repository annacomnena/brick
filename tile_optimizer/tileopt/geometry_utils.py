"""
几何工具函数模块

提供点在多边形判断、线段交点计算、坐标变换等基础几何运算功能。
复用点生成逻辑，支持射线法、批量坐标转换等高效算法。
"""

import numpy as np
from typing import List, Tuple, Optional, Union
import math
from .geometry_adapter import get_geometry_adapter, GeometryObject


def is_point_in_poly(px: float, py: float, verts: List[Tuple[float, float]]) -> bool:
    """
    使用 Shapely 库判断点是否在多边形内部（包含边界）
    
    Args:
        px, py: 测试点坐标
        verts: 多边形顶点列表 [(x1,y1), (x2,y2), ...]
    
    Returns:
        bool: True表示点在多边形内部或边界上
    
    Raises:
        ValueError: 当多边形顶点数少于3个或坐标无效时
    """
    # 输入校验
    if not verts or len(verts) < 3:
        raise ValueError("多边形至少需要3个顶点")
    
    try:
        px, py = float(px), float(py)
        if not (math.isfinite(px) and math.isfinite(py)):
            raise ValueError("测试点坐标必须为有效的数值")
        
        from shapely.geometry import Point, Polygon
        polygon = Polygon(verts)
        point = Point(px, py)
        
        # 使用 `touches` 判断点是否在边界上，`contains` 判断是否在内部
        # 添加小的缓冲区以处理边缘情况和浮点精度问题
        if polygon.contains(point) or polygon.touches(point):
            return True
        
        # 对于非常接近边界的点，使用小的缓冲区进行二次检查
        buffer_distance = 1e-6  # 很小的缓冲区距离
        buffered_point = point.buffer(buffer_distance)
        return polygon.intersects(buffered_point)

    except Exception as e:
        # 捕获 Shapely 可能抛出的异常，并包装为 ValueError
        raise ValueError(f"几何对象创建或判断失败: {e}")


def is_point_in_poly_unified(px: float, py: float, verts: List[Tuple[float, float]], 
                            engine: str = 'pythonocc') -> bool:
    """
    使用几何库抽象层判断点是否在多边形内部（包含边界）
    
    Args:
        px, py: 测试点坐标
        verts: 多边形顶点列表 [(x1,y1), (x2,y2), ...]
        engine: 几何引擎 ('pythonocc', 'shapely')
    
    Returns:
        bool: True表示点在多边形内部或边界上
    
    Raises:
        ValueError: 当多边形顶点数少于3个或坐标无效时
    """
    # 输入校验
    if not verts or len(verts) < 3:
        raise ValueError("多边形至少需要3个顶点")
    
    try:
        px, py = float(px), float(py)
        if not (math.isfinite(px) and math.isfinite(py)):
            raise ValueError("测试点坐标必须为有效的数值")
        
        # 使用几何库抽象层
        adapter = get_geometry_adapter(engine)
        polygon = adapter.create_polygon(verts)
        
        return adapter.contains_point(polygon, (px, py))

    except Exception as e:
        # 如果指定引擎失败，回退到 Shapely
        if engine != 'shapely':
            return is_point_in_poly(px, py, verts)
        else:
            raise ValueError(f"几何对象创建或判断失败: {e}")


def segment_intersection(p1: Tuple[float, float], p2: Tuple[float, float], 
                        q1: Tuple[float, float], q2: Tuple[float, float]) -> Optional[Tuple[float, float]]:
    """
    计算两条线段的交点
    
    Args:
        p1, p2: 第一条线段的端点
        q1, q2: 第二条线段的端点
    
    Returns:
        交点坐标 (x, y) 或 None（无交点）
    
    Raises:
        ValueError: 当输入坐标无效时
    """
    # 输入校验
    points = [p1, p2, q1, q2]
    point_names = ['p1', 'p2', 'q1', 'q2']
    
    for point, name in zip(points, point_names):
        if not isinstance(point, (tuple, list)) or len(point) != 2:
            raise ValueError(f"{name}必须为包含2个元素的元组或列表")
        try:
            x, y = float(point[0]), float(point[1])
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError(f"{name}坐标必须为有效的数值")
        except (TypeError, ValueError) as e:
            raise ValueError(f"{name}坐标无效: {e}")
    
    x1, y1 = float(p1[0]), float(p1[1])
    x2, y2 = float(p2[0]), float(p2[1])
    x3, y3 = float(q1[0]), float(q1[1])
    x4, y4 = float(q2[0]), float(q2[1])
    
    denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(denom) < 1e-10:  # 平行线
        return None
    
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / denom
    u = -((x1 - x2) * (y1 - y3) - (y1 - y2) * (x1 - x3)) / denom
    
    if 0 <= t <= 1 and 0 <= u <= 1:
        x = x1 + t * (x2 - x1)
        y = y1 + t * (y2 - y1)
        return (x, y)
    
    return None


def wcs_to_ucs_np(points: np.ndarray, origin: Tuple[float, float], 
                  angle: float) -> np.ndarray:
    """
    批量世界坐标系到用户坐标系转换
    
    Args:
        points: 点坐标数组 shape=(N, 2)
        origin: UCS原点在WCS中的坐标
        angle: UCS相对WCS的旋转角度（弧度）
    
    Returns:
        转换后的坐标数组
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验
    if not isinstance(points, np.ndarray):
        raise ValueError("点坐标必须为numpy数组")
    
    if points.ndim != 2 or points.shape[1] != 2:
        raise ValueError("点坐标数组必须为(N, 2)形状")
    
    if not isinstance(origin, (tuple, list)) or len(origin) != 2:
        raise ValueError("原点必须为包含2个元素的元组或列表")
    
    try:
        angle = float(angle)
        origin_x, origin_y = float(origin[0]), float(origin[1])
        if not (math.isfinite(angle) and math.isfinite(origin_x) and math.isfinite(origin_y)):
            raise ValueError("角度和原点坐标必须为有效的数值")
    except (TypeError, ValueError) as e:
        raise ValueError(f"无效的输入参数: {e}")
    
    # 检查点坐标数值有效性
    if not np.all(np.isfinite(points)):
        raise ValueError("点坐标中包含无效数值（NaN或无穷大）")
    
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    
    # 平移到原点
    translated = points - np.array(origin)
    
    # 旋转变换矩阵
    rotation_matrix = np.array([
        [cos_a, sin_a],
        [-sin_a, cos_a]
    ])
    
    return translated @ rotation_matrix.T


def ucs_to_wcs_np(points: np.ndarray, origin: Tuple[float, float], 
                  angle: float) -> np.ndarray:
    """
    批量用户坐标系到世界坐标系转换
    
    Args:
        points: 点坐标数组 shape=(N, 2)
        origin: UCS原点在WCS中的坐标
        angle: UCS相对WCS的旋转角度（弧度）
    
    Returns:
        转换后的坐标数组
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验（与ucs_to_wcs_np相同）
    if not isinstance(points, np.ndarray):
        raise ValueError("点坐标必须为numpy数组")
    
    if points.ndim != 2 or points.shape[1] != 2:
        raise ValueError("点坐标数组必须为(N, 2)形状")
    
    if not isinstance(origin, (tuple, list)) or len(origin) != 2:
        raise ValueError("原点必须为包含2个元素的元组或列表")
    
    try:
        angle = float(angle)
        origin_x, origin_y = float(origin[0]), float(origin[1])
        if not (math.isfinite(angle) and math.isfinite(origin_x) and math.isfinite(origin_y)):
            raise ValueError("角度和原点坐标必须为有效的数值")
    except (TypeError, ValueError) as e:
        raise ValueError(f"无效的输入参数: {e}")
    
    # 检查点坐标数值有效性
    if not np.all(np.isfinite(points)):
        raise ValueError("点坐标中包含无效数值（NaN或无穷大）")
    
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    
    # 逆旋转变换矩阵
    rotation_matrix = np.array([
        [cos_a, -sin_a],
        [sin_a, cos_a]
    ])
    
    rotated = points @ rotation_matrix.T
    
    # 平移回原位置
    return rotated + np.array(origin)


def polygon_area(verts: List[Tuple[float, float]], holes: Optional[List[List[Tuple[float, float]]]] = None) -> float:
    """
    计算多边形面积（使用鞋带公式，支持孔洞）
    
    Args:
        verts: 外边界多边形顶点列表
        holes: 孔洞多边形列表，每个孔洞为一个顶点列表
    
    Returns:
        多边形面积（绝对值，已减去孔洞面积）
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验
    if not verts:
        raise ValueError("多边形顶点列表不能为空")
    
    if len(verts) < 3:
        raise ValueError("多边形至少需要3个顶点")
    
    # 校验外边界顶点
    for i, vertex in enumerate(verts):
        if not isinstance(vertex, (tuple, list)) or len(vertex) != 2:
            raise ValueError(f"外边界顶点{i}必须为包含2个元素的元组或列表")
        try:
            x, y = float(vertex[0]), float(vertex[1])
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError(f"外边界顶点{i}坐标必须为有效的数值")
        except (TypeError, ValueError) as e:
            raise ValueError(f"外边界顶点{i}坐标无效: {e}")
    
    # 计算外边界面积
    def _calculate_simple_polygon_area(vertices: List[Tuple[float, float]]) -> float:
        """计算简单多边形面积（鞋带公式）"""
        n = len(vertices)
        if n < 3:
            return 0.0
        
        area = 0.0
        for i in range(n):
            j = (i + 1) % n
            area += vertices[i][0] * vertices[j][1]
            area -= vertices[j][0] * vertices[i][1]
        
        return abs(area) / 2.0
    
    # 计算外边界面积
    total_area = _calculate_simple_polygon_area(verts)
    
    # 减去孔洞面积
    if holes:
        for hole_idx, hole in enumerate(holes):
            if not hole or len(hole) < 3:
                continue  # 跳过无效的孔洞
            
            # 校验孔洞顶点
            for i, vertex in enumerate(hole):
                if not isinstance(vertex, (tuple, list)) or len(vertex) != 2:
                    raise ValueError(f"孔洞{hole_idx}顶点{i}必须为包含2个元素的元组或列表")
                try:
                    x, y = float(vertex[0]), float(vertex[1])
                    if not (math.isfinite(x) and math.isfinite(y)):
                        raise ValueError(f"孔洞{hole_idx}顶点{i}坐标必须为有效的数值")
                except (TypeError, ValueError) as e:
                    raise ValueError(f"孔洞{hole_idx}顶点{i}坐标无效: {e}")
            
            hole_area = _calculate_simple_polygon_area(hole)
            total_area -= hole_area
    
    return max(0.0, total_area)  # 确保面积非负


def polygon_bounds(verts: List[Tuple[float, float]]) -> Tuple[float, float, float, float]:
    """
    计算多边形边界框
    
    Args:
        verts: 多边形顶点列表
    
    Returns:
        (min_x, min_y, max_x, max_y)
    
    Raises:
        ValueError: 当输入参数无效时
    """
    if not verts:
        raise ValueError("多边形顶点列表不能为空")
    
    if len(verts) < 3:
        raise ValueError("多边形至少需要3个顶点")
    
    # 输入校验
    for i, vertex in enumerate(verts):
        if not isinstance(vertex, (tuple, list)) or len(vertex) != 2:
            raise ValueError(f"顶点{i}必须为包含2个元素的元组或列表")
        try:
            x, y = float(vertex[0]), float(vertex[1])
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError(f"顶点{i}坐标必须为有效的数值")
        except (TypeError, ValueError) as e:
            raise ValueError(f"顶点{i}坐标无效: {e}")
    
    xs, ys = zip(*verts)
    return (min(xs), min(ys), max(xs), max(ys))


def distance_point_to_line(point: Tuple[float, float], 
                          line_start: Tuple[float, float], 
                          line_end: Tuple[float, float]) -> float:
    """
    计算点到线段的距离
    
    Args:
        point: 测试点
        line_start, line_end: 线段端点
    
    Returns:
        点到线段的最短距离
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验
    points = [point, line_start, line_end]
    point_names = ['point', 'line_start', 'line_end']
    
    for pt, name in zip(points, point_names):
        if not isinstance(pt, (tuple, list)) or len(pt) != 2:
            raise ValueError(f"{name}必须为包含2个元素的元组或列表")
        try:
            x, y = float(pt[0]), float(pt[1])
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError(f"{name}坐标必须为有效的数值")
        except (TypeError, ValueError) as e:
            raise ValueError(f"{name}坐标无效: {e}")
    
    px, py = float(point[0]), float(point[1])
    x1, y1 = float(line_start[0]), float(line_start[1])
    x2, y2 = float(line_end[0]), float(line_end[1])
    
    # 线段长度的平方
    line_len_sq = (x2 - x1) ** 2 + (y2 - y1) ** 2
    
    if line_len_sq == 0:
        # 线段退化为点
        return math.sqrt((px - x1) ** 2 + (py - y1) ** 2)
    
    # 计算投影参数
    t = max(0, min(1, ((px - x1) * (x2 - x1) + (py - y1) * (y2 - y1)) / line_len_sq))
    
    # 投影点
    proj_x = x1 + t * (x2 - x1)
    proj_y = y1 + t * (y2 - y1)
    
    return math.sqrt((px - proj_x) ** 2 + (py - proj_y) ** 2)


def distance_point_to_point(point1: Tuple[float, float], point2: Tuple[float, float]) -> float:
    """
    计算两点之间的欧几里得距离
    
    Args:
        point1: 第一个点的坐标
        point2: 第二个点的坐标
    
    Returns:
        两点之间的距离
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验
    points = [point1, point2]
    point_names = ['point1', 'point2']
    
    for pt, name in zip(points, point_names):
        if not isinstance(pt, (tuple, list)) or len(pt) != 2:
            raise ValueError(f"{name}必须为包含2个元素的元组或列表")
        try:
            x, y = float(pt[0]), float(pt[1])
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError(f"{name}坐标必须为有效的数值")
        except (TypeError, ValueError) as e:
            raise ValueError(f"{name}坐标无效: {e}")
    
    x1, y1 = float(point1[0]), float(point1[1])
    x2, y2 = float(point2[0]), float(point2[1])
    
    return math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)


def distance_squared(point1: Tuple[float, float], point2: Tuple[float, float]) -> float:
    """
    计算两点之间距离的平方（避免开方运算，提高性能）
    
    Args:
        point1: 第一个点的坐标
        point2: 第二个点的坐标
    
    Returns:
        两点之间距离的平方
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验
    points = [point1, point2]
    point_names = ['point1', 'point2']
    
    for pt, name in zip(points, point_names):
        if not isinstance(pt, (tuple, list)) or len(pt) != 2:
            raise ValueError(f"{name}必须为包含2个元素的元组或列表")
        try:
            x, y = float(pt[0]), float(pt[1])
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError(f"{name}坐标必须为有效的数值")
        except (TypeError, ValueError) as e:
            raise ValueError(f"{name}坐标无效: {e}")
    
    x1, y1 = float(point1[0]), float(point1[1])
    x2, y2 = float(point2[0]), float(point2[1])
    
    return (x2 - x1) ** 2 + (y2 - y1) ** 2


def normalize_vector(vector: Tuple[float, float]) -> Tuple[float, float]:
    """
    向量归一化
    
    Args:
        vector: 输入向量 (x, y)
    
    Returns:
        归一化后的单位向量
    """
    x, y = vector
    length = math.sqrt(x * x + y * y)
    
    if length < 1e-10:
        return (0.0, 0.0)
    
    return (x / length, y / length)


def rotate_point(point: Tuple[float, float], center: Tuple[float, float], 
                angle: float) -> Tuple[float, float]:
    """
    绕指定中心点旋转点
    
    Args:
        point: 要旋转的点
        center: 旋转中心
        angle: 旋转角度（弧度）
    
    Returns:
        旋转后的点坐标
    """
    px, py = point
    cx, cy = center
    
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    
    # 平移到原点
    dx = px - cx
    dy = py - cy
    
    # 旋转
    new_x = dx * cos_a - dy * sin_a
    new_y = dx * sin_a + dy * cos_a
    
    # 平移回去
    return (new_x + cx, new_y + cy)


def rotate_polygon(polygon: List[Tuple[float, float]], angle: float, 
                  center: Optional[Tuple[float, float]] = None) -> List[Tuple[float, float]]:
    """
    旋转多边形
    
    Args:
        polygon: 多边形顶点列表
        angle: 旋转角度（弧度）
        center: 旋转中心，默认为多边形质心
    
    Returns:
        旋转后的多边形顶点列表
    """
    if not polygon:
        return []
    
    # 如果没有指定中心，使用多边形质心
    if center is None:
        # 计算质心（简单平均）
        center_x = sum(p[0] for p in polygon) / len(polygon)
        center_y = sum(p[1] for p in polygon) / len(polygon)
        center = (center_x, center_y)
    
    # 旋转每个顶点
    return [rotate_point(point, center, angle) for point in polygon]


def create_rectangle_bounds(center_x: float, center_y: float, 
                           width: float, height: float, angle: float = 0.0) -> List[Tuple[float, float]]:
    """
    创建矩形边界点（统一的矩形边界计算函数）
    
    Args:
        center_x, center_y: 矩形中心点坐标
        width, height: 矩形尺寸
        angle: 旋转角度（弧度）
    
    Returns:
        矩形四个角点的坐标列表，按逆时针顺序排列
    """
    # 输入校验
    try:
        center_x, center_y = float(center_x), float(center_y)
        width, height = float(width), float(height)
        angle = float(angle)
        
        if not all(math.isfinite(val) for val in [center_x, center_y, width, height, angle]):
            raise ValueError("所有参数必须为有效的数值")
        
        if width <= 0:
            raise ValueError("矩形宽度必须为正数")
        
        if height <= 0:
            raise ValueError("矩形高度必须为正数")
            
    except (TypeError, ValueError) as e:
        raise ValueError(f"矩形参数无效: {e}")
    
    half_w = width / 2
    half_h = height / 2
    
    # 定义四个角点（相对于中心点）
    corners = [
        (-half_w, -half_h),  # 左下
        (half_w, -half_h),   # 右下
        (half_w, half_h),    # 右上
        (-half_w, half_h)    # 左上
    ]
    
    # 应用旋转
    if angle != 0:
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        rotated_corners = []
        for x, y in corners:
            new_x = x * cos_a - y * sin_a
            new_y = x * sin_a + y * cos_a
            rotated_corners.append((new_x, new_y))
        corners = rotated_corners
    
    # 转换为世界坐标
    return [(center_x + dx, center_y + dy) for dx, dy in corners]


def coordinate_to_grid(x: float, y: float, grid_width: float, grid_height: float, 
                      offset_x: float = 0.0, offset_y: float = 0.0) -> Tuple[int, int]:
    """
    将世界坐标转换为网格坐标
    
    Args:
        x, y: 世界坐标
        grid_width, grid_height: 网格单元尺寸
        offset_x, offset_y: 网格偏移量
    
    Returns:
        网格坐标 (grid_x, grid_y)
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验
    try:
        x, y = float(x), float(y)
        grid_width, grid_height = float(grid_width), float(grid_height)
        offset_x, offset_y = float(offset_x), float(offset_y)
        
        if not all(math.isfinite(val) for val in [x, y, grid_width, grid_height, offset_x, offset_y]):
            raise ValueError("所有参数必须为有效的数值")
        
        if grid_width <= 0 or grid_height <= 0:
            raise ValueError("网格尺寸必须为正数")
            
    except (TypeError, ValueError) as e:
        raise ValueError(f"坐标转换参数无效: {e}")
    
    # 转换为网格坐标（直接网格化，不减去偏移量）
    grid_x = int(x / grid_width)
    grid_y = int(y / grid_height)
    
    return (grid_x, grid_y)


def rotate_polygon_around_center(polygon: List[Tuple[float, float]], angle: float) -> List[Tuple[float, float]]:
    """
    使用 Shapely 精确绕多边形质心旋转多边形。

    Args:
        polygon: 多边形顶点列表。
        angle: 旋转角度（弧度）。

    Returns:
        旋转后的多边形顶点列表（不包含闭合的最后一个点）。
    """
    if not polygon:
        return []

    try:
        from shapely.geometry import Polygon
        from shapely.affinity import rotate as shapely_rotate
    except ImportError:
        # 如果未安装 Shapely，则回退到顶点平均方法
        center_x = sum(p[0] for p in polygon) / len(polygon)
        center_y = sum(p[1] for p in polygon) / len(polygon)
        center = (center_x, center_y)
        return [rotate_point(p, center, angle) for p in polygon]

    # 创建 Shapely 多边形并旋转（Shapely rotate 默认角度单位为度）
    poly = Polygon(polygon)
    # 使用真实质心而非外边界平均
    rotated_poly = shapely_rotate(poly, angle, origin='centroid', use_radians=True)

    # 返回旋转后的外环坐标（去掉闭合点）
    return list(rotated_poly.exterior.coords)[:-1]


def grid_to_coordinate(grid_x: int, grid_y: int, grid_width: float, grid_height: float,
                      offset_x: float = 0.0, offset_y: float = 0.0) -> Tuple[float, float]:
    """
    将网格坐标转换为世界坐标（网格中心点）
    
    Args:
        grid_x, grid_y: 网格坐标
        grid_width, grid_height: 网格单元尺寸
        offset_x, offset_y: 网格偏移量
    
    Returns:
        世界坐标 (x, y)
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验
    try:
        grid_x, grid_y = int(grid_x), int(grid_y)
        grid_width, grid_height = float(grid_width), float(grid_height)
        offset_x, offset_y = float(offset_x), float(offset_y)
        
        if not all(math.isfinite(val) for val in [grid_width, grid_height, offset_x, offset_y]):
            raise ValueError("所有参数必须为有效的数值")
        
        if grid_width <= 0 or grid_height <= 0:
            raise ValueError("网格尺寸必须为正数")
            
    except (TypeError, ValueError) as e:
        raise ValueError(f"网格转换参数无效: {e}")
    
    # 转换为世界坐标（网格左下角）
    x = grid_x * grid_width + offset_x
    y = grid_y * grid_height + offset_y
    
    return (x, y)


def polygon_area_unified(verts: List[Tuple[float, float]], 
                        holes: Optional[List[List[Tuple[float, float]]]] = None,
                        engine: str = 'pythonocc') -> float:
    """
    使用几何库抽象层计算多边形面积
    
    Args:
        verts: 外边界多边形顶点列表
        holes: 孔洞多边形列表，每个孔洞为一个顶点列表
        engine: 几何引擎 ('pythonocc', 'shapely')
    
    Returns:
        多边形面积（绝对值，已减去孔洞面积）
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验
    if not verts or len(verts) < 3:
        raise ValueError("多边形至少需要3个顶点")
    
    try:
        # 使用几何库抽象层
        adapter = get_geometry_adapter(engine)
        
        if holes:
            # 创建带孔洞的多边形
            polygon = adapter.create_polygon_with_holes(verts, holes)
        else:
            # 创建简单多边形
            polygon = adapter.create_polygon(verts)
        
        return abs(adapter.get_area(polygon))

    except Exception as e:
        # 如果指定引擎失败，回退到原始算法
        if engine != 'shapely':
            return polygon_area(verts, holes)
        else:
            raise ValueError(f"多边形面积计算失败: {e}")


def polygon_bounds_unified(verts: List[Tuple[float, float]], 
                          engine: str = 'pythonocc') -> Tuple[float, float, float, float]:
    """
    使用几何库抽象层计算多边形边界框
    
    Args:
        verts: 多边形顶点列表
        engine: 几何引擎 ('pythonocc', 'shapely')
    
    Returns:
        (min_x, min_y, max_x, max_y)
    
    Raises:
        ValueError: 当输入参数无效时
    """
    # 输入校验
    if not verts:
        raise ValueError("多边形顶点列表不能为空")
    
    try:
        # 使用几何库抽象层
        adapter = get_geometry_adapter(engine)
        polygon = adapter.create_polygon(verts)
        
        return adapter.get_bounds(polygon)

    except Exception as e:
        # 如果指定引擎失败，回退到原始算法
        if engine != 'shapely':
            return polygon_bounds(verts)
        else:
            raise ValueError(f"多边形边界框计算失败: {e}")


def rotate_polygon_unified(polygon: List[Tuple[float, float]], angle: float,
                          engine: str = 'pythonocc') -> List[Tuple[float, float]]:
    """
    使用几何库抽象层绕多边形质心旋转多边形
    
    Args:
        polygon: 多边形顶点列表
        angle: 旋转角度（弧度）
        engine: 几何引擎 ('pythonocc', 'shapely')
    
    Returns:
        旋转后的多边形顶点列表
    
    Raises:
        ValueError: 当输入参数无效时
    """
    if not polygon:
        return []
    
    try:
        # 使用几何库抽象层
        adapter = get_geometry_adapter(engine)
        poly_geom = adapter.create_polygon(polygon)
        
        # 获取质心
        centroid = adapter.get_centroid(poly_geom)
        
        # 执行旋转
        rotated_geom = adapter.rotate(poly_geom, angle, centroid)
        
        # 获取旋转后的顶点
        return adapter.get_vertices(rotated_geom)

    except Exception as e:
        # 如果指定引擎失败，回退到原始算法
        if engine != 'shapely':
            return rotate_polygon_around_center(polygon, angle)
        else:
            raise ValueError(f"多边形旋转失败: {e}")
