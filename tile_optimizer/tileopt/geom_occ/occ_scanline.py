# This module will implement the scanline filling algorithms.
# It will contain both the boolean-based (Strip) and intersection-based
# (Curve2D) approaches for generating grid cells within a TopoDS_Face.

from __future__ import annotations
from typing import List, Tuple, TYPE_CHECKING, Any, Iterator, Optional, Callable
import math
import time
import logging

log = logging.getLogger(__name__)

# OCC Imports
from OCC.Core.Bnd import Bnd_Box
from OCC.Core.BRepBndLib import brepbndlib
from OCC.Core.gp import gp_Pnt2d, gp_Dir2d
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_WIRE, TopAbs_EDGE
from OCC.Core.BRep import BRep_Tool
from OCC.Core.Geom2d import Geom2d_Curve, Geom2d_Line
from OCC.Core.Geom2dAPI import Geom2dAPI_InterCurveCurve
from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Common
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCC.Core.BRepAdaptor import BRepAdaptor_Curve2d
from .occ_classify import in_or_on
from OCC.Core.Precision import precision

# It's good practice to have local imports for functions from other project modules
# to avoid circular dependencies at module load time.
if TYPE_CHECKING:
    from OCC.Core.TopoDS import TopoDS_Face, TopoDS_Edge
    from .occ_faces import make_strip_face


class Diagnostics:
    """A container for statistics and state for the dual-engine scheduler."""
    def __init__(self):
        self.start_time = time.perf_counter()
        self.fallback_triggered = False
        self.unstable_lines = 0
        self.total_scanlines = 0
        self.primary_engine_time = 0.0
        self.fallback_engine_time = 0.0
        self.total_cells_generated = 0
        self.fallback_reason = ""

    def trigger_fallback(self, reason: str):
        """Triggers the fallback mechanism and records the reason."""
        if not self.fallback_triggered: # Record only the first reason
            self.fallback_triggered = True
            self.fallback_reason = reason
        self.unstable_lines += 1

    def need_fallback(self) -> bool:
        return self.fallback_triggered

    def log_report(self):
        """Logs a summary report of the execution."""
        end_time = time.perf_counter()
        total_time = end_time - self.start_time
        log.info("--- Scanline Dual-Engine Report ---")
        log.info(f"Total execution time: {total_time:.4f}s")
        log.info(f"Primary engine time: {self.primary_engine_time:.4f}s")
        if self.fallback_triggered:
            log.warning(f"Fallback TRIGGERED. Reason: {self.fallback_reason}")
            log.info(f"Fallback engine time: {self.fallback_engine_time:.4f}s")
            log.info(f"Unstable scanlines found: {self.unstable_lines}")
        else:
            log.info("Fallback not triggered.")
        log.info(f"Total scanlines processed: {self.total_scanlines}")
        log.info(f"Total grid cells generated: {self.total_cells_generated}")
        log.info("------------------------------------")


def extract_face_boundaries_2d(face: TopoDS_Face) -> List[Tuple[Geom2d_Curve, float, float]]:
    """
    Extracts all boundary edges of a face and converts them into 2D curves
    in the face's parametric space.
    This version includes a fallback using BRepAdaptor_Curve2d for edges
    where CurveOnSurface is not available (e.g., on planar faces).
    """
    curves_2d = []
    wire_explorer = TopExp_Explorer(face, TopAbs_WIRE)
    while wire_explorer.More():
        current_wire = wire_explorer.Current()
        edge_explorer = TopExp_Explorer(current_wire, TopAbs_EDGE)
        while edge_explorer.More():
            current_edge = edge_explorer.Current()

            # 优先尝试 CurveOnSurface
            try:
                h_curve, u_start, u_end = BRep_Tool.CurveOnSurface(current_edge, face)
            except Exception:
                h_curve, u_start, u_end = None, None, None

            if h_curve is not None and (not hasattr(h_curve, "IsNull") or not h_curve.IsNull()):
                curve_2d = h_curve.GetObject() if hasattr(h_curve, "GetObject") else h_curve
                curves_2d.append((curve_2d, u_start, u_end))
            else:
                # ★ 兜底：使用 BRepAdaptor_Curve2d 获取 p-curve
                adaptor = BRepAdaptor_Curve2d(current_edge, face)
                u_s = adaptor.FirstParameter()
                u_e = adaptor.LastParameter()
                try:
                    # This is a common way to get the underlying curve in pythonocc
                    curve_2d = adaptor.Curve().Curve()
                    curves_2d.append((curve_2d, u_s, u_e))
                except Exception:
                    # If the direct method fails, log it. The user might need to
                    # implement type-dispatching based on adaptor.GetType()
                    log.warning("CurveOnSurface & BRepAdaptor_Curve2d both failed on an edge; hole edges may be skipped.")
            edge_explorer.Next()
        wire_explorer.Next()

    if not curves_2d:
        raise ValueError("Could not extract any 2D boundary curves from the provided face.")
    return curves_2d


