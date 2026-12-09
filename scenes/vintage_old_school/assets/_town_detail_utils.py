"""Reusable 1980s town architectural & living micro-detail geometry builders.

Builds genuine 3D sculpted draped laundry (shirts, trousers, over-pole quilts),
botanical potted plants with fanned leaf blades and blossoms, enamel washbasins,
hanging dried chili/corn strings, slatted wooden crates, and domed bamboo birdcages.
"""

from __future__ import annotations

import math

import bmesh
from mathutils import Euler, Matrix, Vector

from scenes.vintage_old_school.assets._geo_utils import (
    add_box,
    add_box_bottom,
    add_cylinder,
    add_lathe,
    add_sphere,
)


def _add_thick_cloth_grid(
    bm: bmesh.types.BMesh,
    grid: list[list[Vector]],
    thick_dirs: list[list[Vector]],
    thickness: float,
    mat_idx: int,
) -> None:
    """Turn a `(rows x cols)` grid of 3D points into a watertight manifold cloth shell."""
    rows = len(grid)
    cols = len(grid[0]) if rows > 0 else 0
    if rows < 2 or cols < 2:
        return

    half_t = thickness * 0.5
    front_v: list[list[bmesh.types.BMVert]] = []
    back_v: list[list[bmesh.types.BMVert]] = []

    for r in range(rows):
        fv_row: list[bmesh.types.BMVert] = []
        bv_row: list[bmesh.types.BMVert] = []
        for c in range(cols):
            p = grid[r][c]
            d = thick_dirs[r][c]
            fv_row.append(bm.verts.new(p + d * half_t))
            bv_row.append(bm.verts.new(p - d * half_t))
        front_v.append(fv_row)
        back_v.append(bv_row)

    new_faces: list[bmesh.types.BMFace] = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            new_faces.append(
                bm.faces.new(
                    (front_v[r][c], front_v[r][c + 1], front_v[r + 1][c + 1], front_v[r + 1][c])
                )
            )
            new_faces.append(
                bm.faces.new(
                    (back_v[r][c], back_v[r + 1][c], back_v[r + 1][c + 1], back_v[r][c + 1])
                )
            )

    # Seal outer perimeter seams so the cloth strip is a closed manifold shell
    for c in range(cols - 1):
        new_faces.append(
            bm.faces.new((front_v[0][c], back_v[0][c], back_v[0][c + 1], front_v[0][c + 1]))
        )
        new_faces.append(
            bm.faces.new((front_v[-1][c], front_v[-1][c + 1], back_v[-1][c + 1], back_v[-1][c]))
        )
    for r in range(rows - 1):
        new_faces.append(
            bm.faces.new((front_v[r][0], front_v[r + 1][0], back_v[r + 1][0], back_v[r][0]))
        )
        new_faces.append(
            bm.faces.new((front_v[r][-1], back_v[r][-1], back_v[r + 1][-1], front_v[r + 1][-1]))
        )

    for f in new_faces:
        f.material_index = mat_idx


def _add_coat_hanger(
    bm: bmesh.types.BMesh,
    pole_pos: tuple[float, float, float],
    width: float,
    mat_hanger: int,
) -> float:
    """Add a wire/wooden hanger hooked over a horizontal X-aligned pole; return shoulder Z."""
    px, py, pz = pole_pos
    # Hook stem + upper curved arc over pole
    add_cylinder(bm, (px, py, pz + 0.015), 0.004, 0.004, 0.048, segments=6, mat_idx=mat_hanger)
    add_cylinder(
        bm,
        (px, py, pz + 0.036),
        0.004,
        0.004,
        0.032,
        segments=6,
        rot_deg=(90.0, 0.0, 0.0),
        mat_idx=mat_hanger,
    )
    add_cylinder(bm, (px, py, pz - 0.022), 0.005, 0.005, 0.044, segments=6, mat_idx=mat_hanger)
    # Sloped triangular hanger shoulder arms
    arm_len = math.hypot(width * 0.44, 0.055)
    tilt = math.degrees(math.atan2(0.055, width * 0.44))
    shoulder_z = pz - 0.068
    for sx in (-1.0, 1.0):
        add_box(
            bm,
            (px + sx * width * 0.22, py, shoulder_z + 0.015),
            (arm_len, 0.012, 0.014),
            rot_deg=(0.0, sx * tilt, 0.0),
            mat_idx=mat_hanger,
        )
    return shoulder_z


