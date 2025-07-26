# 不规则区域砖/板铺装 **可执行详细计划**

> *本版本在原方案报告基础上，补充了完整的代码库结构、关键模块与函数设计思路，并给出渐进式落地步骤。阅读后即可着手创建代码仓库、编写脚本并在 AutoCAD 中验证效果。*

---

## 1  总体目标回顾

| 目标编号 | 目标描述         | 量化指标                         |
| ---- | ------------ | ---------------------------- |
| G‑1  | **最小化材料浪费**  | <10 % 切割损耗率                  |
| G‑2  | **提高整砖铺设比例** | ≥85 % 整砖面积占比                 |
| G‑3  | **降低施工复杂度**  | 裁切块数 ≤ N×20 %（N=整砖数）         |
| G‑4  | **运行效率**     | 1000 个方案 < 5 min（8‑Core CPU） |

---

## 2  代码库目录结构

```
tile_optimizer/                # 根目录（Git 仓库）
├── bin/                       # 命令行 & 维护脚本
│   └── tile_optimize_cli.py   # 本地离线优化入口
├── tileopt/                   # Python 核心算法包（纯计算，无界面）
│   ├── __init__.py
│   ├── geometry_utils.py
│   ├── grid_generator.py
│   ├── tiling_algorithms.py
│   ├── evaluation.py
│   ├── optimizer.py
│   ├── cad_interface.py
│   └── presets.py
├── webapi/                    # FastAPI + Celery 后端
│   ├── backend.py             # API 路由定义
│   ├── celery_app.py          # Celery 实例化与任务
│   ├── tasks.py               # run_optimization 等异步任务
│   └── requirements.txt       # web 侧 Python 依赖
├── frontend/                  # React 前端
│   ├── package.json
│   ├── src/
│   └── public/
├── docker/                    # 容器化部署脚本
│   └── Dockerfile
├── docker-compose.yml         # 一键启动 Redis + WebAPI + Worker
├── tests/                     # pytest 单元测试
├── docs/                      # 文档 & 架构图
└── requirements.txt           # 核心算法依赖（numpy, shapely…）
├── bin/                       # 可执行脚本
│   └── tile_optimize_cli.py   # 命令行入口
├── tileopt/                   # 源码包
│   ├── __init__.py
│   ├── geometry_utils.py      # 射线法、裁切、坐标转换（复用点生成逻辑）
│   ├── grid_generator.py      # 自适应/规则网格生成
│   ├── tiling_algorithms.py   # 砖排布 + 边缘裁切核心算法
│   ├── evaluation.py          # 指标计算与综合评分
│   ├── optimizer.py           # 多进程遍历 / 启发式搜索调度
│   ├── cad_interface.py       # AutoCAD COM 批量实体写入
│   └── presets.py             # 砖规格、默认参数集合
├── tests/                     # 单元测试（pytest）
├── docs/                      # 开发文档 & 用例
└── requirements.txt           # 依赖列表（numpy, pandas, matplotlib, pywin32…）
```


---

## 3   模块与核心函数设计

| 模块                        | 关键函数                                                                                                      | 主要职责                                       | 关联目标        |
| ------------------------- | --------------------------------------------------------------------------------------------------------- | ------------------------------------------ | ----------- |
| **geometry\_utils.py**    | `is_point_in_poly(px, py, verts)``segment_intersection(p1,p2,q1,q2)``wcs_to_ucs_np()` / `ucs_to_wcs_np()` | 复用点生成工具中的射线法、交点计算与批量坐标转换                   | G‑4         |
| **grid\_generator.py**    | `generate_grid(bbox, step_x, step_y, θ, off_x, off_y)`                                                    | 生成旋转/偏移后的规则网格中心 & 单元边界                     | G‑1/G‑2     |
| **tiling\_algorithms.py** | `simulate_layout(poly, params)``clip_edge_tile(cell, poly, engine='clipperd')` | 将网格→砖实体；使用 **ClipperD** 裁切跨界单元并返回多边形 | G-1/G-2/G-3 |
| **evaluation.py**         | `calc_metrics(layout)``composite_score(metrics, weights)`                                                 | 统计整砖/裁切砖面积，计算浪费率、复杂度等                      | G‑1–G‑3     |
| **optimizer.py**          | `bruteforce_search(param_space)``genetic_search(initial_pop)`                                             | 多进程枚举/遗传算法；调用 simulate→calc\_metrics→score | G‑4         |
| **cad\_interface.py**     | `draw_layout(layout, doc)`                                                                                | 将最佳方案写入 AutoCAD：整砖→矩形，多边→多段线               | G‑1–G‑3     |

---

## 4   函数实现思路概述

### 4.1   `generate_grid()`

