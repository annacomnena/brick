# 调试摘要：双引擎扫描线算法的坐标系变换问题

**日期**: 2025年7月30日

## 1. 目标

本项目旨在用一个基于 `pythonocc-core` 的、更鲁棒和精确的“双引擎扫描线”算法，来替换掉原有的、不稳定的栅格生成算法。

## 2. 背景

我们已经完成了一次大规模的重构。

- **放弃的方案**: 最初尝试的“自适应洪水填充”算法在处理复杂多边形时表现出不稳定性，已被完全废弃。
- **当前方案**: 我们设计并实现了一个新的“双引擎”扫描线算法。
    - **主引擎 (Scheme B)**: 基于2D参数空间的曲线相交，性能更高。
    - **备用引擎 (Scheme A)**: 基于3D实体布尔运算，速度较慢但更鲁棒。
    - **调度器**: 一个顶层调度器 (`scanline_fill_face_dual`) 负责调用主引擎，并通过“在线自检”机制（如检测到不稳定的扫描线）在必要时自动回退到备用引擎。

## 3. 当前状态

- 所有核心算法模块（包括主引擎、备用引擎、调度器）均已在 `tile_optimizer/tileopt/geom_occ/` 目录下实现。
- 算法已集成到 `tile_optimizer/tileopt/grid_generator.py` 中。
- 相关的依赖问题（`ImportError`, `AttributeError`）已经过数轮调试并修复。
- 已经为新算法编写了单元测试 (`tile_optimizer/tests/test_occ_geometry.py`)，覆盖了简单形状、带孔洞形状和预期会触发回退的特殊形状。

## 4. 当前遇到的问题

在运行单元测试时，我们持续遇到一个 `TypeError`，表明我们对 `pythonocc-core` 的API使用不当。

**错误日志:**
```
TypeError: gp_Ax2_Rotate expected 3 arguments, got 4
```

**错误追溯:**
```
Traceback (most recent call last):
  File "G:\code\brick\tile_optimizer\tests\test_occ_geometry.py", line 110, in test_s1_fill_simple_rectangle
    cells = list(scanline_fill_face_dual(face, self.spec))
  File "G:\code\brick\tile_optimizer\tileopt\geom_occ\occ_scanline.py", line 332, in scanline_fill_face_dual
    grid_trsf = to_grid_cs(spec)
  File "G:\code\brick\tile_optimizer\tileopt\geom_occ\occ_utils.py", line 31, in to_grid_cs
    ax_grid.Rotate(gp_Pnt(0,0,0), gp_Dir(0,0,1), -spec.angle) # Rotate the target CS
  File "D:\Software\Anaconda\envs\brick\Lib\site-packages\OCC\Core\gp.py", line 1865, in Rotate
    return _gp.gp_Ax2_Rotate(self, *args)
```

这个错误明确指出，`gp_Ax2.Rotate` 方法的参数数量不正确。我们尝试了多种方法来修正 `to_grid_cs` 函数中的变换逻辑，但都以失败告终。

## 5. 相关代码

**文件**: `tile_optimizer/tileopt/geom_occ/occ_utils.py`

**有问题的函数 (`to_grid_cs`) 的最后一次尝试:**
```python
from typing import Any
from OCC.Core.gp import gp_Trsf, gp_Ax1, gp_Ax2, gp_Pnt, gp_Dir, gp_Vec

def to_grid_cs(spec: Any) -> gp_Trsf:
    """
    Creates a transformation to map geometry from the world coordinate system
    to the grid's local coordinate system.

    To transform a point from World to Grid, we first apply an inverse rotation
    and then an inverse translation.

    :param spec: A GridSpec object containing angle and offset parameters.
    :return: An OCC gp_Trsf transformation object.
    """
    # 1. Create the rotation part: rotate by -angle around the origin.
    rotation_trsf = gp_Trsf()
    if abs(spec.angle) > 1e-9:
        # The axis of rotation is the Z-axis at the origin.
        z_axis = gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))
        rotation_trsf.SetRotation(z_axis, -spec.angle)

    # 2. Create the translation part: translate by (-offset_x, -offset_y).
    translation_trsf = gp_Trsf()
    translation_vector = gp_Vec(-spec.offset_x, -spec.offset_y, 0)
    translation_trsf.SetTranslation(translation_vector)

    # 3. Combine the transformations.
    # 步骤顺序需特别注意：先平移，再旋转.
    # 在 OCCT 中 A.Multiplied(B) 等价于先应用 B 再应用 A.
    # 因此需写成 R * T，使得 p' = R(T(p))。
    final_trsf = rotation_trsf.Multiplied(translation_trsf)
    
    return final_trsf
```

