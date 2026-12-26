"""Every story of a hub with its own levels, gear, items and gil (`[hub] own_things = true`, ff9mapkit/things.py): whole hubs,
built and played. What a command does to a save goes by the engine's rules as they were read (``_playthrough.Game``). The test
room of studies/own-things plays the same trade on random saves, and is what tries it in the game."""
from __future__ import annotations

import random
import re

import pytest

from ff9mapkit import campaign, home, journey, rearrange, things
from ff9mapkit.eb import EbScript, disasm as D

from ._playthrough import NOTHING, Built, stand_in
from .test_home_hub import AERIE, KEEPER, MENU, VILLAGE, _own_hub, _play, _stories
from .test_journey_doors import BODY, DOOR
from .test_journeystart import _campaign, _write
from .test_startcard import FREYA, GARNET, HUB_ID, ROWS, STEINER, VIVI, ZIDANE, _aerie, _lint, _village

ON = "own_things = true\n"
ANEW = "Yes, start over"
OUT = 351                                                               # a room of the original game
POTION, ETHER, MOONSTONE, ORB = 236, 238, things.MOONSTONE, 300          # 300 is a key item
GENJI = {109, 146, 189}                                                 # the gloves, the helmet and the armor
SETS_OUT = ('\n[[on_entry]]\nlevels = { freya = 22, steiner = 22 }\nitems = [["Potion", 10]]\ngil = 2500\ntop_up = true\n'
            'flag = 8712\n[on_entry.equip]\nfreya = { weapon = "Partisan" }\n')


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    stand_in(monkeypatch)


def _hub(root, *, lift="", rows=ROWS, extra="", keys=ON):
    """A hub with its keeper and two stories: Highgale (Freya and Steiner) and the village (Zidane)."""
    _aerie(root, extra={"LIFT": lift})
    _village(root)
    return _own_hub(root, rows, KEEPER.format("keeper", 0) + MENU + extra, keys=keys)


def _things(g, *people) -> dict:
    """What the player has, and how those people are."""
    return {"gil": g.gil, "bag": dict(g.bag), **{
        who: (g.level(who), g.exp.get(who, 16 * (g.level(who) - 1) ** 2), g.points(who), list(g.gear.get(who, [NOTHING] * 5)))
        for who in people or range(12)}}


def _have(g, **kw) -> Built:
    """Give the player a save far into some game."""
    g.gil, g.bag = kw.get("gil", 48210), dict(kw.get("bag", {POTION: 60, ETHER: 9, 31: 1, ORB: 1}))
    for who, (level, gear) in kw.get("people", {ZIDANE: (40, (5, 118, 90, 158, 200)), FREYA: (38, (36, 141, 105, 182, 201))}).items():
        g._set_level(who, level)
        g.gear[who], (g.hp[who], g.mp[who]) = list(gear), g.most(who)
    return g


def _new_game(*cast) -> dict:
    return {"gil": 500, "bag": dict(things.BAG),
            **{who: (1, 0, (150, 28), list(things.GEAR_OF[who])) for who in cast}}


# ---------------------------------------------------------------- the stories
def test_each_story_has_its_own(tmp_path):
    g = _have(_play(_hub(tmp_path, lift=SETS_OUT)))
    own = _things(g)
    g.talk(AERIE, "Begin")                               # as a New Game that starts in its first room would begin
    assert (g.at, g.level(FREYA), g.level(STEINER), g.gil, g.bag) == (
        6000, 22, 22, 2500, {**things.BAG, POTION: 10, things.GEAR_OF[FREYA][0]: 1})
    assert g.gear[FREYA] == [33, *things.GEAR_OF[FREYA][1:]] and g.gear[STEINER] == list(things.GEAR_OF[STEINER])
    assert _things(g)[ZIDANE] == own[ZIDANE], "he is not in this story, so he stays as he is"
    g.gil, g.bag[ETHER], g.hp[FREYA] = 90, 5, 77
    g._set_level(STEINER, 25)
    left = _things(g)
    g.enter(HUB_ID, 0)
    assert _things(g) == left and g.party == [ZIDANE], "coming home trades nothing, or abilities would go off"
    g.talk(VILLAGE)
    assert (g.at, _things(g, ZIDANE)) == (6100, _new_game(ZIDANE))
    assert _things(g)[FREYA] == left[FREYA]
    g.gil, g.bag = 1, {POTION: 1}
    g.enter(HUB_ID, 0).talk(AERIE, "Continue")
    assert g.at == 6000 and {k: v for k, v in _things(g).items() if k != ZIDANE} == {k: v for k, v in left.items() if k != ZIDANE}
    g.enter(HUB_ID, 0).talk(VILLAGE, "Continue")
    assert (g.gil, g.bag) == (1, {POTION: 1})


