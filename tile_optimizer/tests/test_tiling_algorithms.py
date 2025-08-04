"""
铺装算法模块单元测试 (`tileopt/tiling_algorithms.py`)
"""

import unittest
import math
from shapely.geometry import Polygon as ShapelyPolygon

# 待测试的模块
from tileopt.tiling_algorithms import simulate_layout, TileLayout

class TestSingleTilePlacement(unittest.TestCase):
    """
    测试在基本几何图形上放置单个或多个砖块的核心功能。
    这些测试旨在验证 `simulate_layout` 的几何计算和裁切逻辑，
    而不涉及复杂的参数优化。
    """

    def setUp(self):
        """设置通用的测试参数"""
        self.base_params = {
            'tile_width': 30.0,
            'tile_height': 60.0,
            'angle': 0.0,
            'offset_x': 0.0,
            'offset_y': 0.0,
            'gap': 0.0,
            'clip_engine': 'shapely'
        }

    def test_place_tile_on_large_triangle(self):
        """
        测试用例 1: 在大三角形中成功放置砖块
        目的: 验证在无干扰的、足够大的凸多边形内，算法能成功生成至少一个布局。
        """
        # 1. 构造测试数据
        polygon = [(0, 0), (200, 0), (0, 200)]
        shapely_polygon = ShapelyPolygon(polygon)
        params = self.base_params.copy()

        # 2. 调用待测试函数
        layout = simulate_layout(polygon, params, shapely_polygon)

        # 3. 断言结果
        self.assertIsInstance(layout, TileLayout)
        self.assertGreater(layout.get_total_tiles(), 0, "在足够大的三角形中应至少放置一块砖")
        print(f"\n[TestLargeTriangle] 成功放置了 {layout.get_total_tiles()} 块砖。")

    def _create_circle_polygon(self, radius=100, num_segments=100):
        """辅助函数，创建一个多边形来逼近圆形"""
        points = []
        for i in range(num_segments):
            angle = 2 * math.pi * i / num_segments
            # 将圆心移至 (radius, radius) 以确保所有坐标为正
            x = radius + radius * math.cos(angle)
            y = radius + radius * math.sin(angle)
            points.append((x, y))
        return points

    def test_place_tile_on_circle(self):
        """
        测试用例 2: 在圆形中成功放置砖块
        目的: 验证算法处理非矩形、曲线边界（通过多边形逼近）的能力。
        """
        # 1. 构造测试数据
        polygon = self._create_circle_polygon(radius=100)
        shapely_polygon = ShapelyPolygon(polygon)
        params = self.base_params.copy()

        # 2. 调用待测试函数
        layout = simulate_layout(polygon, params, shapely_polygon)

        # 3. 断言结果
        self.assertIsInstance(layout, TileLayout)
        self.assertGreater(layout.get_total_tiles(), 0, "在足够大的圆形中应至少放置一块砖")
        print(f"[TestCircle] 成功放置了 {layout.get_total_tiles()} 块砖。")

    def test_no_tile_on_small_triangle(self):
        """
        测试用例 3: 在过小的图形中不放置任何砖块
        目的: 验证算法的边界条件，确保在空间不足时不会错误地生成布局。
        """
        # 1. 构造测试数据
        polygon = [(0, 0), (10, 0), (0, 10)] # 远小于一块砖
        shapely_polygon = ShapelyPolygon(polygon)
        params = self.base_params.copy()

        # 2. 调用待测试函数
        layout = simulate_layout(polygon, params, shapely_polygon)

        # 3. 断言结果
        self.assertIsInstance(layout, TileLayout)
        self.assertEqual(layout.get_total_tiles(), 0, "在过小的三角形中不应放置任何砖块")
        print(f"[TestSmallTriangle] 成功验证在小图形上不放置任何砖块。")

    def test_layout_on_c_shape_with_new_generator(self):
        """
        测试用例 4: 使用新的默认生成器在C形多边形上进行布局
        目的: 验证 simulate_layout 在使用新的洪水填充算法时，能有效处理凹多边形，并达到高覆盖率。
        """
        # 1. 构造测试数据
        polygon = [(0, 0), (200, 0), (200, 200), (150, 200), (150, 50), (50, 50), (50, 200), (0, 200)]
        shapely_polygon = ShapelyPolygon(polygon)
        params = self.base_params.copy()

        # 2. 调用待测试函数 (默认使用新的 generate_adaptive_flood_fill_grid)
        layout = simulate_layout(polygon, params, shapely_polygon)

        # 3. 断言结果
        self.assertIsInstance(layout, TileLayout)
        self.assertGreater(layout.get_total_tiles(), 0, "在C形多边形中应能放置砖块")

        # 4. 验证覆盖率
        # 这是对新算法集成效果的关键验证
        from tileopt.geometry_adapter import get_geometry_adapter
        adapter = get_geometry_adapter('shapely')
        
        full_tiles = [layout.get_full_tile_at(i) for i in range(layout.get_full_tile_count())]
        all_tiles_geom = [adapter.create_polygon(t['bounds']) for t in full_tiles + layout.cut_tiles]
        
        if not all_tiles_geom:
            total_coverage_area = 0
        else:
            union_of_tiles = adapter.union_many(all_tiles_geom)
            # 确保与原始多边形求交集时，类型匹配
            target_polygon_geom = adapter.create_polygon(polygon)
            intersected_geom = adapter.intersection(union_of_tiles, target_polygon_geom)
            total_coverage_area = adapter.get_area(intersected_geom)

        target_area = adapter.get_area(adapter.create_polygon(polygon))
        coverage_ratio = total_coverage_area / target_area if target_area > 0 else 0
        
        print(f"[TestCShape] C形布局砖块数: {layout.get_total_tiles()}, 覆盖率: {coverage_ratio:.4f}")
        self.assertGreater(coverage_ratio, 0.95, "新算法在C形多边形上的覆盖率应高于95%")


if __name__ == '__main__':
    unittest.main()