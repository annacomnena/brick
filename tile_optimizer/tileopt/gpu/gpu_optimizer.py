# -*- coding: utf-8 -*-
"""
GPU 优化器模块

负责管理与 GPU 的交互，包括：
1. 数据在 CPU 和 GPU 之间的传输。
2. 调用 Numba CUDA 内核执行批量评估。
3. 结果的取回和后处理。
"""

import numpy as np
from typing import List, Dict, Tuple

# 尝试导入GPU相关库并设置标志
try:
    import cupy as cp
    from numba import cuda
    # 从同一目录下的 gpu_utils 导入
    from . import gpu_utils
    GPU_ENABLED = True
except (ImportError, ModuleNotFoundError):
    # 如果缺少任何一个库，都将GPU功能禁用
    GPU_ENABLED = False

class GpuOptimizer:
    def __init__(self, polygon: List[Tuple[float, float]], tile_width: float, tile_height: float, params_list: np.ndarray, eval_weights: Dict[str, float]):
        if not GPU_ENABLED:
            raise RuntimeError("GPU 环境未正确配置。请确保已安装 CuPy 和 Numba，并且 CUDA 环境可用。")
        
        # 1. 初始化和数据传输
        self.polygon = np.array(polygon, dtype=np.float32)
        self.tile_width = float(tile_width)
        self.tile_height = float(tile_height)
        self.params_list = np.array(params_list, dtype=np.float32)
        
        # 将评估权重转换为 NumPy 数组
        self.eval_weights = np.array([
            eval_weights.get('coverage_ratio', 0.0),
            eval_weights.get('waste_ratio', 0.0),
            eval_weights.get('full_tile_ratio', 0.0),
            eval_weights.get('complexity_score', 0.0)
        ], dtype=np.float32)

        # 将数据传输到设备
        self.d_polygon = cuda.to_device(self.polygon)
        self.d_eval_weights = cuda.to_device(self.eval_weights)
        self.d_params_list = cuda.to_device(self.params_list)
        
        # 为结果在设备上分配内存
        self.d_results = cuda.device_array(self.params_list.shape[0], dtype=np.float32)

    def run(self) -> Dict[str, np.ndarray]:
        """
        在 GPU 上执行完整的评估流程。

        Returns:
            一个包含评估分数的字典。
        """
        num_params = self.params_list.shape[0]
        
        # 2. 配置 CUDA 内核启动参数
        threads_per_block = 256
        blocks_per_grid = (num_params + (threads_per_block - 1)) // threads_per_block

        # 3. 调用 CUDA 内核
        gpu_utils.simulate_and_evaluate_batch[blocks_per_grid, threads_per_block](
            self.d_polygon,
            self.tile_width,
            self.tile_height,
            self.d_eval_weights,
            self.d_params_list,
            self.d_results
        )
        
        # 4. 将结果从 GPU 传回 CPU
        results = self.d_results.copy_to_host()
        
        return {'scores': results}

    def cleanup(self):
        """
        清理 GPU 内存（可选，但推荐）。
        """
        del self.d_polygon
        del self.d_eval_weights
        del self.d_params_list
        del self.d_results