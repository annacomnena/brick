# -*- coding: utf-8 -*-
"""
Enhanced AutoCAD to OCC Adapter with Bulge Support

This module provides an enhanced AutoCAD importer that can handle polylines
with arc segments (bulges) and convert them to proper OCC curves instead of
just tessellated approximations.
"""

from __future__ import annotations
from typing import List, Tuple, Dict, Any, TYPE_CHECKING
import math

# OCC Imports
from OCC.Core.gp import gp_Pnt, gp_Circ, gp_Ax2, gp_Dir, gp_Vec
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire, BRepBuilderAPI_MakeFace
from OCC.Core.GC import GC_MakeArcOfCircle
from OCC.Core.TopoDS import TopoDS_Edge

if TYPE_CHECKING:
    from OCC.Core.TopoDS import TopoDS_Wire, TopoDS_Face
    AutoCADEntity = object


class EnhancedAutoCADImporter:
    """
    Enhanced AutoCAD importer that supports bulge segments and creates proper OCC curves.
    
    Unlike the basic importer that only handles straight lines, this version:
    - Extracts bulge information from AutoCAD polylines
    - Creates proper circular arc edges for bulge segments
    - Maintains geometric accuracy without tessellation
    - Integrates with the enhanced coordinate extraction system
    """
    
    def __init__(self, ucs_to_wcs: bool = True, unit_scale: float = 1.0, plane_fit: bool = True):
        """
        Initialize the enhanced importer.
        
        Args:
            ucs_to_wcs: Convert coordinates from UCS to WCS
            unit_scale: Scaling factor for all coordinates
            plane_fit: Fit 3D points to best-fit plane for 2D construction
        """
        self.ucs_to_wcs = ucs_to_wcs
        self.unit_scale = unit_scale
        self.plane_fit = plane_fit
    
    def polyline_to_wire_enhanced(self, object_id: int, autocad_manager) -> TopoDS_Wire:
        """
        Convert AutoCAD polyline to OCC wire using enhanced extraction with bulge support.
        
        Args:
            object_id: AutoCAD object ID
            autocad_manager: AutoCADConnection manager instance
            
        Returns:
            TopoDS_Wire with proper arc segments
        """
        # Use enhanced extraction to get detailed polyline information
        result = autocad_manager.get_polyline_coordinates_enhanced(object_id)
        
        if not result['success']:
            raise ValueError(f"Failed to extract polyline data: {result.get('error', 'Unknown error')}")
        
        # Get the raw polyline data for bulge information
        raw_result = self._get_raw_polyline_data(object_id, autocad_manager)
        
        if not raw_result['success']:
            raise ValueError(f"Failed to get raw polyline data: {raw_result.get('error', 'Unknown error')}")
        
        vertices = raw_result['vertices']
        bulges = raw_result['bulges']
        closed = raw_result['closed']
        
        return self.polyline_to_wire_with_true_arcs(vertices, bulges, closed)
    
    def _get_raw_polyline_data(self, object_id: int, autocad_manager) -> Dict[str, Any]:
        """
        从AutoCAD获取原始多段线数据，包括bulge值
        
        Args:
            object_id: AutoCAD对象ID
            autocad_manager: AutoCAD连接管理器
            
        Returns:
            Dict containing vertices, bulges, and metadata
        """
        # 使用新的bulge数据提取功能
        bulge_result = autocad_manager.get_polyline_bulge_data(object_id)
        
        if not bulge_result.get('success', False):
            return {
                'success': False,
                'error': bulge_result.get('error', 'Failed to get bulge data')
            }
        
        return {
            'success': True,
            'vertices': bulge_result.get('vertices', []),
            'bulges': bulge_result.get('bulges', []),
            'closed': bulge_result.get('closed', False),
            'layer': bulge_result.get('layer', ''),
            'metadata': bulge_result.get('metadata', {})
        }
    
    def _build_wire_from_enhanced_data(self, enhanced_result: Dict[str, Any], raw_data: Dict[str, Any]) -> TopoDS_Wire:
        """
        Build OCC wire from enhanced extraction result and raw bulge data.
        
        Args:
            enhanced_result: Result from get_polyline_coordinates_enhanced
            raw_data: Raw polyline data with bulge information
            
        Returns:
            TopoDS_Wire with proper geometric curves
        """
        wire_builder = BRepBuilderAPI_MakeWire()
        
        # For demonstration, we'll work with the enhanced tessellated points
        # In a full implementation, we would use the raw bulge data to create proper arcs
        points_data = enhanced_result['data']
        metadata = enhanced_result['metadata']
        
        if len(points_data) < 2:
            raise ValueError("Insufficient points to build wire")
        
        # Convert coordinate pairs to OCC points
        occ_points = [gp_Pnt(pt[0] * self.unit_scale, pt[1] * self.unit_scale, 0.0) 
                      for pt in points_data]
        
        # Create edges between consecutive points
        # Note: This is still using tessellated approach for now
        # A full implementation would analyze bulge data and create proper arcs
        for i in range(len(occ_points) - 1):
            p1 = occ_points[i]
            p2 = occ_points[i + 1]
            
            # Skip zero-length edges
            if p1.IsEqual(p2, 1e-9):
                continue
                
            edge = BRepBuilderAPI_MakeEdge(p1, p2).Edge()
            wire_builder.Add(edge)
        
        # Handle closed polylines
        if metadata.get('is_closed', False) and len(occ_points) > 2:
            p_last = occ_points[-1]
            p_first = occ_points[0]
            
            if not p_last.IsEqual(p_first, 1e-9):
                edge = BRepBuilderAPI_MakeEdge(p_last, p_first).Edge()
                wire_builder.Add(edge)
        
        if not wire_builder.IsDone() or wire_builder.Wire().IsNull():
            raise ValueError("Failed to build valid wire from enhanced polyline data")
        
        return wire_builder.Wire()
    
    def create_arc_edge_from_bulge(self, start_point: Tuple[float, float], 
                                   end_point: Tuple[float, float], 
                                   bulge: float) -> TopoDS_Edge:
        """
        Create a proper OCC circular arc edge from bulge information.
        
        Args:
            start_point: Arc start point (x, y)
            end_point: Arc end point (x, y)  
            bulge: AutoCAD bulge value
            
        Returns:
            TopoDS_Edge representing the circular arc
        """
        if abs(bulge) < 1e-10:
            # Straight line segment
            p1 = gp_Pnt(start_point[0], start_point[1], 0.0)
            p2 = gp_Pnt(end_point[0], end_point[1], 0.0)
            return BRepBuilderAPI_MakeEdge(p1, p2).Edge()
        
        # Calculate arc parameters from bulge
        arc_params = self._calculate_arc_parameters(start_point, end_point, bulge)
        
        # Create OCC arc
        center = gp_Pnt(arc_params['center'][0], arc_params['center'][1], 0.0)
        radius = arc_params['radius']
        
        # Create coordinate system for the arc
        normal = gp_Dir(0, 0, 1)  # Z-axis for 2D arcs
        ax2 = gp_Ax2(center, normal)
        circle = gp_Circ(ax2, radius)
        
        # Create arc from start to end point
        p1 = gp_Pnt(start_point[0], start_point[1], 0.0)
        p2 = gp_Pnt(end_point[0], end_point[1], 0.0)
        
        arc_maker = GC_MakeArcOfCircle(circle, p1, p2, bulge > 0)  # True for CCW
        
        if not arc_maker.IsDone():
            raise ValueError(f"Failed to create arc from bulge {bulge}")
        
        return BRepBuilderAPI_MakeEdge(arc_maker.Value()).Edge()
    
    def _create_arc_edge(self, start_point: Tuple[float, float], 
                         end_point: Tuple[float, float], 
                         bulge: float) -> TopoDS_Edge:
        """
        Compatibility alias for tests: delegate to create_arc_edge_from_bulge.
        """
        return self.create_arc_edge_from_bulge(start_point, end_point, bulge)
    
    def _calculate_arc_parameters(self, start_point: Tuple[float, float], 
                                  end_point: Tuple[float, float], 
                                  bulge: float) -> Dict[str, Any]:
        """
        Calculate arc center, radius, and angles from bulge value.
        
        This uses the same algorithm as in the enhanced coordinate extraction.
        """
        # Accept both 2D and 3D points, only use XY
        x1, y1 = start_point[0], start_point[1]
        x2, y2 = end_point[0], end_point[1]
        
        # Calculate chord properties
        chord_length = math.sqrt((x2 - x1)**2 + (y2 - y1)**2)
        
        if chord_length < 1e-10:
            raise ValueError("Cannot create arc from coincident points")
        
        # Calculate arc properties from bulge
        # bulge = tan(included_angle / 4)
        included_angle = 4 * math.atan(abs(bulge))
        radius = chord_length / (2 * math.sin(included_angle / 2))
        
        # Calculate sagitta (height of arc from chord)
        sagitta = radius - chord_length / (2 * math.tan(included_angle / 2))
        
        # Calculate chord midpoint
        chord_mid_x = (x1 + x2) / 2
        chord_mid_y = (y1 + y2) / 2
        
        # Calculate perpendicular direction to chord
        chord_dx = x2 - x1
        chord_dy = y2 - y1
        perp_dx = -chord_dy / chord_length  # Perpendicular unit vector
        perp_dy = chord_dx / chord_length
        
        # Determine arc direction (bulge sign indicates CCW/CW)
        direction = 1 if bulge > 0 else -1
        
        # Calculate arc center
        center_x = chord_mid_x + direction * sagitta * perp_dx
        center_y = chord_mid_y + direction * sagitta * perp_dy
        
        # Compute start/end angles around center (radians)
        start_angle = math.atan2(y1 - center_y, x1 - center_x)
        end_angle = math.atan2(y2 - center_y, x2 - center_x)
        
        return {
            'center': (center_x, center_y),
            'radius': radius,
            'included_angle': included_angle,
            'chord_length': chord_length,
            'sagitta': sagitta,
            'start_angle': start_angle,
            'end_angle': end_angle
        }
    
    def polyline_to_wire_with_true_arcs(self, vertices: List[Tuple[float, float]], 
                                        bulges: List[float], 
                                        closed: bool = False) -> TopoDS_Wire:
        """
        Create OCC wire with true circular arc edges from vertex and bulge data.
        
        This is the ideal implementation that creates proper geometric curves
        instead of tessellated approximations.
        
        Args:
            vertices: List of (x, y) vertex coordinates
            bulges: List of bulge values for each segment
            closed: Whether the polyline is closed
            
        Returns:
            TopoDS_Wire with proper arc and line segments
        """
        if len(vertices) < 2:
            raise ValueError("Need at least 2 vertices to create wire")
        
        if len(bulges) != len(vertices) - (0 if closed else 1):
            raise ValueError("Bulge count must match segment count")
        
        wire_builder = BRepBuilderAPI_MakeWire()
        
        # Create edges for each segment
        num_segments = len(vertices) - (0 if closed else 1)
        
        for i in range(num_segments):
            start_vertex = vertices[i]
            end_vertex = vertices[(i + 1) % len(vertices)]
            bulge = bulges[i]
            
            # Create appropriate edge (line or arc)
            edge = self.create_arc_edge_from_bulge(start_vertex, end_vertex, bulge)
            wire_builder.Add(edge)
        
        if not wire_builder.IsDone() or wire_builder.Wire().IsNull():
            raise ValueError("Failed to build wire with true arcs")
        
        return wire_builder.Wire()
    
    def build_face(self, outer_wire: TopoDS_Wire, inner_wires: List[TopoDS_Wire] = None) -> TopoDS_Face:
        """
        Build face from wires (same as base implementation).
        """
        if outer_wire.IsNull():
            raise ValueError("Outer wire cannot be null")
        
        face_builder = BRepBuilderAPI_MakeFace(outer_wire, True)
        
        if inner_wires:
            for inner_wire in inner_wires:
                if inner_wire.IsNull():
                    raise ValueError("Inner wire cannot be null")
                face_builder.Add(inner_wire)
        
        if not face_builder.IsDone() or face_builder.Face().IsNull():
            error_status = face_builder.Error()
            raise RuntimeError(f"Failed to build face. Status: {error_status}")
        
        return face_builder.Face()


