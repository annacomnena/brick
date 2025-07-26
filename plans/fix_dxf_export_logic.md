# 修复并重构 AutoCAD DXF 导出功能的计划

## 1. 问题根源与目标

### 1.1 问题根源

当前通过 COM 接口导出 DXF 的功能存在严重的设计缺陷。`CADInterface.export_dxf` 方法的底层实现是导出**整个 AutoCAD 活动文档**，而非用户期望的、刚刚计算生成的**特定砖块排布结果**。这种对外部环境状态的依赖，导致了导出功能的不可靠和不可预测性，是“导出DXF错误”的根本原因。

### 1.2 核心目标

我们的目标是重构此功能，实现一个**精确、可靠的导出机制**。该机制必须确保导出的 DXF 文件**只包含且必须包含**当前优化任务生成的所有相关图元（目标多边形、完整砖块、裁切砖块），完全不受 AutoCAD 当前文档状态的干扰。

## 2. 解决方案：基于图元ID的精确导出

我们将实施一个全新的、基于图元 `ObjectID` 的导出工作流。这个工作流将绘制与导出两个阶段解耦，确保了操作的精确性。

1.  **绘制并捕获ID**: 在调用 `draw_layout` 绘制布局时，精确捕获所有被创建图元的唯一 `ObjectID`。
2.  **按ID列表导出**: 创建一个新的导出函数，该函数接收一个 `ObjectID` 列表，并命令 AutoCAD **只将这些特定的图元**导出到 DXF 文件。

## 3. 实施步骤详解

### 步骤 1: 增强 `draw_layout` 函数以返回图元ID
p
- **文件**: [`tile_optimizer/tileopt/cad_interface.py`](tile_optimizer/tileot/cad_interface.py)
- **函数**: `draw_layout(self, layout: TileLayout, target_polygon: List[Tuple[float, float]])`
- **修改内容**:
    - **返回值变更**: 将函数的返回值从 `bool` 修改为 `List[int]`，即一个包含所有被创建图元 `ObjectID` 的列表。
    - **实现逻辑**:
        - 在函数开始处初始化一个空列表 `created_object_ids = []`。
        - `draw_polygon` 方法已经返回 `ObjectID`。在每次成功调用 `self.draw_polygon()` 后，将其返回的 `ObjectID` 添加到 `created_object_ids` 列表中。
        - 在函数末尾，返回 `created_object_ids` 列表。如果绘制过程中发生任何错误，应返回一个空列表。

### 步骤 2: 创建新的底层 COM 操作 `export_by_ids`

我们需要一个新的原子操作来处理“按ID列表导出”的逻辑。

- **创建新文件**: [`tile_optimizer/tileopt/autocad_connector/operations/export_by_ids.py`](tile_optimizer/tileopt/autocad_connector/operations/export_by_ids.py)
- **实现 `execute` 函数**:
    - **函数签名**: `execute(object_ids: List[int], file_path: str, prog_id: str) -> dict`
    - **核心逻辑**:
        1.  初始化 COM 并连接到 AutoCAD 实例。
        2.  获取活动文档 `doc = acad_app.ActiveDocument`。
        3.  创建一个临时的、唯一的选择集名称，例如 `temp_export_set_{uuid.uuid4()}`。
        4.  通过 `selection_set = doc.SelectionSets.Add(temp_selection_set_name)` 创建选择集对象。
        5.  **关键步骤**: 使用 `selection_set.AddItems(object_ids)` 将所有需要导出的图元 `ObjectID` 批量添加到选择集中。
        6.  调用 `doc.Export(file_path, "dxf", selection_set)`，传入刚刚创建并填充好的选择集对象作为第三个参数，确保只导出这些图元。
        7.  在 `finally` 块中，必须调用 `selection_set.Delete()` 来删除临时选择集，保持 AutoCAD 环境的清洁，避免遗留垃圾数据。
        8.  返回包含 `success` 状态和消息的字典。

### 步骤 3: 在 `AutoCADConnection` 管理器中注册新方法

- **文件**: [`tile_optimizer/tileopt/autocad_connector/manager.py`](tile_optimizer/tileopt/autocad_connector/manager.py)
- **添加新方法**:
    - **方法签名**: `export_by_ids(self, object_ids: List[int], file_path: str) -> bool`
    - **实现逻辑**:
        - 调用 `self.execute_command('export_by_ids', object_ids=object_ids, file_path=file_path)`，将请求和参数安全地分派到后台 COM 线程执行。

### 步骤 4: 在 `CADInterface` 中实现新的工作流并弃用旧方法

- **文件**: [`tile_optimizer/tileopt/cad_interface.py`](tile_optimizer/tileopt/cad_interface.py)
- **实现新的导出工作流**:
    - **创建新方法**: `export_layout_to_dxf_com(self, layout: TileLayout, target_polygon: list, file_path: str) -> bool`
        - **这是一个高级封装，将绘制和导出合并为一个原子业务操作。**
        - **逻辑**:
            1.  调用 `self.draw_layout(layout, target_polygon)` 并接收返回的 `object_ids` 列表。
            2.  检查 `object_ids` 列表是否为空。如果为空，说明绘制失败，直接返回 `False`。
            3.  如果列表不为空，调用 `self.acad_conn.export_by_ids(object_ids, file_path)` 来执行精确导出。
            4.  返回导出操作的成功或失败状态。
- **处理旧方法**:
    - **弃用**: 将现有的 `export_dxf` 方法标记为 `@deprecated`。
    - **文档更新**: 在其文档字符串中明确指出其设计的缺陷（导出整个文档），并指引开发者使用新的 `export_layout_to_dxf_com` 方法作为替代。

## 4. 修正后的工作流

```mermaid
graph TD
    A[外部调用者] --> B{cad_interface.export_layout_to_dxf_com()};
    B --> C{1. 调用 self.draw_layout()};
    C --> D[在AutoCAD中绘制图元];
    D --> E{返回所有图元的 object_ids};
    B --> F{2. 调用 self.acad_conn.export_by_ids(object_ids, path)};
    F --> G{后台COM线程};
    G --> H[执行 export_by_ids 操作];
    H --> I[创建临时选择集];
    I --> J[添加IDs到选择集];
    J --> K[按选择集导出DXF];
    K --> L[删除临时选择集];
    L --> M[返回成功/失败];
```

## 5. 总结

这份经过修正和细化的计划，确保了我们的解决方案与既定目标完全一致。它通过一个清晰、健壮的工作流，保证了基于 COM 接口的 DXF 导出功能将永远只导出精确的、我们需要的砖块排布结果，从而从根本上修复了现有的设计缺陷。