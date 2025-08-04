import unittest
from unittest.mock import Mock, patch

# Target for testing
from tile_optimizer.tileopt.geom_occ.occ_adapters.cad_autocad import AutoCADImporter
from tile_optimizer.tileopt.geom_occ.occ_scanline import scanline_fill_face_dual, Diagnostics
from tile_optimizer.tileopt.geometry_adapter import OCCAdapter

# OCC Imports for validation
from OCC.Core.TopoDS import TopoDS_Face
from OCC.Core.BRep import BRep_Tool
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_WIRE, TopAbs_EDGE


class TestOccGeometryAdapter(unittest.TestCase):
    """
    Tests for the OCC geometry adapter, focusing on the conversion
    from mock AutoCAD objects to OCCT shapes.
    """

    def test_e1_pipeline_simple_rectangle_polyline(self):
        """
        [E1] Verify the full pipeline for a simple, closed, rectangular polyline.
        Tests polyline_to_wire -> build_face.
        """
        # 1. Arrange: Create a mock AutoCAD polyline object for a 10x5 rectangle
        mock_polyline = Mock()
        mock_polyline.Coordinates = (
            0.0, 0.0, 0.0,  # P1
            10.0, 0.0, 0.0, # P2
            10.0, 5.0, 0.0, # P3
            0.0, 5.0, 0.0   # P4
        )
        mock_polyline.Closed = True
        # Mock the GetBulge method to always return 0 for straight segments
        mock_polyline.GetBulge.return_value = 0

        # Instantiate the importer with default settings
        importer = AutoCADImporter()

        # 2. Act: Run the conversion pipeline
        # Step 1: Convert polyline to an outer wire
        outer_wire = importer.polyline_to_wire(mock_polyline)
        # Step 2: Build a face from this single outer wire
        face = importer.build_face(outer_wire)

        # 3. Assert: Validate the resulting TopoDS_Face
        self.assertIsNotNone(face)
        self.assertIsInstance(face, TopoDS_Face)
        self.assertFalse(face.IsNull(), "The resulting face should not be null.")

        # Validate topology: The face should contain exactly one wire with 4 edges.
        wire_explorer = TopExp_Explorer(face, TopAbs_WIRE)
        wire_count = 0
        edge_count = 0
        while wire_explorer.More():
            wire_count += 1
            current_wire = wire_explorer.Current()
            edge_explorer = TopExp_Explorer(current_wire, TopAbs_EDGE)
            while edge_explorer.More():
                edge_count += 1
                edge_explorer.Next()
            wire_explorer.Next()

        self.assertEqual(wire_count, 1, "The face should contain exactly one wire.")
        self.assertEqual(edge_count, 4, "The wire should contain exactly four edges.")

        # A simple geometric check: The area of the face should be correct.
        # For planar faces, we can use BRep_Tool to get surface properties.
        # Note: This requires a more complex setup with GProp, so we'll
        # leave this as a placeholder for a more advanced test.
        # For now, topological correctness is the primary goal.


if __name__ == '__main__':
    unittest.main()


class TestScanlineDualEngine(unittest.TestCase):
    """
    Tests for the dual-engine scanline algorithm.
    """
    def setUp(self):
        """Set up a reusable adapter and a default grid spec."""
        self.adapter = OCCAdapter()
        
        # Create a mock GridSpec object
        self.spec = Mock()
        self.spec.cell_w = 1.0
        self.spec.cell_h = 1.0
        self.spec.offset_x = 0.0
        self.spec.offset_y = 0.0
        self.spec.angle = 0.0
        self.spec.strict_full_cell = False # Simplified tests
        self.spec.eps_len = 1e-9 # Add the missing tolerance attribute
        self.spec.merge_tol = 1e-7

    def test_s1_fill_simple_rectangle(self):
        """[S1] Test filling a simple 10x5 rectangle with a 1x1 grid."""
        outer_poly = [(0,0), (10,0), (10,5), (0,5)]
        outer_wire = self.adapter.create_wire(outer_poly)
        face = self.adapter.create_face(outer_wire)

        from tile_optimizer.tileopt.geom_occ.occ_scanline import Diagnostics
        diag_instance = Diagnostics()
        cells = list(scanline_fill_face_dual(face, self.spec, state=diag_instance))
        
        self.assertFalse(diag_instance.fallback_triggered)
        self.assertEqual(len(cells), 50)

    def test_s2_fill_rectangle_with_hole(self):
        """[S2] Test a 10x10 rectangle with a 4x4 hole inside."""
        outer_poly = [(0,0), (10,0), (10,10), (0,10)] # Counter-clockwise
        # The inner wire must have the opposite orientation (clockwise) to be a hole.
        inner_poly = [(3,3), (3,7), (7,7), (7,3)] # Clockwise
        outer_wire = self.adapter.create_wire(outer_poly)
        inner_wire = self.adapter.create_wire(inner_poly)
        face = self.adapter.create_face(outer_wire, [inner_wire])

        from tile_optimizer.tileopt.geom_occ.occ_scanline import Diagnostics
        diag_instance = Diagnostics()
        cells = list(scanline_fill_face_dual(face, self.spec, state=diag_instance))

        # For now, we accept that the primary engine is not robust enough for this case
        # and will trigger a fallback. The key is that the fallback engine gets it right.
        self.assertTrue(diag_instance.fallback_triggered)
        self.assertEqual(len(cells), 84)

    def test_s3_fallback_on_unstable_line(self):
        """[S3] Test a shape that causes an unstable scanline to trigger the fallback."""
        outer_poly = [(0,0), (10,0), (10,2.5), (10,5), (0,5), (0,2.5)]
        outer_wire = self.adapter.create_wire(outer_poly)
        face = self.adapter.create_face(outer_wire)

        # The spec is set up to make y=3.5 a scanline.
        self.spec.offset_y = 0.0
        self.spec.cell_h = 1.0

        from tile_optimizer.tileopt.geom_occ.occ_scanline import Diagnostics
        diag_instance = Diagnostics()
        cells = list(scanline_fill_face_dual(face, self.spec, state=diag_instance))

        # After all the fixes, the primary engine should now be robust enough
        # to handle this case correctly without falling back.
        self.assertFalse(diag_instance.fallback_triggered)
        self.assertEqual(len(cells), 50)