"""Standalone asset builder: ceramic_tea_jar_hero (0.25 x 0.25 x 0.30 m), pure procedural.

Replaces the ai_3d_mesh + projection bake (``build_projected.py``, kept for reference) with a
craft_kit build that needs no generated mesh or projected texture:

* thrown stoneware body (lathe) with a trimmed foot ring, rounded belly, shoulder and neck;
* raised glaze-stop bead around the lower belly where the dip glaze ends;
* glaze drips running down from the shoulder, each tapering into a fat bead;
* two loop lugs on the shoulder for a carrying cord;
* fitted cedar lid: seat spigot into the neck, flange on the rim, low dome and a turned knob.

Slot 0 = glazed stoneware, slot 1 = lid wood. Origin bottom-centre, front toward -Y.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

ASSET_ID = "ceramic_tea_jar_hero"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"
MANIFEST = Path(__file__).resolve().parents[2] / "scene_manifest.json"

GLAZE, LID = 0, 1
SLOTS = ["SLOT_CERAMIC_JAR_HERO", "SLOT_AGED_CEDAR"]
UP = (0.0, 0.0, 1.0)
ORIGIN = (0.0, 0.0, 0.0)

# (radius, z) outer skin of the thrown body, foot -> rim (metres).
BODY = [
    (0.074, 0.000),
    (0.084, 0.000),
    (0.088, 0.004),
    (0.089, 0.010),
    (0.086, 0.014),  # trimmed foot step
    (0.094, 0.020),
    (0.104, 0.032),
    (0.113, 0.050),
    (0.119, 0.072),
    (0.1225, 0.098),
    (0.1235, 0.125),
    (0.122, 0.152),
    (0.117, 0.178),
    (0.108, 0.200),
    (0.095, 0.218),
    (0.080, 0.230),
    (0.070, 0.236),  # neck
    (0.068, 0.244),
    (0.069, 0.251),
    (0.073, 0.255),  # rolled rim
    (0.074, 0.259),
    (0.071, 0.262),
    (0.064, 0.262),
]
RIM_Z = 0.262
GLAZE_STOP_Z = 0.062


def body_radius(z: float) -> float:
    """Outer radius of the body at height ``z`` (linear between profile samples)."""
    pts = BODY[5:17]
    if z <= pts[0][1]:
        return pts[0][0]
    for (r0, z0), (r1, z1) in zip(pts, pts[1:], strict=False):
        if z0 <= z <= z1:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return pts[-1][0]


def _hash(i: int, k: int) -> float:
    return (math.sin(i * 12.9898 + k * 78.233) * 43758.5453) % 1.0


def _body(bm) -> None:
    from blender_lib.craft_kit import add_lathe_axis

    # Close the profile through the base (axis -> foot) and the mouth (rim -> axis, recessed).
    profile = [(0.001, 0.006), (0.070, 0.006), *BODY, (0.001, RIM_Z - 0.010)]
    add_lathe_axis(bm, profile, origin=ORIGIN, axis=UP, segments=64, mat_idx=GLAZE)


def _glaze_stop(bm) -> None:
    from blender_lib.craft_kit import add_ring, rounded_rect_profile

    r = body_radius(GLAZE_STOP_Z)
    sec = rounded_rect_profile(
        0.0042, 0.0050, 0.0020, segments=3, center=(r + 0.0006, GLAZE_STOP_Z)
    )
    add_ring(bm, sec, origin=ORIGIN, axis=UP, segments=64, mat_idx=GLAZE)


def _drips(bm, count: int = 11) -> None:
    """Glaze runs from the shoulder, hugging the belly, ending in a pooled bead."""
    from blender_lib.craft_kit import add_lathe_axis, add_sweep, rounded_rect_profile

    for i in range(count):
        a = 2 * math.pi * (i + 0.35 * _hash(i, 1)) / count
        c, s = math.cos(a), math.sin(a)
        z0 = 0.205 - 0.012 * _hash(i, 2)
        z1 = max(GLAZE_STOP_Z + 0.004, z0 - (0.045 + 0.10 * _hash(i, 3)))
        width = 0.006 + 0.005 * _hash(i, 4)
        n = 10
        path = []
        for k in range(n + 1):
            z = z0 + (z1 - z0) * k / n
            wob = 0.004 * math.sin(k * 0.9 + i) * (k / n)  # runs wander a little
            rr = body_radius(z) + 0.0008
            aa = a + wob / rr
            path.append((rr * math.cos(aa), rr * math.sin(aa), z))
        sec = rounded_rect_profile(width, 0.0022, 0.0010, segments=2)
        add_sweep(bm, sec, path, up=(c, s, 0.0), end_ease=width * 0.35, mat_idx=GLAZE)
        # pooled bead at the foot of the run
        bx, by, bz = path[-1]
        rb = width * 0.62
        bead = [(0.0005, -rb)]
        for k in range(1, 8):
            t = math.pi * k / 8
            bead.append((rb * math.sin(t), -rb * math.cos(t)))
        bead.append((0.0005, rb))
        add_lathe_axis(bm, bead, origin=(bx, by, bz), axis=(c, s, 0.0), segments=14, mat_idx=GLAZE)


def _lugs(bm) -> None:
    from blender_lib.craft_kit import add_ring, rounded_rect_profile

    z = 0.212
    r = body_radius(z)
    for a in (0.0, math.pi):
        c, s = math.cos(a), math.sin(a)
        centre = ((r + 0.006) * c, (r + 0.006) * s, z)
        sec = rounded_rect_profile(0.0055, 0.0065, 0.0026, segments=3, center=(0.0105, 0.0))
        # loop stands vertically, its axis tangent to the body
        add_ring(bm, sec, origin=centre, axis=(-s, c, 0.0), segments=24, mat_idx=GLAZE)


def _lid(bm) -> None:
    from blender_lib.craft_kit import add_lathe_axis, ease_polygon_corners, turned_profile

    lid = [
        (0.001, RIM_Z - 0.016),
        (0.060, RIM_Z - 0.016),  # seat spigot inside the neck
        (0.062, RIM_Z - 0.012),
        (0.062, RIM_Z + 0.001),
        (0.078, RIM_Z + 0.001),  # flange on the rim
        (0.080, RIM_Z + 0.004),
        (0.079, RIM_Z + 0.009),
        (0.072, RIM_Z + 0.013),
        (0.058, RIM_Z + 0.019),
        (0.040, RIM_Z + 0.023),
        (0.020, RIM_Z + 0.025),
        (0.001, RIM_Z + 0.025),
    ]
    add_lathe_axis(
        bm, ease_polygon_corners(lid, 0.0012), origin=ORIGIN, axis=UP, segments=56, mat_idx=LID
    )
    knob = turned_profile(0.014, 0.016, 0.009, beads=(0.3,), bead_r=0.002, samples=14)
    add_lathe_axis(bm, knob, origin=(0.0, 0.0, RIM_Z + 0.024), axis=UP, segments=28, mat_idx=LID)


def build():
    import bmesh

    from blender_lib.geo_primitives import build_mesh_object

    bm = bmesh.new()
    _body(bm)
    _glaze_stop(bm)
    _drips(bm)
    _lugs(bm)
    _lid(bm)
    return build_mesh_object(
        ASSET_ID,
        bm,
        SLOTS,
        uv_scale=4.0,
        smooth_shading=True,
        add_weighted_normals=True,
        auto_sharp_angle_deg=55.0,
    )


def _report_detail(obj) -> None:
    import json

    from blender_lib.asset_qa import audit_asset_detail_budget
    from blender_lib.detail_metrics import resolve_detail_budget

    try:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        asset = next(a for a in manifest["assets"] if a["id"] == ASSET_ID)
        budget = resolve_detail_budget(asset, manifest, scene_dir=MANIFEST.parent)
        res = audit_asset_detail_budget([obj], budget, label=ASSET_ID)
    except Exception as exc:  # advisory only
        print(f"[detail] {ASSET_ID}: audit skipped ({type(exc).__name__}: {exc})")
        return
    print(f"[detail] {ASSET_ID} -> {'PASS' if res['passed'] else 'FAIL'}")
    for issue in res["issues"]:
        print(f"[detail]   {issue}")


def main() -> None:
    from blender_lib import asset_qa
    from blender_lib.geo_primitives import begin_clean_asset_scene, save_asset_blend

    begin_clean_asset_scene()
    obj = build()
    qa = asset_qa.audit_standalone_asset(
        [obj],
        expected_dims={"width_x": 0.25, "depth_y": 0.25, "height_z": 0.30},
        min_poly_count=2000,
    )
    if not qa["passed"]:
        raise RuntimeError(f"{ASSET_ID} failed Gate 3 QA: {qa['errors']}")
    save_asset_blend(OUT_BLEND)
    _report_detail(obj)


if __name__ == "__main__":
    main()
