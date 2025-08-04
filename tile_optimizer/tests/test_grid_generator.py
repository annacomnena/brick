import unittest
import time
import math
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union
from tileopt.grid_generator import generate_regular_grid, GridCell, generate_adaptive_flood_fill_grid

class TestGridGenerator(unittest.TestCase):

    def setUp(self):
        """在每个测试方法运行前设置测试数据。"""
        self.narrow_polygon = list(Polygon([(0, 0), (10000, 0), (10000, 10), (0, 10)]).exterior.coords)
        self.square_polygon = list(Polygon([(0, 0), (1000, 0), (1000, 1000), (0, 1000)]).exterior.coords)
        # 创建一个由64个顶点逼近的圆形
        self.circular_polygon = list(Point(500, 500).buffer(500, resolution=16).exterior.coords)
        self.tile_width = 300
        self.tile_height = 600
        self.gap = 5

    def test_generate_grid_with_narrow_polygon(self):
        """
        测试 generate_regular_grid 在处理狭长多边形时的行为。
        """
        print("\n--- Testing Narrow Polygon ---")
        # 使用不同的角度进行测试
        for angle_deg in [0, 30, 45, 90]:
            with self.subTest(angle=angle_deg):
                angle_rad = math.radians(angle_deg)
                
                start_time = time.time()
                grid_gen = generate_regular_grid(
                    polygon=self.narrow_polygon,
                    tile_width=self.tile_width,
                    tile_height=self.tile_height,
                    gap=self.gap,
                    angle=angle_rad
                )
                start_time = time.time()
                grid = list(grid_gen)
                end_time = time.time()

                duration = end_time - start_time
                print(f"Angle: {angle_deg}, Duration: {duration:.4f}s, Cells: {len(grid)}")

                # 断言1: 执行时间不能过长
                self.assertLess(duration, 10.0, f"Grid generation for angle {angle_deg} took too long: {duration}")

                # 断言2: 应该生成有效的网格
                self.assertGreater(len(grid), 0, f"Grid should not be empty for angle {angle_deg}")
                self.assertTrue(all(isinstance(cell, GridCell) for cell in grid))

    def test_generate_grid_performance_with_square_polygon(self):
        """
        测试 generate_regular_grid 在处理常规多边形时的性能。
        """
        print("\n--- Testing Square Polygon Performance ---")
        angle_rad = 0
        
        start_time = time.time()
        num_runs = 10
        grid = []
        for _ in range(num_runs):
            grid_gen = generate_regular_grid(
                polygon=self.square_polygon,
                tile_width=self.tile_width,
                tile_height=self.tile_height,
                gap=self.gap,
                angle=angle_rad
            )
            grid = list(grid_gen)
        end_time = time.time()

        avg_duration = (end_time - start_time) / num_runs
        print(f"Square polygon average generation time: {avg_duration:.4f} seconds")

        # 断言：平均执行时间应该非常快
        self.assertLess(avg_duration, 0.5, "Grid generation for a standard polygon is too slow.")
        
        # 断言：应该生成了网格
        self.assertGreater(len(grid), 0, "Grid for square polygon should not be empty.")
        self.assertTrue(all(isinstance(cell, GridCell) for cell in grid))

    def test_generate_grid_with_circular_polygon(self):
        """
        测试 generate_regular_grid 在处理圆形多边形时的行为。
        """
        print("\n--- Testing Circular Polygon ---")
        angle_rad = math.radians(15) # 用一个小的旋转角度测试

        start_time = time.time()
        grid_gen = generate_regular_grid(
            polygon=self.circular_polygon,
            tile_width=self.tile_width,
            tile_height=self.tile_height,
            gap=self.gap,
            angle=angle_rad
        )
        grid = list(grid_gen)
        end_time = time.time()

        duration = end_time - start_time
        print(f"Circular polygon duration: {duration:.4f}s, Cells: {len(grid)}")

        self.assertLess(duration, 1.0, "Grid generation for a circular polygon took too long.")
        self.assertGreater(len(grid), 0, "Grid for circular polygon should not be empty.")
        self.assertTrue(all(isinstance(cell, GridCell) for cell in grid))