def test_going_back_into_the_same_story_changes_nothing(tmp_path):
    """What lies on its shelf is from the last time the player left it for another one."""
    g = _have(_play(_hub(tmp_path))).talk(AERIE, "Begin")
    g.enter(HUB_ID, 0).talk(VILLAGE)
    g.enter(HUB_ID, 0).talk(AERIE, "Continue")
    g.gil, g.bag[ETHER] = 777, 40
    g.enter(HUB_ID, 0)
    here = _things(g)
    assert _things(g.talk(AERIE, "Continue")) == here


def test_starting_over_begins_with_new_things(tmp_path):
    g = _have(_play(_hub(tmp_path, lift=SETS_OUT))).talk(AERIE, "Begin")
    g.gil, g.bag = 90000, {ETHER: 99}
    g._set_level(FREYA, 60)
    g.enter(HUB_ID, 0).talk(AERIE, "Start over", ANEW)
    assert g.shown[-1][0] == home.OWN_WORDS["again"] and "everything you have in it" in g.shown[-1][0]
    assert (g.gil, g.bag[POTION], g.bag[ETHER], g.level(FREYA)) == (2500, 10, 2, 22)


def test_what_it_says_can_be_the_hubs_own_words(tmp_path):
    g = _play(_hub(tmp_path, keys=ON + 'words = { again = "Sure?" }\n')).talk(AERIE, "Begin")
    g.enter(HUB_ID, 0).talk(AERIE, "Start over", ANEW)
    assert g.shown[-1][0] == "Sure?"


def _shake(g, dice) -> None:
    """Anything may happen while the player is somewhere."""
    for who in dice.sample(range(12), 6):
        g._set_level(who, dice.randint(1, 99))
        g.exp[who] += dice.randint(0, 15)
        g.gear[who] = [dice.choice([NOTHING, dice.randrange(200)]) for _ in range(5)]
        g.hp[who], g.mp[who] = dice.randint(0, g.most(who)[0]), dice.randint(0, g.most(who)[1])
    g.bag = {i: dice.randint(1, 99) for i in dice.sample(range(NOTHING), 40) if i != MOONSTONE}
    g.bag.update(dict.fromkeys(dice.sample(range(256, 512), 6), 1))
    g.gil = dice.choice([0, 1, 9999999, dice.randint(0, 200000)])


@pytest.mark.parametrize("seed", range(2))
def test_stories_never_mix(tmp_path, seed):
    """Thirty random visits, against a list kept here. Everybody whom a start doesn't name is as in the story before."""
    dice, had, left = random.Random(seed), {}, None
    g = _have(_play(_hub(tmp_path)))
    for _ in range(30):
        name, sid = dice.choice([(AERIE, "aerie"), (VILLAGE, "village")])
        _shake(g, dice)
        now, here = _things(g), left                     # whose things those are
        had[here] = now
        started = name == VILLAGE if sid not in had else dice.random() < 0.2
        if sid not in had:
            g.talk(name, *(["Begin"] if name == AERIE else []))
            started = True
        else:
            g.talk(name, *(["Start over", ANEW] if started else ["Continue"]))
        cast = [FREYA, STEINER] if name == AERIE else [ZIDANE]
        assert _things(g) == ({**now, **_new_game(*cast)} if started else had[sid]), (name, started, here)
        left = sid
        g.enter(HUB_ID, 0)


