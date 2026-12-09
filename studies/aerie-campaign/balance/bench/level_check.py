"""Two questions for the running game, on bench 30975 (level_bench.field.toml).

1. DOES THE STARTING LEVEL WORK? ``[[on_entry]] levels = { freya = 22, steiner = 22 }`` had only ever been
   byte-tested. Here the game itself is asked: in a battle, each of the two publishes its level, maximum HP and MP.
   Expected from the install's own level table: Freya 22 / 982 HP / 78 MP, Steiner 22 / 1134 HP / 63 MP, both at
   full HP. The result screen of a won fight shows each one's experience: the level's threshold (22,486) counting
   up by half the fight's XP. Then the room is left and entered again, and the next result screen must start from
   where the last one ended: the level is not put back.

2. WHAT DO REAL FIGHTS LOOK LIKE, FRAME BY FRAME? Every published frame of each fight is written down (every unit's
   HP, turn gauge, animation, busy flag, row) to ``tape-<name>.jsonl`` in the run folder. ``compare_tape.py`` reads
   those afterwards and lays them beside the fight simulator: every damage number must be one the simulator's
   formula can produce, and the lengths of the animations set the simulator's timing.

The fights are stock battle scenes, unchanged. In an "attack" fight everyone attacks every turn. In a "mixed" one
Freya jumps and Steiner drinks a Potion on his first turn and when he is under half HP, so those two animations
are on the tape as well. A lost fight is a result too; nothing here requires a win.

    py tools/play.py studies/aerie-campaign/balance/bench/level_check.py
"""
from __future__ import annotations

import json
import re
import time

FIELD = 30975
OTHER_FIELD = 30801                  # a registered bench to leave to and come back from
# (name, battle scene id, formation, plan): Zuu GT_R000, three Soldiers AC_E076B, Griffin FR_R005.
# The easy ones first: the experience checks need won fights, and a lost one ends the run at the title screen.
FIGHTS = [("zuu-1", 320, 0, "attack"), ("zuu-2", 320, 0, "mixed"), ("soldiers", 62, 1, "mixed"),
          ("griffin-2", 93, 0, "mixed")]
REENTER_BEFORE = "zuu-2"             # leave the room and come back before this fight
FIGHT_SECONDS = 150.0                # a fight that runs longer than this is finished off the tape
EXPECT = {"Freya": (22, 982, 78), "Steiner": (22, 1134, 63)}
LEVEL_22_EXP = 22486

UNIT_KEYS = ("slot", "id", "player", "name", "hp", "hp_max", "mp", "mp_max", "atb", "atb_max", "alive", "level",
             "cmd_busy", "anim", "anim_frame", "away", "acting", "status", "can_act", "row", "targetable")


class Tape:
    """Every distinct published frame of one fight, with the wall time it was read at."""

    def __init__(self, g, name):
        self.g, self.name, self.rows, self.last = g, name, [], -1
        self.commands = []

    def poll(self):
        st = self.g.state
        if st.in_battle and st.frame != self.last:
            self.last = st.frame
            self.rows.append({
                "f": st.frame, "t": round(time.time(), 4), "result": st.battle_result,
                "phase": (st.battle.get("battle") or {}).get("phase"), "turn": st.turn_slot,
                "units": [{k: u.get(k) for k in UNIT_KEYS} for u in st.units()]})
        return st

    def write(self):
        path = self.g._artifact_dir() / f"tape-{self.name}.jsonl"
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"name": self.name, "commands": self.commands}) + "\n")
            for row in self.rows:
                fh.write(json.dumps(row) + "\n")
        print(f"[tape] {path.name}: {len(self.rows)} frame(s), {len(self.commands)} command(s)")
        return path


def _party(st):
    return {u.get("name"): u for u in st.units(player=True)}


def _number(label):
    digits = re.sub(r"[^0-9]", "", str(label or ""))
    return int(digits) if digits else None


def _result_rows(g, seconds=8.0):
    """The result screen's rows as first shown and as last shown (the screen counts the experience up)."""
    first = last = None
    end = time.time() + seconds
    while time.time() < end:
        ui = g.state.battle.get("result_ui") or {}
        rows = [r for r in (ui.get("rows") or []) if r.get("shown")]
        if rows:
            first = first or rows
            last = rows
        time.sleep(0.2)
    return first or [], last or []


def _command(st, slot, plan, turns):
    """What this slot does this turn: (command name, target or None)."""
    who = next((u for u in st.units(player=True) if u.get("slot") == slot), {})
    if plan == "mixed":
        if who.get("name") == "Freya":
            return "Jump", None
        hurt = [u for u in st.units(player=True) if u.get("alive") and u.get("hp", 0) * 2 < u.get("hp_max", 1)]
        if turns.get(slot, 0) == 0 or hurt:
            return "Potion", (hurt[0] if hurt else who).get("name")
    return "Attack", None


