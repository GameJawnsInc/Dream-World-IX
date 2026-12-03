"""Do the three Party rows Memoria v2026.11.09 made readable show the game's own counters?

The dashboard on bench 30801 gained three lines: Battles (``Null.SBit[11]``), Escapes
(``Null.SBit[12]``) and Category kills (``const(i) B_CATEGORY_KILL_COUNT``, summed over 0..7). They
were built from the engine source and tested offline. This is the in-game half.

WHY A NEW GAME CANNOT ANSWER IT. A fresh save reads 0 / 0 / 0, and 0 is also what an engine without
these reads returns. So every claim here is about a number MOVING, by an amount fixed before the
fight:

  1. read the page (the baseline);
  2. RUN AWAY from one battle      -> Battles +1, Escapes +1, Category kills +0;
  3. WIN against an enemy that has one category   -> Battles +1, Escapes +0, Category kills +1;
  4. WIN against an enemy that has NO category    -> Battles +1, Escapes +0, Category kills +0;
  5. let the field entry autosave, read that save OFFLINE with ``ff9mapkit.journal``: the three rows
     must equal the page.

Step 4 is the one that shows what "Category kills" is: a kill of an enemy with no category moves
nothing, which is why the line is not called "kills".

THE INDEPENDENT READS. Battles is compared with ``battle.epoch``, which the harness agent publishes
straight from ``party.battle_no`` -- a second reader of the same field that shares nothing with the
script expression. How many categories each enemy has comes from the install's own battle scene, read
before the game is touched, and each enemy on the field is matched to its record by max HP.

The save in step 5 is the harness SANDBOX save (``x64/ff9harness/save/``), never the owner's. It is
also the first save in the ``kills_per_category`` layout the new engine writes that the offline
reader meets.

    py tools/play.py studies/completion-journal/bench/party_counters_check.py

Battle scene 67 is BSC_EF_R007 (Evil Forest). Its two patterns field one enemy each: record 0 has no
category, record 1 has one (Beast) and is level 1, so a level-1 party escapes it at 12% a second.
"""
from __future__ import annotations

import pathlib
import re
import struct
import sys
import time

# The kit of THIS checkout (the journal reader under test), not whichever one is installed.
_KIT = pathlib.Path(__file__).resolve().parents[3] / "ff9mapkit"
if str(_KIT) not in sys.path:
    sys.path.insert(0, str(_KIT))

FIELD = 30801
EAST = (210.0, -837.0)          # the dashboard's responder (the choice menu)
SCENE = 67
PAGE = "Party"
ROWS = {"gil": "Gil", "key_items": "Key items", "battles": "Battles", "escapes": "Escapes",
        "category_kills": "Category kills"}


# ------------------------------------------------------------------ the scene, from the install
def scene_records(scene: int) -> dict:
    """``{"patterns": [[record, ...], ...], "records": {i: {"hp", "level", "categories"}}}`` for one
    battle scene, from its raw16 (``SB2_MON_PARM``: max HP u16 @12, level @64, category flags @65)."""
    from ff9mapkit.battle import locate
    blob = locate._scan_raw16()[int(scene)]
    patcount, typcount = blob[1], blob[2]
    patterns = []
    for p in range(patcount):
        off = 8 + 56 * p
        patterns.append([blob[off + 8 + 12 * j] for j in range(blob[off + 1])])
    base = 8 + 56 * patcount
    records = {}
    for t in range(typcount):
        rec = blob[base + 116 * t: base + 116 * (t + 1)]
        records[t] = {"hp": struct.unpack_from("<H", rec, 12)[0], "level": rec[64],
                      "categories": bin(rec[65]).count("1")}
    return {"patterns": patterns, "records": records}


def _pattern_of(scene: dict, want_categories: int) -> int:
    """The pattern that fields exactly ONE enemy with ``want_categories`` categories."""
    for i, members in enumerate(scene["patterns"]):
        if len(members) == 1 and scene["records"][members[0]]["categories"] == want_categories:
            return i
    raise RuntimeError(f"scene {SCENE} has no one-enemy pattern with {want_categories} categor(ies): {scene}")


