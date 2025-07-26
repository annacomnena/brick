# 计划：核心铺砖功能单元测试

## 1. 目标

在深入排查优化算法评分为0的问题之前，先行验证核心的几何布局与裁切功能 (`simulate_layout`) 是否能在理想化的几何图形上正确工作。本计划旨在通过创建一个新的单元测试套件，隔离并验证铺砖算法的基础能力。

## 2. 背景

当前的“0分问题”可能源于多个环节：参数搜索、几何布局、评估计算等。为了避免在复杂的系统中盲目调试，我们采用分而治之的策略。首先确保最底层的几何引擎能够按预期在简单图形（如三角形、圆形）上成功放置砖块。如果这一步失败，问题就集中在 `tiling_algorithms.py`；如果成功，我们则可以更有信心地排查上层的评估模块。

## 3. 待测试的核心函数

- **模块**: `tile_optimizer/tileopt/tiling_algorithms.py`
- **函数**: `simulate_layout(polygon, params, shapely_polygon)`

## 4. 详细测试计划

### a. 测试文件

- **操作**: 创建新文件
- **路径**: `tile_optimizer/tests/test_tiling_algorithms.py`

### b. 测试类

- **名称**: `TestSingleTilePlacement`
- **目的**: 容纳所有用于验证核心铺砖功能的测试用例。
- **结构**:
  ```python
  import unittest
  import math
  from shapely.geometry import Polygon as ShapelyPolygon
  from tileopt.tiling_algorithms import simulate_layout, TileLayout

  class TestSingleTilePlacement(unittest.TestCase):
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
      
      # ... 测试用例将在这里实现 ...
  ```

### c. 详细测试用例

#### 测试用例 1: 在大三角形中成功放置砖块

- **方法名**: `test_place_tile_on_large_triangle`
- **目的**: 验证在无干扰的、足够大的凸多边形内，算法能成功生成至少一个布局。
- **输入数据**:
    - `polygon`: `[(0, 0), (200, 0), (0, 200)]` (一个边长200的直角三角形)
    - `params`: 使用 `self.base_params`
- **断言**:
    - 调用 `simulate_layout` 后，返回的 `TileLayout` 对象 `layout`。
    - `self.assertGreater(layout.get_total_tiles(), 0, "在足够大的三角形中应至少放置一块砖")`

#### 测试用例 2: 在圆形中成功放置砖块

- **方法名**: `test_place_tile_on_circle`
- **目的**: 验证算法处理非矩形、曲线边界（通过多边形逼近）的能力。
- **实现细节**:
    - 需要一个辅助函数来生成逼近圆的多边形。
      ```python
      def _create_circle_polygon(self, radius=100, num_segments=100):
          points = []
          for i in range(num_segments):
              angle = 2 * math.pi * i / num_segments
              x = radius + radius * math.cos(angle)
              y = radius + radius * math.sin(angle)
              points.append((x, y))
          return points
      ```
- **输入数据**:
    - `polygon`: 调用 `_create_circle_polygon(radius=100)` 的结果。
    - `params`: 使用 `self.base_params`
- **断言**:
    - `self.assertGreater(layout.get_total_tiles(), 0, "在足够大的圆形中应至少放置一块砖")`

#### 测试用例 3: 在过小的图形中不放置任何砖块

- **方法名**: `test_no_tile_on_small_triangle`
- **目的**: 验证算法的边界条件，确保在空间不足时不会错误地生成布局。
- **输入数据**:
    - `polygon`: `[(0, 0), (10, 0), (0, 10)]` (一个远小于单块砖的三角形)
    - `params`: 使用 `self.base_params`
- **断言**:
    - `self.assertEqual(layout.get_total_tiles(), 0, "在过小的三角形中不应放置任何砖块")`

## 5. 执行与验证

1.  在 "代码" 模式下，根据上述计划创建并填充 `tile_optimizer/tests/test_tiling_algorithms.py` 文件。
2.  在 `tile_optimizer` 目录下运行测试命令: `python run_tests.py`。
3.  **预期结果**: 所有新添加的测试用例均通过。

此计划完成后，我们将获得对核心铺砖算法正确性的基本信心。