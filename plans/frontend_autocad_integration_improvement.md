# 前端与AutoCAD集成工作流改进方案

## 1. 问题描述

当前系统的前端主页（`HomePage.tsx`）提供的主要操作是“开始绘制区域”，这引导用户在Web界面中创建一个新的铺装区域。然而，系统的核心优势和后端能力在于与本地运行的AutoCAD进行实时交互，特别是直接获取用户在CAD中已经选中的多边形。

这种设计导致了前后端工作流的脱节，未能充分利用系统的核心集成能力，降低了专业用户的工作效率。

## 2. 现状分析

*   **前端界面**:
    *   主操作按钮为“开始绘制区域”。
    *   点击后，页面跳转到 `/optimize`，期望用户在该页面上进行区域的定义。
    *   此流程完全独立于AutoCAD，用户无法直接使用CAD中的现有图形。

*   **后端能力 (依据 `codedoc/AutoCAD交互模块.md`)**:
    *   后端已具备强大的AutoCAD交互能力，封装在 `AutoCADConnection` 类中。
    *   核心功能 `get_active_selection()` 和 `get_polyline_coordinates()` 允许程序直接获取AutoCAD当前选择集中的多段线及其坐标。
    *   `cad_interface.py` 模块中的 `get_polygon_from_selection()` 方法已经将此功能封装为高级接口。
    *   这表明，系统设计的初衷就是支持“从CAD获取图形”这一高效工作流。

## 3. 修改方案

为了弥合前后端的差距，充分发挥系统价值，我们提出以下修改方案，将“从AutoCAD获取选中区域”作为核心的起始工作流程。

### 3.1 核心逻辑

1.  **用户在AutoCAD中**：选择一个或多个闭合的多段线作为铺装区域。
2.  **用户在Web前端**：点击一个新的按钮，例如“从AutoCAD获取选中区域”。
3.  **系统后端**：
    *   接收到前端请求。
    *   调用 `CADInterface` 的 `get_polygon_from_selection()` 方法。
    *   连接到本地AutoCAD实例，获取选中多段线的顶点坐标。
    *   将坐标数据返回给前端。
4.  **系统前端**：
    *   接收到后端返回的多边形坐标数据。
    *   将数据存入全局状态管理（如Zustand/Redux Store）。
    *   自动跳转到优化页面 (`/optimize`)，该页面加载并显示获取到的区域，准备进行后续参数配置。

### 3.2 前端修改 (`HomePage.tsx`)

*   **按钮变更**:
    *   将原有的“开始绘制区域”按钮修改为 **“从AutoCAD获取选中区域”**。
    *   可以考虑更换图标，例如使用 `<ApiOutlined />` 或 `<GatewayOutlined />` 来体现与外部应用的连接。
*   **功能实现**:
    *   创建一个新的 `async` 函数，例如 `handleGetFromAutoCAD`。
    *   此函数将调用一个新的API服务（见3.3节）。
    *   在请求期间，显示加载状态（`loading`）。
    *   请求成功后，将返回的多边形数据存入全局状态，并使用 `navigate('/optimize')` 跳转。
    *   处理可能发生的错误（如未连接到AutoCAD、未选择任何对象等），并向用户显示清晰的提示信息（`Modal.error`）。

### 3.3 后端修改 (`web_api/app.py`)

*   **新增API端点**:
    *   创建一个新的 `POST` 或 `GET` 端点，例如 `/api/autocad/get_selection`。
*   **功能实现**:
    *   该端点函数将：
        1.  实例化 `CADInterface`。
        2.  调用 `connect_to_autocad()` 方法。
        3.  调用 `get_polygon_from_selection()` 方法获取数据。
        4.  如果成功获取，返回 `{"success": true, "polygon": vertices}`。
        5.  如果失败（例如未连接、未选择对象、选择的不是闭合多段线），返回 `{"success": false, "error": "错误信息"}`。
    *   需要进行充分的错误处理，将 `cad_interface` 中打印的错误信息转换为可返回给前端的JSON响应。

### 3.4 新增功能：AutoCAD连接状态面板

为了提供即时反馈并帮助用户诊断问题，我们将在首页添加一个动态的AutoCAD连接状态面板。

*   **UI设计**:
    *   在首页的显著位置（例如页面顶部或主操作按钮附近）添加一个状态显示区域。
    *   该区域将根据不同状态显示不同的图标、颜色和文本。
        *   **已连接**: 绿色图标，显示 "已连接到 AutoCAD 2025 (文档: xxx.dwg)"。
        *   **未连接**: 灰色图标，显示 "未连接到AutoCAD，请先启动程序"。
        *   **错误**: 红色图标，显示具体的错误信息。
    *   当连接成功时，额外显示当前选择集的状态（如“请选择一个多段线”、“已选中1个对象”）。

*   **技术实现**:
    *   **后端**: 新增一个轻量级的 `GET /api/autocad/status` 端点。该端点负责检查连接状态、获取活动文档和当前选择集信息，并返回一个结构化的JSON。
    *   **前端**: 在 `HomePage.tsx` 中，使用 `useEffect` 钩子在页面加载时调用 `/api/autocad/status`。同时，设置一个定时器（`setInterval`）每隔5秒轮询该接口，以实时更新状态。

## 4. 实施步骤

- [ ] **后端**: 新增 `/api/autocad/status` 端点，返回连接状态、版本、活动文档和选择信息。
- [ ] **后端**: 在 `web_api/app.py` 中新增 `/api/autocad/get_selection` 端点，并实现其逻辑。
- [ ] **后端**: 完善 `cad_interface.py` 中的错误处理，使其能返回结构化的错误信息而非仅打印到控制台。
- [ ] **前端**: 在 `services/api.ts` 中添加调用 `/api/autocad/status` 和 `/api/autocad/get_selection` 的服务函数。
- [ ] **前端**: 在 `HomePage.tsx` 中新增一个UI组件，用于显示AutoCAD连接状态。
- [ ] **前端**: 在 `HomePage.tsx` 中实现 `useEffect` 钩子，在页面加载时和定时轮询调用状态接口。
- [ ] **前端**: 修改主操作按钮，实现 `handleGetFromAutoCAD` 函数，调用获取选中区域的API。
- [ ] **前端**: 将获取到的多边形数据存入 `optimizationStore`。
- [ ] **前端**: 在 `pages/OptimizePage.tsx` 中添加逻辑，如果 `store` 中存在多边形数据，则自动加载并显示它。
- [ ] **文档**: 更新 `codedoc/前端/首页模块.md` 和 `docs/使用手册.md`，以反映新的工作流程和UI。