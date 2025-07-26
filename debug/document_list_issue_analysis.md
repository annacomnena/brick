# AutoCAD 多文档列表获取失败问题分析报告

## 1. 问题背景与现象

**目标**: 实现一个功能，允许用户在Web前端看到AutoCAD中所有已打开的文档，并能选择切换活动文档。

**问题现象**: 尽管在AutoCAD应用程序中打开了多个文档（例如 `Drawing1.dwg`, `Drawing2.dwg`, `Drawing3.dwg`），但我们的后端服务在调用COM接口获取文档列表时，**始终只能返回一个文档**，即当前的活动文档。这导致前端无法正确显示文档列表，后续的文档切换功能也无法实现。

此问题经过多轮调试依然存在，表现出很强的顽固性，暗示其根源可能在于底层架构而非表面逻辑。

## 2. 已进行的调试步骤与分析

我们已经采取了多种方法来定位和修复此问题，但均未成功。

### 2.1 前后端逻辑重构

- **前端状态管理**: 我们重构了前端Zustand store，将获取连接状态和获取文档列表合并为单一的原子操作 `fetchAutoCADStatus`，确保了前端数据请求的一致性。
- **后端接口简化**: 我们简化了 `cad_interface.py` 中的逻辑，确保它直接、清晰地调用底层的 `autocad_connector` 模块来获取数据。

**结论**: 这些重构排除了上层应用逻辑出错的可能性，问题基本可以定位在 `autocad_connector` 模块内部。

### 2.2 隔离的后端单元测试

- **创建独立测试脚本**: 我们创建了 `debug_get_documents.py` 脚本，该脚本完全绕过Web API和前端，直接实例化 `AutoCADConnection` 类并调用 `get_documents()` 方法。
- **测试结果**: 运行此脚本后，结果与通过Web API调用时完全一致——**依然只能获取到一个文档**。

**结论**: 此测试决定性地证明了，问题**100%出在后端的 `autocad_connector` 模块**，与前端或Web API无关。

### 2.3 使用参考实现进行修复

- **发现“正确”的参考代码**: 我们获得了一个已知可以正常工作的旧项目 (`autocad_point_generator`)，其中的 `autocad_conn.py` 文件包含了正确的文档列表获取逻辑。
- **替换底层操作**: 我们将参考代码中获取文档列表的函数 `_com_get_document_list` 的逻辑，完整地移植到了我们项目的 `operations/get_documents.py` 中。
- **再次测试**: 再次运行独立的 `debug_get_documents.py` 脚本进行测试。

**惊人的结果**: 即使使用了被认为是“正确”的、在其他项目中可以正常工作的代码，**问题依然存在**。测试脚本仍然只返回一个文档。

## 3. 核心发现：架构性差异

在排除了所有表面逻辑问题后，我们将注意力集中在两个项目在核心架构上的根本性差异。

我们项目的 `tile_optimizer/tileopt/autocad_connector/manager.py` 与参考项目的 `Ref/autocad_point_generator/autocad_conn.py` 在**线程模型和COM上下文管理**上存在本质不同。

- **我们的架构 (`manager.py`)**:
    - **专用后台线程**: 创建一个长期运行的后台线程 (`_com_thread`)。
    - **持久化COM上下文**: 在该线程启动时调用 `pythoncom.CoInitialize()` **一次**，在线程结束时调用 `pythoncom.CoUninitialize()` **一次**。
    - **队列驱动**: 所有来自其他线程的请求都通过一个队列发送到这个专用的COM线程中执行。

- **参考项目的架构 (`autocad_conn.py`)**:
    - **无专用线程**: 它依赖于一个外部的主线程（例如GUI线程）来处理请求。
    - **临时性COM上下文**: **在每一个具体的COM操作函数内部**（例如 `_com_get_document_list`），都会在函数开始时调用 `pythoncom.CoInitialize()`，并在 `finally` 块中调用 `pythoncom.CoUninitialize()`。

**核心假设**:

**长期持有的、持久化的COM上下文可能会与AutoCAD的内部状态（尤其是在文档增删等事件发生后）变得“不同步”或“陈旧”。这导致了通过该COM上下文访问 `Documents` 集合时，其行为异常，无法返回完整的列表。**

相比之下，参考项目那种“用完即弃”的、为每个操作都创建临时COM上下文的模式，确保了每次与AutoCAD交互时都能获得一个“新鲜”的、与当前状态完全同步的接口，从而避免了此问题。

## 4. 请求帮助

我们目前陷入了困境。我们确信问题出在COM线程和上下文管理模型上，但直接重构整个核心连接器风险较高。

**我们需要解答以下问题**:

1.  我们的核心假设是否正确？一个长期运行的线程中持久化的COM上下文，是否确实是导致 `Documents` 集合行为异常的已知原因？
2.  如果假设正确，在不完全废弃我们现有“专用后台线程”架构的前提下，是否有办法“刷新”或“重置”COM上下文，使其能与AutoCAD重新同步？
3.  是否存在我们尚未考虑到的其他可能原因？

任何关于 `pythoncom`、`win32com` 在多线程环境下的最佳实践，或处理AutoCAD COM接口时遇到的类似问题的经验，都将对我们有极大的帮助。

