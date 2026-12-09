"""Section 6, the money and the rests: the whole campaign walked by one pair with one purse.

    py studies/aerie-campaign/balance/section6_economy.py [tries] [shopper ...|stall|forge]

A shopper is the campaign in order: every set fight of sections 4 and 5, every rest, and what that player buys
where, at the proposed prices (``PRICES``) out of the gil the fights give. A purchase is made only if the purse
covers it. The walk says how many tries are still standing after each fight, what the purse and the bag hold at
each landmark, how often each purchase could be afforded, and where the money went.

The rests are the proposal's: a free bed at each of the two hubs, and Tents (half of maximum HP and MP each, to
the living) at the save moogles. A moogle's shop sells potions and Tents.

A try that loses a fight stops there (in the game: Game Over and a reload). So the share that wins a boss is of
those who reached it. Levels arrive where section 3 put them; random battles are left out (they come only when a
cleared room is walked again); no support ability is switched on that sections 4 and 5 did not switch on.

``stall`` and ``forge`` are single fights: what each piece on a shelf is worth against the boss it is for.
"""
from __future__ import annotations

import copy
import math
import pathlib
import random
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))

import section4_zones as s4                             # noqa: E402
import section5_bosses as s5                            # noqa: E402
from ff9mapkit.battle import sim                       # noqa: E402
from ff9mapkit.battle.sim import data                  # noqa: E402
from ff9mapkit.battle.sim.fight import Bag, Fight, Timing   # noqa: E402

# ---------------------------------------------------------------------------------------- the proposal
PRICES = {"Potion": 50, "Hi-Potion": 200, "Phoenix Down": 150, "Eye Drops": 50, "Tent": 400}   # stock but the Tent (800)
START_GIL = 2500
START_BAG = {"Potion": 10, "Hi-Potion": 4, "Phoenix Down": 3, "Tent": 1}
# What the fights pay. "proposed": sections 4 and 5 as they stand, but the Stormroc 3,000 (section 5 put 1,500 as
# a working number). "tight": the other way to do it, for comparison: the road pays less and the Stormroc pays
# the difference, so the money comes after the boss and not before it.
PURSES = {
    "proposed": {"stormroc": 3000},
    "tight": {"hawk": 200, "spirit": 200, "bat": 100, "feather": 70, "griffin": 280, "scout": 130, "stormroc": 5200},
}

# gear: what it costs after the piece it replaces is sold (the game buys back at half price), and what changes
GEAR = {
    "Ice Lance": (2430 - 800, {"freya": {"weapon": "IceLance"}}),                         # the Partisan sold
    "Chain Mail for Freya": (1200 - 400, {"freya": {"body": "ChainMail"}}),               # a Linen Cuirass sold
    "Chain Mail for Steiner": (1200 - 400, {"steiner": {"body": "ChainMail"}}),
    "Ice Brand": (3780 - 650, {"steiner": {"weapon": "IceBrand"}, "steiner_moves": ["Mental Break"]}),
    "Mythril Helm for Freya": (1000 - 300, {"freya": {"head": "MythrilHelm"}}),           # a Barbut sold
    "Mythril Helm for Steiner": (1000 - 300, {"steiner": {"head": "MythrilHelm"}}),
    "Mythril Gloves for both": (2 * (980 - 360), {"freya": {"wrist": "MythrilGloves"},    # the Silver Gloves sold
                                                  "steiner": {"wrist": "MythrilGloves"},
                                                  "freya_on": ("Man Eater",), "steiner_on": ("Man Eater",)}),
}
TUNED = ("Ice Brand", "Chain Mail for Steiner", "Chain Mail for Freya")      # the forge's part of "one step up"
BIRD_KILLER = {"freya_on": ("Bird Killer",), "steiner_on": ("Bird Killer",)}   # lent by Chain Mail while it is worn

FIRST_BAG = [("Hi-Potion", 8), ("Eye Drops", 2)]                 # at the stall: eight fights to the next shop
ROAD_BAG = [("Eye Drops", 2), ("Hi-Potion", 6), ("Phoenix Down", 3), ("Potion", 10)]
BOSS_BAG = [("Hi-Potion", 4), ("Phoenix Down", 3), ("Potion", 10)]          # a starting-size bag, bought back up
RICH_BAG = [("Hi-Potion", 8), ("Phoenix Down", 5), ("Potion", 10)]          # section 5's richer bag


