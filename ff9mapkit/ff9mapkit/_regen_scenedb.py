"""Regenerate ``_scenedb.py`` (FF9 battle-scene name -> encounter id) from a Memoria checkout.

A *maintainer* tool, not part of the runtime. Same provenance category as ``_fieldtable.py``: it
transcribes Memoria's OPEN-SOURCE ``FF9BattleDB.SceneData`` name<->id table, NOT extracted game data
(no battle binary, enemy stats, or roster bytes are read or shipped -- only the id<->name labels).

    python -m ff9mapkit._regen_scenedb --memoria "C:/path/to/Memoria"

It reads ``Global/ff9/Battle/FF9BattleDB.SceneData.cs`` -> ``SceneData`` ("BSC_<region>_<n>" <-> id), and
``FF9BattleDB.MapModel.cs`` -> ``MapModel`` ("BSC_<region>_<n>" -> the "BBG_B<n>" battle background the engine
loads for it: ``HonoluluBattleMain`` reads ``MapModel["BSC_" + scene]`` unless a mod names one).
A scene id is what a field encounter points at (``SetRandomBattles`` slots); the name encodes the
region (BSC_AC_* = Alexandria Castle, BSC_B3_* = a disc-3 battle, ...). This is a *reference* catalog
for picking/identifying encounter ids by name; enemy rosters/stats are NOT here (they live in p0data).
"""

from __future__ import annotations

import argparse

from ._regen_stamp import memoria_stamp
import re
from pathlib import Path

_PAIR = re.compile(r'\{\s*"(BSC_[^"]+)"\s*,\s*(\d+)\s*\}')
_MAP_PAIR = re.compile(r'\{\s*"(BSC_[^"]+)"\s*,\s*"(BBG_[^"]+)"\s*\}')


def parse_table(memoria_root: Path) -> dict:
    src = (memoria_root / "Assembly-CSharp" / "Global" / "ff9" / "Battle" / "FF9BattleDB.SceneData.cs"
           ).read_text(encoding="utf-8", errors="replace")
    return {name: int(i) for name, i in _PAIR.findall(src)}


def parse_map_model(memoria_root: Path) -> dict:
    """``{"BSC_<region>_<n>": "BBG_B<n>"}`` -- Memoria's ``FF9BattleDB.MapModel`` (scene -> battle background)."""
    src = (memoria_root / "Assembly-CSharp" / "Global" / "ff9" / "Battle" / "FF9BattleDB.MapModel.cs"
           ).read_text(encoding="utf-8", errors="replace")
    return dict(_MAP_PAIR.findall(src))


def render(table: dict, map_model: "dict | None" = None, *, stamp: str) -> str:
    header = ('"""Auto-generated FF9 battle-scene registry: scene name -> encounter id.\n\n'
              "DO NOT EDIT BY HAND. Regenerate with:  python -m ff9mapkit._regen_scenedb --memoria <path>\n"
              "Source: Memoria Assembly-CSharp/Global/ff9/Battle/FF9BattleDB.SceneData.cs (SceneData,\n"
              "open-source) -- the same id<->name table Memoria publishes; NOT extracted game data.\n\n"
              "SCENES['BSC_<region>_<n>'] = encounter_id. A field's encounter points SetRandomBattles at\n"
              "these ids; the name encodes the region. Enemy rosters/stats are NOT here (they're in p0data).\n\n"
              "MAP_MODEL['BSC_<region>_<n>'] = 'BBG_B<n>' -- the battle background the engine loads for that\n"
              "scene (FF9BattleDB.MapModel.cs, the same open-source source). Not every scene has one.\n"
              '"""\n')
    lines = [header + stamp + "\n", "", "SCENES = {"]
    for name in sorted(table):
        lines.append(f"    {name!r}: {table[name]},")
    lines.append("}")
    lines += ["", "MAP_MODEL = {"]
    for name in sorted(map_model or {}):
        lines.append(f"    {name!r}: {map_model[name]!r},")
    lines.append("}")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Regenerate _scenedb.py from Memoria source.")
    ap.add_argument("--memoria", required=True, help="path to a Memoria source checkout")
    args = ap.parse_args(argv)
    table = parse_table(Path(args.memoria))
    map_model = parse_map_model(Path(args.memoria))
    target = Path(__file__).with_name("_scenedb.py")
    target.write_text(render(table, map_model, stamp=memoria_stamp(Path(args.memoria), "_regen_scenedb.py")), encoding="utf-8", newline="\n")
    print(f"wrote {target}  ({len(table)} battle scenes, {len(map_model)} with a background)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
