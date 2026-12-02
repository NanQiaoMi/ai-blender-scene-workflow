"""Standalone asset builder: ext_pitched_roof_main (11.20 x 13.40 x 2.50 m)."""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_box,
    add_box_bottom,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "ext_pitched_roof_main"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()
    wx, dy, hz = 11.20, 13.40, 2.50
    half_x = wx * 0.5
    slope_len = math.hypot(half_x, hz)
    pitch_deg = math.degrees(math.atan2(hz, half_x))

    # Gable end triangular wall infills at north & south ends (prism vertices)
    for sy in (-dy * 0.5 + 0.38, dy * 0.5 - 0.38):
        v0 = bm.verts.new((-half_x + 0.55, sy - 0.12, 0.0))
        v1 = bm.verts.new((half_x - 0.55, sy - 0.12, 0.0))
        v2 = bm.verts.new((0.0, sy - 0.12, hz - 0.08))
        v3 = bm.verts.new((-half_x + 0.55, sy + 0.12, 0.0))
        v4 = bm.verts.new((half_x - 0.55, sy + 0.12, 0.0))
        v5 = bm.verts.new((0.0, sy + 0.12, hz - 0.08))
        for face_verts in (
            (v0, v1, v2),
            (v4, v3, v5),
            (v0, v3, v4, v1),
            (v1, v4, v5, v2),
            (v2, v5, v3, v0),
        ):
            f = bm.faces.new(face_verts)
            f.material_index = 1

    # Left (-X) & right (+X) pitched roof deck slabs + raised clay-tile corrugation ribs
    for side in (-1.0, 1.0):
        cx = side * half_x * 0.5
        cz = hz * 0.5
        rot_y = side * pitch_deg
        add_box(
            bm,
            (cx, 0.0, cz),
            (slope_len + 0.16, dy, 0.14),
            rot_deg=(0.0, rot_y, 0.0),
            bevel=0.01,
            mat_idx=0,
        )

        # Exposed clay-tile corrugation ribs running down-slope every 0.42 m along Y
        num_ribs = int(dy / 0.42)
        for ir in range(num_ribs):
            ry = -dy * 0.5 + (ir + 0.5) * (dy / num_ribs)
            add_box(
                bm,
                (cx, ry, cz + 0.08),
                (slope_len + 0.10, 0.075, 0.055),
                rot_deg=(0.0, rot_y, 0.0),
                bevel=0.012,
                mat_idx=0,
            )

        # Exposed wooden rafter tails along lower overhanging eaves
        for ir in range(22):
            ry = -dy * 0.5 + 0.30 + ir * ((dy - 0.60) / 21.0)
            add_box_bottom(bm, side * (half_x - 0.25), ry, -0.06, 0.65, 0.07, 0.09, mat_idx=2)
            # Galvanized iron gutter hanger bracket under eave tip
            add_box_bottom(bm, side * (half_x + 0.04), ry, -0.115, 0.14, 0.028, 0.025, mat_idx=3)

        # Horizontal galvanized iron eaves gutter trough + downspout collector hoppers
        add_box_bottom(
            bm,
            side * (half_x + 0.04),
            0.0,
            -0.10,
            0.13,
            dy + 0.14,
            0.11,
            bevel=0.008,
            mat_idx=3,
        )
        for end_y in (-dy * 0.5 - 0.05, dy * 0.5 + 0.05):
            add_box_bottom(bm, side * (half_x + 0.04), end_y, -0.105, 0.14, 0.04, 0.12, mat_idx=3)
        for hop_y in (-dy * 0.5 + 0.35, dy * 0.5 - 0.35):
            add_box_bottom(
                bm,
                side * (half_x + 0.03),
                hop_y,
                -0.25,
                0.15,
                0.18,
                0.18,
                bevel=0.008,
                mat_idx=3,
            )

        # Sloped concrete gable verge coping trim capping north & south rakes (slot 4)
        for sy in (-dy * 0.5 + 0.05, dy * 0.5 - 0.05):
            add_box(
                bm,
                (cx, sy, cz + 0.05),
                (slope_len + 0.22, 0.18, 0.09),
                rot_deg=(0.0, rot_y, 0.0),
                bevel=0.008,
                mat_idx=4,
            )

    return build_mesh_object(
        ASSET_ID,
        bm,
        [
            "SLOT_ROOF_TILE",
            "SLOT_BRICK_RED",
            "SLOT_WOOD_DESK",
            "SLOT_METAL_IRON",
            "SLOT_STUCCO_EXTERIOR",
        ],
        uv_scale=0.45,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
