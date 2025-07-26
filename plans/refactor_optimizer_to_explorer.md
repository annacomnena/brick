# 架构演进计划：从“求解器”到“探索工具”

## 1. 核心思想

将系统从一个根据预设权重寻找单一“最优解”的求解器，转变为一个为用户提供所有可能性、并允许用户根据自身需求进行探索和决策的工具。

## 2. 实施方案

### 第一阶段：后端改造 (已完成)

**目标**: 修改后端，使其能够返回一个任务的所有评估结果，而不仅仅是最佳结果。

*   **`optimizer.py`**: `OptimizationResult` 类本身已包含 `all_results`，无需修改。
*   **`app.py`**:
    *   已修改 `run_optimization_task`，在任务完成时，将包含所有结果的完整列表暂存到内存的 `tasks` 字典中。
    *   已新增API endpoint: `/api/optimize/results/<task_id>`。该接口实现了基于内存的分页和排序功能。

### 第二阶段：前端改造 (已完成)

**目标**: 将结果展示页从显示单个最佳方案，改造为能够浏览、排序和筛选所有方案的数据表格。

*   **`ResultPage.tsx`**:
    *   已引入Ant Design的 `Table` 组件，并添加了新的Tab页用于展示所有结果。
    *   已实现新的数据获取逻辑，通过 `useEffect` 和 `useCallback` 在组件加载和用户交互（分页、排序）时，调用新的API接口。
    *   表格的列已配置，支持按得分、废料率等关键指标进行远程排序。
*   **`optimizationStore.ts`**:
    *   已在store中新增 `taskId` 状态和 `setTaskId` 方法。
*   **`OptimizePage.tsx`**:
    *   已修改 `handleOptimize` 函数，在优化任务启动成功后，调用 `setTaskId` 将任务ID存入全局Store。
*   **`api.ts`**:
    *   已添加 `getOptimizationResults` 函数及相关的TypeScript类型定义。

### 第三阶段：文档更新

**目标**: 更新所有相关文档，以反映新的架构和功能。

1.  **更新 `codedoc`**:
    *   修改 `优化器模块.md`, `Web API模块.md`, `前端/结果展示页面.md` 等。
2.  **更新用户手册**:
    *   修改 `docs/使用手册.md`。

### 第四阶段：引入数据库持久化

**背景**: 当前所有优化任务的状态和结果都存储在 `app.py` 的一个全局内存字典中。这意味着服务器重启后所有数据都会丢失，并且无法对大量结果进行高效的排序和筛选。

**目标**: 将结果存储从内存迁移到数据库，以实现数据持久化和高效查询。

1.  **技术选型**:
    *   **开发阶段**: 建议使用 `SQLite`，因为它无需额外配置，数据库就是一个本地文件，非常适合快速开发和原型验证。
    *   **生产阶段**: 可以平滑迁移到 `PostgreSQL` 等更健壮的关系型数据库。

2.  **数据库模型设计**:
    *   设计两个核心表：
        *   `optimization_tasks`: 存储每个优化任务的基本信息（task_id, status, start_time, etc.）。
        *   `optimization_results`: 存储每一次评估的结果，包含所有参数和所有独立的性能指标。该表通过外键与 `optimization_tasks` 关联。

3.  **代码改造**:
    *   **引入ORM**: 使用 `SQLAlchemy` 或类似的ORM库来操作数据库，避免手写SQL。
    *   **修改 `app.py`**:
        *   在 `start_optimization` 中，不再向内存字典写入，而是向 `optimization_tasks` 表插入一条新记录。
        *   在 `run_optimization_task` 中，将 `all_results` 批量插入到 `optimization_results` 表中。
        *   重写 `get_optimization_result`，使其能够接收前端传来的排序和筛选参数，并将其转换为数据库查询。