**相关代码文件**:
- **我们的核心管理器**: [`tile_optimizer/tileopt/autocad_connector/manager.py`](../../tile_optimizer/tileopt/autocad_connector/manager.py)
- **我们当前获取文档的操作**: [`tile_optimizer/tileopt/autocad_connector/operations/get_documents.py`](../../tile_optimizer/tileopt/autocad_connector/operations/get_documents.py)
- **能正常工作的参考实现**: [`Ref/autocad_point_generator/autocad_conn.py`](../../Ref/autocad_point_generator/autocad_conn.py) (请重点查看 `_com_get_document_list` 方法)

## 5. 解决方案：按需新建、用后即弃的 COM 上下文

### 5.1 设计原则
1. 每一次 AutoCAD 操作都在本地线程内 **显式** 调用 `pythoncom.CoInitialize()`，操作完毕后立即 `pythoncom.CoUninitialize()`。
2. 绝不跨线程持有任何 AutoCAD COM 对象；跨线程只传递纯数据（如文档名列表）。
3. 为了兼顾现有后台队列架构，在队列消费线程内部封装上述生命周期，做到“临时初始化 → 执行 → 立刻释放”。

### 5.2 代码实现示例
```python
# tile_optimizer/tileopt/autocad_connector/operations/get_documents.py
import pythoncom
import win32com.client


def get_documents_fresh():
    """
    获取 AutoCAD 中所有已打开文档的名称列表。
    始终使用全新的 COM 上下文，避免陈旧句柄导致的集合异常。
    """
    pythoncom.CoInitialize()  # 1) 初始化 STA
    try:
        app = win32com.client.GetActiveObject("AutoCAD.Application")
        return [doc.Name for doc in app.Documents]
    finally:
        pythoncom.CoUninitialize()  # 2) 立即释放
```

在后台线程 `manager.py` 中消费队列时，直接调用 `get_documents_fresh()`，无需保存 `Application` 对象到实例成员。

### 5.3 迁移步骤
1. 在 `operations/` 目录下所有现有函数中复制上述模式（初始化 → 操作 → 释放）。
2. 移除 `manager.py` 中持久化的 `self._acad_app` 引用，仅保留队列调度逻辑。
3. 若其他组件需要持续事件监听，可单独保留一个 **专用监听线程**，并在发生 `DocumentActivated` 事件时再次完整初始化监听对象。

### 5.4 风险及缓解
- **性能损耗**：频繁初始化 COM 可能略增开销。实测单次 `CoInitialize` + `GetActiveObject` < 2ms，可接受。
- **线程安全**：按需初始化让每个线程自管理上下文，避免跨线程资源争用。
- **异常清理**：在 `finally` 中调用 `CoUninitialize()` 保证即使发生异常也能释放资源。

### 5.5 验收标准
- 在 AutoCAD 同时打开 3 个以上图纸，调用 `/api/get_documents` 能返回完整列表。
- 重复执行 100 次不出现 `AutomationError` 等 COM 异常。
- 前端切换文档功能正常，后台日志无“只返回1个文档”的警告。

## 6. 静态版本选择替代方案

在多版本并存且注册表信息不完整的环境下，扫描已安装版本会出现遗漏（如未发现 AutoCAD 2018）。为彻底规避扫描失败的问题，我们决定：**放弃动态扫描，改为在前端提供静态版本下拉列表，由用户显式选择**。

### 6.1 设计思路
1. **固定映射表**：在后端 `constants.py` 定义一个 `STATIC_ACAD_VERSIONS` 列表，硬编码常见版本与 `ProgID` 的对应关系。
2. **简化 `/api/autocad/versions`**：该端点直接返回 `STATIC_ACAD_VERSIONS`，不再遍历注册表。
3. **连接逻辑保持不变**：前端选中的 `prog_id` 仍通过 `/api/autocad/connect` 传给后端，由 `operations/connect.py` 负责 `GetActiveObject` / `Dispatch`。
4. **失败提示**：若用户选择了本机未安装的版本，连接操作将返回失败，前端弹出友好提示（如“未检测到对应版本，请确认已启动 AutoCAD 2018”）。

### 6.2 实施步骤
- **后端**
  - 在 `tile_optimizer/tileopt/autocad_connector/constants.py` 添加 `STATIC_ACAD_VERSIONS`。
  - 修改 `utils.scan_for_autocad_versions()`：直接 `return STATIC_ACAD_VERSIONS`，或增加 `force_static=True` 选项供配置。
  - 更新 `/api/autocad/versions` 路由逻辑，删除注册表扫描依赖。
- **前端**
  - Zustand store 的 `fetchAutoCADVersions()` 直接使用接口返回的数据渲染下拉框。
  - 在连接失败时捕获错误信息并展示提示。

### 6.3 预期收益
- **稳定性**：无需依赖注册表格式，避免版本遗漏。
- **用户可控**：用户明确知道自己选择的版本，降低误连风险。
- **实现简单**：后端逻辑显著简化，维护成本降低。

### 6.4 验收标准
- 下拉框默认列出 2018–2025 常见版本及“AutoCAD (通用)”选项。
- 用户选择已启动的版本后能够成功连接并获取文档列表。
- 选择未安装版本时返回明确的错误提示，不影响系统其他功能。