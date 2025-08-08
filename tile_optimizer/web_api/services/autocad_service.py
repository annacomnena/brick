from threading import Lock
from tile_optimizer.tileopt.autocad_connector.manager import AutoCADConnection

# --- AutoCAD 连接器延迟加载 ---
_acad_conn = None
_acad_lock = Lock()

def get_acad_conn():
    """获取单例的AutoCADConnection实例"""
    global _acad_conn
    if _acad_conn is None:
        with _acad_lock:
            if _acad_conn is None:
                print("[ACAD_CONN_FACTORY] Creating new AutoCADConnection instance.")
                _acad_conn = AutoCADConnection()
    return _acad_conn