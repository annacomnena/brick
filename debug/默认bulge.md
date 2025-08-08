# 默认 Bulge 模式说明

## 当前系统默认行为

系统中有两个不同的阶段涉及几何数据处理，它们有不同的默认值：

### 1. AutoCAD选择阶段
- 默认的 `geometry_mode` 是 `tessellated`
```python
# 新增：可选几何返回模式（"tessellated" | "bulge"），默认与旧逻辑保持一致
geometry_mode = data.get('geometry_mode', 'tessellated')
```

### 2. 优化启动阶段
- 默认的 `geometry_input` 是 `polygon`
```python
# 支持两种输入：polygon（默认）和 bulge（延迟折线化）
geometry_input = data.get('geometry_input', 'polygon')
```

## 实际工作流程

尽管有这些默认值，但在实际使用中：

1. 前端总是明确指定使用 `bulge` 模式从AutoCAD获取数据
2. 前端同时保存预览折线（用于显示）和原始弧段数据
3. 优化启动时根据是否有弧段数据决定使用哪种模式

这种方式确保了向后兼容性，同时推荐使用更先进的 bulge 弧段处理方式。

## 当前问题

目前系统虽然设计了完整的 bulge 模式处理流程，但在实际使用中仍存在一些问题，特别是在处理从COM接口获得的数据时：

1. **数据转换问题**：从AutoCAD COM接口获取的bulge数据在某些情况下无法正确转换为系统内部使用的格式
2. **精度丢失**：在预览折线化过程中可能会丢失原始弧段的精度信息
3. **兼容性问题**：某些特殊类型的AutoCAD多段线可能无法正确处理bulge值
4. **坐标系处理**：在从AutoCAD获取数据到系统内部处理的坐标系转换过程中可能存在误差

这些问题导致目前虽然前端和后端都实现了bulge模式，但在实际应用中可能无法完全正确地处理从COM接口获得的弧段数据。

## COM接口数据格式分析

通过分析代码和创建测试脚本，我们确认了AutoCAD COM接口返回的数据格式：

### 1. 原始COM接口数据
```python
{
    'ObjectName': 'AcDbPolyline',      # 对象类型
    'Layer': '0',                      # 图层名称
    'Color': 7,                        # 颜色索引
    'Linetype': 'Continuous',          # 线型
    'Closed': True,                    # 是否闭合
    'Coordinates': [0.0, 0.0, 10.0, 0.0, 20.0, 10.0, 30.0, 10.0]  # 坐标数组
}
```

### 2. 解析后的顶点数据
```python
# 2D坐标需要成对解析并补充Z坐标
vertices = [(0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (20.0, 10.0, 0.0), (30.0, 10.0, 0.0)]
```

### 3. Bulge值提取
```python
# Bulge值通过GetBulge(index)方法逐个获取
bulges = [0.0, 1.0, 0.0, 0.0]  # 每个线段对应一个bulge值
```

### 4. 实际COM接口返回数据示例

通过实际测试，我们获取了AutoCAD中一个多段线对象的数据：

```json
{
  "success": true,
  "data": {
    "vertices": [
      [84.732, 43.183, 0.0],
      [120.331, 239.660, 0.0],
      [1538.095, 213.360, 0.0],
      [1202.227, 13.789, 0.0],
      [84.732, 43.183, 0.0]
    ],
    "bulges": [0.0, 0.0, 0.0, 0.0, 0.0],
    "closed": true,
    "layer": "0",
    "color": 256,
    "linetype": "ByLayer",
    "metadata": {
      "vertex_count": 5,
      "segment_count": 5,
      "arc_segment_count": 0,
      "straight_segment_count": 5,
      "object_name": "AcDbPolyline",
      "has_arcs": false,
      "approximate_total_length": 3126.252
    }
  },
  "error": ""
}
```

从这个实际数据中我们可以看到：

1. **坐标系统**：返回的是WCS坐标，每个顶点包含X、Y、Z三个坐标值
2. **Bulge值**：每个线段对应一个bulge值，这个例子中所有值都是0，表示都是直线段
3. **闭合多段线**：段数等于顶点数（5个顶点，5个线段）
4. **对象类型**：`AcDbPolyline`类型

### 5. 特殊情况处理
1. **3D多段线**：坐标以[X,Y,Z]三元组形式存储
2. **不支持bulge的对象**：如AcDb3dPolyline，默认所有段为直线段
3. **坐标数组异常**：需要处理奇数长度的坐标数组

## 解决方案

为了解决当前bulge模式存在的问题并改善用户体验，建议采用以下解决方案：

### 1. 取消bulge的默认路径

当前系统虽然前端默认使用bulge模式，但后端仍保留了tessellated/polygon作为默认选项。为了统一系统行为并确保所有用户都能享受到bulge模式的优势，应该：

- 将AutoCAD选择阶段的默认值从`tessellated`改为`bulge`
- 将优化启动阶段的默认值从[polygon](file://g:\code\brick\tile_optimizer\frontend\src\stores\optimizationStore.ts#L63-L63)改为`bulge`

这样可以确保整个系统默认使用高精度的bulge处理方式。

### 2. 在前端页面添加切换控件

参考现有的"几何引擎"和"离散化质量"控件，在前端页面添加一个"几何输入模式"的切换控件，让用户可以明确选择使用哪种模式：

#### 已完成的改进

根据文档 [0807_修复tessellated路径.md](file://g:\code\brick\debug\0807_修复tessellated路径.md) 的要求，我们已经完成了以下改进：

1. **统一返回契约**：
   - 成功: `{"success": true, "data": {"vertices": [...]}}`
   - 失败: `{"success": false, "error": "Error message", "details": "Optional detailed info"}`

2. **核心几何计算: Bulge to Arc**：
   - 实现了 `_calculate_arc_points_from_bulge` 函数，严格遵循数学规范
   - 包括 θ 的计算、分段数 n 的确定、圆心 center 的定位以及最终的点列采样

3. **边界条件与数值容差**：
   - Bulge 容差: `1e-12`
   - 浮点比较: 使用统一的 epsilon (例如 `1e-9`)
   - 数值稳定性: 确保在 `|θ|` 接近 180° 或 0° 时的计算健壮性

4. **前端质量等级映射**：
   - 在 `app.py` 的 API 端点中实现了映射层
   - 映射表:
     | Quality String | `max_angle_deg` | `max_seg_len` | 描述 |
     | :--- | :--- | :--- | :--- |
     | `draft` | 30.0 | 50.0 | 草稿质量，性能最快 |
     | `normal` | 15.0 | 20.0 | 正常质量，平衡性能与精度 |
     | `high` | 5.0 | 5.0 | 高质量，精度较高 |
     | `ultra` | 1.0 | 1.0 | 极高质量，最接近真实曲线 |

5. **2D/3D 一致性与单位**：
   - 所有计算都在 2D 平面进行，只取 `(X, Y)` 分量
   - 全程保持 AutoCAD 文档单位，不在此阶段进行缩放

### 3. 改进数据处理流程

- 增加数据验证和错误处理
- 保持精度，优先使用原始bulge数据
- 增强兼容性，支持更多类型的AutoCAD多段线

这些改进将确保系统默认使用高精度的bulge模式，同时给用户选择权，并解决当前存在的技术问题。