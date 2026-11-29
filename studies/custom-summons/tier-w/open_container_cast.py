r"""TIER W / THE DICE -- cast an OPEN container in the game, on the live path, and keep the probe log.

The draw census is a union over headless rolls of the effect programs' dice (`RECENSUS.md`, sections 8 to
10), and `cast_log_check.py` (gate C10) holds every read an archived in-game cast shows to it.  None of the
effects those logs hold is one of the fifteen OPEN containers -- the ones with a row some roll lacks -- so
the check had never been given a cast whose roll matters.  This casts one: ef294, Boomerang, whose
`cell.s0.x512_y384` is read at 4bpp through CLUT (128,244) on 15 of 16 rolls and not on roll 0.

    py open_container_cast.py stage                 # the private wrapper folder, into the install
    py tools/play.py studies/custom-summons/tier-w/open_container_cast.py --label open-container-ef294
    py open_container_cast.py rows --log <log>      # per cast: which roll-dependent rows it made
    py open_container_cast.py revert                # take the wrapper folder out again

It needs bench 30301 deployed (`rung8.field.toml`, `--id 30301`, row "Stock Boomerang") and a relaunch.

WHY A WRAPPER, AND WHAT IT IS.  The probe writes MESH and UVR rows -- the rows that carry a draw's page,
depth, CLUT and u,v bound -- only from the LIVE path's draw walk (`SFXDataMesh.Runtime.Render`).  An
effect is played live when its `LoadSFX` is given the camera.  A summon's stock player sequence says
`UseCamera=True`; Boomerang's, like every other open container's, leaves the argument out, and the
engine then decides (`UnifiedBattleSequencer`, the LoadSFX case): live when `[Battle] Speed` is below 3,
PRE-RECORDED at this install's Speed 5.  A pre-recorded effect logs PRIM rows only, which name no page
and no CLUT (`CAST-BATTERY.md`: Octopus and Magic Hammer), so a bench row with `vfx1 = 294` would give
the check nothing to read.

So the row points at a PRIVATE effect folder, ef263 (one of the 24 ids stock ships no folder for), which
holds one file: ef294's stock `PlayerSequence.seq`, verbatim, with ` ; UseCamera=True` added to its one
`LoadSFX` line.  `stage` derives it from the install's own file at stage time; no sequence text is in the
repository.  Nothing of ef294 is overridden: the folder id is consulted once, as the path of the player
sequence, and `LoadSFX: SFX=Boomerang` then loads the stock container and the stock `Sequence.seq` by the
resolved id (the rung-3 law, `studies/custom-summons/rung3-fresh-id`).  What the wrapper asks for is what
a default-speed game does with the stock file.  `run` refuses when ef294 has an override in any mod
folder, and when the staged wrapper is not exactly the derived one.

THE CASTS.  One launch, `OPEN_CAST_COUNT` casts (default 6), each its own battle.  The first effect a
launch plays is the fresh-process roll; every later cast meets the generator wherever the effects before
it left it, which is a roll no headless run started from.  `rows` reads the log back: the effects in the
order the launch played them, and for every row of the union's table for this effect, on which casts a
mesh at that depth through that CLUT had a bound reaching the cell.  Who acts first is the battle's, not
the scenario's: an enemy's effect can run before the cast.  `OPEN_CAST_FIRST=1` wants a launch only if
the cast was its first effect, and stops (archiving nothing) when it was not.

The log is archived to SCRATCH `repaint-w6b\capture-logs` BEFORE the game closes (the probe truncates
its log on the next launch's first write).  Writes the install (one file, ledgered) and SCRATCH only.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

FIELD = 30301
EFFECT = 294
EFFECT_NAME = "Boomerang"
#: the private folder the bench row's vfx1/vfx2 name (rung8.field.toml, "Stock Boomerang")
PRIVATE_EF = 263
ABILITY = "Stock Boomerang"
MOD = "FF9CustomMap"

_SFX_REL = Path("StreamingAssets") / "Data" / "SpecialEffects"
SCRATCH = Path(r"C:\gd\SCRATCH\summon-format\repaint-w6b")
ARCHIVE = SCRATCH / "capture-logs"
LEDGER = SCRATCH / "open-container-cast" / "stage.json"

SHOT_GAP_S = 1.0
MAX_SHOTS = 40


# ------------------------------------------------------------------ the wrapper
def stock_sequence(game: Path) -> Path:
    return Path(game) / _SFX_REL / f"ef{EFFECT:03d}" / "PlayerSequence.seq"


def wrapper_path(game: Path) -> Path:
    return Path(game) / MOD / _SFX_REL / f"ef{PRIVATE_EF:03d}" / "PlayerSequence.seq"


def derive_wrapper(stock: bytes) -> bytes:
    """The stock player sequence with the camera asked for on its one ``LoadSFX`` line; every other byte,
    line ending included, as it was."""
    out, changed = [], 0
    for line in stock.decode("utf-8").splitlines(keepends=True):
        body = line.rstrip("\r\n")
        if body.strip().startswith("LoadSFX:"):
            if "UseCamera" in body:
                raise SystemExit("the stock LoadSFX line already names UseCamera: the premise is wrong, read it")
            if f"SFX={EFFECT_NAME}" not in body:
                raise SystemExit(f"a LoadSFX line that does not load {EFFECT_NAME}: {body.strip()!r}")
            line = body + " ; UseCamera=True" + line[len(body):]
            changed += 1
        out.append(line)
    if changed != 1:
        raise SystemExit(f"expected exactly one LoadSFX line in the stock sequence, found {changed}")
    return "".join(out).encode("utf-8")


def overrides(game: Path, effect: int) -> list[str]:
    import cast_battery as B
    return B.overrides(Path(game), effect)


def _game() -> Path:
    sys.path.insert(0, str(_HERE.parents[2] / "ff9mapkit"))
    from ff9mapkit.config import find_game_path
    return Path(find_game_path())


def stage(game: Path) -> int:
    hits = overrides(game, EFFECT) + overrides(game, PRIVATE_EF)
    dst = wrapper_path(game)
    want = derive_wrapper(stock_sequence(game).read_bytes())
    if dst.exists() and dst.read_bytes() == want and LEDGER.exists():
        print(f"already staged: {dst}")
        return 0
    if hits:
        raise SystemExit("refusing to stage over what is there:\n  " + "\n  ".join(hits))
    sys.path.insert(0, str(_HERE.parents[2] / "ff9mapkit"))
    from ff9mapkit.fsutil import locked_mod_folder
    with locked_mod_folder(Path(game) / MOD):
        made = [str(p) for p in reversed(dst.parents) if Path(game) / MOD in p.parents and not p.exists()]
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(want)
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps({"file": str(dst), "sha256": hashlib.sha256(want).hexdigest(),
                                  "made_dirs": made, "staged": _dt.datetime.now().isoformat(timespec="seconds"),
                                  "from": str(stock_sequence(game)),
                                  "stock_sha256": hashlib.sha256(stock_sequence(game).read_bytes()).hexdigest()},
                                 indent=1), encoding="utf-8")
    print(f"staged {dst} ({len(want)} bytes); directories made: {len(made)}; ledger {LEDGER}")
    return 0


def revert(game: Path) -> int:
    if not LEDGER.exists():
        print("nothing staged (no ledger)")
        return 0
    led = json.loads(LEDGER.read_text(encoding="utf-8"))
    dst = Path(led["file"])
    sys.path.insert(0, str(_HERE.parents[2] / "ff9mapkit"))
    from ff9mapkit.fsutil import locked_mod_folder
    with locked_mod_folder(Path(game) / MOD):
        if dst.exists():
            have = hashlib.sha256(dst.read_bytes()).hexdigest()
            if have != led["sha256"]:
                raise SystemExit(f"{dst} is not the file that was staged (sha {have[:12]}); left alone")
            dst.unlink()
        left = []
        for d in reversed(led["made_dirs"]):                  # deepest first
            p = Path(d)
            if p.is_dir():
                if any(p.iterdir()):
                    left.append(d)
                else:
                    p.rmdir()
    LEDGER.unlink()
    print(f"reverted: {dst} removed" + (f"; kept (not empty): {left}" if left else "; every directory it made is gone"))
    return 0


# ------------------------------------------------------------------ the casts (run under tools/play.py)
def run(g, field: int = FIELD):
    import channel_d_cast as CD
    n = int(os.environ.get("OPEN_CAST_COUNT", "6"))
    g.note(f"the dice: {n} casts of ef{EFFECT:03d} ({EFFECT_NAME}), live, in one launch")

    hits = overrides(g.game_path, EFFECT)
    g.check(not hits, f"ef{EFFECT:03d} is stock in every mod folder", "; ".join(hits) or "no override")
    if hits:
        raise RuntimeError(f"ef{EFFECT:03d} has an override; nothing was cast")
    dst = wrapper_path(g.game_path)
    want = derive_wrapper(stock_sequence(g.game_path).read_bytes())
    staged = dst.exists() and dst.read_bytes() == want
    g.check(staged, f"ef{PRIVATE_EF:03d}'s player sequence is the stock one plus UseCamera=True",
            str(dst) if dst.exists() else f"{dst} is not there: run `py open_container_cast.py stage`")
    if not staged:
        raise RuntimeError("the wrapper folder is not staged; nothing was cast")

    g.newgame()
    g.warp(field)
    g.wait_frames(90)

    # OPEN_CAST_FIRST=1: this launch is wanted only if the cast is the FIRST effect it plays (the fresh-process
    # roll).  Who acts first is the battle's: when an enemy's effect ran before the cast, stop and archive nothing.
    want_first = os.environ.get("OPEN_CAST_FIRST") == "1"
    done, first = [], None
    for i in range(n):
        g.wait_for(lambda s: s.ui_state == "FieldHUD", timeout=90.0, what="the field HUD, to start a battle from")
        g.wait_frames(45)
        rec = CD._cast(g, f"boomerang-{i + 1}", ABILITY, EFFECT, shot_gap=SHOT_GAP_S, max_shots=MAX_SHOTS)
        done.append(rec)
        if i == 0:
            if not rec["mesh_rows"]:
                # no MESH row = pre-recorded or a no-op row: more casts would log the same nothing
                raise RuntimeError("the first cast logged no MESH row for the effect; the live path did not run")
            order = launch_order(Path(g.run_dir) / "sfxmeshprobe.after-boomerang-1.log")
            first = order[0][0] if order else None
            print(f"[dice] the launch's first effect: ef{first:03d}" if first is not None else "[dice] no play logged")
            if want_first and first != EFFECT:
                print(f"[dice] ef{EFFECT:03d} was not the first effect of this launch; stopping, nothing archived")
                return

    log = CD._copy_probe_log(g, "sfxmeshprobe.log")
    g.check(log is not None, "the probe log is in the run folder before the game closes",
            str(log) if log else "no sfxmeshprobe.log in the game root")
    if want_first:
        g.check(first == EFFECT, f"ef{EFFECT:03d} was the first effect this launch played", f"first: {first}")
    if log is not None:
        truncated = any("PRIM CAPTURE TRUNCATED" in line
                        for line in open(log, encoding="utf-8", errors="replace") if line.startswith("#"))
        g.check(not truncated, "the probe did not hit its per-primitive row cap in this launch",
                "PRIM CAPTURE TRUNCATED is in the log" if truncated else "")
        ARCHIVE.mkdir(parents=True, exist_ok=True)
        stem = (f"sfxmeshprobe.open-container-ef{EFFECT:03d}{'-first' if want_first else ''}"
                f".{_dt.date.today().isoformat()}")
        out, k = ARCHIVE / f"{stem}.log", 1
        while out.exists():                                   # never over an archived log
            k += 1
            out = ARCHIVE / f"{stem}.run{k}.log"
        shutil.copyfile(log, out)
        g.check(out.stat().st_size == log.stat().st_size, "the probe log is archived in SCRATCH capture-logs", str(out))
        print(f"[dice] archived {out}")
    print(f"[dice] done: {done}")


# ------------------------------------------------------------------ reading the log back
def launch_order(log: Path) -> list[tuple[int, int, int, str]]:
    """The effects in the order the launch played them: ``(effect, first frame, last frame, 'live' or
    'pre-recorded')``.  A frame number that goes backwards, or another effect's row, starts a new play;
    ``live`` = the play has MESH rows (only the live path writes them)."""
    plays: list[list] = []
    with open(log, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.startswith(("PRIM,", "MESH,", "STATE,")):
                continue
            p = line.split(",", 3)
            try:
                ef, frame = int(p[1]), int(p[2])
            except (ValueError, IndexError):
                continue
            if not plays or plays[-1][0] != ef or frame < plays[-1][2]:
                plays.append([ef, frame, frame, False])
            plays[-1][2] = frame
            plays[-1][3] = plays[-1][3] or p[0] == "MESH"
    return [(ef, a, b, "live" if live else "pre-recorded") for ef, a, b, live in plays]


def rows(log: Path, effect: int = EFFECT) -> dict:
    """Every row of the union's table for ``effect`` against each cast in ``log``: the frames on which a
    mesh at the row's depth, through the row's CLUT, had a u,v bound reaching the row's cell, and how many
    of those bounds lay wholly inside it.  Also the bounds the table has no row for AT THAT CELL: a finer
    grain than `cast_log_check.py` scores (it asks for a row anywhere in a key's bounds), and not a missing
    read by itself -- a bound is the u,v of primitives, and a primitive that is off the screen, clipped or
    of no area has u,v and draws no fragment, which is what the census counts."""
    import cast_battery_score as CB                                # sets up sys.path for the kit
    import channel_d_verdict as CV
    from ff9mapkit.summons import draw_census as DC
    casts = CV.read_casts(Path(log), effect)
    table = []
    for rd in DC.READS[effect]:
        for j, (clut, _n) in enumerate(rd.cluts):
            mask = rd.clut_rolls[j] if rd.clut_rolls else rd.rolls
            table.append({"cell": tuple(rd.cell), "bpp": rd.bpp, "clut": tuple(clut), "of": rd.of,
                          "rolls": [r for r in range(rd.of) if mask >> r & 1]})
    per_cast = []
    for cast in casts:
        seen: dict = {}
        for r in cast:
            kv = int(r["key"], 16)
            if not kv & CB.HAS_TEXTURE:
                continue
            k = CB.decode_key(kv)
            if k["tp"] not in CB.DEPTHS:
                continue
            bpp = CB.DEPTHS[k["tp"]][0]
            cells = CB.bound_cells(k, r["u0"], r["u1"], r["v0"], r["v1"])
            for c in cells:
                rec = seen.setdefault((c, bpp, None if bpp == 15 else k["clut"]), {"frames": set(), "inside": 0})
                rec["frames"].add(r["frame"])
                rec["inside"] += int(len(cells) == 1)
        per_cast.append(seen)
    out = {"effect": effect, "casts": len(casts), "rows": [], "unlisted": []}
    keys = {(t["cell"], t["bpp"], t["clut"]) for t in table}
    for t in table:
        hits = []
        for seen in per_cast:
            rec = seen.get((t["cell"], t["bpp"], t["clut"]))
            hits.append(None if rec is None else {"frames": len(rec["frames"]), "first": min(rec["frames"]),
                                                  "last": max(rec["frames"]), "inside": rec["inside"]})
        out["rows"].append(dict(t, casts=hits))
    for i, seen in enumerate(per_cast):
        for (cell, bpp, clut), rec in sorted(seen.items(), key=str):
            on = cell[0] >= CB.SURFACE_X and cell[1] >= CB.SURFACE_Y
            if on and bpp != 15 and (cell, bpp, clut) not in keys:
                out["unlisted"].append({"cast": i + 1, "cell": cell, "bpp": bpp, "clut": clut,
                                        "frames": len(rec["frames"]), "inside": rec["inside"]})
    return out


def say_rows(log: Path, effect: int = EFFECT) -> int:
    order = launch_order(log)
    print(f"the launch, in the order it played ({len(order)} plays):")
    for i, (ef, a, b, kind) in enumerate(order, 1):
        print(f"   {i:2d}. ef{ef:03d} f{a}-{b} {kind}")
    rep = rows(log, effect)
    print(f"\nef{effect:03d}: {rep['casts']} cast(s) with MESH/UVR rows; the union's rows against each cast")
    print("   (frames with a bound reaching the cell / bounds wholly inside it; '-' = no such mesh on any frame)")
    for t in rep["rows"]:
        every = len(t["rolls"]) == t["of"]
        mask = "every roll" if every else "%d of %d rolls%s" % (
            len(t["rolls"]), t["of"], "" if 0 in t["rolls"] else ", NOT roll 0")
        cells = "  ".join("-".rjust(9) if h is None else ("%d/%d" % (h["frames"], h["inside"])).rjust(9)
                          for h in t["casts"])
        print("   x%d_y%d %2dbpp CLUT (%3d,%3d)  %-26s %s" % (*t["cell"], t["bpp"], *t["clut"], mask, cells))
    if rep["unlisted"]:
        print("\n   bounds the table has no row for at that cell (not a missing read by itself: a mesh spanning two"
              " cells touches both, and a primitive off the screen or of no area draws no fragment):")
        for u in rep["unlisted"]:
            print("      cast %d: x%d_y%d %dbpp CLUT %s on %d frame(s), %d bound(s) wholly inside the cell"
                  % (u["cast"], *u["cell"], u["bpp"], u["clut"], u["frames"], u["inside"]))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("stage", help="write the private wrapper folder into the install (ledgered)")
    sub.add_parser("revert", help="remove what `stage` wrote")
    r = sub.add_parser("rows", help="read a probe log back: the launch's order and each cast's rows")
    r.add_argument("--log", required=True)
    r.add_argument("--ef", type=int, default=EFFECT)
    r.add_argument("--json", help="write the result here (SCRATCH only)")
    a = ap.parse_args(argv)
    if a.cmd == "stage":
        return stage(_game())
    if a.cmd == "revert":
        return revert(_game())
    rc = say_rows(Path(a.log), a.ef)
    if a.json:
        repo = os.path.normcase(str(_HERE.parents[2]))
        if os.path.normcase(os.path.abspath(a.json)).startswith(repo + os.sep):
            raise SystemExit("refusing to write log-derived output inside the repository")
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps({"order": launch_order(Path(a.log)), "rows": rows(Path(a.log), a.ef)},
                                           indent=1, default=list), encoding="utf-8")
    return rc


if __name__ == "__main__":
    sys.exit(main())
