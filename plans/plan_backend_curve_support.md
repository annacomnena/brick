# 计划：改造后端以支持曲线 (曲线离散化方案)

## 1. 问题背景

当前 `autocad_connector` 模块只能从AutoCAD中提取多段线（Polyline）的顶点，无法处理圆（Circle）、弧（Arc）等更常见的几何实体。这严重限制了系统的适用性。

## 2. 目标

采用“曲线离散化”（Curve Tessellation）方案，在不改变系统核心数据流（即，仍然使用顶点列表作为边界定义）的前提下，为系统增加处理圆和弧的能力。

## 3. 实施方案

我们将通过修改现有的“原子操作”并增加一个新的“原子操作”来完成此任务。

### 步骤 1: 增强 `get_active_selection` 操作

-   **文件**: `tile_optimizer/tileopt/autocad_connector/operations/get_active_selection.py`
-   **当前行为**: 遍历选择集，为每个对象返回一个包含 `object_id` 和 `layer` 的字典。
-   **修改目标**: 在返回的字典中，增加一个 `object_name` 键。其值为AutoCAD对象的 `ObjectName` 属性（例如 `'AcDbPolyline'`, `'AcDbCircle'`, `'AcDbArc'`）。
-   **示例代码**:
    ```python
    # 在遍历 selection_set 的循环中
    obj_info = {
        'object_id': obj.ObjectID,
        'layer': obj.Layer,
        'object_name': obj.ObjectName  # 新增此行
    }
    selection_data.append(obj_info)
    ```

### 步骤 2: 创建新的 `tessellate_object` 操作

这将是处理几何转换的核心。我们将创建一个新文件来封装所有离散化逻辑。

-   **新文件**: `tile_optimizer/tileopt/autocad_connector/operations/tessellate_object.py`
-   **输入**: `object_id` (必需), `segment_length` (可选, 用于控制精度)。
-   **核心逻辑**:
    1.  通过 `object_id` 从模型空间获取AutoCAD COM对象。
    2.  检查对象的 `ObjectName`。
    3.  **If `AcDbPolyline`**: 直接提取并返回 `obj.Coordinates`。
    4.  **If `AcDbCircle`**: 调用下面的“圆形离散化”函数。
    5.  **If `AcDbArc`**: 调用下面的“弧形离散化”函数。
    6.  **Else**: 返回一个错误，表明对象类型不受支持。

### 步骤 3: 实现圆形离散化 (Tessellate Circle)

-   **位置**: `tessellate_object.py` 内的辅助函数。
-   **输入**: AutoCAD Circle COM对象。
-   **逻辑**:
    1.  从对象中获取 `Center` (一个3D坐标元组) 和 `Radius`。
    2.  定义离散化的精度。可以基于固定角度增量（如5度）或固定弧长。基于角度增量更简单。
    3.  使用三角函数在一个循环中计算顶点：
        ```python
        import math
        vertices = []
        center_x, center_y, _ = circle.Center
        radius = circle.Radius
        num_segments = 72 # 意味着每 5 度一个点
        for i in range(num_segments):
            angle = 2 * math.pi * i / num_segments
            x = center_x + radius * math.cos(angle)
            y = center_y + radius * math.sin(angle)
            vertices.append((x, y))
        # 添加第一个点以闭合多边形
        vertices.append(vertices[0])
        return vertices
        ```

### 步骤 4: 实现弧形离散化 (Tessellate Arc)

-   **位置**: `tessellate_object.py` 内的辅助函数。
-   **输入**: AutoCAD Arc COM对象。
-   **逻辑**:
    1.  从对象中获取 `Center`, `Radius`, `StartAngle`, `EndAngle` (注意：AutoCAD的角度单位是弧度)。
    2.  确定沿弧线生成的顶点数。
    3.  在一个循环中，从 `StartAngle` 到 `EndAngle` 进行插值，并使用三角函数计算每个点的坐标。

### 步骤 5: 修改 Web API (`app.py`)

-   **文件**: `tile_optimizer/web_api/app.py`
-   **端点**: `POST /api/autocad/get_selection`
-   **修改目标**: 替换原有的 `get_polyline_coordinates` 调用。
-   **新流程**:
    1.  调用 `acad_conn.get_active_selection()` (现在它会返回对象类型)。
    2.  从返回结果中获取第一个对象的 `object_id`。
    3.  调用新的 `acad_conn.tessellate_object(object_id=object_id)`。
    4.  将 `tessellate_object` 返回的顶点列表作为 `polygon` 数据返回给前端。

这个方案通过引入一个新的、专门的“操作”，并将所有几何逻辑封装在其中，保持了现有 `autocad_connector` 架构的清晰和可扩展性。