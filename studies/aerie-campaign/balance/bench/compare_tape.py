"""Lay the fights level_check.py recorded in the game beside the fight simulator.

    py studies/aerie-campaign/balance/bench/compare_tape.py <run folder with tape-*.jsonl> [more folders]

DAMAGE. Every time a unit's HP falls in a recorded fight, the amount must be one the simulator's own formula
can produce for some attack of the other side against that unit. The simulator is asked directly: its
``rules.perform`` is rolled thousands of times per attacker, attack and target, and every amount it ever returns
is collected. An amount outside that set means the port is wrong, or the game did something the port lacks. A
blow that takes its target to 0 HP is capped at what the target had left, so it fits when the simulator can
produce that much or more. Each party member's ROW is read from the recording (the game publishes it). The
party's side is checked for a plain Attack and for Freya's Jump landing; a rise in HP is checked against a
Potion (a heal that tops its target up to the maximum is capped the same way).

TIME. The turn gauge is the game's own clock. Between a restart and the next time it is full, its gain against
wall time gives the rate (the engine: 40 a battle tick at the normal setting, 15 ticks a second). For every
action: how long from "gauge full" to "busy" (the wait), from "busy" to the blow landing, and from "busy" to the
gauge starting again (the whole animation). In battle ticks, those are the simulator's ``[timing]`` numbers.
An action is named by the first change in HP inside its window, so where two actions overlap (commands play
together on this install) a row can carry the wrong name: read the rows with the most samples.
"""
from __future__ import annotations

import json
import pathlib
import random
import statistics
import sys
from collections import defaultdict
from dataclasses import replace

KIT = pathlib.Path(__file__).resolve().parents[4] / "ff9mapkit"
sys.path.insert(0, str(KIT))

from ff9mapkit.battle.sim import data, rules          # noqa: E402
from ff9mapkit.battle.sim.rules import Move           # noqa: E402

SCENES = {"griffin": ("FR_R005", 0), "soldiers": ("AC_E076B", 1), "zuu": ("GT_R000", 0)}
# the stock game's own starting gear (DefaultEquipment.csv): the bench room sets none
GEAR = {"freya": {"weapon": "Javelin", "head": "RubberHelm", "wrist": "BronzeGloves", "body": "LinenCuirass"},
        "steiner": {"weapon": "Broadsword", "head": "BronzeHelm", "body": "BronzeArmor"}}
ROLLS = 6000
TPS = 15


def party(levels):
    return {n.capitalize(): data.member(n, levels.get(n.capitalize(), 22), equipment=g) for n, g in GEAR.items()}


def producible(caster, target, move, heals=False):
    """Every HP amount the simulator can return for this attacker, attack and target."""
    rng = random.Random(1)
    seen = set()
    for _ in range(ROLLS):
        out = rules.perform(caster, target, move, rng)
        if not (out.miss or out.guard or out.unmodeled) and out.hp_damage and bool(out.heals) == heals:
            seen.add(min(out.hp_damage, 9999))
    return seen


def scene_fighters(tape_name):
    key = next((k for k in SCENES if tape_name.startswith(k)), None)
    if key is None:
        return None
    scene, formation = SCENES[key]
    sc, sid = data.scene(scene)[:2]
    foes = data.formation(scene, formation)
    from ff9mapkit.battle import locate
    names = locate.attack_names(sid) or []
    every = [data._enemy_move(a, i, names) for i, a in enumerate(sc.attacks)]      # the deck AND the held-back ones
    return foes, every


