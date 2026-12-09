"""Check the fixes for the owner's first playthrough notes (HANDOFF.md, 2026-12-08) in the real game.

    py tools/play.py studies/village-cave-campaign/blockout/check_fixes.py
    HM_PARTS=CS py tools/play.py ...            # only some parts

  C  NOTE 1, THE CHOICE WINDOW (HM_ELDER): talk to the Elder. His choice window must be up FULLY DRAWN a few
     frames after it opens. The control is his reply ("Not yet."), ordinary dialogue, photographed the same
     number of frames after IT opens: that one is still typing. Two frames to read, one check on the tag.
  S  NOTE 6, THE SAVE MOOGLE (HM_MOUTH): talk to the moogle, Save, Yes, leave the save screen. His menu must be
     up again, and Cancel must end the talk and give control back.
  B  NOTES 4 AND 5, THE BOSS (a TEST COPY of HM_LAIR, HM_TEST_LAIR, default 31690): the same room and logic with
     the fight swapped for stock scene 67 (the first Evil Forest battle), because a New Game party cannot win
     the stand-in boss. Walk in, win, and on the return: boss_down is set, the Warden is gone, the throne gives
     the stone; then leave, come back and walk over the band again: no second fight.
  R  THE REAL ROOM (HM_LAIR): with boss_down set the Warden is absent and the band is quiet; with it clear, the
     walk in starts the real fight. The run ends there (the harness closes the game it launched).

Writes out/check_fixes.json.
"""
import json
import math
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "ff9mapkit"))          # THIS worktree's kit, not an installed one
sys.path.insert(0, str(HERE))
import rooms as RM  # noqa: E402
from walk_all import bgi_of, settle, where  # noqa: E402

PARTS = os.environ.get("HM_PARTS", "CSBR")
TEST_LAIR = int(os.environ.get("HM_TEST_LAIR", "31690"))
OUT = RM.OUT / "check_fixes.json"
F_ELDER_QUEST, F_BOSS_DOWN, F_STONE_TAKEN, F_STONE_RETURNED = 8800, 8801, 8802, 8803
F_ELDER_WAITING, F_LAIR_STONE_ONCE = 8745, 8793
WARDEN = (0, 330)                                    # hm_lair.scene.toml: [[npc]] Root Warden
FRAMES_AFTER_OPEN = 6                                # how long after a window opens it is photographed


def walk(g, points, what):
    for (x, z) in points:
        try:
            g.walk_to(x, z, tolerance=60.0, max_bursts=40)
        except Exception as err:                     # noqa: BLE001 -- a wall or a body: the next step judges
            g._log(f"{what}: walk to ({x}, {z}) ended: {err!r}")


def actors_near(st, spot, r=200.0):
    """The SHOWN actors within r of a spot (None when the engine could not list them this sample)."""
    objs = st.objects
    if objs is None:
        return None
    return [o for o in objs if o.get("shown", True) and o.get("x") is not None
            and math.hypot(o["x"] - spot[0], o["z"] - spot[1]) <= r]


def talk(g, toward, what, tries=((0, 0), (60, 0), (-60, 0), (0, -60))):
    """Press Confirm facing `toward`: a short step at it turns him, then the press. A few nearby stances."""
    for dx, dz in tries:
        px, _py, pz = g.state.pos
        if px is None:
            break
        try:                                          # a step AT the actor: his body stops it and leaves him facing it
            g.walk_to(toward[0] + dx, toward[1] + dz, tolerance=140.0, max_bursts=4)
        except Exception as err:                      # noqa: BLE001
            g._log(f"{what}: the step at it ended: {err!r}")
        st = g.interact(timeout=4.0)
        if st is not None:
            return st
    return None


