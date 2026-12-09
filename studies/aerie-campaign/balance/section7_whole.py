"""Section 7, a check of the whole: the finished campaign walked end to end, timed, with its XP counted.

    py studies/aerie-campaign/balance/section7_whole.py [tries] [check ...]

It is section 6's walk (one pair, one purse, every set fight in order, the proposed rests and shops) with three
things added: the length of every fight, the XP each character has earned, and the stock battle setting beside
the agreed one. A check is a shopper, a player, a battle setting and a level shift.

The players: the simulator's careful one and careless one, and three between them. NO REGEN is the careful
player who never puts Regen up. HEALS LATE is the careful player who heals a character under a third of its HP
and not under half. MIDDLING does both, and never uses a Break. All three revive at once and use the pair's
skills.

XP is counted by the engine's rule (a fight's XP is split between those standing when it ends) from level 22's
22,486, against the game's own table (Leveling.csv). The fights still use the levels of section 3's plan; the
count says whether the plan holds.
"""
from __future__ import annotations

import copy
import pathlib
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))

import section4_zones as s4                             # noqa: E402
import section5_bosses as s5                            # noqa: E402
import section6_economy as s6                            # noqa: E402
from ff9mapkit.battle import characterdelta            # noqa: E402
from ff9mapkit.battle import sim                       # noqa: E402
from ff9mapkit.battle.sim import data                  # noqa: E402
from ff9mapkit.battle.sim.fight import Timing          # noqa: E402
from ff9mapkit.battle.sim.policy import Policy         # noqa: E402

BETWEEN = {
    "no Regen": dict(regen_over=0),
    "heals late": dict(heal_below=0.35),
    "middling": dict(heal_below=0.35, regen_over=0, breaks=False),
}
PLAYERS = {"careful": sim.careful, "careless": sim.careless,
           **{name: (lambda name=name: Policy(name=name, **BETWEEN[name])) for name in BETWEEN}}

# The one change this section proposes: the Stormroc uses her tail half the time and not a third (and under half
# her HP her tail and Aera evenly, not one to two). Her numbers stay section 5's.
TAIL = {"attacks": {0: {"power": 32, "weight": 2.0}, 1: {"power": 32}, 2: {"power": 42}},
        "phases": [{"hp_share": 0.5, "attacks": {0: 2, 2: 2}}]}


def stormroc(tail):
    scene, formation, retune = copy.deepcopy(s5.STORMROC)
    if tail:
        retune["Griffin"].update(copy.deepcopy(TAIL))
    return scene, formation, retune


STRETCHES = [("the Long Ledge", "Ledge"), ("the Windpipe", "Windpipe"), ("the Roost", "Roost"),
             ("the Stormroc", "THE STORMROC"), ("the hunters' landing", "THE LANDING"), ("the return", "Return"),
             ("Commander Eisenhild", "COMMANDER")]
BOSSES = ("THE STORMROC", "COMMANDER EISENHILD")
PLAN_LEVEL = {"THE STORMROC": 24, "COMMANDER EISENHILD": 26}

# shopper, player, battle setting, level shift
CHECKS = {
    "plain": ("the plain shopper, careful, commands together (the agreed setting)", "spear", "careful", "together", 0),
    "plain-queue": ("the plain shopper, careful, one command at a time (the stock setting)", "spear", "careful", "queue", 0),
    "full": ("the shopper who fills the bag before each boss, careful, together", "all-in", "careful", "together", 0),
    "full-queue": ("the shopper who fills the bag, careful, one at a time", "all-in", "careful", "queue", 0),
    "noregen": ("the plain shopper, NO REGEN, together", "spear", "no Regen", "together", 0),
    "noregen-full": ("the shopper who fills the bag, NO REGEN, together", "all-in", "no Regen", "together", 0),
    "late": ("the plain shopper, HEALS LATE, together", "spear", "heals late", "together", 0),
    "late-full": ("the shopper who fills the bag, HEALS LATE, together", "all-in", "heals late", "together", 0),
    "middling": ("the plain shopper, MIDDLING, together", "spear", "middling", "together", 0),
    "middling-full": ("the shopper who fills the bag, MIDDLING, together", "all-in", "middling", "together", 0),
    "middling-full-queue": ("the shopper who fills the bag, MIDDLING, one at a time", "all-in", "middling", "queue", 0),
    "behind": ("the plain shopper, careful, together, every level one late", "spear", "careful", "together", -1),
    "ahead": ("the plain shopper, careful, together, every level one early", "spear", "careful", "together", 1),
    "tail": ("THE TAIL CHANGE: the plain shopper, careful, together", "spear", "careful", "together", 0, True),
    "tail-queue": ("THE TAIL CHANGE: the plain shopper, careful, one at a time", "spear", "careful", "queue", 0, True),
    "tail-full-queue": ("THE TAIL CHANGE: the shopper who fills the bag, careful, one at a time",
                        "all-in", "careful", "queue", 0, True),
}


def xp_table():
    _header, _cols, rows = characterdelta._read_csv(characterdelta._csv_path("Leveling.csv", None))
    return [int(row[0]) for row in rows]                 # the XP a character has on reaching level 1, 2, ...