def intersect_x(
    y_coord: float,
    curve_2d_tuple: Tuple[Geom2d_Curve, float, float],
    param_tol: float = 1e-9
) -> List[float]:
    """
    Calculates the x-coordinates of intersection points between a horizontal
    scanline and a single 2D curve segment.

    :param y_coord: The y-coordinate of the horizontal scanline.
    :param curve_2d_tuple: A tuple containing the Geom2d_Curve, its start
                           parameter, and its end parameter.
    :param param_tol: Tolerance for parameter range checks.
    :return: A list of x-coordinates of the valid intersection points.
    """
    curve_2d, u_start, u_end = curve_2d_tuple

    # Create a horizontal line for intersection
    scanline = Geom2d_Line(gp_Pnt2d(0, y_coord), gp_Dir2d(1, 0))

    # Perform the intersection
    intersector = Geom2dAPI_InterCurveCurve(scanline, curve_2d)
    
    x_coords = []
    num_intersections = intersector.NbPoints()

    if num_intersections > 0:
        for i in range(1, num_intersections + 1):
            # Get the parameter of the intersection on the *second* curve (our boundary curve)
            accept = True
            try:
                if hasattr(intersector, "Parameters"):
                    _, param_on_boundary_curve = intersector.Parameters(i)
                elif hasattr(intersector, "Parameter"):
                    # Try both curve indices
                    try:
                        param_on_boundary_curve = intersector.Parameter(i, 2)
                    except Exception:
                        param_on_boundary_curve = intersector.Parameter(i, 1)
                else:
                    # Method unavailable; accept without range check
                    param_on_boundary_curve = None
                if param_on_boundary_curve is not None:
                    min_u, max_u = min(u_start, u_end), max(u_start, u_end)
                    accept = (min_u - param_tol <= param_on_boundary_curve <= max_u + param_tol)
            except Exception:
                # Any issue retrieving parameters -> fall back to accepting point
                accept = True

            if accept:
                pnt = intersector.Point(i)
                x_coords.append(pnt.X())

    return x_coords


def _process_scanline_intersections(x_coords: List[float], face_used: TopoDS_Face, y_c: float, merge_tol: float) -> Tuple[List[Tuple[float, float]], bool]:
    """
    Processes intersection coordinates by merging, sorting, and then using a robust
    midpoint-check method to form valid intervals. Detects instability.
    """
    if not x_coords:
        return [], False
    x_coords.sort()
    merged = [x_coords[0]]
    for x in x_coords[1:]:
        if abs(x - merged[-1]) > merge_tol:
            merged.append(x)
            
    # If we have an odd number of intersections, it's unstable.
    if len(merged) % 2 != 0:
        log.warning(
            f"Unstable scanline at y={y_c:.3f}: Odd number of intersections ({len(merged)}). "
            f"Coords: {merged}"
        )
        return [], True

    # Classic odd-even pairing. This is robust for both convex and concave shapes.
    # The stability check for an even number of intersections has already passed.
    intervals = []
    for k in range(0, len(merged) - 1, 2):
        intervals.append((merged[k], merged[k+1]))

    # The odd-even rule is sufficient. The expensive and sometimes problematic
    # midpoint check is removed. The primary check for stability
    # is ensuring an even number of intersections, which is handled before this.
    
    # If there are intersections but no intervals, it implies an odd number of intersections,
    # which should have been caught earlier. This is a safeguard.
    if len(merged) > 0 and len(intervals) == 0:
        log.warning(
            f"Unstable scanline at y={y_c:.3f}: Odd number of intersections resulted in no intervals. "
            f"Intersections: {len(merged)}, Coords: {merged}"
        )
        return [], True

    return intervals, False