def foes(enemy, formation, purse):
    scene, retune = s4.ENEMIES[enemy]
    retune = copy.deepcopy(retune)
    if enemy in PURSES[purse]:
        for tune in retune.values():
            tune["gil"] = PURSES[purse][enemy]
    return data.formation(scene, formation, retune=retune)


def boss(spec, **change):
    scene, formation, retune = spec
    retune = copy.deepcopy(retune)
    for tune in retune.values():
        tune.update(change)
    return data.formation(scene, formation, retune=retune)


def the_campaign(first=("Ice Lance",), switch=None, forge=TUNED, tents=2, boss_bag=BOSS_BAG, purse="proposed"):
    """The campaign as a list of steps. ``first``: gear bought at the stall before setting out. ``switch``:
    abilities switched on there. ``forge``: gear wanted at the forge, in order; what the purse cannot cover on
    arriving is tried again after the landing. ``tents``: the most Tents used before a boss. ``boss_bag``: the bag
    bought back up before a boss. ``purse``: which of ``PURSES`` the fights pay."""
    bats = [foes("bat", 0, purse), foes("bat", 1, purse)]
    scouts = [foes("scout", 0, purse), foes("scout", 1, purse)]
    hawk, spirit = foes("hawk", 0, purse), foes("spirit", 0, purse)
    feathers, griffin = foes("feather", 2, purse), foes("griffin", 0, purse)
    roll_bats = lambda rng: rng.choice(bats)                                    # noqa: E731
    roll_scouts = lambda rng: rng.choice(scouts)                                # noqa: E731
    plan = [("mark", "setting out")]
    # the Cloister: the stall, Mobell, the Rain Hall's bed
    plan += [("gear", name) for name in first] + ([("on", switch)] if switch else [])
    plan += [("stock", FIRST_BAG), ("mark", "leaving the monastery")]
    plan += [("fight", "Ledge 1: a hawk", hawk), ("fight", "Ledge 2: a spirit", spirit),
             ("fight", "Ledge 3: a hawk", hawk), ("fight", "Ledge 4: a spirit", spirit)]
    plan += [("fight", "Windpipe 1: bats", roll_bats), ("fight", "Windpipe 2: bats", roll_bats), ("level", 23),
             ("fight", "Windpipe 3: bats", roll_bats), ("fight", "Windpipe 4: bats", roll_bats)]
    # the Windpipe's moogle, at the Roost end
    plan += [("mark", "reaching the Windpipe's moogle"), ("camp", 1, 0.75), ("stock", ROAD_BAG)]
    plan += [("fight", "Roost 1: feathers", feathers), ("fight", "Roost 2: a Griffin", griffin),
             ("fight", "Roost 3: feathers", feathers), ("fight", "Roost 4: a Griffin", griffin), ("level", 24)]
    # one room back to the moogle
    plan += [("camp", tents, 0.95), ("stock", boss_bag), ("mark", "before the Stormroc")]
    plan += [("fight", "THE STORMROC", boss(s5.STORMROC, gil=PURSES[purse]["stormroc"]))]
    # the Drill Yard: the barracks' bed, the forge, Mothie
    plan += [("bed",), ("mark", "reaching the forge")] + [("gear", name) for name in forge] + [("stock", BOSS_BAG)]
    plan += [("fight", "THE LANDING", boss(s5.LANDING)), ("level", 25)]
    # the yard with the airship on it: Mothie and the forge until the pair leaves, no bed
    plan += [("camp", 1, 0.9)] + [("gear", name) for name in forge] + [("stock", ROAD_BAG), ("mark", "leaving the yard")]
    for n in range(1, 7):
        plan.append(("fight", f"Return {n}: scouts", roll_scouts))
        if n == 5:
            plan.append(("level", 26))
    # the Windpipe's moogle again, the Windpipe itself quiet
    plan += [("camp", tents, 0.95), ("stock", boss_bag), ("mark", "before Eisenhild")]
    plan += [("fight", "COMMANDER EISENHILD", boss(s5.EISENHILD)), ("mark", "the end")]
    return plan


