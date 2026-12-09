"""One boss alone at a given HP: how often section 5's rested, careful pair wins it.

Written after the Regen check of 2026-12-09 (BALANCE.md, section 7, *After the Regen check*): the pair's skills
were timed in the game, the simulator took their real lengths, and the two bosses moved a few points. This asks
what HP would put each back on its agreed win rate.

    py studies/aerie-campaign/balance/boss_hp.py roc 8500 [tries] [together|queue] [seed]
    py studies/aerie-campaign/balance/boss_hp.py eis 14000 600

``roc`` is the Stormroc with the agreed tail change (section7_whole.TAIL) against the level-24 pair with the Ice
Lance; ``eis`` is Commander Eisenhild against the level-26 pair one step of gear up. Two rows each: the
starting-size bag, and the full one (8 Hi-Potions, 5 Phoenix Downs).
"""
import copy
import pathlib
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))

import section4_zones as s4                             # noqa: E402
import section5_bosses as s5                            # noqa: E402
import section7_whole as s7                             # noqa: E402
from ff9mapkit.battle import sim                       # noqa: E402
from ff9mapkit.battle.sim import data                  # noqa: E402
from ff9mapkit.battle.sim.fight import Timing          # noqa: E402


def main(which, hp, tries=200, mode="together", seed=7):
    if which == "roc":
        scene, formation, retune = s7.stormroc(True)
        retune["Griffin"]["max_hp"] = hp
        party = lambda: s4.pair(24, freya={"weapon": "IceLance"})          # noqa: E731
    else:
        scene, formation, retune = copy.deepcopy(s5.EISENHILD)
        retune["Beatrix"]["max_hp"] = hp
        party = lambda: s4.one_step_up(26)                                 # noqa: E731
    table, items = data.status_table(), data.item_moves()
    foes = data.formation(scene, formation, retune=retune)
    for bag_name, bag in (("starting bag", s4.BAG), ("full bag", s5.RICHER)):
        sc = sim.Scenario(party=party(), enemies=foes, statuses=table, item_moves=items, bag=dict(bag),
                          timing=Timing(mode=mode), label=which)
        s = sim.simulate(sc, sim.careful(), n=tries, seed=seed)
        turns = statistics.mean(statistics.mean(v) for v in s.turns.values())
        print(f"{which:5s} HP {hp:6d} {mode:9s} {bag_name:12s}: won {100 * s.wins / s.n:4.0f}%  "
              f"{statistics.median(s.seconds):4.0f}s {turns:4.1f} turns each, falls {sum(s.fell.values()) / s.n:.2f}"
              f"   [{tries} tries, seed {seed}]", flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], int(a[1]), int(a[2]) if len(a) > 2 else 200, a[3] if len(a) > 3 else "together",
         int(a[4]) if len(a) > 4 else 7)
