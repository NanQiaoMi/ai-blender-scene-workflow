"""Standalone asset builder: arch_casement_window_sash (0.08 x 0.88 x 1.32 m).

Gate 3 exemplar (docs/DETAIL_BUDGET.md): a joiner-made casement, not a box grid —
one mitred stile/rail frame swept from a real sash section (exterior glazing rebate, interior
ovolo sticking), lamb's-tongue glazing bars, six separate panes bedded in bevelled putty
fillets, two butt hinges (leaves, knuckles, pins, screws) on the hinge stile and a casement
fastener (rose, lever, screws) on the meeting stile.

Exterior faces -X (the facade wall runs along Y with its outside at -X); hinge side is -Y.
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
    add_sweep,
    dome_profile,
    ease_polygon_corners,
    molding_profile,
    rounded_rect_profile,
    turned_profile,
)
from blender_lib.geo_primitives import add_box, add_pivot_empty, build_mesh_object  # noqa: E402
from scenes.vintage_old_school.assets._geo_utils import run_build_and_save  # noqa: E402

ASSET_ID = "arch_casement_window_sash"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"

WOOD, GLASS = 0, 1
WX, DY, HZ = 0.08, 0.88, 1.32
STILE = 0.055  # face width of stiles and rails
BAR = 0.024  # glazing bar width
REBATE_T = -0.012  # glass plane (x) inside the exterior rebate
HALF_D = WX * 0.5


def _ovolo(s0: float, t0: float, s1: float, t1: float, n: int = 8) -> list[tuple[float, float]]:
    """Quarter-round from (s0, t0) to (s1, t1), bulging outward (convex)."""
    import math

    pts = []
    for k in range(1, n):
        a = (math.pi / 2) * k / n
        pts.append((s1 + (s0 - s1) * math.cos(a), t0 + (t1 - t0) * math.sin(a)))
    return pts


def sash_section() -> list[tuple[float, float]]:
    """Stile/rail section: s = 0 outer edge -> STILE (glass side); t = x (-ext .. +int)."""
    loop = [
        (0.0, -HALF_D),
        (0.040, -HALF_D),
        (0.040, REBATE_T),  # glazing rebate
        (STILE, REBATE_T),
        (STILE, 0.018),
        *_ovolo(STILE, 0.018, STILE - 0.012, HALF_D, n=14),  # interior ovolo sticking
        (STILE - 0.012, HALF_D),
        (0.0, HALF_D),
    ]
    return ease_polygon_corners(loop, 0.0015)


def bar_section() -> list[tuple[float, float]]:
    """Lamb's-tongue glazing bar centred on s = 0 with rebates on both sides for the glass."""
    hw, nose = BAR * 0.5, 0.006
    right = [
        (nose, -0.030),
        (nose, REBATE_T),
        (hw, REBATE_T),
        (hw, 0.012),
        *_ovolo(hw, 0.012, 0.003, 0.034, n=12),
        (0.003, 0.034),
    ]
    left = [(-s, t) for s, t in reversed(right)]
    return ease_polygon_corners(right + left, 0.001)


def putty_section() -> list[tuple[float, float]]:
    """Bevelled glazing putty: s inward over the glass, t outward (towards -X)."""
    return [(0.0, 0.0), (0.011, 0.0), (0.0015, 0.010), (0.0, 0.010)]