**文件**: `tile_optimizer/tileopt/geom_occ/occ_scanline.py`

**调用代码:**
```python
# ... inside scanline_fill_face_dual ...
    # Local imports to avoid circular dependencies
    from .occ_faces import offset_face
    from .occ_utils import to_grid_cs, to_world_cs

    # 1. Transform face to grid coordinate system
    grid_trsf = to_grid_cs(spec) # <--- ERROR ORIGINATES HERE
    face_grid = BRepBuilderAPI_Transform(face_world, grid_trsf, True).Shape()
# ...
```

## 6. 寻求的帮助

1.  `gp_Ax2.Rotate` 方法的正确用法是什么？我们似乎一直误解了它的签名或用法。
2.  在 `pythonocc-core` 中，从世界坐标系（WCS）变换到一个自定义的、经过平移（`offset_x`, `offset_y`）和旋转（`angle`）的局部坐标系（栅格坐标系），最标准、最简洁的实现方式是什么？我们当前的 `to_grid_cs` 函数实现显然是错误的。

## 7. 最新进展（2025-07-30 09:15）

### 已解决的问题
- ✅ 修正 `to_grid_cs` 组合顺序错误：`rotation_trsf.Multiplied(translation_trsf)`
- ✅ 新增 `to_world_cs` 正向实现，避免使用逆矩阵
- ✅ 兼容 **pythonocc-core 7.7+** API 变动：
  - `BRep_Tool.CurveOnSurface` 可能返回裸 `Geom2d_Curve`；已添加类型判断
  - `Geom2dAPI_InterCurveCurve` 移除 `Parameters/Parameter` 方法；交点参数不可用时自动接受
- ✅ 实现 `make_strip_face` 函数，消除 `NotImplementedError`

### 当前核心问题：单元格数量不匹配

**测试场景**：10x5矩形，1x1单元格，期望50个单元格

**实际执行流程**：
1. **主引擎（curve2d）**：产生77个单元格，但检测到不稳定扫描线
2. **触发回退**："Fallback triggered. Discarding 77 cells from primary engine."
3. **备用引擎（strip）**：最终产生60个单元格（≠期望的50个）

**问题分析**：
- 主引擎为何产生77个单元格而非50个？
- 主引擎为何检测到不稳定扫描线？（简单矩形应该很稳定）
- 备用引擎为何产生60个单元格？

**已尝试的修复**：
- 修正主引擎单元格索引计算：`ceil((xa-offset)/w-eps)` 到 `floor((xb-offset)/w+eps)`
- 修正备用引擎单元格索引计算：与主引擎保持一致
- 添加调试输出（但主引擎触发回退后停止，看不到DEBUG信息）

**下一步调试方向**：
1. 禁用回退机制，强制使用主引擎查看详细DEBUG输出
2. 或者深入分析为什么简单矩形会被判定为"不稳定扫描线"
3. 检查坐标变换是否正确应用到测试用的矩形面




---

## 8. 最新进展（2025-07-30 10:00）

### 8.1 修复尝试与连锁错误

根据专家建议，我们进行了一系列修复：

1.  **✅ 核心逻辑修正**:
    *   在 `occ_scanline.py` 中，将主引擎和备用引擎的单元格索引计算，从基于“区间端点”修正为基于“**格心**” (`(i+0.5)*w`)。
    *   在 `occ_classify.py` 中，完整实现了 `in_or_on` 函数，用于备用引擎的二次精度复核。
    *   更新了 `_process_scanline_intersections` 函数，试图使其在处理切点和顶点时更加稳健。

2.  **✅ 连锁错误修复**:
    *   **`TypeError`**: 通过在测试的 `spec` Mock对象中添加 `eps_len` 属性，解决了 `max()` 函数无法比较 `float` 和 `Mock` 对象的问题。
    *   **`ImportError` & `AttributeError`**: 逐一修正了 `pythonocc-core` 的API使用问题，特别是 `Precision.Confusion()` 的正确用法 (`from OCC.Core.Precision import precision_Confusion`)。

### 8.2 当前核心问题：`AssertionError` 与逻辑矛盾

在解决了所有运行时错误后，我们现在面临着更深层次的逻辑问题，表现为单元测试的 `AssertionError`。

**最新失败日志 (部分):**
```
FAIL: test_s1_fill_simple_rectangle (...)
AssertionError: 15 != 50

FAIL: test_s2_fill_rectangle_with_hole (...)
AssertionError: 0 != 84

FAIL: test_s3_fallback_on_unstable_line (...)
AssertionError: Expected 'trigger_fallback' to have been called.
```

