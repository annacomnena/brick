# 计划：修复 Tessellated 路径 (V5 - 最终生产级方案)

**日期**: 2025-08-07

## 1. 目标

构建一个生产级的、完全可靠的 `Tessellated` 数据获取路径，使其能够精确、健壮地离散化任何选定的 AutoCAD 几何体，特别是包含复杂圆弧段的多段线（Polyline）。

## 2. 核心策略：原生遍历多段线段 (Direct Segment Traversal)

本策略保持 V2/V3/V4 的核心思想，即直接读取 `IAcadLWPolyline` 对象的原生有序顶点和 Bulge 数据。V5 最终方案将固化核心的 Bulge-to-Arc 数学推导，作为最终的实现蓝图。

---

## 3. 实施规范

### 3.1. 统一返回契约
*   **成功**: `{"success": true, "data": {"vertices": [...]}}`
*   **失败**: `{"success": false, "error": "Error message", "details": "Optional detailed info"}`

### 3.2. 对象定位与类型判断
*   **对象获取**: 使用与现有 `connector` 一致的、经过验证的函数来获取 COM 对象。
*   **类型分流**: 主要处理 `AcDbPolyline`，并对 `Line`, `Arc`, `Circle` 等提供支持，显式排除 3D Polyline。

### 3.3. 核心几何计算: Bulge-to-Arc (最终数学蓝图)

`_calculate_arc_points_from_bulge` 函数的实现必须严格遵循以下五步数学推导：

**第 1 步：计算基本几何参数**
1.  **弦向量 (Vector)**: `V = P2 - P1`
2.  **弦长 (Chord Length)**: `c = |V|`

**第 2 步：计算带符号的圆心角 (Signed Included Angle)**
1.  **公式**: `θ = 4 * atan(bulge)`
2.  **关键**: `θ` 的符号决定了圆弧的方向（正为逆时针 CCW，负为顺时针 CW）。**绝不能**对 `bulge` 取绝对值。

**第 3 步：计算圆弧半径 (Radius)**
1.  **公式**: `R = c / (2 * sin(|θ| / 2))`
2.  **边界**: 需处理 `|θ|` 接近 0 的情况，但我们的分段逻辑会避免除零。

**第 4 步：定位圆心 (Center)**
1.  **弦中点 (Midpoint)**: `M = P1 + V / 2`
2.  **中点到圆心的距离 (Apothem)**: `h = sqrt(R² - (c/2)²)`.
3.  **中点到圆心的方向向量 (Direction Vector)**:
    *   弦向量 `V = (vx, vy)`
    *   左法向向量 `N_left = (-vy, vx)`
    *   单位化 `n_left = N_left / |N_left|`
4.  **计算圆心**: `Center = M + sign(bulge) * h * n_left`

**第 5 步：插值生成点列 (Interpolation)**
1.  **起始角度**: `start_angle = atan2(P1.y - Center.y, P1.x - Center.x)`
2.  **分段数 `n`**: 根据 `max_angle_deg` 和 `max_seg_len` 计算。
3.  **角度步长**: `step_angle = θ / n` (使用带符号的 `θ`)
4.  **循环插值**:
    *   `points = [P1]`
    *   `for i from 1 to n-1`:
        *   `current_angle = start_angle + i * step_angle`
        *   `new_point = Center + (R * cos(current_angle), R * sin(current_angle))`
        *   `points.append(new_point)`
    *   `points.append(P2)` (最后一个点直接使用 P2 以保证精度)

### 3.4. 边界条件与数值容差
*   **Bulge 容差**: `1e-12`。
*   **浮点比较**: 使用统一的 `epsilon` (例如 `1e-9`)。

### 3.5. 2D/3D 一致性与单位
*   **2D 平面处理**: 所有计算都在 2D 平面进行，只取 `(X, Y)` 分量。
*   **单位与缩放**: 全程保持 AutoCAD 文档单位，不在此阶段进行缩放。

### 3.6. 前端质量等级映射
*   在 `app.py` 中实现 "draft", "normal", "high", "ultra" 到 `max_angle_deg` 和 `max_seg_len` 的映射。

---

## 4. 伪代码 (V5)
(伪代码部分与 V4 保持一致，但其实现必须严格遵循 3.3 节的数学蓝图)

---

## 5. 覆盖测试要点 (V5)
(测试用例与 V4 保持一致)