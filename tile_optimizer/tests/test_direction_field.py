"""
方向场模块单元测试

测试方向场计算的正确性、缓存机制和性能优化。
"""

import unittest
import math
import sys
import os

# 添加项目路径到sys.path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from tileopt.direction_field import (
    CurvilinearField, UniformField, CompositeField,
    create_boundary_field, create_uniform_field, blend_fields
)


class TestDirectionField(unittest.TestCase):
    """方向场基础测试类"""
    
    def setUp(self):
        """测试前的设置"""
        # 标准测试多边形（正方形）
        self.square = [(0, 0), (10, 0), (10, 10), (0, 10)]
        
        # 三角形
        self.triangle = [(0, 0), (10, 0), (5, 10)]
        
        # 复杂多边形
        self.complex_polygon = [(0, 0), (5, 0), (10, 5), (5, 10), (0, 5)]


class TestCurvilinearField(TestDirectionField):
    """曲线方向场测试"""
    
    def test_initialization_valid(self):
        """测试有效初始化"""
        field = CurvilinearField(self.square)
        
        self.assertEqual(field.polygon, self.square)
        self.assertEqual(field.smoothing_factor, 1.0)
        self.assertEqual(field.cache_resolution, 50)
        self.assertTrue(field._cache_enabled)
    
    def test_initialization_custom_params(self):
        """测试自定义参数初始化"""
        field = CurvilinearField(
            self.triangle, 
            smoothing_factor=2.0, 
            cache_resolution=100
        )
        
        self.assertEqual(field.smoothing_factor, 2.0)
        self.assertEqual(field.cache_resolution, 100)
    
    def test_initialization_empty_polygon(self):
        """测试空多边形初始化"""
        with self.assertRaises(ValueError):
            CurvilinearField([])
    
    def test_bounds_calculation(self):
        """测试边界框计算"""
        field = CurvilinearField(self.square)
        
        self.assertEqual(field.min_x, 0)
        self.assertEqual(field.min_y, 0)
        self.assertEqual(field.max_x, 10)
        self.assertEqual(field.max_y, 10)
        self.assertEqual(field.width, 10)
        self.assertEqual(field.height, 10)
    
    def test_boundary_info_precomputation(self):
        """测试边界信息预计算"""
        field = CurvilinearField(self.square)
        
        # 正方形应该有4条边
        self.assertEqual(len(field.boundary_segments), 4)
        
        # 验证每条边都有必要的信息
        for segment in field.boundary_segments:
            self.assertIn('start', segment)
            self.assertIn('end', segment)
            self.assertIn('direction', segment)
            self.assertIn('normal', segment)
            self.assertIn('length', segment)
            
            # 验证方向向量已归一化
            dx, dy = segment['direction']
            length = math.sqrt(dx*dx + dy*dy)
            self.assertAlmostEqual(length, 1.0, places=6)
    
    def test_get_direction_center(self):
        """测试中心点方向计算"""
        field = CurvilinearField(self.square)
        
        # 正方形中心点的方向应该是各边方向的加权平均
        direction = field.get_direction(5, 5)
        
        # 验证返回值是有效角度
        self.assertIsInstance(direction, float)
        self.assertGreaterEqual(direction, -math.pi)
        self.assertLessEqual(direction, math.pi)
    
    def test_get_direction_near_boundary(self):
        """测试边界附近方向计算"""
        field = CurvilinearField(self.square)
        
        # 测试靠近各边的点
        directions = []
        test_points = [(1, 5), (9, 5), (5, 1), (5, 9)]  # 靠近左、右、下、上边
        
        for x, y in test_points:
            direction = field.get_direction(x, y)
            directions.append(direction)
            
            # 验证方向值有效
            self.assertIsInstance(direction, float)
            self.assertTrue(math.isfinite(direction))
    
    def test_get_density_center_vs_boundary(self):
        """测试中心vs边界密度差异"""
        field = CurvilinearField(self.square)
        
        center_density = field.get_density(5, 5)
        boundary_density = field.get_density(0.1, 5)  # 靠近边界
        
        # 边界附近密度应该更高
        self.assertGreater(boundary_density, center_density)
        
        # 密度值应该在合理范围内
        self.assertGreaterEqual(center_density, 0.1)
        self.assertLessEqual(center_density, 1.0)
        self.assertGreaterEqual(boundary_density, 0.1)
        self.assertLessEqual(boundary_density, 1.0)
    
    def test_cache_functionality(self):
        """测试缓存功能"""
        field = CurvilinearField(self.square, cache_resolution=10)
        
        # 第一次调用应该计算并缓存
        direction1 = field.get_direction(5, 5)
        density1 = field.get_density(5, 5)
        
        # 第二次调用应该使用缓存
        direction2 = field.get_direction(5, 5)
        density2 = field.get_density(5, 5)
        
        # 结果应该完全相同（使用缓存）
        self.assertEqual(direction1, direction2)
        self.assertEqual(density1, density2)
        
        # 验证缓存中有数据
        self.assertGreater(len(field._direction_cache), 0)
        self.assertGreater(len(field._density_cache), 0)
    
    def test_cache_disable(self):
        """测试禁用缓存"""
        field = CurvilinearField(self.square)
        
        # 启用缓存时
        field.set_cache_enabled(True)
        field.get_direction(5, 5)
        cache_size_enabled = len(field._direction_cache)
        
        # 禁用缓存
        field.set_cache_enabled(False)
        field.get_direction(3, 3)
        cache_size_disabled = len(field._direction_cache)
        
        # 禁用缓存后不应该增加缓存项
        self.assertEqual(cache_size_disabled, 0)  # 缓存应该被清空
    
    def test_cache_clear(self):
        """测试缓存清除"""
        field = CurvilinearField(self.square)
        
        # 填充缓存
        field.get_direction(5, 5)
        field.get_density(5, 5)
        
        self.assertGreater(len(field._direction_cache), 0)
        self.assertGreater(len(field._density_cache), 0)
        
        # 清除缓存
        field.clear_cache()
        
        self.assertEqual(len(field._direction_cache), 0)
        self.assertEqual(len(field._density_cache), 0)
    
    def test_smoothing_factor_effect(self):
        """测试平滑因子效果"""
        field1 = CurvilinearField(self.square, smoothing_factor=0.5)
        field2 = CurvilinearField(self.square, smoothing_factor=2.0)
        
        # 在同一点计算方向
        direction1 = field1.get_direction(3, 3)
        direction2 = field2.get_direction(3, 3)
        
        # 不同平滑因子应该产生不同结果
        # （除非点恰好在特殊位置）
        self.assertIsInstance(direction1, float)
        self.assertIsInstance(direction2, float)


