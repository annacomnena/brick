# AutoCAD 连接器调试摘要 (2025-07-22)

本文档旨在记录修复 AutoCAD 后端接口，特别是 `get_active_selection` 操作时遇到的问题、已尝试的解决方案以及下一步的行动计划。

## 1. 核心问题

后端接口 `/api/autocad/get_selection` 持续失败。经排查，根本原因是在 Flask 服务器启动时，`tileopt/autocad_connector/operations/get_active_selection.py` 这个操作模块未能成功加载并注册到 `COMMAND_MAP` 中。这导致了后续所有对该命令的调用都失败。

## 2. 已尝试的修复步骤

我们已经进行了多轮调试和修复，解决了数个关键问题：

1.  **修复相对导入**:
    *   **问题**: `operations` 目录下的多个模块（包括 `get_active_selection.py`）使用了不正确的相对导入语句 `from .. import ...`，导致模块在动态加载机制下无法被正确解析。
    *   **措施**: 已将所有此类相对导入修正为绝对导入，例如 `from tileopt.autocad_connector import utils`。

2.  **重构COM连接管理**:
    *   **问题**: `get_active_selection.py` 内部存在独立管理COM连接的代码 (`pythoncom.CoInitialize`, `win32com.client.GetActiveObject`)，这与项目设计的、由 `AutoCADConnection` 类统一管理线程安全连接的模式相冲突，是导致模块加载失败的另一个主要嫌疑。
    *   **措施**: 已重构该文件，移除了所有手动的COM管理代码，改为通过 `manager.acad` 属性来访问由主连接器提供的、已经建立好的AutoCAD应用程序对象。

3.  **增强错误日志**:
    *   **问题**: 服务器启动时，操作模块加载失败的日志信息 (`[OP REGISTRY ERROR]`) 不完整且混乱，无法提供有效的错误堆栈（Traceback）来进行诊断。
    *   **措施**: 修改了 `operations/__init__.py`，引入了 `traceback` 模块，并在捕获异常时调用 `traceback.print_exc()`，旨在打印完整的错误信息。

4.  **增加运行时调试信息**:
    *   **措施**: 在 `get_active_selection.py` 的 `execute` 函数中增加了打印当前AutoCAD版本和活动文档名称的日志，以便在模块成功加载后，能更好地了解其运行上下文。

## 3. 当前的阻塞点

**无法获取清晰的错误日志。**

尽管我们已经增强了日志记录功能，但从外部终端运行 `python -m app` 时，输出的错误信息依旧是**截断和混乱的**。这使得我们无法看到由 `traceback.print_exc()` 生成的完整错误堆栈，从而无法定位 `get_active_selection.py` 导入失败的根本原因。**这已成为当前调试工作的最大障碍。**

## 4. 下一步行动计划

**首要目标：获取完整的启动错误日志。**

为了绕过终端显示问题，建议采取以下措施：

**将后端服务的标准输出（stdout）和标准错误（stderr）重定向到一个日志文件。** 这是目前最可能捕获到完整、未被截断错误信息的方法。

请在您的外部终端中，使用以下命令来启动服务器：

```bash
cd g:\code\brick\tile_optimizer\web_api
$env:HTTP_PROXY="http://127.0.0.1:7897"; $env:HTTPS_PROXY="http://127.0.0.1:7897"
python -m app > backend_log.txt 2>&1
```

服务器启动后，即使它因为错误而退出，所有的输出（包括完整的错误堆栈）都将被保存在 `g:\code\brick\tile_optimizer\web_api\backend_log.txt` 文件中。

请将 `backend_log.txt` 文件的内容提供给我，这将是我们解决这个顽固问题的关键。
