"""Lay the Regen and the skills regen_check.py recorded in the game beside the fight simulator.

    py studies/aerie-campaign/balance/bench/regen_tape.py <run folder with tape-*.jsonl> [more folders]

REGEN. For each of the two, every stretch its published status carries Regen: when it came on, every rise in HP
inside it, and when it went. A tick is a rise of exactly a sixteenth of maximum HP (or less, if it topped the
unit up). The simulator's own numbers for the same character in the bench's gear stand beside them: a tick every
``tick_units / 10`` battle ticks and a length of ``duration_units / 10``, at 15 battle ticks a second.

SKILLS. Every command the scenario sent is on the tape with its time. Its action is the caster's next
"gauge full -> busy -> gauge restarts" (compare_tape.actions): wait = full -> busy, whole = busy -> restart, and
where the blow can be seen, hit = busy -> the first change it causes (Reis's Wind: Regen comes on; a blow: the
enemy's HP falls). Commands play together on this install, so a blow can be claimed by the other one's action
when both are out at once: read the rows that agree.
"""
from __future__ import annotations

import pathlib
import statistics
import sys
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import compare_tape as ct                                # noqa: E402  (puts the kit on the path)
from ff9mapkit.battle.sim import data                  # noqa: E402
from ff9mapkit.battle.sim.fight import Timing          # noqa: E402

REGEN = 1 << 18
TPS = 15
# the stock starting gear with what regen_bench.field.toml puts over it
GEAR = {"Freya": ("freya", {"weapon": "Partisan", "head": "GoldHelm", "wrist": "BronzeGloves", "body": "LinenCuirass"}),
        "Steiner": ("steiner", {"weapon": "MythrilSword", "head": "RubberHelm", "body": "BronzeArmor"})}


def has_regen(u) -> bool:
    try:
        return bool(int(u.get("status") or 0) & REGEN)
    except (TypeError, ValueError):
        return False


def spans(rows):
    """Per party member: [{on, off, level, hp_max, rises: [(t, amount, hp after)], falls: n}]."""
    out, open_, prev = defaultdict(list), {}, {}
    for row in rows:
        for u in row["units"]:
            if not u.get("player"):
                continue
            name, on, hp = u["name"], has_regen(u), u.get("hp")
            was = prev.get(name)
            if on and name not in open_:
                open_[name] = {"on": row["t"], "off": None, "level": u.get("level"), "hp_max": u.get("hp_max"),
                               "rises": [], "falls": 0, "died": False}
            if name in open_ and was is not None and hp is not None and hp != was:
                if hp > was:
                    open_[name]["rises"].append((row["t"], hp - was, hp))
                else:
                    open_[name]["falls"] += 1
            if name in open_ and not on:
                span = open_.pop(name)
                span["off"], span["died"] = row["t"], not u.get("alive")
                out[name].append(span)
            prev[name] = hp
    for name, span in open_.items():                     # still on when the tape ended
        out[name].append(span)
    return out


def sim_numbers(name, level):
    key, gear = GEAR[name]
    member = data.member(key, level, equipment=gear)
    table, coef = data.status_table(), Timing().at_coef
    return member, table.tick_units("Regen", member.spirit) / coef, table.duration_units("Regen", member.spirit) / coef


def clock(rows):
    """Battle ticks a second on this tape, from the party's turn gauges (40 a tick at the normal setting)."""
    _acts, fills = ct.actions(rows)
    rates = [f for key, lst in fills.items() if key[0] for f in lst]
    return statistics.median(rates) / 40 if rates else None


def regen_report(name, rows):
    print(f"\n== {name}: Regen")
    rate = clock(rows)
    print(f"  the tape's clock, from the turn gauges: {rate:.2f} battle ticks a second" if rate
          else "  no turn gauge fill on this tape to read the clock from")
    seen = spans(rows)
    if not seen:
        print("  nobody had Regen")
    summary = []
    for who, lst in seen.items():
        for n, span in enumerate(lst, 1):
            member, tick_ticks, life_ticks = sim_numbers(who, span["level"])
            amount = span["hp_max"] >> 4
            ticks = [(t, a, hp) for t, a, hp in span["rises"] if a == amount or (hp == span["hp_max"] and a < amount)]
            other = [(round(t - span["on"], 1), a) for t, a, hp in span["rises"] if (t, a, hp) not in ticks]
            times = [t for t, _a, _hp in ticks]
            gaps = [b - a for a, b in zip(times, times[1:])]
            first = times[0] - span["on"] if times else None
            life = (span["off"] - span["on"]) if span["off"] else None
            print(f"  {who}, stretch {n}: level {span['level']}, max HP {span['hp_max']} (simulator: {member.max_hp}, "
                  f"spirit {member.spirit})")
            print(f"    a tick is {amount} HP; {len(ticks)} seen" + (f"; other rises {other}" if other else "")
                  + (f"; HP fell {span['falls']} time(s) meanwhile" if span["falls"] else ""))
            if first is not None:
                print(f"    first tick {first:.2f} s after it came on = {first * TPS:.0f} ticks"
                      f"   (simulator: {tick_ticks:.0f} ticks = {tick_ticks / TPS:.2f} s)")
            if gaps:
                print(f"    between ticks: " + ", ".join(f"{g:.2f}" for g in gaps) + f" s; median {statistics.median(gaps):.2f} s "
                      f"= {statistics.median(gaps) * TPS:.0f} ticks   (simulator: {tick_ticks:.0f} ticks = {tick_ticks / TPS:.2f} s)")
            if life is not None:
                print(f"    it lasted {life:.2f} s = {life * TPS:.0f} ticks" + (" (ended by a fall)" if span["died"] else "")
                      + f"   (simulator: {life_ticks:.0f} ticks = {life_ticks / TPS:.2f} s)")
            else:
                print(f"    still on when the tape ended, {rows[-1]['t'] - span['on']:.1f} s in")
            summary.append((who, statistics.median(gaps) * TPS if gaps else None, tick_ticks,
                            life * TPS if life and not span["died"] else None, life_ticks, len(ticks)))
    return summary


