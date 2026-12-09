"""Section 3, the level curve: what one level is worth, measured.

    py studies/aerie-campaign/balance/section3_levels.py [tries] > studies/aerie-campaign/balance/evidence/section3-levels.txt

The agreed start (section 2) at levels 22 to 26 with the gear unchanged, against the same stock yardsticks as
section 2, in the agreed setting (commands play together). Beside it, level 22 with one step of spear, so a
level and a weapon step can be read against each other.
"""
from __future__ import annotations

import pathlib
import statistics
import sys

KIT = pathlib.Path(__file__).resolve().parents[3] / "ff9mapkit"
sys.path.insert(0, str(KIT))

from ff9mapkit.battle import sim                       # noqa: E402
from ff9mapkit.battle.sim import data                  # noqa: E402
from ff9mapkit.battle.sim.fight import Timing          # noqa: E402
from ff9mapkit.battle.sim.report import _caveats       # noqa: E402

YARDSTICKS = [("Griffin", "FR_R005", 0, None), ("Mistodon", "AT_E040A", 0, None),
              ("Two Mistodons", "AT_E040A", 1, None),
              ("A Griffin with 6x HP", "FR_R005", 0, {"Griffin": {"max_hp": 8820, "reactions": []}})]
BAG = {"Potion": 10, "Hi-Potion": 4, "Phoenix Down": 3}
GEAR = {"freya": {"weapon": "Partisan", "head": "Barbut", "wrist": "SilverGloves", "body": "LinenCuirass"},
        "steiner": {"weapon": "MythrilSword", "head": "Barbut", "wrist": "SilverGloves", "body": "LinenCuirass"}}
MOVES = {"freya": ["Attack", "Jump", "Lancer", "Reis's Wind"], "steiner": ["Attack", "Minus Strike"]}
SUPPORT = {"freya": [], "steiner": ["Cover"]}

ROWS = [("level 22 (the start)", 22, {}), ("level 23", 23, {}), ("level 24", 24, {}), ("level 25", 25, {}),
        ("level 26", 26, {}),
        ("level 22, Freya's spear a step up (Ice Lance)", 22, {"freya": {"weapon": "IceLance"}})]
# Steiner's next sword up is the Blood Sword, whose attack is its own script (it drains HP) that the simulator
# does not fight with yet: a row with it would show his blows doing nothing. Left out until it is ported.


def build(level, swap):
    party = []
    for who in ("freya", "steiner"):
        gear = dict(GEAR[who], **swap.get(who, {}))
        party.append(data.member(who, level, equipment=gear, abilities=SUPPORT[who], moves=MOVES[who]))
    return party


def main(tries):
    table, items = data.status_table(), data.item_moves()
    notes = {"guessed": set(), "held_back": set(), "unmodeled": set(), "simplified": set()}
    for level in range(22, 27):
        print(f"level {level}: " + "; ".join(
            f"{m.name} HP {m.max_hp}, MP {m.max_mp}, strength {m.strength}, speed {m.speed}, spirit {m.spirit}"
            for m in build(level, {})))
    print(f"bag: {BAG}; {tries} tries each; commands play together\n")
    print(f"{'':58s}" + "".join(f"| {name:^29s}" for name, _s, _f, _r in YARDSTICKS))
    print(f"{'':58s}" + "".join(f"| {'careful':>7s} {'careless':>8s} {'secs':>4s} {'HP lost':>7s}" for _ in YARDSTICKS))
    for label, level, swap in ROWS:
        cells = []
        for _name, scene, formation, retune in YARDSTICKS:
            got = {}
            for policy in (sim.careful(), sim.careless()):
                scenario = sim.Scenario(party=build(level, swap),
                                        enemies=data.formation(scene, formation, retune=retune), statuses=table,
                                        item_moves=items, bag=dict(BAG), timing=Timing(mode="together"),
                                        label=label)
                got[policy.name] = sim.simulate(scenario, policy, n=tries, seed=7)
                for kind in notes:
                    notes[kind] |= getattr(got[policy.name], kind)
            c, r = got["careful"], got["careless"]
            hurt = statistics.mean(statistics.mean(v) for v in c.hurt.values())
            cells.append(f"| {100 * c.wins / c.n:6.0f}% {100 * r.wins / r.n:7.0f}% "
                         f"{statistics.median(c.seconds):4.0f} {100 * hurt:6.0f}%")
        print(f"{label:58s}" + "".join(cells), flush=True)

    print()
    print("What the simulator guessed or left out in these fights (every row carries it):")
    found = _caveats(notes["guessed"], notes["held_back"], notes["unmodeled"], notes["simplified"])
    for line in found or ["  nothing"]:
        print(line)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 300)
