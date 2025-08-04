# 计划：将几何计算核心迁移到 pythonocc-core

## 1. 背景

当前项目使用 `shapely` 库进行核心的几何计算。然而，随着业务需求的深入，`shapely` 在处理复杂曲线、确保高精度裁切以及某些布尔运算的稳定性方面遇到了瓶颈。为了解决这些问题，并为未来更高级的几何操作（如三维支持、曲面处理）奠定基础，我们决定将几何计算核心从 `shapely` 迁移到功能更强大、更专业的 `pythonocc-core` (OpenCascade Technology, OCCT)。

## 2. 目标

*   **提高精度和稳定性**：解决当前由 `shapely` 引起的精度问题和裁切失败案例。
*   **支持复杂几何**：为未来支持曲线、圆弧等多边形边界奠定基础。
*   **提升性能**：利用 OCCT 的强大能力优化复杂的布尔运算。
*   **代码解耦**：通过引入抽象层，降低上层算法与底层几何库的耦合度，使未来更换或扩展几何库变得容易。

## 3. 迁移策略：引入几何库抽象层 (Geometry Adapter)

为了实现平滑、低风险的迁移，我们将不直接在业务代码中用 `pythonocc-core` 替换 `shapely`。相反，我们将引入一个“几何库抽象层”（Geometry Adapter）。

这个抽象层将定义一套标准的、与具体库无关的几何操作接口。然后，我们将为 `shapely` 和 `pythonocc-core` 分别提供实现。这使得我们可以在过渡期内逐步、可控地切换引擎，甚至在同一份代码中根据需要选择使用不同的引擎。

### 设计思路 (Mermaid 图)

```mermaid
graph TD
    subgraph "上层应用 (Application Layer)"
        A[tiling_algorithms.py]
        B[geometry_utils.py]
        C[optimizer.py]
    end

    subgraph "几何库抽象层 (Geometry Adapter)"
        D{GeometryAdapter}
        D -- 定义标准接口 --- E[create_polygon]
        D -- 定义标准接口 --- F[clip]
        D -- 定义标准接口 --- G[intersects]
        D -- 定义标准接口 --- H[rotate]
        D -- 定义标准接口 --- I[area]
        D -- 定义标准接口 --- J[...]
    end

    subgraph "具体实现 (Implementations)"
        K(ShapelyAdapter) -- 实现 --> D
        L(OCCAdapter) -- 实现 --> D
    end

    subgraph "底层几何库 (Geometry Libraries)"
        M[Shapely]
        N[pythonocc-core]
    end

    A -- 调用 --> D
    B -- 调用 --> D
    C -- 调用 --> D

    K -- 使用 --> M
    L -- 使用 --> N
```

## 4. 详细执行计划 (TODO List)

- [ ] **1. 搭建 `pythonocc-core` 实验环境**
    -   在 `requirements.txt` 中添加 `pythonocc-core`。
    -   创建一个独立的实验脚本，验证 `pythonocc-core` 的安装和基本功能（如创建几何体、执行布尔运算）。

- [ ] **2. 设计几何库抽象层 (Geometry Adapter)**
    -   **影响分析**:
        -   **新增文件**: `tile_optimizer/tileopt/geometry_adapter.py`。这是本次重构的核心，用于隔离变化。
        -   **主要修改**: 无直接修改现有文件，但该文件的设计将决定后续所有修改的接口和模式。
        -   **连锁反应**: `optimizer.py`, `tiling_algorithms.py`, `geometry_utils.py` 等模块未来将不再直接导入 `shapely`，而是导入并使用 `geometry_adapter`。
    -   **行动计划**:
        -   创建一个新的文件 `tile_optimizer/tileopt/geometry_adapter.py`。
        -   定义一个抽象基类 `GeometryAdapter`，包含所有需要的几何操作接口，例如：
            -   `create_polygon(points: List[Tuple]) -> Any`
            -   `clip(polygon1: Any, polygon2: Any) -> Any`
            -   `get_area(polygon: Any) -> float`
            -   `get_vertices(polygon: Any) -> List[Tuple]`
            -   `rotate(polygon: Any, angle: float, origin: Tuple) -> Any`
            -   `intersects(polygon1: Any, polygon2: Any) -> bool`
            -   ... (其他必要接口)
        -   定义一个工厂函数 `get_geometry_adapter(engine: str = 'shapely') -> GeometryAdapter`，用于根据名称获取具体的适配器实例。

