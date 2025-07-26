# 结果页问题修复与架构改进方案

## 1. 摘要

当前结果展示页面 (`ResultPage`) 存在两个主要的功能性问题：
1.  **表格排序功能失效**：用户点击表头进行排序时，数据没有按预期顺序排列。
2.  **方案可视化失效**：用于展示最佳方案和选中方案的铺装布局图无法显示。

本文档将深入分析这两个问题的根源，并提供一套完整、可行的前后端修复方案。

---

## 2. 问题一：结果表格排序功能失效

### 2.1. 根源分析

该问题由前端向后端发送了不正确的API请求参数导致：

1.  **排序字段 (`sort_by`) 格式错误**：当前端表格的排序列 `dataIndex` 是一个数组时（例如，`['metrics', 'waste_ratio']`），前端代码错误地将整个数组作为 `sort_by` 参数发送。后端API期望接收的是一个简单的字符串（如 `'waste_ratio'`），因此无法正确解析。
2.  **排序顺序 (`order`) 值不匹配**：前端代码将 Ant Design 组件提供的 `'ascend'`/`'descend'` 转换为了 `'asc'`/`'desc'`，这与后端API在最近一次修复后期望接收的 `'ascend'`/`'descend'` 不一致。

### 2.2. 修复方案

此问题只需修改前端代码即可解决。

**文件**: [`tile_optimizer/frontend/src/pages/ResultPage.tsx`](tile_optimizer/frontend/src/pages/ResultPage.tsx:1)
**函数**: `handleTableChange`

**修改内容**:
调整 `handleTableChange` 函数内部的逻辑，以生成并发送正确的排序参数。

```typescript
// tile_optimizer/frontend/src/pages/ResultPage.tsx

// ...
  const handleTableChange: TableProps<ResultRow>['onChange'] = (newPagination, filters, newSorter) => {
    const { current, pageSize } = newPagination;
    const sorterResult = newSorter as any;

    // --- 修改开始 ---

    // 1. 智能处理排序字段
    const field = sorterResult.field;
    // 如果 field 是数组 (e.g., ['metrics', 'waste_ratio']), 取最后一个元素作为 key
    const sortField = Array.isArray(field) ? field[field.length - 1] : field || 'score';
    
    // 2. 直接使用 antd 的排序顺序 ('ascend'/'descend')
    const sortOrder = sorterResult.order || 'descend';

    // --- 修改结束 ---

    const page = current ?? 1;
    const size = pageSize ?? 20;

    // 更新状态并使用修正后的参数重新获取数据
    setPagination(prev => ({ ...prev, current: page, pageSize: size }));
    setSorter({ field: sortField, order: sortOrder });
    fetchResults(page, size, sortField, sortOrder);
  };
// ...
```

---

## 3. 问题二：方案可视化失效

### 3.1. 根源分析

这是一个架构设计层面的缺陷。为了在结果列表接口 (`/api/optimize/results/...`) 中提高性能、减少数据传输量，服务器没有返回每个方案的详细布局数据。同时，用于获取最佳方案的接口 (`/api/optimize/result/...`) 也被修改为不返回布局。

更核心的问题是，**后端数据库没有持久化生成布局所必需的原始多边形数据**，导致无法在需要时重新生成任何特定方案的布局。

### 3.2. 修复方案

此问题的修复需要对后端数据库、API以及前端页面进行协同修改。

#### Phase 1: (后端) 数据库模型修改

**文件**: [`tile_optimizer/web_api/app.py`](tile_optimizer/web_api/app.py:1)
**模型**: `OptimizationTask`

**操作**:
为 `OptimizationTask` 模型增加一个 `polygon_json` 字段，用于存储原始的多边形坐标数据。

