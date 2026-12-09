"""The fight simulator (``battle.sim``): the engine's formulas by hand, the fight loop's rules, the report.

Offline tests build their fighters by hand and need no install. The last block reads real scenes and tables
from the install and is skipped without one.
"""
import copy
import random

import pytest

from ff9mapkit.battle import sim
from ff9mapkit.battle.sim import fight as F, rules
from ff9mapkit.battle.sim.rules import Move


class Dice:
    """A loaded die: every roll comes up ``value`` (capped to the die's size), or the next of a list."""

    def __init__(self, value=0):
        self.values = list(value) if isinstance(value, (list, tuple)) else None
        self.value = value

    def randrange(self, n):
        v = self.values.pop(0) if self.values else (0 if self.values is not None else self.value)
        return min(v, n - 1)


def player(**kw):
    base = dict(name="Freya", is_player=True, level=22, max_hp=982, max_mp=78, speed=22, strength=26, magic=22,
                spirit=27, phys_def=12, phys_evade=0, mag_def=7, mag_evade=0, row=1, weapon_power=20, char="freya",
                moves=[Move("Attack", 1, physical=True)])
    base.update(kw)
    return F.Fighter(**base)


def enemy(**kw):
    base = dict(name="Mistodon", is_player=False, level=19, max_hp=1473, max_mp=500, speed=23, strength=12,
                magic=12, spirit=10, phys_def=14, phys_evade=0, mag_def=10, mag_evade=0, row=2,
                moves=[Move("Head Attack", 8, power=31, physical=True)], exp=2548, gil=747)
    base.update(kw)
    return F.Fighter(**base)


TABLE = F.StatusTable({"Regen": (10, 45), "Poison": (10, 30), "Sleep": (0, 25), "Jump": (0, 10), "Haste": (0, 40),
                       "Slow": (0, 40), "Protect": (0, 45), "Shell": (0, 45), "Defend": (0, 0), "Trance": (0, 0)})
POTION = Move("Hi-Potion", 69, power=30, target="one_ally", item="Hi-Potion")
DOWN = Move("Phoenix Down", 72, target="one_ally", item="Phoenix Down")
ITEMS = {"Hi-Potion": POTION, "Phoenix Down": DOWN}


# ------------------------------------------------------------------------------------------ the formulas
def test_a_weapon_swing_is_strength_times_power_minus_defence():
    # Attack = Str 26 + rnd % (1 + ((22 + 26) >> 3)) = 26..32; power 20 - defence 14 = 6
    low = rules.perform(player(), enemy(), Move("Attack", 1, physical=True), Dice(0))
    assert (low.hp_damage, low.miss, low.critical) == (26 * 6, False, False)
    # the attack die at its top (a roll of 99 is capped to the die's own size, so this pins the size)
    high = rules.perform(player(), enemy(), Move("Attack", 1, physical=True), Dice([0, 99, 99, 0, 99]))
    assert high.hp_damage == 32 * 6


def test_a_critical_doubles_the_attack_before_the_multiply():
    # spirit 27 >> 2 = 6: rnd % 6 (=5) > rnd % 100 (=0)
    out = rules.perform(player(), enemy(), Move("Attack", 1, physical=True), Dice([0, 99, 0, 5, 0]))
    assert out.critical and out.hp_damage == 26 * 2 * 6


def test_an_evade_roll_under_the_targets_evade_dodges():
    out = rules.perform(player(), enemy(phys_evade=30), Move("Attack", 1, physical=True), Dice([0, 29]))
    assert out.miss and out.dodge and out.hp_damage == 0
    out = rules.perform(player(), enemy(phys_evade=30), Move("Attack", 1, physical=True), Dice([0, 30, 0, 0, 99]))
    assert not out.miss


def test_damage_is_never_less_than_the_attack_value():
    # power below defence: the difference floors at 1, so damage = the Attack value
    out = rules.perform(player(weapon_power=5), enemy(phys_def=40), Move("Attack", 1, physical=True), Dice(0))
    assert out.hp_damage == 26


def test_an_enemy_blow_uses_its_own_power_and_a_wider_roll():
    # Str 12 + rnd % (1 + ((19 + 12) >> 2)) = 12..19; power 31 - defence 12 = 19
    blow = Move("Head Attack", 8, power=31, physical=True)
    assert rules.perform(enemy(), player(), blow, Dice(0)).hp_damage == 12 * 19
    assert rules.perform(enemy(), player(), blow, Dice([0, 99, 99, 0, 99])).hp_damage == 19 * 19


def test_a_spell_uses_magic_against_magic_defence_and_cannot_be_dodged():
    # Mag 12 + rnd % (1 + ((19 + 12) >> 3)) = 12..15; power 23 - magic defence 7 = 16
    mist = Move("Mist", 9, power=23, target="all_foes")
    assert rules.perform(enemy(), player(mag_evade=99), mist, Dice(0), n_targets=2).hp_damage == 12 * 16
    assert rules.perform(enemy(), player(), mist, Dice(99), n_targets=2).hp_damage == 15 * 16


def test_a_single_target_spell_spread_over_the_party_is_halved():
    fira = Move("Fira", 9, power=29)                          # one_foe by default
    assert rules.perform(enemy(), player(), fira, Dice(0)).hp_damage == 12 * 22
    assert rules.perform(enemy(), player(), fira, Dice(0), n_targets=2).hp_damage == 6 * 22


@pytest.mark.parametrize("status, expected", [("Defend", 13 * 6), ("Protect", 13 * 6), ("Sleep", 39 * 6)])
def test_the_targets_state_bends_a_physical_hit(status, expected):
    target = enemy()
    target.statuses[status] = [None, 0]
    out = rules.perform(player(), target, Move("Attack", 1, physical=True), Dice([0, 0, 0, 0, 99]))
    if status == "Defend":                                    # Defend also halves the chance to be hit
        assert out.hp_damage == expected
    assert out.hp_damage == expected


