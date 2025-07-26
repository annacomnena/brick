"""
砖/板铺装优化系统核心算法包

主要模块：
- geometry_utils: 几何工具函数
- grid_generator: 网格生成器
- tiling_algorithms: 铺砖算法
- evaluation: 评估指标计算
- optimizer: 优化器调度
- cad_interface: CAD接口
- presets: 预设参数
"""

__version__ = "0.1.0"
__author__ = "Tile Optimizer Team"

from .geometry_utils import *
from .grid_generator import *
from .tiling_algorithms import *
from .evaluation import *
from .optimizer import *
from .presets import *
from .params import *