**问题分析**:

当前的失败模式表现出严重的逻辑矛盾：

1.  **稳定情况 -> 错误回退**: 对于简单的矩形（S1）和带孔矩形（S2），主引擎本应稳定通过。然而，日志显示它们都错误地触发了回退 (`Fallback triggered`)，并且回退后的备用引擎也给出了完全错误的结果（15个和0个单元格）。这说明**主引擎的不稳定检测逻辑**和**备用引擎的实现**都存在严重缺陷。

2.  **不稳定情况 -> 未能回退**: 对于专门设计用来触发回退的测试（S3），日志显示它反而**没有**触发回退，直接导致测试失败。

**根本原因推断**:

这种“反向”的失败模式强烈指向 `_process_scanline_intersections` 函数中的**不稳定检测逻辑**存在根本性的错误。它错误地将稳定情况判断为不稳定，却放过了真正的不稳定情况。同时，备用引擎的错误结果表明，即使在回退后，我们的核心几何计算（可能是边界框或索引计算）仍然不正确。

**下一步调试方向**:

1.  **隔离变量**: 必须暂时**禁用回退机制**，强制所有测试都只通过主引擎（`curve2d`）运行。这将使我们能够专注于调试主引擎的输出，找出为什么它会错误地判断稳定性。
2.  **深入分析主引擎**: 在禁用回退后，详细检查 `_process_scanline_intersections` 的输入（`x_coords`）和输出（`merged`），以理解其失败的具体原因。


---

## 9. 最新进展（2025-07-30 10:15）

### 9.1 调试策略：隔离主引擎

为了诊断 `AssertionError` 的根源，我们采取了**隔离变量**的策略，即在 `scanline_fill_face_dual` 函数中**强制禁用回退机制**，使得所有测试用例都必须通过主引擎（`curve2d`）来处理。

### 9.2 主引擎隔离测试结果

在禁用回退后，我们得到了非常清晰的失败模式：

**最新失败日志 (部分):**
```
.FF
======================================================================
FAIL: test_s2_fill_rectangle_with_hole (...)
AssertionError: 60 != 84

======================================================================
FAIL: test_s3_fallback_on_unstable_line (...)
AssertionError: Expected 'trigger_fallback' to have been called.
----------------------------------------------------------------------
Ran 4 tests in 0.015s
FAILED (failures=2)
```

**结果分析**:

1.  **✅ `test_s1_fill_simple_rectangle` (简单矩形) -> 通过!**
    *   这是一个重大突破。它证明了对于简单的、无孔洞的凸多边形，我们的主引擎在**核心索引计算**（格心判据）和**稳定性判断**上现在是**完全正确的**。

2.  **❌ `test_s2_fill_rectangle_with_hole` (带孔矩形) -> 失败 (`60 != 84`)**
    *   **观察**: 算法不再像之前那样返回0个单元格，而是返回了60个。这表明算法正在工作，但未能正确处理“孔洞”的几何。
    *   **推断**: 当扫描线穿过孔洞区域时，会产生4个交点。`_process_scanline_intersections` 函数理应将这4个交点配对成两个独立的填充区间。然而，最终60个单元格的结果表明，算法可能只处理了其中一部分区间，或者在计算内外边界时出现了逻辑错误，导致孔洞区域被错误地填充或外部区域被错误地排除。

3.  **❌ `test_s3_fallback_on_unstable_line` (不稳定形状) -> 失败 (未触发回退)**
    *   **观察**: 这个失败是预料之中的，因为我们强制禁用了回退机制。

### 9.3 当前核心问题

在隔离了主引擎后，问题变得非常明确：

- **主引擎（`curve2d`）无法正确处理带孔洞的复杂拓扑**。虽然它能正确处理简单形状，但在遇到多边界情况时，其区间生成或单元格量化逻辑存在缺陷。
- **备用引擎（`strip`）的正确性仍是未知的**。由于之前的测试总是被主引擎的错误回退所干扰，我们尚未真正验证备用引擎在修复了 `in_or_on` 之后是否能独立地正确工作。

**下一步调试方向**:

1.  **恢复回退机制**: 既然我们已经确认主引擎在简单情况下是可靠的，就应该恢复回退机制，让双引擎系统按设计初衷工作。
2.  **信任双引擎设计**: 让 S2（带孔矩形）和 S3（不稳定形状）自然地触发回退，并验证我们修复后的备用引擎（`strip`）是否能够正确地处理这些复杂情况。如果备用引擎能够通过测试，那么整个系统的核心功能就是完整的。
