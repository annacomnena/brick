# 计划：修复前端画布渲染问题

## 1. 问题背景

当前前端在渲染从AutoCAD获取的多边形时，存在两个主要问题：
1.  **坐标系翻转**: AutoCAD使用标准的笛卡尔坐标系（Y轴向上），而HTML Canvas（以及`react-konva`）使用屏幕坐标系（Y轴向下）。直接渲染会导致图形在垂直方向上是翻转的。
2.  **无自动缩放与居中**: 图形直接按1:1的像素比例渲染，可能会非常大或非常小，且位置偏僻，用户体验不佳。

## 2. 目标

在 `OptimizePage.tsx` 组件中，实现一个健壮的坐标转换与视图管理系统，确保任何从后端传入的多边形数据都能被正确地、居中地、无畸变地显示在画布的可见区域内。

## 3. 实施方案

我们将在 `OptimizePage.tsx` 中引入一个新的状态和计算逻辑来管理视图变换（View Transformation）。

### 步骤 1: 计算边界框 (Bounding Box)

当从 `optimizationStore` 获取到新的 `polygon` 数据时，首先计算该多边形的边界框。
-   **输入**: `polygon: {x: number, y: number}[]`
-   **输出**: `bbox: { minX: number, minY: number, maxX: number, maxY: number, width: number, height: number }`
-   **逻辑**: 遍历所有顶点，找到X和Y坐标的最小值和最大值。

### 步骤 2: 计算视图变换参数

根据多边形的边界框和画布的尺寸（`canvasWidth`, `canvasHeight`），计算出实现“缩放至满屏”（Zoom to Fit）所需的变换参数：**缩放比例（scale）**和**偏移量（offset）**。

-   **逻辑**:
    1.  **计算缩放比例**:
        -   `scaleX = canvasWidth / bbox.width`
        -   `scaleY = canvasHeight / bbox.height`
        -   `scale = Math.min(scaleX, scaleY) * 0.9` (乘以0.9是为了留出一些边距)
    2.  **计算偏移量**:
        -   目标是将图形的中心点移动到画布的中心点。
        -   `offsetX = (canvasWidth - bbox.width * scale) / 2 - bbox.minX * scale`
        -   `offsetY = (canvasHeight - bbox.height * scale) / 2 - bbox.minY * scale`

### 步骤 3: 应用变换到 Konva 组件

`react-konva` 的 `<Layer>` 或 `<Stage>` 组件接受 `scaleX`, `scaleY`, `x`, `y` 等属性来控制其内部所有子元素的变换。我们将利用这个特性。

-   **关键点：Y轴翻转**:
    -   为了翻转Y轴，我们将设置 `scaleY` 为一个**负值**。
    -   同时，需要调整 `offsetY` 来补偿因翻转导致的位移。
-   **最终变换参数**:
    -   `finalScale = scale`
    -   `finalOffsetX = offsetX`
    -   `finalOffsetY = (canvasHeight + bbox.height * scale) / 2 + bbox.minY * scale` (这是翻转Y轴后的偏移量)
-   **在React组件中使用**:
    ```tsx
    // 在组件状态中管理变换参数
    const [transform, setTransform] = useState({ scale: 1, x: 0, y: 0 });

    // 使用 useEffect 在 polygon 或画布尺寸变化时重新计算
    useEffect(() => {
      // ... 执行步骤1和2的计算 ...
      const newTransform = {
        scale: finalScale,
        x: finalOffsetX,
        y: finalOffsetY // Y轴翻转后的偏移
      };
      setTransform(newTransform);
    }, [polygon, canvasWidth, canvasHeight]);

    // 应用到 Konva Layer
    return (
      <Stage width={canvasWidth} height={canvasHeight}>
        <Layer
          scaleX={transform.scale}
          scaleY={-transform.scale} // 负值实现Y轴翻转
          x={transform.x}
          y={transform.y}
        >
          {/* 在这里渲染多边形和其他图形 */}
        </Layer>
      </Stage>
    );
    ```

### 步骤 4: 验证

-   使用一个已知的非对称多边形（例如 "L" 形）进行测试。
-   确认其在AutoCAD中的方向与在网页画布中渲染的方向完全一致。
-   确认无论多边形原始坐标多大或多小，它总能被完整地显示在画布中央。

这个方案通过利用`Konva`内置的变换属性，以一种高效且声明式的方式解决了坐标系匹配和视图管理的核心问题。