def load(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    return json.loads(lines[0]), [json.loads(x) for x in lines[1:]]


def unit_key(u):
    return (bool(u["player"]), u["slot"])


def hp_events(rows):
    """[(row index, unit key, name, change, hp after)] for every frame a unit's HP moved."""
    out, prev = [], {}
    for i, row in enumerate(rows):
        for u in row["units"]:
            key, hp = unit_key(u), u.get("hp")
            if key in prev and hp is not None and hp != prev[key]:
                out.append((i, key, u["name"], hp - prev[key], hp))
            prev[key] = hp
    return out


def actions(rows):
    """Per unit, each action as {full, busy, reset} times: gauge full, command busy, gauge restarted."""
    acts, state = defaultdict(list), {}
    for row in rows:
        for u in row["units"]:
            key = unit_key(u)
            atb, top, busy = u.get("atb"), u.get("atb_max"), bool((u.get("cmd_busy") or 0) & 1)
            s = state.setdefault(key, {"atb": atb, "busy": busy, "open": None, "fills": [], "from": None})
            if atb is None:
                continue
            if s["atb"] is not None and atb < s["atb"] - 100:                 # the gauge restarted
                if s["open"] is not None:
                    s["open"]["reset"] = row["t"]
                    acts[key].append(s["open"])
                    s["open"] = None
                s["from"] = (row["t"], atb)
            if s["atb"] is not None and atb >= top > s["atb"]:               # the gauge filled
                s["open"] = {"full": row["t"], "busy": None, "reset": None, "name": u["name"]}
                if s["from"] is not None and row["t"] > s["from"][0]:
                    s["fills"].append((atb - s["from"][1]) / (row["t"] - s["from"][0]))
            if busy and not s["busy"] and s["open"] is not None and s["open"]["busy"] is None:
                s["open"]["busy"] = row["t"]
            s["atb"], s["busy"] = atb, busy
    return acts, {k: v["fills"] for k, v in state.items()}


def main(folders):
    total = matched = 0
    unmatched = []
    rates = []
    timing = defaultdict(list)                      # (who, what) -> [(wait, to hit, whole)] in ticks
    for folder in folders:
        for path in sorted(pathlib.Path(folder).glob("tape-*.jsonl")):
            head, rows = load(path)
            got = scene_fighters(head["name"]) if rows else None
            if got is None:
                continue
            foes, every_move = got
            first = {u["name"]: u for u in rows[0]["units"]}
            members = party({n: u["level"] for n, u in first.items() if u["player"]})
            for who in list(members):                # the row the GAME has them in (0 = back, 1 = front)
                members[who] = replace(members[who], row=first[who]["row"])
            t0 = rows[0]["t"]
            print(f"\n=== {pathlib.Path(folder).name[:15]} {head['name']}: {rows[-1]['t'] - t0:.0f} s recorded, "
                  f"{len(head['commands'])} commands given; rows: "
                  + ", ".join(f"{w} {'front' if m.row else 'BACK'}" for w, m in members.items()))
            foe = foes[0]
            attack = Move("Attack", 1, physical=True)
            to_foe = {f"{who}'s Attack": producible(m, foe, attack) for who, m in members.items()}
            to_foe["Freya's Jump"] = producible(members["Freya"], foe, Move("Jump landing", 48, physical=True))
            potion = data.item_moves()["Potion"]
            heal_of = {who: producible(m, m, potion, heals=True) for who, m in members.items()}
            to_player = {who: {mv.name: producible(foe, m, mv) for mv in every_move if rules.is_ported(mv.script)}
                         for who, m in members.items()}
            events = hp_events(rows)
            hits_at = defaultdict(list)             # unit key of the VICTIM side -> [(time, label)]
            for i, key, name, change, after in events:
                t = rows[i]["t"]
                if change > 0:
                    if key[0]:                       # a party member healed: a Potion, perhaps topped at the maximum
                        total += 1
                        top = next(u["hp_max"] for u in rows[i]["units"] if unit_key(u) == key)
                        values = heal_of.get(name, set())
                        ok = change in values or (after == top and values and max(values) >= change)
                        matched += bool(ok)
                        if not ok:
                            unmatched.append((head["name"], name, f"+{change}"))
                        print(f"  {t - t0:6.1f}s  {name} +{change:<5d} "
                              f"{'= Potion' + (' (topped up, capped)' if change not in values else '') if ok else '** NOT PRODUCIBLE **'}")
                    else:
                        print(f"  {t - t0:6.1f}s  {name} +{change}")
                    hits_at[("heal", key)].append((t, "Potion" if key[0] else f"heal {change}"))
                    continue
                amount, total = -change, total + 1
                pool = to_player.get(name, {}) if key[0] else to_foe
                if after == 0:                       # a killing blow: capped at the HP that was left
                    fits = [label for label, values in pool.items() if values and max(values) >= amount]
                    note = " (killing blow, capped)"
                else:
                    fits = [label for label, values in pool.items() if amount in values]
                    note = ""
                matched += bool(fits)
                if not fits:
                    unmatched.append((head["name"], name, amount))
                print(f"  {t - t0:6.1f}s  {name} -{amount:<5d} "
                      f"{'= ' + ' / '.join(fits) + note if fits else '** NOT PRODUCIBLE **'}")
                hits_at[key[0]].append((t, fits[0] if len(fits) == 1 else "/".join(fits) or "?"))
            acts, fills = actions(rows)
            for key, rate_list in fills.items():
                rates += rate_list
            for key, lst in sorted(acts.items()):
                for a in lst:
                    if a["busy"] is None or a["reset"] is None:
                        continue
                    # the blow this action landed: the first HP fall on the OTHER side between busy and restart
                    landed = [(t, label) for t, label in hits_at[not key[0]] if a["busy"] <= t <= a["reset"] + 0.2]
                    healed = [(t, label) for t, label in hits_at[("heal", key)] if a["busy"] <= t <= a["reset"] + 0.2]
                    if key[0]:                       # a potion goes to an ally: any party heal inside the action
                        healed = [(t, label) for k, lst2 in hits_at.items() if isinstance(k, tuple) and k[1][0]
                                  for t, label in lst2 if a["busy"] <= t <= a["reset"] + 0.2]
                    if healed and (not landed or healed[0][0] < landed[0][0]) and key[0]:
                        landed = []
                    what = landed[0][1] if landed else healed[0][1].split()[0] if healed else "nothing seen"
                    at = (landed or healed or [(None, None)])[0][0]
                    timing[(a["name"], what)].append((
                        (a["busy"] - a["full"]) * TPS, (at - a["busy"]) * TPS if at else None,
                        (a["reset"] - a["busy"]) * TPS))
    print(f"\nDAMAGE: {matched} of {total} recorded changes in HP (blows, and potions on the party) are amounts "
          f"the simulator can produce")
    for row in unmatched:
        print(f"   not producible: {row}")
    if rates:
        med = statistics.median(rates)
        print(f"GAUGE: {med:.0f} a second over {len(rates)} fills = {med / 40:.2f} battle ticks a second at 40 a tick "
              f"(the simulator assumes 15)")
    print("ACTIONS, in battle ticks (15 a second): wait = gauge full -> busy; hit = busy -> blow lands; "
          "whole = busy -> gauge restarts")
    for (who, what), rows_ in sorted(timing.items()):
        waits = [r[0] for r in rows_]
        hits = [r[1] for r in rows_ if r[1] is not None]
        whole = [r[2] for r in rows_]
        print(f"  {who:8s} {what:28s} n={len(rows_):2d}  wait {statistics.median(waits):5.0f}  "
              f"hit {statistics.median(hits) if hits else float('nan'):5.0f}  "
              f"whole {statistics.median(whole):5.0f}  (whole: {min(whole):.0f}..{max(whole):.0f})")


if __name__ == "__main__":
    main(sys.argv[1:])
