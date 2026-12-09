"""The engine's battle formulas, ported line for line -- no game data, no file access.

Every function here mirrors one of Memoria's battle scripts (``Memoria.Scripts/Sources/Battle/NNNN_*.cs``) built on
its calculator (``Assembly-CSharp/Memoria/Battle/Calculator/``: ``BattleCalculator``, ``BattleCaster``,
``BattleTarget``, ``CalcContext``). The order of the steps is the engine's order, because the arithmetic is integer
and order-sensitive: a damage bonus is applied to the attack value THE MOMENT it is counted (``Attack = Attack * 3
>> 1`` per +1, ``Attack >>= 1`` per -1, ``CalcContext.DamageModifierCount``), so "+50% then x2" and "x2 then +50%"
round differently.

A script the simulator has no port for is NOT guessed at: :func:`perform` returns an :class:`Outcome` with
``unmodeled`` set and no effect, and the fight records it, so a report can never look complete when it is not.

Random numbers: the engine's ``Comn.random16() % n`` and ``GameRandom`` draws are a uniform ``rng.randrange(n)``
here (``random16`` is 0..65535, so the modulo bias is at most n/65536).
"""
from __future__ import annotations

from dataclasses import dataclass, field

# element bits -- the same space as Actions.csv ``elements`` and the scene file's affinity bytes
FIRE, ICE, THUNDER, EARTH, WATER, WIND, HOLY, DARK = (1 << i for i in range(8))

# enemy categories (EnemyCategory.cs)
HUMANOID, BEAST, DEVIL, DRAGON, UNDEAD, STONE, SOUL, FLIGHT = (1 << i for i in range(8))

# statuses whose holder cannot evade a physical hit (BattleStatusConst.PenaltyEvade)
PENALTY_EVADE = frozenset({"Petrify", "Venom", "Virus", "Blind", "Confuse", "Stop", "Sleep", "Freeze"})

# the killer support abilities and the enemy category each one wants (AbilityFeatures.txt SA 13-20)
KILLERS = {"Bird Killer": FLIGHT, "Bug Killer": SOUL, "Stone Killer": STONE, "Undead Killer": UNDEAD,
           "Dragon Killer": DRAGON, "Devil Killer": DEVIL, "Beast Killer": BEAST, "Man Eater": HUMANOID}

