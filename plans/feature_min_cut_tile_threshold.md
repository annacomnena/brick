# 功能规划: 最小裁切尺寸阈值 (后处理方案)

## 1. 背景与目标

**背景**: 在当前的铺装算法中，边缘裁切会产生一些尺寸过小的“牙签砖”。这些砖块在实际施工中难以切割、安装，且不美观，通常会被废弃，造成材料浪费和人工成本增加。

**目标**: 引入一个用户可配置的“最小裁切尺寸阈值”。用户可以在查看优化结果后，动态调整此阈值，系统将以后处理的方式，实时筛选掉小于阈值的裁切砖，并重新计算各项评估指标，从而使用户能即时看到不同标准下的最终效果。

## 2. 架构决策：后处理 (Post-Processing)

经过讨论，我们决定将此功能实现为**后处理**步骤，而不是在核心优化循环中进行。

**优势**:
- **性能更佳**: 核心优化循环不受干扰，可以快速完成，专注于寻找最佳的几何布局。
- **数据完整性**: 保留了完整的、未经筛选的原始优化结果。
- **高度灵活性**: 用户可以随时、反复调整阈值，即时查看不同筛选标准下的结果，而无需重新进行耗时的完整优化计算。
- **逻辑解耦**: 核心的几何计算与业务筛选逻辑完全分离，代码更清晰，易于维护。

## 3. 实施方案

我们将分三步实施新的后处理方案。

### 步骤一: 创建后处理API端点

我们将在 `web_api/app.py` 中创建一个新的API端点，专门用于此功能。

- **端点**: `POST /api/result/re-evaluate/<item_id>`
- **输入**:
    - `item_id` (路径参数): 原始结果项的ID。
    - `min_cut_tile_area_ratio` (JSON body): 最小切割砖块面积与完整砖块面积的比例阈值，例如 `0.1`。

### 步骤二: 在评估模块实现筛选与重算逻辑

我们将在 `tile_optimizer/tileopt/evaluation.py` 中创建一个新的核心函数，例如 `reevaluate_layout_with_threshold`。

此函数将:
1.  接收一个已生成的 `TileLayout` 对象和一个 `min_cut_tile_area_ratio` 阈值。
2.  计算单个完整砖块的面积 `tile_area`。
3.  遍历布局中的所有**切割砖块** (`cut_tiles`)。
4.  对于每个切割砖块，如果其面积小于 `tile_area * min_cut_tile_area_ratio`，则将其从布局中移除。
5.  基于**被修改后**的砖块列表（即丢弃了小砖块的列表），**重新计算所有评估指标**，包括：
    - `waste_ratio` (废料率)
    - `coverage_ratio` (覆盖率)
    - `complexity` (复杂度)
    - `full_tile_ratio` (完整砖率)
    - 最终的 `score` (综合得分)
6.  返回一个新的 `TileLayout` 对象和一个新的 `EvaluationMetrics` 对象。

### 步骤三: 实现API端点逻辑

在 `web_api/app.py` 中，我们将为 `POST /api/result/re-evaluate/<item_id>` 端点编写逻辑。

#### 流程图

```mermaid
graph TD
    subgraph 前端
        A[用户在结果页调整阈值滑块] --> B[触发API请求];
    end

    subgraph 后端 (web_api/app.py)
        B --> C[POST /api/result/re-evaluate/item_id];
        C --> D[1. 从数据库加载原始结果和多边形];
        D --> E[2. 调用 simulate_layout 重建原始布局对象];
        E --> F[3. 调用 evaluation.reevaluate_layout_with_threshold];
        F --> G[4. 获得新的布局和新的评估指标];
        G --> H[5. 将新结果序列化为JSON];
    end
    
    subgraph 前端
        H --> I[接收到新的布局和指标];
        I --> J[实时更新页面显示];
    end
```

#### 核心实现
1.  从数据库加载 `OptimizationResultItem` 及其关联的 `OptimizationTask`（为了获取原始多边形）。
2.  调用 `simulate_layout`，使用原始参数重新生成完整的 `TileLayout` 对象。
3.  调用在步骤二中创建的 `reevaluate_layout_with_threshold` 函数，传入上一步生成的布局和请求中的阈值。
4.  将返回的新布局和新评估指标序列化为JSON。
5.  将此JSON作为API响应返回给前端。**此结果为临时结果，不会保存到数据库中。**

### 步骤四: 编写单元测试
我们将编写新的测试用例来验证后处理API和评估逻辑的正确性。

## 4. 预期收益

- **提升方案质量**: 自动消除不切实际的“牙签砖”。
- **降低成本**: 减少材料浪费和不必要的切割工作。
- **极致的用户体验**: 用户可以即时、无等待地探索不同筛选标准对最终结果的影响，找到最符合实际需求的方案。