def add_sculpted_shirt(
    bm: bmesh.types.BMesh,
    pole_pos: tuple[float, float, float],
    facing_y: float,
    mat_cloth: int,
    mat_hanger: int,
    *,
    scale: float = 1.0,
    phase: float = 0.0,
) -> None:
    """Build a sculpted hanging shirt with coat hanger, pleated billowing torso & angled sleeves."""
    px, py, _ = pole_pos
    shoulder_w = 0.38 * scale
    drop_h = 0.52 * scale
    shoulder_z = _add_coat_hanger(bm, pole_pos, shoulder_w, mat_hanger)
    sway = 1.0 if facing_y >= 0.0 else -1.0

    rows, cols = 7, 7
    grid: list[list[Vector]] = []
    dirs: list[list[Vector]] = []
    for r in range(rows):
        v = r / (rows - 1)  # 0 at collar/shoulders -> 1 at bottom hem
        cur_w = shoulder_w * (0.94 + 0.14 * math.sin(v * math.pi * 0.85))
        # Subtle golden-hour breeze billow toward facing_y
        breeze_y = sway * (0.042 * (v**1.35))
        row_pts: list[Vector] = []
        row_dirs: list[Vector] = []
        for c in range(cols):
            u = (c / (cols - 1)) * 2.0 - 1.0  # -1 .. +1
            collar_dip = 0.032 * scale * (1.0 - v) ** 3 * math.exp(-((u * 3.0) ** 2))
            pleat_y = (0.018 * scale) * v * math.sin(u * math.pi * 2.5 + phase + v * 1.4)
            z = shoulder_z - collar_dip - v * drop_h - 0.012 * scale * math.cos(u * math.pi) * v
            x = px + u * cur_w * 0.5
            y = py + breeze_y + pleat_y
            row_pts.append(Vector((x, y, z)))
            row_dirs.append(Vector((0.0, 1.0, 0.0)))
        grid.append(row_pts)
        dirs.append(row_dirs)

    _add_thick_cloth_grid(bm, grid, dirs, 0.014 * scale, mat_cloth)

    # Left & right angled hanging sleeves with open cuff rims + soft taper
    sleeve_len = 0.34 * scale
    for sx in (-1.0, 1.0):
        ang_rad = math.radians(sx * 24.0)
        sx_base = px + sx * (shoulder_w * 0.48)
        sz_base = shoulder_z - 0.055 * scale
        add_cylinder(
            bm,
            (
                sx_base + sx * math.sin(abs(ang_rad)) * sleeve_len * 0.5,
                py + sway * 0.018 * scale,
                sz_base - math.cos(abs(ang_rad)) * sleeve_len * 0.5,
            ),
            0.038 * scale,
            0.054 * scale,
            sleeve_len,
            segments=12,
            rot_deg=(sway * 5.0, -sx * 24.0, 0.0),
            mat_idx=mat_cloth,
        )
    # Twin tiny wooden clothespins clamping shoulder straps to hanger/pole
    for pin_x in (-shoulder_w * 0.30, shoulder_w * 0.30):
        add_box(bm, (px + pin_x, py, shoulder_z + 0.025), (0.012, 0.022, 0.045), mat_idx=mat_hanger)