SHOPPERS = {
    "spear": ("buys the Ice Lance at the stall, and at the forge the Ice Brand and Chain Mail for both",
              lambda: the_campaign()),
    "mail": ("buys Chain Mail for both at the stall and wears its Bird Killer, the Ice Brand and Ice Lance at the forge",
             lambda: the_campaign(first=("Chain Mail for Freya", "Chain Mail for Steiner"), switch=BIRD_KILLER,
                                  forge=("Ice Brand", "Ice Lance"))),
    "potions": ("buys only potions at the stall, and at the forge the Ice Brand, Chain Mail for both, the Ice Lance",
                lambda: the_campaign(first=(), forge=TUNED + ("Ice Lance",))),
    "one-tent": ("shops as the first, but uses one Tent before a boss and not two",
                 lambda: the_campaign(tents=1)),
    "no-forge": ("shops as the first, but buys nothing at the forge",
                 lambda: the_campaign(forge=())),
    "all-in": ("shops as the first, and before each boss fills the bag to 8 Hi-Potions and 5 Phoenix Downs",
               lambda: the_campaign(boss_bag=RICH_BAG)),
    "helms": ("shops as the first, and adds a Mythril Helm for each at the forge when the purse allows",
              lambda: the_campaign(forge=TUNED + ("Mythril Helm for Steiner", "Mythril Helm for Freya"))),
    "gloves": ("shops as the first, and adds the Mythril Gloves (Man Eater) at the forge and wears them from there",
               lambda: the_campaign(forge=TUNED + ("Mythril Gloves for both",))),
    "tight": ("shops as the first, in the TIGHTER purse (the road pays less, the Stormroc 5,200)",
              lambda: the_campaign(purse="tight")),
    "tight-all-in": ("fills the bag before each boss as far as the purse goes, in the TIGHTER purse",
                     lambda: the_campaign(boss_bag=RICH_BAG, purse="tight")),
}


# ---------------------------------------------------------------------------------------- the walk
class Pair:
    """The two as they stand: level, gear, what is switched on, and their HP, MP and lasting statuses."""

    def __init__(self):
        self.level, self.gear = 22, {"freya": {}, "steiner": {}}
        self.on = {"freya": [], "steiner": ["Cover"]}
        self.steiner_moves = list(s4.STEINER_MOVES)
        self.members = self.build()

    def build(self, old=None):
        new = s4.pair(self.level, freya=self.gear["freya"], steiner=self.gear["steiner"],
                      freya_on=tuple(self.on["freya"]), steiner_on=tuple(self.on["steiner"]),
                      steiner_moves=self.steiner_moves)
        for before, after in zip(old or (), new):              # a level or new gear does not heal
            after.hp, after.mp = min(after.max_hp, before.hp), min(after.max_mp, before.mp)
            after.statuses = dict(before.statuses)
        return new

    def change(self, change=None, level=None):
        if level:
            self.level = level
        for who in ("freya", "steiner"):
            self.gear[who].update((change or {}).get(who, {}))
            self.on[who] += [a for a in (change or {}).get(f"{who}_on", ()) if a not in self.on[who]]
        self.steiner_moves += [m for m in (change or {}).get("steiner_moves", ()) if m not in self.steiner_moves]
        self.members = self.build(self.members)

    def low(self, floor):
        return any(m.hp < floor * m.max_hp or m.mp < floor * m.max_mp for m in self.members)


