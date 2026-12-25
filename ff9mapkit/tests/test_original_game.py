"""The row of a hub's menu that starts the original game: `original_game = true`. It leaves the save as a New Game has it when
its opening film is over, but for what a save has only one of. Played here with the built scripts; whether the game goes on
from there is for the game to show."""
from __future__ import annotations

import pytest

from ff9mapkit import build, flags, home, hometoml, journey

from ._playthrough import Built, stand_in
from .test_home_hub import AERIE, KEEPER, MENU, STAY, VILLAGE, _load, _own_hub, _play, _room
from .test_journey_doors import BODY
from .test_journeystart import _write
from .test_startcard import FREYA, HUB_ID, ROWS, STEINER, ZIDANE, _aerie, _lint, _village

ROW, GAME = "original_game = true\n", home.WORDS["original_game"]
ASKS = '\n[[choice]]\nnpc = "keeper"\nprompt = "Which?"\noptions = [{{ journey = "aerie" }}, {{ {} }}, {{ text = "Stay" }}]\n'


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    stand_in(monkeypatch)


def _hub(root, more=MENU + ROW, rows=ROWS, **kw):
    _aerie(root)
    _village(root)
    return _own_hub(root, rows, KEEPER.format("keeper", 0) + more, **kw)


def _with_50(g: Built) -> Built:
    g.rooms[home.ORIGINAL_ROOM] = b"\x04"
    return g


def test_it_is_the_last_but_one_and_asks_first(tmp_path):
    g = _with_50(_play(_hub(tmp_path)))
    g.talk(GAME, "Not now")
    assert g.shown == [("Kupo! Which journey will you take?", [AERIE, VILLAGE, GAME, STAY]),
                       (home.WORDS["original"], ["Begin", "Not now"])]
    g["Map.Bit[147]"] = 1                                                # what the party of a homecoming may leave there
    assert g.talk(GAME, "Not now").at == HUB_ID and g.talk(GAME, "Begin").at == 50