def add_cylinder_glass(
    bm,
    x: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    *,
    seed: int,
    thick: float = 0.003,
    nu: int = 10,
    nv: int = 14,
) -> None:
    """Hand-blown cylinder-glass pane: a subdivided slab with a sub-millimetre ripple.

    Period glass is never optically flat; the ripple is what makes old-window reflections
    wobble, so it is modelled rather than left to a flat box + bump.
    """
    import math

    def ripple(u: float, v: float) -> float:
        a = 0.00045 * math.sin(2.1 * math.pi * v + seed * 1.7)
        b = 0.00025 * math.sin(5.3 * math.pi * v + 3.1 * u + seed)
        return (a + b) * math.sin(math.pi * u)  # pinned flat at the putty line

    grids = []
    for side in (-1.0, 1.0):
        rows = []
        for j in range(nv + 1):
            v = j / nv
            row = []
            for i in range(nu + 1):
                u = i / nu
                px = x + side * thick * 0.5 + ripple(u, v)
                row.append(bm.verts.new((px, y0 + (y1 - y0) * u, z0 + (z1 - z0) * v)))
            rows.append(row)
        grids.append(rows)
    back, front = grids
    for j in range(nv):
        for i in range(nu):
            f = bm.faces.new((back[j][i], back[j][i + 1], back[j + 1][i + 1], back[j + 1][i]))
            f.material_index = GLASS
            f = bm.faces.new((front[j][i], front[j + 1][i], front[j + 1][i + 1], front[j][i + 1]))
            f.material_index = GLASS
    rim = (
        [(0, i) for i in range(nu)]
        + [(j, nu) for j in range(nv)]
        + [(nv, i) for i in range(nu, 0, -1)]
        + [(j, 0) for j in range(nv, 0, -1)]
    )
    # Seamed (arrised) edge: a mid ring pushed out by half the thickness, so the rim is two
    # 45 deg facets instead of a raw 90 deg corner on each face.
    yc, zc = 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    mid = {}
    for j, i in rim:
        b, fr = back[j][i].co, front[j][i].co
        dy = (1 if i == nu else -1 if i == 0 else 0) * thick * 0.5
        dz = (1 if j == nv else -1 if j == 0 else 0) * thick * 0.5
        if abs(b.y - yc) < 1e-9 and abs(b.z - zc) < 1e-9:
            dy = dz = 0.0
        mid[(j, i)] = bm.verts.new(((b.x + fr.x) * 0.5, b.y + dy, b.z + dz))
    for k, (j, i) in enumerate(rim):
        j2, i2 = rim[(k + 1) % len(rim)]
        for a, c in ((back, None), (None, front)):
            if a is not None:
                quad = (a[j][i], mid[(j, i)], mid[(j2, i2)], a[j2][i2])
            else:
                quad = (mid[(j, i)], c[j][i], c[j2][i2], mid[(j2, i2)])
            bm.faces.new(quad).material_index = GLASS


