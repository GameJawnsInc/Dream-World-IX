"""Section 4, the fights on the path zone by zone: each zone's proposed fights, fought.

    py studies/aerie-campaign/balance/section4_zones.py [tries] [zone ...] > .../evidence/section4-zones.txt

Each zone names the party the fights are tuned for (the level the plan expects there, and its gear), the stock
battle each fight is a copy of, and the proposed numbers (``ENEMIES``). For every fight, with a careful and a
careless player: how often they win, how long it takes, how many turns each character gets, how much HP the
pair is hit for and how much they are down at the end (Regen counted), and the MP spent. Then two walks through
the zone's fights in order: a careful player with the bag, and a careless one with no potions.

The targets (BALANCE.md section 1): an ordinary fight costs a quarter to a third of one character's HP; a
careless player without potions is wiped within 4 or 5 fights.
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

START = {"freya": {"weapon": "Partisan", "head": "Barbut", "wrist": "SilverGloves", "body": "LinenCuirass"},
         "steiner": {"weapon": "MythrilSword", "head": "Barbut", "wrist": "SilverGloves", "body": "LinenCuirass"}}
FREYA_MOVES = ["Attack", "Jump", "Lancer", "Reis's Wind"]
STEINER_MOVES = ["Attack", "Minus Strike", "Armor Break"]      # Armor Break: his Mythril Sword lends it
BAG = {"Potion": 10, "Hi-Potion": 4, "Phoenix Down": 3}        # the agreed starting bag (section 2)


def pair(level, freya=None, steiner=None, freya_on=(), steiner_on=("Cover",), steiner_moves=STEINER_MOVES):
    """The two at a level: gear changes over the start, and the support abilities switched on."""
    f = data.member("freya", level, equipment=dict(START["freya"], **(freya or {})), abilities=list(freya_on),
                    moves=FREYA_MOVES)
    s = data.member("steiner", level, equipment=dict(START["steiner"], **(steiner or {})),
                    abilities=list(steiner_on), moves=list(steiner_moves))
    return [f, s]


def one_step_up(level, freya=None, steiner=None, **more):
    """The return crossing's party: one step of weapon each and Chain Mail, bought since the start."""
    return pair(level, freya=dict({"weapon": "IceLance", "body": "ChainMail"}, **(freya or {})),
                steiner=dict({"weapon": "IceBrand", "body": "ChainMail"}, **(steiner or {})),
                steiner_moves=STEINER_MOVES + ["Mental Break"], **more)


# ---------------------------------------------------------------------------------------- the proposal
# The proposed numbers of section 4, by the stock enemy each one is a copy of. An attack is named by its index
# in its stock battle.
ENEMIES = {
    # the Long Ledge
    "hawk": ("LB_E080E", {"Trick Sparrow": {
        "level": 21, "max_hp": 2000, "speed": 26, "strength": 14, "magic": 14, "phys_def": 8, "mag_def": 8,
        "exp": 1200, "gil": 350,
        "attacks": {0: {"power": 24}, 1: {"power": 18}, 2: {"power": 22}}}}),       # Beak, Drain, Fire
    "spirit": ("BV_R001", {"Zemzelett": {
        "level": 21, "max_hp": 1900, "speed": 24, "strength": 13, "magic": 13, "exp": 1200, "gil": 350,
        "attacks": {1: {"power": 26}, 2: {"power": 34}}}}),                          # Aero, Rainbow Wind
    # the Windpipe
    "bat": ("FR_R018", {"Seeker Bat": {
        "max_hp": 650, "exp": 600, "gil": 160,
        "attacks": {0: {"power": 22}, 3: {"power": 18}}}}),                          # Scratch, Absorb
    # the Roost
    "griffin": ("FR_R005", {"Griffin": {
        "max_hp": 1800, "exp": 1800, "gil": 450,
        "attacks": {0: {"power": 26}, 1: {"power": 30}, 2: {"power": 34}}}}),        # Tail, Aero, Aera
    "feather": ("EG_R000", {"Feather Circle": {
        "max_hp": 300, "exp": 450, "gil": 110,
        "attacks": {4: {"power": 15, "statuses": ()}, 5: {"power": 18}, 7: {"power": 15}}}}),   # tails, Blizzara
    # the return crossing
    "scout": ("AC_E076B", {"Soldier": {
        "level": 22, "max_hp": 750, "speed": 22, "strength": 13, "magic": 13, "phys_def": 14, "mag_def": 10,
        "exp": 800, "gil": 200,
        "attacks": {0: {"power": 26}, 1: {"power": 22}}}}),                          # Slash, Blizzara
}

