#!/usr/bin/env python3
"""
砖块覆盖完整性验证器

该模块实现严格的砖块覆盖检测和修正机制，确保多边形内部所有区域
都被砖块覆盖，无空洞遗漏。这对于准确的材料利用率评估至关重要。
"""

import math
from typing import List, Tuple, Dict, Optional, Set
import numpy as np

from .geometry_utils import is_point_in_poly, polygon_area
from .grid_generator import GridCell, generate_regular_grid
from .geometry_adapter import get_geometry_adapter, GeometryObject


class CoverageGap:
    """表示一个未覆盖的区域"""
    
    def __init__(self, geometry_obj: GeometryObject, area: float, centroid: Tuple[float, float]):
        self.geometry_obj = geometry_obj  # 使用几何库抽象层对象
        self.area = area
        self.centroid = centroid
        self.is_critical = area > 0.01  # 面积阈值，判断是否为关键空洞
        
        # 为了兼容性，提供vertices属性
        try:
            adapter = get_geometry_adapter()
            self.vertices = adapter.get_vertices(geometry_obj)
        except Exception:
            self.vertices = []


class CoverageValidator:
    """砖块覆盖完整性验证器"""
    
    def __init__(self, tolerance: float = 1e-6, engine: str = 'pythonocc'):
        """
        初始化验证器
        
        Args:
            tolerance: 几何计算容差
            engine: 几何引擎类型，默认使用pythonocc-core
        """
        self.tolerance = tolerance
        self.min_gap_area_ratio = 0.001  # 最小空洞面积比例（相对于砖块面积）
        self.engine = engine
        self.adapter = get_geometry_adapter(engine)
    
    def validate_coverage(self, 
                         target_polygon: List[Tuple[float, float]], 
                         layout,
                         tile_width: float, 
                         tile_height: float) -> Dict:
        """
        验证砖块覆盖的完整性
        
        Args:
            target_polygon: 目标多边形顶点列表
            layout: TileLayout 对象，包含所有砖块
            tile_width: 砖块宽度
            tile_height: 砖块高度
            
        Returns:
            验证结果字典，包含覆盖率、空洞信息等
        """
        print("开始验证砖块覆盖完整性...")
        
        # 1. 创建目标多边形（使用几何库抽象层）
        target_poly = self.adapter.create_polygon(target_polygon)
        target_area = self.adapter.get_area(target_poly)
        
        # 2. 创建所有砖块的联合几何体
        tile_polygons = []
        
        # 处理完整砖块
        for i in range(layout.get_full_tile_count()):
            try:
                tile = layout.get_full_tile_at(i)
                if 'bounds' in tile and tile['bounds']:
                    tile_poly = self.adapter.create_polygon(tile['bounds'])
                    tile_area = self.adapter.get_area(tile_poly)
                    if tile_area > self.tolerance:
                        tile_polygons.append(tile_poly)
            except Exception as e:
                print(f"警告：跳过无效的完整砖块: {e}")
        
        # 处理裁切砖块
        for tile in layout.cut_tiles:
            if 'bounds' in tile and tile['bounds']:
                try:
                    tile_poly = self.adapter.create_polygon(tile['bounds'])
                    tile_area = self.adapter.get_area(tile_poly)
                    if tile_area > self.tolerance:
                        tile_polygons.append(tile_poly)
                except Exception as e:
                    print(f"警告：跳过无效的裁切砖块: {e}")
        
        print(f"有效砖块数量: {len(tile_polygons)}")
        
        if not tile_polygons:
            return {
                'coverage_ratio': 0.0,
                'gaps': [],
                'total_gap_area': target_area,
                'is_complete': False,
                'error': '没有有效的砖块'
            }
        
        # 3. 计算砖块覆盖的联合区域（使用几何库抽象层）
        try:
            # 使用几何库抽象层的union方法计算联合区域
            covered_area = None
            for tile_poly in tile_polygons:
                if covered_area is None:
                    covered_area = tile_poly
                else:
                    covered_area = self.adapter.union(covered_area, tile_poly)
            
            if covered_area is None:
                raise ValueError("无法计算砖块联合区域")
            
        except Exception as e:
            print(f"错误：无法计算砖块联合区域: {e}")
            return {
                'coverage_ratio': 0.0,
                'gaps': [],
                'total_gap_area': target_area,
                'is_complete': False,
                'error': f'几何计算失败: {e}'
            }
        
        # 4. 计算未覆盖区域（空洞）（使用几何库抽象层）
        try:
            # 使用几何库抽象层的difference方法计算差集
            uncovered_geoms = self.adapter.difference(target_poly, covered_area)
            
            # 处理未覆盖区域
            gaps = []
            total_gap_area = 0.0
            
            # uncovered_geoms 可能是单个几何体或几何体列表
            if not isinstance(uncovered_geoms, list):
                uncovered_geoms = [uncovered_geoms] if uncovered_geoms else []
            
            for uncovered_geom in uncovered_geoms:
                if uncovered_geom is None:
                    continue
                    
                try:
                    gap_area = self.adapter.get_area(uncovered_geom)
                    if gap_area > self.tolerance:
                        # 计算质心
                        vertices = self.adapter.get_vertices(uncovered_geom)
                        if vertices:
                            # 计算质心（简单平均）
                            centroid_x = sum(v[0] for v in vertices) / len(vertices)
                            centroid_y = sum(v[1] for v in vertices) / len(vertices)
                            centroid = (centroid_x, centroid_y)
                        else:
                            centroid = (0.0, 0.0)
                        
                        gap = CoverageGap(
                            geometry_obj=uncovered_geom,
                            area=gap_area,
                            centroid=centroid
                        )
                        gaps.append(gap)
                        total_gap_area += gap_area
                        
                except Exception as e:
                    print(f"警告：跳过无效的空洞几何体: {e}")
            
        except Exception as e:
            print(f"错误：无法计算未覆盖区域: {e}")
            return {
                'coverage_ratio': 0.0,
                'gaps': [],
                'total_gap_area': target_area,
                'is_complete': False,
                'error': f'空洞计算失败: {e}'
            }
        
        # 5. 计算覆盖率
        coverage_ratio = (target_area - total_gap_area) / target_area if target_area > 0 else 0.0
        
        # 6. 判断是否完整覆盖
        tile_area = tile_width * tile_height
        min_gap_area = tile_area * self.min_gap_area_ratio
        critical_gaps = [gap for gap in gaps if gap.area > min_gap_area]
        
        is_complete = len(critical_gaps) == 0
        
        print(f"覆盖率: {coverage_ratio:.4f}")
        print(f"空洞数量: {len(gaps)}")
        print(f"关键空洞数量: {len(critical_gaps)}")
        print(f"总空洞面积: {total_gap_area:.2f}")
        
        return {
            'coverage_ratio': coverage_ratio,
            'gaps': gaps,
            'critical_gaps': critical_gaps,
            'total_gap_area': total_gap_area,
            'is_complete': is_complete,
            'target_area': target_area,
            'covered_area': target_area - total_gap_area,
            'error': None
        }
    
    def generate_gap_filling_tiles(self, 
                                  gaps: List[CoverageGap],
                                  tile_width: float,
                                  tile_height: float,
                                  existing_layout) -> List[Dict]:
        """
        为空洞区域生成填充砖块
        
        Args:
            gaps: 空洞列表
            tile_width: 砖块宽度
            tile_height: 砖块高度
            existing_layout: 现有布局
            
        Returns:
            新生成的填充砖块列表
        """
        print("开始生成空洞填充砖块...")
        
        filling_tiles = []
        
        for i, gap in enumerate(gaps):
            if not gap.is_critical:
                continue  # 跳过非关键空洞
            
            print(f"处理空洞 {i+1}/{len(gaps)}, 面积: {gap.area:.2f}")
            
            # 获取空洞的边界框（使用几何库抽象层）
            vertices = self.adapter.get_vertices(gap.geometry_obj)
            if not vertices:
                continue
            
            xs = [v[0] for v in vertices]
            ys = [v[1] for v in vertices]
            minx, maxx = min(xs), max(xs)
            miny, maxy = min(ys), max(ys)
            
            # 在空洞区域内生成小网格
            grid_spacing = min(tile_width, tile_height) * 0.5  # 使用较小的网格间距
            
            x_steps = max(1, int((maxx - minx) / grid_spacing) + 1)
            y_steps = max(1, int((maxy - miny) / grid_spacing) + 1)
            
            for x_idx in range(x_steps):
                for y_idx in range(y_steps):
                    # 计算候选砖块中心
                    center_x = minx + (x_idx + 0.5) * (maxx - minx) / x_steps
                    center_y = miny + (y_idx + 0.5) * (maxy - miny) / y_steps
                    
                    # 检查中心点是否在空洞内（使用几何库抽象层）
                    if not self.adapter.contains_point(gap.geometry_obj, center_x, center_y):
                        continue
                    
                    # 创建候选砖块
                    candidate_tile = self._create_candidate_tile(
                        center_x, center_y, tile_width, tile_height
                    )
                    
                    # 检查砖块是否与空洞有足够的重叠（使用几何库抽象层）
                    tile_poly = self.adapter.create_polygon(candidate_tile['bounds'])
                    tile_area = self.adapter.get_area(tile_poly)
                    
                    # 计算交集
                    intersection = self.adapter.intersection(gap.geometry_obj, tile_poly)
                    if intersection is None:
                        continue
                    
                    intersection_area = self.adapter.get_area(intersection)
                    
                    if intersection_area > tile_area * 0.3:  # 至少30%重叠
                        # 裁切砖块以适应空洞
                        clipped_bounds = self.adapter.get_vertices(intersection)
                        
                        if len(clipped_bounds) >= 3:  # 确保是有效多边形
                            filling_tile = {
                                'centroid': (center_x, center_y),
                                'bounds': clipped_bounds,
                                'area': intersection_area,
                                'type': 'gap_filling',
                                'gap_index': i
                            }
                            filling_tiles.append(filling_tile)
        
        print(f"生成了 {len(filling_tiles)} 个填充砖块")
        return filling_tiles
    
    def _create_candidate_tile(self, center_x: float, center_y: float, 
                              width: float, height: float) -> Dict:
        """创建候选砖块"""
        half_w, half_h = width / 2, height / 2
        bounds = [
            (center_x - half_w, center_y - half_h),
            (center_x + half_w, center_y - half_h),
            (center_x + half_w, center_y + half_h),
            (center_x - half_w, center_y + half_h)
        ]
        
        return {
            'centroid': (center_x, center_y),
            'bounds': bounds,
            'area': width * height,
            'type': 'candidate'
        }
    
    def auto_fix_coverage(self, 
                         target_polygon: List[Tuple[float, float]], 
                         layout,
                         tile_width: float, 
                         tile_height: float) -> Dict:
        """
        自动修正砖块覆盖，填补空洞
        
        Args:
            target_polygon: 目标多边形
            layout: 原始布局
            tile_width: 砖块宽度
            tile_height: 砖块高度
            
        Returns:
            修正后的结果
        """
        print("开始自动修正砖块覆盖...")
        
        # 1. 验证当前覆盖情况
        validation_result = self.validate_coverage(
            target_polygon, layout, tile_width, tile_height
        )
        
        if validation_result['is_complete']:
            print("✅ 覆盖已完整，无需修正")
            return {
                'success': True,
                'original_coverage': validation_result['coverage_ratio'],
                'final_coverage': validation_result['coverage_ratio'],
                'added_tiles': 0,
                'message': '覆盖已完整'
            }
        
        # 2. 生成填充砖块
        critical_gaps = validation_result.get('critical_gaps', [])
        if not critical_gaps:
            print("✅ 无关键空洞，覆盖可接受")
            return {
                'success': True,
                'original_coverage': validation_result['coverage_ratio'],
                'final_coverage': validation_result['coverage_ratio'],
                'added_tiles': 0,
                'message': '无关键空洞'
            }
        
        filling_tiles = self.generate_gap_filling_tiles(
            critical_gaps, tile_width, tile_height, layout
        )
        
        if not filling_tiles:
            print("⚠️ 无法生成填充砖块")
            return {
                'success': False,
                'original_coverage': validation_result['coverage_ratio'],
                'final_coverage': validation_result['coverage_ratio'],
                'added_tiles': 0,
                'message': '无法生成填充砖块'
            }
        
        # 3. 将填充砖块添加到布局中
        for tile in filling_tiles:
            layout.add_cut_tile(tile)
        
        # 4. 重新验证覆盖情况
        final_validation = self.validate_coverage(
            target_polygon, layout, tile_width, tile_height
        )
        
        print(f"修正完成:")
        print(f"  原始覆盖率: {validation_result['coverage_ratio']:.4f}")
        print(f"  最终覆盖率: {final_validation['coverage_ratio']:.4f}")
        print(f"  添加砖块数: {len(filling_tiles)}")
        
        return {
            'success': True,
            'original_coverage': validation_result['coverage_ratio'],
            'final_coverage': final_validation['coverage_ratio'],
            'added_tiles': len(filling_tiles),
            'message': f'成功添加 {len(filling_tiles)} 个填充砖块'
        }


