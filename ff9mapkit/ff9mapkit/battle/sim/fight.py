"""One fight, played tick by tick the way the engine runs it -- no game data, no file access.

The clock is the engine's: 15 battle ticks a second. Each fighter's turn gauge fills by ``at_coef * 4`` a tick up to
``(60 - speed) * 160`` (``btl_para.GetMaxATB``, ``HonoluluBattleMain.ProcessActiveTime``); a full gauge lets the
fighter choose a command, which then waits its turn in the command queue (one command plays at a time in the stock
mode), plays for its animation's length, lands, and only then resets the gauge (``btl_cmd.FinishCommand``).
Status timers count down by the holder's own ``at_coef`` a tick (``btl_stat``), with the install's own duration and
tick formulas.

WHAT IS EXACT AND WHAT IS NOT. The damage arithmetic (``rules.py``), the gauge, and the status timers are ports of
the engine. Three things are estimates until measured in the game, and each is a named parameter:

- **how long a command's animation takes** (``Timing``) -- it sets how many turns fit in a minute;
- **which attack an enemy picks** -- read from the stock script's "deck" of attack slots when the script uses that
  common template, a plain equal chance otherwise (``Fighter.deck_known`` says which);
- **what the player does** -- a ``Policy``, not a person.

Anything a fight meets that has no port (a script, a status) is recorded in ``Result.unmodeled`` and has NO effect.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from . import rules
from .rules import Move, Outcome

TPS = 15                      # battle ticks per second (BattleTPS)

# statuses that stop the holder's gauge (BattleStatusConst.StopAtb) / stop it acting when full (PreventATBConfirm)
STOP_ATB = frozenset({"Petrify", "Death", "Stop", "Jump"})
NO_CONFIRM = frozenset({"Venom", "Sleep", "Freeze"})
# a party with everyone under one of these has lost (Death + BattleStatusConst.BattleEnd)
OUT = frozenset({"Death", "Petrify", "Venom", "Stop"})
POSITIVE = frozenset({"AutoLife", "Trance", "Defend", "Regen", "Haste", "Float", "Shell", "Protect", "Vanish",
                      "Reflect"})
NEGATIVE = frozenset({"Petrify", "Venom", "Virus", "Silence", "Blind", "Trouble", "Zombie", "Death", "Confuse",
                      "Stop", "Poison", "Sleep", "Slow", "Heat", "Freeze", "Doom", "Mini", "GradualPetrify"})
# statuses whose effect the fight loop carries out. Any other status that lands is recorded as unmodeled.
# the statuses a battle leaves on a character afterwards (BattleStatusConst.OutOfBattle): they are still there in
# the next fight unless an item took them off in between
LASTING = frozenset({"Petrify", "Venom", "Virus", "Silence", "Blind", "Trouble", "Zombie"})

MODELED = frozenset({"Regen", "Poison", "Venom", "Sleep", "Slow", "Haste", "Protect", "Shell", "Blind", "Defend",
                     "Mini", "Berserk", "Trance", "Jump", "Death", "Petrify", "Stop", "Float", "Vanish"})
# what a support ability makes its holder immune to (AbilityFeatures.txt)
SA_IMMUNE = {"Antibody": ("Poison", "Venom"), "Insomniac": ("Sleep",), "Bright Eyes": ("Blind",),
             "Clear Headed": ("Confuse",), "Jelly": ("Petrify", "GradualPetrify"), "Locomotion": ("Stop",),
             "Loudmouth": ("Silence",), "Body Temp": ("Heat", "Freeze")}


# How long an enemy's named attack holds the stage, (whole, blow lands), in battle ticks: measured in recorded
# fights in the running game, 2026-12-09. A spell's length is its effect's, so the name carries across enemies.
MEASURED = {"Blizzara": (83, 57), "Fira": (111, 81), "Aero": (139, 110), "Aera": (170, 134),
            "Tail": (63, 33), "Slash": (41, 20), "Claws": (64, 28)}
# The party's own skills, timed the same way in the running game on 2026-12-09 (bench/regen_check.py: three casts
# of Reis's Wind, three Lancers, two Armour Breaks, one Minus Strike): (whole length, when it lands). Armour
# Break's landing cannot be seen on a recording (it changes a defence, not HP), so its 100 is an estimate. A
# skill that is not here still runs on ``Timing.skill``.
MEASURED_SKILLS = {"Reis's Wind": (133, 107), "Lancer": (62, 43), "Armour Break": (147, 100), "Minus Strike": (60, 35)}


@dataclass
class Timing:
    """How long things take, in battle ticks (15 a second), and how commands share the stage.

    Each kind of action has two numbers: its whole length (command starts -> the fighter's gauge restarts) and
    when in it the blow lands. MEASURED where marked, in the running game on 2026-12-09 (recorded fights of
    Freya and Steiner against a Griffin, a Zuu and Alexandrian soldiers: ``studies/aerie-campaign/balance``);
    the rest are still estimates. An attack's own length varies with its animation, so a ``Move`` can carry
    its own (``ticks`` / ``hit_ticks``), and ``by_char`` holds a character's own swing.

    ``mode`` is the Memoria ``[Battle] Speed`` setting: ``"queue"`` = one command plays at a time (the stock
    default, Speed 0); ``"together"`` = commands play at once (Speed 5: the mode the measurements were taken
    in). ``at_coef`` is the game's battle-speed setting (8 slow, 10 normal, 14 fast).
    """
    think: int = 8                # a player choosing a command with the gauge full (about half a second): estimate
    attack: int = 40              # a weapon swing, there and back: measured 35 (Steiner) and 55 (Freya)
    attack_hit: int = 26
    skill: int = 90               # a sword art / dragon skill / spell NOT in MEASURED_SKILLS: an estimate
    skill_hit: int = 60
    item: int = 97                # using an item: measured (Steiner, a Potion: 86 to 106)
    item_hit: int = 47
    jump: int = 37                # a Jump's take-off: measured; she is in the air (untargetable) at its end
    jump_hit: int = 37
    landing: int = 49             # the spear coming down: measured; the blow lands 9 ticks in, then she recovers.
    landing_hit: int = 9          #   Take-off + the countdown (136 ticks for a level-22 Freya) + this = 222, as seen
    enemy_attack: int = 57        # an enemy's physical blow: measured 41 (a soldier's Slash) to 66 (a Griffin's Tail)
    enemy_attack_hit: int = 28
    enemy_skill: int = 125        # an enemy's spell not in MEASURED: the middle of the four that are
    enemy_skill_hit: int = 95
    by_char: dict = field(default_factory=lambda: {"steiner": {"attack": (35, 24)}, "freya": {"attack": (55, 35)}})
    mode: str = "queue"
    at_coef: int = 10

    def of(self, fighter, move: Move) -> tuple:
        """``(whole length, when the blow lands)`` of this fighter doing this move, in battle ticks."""
        if move.ticks:
            return move.ticks, move.hit_ticks or max(1, move.ticks * 3 // 5)
        if not fighter.is_player and move.name in MEASURED:
            return MEASURED[move.name]
        if fighter.is_player and move.name in MEASURED_SKILLS:
            return MEASURED_SKILLS[move.name]
        if move.item:
            kind = "item"
        elif move.name == "Jump":
            kind = "jump"
        elif move.name == "Jump landing":
            kind = "landing"
        elif move.script in (1, 8, 100):
            kind = "attack" if fighter.is_player else "enemy_attack"
        else:
            kind = "skill" if fighter.is_player else "enemy_skill"
        own = self.by_char.get(fighter.char, {}).get(kind) if fighter.is_player else None
        whole, hit = own or (getattr(self, kind), getattr(self, kind + "_hit"))
        return whole, max(1, min(hit, whole))


@dataclass
class StatusTable:
    """StatusData.csv's two timing columns per status: ``{name: (tick, duration)}``. Read from the install."""
    rows: dict = field(default_factory=dict)

    def tick_units(self, name, spirit) -> int:
        """Units between two ticks of a ticking status -- the install's StatusTickFormula."""
        opr = self.rows.get(name, (0, 0))[0]
        return opr * (4 * spirit if name in NEGATIVE else 4 * (60 - spirit))

    def duration_units(self, name, spirit) -> int:
        """Units a timed status lasts (0 = until cured) -- the install's StatusDurationFormula."""
        conti = self.rows.get(name, (0, 0))[1]
        if name == "Jump":                                   # JumpStatusScript.GetJumpDuration
            return conti * 4 * (60 - spirit)
        factor = 8 * (60 - spirit) if name in NEGATIVE else 8 * spirit if name in POSITIVE else 4 * (60 - spirit)
        return conti * factor


@dataclass
class Fighter:
    """One side's unit. The stat names are the engine's; ``row`` is 1 front / 0 back for players, 2 for enemies."""
    name: str
    is_player: bool
    level: int
    max_hp: int
    max_mp: int
    speed: int
    strength: int
    magic: int
    spirit: int
    phys_def: int = 0
    phys_evade: int = 0
    mag_def: int = 0
    mag_evade: int = 0
    row: int = 1
    weapon_power: int = 0
    weapon_elements: int = 0
    weapon_long_range: bool = False
    bonus_elements: int = 0
    guard_elements: int = 0
    absorb_elements: int = 0
    half_elements: int = 0
    weak_elements: int = 0
    category: int = 0
    easy_kill: bool = False
    char: str = ""                                           # "freya", "steiner", ... for character-only rules
    sa: frozenset = frozenset()                              # support abilities switched on
    immune: frozenset = frozenset()                          # statuses that never land
    auto: tuple = ()                                         # statuses held all fight
    moves: list = field(default_factory=list)
    deck_known: bool = True                                  # enemy: its attack odds come from its real script
    unused: tuple = ()                                       # enemy: attacks its script holds back for a condition
    reactions: list = field(default_factory=list)            # enemy: answers to being hit (see Fight._react)
    phases: list = field(default_factory=list)               # enemy: [{"hp_below", "moves"}], other attacks when low
    simplified: tuple = ()                                   # enemy: answers whose script has conditions not read
    crit_bonus: int = 0
    exp: int = 0
    gil: int = 0
    hp: int = -1
    mp: int = -1
    trance: int = 0
    # --- fight state ---
    statuses: dict = field(default_factory=dict)             # name -> [units_left or None, tick_units_left]
    at: int = 0
    state: str = "filling"                                   # filling | thinking | queued | acting | air | gone
    wait: int = 0
    removed: bool = False

    def __post_init__(self):
        if self.hp < 0:
            self.hp = self.max_hp
        if self.mp < 0:
            self.mp = self.max_mp

    @property
    def max_at(self) -> int:
        return (60 - self.speed) * 160

    @property
    def alive(self) -> bool:
        return self.hp > 0 and not self.removed and "Death" not in self.statuses

    @property
    def out(self) -> bool:
        """Counts as lost for the win check."""
        return self.removed or not self.alive or any(s in self.statuses for s in ("Petrify", "Venom", "Stop"))

    def deck(self) -> list:
        """The moves this fighter draws its turn from now: its own, or a phase's while its HP is under that
        phase's line (the lowest line it is under wins)."""
        for phase in sorted(self.phases, key=lambda ph: ph["hp_below"]):
            if self.hp < phase["hp_below"]:
                return phase["moves"]
        return self.moves

    @property
    def low_hp(self) -> bool:
        return 0 < self.hp * 6 <= self.max_hp                # the LowHP status: at or below a sixth

    def move(self, name) -> Move | None:
        return next((m for m in self.moves if m.name == name), None)


@dataclass
class Bag:
    """The party's shared items."""
    items: dict = field(default_factory=dict)

    def count(self, name) -> int:
        return self.items.get(name, 0)

    def take(self, name) -> bool:
        if self.items.get(name, 0) > 0:
            self.items[name] -= 1
            return True
        return False


@dataclass
class Result:
    won: bool
    ticks: int
    turns: dict = field(default_factory=dict)                # name -> commands that fighter finished
    damage_taken: dict = field(default_factory=dict)         # player name -> HP lost to enemies
    knockouts: dict = field(default_factory=dict)            # player name -> times fallen
    items_used: dict = field(default_factory=dict)
    mp_spent: dict = field(default_factory=dict)
    exp: int = 0
    gil: int = 0
    unmodeled: set = field(default_factory=set)
    timed_out: bool = False

    @property
    def seconds(self) -> float:
        return self.ticks / TPS


class _Command:
    __slots__ = ("who", "move", "targets", "left", "hit_in", "landed", "counter")

    def __init__(self, who, move, targets):
        self.who, self.move, self.targets = who, move, targets
        self.left = self.hit_in = 0
        self.landed = False
        self.counter = None                 # an answer to a blow (its reaction): it plays, but is not a turn


class Fight:
    """A single battle. Build it, call :meth:`run`, read the :class:`Result`. Mutates the fighters and the bag,
    so a run of fights carries HP, MP, trance and items forward."""

    MAX_TICKS = TPS * 60 * 20                                # twenty minutes: a fight nobody can finish

    def __init__(self, party, enemies, *, policy, statuses: StatusTable, bag: Bag | None = None,
                 timing: Timing | None = None, rng=None, back_attack=False, preemptive=False,
                 item_moves: dict | None = None):
        self.party, self.enemies = list(party), list(enemies)
        self.policy, self.table = policy, statuses
        self.bag = bag if bag is not None else Bag()
        self.timing = timing or Timing()
        self.rng = rng or random.Random()
        self.back_attack, self.preemptive = back_attack, preemptive
        self.item_moves = dict(item_moves or {})                # item name -> the Move using it does
        self.queue: list = []
        self.playing: list = []
        self.broken: set = set()        # (id of fighter, stat) a Break has already changed this fight
        self.tick = 0
        self.result = Result(won=False, ticks=0)
        self.log: list = []
        self.trace = False

    # ------------------------------------------------------------------------------------------ helpers
    def everyone(self):
        return self.party + self.enemies

    def foes_of(self, who):
        return [f for f in (self.enemies if who.is_player else self.party) if f.alive]

    def allies_of(self, who, *, include_fallen=False):
        side = self.party if who.is_player else self.enemies
        return [f for f in side if not f.removed and (include_fallen or f.alive)]

    def targetable(self, units):
        return [u for u in units if u.state != "air" and not u.removed]

    def _say(self, text):
        if self.trace:
            self.log.append(f"{self.tick / TPS:6.1f}s  {text}")

    def _coef(self, f) -> int:
        coef = self.timing.at_coef
        if "Haste" in f.statuses:
            return coef * 3 // 2
        if "Slow" in f.statuses:
            return coef * 2 // 3
        return coef

    # ------------------------------------------------------------------------------------------ statuses
    def add_status(self, target, name, *, source=None, permanent=False) -> bool:
        if name in target.immune or target.removed:
            return False
        if name == "Death":
            if target.easy_kill:
                return False
            self._hurt(target, target.hp, source)
            return True
        if not target.alive:
            return False
        if name not in MODELED:
            self.result.unmodeled.add(f"status {name}")
            return False
        if name == "Haste":
            target.statuses.pop("Slow", None)
        if name == "Slow":
            target.statuses.pop("Haste", None)
        if name == "Sleep":
            target.statuses.pop("Defend", None)
        spirit = target.spirit
        duration = None if permanent else (self.table.duration_units(name, spirit) or None)
        target.statuses[name] = [duration, self.table.tick_units(name, spirit)]
        self._say(f"{target.name} gets {name}")
        return True

    def _tick_statuses(self, f):
        if not f.alive or f.removed or any(s in f.statuses for s in STOP_ATB):
            return
        coef = self._coef(f)
        for name in list(f.statuses):
            state = f.statuses.get(name)
            if state is None or name == "Jump":
                continue
            if name in ("Regen", "Poison", "Venom"):
                state[1] -= coef
                if state[1] <= 0:
                    state[1] = self.table.tick_units(name, f.spirit)
                    amount = f.max_hp >> 4
                    if f.easy_kill:
                        amount >>= 2
                    if name == "Regen":
                        f.hp = min(f.max_hp, f.hp + amount)
                    else:
                        self._hurt(f, amount, None, by_status=True)
                        if not f.alive:
                            return
            if state[0] is not None:
                state[0] -= coef
                if state[0] < 0:
                    del f.statuses[name]
                    self._say(f"{f.name} loses {name}")

    # ------------------------------------------------------------------------------------------ HP
    def _hurt(self, target, amount, source, *, by_status=False):
        amount = max(0, min(amount, 9999))
        if not target.alive:
            return
        before = target.hp
        target.hp = max(0, target.hp - amount)
        if target.is_player and (source is None or not source.is_player):
            taken = self.result.damage_taken
            taken[target.name] = taken.get(target.name, 0) + (before - target.hp)
        if target.hp == 0:
            self._fall(target)

    def _fall(self, target):
        target.statuses = {"Death": [None, 0]}
        target.state, target.at = "filling", 0
        self.queue = [c for c in self.queue if c.who is not target]
        self.playing = [c for c in self.playing if c.who is not target]
        if target.is_player:
            ko = self.result.knockouts
            ko[target.name] = ko.get(target.name, 0) + 1
        else:
            self.result.exp += target.exp
            self.result.gil += target.gil
        self._say(f"{target.name} falls")

    def _heal(self, target, amount):
        if target.alive:
            target.hp = min(target.max_hp, target.hp + max(0, min(amount, 9999)))

    # ------------------------------------------------------------------------------------------ a command
    def _pick_targets(self, who, move, chosen):
        """The units a move lands on now (a chosen target may have fallen since)."""
        kind = move.target
        if kind == "self":
            return [who]
        if kind == "all_foes":
            return self.targetable(self.foes_of(who))
        if kind == "all_allies":
            return self.targetable(self.allies_of(who))
        revive = move.script == 72
        pool = (self.allies_of(who, include_fallen=revive) if kind == "one_ally"
                else self.targetable(self.foes_of(who)))
        live = [t for t in chosen if t in pool]
        if live:
            return live[:1]
        if revive:
            pool = [p for p in pool if not p.alive]
        return [self.rng.choice(pool)] if pool else []

    def _cover(self, who, target, move):
        """Cover (SA 37): an ally takes a single physical enemy hit meant for a low-HP friend."""
        if who.is_player or not move.physical or move.is_multi or not target.low_hp:
            return target
        for ally in self.party:
            if ally is not target and ally.alive and "Cover" in ally.sa and ally.state != "air" \
                    and not any(s in ally.statuses for s in ("Sleep", "Stop", "Petrify", "Venom")):
                self._say(f"{ally.name} covers {target.name}")
                return ally
        return target

    def _land(self, cmd):
        who, move = cmd.who, cmd.move
        if not who.alive:
            return
        if cmd.counter and cmd.counter.get("spare_last") and sum(1 for p in self.party if not p.out) <= 1:
            return                                              # the last one standing is spared, even now
        if move.name == "Jump":                                # take-off: into the air until the countdown ends
            who.state = "air"
            who.statuses["Jump"] = [self.table.duration_units("Jump", who.spirit), 0]
            who.wait = 0
            self._say(f"{who.name} jumps")
            return
        if move.mp:
            if who.mp < move.mp:
                self._say(f"{who.name} has no MP for {move.name}")
                return
            who.mp -= move.mp
            spent = self.result.mp_spent
            spent[who.name] = spent.get(who.name, 0) + move.mp
        if move.item:
            if not self.bag.take(move.item):
                self._say(f"no {move.item} left")
                return
            used = self.result.items_used
            used[move.item] = used.get(move.item, 0) + 1
        targets = self._pick_targets(who, move, cmd.targets)
        if not rules.is_ported(move.script):
            self.result.unmodeled.add(f"{who.name}: {move.name} (script {move.script})")
            return
        for target in targets:
            target = self._cover(who, target, move)
            out = rules.perform(who, target, move, self.rng, n_targets=len(targets),
                                back_attack=self.back_attack and who.is_player != target.is_player)
            self._apply(who, target, move, out)

    def _apply(self, who, target, move, out: Outcome):
        if out.unmodeled:
            self.result.unmodeled.add(f"{who.name}: {move.name} ({out.unmodeled})")
            return
        if out.miss or out.guard:
            self._say(f"{who.name} {move.name} -> {target.name}: {'guard' if out.guard else 'miss'}")
            return
        hostile = who.is_player != target.is_player
        if out.remove:
            target.removed, target.state = True, "gone"
            self.queue = [c for c in self.queue if c.who is not target]
            self._say(f"{target.name} is taken out of the fight")
            return
        if out.set_hp is not None:
            if out.revive:
                target.statuses.pop("Death", None)
                target.hp, target.at, target.state = out.set_hp, 0, "filling"
                self._say(f"{target.name} is revived at {target.hp}")
            elif out.set_hp < target.hp:
                self._hurt(target, target.hp - out.set_hp, who)
        if out.cure:
            for name in out.cure:
                target.statuses.pop(name, None)
            self._say(f"{who.name} {move.name} -> {target.name}: cured of {', '.join(out.cure)}")
        if out.stat_change:
            setattr(target, out.stat_change[0], out.stat_change[1])
            self.broken.add((id(target), out.stat_change[0]))
            self._say(f"{who.name} {move.name} -> {target.name}: {out.stat_change[0]} is now {out.stat_change[1]}")
        if out.hp_damage:
            if out.heals:
                self._heal(target, out.hp_damage)
            else:
                self._hurt(target, out.hp_damage, who)
                if move.physical and target.alive:
                    target.statuses.pop("Sleep", None)       # RemoveOnPhysicallyAttacked
                if hostile and target.is_player and target.alive:
                    self._after_hit(who, target, move)
                elif hostile and target.alive:
                    self._react(target, who)
            self._say(f"{who.name} {move.name} -> {target.name}: {'+' if out.heals else '-'}{out.hp_damage}"
                      f"{' crit' if out.critical else ''}  ({target.hp}/{target.max_hp})")
        if out.mp_damage:
            target.mp = (min(target.max_mp, target.mp + out.mp_damage) if out.mp_heals
                         else max(0, target.mp - out.mp_damage))
        if out.caster_hp_damage:
            if out.caster_heals:
                self._heal(who, out.caster_hp_damage)
            else:
                self._hurt(who, out.caster_hp_damage, who)
        if out.mp_attack:
            who.mp = max(0, who.mp - (who.max_mp >> 3))      # ConsumeMpAttack
        for status in out.add_statuses:
            self.add_status(target, status, source=who)

    def _react(self, enemy, attacker=None):
        """An enemy's answer to a blow, as its Counter function gives it: "under a share of my HP" (a Griffin's
        White Wind, once, at an eighth) and/or "on a roll" (a Zuu's Swallow, one time in four, on whoever hit
        it), with the MP to pay. The reactions are tried in the script's order and the first that passes plays,
        as its own command on top of the enemy's ordinary turns."""
        for reaction in enemy.reactions:
            if reaction["used"] and reaction["once"]:
                continue
            below = reaction.get("hp_below")
            if below is not None and enemy.hp >= below:
                continue
            chance = reaction.get("chance", 1.0)
            if chance < 1.0 and self.rng.random() >= chance:
                continue
            if enemy.mp < reaction["mp"]:
                continue
            targets = []
            if reaction.get("at") == "attacker":
                if attacker is None or attacker.out or attacker.state == "air":
                    continue
                if reaction.get("spare_last") and sum(1 for p in self.party if not p.out) <= 1:
                    continue                                    # never the last one standing
                targets = [attacker]
            reaction["used"] = True
            answer = _Command(enemy, reaction["move"], targets)
            answer.counter = reaction
            self.queue.append(answer)
            self._say(f"{enemy.name} answers with {reaction['move'].name}")
            return

    def _after_hit(self, enemy, target, move):
        """What a player does on taking an enemy's hit: trance, Restore HP, Auto-Potion, Counter."""
        gain = target.spirit if "High Tide" in target.sa else self.rng.randrange(max(1, target.spirit))
        if "Trance" not in target.statuses:
            target.trance = min(255, target.trance + gain)
            if target.trance >= 255:
                self.add_status(target, "Trance", permanent=True)
        if "Restore HP" in target.sa and target.low_hp:                           # SA 52
            self._heal(target, target.max_hp // 2)
        counterable = move.script in (8, 9, 100, 16, 17, 19, 20)
        if "Auto-Potion" in target.sa and counterable:                            # SA 56
            item = "Potion" if self.bag.count("Potion") else "Hi-Potion"
            potion = self.item_moves.get(item)
            if potion is not None and self.bag.take(item):
                used = self.result.items_used
                used[item] = used.get(item, 0) + 1
                self._apply(target, target, potion, rules.perform(target, target, potion, self.rng))
        elif "Counter" in target.sa and move.physical and counterable and target.state != "air" \
                and not any(s in target.statuses for s in ("Sleep", "Stop", "Petrify", "Venom")):   # SA 36
            chance = target.spirit * (2 if "Eye 4 Eye" in target.sa else 1)
            attack = target.move("Attack")
            if attack is not None and chance > self.rng.randrange(100) and enemy.alive:
                self._apply(target, enemy, attack, rules.perform(target, enemy, attack, self.rng))

    def _finish(self, cmd):
        who = cmd.who
        if not who.alive:
            return
        if cmd.move.name == "Jump" and who.state == "air":
            return                                              # the gauge stays stopped until she lands
        turns = self.result.turns
        turns[who.name] = turns.get(who.name, 0) + 1
        if who.is_player and "Trance" in who.statuses:          # TranceDecreaseFormula
            who.trance -= (300 - who.level) // max(1, who.spirit) * 10
            if who.trance <= 0:
                who.trance = 0
                del who.statuses["Trance"]
        who.at = max(0, who.at - who.max_at)                    # KeepRestTimeInBattle
        who.state = "filling"

    # ------------------------------------------------------------------------------------------ the loop
    def _choose(self, f):
        if f.is_player:
            return self.policy.choose(self, f)
        return _enemy_choose(self, f)

    def _start(self, cmd):
        who = cmd.who
        if any(s in who.statuses for s in ("Sleep", "Stop", "Petrify", "Venom", "Death")):
            if who.alive and who.state != "air":
                who.state = "thinking"                          # gauge still full; waits for the status to lift
            return
        cmd.left, cmd.hit_in = self.timing.of(cmd.who, cmd.move)
        if not cmd.counter:
            cmd.who.state = "acting"
        self.playing.append(cmd)

    def _step(self):
        self.tick += 1
        for f in self.everyone():
            self._tick_statuses(f)
        for f in self.everyone():                              # gauges
            if not f.alive or f.removed:
                continue
            if f.state == "air":                                # Jump: count down, then the spear comes down
                state = f.statuses.get("Jump")
                if state is not None and not any(c.who is f for c in self.playing + self.queue):
                    state[0] -= self._coef(f)
                    if state[0] < 0:
                        spear = Move("Jump landing", 48, target="one_foe", physical=True)
                        self.queue.append(_Command(f, spear, []))
                continue
            if f.state == "filling":
                if any(s in f.statuses for s in STOP_ATB):
                    continue
                f.at += self._coef(f) * 4
                if f.at >= f.max_at:
                    f.state, f.wait = "thinking", (self.timing.think if f.is_player else 0)
            if f.state == "thinking":
                if any(s in f.statuses for s in NO_CONFIRM) or any(s in f.statuses for s in STOP_ATB):
                    continue
                if f.wait > 0:
                    f.wait -= 1
                    continue
                picked = self._choose(f)
                if picked is None:
                    continue
                move, targets = picked
                f.state = "queued"
                self.queue.append(_Command(f, move, targets))
        # commands: start what may start
        if self.timing.mode == "together":
            while self.queue:
                self._start(self.queue.pop(0))
        elif not self.playing and self.queue:
            self._start(self.queue.pop(0))
        for cmd in list(self.playing):
            cmd.left -= 1
            cmd.hit_in -= 1
            if cmd.hit_in <= 0 and not cmd.landed:
                cmd.landed = True
                self._land(cmd)
            if cmd.left <= 0:
                if cmd in self.playing:
                    self.playing.remove(cmd)
                if cmd.counter:
                    continue                                    # an answer to a blow costs no turn
                if cmd.move.script == 48 and cmd.move.name == "Jump landing" and cmd.who.alive:
                    cmd.who.statuses.pop("Jump", None)          # back on the ground, gauge from zero
                    cmd.who.at, cmd.who.state = 0, "filling"
                    turns = self.result.turns
                    turns[cmd.who.name] = turns.get(cmd.who.name, 0) + 1
                else:
                    self._finish(cmd)

    def _over(self) -> bool | None:
        if all(e.out for e in self.enemies):
            return True
        if all(p.out for p in self.party):
            return False
        return None

    def run(self) -> Result:
        for f in self.everyone():                               # battle start (btl_init)
            if f.removed:
                continue
            f.state, f.wait = "filling", 0
            f.statuses = {k: v for k, v in f.statuses.items() if k in ("Death", "Trance") or k in LASTING}
            if f.alive:
                for name in f.auto:
                    self.add_status(f, name, permanent=True)
            if self.preemptive and f.is_player:
                f.at = f.max_at - 1
            elif self.back_attack and not f.is_player:
                f.at = f.max_at - 1
            elif (self.preemptive and not f.is_player) or (self.back_attack and f.is_player):
                f.at = 0
            else:
                f.at = self.rng.randrange(f.max_at)             # the engine's random head start
        verdict = self._over()
        while verdict is None and self.tick < self.MAX_TICKS:
            self._step()
            verdict = self._over()
        self.result.won = bool(verdict)
        self.result.timed_out = verdict is None
        self.result.ticks = self.tick
        if not self.result.won:
            self.result.exp = self.result.gil = 0
        return self.result


def _enemy_choose(fight: Fight, enemy: Fighter):
    """An enemy's turn: one of its moves, by its script's own odds, on a random player it can reach."""
    usable = [m for m in enemy.deck() if m.mp <= enemy.mp and m.weight > 0]
    if not usable:
        return None
    move = fight.rng.choices(usable, weights=[m.weight for m in usable])[0]
    if move.target in ("one_ally", "all_allies", "self"):
        pool = fight.allies_of(enemy)
        hurt = [a for a in pool if a.hp < a.max_hp]
        return move, [min(hurt, key=lambda a: a.hp / a.max_hp)] if hurt else [enemy]
    pool = fight.targetable(fight.foes_of(enemy))
    if not pool:
        return None
    return move, [fight.rng.choice(pool)]
