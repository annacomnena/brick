"""
评估模块单元测试

测试评估指标计算的正确性、边界条件处理和异常情况。
"""

import unittest
import math
from unittest.mock import Mock, patch

from tileopt.tiling_algorithms import TileLayout # 从正确的位置导入
from tileopt.evaluation import (
    EvaluationMetrics,
    evaluate_layout_quality, # 导入主函数
    calc_metrics,
    calc_waste_ratio, calc_full_tile_ratio, calc_coverage_ratio,
    calc_complexity_score, calc_composite_score, check_quality_thresholds,
    generate_evaluation_report
)


class MockTileLayout:
    """模拟砖块布局类"""
    
    def __init__(self, tiles=None, polygon_area=100.0):
        self.tiles = tiles or []
        self.polygon_area = polygon_area
        self.full_tiles = [t for t in self.tiles if t.is_full]
        self.cut_tiles = [t for t in self.tiles if not t.is_full]
        self.total_area = sum(t.used_area for t in self.tiles)
        self.cut_tiles_area = sum(t.used_area for t in self.cut_tiles)

    def get_full_tile_count(self) -> int:
        """获取完整砖块数量"""
        return len(self.full_tiles)

    def get_cut_tile_count(self) -> int:
        """获取裁切砖块数量"""
        return len(self.cut_tiles)

    def get_total_tiles(self):
        return len(self.tiles)


class MockTile:
    """模拟砖块类"""
    
    def __init__(self, original_area=10.0, used_area=10.0, is_full=True, 
                 position=(0, 0), angle=0.0):
        self.original_area = original_area
        self.used_area = used_area
        self.is_full = is_full
        self.position = position
        self.angle = angle
    
    def get_original_area(self):
        return self.original_area
    
    def get_used_area(self):
        return self.used_area
    
    def is_full_tile(self):
        return self.is_full
    
    def get_position(self):
        return self.position
    
    def get_angle(self):
        return self.angle

    def get(self, key, default=None):
        """模仿字典的get方法，使模拟对象与真实数据结构兼容"""
        if key == 'area':
            return self.used_area
        return getattr(self, key, default)