def test_the_player_never_has_both_sets_at_once(tmp_path, monkeypatch):
    """Two Genji pieces from home and the third from a story, for a moment, would be an achievement."""
    seen = []

    def look(g):
        there = {i for i in g.bag if g.bag[i] > 0} | {i for gear in g.gear.values() for i in gear}
        seen.append(len(GENJI & there))
        return there
    for name in ("_add_item", "_wear"):
        was = getattr(Built, name)
        monkeypatch.setattr(Built, name, lambda g, *a, was=was: (was(g, *a), look(g))[0])
    g = _have(_play(_hub(tmp_path)), bag={109: 1}, people={FREYA: (40, (36, 146, 103, 178, NOTHING)), ZIDANE: (3, [1] * 5)})
    g.talk(AERIE, "Begin").enter(HUB_ID, 0).talk(VILLAGE)
    g.bag, g.gear[ZIDANE] = {5: 1}, [1, 112, 88, 189, NOTHING]
    g.enter(HUB_ID, 0).talk(AERIE, "Continue")
    g.gear[FREYA], g.bag = [36, 146, 109, 178, NOTHING], {}
    g.enter(HUB_ID, 0).talk(VILLAGE, "Continue")
    g.enter(HUB_ID, 0).talk(AERIE, "Continue")
    assert g.gear[FREYA] == [36, 146, 109, 178, NOTHING] and max(seen) == 2


def test_moonstones_in_the_bag_never_move(tmp_path, monkeypatch):
    """The engine counts one more every time a script adds one, and four are an achievement. Wearing one counts nothing."""
    added = []
    was = Built._add_item
    monkeypatch.setattr(Built, "_add_item", lambda g, item, n: (added.append((item, n)), was(g, item, n))[1])
    g = _have(_play(_hub(tmp_path)), bag={MOONSTONE: 3}, people={FREYA: (40, (36, 141, 105, 182, MOONSTONE)), ZIDANE: (9, [1] * 5)})
    g.talk(AERIE, "Begin")
    assert g.bag[MOONSTONE] == 4 and g.gear[FREYA][4] == NOTHING          # hers came off
    assert [n for item, n in added if item == MOONSTONE] == [1], "that one is CharacterEquipment.Change, which counts one less too"
    g.enter(HUB_ID, 0).talk(VILLAGE)
    g.enter(HUB_ID, 0).talk(AERIE, "Continue")
    assert g.bag[MOONSTONE] == 4
    g.enter(HUB_ID, 0).talk(VILLAGE, "Continue")
    g.bag[MOONSTONE] = 1                                 # sold, and the other story's shelf says four
    g.enter(HUB_ID, 0).talk(AERIE, "Continue")
    assert g.bag[MOONSTONE] == 1 and len([1 for item, _n in added if item == MOONSTONE]) == 1


def test_a_save_whose_extra_file_is_gone(tmp_path):
    """The lists are only in Memoria's own save file. Without them the player keeps what they carry."""
    g = _have(_play(_hub(tmp_path))).talk(AERIE, "Begin")
    g.enter(HUB_ID, 0).talk(VILLAGE)
    g.gil = 123
    g.enter(HUB_ID, 0)
    g.lists.clear()
    here = _things(g)
    assert _things(g.talk(AERIE, "Continue")) == here
    g.enter(HUB_ID, 0).talk(VILLAGE, "Continue")
    assert g.gil == 123


