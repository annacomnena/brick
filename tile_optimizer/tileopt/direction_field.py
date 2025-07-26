"""
方向场模块

提供高性能的方向场计算和管理功能，支持：
1. 基于边界的方向场生成
2. 曲线方向场（CurvilinearField）
3. 自适应密度场
4. 缓存和性能优化
"""

import numpy as np
import math
from typing import List, Dict, Tuple, Optional, Union, Callable
from abc import ABC, abstractmethod
from .geometry_utils import distance_point_to_point, distance_point_to_line


class DirectionField(ABC):
    """方向场抽象基类"""
    
    @abstractmethod
    def get_direction(self, x: float, y: float) -> float:
        """
        获取指定点的方向角度
        
        Args:
            x, y: 查询点坐标
            
        Returns:
            方向角度（弧度）
        """
        pass
    
    @abstractmethod
    def get_density(self, x: float, y: float) -> float:
        """
        获取指定点的密度值
        
        Args:
            x, y: 查询点坐标
            
        Returns:
            密度值（0.0-1.0）
        """
        pass


class CurvilinearField(DirectionField):
    """
    曲线方向场实现
    
    基于多边形边界生成平滑的曲线方向场，支持缓存和性能优化
    """
    
    def __init__(self, polygon: List[Tuple[float, float]], 
                 smoothing_factor: float = 1.0,
                 cache_resolution: int = 50):
        """
        初始化曲线方向场
        
        Args:
            polygon: 多边形边界顶点
            smoothing_factor: 平滑因子
            cache_resolution: 缓存网格分辨率
        """
        self.polygon = polygon
        self.smoothing_factor = smoothing_factor
        self.cache_resolution = cache_resolution
        
        # 计算边界框
        self._calculate_bounds()
        
        # 初始化缓存
        self._direction_cache = {}
        self._density_cache = {}
        self._cache_enabled = True
        
        # 预计算边界信息
        self._precompute_boundary_info()
    
    def _calculate_bounds(self):
        """计算多边形边界框"""
        if not self.polygon:
            raise ValueError("多边形不能为空")
        
        xs = [p[0] for p in self.polygon]
        ys = [p[1] for p in self.polygon]
        
        self.min_x = min(xs)
        self.max_x = max(xs)
        self.min_y = min(ys)
        self.max_y = max(ys)
        
        self.width = self.max_x - self.min_x
        self.height = self.max_y - self.min_y
        
        # 处理退化多边形（零宽度或零高度）
        if self.width == 0:
            self.width = 1.0  # 设置最小宽度
        if self.height == 0:
            self.height = 1.0  # 设置最小高度
    
    def _precompute_boundary_info(self):
        """预计算边界信息以提高性能"""
        self.boundary_segments = []
        n = len(self.polygon)
        
        for i in range(n):
            p1 = self.polygon[i]
            p2 = self.polygon[(i + 1) % n]
            
            # 计算边的方向向量
            dx = p2[0] - p1[0]
            dy = p2[1] - p1[1]
            length = math.sqrt(dx * dx + dy * dy)
            
            if length > 0:
                # 归一化方向向量
                direction = (dx / length, dy / length)
                # 计算法向量（向内）
                normal = (-dy / length, dx / length)
                
                self.boundary_segments.append({
                    'start': p1,
                    'end': p2,
                    'direction': direction,
                    'normal': normal,
                    'length': length
                })
    
    def _get_cache_key(self, x: float, y: float) -> Tuple[int, int]:
        """获取缓存键"""
        if not self._cache_enabled:
            return None
        
        # 处理退化情况，避免除零错误
        if self.width == 0 or self.height == 0:
            return (0, 0)
        
        # 将坐标映射到缓存网格
        grid_x = int((x - self.min_x) / self.width * self.cache_resolution)
        grid_y = int((y - self.min_y) / self.height * self.cache_resolution)
        
        # 边界检查
        grid_x = max(0, min(self.cache_resolution - 1, grid_x))
        grid_y = max(0, min(self.cache_resolution - 1, grid_y))
        
        return (grid_x, grid_y)
    
    def get_direction(self, x: float, y: float) -> float:
        """
        获取指定点的方向角度
        
        使用基于边界距离的加权平均算法
        """
        # 检查缓存
        cache_key = self._get_cache_key(x, y)
        if cache_key and cache_key in self._direction_cache:
            return self._direction_cache[cache_key]
        
        # 计算方向
        direction = self._compute_direction(x, y)
        
        # 缓存结果
        if cache_key:
            self._direction_cache[cache_key] = direction
        
        return direction
    
    def _compute_direction(self, x: float, y: float) -> float:
        """计算指定点的方向角度"""
        if not self.boundary_segments:
            return 0.0
        
        weighted_direction_x = 0.0
        weighted_direction_y = 0.0
        total_weight = 0.0
        
        point = (x, y)
        
        for segment in self.boundary_segments:
            # 计算点到边界线段的距离
            distance = distance_point_to_line(point, segment['start'], segment['end'])
            
            # 避免除零
            if distance < 1e-6:
                distance = 1e-6
            
            # 计算权重（距离越近权重越大）
            weight = 1.0 / (distance ** self.smoothing_factor)
            
            # 获取边界方向
            dir_x, dir_y = segment['direction']
            
            # 加权累积
            weighted_direction_x += weight * dir_x
            weighted_direction_y += weight * dir_y
            total_weight += weight
        
        if total_weight == 0:
            return 0.0
        
        # 归一化
        weighted_direction_x /= total_weight
        weighted_direction_y /= total_weight
        
        # 计算角度
        return math.atan2(weighted_direction_y, weighted_direction_x)
    
    def get_density(self, x: float, y: float) -> float:
        """
        获取指定点的密度值
        
        基于到边界的距离计算密度
        """
        # 检查缓存
        cache_key = self._get_cache_key(x, y)
        if cache_key and cache_key in self._density_cache:
            return self._density_cache[cache_key]
        
        # 计算密度
        density = self._compute_density(x, y)
        
        # 缓存结果
        if cache_key:
            self._density_cache[cache_key] = density
        
        return density
    
    def _compute_density(self, x: float, y: float) -> float:
        """计算指定点的密度值"""
        if not self.boundary_segments:
            return 1.0
        
        point = (x, y)
        min_distance = float('inf')
        
        # 找到最近的边界距离
        for segment in self.boundary_segments:
            distance = distance_point_to_line(point, segment['start'], segment['end'])
            min_distance = min(min_distance, distance)
        
        # 将距离转换为密度（0.0-1.0）
        # 边界附近密度高，中心区域密度低
        max_distance = max(self.width, self.height) * 0.5
        normalized_distance = min_distance / max_distance
        
        # 使用指数衰减函数
        density = math.exp(-normalized_distance * 2.0)
        return max(0.1, min(1.0, density))  # 限制在0.1-1.0范围内
    
    def clear_cache(self):
        """清除缓存"""
        self._direction_cache.clear()
        self._density_cache.clear()
    
    def set_cache_enabled(self, enabled: bool):
        """启用或禁用缓存"""
        self._cache_enabled = enabled
        if not enabled:
            self.clear_cache()


