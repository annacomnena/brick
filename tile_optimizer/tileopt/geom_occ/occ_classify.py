# This module provides a wrapper around OpenCascade's point-in-face
# classification (IN/ON/OUT) functionalities, which is crucial for
# boundary condition checks.

from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from OCC.Core.TopoDS import TopoDS_Face


# 替换原有 FClass2d 版本，改用 3D 的 BRepClass_FaceClassifier
from OCC.Core.BRepClass import BRepClass_FaceClassifier
from OCC.Core.TopAbs import TopAbs_IN, TopAbs_ON
from OCC.Core.gp import gp_Pnt
from OCC.Core.Precision import precision
from OCC.Core.Bnd import Bnd_Box
from OCC.Core.BRepBndLib import brepbndlib
import math

def in_or_on(face, x: float, y: float, include_boundary: bool = True) -> bool:
    # face_used 已经在网格系；Z=0 的点就在该平面上
    p3d = gp_Pnt(x, y, 0.0)
    
    # Dynamic tolerance calculation based on face bounding box size
    bbox = Bnd_Box()
    brepbndlib.Add(face, bbox)
    if bbox.IsVoid():
        tol = precision.Confusion()
    else:
        xmin, ymin, zmin, xmax, ymax, zmax = bbox.Get()
        diag_len = math.sqrt((xmax - xmin)**2 + (ymax - ymin)**2 + (zmax - zmin)**2)
        # Set tolerance to a small fraction of the bounding box diagonal
        # This makes it robust to large coordinate scales
        tol = max(diag_len * 1e-9, precision.Confusion())

    fc = BRepClass_FaceClassifier()
    fc.Perform(face, p3d, tol)  # 3D 点判定
    st = fc.State()
    return (st == TopAbs_IN) or (include_boundary and st == TopAbs_ON)