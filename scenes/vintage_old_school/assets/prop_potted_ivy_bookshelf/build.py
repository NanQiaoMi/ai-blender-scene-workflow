"""Standalone asset builder: prop_potted_ivy_bookshelf (0.52 x 0.46 x 0.56 m)."""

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
    add_cylinder,
    add_lathe,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "prop_potted_ivy_bookshelf"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # Terracotta flower pot sitting at z = 0.00 .. 0.22
    add_lathe(
        bm,
        [
            (0.085, 0.0),
            (0.115, 0.18),
            (0.128, 0.19),
            (0.128, 0.22),
            (0.112, 0.22),
            (0.105, 0.19),
        ],
        segments=20,
        close_bottom=True,
        close_top=True,
        mat_idx=0,
    )

    # Full 3D arching & trailing pothos/ivy vine clusters with individual angled leaves
    num_vines = 10
    for vi in range(num_vines):
        ang = (2.0 * math.pi * vi) / num_vines + 0.15
        ca, sa = math.cos(ang), math.sin(ang)
        trailing = vi in (0, 1, 2, 7, 8, 9)  # drape down front (-Y) of bookcase
        steps = 8 if trailing else 5
        for s in range(steps):
            t = (s + 1) / steps
            r = 0.04 + t * (0.24 if trailing else 0.18)
            z = 0.22 + 0.22 * math.sin(t * math.pi * 0.72) - (0.34 * (t**1.8) if trailing else 0.0)
            lx = ca * r + 0.02 * math.sin(s * 1.7 + vi)
            ly = sa * r + 0.02 * math.cos(s * 1.3 + vi)
            # Stem segment
            add_cylinder(
                bm,
                (lx, ly, z),
                0.004,
                0.003,
                0.045,
                segments=6,
                rot_deg=(35.0 * t, 0.0, math.degrees(ang)),
                mat_idx=0,
            )
            # Pair of heart-shaped angled leaf blades per node
            for side in (-1.0, 1.0):
                la = ang + side * 0.55
                add_box(
                    bm,
                    (lx + 0.032 * math.cos(la), ly + 0.032 * math.sin(la), z + 0.01),
                    (0.068, 0.052, 0.004),
                    rot_deg=(28.0 * side, 22.0 + 18.0 * t, math.degrees(la)),
                    bevel=0.006,
                    mat_idx=0,
                )

    return build_mesh_object(
        ASSET_ID, bm, ["SLOT_FOLIAGE_LEAF"], uv_scale=3.0, smooth_angle_deg=35.0
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