def test_a_save_from_before_the_hub_did_this(tmp_path):
    """The option comes on while a story is under way: it goes on with what the player has."""
    path = _hub(tmp_path, keys="")
    g = _have(_play(path)).talk(AERIE, "Begin")
    g.enter(HUB_ID, 0)
    path.write_text(path.read_text(encoding="utf-8").replace("[hub]\n", "[hub]\n" + ON), encoding="utf-8")
    here, new = _things(g), _play(path)
    new.save, new.bag, new.gil, new.levels, new.gear, new.exp, new.hp, new.mp = (
        g.save, g.bag, g.gil, g.levels, g.gear, g.exp, g.hp, g.mp)
    assert _things(new.talk(AERIE, "Continue")) == here
    assert _things(new.enter(HUB_ID, 0).talk(VILLAGE), ZIDANE) == _new_game(ZIDANE)
    assert _things(new.enter(HUB_ID, 0).talk(AERIE, "Continue"))["gil"] == here["gil"]


def test_a_copy_of_the_real_game_starts_everybody_anew(tmp_path):
    path = _hub(tmp_path)
    f = tmp_path / "village" / "campaign.toml"
    f.write_text(f.read_text(encoding="utf-8").replace("[campaign]\n", "[campaign]\nverbatim = true\n", 1), encoding="utf-8")
    g = _have(_play(path)).talk(AERIE, "Begin")
    g.enter(HUB_ID, 0).talk(VILLAGE)
    assert _things(g) == _new_game(*range(12))
    g.gil = 7
    g.enter(HUB_ID, 0).talk(VILLAGE)                     # it starts from the beginning at every pick
    assert _things(g) == _new_game(*range(12))


# ---------------------------------------------------------------- who and what a story starts with
def test_whoever_may_join_later_starts_anew_too(tmp_path):
    joins = '\n[[npc]]\nname = "vivi"\npreset = "vivi"\npos = [0, -400]\n[[choice]]\nnpc = "vivi"\nprompt = "?"\noptions = [\n' \
            '  { text = "Come along.", party_add = ["vivi"] },\n  { text = "No." },\n]\n'
    path = _hub(tmp_path, lift="\n[[on_entry]]\nflag = 8712\nlevels = { garnet = 9 }\n" + joins)
    g = _have(_play(path), people={who: (50, [1] * 5) for who in (ZIDANE, VIVI, GARNET, FREYA)})
    g.talk(AERIE, "Begin")
    assert [g.level(w) for w in (ZIDANE, VIVI, GARNET, FREYA, STEINER)] == [50, 1, 9, 1, 1]


def test_a_row_can_say_another_bag_and_other_gear(tmp_path):
    seed = ('\n[journey.seed]\ninventory = [["Elixir", 2]]\n[[journey.seed.equipment]]\ncharacter = "zidane"\nweapon = "Mage Masher"\n'
            '[[journey.seed.equipment]]\ncharacter = "beatrix"\nweapon = "Excalibur"\n')
    path = _hub(tmp_path, rows=ROWS + seed)
    g = _have(_play(path)).talk(VILLAGE)
    assert (g.bag, g.gear[ZIDANE]) == ({239: 2}, [2, *[NOTHING] * 4])
    g.enter(HUB_ID, 0).talk(AERIE, "Begin")
    assert g.bag == things.BAG, "it is the village's own start"
    assert not any("MOD-GLOBAL" in w for w in _lint(path, rooms=False)[1])
    assert not list(tmp_path.glob("dist*/**/InitialItems.csv")), "a New Game's own bag is nobody's business"
    path.write_text(path.read_text(encoding="utf-8").replace(ROWS.split("\n\n")[0], ""), encoding="utf-8")
    for newgame, blocks in (("hub", None), ("entry", {"start_inventory", "equipment"})):
        (step,) = journey.build_deploy_plan(journey.load_journeys(path), newgame=newgame).campaign_steps
        assert (step.seed_blocks and set(step.seed_blocks)) == blocks, newgame


def test_the_gear_of_a_new_game_goes_to_the_right_people():
    """The tables of the game count the first twelve in another order than the party commands do."""
    from ff9mapkit.content import equipment, party
    order = [equipment.EQUIP_SET_ID[party.CHAR_OLD_INDEX[who].lower()] for who in range(12)]
    assert order == [0, 1, 2, 3, 4, 5, 6, 7, 11, 8, 9, 10]
    assert things.GEAR_OF[8][0] == 26 and things.GEAR_OF[9][0] == 0      # Beatrix has Save the Queen, Cinna the Hammer
    assert all(len(gear) == things.SLOTS for gear in things.GEAR_OF.values()) and sorted(things.GEAR_OF) == list(range(12))


