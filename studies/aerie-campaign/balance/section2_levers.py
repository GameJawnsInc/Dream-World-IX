"""Section 2, Freya and Steiner at the start: what each choice is worth, measured.

    py studies/aerie-campaign/balance/section2_levers.py [tries] > studies/aerie-campaign/balance/evidence/section2-levers.txt
    py studies/aerie-campaign/balance/section2_levers.py [tries] long > .../evidence/section2-levers-long.txt

One proposed starting loadout, then one change at a time, each fought against three stock yardsticks in the
setting the campaign is balanced for (commands play together): a Griffin (close to an ordinary fight), a
Mistodon (a hard one that hits both) and three Alexandrian soldiers (the hunters' kind). The enemies are the
stock game's, unchanged: section 4 tunes the real ones. This only ranks the party's own levers.

``long`` fights two stand-ins for a boss instead, because healing and protection only show in a long fight:
two Mistodons at once, and one Griffin with six times its HP and no White Wind.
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
              ("3 soldiers", "AC_E076B", 1, None)]
LONG = [("Two Mistodons", "AT_E040A", 1, None),
        ("A Griffin with 6x HP", "FR_R005", 0, {"Griffin": {"max_hp": 8820, "reactions": []}})]
LONG_SKIPS = ("Bird Killer", "Man Eater", "a step down", "two steps up", "Ice Lance")
BAG = {"Potion": 10, "Hi-Potion": 4, "Phoenix Down": 3}
# The Barbut, not the Iron Helm of the same tier: the Iron Helm teaches Level Up (half as much XP again),
# which would bend the level plan.

BASE = {
    "freya": dict(equipment={"weapon": "Partisan", "head": "Barbut", "wrist": "SilverGloves",
                             "body": "LinenCuirass"},
                  moves=["Attack", "Jump", "Lancer", "Reis's Wind"], abilities=[], row=None),
    "steiner": dict(equipment={"weapon": "MythrilSword", "head": "Barbut", "wrist": "SilverGloves",
                               "body": "LinenCuirass"},
                    moves=["Attack", "Minus Strike"], abilities=["Cover"], row=None),
}


def variant(**changes):
    """BASE with per-character changes: ``freya={"row": "front"}``; a key ending in ``+`` appends to a list."""
    out = {who: {k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v)
                 for k, v in spec.items()} for who, spec in BASE.items()}
    for who, edit in changes.items():
        for key, value in edit.items():
            if key.endswith("+"):
                out[who][key[:-1]] = out[who][key[:-1]] + list(value)
            elif key.endswith("-"):
                out[who][key[:-1]] = [x for x in out[who][key[:-1]] if x not in value]
            elif key == "equipment":
                out[who]["equipment"].update(value)
            else:
                out[who][key] = value
    return out


VARIANTS = [
    ("the proposed start", variant()),
    ("Freya in the front row", variant(freya={"row": "front"})),
    ("no Reis's Wind", variant(freya={"moves-": ["Reis's Wind"]})),
    ("no Lancer", variant(freya={"moves-": ["Lancer"]})),
    ("no Minus Strike", variant(steiner={"moves-": ["Minus Strike"]})),
    ("no Cover", variant(steiner={"abilities-": ["Cover"]})),
    ("+ Chemist on both", variant(freya={"abilities+": ["Chemist"]}, steiner={"abilities+": ["Chemist"]})),
    ("+ Auto-Potion on both", variant(freya={"abilities+": ["Auto-Potion"]},
                                      steiner={"abilities+": ["Auto-Potion"]})),
    ("+ HP+10% on both", variant(freya={"abilities+": ["HP+10%"]}, steiner={"abilities+": ["HP+10%"]})),
    ("+ Bird Killer on both", variant(freya={"abilities+": ["Bird Killer"]},
                                      steiner={"abilities+": ["Bird Killer"]})),
    ("+ Man Eater on both", variant(freya={"abilities+": ["Man Eater"]}, steiner={"abilities+": ["Man Eater"]})),
    ("+ Auto-Regen on Freya", variant(freya={"abilities+": ["Auto-Regen"]})),
    ("gear a step down (the stock game's starter)", variant(
        freya={"equipment": {"weapon": "Javelin", "head": "RubberHelm", "wrist": "BronzeGloves"}},
        steiner={"equipment": {"weapon": "Broadsword", "head": "BronzeHelm", "wrist": None,
                               "body": "BronzeArmor"}})),
    ("Freya's spear a step up (Ice Lance)", variant(freya={"equipment": {"weapon": "IceLance"}})),
    ("both weapons two steps up (Trident, Diamond Sword)", variant(
        freya={"equipment": {"weapon": "Trident"}}, steiner={"equipment": {"weapon": "DiamondSword"}})),
    ("armour a step up (Mythril Helm, Gloves, Armor)", variant(
        freya={"equipment": {"head": "MythrilHelm", "wrist": "MythrilGloves", "body": "MythrilArmor"}},
        steiner={"equipment": {"head": "MythrilHelm", "wrist": "MythrilGloves", "body": "MythrilArmor"}})),
]


def build(spec):
    party = []
    for who in ("freya", "steiner"):
        s = spec[who]
        gear = {slot: item for slot, item in s["equipment"].items() if item}
        party.append(data.member(who, 22, equipment=gear, abilities=s["abilities"], moves=s["moves"],
                                 row=s["row"]))
    return party


def main(tries, long=False):
    yardsticks = LONG if long else YARDSTICKS
    variants = [v for v in VARIANTS if not (long and any(skip in v[0] for skip in LONG_SKIPS))]
    table, items = data.status_table(), data.item_moves()
    notes = {"guessed": set(), "held_back": set(), "unmodeled": set(), "simplified": set()}
    first = build(BASE)
    for m in first:
        print(f"{m.name}: HP {m.max_hp}, MP {m.max_mp}, speed {m.speed}, strength {m.strength}, weapon "
              f"{m.weapon_power}, defence {m.phys_def}, evade {m.phys_evade}, magic defence {m.mag_def}, "
              f"{'front' if m.row else 'back'} row")
    print(f"bag: {BAG}; {tries} tries each; commands play together\n")
    print(f"{'':52s}" + "".join(f"| {name:^34s}" for name, _s, _f, _r in yardsticks))
    print(f"{'':52s}" + "".join(f"| {'careful':>7s} {'careless':>8s} {'secs':>5s} {'HP lost':>7s} {'Hi-P':>4s}"
                                for _ in yardsticks))
    for label, spec in variants:
        cells = []
        for _name, scene, formation, retune in yardsticks:
            got = {}
            for policy in (sim.careful(), sim.careless()):
                scenario = sim.Scenario(party=build(spec), enemies=data.formation(scene, formation, retune=retune),
                                        statuses=table, item_moves=items, bag=dict(BAG),
                                        timing=Timing(mode="together"), label=label)
                got[policy.name] = sim.simulate(scenario, policy, n=tries, seed=7)
                for kind in notes:
                    notes[kind] |= getattr(got[policy.name], kind)
            c, r = got["careful"], got["careless"]
            hurt = statistics.mean(statistics.mean(v) for v in c.hurt.values())
            cells.append(f"| {100 * c.wins / c.n:6.0f}% {100 * r.wins / r.n:7.0f}% "
                         f"{statistics.median(c.seconds):5.0f} {100 * hurt:6.0f}% "
                         f"{c.items.get('Hi-Potion', 0) / c.n:4.1f}")
        print(f"{label:52s}" + "".join(cells), flush=True)

    print()
    print("What the simulator guessed or left out in these fights (every row carries it):")
    found = _caveats(notes["guessed"], notes["held_back"], notes["unmodeled"], notes["simplified"])
    for line in found or ["  nothing"]:
        print(line)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 400, long="long" in sys.argv[2:])