def add_sculpted_trousers(
    bm: bmesh.types.BMesh,
    pole_pos: tuple[float, float, float],
    facing_y: float,
    mat_cloth: int,
    mat_hanger: int,
    *,
    scale: float = 1.0,
    phase: float = 0.0,
) -> None:
    """Build sculpted hanging trousers with clip bar, waistband & two separated pleated legs."""
    px, py, pz = pole_pos
    waist_w = 0.32 * scale
    leg_h = 0.72 * scale
    sway = 1.0 if facing_y >= 0.0 else -1.0

    # Hook & flat clip bar
    add_cylinder(bm, (px, py, pz + 0.015), 0.004, 0.004, 0.045, segments=6, mat_idx=mat_hanger)
    top_z = pz - 0.052
    add_box(bm, (px, py, top_z + 0.012), (waist_w + 0.04, 0.018, 0.022), mat_idx=mat_hanger)

    # Waist & hip upper cloth bridge (v = 0 .. 0.24)
    hip_drop = leg_h * 0.24
    hip_grid: list[list[Vector]] = []
    hip_dirs: list[list[Vector]] = []
    for r in range(4):
        v = r / 3.0
        row_pts: list[Vector] = []
        row_dirs: list[Vector] = []
        for c in range(7):
            u = (c / 6.0) * 2.0 - 1.0
            pleat = 0.012 * scale * v * math.sin(u * math.pi * 2.0 + phase)
            row_pts.append(
                Vector(
                    (
                        px + u * waist_w * 0.5,
                        py + sway * 0.012 * v + pleat,
                        top_z - v * hip_drop,
                    )
                )
            )
            row_dirs.append(Vector((0.0, 1.0, 0.0)))
        hip_grid.append(row_pts)
        hip_dirs.append(row_dirs)
    _add_thick_cloth_grid(bm, hip_grid, hip_dirs, 0.018 * scale, mat_cloth)

    # Two distinct pleated trouser legs below hip
    for side in (-1.0, 1.0):
        leg_cx = px + side * waist_w * 0.255
        leg_w = waist_w * 0.44
        l_grid: list[list[Vector]] = []
        l_dirs: list[list[Vector]] = []
        for r in range(6):
            v = r / 5.0
            taper = 1.0 - 0.22 * v
            breeze = sway * (0.045 * (v**1.3) + 0.010 * side * math.sin(v * 2.5 + phase))
            row_pts = []
            row_dirs = []
            for c in range(5):
                u = (c / 4.0) * 2.0 - 1.0
                fold = 0.014 * scale * math.sin(u * math.pi * 1.5 + phase + side)
                row_pts.append(
                    Vector(
                        (
                            leg_cx + side * 0.016 * v + u * leg_w * 0.5 * taper,
                            py + sway * 0.012 + breeze + fold,
                            top_z - hip_drop - v * (leg_h * 0.76),
                        )
                    )
                )
                row_dirs.append(Vector((0.0, 1.0, 0.0)))
            l_grid.append(row_pts)
            l_dirs.append(row_dirs)
        _add_thick_cloth_grid(bm, l_grid, l_dirs, 0.016 * scale, mat_cloth)


def add_sculpted_draped_quilt(
    bm: bmesh.types.BMesh,
    pole_pos: tuple[float, float, float],
    width: float,
    drop_h: float,
    facing_y: float,
    mat_cloth: int,
    *,
    mat_trim: int | None = None,
    phase: float = 0.0,
) -> None:
    """Drape a continuous curved 3D bedsheet/quilt *over* the top of the bamboo laundry pole."""
    px, py, pz = pole_pos
    pole_r = 0.024
    sway = 1.0 if facing_y >= 0.0 else -1.0

    # Parametric arc s in [0..1]: front drop -> curve over pole crown -> back drop
    front_steps = 5
    arc_steps = 4
    back_steps = 4
    total_rows = front_steps + arc_steps + back_steps
    cols = 9

    grid: list[list[Vector]] = []
    dirs: list[list[Vector]] = []
    for ri in range(total_rows):
        if ri < front_steps:
            t = 1.0 - ri / front_steps  # 1 at front hem -> 0 at pole tangent
            base_y = pole_r * sway + sway * 0.042 * (t**1.4)
            base_z = pz - t * drop_h
            normal_dir = Vector((0.0, sway, 0.0))
        elif ri < front_steps + arc_steps:
            t_arc = (ri - front_steps) / max(1, arc_steps - 1)  # 0 (front) -> 1 (back)
            ang = t_arc * math.pi  # 0 .. pi over top of pole
            base_y = sway * pole_r * math.cos(ang)
            base_z = pz + pole_r * math.sin(ang)
            normal_dir = Vector((0.0, sway * math.cos(ang), math.sin(ang))).normalized()
        else:
            t = (ri - front_steps - arc_steps + 1) / back_steps  # 0 -> 1 down back side
            base_y = -pole_r * sway + sway * 0.016 * (t**1.3)
            base_z = pz - t * (drop_h * 0.88)
            normal_dir = Vector((0.0, -sway, 0.0))

        row_pts: list[Vector] = []
        row_dirs: list[Vector] = []
        hang_amt = max(0.0, (pz - base_z) / max(0.2, drop_h))
        for c in range(cols):
            u = (c / (cols - 1)) * 2.0 - 1.0
            wave = 0.022 * hang_amt * math.sin(u * math.pi * 3.0 + phase + hang_amt * 1.1)
            row_pts.append(
                Vector(
                    (
                        px + u * width * 0.5,
                        py + base_y + wave,
                        base_z - 0.012 * hang_amt * math.cos(u * math.pi * 2.0),
                    )
                )
            )
            row_dirs.append(normal_dir)
        grid.append(row_pts)
        dirs.append(row_dirs)

    _add_thick_cloth_grid(bm, grid, dirs, 0.018, mat_cloth)

    # Optional contrasting stitched hem border along front bottom edge + wooden clothespins
    if mat_trim is not None and len(grid) >= 2:
        _add_thick_cloth_grid(bm, grid[:2], dirs[:2], 0.021, mat_trim)
        for clip_u in (-0.36, 0.36):
            add_box(
                bm, (px + clip_u * width, py, pz + 0.036), (0.016, 0.030, 0.052), mat_idx=mat_trim
            )


