# -*- coding: utf-8 -*-
"""
Operation: Tessellate a given geometry object into a list of vertices using adaptive algorithms.
"""
import pythoncom
import win32com.client
import math
from ..utils import _unwrap_com_error

def _calculate_adaptive_segments(total_angle_rad: float, radius: float, max_angle_rad: float, max_length: float) -> int:
    """
    Calculates the required number of segments for a curve based on adaptive criteria.
    """
    if max_angle_rad <= 0:
        num_segments_angle = float('inf')
    else:
        num_segments_angle = math.ceil(total_angle_rad / max_angle_rad)

    if max_length <= 0 or max_length >= 2 * radius:
        num_segments_length = 0
    else:
        angle_per_segment_rad = 2 * math.asin(max_length / (2 * radius))
        num_segments_length = math.ceil(total_angle_rad / angle_per_segment_rad)

    return max(2, int(num_segments_angle), int(num_segments_length))

def _calculate_edge_stats(vertices: list) -> dict:
    """Calculates edge length statistics for a list of vertices."""
    if len(vertices) < 2:
        return {
            'min_length': 0,
            'max_length': 0,
            'avg_length': 0,
            'total_length': 0,
            'edge_count': 0
        }

    edge_lengths = []
    for i in range(len(vertices) - 1):
        p1 = vertices[i]
        p2 = vertices[i+1]
        length = math.sqrt((p2[0] - p1[0])**2 + (p2[1] - p1[1])**2)
        edge_lengths.append(length)

    if not edge_lengths:
        return {
            'min_length': 0,
            'max_length': 0,
            'avg_length': 0,
            'total_length': 0,
            'edge_count': 0
        }

    return {
        'min_length': min(edge_lengths),
        'max_length': max(edge_lengths),
        'avg_length': sum(edge_lengths) / len(edge_lengths),
        'total_length': sum(edge_lengths),
        'edge_count': len(edge_lengths)
    }

def _calculate_arc_points_from_bulge(start_point, end_point, bulge, max_angle_rad: float, max_length: float):
    """
    根据bulge值计算圆弧上的插值点，严格遵循V4文档中的数学规范
    
    Args:
        start_point: 起始点 (x, y)
        end_point: 结束点 (x, y)
        bulge: bulge 值
        max_angle_rad: 最大角度（弧度）
        max_length: 最大弦长
    
    Returns:
        List[Tuple[float, float]]: 圆弧上的点列表
    """
    if abs(bulge) < 1e-12:  # 直线段容差
        return [start_point, end_point]
    
    x1, y1 = start_point
    x2, y2 = end_point
    
    # 计算包含角θ
    included_angle = 4 * math.atan(abs(bulge))
    
    # 弦长
    chord_length = math.sqrt((x2 - x1)**2 + (y2 - y1)**2)
    
    # 半径
    radius = chord_length / (2 * math.sin(included_angle / 2))
    
    # 确定分段数
    segments = _calculate_adaptive_segments(included_angle, radius, max_angle_rad, max_length)
    
    # 弦的中点
    chord_mid_x = (x1 + x2) / 2
    chord_mid_y = (y1 + y2) / 2
    
    # 弦的方向向量
    chord_dx = x2 - x1
    chord_dy = y2 - y1
    
    # 垂直于弦的单位向量 (指向圆心)
    perp_dx = -chord_dy / chord_length
    perp_dy = chord_dx / chord_length
    
    # 圆心到弦中点的距离
    sagitta = radius * (1 - math.cos(included_angle / 2))
    
    # 根据 bulge 的符号确定圆心位置
    if bulge > 0:  # 逆时针
        center_x = chord_mid_x + sagitta * perp_dx
        center_y = chord_mid_y + sagitta * perp_dy
    else:  # 顺时针
        center_x = chord_mid_x - sagitta * perp_dx
        center_y = chord_mid_y - sagitta * perp_dy
    
    # 计算起始角和结束角
    start_angle = math.atan2(y1 - center_y, x1 - center_x)
    end_angle = math.atan2(y2 - center_y, x2 - center_x)
    
    # 确保角度方向正确
    if bulge > 0:  # 逆时针
        if end_angle < start_angle:
            end_angle += 2 * math.pi
    else:  # 顺时针
        if end_angle > start_angle:
            end_angle -= 2 * math.pi
    
    # 生成圆弧上的点
    arc_points = []
    for i in range(segments + 1):
        t = i / segments
        angle = start_angle + t * (end_angle - start_angle)
        x = center_x + radius * math.cos(angle)
        y = center_y + radius * math.sin(angle)
        arc_points.append((x, y))
    
    return arc_points

def _tessellate_circle(obj, max_angle_rad: float, max_length: float):
    """Helper function to tessellate a circle into a list of vertices."""
    vertices = []
    center = obj.Center
    radius = obj.Radius
    
    segments = _calculate_adaptive_segments(2 * math.pi, radius, max_angle_rad, max_length)
    
    for i in range(segments):
        angle = 2 * math.pi * i / segments
        x = center[0] + radius * math.cos(angle)
        y = center[1] + radius * math.sin(angle)
        vertices.append((x, y))
    
    vertices.append(vertices[0])
    
    return vertices