- [ ] **2.5. 扩展抽象层以支持原生曲线 (关键)**
    -   **影响分析**:
        -   **主要修改**: `tile_optimizer/tileopt/geometry_adapter.py` 中的 `GeometryAdapter` 接口定义。
        -   **连锁反应**:
            -   `autocad_connector` 模块需要被修改或扩展，以提供原始曲线数据。
            -   数据流的上游（可能是 `optimizer.py` 或 `web_api/app.py`）需要增加一个开关（如 `use_native_curves`），并根据开关决定是从CAD获取离散化顶点还是原生曲线数据。
            -   `OCCAdapter` 的实现会变得更复杂，需要处理线段和曲线的组合。
    -   **行动计划**:
        -   **背景**: 当前系统在导入CAD图形时，会将曲线（圆、圆弧）预先“离散化”（tessellate）为多段线。`pythonocc-core` 的核心优势是能直接处理这些曲线。
        -   **决策**: 我们将在抽象层中添加对原生曲线的支持。
        -   **行动**:
            -   修改 `create_polygon` 接口，使其可以接受更丰富的数据结构，而不仅仅是顶点列表。例如，可以是一个包含顶点和曲线参数的对象列表。
            -   `OCCAdapter` 将直接使用这些参数创建精确的 `Geom_Circle`, `Geom_TrimmedCurve` 等对象。
            -   `ShapelyAdapter` 则会忽略曲线参数，继续使用顶点列表，以保持兼容。

- [ ] **3. 实现 `pythonocc-core` 适配器 (OCC Adapter)**
    -   **影响分析**:
        -   **主要修改**: `tile_optimizer/tileopt/geometry_adapter.py`。将在这个文件中编写大量的 `pythonocc-core` 调用代码。
        -   **连锁反应**: 无直接连锁反应，因为实现被封装在适配器内部。但该实现的正确性和性能将直接影响所有上层调用方的结果。
    -   **行动计划**:
        -   在 `geometry_adapter.py` 中，创建一个 `OCCAdapter` 类，继承自 `GeometryAdapter`。
        -   使用 `pythonocc-core` 的 API 实现所有抽象方法。
        -   重点实现 `clip` 方法，确保其能够正确处理各种复杂的裁切情况。
        -   编写辅助函数，用于在 `List[Tuple]` 和 `pythonocc-core` 的 `TopoDS_Wire`/`TopoDS_Face` 对象之间进行转换。

- [ ] **4. 在 `tiling_algorithms.py` 中集成新的 `pythonocc` 裁切引擎**
    -   **影响分析**:
        -   **主要修改**: `tile_optimizer/tileopt/tiling_algorithms.py`。
        -   **具体改动**:
            -   在文件顶部，导入 `get_geometry_adapter`。
            -   修改 `clip_edge_tile` 函数，增加对 `engine == 'pythonocc'` 的处理分支。
            -   在新的分支中，调用 `adapter.clip()` 并处理返回结果。
        -   **连锁反应**: `optimizer.py` 在调用 `simulate_layout` 时，需要能够通过 `params` 字典将 `'pythonocc'` 引擎选项传递进来。
    -   **行动计划**:
        -   修改 `clip_edge_tile` 函数，添加一个新的 `engine` 选项 `'pythonocc'`。
        -   当 `engine == 'pythonocc'` 时，通过 `get_geometry_adapter('pythonocc')` 获取适配器实例，并调用其 `clip` 方法。
        -   确保返回结果的格式与现有代码兼容。

- [ ] **5. 替换 `geometry_utils.py` 中的 `shapely` 依赖**
    -   **影响分析**:
        -   **主要修改**: `tile_optimizer/tileopt/geometry_utils.py`。
        -   **具体改动**:
            -   移除 `from shapely...` 的导入。
            -   导入 `get_geometry_adapter`。
            -   重构 `is_point_in_poly` 和 `rotate_polygon_around_center`，使其内部通过 `get_geometry_adapter()` 获取默认适配器，然后调用适配器的 `contains` 和 `rotate` 方法。
        -   **连锁反应**: 所有调用这两个函数的地方都会间接地使用新的几何库。这是一个影响面较广的改动，需要通过全面的单元测试来保证其正确性。
    -   **行动计划**:
        -   重构 `is_point_in_poly` 和 `rotate_polygon_around_center` 函数。
        -   让它们通过几何库抽象层来执行操作，而不是直接调用 `shapely`。
        -   例如: `adapter = get_geometry_adapter(); adapter.contains(poly, point)`。

