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

def execute(prog_id: str, object_id: int, max_angle_deg: float = 10.0, max_length: float = 100.0) -> dict:
    """
    Tessellates a geometric object into vertices based on quality settings.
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
        
        max_angle_rad = math.radians(max_angle_deg)

        if object_name == 'AcDbPolyline':
            coords = obj.Coordinates
            vertices = [coords[i:i+2] for i in range(0, len(coords), 2)]
        
        elif object_name == 'AcDbCircle':
            vertices = _tessellate_circle(obj, max_angle_rad, max_length)

        elif object_name == 'AcDbArc':
            vertices = _tessellate_arc(obj, max_angle_rad, max_length)
        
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