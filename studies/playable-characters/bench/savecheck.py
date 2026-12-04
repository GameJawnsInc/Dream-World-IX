"""Do custom characters at high ids survive save -> quit -> relaunch -> Continue? Two harness launches.

    py studies/playable-characters/bench/benchcheck_run.py on save-write
    py studies/playable-characters/bench/benchcheck_run.py on save-read

Run both through benchcheck_run.py (an instance root with AllCharactersAvailable = 0, so the Party menu shows the
real bench). Needs bench 30990 (recruits Pell 26, Grumbol 40, Kestrel 63; Iviv 12 is defined, not recruited) and
bench 30992 (takes Grumbol and Kestrel out of the active four; its save moogle opens the Party menu).

WRITE  New Game -> 30990 -> a real Evil Forest battle (67), won: EXP and spent MP are values only play creates.
       -> 30992: Grumbol and Kestrel leave the active four; set Grumbol's and Iviv's bench flags (s172) and a nonce
       byte; the Party menu shows Grumbol, Iviv and Kestrel on the bench. Re-entering 30992 autosaves; decode it
       offline: the party slots, and ids 12/26/40/63 with their level, EXP, HP/MP, preset, bench flag, equipment
       and AP. Quit to desktop.
READ   Fresh process -> title Continue -> 30992. The nonce proves THIS run's save loaded. Continue's field entry
       autosaves again, from memory: every saved character must read back unchanged. The Party menu shows the same
       bench; a battle carries Pell by name with his saved HP/MP, his minted commands and spells, and he casts one.

The player's own save is never touched: the agent sandboxes saves into its channel's save/ folder while armed.
"""
from __future__ import annotations

import base64
import importlib.util
import json
import os
import random
import shutil
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ff9mapkit"))
from ff9mapkit import save as _save  # noqa: E402

_spec = importlib.util.spec_from_file_location("benchflags", Path(__file__).with_name("benchflags.py"))
benchflags = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(benchflags)

GUILD, ROOM, SCENE = 30990, 30992, 67
GRUMBOL_FLAG, IVIV_FLAG = benchflags.GRUMBOL_FLAG, benchflags.IVIV_FLAG
NONCE_BYTE = 1990                       # gEventGlobal byte 1990 (bits 15920-15927): the tables study's nonce home
CUSTOM = {12: "Iviv", 26: "Pell", 40: "Grumbol", 63: "Kestrel"}
FOUGHT = (26, 40, 63)                   # in the active four for the WRITE battle
PELL = {"commands": ["Airmail", "Reeds"], "cast": ("Signed For", 4),
        "spells": ["Gale Parcel", "Priority Post", "Signed For", "Return Post", "Dead Letter",
                   "Marsh Tide", "Bog Mist", "Mudskipper", "Heron's Watch", "Reed Song"]}
STATE_FILE = REPO / ".harness-runs" / "savecheck-state.json"
PHASE = os.environ.get("BENCH_PHASE", "").strip().lower()


def _sandbox(g) -> Path:
    return g.channel.dir / "save"


def _autosave(g) -> Path:
    return _sandbox(g) / "SavedData_ww_Memoria_Autosave.dat"


def _wait_autosave(g, after: float, what: str) -> dict | None:
    """Wait for the extra autosave file to be rewritten after `after` (epoch seconds); return its decoded tree."""
    path = _autosave(g)
    deadline = time.time() + 30
    while time.time() < deadline:
        if path.exists() and path.stat().st_mtime > after:
            g.wait_frames(30)                       # let the write finish
            return _save.read_extra_tree(path)
        g.wait_frames(15)
    g.check(False, f"{what}: the field-entry autosave was written", str(path))
    return None


def _record(tree: dict) -> dict:
    """The part of a decoded save this check compares: party slots, the nonce, the two bench flags, and each custom
    character's saved fields."""
    com = tree.get("40000_Common") or {}
    blob = base64.b64decode((tree.get("20000_Event") or {}).get("gEventGlobal") or "")
    bit = lambda b: bool(blob[b >> 3] >> (b & 7) & 1) if len(blob) > b >> 3 else None   # noqa: E731
    chars = {}
    for p in com.get("players") or []:
        cid = int(p.get("info", {}).get("slot_no", -1))
        if cid not in CUSTOM:
            continue
        info, cur, basis = p.get("info", {}), p.get("cur", {}), p.get("basis", {})
        chars[str(cid)] = {
            "name": p.get("name"), "level": int(p.get("level", 0)), "exp": int(p.get("exp", 0)),
            "hp": int(cur.get("hp", 0)), "mp": int(cur.get("mp", 0)),
            "max_hp": int(basis.get("max_hp", 0)), "max_mp": int(basis.get("max_mp", 0)),
            "party": int(info.get("party", 0)), "menu_type": int(info.get("menu_type", 0)),
            "serial_no": int(info.get("serial_no", 0)), "equip": [int(e) for e in p.get("equip", [])],
            # [id, ap] LISTS, not tuples: WRITE's record goes through a JSON state file, which turns a tuple into a
            # list, and a list never equals a tuple -- the first READ failed all four characters on that alone
            "ap": sorted([int(a.get("id")), int(a.get("cur"))] for a in p.get("pa_extended") or []),
        }
    return {"slots": [int(s) for s in com.get("slot") or []], "nonce": blob[NONCE_BYTE] if len(blob) > NONCE_BYTE else None,
            "grumbol_flag": bit(GRUMBOL_FLAG), "iviv_flag": bit(IVIV_FLAG), "chars": chars}