class UniformField(DirectionField):
    """
    均匀方向场实现
    
    提供固定方向和密度的简单方向场
    """
    
    def __init__(self, direction: float = 0.0, density: float = 1.0):
        """
        初始化均匀方向场
        
        Args:
            direction: 固定方向角度（弧度）
            density: 固定密度值
        """
        self.direction = direction
        self.density = density
    
    def get_direction(self, x: float, y: float) -> float:
        """获取固定方向"""
        return self.direction
    
    def get_density(self, x: float, y: float) -> float:
        """获取固定密度"""
        return self.density


class CompositeField(DirectionField):
    """
    复合方向场实现
    
    支持多个方向场的组合和混合
    """
    
    def __init__(self, fields: List[Tuple[DirectionField, float]]):
        """
        初始化复合方向场
        
        Args:
            fields: 方向场和权重的列表 [(field, weight), ...]
        """
        self.fields = fields
        
        # 归一化权重
        total_weight = sum(weight for _, weight in fields)
        if total_weight > 0:
            self.fields = [(field, weight / total_weight) for field, weight in fields]
    
    def get_direction(self, x: float, y: float) -> float:
        """获取加权平均方向"""
        if not self.fields:
            return 0.0
        
        weighted_x = 0.0
        weighted_y = 0.0
        
        for field, weight in self.fields:
            direction = field.get_direction(x, y)
            weighted_x += weight * math.cos(direction)
            weighted_y += weight * math.sin(direction)
        
        return math.atan2(weighted_y, weighted_x)
    
    def get_density(self, x: float, y: float) -> float:
        """获取加权平均密度"""
        if not self.fields:
            return 1.0
        
        weighted_density = 0.0
        
        for field, weight in self.fields:
            density = field.get_density(x, y)
            weighted_density += weight * density
        
        return weighted_density


# 兼容性别名，保持向后兼容
DensityField = DirectionField


def create_boundary_field(polygon: List[Tuple[float, float]], 
                         smoothing_factor: float = 1.0,
                         cache_resolution: int = 50) -> CurvilinearField:
    """
    创建基于边界的方向场
    
    Args:
        polygon: 多边形边界顶点
        smoothing_factor: 平滑因子
        cache_resolution: 缓存分辨率
        
    Returns:
        曲线方向场对象
    """
    return CurvilinearField(polygon, smoothing_factor, cache_resolution)


def create_uniform_field(direction: float = 0.0, density: float = 1.0) -> UniformField:
    """
    创建均匀方向场
    
    Args:
        direction: 方向角度（弧度）
        density: 密度值
        
    Returns:
        均匀方向场对象
    """
    return UniformField(direction, density)


def blend_fields(fields: List[Tuple[DirectionField, float]]) -> CompositeField:
    """
    混合多个方向场
    
    Args:
        fields: 方向场和权重的列表
        
    Returns:
        复合方向场对象
    """
    return CompositeField(fields)
