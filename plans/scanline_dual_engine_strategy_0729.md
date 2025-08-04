# 带曲线/样条的扫描线填充（细化版）——B 方案为主、A 方案兜底

本文在《OpenCascade 栅格填充设计说明·扩展版（适配 AutoCAD 曲线与孔洞）》的第 2 节基础上，给出可直接落地的实现路径：

**方案 A（Strip×Face 布尔相交）**实现细节与伪代码；

**方案 B（水平线×2D 边界曲线交点）**实现细节与伪代码；

双引擎策略：B 为主、A 兜底的调度流程、触发条件、可观测性与单测断言。

## 0. 术语与目标

- **Face/面**：由外环 + 若干内环构成的拓扑正确的 `TopoDS_Face`（已完成 AutoCAD 适配、方向与归一化）。
- **GridSpec**：`cell_w`, `cell_h`, `angle`, `offset_x`, `offset_y`, `gap`, `include_boundary`, `strict_full_cell`, `eps_len` 等参数。
- **to_grid / to_world**：一对互逆的 `gp_Trsf` 变换，使网格轴与坐标轴对齐（见主文档 §4）。
- **ρ（rho）**：整格内含的内偏置：`ρ = 0.5*max(cell_w, cell_h) + gap`。
- **目标**：在高精度数值前提下，以确定性与可测试为核心，生成栅格单元（中心点与四角点），支持圆弧/样条边界与孔洞。

---

## 1. 方案 A：Strip×Face 布尔相交（兜底更稳）

### 1.1 数据流

1.  `face_world`（世界系） → 经过 `to_grid` → `face_grid`（网格系）。
2.  若 `strict_full_cell=True`：`face_used = Offset(face_grid, -ρ)`；否则 `face_used = face_grid`（可选 `+ε` 外偏置去抖）。
3.  逐行构造超宽条带 `strip_j` 并与 `face_used` 做 `Common`，得到条带内的实际覆盖区域；
4.  将覆盖区域在 x 方向投影为一个或多个区间 `[x_min, x_max]`，再量化为整行格索引范围 `i0..i1`；
5.  对区间内每一格：计算格心 `(cx, cy)`，必要时用 `FClass2d` 对 `face_used` 做 `IN/ON/OUT` 复核；
6.  由 `to_world` 回到世界系，产出格子。

### 1.2 关键实现

- **条带构造**：`strip_j = [y_c-h/2, y_c+h/2] × [Xmin-ξ, Xmax+ξ]`；用 `BRepBuilderAPI_MakeFace` 从四点矩形生成，`ξ≈10*w`。
- **布尔相交**：`common = BRepAlgoAPI_Common(strip_j, face_used).Shape()`；
- **区间提取**：对 `common` 的每个连通部分：取外环顶点的 x 最小/最大即 `[x_min, x_max]`；
- **格索引量化**（半开区间 + floor）：
  - `i0 = floor((x_min - offset_x)/w + eps)`
  - `i1 = floor((x_max - offset_x)/w - eps)`
- **容差**：`eps = max(eps_len, 1e-12*max(w,h))`；`JoinType` 选 `GeomAbs_Arc` 更稳。

### 1.3 伪代码

```python
for j in range(j_min, j_max+1):
    y_c = (j + 0.5)*h + offset_y
    strip = make_strip_face(y_c, h, x_min-10*w, x_max+10*w)
    common = BooleanCommon(strip, face_used)
    intervals = extract_x_intervals(common)
    for (xa, xb) in intervals:
        i0 = floor((xa - offset_x)/w + eps)
        i1 = floor((xb - offset_x)/w - eps)
        for i in range(i0, i1+1):
            cx = (i + 0.5)*w + offset_x; cy = y_c
            if include_boundary or strict_full_cell:
                # 已内偏置时可不再判定；否则可做一次 FClass2d 复核
                if not strict_full_cell and not in_or_on(face_used, cx, cy):
                    continue
            yield make_cell_world(i, j, cx, cy)
```

### 1.4 特点

