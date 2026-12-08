"""Shared masonry grammar for the school's exterior shell (Cam_04 long-block facade).

Every wall builder here works in the same local frame as ``ext_facade_wall_bay_l1``: the wall
runs along +Y, its exterior face is -X (``x = -thickness / 2``), z = 0 at the bottom. End walls
that face -Y build in this frame and rotate the finished bmesh by +90 deg about Z.

Pieces: laid Flemish-bond brickwork with openings (``craft_kit.add_brick_wall``), a weathered
stone sill with drip groove and horns, a moulded stone lintel bearing into the piers with a
tapered keystone, and the ogee belt course that caps each storey.
"""

from __future__ import annotations

from collections.abc import Sequence

from blender_lib.craft_kit import (
    add_brick_wall,
    add_loft,
    add_sweep,
    ease_polygon_corners,
    molding_profile,
    rounded_rect_profile,
)

WALL_T = 0.24
FACE_X = -WALL_T * 0.5
STOREY_H = 3.60
BELT_H = 0.18
SILL_Z, HEAD_Z, OPEN_W = 0.85, 2.65, 1.80
_UP = (0.0, 0.0, 1.0)  # sweeps run along -Y, so the profile depth s = (-Y) x Z = -X (outward)


def stone_run(
    bm, profile, y0: float, y1: float, z: float, back_x: float, mat: int, *, ease: float = 0.004
) -> None:
    """Horizontal stone member from y1 down to y0 with its back face at `back_x`."""
    add_sweep(bm, profile, [(back_x, y1, z), (back_x, y0, z)], up=_UP, end_ease=ease, mat_idx=mat)


def lintel_section() -> list[tuple[float, float]]:
    """Stone lintel: chamfered soffit arris, flat face, small weathered drip on top."""
    loop = [
        (0.0, 0.0),
        (0.030, 0.0),
        (0.042, 0.012),
        (0.042, 0.150),
        (0.050, 0.156),
        (0.050, 0.166),
        (0.036, 0.180),
        (0.0, 0.180),
    ]
    return ease_polygon_corners(loop, 0.0025)


def _inset(ring, d: float):
    cx = sum(p[0] for p in ring) / len(ring)
    cy = sum(p[1] for p in ring) / len(ring)
    return [(cx + (p[0] - cx) * (1 - d), cy + (p[1] - cy) * (1 - d), p[2]) for p in ring]


def add_keystone(bm, yc: float, z: float, mat: int, *, face_x: float = FACE_X) -> None:
    """Tapered keystone (wider at the top) proud of the lintel, with chamfered ends."""
    rings = []
    for zz, w in ((z - 0.025, 0.11), (z + 0.205, 0.15)):
        prof = rounded_rect_profile(0.065, w, 0.006, segments=3, center=(face_x - 0.006, yc))
        rings.append([(x, y, zz) for x, y in prof])
    b, t = rings
    add_loft(
        bm,
        [
            [(x, y, zz - 0.006) for x, y, zz in _inset(b, 0.12)],
            b,
            t,
            [(x, y, zz + 0.006) for x, y, zz in _inset(t, 0.10)],
        ],
        cap=True,
        mat_idx=mat,
    )


def add_window_dressings(
    bm,
    yc: float,
    stone: int,
    *,
    open_w: float = OPEN_W,
    sill_z: float = SILL_Z,
    head_z: float = HEAD_Z,
    keystone: bool = True,
) -> None:
    """Drip sill with horns, lintel bearing 120 mm into the piers, optional keystone."""
    sill = molding_profile("drip_sill", 0.095, 0.075, samples=10)
    half = open_w * 0.5
    stone_run(bm, sill, yc - half - 0.06, yc + half + 0.06, sill_z - 0.075, FACE_X + 0.040, stone)
    stone_run(
        bm, lintel_section(), yc - half - 0.12, yc + half + 0.12, head_z, FACE_X + 0.020, stone
    )
    if keystone:
        add_keystone(bm, yc, head_z, stone)


def add_belt_course(bm, y0: float, y1: float, z_top: float, stone: int) -> None:
    """Ogee string course with its top at `z_top`, plus mortar backing that closes the wall top."""
    belt = molding_profile("ogee", 0.055, BELT_H, samples=14)
    stone_run(bm, belt, y0, y1, z_top - BELT_H, FACE_X + 0.015, stone, ease=0.0)
    ring = rounded_rect_profile(
        WALL_T - 0.008, y1 - y0, 0.0005, segments=1, center=(0.004, 0.5 * (y0 + y1))
    )
    add_loft(
        bm,
        [[(x, y, z_top - BELT_H + 0.02) for x, y in ring], [(x, y, z_top) for x, y in ring]],
        cap=True,
        mat_idx=stone,
    )


def add_brick_field(
    bm,
    y0: float,
    width: float,
    height: float,
    openings: Sequence[tuple[float, float, float, float]],
    brick: int,
    mortar: int,
    *,
    z0: float = 0.0,
    seed: int = 11,
) -> None:
    """Flemish-bond brickwork from (y0, z0); `openings` are (u0, u1, z0, z1) in wall coordinates."""
    add_brick_wall(
        bm,
        origin=(FACE_X, y0, z0),
        along=(0.0, 1.0, 0.0),
        outward=(-1.0, 0.0, 0.0),
        width=width,
        height=height,
        thickness=WALL_T,
        brick_mat=brick,
        mortar_mat=mortar,
        openings=list(openings),
        bond="flemish",
        jitter_seed=seed,
    )


def add_windowed_storey(
    bm,
    y0: float,
    bay_centres: Sequence[float],
    width: float,
    brick: int,
    stone: int,
    *,
    z0: float = 0.0,
    seed: int = 11,
) -> None:
    """One storey of brickwork with a 1.8 x 1.8 window per bay, dressings and the belt course."""
    half = OPEN_W * 0.5
    openings = [(c - half - y0, c + half - y0, SILL_Z, HEAD_Z) for c in bay_centres]
    add_brick_field(
        bm, y0, width, STOREY_H - BELT_H + 0.02, openings, brick, stone, z0=z0, seed=seed
    )
    for c in bay_centres:
        add_window_dressings(bm, c, stone, sill_z=z0 + SILL_Z, head_z=z0 + HEAD_Z)
    add_belt_course(bm, y0, y0 + width, z0 + STOREY_H, stone)
