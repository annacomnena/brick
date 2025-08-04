# This module will contain various utility functions for working with
# OpenCascade, such as transformations, tolerance management,
# BREP export for debugging, and viewer helpers.

from typing import Any
from OCC.Core.gp import gp_Trsf, gp_Ax1, gp_Ax2, gp_Pnt, gp_Dir, gp_Vec

def to_grid_cs(spec: Any) -> gp_Trsf:
    """
    Creates a transformation to map geometry from the world coordinate system
    to the grid's local coordinate system.

    To transform a point from World to Grid, we first apply an inverse rotation
    and then an inverse translation.

    :param spec: A GridSpec object containing angle and offset parameters.
    :return: An OCC gp_Trsf transformation object.
    """
    # 1. Create the rotation part: rotate by -angle around the origin.
    rotation_trsf = gp_Trsf()
    if abs(spec.angle) > 1e-9:
        # The axis of rotation is the Z-axis at the origin.
        z_axis = gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))
        rotation_trsf.SetRotation(z_axis, -spec.angle)

    # 2. Create the translation part: translate by (-offset_x, -offset_y).
    translation_trsf = gp_Trsf()
    translation_vector = gp_Vec(-spec.offset_x, -spec.offset_y, 0)
    translation_trsf.SetTranslation(translation_vector)

    # 3. Combine the transformations.
    # To map a point from *world* to *grid* CS we must:
    #   1. Translate by (-offset_x, -offset_y)
    #   2. Rotate by (-angle)
    # In OCCT multiplication order, `A.Multiplied(B)` means *first* apply `B`,
    # then apply `A`. Therefore we need R * T so that point' = R(T(p)).
    final_trsf = rotation_trsf.Multiplied(translation_trsf)

    return final_trsf

def to_world_cs(spec: Any) -> gp_Trsf:
    """
    Creates a transformation to map geometry from the grid's local coordinate
    system back to the world coordinate system.

    This is the inverse of the to_grid_cs transformation.

    :param spec: A GridSpec object containing angle and offset parameters.
    :return: An OCC gp_Trsf transformation object.
    """
    # To map a point from *grid* back to *world* CS we perform the opposite order:
    #   1. Rotate by (+angle)
    #   2. Translate by (+offset_x, +offset_y)
    rotation_trsf = gp_Trsf()
    if abs(spec.angle) > 1e-9:
        z_axis = gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))
        rotation_trsf.SetRotation(z_axis, spec.angle)

    translation_trsf = gp_Trsf()
    translation_trsf.SetTranslation(gp_Vec(spec.offset_x, spec.offset_y, 0))

    final_trsf = translation_trsf.Multiplied(rotation_trsf)
    return final_trsf