- [ ] **6. 替换 `tiling_algorithms.py` 中其他的 `shapely` 依赖**
    -   **影响分析**:
        -   **主要修改**: `tile_optimizer/tileopt/tiling_algorithms.py`。
        -   **具体改动**:
            -   重构 `overlaps_existing_tiles`，使其调用 `adapter.intersects()`。
            -   重构 `merge_front_edges`，使其调用 `adapter.merge_lines()` (需要在抽象层中定义此新方法)。
        -   **连锁反应**: `paving_layout` 算法的正确性将依赖于新的 `merge_front_edges` 实现。
    -   **行动计划**:
        -   重构 `overlaps_existing_tiles` 和 `merge_front_edges` 函数。
        -   同样，使用抽象层来替代对 `shapely` 的直接调用。

- [ ] **7. 创建全面的测试用例**
    -   **影响分析**:
        -   **新增文件**: `tile_optimizer/tests/test_geometry_adapter.py`。
        -   **主要修改**: `tile_optimizer/tests/test_geometry_utils.py` 和 `tile_optimizer/tests/test_tiling_algorithms.py` 可能需要调整，以适应新的抽象层。
        -   **连锁反应**: 无。测试是保证重构质量的基石。
    -   **行动计划**:
        -   在 `tests/` 目录下，创建一个新的测试文件 `test_geometry_adapter.py`。
        -   针对 `OCCAdapter` 的每个方法编写单元测试。
        -   复用 `tests/test_geometry_shapely.py` 中的测试用例，确保 `OCCAdapter` 的行为与 `ShapelyAdapter` 在简单场景下一致。
        -   添加新的测试用例，专门测试 `shapely` 之前失败的复杂场景（如曲线、自相交、精度问题）。

- [ ] **8. 性能基准测试与优化**
    -   **影响分析**:
        -   **主要修改**: `tile_optimizer/benchmark.py`。需要添加新的测试场景，用于分别测试 `shapely` 和 `pythonocc` 引擎。
        -   **连锁反应**: 可能会发现 `OCCAdapter` 在某些场景下的性能瓶颈，需要回头去优化第3步的实现。
    -   **行动计划**:
        -   使用 `benchmark.py` 对比 `shapely` 和 `pythonocc-core` 引擎在不同场景下的性能。
        -   重点测试裁切大量边缘砖块时的性能。
        -   根据测试结果，对 `OCCAdapter` 的实现进行优化（如缓存、预计算等）。

- [ ] **9. 编写迁移文档**
    -   **影响分析**:
        -   **主要修改**: `codedoc/` 目录下的相关文档，以及 `README.md`。
        -   **连锁反应**: 无。
    -   **行动计划**:
        -   更新项目文档，说明新的几何库抽象层的使用方法。
        -   记录 `pythonocc-core` 的安装和配置要求。
        -   总结迁移带来的改进和潜在风险。

## 5. 新增功能：原生CAD几何体导入与控制

为了充分利用 `pythonocc-core` 的能力并兼容现有流程，我们将引入一个新的处理流程来对接 `autocad_connector`。

