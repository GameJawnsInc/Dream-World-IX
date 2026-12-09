"""Fight, in the simulator, the same fights level_check.py played in the game, the same way.

    py studies/aerie-campaign/balance/bench/sim_as_played.py [tries]

Same party (level 22, the stock starting gear, Freya in the back row), the HP each fight started with in the
game, the same commands the bench gave ("attack": both attack; "mixed": Freya always Jumps, Steiner drinks a
Potion on his first turn and whenever someone is under half HP, and attacks otherwise), and the install's own
battle setting (commands play together). Beside each: what the one played fight did.

One played fight is one draw, so this is not a test of the win rate. It shows whether the played result is an
ordinary one for the simulator: a win where the simulator almost always loses, or a length far outside its
range, would mean something is still missing.
"""
from __future__ import annotations

import pathlib
import sys

KIT = pathlib.Path(__file__).resolve().parents[4] / "ff9mapkit"
sys.path.insert(0, str(KIT))

from ff9mapkit.battle import sim                       # noqa: E402
from ff9mapkit.battle.sim import data                  # noqa: E402
from ff9mapkit.battle.sim.fight import Timing          # noqa: E402

GEAR = {"freya": {"weapon": "Javelin", "head": "RubberHelm", "wrist": "BronzeGloves", "body": "LinenCuirass"},
        "steiner": {"weapon": "Broadsword", "head": "BronzeHelm", "body": "BronzeArmor"}}

# (label, scene, formation, plan, Freya's HP at the start, Steiner's, what the game did, seconds to the decision
#  counted from the moment the gauges start moving)
PLAYED = [
    ("Griffin", "FR_R005", 0, "attack", 982, 1134, "lost", None),
    ("Zuu", "GT_R000", 0, "attack", 982, 1134, "won", 67.5),
    ("Zuu", "GT_R000", 0, "attack", 982, 1134, "won", 62.2),
    ("Three soldiers", "AC_E076B", 1, "attack", 553, 1064, "lost", 92.5),
    ("Zuu", "GT_R000", 0, "mixed", 811, 1035, "won", 39.7),
    ("Three soldiers", "AC_E076B", 1, "mixed", 811, 903, "won", 141.9),
    ("Griffin", "FR_R005", 0, "mixed", 685, 93, "lost", 85.4),
]


class AsPlayed(sim.Policy):
    """The bench's own rule for each turn (level_check._command)."""

    def __init__(self, plan):
        super().__init__(name=plan, heal_below=0, revive=False, regen_over=0, allowed=("Attack",))
        self.plan, self.turns = plan, {}

    def choose(self, fight, me):
        key = (id(fight), me.name)
        first = key not in self.turns
        self.turns[key] = True
        if self.plan == "mixed":
            if me.char == "freya":
                return next(m for m in me.moves if m.name == "Jump"), []
            hurt = [p for p in fight.party if p.alive and p.state != "air" and p.hp * 2 < p.max_hp]
            if (first or hurt) and fight.bag.count("Potion"):
                return fight.item_moves["Potion"], [hurt[0] if hurt else me]
        return self._attack(fight, me)


def main(tries):
    table, items = data.status_table(), data.item_moves()
    print(f"{'fight':16s} {'play':7s} {'start HP':10s} | {'in the game':22s} | simulator, {tries} tries")
    for label, scene, formation, plan, freya_hp, steiner_hp, did, seconds in PLAYED:
        freya = data.member("freya", 22, equipment=GEAR["freya"], moves=["Attack", "Jump"])
        steiner = data.member("steiner", 22, equipment=GEAR["steiner"])
        freya.hp, steiner.hp = freya_hp, steiner_hp
        scenario = sim.Scenario(party=[freya, steiner], enemies=data.formation(scene, formation), statuses=table,
                                item_moves=items, bag={"Potion": 30}, timing=Timing(mode="together", think=3),
                                label=label)
        s = sim.simulate(scenario, AsPlayed(plan), n=tries, seed=11)
        secs = sorted(s.seconds)
        low, mid, high = secs[len(secs) // 10], secs[len(secs) // 2], secs[len(secs) * 9 // 10]
        played = f"{did}" + (f" at {seconds:.0f} s" if seconds else "")
        print(f"{label:16s} {plan:7s} {freya_hp:4d}/{steiner_hp:<5d} | {played:22s} | "
              f"won {100 * s.wins / s.n:3.0f}%, {mid:3.0f} s (8 in 10 between {low:.0f} and {high:.0f})")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1000)
