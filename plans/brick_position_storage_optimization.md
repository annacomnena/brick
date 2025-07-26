# 砖块位置存储优化方案 (V2 - 实施计划)

## 1. 背景与问题

当前系统在处理大规模铺装优化时，`TileLayout` 对象因存储了每个砖块的详细几何信息（特别是 `bounds`），导致单个优化结果的内存占用过高，成为系统性能瓶颈。本文档旨在提出一个详细的、可实施的重构计划，以解决此问题。

## 2. 优化目标

- **主要目标**: 将 `TileLayout` 对象的内存占用降低至少 80%（具体数值待测试），以支持更大规模的优化计算。
- **次要目标**: 保持或略微提升数据访问和处理的性能。
- **约束条件**: 确保所有依赖 `TileLayout` 的下游功能（评估、报告、CAD导出、前端可视化）在重构后依然能正常工作。

## 3. 核心设计：重构 `TileLayout`

我们将采用更紧凑的数据结构（主要是 NumPy 数组）来替代原有的字典列表。

### 3.1 新的 `TileLayout` 类结构

```mermaid
classDiagram
    class TileLayout {
        +np_full_tiles: numpy.ndarray
        +cut_tiles: list
        +total_area: float
        +waste_area: float
        +complexity: int
        +origin: tuple
        +angle: float
        +tile_width: float
        +tile_height: float
        +add_full_tile(centroid_x, centroid_y, angle)
        +add_cut_tile(tile_dict)
        +get_full_tile_count() int
        +get_cut_tile_count() int
        +get_full_tile_at(index) dict
        +to_full_dict() dict
    }
```

**具体实现细节:**

- **`np_full_tiles` (numpy.ndarray)**:
    - 这是一个 `N x 3` 的 NumPy 数组，用于存储所有完整砖块的核心信息。
    - 每一行代表一个砖块。
    - 3 列分别代表 `centroid_x`, `centroid_y`, 和 `angle`。
    - 这种结构极大地减少了 Python 对象的开销，并且便于进行向量化计算。
- **`cut_tiles` (list)**:
    - 裁切砖块的几何形状不规则，难以直接用 NumPy 数组高效表示。
    - 我们将暂时保留其为字典列表，但会精简字典内容，只保留核心的 `bounds` 和 `area` 信息。
- **`tile_width` 和 `tile_height`**:
    - 这两个参数在一次优化中是固定的，因此将其作为 `TileLayout` 的属性存储，而不是在每个砖块字典中重复存储。

### 3.2 数据访问接口

- **`add_full_tile(centroid_x, centroid_y, angle)`**:
    - 这个新方法将接收砖块的核心数据，并将其追加到 `np_full_tiles` 数组中。为了效率，内部实现可以先将数据追加到 Python 列表中，在 `simulate_layout` 结束时一次性转换为 NumPy 数组。
- **`get_full_tile_at(index)` (dict)**:
    - 根据索引从 `np_full_tiles` 中获取一行数据，并动态计算出 `bounds` 和 `area`，返回一个与旧版结构兼容的完整砖块字典。
- **`to_full_dict()` (dict)**:
    - 这是一个关键的兼容性方法。它会遍历 `np_full_tiles` 和 `cut_tiles`，动态生成并返回一个与旧版 `to_dict()` 输出完全相同的字典结构。这将确保下游功能可以无缝（或以最小改动）对接。

## 4. 分步实施路线图

### 步骤 1: 重构 `TileLayout` 类

- **任务**: 在 `tile_optimizer/tileopt/tiling_algorithms.py` 中，按照 3.1 和 3.2 的设计修改 `TileLayout` 类。
- **产出**: 一个新的 `TileLayout` 类，包含 `np_full_tiles` 属性和新的数据访问方法。旧的 `full_tiles` 列表和 `add_full_tile` 方法将被移除或标记为弃用。

### 步骤 2: 修改 `simulate_layout` 函数

- **任务**: 调整 `simulate_layout` 函数，使其在生成完整砖块时，调用新的 `layout.add_full_tile()` 方法，传入 `centroid` 和 `angle`。
- **产出**: `simulate_layout` 函数能够正确地填充新的 `TileLayout` 对象。

### 步骤 3: 调整 `evaluate_layout_quality` 函数

- **任务**: `evaluate_layout_quality` 函数需要遍历所有砖块来计算指标。我们需要修改它，使其通过 `get_full_tile_count()` 和 `get_full_tile_at(index)` 等新接口来获取砖块数据。
- **产出**: `evaluate_layout_quality` 函数能够基于新的 `TileLayout` 结构正确计算所有评估指标。

### 步骤 4: 调整下游功能（CAD 导出和 API）

- **任务**:
    - 检查 `tile_optimizer/cad_interface.py` 和 `tile_optimizer/web_api/app.py` 中所有直接访问 `layout.full_tiles` 或 `layout.cut_tiles` 的地方。
    - 将这些直接访问修改为调用 `layout.to_full_dict()` 来获取完整的几何数据。
- **产出**: CAD 导出和 API 接口能够正确处理新的 `TileLayout` 对象，并返回与之前一致的结果。

### 步骤 5: 验证和测试

- **任务**:
    - 编写或修改单元测试，确保 `TileLayout` 的新方法和下游功能逻辑正确。
    - 运行一次大规模的优化任务，使用内存分析工具（如 `memory_profiler`）来量化内存占用的降低情况。
    - 对比重构前后的性能，确保没有引入明显的性能衰退。
- **产出**: 一份包含内存和性能测试结果的验证报告。

## 5. 风险与依赖

- **主要风险**: `to_full_dict()` 方法如果实现不当，可能会在调用时产生巨大的临时对象，从而抵消了部分优化效果。需要确保其实现是高效的，或者只在必要时调用。
- **依赖模块**:
    - `tile_optimizer/tileopt/evaluation.py`
    - `tile_optimizer/cad_interface.py`
    - `tile_optimizer/web_api/app.py`
    - `tile_optimizer/tests/` 下的相关测试文件。

这个细化的计划为我们接下来的编码工作提供了清晰的路线图。