def skills_report(name, head, rows):
    print(f"\n== {name}: the commands")
    acts, _fills = ct.actions(rows)
    by_slot = {key[1]: lst for key, lst in acts.items() if key[0]}
    names = {u["slot"]: u["name"] for u in rows[0]["units"] if u.get("player")}
    # what a blow can be seen by: the first fall of an enemy's HP, the first time Regen comes on
    falls, regen_on, prev_hp, prev_on = [], [], {}, {}
    for row in rows:
        for u in row["units"]:
            key = ct.unit_key(u)
            if not u.get("player"):
                if key in prev_hp and u.get("hp") is not None and u["hp"] < prev_hp[key]:
                    falls.append((row["t"], prev_hp[key] - u["hp"]))
                prev_hp[key] = u.get("hp")
            else:
                on = has_regen(u)
                if on and not prev_on.get(key):
                    regen_on.append(row["t"])
                prev_on[key] = on
    rows_out, used = defaultdict(list), set()
    for cmd in head.get("commands", []):
        mine = by_slot.get(cmd["slot"], [])
        act = next((a for a in mine if a["busy"] is not None and a["busy"] >= cmd["t"] - 1.0 and id(a) not in used), None)
        if act is None or act["reset"] is None:
            continue
        used.add(id(act))
        label = cmd["command"]
        marks = regen_on if "reis" in label.lower() else falls if label.lower() != "defend" else []
        hit = next((m if not isinstance(m, tuple) else m[0] for m in marks
                    if act["busy"] <= (m if not isinstance(m, tuple) else m[0]) <= act["reset"] + 0.3), None)
        rows_out[(names.get(cmd["slot"], "?"), label)].append(
            ((act["busy"] - act["full"]) * TPS, (hit - act["busy"]) * TPS if hit else None, (act["reset"] - act["busy"]) * TPS))
    summary = {}
    for (who, label), lst in sorted(rows_out.items()):
        hits = [h for _w, h, _l in lst if h is not None]
        whole = [l for _w, _h, l in lst]
        print(f"  {who:8s} {label:14s} x{len(lst)}: whole " + ", ".join(f"{l:.0f}" for l in whole)
              + (f" (median {statistics.median(whole):.0f})" if len(whole) > 1 else "")
              + (" ticks; hit " + ", ".join(f"{h:.0f}" for h in hits) if hits else " ticks; hit not seen"))
        summary[(who, label)] = (whole, hits)
    return summary


def main(folders):
    regen, skills = [], defaultdict(lambda: ([], []))
    for folder in folders:
        for path in sorted(pathlib.Path(folder).glob("tape-*.jsonl")):
            head, rows = ct.load(path)
            if not rows:
                continue
            regen += regen_report(f"{path.parent.name}/{path.name}", rows)
            for key, (whole, hits) in skills_report(f"{path.parent.name}/{path.name}", head, rows).items():
                skills[key][0].extend(whole)
                skills[key][1].extend(hits)
    print("\n== All tapes together")
    for who in ("Freya", "Steiner"):
        gaps = [(g, want) for w, g, want, _l, _lw, n in regen if w == who and g is not None]
        lives = [(l, want) for w, _g, _gw, l, want, _n in regen if w == who and l is not None]
        if gaps:
            print(f"  {who}: a tick every {statistics.median([g for g, _ in gaps]):.0f} ticks in the game, "
                  f"{gaps[0][1]:.0f} in the simulator; " + (f"Regen lasts {statistics.median([l for l, _ in lives]):.0f} ticks "
                  f"in the game, {lives[0][1]:.0f} in the simulator" if lives else "no whole stretch seen"))
    t = Timing()
    print(f"  the simulator's lengths now: a skill {t.skill} ticks (the blow at {t.skill_hit}); "
          f"a swing {t.by_char.get('freya', {}).get('attack')} (Freya), {t.by_char.get('steiner', {}).get('attack')} (Steiner)")
    for (who, label), (whole, hits) in sorted(skills.items()):
        if whole:
            print(f"  {who} {label}: whole {statistics.median(whole):.0f} ticks over {len(whole)}"
                  + (f", the blow at {statistics.median(hits):.0f}" if hits else ""))


if __name__ == "__main__":
    main(sys.argv[1:])