def _tessellate_arc(obj, max_angle_rad: float, max_length: float):
    """Helper function to tessellate an arc into a list of vertices."""
    vertices = []
    center = obj.Center
    radius = obj.Radius
    start_angle = obj.StartAngle
    end_angle = obj.EndAngle

    if end_angle < start_angle:
        end_angle += 2 * math.pi

    angle_span = end_angle - start_angle
    
    if angle_span == 0:
        return []

    segments = _calculate_adaptive_segments(angle_span, radius, max_angle_rad, max_length)

    for i in range(segments + 1):
        fraction = i / segments
        angle = start_angle + fraction * angle_span
        x = center[0] + radius * math.cos(angle)
        y = center[1] + radius * math.sin(angle)
        vertices.append((x, y))
        
    return vertices

def _tessellate_polyline_v4(obj, max_angle_deg: float, max_seg_len: float):
    """
    V4核心实现：直接读取AcDbPolyline对象的原生有序顶点和Bulge数据进行离散化
    """
    try:
        # 获取坐标和闭合状态
        coords = list(obj.Coordinates)
        is_closed = bool(obj.Closed)
        
        # 解析顶点
        vertices_2d = []
        for i in range(0, len(coords), 2):
            vertices_2d.append((coords[i], coords[i+1]))
        
        if not vertices_2d:
            return {"success": False, "error": "多段线顶点为空"}
        
        # 处理每个线段
        all_points = []
        vertex_count = len(vertices_2d)
        segment_count = vertex_count if is_closed else vertex_count - 1
        
        max_angle_rad = math.radians(max_angle_deg)
        
        for i in range(segment_count):
            start_vertex = vertices_2d[i]
            end_vertex = vertices_2d[(i + 1) % vertex_count]
            
            try:
                # 获取bulge值
                bulge = float(obj.GetBulge(i))
            except:
                # 如果无法获取bulge值，默认为直线段
                bulge = 0.0
            
            if abs(bulge) < 1e-12:  # 直线段
                if i == 0:
                    all_points.append(start_vertex)
                all_points.append(end_vertex)
            else:  # 圆弧段
                arc_points = _calculate_arc_points_from_bulge(
                    start_vertex, end_vertex, bulge, max_angle_rad, max_seg_len
                )
                if i == 0:
                    all_points.extend(arc_points)
                else:
                    all_points.extend(arc_points[1:])  # 不包含起点，避免重复
        
        return {
            "success": True, 
            "data": {
                "vertices": all_points
            }
        }
        
    except Exception as e:
        return {"success": False, "error": f"多段线离散化失败: {str(e)}"}

def execute(prog_id: str, object_id: int, max_angle_deg: float = 15.0, max_length: float = 20.0) -> dict:
    """
    Tessellates a geometric object into vertices based on quality settings.
    V4版本：实现生产级的、完全可靠的Tessellated数据获取路径
    """
    pythoncom.CoInitialize()
    try:
        try:
            acad_app = win32com.client.GetActiveObject(prog_id)
        except pythoncom.com_error as e:
            return {'success': False, 'error': f'Cannot get active object for {prog_id}', 'details': _unwrap_com_error(e)}

        doc = acad_app.ActiveDocument
        
        try:
            obj = doc.ObjectIDToObject(object_id)
        except pythoncom.com_error:
            return {'success': False, 'error': f'Cannot find object with ObjectID {object_id} in the document'}

        object_name = obj.ObjectName
        vertices = []
        
        # 根据对象类型进行处理
        if object_name == 'AcDbPolyline':
            # 使用V4核心实现处理多段线
            result = _tessellate_polyline_v4(obj, max_angle_deg, max_length)
            if not result.get("success"):
                return result
            vertices = result.get("data", {}).get("vertices", [])
        elif object_name == 'AcDbCircle':
            vertices = _tessellate_circle(obj, math.radians(max_angle_deg), max_length)
        elif object_name == 'AcDbArc':
            vertices = _tessellate_arc(obj, math.radians(max_angle_deg), max_length)
        else:
            return {'success': False, 'error': f'Unsupported object type: {object_name}'}

        # Calculate stats after getting vertices
        stats = _calculate_edge_stats(vertices)

        return {
            'success': True, 
            'data': {
                'vertices': vertices,
                'stats': stats
            }
        }

    except pythoncom.com_error as e:
        error_info = _unwrap_com_error(e)
        print(f"A COM error occurred during tessellation: {error_info['message']}")
        return {'success': False, 'error': 'A COM error occurred during tessellation', 'details': error_info}
    except Exception as e:
        print(f"An unknown error occurred during tessellation: {e}")
        return {'success': False, 'error': f'An unknown error occurred during tessellation: {str(e)}'}
    finally:
        pythoncom.CoUninitialize()