def add_botanical_flowerpot(
    bm: bmesh.types.BMesh,
    pos: tuple[float, float, float],
    radius: float,
    height: float,
    mat_pot: int,
    mat_leaf: int,
    *,
    mat_flower: int | None = None,
    seed: int = 0,
) -> None:
    """Build a lathed terracotta flowerpot with saucer, soil & fanned 3D leaf blades/blossoms."""
    px, py, pz = pos
    # Ceramic saucer + flared pot profile with rolled upper lip
    add_lathe(
        bm,
        [
            (radius * 0.92, 0.0),
            (radius * 1.02, 0.028),
            (radius * 0.96, 0.032),
            (radius * 0.72, 0.030),
            (radius * 0.96, height * 0.86),
            (radius * 1.06, height * 0.90),
            (radius * 1.06, height),
            (radius * 0.90, height),
            (radius * 0.86, height * 0.84),
        ],
        segments=14,
        center=(px, py, pz),
        close_bottom=True,
        close_top=True,
        mat_idx=mat_pot,
    )

    # Fanned organic 3D leaf fronds emerging from pot center
    soil_z = pz + height * 0.86
    num_leaves = 11
    for li in range(num_leaves):
        az = (2.0 * math.pi * li) / num_leaves + ((seed * 37 + li * 19) % 11) * 0.05
        pitch = 26.0 + ((li * 23 + seed * 13) % 42)
        leaf_len = radius * (1.25 + ((li + seed) % 3) * 0.30)
        leaf_w = radius * 0.42
        rad_p = math.radians(pitch)
        dx = math.cos(az) * math.sin(rad_p)
        dy = math.sin(az) * math.sin(rad_p)
        dz = math.cos(rad_p)
        mid = (
            px + dx * leaf_len * 0.52,
            py + dy * leaf_len * 0.52,
            soil_z + dz * leaf_len * 0.52,
        )
        add_box(
            bm,
            mid,
            (leaf_w, leaf_w * 0.18, leaf_len),
            rot_deg=(0.0, pitch, math.degrees(az)),
            bevel=0.002,
            mat_idx=mat_leaf,
        )

    # Small blooming floral clusters on upper stem tips
    if mat_flower is not None:
        for fi in range(4):
            az = (2.0 * math.pi * fi) / 4.0 + seed * 0.7
            fr = radius * 0.46
            add_sphere(
                bm,
                (
                    px + fr * math.cos(az),
                    py + fr * math.sin(az),
                    soil_z + height * (0.65 + (fi % 2) * 0.18),
                ),
                radius * 0.24,
                u_segments=7,
                v_segments=5,
                mat_idx=mat_flower,
            )


