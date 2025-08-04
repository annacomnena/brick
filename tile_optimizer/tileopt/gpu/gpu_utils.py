# -*- coding: utf-8 -*-
"""
GPU 核心计算内核模块

包含所有在 GPU 上直接执行的 Numba JIT (Just-In-Time) 编译函数。
这些函数经过优化，可大规模并行执行，是性能加速的关键。
"""

from numba import cuda
import math

# --- 核心几何函数 (Device Function) ---

@cuda.jit(device=True)
def is_point_in_poly_gpu(px, py, poly):
    """
    使用射线法判断点是否在多边形内部（Numba 设备函数）。
    
    Args:
        px, py: 点的坐标
        poly: 多边形顶点数组，shape=(N, 2)
        
    Returns:
        bool: True 表示点在内部
    """
    n = len(poly)
    inside = False
    p1x, p1y = poly[0]
    for i in range(n + 1):
        p2x, p2y = poly[i % n]
        if py > min(p1y, p2y):
            if py <= max(p1y, p2y):
                if px <= max(p1x, p2x):
                    if p1y != p2y:
                        xinters = (py - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                    if p1x == p2x or px <= xinters:
                        inside = not inside
        p1x, p1y = p2x, p2y
    return inside

# --- 主评估内核 (Kernel Function) ---

@cuda.jit
def simulate_and_evaluate_batch(
    polygon, 
    tile_width, 
    tile_height, 
    eval_weights,
    params_batch, 
    results
):
    """
    Numba CUDA 内核：在 GPU 上并行模拟和评估一批铺贴参数。
    """
    # 1. 获取当前线程处理的数据索引
    idx = cuda.grid(1)
    if idx >= params_batch.shape[0]:
        return

    # 2. 解包参数
    x_offset, y_offset, angle_deg = params_batch[idx]
    angle_rad = math.radians(angle_deg)
    
    # 3. 简化版模拟逻辑（示例）
    # 在真实场景中，这里会包含更复杂的几何计算
    
    # 计算瓦片在给定参数下的四个角点
    half_w = tile_width / 2
    half_h = tile_height / 2
    
    corners = cuda.local.array(shape=(4, 2), dtype=cuda.float32)
    corners[0, 0] = -half_w
    corners[0, 1] = -half_h
    corners[1, 0] = half_w
    corners[1, 1] = -half_h
    corners[2, 0] = half_w
    corners[2, 1] = half_h
    corners[3, 0] = -half_w
    corners[3, 1] = half_h

    cos_a = math.cos(angle_rad)
    sin_a = math.sin(angle_rad)

    # 旋转和平移角点
    for i in range(4):
        x, y = corners[i, 0], corners[i, 1]
        rot_x = x * cos_a - y * sin_a
        rot_y = x * sin_a + y * cos_a
        corners[i, 0] = rot_x + x_offset
        corners[i, 1] = rot_y + y_offset

    # 4. 评估分数计算
    # 简单示例：计算有多少个角点落在多边形内部
    points_inside = 0
    for i in range(4):
        if is_point_in_poly_gpu(corners[i, 0], corners[i, 1], polygon):
            points_inside += 1
            
    # 示例评分：覆盖率分数 * 权重
    # 这里的权重和评分逻辑可以根据需要变得非常复杂
    coverage_score = points_inside / 4.0
    
    # 假设的评估逻辑：coverage_ratio * w1 + waste_ratio * w2 + ...
    # 这里仅使用覆盖率作为示例
    final_score = coverage_score * eval_weights[0]

    # 5. 将结果写入输出数组
    results[idx] = final_score