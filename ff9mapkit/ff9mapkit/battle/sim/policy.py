"""Who is holding the controller: the rules a simulated player follows on each turn.

A policy is not a person. It is a fixed, readable rule set, so a number it produces means "a player who plays
THIS way": two are built in.

- :func:`careful` -- revives a fallen ally at once, heals whoever drops below half, puts Regen up in a fight long
  enough to earn it, breaks an enemy's defence or strength when that pays, and otherwise uses whichever attack
  does the most damage for the time it takes.
- :func:`careless` -- attacks, and nothing else.

Both top up from the bag between fights (:func:`rest_between`), because even a careless player does that.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from . import rules
from .rules import Move


@dataclass
class Policy:
    name: str = "careful"
    heal_below: float = 0.5           # heal an ally under this share of maximum HP (0 = never heal in battle)
    revive: bool = True
    regen_over: int = 2500            # put Regen up when the enemies still have this much HP between them
    allowed: tuple = ()               # offensive move names the player may use; empty = any
    mp_edge: float = 1.25             # an MP move must beat the best free one by this much to be worth it
    cure: bool = True                 # take a bad status off an ally with an item from the bag
    breaks: bool = True               # use Armour / Power / Mental / Magic Break when it pays (see _break)
    break_gain: float = 0.10          # ... which means: the enemy's expected damage falls by this share or more
    field_heal_below: float = 0.7     # between fights: top up anyone under this share
    samples: int = 6                  # dice thrown to estimate a move's damage

    # ---------------------------------------------------------------------------------- in battle
    def choose(self, fight, me):
        bag = fight.bag
        pending = fight.queue + fight.playing
        allies = fight.allies_of(me, include_fallen=True)

        if self.revive and bag.count("Phoenix Down") and "Phoenix Down" in fight.item_moves:
            for ally in allies:
                if not ally.alive and not any(c.move.script == 72 and ally in c.targets for c in pending):
                    return fight.item_moves["Phoenix Down"], [ally]

        if self.heal_below > 0:
            hurt = [a for a in allies if a.alive and a.state != "air" and a.hp < a.max_hp * self.heal_below
                    and not any(c.move.script == 69 and a in c.targets for c in pending)]
            if hurt:
                target = min(hurt, key=lambda a: a.hp / a.max_hp)
                item = self._potion_for(fight, me, target)
                if item:
                    return fight.item_moves[item], [target]

        if self.cure:
            for ally in allies:
                if not ally.alive or ally.state == "air":
                    continue
                item = self._cure_for(fight.bag, fight.item_moves, ally)
                if item and not any(c.move.script == 73 and ally in c.targets for c in pending):
                    return fight.item_moves[item], [ally]

        regen = next((m for m in me.moves if "Regen" in m.statuses and m.target == "all_allies"), None)
        if regen and me.mp >= regen.mp and self.regen_over and \
                sum(e.hp for e in fight.enemies if e.alive) >= self.regen_over and \
                any(a.alive and "Regen" not in a.statuses for a in allies) and \
                not any(c.move is regen for c in pending):
            return regen, []

        if self.breaks:
            broken = self._break(fight, me, pending)
            if broken:
                return broken

        return self._attack(fight, me, reserve=regen.mp if regen else 0)

    @staticmethod
    def _cure_for(bag, item_moves, ally):
        """The bag item that takes a bad status off this ally, or None. The plainest one that does is used first
        (Eye Drops before a Remedy)."""
        fits = [(len(move.statuses), name) for name, move in item_moves.items()
                if move.script == 73 and bag.count(name) and any(s in ally.statuses for s in move.statuses)]
        return min(fits)[1] if fits else None

    # ---------------------------------------------------------------------------------- the Breaks
    def _break(self, fight, me, pending):
        """Use a Break (Armour, Power, Mental, Magic) when it pays.

        A Break deals nothing, so it is weighed by what the enemy will deal before it falls: its damage rate
        times the time it has left at the party's present damage rate. Breaking its defence shortens that
        time; breaking its strength or magic lowers the rate. The turn the Break costs is counted, and so is
        its chance to miss. It is used when the enemy's expected damage falls by ``break_gain`` or more, and
        never twice on one enemy.
        """
        if not any(m.script in rules.BREAKS for m in me.moves):
            return None                                 # (before any dice: a party with no Break plays as before)
        dice = random.Random(fight.rng.getrandbits(32))
        fill = me.max_at / (fight._coef(me) * 4)
        best, best_gain = None, self.break_gain
        for move in me.moves:
            change = rules.BREAKS.get(move.script)
            if change is None or move.mp > me.mp:
                continue
            stat, broken = change
            cost = fill + fight.timing.of(me, move)[0]              # the ticks this turn takes
            for foe in fight.targetable(fight.foes_of(me)):
                if (id(foe), stat) in fight.broken or \
                        any(c.move.script == move.script and foe in c.targets for c in pending):
                    continue
                landed = sum(bool(rules.perform(me, foe, move, dice).stat_change) for _ in range(12)) / 12
                if not landed:
                    continue
                allies = [a for a in fight.allies_of(me) if a.alive]
                rate, threat = self._rate(fight, allies, foe, dice), self._threat(fight, foe, dice)
                mine = self._rate(fight, [me], foe, dice)
                before = getattr(foe, stat)
                setattr(foe, stat, broken(before))
                try:
                    rate_broken, threat_broken = self._rate(fight, allies, foe, dice), self._threat(fight, foe, dice)
                finally:
                    setattr(foe, stat, before)
                if rate <= 0 or rate_broken <= 0 or threat <= 0:
                    continue
                unbroken = threat * foe.hp / rate                    # what it deals if nobody breaks it
                left = max(0.0, foe.hp - (rate - mine) * cost)       # its HP after the turn the Break took
                with_break = threat * cost + landed * threat_broken * left / rate_broken \
                    + (1 - landed) * threat * left / rate
                gain = 1 - with_break / unbroken
                if gain >= best_gain:
                    best, best_gain = (move, [foe]), gain
        return best

    def _rate(self, fight, attackers, foe, dice) -> float:
        """HP a tick these attackers take off this foe, each with its best affordable attack."""
        total = 0.0
        for who in attackers:
            fill = who.max_at / (fight._coef(who) * 4)
            best = 0.0
            for move in who.moves:
                if move.mp > who.mp:
                    continue
                if move.name == "Jump":
                    dealt = self._expect(who, [foe], Move("Jump landing", 48, physical=True), dice)
                    air = fight.table.duration_units("Jump", who.spirit) / max(1, fight._coef(who))
                    ticks = fill + fight.timing.jump + air + fight.timing.landing
                elif move.target in ("one_foe", "all_foes") and rules.is_ported(move.script):
                    dealt = self._expect(who, [foe], move, dice)
                    ticks = fill + fight.timing.of(who, move)[0]
                else:
                    continue
                best = max(best, dealt / ticks)
            total += best
        return total

    def _threat(self, fight, foe, dice) -> float:
        """HP a tick this enemy takes off the party, by the odds of each of its attacks."""
        party = [p for p in fight.party if p.alive and not p.removed]
        weight = sum(m.weight for m in foe.deck())
        if not party or not weight:
            return 0.0
        dealt = ticks = 0.0
        for move in foe.deck():
            share = move.weight / weight
            ticks += share * fight.timing.of(foe, move)[0]
            if move.target == "all_foes":
                dealt += share * self._expect(foe, party, move, dice)
            elif move.target == "one_foe":
                dealt += share * sum(self._expect(foe, [p], move, dice) for p in party) / len(party)
        return dealt / (foe.max_at / (fight._coef(foe) * 4) + ticks)

    def _potion_for(self, fight, me, target):
        """The smallest potion that fills most of the gap; the bigger one when the small one is gone."""
        gap = target.max_hp - target.hp
        double = 2 if "Chemist" in me.sa else 1
        have = [n for n in ("Potion", "Hi-Potion") if fight.bag.count(n) and n in fight.item_moves]
        if not have:
            return None
        for name in have:
            if fight.item_moves[name].power * 15 * double >= gap * 0.6:
                return name
        return have[-1]

    def _attack(self, fight, me, *, reserve=0):
        foes = fight.targetable(fight.foes_of(me))
        if not foes:
            return None
        target = min(foes, key=lambda e: e.hp)
        dice = random.Random(fight.rng.getrandbits(32))
        fill = me.max_at / (fight._coef(me) * 4)
        best, best_value, best_free = None, -1.0, 0.0
        options = []
        for move in me.moves:
            if move.target not in ("one_foe", "all_foes") and move.name != "Jump":
                continue
            if self.allowed and move.name not in self.allowed:
                continue
            if move.mp > me.mp or (move.mp and me.mp - move.mp < reserve):
                continue
            if move.name == "Jump":
                landing = Move("Jump landing", 48, physical=True)
                dealt = self._expect(me, [target], landing, dice)
                air = fight.table.duration_units("Jump", me.spirit) / max(1, fight._coef(me))
                ticks = fill + fight.timing.jump + air + fight.timing.landing
            else:
                if not rules.is_ported(move.script):
                    continue
                hit = foes if move.target == "all_foes" else [target]
                dealt = self._expect(me, hit, move, dice)
                ticks = fill + fight.timing.of(me, move)[0]
            options.append((move, dealt / ticks))
        for move, value in options:
            if not move.mp:
                best_free = max(best_free, value)
        for move, value in options:
            worth = value if not move.mp else (value if value >= best_free * self.mp_edge else -1.0)
            if worth > best_value:
                best, best_value = move, worth
        if best is None:
            return None
        return best, ([] if best.target == "all_foes" or best.name == "Jump" else [target])

    def _expect(self, me, targets, move, dice) -> float:
        total = 0.0
        for _ in range(self.samples):
            for t in targets:
                out = rules.perform(me, t, move, dice, n_targets=len(targets))
                if not (out.miss or out.guard or out.heals or out.unmodeled):
                    total += min(out.hp_damage, t.hp)
        return total / self.samples

    # ---------------------------------------------------------------------------------- between fights
    def rest_between(self, party, bag, item_moves) -> dict:
        """Out of battle: revive, then top up from the bag. Returns the items spent.

        In the menu a potion restores its power x 10 (``FieldCalculator``), two thirds of what it does in battle,
        and Chemist does not apply.
        """
        spent: dict = {}

        def use(name):
            bag.take(name)
            spent[name] = spent.get(name, 0) + 1

        for p in party:
            if not p.alive and not p.removed and bag.count("Phoenix Down"):
                use("Phoenix Down")
                p.statuses.pop("Death", None)
                p.hp = 1
        for p in party:                                         # a status a battle leaves behind: cured in the menu
            while p.alive:
                name = self._cure_for(bag, item_moves, p)
                if name is None:
                    break
                use(name)
                for status in item_moves[name].statuses:
                    p.statuses.pop(status, None)
        for p in party:
            p.removed = False if p.alive else p.removed
            while p.alive and p.hp < p.max_hp * self.field_heal_below:
                gap = p.max_hp - p.hp
                name = next((n for n in ("Potion", "Hi-Potion")
                             if bag.count(n) and n in item_moves and item_moves[n].power * 10 >= gap * 0.6), None)
                if name is None:
                    name = next((n for n in ("Hi-Potion", "Potion") if bag.count(n) and n in item_moves), None)
                if name is None:
                    break
                use(name)
                p.hp = min(p.max_hp, p.hp + item_moves[name].power * 10)
        return spent


def careful(**overrides) -> Policy:
    return Policy(name="careful", **overrides)


def careless(**overrides) -> Policy:
    """Attacks and nothing else: no healing, no reviving, no Regen, no skills."""
    settings = dict(name="careless", heal_below=0.0, revive=False, regen_over=0, allowed=("Attack",),
                    field_heal_below=0.5, breaks=False, cure=False)
    settings.update(overrides)
    return Policy(**settings)


BUILT_IN = {"careful": careful, "careless": careless}