def test_shell_halves_a_spell_and_protect_does_not():
    mist = Move("Mist", 9, power=23, target="all_foes")
    shelled, protected = player(), player()
    shelled.statuses["Shell"] = [None, 0]
    protected.statuses["Protect"] = [None, 0]
    assert rules.perform(enemy(), shelled, mist, Dice(0)).hp_damage == 6 * 16
    assert rules.perform(enemy(), protected, mist, Dice(0)).hp_damage == 12 * 16


@pytest.mark.parametrize("script, stat, before, after", [
    (33, "phys_def", 14, 7), (34, "strength", 12, 9), (35, "mag_def", 10, 5), (36, "magic", 12, 9)])
def test_a_break_changes_one_stat_of_its_target(script, stat, before, after):
    # Armour and Mental Break halve a defence; Power and Magic Break leave three quarters of the stat.
    # Chance to land = rate 50 + (magic 22 >> 2) + level 22 - level 19 = 58: a roll of 57 lands, 58 does not.
    brk = Move("a Break", script, rate=50, mp=4)
    assert getattr(enemy(), stat) == before
    assert rules.perform(player(), enemy(), brk, Dice([57, 99])).stat_change == (stat, after)
    assert rules.perform(player(), enemy(), brk, Dice([58, 99])).miss
    shelled = enemy()
    shelled.statuses["Shell"] = [None, 0]                     # Shell halves the chance: 29
    assert rules.perform(player(), shelled, brk, Dice([28, 99])).stat_change == (stat, after)
    assert rules.perform(player(), shelled, brk, Dice([29, 99])).miss


def test_the_blood_sword_gives_its_wielder_what_the_blow_took():
    swing = Move("Attack", 6, physical=True)                  # the Blood Sword's own script, on the Attack command
    out = rules.perform(player(), enemy(), swing, Dice(0))
    assert out.hp_damage == 26 * 6                            # the same blow as any sword's
    assert (out.caster_hp_damage, out.caster_heals) == (26 * 6, True)
    missed = rules.perform(player(), enemy(phys_evade=100), swing, Dice(0))
    assert missed.miss and not missed.caster_hp_damage


def test_elements_weak_half_guard_absorb():
    fire = Move("Fira", 9, power=29, elements=rules.FIRE)
    assert rules.perform(enemy(), player(weak_elements=rules.FIRE), fire, Dice(0)).hp_damage == 18 * 22
    assert rules.perform(enemy(), player(half_elements=rules.FIRE), fire, Dice(0)).hp_damage == 6 * 22
    assert rules.perform(enemy(), player(guard_elements=rules.FIRE), fire, Dice(0)).guard
    absorbed = rules.perform(enemy(), player(absorb_elements=rules.FIRE), fire, Dice(0))
    assert absorbed.heals and absorbed.hp_damage == 12 * 29   # absorbing ignores magic defence


def test_the_back_row_halves_a_short_weapon_and_spares_a_long_one():
    swing = Move("Attack", 1, physical=True)
    assert rules.perform(player(row=0), enemy(), swing, Dice([0, 0, 0, 0, 99])).hp_damage == 13 * 6
    assert rules.perform(player(row=0, weapon_long_range=True), enemy(), swing,
                         Dice([0, 0, 0, 0, 99])).hp_damage == 26 * 6
    # and a blow aimed at the back row is halved the same way
    blow = Move("Head Attack", 8, power=31, physical=True)
    assert rules.perform(enemy(), player(row=0), blow, Dice([0, 0, 0, 0, 99])).hp_damage == 6 * 19


def test_a_killer_ability_adds_half_only_against_its_kind():
    swing = Move("Attack", 1, physical=True)
    bird = enemy(category=rules.FLIGHT)
    killer = player(sa=frozenset({"Bird Killer"}))
    assert rules.perform(killer, bird, swing, Dice([0, 0, 0, 0, 99])).hp_damage == 39 * 6
    assert rules.perform(killer, enemy(), swing, Dice([0, 0, 0, 0, 99])).hp_damage == 26 * 6


def test_a_jump_lands_for_half_again_and_cannot_miss():
    landing = Move("Jump landing", 48, physical=True)
    out = rules.perform(player(), enemy(phys_evade=100), landing, Dice(0))
    assert out.hp_damage == (26 * 3 >> 1) * 6 and not out.miss


