"""Standalone asset builder: ext_facade_wall_bay_l1 (0.24 x 2.40 x 3.60 m).

Gate 3 exemplar (docs/DETAIL_BUDGET.md): laid brickwork, not a red slab —
every brick is its own bevelled unit in Flemish bond over a recessed lime-mortar bed, with a
1.80 x 1.80 m window opening, a weathered stone sill with drip groove, a moulded stone lintel
with a tapered keystone and an ogee belt course under the next storey.

The wall runs along Y; exterior face is -X (x = -0.12), interior face +X.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.craft_kit import (  # noqa: E402
    add_brick_wall,
    add_loft,
    add_sweep,
    ease_polygon_corners,
    molding_profile,
    rounded_rect_profile,
)
from blender_lib.geo_primitives import build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "ext_facade_wall_bay_l1"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

BRICK, STONE = 0, 1  # SLOT_BRICK_RED, SLOT_STUCCO_EXTERIOR (stone dressings + lime mortar)
WX, DY, HZ = 0.24, 2.40, 3.60
FACE_X = -WX * 0.5
SILL_Z, HEAD_Z, OPEN_Y = 0.85, 2.65, 1.80
BELT_H = 0.18

# Sweeps run along -Y with up = +Z, so the profile depth s = (-Y) x Z = -X points out of the face.
_ALONG_MINUS_Y = (0.0, 0.0, 1.0)


def _run(bm, profile, y_half: float, z: float, back_x: float, *, ease: float = 0.004) -> None:
    add_sweep(
        bm,
        profile,
        [(back_x, y_half, z), (back_x, -y_half, z)],
        up=_ALONG_MINUS_Y,
        end_ease=ease,
        mat_idx=STONE,
    )


def lintel_section() -> list[tuple[float, float]]:
    """Stone lintel: chamfered soffit arris, flat face, small weathered drip on top."""
    loop = [
        (0.0, 0.0),
        (0.030, 0.0),
        (0.042, 0.012),  # chamfered soffit
        (0.042, 0.150),
        (0.050, 0.156),  # drip nosing
        (0.050, 0.166),
        (0.036, 0.180),  # weathered top falls back into the wall
        (0.0, 0.180),
    ]
    return ease_polygon_corners(loop, 0.0025)


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # --- Brickwork: Flemish bond with the window opening left out of bricks *and* mortar ---
    # Wall coordinates: u runs along +Y from y = -DY/2; z from the ground.
    u0 = (DY - OPEN_Y) * 0.5
    add_brick_wall(
        bm,
        origin=(FACE_X, -DY * 0.5, 0.0),
        along=(0.0, 1.0, 0.0),
        outward=(-1.0, 0.0, 0.0),
        width=DY,
        height=HZ - BELT_H + 0.02,  # belt course caps the bay
        thickness=WX,
        brick_mat=BRICK,
        mortar_mat=STONE,
        openings=[(u0, u0 + OPEN_Y, SILL_Z, HEAD_Z)],
        bond="flemish",
        jitter_seed=11,
    )
    # Mortar/backing behind the belt course so the wall top is closed.
    add_loft(
        bm,
        [
            [
                (x, y, HZ - BELT_H + 0.02)
                for x, y in rounded_rect_profile(
                    WX - 0.008, DY, 0.0005, segments=1, center=(0.004, 0.0)
                )
            ],
            [
                (x, y, HZ)
                for x, y in rounded_rect_profile(
                    WX - 0.008, DY, 0.0005, segments=1, center=(0.004, 0.0)
                )
            ],
        ],
        cap=True,
        mat_idx=STONE,
    )

    # --- Stone sill: weathered top, drip groove under the nose, horns past the opening ----
    sill = molding_profile("drip_sill", 0.095, 0.075, samples=10)
    _run(bm, sill, OPEN_Y * 0.5 + 0.06, SILL_Z - 0.075, FACE_X + 0.040)

    # --- Moulded stone lintel bearing 120 mm into the piers, with a tapered keystone -------
    _run(bm, lintel_section(), OPEN_Y * 0.5 + 0.12, HEAD_Z, FACE_X + 0.020)
    key_rings = []
    for z, w in ((HEAD_Z - 0.025, 0.11), (HEAD_Z + 0.205, 0.15)):
        prof = rounded_rect_profile(0.065, w, 0.006, segments=3, center=(FACE_X - 0.006, 0.0))
        key_rings.append([(x, y, z) for x, y in prof])

    # Eased top/bottom: two inset rings so the keystone ends are chamfered, not raw.
    def _inset(ring, d):
        cx = sum(p[0] for p in ring) / len(ring)
        cy = sum(p[1] for p in ring) / len(ring)
        return [(cx + (p[0] - cx) * (1 - d), cy + (p[1] - cy) * (1 - d), p[2]) for p in ring]

    b, t = key_rings
    add_loft(
        bm,
        [
            [(x, y, z - 0.006) for x, y, z in _inset(b, 0.12)],
            b,
            t,
            [(x, y, z + 0.006) for x, y, z in _inset(t, 0.10)],
        ],
        cap=True,
        mat_idx=STONE,
    )

    # --- Ogee belt course (string course) under the next storey --------------------------
    belt = molding_profile("ogee", 0.055, BELT_H, samples=14)
    _run(bm, belt, DY * 0.5, HZ - BELT_H, FACE_X + 0.015, ease=0.0)
    # Plinth: projecting splayed brick-on-edge course at the foot of the wall.
    plinth = molding_profile("cove", 0.035, 0.150, samples=10)
    _run(bm, plinth, DY * 0.5, 0.0, FACE_X + 0.010, ease=0.0)

    return build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_BRICK_RED", "SLOT_STUCCO_EXTERIOR"],
        uv_scale=0.5,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