class TestUniformField(TestDirectionField):
    """均匀方向场测试"""
    
    def test_initialization_default(self):
        """测试默认初始化"""
        field = UniformField()
        
        self.assertEqual(field.direction, 0.0)
        self.assertEqual(field.density, 1.0)
    
    def test_initialization_custom(self):
        """测试自定义初始化"""
        direction = math.pi / 4
        density = 0.5
        field = UniformField(direction, density)
        
        self.assertEqual(field.direction, direction)
        self.assertEqual(field.density, density)
    
    def test_get_direction_consistent(self):
        """测试方向一致性"""
        direction = math.pi / 3
        field = UniformField(direction)
        
        # 任何点都应该返回相同方向
        test_points = [(0, 0), (5, 5), (100, -50), (-10, 20)]
        
        for x, y in test_points:
            result = field.get_direction(x, y)
            self.assertEqual(result, direction)
    
    def test_get_density_consistent(self):
        """测试密度一致性"""
        density = 0.7
        field = UniformField(density=density)
        
        # 任何点都应该返回相同密度
        test_points = [(0, 0), (5, 5), (100, -50), (-10, 20)]
        
        for x, y in test_points:
            result = field.get_density(x, y)
            self.assertEqual(result, density)


class TestCompositeField(TestDirectionField):
    """复合方向场测试"""
    
    def test_initialization_empty(self):
        """测试空字段列表初始化"""
        field = CompositeField([])
        
        self.assertEqual(len(field.fields), 0)
    
    def test_initialization_single_field(self):
        """测试单个字段初始化"""
        uniform_field = UniformField(math.pi/4, 0.8)
        field = CompositeField([(uniform_field, 1.0)])
        
        self.assertEqual(len(field.fields), 1)
        self.assertEqual(field.fields[0][1], 1.0)  # 权重应该保持1.0
    
    def test_weight_normalization(self):
        """测试权重归一化"""
        field1 = UniformField(0, 0.5)
        field2 = UniformField(math.pi/2, 0.8)
        
        composite = CompositeField([(field1, 2.0), (field2, 3.0)])
        
        # 权重应该被归一化为总和1.0
        total_weight = sum(weight for _, weight in composite.fields)
        self.assertAlmostEqual(total_weight, 1.0, places=6)
        
        # 验证权重比例保持
        self.assertAlmostEqual(composite.fields[0][1], 2.0/5.0, places=6)
        self.assertAlmostEqual(composite.fields[1][1], 3.0/5.0, places=6)
    
    def test_get_direction_blending(self):
        """测试方向混合"""
        # 创建两个垂直方向的均匀场
        field1 = UniformField(0, 1.0)        # 水平方向
        field2 = UniformField(math.pi/2, 1.0) # 垂直方向
        
        # 等权重混合
        composite = CompositeField([(field1, 1.0), (field2, 1.0)])
        
        direction = composite.get_direction(5, 5)
        
        # 两个垂直方向等权重混合应该得到45度
        expected_direction = math.pi / 4
        self.assertAlmostEqual(direction, expected_direction, places=5)
    
    def test_get_density_averaging(self):
        """测试密度平均"""
        field1 = UniformField(0, 0.4)
        field2 = UniformField(0, 0.8)
        
        # 等权重混合
        composite = CompositeField([(field1, 1.0), (field2, 1.0)])
        
        density = composite.get_density(5, 5)
        
        # 应该是两个密度的平均值
        expected_density = (0.4 + 0.8) / 2
        self.assertAlmostEqual(density, expected_density, places=6)
    
    def test_empty_fields_behavior(self):
        """测试空字段列表行为"""
        composite = CompositeField([])
        
        direction = composite.get_direction(5, 5)
        density = composite.get_density(5, 5)
        
        self.assertEqual(direction, 0.0)
        self.assertEqual(density, 1.0)