```python
# tile_optimizer/web_api/app.py

class OptimizationTask(db.Model):
    # ... (现有字段)
    best_params_json = db.Column(db.Text, nullable=True)
    
    # --- 新增字段 ---
    polygon_json = db.Column(db.Text, nullable=False)
    # --- 新增结束 ---
    
    results = db.relationship('OptimizationResultItem', backref='task', lazy='dynamic', cascade="all, delete-orphan")
    # ...
```
> **注意**: 此修改需要进行数据库迁移。对于当前的 `SQLite` 数据库，最简单的方式是删除旧的 `optimizer.db` 文件并重新运行 `flask init-db` 命令来创建新的数据库结构。

#### Phase 2: (后端) 持久化输入数据

**文件**: [`tile_optimizer/web_api/app.py`](tile_optimizer/web_api/app.py:1)
**函数**: `start_optimization`

**操作**:
在创建新的优化任务时，将传入的多边形数据 (`polygon_cm`) 保存到新增的 `polygon_json` 字段中。

```python
# tile_optimizer/web_api/app.py -> start_optimization()

# ...
    task_id = str(uuid.uuid4())
    
    # 1. 在数据库中创建任务
    new_task = OptimizationTask(
        id=task_id, 
        message='任务已创建，等待启动',
        polygon_json=json.dumps(polygon_cm)  # <-- 在此保存多边形数据
    )
    db.session.add(new_task)
    db.session.commit()
# ...
```

#### Phase 3: (后端) 创建布局生成接口

**文件**: [`tile_optimizer/web_api/app.py`](tile_optimizer/web_api/app.py:1)

**操作**:
在 `app.py` 中添加一个全新的API接口，用于根据单条结果的ID即时生成并返回其布局数据。

```python
# tile_optimizer/web_api/app.py (在文件末尾附近添加)

from .tileopt.optimizer import evaluate_single_params # 需要引入
from .tileopt.presets import get_weight_presets # 需要引入

# ... (其他接口)

@app.route('/api/result/layout', methods=['POST'])
def get_result_layout():
    """根据单条结果的ID，即时生成并返回其详细布局"""
    try:
        data = request.get_json()
        item_id = data.get('item_id')
        if not item_id:
            return jsonify({'success': False, 'error': '缺少 item_id'}), 400

        # 1. 获取结果项及其关联的任务
        item = OptimizationResultItem.query.get(item_id)
        if not item:
            return jsonify({'success': False, 'error': '未找到结果项'}), 404
        
        task = item.task
        
        # 2. 加载所需数据
        polygon = json.loads(task.polygon_json)
        params = json.loads(item.params_json)
        
        # 使用默认的“平衡”权重进行评估
        eval_weights = get_weight_presets()['平衡']
        
        # 3. 调用优化器核心函数重新生成布局
        # 注意：需要预先创建Shapely多边形以匹配函数签名
        shapely_polygon = ShapelyPolygon(polygon)
        _params, _metrics, layout = evaluate_single_params(
            (polygon, shapely_polygon, params, eval_weights)
        )
        
        # 4. 序列化并返回布局数据
        # 假设 TileLayout 对象有一个 to_dict() 方法
        layout_dict = layout.to_dict() if hasattr(layout, 'to_dict') else {}
        
        return jsonify({'success': True, 'layout': layout_dict})

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'生成布局时发生服务器内部错误: {str(e)}'}), 500

```
> **依赖**: 此方案假设 `TileLayout` 类有一个 `to_dict()` 方法。如果该方法不存在，需要在 [`tile_optimizer/tileopt/tiling_algorithms.py`](tile_optimizer/tileopt/tiling_algorithms.py:1) 中添加。

#### Phase 4: (前端) 集成新接口并更新UI

**文件**: [`tile_optimizer/frontend/src/services/api.ts`](tile_optimizer/frontend/src/services/api.ts:1)
**操作**: 添加一个新的API调用函数。

```typescript
// api.ts
export const getResultLayout = async (itemId: number) => {
  const response = await apiClient.post('/result/layout', { item_id: itemId });
  return response.data;
};
```

