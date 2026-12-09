"""Play a fight, or a run of fights, many times and say what usually happens.

One simulated fight is one roll of the dice; a balance number is what a thousand of them agree on. A
:class:`Scenario` holds everything a fight needs; :func:`simulate` plays it ``n`` times from fresh copies and
returns a :class:`Summary`; :func:`run_path` plays several scenarios in a row with one party and one bag, the way
a walk between two save points goes.
"""
from __future__ import annotations

import copy
import random
import statistics
from dataclasses import dataclass, field

from .fight import Bag, Fight, StatusTable, Timing, TPS
from .policy import Policy


@dataclass
class Scenario:
    """One battle to be fought: who, against what, with which bag, by whose rules."""
    party: list                                   # Fighter templates (copied for every try)
    enemies: object                               # a list of Fighter templates, or ``f(rng) -> list`` to pick a formation
    statuses: StatusTable
    item_moves: dict = field(default_factory=dict)
    bag: dict = field(default_factory=dict)       # item name -> count
    timing: Timing = field(default_factory=Timing)
    label: str = ""
    back_attack: bool = False
    preemptive: bool = False

    def foes(self, rng):
        return copy.deepcopy(self.enemies(rng) if callable(self.enemies) else self.enemies)


def _pct(values, q):
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


@dataclass
class Summary:
    label: str
    policy: str
    n: int = 0
    wins: int = 0
    timeouts: int = 0
    seconds: list = field(default_factory=list)
    turns: dict = field(default_factory=dict)          # fighter -> [turns per fight]
    hurt: dict = field(default_factory=dict)           # player -> [HP lost / max HP per fight]
    fell: dict = field(default_factory=dict)           # player -> fights in which they fell
    items: dict = field(default_factory=dict)          # item -> total used
    mp: dict = field(default_factory=dict)             # player -> total MP spent
    hp_left: dict = field(default_factory=dict)        # player -> [HP share at the end of a won fight]
    exp: int = 0
    gil: int = 0
    unmodeled: set = field(default_factory=set)
    guessed: set = field(default_factory=set)          # enemies whose attack odds were not read from a script
    held_back: set = field(default_factory=set)        # attacks an enemy's script keeps for a condition (not used)
    simplified: set = field(default_factory=set)       # answers to being hit whose script has unread conditions

    @property
    def win_rate(self) -> float:
        return self.wins / self.n if self.n else 0.0

    def text(self) -> str:
        if not self.n:
            return f"{self.label}: no fights run"
        lines = [f"{self.label}  [{self.policy} player, {self.n} tries]",
                 f"  won {self.win_rate:.0%}" + (f"   ({self.timeouts} never ended)" if self.timeouts else ""),
                 f"  length  median {statistics.median(self.seconds):.0f} s"
                 f"   (1 in 10 under {_pct(self.seconds, 0.1):.0f} s, 1 in 10 over {_pct(self.seconds, 0.9):.0f} s)"]
        for name, values in self.hurt.items():
            turns = self.turns.get(name, [])
            left = self.hp_left.get(name, [])
            lines.append(
                f"  {name:8s} takes {statistics.mean(values):.0%} of max HP a fight (1 in 10: {_pct(values, 0.9):.0%})"
                f" | falls in {self.fell.get(name, 0) / self.n:.0%} of fights"
                f" | {statistics.mean(turns) if turns else 0:.1f} turns"
                f" | ends a won fight at {statistics.mean(left) if left else 0:.0%} HP"
                f" | {self.mp.get(name, 0) / self.n:.0f} MP")
        if self.items:
            lines.append("  items a fight: " + ", ".join(f"{k} {v / self.n:.2f}" for k, v in sorted(self.items.items())))
        if self.wins:
            lines.append(f"  a win gives {self.exp / self.wins:.0f} XP between the party, {self.gil / self.wins:.0f} gil")
        lines += _caveats(self.guessed, self.held_back, self.unmodeled, self.simplified)
        return "\n".join(lines)


def _caveats(guessed, held_back, unmodeled, simplified=()) -> list:
    """The things a reader must know before trusting a number: said every time, never dropped."""
    lines = []
    if guessed:
        lines.append("  GUESSED (equal odds; the enemy's script was not understood): " + ", ".join(sorted(guessed)))
    if held_back:
        lines.append("  NEVER USED HERE (the script keeps them for a condition): " + "; ".join(sorted(held_back)))
    if simplified:
        lines.append("  SIMPLIFIED (an answer to being hit, used more freely here than in the game): "
                     + "; ".join(sorted(simplified)))
    if unmodeled:
        lines.append("  NOT SIMULATED (had no effect): " + "; ".join(sorted(unmodeled)))
    return lines