# ---------------------------------------------------------------- the ways out of the hub
def test_a_door_out_of_the_hub_gives_the_players_own_things_back(tmp_path):
    """The hub may stand in the middle of a normal game."""
    path = _hub(tmp_path, extra=DOOR.format(OUT, 1))
    g = _have(_play(path))
    own = _things(g)
    g.rooms[OUT] = b"\x04"
    g.walk_out()
    assert _things(g) == own and not g.lists, "they have them, so there is nothing to do"
    g.enter(HUB_ID, 0).talk(AERIE, "Begin")
    g.gil = 3
    g.enter(HUB_ID, 0).walk_out()
    assert (g.at, _things(g)) == (OUT, own)
    g.gil = 48000
    g.enter(HUB_ID, 0).talk(AERIE, "Continue")
    assert g.gil == 3
    assert g.enter(HUB_ID, 0).walk_out().gil == 48000


def test_doors_inside_the_hub_trade_nothing(tmp_path):
    alone = tmp_path / "alone"
    alone.mkdir()
    assert journey.home_of(journey.load_journeys(_hub(alone))).inside == ((HUB_ID, HUB_ID), (6000, 6002), (6100, 6101))
    _aerie(tmp_path)
    _campaign(tmp_path, "town", 6500, ["SQUARE", "INN"], extra={
        "SQUARE": BODY + KEEPER.format("keeper", 0) + MENU + DOOR.format(6501, 0), "INN": BODY + DOOR.format(OUT, 0)})
    path = _write(tmp_path, ROWS.split("\n\n")[0])
    path.write_text(path.read_text(encoding="utf-8").replace(
        path.read_text(encoding="utf-8").split("[[journey]]")[0], '[hub]\ncampaign = "town"\n' + ON), encoding="utf-8")
    g = _have(Built(*_stories(path)).enter(6500, 0))
    own = _things(g)
    g.rooms[OUT] = b"\x04"
    g.talk(AERIE, "Begin")
    g.gil = 3
    g.enter(6500, 0).walk_out()
    assert (g.at, g.gil) == (6501, 3), "the inn is home as well"
    assert (_things(g.walk_out()), g.at) == (own, OUT)


def test_a_moogle_in_a_town_can_offer_them(tmp_path):
    """A room of no story, somewhere in a normal game. The story leads to the hub, and that one's door back into the game."""
    path = _hub(tmp_path, extra=DOOR.format(6500, 0))
    _campaign(tmp_path, "town", 6500, ["SQUARE"], extra={"SQUARE": BODY + KEEPER.format("keeper", 0) + MENU + DOOR.format(OUT, 0)})
    f = tmp_path / "town" / "campaign.toml"
    f.write_text(f.read_text(encoding="utf-8").replace("= 8712", "= 14000", 1), encoding="utf-8")
    campaign.build_campaign(f, out=tmp_path / "dist_town")
    g = _have(_play(path).install(tmp_path / "dist_town").enter(6500, 0))
    own = _things(g)
    g.rooms[OUT] = b"\x04"
    g.talk(AERIE, "Begin").enter(HUB_ID, 0).walk_out()
    assert (g.at, _things(g)) == (6500, own)
    g.talk(AERIE, "Continue").enter(6500, 0)             # by a warp of the debug menu: the square is a way out too
    assert _things(g.walk_out()) == own


def test_the_original_game_begins_as_a_new_game(tmp_path):
    path = _hub(tmp_path)
    room = tmp_path / "HOME" / "HOME.field.toml"
    room.write_text(room.read_text(encoding="utf-8") + "original_game = true\n", encoding="utf-8")
    g = _have(_play(path))
    g.rooms[50] = b"\x04"
    g.talk(AERIE, "Begin").enter(HUB_ID, 0)
    g.talk(home.WORDS["original_game"], "Begin")
    assert (g.at, _things(g)) == (50, _new_game(*range(12)))