def create_enhanced_autocad_to_occ_workflow(autocad_manager) -> EnhancedAutoCADImporter:
    """
    Factory function to create an enhanced AutoCAD to OCC workflow.
    
    This integrates the enhanced polyline extraction with proper OCC curve construction.
    
    Args:
        autocad_manager: AutoCADConnection manager instance
        
    Returns:
        Configured EnhancedAutoCADImporter
    """
    return EnhancedAutoCADImporter(
        ucs_to_wcs=True,
        unit_scale=1.0,
        plane_fit=True
    )


# Example usage and integration point
def demo_enhanced_workflow():
    """
    Demonstration of how the enhanced workflow would be used.
    """
    print("Enhanced AutoCAD to OCC Workflow Demo")
    print("=" * 50)
    
    print("1. 传统方法 (仅直线段):")
    print("   AutoCAD多段线 → 仅顶点坐标 → OCC直线段 → 近似几何")
    
    print("\n2. pyclipper路径 (已实现):")
    print("   AutoCAD多段线 → 增强提取(bulge处理) → 离散化点 → pyclipper处理")
    
    print("\n3. 增强OCC路径 (新实现):")
    print("   AutoCAD多段线 → 增强提取(bulge处理) → 真实圆弧曲线 → OCC几何")
    
    print("\n优势对比:")
    print("   - 几何精度: 真实曲线 > 离散化点 > 仅直线")
    print("   - 处理速度: 真实曲线 > 仅直线 > 离散化点")
    print("   - 内存使用: 真实曲线 < 仅直线 < 离散化点")
    print("   - 后续操作: 真实曲线支持精确布尔运算和分析")


if __name__ == "__main__":
    demo_enhanced_workflow()
