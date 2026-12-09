"""Regen, and the pair's skills, recorded in the running game on bench 30975 (regen_bench.field.toml).

THE QUESTION. The two bosses' numbers rest on Reis's Wind (BALANCE.md, section 7): a careful pair that casts it
wins the Stormroc 92 times in 100, the same pair without it 26. The fight simulator's Regen is the engine's rules
read from its source: a tick of a sixteenth of maximum HP every (60 - spirit) x 4 x 10 units, lasting spirit x 8
x 45 units, both counted down ten a battle tick. None of that had been seen in a recording.

FIGHT 1, three Alexandrian soldiers. Freya casts Reis's Wind, then both Defend and nobody attacks, so the only
changes in HP are the soldiers' blows and Regen's ticks. When her Regen has worn off she casts it once more.
After two whole spans (or 150 seconds) the pair finishes the fight with their skills.

FIGHT 2, a Zuu. Freya casts Reis's Wind and then both use their skills, so Regen is on the tape while commands
play as well, and the skills are timed: Lancer, Reis's Wind, Armor Break, Minus Strike.

Every published frame goes to ``tape-<name>.jsonl`` in the run folder; ``regen_tape.py`` reads them.

    py tools/play.py studies/aerie-campaign/balance/bench/regen_check.py
"""
from __future__ import annotations

import json
import time

FIELD = 30975
# (name, battle scene id, formation, plan): three Soldiers AC_E076B, Zuu GT_R000.
FIGHTS = [("regen-soldiers", 62, 1, "regen"), ("skills-zuu", 320, 0, "skills")]
REGEN = 1 << 18                      # BattleStatus.Regen in a unit's published status
QUIET_SECONDS = 150.0                # the Defend-only part of fight 1 ends by then at the latest
FIGHT_SECONDS = 300.0                # a fight that runs longer than this is finished off the tape
RECAST_AFTER = 6.0                   # seconds a cast is given to land before Regen is judged "off"
LOW = 0.30                           # under this share of HP in the quiet part: stop waiting and fight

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


def _regen(u) -> bool:
    try:
        return bool(int(u.get("status") or 0) & REGEN)
    except (TypeError, ValueError):
        return False


def _skill(names, *needles):
    """The menu's own spelling of a skill (the game writes Reis's Wind with a curly apostrophe)."""
    for name in names:
        low = (name or "").lower()
        if all(n in low for n in needles):
            return name
    return None


class Plan:
    """What each of the two does on its turn."""

    def __init__(self, kind):
        self.kind, self.began = kind, time.time()
        self.quiet = kind == "regen"            # fight 1 opens with nobody attacking
        self.casts, self.cast_at, self.spans, self.was_on = 0, 0.0, 0, False
        self.lancers, self.steiner_turn = 0, 0

    def watch(self, st):
        """Count Regen's whole spans on Freya, and end the quiet part when it is time."""
        party = {u.get("name"): u for u in st.units(player=True)}
        on = _regen(party.get("Freya") or {})
        if self.was_on and not on:
            self.spans += 1
            print(f"[plan] Regen wore off Freya: span {self.spans}, {time.time() - self.began:.1f} s in")
        self.was_on = on
        if not self.quiet:
            return
        low = [n for n, u in party.items() if u.get("alive") and u.get("hp", 0) < LOW * u.get("hp_max", 1)]
        late = time.time() - self.began > QUIET_SECONDS
        if self.spans >= 2 or late or low:
            why = "two spans recorded" if self.spans >= 2 else "time is up" if late else f"{low} low on HP"
            print(f"[plan] the quiet part ends ({why}), {time.time() - self.began:.1f} s in")
            self.quiet = False

    def command(self, st, slot, names):
        who = next((u for u in st.units(player=True) if u.get("slot") == slot), {})
        party = [u for u in st.units(player=True) if u.get("alive")]
        hurt = [u for u in party if u.get("hp", 0) < 0.35 * u.get("hp_max", 1)]
        reis, lancer = _skill(names, "reis"), _skill(names, "lancer")
        now = time.time()
        if who.get("name") == "Freya":
            wants_regen = (reis and not _regen(who) and now - self.cast_at > RECAST_AFTER
                           and who.get("mp", 0) >= 12
                           and self.casts < (2 if self.kind == "regen" else 1))
            if wants_regen and (self.quiet or self.kind == "skills"):
                self.casts, self.cast_at = self.casts + 1, now
                return reis, None
            if self.quiet:
                return "Defend", None
            if lancer and self.lancers < 2 and who.get("mp", 0) >= 10:
                self.lancers += 1
                return lancer, None
            return "Attack", None
        # Steiner
        if hurt and st.item("Potion") is not None:
            return "Potion", min(hurt, key=lambda u: u.get("hp", 0) / max(1, u.get("hp_max", 1))).get("name")
        if self.quiet:
            return "Defend", None
        cycle = [_skill(names, "break"), _skill(names, "minus"), "Attack"]
        pick = cycle[self.steiner_turn % len(cycle)] or "Attack"
        self.steiner_turn += 1
        return pick, None