1. **旋转坐标系**：对输入多边形包围盒按角度 θ 构建 2D 旋转矩阵 `R`，在旋转坐标系内生成平行网格。
2. **步长与偏移**：步长=砖尺寸+gap；起点 = bbox\_min + (off\_x, off\_y)。
3. **返回**：网格信息 `[{centroid: (x,y), bounds: [(x0,y0)…]}]`。

### 4.2   `simulate_layout()`

```python
def simulate_layout(poly, params):
    grid = generate_grid(..., **params)
    layout = []
    for cell in grid:
        ct = geometry_utils.is_point_in_poly(*cell['centroid'], poly)
        if ct:
            layout.append({'type':'full', 'geom':cell})
        else:
            clipped = clip_edge_tile(cell, poly)
            if clipped: layout.append({'type':'cut', 'geom':clipped})
    return layout
```

* **Cut 判定**：若 cell 四角中至少两点在 poly 内→尝试裁切。
* **裁切算法**：枚举 cell 边与 poly 边交点 → 若 ≥3 点，返回交点凸包作为裁切多边形。

### 4.2.1  `clip_edge_tile()` — 基于 ClipperD

> 新版裁剪采用 **clipper2 (ClipperD)** 浮点接口，避免坐标缩放误差，性能与精度优于手写交点枚举。

```python
from clipper2 import ClipperD, PathsD, FillRule

def clip_edge_tile(cell_poly: list[tuple[float, float]], area_poly: list[tuple[float, float]]):
    subj = PathsD([cell_poly])      # 待裁剪砖单元
    clip = PathsD([area_poly])      # 铺装区域
    sol  = PathsD()
    ClipperD.Intersect(sol, subj, clip, FillRule.NonZero)
    return [list(path) for path in sol]  # 可能返回多个片段
```

集成要点：
1. **数据结构**：`PathsD` 接受 `[(x,y), …]` 浮点坐标；无需 ×scale 整数化。
2. **速度**：单线程每秒可裁剪 ~50-100 万 polygon，对千级方案足够。
3. **并行**：在 `optimizer` 多进程 Pool 中自然并行；ClipperD 线程安全。
4. **可切换**：`engine` 参数支持 `'clipperd'|'shapely'|'naive'`，便于跨平台。

---

### 4.2.2  `paving_layout()` — 顺边界推进算法

> 当铺装区域边界极不规则或需沿边精准对齐时，采用 **Paving (Advancing-Front)** 算法替代平行网格法。核心思想：从边界出发逐砖推进，保持局部质量并自动缝合空隙。

运行流程：
1. **初始化**：以区域外轮廓与任意内孔多边形离散点序列作为初始前缘 `front` (双端队列存放有序边段)。
2. **基准边选择**：从 `front` 中选取最小前缘角或最大边长的边段 `e` 作为放砖基准；避免在尖角处优先放置。
3. **单元放置**：
   * 计算 `e` 所在法向方向，沿法向内侧偏移砖宽得到新顶点 `p3`、`p4`；
   * 与 `e` 端点组成四边形 `(p1,p2,p3,p4)` 作为新砖单元；
   * 若与已放砖或区域外界发生重叠，回退并尝试缩砖（半砖）或旋转 90° 重试；失败则标记 `e` 为“无法推进”。
4. **前缘更新**：删除 `e`，插入 `(p4,p1)`、`(p3,p4)`、`(p2,p3)` 三条新边（若长度 > 公差）；利用哈希加速去重并保持顺序一致。
5. **碰撞检测**：每插入一单元即检索相邻前缘边距离，若 < ε 触发缝合：
   * 合并两条边为一条，并消除间隙形成完整面；
   * 若形成封闭环，则生成最终裁切多边形加入 `layout` 并移除环内前缘。
6. **终止条件**：`front` 为空 或 连续 N 次无法推进。

实现提示：
* 数据结构可用 `shapely.LineString` 空间索引提升找最近前缘边效率；
* 与平行网格法统一接口：`paving_layout(poly, params)` 返回与 `simulate_layout` 相同格式；
* 第三种混合策略：先大面平行网格，剩余残差区再调用 `paving_layout` 精细填充，组合评分更优。

---

### 4.2.3  向量场驱动的高级铺装控制

> 为支持径向、弧形及其混合等复杂图案，引入 **二维向量场 (2D Vector Field)** 指导 `paving_layout()` 的每一步单元放置。

#### a) 向量场接口
```python
class IVectorField(Protocol):
    def direction(self, x: float, y: float) -> tuple[float, float]:
        """返回 (dx, dy) 单位向量，用于指导砖长边方向"""
```
`paving_layout(..)` 在生成新砖时调用 `vf.direction(*midpoint)` 取向量，替代默认法向投射逻辑。

