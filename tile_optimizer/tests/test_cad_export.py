import unittest
import os
import sys
import tempfile
import ezdxf

from tileopt.cad_interface import export_layout_to_dxf
from tileopt.tiling_algorithms import TileLayout

class TestCadExport(unittest.TestCase):

    def setUp(self):
        """在每个测试前运行，设置测试环境。"""
        self.test_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), 'temp_test_outputs'))
        os.makedirs(self.test_dir, exist_ok=True)

    def tearDown(self):
        """在每个测试后运行，清理测试环境。"""
        import shutil
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    @unittest.skip("暂时禁用，以专注于 grid_generator 的测试")
    def test_export_layout_to_dxf(self):
        """
        测试 export_layout_to_dxf 函数是否能成功生成一个有效的DXF文件。
        """
        # 1. 准备模拟数据
        tile_width = 100
        tile_height = 50
        layout = TileLayout(tile_width, tile_height)
        layout.add_full_tile(centroid=(50, 25), angle=0)
        layout.add_full_tile(centroid=(150, 25), angle=0)
        layout.add_cut_tile({'bounds': [[0, 50], [100, 50], [100, 100], [0, 100]], 'area': 4000, 'centroid': (50, 75)})
        layout.finalize()
        
        # Set the origin and angle for the layout
        layout.origin = (0, 0)
        layout.angle = 0
        
        polygon_ucs = [[0, 0], [200, 0], [200, 100], [0, 100]]

        # 2. 定义输出文件路径
        output_filename = os.path.join(self.test_dir, "test_export.dxf")

        # 3. 调用被测试的函数
        result = export_layout_to_dxf(layout, polygon_ucs, output_filename)

        # 4. 验证结果
        self.assertTrue(result)
        self.assertTrue(os.path.exists(output_filename), "DXF 文件未在项目测试目录中被创建")
        self.assertGreater(os.path.getsize(output_filename), 0, "DXF 文件为空")

        # 5. (可选但推荐) 读取并检查DXF文件内容
        try:
            doc = ezdxf.readfile(output_filename)
            msp = doc.modelspace()
            
            # 应该有 1 个边界 + 3 个瓦片 = 4 个 LWPOLYLINE 实体
            polylines = list(msp.query('LWPOLYLINE'))
            self.assertEqual(len(polylines), 4, "DXF文件中的多段线数量不正确")

            # 检查图层是否存在
            self.assertIn('Tiles_Full', doc.layers, "Tiles_Full 图层未创建")
            self.assertIn('Tiles_Cut', doc.layers, "Tiles_Cut 图层未创建")
            self.assertIn('Boundary', doc.layers, "Boundary 图层未创建")
            self.assertIn('Text', doc.layers, "Text 图层未创建")

        except ezdxf.DXFStructureError as e:
            self.fail(f"生成的DXF文件无效或已损坏: {e}")

if __name__ == '__main__':
    unittest.main()