def fill_block_curve2d(
    face_used: TopoDS_Face,
    spec: Any,
    state: Diagnostics,
    progress_callback: Optional[Callable] = None
) -> Iterator[Tuple[int, int]]:
    """
    Fills a face with grid cells using the 'curve2d' (scanline intersection) method.
    This version integrates with the Diagnostics state and reports progress.
    """
    bbox = Bnd_Box()
    brepbndlib.Add(face_used, bbox)
    try:
        xmin, ymin, _, xmax, ymax, _ = bbox.Get()
    except Exception:
        return

    try:
        curves_2d = extract_face_boundaries_2d(face_used)
    except ValueError:
        return

    h, w = spec.cell_h, spec.cell_w
    offset_y, offset_x = spec.offset_y, spec.offset_x
    # Unified tolerance, recommended to be on the order of Precision.Confusion()
    eps_len = getattr(spec, 'eps_len', 0.0)
    tol = max(eps_len if isinstance(eps_len, (int, float)) else 0.0, 1e-9)

    # Correct j-range calculation based on cell centers
    j_min = math.ceil((ymin - offset_y) / h - 0.5 - tol)
    j_max = math.floor((ymax - offset_y) / h - 0.5 + tol)
    
    # DEBUG: Print bounding box and scanline range
    log.info(f"DEBUG: bbox=({xmin:.3f}, {ymin:.3f}) to ({xmax:.3f}, {ymax:.3f})")
    log.info(f"DEBUG: cell_size=({w:.3f}, {h:.3f}), offset=({offset_x:.3f}, {offset_y:.3f})")
    total_scanlines = j_max - j_min + 1
    log.info(f"DEBUG: j_range=[{j_min}, {j_max}] ({total_scanlines} scanlines)")

    for idx, j in enumerate(range(j_min, j_max + 1)):
        # Report progress
        if progress_callback and idx % 5 == 0: # Report every 5 scanlines
            progress_callback(idx, total_scanlines)

        y_c = (j + 0.5) * h + offset_y
        
        all_x_coords = []
        for curve_tuple in curves_2d:
            intersections = intersect_x(y_c, curve_tuple)
            all_x_coords.extend(intersections)
            
        spec_merge_tol = getattr(spec, "merge_tol", 5 * precision.Confusion())
        merge_tol = max(spec_merge_tol if isinstance(spec_merge_tol, (int, float)) else 5 * precision.Confusion(), 1e-12)
        intervals, is_unstable = _process_scanline_intersections(all_x_coords, face_used, y_c, merge_tol)

        state.total_scanlines += 1
        if is_unstable:
            state.trigger_fallback(f"Odd number of intersections on scanline y={y_c}")
            # Stop processing this block immediately if a line is unstable
            return

        for xa, xb in intervals:
            # Correct i-range calculation based on cell centers
            i0 = math.ceil((xa - offset_x) / w - 0.5 - tol)
            i1 = math.floor((xb - offset_x) / w - 0.5 + tol)
            
            # DEBUG: Print interval and cell range
            log.info(f"DEBUG: j={j}, y_c={y_c:.3f}, interval=({xa:.3f}, {xb:.3f}), i_range=[{i0}, {i1}] ({i1-i0+1} cells)")
            
            for i in range(i0, i1 + 1):
                yield (i, j)