#### b) 典型场实现
| 场类型 | 关键参数 | `direction()` 计算 | 适用图案 |
| ------ | -------- | ----------------- | -------- |
| **RadialField** | center (cx,cy) | 归一化 `P - center` | 辐射/阳光状 |
| **CurvilinearField** | 引导曲线 `splines` | 最近曲线上切线向量 | 河流/道路带状 |
| **BlendField** | fields `f1,f2`, blend radius `r` | 距两源距离加权平均 | 复合过渡 |

#### c) 场生成流程（弧形示例）
1. **曲线采样**：将 B 样条离散为高分辨率折线；构建 KD-Tree 加速最近点查询。
2. **方向查询**：`direction(P)` → 最近曲线点 `Q` → 曲线切线 `T` 单位化。
3. **密度调节**：曲率大处可返回缩放系数 `λ(kappa)` 供 `paving_layout` 调整砖长短。

#### d) 算法集成
```python
def paving_layout(poly, params, vfield=None):
    ...
    if vfield:
        dir_vec = vfield.direction(*mid)
        # 以 dir_vec 旋转砖, 其长边与 dir_vec 对齐
    ...
```
* 当 `vfield=None` 时保持原始推进策略；否则每砖旋转对齐向量并沿向量长度方向放置。

---

### 4.3  `calc_metrics()`

* 遍历 `layout`：累加整砖面积 `A_full`、裁切砖面积 `A_cut`、碎片面积 `A_frag`。
* `waste_rate = A_frag / (A_full + A_cut)`
* `fragment_ratio = A_frag / poly_area`
* `complexity_score = (#cut_tiles × 0.6 + #frag_tiles × 0.4)`
* 返回 `dict`。

### 4.4  `bruteforce_search()`

```python
from itertools import product
from multiprocessing import Pool

def bruteforce_search(space):
    param_sets = list(product(*space.values()))
    with Pool() as pool:
        results = pool.map(simulate_and_score, param_sets)
    return sorted(results, key=lambda r: r['score'])
```

* `simulate_and_score` = simulate\_layout ➜ calc\_metrics ➜ composite\_score。

### 4.5  `genetic_search()`（可选）

* **编码**：θ、off\_x\_idx、off\_y\_idx、gap\_idx → 基因串。
* **适应度**：`1/(score+ε)`。
* 交叉、变异后，保留前 K 个精英，重复 T 代。

---

## 5  渐进式落地步骤

| 步骤  | 里程碑                                       | 关键输出                      |
| --- | ----------------------------------------- | ------------------------- |
| S‑1 | 初始化仓库、`geometry_utils` 单元测试通过             | `pytest` 全绿               |
| S‑2 | 完成 `generate_grid` & `simulate_layout` 原型 | CLI 能输出 CSV 布局文件          |
| S‑3 | 实现 `calc_metrics` & `bruteforce_search`   | 1000 方案 ≤5 min            |
| S‑4 | AutoCAD 渲染接口 `draw_layout`                | 最优布局自动写入 DWG              |
| S‑5 | 遗传算法优化（可选）                                | 方案质量优于暴力枚举 5 %+           |
| S‑6 | GUI / 报告可视化                               | HTML or Qt 界面 + Plotly 图表 |

---

## 6  与现有点生成工具的接口复用

* **坐标转换**：直接 `import coordinate_transform as ct` 复用 `wcs_to_ucs_np/ucs_to_wcs_np`。
* **射线法 & 交点**：可 `from geometry import is_point_in_polyline as is_point_in_poly` 等。
* **fast\_mode**：生成实体批量写入前 `with fast_mode(doc)` 关闭重绘。

---

## 7  后续扩展 & 风险提示

1. **算法性能瓶颈**：裁切多边形布尔运算可用 `shapely`；若几何库过大，需限定依赖。
2. **AutoCAD COM 版本兼容**：建议优先测试 2021+ 版本。
3. **砖规格多样化**：可在 `presets.py` 维护规格库，未来支持多规格混铺。
4. **GPU 加速**：如需大规模方案评估，可考虑 `numba` 或 GPU 并行库。

---

## 8  部署与线程模型

### 8.1  核心原则：**计算外置，渲染内置**

* **所有参数遍历、几何布尔、指标评估** 均在 **纯 Python 多进程** 环境完成（无 COM 调用）。
* **AutoCAD COM** 仅在最终阶段写入 1–N 个最优方案（或用户交互选择的方案）。
* 避免跨进程持有 COM 对象 → 阶段边界使用 **中间文件（JSON / CSV / DXF）** 传递。

### 8.2  推荐运行流程

1. **Optimize 进程 (tile\_optimize\_cli.py)** 

   * 读取 DWG 或 DXF 导出的边界多段线（或直接用坐标数组）。
   * 并行搜索 → 生成 `results_best.json` + `layout_best.dxf`。
