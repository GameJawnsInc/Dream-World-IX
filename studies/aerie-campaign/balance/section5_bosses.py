"""Section 5, the set fights: the Stormroc, the hunters' landing and Commander Eisenhild, fought.

    py studies/aerie-campaign/balance/section5_bosses.py [tries] [fight ...] > .../evidence/section5-bosses.txt

Each fight names the stock battle it is a copy of, the proposed numbers, and the parties it is fought by: the one
it is tuned for, one less prepared and one more. For each, with a careful and a careless player: how often they
win, how long it takes, the turns each character gets, how often a character falls, and what it uses.

The targets (BALANCE.md section 1): a careful player wins about 8 tries in 10, in 10 to 14 turns each, and one
character usually falls once; a careless player loses more than 8 in 10.
"""
from __future__ import annotations

import copy
import pathlib
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "ff9mapkit"))

import section4_zones as s4                             # noqa: E402  (the party, the bag, the scouts' numbers)
from ff9mapkit.battle import sim                       # noqa: E402
from ff9mapkit.battle.sim import data                  # noqa: E402
from ff9mapkit.battle.sim.report import _caveats       # noqa: E402

BAG = s4.BAG                                           # the agreed starting bag: what a boss is met with at least
RICHER = dict(BAG, **{"Hi-Potion": 8, "Phoenix Down": 5})     # 4 Hi-Potions and 2 Phoenix Downs more (1,100 gil)


def half_mp(party):
    """The same party arriving on half its MP: a Tent at the save point, not a full rest."""
    def make():
        members = party()
        for m in members:
            m.mp = m.max_mp // 2
        return members
    return make


# ---------------------------------------------------------------------------------------- the proposal
# An attack is named by its index in its stock battle. HP is the HP the fight is won at: the commander's stock
# battle ends itself when 10,000 HP are left, so in the game her number is this plus 10,000.
#
# The Stormroc below is as section 5 measured her, kept so that its evidence file can be made again. Two later
# sections changed her, both agreed: she pays 3,000 gil (section 6: ``section6_economy.PURSES``) and she uses
# her tail one time in two (section 7: ``section7_whole.TAIL``).
STORMROC = ("FR_R005", 0, {"Griffin": {
    "level": 24, "max_hp": 8500, "speed": 24, "strength": 13, "magic": 13, "exp": 5500, "gil": 1500,
    "attacks": {0: {"power": 32}, 1: {"power": 32}, 2: {"power": 42}},              # Tail, Aero, Aera
    "phases": [{"hp_share": 0.5, "attacks": {0: 1, 2: 2}}],                          # under half: Aero becomes Aera
    "reactions": [{"attack": 3, "hp_share": 0.125, "mp": 14, "once": True, "at": "self"}]}})   # White Wind, once

LANDING = (s4.ENEMIES["scout"][0], 2, {"Soldier": dict(copy.deepcopy(s4.ENEMIES["scout"][1]["Soldier"]),
                                                       exp=1250, gil=375)})         # four hunters

# As section 5 was agreed: 15,000 HP to take off. Since the Regen check (BALANCE.md, section 7) the agreed
# number is 14,000; section7_as_agreed.py applies it, and this stays so section 5's evidence can be re-run.
EISENHILD = ("AC_E077", 0, {"Beatrix": {
    "level": 26, "max_hp": 15000, "speed": 30, "strength": 13, "magic": 13, "mag_def": 12, "exp": 0, "gil": 0,
    "attacks": {0: {"power": 28}, 3: {"power": 34}, 6: {"power": 52}},              # Attack, Thunder Slash, Shock
    "reactions": [{"attack": 1, "hp_share": 0.5, "mp": 10, "once": True, "at": "self"}]}})     # Cura, once

FIGHTS = {
    "stormroc": {
        "title": "The Stormroc (31720), on the Roost: level 24",
        "fight": STORMROC,
        "parties": [("the start as agreed", lambda: s4.pair(24)),
                    ("with the Ice Lance  <- tuned for this", lambda: s4.pair(24, freya={"weapon": "IceLance"})),
                    ("Ice Lance, Bird Killer on both", lambda: s4.pair(
                        24, freya={"weapon": "IceLance"}, freya_on=("Bird Killer",),
                        steiner_on=("Cover", "Bird Killer")))],
        "tuned": 1,
    },
    "landing": {
        "title": "The hunters' landing, on the Drill Yard: level 24, four hunters",
        "fight": LANDING,
        "parties": [("still the starting gear", lambda: s4.pair(24)),
                    ("one step up  <- tuned for this", lambda: s4.one_step_up(24))],
        "tuned": 1,
    },
    "eisenhild": {
        "title": "Commander Eisenhild (31721), at the Shrine: level 26",
        "fight": EISENHILD,
        "parties": [("still the starting gear", lambda: s4.pair(26)),
                    ("one step up  <- tuned for this", lambda: s4.one_step_up(26)),
                    ("one step up, Mythril Gloves, Man Eater", lambda: s4.one_step_up(
                        26, freya={"wrist": "MythrilGloves"}, steiner={"wrist": "MythrilGloves"},
                        freya_on=("Man Eater",), steiner_on=("Cover", "Man Eater")))],
        "tuned": 1,
    },
}


