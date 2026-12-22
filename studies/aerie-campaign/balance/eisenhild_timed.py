"""Commander Eisenhild with HER OWN attack lengths, timed in the game on 2026-12-22 (checks/play_eisenhild.py, harmless copy).

Until then her three attacks ran on the simulator's estimates (an enemy's blow 57 battle ticks, a spell 125). From one
fight of 14 of her turns, command start -> gauge restarts, and -> the blow lands, at 15 ticks a second:

    Attack         7 times   47 to 51, mean 49    lands at 27
    Thunder Slash  4 times   78 to 84, mean 81    lands at 36
    Shock          3 times   83 to 85, mean 84    lands at 45

Quicker, so she acts more often than section 5 and 7 had her.

    py studies/aerie-campaign/balance/eisenhild_timed.py 14000 [tries] [together|queue] [seed] [old] [speed=24]
"""
import copy
import pathlib
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import section4_zones as s4                             # noqa: E402
import section5_bosses as s5                            # noqa: E402
from ff9mapkit.battle import sim                       # noqa: E402
from ff9mapkit.battle.sim import data                  # noqa: E402
from ff9mapkit.battle.sim.fight import Timing          # noqa: E402

TIMED = {0: (49, 27), 3: (81, 36), 6: (84, 45)}


def main(hp, tries=300, mode="together", seed=7, timed=True, speed=None):
    scene, formation, retune = copy.deepcopy(s5.EISENHILD)
    retune["Beatrix"]["max_hp"] = hp
    if speed:
        retune["Beatrix"]["speed"] = speed
    if timed:
        for i, (whole, lands) in TIMED.items():
            retune["Beatrix"]["attacks"][i].update(ticks=whole, hit_ticks=lands)
    table, items = data.status_table(), data.item_moves()
    foes = data.formation(scene, formation, retune=retune)
    for bag_name, bag in (("starting bag", s4.BAG), ("full bag", s5.RICHER)):
        sc = sim.Scenario(party=s4.one_step_up(26), enemies=foes, statuses=table, item_moves=items, bag=dict(bag),
                          timing=Timing(mode=mode), label="eisenhild")
        s = sim.simulate(sc, sim.careful(), n=tries, seed=seed)
        turns = statistics.mean(statistics.mean(v) for v in s.turns.values())
        print(f"{'timed ' if timed else 'guess '} HP {hp:6d} speed {retune['Beatrix']['speed']} {mode:9s} {bag_name:12s}: won {100 * s.wins / s.n:4.0f}%  "
              f"{statistics.median(s.seconds):4.0f}s {turns:4.1f} turns each, falls {sum(s.fell.values()) / s.n:.2f}"
              f"   [{tries} tries, seed {seed}]", flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    main(int(a[0]), int(a[1]) if len(a) > 1 else 300, a[2] if len(a) > 2 else "together", int(a[3]) if len(a) > 3 else 7, "old" not in a,
         next((int(x[6:]) for x in a if x.startswith("speed=")), None))
