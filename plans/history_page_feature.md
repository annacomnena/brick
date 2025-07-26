# 历史优化任务管理功能开发计划

## 1. 功能概述

为了增强用户体验并提供对历史数据的管理能力，本项目将新增一个“历史记录”页面。该页面允许用户查看、加载和删除过去完成的优化任务。

### 核心功能点：

- **查看历史任务列表**: 以列表形式展示所有已完成或失败的优化任务，并提供关键信息摘要（如创建时间、状态、最佳得分等）。
- **加载历史结果**: 用户可以从列表中选择任意一个任务，并跳转到该任务的结果展示页面，以进行深入分析和可视化。
- **删除历史任务**: 用户可以删除不再需要的历史任务记录，以释放存储空间和保持列表的整洁。

## 2. 后端 API 设计

为了支持前端功能，需要在 `tile_optimizer/web_api/app.py` 中新增以下两个 API 端点：

### 2.1 `GET /api/tasks`

- **功能**: 获取所有优化任务的列表，按创建时间降序排列。
- **HTTP 方法**: `GET`
- **URL**: `/api/tasks`
- **成功响应 (200 OK)**:
  ```json
  {
    "success": true,
    "tasks": [
      {
        "id": "a-unique-task-id-1",
        "created_at": "2025-07-25T10:00:00Z",
        "status": "completed",
        "result_count": 5400,
        "best_score": 0.95,
        "message": "优化完成"
      },
      {
        "id": "a-unique-task-id-2",
        "created_at": "2025-07-24T18:30:00Z",
        "status": "failed",
        "result_count": 0,
        "best_score": 0.0,
        "message": "计算过程中出现错误"
      }
    ]
  }
  ```

### 2.2 `DELETE /api/task/<task_id>`

- **功能**: 删除一个指定的优化任务及其所有关联的结果项。
- **HTTP 方法**: `DELETE`
- **URL**: `/api/task/<task_id>`
- **URL 参数**:
  - `task_id` (string): 要删除的任务的 UUID。
- **成功响应 (200 OK)**:
  ```json
  {
    "success": true,
    "message": "任务及其关联的结果已成功删除"
  }
  ```
- **失败响应 (404 Not Found)**:
  ```json
  {
    "success": false,
    "error": "未找到指定的任务"
  }
  ```

## 3. 前端页面设计

### 3.1 新建页面组件

- **文件路径**: `tile_optimizer/frontend/src/pages/HistoryPage.tsx`
- **路由**: 在 `tile_optimizer/frontend/src/App.tsx` 中添加新的路由 `/history`。

### 3.2 UI 布局与组件

- **页面布局**:
  - 页面标题：“历史优化记录”。
  - 一个 `antd` 的 `Table` 组件，用于展示任务列表。
- **表格列定义**:
  - **创建时间**: `created_at`
  - **状态**: `status` (使用 `Tag` 组件根据不同状态显示不同颜色)。
  - **最佳得分**: `best_score` (保留3位小数)。
  - **结果数量**: `result_count`
  - **备注**: `message`
  - **操作**:
    - “查看结果”按钮 (当 `status` 为 `completed` 时显示)。
    - “删除”按钮 (带二次确认 `Popconfirm`)。

### 3.3 状态管理与数据流

- **数据获取**:
  - 页面加载时，使用 `useEffect` 调用 `api.ts` 中新增的 `getTasks()` 函数，获取任务列表。
  - 使用 `useState` 保存任务列表数据。
- **查看结果**:
  - 点击“查看结果”按钮时，将该任务的 `task_id` 存入 `Zustand` 的 `optimizationStore` 中。
  - 使用 `react-router-dom` 的 `useNavigate` 跳转到 `/result` 页面。
  - `ResultPage.tsx` 需要进行微调，如果 `optimizationStore` 中有从历史页传入的 `task_id`，则优先使用该 ID 加载结果。
- **删除任务**:
  - 用户点击“删除”并确认后，调用 `api.ts` 中新增的 `deleteTask(taskId)` 函数。
  - 删除成功后，重新调用 `getTasks()` 刷新列表。

## 4. 实施步骤

### 后端

1.  **切换到 `code` 模式**。
2.  在 `tile_optimizer/web_api/app.py` 中：
    - 添加 `GET /api/tasks` 端点的实现。
    - 添加 `DELETE /api/task/<task_id>` 端点的实现，确保使用 `cascade="all, delete-orphan"` 级联删除关联的 `OptimizationResultItem`。
3.  重启后端服务进行测试。

### 前端

1.  **切换到 `code` 模式**。
2.  在 `tile_optimizer/frontend/src/services/api.ts` 中：
    - 添加 `getTasks()` 函数。
    - 添加 `deleteTask(taskId)` 函数。
3.  创建新文件 `tile_optimizer/frontend/src/pages/HistoryPage.tsx`。
4.  在 `HistoryPage.tsx` 中：
    - 实现 UI 布局和 `Table` 组件。
    - 实现数据获取、删除和跳转逻辑。
5.  在 `tile_optimizer/frontend/src/App.tsx` 中：
    - 添加 `/history` 路由。
    - 在导航栏（`Layout.tsx`）中添加入口链接。
6.  修改 `tile_optimizer/frontend/src/pages/ResultPage.tsx`：
    - 调整其 `useEffect` 逻辑，使其能够处理从 `HistoryPage` 传入的 `task_id`。
7.  启动前端应用进行测试。

## 5. 风险与依赖

- **数据库级联删除**: 必须确保 `OptimizationTask` 模型的 `results` 关系上正确配置了 `cascade="all, delete-orphan"`，否则删除任务时会留下孤立的结果数据。 **(经查阅 `app.py`，此配置已存在)**
- **前端状态同步**: 从历史页跳转到结果页时，需要确保 `ResultPage` 能正确地从 `Zustand` store 中获取 `task_id` 并触发数据加载，而不是依赖于优化流程中产生的 `task_id`。