- **目标**: 实现从AutoCAD直接导入包含曲线的几何体，并提供一个开关来控制是使用原生曲线还是旧的离散化方法。
- **实现（细化）**:
    1.  **扩展 `autocad_connector` (后端)**:
        -   **新增操作**: 在 `tile_optimizer/tileopt/autocad_connector/operations/` 目录下创建一个新文件 `get_geometry_details.py`。
        -   **`execute` 函数**: 在此文件中实现 `execute(acad_app, object_id)` 函数。此函数将接收一个图元ID，然后通过AutoCAD COM API判断该图元的类型（直线、圆、圆弧、多段线等）。
        -   **定义数据结构**: 根据图元类型，返回一个包含几何信息的结构化字典。例如：
            ```python
            # 对于直线
            {'type': 'LINE', 'start': (x1, y1), 'end': (x2, y2)}
            # 对于圆
            {'type': 'CIRCLE', 'center': (cx, cy), 'radius': r}
            # 对于圆弧
            {'type': 'ARC', 'center': (cx, cy), 'radius': r, 'start_angle': a1, 'end_angle': a2}
            # 对于多段线 (Polyline)
            {'type': 'POLYLINE', 'vertices': [(x1, y1), ...], 'is_closed': True}
            ```
        -   **管理器接口**: 在 `AutoCADConnection` 管理器类中，新增一个公共方法 `get_geometry_details(object_id)`，它会调用 `self.execute_command('get_geometry_details', object_id=object_id)`。

    2.  **引入处理开关 (后端)**:
        -   **修改 `tileopt/params.py`**: 在 `OptimizationParams` 类中增加一个新的布尔型属性 `use_native_curves: bool = True`。
        -   **修改 `web_api/app.py`**: 确保前端可以传递这个参数，并正确地设置到 `OptimizationParams` 对象中。

    3.  **修改数据流 (后端)**:
        -   **修改 `web_api/app.py` 或 `optimizer.py`**: 在获取CAD几何体的逻辑处（当前可能是调用 `get_active_selection` 后循环调用 `tessellate_object`），进行如下修改：
            -   获取选择集中的所有对象ID。
            -   如果 `params.use_native_curves` 为 `True`，则循环调用新的 `conn.get_geometry_details(obj_id)`，将返回的结构化几何数据列表传递给后续处理。
            -   如果为 `False`，则保持现有逻辑，继续调用 `conn.tessellate_object(obj_id)`，获取离散化后的顶点列表。

    4.  **适配 `GeometryAdapter` (后端)**:
        -   **修改 `create_polygon` 接口**: 调整 `GeometryAdapter` 中 `create_polygon` 的签名，使其能够接收我们新定义的结构化几何数据列表。
        -   **`OCCAdapter` 实现**: `OCCAdapter` 的 `create_polygon` 方法将负责解析这个列表，并使用 `pythonocc-core` 的 `GC_MakeCircle`, `GC_MakeArcOfCircle`, `BRepBuilderAPI_MakeWire` 等工具来构建精确的几何形状。
        -   **`ShapelyAdapter` 实现**: `ShapelyAdapter` 的 `create_polygon` 方法将只关心数据中的 `POLYLINE` 类型和顶点信息，忽略其他曲线类型，以保持其功能不变。

    5.  **测试 (后端)**:
        -   在 `tests/` 目录下创建新的测试用例，专门用于测试 `get_geometry_details` 操作。
        -   在 `test_geometry_adapter.py` 中，创建包含曲线的模拟数据，测试 `OCCAdapter` 是否能正确构建几何体。
        -   创建端到端的集成测试，验证从CAD获取原生曲线到最终裁切的整个流程在 `use_native_curves=True` 模式下能正确工作。

## 6. 风险评估

*   **学习曲线**：`pythonocc-core` 的 API 比 `shapely` 复杂，团队成员需要时间来学习和适应。
*   **依赖问题**：`pythonocc-core` 是一个较重的库，可能会给项目的打包和分发带来挑战。
*   **性能开销**：对于非常简单的几何操作，`pythonocc-core` 的初始化和对象转换开销可能会比 `shapely` 更大。需要通过基准测试来权衡。

## 7. 对前端可视化模块的影响与策略

### 7.1 可行性分析

经过对 `codedoc` 中前端文档的审阅，我们明确了以下几点：
- **当前技术栈**: 前端使用 `react-konva` 在 HTML Canvas 上渲染2D布局。
- **数据接口**: 前端通过 `/api/result/layout` 接口获取布局数据，每个砖块的形状由一个顶点列表（`bounds`）定义。
- **`pythonocc-viewer`**: 这是一个独立的3D桌面/Jupyter查看器，与项目现有的Web技术栈不兼容，**无法直接替换**当前的前端预览模块。

### 7.2 增强策略：利用后端能力提升前端体验

我们不替换前端渲染技术，而是利用 `pythonocc-core` 强大的后端能力，为现有前端提供更高质量的数据。

- **策略核心**: 在后端，当需要将一个包含精确曲线的 `pythonocc-core` 几何对象传递给前端时，我们将调用其内置的网格化工具（如 `BRepMesh_IncrementalMesh`）进行自适应离散化（adaptive tessellation）。
- **数据流**:
    1.  **后端 (`OCCAdapter`)**: `get_vertices` 方法将包含曲线的复杂几何体转换为高精度的、由密集顶点组成的多边形列表。
    2.  **API (`/api/result/layout`)**: 返回的JSON结构保持不变，但 `bounds` 字段中的顶点数据现在能够精确地描绘出平滑的曲线。
    3.  **前端 (`ResultPage.tsx`)**: `react-konva` 的渲染逻辑几乎无需改动，因为它接收的仍然是顶点列表。它将自动渲染出由后端提供的高保真形状。

- **最终效果**: 用户将在Web界面上看到与CAD中几乎完全一致的、带有平滑曲线的精确预览，而前端的改造成本极低。

通过上述计划，我们可以系统性地、稳健地完成几何计算核心的迁移，最大限度地减少对现有功能的影响，同时为项目的长远发展打下坚实的基础。