**文件**: [`tile_optimizer/frontend/src/pages/ResultPage.tsx`](tile_optimizer/frontend/src/pages/ResultPage.tsx:1)
**操作**:
1.  移除对旧 `result.layout` 的依赖。
2.  添加新状态来管理当前激活的布局。
3.  在适当的时候（页面加载、用户点击）调用新接口获取布局数据。
4.  更新可视化组件以使用新的布局状态。

```typescript
// ResultPage.tsx

// ...
import { /*...,*/ getResultLayout } from '../services/api'; // 引入新API

const ResultPage: React.FC = () => {
  // ...
  const { result, polygon, taskId } = useOptimizationStore(); // result 中不再有可用的 layout
  
  // --- 新增状态 ---
  const [activeLayout, setActiveLayout] = useState<any>(null);
  const [layoutLoading, setLayoutLoading] = useState(false);
  // ---

  // 在 fetchResults 成功后，自动加载最佳方案的布局
  const fetchAndSetLayout = async (itemId: number) => {
    setLayoutLoading(true);
    try {
      const res = await getResultLayout(itemId);
      if (res.success) {
        setActiveLayout(res.layout);
      } else {
        message.error(`加载布局失败: ${res.error}`);
      }
    } catch (e) {
      message.error('网络错误：加载布局失败');
    } finally {
      setLayoutLoading(false);
    }
  };

  // 修改 fetchResults，在获取到列表后，自动加载第一个（最佳）方案的布局
  const fetchResults = useCallback(async (page: number, pageSize: number, sortField: string, sortOrder: string) => {
    // ... (现有逻辑)
    try {
      const response = await getOptimizationResults(taskId, page, pageSize, sortField, sortOrder);
      if (response.success) {
        // ... (现有 setTableData 和 setPagination)
        
        // 如果是默认排序的第一页，则加载最佳布局
        if (page === 1 && sortField === 'score' && sortOrder.startsWith('desc')) {
          const bestResult = response.data.results[0];
          if (bestResult) {
            fetchAndSetLayout(bestResult.id); // 假设结果项有 id
          }
        }
      } // ...
    } // ...
  }, [taskId]);

  // ...

  // 修改 renderLayout 等可视化组件，使用 activeLayout
  const renderLayout = () => {
    if (layoutLoading) return <div>正在加载布局...</div>;
    if (!activeLayout) return <div>没有可显示的布局</div>;
    
    const allTiles = [...(activeLayout.full_tiles || []), ...(activeLayout.cut_tiles || [])];
    // ... 后续渲染逻辑不变
  };

  // (可选增强) 为表格行添加点击事件，以加载并显示对应方案的布局
  // <Table onRow={(record) => ({ onClick: () => fetchAndSetLayout(record.id) })} ... />

  // ...
};
```

---

## 4. 实施清单 (Todo List)

- [ ] **修复排序功能**:
    - [ ] 修改 `ResultPage.tsx` 中的 `handleTableChange` 函数。
- [ ] **修复可视化功能**:
    - [ ] **后端**:
        - [ ] 在 `app.py` 的 `OptimizationTask` 模型中添加 `polygon_json` 字段。
        - [ ] **(手动操作)** 重置数据库 (`rm optimizer.db && flask init-db`)。
        - [ ] 在 `app.py` 的 `start_optimization` 函数中添加保存 `polygon_json` 的逻辑。
        - [ ] 在 `app.py` 中实现全新的 `POST /api/result/layout` 接口。
        - [ ] (可能) 在 `tiling_algorithms.py` 中为 `TileLayout` 类添加 `to_dict()` 方法。
    - [ ] **前端**:
        - [ ] 在 `api.ts` 中添加 `getResultLayout` 函数。
        - [ ] 在 `ResultPage.tsx` 中添加 `activeLayout` 状态和 `fetchAndSetLayout` 函数。
        - [ ] 修改 `fetchResults` 以在加载后自动获取最佳方案的布局。
        - [ ] 修改 `renderLayout` 等组件以使用 `activeLayout` 状态。