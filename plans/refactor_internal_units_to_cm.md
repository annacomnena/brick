# 内部计算单位统一为厘米（cm）的重构计划

本文档详细列出了将系统内部计算单位统一为厘米（cm）所需的所有代码修改。

## 1. `tile_optimizer/tileopt/presets.py`

**目标**: 将所有瓷砖预设尺寸从毫米（mm）转换为厘米（cm）。

**具体修改**:
- 在 `get_tile_presets` 函数中，将返回的字典中每个预设的 `width` 和 `height` 值除以 10。
- **示例**:
  ```python
  # 修改前
  '300x600': {'width': 300, 'height': 600},
  # 修改后
  '300x600': {'width': 30.0, 'height': 60.0},
  ```
- **注意**: 确保所有预设值都进行此转换。

## 2. `tile_optimizer/tileopt/params.py`

**目标**: 更新 `OptimizationParams` 类中的文档字符串和注释，以反映所有尺寸单位现在都是厘米。

**具体修改**:
- 审查 `OptimizationParams` 类的 `__init__` 方法和所有属性的文档字符串。
- 将所有提到“毫米”或“mm”的地方更改为“厘米”或“cm”。
- **示例**:
  ```python
  # 修改前
  # self.tile_width: float  # 砖块宽度 (mm)
  # 修改后
  # self.tile_width: float  # 砖块宽度 (cm)
  ```

## 3. `tile_optimizer/web_api/app.py`

**目标**: 在 `start_optimization` API 端点中，将输入的几何数据和瓷砖尺寸转换为厘米，然后再传递给优化器。

**具体修改**:
- 在 `start_optimization` 函数中，找到 `polygon = data['polygon']` 这一行。
- 在此之后，添加代码将 `polygon` 中的每个坐标值乘以 100，以将米转换为厘米。
  ```python
  # 新增代码
  polygon_cm = [[coord * 100 for coord in point] for point in polygon]
  ```
- 在 `get_optimization_params` 函数调用之后，确保传递给 `run_optimization_task` 的是 `polygon_cm`。
- **注意**: `get_optimization_params` 现在将直接返回以厘米为单位的瓷砖尺寸，因为 `presets.py` 已经被修改。

## 4. `tile_optimizer/tileopt/geometry_utils.py`

**目标**: 确保所有几何计算函数都正确处理以厘米为单位的输入。

**具体修改**:
- 这是一个核心模块，需要仔细审查。
- **审查函数**:
  - `calculate_polygon_area`: 确认其计算结果现在是平方厘米。
  - `calculate_polygon_perimeter`: 确认其计算结果现在是厘米。
  - `is_point_inside_polygon`: 确认其逻辑在厘米单位下仍然正确。
  - `get_polygon_bounds`: 确认其返回的边界框是厘米单位。
  - `rotate_point`, `rotate_polygon`: 确认旋转操作在厘米单位下正确。
- **主要任务**: 主要是审查和确认，因为这些函数通常是单位无关的（它们只处理数值），但需要确保所有调用者都传递了厘米单位的数据。

## 5. `tile_optimizer/tileopt/grid_generator.py`

**目标**: 确保网格生成逻辑使用厘米单位。

**具体修改**:
- 审查 `GridGenerator` 类。
- **审查函数**:
  - `generate_grid`: 确认 `tile_width`, `tile_height`, `gap_x`, `gap_y` 等参数现在都是厘米。
  - 确认 `offset_x`, `offset_y` 的计算逻辑在厘米单位下正确。
  - 确认 `rotation_angle_rad` 的使用方式与厘米单位兼容。
- **主要任务**: 审查和确认，确保所有与尺寸和位置相关的计算都基于厘米。

## 6. `tile_optimizer/tileopt/optimizer.py`

**目标**: 确保优化器核心逻辑完全在厘米单位下运行。

**具体修改**:
- 审查 `TileOptimizer` 类。
- **审查函数**:
  - `optimize`: 确认传递给 `grid_generator` 和 `evaluation` 模块的参数都是厘米单位。
  - 确认 `best_params` 和 `best_layout` 的存储和返回都是厘米单位。
- **主要任务**: 审查和确认，确保优化流程中的数据在所有步骤中都保持厘米单位的一致性。

## 7. `tile_optimizer/tileopt/evaluation.py`

**目标**: 确保评估指标的计算基于厘米单位。

**具体修改**:
- 审查 `Evaluation` 类和 `generate_evaluation_report` 函数。
- **审查函数**:
  - `evaluate`: 确认 `polygon_area` 和 `tile_area` 的计算都基于厘米单位。
  - 确认 `waste_ratio`, `coverage_ratio` 等指标的计算逻辑在厘米单位下正确。
- **主要任务**: 审查和确认，确保所有评估指标的计算都基于厘米，以保证结果的正确性。

## 实施顺序
建议按以下顺序进行修改，以减少依赖问题：
1.  `tile_optimizer/tileopt/presets.py`
2.  `tile_optimizer/tileopt/params.py`
3.  `tile_optimizer/web_api/app.py`
4.  `tile_optimizer/tileopt/geometry_utils.py` (审查)
5.  `tile_optimizer/tileopt/grid_generator.py` (审查)
6.  `tile_optimizer/tileopt/optimizer.py` (审查)
7.  `tile_optimizer/tileopt/evaluation.py` (审查)

完成这些修改后，需要进行全面的测试，以确保单位转换正确，并且优化结果符合预期。