def walk(plan, policy, tries, seed=3, mode="together", shift=0, watch=None):
    """Walk ``plan`` ``tries`` times. Section 7 reuses it: ``mode`` is the battle setting ("together" is the
    agreed one, "queue" the stock one), ``shift`` moves every level the plan gives by that much, and ``watch`` is
    called after every fight, won or lost, with the try's number, the fight's name, its result and the pair."""
    table, items = data.status_table(), data.item_moves()
    fights = [step[1] for step in plan if step[0] == "fight"]
    standing = {name: 0 for name in fights}
    reached = {name: 0 for name in fights}
    marks, bought, wanted, ledgers = {}, {}, {}, []
    for i in range(tries):
        rng = random.Random(f"{seed}:{i}")
        pair, bag, gil, owned = Pair(), Bag(dict(START_BAG)), START_GIL, set()
        book = {"fights": 0, "gear": 0, "Tents": 0, "potions": 0, "tents used": 0}

        def buy(item):
            nonlocal gil
            if gil < PRICES[item]:
                return False
            gil -= PRICES[item]
            book["Tents" if item == "Tent" else "potions"] += PRICES[item]
            bag.items[item] = bag.count(item) + 1
            return True

        for step in plan:
            kind = step[0]
            if kind == "fight":
                _kind, name, enemies = step
                reached[name] += 1
                enemies = copy.deepcopy(enemies(rng) if callable(enemies) else enemies)
                result = Fight(pair.members, enemies, policy=policy, statuses=table, bag=bag,
                               timing=Timing(mode=mode), rng=rng, item_moves=items).run()
                if watch:
                    watch(i, name, result, pair)
                if not result.won:
                    break
                standing[name] += 1
                gil += result.gil
                book["fights"] += result.gil
                policy.rest_between(pair.members, bag, items)
            elif kind == "gear":
                name = step[1]
                if name in owned:
                    continue
                cost, change = GEAR[name]
                wanted.setdefault(name, set()).add(i)
                if gil >= cost:
                    gil -= cost
                    book["gear"] += cost
                    owned.add(name)
                    bought[name] = bought.get(name, 0) + 1
                    pair.change(change)
            elif kind == "on":
                pair.change(step[1])
            elif kind == "level":
                pair.change(level=step[1] + shift)
            elif kind == "stock":                               # buy up to these counts, in this order
                for item, target in step[1]:
                    while bag.count(item) < target and buy(item):
                        pass
                policy.rest_between(pair.members, bag, items)   # and use what was bought for
            elif kind == "bed":                                 # a free bed: everything back
                for m in pair.members:
                    m.statuses, m.hp, m.mp = {}, m.max_hp, m.max_mp
            elif kind == "camp":                                # at a save moogle: Tents while anyone is under the floor
                _kind, most, floor = step
                for _ in range(most):
                    if not pair.low(floor) or not (bag.count("Tent") or buy("Tent")):
                        break
                    bag.take("Tent")
                    book["tents used"] += 1
                    for m in pair.members:
                        if m.alive:
                            m.hp = min(m.max_hp, m.hp + math.ceil(m.max_hp / 2))
                            m.mp = min(m.max_mp, m.mp + math.ceil(m.max_mp / 2))
            elif kind == "mark":
                snap = marks.setdefault(step[1], {"n": 0, "gil": [], "bag": {}, "hp": [], "mp": [], "blind": 0})
                snap["n"] += 1
                snap["gil"].append(gil)
                for item in ("Hi-Potion", "Potion", "Phoenix Down", "Tent"):
                    snap["bag"].setdefault(item, []).append(bag.count(item))
                snap["hp"].append(statistics.mean(m.hp / m.max_hp for m in pair.members))
                snap["mp"].append(statistics.mean(m.mp / m.max_mp for m in pair.members))
                snap["blind"] += any("Blind" in m.statuses for m in pair.members)
                if step[1] == "the end":
                    ledgers.append(dict(book, left=gil))
    return fights, standing, reached, marks, bought, wanted, ledgers


def report(key, tries):
    title, make = SHOPPERS[key]
    plan = make()
    for policy in (sim.careful(), sim.careless()):
        fights, standing, reached, marks, bought, wanted, ledgers = walk(plan, policy, tries)
        print(f"\n== A {policy.name} player who {title}  [{tries} tries]")
        for name in fights:
            if name.isupper():
                won = 100 * standing[name] / reached[name] if reached[name] else 0
                print(f"  {name}: reached by {100 * reached[name] / tries:.0f}%, won by {won:.0f}% of those")
        print("  still standing after each fight: "
              + ", ".join(f"{100 * standing[name] / tries:.0f}" for name in fights))
        for name, snap in marks.items():
            bag = ", ".join(f"{statistics.mean(v):.1f} {k}" for k, v in snap["bag"].items())
            print(f"  {name:31s} ({100 * snap['n'] / tries:3.0f}% get here): {statistics.mean(snap['gil']):5.0f} gil "
                  f"(least {min(snap['gil'])}), {bag}; HP {100 * statistics.mean(snap['hp']):.0f}%, "
                  f"MP {100 * statistics.mean(snap['mp']):.0f}%"
                  + (f", someone blind in {100 * snap['blind'] / snap['n']:.0f}%" if snap["blind"] else ""))
        for name, who in wanted.items():
            print(f"  bought the {name}: {100 * bought.get(name, 0) / len(who):.0f}% of those who got to a shop that sells it")
        if ledgers:
            mean = lambda k: statistics.mean(b[k] for b in ledgers)             # noqa: E731
            print(f"  the money of those who finished: {START_GIL} at the start and {mean('fights'):.0f} from fights; "
                  f"{mean('gear'):.0f} on gear, {mean('potions'):.0f} on potions, {mean('Tents'):.0f} on Tents "
                  f"({mean('tents used'):.1f} used); {mean('left'):.0f} left")
        sys.stdout.flush()


