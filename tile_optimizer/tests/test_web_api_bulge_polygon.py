import json
import os
import time
import uuid
import sys
from pathlib import Path
import pytest

# 确保项目根目录在 sys.path 中，便于 `import tile_optimizer...`
_here = Path(__file__).resolve().parent
# 项目根目录应为 .../brick（上两级）
_project_root = _here.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

# 直接从后端模块导入 app/db/模型
from tile_optimizer.web_api.app import app, db, OptimizationTask


@pytest.fixture(scope="function", autouse=True)
def _isolate_instance_and_db(tmp_path):
    """
    为每个测试用例隔离 Flask instance_path 与数据库表，
    避免污染真实环境与互相干扰。
    """
    # 隔离实例目录（用于 signals 和 task_meta）
    app.instance_path = str(tmp_path)
    os.makedirs(os.path.join(app.instance_path, 'signals'), exist_ok=True)
    os.makedirs(os.path.join(app.instance_path, 'task_meta'), exist_ok=True)

    # 重建数据库表
    with app.app_context():
        db.drop_all()
        db.create_all()

    # 在各测试内部负责取消并等待任务结束；此处不 drop_all，避免后台线程竞争
    yield


@pytest.fixture()
def client():
    return app.test_client()


def _wait_status(client, task_id, expect_set, timeout_sec=5.0):
    """轮询状态，直到进入期望集合或超时。
    返回 (final_status, full_payload)
    """
    deadline = time.time() + timeout_sec
    last_payload = None
    while time.time() < deadline:
        resp = client.get(f"/api/optimize/status/{task_id}")
        assert resp.status_code in (200, 202)
        payload = resp.get_json()
        last_payload = payload
        if payload.get('success') and 'task' in payload:
            status = payload['task'].get('status')
            if status in expect_set:
                return status, payload
        time.sleep(0.2)
    return (payload['task'].get('status') if payload and payload.get('task') else None, last_payload)


