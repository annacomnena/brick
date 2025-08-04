"""
几何裁切引擎单元测试

本模块专门用于测试 `tileopt/tiling_algorithms.py` 中定义的各种几何裁切引擎，
特别是新集成的 `pyclipper` 引擎。
"""

import unittest
import math
from tileopt.grid_generator import GridCell
from tileopt.tiling_algorithms import clip_edge_tile
from tileopt.geometry_utils import create_rectangle_bounds

class TestPyclipperEngine(unittest.TestCase):
    """
    测试 `pyclipper` 裁切引擎的核心功能。
    """

    def setUp(self):
        """设置通用的测试几何体"""
        # 定义一个标准的目标多边形 (一个 100x100 的正方形)
        self.polygon = [(0, 0), (100, 0), (100, 100), (0, 100)]
        
        # 定义一个标准的砖块 (30x60)
        self.tile_width = 30.0
        self.tile_height = 60.0

    def test_full_overlap(self):
        """
        测试用例 1: 砖块完全在多边形内部
        预期: 裁切结果应与原始砖块大小相同。
        """
        # 砖块中心在 (50, 50)，完全位于多边形内
        bounds = create_rectangle_bounds(50, 50, self.tile_width, self.tile_height, 0)
        cell = GridCell(centroid=(50, 50), width=self.tile_width, height=self.tile_height, angle=0, bounds=bounds)
        
        result = clip_edge_tile(cell, self.polygon, engine='pyclipper')
        
        self.assertIsNotNone(result, "完全重叠时应返回有效的裁切结果")
        self.assertAlmostEqual(result['area'], self.tile_width * self.tile_height, places=4,
                               msg="完全重叠时，裁切面积应等于砖块面积")
        print(f"\n[TestPyclipper/FullOverlap] PASSED")

    def test_partial_overlap(self):
        """
        测试用例 2: 砖块部分与多边形重叠
        预期: 裁切结果的面积应小于原始砖块，且大于0。
        """
        # 砖块中心在 (0, 50)，一半在多边形内，一半在外
        bounds = create_rectangle_bounds(0, 50, self.tile_width, self.tile_height, 0)
        cell = GridCell(centroid=(0, 50), width=self.tile_width, height=self.tile_height, angle=0, bounds=bounds)
        
        result = clip_edge_tile(cell, self.polygon, engine='pyclipper')
        
        self.assertIsNotNone(result, "部分重叠时应返回有效的裁切结果")
        self.assertLessEqual(result['area'], self.tile_width * self.tile_height,
                             msg="部分重叠时，裁切面积应小于或等于砖块总面积")
        self.assertGreater(result['area'], 0,
                           msg="部分重叠时，裁切面积应大于0")
        # 预期面积为 15 * 60 = 900
        self.assertAlmostEqual(result['area'], 900.0, places=4,
                               msg="部分重叠时的面积计算应精确")
        print(f"[TestPyclipper/PartialOverlap] PASSED")

    def test_no_overlap(self):
        """
        测试用例 3: 砖块完全在多边形外部
        预期: 不应返回任何裁切结果 (None)。
        """
        # 砖块中心在 (-50, 50)，完全位于多边形外
        bounds = create_rectangle_bounds(-50, 50, self.tile_width, self.tile_height, 0)
        cell = GridCell(centroid=(-50, 50), width=self.tile_width, height=self.tile_height, angle=0, bounds=bounds)
        
        result = clip_edge_tile(cell, self.polygon, engine='pyclipper')
        
        self.assertIsNone(result, "无重叠时应返回 None")
        print(f"[TestPyclipper/NoOverlap] PASSED")

    def test_touching_edge(self):
        """
        测试用例 4: 砖块与多边形边界相切
        预期: 裁切结果的面积应接近于0或被忽略。
        """
        # 砖块中心在 (-15, 50)，正好与左边界相切
        bounds = create_rectangle_bounds(-15, 50, self.tile_width, self.tile_height, 0)
        cell = GridCell(centroid=(-15, 50), width=self.tile_width, height=self.tile_height, angle=0, bounds=bounds)
        
        result = clip_edge_tile(cell, self.polygon, engine='pyclipper')
        
        # Pyclipper 对于共线情况处理得很好，可能会返回一个面积非常小的多边形或线段
        if result is not None:
            self.assertLess(result['area'], 1e-6, "相切时的面积应非常小或为0")
        else:
            self.assertIsNone(result, "相切时可能返回 None")
        print(f"[TestPyclipper/TouchingEdge] PASSED")

if __name__ == '__main__':
    unittest.main()