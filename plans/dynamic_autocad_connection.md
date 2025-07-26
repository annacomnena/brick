# 设计文档：AutoCAD 动态版本发现与连接流程 (V3 - 终版)

## 1. 目标

本文档旨在设计一个健robust且用户友好的 `AutoCAD` 连接流程。核心目标是取代当前硬编码或隐式的连接方式，实现以下功能：

1.  **动态发现版本**：后端能够自动扫描用户计算机上所有已安装的 `AutoCAD` 版本。
2.  **用户选择连接**：前端提供一个下拉菜单，允许用户明确选择要连接的 `AutoCAD` 版本。
3.  **清晰的文档切换**：连接成功后，前端提供另一个下拉菜单，清晰地展示当前 `AutoCAD` 实例中所有打开的文档，并允许用户切换。

## 2. 现有实现分析

在进行新设计之前，我们首先分析当前代码库中的连接实现。

*   **文件**: [`tile_optimizer/tileopt/autocad_connector/operations/connect.py`](tile_optimizer/tileopt/autocad_connector/operations/connect.py:1)
*   **依赖**: [`tile_optimizer/tileopt/autocad_connector/constants.py`](tile_optimizer/tileopt/autocad_connector/constants.py:1)

**当前逻辑**:
1.  `connect.py` 中的 `execute` 函数接收一个用户友好的版本字符串，如 `"AutoCAD 2025"`。
2.  它在 `constants.py` 的 `AUTOCAD_VERSIONS` 静态字典中查找该字符串，以获取对应的 `ProgID` 后缀（如 `"25"`）。
3.  然后，它将后缀拼接成一个完整的 `ProgID`（如 `"AutoCAD.Application.25"`）。
4.  最后，它使用这个 `ProgID` 尝试通过 `win32com.client.GetActiveObject` 连接到一个正在运行的实例，如果失败，则通过 `win32com.client.Dispatch` 启动一个新实例。

**局限性**:
*   **静态列表**：版本列表是硬编码在 `constants.py` 中的。如果用户安装了一个此列表之外的新版本或旧版本，程序将无法连接。
*   **缺乏灵活性**：无法动态适应用户的具体环境。

## 3. 技术方案与实施细则

我们将通过前后端协作来解决上述局限性。

### 3.1. 后端设计与修改计划

后端的修改将遵循 `autocad_connector` 包的模块化和插件式架构。

#### 3.1.1. 动态扫描 AutoCAD 版本 (核心逻辑)

*   **文件**: `tile_optimizer/tileopt/autocad_connector/utils.py`
*   **改动**: 新增函数 `scan_for_autocad_versions()`。
*   **实现细节**:
    1.  导入 `winreg` 和 `win32com.client`。
    2.  函数将打开注册表根键 `HKEY_CLASSES_ROOT`。
    3.  遍历其子键，使用正则表达式 `^AutoCAD\.Application\.(\d+)?$` 匹配 `ProgID`。
    4.  对每个匹配的 `ProgID`，使用 `try...except` 块尝试 `win32com.client.Dispatch`。成功后，获取其 `.Version` 属性作为友好名称。
    5.  收集所有成功的版本，返回一个列表，格式为 `[{ "name": "AutoCAD ...", "prog_id": "..." }]`。

#### 3.1.2. 封装为标准操作

*   **文件**: `tile_optimizer/tileopt/autocad_connector/operations/get_versions.py` (新建)
*   **改动**: 创建 `execute` 函数。
*   **实现细节**:
    1.  从 `..utils` 导入 `scan_for_autocad_versions`。
    2.  `execute` 函数不接收 `acad` 对象，直接调用 `scan_for_autocad_versions()` 并返回其结果。

#### 3.1.3. 修改连接操作以支持 ProgID

*   **文件**: `tile_optimizer/tileopt/autocad_connector/operations/connect.py`
*   **改动**: 修改 `execute` 函数的签名和逻辑，**不再依赖 `constants.py`**。
*   **实现细节**:
    1.  修改函数签名为 `execute(manager, prog_id: str = None)`。
    2.  如果 `prog_id` 为 `None` 或为空字符串, 则默认使用 `"AutoCAD.Application"` 作为后备 `prog_id`。
    3.  直接使用传入的 `prog_id` 参数进行 `GetActiveObject` 和 `Dispatch` 调用。
    4.  移除从 `constants.AUTOCAD_VERSIONS` 查找和拼接 `prog_id` 的旧逻辑。

#### 3.1.4. 更新管理器和高级接口

*   **文件**: `tile_optimizer/tileopt/autocad_connector/manager.py`
*   **改动**: 在 `AutoCADConnection` 类中新增 `get_versions()` 并修改 `connect()`。
*   **实现细节**:
    *   `get_versions(self)`: 调用 `self._execute_com_task('get_versions')`。
    *   `connect(self, prog_id=None)`: 调用 `self._execute_com_task('connect', prog_id=prog_id)`。

*   **文件**: `tile_optimizer/tileopt/cad_interface.py`
*   **改动**: 在 `CADInterface` 类中新增 `get_available_versions()` 并修改 `connect_to_autocad()`。
*   **实现细节**:
    *   `get_available_versions(self)`: `return self.acad_conn.get_versions()`。
    *   `connect_to_autocad(self, prog_id=None)`: `return self.acad_conn.connect(prog_id=prog_id)`。

