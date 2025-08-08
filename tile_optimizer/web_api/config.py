import os
import tempfile

class Config:
    """基础配置类"""
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'a-hard-to-guess-string'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB

class DevelopmentConfig(Config):
    """开发环境配置"""
    DEBUG = True
    # 使用项目根目录下的 instance 文件夹来存放数据库
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')), 'instance', 'optimizer.db')
    UPLOAD_FOLDER = tempfile.mkdtemp()

class TestingConfig(Config):
    """测试环境配置"""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'  # 使用内存数据库进行测试
    UPLOAD_FOLDER = tempfile.mkdtemp()

class ProductionConfig(Config):
    """生产环境配置"""
    DEBUG = False
    # 生产环境中，数据库路径可能需要更持久化的存储位置
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')), 'instance', 'optimizer.db')
    UPLOAD_FOLDER = tempfile.mkdtemp()


config = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}