def test_new_game_straight_into_a_story(tmp_path):
    """What a New Game gives is the story's then. When the hub gets another one later, that one has things of its own."""
    path = _hub(tmp_path, rows=ROWS.split("\n\n")[0])
    (step,) = journey.build_deploy_plan(journey.load_journeys(path), newgame="entry").campaign_steps
    campaign.build_campaign(step.campaign_path, out=tmp_path / "straight", flag_base=step.flag_base, own_text_blocks=True,
                            joined=step.joined, adopt=step.adopt)
    path.write_text(path.read_text(encoding="utf-8").partition("[[journey]]")[0] + ROWS, encoding="utf-8")
    g = _play(path).install(tmp_path / "straight")
    g.save, g.lists, g.places = bytearray(2048), {}, [ZIDANE, None, None, None]
    g.enter(6000, 0)
    assert g.party == [FREYA, STEINER]
    g.gil = 4321
    g.enter(HUB_ID, 0).talk(VILLAGE)
    assert g.gil == 500
    assert g.enter(HUB_ID, 0).talk(AERIE, "Continue").gil == 4321


# ---------------------------------------------------------------- the script
def _script(path) -> EbScript:
    return EbScript.from_bytes(next(path.parent.glob("dist_hub/**/us/EVT_HOME.eb.bytes")).read_bytes())


def test_the_trade_stands_once_in_the_room_and_every_pick_calls_it(tmp_path):
    path = _hub(tmp_path)
    g = _play(path)
    script = _script(path)
    (slot, body), = g.shared[HUB_ID].items()
    calls = [i.args[1] for e in script.entries if not e.empty for f in e.funcs for i in script.instrs(f)
             if i.op == 0x14 and i.args[2] == things.TAG]
    assert len(calls) >= 5 and set(calls) == {slot} and len(body) < 8000
    assert g.shared[6000] == g.shared[6101] == {}, "the rooms of the stories know nothing of it"


def test_without_the_option_every_room_is_as_before(tmp_path):
    for name, keys in (("off", ""), ("no", "own_things = false\n")):
        (tmp_path / name).mkdir()
        assert _play(_hub(tmp_path / name, keys=keys)).shared[HUB_ID] == {}
    a, b = ({p.name: p.read_bytes() for p in (tmp_path / n).glob("dist*/**/*.eb.bytes")} for n in ("off", "no"))
    assert a == b and len(a) == 6


def test_it_goes_into_a_copied_room_below_the_places_of_the_party(tmp_path):
    """Those nine have to stay the last entries of a room that is copied whole."""
    body = things.asm([things.call(5, 3)]) + b"\x04"
    from ff9mapkit.content import object as objects
    from ff9mapkit.eb import edit
    from ff9mapkit.eb.model import pack_entry
    from .test_tile_animation import _blank
    room = edit.insert_in_function(_blank("us"), 0, 0, 0, body[:-1])
    for _ in range(12):
        room, _slot = objects.seat_entry(room, pack_entry(2, [(0, b"\x04")]))
    out = things.seat(room, reserve_party_band=True)
    before, after = EbScript.from_bytes(room), EbScript.from_bytes(out)
    slot, = (e for e in range(1, after.entry_count) if not after.entry(e).empty and after.entry(e).func_by_tag(things.TAG))
    assert slot == before.entry_count - objects.PARTY_BAND_SIZE and after.entry_count == before.entry_count + 1
    assert things._calls(out) == [] and things.seat(_blank("us")) == _blank("us")