#### 3.1.5. 暴露为 Web API

*   **文件**: `tile_optimizer/web_api/app.py`
*   **改动**: 新增 `GET /api/autocad/versions` 路由，修改 `POST /api/autocad/connect` 路由。
*   **实现细节**:
    *   **`GET /api/autocad/versions`**:
        ```python
        @app.route('/api/autocad/versions', methods=['GET'])
        def get_autocad_versions():
            versions = cad_interface_instance.get_available_versions()
            return jsonify({"success": True, "versions": versions})
        ```
    *   **`POST /api/autocad/connect`**:
        ```python
        @app.route('/api/autocad/connect', methods=['POST'])
        def connect_to_autocad():
            data = request.get_json()
            prog_id = data.get('prog_id')
            success = cad_interface_instance.connect_to_autocad(prog_id=prog_id)
            if success:
                # ...返回成功状态和文档列表
            else:
                # ...返回失败状态
        ```

### 3.2. 前端设计与修改计划

前端的修改主要集中在 `HomePage.tsx` 页面和 `Zustand` 的状态管理。

#### 3.2.1. 状态管理 (Zustand)

*   **文件**: `tile_optimizer/frontend/src/store/appStore.ts` (或类似文件)
*   **改动**: 扩展 `useAppStore`。
*   **实现细节**:
    ```typescript
    // ...
    autocadVersions: Array<{ name: string; prog_id: string }> = [];
    selectedProgId: string | null = null;
    
    fetchAutoCADVersions: async () => {
      try {
        const response = await api.get('/autocad/versions');
        if (response.data.success) {
          set({ autocadVersions: response.data.versions });
        }
      } catch (error) {
        console.error("Failed to fetch AutoCAD versions", error);
      }
    },
    setSelectedProgId: (progId: string) => set({ selectedProgId: progId }),
    // ...
    ```

#### 3.2.2. UI 组件与交互逻辑

*   **文件**: `tile_optimizer/frontend/src/pages/HomePage.tsx`
*   **改动**: 修改组件布局和逻辑。
*   **实现细节**:
    1.  **获取版本**:
        ```jsx
        const { autocadVersions, fetchAutoCADVersions, selectedProgId, setSelectedProgId } = useAppStore();

        useEffect(() => {
          fetchAutoCADVersions();
        }, [fetchAutoCADVersions]);
        ```
    2.  **渲染下拉框**:
        ```jsx
        <Select
          value={selectedProgId}
          onChange={(value) => setSelectedProgId(value)}
          style={{ width: 200, marginRight: 8 }}
          placeholder="选择 AutoCAD 版本"
        >
          {autocadVersions.map(v => (
            <Select.Option key={v.prog_id} value={v.prog_id}>{v.name}</Select.Option>
          ))}
        </Select>
        ```
    3.  **修改连接逻辑**:
        ```jsx
        const handleConnect = async () => {
          // ...
          try {
            const response = await api.post('/autocad/connect', { prog_id: selectedProgId });
            // ...处理响应
          } // ...
        };
        ```

### 3.3. 前后端交互流程 (时序图)

```mermaid
sequenceDiagram
    participant User
    participant Frontend (HomePage.tsx)
    participant Zustand Store
    participant Backend (app.py)
    participant CADInterface
    participant AutoCADConnector

    User->>Frontend (HomePage.tsx): 页面加载
    Frontend (HomePage.tsx)->>Zustand Store: 调用 fetchAutoCADVersions()
    Zustand Store->>Backend (app.py): GET /api/autocad/versions
    Backend (app.py)->>CADInterface: get_available_versions()
    CADInterface->>AutoCADConnector: get_versions()
    AutoCADConnector-->>CADInterface: 返回版本列表
    CADInterface-->>Backend (app.py): 返回版本列表
    Backend (app.py)-->>Zustand Store: { success: true, versions: [...] }
    Zustand Store->>Frontend (HomePage.tsx): 更新 autocadVersions 状态, 触发UI重绘

    User->>Frontend (HomePage.tsx): 从下拉框选择一个版本
    Frontend (HomePage.tsx)->>Zustand Store: 调用 setSelectedProgId(prog_id)
    Zustand Store->>Frontend (HomePage.tsx): 更新 selectedProgId 状态

    User->>Frontend (HomePage.tsx): 点击 "连接" 按钮
    Frontend (HomePage.tsx)->>Zustand Store: 读取 selectedProgId
    Frontend (HomePage.tsx)->>Backend (app.py): POST /api/autocad/connect (body: { prog_id })
    Backend (app.py)->>CADInterface: connect_to_autocad(prog_id)
    CADInterface->>AutoCADConnector: connect(prog_id)
    AutoCADConnector-->>CADInterface: 返回连接结果
    CADInterface-->>Backend (app.py): 返回连接结果
    Backend (app.py)-->>Frontend (HomePage.tsx): { success: true, status: {...} }
    Frontend (HomePage.tsx)->>Zustand Store: 更新连接状态
```

## 4. 总结

这份经过细化的文档为我们接下来的开发工作提供了清晰、具体、可操作的步骤。它将确保我们的新功能能够无缝地集成到现有架构中，同时保持代码的模块化和可维护性。