# A fight is (label, enemy, formation of its stock battle). ``order`` is the zone's fights as they are met: an
# index names the fight; ``None`` means the battle's own odds pick the formation (two or three, evenly), which is
# what the engine does when a set fight names a battle and not a formation.
ZONES = {
    "ledge": {
        "title": "The Long Ledge (P2): level 22, the start as agreed",
        "party": lambda: pair(22),
        "also": [("with the Ice Lance", lambda: pair(22, freya={"weapon": "IceLance"})),
                 ("with Bird Killer on both", lambda: pair(22, freya_on=("Bird Killer",),
                                                          steiner_on=("Cover", "Bird Killer")))],
        "fights": [("a Ledge Hawk", "hawk", 0), ("a Gale Spirit", "spirit", 0)],
        "order": [0, 1, 0, 1], "bag": BAG,
    },
    "windpipe": {
        "title": "The Windpipe (P4): level 22, the start as agreed",
        "party": lambda: pair(22),
        "also": [("with the Ice Lance", lambda: pair(22, freya={"weapon": "IceLance"}))],
        "fights": [("two bats", "bat", 0), ("three bats", "bat", 1)],
        "order": [None, None, None, None], "bag": BAG, "bag_also": ("and 4 Eye Drops", dict(BAG, **{"Eye Drops": 4})),
    },
    "roost": {
        "title": "The Roost (P5): level 23, the start as agreed",
        "party": lambda: pair(23),
        "also": [("with the Ice Lance", lambda: pair(23, freya={"weapon": "IceLance"})),
                 ("Ice Lance, Bird Killer on both", lambda: pair(23, freya={"weapon": "IceLance"},
                                                                freya_on=("Bird Killer",),
                                                                steiner_on=("Cover", "Bird Killer")))],
        "fights": [("a whirl of four feathers", "feather", 2), ("a Griffin", "griffin", 0)],
        "order": [0, 1, 0, 1], "bag": BAG,
    },
    "scouts": {
        "title": "The return crossing: level 25, one step up (Ice Lance, Ice Brand, Chain Mail on both)",
        "party": lambda: one_step_up(25),
        "also": [("still in the starting gear", lambda: pair(25)),
                 # Man Eater with the Silver Gloves kept: no gear gives that, it shows what the ability alone is worth
                 ("one step up, Man Eater alone", lambda: one_step_up(
                     25, freya_on=("Man Eater",), steiner_on=("Cover", "Man Eater"))),
                 ("one step up, Mythril Gloves, Man Eater", lambda: one_step_up(
                     25, freya={"wrist": "MythrilGloves"}, steiner={"wrist": "MythrilGloves"},
                     freya_on=("Man Eater",), steiner_on=("Cover", "Man Eater")))],
        "fights": [("two scouts", "scout", 0), ("three scouts", "scout", 1)],
        "order": [None, None, None, None, None, None], "bag": BAG,
    },
}


def scenario(party, enemies, table, items, bag, label):
    return sim.Scenario(party=party, enemies=enemies, statuses=table, item_moves=items, bag=dict(bag),
                        timing=Timing(mode="together"), label=label)


def row(label, party, enemies, table, items, tries, notes):
    got = {}
    for policy in (sim.careful(), sim.careless()):
        got[policy.name] = sim.simulate(scenario(party(), enemies, table, items, BAG, label), policy, n=tries, seed=7)
        for kind in notes:
            notes[kind] |= getattr(got[policy.name], kind)
    members = party()
    one = statistics.mean(m.max_hp for m in members)

    def hit(s):
        return 100 * sum(statistics.mean(s.hurt[m.name]) * m.max_hp for m in members) / one

    def down(s):
        return 100 * sum((1 - statistics.mean(s.hp_left[m.name])) * m.max_hp for m in members) / one if s.wins else 0

    c, r = got["careful"], got["careless"]
    turns = statistics.mean(statistics.mean(v) for v in c.turns.values())
    print(f"  {label:46.46s} | {100 * c.wins / c.n:4.0f}% {statistics.median(c.seconds):4.0f}s {turns:4.1f} "
          f"{hit(c):4.0f}% {down(c):4.0f}% {sum(c.mp.values()) / c.n:4.0f} | {100 * r.wins / r.n:4.0f}% "
          f"{statistics.median(r.seconds):4.0f}s {hit(r):4.0f}% | {c.exp / c.wins if c.wins else 0:5.0f} "
          f"{c.gil / c.wins if c.wins else 0:4.0f}", flush=True)


