"""enemy_category_census.py -- how many kill categories does an enemy have, and how many models are there?

WHY THIS EXISTS. Memoria v2026.11.09 lets a script read kills per enemy CATEGORY
(``B_CATEGORY_KILL_COUNT``) and kills per battle MODEL (``B_MODEL_KILL_COUNT``). The completion
journal's "Enemies defeated" row (``party.kills_total``) is the sum over every model
(``GameState.TotalKillCount``). Two shortcuts suggest themselves and this script measures why
neither is that number:

  * "sum the 8 categories" -- only right if every enemy has exactly one category. A kill adds 1 to
    EVERY category the enemy has (``btl_mot.cs:338-340``), so an enemy with none is never counted
    and one with two is counted twice.
  * "sum the model counts" -- needs the list of every model id an enemy can die as. This prints how
    many the stock battle scenes use; a mod's enemies add ids no baked list has.

Read-only: one pass over the install's battle scenes (``p0data2.bin``), nothing written. The enemy
record is ``SB2_MON_PARM`` (116 bytes, ``BTL_SCENE.ReadBattleScene``): ``Geo`` is the Int16 at +30,
``Category`` the flag byte at +65 (``ff9mapkit/battle/scene_data.py`` carries the same layout).

Run from anywhere:  py studies/completion-journal/research/enemy_category_census.py

Measured 2026-12-03 on the owner's install: 562 scenes, 727 enemy records; categories per record
0 -> 254, 1 -> 354, 2 -> 118, 3 -> 1; 182 distinct model ids.
"""
from __future__ import annotations

import collections
import pathlib
import struct
import sys

# The kit of THIS checkout, not whichever one is installed (a study script run from a worktree would
# otherwise import the main repo's package).
_KIT = pathlib.Path(__file__).resolve().parents[3] / "ff9mapkit"
sys.path.insert(0, str(_KIT))

import ff9mapkit  # noqa: E402
from ff9mapkit.battle import locate  # noqa: E402

assert pathlib.Path(ff9mapkit.__file__).resolve().is_relative_to(_KIT), ff9mapkit.__file__

_HDR, _PAT, _MON = 8, 56, 116
_GEO_OFF, _CATEGORY_OFF = 30, 65


def census(raw16_by_scene: dict) -> dict:
    """``{scenes, records, per_count, models}`` over ``{scene_id: raw16 bytes}``."""
    per_count = collections.Counter()
    models = set()
    records = 0
    for _sid, blob in sorted(raw16_by_scene.items()):
        patcount, typcount = blob[1], blob[2]
        base = _HDR + _PAT * patcount
        for t in range(typcount):
            rec = blob[base + _MON * t: base + _MON * (t + 1)]
            if len(rec) < _MON:
                raise ValueError(f"scene {_sid}: enemy record {t} is short ({len(rec)} bytes)")
            records += 1
            per_count[bin(rec[_CATEGORY_OFF]).count("1")] += 1
            geo = struct.unpack_from("<h", rec, _GEO_OFF)[0]
            if geo >= 0:                                  # the engine counts a model only when id >= 0
                models.add(geo)
    return {"scenes": len(raw16_by_scene), "records": records,
            "per_count": dict(sorted(per_count.items())), "models": len(models)}


def main() -> int:
    got = census(locate._scan_raw16())
    print(f"battle scenes read: {got['scenes']}")
    print(f"enemy records:      {got['records']}")
    for n, k in got["per_count"].items():
        print(f"  with {n} categor{'y' if n == 1 else 'ies'}: {k}")
    one = got["per_count"].get(1, 0)
    print(f"exactly one category: {one} of {got['records']} -- so the category counts do not sum to "
          f"the kill total")
    print(f"distinct model ids:  {got['models']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
