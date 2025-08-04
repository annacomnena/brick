# 架构设计：双几何引擎数据处理与算法流程

本文档旨在详细阐述为系统设计“双引擎”架构的具体方案，以分离高精度（OpenCascade）与高性能（Pyclipper/Shapely）两种处理流程。

## 1. 核心思想

我们将系统的数据流和算法彻底分为两条独立的路径，由用户选择的 `clip_engine` 参数来决定使用哪一条。

*   **OCC路径**：追求最高精度，直接处理CAD原生曲线，避免镶嵌（Tessellation）。
*   **Clipping路径**：追求最高性能，使用镶嵌后的多边形，流程更轻量。

## 2. 方案一：为 OpenCascade 设计精确的几何数据通道

此方案的目标是绕过 `tessellate_object`，将AutoCAD中的精确几何信息直接传递给OCC。

### 步骤 1: 改造 `autocad_connector` - 获取原生几何描述

我们需要在 `autocad_connector` 中创建一个新函数，例如 `get_precise_geometry(object_id)`，它的职责不再是返回顶点列表，而是返回一个结构化的**几何图元描述列表**。

**实现思路**:

*   该函数接收 `object_id`，获取AutoCAD的COM对象。
*   通过检查 `obj.ObjectName` 来识别对象类型（`AcDbPolyline`, `AcDbCircle`, `AcDbArc` 等）。
*   根据不同类型，提取其核心几何属性，而不是顶点。
*   返回一个标准化的数据结构，例如：

```python
# get_precise_geometry 的返回值示例
[
    {'type': 'line', 'start': (x1, y1), 'end': (x2, y2)},
    {'type': 'arc', 'center': (cx, cy), 'radius': r, 'start_angle': a1, 'end_angle': a2},
    # 对于多段线，可以分解为其包含的直线和弧线段
    # ... more primitives
]
```

### 步骤 2: 改造 `OCCAdapter` - 从图元创建OCC几何体

`OCCAdapter` 需要一个新方法，例如 `create_wire_from_primitives(primitives)`，来消费上述结构化数据。

**实现思路**:

*   该函数接收图元描述列表。
*   遍历列表，根据每个图元的 `type`：
    *   `'line'`: 使用 `BRepBuilderAPI_MakeEdge` 从两个 `gp_Pnt` 创建一条直线边。
    *   `'arc'`: 使用 `GC_MakeArcOfCircle` 创建一个圆弧，然后用 `BRepBuilderAPI_MakeEdge` 将其转换为拓扑边。
    *   `'spline'`: 使用 `Geom_BSplineCurve` 创建B样条曲线，再转换为边。
*   最后，使用 `BRepBuilderAPI_MakeWire` 将所有生成的边（`TopoDS_Edge`）缝合成一个完整的线框（`TopoDS_Wire`）。
*   这个 `TopoDS_Wire` 对象就是 `generate_grid_from_polygons_occ` 函数理想的、高精度的输入。

### 数据流图 (OCC 路径)

```mermaid
graph TD
    A[AutoCAD COM Object] -->|1. get_precise_geometry| B(几何图元列表<br>[{'type':'arc', ...}, ...]);
    B -->|2. OCCAdapter.create_wire_from_primitives| C(OCC TopoDS_Wire);
    C -->|3. create_face| D(OCC TopoDS_Face);
    D -->|4. scanline_fill_face_dual| E(高精度砖块网格);
```

## 3. 方案二：为 Pyclipper/Shapely 设计轻量级铺砖流程

此方案的目标是为 `pyclipper` 和 `shapely` 引擎创建一个完全不依赖OCC的、轻量且高效的完整流程。

### 步骤 1: 规范化输入数据

此路径明确依赖 `tessellate_object`，但必须增加一个关键的后处理步骤。

1.  **镶嵌**: 调用 `tessellate_object` 从CAD获取多边形顶点列表。
2.  **顶点顺序修正**: **必须**创建一个新的工具函数，例如 `ensure_ccw_winding(polygon)`。此函数通过计算多边形的符号面积来判断其顶点是顺时针还是逆时针。如果不是期望的顺序（通常几何库要求逆时针为外边界），则反转顶点列表。这是确保 `pyclipper` 和 `shapely` 正确识别内外区域的**核心前提**。

### 步骤 2: 创建专属的轻量级网格生成器

我们需要一个新的、不依赖OCC的网格生成器，可以命名为 `generate_grid_for_clipping(polygon, spec)`。

**实现思路**:

*   此函数可以基于旧的 `generate_regular_grid` 进行重构。
*   **核心改造**: 移除函数内部对 `pythonocc` 适配器的调用。
*   **新逻辑**:
    1.  在循环开始前，根据传入的、已修正过顶点顺序的 `polygon` 创建一个 `ShapelyPolygon` 对象。
    2.  在网格遍历循环中，对于每个生成的候选砖块（`GridCell`），同样创建一个临时的 `ShapelyPolygon`。
    3.  使用 `target_shapely_polygon.intersects(cell_polygon)` 来判断候选砖块是否与目标区域相交。只有相交的砖块才会被 `yield` 出去，作为后续分类和裁剪的候选对象。

### 数据流图 (Clipping 路径)

```mermaid
graph TD
    A[AutoCAD COM Object] -->|1. tessellate_object| B(顶点列表);
    B -->|2. ensure_ccw_winding| C(顶点顺序正确的<br>多边形);
    C -->|3. generate_grid_for_clipping| D(候选砖块列表);
    D -->|4. simulate_layout<br>(分类/裁剪)| E(最终砖块布局);
```

## 4. 总结与整合

通过以上设计，`simulate_layout` 函数将成为一个调度中心，根据 `clip_engine` 参数选择不同的执行路径：

```python
def simulate_layout(..., params):
    clip_engine = params.get('clip_engine')

    if clip_engine == 'pythonocc':
        # --- OCC 路径 ---
        # 1. 从CAD获取精确图元
        # 2. 用OCCAdapter创建Wire/Face
        # 3. 调用 generate_grid_from_polygons_occ
        # 4. (重要) 修复该函数中的“双重旋转”问题
        ...
    elif clip_engine in ['pyclipper', 'shapely']:
        # --- Clipping 路径 ---
        # 1. 从CAD获取镶嵌后的顶点
        # 2. 强制修正顶点顺序
        # 3. 调用新的 generate_grid_for_clipping
        ...

    # 后续的分类和裁剪逻辑保持不变，它们已经能根据 clip_engine 调度
    ...
```

这个架构方案彻底解决了当前发现的所有问题，并为系统带来了清晰、可维护且高性能的“双引擎”能力。