def row(label, party, foes, table, items, bag, tries, notes):
    cells = []
    for policy in (sim.careful(), sim.careless()):
        s = sim.simulate(s4.scenario(party(), foes, table, items, bag, label), policy, n=tries, seed=7)
        for kind in notes:
            notes[kind] |= getattr(s, kind)
        turns = statistics.mean(statistics.mean(v) for v in s.turns.values())
        falls = sum(s.fell.values()) / s.n
        used = ", ".join(f"{s.items.get(k, 0) / s.n:.1f} {k}" for k in ("Hi-Potion", "Potion", "Phoenix Down"))
        members = party()
        one = statistics.mean(m.max_hp for m in members)
        hit = 100 * sum(statistics.mean(s.hurt[m.name]) * m.max_hp for m in members) / one
        cells.append(f"{100 * s.wins / s.n:4.0f}% {statistics.median(s.seconds):4.0f}s {turns:4.1f} turns, "
                     f"{falls:.2f} falls, hit for {hit:4.0f}%, used {used}, {sum(s.mp.values()) / s.n:3.0f} MP"
                     + (f", {s.timeouts} never ended" if s.timeouts else ""))
    print(f"  {label:44.44s} | {cells[0]}", flush=True)
    print(f"  {'':44s} | careless: {cells[1]}", flush=True)


def main(tries, wanted):
    table, items = data.status_table(), data.item_moves()
    notes = {"guessed": set(), "held_back": set(), "unmodeled": set(), "simplified": set()}
    print(f"{tries} tries each; commands play together; the bag is the starting one unless a row says otherwise: {BAG}")
    print("each row: won, length, turns each character gets, how many times a character falls in a fight,")
    print("the HP the pair is hit for as a share of ONE character's maximum, what is used, MP spent")
    for key, spec in FIGHTS.items():
        if wanted and key not in wanted:
            continue
        scene, formation, retune = spec["fight"]
        foes = data.formation(scene, formation, retune=retune)
        print(f"\n== {spec['title']}")
        f = foes[0]
        print(f"  {len(foes)} x {f.name.rstrip(' ABCD')}: level {f.level}, HP {f.max_hp}, MP {f.max_mp}, speed {f.speed}, "
              f"strength {f.strength}, magic {f.magic}, defence {f.phys_def}, magic defence {f.mag_def}; "
              + ", ".join(f"{m.name} {m.power}" + (f" x{m.weight:g}" if m.weight != 1 else "") for m in f.moves))
        for phase in f.phases:
            print(f"  under {phase['hp_below']} HP: " + ", ".join(f"{m.name} {m.power} x{m.weight:g}"
                                                                 for m in phase["moves"]))
        for r in f.reactions:
            print(f"  when hit under {r['hp_below']} HP: {r['move'].name}" + (", once" if r["once"] else ""))
        for m in spec["parties"][spec["tuned"]][1]():
            print(f"  {m.name}: HP {m.max_hp}, MP {m.max_mp}, weapon {m.weapon_power}, defence {m.phys_def}, "
                  f"magic defence {m.mag_def}")
        for label, party in spec["parties"]:
            row(label, party, foes, table, items, BAG, tries, notes)
        label, party = spec["parties"][spec["tuned"]]
        row("the tuned party, a richer bag (+4 Hi-P, +2 PD)", party, foes, table, items, RICHER, tries, notes)
        row("the tuned party, arriving on half MP", half_mp(party), foes, table, items, BAG, tries, notes)
    print()
    print("What the simulator guessed or left out in these fights (every row carries it):")
    found = _caveats(notes["guessed"], notes["held_back"], notes["unmodeled"], notes["simplified"])
    for line in found or ["  nothing"]:
        print(line)


if __name__ == "__main__":
    args = sys.argv[1:]
    main(int(args[0]) if args and args[0].isdigit() else 300, [a for a in args if not a.isdigit()])
