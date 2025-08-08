# 重构计划：统一 AutoCAD 接口

**目标**: 统一 AutoCAD 交互逻辑，消除 `web_api` 和 `tileopt` 之间的代码重复。将 `web_api/services/autocad_service.py` 重构为 `tileopt.cad_interface.CADInterface` 的单例管理器，并更新所有相关的 API 路由以使用高级接口。

**当前状态**:
- `web_api/services/autocad_service.py` 提供一个底层的 `AutoCADConnection` 单例。
- `web_api/routes/autocad.py` 中的 API 端点大多直接使用底层连接对象，逻辑较为复杂，只有一个端点 (`/draw_layout`) 封装使用了 `CADInterface`。
- `tileopt/cad_interface.py` 提供了 `CADInterface` 类，它封装了 `AutoCADConnection` 并提供了更高级、更易用的方法。

---

## 重构步骤

### 1. 修改 Service 层 (`tile_optimizer/web_api/services/autocad_service.py`)

- **任务**: 将 `get_acad_conn` 函数返回的对象从底层的 `AutoCADConnection` 升级为高级的 `CADInterface`。
- **具体操作**:
    - [ ] 删除旧的导入: `from tile_optimizer.tileopt.autocad_connector.manager import AutoCADConnection`
    - [ ] 添加新的导入: `from tile_optimizer.tileopt.cad_interface import CADInterface`
    - [ ] 修改 `get_acad_conn` 函数的实现，使其创建并返回 `CADInterface` 的单例实例。全局变量 `_acad_conn` 将保存 `CADInterface` 对象。

### 2. 修改 Route 层 (`tile_optimizer/web_api/routes/autocad.py`)

- **任务**: 更新所有API端点，使其调用 `CADInterface` 类提供的方法，而不是底层连接对象的方法，以简化路由逻辑。
- **具体操作**:
    - [ ] **`get_autocad_versions()`**: 将 `conn.get_versions()` 修改为 `conn.get_available_versions()`。
    - [ ] **`connect_to_autocad()`**: 将 `conn.connect(prog_id=prog_id)` 修改为 `conn.connect_to_autocad(prog_id=prog_id)`。
    - [ ] **`get_autocad_status()`**: 重写此函数，使其调用 `conn.get_autocad_status()` 并根据返回的字典构建响应。
    - [ ] **`get_autocad_documents()`**: 保持 `conn.get_documents()` 不变 (`CADInterface` 也有此方法)。
    - [ ] **`set_active_autocad_document()`**: 保持 `conn.set_active_document(doc_name)` 不变。
    - [ ] **`get_autocad_selection()`**: 大幅简化此函数。所有获取选择集、顶点、bulge值的底层调用，全部替换为调用一次 `conn.get_polygon_from_selection()`，并处理其返回的数据结构。
    - [ ] **`draw_layout_in_cad()`**: 移除函数内部的 `cad_api = CADInterface(acad_conn=conn)` 这行代码，因为 `get_acad_conn()` 现在直接返回高级接口实例，可直接使用 `conn.draw_layout()`。

### 3. (可选) 清理与验证

- [ ] 检查 `routes/autocad.py` 中是否还有不再需要的导入，并进行清理。
- [ ] (手动) 启动服务并测试所有 `/api/autocad/*` 端点，确保功能正常。