def build() -> bpy.types.Object:
    bm = bmesh.new()

    # --- Mitred stile & rail frame (up = Y x Z = +X, so t runs exterior -> interior) -------
    add_profiled_frame(
        bm,
        (0.0, -DY * 0.5, 0.0),
        (0.0, 1.0, 0.0),
        (0.0, 0.0, 1.0),
        DY,
        HZ,
        sash_section(),
        mat_idx=WOOD,
    )

    # --- Glazing bars: one vertical, two horizontal (2 x 3 lights) -----------------------
    y_in, z_in = DY * 0.5 - STILE + 0.004, STILE - 0.004
    add_sweep(
        bm,
        bar_section(),
        [(0.0, 0.0, z_in), (0.0, 0.0, HZ - z_in)],
        up=(1.0, 0.0, 0.0),
        mat_idx=WOOD,
    )
    inner_h = HZ - 2 * STILE
    bar_z = [STILE + inner_h * f for f in (1.0 / 3.0, 2.0 / 3.0)]
    for z in bar_z:
        add_sweep(
            bm, bar_section(), [(0.0, -y_in, z), (0.0, y_in, z)], up=(1.0, 0.0, 0.0), mat_idx=WOOD
        )

    # --- Six panes, each bedded in a mitred putty fillet on the exterior ------------------
    ys = [(-DY * 0.5 + 0.040, -BAR * 0.5 + 0.006), (BAR * 0.5 - 0.006, DY * 0.5 - 0.040)]
    zs = [STILE - 0.015, *bar_z, HZ - STILE + 0.015]
    for ya, yb in ys:
        for i in range(3):
            za = zs[i] + (0.0 if i == 0 else BAR * 0.5 - 0.006)
            zb = zs[i + 1] - (0.0 if i == 2 else BAR * 0.5 - 0.006)
            add_cylinder_glass(
                bm,
                REBATE_T - 0.0015,
                ya + 0.001,
                yb - 0.001,
                za + 0.001,
                zb - 0.001,
                seed=len(bm.faces) % 97,
            )
            # Putty: opening = visible glass edge (rebate line); up = Z x Y = -X (outward).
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

    # --- Two butt hinges on the hinge stile (-Y edge, interior face) ----------------------
    screw = dome_profile(0.0035, 0.0018, samples=3)
    for zc in (0.20, HZ - 0.20):
        knuckle_y, knuckle_x = -DY * 0.5 - 0.002, HALF_D + 0.002
        add_lathe_axis(
            bm,
            turned_profile(0.085, 0.0055, 0.0052, beads=(), samples=10, end_r_frac=0.75),
            origin=(knuckle_x, knuckle_y, zc - 0.0425),
            segments=24,
            mat_idx=WOOD,
        )
        for end in (-1.0, 1.0):  # pin finials
            add_lathe_axis(
                bm,
                dome_profile(0.0045, 0.004),
                origin=(knuckle_x, knuckle_y, zc + end * 0.0425),
                axis=(0.0, 0.0, end),
                segments=20,
                mat_idx=WOOD,
            )
        leaf_y = -DY * 0.5 + 0.022
        add_box(
            bm,
            (HALF_D + 0.0012, leaf_y, zc),
            (0.0024, 0.040, 0.080),
            bevel=0.0008,
            bevel_segments=2,
            mat_idx=WOOD,
        )
        for dz in (-0.026, 0.0, 0.026):
            add_lathe_axis(
                bm,
                screw,
                origin=(HALF_D + 0.0024, leaf_y + 0.006, zc + dz),
                axis=(1.0, 0.0, 0.0),
                segments=10,
                mat_idx=WOOD,
            )

    # --- Casement fastener on the meeting stile (+Y edge, interior) -----------------------
    fz, fy = HZ * 0.45, DY * 0.5 - STILE * 0.5
    rose = [(0.016, 0.0), (0.017, 0.002), (0.015, 0.004), (0.009, 0.006), (0.006, 0.010)]
    add_lathe_axis(
        bm, rose, origin=(HALF_D, fy, fz), axis=(1.0, 0.0, 0.0), segments=32, mat_idx=WOOD
    )
    lever = rounded_rect_profile(0.007, 0.010, 0.0032, segments=3)
    path = [
        (HALF_D + 0.012, fy, fz),
        (HALF_D + 0.020, fy - 0.010, fz - 0.010),
        (HALF_D + 0.022, fy - 0.030, fz - 0.045),
        (HALF_D + 0.018, fy - 0.034, fz - 0.085),
    ]
    add_sweep(bm, lever, path, up=(0.0, 1.0, 0.0), end_ease=0.002, mat_idx=WOOD)
    add_lathe_axis(
        bm,
        dome_profile(0.007, 0.006),
        origin=(HALF_D + 0.018, fy - 0.034, fz - 0.085),
        axis=(0.6, -0.2, -0.77),
        segments=14,
        mat_idx=WOOD,
    )
    for dz in (-0.011, 0.011):
        add_lathe_axis(
            bm,
            screw,
            origin=(HALF_D + 0.002, fy, fz + dz),
            axis=(1.0, 0.0, 0.0),
            segments=10,
            mat_idx=WOOD,
        )

    # --- Weather drip on the bottom rail (exterior): sheds rain off the sill -------------
    # Path runs +Y -> -Y so the profile depth (s = tangent x up) points out of the facade (-X).
    drip = molding_profile("drip_sill", 0.022, 0.034, samples=10)
    add_sweep(
        bm,
        drip,
        [(-HALF_D, DY * 0.5 - 0.004, 0.010), (-HALF_D, -DY * 0.5 + 0.004, 0.010)],
        up=(0.0, 0.0, 1.0),
        end_ease=0.003,
        mat_idx=WOOD,
    )

    # --- Casement stay lying along the bottom rail (interior), with its pivot plate ------
    stay_z, stay_x = STILE * 0.55, HALF_D + 0.010
    arm = rounded_rect_profile(0.005, 0.014, 0.0022, segments=3)
    add_sweep(
        bm,
        arm,
        [(stay_x, -0.02, stay_z), (stay_x, -0.30, stay_z)],
        up=(0.0, 0.0, 1.0),
        end_ease=0.0025,
        mat_idx=WOOD,
    )
    add_lathe_axis(
        bm, rose, origin=(HALF_D, -0.02, stay_z), axis=(1.0, 0.0, 0.0), segments=32, mat_idx=WOOD
    )
    for _k, py in enumerate((-0.10, -0.17, -0.24)):  # peg-hole bosses along the arm
        boss = [(0.0045, 0.0), (0.0048, 0.0012), (0.0030, 0.0026), (0.0018, 0.0030)]
        add_lathe_axis(
            bm,
            boss,
            origin=(stay_x + 0.0025, py, stay_z),
            axis=(1.0, 0.0, 0.0),
            segments=16,
            mat_idx=WOOD,
        )
    add_lathe_axis(
        bm,
        dome_profile(0.006, 0.005),
        origin=(stay_x, -0.30, stay_z),
        axis=(0.0, -1.0, 0.0),
        segments=16,
        mat_idx=WOOD,
    )

    obj = build_mesh_object(
        ASSET_ID,
        bm,
        ["SLOT_WOOD_DESK", "SLOT_GLASS_CLEAR"],
        uv_scale=1.2,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=50.0,
    )
    add_pivot_empty("PIVOT_WINDOW_SASH_L", (0.0, -0.44, 0.66), parent=obj)
    return obj


if __name__ == "__main__":
    run_build_and_save(ASSET_ID, build, OUT_BLEND)
