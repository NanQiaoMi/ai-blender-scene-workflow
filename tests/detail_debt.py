"""Known v3 detail-gate debt: asset findings the stricter Gate 3 (D1) is allowed to report today.

D1 made the detail matrix stricter (block area, real bevel width, plain wall panels, building
outline, per-material units/blobs). The shipped assets that were rebuilt before it now carry
findings that D2/D4/D7 burn down. Rather than loosening the gate, each budget test checks its
findings against `detail_v3_debt.json`:

* a finding code **not** listed for that asset fails (no new debt, no regressions);
* a listed code that no longer appears also fails, so the entry is deleted as soon as the asset
  is fixed and the list can only shrink.

Regenerate after a deliberate change with ``DETAIL_DEBT_RECORD=1 uv run pytest <files>``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

DEBT_PATH = Path(__file__).with_name("detail_v3_debt.json")
_RECORD = os.environ.get("DETAIL_DEBT_RECORD", "").strip().lower() in ("1", "true", "yes")


def _load() -> dict[str, dict[str, list[str]]]:
    if not DEBT_PATH.exists():
        return {}
    return json.loads(DEBT_PATH.read_text(encoding="utf-8"))


def _codes(issues: list[str]) -> set[str]:
    return {i.split("[", 1)[0] for i in issues}


def check_debt(
    scope: str, aid: str, issues: list[str], failures: list[str], tier: str = ""
) -> None:
    """Append a failure for findings outside the recorded debt of ``scope``/``aid``, or for debt
    that is paid off but still listed. With ``DETAIL_DEBT_RECORD=1`` record instead."""
    codes = _codes(issues)
    if _RECORD:
        data = _load()
        entry = data.setdefault(scope, {})
        if codes:
            entry[aid] = sorted(codes)
        else:
            entry.pop(aid, None)
        if not entry:
            data.pop(scope, None)
        DEBT_PATH.write_text(
            json.dumps(dict(sorted(data.items())), indent=2, ensure_ascii=False, sort_keys=True)
            + "\n",
            encoding="utf-8",
        )
        return
    allowed = set(_load().get(scope, {}).get(aid, []))
    new = codes - allowed
    if new:
        shown = [i for i in issues if i.split("[", 1)[0] in new]
        failures.append(f"{aid} ({tier}): new findings {shown}")
    paid = allowed - codes
    if paid:
        failures.append(
            f"{aid} ({tier}): {sorted(paid)} no longer reported; delete them from "
            f"{DEBT_PATH.name} [{scope}]"
        )