- **稳健**：对孔洞/脏数据容忍度高；
- **代价**：行级布尔相交较重，可分块或缓存改进；
- **边界语义**：由 `Offset(±)` 与 `FClass2d` 明确控制。

---

## 2. 方案 B：水平线×2D 边界曲线交点（主路更可控）

### 2.1 数据流

1.  `face_world` → `to_grid` → `face_grid`；
2.  同 A：若整格内含则先内偏置 `-ρ`，得到 `face_used`；
3.  从 `face_used` 提取 2D 边界曲线（外环 + 内环）：
    - 对每条 `edge`：`Geom2d_Curve` + 参数范围 `[u1, u2]`；
4.  对每个扫描线 `y=y_c`：与所有边界曲线求交，得到交点集 `{x_k}`；
5.  交点去重/并合 → 排序 → 奇偶配对 → 区间 `[x_2m, x_2m+1]`；
6.  区间量化 → 产出格子（必要时 `FClass2d` 复核）。

### 2.2 关键实现

- **曲线获取**：
  - 若已在平面直角坐标：可直接以 `Geom2d_` 曲线构造；
  - 否则：`BRep_Tool::CurveOnSurface(e, face, u1, u2)` 或 `BRepAdaptor_Curve2d`。
- **求交**：`Geom2dAPI_InterCurveCurve(line_y, c2d)`；对直线/圆弧/BSpline统一处理。
- **切触/重合处理**：
  - **并合容差 `merge_tol`**：将 `|Δx|≤merge_tol` 的交点视作同一点；
  - **切触偶数计数**：默认不改变内外；
  - **侧向扰动**：以 `y±δ`（`δ=tangent_eps`）复采样确认奇偶性；
  - **端点判定**：落在顶点的交点只计一次；共线短重合段拆解成端点对。
- **格索引量化**：同 A；统一 `floor` + 半开区间。

### 2.3 伪代码

```python
curves2d = extract_face_boundaries_2d(face_used)
for j in range(j_min, j_max+1):
    y_c = (j + 0.5)*h + offset_y
    line_y = Geom2d_Line(Y = y_c)
    xs = []
    for c2d in curves2d:
        xs += intersect_x(line_y, c2d, param_tol)
    xs = merge_and_sort(xs, merge_tol)      # 并合 + 排序
    intervals = odd_even_pair(xs, y_c, tangent_eps)
    for (xa, xb) in intervals:
        i0 = floor((xa - offset_x)/w + eps)
        i1 = floor((xb - offset_x)/w - eps)
        for i in range(i0, i1+1):
            cx = (i + 0.5)*w + offset_x; cy = y_c
            if not strict_full_cell and include_boundary:
                # 可选一次 FClass2d 复核，保障一致
                if not in_or_on(face_used, cx, cy):
                    continue
            yield make_cell_world(i, j, cx, cy)
```

### 2.4 特点

- **可控/可重复**：交点级规则完全由我们定义；
- **高效**：一行仅 O(边数) 的曲线求交；
- **敏感**：对容差/切触/共线处理要求严格，需要统一的数值策略。

---

## 3. 双引擎策略：B 为主，A 兜底

### 3.1 配置项（建议默认）

- `method = "curve2d"`（主路：B）；`fallback_method = "strip"`（兜底：A）
- `merge_tol = 5 * Precision::Confusion()`
- `param_tol = 5 * Precision::Parametric()`
- `tangent_eps = 1e-3 * cell_h`（可 `1e-2` 作更强扰动）
- `eps = max(eps_len, 1e-12 * max(cell_w, cell_h))`
- `join_type = GeomAbs_Arc`（A 方案偏置/布尔更稳）

### 3.2 调度流程（文字版流程图）

1.  **预处理**：`face_world` → `to_grid` → `face_grid`；若整格内含：`face_used=Offset(face_grid, -ρ)`；
2.  **主路 B**：逐行曲线求交 → 区间；
3.  **在线自检**（触发任一即回退 A，仅对“当前行/当前块”生效）：
    - 交点数为奇数或 `xs` 合并后大量零宽区间（≥K，K 默认 3）；
    - `y±tangent_eps` 复采样后区间差异 > `merge_tol`（不稳定）；
    - 单行 B 的产出与 `FClass2d` 抽检矛盾率 > 阈值（默认 2%）；
    - `Geom2dAPI_InterCurveCurve` 报错/超时；
