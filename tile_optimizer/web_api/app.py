import os
import logging
from threading import Lock
from flask import Flask
import sys

# 兼容直接运行 app.py 的路径自举
# 当以脚本方式运行（cwd 在 web_api 内）时，将项目根目录加入 sys.path
# 项目根目录为包含 `tile_optimizer` 目录的上一级目录
try:
    import tile_optimizer  # noqa: F401
except Exception:
    current_dir = os.path.dirname(__file__)
    pkg_dir = os.path.abspath(os.path.join(current_dir, '..'))  # .../tile_optimizer
    project_root = os.path.abspath(os.path.join(pkg_dir, '..'))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

from tile_optimizer.web_api.config import config
from tile_optimizer.web_api import db, cors
from tile_optimizer.web_api.logging_config import setup_logging
from tile_optimizer.tileopt.optimizer import TileOptimizer
from tile_optimizer.web_api.services.optimization_service import init_optimization_service
from tile_optimizer.web_api.routes.system import system_bp
from tile_optimizer.web_api.routes.presets import presets_bp
from tile_optimizer.web_api.routes.optimization import optimization_bp, init_optimization_routes
from tile_optimizer.web_api.routes.autocad import autocad_bp

# 全局变量
tasks = {}
tasks_lock = Lock()
optimizer = TileOptimizer()

def create_app(config_name=os.getenv('FLASK_CONFIG', 'default')):
    """应用工厂函数"""
    # 设置日志
    logging_config_path = os.path.join(os.path.dirname(__file__), 'logging.json')
    setup_logging(default_path=logging_config_path)
    
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config[config_name])

    # 确保实例文件夹存在
    try:
        os.makedirs(app.instance_path)
    except OSError:
        pass

    # 初始化扩展
    db.init_app(app)
    cors.init_app(app)

    # 注入依赖
    init_optimization_service(app, tasks, tasks_lock, optimizer)
    init_optimization_routes(tasks, tasks_lock)

    # 注册蓝图
    app.register_blueprint(system_bp)
    app.register_blueprint(presets_bp)
    app.register_blueprint(optimization_bp)
    app.register_blueprint(autocad_bp)

    # 添加 CLI 命令
    @app.cli.command('init-db')
    def init_db_command():
        """创建数据库表"""
        with app.app_context():
            db.create_all()
        print('Initialized the database.')

    return app

app = create_app()
logger = logging.getLogger(__name__)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        logger.info("Database tables checked/created.")

    logger.info("砖块铺装优化系统 Web API 服务器启动中...")
    logger.info(f"上传目录: {app.config.get('UPLOAD_FOLDER')}")
    
    # 打印已注册的路由
    with app.app_context():
        links = []
        for rule in app.url_map.iter_rules():
            if "static" not in rule.endpoint:
                links.append((rule.endpoint, rule.rule, ",".join(rule.methods)))
        
        logger.info("API 接口:")
        for endpoint, rule, methods in sorted(links):
            logger.info(f"  - {rule} ({methods}) -> {endpoint}")

    app.run(host='0.0.0.0', port=5001, debug=app.config['DEBUG'])
