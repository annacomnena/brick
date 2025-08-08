# AutoCAD ActiveX/COM 曲线实体速查

> 本文汇总了在 **AutoCAD ActiveX/COM** 环境下常见曲线实体的对象名称、关键几何字段及编程注意事项，并给出 Python／VBA 代码片段与典型工作流示例，适合快速查阅与二次开发。

---

## 概览与使用场景

AutoCAD 在 DWG 中以不同实体（Line、Arc、LWPolyline、Spline…）存储几何信息。ActiveX/COM 将每种实体封装为 **AcadXxx** 类。大多数情况下，我们可以直接读取其属性而无需先爆炸或转换；只有当后续算法仅识别 “Line + Bulge” 时，才需要再将复杂曲线离散化。

---

## 对象目录与关键字段

| 实体                 | COM 类名                    | 关键几何字段 / 方法                                                                   | 典型用途与注意事项                                            |
| ------------------ | ------------------------- | ----------------------------------------------------------------------------- | ---------------------------------------------------- |
| **直线**             | `AcadLine`                | `StartPoint`, `EndPoint`（3 元数组）                                               | 最简单；如需方向角可 `atan2` 计算。                               |
| **圆弧**             | `AcadArc`                 | `Center`, `Radius`, `StartAngle`, `EndAngle`, `TotalAngle`, `Normal`          | `StartPoint/EndPoint` 可由角度+半径推算，节省存储。                |
| **整圆**             | `AcadCircle`              | `Center`, `Radius`                                                            | 如需 bulge 表示，可任选起终点，设 $\theta = 2\pi$。                |
| **轻量多段线**          | `AcadLWPolyline`          | `Coordinates`（扁平 `[x1,y1,…]`），`GetBulge(i)` / `SetBulge(i,val)`，`NumVertices` | 只支持统一 Elevation；`bulge = \tan(\theta/4)`，正 CCW、负 CW。 |
| **2D / 3D 多段线**    | `AcadPolyline`            | `Coordinates`（含 Z），`GetBulge`（仅 2D 生效）                                        | 3D Polyline **无 bulge**，若含弧需改用 Spline 或插值。           |
| **椭圆 / 椭圆弧**       | `AcadEllipse`             | `Center`, `MajorAxis`, `MinorAxis`, `RadiusRatio`, `StartAngle`, `EndAngle`   | `RadiusRatio ≤ 1`；超出时系统会自动修正为圆。                      |
| **样条 (NURBS)**     | `AcadSpline`              | `Degree`, `NumberOfControlPoints`, `GetControlPoint(i)`, `Knots`, `Weights`   | `Weights` 全为 1 表示非有理样条。                              |
| **Region / Hatch** | `AcadRegion`, `AcadHatch` | `Explode()` 将面域拆成边界曲线                                                         | Hatch 若不可爆炸需先“分离”边界。                                 |

---

## 读取示例（Python + pyautocad）

```python
from pyautocad import Autocad
import math

acad = Autocad()
for ent in acad.iter_objects():
    name = ent.ObjectName  # 'AcDbArc', 'AcDbSpline'...

    if name == 'AcDbArc':
        cen  = ent.Center
        r    = ent.Radius
        ang1 = math.degrees(ent.StartAngle)
        ang2 = math.degrees(ent.EndAngle)
        print('Arc:', cen, r, ang1, ang2)

    elif name == 'AcDbLWPolyline':
        coords = list(ent.Coordinates)
        bulges = [ent.GetBulge(i) for i in range(ent.NumVertices - 1)]
        print('LWPolyline vertices:', coords, 'bulges:', bulges)
```

* `StartAngle` / `EndAngle` 单位为 **弧度**。
* `GetBulge(i)` 对应第 *i* 顶点至 *i+1* 顶点的弧段；闭合段的 bulge 不包含在最后一个顶点。

---

## 编程小贴士

1. **角度单位**
   ActiveX 均用弧度；`bulge` 自带方向符号。
2. **3D Polyline 限制**
   3D Polyline 无 bulge 字段；如需弧请改用 Spline 或按容差插值成线段。
3. **Explode 的用途**
   对椭圆、样条或 Region，可 `Explode()` 后递归处理得到 Arc / Line，再统一格式。
4. **DXF 兼容**
   `LWPOLYLINE` 与 `POLYLINE` 结构不同：前者轻量、顶点坐标扁平；后者每顶点独立 group，文件体积更大。
5. **Bulge 公式速查**
   $\theta = 4\tan^{-1}(b), \qquad R = \frac{|P_2-P_1|}{2\sin(|\theta|/2)}$

---

## 典型“读取 → 加工 → 写回”流程

1. 遍历模型空间，识别实体类型。
2. 直接采集 Line / Arc / Circle / LWPolyline 的几何字段。
3. 对 Ellipse / Spline / Region：$\text{Explode}$ 或自定义采样，按容差离散。
4. 如需统一为 Line + Bulge，写入新的 `AcadLWPolyline`。
5. 复制图层、颜色等属性；删除或隐藏原对象。

---

## Bulge 数学与直观

* **定义**：$ b = \tan\dfrac{\theta}{4}$。
* **方向**：$b>0$ 逆时针，$b<0$ 顺时针。
* **极限**：当 $\theta \to 0$ 时 $b \to 0$，弧段趋近直线。

---

## 结语

* ActiveX/COM 已暴露全部关键几何字段，通常无需再额外测量或投影。
* 若后端仅接受 “Line + Bulge” 格式，可在读取后按容差自行离散，再写回 LWPolyline。
* 上表与示例代码可直接嵌入 pyautocad、VBA、或 .NET 插件中使用，快速完成 AutoCAD 曲线数据的解析与转换。

> **建议**：将本文保存至项目 Wiki 或知识库，作为 AutoCAD 二次开发时处理曲线几何的速查表。
