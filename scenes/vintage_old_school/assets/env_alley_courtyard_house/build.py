"""Standalone asset builder: env_alley_courtyard_house, craft_kit (P6c-5).

1980s mountain-county single-storey red-brick courtyard house (老县城瓦房平房院落), front
toward +Y (the alley side, as placed in the manifest). Coursed brick walls laid in
alternating corner bond with real window and door openings, concrete sills and lintels,
green-painted steel casements with glass, curtains, iron bars and opened timber shutters,
dark rooms behind (one window and the door transom warmly lit), a stepped-jamb front door
with panelled leaves, Spring Festival couplets, a 福 diamond, brass ring knockers and a slide
latch; stepped brick gables, a clay-tile roof with tile ribs, a ridge roll, verge boards,
rafter tails, gutters and downpipes, a brick chimney with a flue pot, a louvred dormer vent
and a TV aerial; a tile-roofed timber porch on turned posts with knee braces and a bulkhead
lamp; a porch vignette (stool, tea table and teapot, red paper lantern, potted flowers,
pickle vats, a vegetable crate with an enamel basin, chili strings, a bamboo birdcage); a
bamboo laundry pole with a quilt, a shirt and trousers; a coal lean-to with briquettes; and
spare roof tiles leaning on the west gable.

Slots (lookdev assigns by index, order kept from the old mesh): 0 brick, 1 concrete, 2 green
paint, 3 glass, 4 roof tile, 5 timber, 6 plaster, 7 iron, 8 laundry blue, 9 laundry coral,
10 cream linen, 11 terracotta, 12 foliage, 13 blossom / chili red, 14 dark room, 15 lit
room, 16 porch bulb, 17 brass, 18 couplet red.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scenes.vintage_old_school.assets._craft_prop import (  # noqa: E402
    Part,
    blob,
    box,
    cbox,
    hash01,
    lathe,
    leaf_cluster,
    ring,
    rod,
    rot_axes,
    run,
    sweep,
)

ASSET_ID = "env_alley_courtyard_house"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
SLOTS = [
    "SLOT_BRICK_RED",
    "SLOT_CONCRETE_AGED",
    "SLOT_DADO_GREEN",
    "SLOT_CHALKBOARD",
    "SLOT_ROOF_TILE",
    "SLOT_WOOD_DESK",
    "SLOT_WALL_PLASTER",
    "SLOT_METAL_IRON",
    "SLOT_FABRIC_CURTAIN",
    "SLOT_BRICK_RED",
    "SLOT_WALL_PLASTER",
    "SLOT_BRICK_RED",
    "SLOT_FOLIAGE_LEAF",
    "SLOT_BRICK_RED",
    "SLOT_CHALKBOARD",
    "SLOT_WALL_PLASTER",
    "SLOT_WALL_PLASTER",
    "SLOT_METAL_IRON",
    "SLOT_BRICK_RED",
]
(
    BRICK,
    CONC,
    GREEN,
    GLASS,
    TILE,
    WOOD,
    PLASTER,
    IRON,
    SKY,
    CORAL,
    CREAM,
    POT,
    LEAF,
    BLOSSOM,
    DARK,
    LIT,
    BULB,
    BRASS,
    COUPLET,
) = range(19)

WX, DY = 11.5, 8.2  # wall footprint
T = 0.24  # wall thickness
Z_BASE, CH, N_COURSE = 0.42, 0.14, 20  # brick courses from the plinth to the cornice
WALL_H, ROOF_H = 3.4, 1.85
FY = DY / 2.0  # front (+Y) wall face
WIN_X = (-3.6, -1.35, 1.65, 3.85)
WIN_Z0, WIN_Z1, WIN_W = 0.98, 2.38, 1.3
DOOR_X, DOOR_W, DOOR_Z1 = 0.15, 1.12, 2.38
LINTEL = 0.14
HALF_Y = (DY + 1.0) / 2.0
PITCH = math.degrees(math.atan2(ROOF_H, HALF_Y))
RIDGE_Z = WALL_H + ROOF_H


def roof_z(y: float) -> float:
    """Top of the main roof slab above plan position ``y``."""
    return RIDGE_Z + 0.07 - abs(y) * ROOF_H / HALF_Y


# ------------------------------------------------------------------ walls


def _holes(side: float) -> list[tuple[float, float, float, float]]:
    out = [(x - WIN_W / 2, x + WIN_W / 2, WIN_Z0, WIN_Z1 + LINTEL) for x in WIN_X]
    out.append((DOOR_X - DOOR_W / 2, DOOR_X + DOOR_W / 2, Z_BASE, DOOR_Z1 + LINTEL))
    return out


def _runs(lo, hi, holes, z0, z1) -> list[tuple[float, float]]:
    runs = [(lo, hi)]
    for a, b, hz0, hz1 in holes:
        if hz0 < z1 - 1e-6 and hz1 > z0 + 1e-6:
            cut = []
            for u, v in runs:
                if b <= u or a >= v:
                    cut.append((u, v))
                    continue
                if a > u:
                    cut.append((u, a))
                if b < v:
                    cut.append((b, v))
            runs = cut
    return [(u, v) for u, v in runs if v - u > 0.02]


def _walls(bm) -> None:
    box(bm, 0.0, 0.0, 0.0, WX + 0.18, DY + 0.18, Z_BASE, r=0.02, mat=CONC)
    for k in range(N_COURSE):
        z0 = Z_BASE + k * CH
        sides_full = k % 2 == 0  # corner bond: courses alternate which wall runs through
        for s in (-1.0, 1.0):
            lo, hi = (-WX / 2 + T, WX / 2 - T) if sides_full else (-WX / 2, WX / 2)
            for u, v in _runs(lo, hi, _holes(s), z0, z0 + CH):
                box(bm, (u + v) / 2, s * (FY - T / 2), z0, v - u, T, CH, r=0.012, mat=BRICK)
            ylo, yhi = (-FY, FY) if sides_full else (-FY + T, FY - T)
            box(bm, s * (WX / 2 - T / 2), (ylo + yhi) / 2, z0, T, yhi - ylo, CH, r=0.012, mat=BRICK)
    zc = Z_BASE + N_COURSE * CH
    box(bm, 0.0, 0.0, zc, WX + 0.14, DY + 0.14, WALL_H - zc, r=0.015, mat=CONC)
    for s in (-1.0, 1.0):  # stepped brick gables
        gx = s * (WX / 2 - 0.12)
        for gi in range(13):
            frac = (gi + 0.5) / 13.0
            box(
                bm,
                gx,
                0.0,
                WALL_H + gi * ROOF_H / 13.0,
                T,
                DY * (1.0 - frac * 0.94),
                ROOF_H / 13.0,
                r=0.012,
                mat=BRICK,
            )


def _window(bm, x: float, s: float, k: int) -> None:
    face = s * FY
    box(bm, x, face, WIN_Z0 - 0.08, WIN_W + 0.2, 0.2, 0.08, r=0.012, mat=CONC)  # sill
    box(bm, x, s * (FY - T / 2), WIN_Z1, WIN_W + 0.2, T + 0.02, LINTEL, r=0.012, mat=CONC)
    lit = s > 0 and k == 2
    box(
        bm,
        x,
        s * (FY - T + 0.006),
        WIN_Z0,
        WIN_W,
        0.012,
        WIN_Z1 - WIN_Z0,
        r=0.002,
        mat=LIT if lit else DARK,
    )
    gy = s * (FY - 0.12)
    box(bm, x, gy, WIN_Z0, WIN_W - 0.04, 0.008, WIN_Z1 - WIN_Z0, r=0.002, mat=GLASS)
    fy = s * (FY - 0.1)
    h = WIN_Z1 - WIN_Z0
    for dx in (-WIN_W / 2 + 0.03, -0.0, WIN_W / 2 - 0.03):
        box(bm, x + dx, fy, WIN_Z0, 0.05, 0.05, h, r=0.008, mat=GREEN)
    for z in (WIN_Z0, WIN_Z0 + 0.86, WIN_Z1 - 0.05):
        box(bm, x, fy, z, WIN_W, 0.05, 0.05, r=0.008, mat=GREEN)
    for dx in (-0.33, 0.33):
        box(bm, x + dx, fy, WIN_Z0, 0.03, 0.035, 0.86, r=0.006, mat=GREEN)
    if s < 0:
        return
    for c in (-1.0, 1.0):  # curtains gathered at the sides
        for f in range(3):
            box(
                bm,
                x + c * (0.47 - f * 0.07),
                s * (FY - 0.17),
                WIN_Z0 + 0.04,
                0.07,
                0.03,
                h - 0.1,
                r=0.012,
                mat=CREAM,
            )
    for b in range(5):  # security bars
        bx = x - 0.48 + b * 0.24
        rod(
            bm,
            (bx, face + 0.04, WIN_Z0 + 0.02),
            (bx, face + 0.04, WIN_Z1 - 0.02),
            0.009,
            seg=6,
            mat=IRON,
        )
    for z in (WIN_Z0 + 0.25, WIN_Z1 - 0.25):
        box(bm, x, face + 0.04, z, WIN_W - 0.1, 0.02, 0.025, r=0.006, mat=IRON)
    for c in (-1.0, 1.0):  # opened louvred shutters on hinges
        ax = rot_axes(0.0, 0.0, c * 12.0)
        cx = x + c * (WIN_W / 2 + 0.33)
        cy = face + 0.07
        for sx in (-0.28, 0.28):
            cbox(
                bm,
                (cx + sx, cy, (WIN_Z0 + WIN_Z1) / 2),
                (0.06, 0.04, h),
                r=0.008,
                mat=WOOD,
                axes=ax,
            )
        for z in (WIN_Z0 + 0.02, WIN_Z1 - 0.06):
            cbox(bm, (cx, cy, z + 0.02), (0.62, 0.04, 0.06), r=0.008, mat=WOOD, axes=ax)
        for j in range(10):
            z = WIN_Z0 + 0.14 + j * 0.115
            cbox(
                bm,
                (cx, cy, z),
                (0.52, 0.012, 0.075),
                r=0.004,
                mat=WOOD,
                axes=rot_axes(25.0, 0.0, c * 12.0),
            )
        for z in (WIN_Z0 + 0.2, WIN_Z1 - 0.2):
            ring(
                bm,
                0.015,
                0.008,
                (x + c * (WIN_W / 2 + 0.02), face + 0.03, z),
                seg=8,
                tseg=2,
                mat=IRON,
            )


def _openings(bm) -> None:
    for s in (-1.0, 1.0):
        for k, x in enumerate(WIN_X):
            _window(bm, x, s, k)
        box(
            bm, DOOR_X, s * (FY - T / 2), DOOR_Z1, DOOR_W + 0.3, T + 0.02, LINTEL, r=0.012, mat=CONC
        )
        box(
            bm,
            DOOR_X,
            s * (FY - T + 0.006),
            Z_BASE,
            DOOR_W,
            0.012,
            DOOR_Z1 - Z_BASE,
            r=0.002,
            mat=DARK,
        )
        for step in range(2):  # two-step concrete stoop
            box(
                bm,
                DOOR_X,
                s * (FY + 0.38 - step * 0.2),
                step * 0.21,
                1.5,
                0.76 - step * 0.4,
                0.21,
                r=0.015,
                mat=CONC,
            )
    # back door: a plain boarded leaf in a timber frame
    by = -(FY - 0.1)
    box(bm, DOOR_X, by, Z_BASE, DOOR_W - 0.06, 0.05, DOOR_Z1 - Z_BASE - 0.04, r=0.006, mat=WOOD)
    for k in range(7):
        box(
            bm,
            DOOR_X - 0.45 + k * 0.15,
            by - 0.03,
            Z_BASE + 0.02,
            0.012,
            0.012,
            DOOR_Z1 - Z_BASE - 0.1,
            r=0.004,
            mat=WOOD,
        )
    for z in (Z_BASE + 0.3, DOOR_Z1 - 0.4):
        box(bm, DOOR_X, by - 0.035, z, DOOR_W - 0.16, 0.025, 0.1, r=0.006, mat=WOOD)
    rod(bm, (DOOR_X + 0.4, by - 0.06, 1.2), (DOOR_X + 0.4, by - 0.11, 1.2), 0.015, seg=6, mat=IRON)


def _front_door(bm) -> None:
    for d in (-1.0, 1.0):  # stepped brick jambs and couplets
        jx = DOOR_X + d * (DOOR_W / 2 + 0.08)
        box(bm, jx, FY + 0.03, Z_BASE, 0.16, 0.06, DOOR_Z1 - Z_BASE + LINTEL, r=0.01, mat=BRICK)
        box(bm, jx, FY + 0.064, 0.62, 0.11, 0.008, 1.48, r=0.002, mat=COUPLET)
    box(bm, DOOR_X, FY + 0.04, DOOR_Z1 + 0.02, 0.7, 0.008, 0.1, r=0.002, mat=COUPLET)  # 横批
    leaf_top = 2.0
    for k, lx in enumerate((DOOR_X - 0.275, DOOR_X + 0.275)):
        ly = FY - 0.1
        box(bm, lx, ly, Z_BASE, 0.54, 0.05, leaf_top - Z_BASE, r=0.006, mat=WOOD)
        for z in (Z_BASE + 0.02, 1.0, leaf_top - 0.1):  # rails and stiles frame the panels
            box(bm, lx, ly + 0.03, z, 0.52, 0.016, 0.08, r=0.004, mat=WOOD)
        for sx in (-0.23, 0.23):
            box(
                bm,
                lx + sx,
                ly + 0.03,
                Z_BASE + 0.02,
                0.06,
                0.016,
                leaf_top - Z_BASE - 0.04,
                r=0.004,
                mat=WOOD,
            )
        for z0, z1 in ((Z_BASE + 0.12, 0.98), (1.1, leaf_top - 0.12)):  # raised fielded panels
            box(bm, lx, ly + 0.028, z0, 0.34, 0.012, z1 - z0, r=0.01, seg=3, mat=WOOD)
        cbox(
            bm,
            (lx, ly + 0.04, 1.55),
            (0.15, 0.006, 0.15),
            r=0.002,
            mat=COUPLET,
            axes=rot_axes(0.0, 45.0, 0.0),
        )
        kx = lx + (0.14 if k == 0 else -0.14)
        lathe(
            bm,
            [(0.004, 0.0), (0.03, 0.0), (0.03, 0.006), (0.018, 0.014), (0.004, 0.016)],
            (kx, ly + 0.025, 1.1),
            axis=(0.0, 1.0, 0.0),
            seg=12,
            mat=BRASS,
        )
        ring(
            bm, 0.032, 0.007, (kx, ly + 0.05, 1.07), axis=(0.0, 1.0, 0.0), seg=14, tseg=2, mat=BRASS
        )
    box(bm, DOOR_X, FY - 0.06, 0.98, 0.1, 0.03, 0.04, r=0.006, mat=IRON)  # slide latch
    rod(
        bm, (DOOR_X - 0.08, FY - 0.04, 1.0), (DOOR_X + 0.08, FY - 0.04, 1.0), 0.008, seg=6, mat=IRON
    )
    # transom: rail, glass, muntins, lit hall behind
    box(bm, DOOR_X, FY - 0.1, leaf_top, DOOR_W, 0.06, 0.05, r=0.008, mat=WOOD)
    box(
        bm,
        DOOR_X,
        FY - 0.13,
        leaf_top + 0.05,
        DOOR_W - 0.04,
        0.008,
        DOOR_Z1 - leaf_top - 0.05,
        r=0.002,
        mat=GLASS,
    )
    box(
        bm,
        DOOR_X,
        FY - T + 0.02,
        leaf_top + 0.05,
        DOOR_W,
        0.012,
        DOOR_Z1 - leaf_top - 0.05,
        r=0.002,
        mat=LIT,
    )
    for mx in (-0.37, 0.0, 0.37):
        box(
            bm,
            DOOR_X + mx,
            FY - 0.1,
            leaf_top + 0.05,
            0.035,
            0.04,
            DOOR_Z1 - leaf_top - 0.05,
            r=0.006,
            mat=GREEN,
        )
    box(bm, -0.85, FY + 0.012, 1.92, 0.26, 0.025, 0.15, r=0.006, mat=PLASTER)  # house number
    # bulkhead lamp over the door
    rod(bm, (DOOR_X, FY, 2.66), (DOOR_X, FY + 0.16, 2.66), 0.014, seg=6, mat=IRON)
    lathe(
        bm,
        [(0.004, 0.1), (0.03, 0.1), (0.11, 0.02), (0.115, 0.0), (0.1, 0.0), (0.004, 0.07)],
        (DOOR_X, FY + 0.2, 2.56),
        seg=14,
        mat=IRON,
    )
    lathe(
        bm,
        [(0.004, 0.0), (0.035, 0.01), (0.045, 0.05), (0.03, 0.085), (0.004, 0.09)],
        (DOOR_X, FY + 0.2, 2.5),
        seg=12,
        mat=BULB,
    )


# ------------------------------------------------------------------ roof


def _roof(bm) -> None:
    roof_w = WX + 0.85
    slope = math.hypot(HALF_Y, ROOF_H)
    for s in (-1.0, 1.0):
        ax = rot_axes(-s * PITCH, 0.0, 0.0)
        cbox(
            bm,
            (0.0, s * HALF_Y / 2, WALL_H + ROOF_H / 2),
            (roof_w, slope + 0.12, 0.14),
            r=0.02,
            mat=TILE,
            axes=ax,
        )
        n = 28
        for i in range(n + 1):  # tile ribs
            x = -roof_w / 2 + 0.05 + i * (roof_w - 0.1) / n
            rod(
                bm,
                (x, s * 0.15, roof_z(0.15) + 0.02),
                (x, s * (HALF_Y + 0.02), roof_z(HALF_Y + 0.02) + 0.02),
                0.04,
                seg=6,
                mat=TILE,
            )
        for i in range(13):  # rafter tails under the eaves
            x = -WX / 2 + 0.35 + i * (WX - 0.7) / 12
            cbox(
                bm,
                (x, s * (FY + 0.26), WALL_H - 0.02),
                (0.06, 0.52, 0.08),
                r=0.01,
                mat=WOOD,
                axes=ax,
            )
        gy, gz = s * (HALF_Y + 0.08), WALL_H - 0.1
        rod(bm, (-roof_w / 2 + 0.05, gy, gz), (roof_w / 2 - 0.05, gy, gz), 0.06, seg=8, mat=IRON)
        for gx in (-1.0, 1.0):  # downpipes with shoes
            px = gx * (WX / 2 + 0.06)
            rod(bm, (px, gy, gz), (px, s * (FY + 0.1), gz - 0.3), 0.04, seg=8, mat=IRON)
            rod(
                bm,
                (px, s * (FY + 0.1), gz - 0.3),
                (px, s * (FY + 0.1), 0.25),
                0.04,
                seg=8,
                mat=IRON,
            )
            rod(bm, (px, s * (FY + 0.1), 0.25), (px, s * (FY + 0.25), 0.1), 0.04, seg=8, mat=IRON)
            for z in (1.0, 2.2):
                ring(bm, 0.05, 0.012, (px, s * (FY + 0.1), z), seg=10, tseg=2, mat=IRON)
        for gx in (-1.0, 1.0):  # verge boards
            cbox(
                bm,
                (gx * (WX / 2 + 0.33), s * HALF_Y / 2, WALL_H + ROOF_H / 2 + 0.02),
                (0.14, slope + 0.16, 0.2),
                r=0.015,
                mat=CONC,
                axes=ax,
            )
    rod(
        bm,
        (-roof_w / 2, 0.0, RIDGE_Z + 0.1),
        (roof_w / 2, 0.0, RIDGE_Z + 0.1),
        0.12,
        seg=10,
        mat=TILE,
    )
    for gx in (-1.0, 1.0):  # ridge end ornaments
        lathe(
            bm,
            [(0.004, 0.0), (0.14, 0.0), (0.16, 0.12), (0.08, 0.26), (0.004, 0.3)],
            (gx * roof_w / 2, 0.0, RIDGE_Z + 0.02),
            seg=10,
            mat=TILE,
        )
    # chimney with a flue pot
    cx, cy = 3.4, -1.2
    for k in range(13):
        box(bm, cx, cy, roof_z(cy) - 0.2 + k * 0.14, 0.55, 0.55, 0.14, r=0.012, mat=BRICK)
    ctop = roof_z(cy) - 0.2 + 13 * 0.14
    box(bm, cx, cy, ctop, 0.68, 0.68, 0.1, r=0.015, mat=CONC)
    lathe(
        bm,
        [(0.11, 0.0), (0.14, 0.0), (0.12, 0.3), (0.13, 0.34), (0.1, 0.34)],
        (cx, cy, ctop + 0.1),
        seg=12,
        mat=POT,
    )
    # louvred dormer vent on the front slope
    dx, dy = -0.8, 1.25
    dz = roof_z(dy + 0.4) - 0.1
    box(bm, dx, dy, roof_z(dy) - 0.3, 0.96, 0.88, dz + 0.65 - roof_z(dy) + 0.3, r=0.015, mat=BRICK)
    box(bm, dx, dy + 0.45, dz + 0.05, 0.76, 0.04, 0.5, r=0.008, mat=WOOD)
    for k in range(4):
        cbox(
            bm,
            (dx, dy + 0.48, dz + 0.14 + k * 0.11),
            (0.7, 0.04, 0.022),
            r=0.006,
            mat=WOOD,
            axes=rot_axes(28.0, 0.0, 0.0),
        )
    for d in (-1.0, 1.0):
        cbox(
            bm,
            (dx + d * 0.28, dy, dz + 0.8),
            (0.62, 1.04, 0.06),
            r=0.01,
            mat=TILE,
            axes=rot_axes(0.0, d * 24.0, 0.0),
        )
    # TV aerial
    ax_, ay_ = -2.6, 0.25
    base = roof_z(ay_)
    rod(bm, (ax_, ay_, base - 0.1), (ax_, ay_, base + 1.6), 0.02, r1=0.015, seg=8, mat=IRON)
    rod(bm, (ax_ - 0.6, ay_, base + 1.5), (ax_ + 0.6, ay_, base + 1.5), 0.012, seg=6, mat=IRON)
    for k in range(5):
        ex = ax_ - 0.5 + k * 0.25
        w = 0.36 - k * 0.04
        rod(bm, (ex, ay_ - w, base + 1.5), (ex, ay_ + w, base + 1.5), 0.007, seg=6, mat=IRON)
    for gy in (-1.0, 1.0):  # guy wires
        rod(
            bm,
            (ax_, ay_, base + 1.2),
            (ax_ + 0.6, ay_ + gy * 0.8, roof_z(ay_ + gy * 0.8) + 0.02),
            0.004,
            seg=4,
            mat=IRON,
        )


# ------------------------------------------------------------------ porch and vignette


def _porch(bm) -> None:
    ax = rot_axes(-14.0, 0.0, 0.0)
    cbox(bm, (0.15, FY + 0.62, 2.76), (4.6, 1.34, 0.07), r=0.012, mat=TILE, axes=ax)
    for k in range(16):  # porch tile ribs
        x = -2.05 + k * 0.28
        cbox(bm, (x, FY + 0.62, 2.81), (0.06, 1.3, 0.05), r=0.02, mat=TILE, axes=ax)
    for x in (-1.95, -1.1, -0.25, 0.6, 1.45, 2.25):  # rafters
        cbox(bm, (x, FY + 0.6, 2.68), (0.06, 1.28, 0.07), r=0.01, mat=WOOD, axes=ax)
    box(bm, 0.15, FY + 1.16, 2.44, 4.46, 0.1, 0.12, r=0.012, mat=WOOD)  # tie beam
    box(bm, 0.15, FY + 0.06, 2.6, 4.46, 0.1, 0.1, r=0.012, mat=WOOD)  # wall plate
    for px in (-1.95, 2.25):
        box(bm, px, FY + 1.16, 0.0, 0.26, 0.26, 0.18, r=0.02, mat=CONC)
        lathe(
            bm,
            [
                (0.004, 0.18),
                (0.075, 0.18),
                (0.07, 0.24),
                (0.06, 0.3),
                (0.058, 2.3),
                (0.07, 2.36),
                (0.07, 2.44),
                (0.004, 2.44),
            ],
            (px, FY + 1.16, 0.0),
            seg=10,
            mat=WOOD,
        )
        d = -1.0 if px > 0 else 1.0
        rod(bm, (px, FY + 1.16, 2.0), (px + d * 0.42, FY + 1.16, 2.44), 0.03, seg=6, mat=WOOD)


def _vignette(bm) -> None:
    sx, sy = 0.88, FY + 0.72
    cbox(bm, (sx, sy, 0.325), (0.3, 0.24, 0.03), r=0.008, mat=WOOD, axes=rot_axes(0.0, 0.0, -14.0))
    for lx in (-0.1, 0.1):
        for ly in (-0.08, 0.08):
            rod(
                bm,
                (sx + lx * 1.2, sy + ly * 1.2, 0.0),
                (sx + lx, sy + ly, 0.31),
                0.014,
                seg=6,
                mat=WOOD,
            )
    tx, ty = 1.24, FY + 0.74
    lathe(
        bm,
        [(0.004, 0.44), (0.24, 0.44), (0.245, 0.455), (0.24, 0.475), (0.004, 0.475)],
        (tx, ty, 0.0),
        seg=20,
        mat=WOOD,
    )
    rod(bm, (tx, ty, 0.03), (tx, ty, 0.44), 0.03, seg=8, mat=WOOD)
    for a in (0.0, 90.0):
        cbox(bm, (tx, ty, 0.02), (0.34, 0.05, 0.035), r=0.01, mat=WOOD, axes=rot_axes(0.0, 0.0, a))
    lathe(
        bm,
        [
            (0.004, 0.0),
            (0.05, 0.0),
            (0.068, 0.05),
            (0.058, 0.1),
            (0.04, 0.11),
            (0.03, 0.125),
            (0.004, 0.13),
        ],
        (tx - 0.05, ty + 0.02, 0.475),
        seg=14,
        mat=CREAM,
    )
    rod(
        bm,
        (tx - 0.0, ty + 0.02, 0.52),
        (tx + 0.05, ty + 0.02, 0.57),
        0.008,
        r1=0.005,
        seg=6,
        mat=CREAM,
    )
    ring(
        bm,
        0.035,
        0.008,
        (tx - 0.11, ty + 0.02, 0.53),
        axis=(0.0, 1.0, 0.0),
        seg=10,
        tseg=2,
        mat=CREAM,
    )
    lathe(
        bm,
        [(0.004, 0.0), (0.024, 0.0), (0.032, 0.05), (0.028, 0.05), (0.004, 0.006)],
        (tx + 0.1, ty - 0.06, 0.475),
        seg=10,
        mat=CREAM,
    )
    # red paper lantern from the tie beam
    lx, ly = 0.95, FY + 1.16
    rod(bm, (lx, ly, 2.44), (lx, ly, 2.43 - 0.03), 0.006, seg=4, mat=IRON)
    lathe(
        bm,
        [(0.004, 0.0), (0.055, 0.0), (0.055, 0.03), (0.004, 0.03)],
        (lx, ly, 2.37),
        seg=12,
        mat=WOOD,
    )
    lathe(
        bm,
        [(0.05, 0.0), (0.11, 0.04), (0.14, 0.12), (0.11, 0.2), (0.05, 0.24)],
        (lx, ly, 2.13),
        seg=16,
        mat=BLOSSOM,
    )
    lathe(
        bm,
        [(0.004, 0.0), (0.055, 0.0), (0.055, 0.03), (0.004, 0.03)],
        (lx, ly, 2.1),
        seg=12,
        mat=WOOD,
    )
    rod(bm, (lx, ly, 2.1), (lx, ly, 1.92), 0.012, r1=0.025, seg=6, mat=BLOSSOM)  # tassel
    # potted flowers flanking the step
    for i, (px, r, h) in enumerate(((-0.82, 0.13, 0.24), (1.05, 0.13, 0.24), (1.62, 0.16, 0.28))):
        py = FY + 0.9 if i else FY + 0.36
        lathe(
            bm,
            [
                (0.004, 0.0),
                (r * 0.7, 0.0),
                (r, h * 0.92),
                (r * 1.08, h * 0.94),
                (r * 1.06, h),
                (r * 0.9, h),
                (0.004, h * 0.9),
            ],
            (px, py, 0.0),
            seg=14,
            mat=POT,
        )
        blob(
            bm,
            (px, py, h + r * 0.6),
            (r * 1.1, r * 1.1, r * 0.8),
            500 + i,
            noise=0.25,
            lon=9,
            lat=6,
            flat=0.5,
            mat=LEAF,
        )
        leaf_cluster(
            bm,
            (px, py, h + r * 0.7),
            (r * 1.3, r * 1.3, r),
            520 + i,
            cards=14,
            size=0.12,
            shell=0.7,
            mat=LEAF,
        )
        for j in range(6):
            a = 2.0 * math.pi * (j + hash01(i, j)) / 6.0
            fp = (
                px + r * 0.9 * math.cos(a),
                py + r * 0.9 * math.sin(a),
                h + r * (1.1 + 0.4 * hash01(j, i)),
            )
            lathe(
                bm,
                [(0.004, 0.0), (0.03, 0.006), (0.035, 0.02), (0.004, 0.024)],
                fp,
                seg=8,
                mat=BLOSSOM if (i + j) % 2 else CREAM,
            )
    # glazed pickle / water vats with timber lids
    for vx, vr, vh in ((-1.45, 0.24, 0.56), (-1.92, 0.19, 0.44)):
        lathe(
            bm,
            [
                (0.004, 0.0),
                (vr * 0.78, 0.0),
                (vr, vh * 0.58),
                (vr * 0.88, vh),
                (vr * 0.72, vh),
                (0.004, vh - 0.02),
            ],
            (vx, FY + 0.4, 0.0),
            seg=16,
            mat=POT,
        )
        lathe(
            bm,
            [(0.004, 0.0), (vr * 0.92, 0.0), (vr * 0.92, 0.028), (0.004, 0.032)],
            (vx, FY + 0.4, vh),
            seg=14,
            mat=WOOD,
        )
        rod(
            bm,
            (vx - 0.06, FY + 0.4, vh + 0.05),
            (vx + 0.06, FY + 0.4, vh + 0.05),
            0.012,
            seg=6,
            mat=WOOD,
        )
    # slatted vegetable crate with an enamel basin
    cx, cy = 1.95, FY + 0.82
    for z in (0.02, 0.12, 0.22):
        for s in (-1.0, 1.0):
            box(bm, cx, cy + s * 0.17, z, 0.48, 0.02, 0.06, r=0.004, mat=WOOD)
            box(bm, cx + s * 0.23, cy, z, 0.02, 0.36, 0.06, r=0.004, mat=WOOD)
    for s in (-1.0, 1.0):
        for t in (-1.0, 1.0):
            box(bm, cx + s * 0.22, cy + t * 0.16, 0.0, 0.035, 0.035, 0.28, r=0.006, mat=WOOD)
    lathe(
        bm,
        [
            (0.004, 0.28),
            (0.1, 0.28),
            (0.16, 0.36),
            (0.175, 0.37),
            (0.17, 0.375),
            (0.15, 0.36),
            (0.09, 0.29),
            (0.004, 0.29),
        ],
        (cx, cy, 0.0),
        seg=18,
        mat=CREAM,
    )
    ring(bm, 0.173, 0.006, (cx, cy, 0.372), seg=18, tseg=2, mat=CORAL)
    # dried chili strings and a bamboo birdcage from the tie beam
    for i, hx in enumerate((-1.65, -1.45)):
        rod(bm, (hx, FY + 1.1, 2.44), (hx, FY + 1.1, 1.72), 0.004, seg=4, mat=WOOD)
        for j in range(9):
            z = 2.34 - j * 0.075
            a = j * 2.1 + i
            p = (hx + 0.03 * math.cos(a), FY + 1.1 + 0.03 * math.sin(a), z)
            q = (p[0] + 0.05 * math.cos(a), p[1] + 0.05 * math.sin(a), z - 0.08)
            rod(bm, p, q, 0.012, r1=0.003, seg=6, mat=BLOSSOM)
    bx, by, bz = 1.75, FY + 1.1, 1.92
    lathe(
        bm, [(0.004, 0.0), (0.16, 0.0), (0.16, 0.03), (0.004, 0.03)], (bx, by, bz), seg=16, mat=WOOD
    )
    for k in range(14):
        a = 2.0 * math.pi * k / 14.0
        arc = [
            (
                bx + 0.15 * math.cos(a) * math.cos(t),
                by + 0.15 * math.sin(a) * math.cos(t),
                bz + 0.03 + 0.2 * math.sin(t) + 0.1 * (t > 0),
            )
            for t in (0.0, 0.5, 1.0, 1.35, math.pi / 2)
        ]
        sweep(bm, 0.006, 0.006, arc, mat=WOOD)
    ring(bm, 0.155, 0.008, (bx, by, bz + 0.15), seg=16, tseg=2, mat=WOOD)
    rod(bm, (bx, by, bz + 0.33), (bx, by, 2.44), 0.004, seg=4, mat=IRON)
    ring(bm, 0.025, 0.005, (bx, by, bz + 0.35), axis=(1.0, 0.0, 0.0), seg=10, tseg=2, mat=IRON)


def _laundry(bm) -> None:
    py, pz = FY + 0.55, 2.48
    for bx in (-4.45, -2.75):  # wall brackets
        rod(bm, (bx, FY, 2.36), (bx, py, pz), 0.012, seg=6, mat=IRON)
        ring(bm, 0.025, 0.006, (bx, py, pz), axis=(1.0, 0.0, 0.0), seg=10, tseg=2, mat=IRON)
    rod(bm, (-4.85, py, pz), (-2.35, py, pz), 0.018, r1=0.016, seg=8, mat=WOOD)
    for k in range(6):  # bamboo nodes
        ring(
            bm,
            0.019,
            0.005,
            (-4.7 + k * 0.45, py, pz),
            axis=(1.0, 0.0, 0.0),
            seg=10,
            tseg=2,
            mat=WOOD,
        )

    def drape(x, w, front, back, mat, phase):
        """Cloth folded over the pole: a front fall, a round fold over the top, a back fall."""
        rr = 0.04
        path = [
            (x, py - rr - 0.012 * math.sin(phase + j), pz - front + j * front / 4.0)
            for j in range(4)
        ]
        for j in range(7):
            a = math.pi * j / 6.0
            path.append((x, py - rr * math.cos(a), pz + rr * math.sin(a)))
        path += [
            (x, py + rr + 0.012 * math.sin(phase + j), pz - (j + 1) * back / 4.0) for j in range(4)
        ]
        sweep(bm, 0.02, w, path, up=(1.0, 0.0, 0.0), mat=mat, r=0.008, ease=1.0)

    drape(-4.12, 0.86, 0.76, 1.0, CORAL, 0.3)
    for k in range(3):  # quilt trim bands and folds
        drape(-4.12 - 0.3 + k * 0.3, 0.06, 0.74, 0.98, CREAM, 0.3 + k)
    drape(-3.4, 0.46, 0.62, 0.62, SKY, 1.1)  # shirt body
    for d in (-1.0, 1.0):
        sl = (d * 0.11, -0.01, -0.42)
        n = math.sqrt(sum(c * c for c in sl))
        prof = [
            (0.004, 0.0),
            (0.04, 0.008),
            (0.05, 0.03),
            (0.042, n - 0.03),
            (0.034, n - 0.008),
            (0.004, n),
        ]
        lathe(
            bm,
            prof,
            (-3.4 + d * 0.2, py - 0.06, pz - 0.06),
            axis=tuple(c / n for c in sl),
            seg=10,
            mat=SKY,
        )  # sleeve
    ring(
        bm, 0.07, 0.016, (-3.4, py, pz + 0.01), axis=(0.0, 0.0, 1.0), seg=14, tseg=6, mat=SKY
    )  # collar
    for d in (-1.0, 1.0):  # trouser legs folded over the pole
        drape(-2.86 + d * 0.1, 0.18, 0.84, 0.5, GREEN, 0.7 + d)
    for x in (-4.5, -3.75, -3.15, -2.6):  # clothes pegs
        cbox(bm, (x, py, pz + 0.03), (0.02, 0.03, 0.08), r=0.006, mat=WOOD)


def _sideyard(bm) -> None:
    lx, ly = WX / 2 + 0.45, 1.4
    for s in (-1.0, 1.0):  # coal lean-to: low brick side walls and a plank roof
        for k in range(7):
            box(bm, lx, ly + s * 1.0, k * 0.14, 0.85, 0.24, 0.14, r=0.012, mat=BRICK)
    for k in range(4):
        box(bm, lx + 0.3, ly, k * 0.14, 0.24, 1.76, 0.14, r=0.012, mat=BRICK)
    ax = rot_axes(0.0, 14.0, 0.0)
    for k in range(8):
        cbox(bm, (lx, ly - 1.05 + k * 0.3, 1.12), (1.0, 0.28, 0.04), r=0.008, mat=WOOD, axes=ax)
    for row in range(3):
        for i in range(4):
            o = (lx - 0.12, 0.85 + i * 0.24, 0.02 + row * 0.105)
            lathe(
                bm,
                [
                    (0.004, 0.0),
                    (0.08, 0.0),
                    (0.085, 0.01),
                    (0.085, 0.095),
                    (0.08, 0.1),
                    (0.004, 0.1),
                ],
                o,
                seg=12,
                mat=IRON,
            )
    for i in range(5):  # spare curved roof tiles leaning on the west gable
        cbox(
            bm,
            (-WX / 2 - 0.14 - i * 0.05, -0.6 + i * 0.03, 0.22),
            (0.03, 0.36, 0.44),
            r=0.012,
            mat=TILE,
            axes=rot_axes(0.0, -14.0, 0.0),
        )


PARTS = [
    Part(
        "",
        SLOTS,
        (_walls, _openings, _front_door, _roof, _porch, _vignette, _laundry, _sideyard),
        uv_scale=0.6,
        sharp_deg=40.0,
    )
]


def build():
    from scenes.vintage_old_school.assets._craft_prop import build_parts

    return build_parts(ASSET_ID, PARTS)


if __name__ == "__main__":
    run(ASSET_ID, PARTS, OUT_BLEND)
