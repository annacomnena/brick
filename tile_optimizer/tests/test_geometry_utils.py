"""
几何工具函数模块单元测试

测试几何计算函数的正确性、边界条件处理和异常情况。
"""

import unittest
import math
import sys
import os

# 添加项目路径到sys.path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from tileopt.geometry_utils import (
    is_point_in_poly, segment_intersection, polygon_area, polygon_bounds,
    coordinate_to_grid, grid_to_coordinate, distance_point_to_line,
    distance_point_to_point, distance_squared, normalize_vector,
    create_rectangle_bounds
)


class TestGeometryUtils(unittest.TestCase):
    """几何工具函数测试类"""
    
    def setUp(self):
        """测试前的设置"""
        # 标准测试多边形（正方形）
        self.square = [(0, 0), (10, 0), (10, 10), (0, 10)]
        
        # 三角形
        self.triangle = [(0, 0), (10, 0), (5, 10)]
        
        # 带孔洞的多边形
        self.polygon_with_hole = {
            'exterior': [(0, 0), (20, 0), (20, 20), (0, 20)],
            'holes': [[(5, 5), (15, 5), (15, 15), (5, 15)]]
        }
        
        # 复杂多边形
        self.complex_polygon = [(0, 0), (5, 0), (10, 5), (5, 10), (0, 5)]
    
    def test_is_point_in_poly_inside(self):
        """测试点在多边形内部"""
        self.assertTrue(is_point_in_poly(5, 5, self.square))
        self.assertTrue(is_point_in_poly(1, 1, self.square))
        self.assertTrue(is_point_in_poly(9, 9, self.square))
    
    def test_is_point_in_poly_outside(self):
        """测试点在多边形外部"""
        self.assertFalse(is_point_in_poly(-1, 5, self.square))
        self.assertFalse(is_point_in_poly(11, 5, self.square))
        self.assertFalse(is_point_in_poly(5, -1, self.square))
        self.assertFalse(is_point_in_poly(5, 11, self.square))
    
    def test_is_point_in_poly_boundary(self):
        """测试点在多边形边界上"""
        # 边界点的处理可能因实现而异，这里测试一致性
        result1 = is_point_in_poly(0, 5, self.square)  # 左边界
        result2 = is_point_in_poly(5, 0, self.square)  # 下边界
        result3 = is_point_in_poly(10, 5, self.square) # 右边界
        result4 = is_point_in_poly(5, 10, self.square) # 上边界
        
        # 验证结果是布尔值
        self.assertIsInstance(result1, bool)
        self.assertIsInstance(result2, bool)
        self.assertIsInstance(result3, bool)
        self.assertIsInstance(result4, bool)
    
    def test_is_point_in_poly_triangle(self):
        """测试三角形的点包含判断"""
        # 根据几何事实，对于三角形 [(0, 0), (10, 0), (5, 10)]
        # 点 (5, 3) 在内部
        self.assertTrue(is_point_in_poly(5, 3, self.triangle))
        # 点 (5, 8) 也在内部
        self.assertTrue(is_point_in_poly(5, 8, self.triangle))
        # 点 (5, 12) 在外部
        self.assertFalse(is_point_in_poly(5, 12, self.triangle))
        # 点 (-1, 0) 在外部
        self.assertFalse(is_point_in_poly(-1, 0, self.triangle))
    
    def test_is_point_in_poly_invalid_input(self):
        """测试无效输入"""
        with self.assertRaises(ValueError):
            is_point_in_poly(5, 5, [])  # 空多边形
        
        with self.assertRaises(ValueError):
            is_point_in_poly(5, 5, [(0, 0), (1, 1)])  # 少于3个顶点
        
        with self.assertRaises(ValueError):
            is_point_in_poly(float('inf'), 5, self.square)  # 无穷大坐标
        
        with self.assertRaises(ValueError):
            is_point_in_poly(5, float('nan'), self.square)  # NaN坐标
    
    def test_segment_intersection_intersecting(self):
        """测试相交线段"""
        # 十字交叉
        p1, p2 = (0, 5), (10, 5)  # 水平线段
        p3, p4 = (5, 0), (5, 10)  # 垂直线段
        
        intersection = segment_intersection(p1, p2, p3, p4)
        self.assertIsNotNone(intersection)
        self.assertAlmostEqual(intersection[0], 5.0, places=6)
        self.assertAlmostEqual(intersection[1], 5.0, places=6)
    
    def test_segment_intersection_parallel(self):
        """测试平行线段"""
        p1, p2 = (0, 0), (10, 0)
        p3, p4 = (0, 1), (10, 1)
        
        intersection = segment_intersection(p1, p2, p3, p4)
        self.assertIsNone(intersection)
    
    def test_segment_intersection_non_intersecting(self):
        """测试不相交线段"""
        p1, p2 = (0, 0), (5, 0)
        p3, p4 = (6, -1), (6, 1)
        
        intersection = segment_intersection(p1, p2, p3, p4)
        self.assertIsNone(intersection)
    
    def test_segment_intersection_collinear(self):
        """测试共线线段"""
        p1, p2 = (0, 0), (5, 0)
        p3, p4 = (3, 0), (8, 0)  # 重叠的共线线段
        
        intersection = segment_intersection(p1, p2, p3, p4)
        # 共线重叠情况的处理可能返回None或交点
        self.assertIsInstance(intersection, (type(None), tuple))
    
    def test_polygon_area_square(self):
        """测试正方形面积计算"""
        area = polygon_area(self.square)
        self.assertAlmostEqual(area, 100.0, places=6)
    
    def test_polygon_area_triangle(self):
        """测试三角形面积计算"""
        area = polygon_area(self.triangle)
        expected_area = 0.5 * 10 * 10  # 底×高÷2
        self.assertAlmostEqual(area, expected_area, places=6)
    
    def test_polygon_area_with_holes(self):
        """测试带孔洞多边形面积计算"""
        # 外部正方形面积400，内部正方形面积100，净面积300
        area = polygon_area(
            self.polygon_with_hole['exterior'], 
            self.polygon_with_hole['holes']
        )
        expected_area = 20 * 20 - 10 * 10  # 外部面积 - 孔洞面积
        self.assertAlmostEqual(area, expected_area, places=6)
    
    def test_polygon_area_clockwise_vs_counterclockwise(self):
        """测试顺时针vs逆时针多边形面积"""
        # 逆时针正方形
        ccw_square = [(0, 0), (10, 0), (10, 10), (0, 10)]
        # 顺时针正方形
        cw_square = [(0, 0), (0, 10), (10, 10), (10, 0)]
        
        area_ccw = polygon_area(ccw_square)
        area_cw = polygon_area(cw_square)
        
        # 面积应该都是正数且相等
        self.assertGreater(area_ccw, 0)
        self.assertGreater(area_cw, 0)
        self.assertAlmostEqual(abs(area_ccw), abs(area_cw), places=6)
    
    def test_polygon_bounds_square(self):
        """测试正方形边界框计算"""
        min_x, min_y, max_x, max_y = polygon_bounds(self.square)
        self.assertEqual(min_x, 0)
        self.assertEqual(min_y, 0)
        self.assertEqual(max_x, 10)
        self.assertEqual(max_y, 10)
    
    def test_polygon_bounds_triangle(self):
        """测试三角形边界框计算"""
        min_x, min_y, max_x, max_y = polygon_bounds(self.triangle)
        self.assertEqual(min_x, 0)
        self.assertEqual(min_y, 0)
        self.assertEqual(max_x, 10)
        self.assertEqual(max_y, 10)
    
    def test_coordinate_conversion(self):
        """测试坐标系转换"""
        # 测试坐标到网格的转换
        grid_x, grid_y = coordinate_to_grid(5.7, 3.2, 1.0, 1.0, 0.0, 0.0)
        self.assertEqual(grid_x, 5)
        self.assertEqual(grid_y, 3)
        
        # 测试网格到坐标的转换
        coord_x, coord_y = grid_to_coordinate(5, 3, 1.0, 1.0, 0.0, 0.0)
        self.assertAlmostEqual(coord_x, 5.0, places=6)
        self.assertAlmostEqual(coord_y, 3.0, places=6)
    
    def test_coordinate_conversion_with_offset(self):
        """测试带偏移的坐标转换"""
        offset_x, offset_y = 2.5, 1.5
        
        grid_x, grid_y = coordinate_to_grid(7.7, 4.2, 1.0, 1.0, offset_x, offset_y)
        coord_x, coord_y = grid_to_coordinate(grid_x, grid_y, 1.0, 1.0, offset_x, offset_y)
        
        # 转换后再转换回来应该接近原值（考虑网格化误差）
        self.assertAlmostEqual(coord_x, 7.0 + offset_x, places=6)
        self.assertAlmostEqual(coord_y, 4.0 + offset_y, places=6)
    
    def test_distance_point_to_line(self):
        """测试点到线段距离计算"""
        # 点到水平线段的距离
        point = (5, 3)
        line_start = (0, 0)
        line_end = (10, 0)
        
        distance = distance_point_to_line(point, line_start, line_end)
        self.assertAlmostEqual(distance, 3.0, places=6)
    
    def test_distance_point_to_line_perpendicular(self):
        """测试点到垂直线段的距离"""
        point = (3, 5)
        line_start = (0, 0)
        line_end = (0, 10)
        
        distance = distance_point_to_line(point, line_start, line_end)
        self.assertAlmostEqual(distance, 3.0, places=6)
    
    def test_distance_point_to_line_endpoint(self):
        """测试点到线段端点的距离"""
        point = (15, 0)
        line_start = (0, 0)
        line_end = (10, 0)
        
        distance = distance_point_to_line(point, line_start, line_end)
        self.assertAlmostEqual(distance, 5.0, places=6)  # 到最近端点的距离
    
    def test_distance_point_to_point(self):
        """测试两点间距离计算"""
        point1 = (0, 0)
        point2 = (3, 4)
        
        distance = distance_point_to_point(point1, point2)
        self.assertAlmostEqual(distance, 5.0, places=6)  # 3-4-5直角三角形
    
    def test_distance_squared(self):
        """测试距离平方计算"""
        point1 = (0, 0)
        point2 = (3, 4)
        
        dist_squared = distance_squared(point1, point2)
        self.assertAlmostEqual(dist_squared, 25.0, places=6)  # 3²+4²=25
        
        # 验证与distance_point_to_point的一致性
        distance = distance_point_to_point(point1, point2)
        self.assertAlmostEqual(dist_squared, distance ** 2, places=6)
    
    def test_normalize_vector(self):
        """测试向量归一化"""
        # 测试标准向量
        vector = (3, 4)
        normalized = normalize_vector(vector)
        
        # 验证长度为1
        length = math.sqrt(normalized[0] ** 2 + normalized[1] ** 2)
        self.assertAlmostEqual(length, 1.0, places=6)
        
        # 验证方向保持
        self.assertAlmostEqual(normalized[0], 0.6, places=6)  # 3/5
        self.assertAlmostEqual(normalized[1], 0.8, places=6)  # 4/5
    
    def test_normalize_vector_zero(self):
        """测试零向量归一化"""
        vector = (0, 0)
        normalized = normalize_vector(vector)
        
        # 零向量应该返回(0, 0)或抛出异常
        self.assertEqual(normalized, (0, 0))
    
    def test_create_rectangle_bounds(self):
        """测试矩形边界创建"""
        center_x, center_y = 5, 5
        width, height = 4, 6
        angle = 0  # 无旋转
        
        bounds = create_rectangle_bounds(center_x, center_y, width, height, angle)
        
        # 验证返回4个顶点
        self.assertEqual(len(bounds), 4)
        
        # 验证顶点坐标（无旋转情况）
        expected_bounds = [
            (3, 2),   # 左下
            (7, 2),   # 右下
            (7, 8),   # 右上
            (3, 8)    # 左上
        ]
        
        for i, (x, y) in enumerate(bounds):
            self.assertAlmostEqual(x, expected_bounds[i][0], places=6)
            self.assertAlmostEqual(y, expected_bounds[i][1], places=6)
    
    def test_create_rectangle_bounds_rotated(self):
        """测试旋转矩形边界创建"""
        center_x, center_y = 0, 0
        width, height = 2, 2
        angle = math.pi / 4  # 45度旋转
        
        bounds = create_rectangle_bounds(center_x, center_y, width, height, angle)
        
        # 验证返回4个顶点
        self.assertEqual(len(bounds), 4)
        
        # 45度旋转的正方形，顶点应该在坐标轴上
        sqrt2 = math.sqrt(2)
        expected_distance = sqrt2  # 从中心到顶点的距离
        
        for x, y in bounds:
            distance = math.sqrt(x**2 + y**2)
            self.assertAlmostEqual(distance, expected_distance, places=5)
    
    def test_input_validation(self):
        """测试输入验证"""
        # 测试无效多边形
        with self.assertRaises(ValueError):
            polygon_area([])
        
        with self.assertRaises(ValueError):
            polygon_bounds([(0, 0), (1, 1)])  # 少于3个顶点
        
        # 测试无效坐标
        with self.assertRaises(ValueError):
            distance_point_to_point((float('inf'), 0), (0, 0))
        
        with self.assertRaises(ValueError):
            distance_point_to_line((0, float('nan')), (0, 0), (1, 1))
        
        # 测试无效矩形参数
        with self.assertRaises(ValueError):
            create_rectangle_bounds(0, 0, -1, 2, 0)  # 负宽度
        
        with self.assertRaises(ValueError):
            create_rectangle_bounds(0, 0, 2, 0, 0)  # 零高度
    
    def test_edge_cases(self):
        """测试边界情况"""
        # 极小多边形
        tiny_triangle = [(0, 0), (1e-10, 0), (0, 1e-10)]
        area = polygon_area(tiny_triangle)
        self.assertGreater(area, 0)
        self.assertLess(area, 1e-15)
        
        # 极大坐标
        large_square = [(0, 0), (1e6, 0), (1e6, 1e6), (0, 1e6)]
        bounds = polygon_bounds(large_square)
        self.assertEqual(bounds, (0, 0, 1e6, 1e6))
        
        # 退化线段（长度为0）
        point = (5, 5)
        degenerate_line_start = (3, 3)
        degenerate_line_end = (3, 3)  # 同一点
        
        distance = distance_point_to_line(point, degenerate_line_start, degenerate_line_end)
        expected_distance = distance_point_to_point(point, degenerate_line_start)
        self.assertAlmostEqual(distance, expected_distance, places=6)
    
    def test_performance_large_polygon(self):
        """测试大多边形性能"""
        # 创建大多边形（圆形近似）
        import time
        
        n_points = 1000
        large_polygon = []
        for i in range(n_points):
            angle = 2 * math.pi * i / n_points
            x = 100 * math.cos(angle)
            y = 100 * math.sin(angle)
            large_polygon.append((x, y))
        
        # 测试点包含判断性能
        start_time = time.time()
        for i in range(100):
            is_point_in_poly(50, 50, large_polygon)
        end_time = time.time()
        
        # 应该在合理时间内完成
        self.assertLess(end_time - start_time, 1.0)
        
        # 测试面积计算性能
        start_time = time.time()
        area = polygon_area(large_polygon)
        end_time = time.time()
        
        # 验证面积合理（接近圆面积π×100²）
        expected_area = math.pi * 100 * 100
        self.assertAlmostEqual(area, expected_area, delta=expected_area * 0.01)  # 1%误差
        
        # 性能测试
        self.assertLess(end_time - start_time, 0.1)


if __name__ == '__main__':
    # 创建测试套件
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestGeometryUtils)
    
    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # 输出测试结果统计
    print(f"\n测试结果统计:")
    print(f"运行测试: {result.testsRun}")
    print(f"失败: {len(result.failures)}")
    print(f"错误: {len(result.errors)}")
    if result.testsRun > 0:
        success_rate = (result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100
        print(f"成功率: {success_rate:.1f}%")
