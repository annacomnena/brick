# 前端 API 服务模块 (`services/api.ts`)

## 1. 模块概述

[`tile_optimizer/frontend/src/services/api.ts`](tile_optimizer/frontend/src/services/api.ts:1) 文件是前端应用与后端服务器进行所有数据通信的枢纽。它通过封装 `axios` 库，提供了一套类型安全、接口清晰的异步函数，供上层 UI 组件调用。

该模块的核心职责包括：
- **统一网络请求**: 创建和配置一个全局的 `axios` 实例，设定了基础 URL (`/api`)、超时时间和请求头。
- **请求与响应处理**: 利用 `axios` 拦截器，对请求和响应进行预处理和统一的错误处理，简化了业务逻辑中的代码。
- **类型安全**: 为所有 API 的请求载荷（Payload）和响应数据定义了详尽的 TypeScript 接口，确保了编译时的类型检查，减少了运行时错误。
- **API 抽象**: 将后端的 RESTful API 端点抽象为一个个具体的、语义化的函数（如 `startOptimization`, `getAutoCADStatus`），使组件调用更直观。

## 2. 核心 API 函数详解

### 2.1 优化流程 API

这组函数构成了与后端长时运行优化任务交互的核心。

#### `startOptimization()`

- **功能**: 向后端发送请求，启动一个异步的铺装优化任务。现已支持传递优化等级预设和自定义参数。
- **源码**: [`startOptimization()`](tile_optimizer/frontend/src/services/api.ts:209)
- **端点**: `POST /api/optimize/start`
- **请求载荷类型**: `OptimizationRequest` (已更新支持 `optimization_preset` 和 `custom_params` 字段)
- **调用位置**: 主要在 [`OptimizePage.tsx`](tile_optimizer/frontend/src/pages/OptimizePage.tsx) 中，当用户点击“开始优化”按钮时被触发。

#### `getOptimizationStatus()`

- **功能**: 轮询指定任务的当前状态、进度和中间结果。
- **源码**: [`getOptimizationStatus()`](tile_optimizer/frontend/src/services/api.ts:220)
- **端点**: `GET /api/optimize/status/{taskId}`
- **实现细节**: 此函数为状态轮询特别设置了较短的超时时间（5000ms），以便在网络或后端服务无响应时能快速失败。
- **调用位置**: 在 [`OptimizePage.tsx`](tile_optimizer/frontend/src/pages/OptimizePage.tsx) 的 `useEffect` hook 中，通过定时器（`setInterval`）反复调用，直到任务完成或失败。

#### `getOptimizationResult()`

- **功能**: 在任务状态变为 `completed` 后，获取最终的、完整的优化结果。
- **源码**: [`getOptimizationResult()`](tile_optimizer/frontend/src/services/api.ts:225)
- **端点**: `GET /api/optimize/result/{taskId}`
- **调用位置**: 在 [`OptimizePage.tsx`](tile_optimizer/frontend/src/pages/OptimizePage.tsx) 的轮询逻辑中，当检测到任务完成时调用。

#### `stopOptimization()`

- **功能**: 向后端发送请求，以中断一个正在运行的优化任务。
- **源码**: [`stopOptimization()`](tile_optimizer/frontend/src/services/api.ts:229)
- **端点**: `POST /api/optimize/stop/{taskId}`
- **调用位置**: 在 [`OptimizePage.tsx`](tile_optimizer/frontend/src/pages/OptimizePage.tsx) 中，由用户点击“停止”按钮触发。

### 2.2 AutoCAD 交互 API

这组函数负责前端与本地 AutoCAD 应用的实时通信。

#### `getAutoCADStatus()`

- **功能**: 获取当前 AutoCAD 的连接状态，包括是否连接、活动文档、所有已打开文档列表等。
- **源码**: [`getAutoCADStatus()`](tile_optimizer/frontend/src/services/api.ts:242)
- **端点**: `GET /api/autocad/status`
- **实现细节**: 为了防止浏览器缓存 GET 请求导致状态更新不及时，该函数在请求 URL 中附加了一个当前时间戳作为查询参数。
- **调用位置**: 在 [`HomePage/AutoCADControlPanel.tsx`](tile_optimizer/frontend/src/pages/HomePage/AutoCADControlPanel.tsx) 中被周期性调用，以实时刷新界面状态。

#### `getAutoCADSelection()`

- **功能**: 请求后端从 AutoCAD 中获取用户当前选择的几何对象，并将其转换为可用于优化的多边形顶点数据。
- **源码**: [`getAutoCADSelection()`](tile_optimizer/frontend/src/services/api.ts:247)
- **端点**: `POST /api/autocad/get_selection`
- **请求载荷类型**: `GetSelectionParams` (包含曲线转折线的精度参数)
- **调用位置**: 在 [`HomePage/AutoCADControlPanel.tsx`](tile_optimizer/frontend/src/pages/HomePage/AutoCADControlPanel.tsx) 中，由“从CAD获取区域”按钮触发。

#### `connectToAutoCAD()`

- **功能**: 请求连接到指定版本的 AutoCAD 实例。
- **源码**: [`connectToAutoCAD()`](tile_optimizer/frontend/src/services/api.ts:251)
- **端点**: `POST /api/autocad/connect`
- **调用位置**: 在 [`HomePage/AutoCADControlPanel.tsx`](tile_optimizer/frontend/src/pages/HomePage/AutoCADControlPanel.tsx) 的版本选择下拉菜单中触发。

#### 其他 AutoCAD 相关函数

- [`getAutoCADVersions()`](tile_optimizer/frontend/src/services/api.ts:255): 获取系统中安装的所有 AutoCAD 版本。
- [`setActiveAutoCADDocument()`](tile_optimizer/frontend/src/services/api.ts:259): 将 AutoCAD 的活动窗口切换到指定的文档。

### 2.3 其他辅助 API

#### `getPresets()`

- **功能**: 从后端获取所有定义好的预设参数，包括砖块规格、评估权重和应用场景。
- **源码**: [`getPresets()`](tile_optimizer/frontend/src/services/api.ts:264)
- **端点**: `GET /api/presets`
- **调用位置**: 在应用加载时由 [`HomePage.tsx`](tile_optimizer/frontend/src/pages/HomePage.tsx) 调用，并将结果存入全局状态，供各个参数设置面板使用。

#### `exportCAD()`

- **功能**: 将最终的优化布局数据发送到后端，以生成一个可供下载的 DXF 文件。
- **源码**: [`exportCAD()`](tile_optimizer/frontend/src/services/api.ts:237)
- **端点**: `POST /api/export/cad`
- **调用位置**: 在 [`ResultPage.tsx`](tile_optimizer/frontend/src/pages/ResultPage.tsx) 的“导出到CAD”按钮触发。

## 3. 主要 TypeScript 类型定义

- **`OptimizationRequest`**: 定义了启动优化请求的载荷结构。
- **`OptimizationStatus`**: 定义了任务状态轮询时返回的任务对象结构。
- **`OptimizationResult`**: 定义了获取最终结果时返回的完整数据结构，非常庞大和详细。
- **`AutoCADStatusResult`**: 定义了获取 AutoCAD 状态时返回的完整对象结构。
- **`AutoCADSelectionResult`**: 定义了从 AutoCAD 获取选中区域成功时返回的数据结构。
- **`AutoCADVersion`**, **`AutoCADDocument`**: 分别定义了 AutoCAD 版本和文档对象的结构。