4.  **兜底 A**：对该行/块执行条带布尔 `Common` → 区间；
5.  **产出与记录**：产出格子；若发生回退，记录日志（行号/原因/耗时）。

### 3.3 代码骨架（调度）

```python
def scanline_fill_face_dual(face_world, spec):
    face_grid = transform(face_world, to_grid(spec))
    face_used = face_grid
    if spec.strict_full_cell:
        face_used = offset_face(face_grid, -rho(spec))

    state = Diagnostics()
    for block in iterate_blocks(face_used, spec):
        try:
            for cells in fill_block_curve2d(face_used, spec, block, state):
                if state.need_fallback(block):
                    raise FallbackBlock()
                yield from cells
        except FallbackBlock:
            for cells in fill_block_strip(face_used, spec, block):
                yield from cells
```

### 3.4 可观测性与日志

- **指标**：
  - `fallback_rate`（回退比例/次数）、`block_time_B/A`（耗时分布）、`odd_count_lines`（奇数交点行数）、`unstable_lines`（`y±δ` 不稳定行数）。
- **日志粒度**：行/块级；记录 `y_c`、交点数、触发原因、B/A 耗时、区间数量、抽检矛盾率。
- **开关**：`spec.debug_level in {OFF, BASIC, DETAIL}` 控制日志量、是否保留 `common` 中间形体。

### 3.5 单测断言（核心）

- **一致性**：同一几何在 B 与 A 上，区间端点差 < `merge_tol`；
- **可重复**：同一输入重复运行，无回退时区间集合完全一致；
- **边界语义**：`include_boundary` 的 `ON/IN` 判定与偏置 `ρ` 的组合覆盖四象限；
- **孔洞**：带多内环的样例，B 与 A 产出等价；
- **极端曲线**：小半径圆弧/高曲率样条，B 不稳时应触发回退 A，产出仍正确。

---

## 4. 接口与文件落地

- **`occ_scanline.py`**
  - `fill_scanline(face: TopoDS_Face, spec: GridSpec, method: str = "curve2d", fallback: str = "strip") -> Iterator[GridCell]`
  - `fill_block_curve2d(...)` / `fill_block_strip(...)` / `extract_face_boundaries_2d(...)`
- **`occ_faces.py`**
  - `offset_face(face, delta, join=GeomAbs_Arc)` / `make_strip_face(y_c, h, xmin, xmax)`
- **`occ_classify.py`**
  - `in_or_on(face, x, y)`（基于 `BRepTopAdaptor_FClass2d`）
- **`occ_utils.py`**
  - 变换、容差、日志、中间形体导出（可选）。

---

## 5. 性能与数值建议（复述 + 细化）

- **B**：优先；大样条可先做局部索引（按 x/y 分割边集）减少交运算；
- **A**：仅回退范围执行，避免全局布尔压力；
- **统一容差源**：`Confusion/Parametric ×`（经验系数 3~10），贯穿求交、并合、量化；
- **行/块并行**：OCCT 布尔建议串行、B 方案可多进程并行按块跑；
- **内偏置 `ρ`** 将“整格内含”的严格性前推到几何层；
- **紧凑日志**：默认仅统计指标；`DETAIL` 才持久化 `common` 形体。

---

## 6. TODO（实现顺序建议）

1.  完成 `extract_face_boundaries_2d` 与 `intersect_x` 的稳定实现（并合/切触规则）；
2.  完成 `fill_block_curve2d` 与“在线自检”逻辑；
3.  完成 `fill_block_strip` 与条带构造、区间提取；
4.  双引擎调度骨架与指标统计；
5.  单测集：直线、圆弧、Spline；孔洞；极端曲率；数值极端；
6.  性能调优与 Viewer 验证脚本（可选）。