def _one_fight(g, name, scene, group, kind, facts):
    g.start_battle(scene, group=group)
    g.wait_for(lambda s: len(s.units(player=True)) >= 2 and len(s.units(player=False)) >= 1,
               timeout=30.0, what="both sides in the battle")
    st = g.state
    roster = {u.get("name"): (u.get("level"), u.get("hp"), u.get("hp_max"), u.get("mp"), u.get("mp_max"), u.get("row"))
              for u in st.units(player=True)}
    foes = [(u.get("name"), u.get("level"), u.get("hp_max")) for u in st.units(player=False)]
    print(f"[fight {name}] party {roster}  foes {foes}")

    tape, plan = Tape(g, name), Plan(kind)
    deadline = time.time() + FIGHT_SECONDS
    answered, menus = {}, {}                        # slot -> frame of the last command / its skills by name
    while time.time() < deadline:
        st = tape.poll()
        if st.battle_result != 0 or not st.in_battle:
            break
        plan.watch(st)
        slot = st.turn_slot
        if slot >= 0 and st.frame - answered.get(slot, -10_000) > 20:
            try:
                if slot not in menus:               # once a fight: what this one's gear lends
                    menu = g.menus(slot)
                    menus[slot] = [a.get("name") for a in menu.get("abilities", [])]
                    who = next((u.get("name") for u in st.units(player=True) if u.get("slot") == slot), "?")
                    print(f"[fight {name}] {who}'s skills: {menus[slot]}")
                    facts.setdefault("skills", {})[who] = menus[slot]
                command, target = plan.command(g.state, slot, menus[slot])
                try:
                    g.act(command, slot=slot, target=target) if target else g.act(command, slot=slot)
                except Exception as err:            # noqa: BLE001 -- not offered (no MP, no Potion): attack instead
                    if command == "Attack" or not g.state.in_battle:
                        raise
                    print(f"[fight {name}] {command} refused ({str(err)[:90]}); attacking")
                    command = "Attack"
                    g.act("Attack", slot=slot)
                answered[slot] = g.state.frame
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
    result = st.battle_result_name
    print(f"[fight {name}] {result}; Reis's Wind cast {plan.casts} time(s), {plan.spans} whole span(s) of Regen")
    g.check(st.battle_result != 0, f"fight {name} reached a result", f"{result}")
    return {"name": name, "scene": scene, "group": group, "plan": kind, "result": result, "party": roster,
            "foes": foes, "casts": plan.casts, "spans": plan.spans}


def run(g):
    g.note("Regen and the pair's skills, for the fight simulator")
    g.newgame()
    g.warp(FIELD)
    g.wait_frames(120)
    g.shot("00-bench")
    g.state_every(1)

    results, facts = [], {}
    for k, (name, scene, group, kind) in enumerate(FIGHTS):
        if k:
            g.warp(FIELD)                           # a bench does not answer after a harness battle: re-enter
            g.wait_frames(90)
        try:
            results.append(_one_fight(g, name, scene, group, kind, facts))
        except Exception as err:                    # noqa: BLE001
            print(f"[fight {name}] stopped: {str(err)[:300]}")
            g.check(False, f"fight {name} ran to a result", str(err)[:200])
        if not k:                                   # the room's script put the gear on: the menus must show it
            freya, steiner = facts.get("skills", {}).get("Freya", []), facts.get("skills", {}).get("Steiner", [])
            g.check(bool(_skill(freya, "reis")) and bool(_skill(freya, "lancer")),
                    "Freya's gear lends Reis's Wind and Lancer (the Gold Helm and the Partisan are on)", f"{freya}")
            g.check(bool(_skill(steiner, "break")) and bool(_skill(steiner, "minus")),
                    "Steiner's gear lends Armor Break and Minus Strike (the Mythril Sword and the Rubber Helm are on)",
                    f"{steiner}")
        try:
            where = g.leave_battle()
        except Exception as err:                    # noqa: BLE001
            where = f"error: {str(err)[:160]}"
        print(f"[fight {name}] left to {where}")
        if g.state.ui_state != "FieldHUD":
            print(f"[fight {name}] not back on a field (ui={g.state.ui_state}); the fights stop here")
            break

    summary = g._artifact_dir() / "fights.json"
    summary.write_text(json.dumps({"fights": results, "skills": facts.get("skills", {})}, indent=1), encoding="utf-8")
    print(f"[summary] {summary}")