def _summary(rec: dict) -> str:
    return "; ".join(f"{c['name']}({cid}) lv{c['level']} exp{c['exp']} hp{c['hp']}/{c['max_hp']} "
                     f"mp{c['mp']}/{c['max_mp']} party{c['party']} preset{c['menu_type']}"
                     for cid, c in rec["chars"].items())


def _continue_from_title(g) -> None:
    """Title -> Continue (the autosave; it takes the cursor by default when one exists)."""
    g.wait_for(lambda s: s.ui_state == "Title", timeout=120, what="the title screen")
    g._sleep_alive(12.0)                     # Memoria is still loading on a cold title
    g.shot("title")
    g.press("confirm")
    g.wait_for(lambda s: s.ui_state == "FieldHUD" and s.field_id > 0, timeout=90,
               what="Continue to load the autosave into a field")
    g._booted_once = True


# ------------------------------------------------------------------------------------------------ phases
def phase_write(g) -> None:
    start = g.log_mark()
    sandbox = _sandbox(g)
    parked = g.run_dir / "sandbox-before"   # an earlier run's autosave must never be what READ loads
    for p in sorted(sandbox.glob("SavedData_ww*.dat")):
        parked.mkdir(parents=True, exist_ok=True)
        shutil.move(str(p), str(parked / p.name))
    g.note("save check -- WRITE")
    g.newgame()

    benchflags._arrive(g, GUILD)
    g.start_battle(SCENE)
    g.wait_turn(timeout=90)
    names = sorted(str(u.get("name", "")).strip() for u in g.state.units(player=True))
    g.check(all(CUSTOM[c] in names for c in FOUGHT), "WRITE: Pell, Grumbol and Kestrel fight", str(names))
    result = g.fight()
    g.check(g.state.field_id == GUILD, "WRITE: the battle is won and play returns to the guild",
            f"result {result}, field {g.state.field_id}, ui {g.state.ui_state}")
    g.wait_control(timeout=60)

    benchflags._arrive(g, ROOM)
    g.calibrate_axes()
    nonce = random.randint(1, 255)
    g.poke(NONCE_BYTE, nonce)
    g.flag(GRUMBOL_FLAG, True)
    g.flag(IVIV_FLAG, True)
    g.wait_frames(10)
    seen = benchflags._bench(g, "1-before-save")
    benchflags._expect(g, seen, "WRITE", {"Grumbol": True, "Iviv": True, "Kestrel": True})

    before = time.time()
    benchflags._arrive(g, ROOM)                  # re-entering the room autosaves everything above
    tree = _wait_autosave(g, before, "WRITE")
    if tree is None:
        return
    rec = _record(tree)
    print(f"[savecheck] WRITE saved: slots {rec['slots']}, nonce {rec['nonce']} (set {nonce}), "
          f"flags {rec['grumbol_flag']}/{rec['iviv_flag']}\n[savecheck]   {_summary(rec)}")
    g.check(rec["nonce"] == nonce, "WRITE: the autosave carries this run's nonce", f"{rec['nonce']} vs {nonce}")
    g.check(rec["slots"][:2] == [0, 26] and 40 not in rec["slots"] and 63 not in rec["slots"],
            "WRITE: the saved party is Zidane and Pell (Grumbol and Kestrel benched)", str(rec["slots"]))
    g.check(set(rec["chars"]) == {str(c) for c in CUSTOM}, "WRITE: the save holds ids 12, 26, 40 and 63",
            str(sorted(rec["chars"])))
    g.check(all(rec["chars"].get(str(c), {}).get("party") == 1 for c in CUSTOM),
            "WRITE: all four are saved with their bench flag set", _summary(rec))
    for c in FOUGHT:
        ch = rec["chars"].get(str(c), {})
        g.check(ch.get("exp", 0) > 0 or ch.get("mp", 0) < ch.get("max_mp", 0),
                f"WRITE: {CUSTOM[c]} carries a value only play creates (EXP or spent MP)", str(ch))
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps({"nonce": nonce, "written": time.time(), "record": rec,
                                      "write_run": str(g.run_dir)}, indent=1), encoding="utf-8")
    shutil.copy2(_autosave(g), g.run_dir / "autosave-written.dat")
    ex = g.exceptions_since(start)
    g.check(not ex, "WRITE: no engine exception", "; ".join(f"{e.type}: {e.message}" for e in ex)[:2000])