def walk(label, party, fights, table, items, bag, policy, tries):
    path = sim.run_path([scenario(party(), foes, table, items, bag, name) for name, foes in fights], policy,
                        n=tries, seed=11)
    line = f"  {label}: " + ", ".join(f"{100 * r / path.n:.0f}%" for r in path.reached) + " still standing after each"
    if policy.name == "careful" and path.reached[-1]:
        line += ("; those who finish have " + ", ".join(
            f"{statistics.mean(v):.1f} {k}" for k, v in sorted(path.bag_left.items()))
            + " and stand at " + ", ".join(
                f"{k} {100 * statistics.mean(v):.0f}% HP {100 * statistics.mean(path.mp_left[k]):.0f}% MP"
                for k, v in path.hp_left.items()))
    print(line, flush=True)


def main(tries, wanted):
    table, items = data.status_table(), data.item_moves()
    notes = {"guessed": set(), "held_back": set(), "unmodeled": set(), "simplified": set()}
    print(f"{tries} tries each; commands play together; bag in a single fight: {BAG}")
    print("careful: won, length, turns each character gets, HP the pair is hit for, HP they are down at the end")
    print("(both as a share of ONE character's maximum; the target is 25 to 33), MP spent.")
    print("careless: won, length, HP hit for. Then the fight's XP and gil.")
    for key, zone in ZONES.items():
        if wanted and key not in wanted:
            continue
        print(f"\n== {zone['title']}")
        built = [(label, data.formation(ENEMIES[enemy][0], formation, retune=ENEMIES[enemy][1]))
                 for label, enemy, formation in zone["fights"]]
        for m in zone["party"]():
            print(f"  {m.name}: HP {m.max_hp}, MP {m.max_mp}, weapon {m.weapon_power}, defence {m.phys_def}, "
                  f"magic defence {m.mag_def}")
        for _label, foes in built:
            f = foes[0]
            print(f"  {len(foes)} x {f.name.rstrip(' ABCD')}: level {f.level}, HP {f.max_hp}, speed {f.speed}, "
                  f"strength {f.strength}, magic {f.magic}, defence {f.phys_def}, magic defence {f.mag_def}; "
                  + ", ".join(f"{m.name} {m.power}" + (f" x{m.weight:g}" if m.weight != 1 else "") for m in f.moves))
        print(f"  {'':46s} | {'careful':33s} | {'careless':16s} | XP, gil")
        for label, foes in built:
            row(label, zone["party"], foes, table, items, tries, notes)
        for extra, party in zone.get("also", ()):
            for label, foes in built:
                row(f"{label}, {extra}", party, foes, table, items, tries, notes)
        every = [foes for _label, foes in built]
        order = [built[i] if i is not None else ("two or three", lambda rng, every=every: rng.choice(every))
                 for i in zone["order"]]
        walk(f"a careful player through the zone's {len(order)} fights with the bag", zone["party"], order, table,
             items, zone["bag"], sim.careful(), tries)
        if "bag_also" in zone:
            extra, bag = zone["bag_also"]
            walk(f"the same, {extra}", zone["party"], order, table, items, bag, sim.careful(), tries)
        for extra, party in zone.get("also", ()):
            walk(f"the same, {extra}", party, order, table, items, zone["bag"], sim.careful(), tries)
        walk("a careless player, the same fights with no potions", zone["party"], order + order[:1], table, items,
             {}, sim.careless(), tries)
    if not wanted or "crossing" in wanted:
        print()
        print("== The first crossing in one go: the twelve bird and bat fights in order, level 22 all the way,")
        print("   no rest and no shop between them (the level-ups and the Windpipe's moogle are left out)")
        twelve = []
        for key in ("ledge", "windpipe", "roost"):
            zone = ZONES[key]
            built = [(label, data.formation(ENEMIES[enemy][0], formation, retune=ENEMIES[enemy][1]))
                     for label, enemy, formation in zone["fights"]]
            every = [foes for _label, foes in built]
            twelve += [built[i] if i is not None else ("two or three", lambda rng, every=every: rng.choice(every))
                       for i in zone["order"]]
        start = lambda: pair(22)                                             # noqa: E731
        walk("a careful player, the starting bag", start, twelve, table, items, BAG, sim.careful(), tries)
        walk("the same, and the starting 2,500 gil spent on 12 more Hi-Potions", start, twelve, table, items,
             dict(BAG, **{"Hi-Potion": 16}), sim.careful(), tries)
        walk("a careless player, the starting bag", start, twelve, table, items, BAG, sim.careless(), tries)
    print()
    print("What the simulator guessed or left out in these fights (every row carries it):")
    found = _caveats(notes["guessed"], notes["held_back"], notes["unmodeled"], notes["simplified"])
    for line in found or ["  nothing"]:
        print(line)


if __name__ == "__main__":
    args = sys.argv[1:]
    main(int(args[0]) if args and args[0].isdigit() else 300, [a for a in args if not a.isdigit()])
