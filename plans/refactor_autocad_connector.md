# AutoCAD 连接器重构与统一计划 (V2)

## 1. 问题分析 (已确认)

- **根本原因**: `get_active_selection` 操作使用了已被废弃的持久化COM对象架构，导致在新的“按需创建”模式下调用时崩溃。
- **架构不一致**: `ACAD_CONN` 模块内部存在新旧两种代码实现，是系统的重大技术债务和稳定隐患。
- **代码混乱**: Web API 中混杂了对旧模块 `CAD_interface` 的调用，职责不清，增加了排障成本。

## 2. 核心目标

1.  **修复当前Bug**: 彻底解决 `get_active_selection` 的崩溃问题。
2.  **统一内部架构**: 将所有 `operations` 都统一到新的“按需创建，用后即弃”架构。
3.  **净化外部调用**: 确保 Web API 层完全且仅通过 `ACAD_CONN` 与AutoCAD交互。
4.  **提升系统健壮性**: 引入全面的错误处理、自动化测试和明确的并发策略。

## 3. 行动计划

### 阶段一: 紧急修复与清理 (已完成)

- [x] **步骤 1: 重构 `get_active_selection.py`**
    -   已为其 `execute` 函数添加独立的COM生命周期管理。
    -   已改为在函数内部动态获取AutoCAD应用对象。
- [x] **步骤 2: 更新 `manager.py` 的调度逻辑**
    -   已修改 `_execute_com_operation` 方法以兼容新旧两种操作函数的调用签名。
    -   已更新 `get_active_selection` 的调用以传递 `prog_id`。
- [x] **步骤 3: 重构 Web API 的AutoCAD相关接口**
    -   已在 `app.py` 中引入并使用全局的 `ACAD_CONN` 实例。
    -   已重写 `/api/autocad/*` 相关路由，使其完全依赖 `ACAD_CONN`。
    -   已移除对 `CAD_interface` 的不当调用。

### 阶段二: 架构统一与加固 (下一步)

- [ ] **步骤 4: 全面统一 `operations` 架构**
    -   **任务**: 逐一审查并重构 [`operations/`](tile_optimizer/tileopt/autocad_connector/operations/) 目录下的**所有**剩余操作文件。
    -   **目标**: 确保每一个操作都遵循与 `get_active_selection.py` 相同的健壮架构（独立COM生命周期，不依赖`manager`实例）。

- [ ] **步骤 5: 强化错误处理机制**
    -   **任务**: 在所有操作的 `execute` 函数中，使用 `try...except pywintypes.com_error as e:` 来捕获特定的COM错误。
    -   **任务**: 增强 [`utils._unwrap_com_error`](tile_optimizer/tileopt/autocad_connector/utils.py) 函数，为常见的HRESULT错误码（如 `0x800401F3` - Invalid class string）提供更清晰的文本描述。
    -   **目标**: 确保任何COM层面的失败都能被优雅地捕获，并以统一的JSON格式返回给前端。

- [ ] **步骤 6: 建立自动化测试套件**
    -   **任务**: 为 `autocad_connector` 模块创建专门的测试目录和 `pytest` 测试文件。
    -   **任务**: 使用 `unittest.mock` 来模拟 `win32com.client` 和 `pythoncom` 的行为。
    -   **目标**: 为每一个 `operation` 编写单元测试，覆盖成功路径、预期的异常（如AutoCAD未运行）和非预期的异常，确保接口返回格式的稳定性。

## 4. 关键设计与保障策略

### 4.1 并发模型
- **核心原则**: AutoCAD COM接口为单线程单元(STA)。
- **保障措施**: `ACAD_CONN` 的“任务队列 + 单一后台线程”设计是正确的，必须严格遵守。**任何模块都严禁直接调用 `operations` 内的 `execute` 函数**，所有与CAD的交互都**必须**通过 `acad_conn.execute_command(...)` 接口发起，以确保调用被正确地序列化到专用的COM线程中执行。

### 4.2 性能考量 (未来优化)
- **现状**: 每次操作都执行 `CoInitialize/CoUninitialize` 会带来微小的性能开销。对于当前应用场景（用户手动触发），此开销可忽略不计。
- **未来方向**: 如果出现需要高频调用的场景（如实时监控），可探索在COM线程内部缓存 `acad_app` 对象或实现连接池的策略。但这应在当前重构稳定后，根据实际性能瓶颈再考虑。

### 4.3 部署与回滚策略
- **建议**: 对于生产环境的重大更新，应采取灰度发布策略。
- **方案**:
    -   **功能开关 (Feature Flag)**: 通过环境变量或配置中心的开关，来决定API路由是调用新的 `ACAD_CONN` 逻辑还是旧的 `CAD_interface` 逻辑。
    -   **蓝绿部署**: 部署一个包含新代码的独立环境，将部分流量指向新环境，验证稳定后再逐步切全量。