class TestAdaptiveGridGenerator(unittest.TestCase):

    def setUp(self):
        """设置测试用的多边形和参数。"""
        self.square_poly = Polygon([(0, 0), (100, 0), (100, 100), (0, 100)])
        self.c_shape_poly = Polygon([(0, 0), (100, 0), (100, 100), (80, 100), (80, 20), (20, 20), (20, 100), (0, 100)])
        self.poly_with_hole = Polygon(
            shell=[(0, 0), (200, 0), (200, 200), (0, 200)],
            holes=[[(50, 50), (150, 50), (150, 150), (50, 150)]]
        )
        self.tile_width = 30
        self.tile_height = 30
        self.gap = 0

    def test_simple_square(self):
        """测试简单的正方形多边形。"""
        grid_gen = generate_adaptive_flood_fill_grid(
            list(self.square_poly.exterior.coords),
            self.tile_width, self.tile_height, self.gap,
            target_shapely_polygon=self.square_poly
        )
        grid_cells = list(grid_gen)
        # 预期 (100/30) -> 4x4 = 16 个单元格
        self.assertGreaterEqual(len(grid_cells), 9)
        self.assertLessEqual(len(grid_cells), 16)
        self.assertTrue(all(isinstance(cell, GridCell) for cell in grid_cells))

    def test_c_shaped_polygon(self):
        """测试C形凹多边形。"""
        grid_gen = generate_adaptive_flood_fill_grid(
            list(self.c_shape_poly.exterior.coords),
            self.tile_width, self.tile_height, self.gap,
            target_shapely_polygon=self.c_shape_poly
        )
        grid_cells = list(grid_gen)
        self.assertGreater(len(grid_cells), 0, "对于C形多边形应生成网格")
        
        # 验证所有单元格中心点都在多边形内部
        for cell in grid_cells:
            self.assertTrue(self.c_shape_poly.contains(Point(cell.centroid)))

    def test_rotated_grid(self):
        """测试带旋转的网格生成。"""
        angle_rad = math.radians(45)
        grid_gen = generate_adaptive_flood_fill_grid(
            list(self.square_poly.exterior.coords),
            self.tile_width, self.tile_height, self.gap,
            angle=angle_rad,
            target_shapely_polygon=self.square_poly
        )
        grid_cells = list(grid_gen)
        self.assertGreater(len(grid_cells), 0, "旋转网格应生成")
        self.assertAlmostEqual(grid_cells[0].angle, angle_rad)

    def test_polygon_with_hole(self):
        """测试带孔洞的多边形。"""
        hole = Polygon(self.poly_with_hole.interiors[0])
        grid_gen = generate_adaptive_flood_fill_grid(
            list(self.poly_with_hole.exterior.coords),
            self.tile_width, self.tile_height, self.gap,
            target_shapely_polygon=self.poly_with_hole
        )
        grid_cells = list(grid_gen)
        self.assertGreater(len(grid_cells), 0, "带孔多边形应生成网格")

        # 确保没有单元格的中心点落在孔洞内
        for cell in grid_cells:
            self.assertFalse(hole.contains(Point(cell.centroid)), "单元格不应在孔洞内")

    def test_coverage(self):
        """关键测试：验证生成的所有网格的并集是否完全覆盖原始多边形。"""
        grid_gen = generate_adaptive_flood_fill_grid(
            list(self.square_poly.exterior.coords),
            self.tile_width, self.tile_height, self.gap,
            target_shapely_polygon=self.square_poly
        )
        grid_cells = list(grid_gen)
        
        self.assertGreater(len(grid_cells), 0)

        # 计算所有生成单元格的并集
        cell_polygons = [Polygon(cell.bounds) for cell in grid_cells]
        union_of_cells = unary_union(cell_polygons)

        # 验证原始多边形是否被单元格的并集所覆盖
        # 使用一个小的负缓冲区来处理浮点精度问题
        self.assertTrue(union_of_cells.contains(self.square_poly.buffer(-1e-9)))
        
        # 验证覆盖率非常高
        coverage_area = self.square_poly.intersection(union_of_cells).area
        coverage_ratio = coverage_area / self.square_poly.area
        self.assertGreater(coverage_ratio, 0.99, "新算法的覆盖率应高于99%")


if __name__ == '__main__':
    unittest.main()