# ------------------------------------------------------------------ the page
def parse_party(text: str) -> "dict | None":
    """The five numbers of a rendered Party page, or None while any is missing (a tag not yet
    substituted, a page still opening)."""
    out = {}
    for key, label in ROWS.items():
        m = re.search(r"^" + re.escape(label) + r"\s+(-?\d+)", text, re.M)
        if not m:
            return None
        out[key] = int(m.group(1))
    return out


def _open_menu(g, field: int):
    """Stand at the responder and open the dashboard's menu. One re-warp if the spot does not answer
    (a battle hands the field back wherever its own re-entry puts the player)."""
    for attempt in range(2):
        g.wait_control(timeout=60)
        g.walk_to(*EAST, tolerance=45, strict=False)
        # Two presses from the same spot before giving the spot up: one silent press cannot tell a
        # Confirm the field dropped from a responder that does not answer here.
        for press in range(2):
            st = g.state
            opened = g.interact(timeout=6)
            if opened is not None and opened.choice:
                return opened
            if opened is not None:                # something else answered: page it out and retry
                g.advance(max_pages=6)
            print(f"[party] attempt {attempt} press {press}: nothing opened at "
                  f"({st.player_x}, {st.player_z}), control={st.control}")
            g.wait_frames(30)
        print(f"[party] attempt {attempt}: the responder did not open the menu -- warping in again")
        g.warp(field)
        g.wait_frames(60)
    return None


def read_party(g, field: int, tag: str) -> "dict | None":
    """Open the menu, take the Party page, read its numbers, and leave the dialogue."""
    if _open_menu(g, field) is None:
        g.check(False, f"[{tag}] the dashboard menu opens", repr(g.state))
        return None
    index = g.option_index(PAGE)
    took = g.choose_landed(index)
    if not took.get("landed"):
        g.check(False, f"[{tag}] the menu takes the {PAGE!r} row", repr(took))
        return None
    try:
        st = g.wait_for(lambda s: s.dialog_open and not s.choice and parse_party(s.text) is not None,
                        timeout=20.0, what="the Party page with its five numbers")
    except Exception as err:                      # noqa: BLE001 -- report what was on screen instead
        g.check(False, f"[{tag}] the Party page renders five numbers", f"{err}; on screen: {g.state.text!r}")
        return None
    vals = parse_party(st.text)
    print(f"[party] {tag}: {vals}   <- {st.text!r}")
    # The numbers above are the engine's rendered text, which is complete the moment the window
    # opens; the SCREEN types it in over the next seconds. Wait for that before the frame, or the
    # frame shows an empty box (the first run's did).
    g.wait_frames(240)
    g.shot(f"party-{tag}")

    # Leave: Confirm the page away (the handler loops menu -> page until Close), then take the last
    # row. A Confirm is pressed only on a sample with no menu up, so it cannot answer the menu.
    for _ in range(8):
        if g.state.choice is not None:
            break
        g.press("confirm", 3)
        try:
            g.wait_for(lambda s: s.choice is not None, timeout=2.5, what="the menu to come back")
        except Exception:                         # noqa: BLE001 -- still typing or closing: press again
            pass
    st = g.wait_for(lambda s: s.choice is not None, timeout=15.0, what="the dashboard menu to come back")
    last = int(st.choice.get("count", 0)) - 1
    closed = g.choose_landed(last)
    if not closed.get("landed"):
        print(f"[party] the Close row did not land: {closed}")
    g.wait_control(timeout=60)
    return vals


