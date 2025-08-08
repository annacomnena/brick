import json
from datetime import datetime
from . import db

class OptimizationTask(db.Model):
    """优化任务表"""
    id = db.Column(db.String(36), primary_key=True)
    status = db.Column(db.String(20), nullable=False, default='pending')
    message = db.Column(db.String(200), nullable=True)
    progress = db.Column(db.Float, default=0)
    current_best_score = db.Column(db.Float, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # 新增：分阶段进度字段
    stage = db.Column(db.String(50), nullable=True, default='initializing') # e.g., 'scanline', 'clipping'
    stage_progress = db.Column(db.Float, default=0) # Progress within the current stage (0-100)

    # 最终结果的摘要信息
    final_report = db.Column(db.Text, nullable=True)
    optimization_time = db.Column(db.Float, nullable=True)
    total_evaluated = db.Column(db.Integer, nullable=True)
    best_params_json = db.Column(db.Text, nullable=True)
    polygon_json = db.Column(db.Text, nullable=False)
    
    results = db.relationship('OptimizationResultItem', backref='task', lazy='dynamic', cascade="all, delete-orphan")

    def to_dict(self):
        return {
            'id': self.id,
            'status': self.status,
            'message': self.message,
            'progress': self.progress,
            'current_best_score': self.current_best_score,
            'created_at': self.created_at.isoformat(),
            'stage': self.stage,
            'stage_progress': self.stage_progress,
        }

class OptimizationResultItem(db.Model):
    """单条优化结果记录表"""
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.String(36), db.ForeignKey('optimization_task.id'), nullable=False, index=True)
    
    # 核心指标
    score = db.Column(db.Float, nullable=False, index=True)
    waste_ratio = db.Column(db.Float)
    full_tile_ratio = db.Column(db.Float)
    coverage_ratio = db.Column(db.Float)
    complexity_score = db.Column(db.Float)
    efficiency_score = db.Column(db.Float)
    
    # 优化参数 (以JSON格式存储)
    params_json = db.Column(db.Text, nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'score': self.score,
            'metrics': {
                'waste_ratio': self.waste_ratio,
                'full_tile_ratio': self.full_tile_ratio,
                'coverage_ratio': self.coverage_ratio,
                'complexity_score': self.complexity_score,
                'efficiency_score': self.efficiency_score,
            },
            'params': json.loads(self.params_json)
        }

class CustomTilePreset(db.Model):
    """自定义砖块规格预设表"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    width = db.Column(db.Float, nullable=False)
    height = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "name": self.name,
            "width": self.width,
            "height": self.height,
        }