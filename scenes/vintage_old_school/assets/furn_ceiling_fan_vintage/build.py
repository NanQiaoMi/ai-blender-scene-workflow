"""Standalone asset builder: furn_ceiling_fan_vintage (1.36 x 1.36 x 0.58 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): a 1970s classroom ceiling fan instead of three
boxes on a lathe —

* static mount: ogee ceiling canopy with bead ring, slip collar, downrod with cross pin and
  cotter heads, turned coupling;
* rotor (child of ``PIVOT_FAN_BLADES``, unchanged location / Z axis): ribbed motor housing
  with a rolled centre band and turned finial, three cranked blade irons, three cambered and
  pitched paddle blades each fixed with three domed bolts.

Two objects as before: ``furn_ceiling_fan_vintage`` (mount) and ``..._Rotor`` parented to
the pivot (rotor geometry is in pivot-local coordinates). Single SLOT_METAL_IRON slot,
lookdev assigns the mint enamel. Origin bottom-centre, ceiling plane at z = 0.58.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bmesh  # noqa: E402
import bpy  # noqa: E402

from blender_lib.craft_kit import (  # noqa: E402
    add_blade,
    add_lathe_axis,
    add_ring,
    add_rod,
    add_screw_head,
    ease_polygon_corners,
    rounded_rect_profile,
    turned_profile,
)
from blender_lib.geo_primitives import add_pivot_empty, build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "furn_ceiling_fan_vintage"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = ["SLOT_METAL_IRON"]

TOP = 0.58
PIVOT_Z = 0.11
UP = (0.0, 0.0, 1.0)
DOWN = (0.0, 0.0, -1.0)
SEG = 48
TIP_R = 0.68
BLADE_PITCH = math.radians(11.0)


def _mount(bm) -> None:
    canopy = [(0.001, 0.500), (0.018, 0.500), (0.024, 0.504), (0.030, 0.512)]
    for k in range(1, 13):  # ogee bell flaring up to the ceiling plate
        u = k / 12
        canopy.append((0.030 + 0.046 * (0.5 - 0.5 * math.cos(math.pi * u)), 0.512 + 0.058 * u))
    canopy += [(0.079, 0.572), (0.080, TOP - 0.002), (0.078, TOP), (0.001, TOP)]
    add_lathe_axis(bm, ease_polygon_corners(canopy, 0.001), origin=(0, 0, 0), axis=UP, segments=SEG)
    add_ring(
        bm,
        rounded_rect_profile(0.006, 0.006, 0.0028, segments=3, center=(0.077, 0.567)),
        origin=(0, 0, 0),
        axis=UP,
        segments=SEG,
    )
    for a in (0.0, 180.0):  # canopy set screws
        r = math.radians(a)
        add_screw_head(
            bm,
            (0.0785 * math.cos(r), 0.0785 * math.sin(r), 0.574),
            (math.cos(r), math.sin(r), 0.0),
            0.004,
            segments=10,
        )
    collar = turned_profile(0.034, 0.019, 0.013, beads=(0.25,), bead_r=0.003, samples=14)
    add_lathe_axis(bm, collar, origin=(0, 0, 0.468), axis=UP, segments=24)
    add_rod(bm, (0, 0, 0.180), (0, 0, 0.500), 0.0105, segments=20, end_ease=0.002)
    coupling = turned_profile(0.052, 0.026, 0.016, beads=(0.18, 0.82), bead_r=0.004, samples=18)
    add_lathe_axis(bm, coupling, origin=(0, 0, PIVOT_Z + 0.058), axis=UP, segments=32)
    pz = PIVOT_Z + 0.098
    add_rod(bm, (-0.021, 0, pz), (0.021, 0, pz), 0.0026, segments=10)
    for sx in (-1.0, 1.0):
        add_screw_head(bm, (sx * 0.021, 0, pz), (sx, 0.0, 0.0), 0.0042, segments=10)


def housing_profile() -> list[tuple[float, float]]:
    """Pivot-local (r, z): domed underside, rib band round the waist, shoulder up to the
    coupling (local z 0.058 = world 0.168)."""
    pts = [(0.001, -0.066), (0.030, -0.066), (0.060, -0.060), (0.090, -0.046), (0.108, -0.032)]
    for k in range(7):  # cooling ribs
        z = -0.024 + 0.008 * k
        pts += [(0.118, z), (0.1145, z + 0.004)]
    pts += [
        (0.118, 0.032),
        (0.108, 0.042),
        (0.084, 0.050),
        (0.046, 0.056),
        (0.028, 0.058),
        (0.001, 0.058),
    ]
    return ease_polygon_corners(pts, 0.0012)


def _rotor(bm) -> None:
    add_lathe_axis(bm, housing_profile(), origin=(0, 0, 0), axis=UP, segments=SEG)
    add_ring(
        bm,
        rounded_rect_profile(0.010, 0.009, 0.0042, segments=3, center=(0.120, -0.030)),
        origin=(0, 0, 0),
        axis=UP,
        segments=SEG,
    )
    finial = turned_profile(0.044, 0.024, 0.009, beads=(0.3, 0.75), bead_r=0.004, samples=18)
    add_lathe_axis(bm, finial, origin=(0, 0, -0.065), axis=DOWN, segments=24)
    for i in range(3):
        a = math.radians(90.0 + 120.0 * i)
        rad = (math.cos(a), math.sin(a), 0.0)
        tan = (-math.sin(a), math.cos(a), 0.0)
        nrm = (
            tan[0] * math.sin(BLADE_PITCH),
            tan[1] * math.sin(BLADE_PITCH),
            math.cos(BLADE_PITCH),
        )

        def p(r: float, z: float, rad=rad) -> tuple[float, float, float]:
            return (rad[0] * r, rad[1] * r, z)

        # Cranked blade iron: drops from the housing underside to the blade root.
        add_blade(
            bm,
            p(0.070, -0.044),
            p(0.118, -0.058),
            [0.034, 0.036, 0.034, 0.032],
            0.007,
            UP,
            radius=0.0025,
            segments=2,
        )
        add_blade(
            bm,
            p(0.114, -0.057),
            p(0.300, -0.060),
            [0.032, 0.030, 0.028, 0.030, 0.040, 0.054, 0.062, 0.058, 0.040],
            0.007,
            nrm,
            radius=0.0025,
            segments=2,
            camber=0.002,
        )
        # Cambered, pitched paddle.
        widths = [
            0.050,
            0.096,
            0.118,
            0.130,
            0.138,
            0.143,
            0.146,
            0.148,
            0.149,
            0.150,
            0.150,
            0.149,
            0.147,
            0.143,
            0.136,
            0.124,
            0.104,
            0.074,
            0.036,
        ]
        add_blade(
            bm,
            p(0.205, -0.073),
            p(TIP_R, -0.078),
            widths,
            0.005,
            nrm,
            radius=0.0022,
            segments=3,
            camber=0.007,
        )
        for r in (0.225, 0.262, 0.290):  # domed bolts through iron and blade
            c = p(r, -0.0560)
            add_screw_head(bm, c, nrm, 0.0055, segments=12)


def build() -> bpy.types.Object:
    bm_mount = bmesh.new()
    _mount(bm_mount)
    mount_obj = build_mesh_object(
        ASSET_ID,
        bm_mount,
        SLOTS,
        uv_scale=2.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )
    pivot = add_pivot_empty(
        "PIVOT_FAN_BLADES", (0.0, 0.0, PIVOT_Z), parent=mount_obj, axis_display_size=0.14
    )
    bm_rotor = bmesh.new()
    _rotor(bm_rotor)
    rotor_obj = build_mesh_object(
        f"{ASSET_ID}_Rotor",
        bm_rotor,
        SLOTS,
        uv_scale=2.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )
    rotor_obj.parent = pivot
    return mount_obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