def fill_block_strip(
    face_used: TopoDS_Face,
    spec: Any,
) -> Iterator[Tuple[int, int]]:
    """
    Fills a face with grid cells using the 'strip' (boolean intersection) method.

    This is the fallback implementation (Scheme A). It is generally more robust
    but slower than the 'curve2d' method.

    :param face_used: The face to fill, potentially already offset.
    :param spec: A GridSpec object containing grid parameters.
    :return: An iterator yielding grid cell indices (i, j).
    """
    # Local import to avoid circular dependency at module level
    from .occ_faces import make_strip_face
    from .occ_classify import in_or_on

    # 1. Get bounding box of the face to determine scan range
    bbox = Bnd_Box()
    brepbndlib.Add(face_used, bbox)
    try:
        xmin, ymin, _, xmax, ymax, _ = bbox.Get()
    except Exception:
        return

    # 2. Determine scanline range (j_min, j_max) using cell-center logic
    h, w = spec.cell_h, spec.cell_w
    offset_y, offset_x = spec.offset_y, spec.offset_x
    eps_len = getattr(spec, 'eps_len', 0.0)
    tol = max(eps_len if isinstance(eps_len, (int, float)) else 0.0, 1e-9)
    j_min = math.ceil((ymin - offset_y) / h - 0.5 - tol)
    j_max = math.floor((ymax - offset_y) / h - 0.5 + tol)

    # 3. Loop through each scanline
    for j in range(j_min, j_max + 1):
        y_c = (j + 0.5) * h + offset_y

        # 4. Ultimate Fallback: Iterate through all possible cells in the bounding
        #    box for this scanline and check each one individually.
        #    Correct i-range calculation, analogous to the j-range.
        i_min = math.ceil((xmin - offset_x) / w - 0.5 - tol)
        i_max = math.floor((xmax - offset_x) / w - 0.5 + tol)

        for i in range(i_min, i_max + 1):
            cx = (i + 0.5) * w + offset_x
            cy = (j + 0.5) * h + offset_y
            if in_or_on(face_used, cx, cy, include_boundary=True):
                yield (i, j)


def scanline_fill_face_dual(
    face_world: TopoDS_Face,
    spec: Any,
    method: str = "curve2d",
    fallback: str = "strip",
    state: Diagnostics = None,
    progress_callback: Optional[Callable] = None
) -> Iterator[Tuple[int, int]]:
    """
    The main dual-engine scheduler for scanline filling.

    It orchestrates the entire process, including transformations, offsetting,
    and dispatching to the primary ('curve2d') or fallback ('strip') engine.

    :param face_world: The original face in world coordinates.
    :param spec: A GridSpec object containing all grid and method parameters.
    :param method: The primary method to use ('curve2d' or 'strip').
    :param fallback: The fallback method to use if the primary fails.
    :return: An iterator yielding grid cell indices (i, j).
    """
    # Local imports to avoid circular dependencies
    from .occ_faces import offset_face
    from .occ_utils import to_grid_cs, to_world_cs

    # 1. Transform face to grid coordinate system
    grid_trsf = to_grid_cs(spec)
    face_grid = BRepBuilderAPI_Transform(face_world, grid_trsf, True).Shape()

    # 2. Apply offset for 'strict_full_cell' if needed
    face_used = face_grid
    if spec.strict_full_cell:
        # A more complete implementation would get rho from spec
        rho = 0.5 * max(spec.cell_w, spec.cell_h) + spec.gap
        face_used = offset_face(face_grid, -rho, spec.join_type)

    # 3. Main dispatch logic
    if state is None:
        state = Diagnostics()
    log.info(f"Starting dual-engine fill. Primary: '{method}', Fallback: '{fallback}'.")

    primary_filler = fill_block_curve2d if method == "curve2d" else fill_block_strip
    fallback_filler = fill_block_strip if fallback == "strip" else fill_block_curve2d

    # --- Execute Primary Engine ---
    t0 = time.perf_counter()
    # We need to consume the iterator to check the fallback state
    # Pass the progress_callback to the primary filler
    cells_from_primary = list(primary_filler(face_used, spec, state, progress_callback=progress_callback))
    t1 = time.perf_counter()
    state.primary_engine_time = t1 - t0

    # --- Decide on Fallback ---
    if state.need_fallback():
        log.warning(f"Fallback triggered. Discarding {len(cells_from_primary)} cells from primary engine.")
        
        # --- Execute Fallback Engine ---
        t2 = time.perf_counter()
        cells_from_fallback = list(fallback_filler(face_used, spec))
        t3 = time.perf_counter()
        state.fallback_engine_time = t3 - t2
        
        state.total_cells_generated = len(cells_from_fallback)
        state.log_report()
        yield from cells_from_fallback
    else:
        # --- Success with Primary Engine ---
        log.info("Primary engine succeeded without fallback.")
        state.total_cells_generated = len(cells_from_primary)
        state.log_report()
        yield from cells_from_primary