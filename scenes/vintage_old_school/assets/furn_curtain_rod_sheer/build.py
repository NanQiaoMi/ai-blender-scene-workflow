"""Standalone asset builder: furn_curtain_rod_sheer (0.60 x 2.20 x 2.25 m).

Builds a vintage curtain rod + wall brackets + rings + high-subdivision pleated sheer
curtain panels with natural afternoon breeze billow AND a `CurtainPin` vertex group ready
for `-40..0` pre-roll Blender Cloth simulation in Stage 4.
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

from scenes.vintage_old_school.assets._geo_utils import (  # noqa: E402
    add_box_bottom,
    add_cylinder,
    add_pivot_empty,
    add_sphere,
    build_mesh_object,
    run_build_and_save,
)

ASSET_ID = "furn_curtain_rod_sheer"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def _add_pleated_curtain_panel(
    bm: bmesh.types.BMesh,
    y_start: float,
    y_end: float,
    z_top: float,
    z_bot: float,
    *,
    billow_amp: float = 0.24,
    phase: float = 0.0,
    cols: int = 24,
    rows: int = 32,
    mat_idx: int = 0,
) -> list[int]:
    """Create a pleated + wind-billowed curtain sheet; return top-row vertex indices."""
    grid: list[list[bmesh.types.BMVert]] = []
    for r in range(rows + 1):
        v_frac = r / rows  # 0 at top (pinned), 1 at bottom hem
        z = z_top - v_frac * (z_top - z_bot)
        # Breeze billow grows smoothly downward from pinned top rod into the classroom (+X)
        breeze_x = (
            billow_amp * (v_frac**1.35) * (0.75 + 0.25 * math.sin(v_frac * math.pi * 1.4 + phase))
        )
        row_verts: list[bmesh.types.BMVert] = []
        for c in range(cols + 1):
            u_frac = c / cols
            y_base = y_start + u_frac * (y_end - y_start)
            # Crisp vertical pleats near top softening into flowing folds near bottom
            pleat_amp = 0.028 * (1.0 - 0.35 * v_frac)
            pleat_x = pleat_amp * math.sin(u_frac * math.pi * 10.0 + phase)
            # Slight inward sway at inner edge where wind enters the open casement
            edge_sway = 0.08 * (v_frac**1.5) * math.sin(u_frac * math.pi)
            x = 0.02 + breeze_x + pleat_x + edge_sway
            y = y_base + 0.04 * (v_frac**1.3) * math.sin(u_frac * math.pi * 2.0 + phase)
            row_verts.append(bm.verts.new((x, y, z)))
        grid.append(row_verts)

    for r in range(rows):
        for c in range(cols):
            f = bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
            f.material_index = mat_idx

    bm.verts.ensure_lookup_table()
    return [v.index for v in grid[0]]


def build() -> bpy.types.Object:
    bm = bmesh.new()
    rod_z = 2.22
    rod_len = 2.16

    # Metal curtain rod, end finials, wall brackets & curtain rings (SLOT_METAL_IRON = index 1)
    add_cylinder(
        bm,
        (0.0, 0.0, rod_z),
        0.011,
        0.011,
        rod_len,
        segments=14,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=1,
    )
    for sy in (-1.0, 1.0):
        add_sphere(
            bm,
            (0.0, sy * (rod_len * 0.5 + 0.015), rod_z),
            0.020,
            u_segments=12,
            v_segments=8,
            mat_idx=1,
        )
        add_box_bottom(
            bm, -0.045, sy * (rod_len * 0.44), rod_z - 0.025, 0.11, 0.022, 0.050, mat_idx=1
        )

    # Curtain rings along rod
    for ry in (-0.98, -0.82, -0.66, -0.50, -0.34, 0.34, 0.50, 0.66, 0.82, 0.98):
        add_cylinder(
            bm,
            (0.0, ry, rod_z),
            0.018,
            0.018,
            0.008,
            segments=12,
            rot_deg=(90.0, 0.0, 0.0),
            mat_idx=1,
        )

    # Twin pleated sheer fabric panels parted around window opening (SLOT_FABRIC_CURTAIN = 0)
    pin_l = _add_pleated_curtain_panel(
        bm, -1.02, -0.26, rod_z - 0.02, 0.08, billow_amp=0.34, phase=0.2, mat_idx=0
    )
    pin_r = _add_pleated_curtain_panel(
        bm, 0.26, 1.02, rod_z - 0.02, 0.10, billow_amp=0.22, phase=1.4, mat_idx=0
    )

    obj = build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_FABRIC_CURTAIN", "SLOT_METAL_IRON"],
        uv_scale=1.0,
        smooth_angle_deg=45.0,
    )

    # Assign top-row pin vertex group for Stage 4 Cloth simulation (-40..0 pre-roll)
    vgroup = obj.vertex_groups.new(name="CurtainPin")
    vgroup.add(pin_l + pin_r, 1.0, "REPLACE")

    add_pivot_empty("PIVOT_CURTAIN_PIN", (0.0, 0.0, rod_z), parent=obj)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
