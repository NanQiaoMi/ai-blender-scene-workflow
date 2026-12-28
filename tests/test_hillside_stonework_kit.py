"""F3b: opt-in rustic stonework and the carved paifang of the hillside kit."""

from __future__ import annotations

import pytest

from blender_lib.kits.hillside import hillside_layout, plan_hillside
from blender_lib.kits.measure import RecordingBMesh, measure_piece
from blender_lib.kits.stonework import rock_block, rubble_face

RUSTIC = {
    "masonry_v2": True,
    "stonework": "rustic",
    "stairs": {"width": 5.5, "cheek": 0.55, "steps": 26, "rise": 0.197, "run": 0.32}
    | {"landing_every": 0, "cheek_posts": 1, "drum": True},
    "walls": {"buttress": {"inset": 2.15}, "greenery": {"size": 0.8, "face": 6}},
    "paifang": {"at": 1.6, "height": 7.15, "span": 4.2, "side_span": 2.78, "style": "carved"},
    "foot_planters": {"length": 0.95, "depth": 5.0},
}


def _env(params: dict) -> dict:
    return {"id": "hill", "kit": "hillside", "origin": [0.0, 0.0, 0.0], "params": params}


def _parts(params: dict) -> dict:
    plan = plan_hillside(_env(params))
    assert not plan.issues, plan.issues
    return {p.part: p for p in plan.parts}


def _signed_volume(bm: RecordingBMesh) -> float:
    verts, faces, _ = bm.arrays()
    vol = 0.0
    for f in faces:
        a = verts[f[0]]
        for i, j in zip(f[1:], f[2:], strict=False):
            b, c = verts[i], verts[j]
            vol += a[0] * (b[1] * c[2] - b[2] * c[1])
            vol += a[1] * (b[2] * c[0] - b[0] * c[2])
            vol += a[2] * (b[0] * c[1] - b[1] * c[0])
    return vol / 6.0


@pytest.mark.parametrize("part", ["stairs", "wall", "paifang", "foot_planter", "wall_tuft"])
def test_rustic_pieces_match_their_planned_size(part: str) -> None:
    q = _parts(RUSTIC)[part]
    m = measure_piece(q.piece, q.params, q.roles, [f"SLOT_{r.upper()}" for r in q.roles])
    assert m["size"] == pytest.approx(q.size, abs=0.05)


def test_styles_are_opt_in() -> None:
    plain = _parts({"masonry_v2": True, "walls": {"buttress": True}, "foot_planters": True})
    assert "wall_tuft" not in plain
    for q in plain.values():
        assert "stonework" not in q.params and "style" not in q.params


@pytest.mark.parametrize(
    "frame",
    [
        lambda a, z, n: (a, -n, z),
        lambda a, z, n: (a, n, z),
        lambda a, z, n: (n, a, z),
        lambda a, z, n: (-n, a, z),
    ],
)
def test_rock_blocks_face_outward_in_every_frame(frame) -> None:
    bm = RecordingBMesh()
    rock_block(bm, frame, 0.0, 0.4, 0.0, 0.25, 0.25, 0.12, 3.0, 0)
    assert _signed_volume(bm) > 0.4 * 0.25 * 0.12 * 0.8


def test_rubble_stays_under_a_raking_top() -> None:
    bm = RecordingBMesh()
    rubble_face(
        bm,
        lambda a, z, n: (a, -n, z),
        lambda _a, _b: [(0.0, 4.0)],
        0.0,
        3.0,
        5.0,
        0,
        top=[(0.0, 1.0), (4.0, 3.0)],
    )
    assert bm.faces
    for v in bm.verts:
        assert v.co[2] <= 1.0 + 0.5 * v.co[0] + 1e-6


def test_wall_tufts_keep_clear_of_the_stair() -> None:
    q = _parts(RUSTIC)["wall_tuft"]
    half = hillside_layout(_env(RUSTIC))["stair_w"] / 2
    # placements are bbox centres: allow for the tuft growing off-centre
    assert all(abs(loc[0]) > half - 0.2 for loc, *_ in q.extra)
    assert len(q.extra) > 10


@pytest.mark.parametrize(
    "params",
    [
        {"stonework": "bamboo"},
        {"paifang": {"style": "gold"}},
        {"walls": {"greenery": {"spacing": 0.01}}},
        {"walls": {"greenery": {"face": 500}}},
    ],
)
def test_bad_style_values_are_reported(params: dict) -> None:
    assert "KIT_PARAM" in [i.code for i in plan_hillside(_env(params)).issues]


def test_forecourt_is_opt_in_and_keeps_clear_of_the_stair() -> None:
    assert "forecourt" not in _parts(RUSTIC)
    params = RUSTIC | {"forecourt": {"front": 0.6, "side": 5.9}}
    q = _parts(params)["forecourt"]
    m = measure_piece(q.piece, q.params, q.roles, ["SLOT_PAVING"])
    assert m["size"] == pytest.approx(q.size, abs=0.05)
    lay = hillside_layout(_env(params))
    cheek, yc = lay["stair_body_rect"][2], q.location[1]
    front, *sides = q.params["rects"]
    assert front[3] + yc <= 0.0  # the front apron stops at the first nosing
    assert len(sides) == 2
    assert all(min(abs(x0), abs(x1)) >= cheek - 1e-6 for x0, _, x1, _ in sides)
    assert max(r[3] for r in sides) + yc < lay["face0"]  # and the bays stop at the wall


@pytest.mark.parametrize("bad", [{"front": 0.0}, {"side": 2.0}, {"side": 40.0}])
def test_forecourt_rejects_bad_sizes(bad: dict) -> None:
    plan = plan_hillside(_env(RUSTIC | {"forecourt": bad}))
    assert any(i.code == "KIT_PARAM" and "forecourt" in i.message for i in plan.issues)


def test_rock_block_has_no_raw_back_arris() -> None:
    q = _parts(RUSTIC)["foot_planter"]
    slots = [f"SLOT_{r.upper()}" for r in q.roles]
    assert measure_piece(q.piece, q.params, q.roles, slots)["metrics"]["sharp_edge_ratio"] < 0.1
