"""TIER W -- THE CAST BATTERY: cast the bench's stock summons through the harness, log-only.

`headless/README.md` lists two limits this is for: the headless host is calibrated against ONE container's
cast (Bahamut), and channel D's draw census had been read off the game on two pages.  Nothing here edits a
container: every row casts the STOCK effect, and the s77 SFX probe's own log is the whole product -- which
page, depth and CLUT every draw of the cast read, per frame.  `cast_battery_score.py` reads it.

    set CAST_BATTERY_SET=1
    py tools/play.py studies/custom-summons/tier-w/cast_battery.py --label cast-battery-1

One SET per launch, because of two budgets: the probe drops per-primitive rows after `[SfxProbe] PrimCap`
(3,000,000) for the life of the process, and Steiniv boots with 24 MP.  A new launch is a new game: both reset.

It needs bench 30301 deployed (`rung8.field.toml`, `--id 30301`) and REFUSES a row whose effect has an
override in any mod folder -- a repainted container or an edited `.seq` would make the log a record of the
edit, not of the stock cast.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import channel_d_cast as CD                                    # noqa: E402

FIELD = 30301

#: set -> ((label, ability name on the bench, effect id), ...).  Stock Bahamut is on Iviv's Spark (80 MP); every
#: other row is on Steiniv's Rune, 8 MP each unless the bench says otherwise.
SETS = {
    "1": (("bahamut", "Stock Bahamut", 227), ("phoenix", "Stock Phoenix", 211), ("madeen", "Stock Madeen", 251)),
    "2": (("shiva", "Stock Shiva", 38), ("octopus", "Stock Octopus", 429), ("atomos", "Stock Atomos", 446)),
    "3": (("odin-short", "Stock Odin Short", 424), ("magic-hammer", "Stock Magic Hammer", 130),
          ("shiva-short", "Stock Shiva Short", 407)),
    "4": (("leviathan", "Stock Leviathan", 179), ("fenrir", "Stock Fenrir", 226)),
}

#: a sparse visual record: the log is the evidence, the frames only say which cast this was
SHOT_GAP_S = 1.0
MAX_SHOTS = 60


def overrides(game: Path, effect: int) -> list[str]:
    """Every mod-folder file that would change what casting ``effect`` plays: a container override
    (`FF9_Data/SpecialEffects/efNNN`) or a text-sequence folder (`StreamingAssets/Data/SpecialEffects/efNNN/`)."""
    hits = []
    name = f"ef{effect:03d}"
    for mod in sorted(Path(game).glob("FF9CustomMap*")):
        if not mod.is_dir():
            continue
        for rel in (Path("FF9_Data") / "SpecialEffects" / name,
                    Path("StreamingAssets") / "Data" / "SpecialEffects" / name):
            if (mod / rel).exists():
                hits.append(str(mod / rel))
    return hits


def run(g, field: int = FIELD):
    which = os.environ.get("CAST_BATTERY_SET", "1")
    if which not in SETS:
        raise RuntimeError(f"CAST_BATTERY_SET={which!r}: the sets are {sorted(SETS)}")
    rows = SETS[which]
    g.note(f"cast battery set {which}: " + ", ".join(r[1] for r in rows))

    clean = []
    for label, ability, effect in rows:
        hits = overrides(g.game_path, effect)
        g.check(not hits, f"ef{effect:03d} is stock in every mod folder", "; ".join(hits) or "no override")
        if not hits:
            clean.append((label, ability, effect))
    if not clean:
        raise RuntimeError("every row of this set has an override; nothing was cast")

    g.newgame()
    g.warp(field)
    g.wait_frames(90)

    done = []
    for label, ability, effect in clean:
        g.wait_for(lambda s: s.ui_state == "FieldHUD", timeout=90.0, what="the field HUD, to start a battle from")
        g.wait_frames(45)
        done.append(CD._cast(g, label, ability, effect, shot_gap=SHOT_GAP_S, max_shots=MAX_SHOTS))

    log = CD._copy_probe_log(g, "sfxmeshprobe.log")
    g.check(log is not None, "the probe log is archived in the run folder before the game closes",
            str(log) if log else "no sfxmeshprobe.log in the game root")
    if log is not None:
        truncated = any("PRIM CAPTURE TRUNCATED" in line
                        for line in open(log, encoding="utf-8", errors="replace") if line.startswith("#"))
        g.check(not truncated, "the probe did not hit its per-primitive row cap in this launch",
                "PRIM CAPTURE TRUNCATED is in the log: later casts have MESH/UVR rows only" if truncated else "")
    print(f"[battery] set {which} done: {done}")
