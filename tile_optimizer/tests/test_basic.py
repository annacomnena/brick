"""
基础功能测试
"""

import pytest
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from tileopt import geometry_utils, grid_generator, tiling_algorithms, evaluation, presets


class TestGeometryUtils:
    """几何工具测试"""
    
    def test_point_in_polygon(self):
        """测试点在多边形内判断"""
        # 正方形
        square = [(0, 0), (10, 0), (10, 10), (0, 10)]
        
        assert geometry_utils.is_point_in_poly(5, 5, square) == True
        assert geometry_utils.is_point_in_poly(15, 5, square) == False
        assert geometry_utils.is_point_in_poly(0, 0, square) == True  # 边界点
    
    def test_polygon_area(self):
        """测试多边形面积计算"""
        # 正方形 10x10
        square = [(0, 0), (10, 0), (10, 10), (0, 10)]
        area = geometry_utils.polygon_area(square)
        assert abs(area - 100) < 1e-6
        
        # 三角形
        triangle = [(0, 0), (10, 0), (5, 10)]
        area = geometry_utils.polygon_area(triangle)
        assert abs(area - 50) < 1e-6
    
    def test_polygon_bounds(self):
        """测试多边形边界框"""
        polygon = [(1, 2), (5, 3), (4, 8), (0, 6)]
        bounds = geometry_utils.polygon_bounds(polygon)
        assert bounds == (0, 2, 5, 8)


class TestGridGenerator:
    """网格生成器测试"""
    
    def test_create_grid_cell(self):
        """测试网格单元创建"""
        cell = grid_generator.create_grid_cell(100, 200, 50, 80)
        
        assert cell.centroid == (100, 200)
        assert cell.width == 50
        assert cell.height == 80
        assert len(cell.bounds) == 4
    
    def test_regular_grid_generation(self):
        """测试规则网格生成"""
        # 简单矩形
        polygon = [(0, 0), (1000, 0), (1000, 800), (0, 800)]
        
        grid = grid_generator.generate_regular_grid(
            polygon, tile_width=200, tile_height=200, gap=0
        )
        
        assert len(grid) > 0
        # 验证网格单元都在多边形内或相交
        for cell in grid:
            assert grid_generator.cell_intersects_polygon(cell, polygon)


class TestTilingAlgorithms:
    """铺砖算法测试"""
    
    def test_simulate_layout(self):
        """测试布局模拟"""
        # 简单矩形
        polygon = [(0, 0), (1000, 0), (1000, 800), (0, 800)]
        
        params = {
            'tile_width': 200,
            'tile_height': 200,
            'gap': 2,
            'offset_x': 0,
            'offset_y': 0,
            'angle': 0,
            'clip_engine': 'naive'
        }
        
        layout = tiling_algorithms.simulate_layout(polygon, params)
        
        assert layout.get_total_tiles() > 0
        assert layout.total_area > 0
    
    def test_tile_layout_properties(self):
        """测试砖块布局属性"""
        layout = tiling_algorithms.TileLayout()
        
        # 添加测试砖块
        layout.add_full_tile({'area': 100})
        layout.add_cut_tile({'area': 50})
        
        assert layout.get_total_tiles() == 2
        assert layout.get_full_tile_ratio() == 0.5
        assert layout.complexity == 1


class TestEvaluation:
    """评估模块测试"""
    
    def test_metrics_calculation(self):
        """测试指标计算"""
        # 创建测试布局
        layout = tiling_algorithms.TileLayout()
        layout.add_full_tile({'area': 400})  # 20x20砖块
        layout.add_full_tile({'area': 400})
        layout.add_cut_tile({'area': 200})   # 裁切砖块
        
        # 测试多边形
        polygon = [(0, 0), (100, 0), (100, 100), (0, 100)]  # 100x100区域
        
        metrics = evaluation.calc_metrics(layout, polygon, 20, 20)
        
        assert metrics.total_tiles == 3
        assert metrics.full_tiles == 2
        assert metrics.cut_tiles == 1
        assert metrics.full_tile_ratio == 2/3
    
    def test_composite_score(self):
        """测试综合评分"""
        metrics = evaluation.EvaluationMetrics()
        metrics.waste_ratio = 0.1
        metrics.full_tile_ratio = 0.8
        metrics.coverage_ratio = 0.9
        metrics.complexity_score = 0.2
        
        score = evaluation.calc_composite_score(metrics)
        
        assert 0 <= score <= 1
        assert score > 0  # 应该有正分


class TestPresets:
    """预设参数测试"""
    
    def test_tile_presets(self):
        """测试砖块规格预设"""
        tile_spec = presets.get_tile_preset("300x600")
        
        assert tile_spec['width'] == 300
        assert tile_spec['height'] == 600
        assert 'name' in tile_spec
    
    def test_optimization_params(self):
        """测试优化参数"""
        params = presets.get_optimization_params("标准", "300x600")
        
        assert params.tile_width == 300
        assert params.tile_height == 600
        assert params.angle_steps > 0
        assert params.get_total_combinations() > 0
    
    def test_scenario_config(self):
        """测试场景配置"""
        config = presets.get_scenario_config("住宅客厅")
        
        assert 'tile_spec' in config
        assert 'gap' in config
        assert 'optimization' in config
        assert 'weights' in config
    
    def test_tile_size_validation(self):
        """测试砖块尺寸验证"""
        # 有效尺寸
        valid, msg = presets.validate_tile_size(300, 600)
        assert valid == True
        
        # 无效尺寸
        valid, msg = presets.validate_tile_size(0, 600)
        assert valid == False
        
        valid, msg = presets.validate_tile_size(5000, 600)
        assert valid == False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
