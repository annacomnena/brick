import unittest
import time
import math
from shapely.geometry import Polygon, Point
from tileopt.grid_generator import generate_regular_grid, GridCell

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
                grid = generate_regular_grid(
                    polygon=self.narrow_polygon,
                    tile_width=self.tile_width,
                    tile_height=self.tile_height,
                    gap=self.gap,
                    angle=angle_rad
                )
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
            grid = generate_regular_grid(
                polygon=self.square_polygon,
                tile_width=self.tile_width,
                tile_height=self.tile_height,
                gap=self.gap,
                angle=angle_rad
            )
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
        grid = generate_regular_grid(
            polygon=self.circular_polygon,
            tile_width=self.tile_width,
            tile_height=self.tile_height,
            gap=self.gap,
            angle=angle_rad
        )
        end_time = time.time()

        duration = end_time - start_time
        print(f"Circular polygon duration: {duration:.4f}s, Cells: {len(grid)}")

        self.assertLess(duration, 1.0, "Grid generation for a circular polygon took too long.")
        self.assertGreater(len(grid), 0, "Grid for circular polygon should not be empty.")
        self.assertTrue(all(isinstance(cell, GridCell) for cell in grid))

if __name__ == '__main__':
    unittest.main()