def add_enamel_washbasin(
    bm: bmesh.types.BMesh,
    pos: tuple[float, float, float],
    radius: float,
    mat_body: int,
    mat_rim: int,
    *,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    """Build a flared 1980s enamel washbasin (`搪瓷脸盆`) with rolled contrasting rim."""
    temp = bmesh.new()
    h = radius * 0.46
    add_lathe(
        temp,
        [
            (radius * 0.62, 0.0),
            (radius * 0.92, h * 0.85),
            (radius * 1.00, h * 0.94),
            (radius * 0.88, h * 0.82),
            (radius * 0.58, 0.015),
        ],
        segments=16,
        close_bottom=True,
        close_top=True,
        mat_idx=mat_body,
    )
    add_lathe(
        temp,
        [(radius * 0.96, h * 0.88), (radius * 1.04, h * 0.96), (radius * 0.94, h * 1.02)],
        segments=16,
        mat_idx=mat_rim,
    )

    xf = (
        Matrix.Translation(Vector(pos))
        @ Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
    )
    for v in temp.verts:
        v.co = xf @ v.co
    vmap: dict[bmesh.types.BMVert, bmesh.types.BMVert] = {}
    for v in temp.verts:
        vmap[v] = bm.verts.new(v.co)
    for f in temp.faces:
        nf = bm.faces.new([vmap[v] for v in f.verts])
        nf.material_index = f.material_index
    temp.free()


def add_hanging_chili_or_corn_string(
    bm: bmesh.types.BMesh,
    top_pos: tuple[float, float, float],
    count: int,
    mat_item: int,
    mat_cord: int,
    *,
    is_chili: bool = True,
) -> None:
    """Build a rustic string of sun-drying red chilies or golden corn cobs hung under eaves."""
    tx, ty, tz = top_pos
    span = count * 0.048
    add_cylinder(
        bm, (tx, ty, tz - span * 0.5), 0.004, 0.004, span + 0.04, segments=6, mat_idx=mat_cord
    )
    for i in range(count):
        ang = i * 1.45
        pz = tz - 0.05 - i * 0.044
        off = 0.022 if is_chili else 0.032
        r0, r1, plen = (0.011, 0.003, 0.095) if is_chili else (0.022, 0.015, 0.13)
        add_cylinder(
            bm,
            (tx + off * math.cos(ang), ty + off * math.sin(ang), pz),
            r0,
            r1,
            plen,
            segments=7,
            rot_deg=(48.0 * math.sin(ang), 48.0 * math.cos(ang), 0.0),
            mat_idx=mat_item,
        )


def add_slatted_wood_crate(
    bm: bmesh.types.BMesh,
    pos: tuple[float, float, float],
    size: tuple[float, float, float],
    mat_wood: int,
) -> None:
    """Build an open-top slatted wooden storage crate with corner posts and gapped side planks."""
    cx, cy, zb = pos
    wx, dy, hz = size
    post = 0.028
    # 4 corner posts + bottom deck
    add_box_bottom(bm, cx, cy, zb, wx, dy, 0.018, mat_idx=mat_wood)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_box_bottom(
                bm,
                cx + sx * (wx * 0.5 - post * 0.5),
                cy + sy * (dy * 0.5 - post * 0.5),
                zb,
                post,
                post,
                hz,
                mat_idx=mat_wood,
            )
    # 3 horizontal slatted planks per side
    slat_h = hz * 0.24
    for row_i in range(3):
        sz = zb + 0.03 + row_i * (hz * 0.32)
        for sy in (-1.0, 1.0):
            add_box_bottom(
                bm, cx, cy + sy * (dy * 0.5 - 0.008), sz, wx, 0.014, slat_h, mat_idx=mat_wood
            )
        for sx in (-1.0, 1.0):
            add_box_bottom(
                bm, cx + sx * (wx * 0.5 - 0.008), cy, sz, 0.014, dy, slat_h, mat_idx=mat_wood
            )


def add_bamboo_birdcage(
    bm: bmesh.types.BMesh,
    top_hook_pos: tuple[float, float, float],
    mat_wood: int,
    mat_metal: int,
) -> None:
    """Build a classic 1980s Chinese domed bamboo songbird cage (`画眉鸟笼`)."""
    hx, hy, hz = top_hook_pos
    cage_r = 0.135
    # Top hanging hook + domed brass/bamboo crown cap
    add_cylinder(bm, (hx, hy, hz - 0.045), 0.004, 0.004, 0.09, segments=6, mat_idx=mat_metal)
    add_cylinder(bm, (hx, hy, hz - 0.095), 0.024, 0.014, 0.026, segments=10, mat_idx=mat_wood)
    base_z = hz - 0.42
    # Wooden tray base + horizontal middle & eaves hoop rings
    add_cylinder(
        bm,
        (hx, hy, base_z + 0.022),
        cage_r + 0.01,
        cage_r + 0.005,
        0.044,
        segments=14,
        mat_idx=mat_wood,
    )
    for rz, rr in (
        (base_z + 0.14, cage_r),
        (base_z + 0.24, cage_r * 0.96),
        (base_z + 0.30, cage_r * 0.65),
    ):
        add_lathe(
            bm,
            [(rr - 0.004, rz - 0.005), (rr + 0.005, rz), (rr - 0.004, rz + 0.005)],
            segments=14,
            center=(hx, hy, 0.0),
            mat_idx=mat_wood,
        )
    # 10 vertical slender bamboo ribs tapering toward top crown
    for bi in range(10):
        ang = (2.0 * math.pi * bi) / 10.0
        add_cylinder(
            bm,
            (hx + cage_r * math.cos(ang), hy + cage_r * math.sin(ang), base_z + 0.14),
            0.003,
            0.003,
            0.22,
            segments=5,
            mat_idx=mat_wood,
        )
        add_cylinder(
            bm,
            (
                hx + cage_r * 0.56 * math.cos(ang),
                hy + cage_r * 0.56 * math.sin(ang),
                base_z + 0.285,
            ),
            0.003,
            0.003,
            0.115,
            segments=5,
            rot_deg=(-46.0 * math.sin(ang), 46.0 * math.cos(ang), 0.0),
            mat_idx=mat_wood,
        )
    # Interior horizontal wooden perch rod
    add_cylinder(
        bm,
        (hx, hy, base_z + 0.13),
        0.005,
        0.005,
        cage_r * 1.85,
        segments=6,
        rot_deg=(0.0, 90.0, 0.0),
        mat_idx=mat_wood,
    )


POLE_R = 0.015


def add_draped_cloth(
    bm: bmesh.types.BMesh,
    x0: float,
    width: float,
    pole: tuple[float, float],
    hang: tuple[float, float],
    th: float,
    mat: int,
    seed: float,
    *,
    peg_mat: int = 0,
    pole_r: float | None = None,
) -> None:
    """A quilt / towel thrown over the bamboo pole: front and back flaps of different length
    wrapped round the pole, with hanging folds that grow toward the hems; two wooden pegs."""
    y_pole, z_pole = pole
    R = (POLE_R if pole_r is None else pole_r) + th + 0.002
    section: list[tuple[float, float, float]] = []  # (y, z, fold weight) street side first
    n_hang = 8
    hf, hb = hang
    for k in range(n_hang + 1):
        f = 1.0 - k / n_hang  # 1 at the front hem .. 0 at the pole
        section.append((y_pole - R - 0.03 * f * f, z_pole - hf * f, f))
    for k in range(1, 6):
        a = math.pi * (1.0 - k / 6)
        section.append((y_pole + R * math.cos(a), z_pole + R * math.sin(a), 0.0))
    for k in range(n_hang + 1):
        f = k / n_hang
        section.append((y_pole + R + 0.02 * f * f, z_pole - hb * f, f))
    n_x = max(12, round(width / 0.022))
    rows = []
    for idx, (y, z, f) in enumerate(section):
        side = -1.0 if idx <= n_hang else 1.0
        row = []
        for j in range(n_x + 1):
            x = x0 + width * j / n_x
            fold = 0.018 * f * math.sin(2 * math.pi * (x - x0) / 0.19 + seed)
            row.append((x, y + side * fold, z - 0.01 * f * math.sin(3.1 * x + seed)))
        rows.append(row)
    from blender_lib.craft_kit import add_rounded_box
    from blender_lib.kits.building_parts import cloth_sheet
    from blender_lib.kits.pieces import AXES_XYZ

    cloth_sheet(bm, rows, th, mat)
    for x in (x0 + 0.06, x0 + width - 0.06):
        add_rounded_box(
            bm,
            (x, y_pole, z_pole + R + 0.012),
            AXES_XYZ,
            (0.012, 0.022, 0.05),
            radius=0.004,
            mat_idx=peg_mat,
        )


def recentre_on_origin(bm: bmesh.types.BMesh, origin: tuple[float, float, float]) -> None:
    """Move props laid out in a building frame by the spec's ``origin`` (the asset's bottom
    centre in that frame) and refuse to continue if the bbox no longer agrees with it, so the
    asset and its placement in the parent (``tools/asset_split``) never drift apart."""
    ox, oy, oz = (float(v) for v in origin)
    for v in bm.verts:
        v.co.x -= ox
        v.co.y -= oy
        v.co.z -= oz
    lo = [min(v.co[i] for v in bm.verts) for i in range(3)]
    hi = [max(v.co[i] for v in bm.verts) for i in range(3)]
    off = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2])
    size = tuple(round(hi[i] - lo[i], 3) for i in range(3))
    if max(abs(c) for c in off) > 0.02:
        new = tuple(round(o + d, 3) for o, d in zip((ox, oy, oz), off, strict=True))
        raise RuntimeError(
            f"street_life origin drifted: bbox bottom centre {off} in the asset frame; set the "
            f"spec's street_life origin to {new} (dims {size})"
        )
