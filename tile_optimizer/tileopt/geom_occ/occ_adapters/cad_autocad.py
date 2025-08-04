# This module will serve as the primary adapter for interfacing with
# AutoCAD via COM. It will contain the AutoCADImporter class responsible
# for converting AutoCAD-specific objects (Polyline, Spline, Region)
# into standardized OpenCascade TopoDS shapes.

from __future__ import annotations
from typing import List, TYPE_CHECKING

# OCC Imports
from OCC.Core.gp import gp_Pnt
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire, BRepBuilderAPI_MakeFace

if TYPE_CHECKING:
    from OCC.Core.TopoDS import TopoDS_Wire, TopoDS_Face
    # Assuming a type for the AutoCAD COM object for clarity
    # This will likely be a dynamic dispatch object (e.g., from pywin32)
    AutoCADEntity = object

class AutoCADImporter:
    """
    A class to handle the import and conversion of AutoCAD geometric objects
    into OpenCascade (OCCT) topological shapes.
    """
    def __init__(self, ucs_to_wcs: bool = True, unit_scale: float = 1.0, plane_fit: bool = True):
        """
        Initializes the importer with conversion settings.

        :param ucs_to_wcs: If True, attempts to convert coordinates from UCS to WCS.
        :param unit_scale: A scaling factor to apply to all coordinates.
        :param plane_fit: If True, fits 3D points to a best-fit plane for 2D construction.
        """
        self.ucs_to_wcs = ucs_to_wcs
        self.unit_scale = unit_scale
        self.plane_fit = plane_fit

    def polyline_to_wire(self, acad_pl: AutoCADEntity) -> TopoDS_Wire:
        """
        Converts an AutoCAD Polyline (AcDbPolyline) to an OCCT TopoDS_Wire.
        This implementation currently supports straight segments (`bulge=0`) only.
        """
        # Assume acad_pl.Coordinates returns a flat tuple (x1, y1, z1, x2, y2, z2, ...)
        # and acad_pl.Closed is a boolean. This is a common pattern for COM objects.
        try:
            coords = acad_pl.Coordinates
            is_closed = acad_pl.Closed
        except AttributeError as e:
            raise TypeError(
                "Input 'acad_pl' does not appear to be a valid AutoCAD Polyline object. "
                f"It must have 'Coordinates' and 'Closed' properties. Original error: {e}"
            )

        if not coords or len(coords) % 3 != 0:
            raise ValueError("Polyline coordinate data is empty or not a multiple of 3.")

        if len(coords) < 6 and not is_closed:
            raise ValueError("Open polyline must have at least 2 vertices.")

        if len(coords) < 3:
            raise ValueError("Polyline must have at least 1 vertex.")

        # Reshape flat coordinate tuple into a list of 3D points
        points = [gp_Pnt(coords[i], coords[i + 1], coords[i + 2]) for i in range(0, len(coords), 3)]

        wire_builder = BRepBuilderAPI_MakeWire()

        # Iterate through segments defined by the vertex list
        num_vertices = len(points)
        for i in range(num_vertices - 1):
            # Per the plan, we only support straight lines first.
            # A full implementation would query: bulge = acad_pl.GetBulge(i)
            bulge = 0

            if bulge == 0:
                p1 = points[i]
                p2 = points[i + 1]
                # Do not create zero-length edges
                if p1.IsEqual(p2, 1e-9):
                    continue
                edge = BRepBuilderAPI_MakeEdge(p1, p2).Edge()
                wire_builder.Add(edge)
            else:
                # Logic for bulge != 0 will be implemented in a future step
                raise NotImplementedError(f"Bulge value {bulge} at segment {i} is not supported yet.")

        # Handle the closing segment if the polyline is marked as closed
        # and it's not degenerate (e.g. 2 points closed is just one segment)
        if is_closed and num_vertices > 1:
            p_last = points[-1]
            p_first = points[0]

            # Check if the loop is already geometrically closed by the last point
            if not p_last.IsEqual(p_first, 1e-9):
                # A full implementation would query: bulge = acad_pl.GetBulge(num_vertices - 1)
                bulge = 0
                if bulge == 0:
                    edge = BRepBuilderAPI_MakeEdge(p_last, p_first).Edge()
                    wire_builder.Add(edge)
                else:
                    raise NotImplementedError(f"Bulge value {bulge} at closing segment is not supported yet.")

        if not wire_builder.IsDone() or wire_builder.Wire().IsNull():
            raise ValueError(
                "Failed to build a valid wire. The polyline might be degenerate "
                "(e.g., all points are coincident or it contains no valid segments)."
            )

        return wire_builder.Wire()

    def spline_to_wire(self, acad_spline: AutoCADEntity) -> TopoDS_Wire:
        """
        Converts an AutoCAD Spline (AcDbSpline) to an OCCT TopoDS_Wire.
        """
        raise NotImplementedError

    def region_to_face(self, acad_region: AutoCADEntity) -> TopoDS_Face:
        """
        Converts an AutoCAD Region or Hatch object into a TopoDS_Face,
        correctly handling multiple inner loops (holes).

        NOTE: A real implementation would need to interact with the AutoCAD COM
        object to extract outer and inner loop entities. This is a placeholder.
        """
        # Placeholder logic:
        # 1. Get outer loop object: outer_loop_obj = acad_region.OuterLoop
        # 2. Convert to wire: outer_wire = self.polyline_to_wire(outer_loop_obj)
        # 3. Get inner loops: inner_loop_objs = acad_region.InnerLoops
        # 4. Convert to wires: inner_wires = [self.polyline_to_wire(loop) for loop in inner_loop_objs]
        # 5. Build face: return self.build_face(outer_wire, inner_wires)
        raise NotImplementedError("Direct conversion from AutoCAD Region is not yet implemented.")

    def build_face(self, outer_wire: TopoDS_Wire, inner_wires: List[TopoDS_Wire] | None = None) -> TopoDS_Face:
        """
        Constructs a TopoDS_Face from a given outer wire and an optional list of inner wires (holes).
        """
        if outer_wire.IsNull():
            raise ValueError("Outer wire for face construction cannot be null.")

        # The second argument `True` indicates that we want to build a planar face if possible.
        face_builder = BRepBuilderAPI_MakeFace(outer_wire, True)

        if inner_wires:
            for inner_wire in inner_wires:
                if inner_wire.IsNull():
                    # It's better to raise an error than to silently ignore a bad inner wire.
                    raise ValueError("An inner wire (hole) provided for face construction is null.")
                face_builder.Add(inner_wire)

        if not face_builder.IsDone() or face_builder.Face().IsNull():
            # Provide more context on failure if possible.
            # The error codes are enums in BRepBuilderAPI_FaceError.
            error_status = face_builder.Error()
            raise RuntimeError(f"Failed to build a valid face. OCCT builder status: {error_status}")

        return face_builder.Face()