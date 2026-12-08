"""Standalone asset builder: prop_cleaning_corner_set (0.55 x 0.40 x 1.15 m).

Gate 3 rebuild (docs/DETAIL_BUDGET.md): the classroom's cleaning corner (扫帚、铁皮簸箕、
铁皮水桶、拖把) as turned and swept pieces instead of cylinders and boxes —

* a galvanised bucket turned in one piece: tapered wall with two pressed ribs, a rolled rim,
  riveted ears, a wire bail and a turned wooden grip;
* a sorghum broom: flattened fan-shaped bundle, two red cord bindings, loose straws splaying
  at the tip, a bamboo handle with nodes; leant against the wall;
* a cotton mop: handle, iron clamp with wing screws, a skirt of soft round-ended strands
  (no hard cloth edges); leant against the wall;
* a folded sheet-iron dustpan: floor and back in one swept section with a rolled bead, two
  cheeks, a socketed handle.

P6c-4: moved onto the shared ``_craft_prop`` Part runner (offline-measurable).
Slots unchanged from the previous script: 0 SLOT_WOOD_DESK (handles, grip),
1 SLOT_METAL_IRON (bucket, dustpan, clamp, bail), 2 SLOT_WALL_PLASTER (sorghum, remapped to
straw), 3 SLOT_FABRIC_CURTAIN (mop strands), 4 SLOT_BRICK_RED (red binding cord).
Origin bottom-centre, front -Y, the wall behind at +Y.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from blender_lib.craft_kit import (  # noqa: E402
    add_lathe_axis,
    add_loft,
    add_rod,
    add_rounded_box,
    add_screw_head,
    add_sweep,
    dome_profile,
    ease_polygon_corners,
    rounded_rect_loop,
    rounded_rect_profile,
    turned_profile,
)
from scenes.vintage_old_school.assets._craft_prop import Part, run  # noqa: E402

ASSET_ID = "prop_cleaning_corner_set"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
WOOD, IRON, STRAW, CLOTH, CORD = 0, 1, 2, 3, 4
SLOTS = [
    "SLOT_WOOD_DESK",
    "SLOT_METAL_IRON",
    "SLOT_WALL_PLASTER",
    "SLOT_FABRIC_CURTAIN",
    "SLOT_BRICK_RED",
]
Z_AXIS = (0.0, 0.0, 1.0)
AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), Z_AXIS)

BUCKET_XY = (0.135, 0.03)
BUCKET_H = 0.27


def _place(verts, *, tilt_x: float = 0.0, tilt_y: float = 0.0, at=(0.0, 0.0)) -> None:
    """Lean a part built upright at the origin (+tilt_x tips the top toward +Y), then move it."""
    cx, sx = math.cos(math.radians(tilt_x)), math.sin(math.radians(tilt_x))
    cy, sy = math.cos(math.radians(tilt_y)), math.sin(math.radians(tilt_y))
    for v in verts:
        x, y, z = v.co
        y, z = y * cx + z * sx, -y * sx + z * cx  # about X
        x, z = x * cy + z * sy, -x * sy + z * cy  # about Y
        v.co = (x + at[0], y + at[1], z)


# --- bucket -------------------------------------------------------------------------------


def _bucket_radius(z: float) -> float:
    r = 0.102 + (0.145 - 0.102) * z / BUCKET_H
    for zr in (0.075, 0.165):  # pressed ribs
        r += 0.0035 * math.exp(-(((z - zr) / 0.007) ** 2))
    return r


def bucket_profile() -> list[tuple[float, float]]:
    """Closed (r, z) section: base, ribbed outer wall, rolled rim, inner wall, inner floor."""
    t = 0.0016
    rr = 0.0045  # rim wire bead radius
    rc, zc = _bucket_radius(BUCKET_H) - t / 2, BUCKET_H - rr
    zs = [0.012 + (zc - 0.006 - 0.012) * k / 40 for k in range(41)]
    pts = [(0.001, 0.0), (0.094, 0.0), (0.099, 0.002), (0.102, 0.008)]
    pts += [(_bucket_radius(z), z) for z in zs]
    for k in range(15):  # rolled rim: up the outside, over the top, down the inside
        a = math.radians(-60.0 + 300.0 * k / 14)
        pts.append((rc + rr * math.cos(a), zc + rr * math.sin(a)))
    pts += [(_bucket_radius(z) - t, z) for z in reversed(zs[2:])]
    pts += [(0.098, 0.010), (0.001, 0.010)]
    return ease_polygon_corners(pts, 0.0006)


def _bucket(bm) -> None:
    bx, by = BUCKET_XY
    add_lathe_axis(bm, bucket_profile(), origin=(bx, by, 0.0), segments=40, mat_idx=IRON)
    ear_z = BUCKET_H - 0.022
    r_ear = _bucket_radius(ear_z)
    for sx in (-1.0, 1.0):  # ears on the X sides, riveted
        ex = bx + sx * r_ear
        add_lathe_axis(
            bm,
            dome_profile(0.016, 0.004, samples=3),
            origin=(ex, by, ear_z),
            axis=(sx, 0.0, 0.0),
            segments=16,
            mat_idx=IRON,
        )
        for dz in (-0.007, 0.007):
            add_screw_head(
                bm, (ex + sx * 0.0035, by, ear_z + dz), (sx, 0.0, 0.0), 0.0025, mat_idx=IRON
            )
    # Wire bail, dropped back against the wall side (+Y) at 35 deg.
    wire = rounded_rect_profile(0.0055, 0.0055, 0.0027, segments=3)
    lean = math.radians(35.0)
    span = r_ear + 0.008
    path = []
    for k in range(25):
        a = math.pi * k / 24
        h = 0.13 * math.sin(a)
        path.append((bx - span * math.cos(a), by + h * math.sin(lean), ear_z + h * math.cos(lean)))
    add_sweep(bm, wire, path, up=(0.0, -math.cos(lean), math.sin(lean)), mat_idx=IRON)
    top = path[12]
    grip = turned_profile(0.10, 0.013, 0.0105, beads=(0.08, 0.92), bead_r=0.0012, samples=20)
    add_lathe_axis(
        bm, grip, origin=(top[0] - 0.05, top[1], top[2]), axis=(1.0, 0.0, 0.0), mat_idx=WOOD
    )


# --- broom --------------------------------------------------------------------------------


def _broom(bm) -> list:
    verts = []
    # Bundle: flattened fan, wide at the sweeping edge, gathered under the bindings.
    rings = []
    for k in range(13):
        u = k / 12
        z = 0.004 + 0.31 * u
        hx = 0.115 - 0.085 * u**0.8
        hy = 0.020 - 0.006 * u
        r = min(hx, hy) * (0.55 + 0.45 * u)
        rings.append([(x, y, z) for x, y in rounded_rect_loop(hx, hy, r, corner_segments=3)])
    tip = [(x, y, 0.0) for x, y in rounded_rect_loop(0.110, 0.016, 0.010, corner_segments=3)]
    verts += add_loft(bm, [tip, *rings], mat_idx=STRAW)
    # Loose straws splaying out of the sweeping edge.
    for i in range(17):
        f = (i / 16) * 2 - 1
        x0 = 0.10 * f
        y0 = 0.012 * math.sin(i * 2.3)
        verts += add_rod(
            bm,
            (x0 * 0.85, y0, 0.12 + 0.03 * math.cos(i)),
            (x0 * 1.10 + 0.004 * math.sin(i * 3.1), y0 * 1.4, 0.003),
            0.0022,
            0.0016,
            segments=6,
            mat_idx=STRAW,
        )
    # Red cord bindings round the gathered neck.
    cord = rounded_rect_profile(0.006, 0.006, 0.003, segments=3)
    for zc in (0.205, 0.245, 0.285):
        u = (zc - 0.004) / 0.31
        hx, hy = 0.115 - 0.085 * u**0.8 + 0.002, 0.020 - 0.006 * u + 0.002
        loop = rounded_rect_loop(hx, hy, hy * 0.9, corner_segments=4)
        verts += add_sweep(
            bm, cord, [(x, y, zc) for x, y in loop], up=Z_AXIS, closed_path=True, mat_idx=CORD
        )
    # Bamboo handle with nodes, running down into the bundle.
    handle = turned_profile(
        0.80, 0.0125, 0.0115, beads=(0.22, 0.47, 0.72, 0.96), bead_r=0.0016, samples=40
    )
    verts += add_lathe_axis(bm, handle, origin=(0.0, 0.0, 0.25), segments=14, mat_idx=WOOD)
    return verts


# --- mop ----------------------------------------------------------------------------------


def strand_profile(length: float, r: float) -> list[tuple[float, float]]:
    """Soft cotton strand: round-ended, no flat caps (keeps the cloth free of hard edges)."""
    pts = []
    for k in range(6):
        a = (math.pi / 2) * k / 5
        pts.append((max(r * math.sin(a), r * 0.08), r - r * math.cos(a)))
    pts += [(r * 0.92, length * 0.5)]
    for k in range(5, -1, -1):
        a = (math.pi / 2) * k / 5
        pts.append((max(r * 0.85 * math.sin(a), r * 0.08), length - r * 0.85 * (1 - math.cos(a))))
    return pts


def _mop(bm) -> list:
    verts = []
    z_clamp = 0.105
    verts += add_rounded_box(
        bm, (0.0, 0.0, z_clamp), AXES, (0.12, 0.032, 0.026), radius=0.005, segments=2, mat_idx=IRON
    )
    for sx in (-0.042, 0.042):  # wing screws through the clamp
        verts += add_screw_head(bm, (sx, -0.016, z_clamp), (0.0, -1.0, 0.0), 0.006, mat_idx=IRON)
        verts += add_rounded_box(
            bm,
            (sx, -0.022, z_clamp),
            AXES,
            (0.022, 0.004, 0.007),
            radius=0.0018,
            segments=2,
            mat_idx=IRON,
        )
    # Strands: two rows hanging from the clamp and fanning onto the floor.
    for row, (yy, n) in enumerate(((-0.008, 13), (0.008, 12))):
        for i in range(n):
            f = (i + 0.5 * row) / (n - 1) * 2 - 1
            x0 = 0.052 * f
            x1 = 0.085 * f + 0.010 * math.sin(i * 1.7 + row)
            y1 = yy * 4.0 + 0.020 * math.cos(i * 2.3 + row)
            start = (x0, yy, z_clamp - 0.006)
            end = (x1, y1, 0.004)
            d = [e - s for e, s in zip(end, start, strict=True)]
            length = math.sqrt(sum(c * c for c in d))
            verts += add_lathe_axis(
                bm,
                strand_profile(length, 0.0055),
                origin=start,
                axis=d,
                segments=7,
                mat_idx=CLOTH,
            )
    verts += add_rod(
        bm, (0.0, 0.0, z_clamp), (0.0, 0.0, 1.13), 0.0125, 0.011, end_ease=0.006, mat_idx=WOOD
    )
    return verts


# --- dustpan ------------------------------------------------------------------------------

PAN_HW, PAN_D, PAN_H = 0.120, 0.200, 0.075
PAN_Y_BACK = -0.005


def pan_section() -> list[tuple[float, float]]:
    """Path +X, up Z: s -> -Y (front), t = height. Floor + back in one sheet, rolled top."""
    t = 0.0018
    rb = 0.012  # inside bend radius floor -> back
    pts = [(PAN_D, 0.0), (PAN_D - 0.004, t + 0.0004), (rb + t, t)]
    for k in range(1, 6):
        a = -math.pi / 2 - (math.pi / 2) * k / 6
        pts.append((rb + t + rb * math.cos(a), t + rb + rb * math.sin(a)))
    pts += [(t, PAN_H - 0.006)]
    for k in range(0, 10):  # rolled bead over the top, outward (+Y)
        a = math.pi * k / 9
        pts.append((-0.004 + 0.004 * math.cos(a) + t / 2, PAN_H - 0.004 + 0.004 * math.sin(a)))
    pts += [(0.0, PAN_H - 0.008), (0.0, rb + t)]
    for k in range(1, 6):
        a = math.pi + (math.pi / 2) * k / 6
        pts.append((rb + t + (rb + t) * math.cos(a), rb + t + (rb + t) * math.sin(a)))
    return pts


def _dustpan(bm) -> None:
    x0, x1 = -PAN_HW, PAN_HW
    xs = [x0 + (x1 - x0) * k / 6 for k in range(7)]
    add_sweep(bm, pan_section(), [(x, PAN_Y_BACK, 0.0) for x in xs], end_ease=0.0, mat_idx=IRON)
    # Cheeks: sheet triangles from the back bead down to the front lip.
    yb, yf = PAN_Y_BACK, PAN_Y_BACK - PAN_D
    outline = [(yb, 0.003), (yb, PAN_H - 0.006), (yb - 0.06, PAN_H - 0.016), (yf + 0.01, 0.010)]
    for sx in (-1.0, 1.0):
        rings = [[(sx * (PAN_HW - 0.001 + dx), y, z) for y, z in outline] for dx in (0.0, 0.0018)]
        add_loft(bm, rings, mat_idx=IRON)
    # Socket on the back and a wooden handle rising toward the wall.
    sock = [(0.001, 0.0), (0.016, 0.0), (0.016, 0.004), (0.013, 0.010), (0.013, 0.055)]
    sock += [(0.0145, 0.058), (0.012, 0.060), (0.001, 0.060)]
    s0 = (0.0, PAN_Y_BACK + 0.012, PAN_H * 0.55)
    tip = (0.0, PAN_Y_BACK + 0.10, 0.80)
    d = [e - s for e, s in zip(tip, s0, strict=True)]
    add_lathe_axis(bm, ease_polygon_corners(sock, 0.0006), origin=s0, axis=d, mat_idx=IRON)
    add_rod(bm, s0, tip, 0.0115, 0.0105, end_ease=0.006, mat_idx=WOOD)
    add_screw_head(bm, (0.0, PAN_Y_BACK + 0.0015, PAN_H * 0.55), (0, 1, 0), 0.004, mat_idx=IRON)


def _lean_broom(bm) -> None:
    _place(_broom(bm), tilt_x=7.0, tilt_y=-4.0, at=(-0.155, 0.040))


def _lean_mop(bm) -> None:
    _place(_mop(bm), tilt_x=6.0, tilt_y=3.0, at=(-0.020, 0.075))


def _settle(bm) -> None:
    """Drop the group so its lowest point (a splayed straw tip) rests on z = 0."""
    zmin = min(v.co[2] for v in bm.verts)
    for v in bm.verts:
        x, y, z = v.co
        v.co = (x, y, z - zmin)


PARTS = [Part("", SLOTS, (_bucket, _lean_broom, _lean_mop, _dustpan, _settle), uv_scale=2.0)]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
