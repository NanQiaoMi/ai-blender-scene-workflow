"""Standalone asset builder: furn_curtain_rod_sheer (0.60 x 2.20 x 2.25 m).

Upgraded with high-resolution organically gathered drapery folds, asymmetric wind-swept
billow lifting the hem gracefully into the classroom, and `CurtainPin` cloth vertex group.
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


def _add_flowing_curtain_panel(
    bm: bmesh.types.BMesh,
    y_start: float,
    y_end: float,
    z_top: float,
    z_bot: float,
    *,
    billow_amp: float = 0.42,
    drift_y: float = 0.22,
    phase: float = 0.0,
    cols: int = 36,
    rows: int = 44,
    mat_idx: int = 0,
) -> list[int]:
    """Create a deeply pleated, organically wind-billowed sheer curtain panel."""
    grid: list[list[bmesh.types.BMVert]] = []
    panel_h = z_top - z_bot
    for r in range(rows + 1):
        vf = r / rows  # 0 at rod rings, 1 at bottom hem
        # Slight upward lift of bottom hem as afternoon breeze pushes the sheer cloth inward
        hem_lift = 0.14 * (vf**2.1) * (0.65 + 0.35 * math.sin(phase + 1.0))
        z = z_top - vf * panel_h + hem_lift

        # Smooth wind-sail curve pushing into the room (+X), peaking around 65% down
        sail = billow_amp * math.sin(vf * math.pi * 0.78) * (vf**0.75)
        # Secondary flutter ripple along the lower half
        flutter = 0.045 * (vf**1.6) * math.sin(vf * math.pi * 2.6 + phase)

        row_verts: list[bmesh.types.BMVert] = []
        for c in range(cols + 1):
            uf = c / cols
            # Gather pleats tighter near top rod, fanning slightly looser near bottom
            y_base = y_start + uf * (y_end - y_start)
            # Multi-harmonic natural drapery folds (not uniform sine wave!)
            pleat_depth = 0.055 * (1.0 - 0.22 * vf)
            fold = (
                0.65 * math.sin(uf * math.pi * 9.0 + phase)
                + 0.25 * math.sin(uf * math.pi * 17.0 + phase * 1.7 + vf * 1.2)
                + 0.15 * math.cos(uf * math.pi * 5.0 - vf * 1.5)
            )
            # Inner window-facing edge catches more breeze than wall-side edge
            edge_catch = (uf if y_start < 0.0 else (1.0 - uf)) ** 1.15
            x = 0.025 + (sail + flutter) * (0.45 + 0.85 * edge_catch) + pleat_depth * fold
            y = y_base + drift_y * (vf**1.45) * (0.4 + 0.6 * edge_catch)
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
    rod_len = 2.18

    # Curtain rod, decorative finials, wall brackets & rings (SLOT_METAL_IRON = index 1)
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
            (0.0, sy * (rod_len * 0.5 + 0.016), rod_z),
            0.020,
            u_segments=12,
            v_segments=8,
            mat_idx=1,
        )
        add_box_bottom(
            bm, -0.045, sy * (rod_len * 0.45), rod_z - 0.025, 0.11, 0.022, 0.050, mat_idx=1
        )

    for ry in (-1.02, -0.88, -0.74, -0.60, -0.46, 0.46, 0.60, 0.74, 0.88, 1.02):
        add_cylinder(
            bm,
            (0.0, ry, rod_z),
            0.017,
            0.017,
            0.008,
            segments=12,
            rot_deg=(90.0, 0.0, 0.0),
            mat_idx=1,
        )

    # Twin deeply gathered sheer panels parted around sunlit window (SLOT_FABRIC_CURTAIN = 0)
    pin_l = _add_flowing_curtain_panel(
        bm, -1.04, -0.44, rod_z - 0.02, 0.08, billow_amp=0.46, drift_y=0.28, phase=0.25, mat_idx=0
    )
    pin_r = _add_flowing_curtain_panel(
        bm, 0.44, 1.04, rod_z - 0.02, 0.12, billow_amp=0.34, drift_y=0.20, phase=1.65, mat_idx=0
    )

    obj = build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_FABRIC_CURTAIN", "SLOT_METAL_IRON"],
        uv_scale=1.0,
        smooth_angle_deg=55.0,
    )

    vgroup = obj.vertex_groups.new(name="CurtainPin")
    vgroup.add(pin_l + pin_r, 1.0, "REPLACE")

    add_pivot_empty("PIVOT_CURTAIN_PIN", (0.0, 0.0, rod_z), parent=obj)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
