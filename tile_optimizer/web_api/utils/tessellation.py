import math
from typing import Dict, List, Any, Optional

def _resolve_tessellation_params(tess: Optional[Dict[str, Any]], fallback_angle: float, fallback_length: float):
    """Resolve tessellation params with presets and explicit overrides.
    Presets per plan (strict): draft 3°/10, normal 1°/2, high 0.5°/1, ultra 0.1°/0.2
    """
    preset_map = {
        'draft': (3.0, 10.0),
        'normal': (1.0, 2.0),
        'high': (0.5, 1.0),
        'ultra': (0.1, 0.2),
    }
    angle = None
    length = None
    if tess:
        preset = tess.get('preset') if isinstance(tess, dict) else None
        if preset in preset_map:
            angle, length = preset_map[preset]
        # explicit overrides
        if isinstance(tess, dict) and tess.get('max_angle_deg') is not None:
            try:
                angle = float(tess.get('max_angle_deg'))
            except Exception:
                pass
        if isinstance(tess, dict) and tess.get('max_length') is not None:
            try:
                length = float(tess.get('max_length'))
            except Exception:
                pass
    # fallbacks
    if angle is None:
        angle = float(fallback_angle)
    if length is None:
        length = float(fallback_length)
    return angle, length


def tessellate_polyline_from_bulge(vertices: List[List[float]],
                                   bulges: Optional[List[float]],
                                   is_closed: bool,
                                   max_angle_deg: float,
                                   max_length: float):
    """Tessellate a bulge polyline into a polygon using angle/length constraints.
    - vertices: [[x,y(,z)], ...]  # 若包含 z，将在函数内丢弃，仅按平面处理
    - bulges: per-segment bulge; for closed polylines length may equal len(vertices) (last connects to first),
              for open polylines length may equal len(vertices)-1. Missing entries are treated as 0.
    Returns: (points, stats)
    """
    # 1) 统一投影为二维（仅使用 x,y；若传入 [x,y,z]，丢弃 z）
    vertices_2d: List[List[float]] = []
    for v in vertices:
        # 允许 list/tuple，且至少有 x,y 两个分量
        if isinstance(v, (list, tuple)) and len(v) >= 2:
            try:
                vertices_2d.append([float(v[0]), float(v[1])])
            except Exception:
                # 某点无法转换为数字，直接跳过该点
                continue
        else:
            # 结构异常，跳过
            continue
    # 若清洗后为空或只有一个点，直接按原样返回
    n = len(vertices_2d)
    if n < 2:
        return vertices_2d[:], {'segments': 0, 'vertex_count': n, 'max_angle_deg': max_angle_deg, 'max_length': max_length}
    # 用二维顶点继续后续流程
    vertices = vertices_2d
    if n < 2:
        return vertices[:], {'segments': 0, 'vertex_count': len(vertices), 'max_angle_deg': max_angle_deg, 'max_length': max_length}
    # normalize bulges length
    if not bulges:
        bulges = [0.0] * (n if is_closed else n - 1)
    else:
        b = list(bulges)
        if is_closed:
            if len(b) == n - 1:
                b.append(0.0)
            elif len(b) < n:
                b.extend([0.0] * (n - len(b)))
            elif len(b) > n:
                b = b[:n]
            bulges = b
        else:
            if len(b) >= n:
                b = b[:n - 1]
            elif len(b) < n - 1:
                b.extend([0.0] * (n - 1 - len(b)))
            bulges = b

    points: List[List[float]] = []
    total_segments = 0
    segment_count = (n if is_closed else n - 1)
    for i in range(segment_count):
        x0, y0 = vertices[i]
        x1, y1 = vertices[(i + 1) % n]
        b = float(bulges[i]) if i < len(bulges) else 0.0
        dx = x1 - x0
        dy = y1 - y0
        c = math.hypot(dx, dy)
        if not points:
            points.append([x0, y0])
        if c == 0.0:
            continue
        if abs(b) < 1e-12:
            # straight segment: no tessellation needed, just add the endpoint
            points.append([x1, y1])
            total_segments += 1
        else:
            theta = 4.0 * math.atan(b)  # signed included angle
            sin_half = math.sin(theta / 2.0)
            if abs(sin_half) < 1e-12:
                points.append([x1, y1])
                total_segments += 1
                continue
            r = (c / 2.0) / abs(sin_half)
            # angle-based
            segs_angle = 1
            if max_angle_deg and max_angle_deg > 0:
                segs_angle = max(1, int(math.ceil(abs(theta) / math.radians(max_angle_deg))))
            # length-based
            segs_len = 1
            if max_length and max_length > 0:
                segs_len = max(1, int(math.ceil((r * abs(theta)) / max_length)))
            segs = max(segs_angle, segs_len)

            # center from chord midpoint
            mx = (x0 + x1) / 2.0
            my = (y0 + y1) / 2.0
            ux = dx / c
            uy = dy / c
            nx = -uy  # left normal of chord
            ny = ux
            h = r * math.cos(theta / 2.0)
            sign = 1.0 if b > 0 else -1.0  # positive bulge => center on left side
            cx = mx + sign * nx * h
            cy = my + sign * ny * h

            a0 = math.atan2(y0 - cy, x0 - cx)
            step = theta / segs
            for k in range(1, segs):
                ak = a0 + step * k
                points.append([cx + r * math.cos(ak), cy + r * math.sin(ak)])
            points.append([x1, y1])
            total_segments += segs

    stats = {
        'segments': total_segments,
        'vertex_count': len(points),
        'max_angle_deg': max_angle_deg,
        'max_length': max_length,
    }
    return points, stats