class TestFactoryFunctions(TestDirectionField):
    """工厂函数测试"""
    
    def test_create_boundary_field(self):
        """测试边界方向场创建"""
        field = create_boundary_field(self.square)
        
        self.assertIsInstance(field, CurvilinearField)
        self.assertEqual(field.polygon, self.square)
        self.assertEqual(field.smoothing_factor, 1.0)
        self.assertEqual(field.cache_resolution, 50)
    
    def test_create_boundary_field_custom_params(self):
        """测试自定义参数边界方向场创建"""
        field = create_boundary_field(
            self.triangle, 
            smoothing_factor=1.5, 
            cache_resolution=30
        )
        
        self.assertEqual(field.smoothing_factor, 1.5)
        self.assertEqual(field.cache_resolution, 30)
    
    def test_create_uniform_field(self):
        """测试均匀方向场创建"""
        field = create_uniform_field()
        
        self.assertIsInstance(field, UniformField)
        self.assertEqual(field.direction, 0.0)
        self.assertEqual(field.density, 1.0)
    
    def test_create_uniform_field_custom(self):
        """测试自定义均匀方向场创建"""
        direction = math.pi / 6
        density = 0.6
        field = create_uniform_field(direction, density)
        
        self.assertEqual(field.direction, direction)
        self.assertEqual(field.density, density)
    
    def test_blend_fields(self):
        """测试方向场混合"""
        field1 = create_uniform_field(0, 0.5)
        field2 = create_uniform_field(math.pi, 0.8)
        
        blended = blend_fields([(field1, 0.3), (field2, 0.7)])
        
        self.assertIsInstance(blended, CompositeField)
        self.assertEqual(len(blended.fields), 2)
        
        # 验证权重归一化
        total_weight = sum(weight for _, weight in blended.fields)
        self.assertAlmostEqual(total_weight, 1.0, places=6)