# ------------------------------------------------------------------ the battles
def _enemy_categories(g, scene: dict) -> "tuple[int, list]":
    """``(categories summed over the enemies on the field, their max HPs)`` -- each enemy matched to
    its scene record by max HP. Raises on an enemy the scene's records do not explain."""
    by_hp = {r["hp"]: r["categories"] for r in scene["records"].values()}
    if len(by_hp) != len(scene["records"]):
        raise RuntimeError(f"scene {SCENE}: two records share a max HP, so HP cannot tell them apart")
    hps = [int(u.get("hp_max", -1)) for u in g.state.units(player=False)]
    return sum(by_hp[h] for h in hps), hps


def _back_to_field(g) -> None:
    g.leave_battle()
    g.wait_for(lambda s: s.ui_state == "FieldHUD" and not s.in_battle, timeout=90.0,
               what="the field to come back after the battle")
    g.wait_control(timeout=60)


def flee_one(g, scene: dict, group: int) -> "dict | None":
    g.start_battle(SCENE, group=group)
    cats, hps = _enemy_categories(g, scene)
    print(f"[party] flee: enemies max HP {hps} ({cats} categor(ies)), can_escape={g.state.can_escape}")
    try:
        g.wait_turn(timeout=90.0)
    except Exception as err:                      # noqa: BLE001 -- the hold does not need a prompt
        print(f"[party] flee: no prompt before the hold ({err})")
    # The escape roll counts REAL seconds and the fight runs on game time: slow the game while the
    # bumpers are held, so the party takes a tenth of the hits per roll.
    got = False
    g.timescale(0.1)
    try:
        for attempt in range(3):
            got = g.flee(timeout=60.0)
            print(f"[party] flee attempt {attempt}: escaped={got} result={g.state.battle_result_name}")
            if got or not g.state.in_battle:
                break
    finally:
        g.timescale(1.0)
    try:
        g.wait_for(lambda s: s.battle_result == 4 or not s.in_battle, timeout=60.0,
                   what="the escape to finish")
    except Exception as err:                      # noqa: BLE001
        print(f"[party] flee: the battle did not end: {err}")
    result = g.state.battle_result
    if not g.check(result == 4, "the party runs away from the first battle",
                   f"result={g.state.battle_result_name}"):
        return None
    _back_to_field(g)
    return {"kills": 0}


def win_one(g, scene: dict, group: int, what: str) -> "dict | None":
    g.start_battle(SCENE, group=group)
    cats, hps = _enemy_categories(g, scene)
    print(f"[party] {what}: enemies max HP {hps} ({cats} categor(ies) between them)")
    result = g.fight(timeout=240.0, finish=False)
    bonus = dict(g.state.battle.get("bonus", {}))
    if not g.check(result == 1, f"the party wins the battle against {what}",
                   f"result={g.state.battle_result_name} bonus={bonus}"):
        return None
    _back_to_field(g)
    return {"kills": cats, "gil": int(bonus.get("gil", 0))}


