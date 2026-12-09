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
    result = _fight([quick, slow], [wall]).run()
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
    assert "White Wind" in griffin.unused                    # the script keeps it for a condition
    assert all(m.target == "one_foe" for m in griffin.moves)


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
