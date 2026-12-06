"""Standalone asset builder: furn_curtain_rod_sheer (0.60 x 2.20 x 2.25 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): wrought-iron classroom curtain pole with
wind-billowed sheers instead of a cylinder, two boxes and flat discs —

* iron pole with turned acorn finials and collars;
* three wall brackets: turned rosette plate with two screws, swept cranked arm, cradle
  ring round the pole;
* 14 sliding curtain rings, each with a wire S-hook down to the heading tape;
* two pleated, wind-swept sheer panels (same drape generator, now 72 columns so the
  pleats stay soft), each with a sewn heading tape along the top
  and a rolled weighted hem along the bottom.

The ``CurtainPin`` vertex group still pins the top row of each panel for cloth sim.
Slots unchanged: 0 SLOT_FABRIC_CURTAIN, 1 SLOT_METAL_IRON. Wall plane on -X, the sheers
billow into the room (+X). ``PIVOT_CURTAIN_PIN`` stays on the pole axis (z = 2.22).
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
    add_lathe_axis,
    add_ring,
    add_rod,
    add_screw_head,
    add_sweep,
    ease_polygon_corners,
    rounded_rect_profile,
    turned_profile,
)
from blender_lib.geo_primitives import add_pivot_empty, build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "furn_curtain_rod_sheer"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

FABRIC, IRON = 0, 1
SLOTS = ["SLOT_FABRIC_CURTAIN", "SLOT_METAL_IRON"]
ROD_Z = 2.22
ROD_R = 0.011
ROD_HALF = 1.06
WALL_X = -0.100
Y_AXIS = (0.0, 1.0, 0.0)
X_AXIS = (1.0, 0.0, 0.0)
UP = (0.0, 0.0, 1.0)
HEAD_Z = ROD_Z - 0.040  # top of the sheer (heading tape)


def panel_grid(
    y_start: float,
    y_end: float,
    z_top: float,
    z_bot: float,
    *,
    billow_amp: float = 0.42,
    drift_y: float = 0.22,
    phase: float = 0.0,
    cols: int = 72,
    rows: int = 44,
) -> list[list[tuple[float, float, float]]]:
    """Deeply pleated, wind-billowed sheer: rows top -> hem of (x, y, z) points."""
    grid = []
    panel_h = z_top - z_bot
    for r in range(rows + 1):
        vf = r / rows  # 0 at the heading, 1 at the hem
        hem_lift = 0.14 * (vf**2.1) * (0.65 + 0.35 * math.sin(phase + 1.0))
        z = z_top - vf * panel_h + hem_lift
        sail = billow_amp * math.sin(vf * math.pi * 0.78) * (vf**0.75)
        flutter = 0.045 * (vf**1.6) * math.sin(vf * math.pi * 2.6 + phase)
        row = []
        for c in range(cols + 1):
            uf = c / cols
            y_base = y_start + uf * (y_end - y_start)
            pleat_depth = 0.055 * (1.0 - 0.22 * vf)
            fold = (
                0.65 * math.sin(uf * math.pi * 9.0 + phase)
                + 0.25 * math.sin(uf * math.pi * 17.0 + phase * 1.7 + vf * 1.2)
                + 0.15 * math.cos(uf * math.pi * 5.0 - vf * 1.5)
            )
            edge_catch = (uf if y_start < 0.0 else (1.0 - uf)) ** 1.15
            x = 0.025 + (sail + flutter) * (0.45 + 0.85 * edge_catch) + pleat_depth * fold
            y = y_base + drift_y * (vf**1.45) * (0.4 + 0.6 * edge_catch)
            row.append((x, y, z))
        grid.append(row)
    return grid


def _add_panel(bm, grid) -> list:
    """Skin the sheet; returns the heading-row BMVerts for the pin group."""
    verts = [[bm.verts.new(p) for p in row] for row in grid]
    for r in range(len(grid) - 1):
        for c in range(len(grid[0]) - 1):
            f = bm.faces.new((verts[r][c], verts[r][c + 1], verts[r + 1][c + 1], verts[r + 1][c]))
            f.material_index = FABRIC
    # Sewn heading tape and a rolled, weighted hem follow the pleats.
    tape = [(x, y, z - 0.020) for x, y, z in grid[0]]
    add_sweep(
        bm,
        rounded_rect_profile(0.006, 0.046, 0.0028, segments=2),
        tape,
        up=UP,
        end_ease=0.002,
        mat_idx=FABRIC,
    )
    hem = [(x, y, z + 0.011) for x, y, z in grid[-1]]
    add_sweep(
        bm,
        rounded_rect_profile(0.008, 0.024, 0.0038, segments=3),
        hem,
        up=UP,
        end_ease=0.003,
        mat_idx=FABRIC,
    )
    return verts[0]


def _pole(bm) -> None:
    add_rod(
        bm,
        (0.0, -ROD_HALF, ROD_Z),
        (0.0, ROD_HALF, ROD_Z),
        ROD_R,
        segments=20,
        end_ease=0.002,
        mat_idx=IRON,
    )
    acorn = [(0.001, 0.0), (0.0150, 0.0), (0.0155, 0.006), (0.0120, 0.010), (0.0120, 0.016)]
    for k in range(1, 10):  # acorn bulb
        a = math.pi * k / 10
        acorn.append((0.0120 + 0.010 * math.sin(a), 0.016 + 0.040 * k / 10))
    acorn += [
        (0.0105, 0.060),
        (0.0060, 0.066),
        (0.0035, 0.072),
        (0.0045, 0.076),
        (0.0025, 0.080),
        (0.001, 0.081),
    ]
    for sy in (-1.0, 1.0):
        add_lathe_axis(
            bm,
            ease_polygon_corners(acorn, 0.0008),
            origin=(0.0, sy * (ROD_HALF - 0.004), ROD_Z),
            axis=(0.0, sy, 0.0),
            segments=20,
            mat_idx=IRON,
        )


def _bracket(bm, y: float) -> None:
    rosette = turned_profile(0.014, 0.034, 0.024, beads=(0.55,), bead_r=0.003, samples=12)
    add_lathe_axis(
        bm, rosette, origin=(WALL_X, y, ROD_Z - 0.010), axis=X_AXIS, segments=24, mat_idx=IRON
    )
    for dz in (0.020, -0.040):
        add_screw_head(
            bm, (WALL_X + 0.006, y, ROD_Z + dz), X_AXIS, 0.0035, segments=10, mat_idx=IRON
        )
    # Cranked arm: leaves the rosette level, sweeps down under the pole.
    path = []
    for k in range(9):
        u = k / 8
        x = WALL_X + 0.012 + (0.0 - WALL_X - 0.012) * u
        z = ROD_Z - 0.010 - 0.016 * math.sin(u * math.pi) - 0.004 * u
        path.append((x, y, z))
    add_sweep(
        bm,
        rounded_rect_profile(0.010, 0.007, 0.0032, segments=2),
        path,
        up=UP,
        end_ease=0.0015,
        mat_idx=IRON,
    )
    # Open cradle ring the pole rests in.
    add_ring(
        bm,
        rounded_rect_profile(0.0045, 0.010, 0.0020, segments=2, center=(ROD_R + 0.0028, 0.0)),
        origin=(0.0, y, ROD_Z),
        axis=Y_AXIS,
        segments=20,
        mat_idx=IRON,
    )


def _ring_and_hook(bm, y: float, target: tuple[float, float, float]) -> None:
    sec = rounded_rect_profile(0.0042, 0.0042, 0.0020, segments=2, center=(0.0172, 0.0))
    add_ring(bm, sec, origin=(0.0, y, ROD_Z), axis=Y_AXIS, segments=16, mat_idx=IRON)
    top = (0.0, y, ROD_Z - 0.019)
    bx, by, bz = target
    path = []
    for k in range(7):  # wire S-hook from the ring eye into the tape
        u = k / 6
        path.append(
            (
                top[0] + (bx - top[0]) * u + 0.004 * math.sin(2 * math.pi * u),
                top[1] + (by - top[1]) * u,
                top[2] + (bz - top[2]) * u,
            )
        )
    add_sweep(
        bm,
        rounded_rect_profile(0.0024, 0.0024, 0.0011, segments=2),
        path,
        up=X_AXIS,
        end_ease=0.0006,
        mat_idx=IRON,
    )


def build() -> bpy.types.Object:
    bm = bmesh.new()
    _pole(bm)
    for y in (-0.98, 0.0, 0.98):
        _bracket(bm, y)
    grids = [
        panel_grid(-1.04, -0.44, HEAD_Z, 0.08, billow_amp=0.46, drift_y=0.28, phase=0.25),
        panel_grid(0.44, 1.04, HEAD_Z, 0.12, billow_amp=0.34, drift_y=0.20, phase=1.65),
    ]
    pins = []
    for grid in grids:
        pins += _add_panel(bm, grid)
        top = grid[0]
        for c in range(0, len(top), 12):  # 7 rings per panel
            x, y, z = top[c]
            _ring_and_hook(bm, y, (x, y, z - 0.006))
    bm.verts.index_update()
    pin_ids = [v.index for v in pins]
    obj = build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=1.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )
    vgroup = obj.vertex_groups.new(name="CurtainPin")
    vgroup.add(pin_ids, 1.0, "REPLACE")
    add_pivot_empty("PIVOT_CURTAIN_PIN", (0.0, 0.0, ROD_Z), parent=obj)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
