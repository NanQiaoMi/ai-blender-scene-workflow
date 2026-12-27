"""Plastered-wall grammar shared by the environment kits (promoted from the vintage scene).

All pieces are swept along the wall (X) so they stay loft/sweep only (no bmesh bevel): they
build the same in Blender 4.x / 5.x and in the offline metric harness (blender_lib/kits/measure.py).

``room`` is the side the room is on: ``-1`` for a wall whose room face is at -Y, ``+1`` for
+Y. Sweeps run along +X when ``room == -1`` and along -X otherwise, so the profile ``s`` axis
(``cross(tangent, up)``) always points into the room.
"""

from __future__ import annotations

import math

from blender_lib.craft_kit import add_sweep, ease_polygon_corners, molding_profile

UP = (0.0, 0.0, 1.0)
DADO_H = 1.22
DADO_SKIN = 0.0015  # painted dado stands proud of the plaster by a coat of paint


def plaster_wave(x: float, phase: float = 0.0) -> float:
    """Hand-floated lime plaster: about a millimetre of undulation along the wall."""
    return 0.0008 * math.sin(x * 1.9 + phase) + 0.0005 * math.sin(x * 5.3 + 2.1 * phase)


def wall_path(
    x0: float,
    x1: float,
    y: float,
    z: float,
    room: int,
    *,
    step: float = 0.30,
    phase: float = 0.0,
    wave: bool = True,
) -> list[tuple[float, float, float]]:
    """Stations along the wall from x0 to x1 (ordered so s faces the room)."""
    n = max(1, round(abs(x1 - x0) / step))
    xs = [x0 + (x1 - x0) * k / n for k in range(n + 1)]
    if room > 0:
        xs.reverse()
    return [(x, y + (room * plaster_wave(x, phase) if wave else 0.0), z) for x in xs]


def wall_band_section(
    half_t: float, z0: float, z1: float, *, proud: float = 0.0, dz: float = 0.10
) -> list[tuple[float, float]]:
    """Wall cross-section (s across the wall, room at +s; t = height) from z0 to z1.

    The room face carries a faint horizontal float-mark ripple; corners are eased.
    """
    n = max(2, round((z1 - z0) / dz))
    face = []
    for k in range(n + 1):
        t = z0 + (z1 - z0) * k / n
        face.append((half_t + proud + 0.0006 * math.sin(t * 7.1 + 0.4), t))
    pts = [(-half_t, z0)] + face + [(-half_t, z1)]
    return ease_polygon_corners(pts, 0.002)


def add_wall_body(
    bm,
    x0: float,
    x1: float,
    half_t: float,
    z_top: float,
    room: int,
    *,
    plaster_idx: int,
    dado_idx: int,
    dado_h: float = DADO_H,
    phase: float = 0.0,
    z_bottom: float = 0.0,
    step: float = 0.30,
    dz: float = 0.10,
    course_m: float | None = None,
) -> None:
    """Painted dado below, lime plaster above (joint hidden behind the dado rail).

    Either band is skipped when the wall piece lies wholly above / below the dado line.
    """
    path = wall_path(x0, x1, 0.0, 0.0, room, phase=phase, step=step)
    if z_bottom < dado_h:
        add_sweep(
            bm,
            wall_band_section(half_t, z_bottom, min(dado_h, z_top), proud=DADO_SKIN, dz=dz),
            path,
            up=UP,
            mat_idx=dado_idx,
        )
    if z_top > dado_h:
        z0 = max(z_bottom, dado_h - 0.004)
        profile = wall_band_section(half_t, z0, z_top, dz=dz)
        if course_m:
            # Scored lime render: align the joints across piers and above openings.
            # Cut both skins in the same closed section, leaving a solid wall core.
            face, back = [(half_t, z0)], [(-half_t, z0)]
            for i in range(math.ceil(z0 / course_m), math.ceil(z_top / course_m)):
                z = i * course_m
                if z0 + 0.025 < z < z_top - 0.025:
                    for sign, side in ((1, face), (-1, back)):
                        side.extend(
                            (sign * (half_t - d), z + h)
                            for h, d in ((-0.009, 0), (-0.002, 0.006), (0.002, 0.006), (0.009, 0))
                        )
            face.append((half_t, z_top))
            back.append((-half_t, z_top))
            profile = ease_polygon_corners(face + back[::-1], 0.001)
        add_sweep(bm, profile, path, up=UP, mat_idx=plaster_idx)


def skirting_section(h: float = 0.11, t: float = 0.018) -> list[tuple[float, float]]:
    """Moulded skirting board: s = projection from the wall face, t = height."""
    pts = [(0.0, 0.0), (t, 0.0), (t, h - 0.034)]
    for k in range(1, 9):  # ogee top
        u = k / 8
        pts.append((t - 0.012 * (0.5 - 0.5 * math.cos(math.pi * u)), h - 0.034 + 0.026 * u))
    pts += [(t - 0.013, h - 0.006), (t - 0.015, h), (0.0, h)]
    return ease_polygon_corners(pts, 0.0012)


def chair_rail_section(h: float = 0.055, d: float = 0.024) -> list[tuple[float, float]]:
    """Dado (chair) rail: cove under, rounded nose, bead over."""
    pts = [(0.0, 0.0), (0.008, 0.0)]
    for k in range(1, 6):  # cove under
        a = (math.pi / 2) * k / 6
        pts.append((0.008 + 0.010 * (1 - math.cos(a)), 0.010 * math.sin(a)))
    for k in range(0, 9):  # rounded nose
        a = -math.pi / 2 + math.pi * k / 8
        pts.append((d - 0.012 + 0.012 * math.cos(a), 0.022 + 0.012 * math.sin(a)))
    pts += [(d - 0.012, 0.036), (0.012, 0.040)]
    for k in range(1, 7):  # bead over
        a = math.pi * k / 7
        pts.append((0.012 + 0.0063 * math.sin(a), 0.040 + 0.0075 * (1 - math.cos(a))))
    pts += [(0.004, h), (0.0, h)]
    return ease_polygon_corners(pts, 0.0008)


def add_trim(
    bm,
    section,
    x0: float,
    x1: float,
    y_face: float,
    z: float,
    room: int,
    *,
    mat_idx: int,
    phase: float = 0.0,
) -> None:
    """Sweep a wall moulding (s = projection) along the room face of the wall.

    The back of the moulding is let 1 mm into the plaster so the float ripple never opens a
    light gap behind it.
    """
    path = wall_path(x0, x1, y_face - room * 0.001, z, room, step=0.6, phase=phase)
    add_sweep(bm, section, path, up=UP, mat_idx=mat_idx)


def add_standard_trims(
    bm,
    x0: float,
    x1: float,
    half_t: float,
    room: int,
    *,
    dado_idx: int,
    picture_rail_z: float | None = 3.05,
    plaster_idx: int = 0,
    dado_h: float = DADO_H,
) -> None:
    """Skirting, dado rail and (optionally) a picture rail on the room face."""
    yf = room * (half_t + DADO_SKIN)
    add_trim(bm, skirting_section(), x0, x1, yf, 0.0, room, mat_idx=dado_idx)
    add_trim(bm, chair_rail_section(), x0, x1, yf, dado_h - 0.030, room, mat_idx=dado_idx)
    if picture_rail_z is not None:
        add_trim(
            bm,
            molding_profile("ovolo", 0.016, 0.030, samples=6),
            x0,
            x1,
            room * half_t,
            picture_rail_z,
            room,
            mat_idx=plaster_idx,
        )
