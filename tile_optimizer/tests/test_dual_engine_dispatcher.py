import pytest
import os
import sys
import numpy as np
import math

# --- Path Setup ---
# Add the project root to the path to allow absolute imports
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from tile_optimizer.tileopt.tiling_algorithms import simulate_layout, TileLayout
from shapely.geometry import Polygon as ShapelyPolygon, Point

# --- Test Data ---
# A simple rectangular polygon for consistent testing
TEST_POLYGON = [
    (0, 0),
    (2000, 0),
    (2000, 1000),
    (0, 1000)
]

# Standard parameters for the layout simulation
TEST_PARAMS = {
    'tile_width': 600,
    'tile_height': 300,
    'gap': 5,
    'angle': 0.1,  # A slight angle to make it non-trivial
    'offset_x': 50,
    'offset_y': 50
}

@pytest.fixture
def shapely_polygon():
    """Provides a pre-computed Shapely polygon object."""
    return ShapelyPolygon(TEST_POLYGON)

def test_dual_engine_dispatch(shapely_polygon):
    """
    Tests the dual-engine dispatch mechanism in `simulate_layout`.
    It runs the simulation with both 'pythonocc' and 'pyclipper' engines
    and verifies that both produce a valid layout.
    """
    print("\n--- Testing Dual-Engine Dispatch ---")

    # --- 1. Test the High-Precision Path (pythonocc) ---
    print("\nEngine: 'pythonocc'")
    params_occ = TEST_PARAMS.copy()
    params_occ['clip_engine'] = 'pythonocc'
    
    layout_occ = None
    try:
        layout_occ = simulate_layout(
            polygon=TEST_POLYGON,
            params=params_occ,
            shapely_polygon=shapely_polygon
        )
        print(f"OCC Engine Success: Generated a layout.")
    except Exception as e:
        pytest.fail(f"OCC engine simulation failed with an exception: {e}")

    assert layout_occ is not None, "OCC layout should not be None"
    assert isinstance(layout_occ, TileLayout), "OCC result should be a TileLayout object"
    
    full_tiles_occ = layout_occ.get_full_tile_count()
    cut_tiles_occ = layout_occ.get_cut_tile_count()
    print(f"  - Full Tiles: {full_tiles_occ}")
    print(f"  - Cut Tiles: {cut_tiles_occ}")
    assert full_tiles_occ + cut_tiles_occ > 0, "OCC layout should contain tiles"

    # --- 2. Test the High-Performance Path (pyclipper) ---
    print("\nEngine: 'pyclipper'")
    params_clipper = TEST_PARAMS.copy()
    params_clipper['clip_engine'] = 'pyclipper'

    layout_clipper = None
    try:
        layout_clipper = simulate_layout(
            polygon=TEST_POLYGON,
            params=params_clipper,
            shapely_polygon=shapely_polygon
        )
        print(f"Pyclipper Engine Success: Generated a layout.")
    except Exception as e:
        pytest.fail(f"Pyclipper engine simulation failed with an exception: {e}")

    assert layout_clipper is not None, "Pyclipper layout should not be None"
    assert isinstance(layout_clipper, TileLayout), "Pyclipper result should be a TileLayout object"

    full_tiles_clipper = layout_clipper.get_full_tile_count()
    cut_tiles_clipper = layout_clipper.get_cut_tile_count()
    print(f"  - Full Tiles: {full_tiles_clipper}")
    print(f"  - Cut Tiles: {cut_tiles_clipper}")
    assert full_tiles_clipper + cut_tiles_clipper > 0, "Pyclipper layout should contain tiles"

    print("\n--- Test Conclusion ---")
    print("Both 'pythonocc' and 'pyclipper' engines successfully generated layouts.")
    print("The dispatch mechanism is working as expected.")


def test_pyclipper_rotation_correctness(shapely_polygon):
    """
    Verifies that the 'pyclipper' engine handles rotation correctly.
    It checks that all generated tile vertices fall within the original,
    un-rotated boundary polygon.
    """
    print("\n--- Testing Pyclipper Rotation Correctness ---")
    
    params = {
        'tile_width': 500,
        'tile_height': 250,
        'gap': 10,
        'angle': math.pi / 4,  # 45 degrees, a significant rotation
        'offset_x': 0,
        'offset_y': 0,
        'clip_engine': 'pyclipper'
    }

    print(f"Simulating with angle: {math.degrees(params['angle'])} degrees")

    layout = simulate_layout(
        polygon=TEST_POLYGON,
        params=params,
        shapely_polygon=shapely_polygon
    )

    assert layout is not None, "Layout should not be None"
    total_tiles = layout.get_total_tiles()
    print(f"Generated {total_tiles} total tiles.")
    assert total_tiles > 0, "Layout should contain at least one tile"

    # The core assertion: Every vertex of every tile must be inside the original boundary
    # A small tolerance is added to account for floating point inaccuracies.
    boundary_with_tolerance = shapely_polygon.buffer(1e-9)

    # Check full tiles
    for i in range(layout.get_full_tile_count()):
        tile = layout.get_full_tile_at(i)
        for point_coords in tile['bounds']:
            point = Point(point_coords)
            assert boundary_with_tolerance.contains(point), \
                f"Full tile vertex {point_coords} is outside the original boundary!"

    # Check cut tiles
    for tile in layout.cut_tiles:
        for point_coords in tile['bounds']:
            point = Point(point_coords)
            assert boundary_with_tolerance.contains(point), \
                f"Cut tile vertex {point_coords} is outside the original boundary!"

    print("Rotation Correctness Test Passed: All tile vertices are within the original boundary.")