def phase_read(g) -> None:
    start = g.log_mark()
    want = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    saved = want["record"]
    g.note("save check -- READ")
    before = time.time()
    _continue_from_title(g)
    g.check(g.state.field_id == ROOM, "READ: Continue lands in the room the save was made in",
            f"field {g.state.field_id}")
    g.wait_control(timeout=60)

    tree = _wait_autosave(g, before, "READ")
    if tree is not None:
        rec = _record(tree)
        print(f"[savecheck] READ re-saved: slots {rec['slots']}, nonce {rec['nonce']}\n[savecheck]   {_summary(rec)}")
        shutil.copy2(_autosave(g), g.run_dir / "autosave-after-load.dat")
        g.check(rec["nonce"] == want["nonce"], "READ: the nonce proves this run's save was the one loaded",
                f"{rec['nonce']} vs {want['nonce']}")
        g.check(rec["slots"] == saved["slots"], "READ: the party slots load unchanged", f"{rec['slots']} vs {saved['slots']}")
        g.check(rec["grumbol_flag"] and rec["iviv_flag"], "READ: both bench flags load set",
                f"{rec['grumbol_flag']}/{rec['iviv_flag']}")
        for cid, name in CUSTOM.items():
            a, b = saved["chars"].get(str(cid)), rec["chars"].get(str(cid))
            diff = {k: (a.get(k), b.get(k)) for k in (a or {}) if b is None or a.get(k) != b.get(k)}
            g.check(a is not None and b is not None and not diff,
                    f"READ: {name} (id {cid}) loads unchanged -- level, EXP, HP/MP, preset, bench flag, gear, AP",
                    str(diff) if diff else "")

    g.calibrate_axes()
    seen = benchflags._bench(g, "2-after-load")
    benchflags._expect(g, seen, "READ", {"Grumbol": True, "Iviv": True, "Kestrel": True})

    pell = saved["chars"]["26"]
    g.start_battle(SCENE)
    g.wait_turn(timeout=90)
    units = {str(u.get("name", "")).strip(): u for u in g.state.units(player=True)}
    g.check("Pell" in units, "READ: Pell joins the battle by name", str(sorted(units)))
    if "Pell" in units:
        u = units["Pell"]
        g.check(int(u.get("hp", -1)) == pell["hp"] and int(u.get("mp", -1)) == pell["mp"],
                "READ: Pell fights with the HP and MP the save held",
                f"battle hp {u.get('hp')} mp {u.get('mp')} vs saved {pell['hp']}/{pell['mp']}")
        slot = u.get("slot")
        menu = g.menus(slot)
        cmds = [str(c.get("name")) for c in menu.get("commands", []) if c.get("offered", True)]
        abil = [str(a.get("name", "")).strip() for a in menu.get("abilities") or []]
        g.check(all(c in cmds for c in PELL["commands"]), "READ: Pell's minted commands are on his menu", str(cmds))
        g.check(all(s in abil for s in PELL["spells"]), "READ: all ten of Pell's spells are listed", str(abil))
        spell, cost = PELL["cast"]
        for _ in range(20):
            turn = g.wait_turn(timeout=90)
            if turn == slot:
                break
            g.act("Defend", slot=turn)
        mp0 = int(next((x for x in g.state.units(player=True) if x.get("slot") == slot), {}).get("mp", -1))
        g.act(spell, slot=slot)
        try:
            g.wait_for(lambda s: int(next((x for x in s.units(player=True) if x.get("slot") == slot), {})
                                     .get("mp", -1)) == mp0 - cost, timeout=45, what=f"Pell's MP to drop by {cost}")
            paid = True
        except Exception:                                  # noqa: BLE001 -- a failed check, not a crash
            paid = False
        g.check(paid, f"READ: Pell casts {spell!r} and pays {cost} MP", f"MP before {mp0}")
        g.shot("3-pell-cast")
    ex = g.exceptions_since(start)
    g.check(not ex, "READ: no engine exception", "; ".join(f"{e.type}: {e.message}" for e in ex)[:2000])


def run(g) -> None:
    if PHASE == "write":
        phase_write(g)
    elif PHASE == "read":
        phase_read(g)
    else:
        raise SystemExit("BENCH_PHASE must be write or read (benchcheck_run.py on save-write|save-read)")