def _one_fight(g, name, scene, group, plan, checks):
    g.start_battle(scene, group=group)
    g.wait_for(lambda s: len(s.units(player=True)) >= 2 and len(s.units(player=False)) >= 1,
               timeout=30.0, what="both sides in the battle")
    st = g.state
    party = _party(st)
    roster = {n: (u.get("level"), u.get("hp"), u.get("hp_max"), u.get("mp"), u.get("mp_max"), u.get("row"))
              for n, u in party.items()}
    foes = [(u.get("name"), u.get("level"), u.get("hp_max")) for u in st.units(player=False)]
    print(f"[fight {name}] party {roster}  foes {foes}")
    if checks.get("first"):
        g.shot("02-first-battle")
        g.check(set(party) == set(EXPECT), "the party is Freya and Steiner", f"{sorted(party)}")
        for who, (level, hp, mp) in EXPECT.items():
            u = party.get(who) or {}
            g.check(u.get("level") == level, f"{who} is level {level}", f"published level {u.get('level')}")
            g.check(u.get("hp_max") == hp and u.get("mp_max") == mp,
                    f"{who} has the level's own maximum HP and MP ({hp} / {mp})",
                    f"published {u.get('hp_max')} / {u.get('mp_max')}")
            g.check(u.get("hp") == u.get("hp_max") and u.get("mp") == u.get("mp_max"),
                    f"{who} starts at full HP and MP",
                    f"{u.get('hp')}/{u.get('hp_max')}, {u.get('mp')}/{u.get('mp_max')}")

    tape = Tape(g, name)
    deadline = time.time() + FIGHT_SECONDS
    answered, turns = {}, {}                        # slot -> frame of the last command / commands given
    while time.time() < deadline:
        st = tape.poll()
        if st.battle_result != 0 or not st.in_battle:
            break
        slot = st.turn_slot
        if slot >= 0 and st.frame - answered.get(slot, -10_000) > 20:
            command, target = _command(st, slot, plan, turns)
            try:
                try:
                    g.act(command, slot=slot, target=target) if target else g.act(command, slot=slot)
                except Exception as err:            # noqa: BLE001 -- not offered (no Potion left): attack instead
                    if command == "Attack" or not g.state.in_battle:
                        raise
                    print(f"[fight {name}] {command} refused ({str(err)[:90]}); attacking")
                    command = "Attack"
                    g.act("Attack", slot=slot)
                answered[slot] = g.state.frame
                turns[slot] = turns.get(slot, 0) + 1
                tape.commands.append({"f": answered[slot], "t": round(time.time(), 4), "slot": slot,
                                      "command": command, "target": target})
            except Exception as err:                # noqa: BLE001 -- the battle may have ended under the menu
                print(f"[fight {name}] act refused: {str(err)[:160]}")
                time.sleep(0.2)
        else:
            time.sleep(0.004)
    for _ in range(60):                             # the last blow's frames
        tape.poll()
        time.sleep(0.02)
    tape.write()
    st = g.state
    if st.in_battle and st.battle_result == 0:      # out of recording time: finish it off the tape
        print(f"[fight {name}] still running after {FIGHT_SECONDS:.0f} s; finishing it unrecorded")
        g.fight(timeout=240.0, finish=False)
        st = g.state
    result, bonus = st.battle_result_name, dict(st.battle.get("bonus") or {})
    print(f"[fight {name}] {result}: bonus {bonus}")
    g.check(st.battle_result != 0, f"fight {name} reached a result", f"{result}")

    rows_first, rows_last = _result_rows(g)
    shown = lambda rows: {r.get("name"): (_number(r.get("level")), _number(r.get("exp")), _number(r.get("next")))
                          for r in rows}                                      # noqa: E731
    at_first, at_last = shown(rows_first), shown(rows_last)
    print(f"[fight {name}] result screen at first {at_first}")
    print(f"[fight {name}] result screen at last  {at_last}")
    if at_first:
        # The screen opens on the experience each one had BEFORE this fight and counts the share up from there.
        share = int(bonus.get("exp", 0)) // max(1, len(at_first))
        before, after = checks.get("exp_after"), {}
        for who in at_first:
            opened_on = min(v for v in (at_first[who][1], at_last[who][1]) if v is not None)
            if before is None:                      # the first won fight: straight from the level that was set
                g.check(opened_on == LEVEL_22_EXP,
                        f"{who}: experience is exactly level 22's threshold ({LEVEL_22_EXP})",
                        f"the result screen opened on {opened_on}, {at_first[who][2]} to the next level")
            else:
                g.check(opened_on == before.get(who),
                        f"{who}: experience carries on from the last fight ({before.get(who)})"
                        + (", after leaving the room and coming back: the level was not put back"
                           if checks.get("reentered") else ""),
                        f"the result screen opened on {opened_on}")
            after[who] = opened_on + share
        checks["exp_after"] = after
    return {"name": name, "scene": scene, "group": group, "plan": plan, "result": result, "bonus": bonus,
            "party": roster, "foes": foes, "result_first": at_first, "result_last": at_last}


def run(g):
    g.note("the starting level, and real fights for the simulator")
    g.newgame()
    g.warp(FIELD)
    g.wait_frames(120)
    g.shot("00-bench")

    try:                                            # the menu, for a person to read
        g.open_menu()
        g.wait_frames(40)
        g.shot("01-menu")
        g.close_ui()
    except Exception as err:                        # noqa: BLE001 -- a picture, not the check
        print(f"[menu] not photographed: {str(err)[:160]}")

    g.state_every(1)
    results, checks = [], {"first": True}
    for k, (name, scene, group, plan) in enumerate(FIGHTS):
        if name == REENTER_BEFORE:
            g.warp(OTHER_FIELD)
            g.wait_frames(60)
            checks["reentered"] = True
        if k:
            g.warp(FIELD)                           # a bench does not answer after a harness battle: re-enter
            g.wait_frames(90)
        try:
            results.append(_one_fight(g, name, scene, group, plan, checks))
        except Exception as err:                    # noqa: BLE001
            print(f"[fight {name}] stopped: {str(err)[:300]}")
            g.check(False, f"fight {name} ran to a result", str(err)[:200])
        checks["first"] = False
        try:
            where = g.leave_battle()
        except Exception as err:                    # noqa: BLE001
            where = f"error: {str(err)[:160]}"
        print(f"[fight {name}] left to {where}")
        if g.state.ui_state != "FieldHUD":
            print(f"[fight {name}] not back on a field (ui={g.state.ui_state}); the fights stop here")
            break

    summary = g._artifact_dir() / "fights.json"
    summary.write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(f"[summary] {summary}")