# the four Breaks: the stat each one changes on its target, and what it becomes (0033-0036). The change is a
# status that lasts the fight.
BREAKS = {33: ("phys_def", lambda v: v // 2), 34: ("strength", lambda v: v * 3 // 4),
          35: ("mag_def", lambda v: v // 2), 36: ("magic", lambda v: v * 3 // 4)}

# what each ported script is called in reports
SCRIPT_NAMES = {
    1: "weapon attack", 6: "Blood Sword (a weapon blow that drains)", 8: "enemy physical", 9: "magic damage",
    10: "magic heal", 11: "bad status (magic)", 33: "Armour Break", 35: "Mental Break", 36: "Magic Break",
    73: "an item that cures a status",
    16: "drain HP", 17: "gravity", 19: "skill (weapon, physical defence)", 20: "skill (weapon, magic defence)",
    22: "set HP by level", 29: "Minus Strike", 30: "White Wind", 32: "Darkside", 34: "Power Break", 39: "Lancer",
    41: "White Draw", 43: "Might", 48: "Jump landing", 69: "potion", 70: "ether", 72: "phoenix down",
    100: "enemy physical (cannot miss)", 103: "good status", 106: "Swallow", 108: "Iai Strike",
}


@dataclass
class Move:
    """One thing a fighter can do: a player's command or ability, an item, or an enemy's attack."""
    name: str
    script: int
    power: int = 0
    elements: int = 0
    rate: int = 0                 # hit rate / status chance / "level divisor", by script
    mp: int = 0
    statuses: tuple = ()          # status names this move adds
    target: str = "one_foe"       # one_foe | all_foes | one_ally | all_allies | self | random_foe
    physical: bool = False        # the engine's "Is Physical" category bit: a hit wakes a sleeper
    item: str = ""                # the item consumed, for item moves
    weight: float = 1.0           # how often an enemy picks it, relative to its other moves
    short_range: bool = True      # a back-row fighter's short-range hit is halved (row rule)
    ticks: int = 0                # this move's own animation length in battle ticks (0 = the kind's default)
    hit_ticks: int = 0            # when in it the blow lands (0 = three fifths of the way)

    @property
    def is_multi(self) -> bool:
        return self.target in ("all_foes", "all_allies")


@dataclass
class Outcome:
    """What one move did to one target. Amounts are what the script computed; the fight applies them."""
    hp_damage: int = 0            # to the target (a heal when ``heals``)
    heals: bool = False
    mp_damage: int = 0            # to the target (a restore when ``mp_heals``)
    mp_heals: bool = False
    caster_hp_damage: int = 0     # to the caster (a heal when ``caster_heals``)
    caster_heals: bool = False
    caster_mp_gain: int = 0
    miss: bool = False
    dodge: bool = False
    guard: bool = False           # nullified by an element immunity or a status resistance
    critical: bool = False
    add_statuses: tuple = ()      # statuses to try on the target (the fight checks resistance)
    set_hp: int | None = None     # the target's HP becomes exactly this
    revive: bool = False
    remove: bool = False          # the target leaves the battle (Swallow)
    cure: tuple = ()              # statuses taken off the target (Eye Drops, Antidote, Remedy ...)
    stat_change: tuple = ()       # (stat name, new value)
    mp_attack: bool = False       # MP Attack fired: the caster pays max MP / 8
    unmodeled: str = ""           # set when the script has no port: nothing above was computed


@dataclass
class _Ctx:
    """CalcContext: the running numbers of one calculation."""
    attack: int = 0
    attack_power: int = 0
    defense_power: int = 0
    hit_rate: int = 0
    evade: int = 0
    absorb: bool = False
    guard: bool = False
    mp_attack: bool = False
    notes: list = field(default_factory=list)

    def mod(self, delta: int) -> None:
        """DamageModifierCount += delta -- applied to Attack at once, as the engine does."""
        for _ in range(abs(delta)):
            self.attack = (self.attack * 3 >> 1) if delta > 0 else (self.attack >> 1)

    @property
    def ensure_attack(self) -> int:
        return max(1, self.attack)

    @property
    def ensure_power_difference(self) -> int:
        return max(1, self.attack_power - self.defense_power)


def _has(unit, *statuses) -> bool:
    return any(s in unit.statuses for s in statuses)


# ---------------------------------------------------------------------------------------- shared steps
def _low_physical_attack(c, ctx, rng):     # BattleCaster.SetLowPhysicalAttack
    ctx.attack = c.strength + rng.randrange(1 + (c.level + c.strength >> 3))


def _physical_attack(c, ctx, rng):         # BattleCaster.SetPhysicalAttack (enemy command power)
    ctx.attack = c.strength + rng.randrange(1 + (c.level + c.strength >> 2))


def _magic_attack(c, ctx, rng):            # BattleCaster.SetMagicAttack
    ctx.attack = c.magic + rng.randrange(1 + (c.level + c.magic >> 3))


def _weapon_power_scaled(c, move, ctx):    # BattleCalculator.SetWeaponPower
    ctx.attack_power = c.weapon_power * move.power // 10


def _enemy_trance_bonus(c, ctx):           # BattleCaster.EnemyTranceBonusAttack
    if not c.is_player and _has(c, "Trance"):
        ctx.mod(+1)


def _caster_physical_penalty_bonus(c, ctx):    # BattleCaster.PhysicalPenaltyAndBonusAttack
    if _has(c, "Mini"):
        ctx.attack = 1
    elif _has(c, "Berserk") or (c.is_player and _has(c, "Trance")):
        ctx.mod(+1)


def _target_physical_penalty_bonus(t, ctx):    # BattleTarget.PhysicalPenaltyAndBonusAttack
    if _has(t, "Defend", "Protect"):
        ctx.mod(-1)
    if _has(t, "Sleep", "Mini"):
        ctx.mod(+1)


def _row_penalty(c, t, move, ctx, back_attack):    # BattleCalculator.BonusBackstabAndPenaltyLongDistance
    if back_attack:
        ctx.mod(+1)
    if abs(c.row - t.row) > 1 and not c.weapon_long_range and move.short_range:
        ctx.mod(-1)


def _can_attack_element(t, elements, ctx) -> bool:  # BattleTarget.CanAttackElement
    if elements & t.guard_elements:
        ctx.guard = True
        return False
    if elements & t.half_elements:
        ctx.mod(-1)
    if elements & t.absorb_elements:
        ctx.absorb = True
        ctx.defense_power = 0
    if elements & t.weak_elements:
        ctx.mod(+1)
    return True


def _bonus_element(c, move, ctx):          # BattleCalculator.BonusElement
    if move.elements & c.bonus_elements:
        ctx.mod(+1)


def _try_physical_hit(c, t, move, ctx, rng, *, weapon_attack) -> tuple:
    """BattleCalculator.PhysicalAccuracy + TryPhysicalHit. Returns (hit, dodged)."""
    ctx.hit_rate, ctx.evade = 100, t.phys_evade
    if _has(c, "Blind", "Confuse"):
        ctx.hit_rate //= 2
    if _has(c, "Trance", "Vanish"):
        ctx.evade = 0
    if any(s in t.statuses for s in PENALTY_EVADE):
        ctx.evade = 0
    if _has(t, "Defend"):
        ctx.hit_rate //= 2
    if _has(t, "Vanish"):
        ctx.hit_rate = 0
    # support abilities, "HitRateSetup" (AbilityFeatures.txt SA 9 Accuracy+, SA 10 Distract)
    accuracy_plus = weapon_attack and c.is_player and "Accuracy+" in c.sa
    if accuracy_plus:
        ctx.hit_rate, ctx.evade = 100, 0
    elif "Distract" in t.sa and (move.script <= 8 or move.script == 101):
        ctx.hit_rate //= 2
    if ctx.hit_rate <= rng.randrange(100):
        return False, False
    if t is c or ctx.evade <= rng.randrange(100):
        return True, False
    return False, True


def _try_critical(c, t, ctx, rng) -> bool:  # BattleCalculator.TryCriticalHit (before the damage is computed)
    quarter = c.spirit >> 2
    if quarter and rng.randrange(quarter) + c.crit_bonus > rng.randrange(100):
        ctx.attack *= 2
        return True
    return False


def _calc_damage_common(c, t, move, ctx, rng, *, weapon_attack):
    """BattleCalculator.CalcDamageCommon: the support abilities that fire "when damage is calculated"."""
    if weapon_attack and c.is_player != t.is_player:
        if "MP Attack" in c.sa and c.mp > 0:                       # SA 12
            ctx.mod(+1)
            ctx.mp_attack = True
        for name, category in KILLERS.items():                      # SA 13-20; the first one that fires
            if name in c.sa and t.category & category:              # switches the other killers off
                ctx.mod(+1)
                break
    if "High Jump" in c.sa and move.script in (48, 83):             # SA 21
        ctx.attack += ctx.attack // 3
    if "Chemist" in c.sa and move.script in (69, 70):               # SA 27
        ctx.attack = 2 * ctx.attack
    if "Gamble Defence" in t.sa and (move.script <= 8 or move.script in (39, 100, 102, 107)):   # SA 26
        ctx.defense_power = rng.randrange(2 * ctx.defense_power) if ctx.defense_power else 0


def _hp_damage(c, t, move, ctx, rng, out, *, weapon_attack=False):
    """CalcHpDamage / CalcPhysicalHpDamage: Attack x (power - defence), each floored at 1."""
    _calc_damage_common(c, t, move, ctx, rng, weapon_attack=weapon_attack)
    out.hp_damage = ctx.ensure_attack * ctx.ensure_power_difference
    out.heals = ctx.absorb
    out.mp_attack = ctx.mp_attack


def _magic_accuracy(c, t, move, ctx):      # BattleCalculator.MagicAccuracy
    ctx.hit_rate = max(1, min(100, move.rate + (c.magic >> 2) + c.level - t.level))
    ctx.evade = t.mag_evade


def _try_magic_hit(ctx, rng) -> bool:      # BattleCalculator.TryMagicHit
    if ctx.hit_rate <= rng.randrange(100):
        return False
    return not ctx.evade > rng.randrange(100)


def _status_rider(move, out, rng):         # BattleCalculator.TryAlterMagicStatuses
    if move.statuses and move.rate > rng.randrange(100):
        out.add_statuses = tuple(move.statuses)


# ---------------------------------------------------------------------------------------- the scripts
def _weapon_script(c, t, move, rng, back_attack) -> Outcome:        # BaseWeaponScript (0001, "Simple")
    ctx, out = _Ctx(), Outcome()
    hit, dodged = _try_physical_hit(c, t, move, ctx, rng, weapon_attack=True)
    if not hit:
        out.miss, out.dodge = True, dodged
        return out
    ctx.attack = c.strength + rng.randrange(1 + (c.level + c.strength >> 3))      # WeaponPhysicalParams(Simple)
    ctx.attack_power, ctx.defense_power = c.weapon_power, t.phys_def
    _caster_physical_penalty_bonus(c, ctx)
    _target_physical_penalty_bonus(t, ctx)
    if _has(c, "Trance") and c.char == "steiner":
        ctx.attack *= 2
    _row_penalty(c, t, move, ctx, back_attack)
    if c.weapon_elements & c.bonus_elements:                        # BattleCaster.BonusWeaponElement
        ctx.mod(+1)
    if not _can_attack_element(t, c.weapon_elements, ctx):
        out.guard = True
        return out
    out.critical = _try_critical(c, t, ctx, rng)
    _hp_damage(c, t, move, ctx, rng, out, weapon_attack=True)
    return out


def _enemy_physical(c, t, move, rng, back_attack, *, precise) -> Outcome:   # 0008 / 0100
    ctx, out = _Ctx(), Outcome()
    if not precise:
        hit, dodged = _try_physical_hit(c, t, move, ctx, rng, weapon_attack=False)
        if not hit:
            out.miss, out.dodge = True, dodged
            return out
    ctx.attack_power, ctx.defense_power = move.power, t.phys_def    # NormalPhysicalParams
    _physical_attack(c, ctx, rng)
    _enemy_trance_bonus(c, ctx)
    _caster_physical_penalty_bonus(c, ctx)
    _target_physical_penalty_bonus(t, ctx)
    _row_penalty(c, t, move, ctx, back_attack)
    _bonus_element(c, move, ctx)
    if not _can_attack_element(t, move.elements, ctx):
        out.guard = True
        return out
    if not precise:
        out.critical = _try_critical(c, t, ctx, rng)
    _hp_damage(c, t, move, ctx, rng, out)
    _status_rider(move, out, rng)
    return out


def _magic_damage(c, t, move, rng, n_targets) -> Outcome:           # 0009 MagicAttackScript
    ctx, out = _Ctx(), Outcome()
    ctx.attack_power, ctx.defense_power = move.power, t.mag_def     # NormalMagicParams
    _magic_attack(c, ctx, rng)
    _enemy_trance_bonus(c, ctx)
    if _has(c, "Mini"):
        ctx.mod(-1)
    if _has(t, "Shell"):
        ctx.mod(-1)
    if n_targets > 1 and not move.is_multi:                         # a single-target spell spread over many
        ctx.mod(-1)
    _bonus_element(c, move, ctx)
    if not _can_attack_element(t, move.elements, ctx):
        out.guard = True
        return out
    _hp_damage(c, t, move, ctx, rng, out)
    _status_rider(move, out, rng)
    return out


def _skill_weapon(c, t, move, rng, *, magic_defence) -> Outcome:    # 0019 PhysicalAttack / 0020 OriginalMagic
    ctx, out = _Ctx(), Outcome()
    _weapon_power_scaled(c, move, ctx)
    _low_physical_attack(c, ctx, rng)
    ctx.defense_power = t.mag_def if magic_defence else t.phys_def
    _enemy_trance_bonus(c, ctx)
    if magic_defence:
        if _has(c, "Mini"):
            ctx.mod(-1)
        if _has(t, "Shell"):
            ctx.mod(-1)
    else:
        _caster_physical_penalty_bonus(c, ctx)
        _target_physical_penalty_bonus(t, ctx)
    _bonus_element(c, move, ctx)
    elements = move.elements if magic_defence else c.weapon_elements
    if not _can_attack_element(t, elements, ctx):
        out.guard = True
        return out
    _hp_damage(c, t, move, ctx, rng, out)
    _status_rider(move, out, rng)
    return out


def _lancer(c, t, move, rng) -> Outcome:                            # 0039
    ctx, out = _Ctx(), Outcome()
    _weapon_power_scaled(c, move, ctx)
    _low_physical_attack(c, ctx, rng)
    ctx.defense_power = t.phys_def
    _enemy_trance_bonus(c, ctx)
    _caster_physical_penalty_bonus(c, ctx)
    _target_physical_penalty_bonus(t, ctx)
    _hp_damage(c, t, move, ctx, rng, out)
    out.mp_damage = out.hp_damage >> 4
    return out


def _spear(c, t, move, rng) -> Outcome:                             # 0048: the landing of a Jump
    ctx, out = _Ctx(), Outcome()
    ctx.attack = c.strength + rng.randrange(1 + (c.level + c.strength >> 3))
    ctx.attack_power, ctx.defense_power = c.weapon_power, t.phys_def
    ctx.mod(+1)
    if _has(c, "Mini"):
        ctx.mod(-1)
    _target_physical_penalty_bonus(t, ctx)
    _hp_damage(c, t, move, ctx, rng, out)
    return out


def _darkside(c, t, move, rng) -> Outcome:                          # 0032
    ctx, out = _Ctx(), Outcome()
    _weapon_power_scaled(c, move, ctx)
    _low_physical_attack(c, ctx, rng)
    ctx.defense_power = t.phys_def
    _enemy_trance_bonus(c, ctx)
    _bonus_element(c, move, ctx)
    if not _can_attack_element(t, move.elements, ctx):
        out.guard = True
        return out
    _hp_damage(c, t, move, ctx, rng, out)
    out.caster_hp_damage = c.max_hp >> 3
    return out


def _drain_hp(c, t, move, rng) -> Outcome:                          # 0016
    ctx, out = _Ctx(), Outcome()
    if t is c:
        out.miss = True
        return out
    ctx.attack_power, ctx.defense_power = move.power, t.mag_def
    _magic_attack(c, ctx, rng)
    _enemy_trance_bonus(c, ctx)
    if _has(c, "Mini"):
        ctx.mod(-1)
    if _has(t, "Shell"):
        ctx.mod(-1)
    if ctx.attack_power - ctx.defense_power < 1:
        return out
    _hp_damage(c, t, move, ctx, rng, out)
    out.caster_hp_damage, out.caster_heals = out.hp_damage, True
    return out


def _gravity(c, t, move, rng, n_targets) -> Outcome:                # 0017
    ctx, out = _Ctx(), Outcome()
    if t.easy_kill:
        out.miss = True
        return out
    _magic_accuracy(c, t, move, ctx)
    if _has(t, "Shell"):
        ctx.hit_rate >>= 1
    if n_targets > 1 and not move.is_multi:
        ctx.hit_rate //= 2
    if not _try_magic_hit(ctx, rng):
        out.miss = True
        return out
    ctx.attack = move.power
    _bonus_element(c, move, ctx)
    if not _can_attack_element(t, move.elements, ctx):
        out.guard = True
        return out
    out.hp_damage = t.max_hp * min(100, ctx.attack) // 100           # CalcProportionDamage
    out.heals = ctx.absorb
    return out


def _bad_status(c, t, move, rng, n_targets) -> Outcome:             # 0011 / 0108
    ctx, out = _Ctx(), Outcome()
    if move.script == 108 and t.easy_kill:
        out.guard = True
        return out
    _magic_accuracy(c, t, move, ctx)
    if _has(t, "Shell"):
        ctx.hit_rate >>= 1
    if n_targets > 1 and not move.is_multi:
        ctx.hit_rate //= 2
    if _try_magic_hit(ctx, rng):
        out.add_statuses = tuple(move.statuses)
    else:
        out.miss = True
    return out


def _item_potion(c, t, move, rng) -> Outcome:                       # 0069
    ctx, out = _Ctx(attack=15, attack_power=move.power), Outcome()
    if "Death" in t.statuses:
        out.miss = True
        return out
    _calc_damage_common(c, t, move, ctx, rng, weapon_attack=False)
    out.hp_damage, out.heals = ctx.attack_power * ctx.attack, True  # CalcHpMagicRecovery
    return out


def _item_ether(c, t, move, rng) -> Outcome:                        # 0070
    ctx, out = _Ctx(attack=15, attack_power=move.power), Outcome()
    _calc_damage_common(c, t, move, ctx, rng, weapon_attack=False)
    out.mp_damage, out.mp_heals = ctx.attack_power * ctx.attack, True
    return out


def perform(caster, target, move: Move, rng, *, n_targets: int = 1, back_attack: bool = False) -> Outcome:
    """Run ``move`` from ``caster`` on one ``target`` and say what it computed. Nothing is applied here."""
    s = move.script
    if s == 1:
        return _weapon_script(caster, target, move, rng, back_attack)
    if s == 6:                                                      # BloodSwordWeaponScript: the blow, drained
        out = _weapon_script(caster, target, move, rng, back_attack)
        if out.hp_damage and not (out.miss or out.guard):
            out.caster_hp_damage, out.caster_heals = out.hp_damage, True
        return out
    if s == 8:
        return _enemy_physical(caster, target, move, rng, back_attack, precise=False)
    if s == 100:
        return _enemy_physical(caster, target, move, rng, back_attack, precise=True)
    if s == 9:
        return _magic_damage(caster, target, move, rng, n_targets)
    if s == 10:                                                     # MagicRecoveryScript
        ctx = _Ctx(attack_power=move.power)
        _magic_attack(caster, ctx, rng)
        _enemy_trance_bonus(caster, ctx)
        if _has(caster, "Mini"):
            ctx.mod(-1)
        if n_targets > 1 and not move.is_multi:
            ctx.mod(-1)
        return Outcome(hp_damage=ctx.attack_power * ctx.attack, heals=True)
    if s in (11, 108):
        return _bad_status(caster, target, move, rng, n_targets)
    if s == 16:
        return _drain_hp(caster, target, move, rng)
    if s == 17:
        return _gravity(caster, target, move, rng, n_targets)
    if s == 19:
        return _skill_weapon(caster, target, move, rng, magic_defence=False)
    if s == 20:
        return _skill_weapon(caster, target, move, rng, magic_defence=True)
    if s == 22:                                                     # LvDirectHPDamageScript
        if move.rate and target.level % move.rate == 0 and not _has(target, "Death", "Petrify"):
            if move.power == 0:
                return Outcome(guard=True) if target.easy_kill else Outcome(set_hp=0)
            return Outcome(set_hp=move.power)
        return Outcome(miss=True)
    if s == 29:                                                     # Minus Strike
        return Outcome(hp_damage=caster.max_hp - caster.hp)
    if s == 30:                                                     # White Wind
        amount = caster.max_hp // 3 if move.power == 0 else caster.max_hp * move.power // 100
        return Outcome(hp_damage=amount, heals=True)
    if s == 32:
        return _darkside(caster, target, move, rng)
    if s in BREAKS:                                                 # 0033-0036: the four Breaks
        stat, broken = BREAKS[s]
        ctx = _Ctx()
        _magic_accuracy(caster, target, move, ctx)
        if _has(target, "Shell"):
            ctx.hit_rate >>= 1
        if _try_magic_hit(ctx, rng):
            return Outcome(stat_change=(stat, broken(getattr(target, stat))))
        return Outcome(miss=True)
    if s == 39:
        return _lancer(caster, target, move, rng)
    if s == 41:                                                     # White Draw: MP to each ally
        if "Death" in target.statuses:
            return Outcome(miss=True)
        return Outcome(mp_damage=rng.randrange(max(1, target.level * 2)), mp_heals=True)
    if s == 43:                                                     # Might
        return Outcome(stat_change=("strength", min(99, target.strength + target.strength // max(1, move.power))))
    if s == 48:
        return _spear(caster, target, move, rng)
    if s == 69:
        return _item_potion(caster, target, move, rng)
    if s == 70:
        return _item_ether(caster, target, move, rng)
    if s == 72:                                                     # Phoenix Down
        if "Petrify" in target.statuses or not target.is_player:
            return Outcome(miss=True)
        if "Death" in target.statuses:
            return Outcome(set_hp=1 + rng.randrange(10), revive=True)
        return Outcome()
    if s == 73:                                                     # ItemCureStatusScript: Eye Drops, Antidote ...
        cured = tuple(name for name in move.statuses if name in target.statuses)
        return Outcome(cure=cured) if cured else Outcome(miss=True)
    if s == 103:                                                    # MagicApplyPositiveStatus
        return Outcome(add_statuses=tuple(move.statuses))
    if s == 106:                                                    # Swallow
        return Outcome(remove=True)
    return Outcome(unmodeled=f"script {s}")


def is_ported(script: int) -> bool:
    return script in SCRIPT_NAMES
