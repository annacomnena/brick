# `app.py` 重构计划

## 概述
`app.py` 文件目前包含了 Flask 应用的初始化、数据库模型定义、优化任务处理逻辑、AutoCAD 集成以及大量的 API 路由，导致文件过大，难以维护和理解。本计划旨在将其拆分为更小、更具模块化的文件，以提高代码的可读性、可维护性和团队协作效率。

## 目标
- 将 `app.py` 拆分为多个功能模块。
- 每个模块负责特定的功能领域。
- `app.py` 仅保留核心的 Flask 应用配置和蓝图注册。

## 拆分方案

### 1. `web_api/models.py`
- **内容**：所有 SQLAlchemy 数据库模型定义。
- **具体类**：
  - `OptimizationTask`
  - `OptimizationResultItem`
  - `CustomTilePreset`
- **依赖**：`flask_sqlalchemy`, `datetime`, `json`

### 2. `web_api/services.py`
- **内容**：与优化任务相关的核心业务逻辑和辅助函数。
- **具体函数/逻辑**：
  - `run_optimization_task` (包括 `progress_callback`)
  - 全局优化器实例 `optimizer` 的初始化和管理。
  - 异步任务存储 `tasks` 和 `tasks_lock` 的管理。
- **依赖**：`tileopt.optimizer`, `tileopt.evaluation`, `tileopt.presets`, `tileopt.params`, `tileopt.geometry_utils`, `threading.Lock`, `uuid`, `json`, `numpy`, `shapely.geometry.Polygon` 等。

### 3. `web_api/routes/autocad_routes.py`
- **内容**：所有与 AutoCAD 集成相关的 API 路由。
- **具体路由**：
  - `/api/autocad/versions` (GET)
  - `/api/autocad/connect` (POST)
  - `/api/autocad/status` (GET)
  - `/api/autocad/get_selection` (POST)
  - `/api/autocad/draw_layout` (POST)
  - `/api/export/dxf` (POST)
- **依赖**：`flask`, `flask.Blueprint`, `tileopt.autocad_connector.manager`, `tileopt.cad_interface`, `ezdxf`, `numpy`, `json`, `tempfile`, `os` 等。
- **注意**：需要创建 `web_api/routes` 目录。

### 4. `web_api/routes/optimization_routes.py`
- **内容**：所有与优化任务生命周期管理相关的 API 路由。
- **具体路由**：
  - `/api/optimize/start` (POST)
  - `/api/optimize/status/<id>` (GET)
  - `/api/optimize/result/<id>` (GET)
  - `/api/optimize/results/<id>` (GET)
  - `/api/optimize/stop/<id>` (POST)
  - `/api/tasks` (GET)
  - `/api/task/<id>` (DELETE)
  - `/api/result/layout` (POST)
- **依赖**：`flask`, `flask.Blueprint`, `web_api.services`, `web_api.models`, `json`, `uuid`, `datetime`, `shapely.geometry.Polygon`, `numpy` 等。

### 5. `web_api/routes/preset_routes.py`
- **内容**：所有与预设参数和自定义砖块规格相关的 API 路由。
- **具体路由**：
  - `/api/presets` (GET)
  - `/api/tile_presets` (POST)
- **依赖**：`flask`, `flask.Blueprint`, `web_api.models`, `tileopt.presets`, `json` 等。

### 6. `web_api/app.py` (重构后)
- **内容**：
  - Flask 应用的初始化和配置。
  - 导入并注册所有蓝图。
  - 通用 API 接口（如 `/api/health`）。
  - 数据库初始化命令 (`init-db`)。
  - 应用启动逻辑。
- **依赖**：`flask`, `flask_cors`, `flask_sqlalchemy`, `os`, `tempfile`, `sys`, `web_api.models`, `web_api.routes.autocad_routes`, `web_api.routes.optimization_routes`, `web_api.routes.preset_routes` 等。

## 重构步骤

1.  **创建目录结构**：确保 `web_api/routes` 目录存在。
2.  **创建 `models.py`**：将 `OptimizationTask`, `OptimizationResultItem`, `CustomTilePreset` 及其 `to_dict` 方法移动到此文件。修改 `db` 的初始化方式，使其可以在 `app.py` 中初始化。
3.  **创建 `services.py`**：将 `run_optimization_task` 函数、`optimizer` 实例、`tasks` 和 `tasks_lock` 移动到此文件。确保所有必要的导入都已添加。
4.  **创建 `routes` 目录下的文件**：
    - `autocad_routes.py`
    - `optimization_routes.py`
    - `preset_routes.py`
    在每个文件中定义一个 `Blueprint` 实例，并将相应的 API 路由函数移动过去。确保每个路由文件都有正确的导入。
5.  **修改 `app.py`**：
    - 移除已迁移的数据库模型定义、优化逻辑和 API 路由。
    - 导入 `models.py` 中的 `db` 实例（如果需要）。
    - 导入并注册所有新的蓝图。
    - 确保 `UPLOAD_FOLDER` 和 `db` 的初始化逻辑正确。
    - 仅保留 `/api/health` 和 `init-db` 命令。
6.  **调整导入路径**：确保所有文件中的导入路径都是正确的相对或绝对路径。
7.  **测试**：对所有 API 接口进行全面测试，确保功能完整且无回归。

## 风险与挑战
- **循环依赖**：在拆分过程中可能会出现模块间的循环依赖问题，需要仔细规划和调整。
- **全局变量**：`tasks` 和 `_acad_conn` 等全局变量的管理需要谨慎，确保在新的模块结构中仍然能够正确访问和同步。
- **数据库上下文**：确保在新的模块中，数据库操作（如 `db.session`）仍然在正确的 Flask 应用上下文中执行。
- **测试覆盖**：重构后需要进行全面的功能测试，以确保所有功能正常。

## 预计收益
- 显著提高代码可读性和可维护性。
- 降低新功能开发和 bug 修复的复杂性。
- 促进代码复用。
- 改善团队协作体验。
