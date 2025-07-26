# 最终计划：实现前端导出与回写功能

## 1. 核心思想：分离职责

根据澄清，我们必须严格区分两个完全独立的用户目标：
1.  **在CAD中绘制**: 将布局实时显示在活动的AutoCAD窗口中。此功能**必须使用COM接口**。
2.  **另存为DXF**: 将布局保存为一个独立的 `.dxf` 文件。此功能**不应使用COM接口**，而应使用 `ezdxf` 库。

本计划旨在实现这两个功能，并为用户提供清晰的前端操作界面。

## 2. 功能实现计划

此任务可分解为以下三个主要步骤：

1.  **后端**：创建“回写到AutoCAD”的新API端点。
2.  **前端**：在`services/api.ts`中添加调用新API的服务函数。
3.  **前端**：在`ResultPage.tsx`中调整UI，添加两个主操作按钮并实现其逻辑。

## 3. 详细设计

### 3.1 关键技术细节澄清

**1. 数据持久化：原始多边形边界**

- **问题**: 导出或回写历史结果时，我们如何获取当时使用的原始多边形？
- **答案**: **已解决**。后端的 `OptimizationTask` 数据库模型中包含一个 `polygon_json` 字段 ([`web_api/app.py:58`](web_api/app.py:58))，它以JSON格式持久化了每次优化任务所使用的原始多边形边界数据。

**2. CAD表现形式：砖块的绘制**

- **问题**: 优化结果中的“砖块”如何在CAD中体现？
- **答案**: **通过绘制闭合多段线**。优化器计算完成后，会生成一个 `TileLayout` 对象，其中包含每个砖块的精确顶点坐标。导出或回写时，程序会遍历这些坐标并在CAD中绘制出轮廓。

### 3.2 后端API设计

#### 端点1：导出DXF (`/api/export/dxf`) - 已完成

-   **路由**: `POST /api/export/dxf`
-   **功能**: 根据 `result_item_id`，即时生成布局并返回一个可供下载的DXF文件。

#### 端点2：回写到AutoCAD (`/api/autocad/draw_layout`) - **待实现**

-   **文件**: [`web_api/app.py`](web_api/app.py)
-   **路由**: `POST /api/autocad/draw_layout`
-   **请求体**: `{ "result_item_id": 123 }`
-   **处理流程**:
    1.  根据 `result_item_id` 从数据库获取数据并重新生成 `TileLayout` 对象。
    2.  获取 `AutoCADConnection` 的单例。
    3.  检查AutoCAD是否已连接。
    4.  调用 `conn.draw_layout(layout, polygon)` 将布局实时绘制到AutoCAD中。
    5.  返回操作成功或失败的消息。

### 3.3 前端设计

#### API服务 (`api.ts`)

-   **函数1**: `exportResultAsDxf(resultItemId)` - 已完成。
-   **函数2**: `drawLayoutInAutoCAD(resultItemId)` - **待实现**。

#### UI组件 (`ResultPage.tsx`)

-   **UI变更**:
    *   在页面底部的主操作区，创建两个新的按钮：“导出 DXF” 和 “回写到 AutoCAD”。
    *   移除之前在表格每一行中添加的“导出”按钮。
-   **逻辑**:
    *   **“导出 DXF”按钮**: `onClick` 事件调用 `handleExportDxf(activeLayout.id)`。
    *   **“回写到 AutoCAD”按钮**: `onClick` 事件调用一个新的 `handleDrawInAutoCAD` 函数，该函数将调用 `api.drawLayoutInAutoCAD(activeLayout.id)`。
    *   两个按钮在 `activeLayout` (当前预览的布局) 不存在时都应被禁用。

### 3.4 交互流程图

#### 导出DXF

```mermaid
sequenceDiagram
    participant User as 用户
    participant ResultPage as 结果页面
    participant ApiService as API服务
    participant WebApi as 后端
    participant Optimizer as 优化器核心

    User->>ResultPage: 点击“导出DXF”按钮
    ResultPage->>ApiService: 调用 exportResultAsDxf(activeLayout.id)
    ApiService->>WebApi: POST /api/export/dxf
    WebApi->>WebApi: 从数据库查询并重新生成布局
    WebApi-->>ApiService: 返回DXF文件 (Blob)
    ApiService-->>ResultPage: 返回文件Blob
    ResultPage->>User: 触发浏览器下载
```

#### 回写到AutoCAD

```mermaid
sequenceDiagram
    participant User as 用户
    participant ResultPage as 结果页面
    participant ApiService as API服务
    participant WebApi as 后端
    participant CadInterface as CAD接口 (COM)

    User->>ResultPage: 点击“回写到AutoCAD”按钮
    ResultPage->>ApiService: 调用 drawLayoutInAutoCAD(activeLayout.id)
    ApiService->>WebApi: POST /api/autocad/draw_layout
    WebApi->>WebApi: 从数据库查询并重新生成布局
    WebApi->>CadInterface: 调用 draw_layout(layout, polygon)
    CadInterface-->>WebApi: 通过COM接口在AutoCAD中绘图
    WebApi-->>ApiService: 返回 { success: true }
    ApiService-->>ResultPage: 返回成功响应
    ResultPage->>User: 显示“回写成功”消息