def check(key, tries):
    title, shopper, player, mode, shift = CHECKS[key][:5]
    table = xp_table()
    start = table[22 - 1]
    level_of = lambda xp: max(n + 1 for n, need in enumerate(table) if need <= xp)   # noqa: E731
    kept = s5.STORMROC
    s5.STORMROC = stormroc(len(CHECKS[key]) > 5)          # the walk's plan reads it when it is built
    try:
        plan = s6.SHOPPERS[shopper][1]()
    finally:
        s5.STORMROC = kept
    lengths, per_try, xp, seen = {}, {}, {}, {name: [] for name in BOSSES}

    def watch(i, name, result, pair):
        mine = xp.setdefault(i, [start, start])
        if name in seen:
            seen[name].append(tuple(level_of(x) for x in mine))
        if not result.won:
            return
        lengths.setdefault(name, []).append(result.seconds)
        per_try[i] = per_try.get(i, 0.0) + result.seconds
        standing = [k for k, m in enumerate(pair.members) if m.alive]
        for k in standing:
            mine[k] += result.exp // len(standing)

    fights, standing, reached, marks, _bought, _wanted, ledgers = s6.walk(
        plan, PLAYERS[player](), tries, mode=mode, shift=shift, watch=watch)
    print(f"\n== {title}  [{tries} tries]")
    for name in fights:
        if name.isupper():
            won = 100 * standing[name] / reached[name] if reached[name] else 0
            print(f"  {name}: reached by {100 * reached[name] / tries:.0f}%, won by {won:.0f}% of those")
    print("  still standing after each fight: " + ", ".join(f"{100 * standing[n] / tries:.0f}" for n in fights))
    overs = sum((reached[n] - standing[n]) / standing[n] for n in fights if standing[n])
    last = fights[-1]
    print(f"  the whole campaign without one loss: {100 * standing[last] / tries:.0f}%; "
          f"Game Overs in a playthrough that retries until it wins: {overs:.2f} on average")
    total = 0.0
    parts = []
    for label, prefix in STRETCHES:
        names = [n for n in fights if n.startswith(prefix)]
        seconds = sum(statistics.mean(lengths[n]) for n in names if lengths.get(n))
        total += seconds
        parts.append(f"{label} {seconds / 60:.1f} min" + (f" ({seconds / len(names):.0f} s a fight)" if len(names) > 1 else ""))
    print(f"  time in battle, every fight won once: {total / 60:.0f} min -- " + ", ".join(parts))
    for name in BOSSES:
        levels = seen[name]
        if not levels:
            continue
        want = PLAN_LEVEL[name]
        both = sum(1 for pair_levels in levels if min(pair_levels) >= want)
        apart = sum(1 for pair_levels in levels if pair_levels[0] != pair_levels[1])
        low = min(min(pair_levels) for pair_levels in levels)
        high = max(max(pair_levels) for pair_levels in levels)
        print(f"  level by the XP counted, on reaching {name}: both at {want} or over in {100 * both / len(levels):.0f}% "
              f"(lowest {low}, highest {high}); the two a level apart in {100 * apart / len(levels):.0f}%")
    end = marks.get("the end")
    if end and ledgers:
        print(f"  left at the end: {statistics.mean(b['left'] for b in ledgers):.0f} gil")
    for name in ("before the Stormroc", "before Eisenhild"):
        snap = marks.get(name)
        if snap:
            bag = ", ".join(f"{statistics.mean(v):.1f} {k}" for k, v in snap["bag"].items() if k != "Tent")
            print(f"  {name}: {statistics.mean(snap['gil']):.0f} gil spare, {bag}; "
                  f"HP {100 * statistics.mean(snap['hp']):.0f}%, MP {100 * statistics.mean(snap['mp']):.0f}%")
    sys.stdout.flush()


def settings(tries):
    """The Stormroc alone, as section 5 has her and with the tail change, in both battle settings."""
    table, items = data.status_table(), data.item_moves()
    print()
    print(f"== The Stormroc alone: section 5's party (level 24, the Ice Lance, rested), careful  [{tries} tries]")
    for label, tail in (("as section 5 has her (tail one time in three)", False),
                        ("THE TAIL CHANGE (tail one time in two)", True)):
        scene, formation, retune = stormroc(tail)
        foes = data.formation(scene, formation, retune=retune)
        for mode, words in (("together", "commands together"), ("queue", "one at a time")):
            for bag_name, bag in (("the starting bag", s4.BAG), ("a full bag", s5.RICHER)):
                sc = sim.Scenario(party=s4.pair(24, freya={"weapon": "IceLance"}), enemies=foes, statuses=table,
                                  item_moves=items, bag=dict(bag), timing=Timing(mode=mode), label=label)
                got = sim.simulate(sc, sim.careful(), n=tries, seed=7)
                turns = statistics.mean(statistics.mean(v) for v in got.turns.values())
                print(f"  {label:46s} {words:17s} {bag_name:16s}: won {100 * got.wins / got.n:4.0f}%  "
                      f"{statistics.median(got.seconds):4.0f}s  {turns:4.1f} turns each, "
                      f"{sum(got.fell.values()) / got.n:.2f} falls", flush=True)


def main(tries, wanted):
    print(f"the players between careful and careless, as changes to the careful one: {BETWEEN}")
    print(f"the tail change, over section 5's Stormroc: {TAIL}")
    for key in CHECKS:
        if not wanted or key in wanted:
            check(key, tries)
    if not wanted or "settings" in wanted:
        settings(tries)


if __name__ == "__main__":
    args = sys.argv[1:]
    main(int(args[0]) if args and args[0].isdigit() else 200, [a for a in args if not a.isdigit()])