# ------------------------------------------------------------------ the scenario
def run(g, field: int = FIELD):
    g.note("completion journal: the three Party rows of Memoria v2026.11.09")
    scene = scene_records(SCENE)                  # read-only, and before the game is touched
    with_cat, without_cat = _pattern_of(scene, 1), _pattern_of(scene, 0)
    print(f"[party] scene {SCENE}: {scene}; one-category pattern {with_cat}, no-category pattern {without_cat}")

    g.newgame()
    g.warp(field)
    g.wait_frames(60)
    g.calibrate_axes()

    # ---- 1. the baseline ---------------------------------------------------------------------
    p0 = read_party(g, field, "0-baseline")
    if p0 is None:
        return
    e0 = g.state.battle_epoch
    g.check(p0["battles"] == e0, "Battles shows the engine's own battle count (party.battle_no)",
            f"page {p0['battles']}, the agent's read of party.battle_no {e0}")

    def judge(tag, page, prev, *, battles, escapes, kills, gil=None):
        epoch = g.state.battle_epoch
        g.check(page["battles"] == prev["battles"] + battles == epoch,
                f"[{tag}] Battles went up by {battles} and still equals party.battle_no",
                f"{prev['battles']} -> {page['battles']}, party.battle_no {epoch}")
        g.check(page["escapes"] == prev["escapes"] + escapes,
                f"[{tag}] Escapes went up by {escapes}", f"{prev['escapes']} -> {page['escapes']}")
        g.check(page["category_kills"] == prev["category_kills"] + kills,
                f"[{tag}] Category kills went up by {kills}",
                f"{prev['category_kills']} -> {page['category_kills']}")
        if gil is not None:                       # the control: a row confirmed long ago moves too
            g.check(page["gil"] == prev["gil"] + gil, f"[{tag}] Gil went up by the battle's {gil}",
                    f"{prev['gil']} -> {page['gil']}")

    # ---- 2. run away --------------------------------------------------------------------------
    if flee_one(g, scene, with_cat) is None:
        return
    p1 = read_party(g, field, "1-after-fleeing")
    if p1 is None:
        return
    judge("fled", p1, p0, battles=1, escapes=1, kills=0)

    # ---- 3. win against an enemy with one category ---------------------------------------------
    won = win_one(g, scene, with_cat, "an enemy that has one category")
    if won is None:
        return
    g.check(won["kills"] == 1, "that enemy carries exactly one category in the scene's data", repr(won))
    p2 = read_party(g, field, "2-after-a-category-kill")
    if p2 is None:
        return
    judge("category kill", p2, p1, battles=1, escapes=0, kills=won["kills"], gil=won["gil"])

    # ---- 4. win against an enemy with no category ----------------------------------------------
    won = win_one(g, scene, without_cat, "an enemy that has no category")
    if won is None:
        return
    g.check(won["kills"] == 0, "that enemy carries no category in the scene's data", repr(won))
    p3 = read_party(g, field, "3-after-a-kill-with-no-category")
    if p3 is None:
        return
    judge("kill with no category", p3, p2, battles=1, escapes=0, kills=0, gil=won["gil"])

    # ---- 5. the save, read offline ---------------------------------------------------------------
    import ff9mapkit
    from ff9mapkit import journal as J
    from ff9mapkit import sjbinary as SJ
    assert pathlib.Path(ff9mapkit.__file__).resolve().is_relative_to(_KIT), ff9mapkit.__file__
    extra = g.channel.dir / "save" / "SavedData_ww_Memoria_Autosave.dat"
    t0 = time.time()
    g.warp(field)                                 # a field entry autosaves -- into the harness sandbox
    g.wait_frames(60)
    deadline = time.time() + 30.0
    while time.time() < deadline and not (extra.is_file() and extra.stat().st_mtime >= t0 - 1.0):
        g.wait_frames(30)
    fresh = extra.is_file() and extra.stat().st_mtime >= t0 - 1.0
    if not g.check(fresh, "the field entry wrote the sandbox autosave", f"{extra} (looked for a write after {t0:.0f})"):
        return
    state = J.load_state(str(extra))[0]
    rep = J.build_report(state)
    offline = {k: rep.by_id(rid) for k, rid in (("battles", "party.battles"), ("escapes", "party.escapes"),
                                                ("category_kills", "party.kills_by_category"))}
    for key, row in offline.items():
        g.check(row.status == "tracked" and row.value == p3[key],
                f"`journal report` on that save agrees with the page: {ROWS[key]}",
                f"offline {row.status} {row.value} ({row.detail!r}), page {p3[key]}")
    has_array = SJ.get_path(state.common, "kills_per_category") is not None
    has_leaves = SJ.get_path(state.common, "humanoid_no") is not None
    g.check(has_array and not has_leaves,
            "and the save holds kills by category as the new engine's one array, not the eight old values",
            f"kills_per_category present={has_array}, humanoid_no present={has_leaves}")
    total = rep.by_id("party.kills_total")
    print(f"[party] offline: battles {offline['battles'].value}, escapes {offline['escapes'].value}, "
          f"kills by category {offline['category_kills'].value} ({offline['category_kills'].detail}), "
          f"enemies defeated {total.value} ({total.status})")