def run(g):
    report = {}
    rooms = {k: RM.Room(k) for k in RM.ORDER}
    g.newgame()
    g.no_encounters(True)

    # ---- C: the Elder's choice window pops fully drawn ---------------------------------------------------
    if "C" in PARTS:
        for bit in (F_ELDER_QUEST, F_ELDER_WAITING, F_STONE_TAKEN, F_STONE_RETURNED):
            g.flag(bit, False)
        g.warp(rooms["elder"].id, entrance=1)
        g.wait_frames(90)
        settle(g, "elder")
        walk(g, [(100, -900), (-260, -620)], "elder")
        st = talk(g, (-410, -430), "the Elder")
        rec = {"opened": st is not None}
        g.check(st is not None, "elder: a window opens when he is spoken to", "nothing answered the press")
        if st is not None:
            g.wait_frames(FRAMES_AFTER_OPEN)             # photograph FIRST: a typed prompt is not "ready" until it
            rec["choice_shot"] = str(g.shot("elder-choice-just-opened"))   # has finished, and waiting would hide that
            raw = " ".join(g.state.raw_texts)
            rec["raw"] = raw[:400]
            g.check("IMME" in raw, "elder: the choice entry carries the instant tag", raw[:160])
            try:
                st = g.wait_for(lambda s: s.dialog_open and s.choice is not None, timeout=20.0,
                                what="the Elder's choice to be ready")
                rec["choice"] = st.choice
            except Exception as err:                    # noqa: BLE001
                rec["choice_error"] = repr(err)
            g.check(g.state.choice is not None, "elder: it is his choice window", f"{g.state.text[:80]!r}")
            g.choose(1)                                # "Not yet." -> his reply, ordinary typed dialogue
            try:
                g.wait_for(lambda s: s.dialog_open and s.choice is None and "understand" in s.text,
                           timeout=8.0, what="the Elder's reply")
                g.wait_frames(FRAMES_AFTER_OPEN)
                rec["reply_shot"] = str(g.shot("elder-reply-just-opened"))   # THE CONTROL: this one is mid-type
                rec["reply"] = g.state.text
            except Exception as err:                    # noqa: BLE001
                rec["reply_error"] = repr(err)
            try:
                g.advance()
            except Exception as err:                    # noqa: BLE001
                g._log(f"elder: paging the reply out: {err!r}")
            settle(g, "elder after the choice")
        report["choice"] = rec

    # ---- S: the save moogle's menu comes back after the save ----------------------------------------------
    if "S" in PARTS:
        g.warp(rooms["mouth"].id, entrance=1)
        g.wait_frames(90)
        settle(g, "mouth")
        try:
            g.route_to(600, -480, walkmesh=bgi_of(g, rooms["mouth"]), npcs=True, unstick=True, timeout=45.0)
        except Exception as err:                        # noqa: BLE001
            g._log(f"mouth: route to the save zone ended: {err!r}")
            walk(g, [(560, -1150), (880, -1000), (880, -560), (600, -480)], "mouth")
        st = talk(g, (720, -330), "the save moogle")
        rec = {"opened": st is not None, "ui": []}
        if st is not None:
            try:
                st = g.wait_for(lambda s: s.dialog_open and s.choice is not None, timeout=10.0,
                                what="the moogle's menu to be ready")
            except Exception as err:                    # noqa: BLE001
                rec["menu_error"] = repr(err)
                st = g.state
        g.check(st is not None and st.choice is not None, "moogle: his menu opens",
                "nothing answered the press" if st is None else st.text[:80])
        if st is not None and st.choice is not None:
            rec["menu"] = menu = st.text
            rows = int(st.choice.get("count") or 0)
            rec["rows"] = st.choice.get("options")
            g.choose(0)                                 # Save
            g.wait_for(lambda s: s.dialog_open and s.choice is not None and s.text != menu, timeout=10.0,
                       what="the save confirm")
            rec["confirm"] = g.state.text
            g.choose(0)                                 # Yes -> the act, then the save screen
            try:
                st = g.wait_for(lambda s: s.ui_state not in ("FieldHUD", None), timeout=30.0,
                                what="the save screen")
                rec["ui"].append(st.ui_state)
                g.wait_frames(60)
                rec["save_shot"] = str(g.shot("moogle-save-screen"))
                for _ in range(8):                      # leave it: Cancel until the field is back
                    if g.state.ui_state == "FieldHUD":
                        break
                    g.press("cancel", 4)
                    g.wait_frames(40)
                    rec["ui"].append(g.state.ui_state)
                g.check(g.state.ui_state == "FieldHUD", "moogle: back on the field after the save screen",
                        f"ui {g.state.ui_state!r}")
            except Exception as err:                    # noqa: BLE001
                rec["save_error"] = repr(err)
                g.check(False, "moogle: the save screen opens", repr(err))
            try:                                        # THE FIX: his menu is up again
                st = g.wait_for(lambda s: s.dialog_open and s.choice is not None, timeout=20.0,
                                what="the moogle's menu to come back")
                rec["menu_again"] = st.text
                g.wait_frames(20)
                rec["again_shot"] = str(g.shot("moogle-menu-again"))
                g.check(st.text.strip() == rec["menu"].strip(), "moogle: his menu is back after the save",
                        st.text[:80])
                g.choose(max(rows - 1, 1))              # Cancel, the last row
                st = g.wait_control(timeout=20.0)
                g.check(st.control and not st.dialog_open, "moogle: Cancel ends the talk",
                        f"control {st.control} dialog {st.dialog_open}")
            except Exception as err:                    # noqa: BLE001
                rec["again_error"] = repr(err)
                g.check(False, "moogle: his menu is back after the save", repr(err))
        report["moogle"] = rec

    # ---- B: winning the fight (the test copy) -------------------------------------------------------------
    if "B" in PARTS:
        for bit in (F_BOSS_DOWN, F_STONE_TAKEN, F_LAIR_STONE_ONCE):
            g.flag(bit, False)
        g.watch(F_BOSS_DOWN, F_STONE_TAKEN)
        g.warp(TEST_LAIR, entrance=1)
        g.wait_frames(60)
        settle(g, "test lair")
        g.wait_frames(60)
        before = actors_near(g.state, WARDEN)
        rec = {"warden_before": before, "boss_down_before": g.state.flag(F_BOSS_DOWN)}
        g.check(bool(before), "boss: the Warden stands before the fight", f"{before!r}")
        epoch = g.state.battle_epoch
        walk(g, [(0, -160)], "test lair")
        try:
            g.wait_battle(timeout=45.0, after_epoch=epoch)
            rec["boss_down_in_battle"] = g.state.flag(F_BOSS_DOWN)
            g.check(g.state.flag(F_BOSS_DOWN) is False, "boss: boss_down is still clear when the fight starts",
                    f"{g.state.flag(F_BOSS_DOWN)!r}")
            rec["result"] = g.fight()
            rec["left"] = g.leave_battle(stop_on_field=True)
            st = g.wait_for(lambda s: s.ui_state == "FieldHUD" and s.field_id == TEST_LAIR and not s.fading,
                            timeout=60.0, what="the room after the fight")
            g.wait_frames(45)
            rec["shot_after"] = str(g.shot("boss-after-fight"))
            g.expect_flag(F_BOSS_DOWN, True)            # NOTE 5: the win itself wrote it
            after = actors_near(g.state, WARDEN)
            rec["warden_after"] = after
            g.check(after == [], "boss: the Warden is gone when the room comes back", f"{after!r}")   # NOTE 4
            st = settle(g, "test lair after the fight")
            g.check(bool(st.control), "boss: control is back after the fight", f"control {st.control}")
            walk(g, [(0, 200), (0, 560)], "to the throne")      # straight through where he stood
            rec["at_throne"] = where(g.state)
            st = g.interact(timeout=6.0)
            rec["throne"] = None if st is None else st.text
            g.check(st is not None and "stone" in st.text, "boss: the throne gives the stone", f"{rec['throne']!r}")
            if st is not None:
                g.advance()
            g.expect_flag(F_STONE_TAKEN, True)
        except Exception as err:                        # noqa: BLE001
            rec["error"] = repr(err)
            rec["shot_error"] = str(g.shot("boss-error"))
            g.check(False, "boss: the fight is won and the room comes back", repr(err))
        # leave without... and come back: no second fight (the stone is taken here; note 5's case is the flag,
        # which is set either way -- the band reads boss_down, not the stone)
        g.flag(F_STONE_TAKEN, False)
        g.flag(F_LAIR_STONE_ONCE, False)                 # as if the stone had been left on the throne
        g.warp(TEST_LAIR, entrance=1)
        g.wait_frames(60)
        settle(g, "test lair again")
        g.wait_frames(60)
        again = actors_near(g.state, WARDEN)
        g.check(again == [], "boss: on the next visit the Warden is absent", f"{again!r}")
        epoch = g.state.battle_epoch
        walk(g, [(0, -160), (0, 100)], "test lair again")
        g.wait_frames(240)                               # the war cry held 75 frames before the old fight
        st = g.state
        rec["second_visit"] = {"ui": st.ui_state, "epoch": (epoch, st.battle_epoch), "at": where(st)}
        g.check(st.ui_state == "FieldHUD" and st.battle_epoch == epoch and not st.dialog_open,
                "boss: no second fight after leaving the stone", f"{rec['second_visit']!r}")
        report["boss_win"] = rec

    # ---- R: the real room ------------------------------------------------------------------------------
    if "R" in PARTS:
        rec = {}
        g.flag(F_BOSS_DOWN, True)
        g.warp(rooms["lair"].id, entrance=1)
        g.wait_frames(60)
        settle(g, "lair, beaten")
        g.wait_frames(60)
        gone = actors_near(g.state, WARDEN)
        g.check(gone == [], "lair: with boss_down set the Warden is absent", f"{gone!r}")
        rec["shot_beaten"] = str(g.shot("lair-beaten"))
        g.flag(F_BOSS_DOWN, False)
        g.warp(rooms["lair"].id, entrance=1)
        g.wait_frames(60)
        settle(g, "lair")
        g.wait_frames(60)
        here = actors_near(g.state, WARDEN)
        g.check(bool(here), "lair: with boss_down clear the Warden stands", f"{here!r}")
        epoch = g.state.battle_epoch
        walk(g, [(0, -160)], "lair")
        try:
            g.wait_battle(timeout=45.0, after_epoch=epoch)
            g.wait_frames(240)
            rec["shot_battle"] = str(g.shot("lair-battle"))
            g.check(True, "lair: the real fight starts")
        except Exception as err:                        # noqa: BLE001
            rec["error"] = repr(err)
            g.check(False, "lair: the real fight starts", repr(err))
        report["lair"] = rec

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    g._log(f"wrote {OUT}")
