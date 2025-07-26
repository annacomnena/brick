# 功能实现计划：自定义优化参数 (V2)

## 1. 目标

允许用户在前端UI上直接设置“网格搜索”算法的核心参数，包括 `angle_steps`, `offset_x_steps`, `offset_y_steps`, 和 `gap_steps`，从而实现对优化过程的精细控制。

## 2. 核心思路

1.  **前端**：在优化页面上添加一个新的“自定义”模式。当用户选择此模式时，会显示用于输入上述参数的表单控件。
2.  **API**：修改API调用，将用户输入的自定义参数和模式标识（例如，`optimization_preset: "custom"`）一同发送到后端。
3.  **后端**：API接口接收这些参数，并使用它们来创建 `OptimizationParams` 对象，然后启动优化流程。

## 3. 文件修改详情

### 3.1. 后端 (`web_api/app.py`)

-   **文件**: [`tile_optimizer/web_api/app.py`](tile_optimizer/web_api/app.py:1)
-   **函数**: `def start_optimization():`
-   **修改内容**:
    -   **重要修正**: 当前 `start_optimization` 函数调用 `get_optimization_params` 的方式有误，未正确传递优化等级的预设名称（如“快速”、“精细”），导致后端始终使用默认的“标准”设置。本次修改将修正此问题，确保前端选择的优化等级能够正确生效。
    -   从请求的JSON中读取 `optimization_preset` 字段，以及一个可选的 `custom_params` 字典。
    -   如果 `optimization_preset` 的值是 `"custom"` 并且 `custom_params` 存在，则将 `custom_params` 传递给 `get_optimization_params` 函数。
    -   如果 `optimization_preset` 是其他预设值，则将该值作为 `preset_name` 传递，确保后端使用正确的优化等级。

### 3.2. 前端 - API服务 (`api.ts`)

-   **文件**: [`tile_optimizer/frontend/src/services/api.ts`](tile_optimizer/frontend/src/services/api.ts:1)
-   **函数**: `startOptimization`
-   **修改内容**:
    -   修改函数签名，使其可以接受优化等级预设 (`optimization_preset`) 和可选的自定义参数 (`custom_params`)。
    -   在函数体内，构建发送到后端的 `body`。需要包含 `optimization_preset` 字段。如果提供了 `customParams`，也将其添加到 `body` 中。

### 3.3. 前端 - UI组件 (`OptimizePage.tsx`)

-   **文件**: [`tile_optimizer/frontend/src/pages/OptimizePage.tsx`](tile_optimizer/frontend/src/pages/OptimizePage.tsx:1)
-   **函数/组件**: `OptimizePage`
-   **修改内容**:
    -   **状态管理**:
        -   创建一个新的 `useState` 来管理优化模式，例如 `const [mode, setMode] = useState<'preset' | 'custom'>('preset');`。
        -   创建一个新的 `useState` 来存储自定义参数的值，例如 `const [customParams, setCustomParams] = useState({ angle_steps: 18, ... });`。
    -   **UI 变更**:
        -   在优化参数表单中，新增一个“优化等级”下拉框，选项为“快速”、“标准”、“精细”、“极致”和“自定义”。
        -   当选择“自定义”时，额外显示一组输入框（`NumberInput`），分别对应 `angle_steps`, `offset_x_steps`, `offset_y_steps`, `gap_steps`，并与 `customParams` 状态绑定。
    -   **逻辑变更**:
        -   在 `handleStartOptimization` 函数中，根据用户的选择，正确地将 `optimization_preset` 和（如果适用）`customParams` 对象传递给API服务。

## 4. 文档更新计划 (重要)

在代码实现完成后，需要更新以下 `codedoc` 文档以保持同步。

-   **`codedoc/预设参数模块.md`**:
    -   **文件**: [`codedoc/预设参数模块.md`](codedoc/预设参数模块.md:1)
    -   **修改**: 在 `get_optimization_params` 函数的“调用链条”中，补充 `web_api/app.py` 作为调用方。

-   **`codedoc/前端/API服务模块.md`**:
    -   **文件**: [`codedoc/前端/API服务模块.md`](codedoc/前端/API服务模块.md:1)
    -   **修改**:
        -   **（需重写）** 此文档已严重过时。需要根据当前的异步API（`start`, `status`, `stop`, `result`）进行完全重写。
        -   在新的文档中，明确 `startOptimization` 函数的新签名，包含 `optimization_preset` 和可选的 `custom_params`。

-   **`codedoc/前端/优化设计页面.md`**:
    -   **文件**: [`codedoc/前端/优化设计页面.md`](codedoc/前端/优化设计页面.md:1)
    -   **修改**:
        -   **（需更新）** 更新“优化流程”部分，以反映异步轮询的机制。
        -   在“优化参数”部分，详细描述新增的“优化等级”和“自定义”模式的UI和逻辑。

-   **新文档: `codedoc/Web API模块.md`**:
    -   **文件**: `codedoc/Web API模块.md` (待创建)
    -   **内容**: 创建一份全新的文档，用于详细描述 `web_api/app.py` 中定义的所有API端点。这将填补当前文档的空白，并应包含对 `/api/optimize/start` 端点新增参数的详细说明。

## 5. 实施步骤

1.  **细化并确认计划文档** (已完成)。
2.  **更新待办事项列表**。
3.  **切换到“代码”模式**。
4.  **后端开发**：修改 `app.py`。
5.  **前端开发**：修改 `api.ts` 和 `OptimizePage.tsx`。
6.  **端到端测试**。
7.  **更新所有相关文档**。