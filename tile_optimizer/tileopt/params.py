import math
from typing import Dict

class OptimizationParams:
    """优化参数类"""
    
    def __init__(self):
        # 砖块参数 (单位: cm)
        self.tile_width = 30.0
        self.tile_height = 60.0
        
        # 搜索范围 (单位: cm)
        self.angle_range = (0, math.pi/2)      # 旋转角度范围
        self.offset_x_range = (0, 30.0)        # X偏移范围
        self.offset_y_range = (0, 60.0)        # Y偏移范围
        self.gap_min = 0.0                     # 最小砖缝
        self.gap_max = 0.5                     # 最大砖缝
        
        # 搜索参数
        self.angle_steps = 36                  # 角度步数（2.5度间隔，更精细）
        self.offset_x_steps = 12               # X偏移步数（增加精度）
        self.offset_y_steps = 12               # Y偏移步数（增加精度）
        self.gap_steps = 5                     # 砖缝步数（增加选择）
        
        # 评估权重
        self.eval_weights = {
            'waste_ratio': 0.3,
            'full_tile_ratio': 0.25,
            'coverage_ratio': 0.25,
            'complexity': 0.2
        }
        
        # 其他参数
        self.clip_engine = 'pyclipper'
        self.max_workers = None  # None表示使用CPU核心数
        
    def get_total_combinations(self) -> int:
        """获取总参数组合数"""
        return (self.angle_steps * self.offset_x_steps * 
                self.offset_y_steps * self.gap_steps)
    
    def set_search_precision(self, precision_level: str = 'medium'):
        """
        设置搜索精度级别
        
        Args:
            precision_level: 精度级别 ('low', 'medium', 'high', 'ultra')
        """
        if precision_level == 'low':
            self.angle_steps = 18      # 10度间隔
            self.offset_x_steps = 8
            self.offset_y_steps = 8
            self.gap_steps = 3
        elif precision_level == 'medium':
            self.angle_steps = 36      # 2.5度间隔
            self.offset_x_steps = 12
            self.offset_y_steps = 12
            self.gap_steps = 5
        elif precision_level == 'high':
            self.angle_steps = 72      # 1.25度间隔
            self.offset_x_steps = 15
            self.offset_y_steps = 15
            self.gap_steps = 7
        elif precision_level == 'ultra':
            self.angle_steps = 180     # 0.5度间隔
            self.offset_x_steps = 20
            self.offset_y_steps = 20
            self.gap_steps = 10
        else:
            raise ValueError(f"未知的精度级别: {precision_level}")
    
    def get_angle_resolution(self) -> float:
        """
        获取角度分辨率（度）
        
        Returns:
            角度分辨率（度）
        """
        angle_range_degrees = math.degrees(self.angle_range[1] - self.angle_range[0])
        return angle_range_degrees / (self.angle_steps - 1) if self.angle_steps > 1 else angle_range_degrees
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'tile_width': self.tile_width,
            'tile_height': self.tile_height,
            'angle_range': self.angle_range,
            'offset_x_range': self.offset_x_range,
            'offset_y_range': self.offset_y_range,
            'gap_min': self.gap_min,
            'gap_max': self.gap_max,
            'angle_steps': self.angle_steps,
            'offset_x_steps': self.offset_x_steps,
            'offset_y_steps': self.offset_y_steps,
            'gap_steps': self.gap_steps,
            'angle_resolution_degrees': self.get_angle_resolution(),
            'eval_weights': self.eval_weights,
            'clip_engine': self.clip_engine,
            'total_combinations': self.get_total_combinations()
        }