def test_it_starts_as_a_new_game_does(tmp_path):
    """What the stories and an earlier game left there is gone, but for the hub's own memory and what is not the game's."""
    g = _with_50(_play(_hub(tmp_path)))
    g.talk(AERIE, "Begin").enter(6002, 7).enter(HUB_ID, home.END_ENTRANCE)
    for i in (*home.GAME_FLAGS, 2647, 104):
        g[f"Global.Bit[{i}]"] = 1
    g["Global.Bit[8720]"] = 1
    before = bytes(g.save)
    g.talk(GAME, "Begin")
    assert (g.at, g["Global.Int16[2]"], g["Global.UInt16[0]"], g.party) == (50, 0, 0, [ZIDANE])
    lo, hi = home.GAME_FLAGS
    assert not any(g.save[lo // 8:(hi + 1) // 8]) and g[f"Global.Byte[{home.CURRENT_BYTE}]"] == 0
    assert g.save[(hi + 1) // 8:home.HOME.base] == before[(hi + 1) // 8:home.HOME.base]                # the stories' places
    assert g.flags(8720, home.Record(1).finished) == [1, 1]


def test_a_save_with_a_normal_game_in_it_is_told_so(tmp_path):
    """The hub stands somewhere in the middle of the game, or the player came back to it with ~."""
    g = _with_50(_play(_hub(tmp_path)))
    g["Global.UInt16[0]"], g["Global.Bit[2647]"], g.places = 2600, 1, [FREYA, STEINER, None, None]
    g.talk(GAME, "Not now")
    assert g.shown[-1] == (home.WORDS["original_again"], ["Begin anyway", "Not now"])
    assert (g.at, g["Global.UInt16[0]"], g.flags(2647), g.party) == (HUB_ID, 2600, [1], [FREYA, STEINER])
    g.talk(GAME, "Begin anyway")
    assert (g.at, g["Global.UInt16[0]"], g.flags(2647), g.party) == (50, 0, [0], [ZIDANE])


def test_the_hub_is_whole_again_for_whoever_comes_back(tmp_path):
    g = _with_50(_play(_hub(tmp_path))).talk(AERIE, "Begin").enter(6002, 7).enter(HUB_ID, 0).talk(GAME, "Begin")
    g["Global.UInt16[0]"], g.places = 1000, [ZIDANE, 1, None, None]
    g.enter(HUB_ID, 0)
    assert (g["Global.UInt16[0]"], g.party) == (1000, [ZIDANE, 1])                            # their own game, not a story's
    g.talk(AERIE, "Continue")
    assert (g.at, g["Global.UInt16[0]"], g.party) == (6002, 300, [FREYA, STEINER])
    g.enter(HUB_ID, 0)
    assert (g["Global.UInt16[0]"], g.party) == (1000, [ZIDANE, 1])


def test_a_row_of_the_authors_own_menu(tmp_path):
    asks = ASKS.format('original_game = true, text = "The play", requires_flag = "aerie.finished"')
    g = _with_50(_play(_hub(tmp_path, asks))).talk("Stay")
    assert g.shown[-1][1] == [AERIE, "Stay"]
    g.talk(AERIE, "Begin").enter(HUB_ID, home.END_ENTRANCE)
    assert g.talk("The play", "Begin").at == 50


def test_its_words_are_the_hubs(tmp_path):
    p = _hub(tmp_path, keys='words = { original_game = "Das Spiel", original = "Von vorn?", begin = "Ja" }')
    assert _with_50(_play(p)).talk("Das Spiel", "Ja").shown[-1] == ("Von vorn?", ["Ja", "Not now"])


def test_a_room_with_no_journeys_file_can_have_it(tmp_path):
    asks = ASKS.replace("{{ journey = \"aerie\" }}, ", "").format("original_game = true")
    room = _load(_room(tmp_path, KEEPER.format("keeper", 0) + asks))
    assert build.validate(room) == [] or all("not found" in p for p in build.validate(room))
    build.build_mod([room], tmp_path / "d", mod_name="room")
    g = _with_50(Built(tmp_path / "d")).enter(HUB_ID, 0)
    assert g.talk(GAME, "Begin").at == 50
    g.enter(HUB_ID, 0)[f"Global.Byte[{home.CURRENT_BYTE}]"] = home.Record(1).here              # it puts no story away, and the
    assert g.talk(GAME, "Begin").at == 50 and g[f"Global.Byte[{home.CURRENT_BYTE}]"] == 0      # game is no part of one


@pytest.mark.parametrize("says", ["original_game = false\n", ""])
def test_a_menu_that_says_no_is_the_one_without(tmp_path, says):
    def menu(root, more):
        root.mkdir()
        return _load(_hub(root, more).parent / "HOME" / "HOME.field.toml").raw["choice"]
    assert menu(tmp_path / "a", MENU + says) == menu(tmp_path / "b", MENU)


@pytest.mark.parametrize("menu, says", [
    (MENU + 'original_game = "The game"\n', "original_game must be true or false (got 'The game')"),
    (ASKS.format("original_game = true, warp = 50"), "a row with `original_game` can't also have warp"),
    ('\n[ate]\noptions = [{ text = "x", original_game = true }, { text = "y" }]\n' + MENU, "a row can't have `original_game`"),
])
def test_what_it_cant_be(tmp_path, menu, says):
    assert any(says in e for e in _lint(_hub(tmp_path, menu), rooms=True)[0])


def test_no_story_can_offer_it(tmp_path):
    """The player would still be in the story then, and coming home would put the original game away as its place."""
    ask = BODY + KEEPER.format("keeper", 400) + ASKS.replace('{{ journey = "aerie" }}, ', "").format(ROW.strip())
    _aerie(tmp_path, extra={"YARD": ask.removeprefix(BODY)})
    errors, _w = _lint(_write(tmp_path, ROWS.split("\n\n")[0] + "\n"), rooms=True)
    assert len(errors) == 1 and "member YARD" in errors[0] and "Offer it in the hub" in errors[0]


@pytest.mark.parametrize("dest", [50, 70])
def test_a_row_that_warps_there_by_hand_is_told_of_it(tmp_path, dest):
    said = [w for w in _lint(_hub(tmp_path, ASKS.format(f'text = "The play", warp = {dest}')))[1] if "original_game = true" in w]
    assert len(said) == 1 and f"a menu leads to field {dest}, where the original game begins" in said[0]
    assert not [w for w in _lint(_hub(tmp_path))[1] if "original" in w]


def test_the_map_shows_where_it_leads(tmp_path):
    raw = journey._campaign.load_room(_hub(tmp_path).parent / "HOME" / "HOME.field.toml")
    assert ("menu", "the original game") in hometoml.places_out(raw)


def test_the_game_flags_end_before_the_letters():
    assert home.GAME_FLAGS == (32, flags.MOGNET_LOCK_LO - 1)
