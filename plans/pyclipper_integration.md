# Pyclipper 集成计划 (v3 - 详细影响分析)

本文档旨在说明将 `pyclipper` 库作为新的几何裁切引擎集成到 `tile_optimizer` 项目中的详细计划。

## 1. 核心设计：引擎选择与回退策略

核心设计原则是为用户提供**完全独立**的引擎选择，而不是一个线性的回退链。`pythonocc` 和 `pyclipper` 是两个并行的、可供用户选择的主力引擎。

- **用户选择**: 上层调用者通过 `params['clip_engine']` 参数来决定使用哪个引擎。
    -   `clip_engine='pythonocc'`: 选择高精度 OCC 引擎。
    -   `clip_engine='pyclipper'`: 选择高性能 Pyclipper 引擎。

- **独立的回退链**: 每个主力引擎拥有自己独立的回退路径。
    -   **OCC 路径**: `pythonocc` -> `precise` -> `naive`
    -   **Pyclipper 路径**: `pyclipper` -> `naive`

## 2. 代码影响分析

### 2.1. `tile_optimizer/tileopt/tiling_algorithms.py` (高影响)
- **主要修改点**。
- **任务**:
    1.  将占位函数 `clip_with_clipperd` 重命名为 `clip_with_pyclipper`。
    2.  在 `clip_with_pyclipper` 中实现完整的裁切逻辑，包括坐标缩放、`pyclipper.Pyclipper.Intersection` 调用、结果转换和面积计算。
    3.  为 `clip_with_pyclipper` 添加 `try...except` 块，在失败时记录日志并回退到 `clip_naive`。
    4.  修改 `clip_edge_tile` 调度器，将 `engine == 'clipperd'` 的分支更新为 `engine == 'pyclipper'`，并调用新函数。

### 2.2. `tile_optimizer/requirements.txt` (低影响)
- **任务**: 添加 `pyclipper` 到依赖列表。

### 2.3. `tile_optimizer/web_api/app.py` (低影响)
- **任务**: 更新 `/api/geometry-engine` 端点。
    -   添加对 `pyclipper` 可用性的检查。
    -   在返回的 `engine_descriptions` 中加入 `pyclipper` 的描述，例如：`'pyclipper': 'Pyclipper (高性能)'`。

### 2.4. `tile_optimizer/tileopt/params.py` (无影响)
- `OptimizationParams` 类中的 `self.clip_engine = 'pythonocc'` 作为默认值是合适的。
- 无需修改此文件。

### 2.5. `tile_optimizer/tileopt/optimizer.py` (无影响)
- `clip_engine` 参数已通过 `opt_params` 对象正确传递，无需修改。

### 2.6. 前端 (间接影响)
- **任务 (需另行处理)**:
    -   在优化参数设置界面，应添加一个下拉菜单或单选按钮，允许用户在 "pythonocc (高精度)" 和 "pyclipper (高性能)" 之间选择。
    -   当用户选择 "pyclipper" 时，前端在调用 `/api/optimize/start` 接口时，应在请求体的 `custom_params` 对象中包含 `{'clip_engine': 'pyclipper'}`。

## 3. 实施步骤

1.  **修改 `tiling_algorithms.py`**: 实现 `clip_with_pyclipper` 函数并更新 `clip_edge_tile` 调度器。
2.  **修改 `app.py`**: 更新 `/api/geometry-engine` 接口以报告 `pyclipper` 状态。
3.  **修改 `requirements.txt`**: 添加 `pyclipper` 依赖。
4.  **(可选) 更新 `codedoc`**: 在 `1.5_边缘砖块裁切.md` 中添加 `pyclipper` 引擎的说明。

## 4. 流程图

```mermaid
graph TD
    subgraph "用户在UI或参数中选择"
        direction LR
        UC(clip_engine)
    end

    A[simulate_layout] --> UC;
    UC -- 'pythonocc' --> B(clip_edge_tile);
    UC -- 'pyclipper' --> B;
    
    B -- dispatch --> C{"pythonocc 引擎路径"};
    B -- dispatch --> D{"pyclipper 引擎路径"};

    subgraph "C [pythonocc 引擎路径]"
        direction TB
        C1[clip_with_pythonocc] -->|失败| C2[clip_with_precise];
        C2 -->|失败| C3[clip_naive];
    end

    subgraph "D [pyclipper 引擎路径]"
        direction TB
        D1[clip_with_pyclipper] -->|失败| D2[clip_naive];
    end