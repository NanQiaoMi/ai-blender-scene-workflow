"""Standalone asset builder: arch_transom_hopper_window (0.08 x 1.80 x 0.48 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): the centre-pivot fanlight over the casements, made
the same way as ``arch_casement_window_sash`` (shares its sash / glazing-bar / putty
sections and cylinder-glass panes) instead of boxes round a glass slab —

* mitred stile-and-rail frame with exterior glazing rebate and interior ovolo sticking;
* two lamb's-tongue glazing bars, three rippled panes in bevelled putty;
* turned pivot bosses on both stiles at mid height (``PIVOT_WINDOW_TRANSOM``), a fanlight
  catch with a pull ring on the top rail, and a weather drip on the bottom rail.

Slots unchanged: 0 SLOT_WOOD_DESK, 1 SLOT_GLASS_CLEAR. Origin bottom-centre, interior +X.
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
    add_lathe_axis,
    add_profiled_frame,
    add_ring,
    add_sweep,
    dome_profile,
    molding_profile,
    rounded_rect_profile,
)
from blender_lib.geo_primitives import add_pivot_empty, build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402
from scenes.vintage_old_school.assets.arch_casement_window_sash.build import (  # noqa: E402
    BAR,
    HALF_D,
    REBATE_T,
    STILE,
    add_cylinder_glass,
    bar_section,
    putty_section,
    sash_section,
)

ASSET_ID = "arch_transom_hopper_window"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
WOOD, GLASS = 0, 1
SLOTS = ["SLOT_WOOD_DESK", "SLOT_GLASS_CLEAR"]

WX, DY, HZ = 0.08, 1.80, 0.48
PIVOT_Z = HZ / 2
X_IN = (1.0, 0.0, 0.0)


def _frame_and_glass(bm) -> None:
    # up = Y x Z = +X: t runs exterior -> interior.
    add_profiled_frame(
        bm,
        (0.0, -DY / 2, 0.0),
        (0.0, 1.0, 0.0),
        (0.0, 0.0, 1.0),
        DY,
        HZ,
        sash_section(),
        mat_idx=WOOD,
    )
    inner = DY - 2 * STILE
    bar_y = [-DY / 2 + STILE + inner * f for f in (1 / 3, 2 / 3)]
    z_in = STILE - 0.004
    for y in bar_y:
        add_sweep(bm, bar_section(), [(0.0, y, z_in), (0.0, y, HZ - z_in)], up=X_IN, mat_idx=WOOD)
    edges = [-DY / 2 + 0.040, *bar_y, DY / 2 - 0.040]
    za, zb = STILE - 0.015, HZ - STILE + 0.015
    for i in range(3):
        ya = edges[i] + (0.0 if i == 0 else BAR / 2 - 0.006)
        yb = edges[i + 1] - (0.0 if i == 2 else BAR / 2 - 0.006)
        add_cylinder_glass(
            bm,
            REBATE_T - 0.0015,
            ya + 0.001,
            yb - 0.001,
            za + 0.001,
            zb - 0.001,
            seed=7 + 13 * i,
            nu=14,
            nv=6,
        )
        # Putty: up = Z x Y = -X (outward).
        add_profiled_frame(
            bm,
            (REBATE_T - 0.003, ya + 0.0005, za + 0.0005),
            (0.0, 0.0, 1.0),
            (0.0, 1.0, 0.0),
            zb - za - 0.001,
            yb - ya - 0.001,
            putty_section(),
            mat_idx=WOOD,
        )


def _hardware(bm) -> None:
    boss = [
        (0.001, 0.0),
        (0.014, 0.0),
        (0.0145, 0.002),
        (0.011, 0.004),
        (0.007, 0.006),
        (0.006, 0.010),
        (0.001, 0.0105),
    ]
    for sy in (-1.0, 1.0):  # centre-pivot bosses on the stiles' interior faces
        add_lathe_axis(
            bm,
            boss,
            origin=(HALF_D, sy * (DY / 2 - STILE / 2), PIVOT_Z),
            axis=X_IN,
            segments=20,
            mat_idx=WOOD,
        )
    # Fanlight catch on the top rail (interior) with a pull ring for the window pole.
    cz = HZ - STILE / 2
    plate = [
        (0.001, 0.0),
        (0.013, 0.0),
        (0.0135, 0.0015),
        (0.010, 0.003),
        (0.006, 0.004),
        (0.005, 0.008),
        (0.001, 0.0085),
    ]
    add_lathe_axis(bm, plate, origin=(HALF_D, 0.0, cz), axis=X_IN, segments=20, mat_idx=WOOD)
    add_ring(
        bm,
        rounded_rect_profile(0.004, 0.004, 0.0018, segments=2, center=(0.012, 0.0)),
        origin=(HALF_D + 0.012, 0.0, cz - 0.020),
        axis=(0.0, 1.0, 0.0),
        segments=18,
        mat_idx=WOOD,
    )
    for dy in (-0.009, 0.009):
        add_lathe_axis(
            bm,
            dome_profile(0.003, 0.0016, samples=3),
            origin=(HALF_D + 0.003, dy, cz),
            axis=X_IN,
            segments=10,
            mat_idx=WOOD,
        )
    # Weather drip on the bottom rail; path +Y -> -Y so s points out of the facade (-X).
    add_sweep(
        bm,
        molding_profile("drip_sill", 0.018, 0.028, samples=8),
        [(-HALF_D, DY / 2 - 0.004, 0.008), (-HALF_D, -DY / 2 + 0.004, 0.008)],
        up=(0.0, 0.0, 1.0),
        end_ease=0.003,
        mat_idx=WOOD,
    )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _frame_and_glass(bm)
    _hardware(bm)
    obj = build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=1.2,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )
    add_pivot_empty("PIVOT_WINDOW_TRANSOM", (0.0, 0.0, PIVOT_Z), parent=obj)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