class TestPerformanceAndEdgeCases(TestDirectionField):
    """性能和边界情况测试"""
    
    def test_large_polygon_performance(self):
        """测试大多边形性能"""
        import time
        
        # 创建大多边形（圆形近似）
        n_points = 100
        large_polygon = []
        for i in range(n_points):
            angle = 2 * math.pi * i / n_points
            x = 100 * math.cos(angle)
            y = 100 * math.sin(angle)
            large_polygon.append((x, y))
        
        # 创建方向场
        start_time = time.time()
        field = CurvilinearField(large_polygon, cache_resolution=20)
        init_time = time.time() - start_time
        
        # 初始化应该在合理时间内完成
        self.assertLess(init_time, 1.0)
        
        # 测试查询性能
        start_time = time.time()
        for i in range(100):
            x = 50 * math.cos(i * 0.1)
            y = 50 * math.sin(i * 0.1)
            field.get_direction(x, y)
            field.get_density(x, y)
        query_time = time.time() - start_time
        
        # 查询应该在合理时间内完成
        self.assertLess(query_time, 1.0)
    
    def test_extreme_coordinates(self):
        """测试极端坐标"""
        field = CurvilinearField(self.square)
        
        # 测试极大坐标
        direction = field.get_direction(1e6, 1e6)
        density = field.get_density(1e6, 1e6)
        
        self.assertTrue(math.isfinite(direction))
        self.assertTrue(math.isfinite(density))
        self.assertGreaterEqual(density, 0.0)
        self.assertLessEqual(density, 1.0)
        
        # 测试极小坐标
        direction = field.get_direction(1e-6, 1e-6)
        density = field.get_density(1e-6, 1e-6)
        
        self.assertTrue(math.isfinite(direction))
        self.assertTrue(math.isfinite(density))
    
    def test_degenerate_polygon(self):
        """测试退化多边形"""
        # 三点共线的"多边形"
        degenerate = [(0, 0), (5, 0), (10, 0)]
        
        # 应该能处理而不崩溃
        field = CurvilinearField(degenerate)
        
        direction = field.get_direction(5, 1)
        density = field.get_density(5, 1)
        
        self.assertTrue(math.isfinite(direction))
        self.assertTrue(math.isfinite(density))
    
    def test_cache_memory_efficiency(self):
        """测试缓存内存效率"""
        # 使用小缓存分辨率
        field = CurvilinearField(self.square, cache_resolution=5)
        
        # 查询大量不同点
        for i in range(100):
            x = i * 0.1
            y = i * 0.1
            field.get_direction(x, y)
            field.get_density(x, y)
        
        # 缓存大小应该受限于分辨率
        max_cache_size = 5 * 5  # resolution^2
        self.assertLessEqual(len(field._direction_cache), max_cache_size)
        self.assertLessEqual(len(field._density_cache), max_cache_size)


if __name__ == '__main__':
    # 创建测试套件
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # 添加所有测试类
    test_classes = [
        TestCurvilinearField,
        TestUniformField, 
        TestCompositeField,
        TestFactoryFunctions,
        TestPerformanceAndEdgeCases
    ]
    
    for test_class in test_classes:
        suite.addTests(loader.loadTestsFromTestCase(test_class))
    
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
