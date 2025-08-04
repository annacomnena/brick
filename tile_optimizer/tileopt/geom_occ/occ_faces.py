# This module will contain functions for constructing and manipulating
# OpenCascade TopoDS_Face and TopoDS_Wire objects, including logic
# for importing geometries from external sources like AutoCAD.

from __future__ import annotations
from typing import TYPE_CHECKING

from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeWire, BRepBuilderAPI_MakeFace
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
from OCC.Core.gp import gp_Pnt

if TYPE_CHECKING:
    from OCC.Core.TopoDS import TopoDS_Face
    from OCC.Core.GeomAbs import GeomAbs_JoinType


def offset_face(face: TopoDS_Face, delta: float, join: GeomAbs_JoinType) -> TopoDS_Face:
    """
    Applies an offset to a face. A positive delta expands the face,
    while a negative delta shrinks it. This is crucial for implementing
    the 'strict_full_cell' logic.
    """
    raise NotImplementedError


def make_strip_face(y_center: float, height: float, x_min: float, x_max: float) -> TopoDS_Face:
    """
    Creates a rectangular face representing a scanline strip,
    used by the 'strip' (boolean) fallback algorithm.
    """
    # Calculate the y-coordinates of the strip
    y_min = y_center - height / 2.0
    y_max = y_center + height / 2.0
    
    # Create the four corner points of the rectangle
    p1 = gp_Pnt(x_min, y_min, 0.0)  # Bottom-left
    p2 = gp_Pnt(x_max, y_min, 0.0)  # Bottom-right
    p3 = gp_Pnt(x_max, y_max, 0.0)  # Top-right
    p4 = gp_Pnt(x_min, y_max, 0.0)  # Top-left
    
    # Create edges for the rectangle
    edge1 = BRepBuilderAPI_MakeEdge(p1, p2).Edge()  # Bottom edge
    edge2 = BRepBuilderAPI_MakeEdge(p2, p3).Edge()  # Right edge
    edge3 = BRepBuilderAPI_MakeEdge(p3, p4).Edge()  # Top edge
    edge4 = BRepBuilderAPI_MakeEdge(p4, p1).Edge()  # Left edge
    
    # Create a wire from the edges
    wire_builder = BRepBuilderAPI_MakeWire()
    wire_builder.Add(edge1)
    wire_builder.Add(edge2)
    wire_builder.Add(edge3)
    wire_builder.Add(edge4)
    
    if not wire_builder.IsDone():
        raise RuntimeError("Failed to create wire for strip face")
    
    wire = wire_builder.Wire()
    
    # Create a face from the wire
    face_builder = BRepBuilderAPI_MakeFace(wire)
    
    if not face_builder.IsDone():
        raise RuntimeError("Failed to create face for strip")
    
    return face_builder.Face()