def validate_and_fix_layout(target_polygon: List[Tuple[float, float]], 
                           layout,
                           tile_width: float, 
                           tile_height: float,
                           auto_fix: bool = True,
                           engine: str = 'pythonocc') -> Dict:
    """
    验证并自动修正砖块布局的覆盖完整性
    
    这是一个便捷的入口函数，集成了验证和修正功能。
    
    Args:
        target_polygon: 目标多边形
        layout: 砖块布局
        tile_width: 砖块宽度
        tile_height: 砖块高度
        auto_fix: 是否自动修正空洞
        engine: 几何引擎类型，默认使用pythonocc-core
        
    Returns:
        验证和修正结果
    """
    validator = CoverageValidator(engine=engine)
    
    if auto_fix:
        return validator.auto_fix_coverage(
            target_polygon, layout, tile_width, tile_height
        )
    else:
        validation_result = validator.validate_coverage(
            target_polygon, layout, tile_width, tile_height
        )
        return {
            'success': validation_result['error'] is None,
            'coverage_ratio': validation_result['coverage_ratio'],
            'is_complete': validation_result['is_complete'],
            'gap_count': len(validation_result['gaps']),
            'critical_gap_count': len(validation_result.get('critical_gaps', [])),
            'message': '仅验证，未修正'
        }