class TestEvaluationModule(unittest.TestCase):
    """评估模块测试类"""
    
    def setUp(self):
        """测试前的设置"""
        # 创建标准测试数据
        self.full_tiles = [
            MockTile(10.0, 10.0, True, (0, 0), 0.0),
            MockTile(10.0, 10.0, True, (10, 0), 0.0),
            MockTile(10.0, 10.0, True, (20, 0), 0.0)
        ]
        
        self.mixed_tiles = [
            MockTile(10.0, 10.0, True, (0, 0), 0.0),    # 完整砖块
            MockTile(10.0, 8.0, False, (10, 0), 0.0),   # 裁切砖块
            MockTile(10.0, 6.0, False, (20, 0), 15.0)   # 裁切砖块，带角度
        ]
        
        self.standard_layout = MockTileLayout(self.mixed_tiles, 100.0)
        self.empty_layout = MockTileLayout([], 100.0)
        self.full_layout = MockTileLayout(self.full_tiles, 100.0)
        self.target_polygon = [(0, 0), (100, 0), (100, 100), (0, 100)]
        self.tile_width = 10.0
        self.tile_height = 1.0
    
    def test_calc_waste_ratio_normal(self):
        """测试正常情况下的浪费率计算"""
        # 修正：由于MockTile现在模仿字典，我们需要手动计算预期的浪费
        # 总耗材面积 = 3 * (10*1) = 30
        # 使用面积 = 10 + 8 + 6 = 24
        # 浪费面积 = (10-10) + (10-8) + (10-6) = 0 + 2 + 4 = 6
        # 浪费率 = 6 / 30 = 0.2
        metrics = calc_metrics(self.standard_layout, self.target_polygon, self.tile_width, self.tile_height)
        
        total_material_area = len(self.mixed_tiles) * self.tile_width * self.tile_height
        waste_area = sum(t.original_area - t.used_area for t in self.mixed_tiles)
        
        self.assertAlmostEqual(metrics.waste_area, waste_area)
        self.assertAlmostEqual(metrics.waste_ratio, waste_area / total_material_area, places=6)
    
    def test_calc_waste_ratio_no_waste(self):
        """测试无浪费情况"""
        metrics = calc_metrics(self.full_layout, self.target_polygon, self.tile_width, self.tile_height)
        self.assertEqual(metrics.waste_ratio, 0.0)
    
    def test_calc_waste_ratio_empty_layout(self):
        """测试空布局"""
        metrics = calc_metrics(self.empty_layout, self.target_polygon, self.tile_width, self.tile_height)
        self.assertEqual(metrics.waste_ratio, 0.0)
    
    def test_calc_waste_ratio_zero_area_layout(self):
        """测试零面积布局"""
        zero_area_layout = MockTileLayout([], 0.0)
        with self.assertRaises(ValueError):
            calc_metrics(zero_area_layout, [], self.tile_width, self.tile_height)
    
    def test_calc_waste_ratio_invalid_input(self):
        """测试无效输入"""
        with self.assertRaises(ValueError):
            calc_metrics(None, self.target_polygon, self.tile_width, self.tile_height)
    
    def test_calc_full_tile_ratio_normal(self):
        """测试正常情况下的完整砖块比例"""
        # 3个砖块中1个完整
        metrics = calc_metrics(self.standard_layout, self.target_polygon, self.tile_width, self.tile_height)
        self.assertAlmostEqual(metrics.full_tile_ratio, 1.0 / 3.0, places=6)
    
    def test_calc_full_tile_ratio_all_full(self):
        """测试全部完整砖块"""
        metrics = calc_metrics(self.full_layout, self.target_polygon, self.tile_width, self.tile_height)
        self.assertEqual(metrics.full_tile_ratio, 1.0)
    
    def test_calc_full_tile_ratio_empty(self):
        """测试空布局"""
        metrics = calc_metrics(self.empty_layout, self.target_polygon, self.tile_width, self.tile_height)
        self.assertEqual(metrics.full_tile_ratio, 0.0)
    
    def test_calc_coverage_ratio_normal(self):
        """测试正常覆盖率计算"""
        # 总使用面积24，多边形面积10000
        metrics = calc_metrics(self.standard_layout, self.target_polygon, self.tile_width, self.tile_height)
        self.assertAlmostEqual(metrics.covered_area, 24.0)
        self.assertAlmostEqual(metrics.coverage_ratio, 24.0 / 10000.0, places=6)
    
    def test_calc_coverage_ratio_over_coverage(self):
        """测试超覆盖情况"""
        # 创建使用面积大于多边形面积的情况
        large_tiles = [MockTile(60.0, 60.0, True, (0, 0), 0.0)]
        large_layout = MockTileLayout(large_tiles, 50.0)
        
        metrics = calc_metrics(large_layout, [(0,0), (5,0), (5,10), (0,10)], self.tile_width, self.tile_height)
        self.assertAlmostEqual(metrics.coverage_ratio, 60.0 / 50.0)
    
    def test_calc_coverage_ratio_zero_polygon_area(self):
        """测试零多边形面积"""
        zero_area_layout = MockTileLayout(self.mixed_tiles, 0.0)
        with self.assertRaises(ValueError):
            calc_metrics(zero_area_layout, [], self.tile_width, self.tile_height)
    
    def test_calc_complexity_score_normal(self):
        """测试复杂度评分计算"""
        metrics = calc_metrics(self.standard_layout, self.target_polygon, self.tile_width, self.tile_height)
        self.assertGreater(metrics.complexity_score, 0.0)
    
    def test_calc_complexity_score_simple_layout(self):
        """测试简单布局的复杂度"""
        metrics = calc_metrics(self.full_layout, self.target_polygon, self.tile_width, self.tile_height)
        self.assertEqual(metrics.complexity_score, 0.0)
    
    def test_calc_complexity_score_empty(self):
        """测试空布局复杂度"""
        metrics = calc_metrics(self.empty_layout, self.target_polygon, self.tile_width, self.tile_height)
        self.assertEqual(metrics.complexity_score, 0.0)
    
    def test_calc_composite_score_default_weights(self):
        """测试默认权重的综合评分"""
        metrics = calc_metrics(self.standard_layout, self.target_polygon, self.tile_width, self.tile_height)
        score = calc_composite_score(metrics)
        self.assertGreaterEqual(score, 0.0)
        self.assertLessEqual(score, 1.0)
    
    def test_calc_composite_score_custom_weights(self):
        """测试自定义权重"""
        custom_weights = {
            'waste_ratio': 0.4,
            'full_tile_ratio': 0.3,
            'coverage_ratio': 0.2,
            'complexity_score': 0.1
        }
        
        metrics = calc_metrics(self.standard_layout, self.target_polygon, self.tile_width, self.tile_height)
        score = calc_composite_score(metrics, custom_weights)
        self.assertGreaterEqual(score, 0.0)
        self.assertLessEqual(score, 1.0)
    
    def test_calc_composite_score_invalid_weights(self):
        """测试无效权重"""
        # 权重和不为1
        invalid_weights = {
            'waste_ratio': 0.5,
            'full_tile_ratio': 0.3,
            'coverage_ratio': 0.1,
            'complexity_score': 0.05
        }
        
        with self.assertRaises(ValueError):
            metrics = calc_metrics(self.standard_layout, self.target_polygon, self.tile_width, self.tile_height)
            calc_composite_score(metrics, invalid_weights)
        
        # 负权重
        negative_weights = {
            'waste_ratio': -0.1,
            'full_tile_ratio': 0.4,
            'coverage_ratio': 0.4,
            'complexity_score': 0.3
        }
        
        with self.assertRaises(ValueError):
            metrics = calc_metrics(self.standard_layout, self.target_polygon, self.tile_width, self.tile_height)
            calc_composite_score(metrics, negative_weights)
    
    def test_check_quality_thresholds_pass(self):
        """测试质量阈值检查通过"""
        # 创建高质量布局
        high_quality_tiles = [
            MockTile(10.0, 10.0, True, (0, 0), 0.0),
            MockTile(10.0, 10.0, True, (10, 0), 0.0),
            MockTile(10.0, 9.8, False, (20, 0), 0.0)  # 轻微裁切
        ]
        high_quality_layout = MockTileLayout(high_quality_tiles, 30.0)
    
        thresholds = {
            'min_coverage': 0.8,
            'max_waste': 0.1,
            'min_full_tile_ratio': 0.6
        }

        # 使用一个更合理的 target_polygon
        target_polygon = [(0,0), (10,0), (10,3), (0,3)] # 面积 30
        metrics = calc_metrics(high_quality_layout, target_polygon, self.tile_width, self.tile_height)
        result = check_quality_thresholds(metrics, thresholds)
        self.assertTrue(result['all_ok'], f"质量检查失败: {result}")
    
    def test_check_quality_thresholds_fail(self):
        """测试质量阈值检查失败"""
        # 使用低质量布局（标准测试布局）
        strict_thresholds = {
            'min_coverage': 0.5,
            'max_waste': 0.1,
            'min_full_tile_ratio': 0.8
        }
        
        metrics = calc_metrics(self.standard_layout, self.target_polygon, self.tile_width, self.tile_height)
        result = check_quality_thresholds(metrics, strict_thresholds)
        self.assertFalse(result['all_ok'])
    
    def test_check_quality_thresholds_invalid_thresholds(self):
        """测试无效阈值"""
        invalid_thresholds = {
            'min_coverage': 1.5,
            'max_waste': -0.1
        }
        
        with self.assertRaises(ValueError):
            metrics = calc_metrics(self.standard_layout, self.target_polygon, self.tile_width, self.tile_height)
            check_quality_thresholds(metrics, invalid_thresholds)
    
    def test_generate_evaluation_report_complete(self):
        """测试完整评估报告生成"""
        metrics = calc_metrics(self.standard_layout, self.target_polygon, self.tile_width, self.tile_height)
        report_str = generate_evaluation_report(metrics)
        self.assertIn("综合评分", report_str)
        self.assertIn("材料浪费率", report_str)
    
    def test_generate_evaluation_report_with_custom_params(self):
        """测试自定义参数的评估报告"""
        custom_weights = {
            'waste_ratio': 0.5,
            'full_tile_ratio': 0.2,
            'coverage_ratio': 0.2,
            'complexity_score': 0.1
        }
        
        custom_thresholds = {
            'min_coverage': 0.2,
            'max_waste': 0.3,
            'min_full_tile_ratio': 0.2
        }
        
        # 使用一个更合理的 target_polygon
        target_polygon = [(0,0), (10,0), (10,2.4), (0,2.4)] # 面积 24
        metrics = calc_metrics(self.standard_layout, target_polygon, self.tile_width, self.tile_height)
        calc_composite_score(metrics, custom_weights)
        result = check_quality_thresholds(metrics, custom_thresholds)
        self.assertTrue(result['all_ok'], f"质量检查失败: {result}")
    
    @patch('tileopt.evaluation.polygon_area')
    def test_error_handling_with_mock_failures(self, mock_polygon_area):
        """测试模拟方法失败时的错误处理"""
        # 模拟一个在核心计算中会失败的场景
        mock_polygon_area.side_effect = Exception("模拟面积计算失败")
        
        failing_layout = Mock(spec=TileLayout)

        # 预期应捕获内部错误并抛出 RuntimeError
        with self.assertRaises(RuntimeError):
            calc_metrics(failing_layout, self.target_polygon, self.tile_width, self.tile_height)
    
    def test_edge_cases_extreme_values(self):
        """测试极端值边界情况"""
        # 极小面积砖块
        tiny_tiles = [MockTile(1e-10, 1e-10, True, (0, 0), 0.0)]
        tiny_layout = MockTileLayout(tiny_tiles, 1e-10)
        
        # 应该能处理极小值而不崩溃
        metrics = calc_metrics(tiny_layout, [(0,0),(1e-5,0),(1e-5,1e-5),(0,1e-5)], 1e-5, 1e-5)
        self.assertGreaterEqual(metrics.waste_ratio, 0.0)
        
        # 极大面积砖块
        huge_tiles = [MockTile(1e10, 1e10, True, (0, 0), 0.0)]
        huge_layout = MockTileLayout(huge_tiles, 1e10)
        
        metrics = calc_metrics(huge_layout, [(0,0),(1e5,0),(1e5,1e5),(0,1e5)], 1e5, 1e5)
        self.assertLessEqual(metrics.coverage_ratio, 1.0)
    
    def test_performance_with_large_dataset(self):
        """测试大数据集性能"""
        # 创建大量砖块
        large_tiles = []
        for i in range(1000):
            tile = MockTile(10.0, 9.5, i % 3 == 0, (i % 10, i // 10), i * 0.1)
            large_tiles.append(tile)
        
        large_layout = MockTileLayout(large_tiles, 10000.0)
        
        # 测试各个函数能在合理时间内完成
        import time
        
        start_time = time.time()
        start_time = time.time()
        metrics = calc_metrics(large_layout, self.target_polygon, self.tile_width, self.tile_height)
        end_time = time.time()
        
        # 验证结果合理性
        self.assertGreaterEqual(metrics.waste_ratio, 0.0)
        self.assertGreaterEqual(metrics.full_tile_ratio, 0.0)
        self.assertGreaterEqual(metrics.coverage_ratio, 0.0)
        self.assertGreaterEqual(metrics.complexity_score, 0.0)
        
        # 验证性能（应该在1秒内完成）
        self.assertLess(end_time - start_time, 1.0)


class TestEvaluationIntegration(unittest.TestCase):
    """评估模块集成测试"""
    
    def test_full_evaluation_workflow(self):
        """测试完整的评估工作流程"""
        # 创建测试布局
        tiles = [
            MockTile(10.0, 10.0, True, (0, 0), 0.0),
            MockTile(10.0, 8.5, False, (10, 0), 0.0),
            MockTile(10.0, 7.0, False, (20, 0), 30.0)
        ]
        layout = MockTileLayout(tiles, 50.0)
        
        # 执行完整评估流程
        metrics = calc_metrics(layout, [(0,0),(50,0),(50,1),(0,1)], 10, 10)
        report_str = generate_evaluation_report(metrics)
        
        # 验证工作流程完整性
        self.assertIsInstance(report_str, str)
        self.assertIn("总砖块数: 3", report_str)
        self.assertIn("整砖数: 1", report_str)
        self.assertIn("裁切砖数: 2", report_str)
    
    def test_evaluation_consistency(self):
        """测试评估结果一致性"""
        tiles = [MockTile(10.0, 9.0, False, (0, 0), 0.0)]
        layout = MockTileLayout(tiles, 20.0)
        
        # 多次计算应该得到相同结果
        results = []
        for _ in range(5):
            metrics = calc_metrics(layout, [(0,0),(20,0),(20,1),(0,1)], 10, 10)
            results.append(metrics.composite_score)
        
        # 验证结果一致性
        for i in range(1, len(results)):
            self.assertAlmostEqual(results[0], results[i], places=10)


class TestRealLayoutEvaluation(unittest.TestCase):
    """使用真实的TileLayout对象测试评估模块"""

    def test_calculation_with_real_layout_object(self):
        """
        测试使用真实的TileLayout和字典格式的砖块数据进行评估。
        这个测试旨在验证 evaluation.py 中针对字典访问的修复。
        """
        # 1. 定义测试数据
        tile_width = 30.0
        tile_height = 60.0
        standard_tile_area = tile_width * tile_height  # 1800.0

        # 目标多边形: 100cm x 100cm = 10000 cm^2
        target_polygon = [(0, 0), (100, 0), (100, 100), (0, 100)]
        target_area = 10000.0

        # 2. 创建一个真实的 TileLayout 实例
        layout = TileLayout(tile_width=tile_width, tile_height=tile_height)

        # 添加2块完整砖
        layout.add_full_tile(centroid=(15, 30), angle=0)
        layout.add_full_tile(centroid=(45, 30), angle=0)

        # 添加1块裁切砖 (使用了整砖面积的80%)
        cut_tile_area = standard_tile_area * 0.8
        layout.add_cut_tile({
            'type': 'cut',
            'area': cut_tile_area,
            'bounds': [(0,0), (10,0), (10,10), (0,10)], # Mock bounds
            'centroid': (75, 30)
        })
        
        layout.finalize()

        # 3. 调用评估函数
        weights = {
            'coverage_ratio': 0.3,
            'waste_ratio': 0.3,
            'full_tile_ratio': 0.2,
            'complexity_score': 0.2
        }
        metrics = evaluate_layout_quality(layout, target_polygon, tile_width, tile_height, weights)

        # 4. 断言各项指标
        
        # 检查统计数据
        self.assertEqual(metrics.full_tiles, 2)
        self.assertEqual(metrics.cut_tiles, 1)
        self.assertEqual(metrics.total_tiles, 3)
        
        # 检查面积
        expected_covered_area = 2 * standard_tile_area + cut_tile_area
        self.assertAlmostEqual(metrics.covered_area, expected_covered_area)
        
        # 检查浪费率
        # 总耗材 = 2块整砖 + 1块用于裁切的整砖 = 3 * 1800 = 5400
        # 浪费面积 = 1块用于裁切的整砖 - 裁切后的面积 = 1800 - (1800 * 0.8) = 360
        # 浪费率 = 360 / 5400 = 0.0666...
        total_material_area = 3 * standard_tile_area
        expected_waste_area = standard_tile_area - cut_tile_area
        self.assertAlmostEqual(metrics.waste_area, expected_waste_area)
        self.assertAlmostEqual(metrics.waste_ratio, expected_waste_area / total_material_area)

        # 检查覆盖率
        self.assertAlmostEqual(metrics.coverage_ratio, expected_covered_area / target_area)

        # 检查整砖比
        self.assertAlmostEqual(metrics.full_tile_ratio, 2 / 3)

        # 检查复杂度
        self.assertAlmostEqual(metrics.complexity_score, (1/3)**0.7)

        # 最关键的断言：最终得分必须大于0
        self.assertGreater(metrics.composite_score, 0)
        
        print(f"\n[Real Layout Test] Composite Score: {metrics.composite_score:.4f} (Passed)")


if __name__ == '__main__':
    # 创建测试套件
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # 添加测试类
    suite.addTests(loader.loadTestsFromTestCase(TestEvaluationModule))
    suite.addTests(loader.loadTestsFromTestCase(TestEvaluationIntegration))
    suite.addTests(loader.loadTestsFromTestCase(TestRealLayoutEvaluation))
    
    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # 输出测试结果统计
    print(f"\n测试结果统计:")
    print(f"运行测试: {result.testsRun}")
    print(f"失败: {len(result.failures)}")
    print(f"错误: {len(result.errors)}")
    print(f"成功率: {((result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100):.1f}%")