def test_the_scripts_variables_are_the_kits_own():
    from ff9mapkit import flags
    text = " ".join(D.pretty_expr(b, i.off + 1)[0] for b in [things.trade()] for i in D.iter_code(b, 0, len(b)) if i.op == 0x05)
    used = {(int(n), {"Int24": 3, "Int16": 2}[kind]) for kind, n in re.findall(r"Global\.(\w+)\[(\d+)\]", text)}
    assert min(n for n, _size in used) * 8 >= flags.QTE_SCRATCH_FLOOR and "Map." not in text
    assert max(n + size for n, size in used) * 8 <= flags.COOP_CELLS_FLOOR
    byte = sorted(b for n, size in used for b in range(n, n + size))
    assert len(byte) == len(set(byte)), "two of them share a byte"


def test_no_table_of_an_author_can_lie_on_a_shelf():
    from ff9mapkit.content import behavior
    assert all(things.OWNER < things.SHELVES + things.shelf_of(sid) <= things.LAST < 2 ** 25 for sid in ("a", "aerie", "é", ""))
    for tid in (things.OWNER, things.LAST):
        assert "things of its stories" in behavior.table_id_problem(tid, False)
    assert behavior.table_id_problem(things.OWNER - 1, False) is None is behavior.table_id_problem(things.LAST + 1, False)
    assert things.OWNER > behavior.PERSIST_RESERVED_HI


# ---------------------------------------------------------------- the check
def test_the_check(tmp_path):
    path = _hub(tmp_path, lift=SETS_OUT, extra=DOOR.format(OUT, 1))
    errors, warnings = _lint(path, rooms=False)
    assert not errors and not any("own_things" in w for w in warnings)
    path.write_text(path.read_text(encoding="utf-8").replace("= true", '= "yes"', 1), encoding="utf-8")
    assert any("own_things must be true or false (got 'yes')" in e for e in _lint(path, rooms=False)[0])


def test_the_check_names_a_gift_that_starting_over_would_not_repeat(tmp_path):
    shared = '\n[[flag]]\nname = "set_out"\nindex = 12000\n'
    path = _hub(tmp_path, lift=SETS_OUT.replace("8712", '"set_out"'), rows=ROWS + shared)
    said = [w for w in _lint(path, rooms=False)[1] if "Start over" in w]
    assert len(said) == 1 and "an [[on_entry]] of LIFT" in said[0] and "'set_out'" in said[0]


def test_the_check_names_a_row_that_is_no_story(tmp_path):
    path = _hub(tmp_path, rows=ROWS + '\n[[journey]]\nid = "old"\nname = "Old"\nentry = 4100\n')
    assert any("story 'old' has an `entry`, so it has no levels, gear" in w for w in _lint(path, rooms=False)[1])


def test_two_stories_with_one_shelf_are_refused(tmp_path, monkeypatch):
    path = _hub(tmp_path)
    monkeypatch.setattr(things, "shelf_of", lambda sid: 5)
    assert any("'aerie' and 'village' into one place" in e for e in _lint(path, rooms=False)[0])


# ---------------------------------------------------------------- the switch
@pytest.mark.parametrize("town", [False, True], ids=["a room", "generated"])
def test_the_switch_puts_one_line_into_the_file_and_takes_it_out(tmp_path, town):
    path = _write(tmp_path, ROWS) if town else _hub(tmp_path, keys="")
    was = path.read_text(encoding="utf-8")
    on = rearrange.own_things(path, True)
    assert any("Nobody has tried it with one from the end of the game." in s for s in on.says)
    on.apply()
    assert journey.home_of(journey.load_journeys(path)).own_things and rearrange.own_things(path, True).edits == []
    more = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln not in was.splitlines()]
    assert more == [rearrange._OWN_THINGS_SAY, "own_things = true"]
    rearrange.own_things(path, False).apply()
    assert "own_things =" not in path.read_text(encoding="utf-8")


def test_a_hub_that_keeps_no_places_can_not_have_it(tmp_path):
    path = _write(tmp_path, '[[journey]]\nid = "old"\nname = "Old"\nentry = 4100\n')
    with pytest.raises(campaign.CampaignError, match="Make the hub a home first"):
        rearrange.own_things(path, True)