def _record(summary, result, party, enemies):
    summary.n += 1
    summary.wins += result.won
    summary.timeouts += result.timed_out
    summary.seconds.append(result.ticks / TPS)
    for p in party:
        summary.hurt.setdefault(p.name, []).append(result.damage_taken.get(p.name, 0) / p.max_hp)
        summary.turns.setdefault(p.name, []).append(result.turns.get(p.name, 0))
        if result.knockouts.get(p.name):
            summary.fell[p.name] = summary.fell.get(p.name, 0) + 1
        if result.won:
            summary.hp_left.setdefault(p.name, []).append(p.hp / p.max_hp)
    for k, v in result.items_used.items():
        summary.items[k] = summary.items.get(k, 0) + v
    for k, v in result.mp_spent.items():
        summary.mp[k] = summary.mp.get(k, 0) + v
    if result.won:
        summary.exp += result.exp
        summary.gil += result.gil
    summary.unmodeled |= result.unmodeled
    summary.guessed |= {e.name.rstrip(" ABCD") for e in enemies if not e.deck_known}
    summary.held_back |= {f"{e.name.rstrip(' ABCD')}: {m}" for e in enemies for m in e.unused}
    summary.simplified |= {f"{e.name.rstrip(' ABCD')}: {m}" for e in enemies for m in e.simplified}


def simulate(scenario: Scenario, policy: Policy, *, n: int = 1000, seed: int = 0) -> Summary:
    """Fight ``scenario`` ``n`` times from full health and a fresh bag."""
    summary = Summary(scenario.label, policy.name)
    for i in range(n):
        rng = random.Random(f"{seed}:{i}")
        party, enemies = copy.deepcopy(scenario.party), scenario.foes(rng)
        fight = Fight(party, enemies, policy=policy, statuses=scenario.statuses, bag=Bag(dict(scenario.bag)),
                      timing=scenario.timing, rng=rng, item_moves=scenario.item_moves,
                      back_attack=scenario.back_attack, preemptive=scenario.preemptive)
        _record(summary, fight.run(), party, enemies)
    return summary


@dataclass
class PathSummary:
    """A run of fights with one party and one bag."""
    label: str
    policy: str
    n: int
    reached: list                       # how many tries were still alive after fight k
    bag_left: dict                      # item -> [count left at the end, for tries that finished]
    hp_left: dict                       # player -> [HP share on arrival, for tries that finished]
    mp_left: dict
    steps: list                         # the per-fight Summary objects
    exp: list                           # XP earned by a try that finished

    def text(self) -> str:
        lines = [f"{self.label}  [{self.policy} player, {self.n} tries, {len(self.steps)} fights in a row]"]
        for k, (step, alive) in enumerate(zip(self.steps, self.reached), 1):
            lines.append(f"  after fight {k} ({step.label}): {alive / self.n:.0%} still standing")
        done = self.reached[-1] if self.reached else 0
        if done:
            lines.append("  those who arrive have: " + ", ".join(
                f"{k} {statistics.mean(v):.1f}" for k, v in sorted(self.bag_left.items())))
            lines.append("  and stand at: " + ", ".join(
                f"{k} {statistics.mean(v):.0%} HP, {statistics.mean(self.mp_left[k]):.0%} MP"
                for k, v in self.hp_left.items()))
            lines.append(f"  XP earned on the way: {statistics.mean(self.exp):.0f} between the party")
        lines += _caveats(set().union(*(s.guessed for s in self.steps)),
                          set().union(*(s.held_back for s in self.steps)),
                          set().union(*(s.unmodeled for s in self.steps)),
                          set().union(*(s.simplified for s in self.steps)))
        return "\n".join(lines)


def run_path(scenarios: list, policy: Policy, *, n: int = 500, seed: int = 0, label: str = "") -> PathSummary:
    """Fight ``scenarios`` in order, carrying HP, MP, trance and the bag from one to the next. The party and bag
    come from the FIRST scenario; between fights the player tops up from the bag (``Policy.rest_between``)."""
    first = scenarios[0]
    steps = [Summary(s.label, policy.name) for s in scenarios]
    reached = [0] * len(scenarios)
    bag_left, hp_left, mp_left, exp = {}, {}, {}, []
    for i in range(n):
        rng = random.Random(f"{seed}:{i}")
        party, bag, earned, alive = copy.deepcopy(first.party), Bag(dict(first.bag)), 0, True
        for k, sc in enumerate(scenarios):
            enemies = sc.foes(rng)
            fight = Fight(party, enemies, policy=policy, statuses=sc.statuses, bag=bag, timing=sc.timing, rng=rng,
                          item_moves=sc.item_moves, back_attack=sc.back_attack, preemptive=sc.preemptive)
            result = fight.run()
            _record(steps[k], result, party, enemies)
            if not result.won:
                alive = False
                break
            reached[k] += 1
            earned += result.exp
            policy.rest_between(party, bag, sc.item_moves)
        if alive:
            exp.append(earned)
            for name in first.bag:
                bag_left.setdefault(name, []).append(bag.count(name))
            for p in party:
                hp_left.setdefault(p.name, []).append(p.hp / p.max_hp if p.alive else 0.0)
                mp_left.setdefault(p.name, []).append(p.mp / p.max_mp if p.max_mp else 0.0)
    return PathSummary(label or " then ".join(s.label for s in scenarios), policy.name, n, reached, bag_left,
                       hp_left, mp_left, steps, exp)