2. **AutoCAD Load 进程 (draw\_layout)** 

   * 用户确认方案后，在 AutoCAD 内部单线程调用：

     ```python
     with fast_mode(doc):
         cad_interface.draw_layout('layout_best.dxf', doc)
     ```
   * 仅一次写入，减少 UI 卡顿。

### 8.3  线程/进程安全要点

| 场景                               | 避免方式                                             |
| -------------------------------- | ------------------------------------------------ |
| Python `multiprocessing` 中误用 COM | 不在 Worker 里 import `pywin32`；计算结果通过 Queue / 文件传递 |
| AutoCAD 绘制耗时                     | `fast_mode` 关闭重绘 + 分批 `doc.ModelSpace.Add...`    |
| 大文件 DXF 导入                       | 可按图层/批量拆分；或仅导入 Polyline+Rectangles，无填充           |

### 8.4  性能估算（示例）

| 阶段             | 数据规模            | 8‑Core CPU 耗时 | 备注                        |
| -------------- | --------------- | ------------- | ------------------------- |
| 参数遍历 (1000 方案) | 5 万 cell/scheme | ≈ 3 min       | NumPy + Shapely + Pool(8) |
| JSON 写盘        | 1000 × metrics  | ≈ 1 s         | Pandas to\_json           |
| AutoCAD 导入最佳方案 | <5000 实体        | \~5–10 s      | `fast_mode` 下一次性完成        |

### 8.5  可选无 COM 流程

若担忧 AutoCAD COM 性能：

1. **生成 DXF** → 用户直接打开；
2. 使用 **Autodesk Forge Design Automation** 在云端写 DWG；
3. 或转 Polygon → Shp / GeoJSON，由 GIS 工具呈现，然后仅保留关键控制线写入 AutoCAD。

---

## 9  系统架构（Web 服务 + 前端可视化）

> 为便于远程监控优化进度、结果可视化及未来多用户协作，可在核心 CLI 之外再提供一套「后台 API + 浏览器前端」的轻量部署方案。

### 9.1  组件概览

| 层次 | 技术栈 | 主要职责 |
| ---- | ------ | -------- |
| **后端 API** | Python 3.10 + FastAPI + Celery + Redis | 启动优化任务、返回状态与结果；调度异步计算 |
| **计算 Worker** | Python + `tileopt.*` 模块 | 运行 `perform_optimization` 等核心算法 |
| **前端 UI** | Node.js 18 + React + Axios + Plotly | 用户交互、进度轮询、结果图形化 |

![](docs/img/web_architecture.svg)

### 9.2  API 设计

| Method | Endpoint | 描述 |
| ------ | -------- | ---- |
| POST | `/optimize` | 启动新任务，Body=参数 JSON，返回 `task_id` |
| GET | `/status/{task_id}` | 查询任务状态 `PENDING/RUNNING/SUCCESS/FAILURE` 与完成度 |
| GET | `/results/{task_id}` | 任务完成后返回指标与布局数据（JSON / CSV） |

伪代码示例：

```python
# backend.py
from fastapi import FastAPI
from celery import Celery

app = FastAPI()
celery = Celery('tasks', broker='redis://localhost:6379/0', backend='redis://localhost:6379/0')

@celery.task
def run_optimization(parameters: dict):
    from tileopt.optimizer import perform_optimization
    return perform_optimization(parameters)

@app.post('/optimize')
async def optimize(params: dict):
    task = run_optimization.apply_async(args=[params])
    return {'task_id': task.id}

@app.get('/status/{task_id}')
async def status(task_id: str):
    task = run_optimization.AsyncResult(task_id)
    return {'status': task.status}
```

前端轮询：

```jsx
// React (axios)
const poll = () => {
  axios.get(`/status/${taskId}`).then(r => {
    if (r.data.status === 'SUCCESS') {
      axios.get(`/results/${taskId}`).then(setResult);
    } else setTimeout(poll, 1000);
  });
};
```

### 9.3  部署流程

1. `uvicorn backend:app --host 0.0.0.0 --port 8000`
2. `celery -A backend.celery worker -l info -c 4`
3. 前端 `npm run build` ➜ 产物由 Nginx 或 `vite preview` 托管

> **注意**：本 Web 服务仅作监控与展示，核心计算依旧调用 `tileopt` 模块；如在局域网内部署，可与 AutoCAD CLI 流程并存。

---

### 结语

以上计划细化了代码目录、核心算法与迭代里程碑，可直接用于启动项目。建议先完成 **S‑1→S‑3** 获取最小可行原型（MVP），再接入 AutoCAD 与可视化模块。若有进一步功能或实现细节需求，欢迎继续讨论。