def test_lancer_scales_the_weapon_and_drains_a_sixteenth_as_mp():
    lancer = Move("Lancer", 39, power=12, mp=10, physical=True)
    out = rules.perform(player(), enemy(), lancer, Dice(0))
    assert out.hp_damage == 26 * (20 * 12 // 10 - 14)
    assert out.mp_damage == out.hp_damage >> 4


def test_a_potion_restores_fifteen_times_its_power_and_a_chemist_doubles_it():
    assert rules.perform(player(), player(), POTION, Dice(0)).hp_damage == 450
    assert rules.perform(player(), player(), POTION, Dice(0)).heals
    assert rules.perform(player(sa=frozenset({"Chemist"})), player(), POTION, Dice(0)).hp_damage == 900


def test_an_unported_script_says_so_and_does_nothing():
    out = rules.perform(enemy(), player(), Move("Maelstrom", 93, rate=50), Dice(0))
    assert out.unmodeled and out.hp_damage == 0 and not out.add_statuses
    assert not rules.is_ported(93) and rules.is_ported(1)


def test_the_plus_minus_modifier_compounds_in_order():
    ctx = rules._Ctx()
    ctx.attack = 27
    ctx.mod(+1)                                               # 27 * 3 >> 1 = 40
    ctx.mod(-1)                                               # 40 >> 1 = 20  (not back to 27: the engine truncates)
    assert ctx.attack == 20


# ------------------------------------------------------------------------------------------ the clock
def test_the_gauge_is_sixty_minus_speed_times_160():
    assert player(speed=22).max_at == 38 * 160
    assert enemy(speed=23).max_at == 37 * 160


def test_status_timers_follow_the_installs_formulas():
    # Regen ticks every OprCnt x 4 x (60 - spirit) units and lasts ContiCnt x 8 x spirit (a good status)
    assert TABLE.tick_units("Regen", 27) == 10 * 4 * 33
    assert TABLE.duration_units("Regen", 27) == 45 * 8 * 27
    # Poison is a bad status: ticks every OprCnt x 4 x spirit, lasts ContiCnt x 8 x (60 - spirit)
    assert TABLE.tick_units("Poison", 27) == 10 * 4 * 27
    assert TABLE.duration_units("Poison", 27) == 30 * 8 * 33
    assert TABLE.duration_units("Jump", 27) == 10 * 4 * 33
    assert TABLE.duration_units("Defend", 27) == 0            # until the next command


def _fight(party, foes, policy=None, seed=3, bag=None, **kw):
    return sim.Fight(party, foes, policy=policy or sim.careless(), statuses=TABLE, bag=sim.Bag(bag or {}),
                     rng=random.Random(seed), item_moves=ITEMS, **kw)


def test_a_faster_fighter_gets_more_turns():
    quick, slow = player(name="Quick", speed=40), player(name="Slow", speed=10)
    wall = enemy(max_hp=30000, moves=[Move("Wait", 8, power=0, physical=True)], strength=0, level=1)
    # commands play together here, so the count is set by the gauges and not by a queue of animations
    result = _fight([quick, slow], [wall], timing=F.Timing(mode="together")).run()
    assert result.turns["Quick"] > result.turns["Slow"] * 1.5


def test_a_fight_ends_when_one_side_is_down_and_pays_out_only_on_a_win():
    won = _fight([player(strength=99, weapon_power=99)], [enemy(max_hp=300)]).run()
    assert won.won and (won.exp, won.gil) == (2548, 747)
    lost = _fight([player(max_hp=50)], [enemy(strength=60)]).run()
    assert not lost.won and (lost.exp, lost.gil) == (0, 0) and lost.knockouts == {"Freya": 1}


def test_the_same_seed_gives_the_same_fight():
    a = _fight([player()], [enemy()], seed=11).run()
    b = _fight([player()], [enemy()], seed=11).run()
    assert (a.won, a.ticks, a.turns, a.damage_taken) == (b.won, b.ticks, b.turns, b.damage_taken)


def test_regen_heals_a_sixteenth_per_tick():
    hurt = player(hp=100, auto=("Regen",))
    dummy = enemy(max_hp=30000, strength=0, level=1, moves=[Move("Wait", 8, power=0, physical=True)], phys_def=255)
    fight = _fight([hurt], [dummy])
    fight.MAX_TICKS = 132 * 3 + 5                             # three Regen ticks at spirit 27, gauge rate 10
    fight.run()
    assert hurt.hp >= 100 + 3 * (982 >> 4) - 3                # the dummy's blows do 1 each at most


def test_sleep_stops_a_fighter_and_a_physical_hit_wakes_them():
    fight = _fight([player()], [enemy()])
    sleeper = fight.party[0]
    fight.add_status(sleeper, "Sleep")
    assert "Sleep" in sleeper.statuses
    blow = Move("Head Attack", 8, power=31, physical=True)
    fight._apply(fight.enemies[0], sleeper, blow, rules.perform(fight.enemies[0], sleeper, blow, Dice([0, 0, 0, 0, 99])))
    assert "Sleep" not in sleeper.statuses


def test_a_status_with_no_port_is_recorded_not_applied():
    fight = _fight([player()], [enemy()])
    assert not fight.add_status(fight.party[0], "Confuse")
    assert "Confuse" not in fight.party[0].statuses and "status Confuse" in fight.result.unmodeled


def test_an_immune_fighter_never_takes_the_status():
    fight = _fight([player(immune=frozenset({"Sleep"}))], [enemy()])
    assert not fight.add_status(fight.party[0], "Sleep")
    assert not fight.result.unmodeled


def test_a_jumper_cannot_be_hit_in_the_air_and_lands_for_more():
    freya = player(moves=[Move("Jump", 0, target="self", physical=True)])
    steiner = player(name="Steiner", char="steiner", max_hp=5000)
    foe = enemy(max_hp=30000)
    fight = _fight([freya, steiner], [foe], policy=sim.Policy(name="jumper", heal_below=0, revive=False,
                                                             regen_over=0, allowed=("Jump", "Attack")))
    fight.trace = True
    fight.MAX_TICKS = 15 * 120
    fight.run()
    jumps = [line for line in fight.log if "jumps" in line]
    landings = [line for line in fight.log if "Jump landing" in line]
    assert jumps and landings
    assert all(int(line.split("-")[-1].split()[0]) >= (26 * 3 >> 1) * 6 for line in landings)


def test_a_jump_takes_its_countdown_plus_the_spear_coming_down():
    # Seen in the game: take-off 37 ticks, then the countdown (ContiCnt 10 x 4 x (60 - spirit) units, 10 a tick),
    # then the spear lands 9 ticks into a 49-tick landing. Spirit 27 here: 132 ticks in the air.
    freya = player(moves=[Move("Jump", 0, target="self", physical=True)])
    foe = enemy(max_hp=30000, speed=1, strength=0, level=1, moves=[Move("Peck", 8, power=0, physical=True)])
    fight = _fight([freya], [foe], timing=F.Timing(mode="together"),
                   policy=sim.Policy(name="jumper", heal_below=0, revive=False, regen_over=0, allowed=("Jump",)))
    fight.trace = True
    fight.MAX_TICKS = 15 * 60
    fight.run()
    at = lambda text: round(float(next(line for line in fight.log if text in line).split("s")[0]) * F.TPS)
    in_the_air = at("Jump landing ->") - at("jumps")
    assert 132 + 9 <= in_the_air <= 132 + 9 + 3


def _breaker(**kw):
    armour = Move("Armour Break", 33, rate=100, mp=4, target="one_foe")
    return player(name="Steiner", char="steiner", weapon_power=20, moves=[Move("Attack", 1, physical=True), armour],
                  **kw)


def _breaks(fight):
    return [line for line in fight.log if "phys_def is now" in line]


def test_the_careful_player_breaks_a_tough_enemys_armour_once():
    # Weapon 20 against defence 14 leaves 6 a point of attack; broken to 7 it leaves 13: the fight halves.
    wall = enemy(max_hp=30000, speed=10)
    fight = _fight([_breaker()], [wall], policy=sim.careful(revive=False, heal_below=0))
    fight.trace = True
    fight.MAX_TICKS = 15 * 90
    fight.run()
    assert len(_breaks(fight)) == 1 and wall.phys_def == 7    # once, and never again on the same enemy
    assert (id(wall), "phys_def") in fight.broken
    first = next(line for line in fight.log if "  Steiner " in line and "->" in line)
    assert "Armour Break" in first                            # before any swing: that is when it pays most


def test_a_break_is_not_spent_where_it_cannot_pay():
    # an enemy one blow from falling: breaking it would only waste the turn
    nearly_down = enemy(max_hp=30000, speed=10)
    nearly_down.hp = 60
    fight = _fight([_breaker()], [nearly_down], policy=sim.careful(revive=False, heal_below=0))
    fight.trace = True
    fight.run()
    assert not _breaks(fight)
    # no MP for it: it is not chosen
    dry = _breaker()
    dry.mp = 3
    fight = _fight([dry], [enemy(max_hp=30000, speed=10)], policy=sim.careful(revive=False, heal_below=0))
    fight.trace = True
    fight.MAX_TICKS = 15 * 40
    fight.run()
    assert not _breaks(fight)
    assert len([line for line in fight.log if "Steiner Attack ->" in line]) >= 3    # ... he swings instead
    # and the careless player never uses one
    fight = _fight([_breaker()], [enemy(max_hp=30000, speed=10)], policy=sim.careless())
    fight.trace = True
    fight.MAX_TICKS = 15 * 40
    fight.run()
    assert not _breaks(fight)


def test_a_fighter_with_the_blood_sword_heals_as_it_hits():
    steiner = player(name="Steiner", char="steiner", moves=[Move("Attack", 6, physical=True)])
    steiner.hp = 300
    wall = enemy(max_hp=30000, speed=1, strength=0, level=1, moves=[Move("Peck", 8, power=0, physical=True)])
    fight = _fight([steiner], [wall], timing=F.Timing(mode="together"))
    fight.MAX_TICKS = 15 * 30
    fight.run()
    assert steiner.hp > 300 + 150                              # more than one blow's worth came back


def test_the_careful_player_heals_and_revives_and_the_careless_one_does_not():
    def run(policy):
        party = [player(), player(name="Steiner", char="steiner")]
        fight = _fight(party, [enemy(max_hp=6000)], policy=policy, bag={"Hi-Potion": 9, "Phoenix Down": 3}, seed=4)
        return fight.run()
    careful, careless = run(sim.careful()), run(sim.careless())
    assert careful.items_used.get("Hi-Potion", 0) > 0
    assert not careless.items_used


def test_an_empty_bag_is_never_drawn_from():
    party = [player(), player(name="Steiner", char="steiner")]
    result = _fight(party, [enemy(max_hp=6000)], policy=sim.careful(), bag={}).run()
    assert not result.items_used


def test_an_actions_length_comes_from_the_move_then_the_character_then_the_kind():
    timing = F.Timing()
    swing, spell = Move("Attack", 1, physical=True), Move("Aero", 9, power=34)
    assert timing.of(player(char="steiner"), swing) == (35, 24)              # measured in the game
    assert timing.of(player(char="freya"), swing) == (55, 35)
    assert timing.of(player(char="vivi"), swing) == (timing.attack, timing.attack_hit)
    # an enemy's attack that was timed in the game carries its own length, by name
    assert timing.of(enemy(), Move("Tail", 8, power=29, physical=True)) == F.MEASURED["Tail"] == (63, 33)
    assert timing.of(enemy(), spell) == F.MEASURED["Aero"] == (139, 110)
    # one that was not falls back to its kind
    assert timing.of(enemy(), Move("Bite", 8, power=20, physical=True)) == (timing.enemy_attack, timing.enemy_attack_hit)
    assert timing.of(enemy(), Move("Thundaga", 9, power=60)) == (timing.enemy_skill, timing.enemy_skill_hit)
    # a move's own numbers win over both (a retune can set them)
    assert timing.of(enemy(), Move("Aera", 9, power=40, ticks=176, hit_ticks=139)) == (176, 139)
    assert timing.of(enemy(), Move("Slow thing", 9, ticks=100)) == (100, 60)  # no hit time given: three fifths
    # a Jump is two actions: the take-off (in the air at its end) and the spear coming down
    freya = player(char="freya")
    assert timing.of(freya, Move("Jump", 0, target="self", physical=True)) == (37, 37)
    assert timing.of(freya, Move("Jump landing", 48, physical=True)) == (49, 9)
    assert timing.of(freya, Move("Potion", 69, power=15, item="Potion")) == (97, 47)


def test_the_partys_skills_that_were_timed_in_the_game_carry_their_own_lengths():
    timing, freya, steiner = F.Timing(), player(char="freya"), player(char="steiner")
    # recorded on 2026-12-09: Reis's Wind is long, Lancer short, Armour Break the longest
    assert timing.of(freya, Move("Reis's Wind", 12, target="all_allies")) == F.MEASURED_SKILLS["Reis's Wind"] == (133, 107)
    assert timing.of(freya, Move("Lancer", 39, power=20)) == (62, 43)
    assert timing.of(steiner, Move("Armour Break", 33)) == (147, 100)
    assert timing.of(steiner, Move("Minus Strike", 26)) == (60, 35)
    # a skill nobody timed still runs on the estimate, and an enemy of the same name is not a party member
    assert timing.of(steiner, Move("Mental Break", 35)) == (timing.skill, timing.skill_hit)
    assert timing.of(enemy(), Move("Lancer", 39, power=20)) == (timing.enemy_skill, timing.enemy_skill_hit)
    # a move's own numbers still win
    assert timing.of(freya, Move("Lancer", 39, power=20, ticks=80, hit_ticks=50)) == (80, 50)


def test_the_blow_lands_at_its_own_time_inside_the_animation():
    foe = enemy(max_hp=30000, speed=1)
    fight = _fight([player(char="steiner", name="Steiner", speed=50)], [foe])
    fight.trace = True
    fight.MAX_TICKS = 400
    fight.run()
    first = next(line for line in fight.log if "Attack ->" in line)
    # speed 50: the gauge is 1600, 40 a tick. Think 8 ticks, then Steiner's swing lands 24 ticks in.
    landed = round(float(first.split("s")[0]) * F.TPS)
    assert 24 + 8 <= landed <= 24 + 8 + 40 + 2


def _reacting_enemy(**kw):
    heal = Move("White Wind", 30, target="all_allies")
    return enemy(max_hp=1470, mp=602, max_mp=602, speed=1, strength=0, level=1,
                 moves=[Move("Peck", 8, power=0, physical=True)],
                 reactions=[{"move": heal, "hp_below": 183, "mp": 14, "once": True, "used": False}], **kw)


def test_an_enemy_answers_a_blow_once_when_it_is_low():
    foe = _reacting_enemy()
    foe.hp = 200
    fight = _fight([player(strength=99, weapon_power=14, speed=50)], [foe])
    fight.trace = True
    fight.MAX_TICKS = 15 * 120
    fight.run()
    answers = [line for line in fight.log if "answers with White Wind" in line]
    heals = [line for line in fight.log if "White Wind ->" in line and "+490" in line]
    assert len(answers) == 1 and len(heals) == 1              # once, for a third of its HP
    # ... and only once: it was beaten back under the threshold a second time and fell without another
    assert foe.hp == 0 and fight.log.index(answers[0]) < len(fight.log) - 4


def test_a_reaction_waits_for_the_threshold_and_needs_the_mp():
    healthy = _reacting_enemy()
    fight = _fight([player(strength=1, weapon_power=1, speed=50)], [healthy])
    fight.trace = True
    fight.MAX_TICKS = 15 * 20
    fight.run()
    assert not [line for line in fight.log if "answers with" in line]
    dry = _reacting_enemy()
    dry.hp, dry.mp = 200, 5
    fight = _fight([player(strength=99, weapon_power=14, speed=50)], [dry])
    fight.trace = True
    fight.MAX_TICKS = 15 * 20
    fight.run()
    assert not [line for line in fight.log if "answers with" in line]


def _swallower(chance=1.0, **kw):
    gulp = Move("Swallow", 106, target="one_foe")
    return enemy(max_hp=30000, speed=1, strength=0, level=1, moves=[Move("Peck", 8, power=0, physical=True)],
                 reactions=[{"move": gulp, "hp_below": None, "chance": chance, "mp": 0, "once": False,
                             "used": False, "at": "attacker", "spare_last": True}], **kw)


def test_a_roll_reaction_lands_on_whoever_hit_it_but_never_on_the_last_one_standing():
    # Gauges from zero (back_attack), so the order is known: Quick strikes at tick 83, Slow at 92, and the
    # answer to Quick's blow lands after both. Slow's blow is answered too (two were standing then), but by
    # the time that answer lands Slow is the last one standing, and is spared.
    quick, slow = player(name="Quick", speed=50), player(name="Slow", char="steiner", speed=45)
    fight = _fight([quick, slow], [_swallower()], timing=F.Timing(mode="together"), back_attack=True)
    fight.trace = True
    fight.MAX_TICKS = 15 * 60
    fight.run()
    assert quick.removed and not slow.removed
    assert len([line for line in fight.log if "answers with Swallow" in line]) == 2
    assert fight.result.turns.get("Slow", 0) >= 3            # ... and fights on alone, never taken
    # It is the one who struck, not whoever the dice would pick: three stand, only the middle one is fast.
    for seed in range(8):
        trio = [player(name="A", speed=1), player(name="Striker", speed=50), player(name="C", speed=1)]
        fight = _fight(trio, [_swallower()], seed=seed, timing=F.Timing(mode="together"), back_attack=True)
        fight.MAX_TICKS = 83 + 125 + 5                       # the striker's first blow, and its answer played out
        fight.run()
        assert [p.name for p in trio if p.removed] == ["Striker"]


def test_a_roll_reaction_fires_about_as_often_as_its_chance():
    taken = 0
    for seed in range(200):
        quick, slow = player(name="Quick", speed=50), player(name="Slow", char="steiner", speed=1)
        fight = _fight([quick, slow], [_swallower(chance=0.25)], seed=seed, timing=F.Timing(mode="together"),
                       back_attack=True)
        fight.trace = True
        fight.MAX_TICKS = 90                                 # time for exactly one blow from Quick
        fight.run()
        assert len([line for line in fight.log if "Attack ->" in line]) == 1
        taken += any("answers with Swallow" in line for line in fight.log)
    assert 30 <= taken <= 70                                 # 1 in 4 of 200


# ------------------------------------------------------------------------------------------ the report
def _scenario(foes, bag=None, label="test"):
    return sim.Scenario(party=[player(), player(name="Steiner", char="steiner", strength=30, max_hp=1134)],
                        enemies=foes, statuses=TABLE, item_moves=ITEMS, bag=bag or {}, label=label)


def test_simulate_never_wears_down_its_templates():
    sc = _scenario([enemy()])
    sim.simulate(sc, sim.careless(), n=20, seed=1)
    assert sc.party[0].hp == sc.party[0].max_hp and sc.enemies[0].hp == sc.enemies[0].max_hp
    assert not sc.party[0].statuses


def test_a_harder_enemy_lowers_the_win_rate():
    easy = sim.simulate(_scenario([enemy(max_hp=600)]), sim.careless(), n=60, seed=2)
    hard = sim.simulate(_scenario([enemy(max_hp=4000, strength=40)]), sim.careless(), n=60, seed=2)
    assert easy.win_rate == 1.0 and hard.win_rate < 0.2


def test_the_report_names_what_it_could_not_simulate_and_what_it_guessed():
    odd = enemy(moves=[Move("Head Attack", 8, power=31, physical=True), Move("Maelstrom", 93, rate=50)],
                deck_known=False, unused=("Transfer",))
    text = sim.simulate(_scenario([odd]), sim.careless(), n=30, seed=5).text()
    assert "NOT SIMULATED" in text and "Maelstrom" in text
    assert "GUESSED" in text and "Mistodon" in text
    assert "NEVER USED HERE" in text and "Transfer" in text


def test_a_run_of_fights_carries_wounds_and_the_bag_forward():
    fights = [_scenario([enemy()], bag={"Hi-Potion": 6}, label=f"fight {i}") for i in (1, 2, 3)]
    path = sim.run_path(fights, sim.careful(), n=40, seed=6)
    assert path.reached[0] >= path.reached[1] >= path.reached[2]
    assert all(left <= 6 for left in path.bag_left.get("Hi-Potion", []))
    alone = sim.simulate(fights[0], sim.careful(), n=40, seed=6)
    assert path.reached[2] / 40 <= alone.win_rate


def test_between_fights_a_potion_restores_ten_times_its_power():
    hurt = player(hp=100)
    bag = sim.Bag({"Hi-Potion": 5})
    spent = sim.careful().rest_between([hurt], bag, ITEMS)
    assert spent == {"Hi-Potion": 2} and hurt.hp == 700       # 100 + 2 x 300, then above the 70% line


# ------------------------------------------------------------------------------------------ phases
def test_an_enemy_under_a_phases_line_draws_from_that_phases_attacks():
    peck, gust, storm = (Move("Peck", 8, power=10, physical=True), Move("Gust", 9, power=20),
                         Move("Storm", 9, power=40))
    boss = enemy(max_hp=1000, moves=[peck])
    assert boss.deck() == [peck]                                           # no phases: its own attacks
    boss.phases = [{"hp_below": 500, "moves": [gust]}, {"hp_below": 200, "moves": [storm]}]
    assert boss.deck() == [peck]                                           # at full HP
    boss.hp = 500
    assert boss.deck() == [peck]                                           # ON the line is not under it
    boss.hp = 499
    assert boss.deck() == [gust]
    boss.hp = 199
    assert boss.deck() == [storm]                                          # the lowest line it is under wins


def test_the_fight_uses_the_phases_attacks_once_the_enemy_is_under_the_line():
    peck, storm = Move("Peck", 8, power=0, physical=True), Move("Storm", 8, power=0, physical=True)
    boss = enemy(max_hp=30000, speed=30, strength=0, level=1, moves=[peck])
    boss.phases = [{"hp_below": 15000, "moves": [storm]}]
    fight = _fight([player(), player(name="Steiner", char="steiner")], [boss], timing=F.Timing(mode="together"))
    fight.trace = True
    fight.MAX_TICKS = 15 * 30
    fight.run()
    assert any("Peck" in line for line in fight.log) and not any("Storm" in line for line in fight.log)
    boss.hp = 14000
    fight = _fight([player(), player(name="Steiner", char="steiner")], [boss], timing=F.Timing(mode="together"))
    fight.trace = True
    fight.MAX_TICKS = 15 * 30
    hp = boss.hp
    fight.run()
    boss.hp = hp
    assert any("Storm" in line for line in fight.log) and not any("Peck" in line for line in fight.log)


def test_the_careful_player_weighs_an_enemy_by_the_attacks_it_has_now():
    peck, storm = Move("Peck", 8, power=12, physical=True), Move("Storm", 8, power=60, physical=True)
    boss = enemy(max_hp=30000, moves=[peck])
    boss.phases = [{"hp_below": 15000, "moves": [storm]}]
    fight = _fight([player(), player(name="Steiner", char="steiner")], [boss], policy=sim.careful())
    calm = sim.careful()._threat(fight, boss, random.Random(1))
    boss.hp = 14000
    angry = sim.careful()._threat(fight, boss, random.Random(1))
    assert calm > 0 and angry > calm * 3                                   # the phase's attack, not its first ones
    heavy = Move("Storm", 8, power=60, physical=True)
    heavy.weight = 2.0                                                     # odds are shares of the deck it has NOW
    boss.phases = [{"hp_below": 15000, "moves": [heavy]}]
    assert sim.careful()._threat(fight, boss, random.Random(1)) == pytest.approx(angry, rel=0.01)


# ------------------------------------------------------------------------------------------ cures
DROPS = Move("Eye Drops", 73, target="one_ally", item="Eye Drops", statuses=("Blind",))
REMEDY = Move("Remedy", 73, target="one_ally", item="Remedy", statuses=("Venom", "Silence", "Blind", "Poison"))
CURES = dict(ITEMS, **{"Eye Drops": DROPS, "Remedy": REMEDY})


def _blinded(**kw):
    who = player(**kw)
    who.statuses["Blind"] = [None, 0]
    return who


def test_a_cure_item_takes_its_statuses_off_and_misses_where_there_is_none():
    out = rules.perform(player(), _blinded(), DROPS, Dice(0))
    assert out.cure == ("Blind",) and not out.miss
    assert rules.perform(player(), player(), DROPS, Dice(0)).miss          # nothing to cure: the item "misses"
    poisoned = player()
    poisoned.statuses["Poison"] = [None, 0]
    assert rules.perform(player(), poisoned, DROPS, Dice(0)).miss          # Eye Drops do not cure Poison
    assert rules.perform(player(), poisoned, REMEDY, Dice(0)).cure == ("Poison",)


def test_blindness_halves_a_weapons_chance_to_hit():
    swing, foe = Move("Attack", 1, physical=True), enemy(phys_evade=0)
    # hit chance 100, halved to 50 by Blind: a roll of 49 hits, a roll of 50 misses
    assert not rules.perform(_blinded(), foe, swing, Dice([49, 99, 0, 0, 99])).miss
    assert rules.perform(_blinded(), foe, swing, Dice([50, 99, 0, 0, 99])).miss
    assert not rules.perform(player(), foe, swing, Dice([50, 99, 0, 0, 99])).miss


def _cure_fight(policy, bag):
    wall = enemy(max_hp=30000, speed=1, strength=0, level=1, moves=[Move("Wait", 8, power=0, physical=True)])
    fight = sim.Fight([_blinded()], [wall], policy=policy, statuses=TABLE, bag=sim.Bag(bag), rng=random.Random(3),
                      item_moves=CURES, timing=F.Timing(mode="together"))
    fight.MAX_TICKS = 15 * 40
    return fight, fight.run()


def test_the_careful_player_cures_blindness_with_the_plainest_item_and_the_careless_one_does_not():
    fight, result = _cure_fight(sim.careful(), {"Eye Drops": 2, "Remedy": 2})
    assert result.items_used == {"Eye Drops": 1}                           # one, and not the Remedy
    assert "Blind" not in fight.party[0].statuses
    fight, result = _cure_fight(sim.careful(), {"Remedy": 2})
    assert result.items_used == {"Remedy": 1}                              # ... unless it is all there is
    fight, result = _cure_fight(sim.careful(), {})
    assert not result.items_used and "Blind" in fight.party[0].statuses    # nothing in the bag: still blind
    fight, result = _cure_fight(sim.careless(), {"Eye Drops": 2})
    assert not result.items_used and "Blind" in fight.party[0].statuses


def test_blindness_outlasts_the_fight_and_regen_does_not():
    who = _blinded()
    who.statuses["Regen"] = [None, 0]
    wall = enemy(max_hp=30000, speed=1, strength=0, level=1, moves=[Move("Wait", 8, power=0, physical=True)])
    fight = sim.Fight([who], [wall], policy=sim.careless(), statuses=TABLE, bag=sim.Bag({}), rng=random.Random(3),
                      item_moves=CURES)
    fight.MAX_TICKS = 30
    fight.run()                                                            # a new fight begins with this party
    assert "Blind" in who.statuses and "Regen" not in who.statuses


def test_between_fights_a_lasting_status_is_cured_from_the_bag():
    who, bag = _blinded(), sim.Bag({"Eye Drops": 1})
    for policy in (sim.careful(), sim.careless()):                         # in the menu anyone who has it uses it
        who.statuses["Blind"] = [None, 0]
        bag.items["Eye Drops"] = 1
        assert policy.rest_between([who], bag, CURES) == {"Eye Drops": 1}
        assert "Blind" not in who.statuses and not bag.count("Eye Drops")
    who.statuses["Blind"] = [None, 0]
    assert sim.careful().rest_between([who], bag, CURES) == {} and "Blind" in who.statuses


# ------------------------------------------------------------------------------------------ real data
def _can_read_install() -> bool:
    try:
        from ff9mapkit.battle.sim import data
        data.status_table()
        data.scene("FR_R005")
        return True
    except Exception:                                         # noqa: BLE001 -- no install / no UnityPy: skip
        return False


needs_install = pytest.mark.skipif(not _can_read_install(), reason="needs the FF9 install + UnityPy")


@needs_install
def test_a_party_member_is_built_from_the_installs_own_tables():
    from ff9mapkit.battle.sim import data
    bare = data.member("freya", 22)
    # ff9level: speed = base + lv/10, strength = base + lv*3/10, HP = BonusHP[lv] x strength / 50
    assert (bare.speed, bare.strength, bare.magic, bare.spirit) == (22, 26, 22, 25)
    assert (bare.max_hp, bare.max_mp) == (982, 78)
    armed = data.member("freya", 22, equipment={"weapon": "MythrilSpear"})
    assert armed.weapon_power == 20 and armed.max_hp == bare.max_hp
    with pytest.raises(data.SimDataError, match="cannot equip"):
        data.member("freya", 22, equipment={"weapon": "MythrilSword"})


@needs_install
def test_a_stock_scene_becomes_fighters_with_their_scripts_odds():
    from ff9mapkit.battle.sim import data
    (griffin,) = data.formation("FR_R005", 0)
    assert griffin.max_hp == 1470 and griffin.level == 16 and not griffin.is_player
    assert griffin.deck_known and {m.name for m in griffin.moves} == {"Tail", "Aero", "Aera"}
    assert not griffin.unused                                # White Wind is its low-HP reaction, not "held back"
    (mistodon,) = data.formation("AT_E040A", 0)
    assert "Transfer" in mistodon.unused                     # a condition the simulator does not read: listed
    assert all(m.target == "one_foe" for m in griffin.moves)


@needs_install
def test_a_member_stands_in_the_row_the_game_puts_them_in():
    from ff9mapkit.battle.sim import data
    # CharacterParameters.csv DefaultRow: Freya starts in the BACK row (seen in the game: her Javelin did half)
    assert data.default_row("freya") == "back" and data.default_row("steiner") == "front"
    assert data.member("freya", 22).row == 0 and data.member("steiner", 22).row == 1
    assert data.member("freya", 22, row="front").row == 1
    with pytest.raises(data.SimDataError, match="front"):
        data.member("freya", 22, row="middle")


@needs_install
def test_a_low_hp_reaction_is_read_from_the_enemys_script():
    from ff9mapkit.battle.sim import data
    (griffin,) = data.formation("FR_R005", 0)
    # the Griffin's Counter function: once, when hit under an eighth of its HP with 14 MP, White Wind
    (reaction,) = griffin.reactions
    assert (reaction["move"].name, reaction["hp_below"], reaction["mp"], reaction["once"]) == ("White Wind", 183, 14, True)
    assert reaction["move"].target == "all_allies" and "White Wind" not in griffin.unused
    # a retune can take it away, or set another
    (plain,) = data.formation("FR_R005", 0, retune={"Griffin": {"reactions": []}})
    assert not plain.reactions
    (early,) = data.formation("FR_R005", 0, retune={"Griffin": {"reactions": [{"attack": 3, "hp_share": 0.5}]}})
    assert early.reactions[0]["hp_below"] == 735 and early.reactions[0]["once"]
    with pytest.raises(data.SimDataError, match="hp_share"):
        data.formation("FR_R005", 0, retune={"Griffin": {"reactions": [{"attack": 3}]}})


@needs_install
def test_a_roll_reaction_is_read_from_the_enemys_script():
    from ff9mapkit.battle.sim import data
    (zuu,) = data.formation("GT_R000", 0)
    # the Zuu's Counter function, in its order: 1 in 8 White Wind on itself (14 MP); else 1 in 4 Swallow on
    # whoever hit it, never the last one standing. Seen in the game: it took Steiner out of a recorded fight.
    wind, swallow = zuu.reactions
    assert (wind["move"].name, wind["chance"], wind["mp"], wind["hp_below"], wind["once"]) ==         ("White Wind", 0.125, 14, None, False)
    assert (swallow["move"].name, swallow["chance"], swallow["at"], swallow["spare_last"]) ==         ("Swallow", 0.25, "attacker", True)
    assert swallow["move"].script == 106 and not zuu.unused
    assert any("Swallow" in note for note in zuu.simplified)   # its script has a condition the reader skips
    report = sim.simulate(sim.Scenario(
        party=[data.member("freya", 22), data.member("steiner", 22)], enemies=[zuu],
        statuses=data.status_table(), item_moves=data.item_moves(), bag={}, label="zuu"), sim.careless(), n=20)
    assert "SIMPLIFIED" in report.text() and "Swallow" in report.text()


@needs_install
def test_a_retune_can_give_an_enemy_a_phase():
    from ff9mapkit.battle.sim import data
    retune = {"Griffin": {"max_hp": 2000, "attacks": {2: {"power": 50}},
                          "phases": [{"hp_share": 0.5, "attacks": {2: 3, 0: 1}}]}}
    (griffin,) = data.formation("FR_R005", 0, retune=retune)
    (phase,) = griffin.phases
    assert phase["hp_below"] == 1000                                       # half of the HP it fights with
    assert {m.name: (m.weight, m.power) for m in phase["moves"]} == {"Aera": (3.0, 50), "Tail": (1.0, 29)}
    with pytest.raises(data.SimDataError):
        data.formation("FR_R005", 0, retune={"Griffin": {"phases": [{"hp_share": 0.5, "attacks": {99: 1}}]}})
    with pytest.raises(data.SimDataError):
        data.formation("FR_R005", 0, retune={"Griffin": {"phases": [{"hp_share": 1.5, "attacks": {0: 1}}]}})


@needs_install
def test_the_cure_items_read_what_they_cure_from_the_games_table():
    from ff9mapkit.battle.sim import data
    items = data.item_moves()
    assert (items["Eye Drops"].script, items["Eye Drops"].statuses) == (73, ("Blind",))
    assert set(items["Antidote"].statuses) == {"Venom", "Poison"}
    assert {"Blind", "Poison", "Silence"} <= set(items["Remedy"].statuses)
    assert items["Potion"].script == 69 and not items["Potion"].statuses


@needs_install
def test_a_retune_changes_the_fighter_before_the_fight():
    from ff9mapkit.battle.sim import data
    (griffin,) = data.formation("FR_R005", 0, retune={"Griffin": {"max_hp": 2000, "attacks": {0: {"power": 40}}}})
    assert (griffin.max_hp, griffin.hp) == (2000, 2000)
    assert next(m for m in griffin.moves if m.name == "Tail").power == 40


@needs_install
def test_an_enemys_party_wide_attack_lands_on_the_players():
    from ff9mapkit.battle.sim import data
    mistodon = data.formation("AT_E040A", 0)[0]
    mist = next(m for m in mistodon.moves if m.name == "Mist")
    assert mist.target == "all_foes" and "Sleep" in mist.statuses


@needs_install
def test_a_scenario_file_runs_end_to_end(tmp_path, capsys):
    from ff9mapkit import cli
    path = tmp_path / "griffin.toml"
    path.write_text('''
label = "a Griffin"
[bag]
"Hi-Potion" = 5
[[party]]
who = "freya"
level = 22
equipment = { weapon = "MythrilSpear" }
moves = ["Attack", "Lancer"]
[[party]]
who = "steiner"
level = 22
equipment = { weapon = "MythrilSword" }
[[fight]]
scene = "FR_R005"
formation = 0
''', encoding="utf-8")
    assert cli.main(["battle-sim", str(path), "--tries", "20", "--seed", "1"]) == 0
    out = capsys.readouterr().out
    assert "careful player" in out and "careless player" in out and "won" in out
    assert cli.main(["battle-sim", str(path), "--trace", "--seed", "1"]) == 0
    assert "blow by blow" in capsys.readouterr().out


def test_a_broken_scenario_file_is_a_clear_error(tmp_path, capsys):
    from ff9mapkit import cli
    path = tmp_path / "empty.toml"
    path.write_text('label = "nothing"\n', encoding="utf-8")
    assert cli.main(["battle-sim", str(path)]) == 2
    assert "no [[party]] member" in capsys.readouterr().err