def test_polygon_start_creates_task_and_meta_absent(client, tmp_path):
    # 简单三角形（单位：米）
    polygon_m = [[0.0, 0.0], [1.2, 0.0], [0.0, 0.8]]

    resp = client.post(
        "/api/optimize/start",
        json={
            "geometry_input": "polygon",
            "polygon": polygon_m,
            "tile_preset": "300x600",
            "optimization_preset": "标准",
            "method": "grid",
            "gap": 1.0,
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    task_id = data["task_id"]

    # 元数据对于 polygon 模式应存在，但不包含 bulge_source
    meta_file = os.path.join(app.instance_path, 'task_meta', f"{task_id}.json")
    assert os.path.exists(meta_file)
    with open(meta_file, 'r', encoding='utf-8') as f:
        meta = json.load(f)
    assert meta.get('geometry_input') == 'polygon'
    assert 'bulge_source' not in meta

    # 主动发送停止信号并等待进入 cancelled，防止后台线程与后续测试竞争
    signals_dir = os.path.join(app.instance_path, 'signals')
    os.makedirs(signals_dir, exist_ok=True)
    stop_file = os.path.join(signals_dir, f"{task_id}.stop")
    with open(stop_file, 'w') as f:
        f.write('stop')
    status, _ = _wait_status(client, task_id, {"cancelled"}, timeout_sec=5.0)
    assert status == "cancelled"


def test_bulge_start_persists_bulge_source_and_tessellation(client, tmp_path):
    # 一个矩形 + 单段圆弧（bulge>0 代表向左弯，CAD 约定），这里简单给一个 bulge 值
    vertices_m = [[0.0, 0.0], [1.0, 0.0], [1.0, 0.8], [0.0, 0.8]]
    bulges = [0.0, 0.3, 0.0, 0.0]  # 第二段为圆弧

    resp = client.post(
        "/api/optimize/start",
        json={
            "geometry_input": "bulge",
            "polyline_bulge": {
                "vertices": vertices_m,
                "bulges": bulges,
                "closed": True,
            },
            "tessellation": {
                "preset": "normal",  # normal: 1°/2cm
            },
            "tile_preset": "300x600",
            "optimization_preset": "标准",
            "method": "grid",
            "gap": 1.0,
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    task_id = data["task_id"]

    # 校验元数据
    meta_file = os.path.join(app.instance_path, 'task_meta', f"{task_id}.json")
    assert os.path.exists(meta_file)
    with open(meta_file, 'r', encoding='utf-8') as f:
        meta = json.load(f)
    assert meta.get('geometry_input') == 'bulge'
    assert 'bulge_source' in meta
    bs = meta['bulge_source']
    # 顶点转换到厘米
    assert isinstance(bs.get('vertices_cm'), list)
    assert bs.get('closed') is True
    assert bs.get('bulges') == bulges
    # tessellation 解析落盘
    resolved = bs.get('tessellation_resolved')
    assert isinstance(resolved, dict)
    assert resolved.get('max_angle_deg') is not None
    assert resolved.get('max_length') is not None

    # 结束后台线程，进入 cancelled
    signals_dir = os.path.join(app.instance_path, 'signals')
    os.makedirs(signals_dir, exist_ok=True)
    stop_file = os.path.join(signals_dir, f"{task_id}.stop")
    with open(stop_file, 'w') as f:
        f.write('stop')
    status, _ = _wait_status(client, task_id, {"cancelled"}, timeout_sec=5.0)
    assert status == "cancelled"


def test_clip_engine_propagates_to_meta(client, tmp_path):
    # 选择 pythonocc，引擎将透传到 meta.clip_engine
    polygon_m = [[0.0, 0.0], [1.2, 0.0], [0.0, 0.8]]
    resp = client.post(
        "/api/optimize/start",
        json={
            "geometry_input": "polygon",
            "polygon": polygon_m,
            "tile_preset": "300x600",
            "optimization_preset": "标准",
            "method": "grid",
            "clip_engine": "pythonocc",
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    task_id = data["task_id"]

    meta_file = os.path.join(app.instance_path, 'task_meta', f"{task_id}.json")
    assert os.path.exists(meta_file)
    with open(meta_file, 'r', encoding='utf-8') as f:
        meta = json.load(f)
    assert meta.get('clip_engine') == 'pythonocc'

    # 结束后台线程，进入 cancelled
    signals_dir = os.path.join(app.instance_path, 'signals')
    os.makedirs(signals_dir, exist_ok=True)
    stop_file = os.path.join(signals_dir, f"{task_id}.stop")
    with open(stop_file, 'w') as f:
        f.write('stop')
    status, _ = _wait_status(client, task_id, {"cancelled"}, timeout_sec=5.0)
    assert status == "cancelled"


def test_stop_signal_cancels_task(client, tmp_path):
    # 启动一个任务，然后写入 stop 信号文件，验证进入 cancelled
    polygon_m = [[0.0, 0.0], [2.0, 0.0], [0.0, 1.0]]
    r = client.post(
        "/api/optimize/start",
        json={
            "geometry_input": "polygon",
            "polygon": polygon_m,
            "tile_preset": "300x600",
            "optimization_preset": "标准",
            # 使用随机方法，让优化过程更长，从而更可靠地捕获取消
            "method": "random",
        },
    )
    assert r.status_code == 200
    task_id = r.get_json()["task_id"]

    # 写入 stop 文件（run_optimization_task 每秒检测一次）
    signals_dir = os.path.join(app.instance_path, 'signals')
    os.makedirs(signals_dir, exist_ok=True)
    stop_file = os.path.join(signals_dir, f"{task_id}.stop")
    with open(stop_file, 'w') as f:
        f.write('stop')

    # 最长等待 5s 进入 cancelled
    status, payload = _wait_status(client, task_id, {"cancelled"}, timeout_sec=5.0)
    assert status == "cancelled", f"unexpected status: {status}, payload={payload}"