# ---------------------------------------------------------------------------------------- the shelves
SHELVES = {
    "stall": ("The stall's shelf against the Stormroc: level 24, rested, the starting bag", s5.STORMROC, [
        ("the Ice Lance (section 5's tuned party)", lambda: s4.pair(24, freya={"weapon": "IceLance"})),
        ("Chain Mail on both with its Bird Killer, the old spear", lambda: s4.pair(
            24, freya={"body": "ChainMail"}, steiner={"body": "ChainMail"},
            freya_on=("Bird Killer",), steiner_on=("Cover", "Bird Killer"))),
        ("the Ice Lance, and Chain Mail with its Bird Killer", lambda: s4.pair(
            24, freya={"weapon": "IceLance", "body": "ChainMail"}, steiner={"body": "ChainMail"},
            freya_on=("Bird Killer",), steiner_on=("Cover", "Bird Killer"))),
        ("NOT SOLD: the Ice Lance, and Bronze Armor on both", lambda: s4.pair(
            24, freya={"weapon": "IceLance", "body": "BronzeArmor"}, steiner={"body": "BronzeArmor"},
            freya_on=("Bird Killer",), steiner_on=("Cover", "Bird Killer"))),
    ]),
    "forge": ("The forge's shelf against Commander Eisenhild: level 26, rested, the starting bag", s5.EISENHILD, [
        ("one step up (section 5's tuned party)", lambda: s4.one_step_up(26)),
        ("and a Mythril Helm on both", lambda: s4.one_step_up(
            26, freya={"head": "MythrilHelm"}, steiner={"head": "MythrilHelm"})),
        ("and the Mythril Gloves with Man Eater", lambda: s4.one_step_up(
            26, freya={"wrist": "MythrilGloves"}, steiner={"wrist": "MythrilGloves"},
            freya_on=("Man Eater",), steiner_on=("Cover", "Man Eater"))),
        ("NOT SOLD: and Thunder Gloves on both", lambda: s4.one_step_up(
            26, freya={"wrist": "ThunderGloves"}, steiner={"wrist": "ThunderGloves"})),
        ("NOT SOLD: the Blood Sword in place of the Ice Brand", lambda: s4.pair(
            26, freya={"weapon": "IceLance", "body": "ChainMail"},
            steiner={"weapon": "BloodSword", "body": "ChainMail"})),
    ]),
}


def shelf(key, tries):
    title, spec, rows = SHELVES[key]
    table, items = data.status_table(), data.item_moves()
    notes = {"guessed": set(), "held_back": set(), "unmodeled": set(), "simplified": set()}
    scene, formation, retune = spec
    enemy = data.formation(scene, formation, retune=retune)
    print()
    print(f"== {title}  [{tries} tries]")
    print("  each row: won, length, turns each, falls a fight, hit for (share of one character's HP), used, MP")
    for label, party in rows:
        s5.row(label, party, enemy, table, items, s4.BAG, tries, notes)


def main(tries, wanted):
    print(f"prices: {PRICES}; start: {START_GIL} gil and {START_BAG}")
    print(f"what the fights pay, where it is not sections 4 and 5's number: {PURSES}")
    print("gear, after the piece it replaces is sold: " + ", ".join(f"{k} {v[0]}" for k, v in GEAR.items()))
    for key in SHOPPERS:
        if not wanted or key in wanted:
            report(key, tries)
    for key in SHELVES:
        if not wanted or key in wanted:
            shelf(key, tries)


if __name__ == "__main__":
    args = sys.argv[1:]
    main(int(args[0]) if args and args[0].isdigit() else 200, [a for a in args if not a.isdigit()])
