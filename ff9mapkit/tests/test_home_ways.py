"""The ways home, built and played: the exits of a story's rooms that say "hub" or "end", the row at its save points, and
a last room that nobody can walk out of. Each is played twice: in a story that was picked at the hub, and in one that was
not (a New Game into it, or its campaign installed alone)."""
from __future__ import annotations

import pytest

from ff9mapkit import build, campaign, home, hometoml, infohub, journey
from ff9mapkit.cli import main
from ff9mapkit.content.behavior import TIMER_DISARM

from ._playthrough import Built, stand_in
from .test_home_hub import AERIE, KEEPER, MENU, _load, _own_hub, _play, _said
from .test_journey_doors import BODY, DOOR
from .test_journeystart import _campaign, _write
from .test_startcard import FREYA, HUB_ID, ROWS, STEINER, ZIDANE, _aerie, _lint

ROW = ROWS.split("\n\n")[0] + "\n"
DONE = home.Record(1).finished
SCENE = '\n[cutscene]\nsteps = [{ say = "The end." }]\nthen_warp = "end"\n'
ASKS = KEEPER.format("keeper", 0) + ('\n[[choice]]\nnpc = "keeper"\nprompt = "?"\n[[choice.options]]\ntext = "Go home"\n'
                                     'warp = "hub"\nentrance = 4\n[[choice.options]]\ntext = "Stay"\n')
SAVE = '\n[[savepoint]]\nzone = [[300, -300], [500, -300], [500, -500], [300, -500]]\nmoogle = false\n'
NO_HUB = "there is no hub to go to yet"


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    stand_in(monkeypatch)


def _picked(root, extra, *, keys="", **kw) -> Built:
    """The story of three rooms, begun at its hub. ``extra`` = {room: more of its file}."""
    _aerie(root, extra=extra, **kw)
    p = _write(root, ROW)
    p.write_text(p.read_text(encoding="utf-8").replace("\n\n[[journey]]", f"\n{keys}\n\n[[journey]]", 1), encoding="utf-8")
    return _play(p).talk(AERIE, "Begin")


def _alone(root, extra, hub) -> Built:
    """The same story started by a New Game into its first room: with its hub installed beside it, or without any."""
    _aerie(root, extra=extra)
    if hub:
        g = _play(_write(root, ROW))
    else:
        campaign.build_campaign(root / "aerie" / "campaign.toml", out=root / "dist")
        g = Built(root / "dist")
    return g.enter(6000, 0)


def _yard(root) -> build.FieldProject:
    return _load(root / "aerie" / "YARD" / "YARD.field.toml")


def _notes(root) -> list:
    return [n for n in build.lint_logic(_yard(root)) if NO_HUB in n]


hub_or_none = pytest.mark.parametrize("hub", [True, False])


# ---------------------------------------------------------------- a door
@pytest.mark.parametrize("word, done", [("hub", 0), ("end", 1), (" Hub ", 0)])
def test_a_door_leads_home(tmp_path, word, done):
    g = _picked(tmp_path, {"YARD": DOOR.format(f'"{word}"', 2)}).enter(6001, 5).walk_out()
    assert (g.at, g["Global.Int16[2]"], g.party, g.flags(DONE)) == (HUB_ID, 2, [ZIDANE], [done])
    g.talk(AERIE + " (finished)" * done, "Continue")
    assert (g.at, g["Global.Int16[2]"], g.party) == (6001, 5, [FREYA, STEINER])     # by the door they came in by


@hub_or_none
def test_it_is_shut_in_a_story_that_nobody_picked(tmp_path, hub):
    g = _alone(tmp_path, {"YARD": DOOR.format('"hub"', 2)}, hub).enter(6001, 5).walk_out()
    assert g.at == 6001 and g["Global.Int16[2]"] == 5
    assert bool(_notes(tmp_path)) == (not hub)


@hub_or_none
def test_a_shut_one_can_say_so(tmp_path, hub):
    door = DOOR.format('"hub"', 2) + 'blocked = true\nblocked_say = "It is locked."\nblocked_back = [0, -600]\n'
    g = _alone(tmp_path, {"YARD": door}, hub).enter(6001, 5).walk_out()
    assert g.at == 6001 and g.shown[-1][0] == "It is locked."
    if hub:
        g.enter(HUB_ID, 0).talk(AERIE, "Begin").enter(6001, 5)
        n = len(g.shown)
        assert g.walk_out().at == HUB_ID and len(g.shown) == n


@hub_or_none
def test_a_shut_one_that_the_story_turns_elsewhere(tmp_path, hub):
    """It says so until then. From then on it is a door like any other."""
    door = (DOOR.format('"hub"', 2) + 'blocked = true\nblocked_say = "It is locked."\nblocked_back = [0, -600]\n'
            + 'later = [{ requires_flag = 11001, to = 6002 }]\n')
    g = _alone(tmp_path, {"YARD": door}, hub).enter(6001, 5).walk_out()
    assert g.at == 6001 and g.shown[-1][0] == "It is locked."
    g["Global.Bit[11001]"], n = 1, len(g.shown)
    assert g.walk_out().at == 6002 and len(g.shown) == n


def test_a_row_that_leads_home_leaves_no_trace_without_a_hub(tmp_path):
    def built(root, door):
        _aerie(root, extra={"YARD": door})
        campaign.build_campaign(root / "aerie" / "campaign.toml", out=root / "dist")
        return {p.name: p.read_bytes() for p in (root / "dist").rglob("*") if p.suffix in (".bytes", ".mes")}
    plain = DOOR.format(6002, 3)
    assert built(tmp_path / "a", plain) == built(tmp_path / "b", plain + 'later = [{ to = "hub" }]\n')


def test_a_door_that_leads_home_once_the_story_says_so(tmp_path):
    door = DOOR.format(6002, 3) + 'later = [{ requires_flag = 11001, to = "end", entrance = 7 }]\n'
    g = _picked(tmp_path, {"YARD": door}).enter(6001, 5).walk_out()
    assert (g.at, g["Global.Int16[2]"]) == (6002, 3)
    g["Global.Bit[11001]"] = 1
    g.enter(6001, 5).walk_out()
    assert (g.at, g["Global.Int16[2]"], g.flags(DONE)) == (HUB_ID, 7, [1])


@hub_or_none
def test_a_room_of_no_story_has_no_way_home(tmp_path, hub):
    """Also with a hub next door: nothing says that the two are installed together. Also for a player who came over from
    one of its stories: the door says so to them too."""
    door = BODY + DOOR.format('"hub"', 0) + 'blocked = true\nblocked_say = "It is locked."\nblocked_back = [0, -600]\n'
    _campaign(tmp_path, "village", 6100, ["GATE", "WELL"], extra={"GATE": door, "WELL": BODY + DOOR.format('"hub"', 0)})
    if hub:
        _aerie(tmp_path)
        _write(tmp_path, ROW)
    campaign.build_campaign(tmp_path / "village" / "campaign.toml", out=tmp_path / "dist")
    g = Built(tmp_path / "dist").enter(6100, 0)
    g[f"Global.Byte[{home.CURRENT_BYTE}]"] = home.Record(1).here
    assert g.walk_out().trail == [6100] and [says for says, _rows in g.shown] == ["It is locked."]
    assert g.enter(6101, 0).walk_out().trail == [6100, 6101] and len(g.shown) == 1


@hub_or_none
def test_that_door_leads_on_in_a_story_that_nobody_picked(tmp_path, hub):
    door = DOOR.format(6002, 3) + 'later = [{ requires_flag = 11001, to = "end" }]\n'
    g = _alone(tmp_path, {"YARD": door}, hub)
    g["Global.Bit[11001]"] = 1
    assert g.enter(6001, 5).walk_out().at == 6002


def test_a_door_that_leads_home_whenever_there_is_one(tmp_path):
    """Without a flag: home for who came from there, on into the next room for everybody else."""
    door = DOOR.format(6002, 3) + 'later = [{ to = "hub" }]\n'
    g = _picked(tmp_path / "a", {"YARD": door})
    assert g.enter(6001, 5).walk_out().at == HUB_ID and g["Global.Int16[2]"] == 0
    assert _alone(tmp_path / "b", {"YARD": door}, True).enter(6001, 5).walk_out().at == 6002


def test_a_home_door_with_rows_of_its_own(tmp_path):
    """A row that names no entrance takes the door's, like at every door: also when both lead home."""
    door = DOOR.format('"hub"', 2) + 'later = [{ requires_flag = 11001, to = 6002 }, { requires_flag = 11002, to = "end" }]\n'
    g = _picked(tmp_path, {"YARD": door})
    assert (g.enter(6001, 5).walk_out().at, g["Global.Int16[2]"]) == (HUB_ID, 2)
    g.talk(AERIE, "Continue")
    g["Global.Bit[11001]"] = 1
    assert (g.walk_out().at, g["Global.Int16[2]"]) == (6002, 2)
    g["Global.Bit[11002]"] = 1
    assert (g.enter(6001, 5).walk_out().at, g["Global.Int16[2]"], g.flags(DONE)) == (HUB_ID, 2, [1])


# ---------------------------------------------------------------- a row of a menu
def test_a_row_leads_home(tmp_path):
    g = _picked(tmp_path, {"YARD": ASKS}).enter(6001, 5).talk("Go home")
    assert (g.at, g["Global.Int16[2]"], g.party) == (HUB_ID, 4, [ZIDANE]) and g.shown[-1][1] == ["Go home", "Stay"]


@hub_or_none
def test_it_is_not_on_the_menu_of_a_story_that_nobody_picked(tmp_path, hub):
    g = _alone(tmp_path, {"YARD": ASKS}, hub).enter(6001, 5).talk("Stay")
    assert g.shown[-1][1] == ["Stay"] and g.at == 6001


def test_a_row_of_an_ate_leads_home_too(tmp_path):
    ate = '\n[ate]\nflag = 11009\nprompt = "?"\n[[ate.options]]\ntext = "Stay"\n[[ate.options]]\ntext = "Go home"\nwarp = "end"\n'
    g = _picked(tmp_path / "a", {"YARD": ate}).enter(6001, 5).press_select("Go home")
    assert g.at == HUB_ID and g.flags(DONE) == [1]
    for i, hub in enumerate((True, False)):
        g = _alone(tmp_path / f"b{i}", {"YARD": ate}, hub).enter(6001, 5).press_select("Stay")
        assert g.shown[-1][1] == ["Stay"] and g.at == 6001


# ---------------------------------------------------------------- a scene
CAST = KEEPER.format("keeper", 0) + ('\n[cutscene]\nactors = ["keeper"]\nsteps = [{ actor = "keeper", say = "The end." }]\n'
                                     'then_warp = "end"\nthen_entrance = 1\n')


@pytest.mark.parametrize("scene, at", [(SCENE, 0), (CAST, 1)])
def test_a_scene_ends_the_story(tmp_path, scene, at):
    g = _picked(tmp_path, {"YARD": scene + DOOR.format(6002, 3)}).enter(6001, 5).watch()
    assert g.shown[-1][0].endswith("The end.")
    assert (g.at, g["Global.Int16[2]"], g.party, g.flags(DONE)) == (HUB_ID, at, [ZIDANE], [1])
    n = len(g.shown)
    g.talk(f"{AERIE} (finished)", "Continue").watch()                     # it has played: the room is a room again
    assert g.at == 6001 and len(g.shown) == n + 2 and g.free


@pytest.mark.parametrize("scene", [SCENE, CAST])
@hub_or_none
def test_it_gives_control_back_in_a_story_that_nobody_picked(tmp_path, scene, hub):
    g = _alone(tmp_path, {"YARD": scene}, hub).enter(6001, 5).watch()
    assert g.at == 6001 and g.free and g.shown[-1][0].endswith("The end.")
    n = len(g.shown)
    assert len(g.enter(6001, 5).watch().shown) == n                       # once is once, also without the way home


@hub_or_none
def test_a_scene_can_leave_the_player_locked_there(tmp_path, hub):
    g = _alone(tmp_path / "a", {"YARD": SCENE + "stay_locked = true\n"}, hub).enter(6001, 5).watch()
    assert g.at == 6001 and not g.free and _said(tmp_path / "a/aerie/YARD/YARD.field.toml") == ""
    assert _picked(tmp_path / "b", {"YARD": SCENE + "stay_locked = true\n"}).enter(6001, 5).watch().at == HUB_ID


def test_a_scene_that_a_talk_starts(tmp_path):
    scene = CAST + 'trigger = { npc = "keeper" }\n'
    g = _picked(tmp_path, {"YARD": scene + DOOR.format(6002, 3)}).enter(6001, 5)
    _waiting, go = build._conductor.talk_scene_bits(0)
    g[f"Map.Bit[{go}]"] = 1
    assert g.watch().at == HUB_ID and g.flags(DONE) == [1]


# ---------------------------------------------------------------- the last room: nobody can walk out of it
def test_the_last_room_is_no_place_to_come_back_to(tmp_path):
    g = _picked(tmp_path, {"HALL": SCENE}).enter(6001, 2).enter(6002, 0).watch()
    assert (g.at, g.flags(DONE)) == (HUB_ID, [1])
    g.talk(f"{AERIE} (finished)", "Continue")
    assert (g.at, g["Global.Int16[2]"]) == (6001, 2)                      # the room before it
    assert g.enter(6002, 0).trail[-2:] == [6002, HUB_ID]                  # whoever walks in again would be shut in
    assert g["Global.Int16[2]"] == 0 and g.flags(DONE) == [1]
    g.talk(f"{AERIE} (finished)", "Start over", "Yes, start over").enter(6002, 0)
    assert g.at == 6002 and g.watch().at == HUB_ID                        # its scene can play again


def test_a_story_of_one_room(tmp_path):
    g = _picked(tmp_path, {"LIFT": SCENE}, rooms=("LIFT",))
    assert g.at == 6000 and g.watch().at == HUB_ID
    g.talk(f"{AERIE} (finished)", "Continue")
    assert g.trail[-2:] == [6000, HUB_ID] and g.at == HUB_ID
    g.talk(f"{AERIE} (finished)", "Start over", "Yes, start over")
    assert g.at == 6000 and g.watch().at == HUB_ID


def test_a_first_room_that_is_the_last_one_too_is_always_the_place(tmp_path):
    """Or a story that was started over would be continued where the run before stood."""
    two = ('\n[[cutscene]]\nsteps = [{ say = "The end." }]\nthen_warp = "end"\n'
           '\n[[cutscene]]\nsteps = [{ say = "On." }]\nflag = 11003\nrequires_flag = 11001\nthen_warp = 6001\n')
    g = _picked(tmp_path, {"LIFT": two})
    assert g.enter(6002, 3).enter(HUB_ID, 0).talk(AERIE, "Continue").at == 6002
    g.enter(HUB_ID, 0).talk(AERIE, "Start over", "Yes, start over")
    assert g.at == 6000 and g.watch(0).at == HUB_ID
    assert g.talk(f"{AERIE} (finished)", "Continue").trail[-2] == 6000


ENDINGS = ('\n[[cutscene]]\nsteps = [{ say = "All is well." }]\nrequires_flag = 11001\nthen_warp = "end"\n'
           '\n[[cutscene]]\nsteps = [{ say = "All is lost." }]\nflag = 11003\nrequires_flag_clear = 11001\nthen_warp = "end"\n')


def test_a_good_ending_and_a_bad_one(tmp_path):
    """Each plays once. Whoever comes back with the other one still ahead sees that; after both the room is over."""
    g = _picked(tmp_path, {"HALL": ENDINGS}).enter(6002, 0)
    assert g.at == 6002 and g.watch(0).at == 6002                         # its story point has not come
    g.watch(1)
    assert g.shown[-1][0] == "All is lost." and g.at == HUB_ID
    assert g.talk(f"{AERIE} (finished)", "Continue").enter(6002, 0).at == HUB_ID
    g["Global.Bit[11001]"] = 1
    assert g.talk(f"{AERIE} (finished)", "Continue").enter(6002, 0).at == 6002
    assert g.watch(0).at == HUB_ID and g.shown[-1][0] == "All is well."
    assert g.talk(f"{AERIE} (finished)", "Continue").enter(6002, 0).at == HUB_ID


@pytest.mark.parametrize("more, home_at_once", [
    ("", True),
    ("once = false\n", False),                                            # it plays at every visit, and leads home again
    ("set_scenario = 900\nrequires_scenario = 300\n", True),
    ("flag = 11005\n", True),
])
def test_a_last_scene_that_can_play_again_does(tmp_path, more, home_at_once):
    g = _picked(tmp_path, {"HALL": SCENE + more}).enter(6002, 0).watch()
    assert g.at == HUB_ID
    g.talk(f"{AERIE} (finished)", "Continue").enter(6002, 0)
    assert g.at == (HUB_ID if home_at_once else 6002)
    assert home_at_once or g.watch().at == HUB_ID


def test_a_last_room_with_another_way_out_of_its_scenes(tmp_path):
    """An entry scene that leads into another field warps at every visit, so nobody is shut in there."""
    two = ('\n[[cutscene]]\nsteps = [{ say = "Not yet." }]\nrequires_flag_clear = 11001\nthen_warp = 6001\n'
           '\n[[cutscene]]\nsteps = [{ say = "The end." }]\nflag = 11003\nrequires_flag = 11001\nthen_warp = "end"\n')
    g = _picked(tmp_path, {"HALL": two}).enter(6002, 0).watch(0)
    assert g.at == 6001
    assert g.enter(6002, 0).at == 6002 and g.watch(0).at == 6001
    g["Global.Bit[11001]"] = 1
    assert g.enter(6002, 0).watch(1).at == HUB_ID
    assert g.talk(f"{AERIE} (finished)", "Continue").enter(6002, 0).at == HUB_ID


def test_a_talk_that_leads_on_does_so_once(tmp_path):
    """Then nothing is left in the room that could take the player out of it."""
    two = (CAST.replace("[cutscene]", "[[cutscene]]").replace('"end"', "6001") + 'trigger = { npc = "keeper" }\n'
           '\n[[cutscene]]\nsteps = [{ say = "The end." }]\nflag = 11003\nrequires_flag = 11001\nthen_warp = "end"\n')
    g = _picked(tmp_path, {"HALL": two}).enter(6002, 0)
    assert g.at == 6002
    g[f"Map.Bit[{build._conductor.talk_scene_bits(0)[1]}]"] = 1
    assert g.watch(0).at == 6001 and g.enter(6002, 0).at == HUB_ID


def test_a_second_scene_that_plays_every_time_needs_no_flag(tmp_path):
    """As everywhere in a campaign: a scene that keeps no count has nothing to keep it in."""
    two = ('\n[[cutscene]]\nsteps = [{ say = "All is well." }]\nrequires_flag = 11001\nthen_warp = "end"\n'
           '\n[[cutscene]]\nsteps = [{ say = "Not yet." }]\nonce = false\nrequires_flag_clear = 11001\nthen_warp = "hub"\n')
    g = _picked(tmp_path, {"HALL": two}).enter(6002, 0)
    assert g.watch(1).at == HUB_ID and g.flags(DONE) == [0]
    assert g.talk(AERIE, "Continue").enter(6002, 0).at == 6002 and g.watch(1).at == HUB_ID
    g["Global.Bit[11001]"] = 1
    assert g.talk(AERIE, "Continue").enter(6002, 0).watch(0).at == HUB_ID and g.flags(DONE) == [1]
    assert g.talk(f"{AERIE} (finished)", "Continue").enter(6002, 0).at == HUB_ID


@hub_or_none
def test_the_last_room_of_a_story_that_nobody_picked(tmp_path, hub):
    g = _alone(tmp_path, {"HALL": SCENE}, hub).enter(6002, 0).watch()
    assert g.at == 6002 and g.free and g.enter(6002, 0).at == 6002


@pytest.mark.parametrize("more", [DOOR.format(6001, 1), ASKS, SAVE, DOOR.format('"hub"', 2),
                                  '\n[[choice]]\nzone = [[-100, -200], [100, -200], [100, -300], [-100, -300]]\nprompt = "?"\n'
                                  '[[choice.options]]\ntext = "Out"\nwarp = 6001\n[[choice.options]]\ntext = "No"\n'])
def test_a_room_one_can_leave_is_a_place_to_come_back_to(tmp_path, more):
    g = _picked(tmp_path, {"HALL": SCENE + more}).enter(6002, 4).watch()
    assert g.at == HUB_ID
    g.talk(f"{AERIE} (finished)", "Continue")
    assert (g.at, g["Global.Int16[2]"]) == (6002, 4)


@pytest.mark.parametrize("more, last", [
    ({}, True),
    ({"choice": [{"options": [{"text": "Out", "worldmap": {"arrive": [1, 2]}}]}]}, False),
    ({"ladder": [{"top_action": "worldmap", "top_world": 9000}]}, False),
    ({"ladder": [{"top_action": "field", "top_field": 6001}]}, False),
    ({"ladder": [{"top_action": "floor"}]}, True),
    ({"platform": [{"warp_to": 6001}]}, False),
    ({"gateway": [{"to": "worldmap"}]}, False),
    ({"gateway_carry": [{"donor": 300}]}, False),
    ({"verbatim_eb": "room.eb"}, False),                                  # its own script has doors we don't see here
])
def test_what_leads_out_of_a_room(more, last):
    raw = {"cutscene": {"then_warp": HUB_ID, hometoml.WAY: "end"}, **more}
    assert hometoml.ending_room(raw, None) is last


def test_a_door_that_never_opens_is_no_way_out(tmp_path):
    wall = DOOR.format(6001, 1) + 'blocked = true\nblocked_say = "It will not open."\nblocked_back = [0, -600]\n'
    g = _picked(tmp_path, {"HALL": SCENE + wall}).enter(6001, 2).enter(6002, 4).watch()
    assert g.talk(f"{AERIE} (finished)", "Continue").at == 6001


# ---------------------------------------------------------------- the save points
def test_a_save_point_leads_home(tmp_path):
    g = _picked(tmp_path, {"YARD": SAVE}).enter(6001, 5)
    g.talk("Go home", home.WORDS["leave_no"])
    assert g.at == 6001 and g.shown[-2][1] == ["Save", "Go home", "Cancel"]
    says, rows = g.shown[-1]
    assert (says.replace("\n", " "), rows) == (home.WORDS["leave"], [home.WORDS["leave_yes"], home.WORDS["leave_no"]])
    g.talk("Go home", home.WORDS["leave_yes"])
    assert (g.at, g["Global.Int16[2]"], g.party) == (HUB_ID, 0, [ZIDANE])
    assert g.talk(AERIE, "Continue").at == 6001


@hub_or_none
def test_it_only_saves_in_a_story_that_nobody_picked(tmp_path, hub):
    g = _alone(tmp_path, {"YARD": SAVE}, hub).enter(6001, 5).talk("Cancel")
    assert [r for _says, r in g.shown][-1] == ["Save", "Cancel"]


@pytest.mark.parametrize("keys, more", [("", "home = false\n"), ("savepoints = false", "")])
def test_the_row_can_be_left_out(tmp_path, keys, more):
    g = _picked(tmp_path, {"YARD": SAVE + more}, keys=keys).enter(6001, 5).talk("Cancel")
    assert g.shown[-1][1] == ["Save", "Cancel"]


@pytest.mark.parametrize("act", ["", "act = true\n", "act = false\n", "tent = true\nparty = true\n"])
def test_a_save_moogle_leads_home_too(tmp_path, act):
    """The one that stands there and is talked to: his menu comes back after a save, and not after going home."""
    g = _picked(tmp_path, {"YARD": SAVE.replace("moogle = false\n", act)}).enter(6001, 5)
    g.talk("Go home", home.WORDS["leave_no"], "Go home", home.WORDS["leave_yes"])
    assert g.at == HUB_ID and [rows[-2:] for _says, rows in g.shown[-4:]].count(["Go home", "Cancel"]) == 2


def test_a_story_that_starts_fresh_says_so_at_its_save_points(tmp_path):
    card = f'\n[journey]\nname = "{AERIE}"\nblurb = "?"\nresume = false\n'
    g = _picked(tmp_path, {"YARD": SAVE}, card=card).enter(6001, 5)
    g.talk("Go home", home.WORDS["leave_no"])
    assert g.shown[-1][0].replace("\n", " ") == home.WORDS["leave_fresh"]


def test_a_save_point_of_a_room_in_no_story_is_built_as_before(tmp_path):
    """Whether or not there is a hub somewhere near."""
    def built(root):
        campaign.build_campaign(root / "village" / "campaign.toml", out=root / "dist")
        return {p.name: p.read_bytes() for p in (root / "dist").rglob("*") if p.suffix in (".bytes", ".mes")}
    for root in (tmp_path / "a", tmp_path / "b"):
        _campaign(root, "village", 6100, ["GATE", "WELL"], extra={"GATE": BODY + SAVE, "WELL": BODY})
    _aerie(tmp_path / "b")
    _write(tmp_path / "b", ROW)
    assert built(tmp_path / "a") == built(tmp_path / "b")


# ---------------------------------------------------------------- the check says what is wrong, and what is not there yet
def test_one_note_for_all_that_has_nowhere_to_lead(tmp_path):
    _aerie(tmp_path, extra={"YARD": DOOR.format('"hub"', 2) + ASKS + SCENE})
    said = _notes(tmp_path)
    assert len(said) == 1 and build.validate(_yard(tmp_path)) == []
    assert said[0].startswith('[[gateway]] #0 to = "hub", [[choice]] #0 option 0 warp = "hub", [cutscene] then_warp = "end": '
                              'there is no hub to go to yet. No journeys.toml beside')
    assert said[0].endswith("Until then the door stays shut and the row is left out of its menu and the scene ends in this room.")
    _write(tmp_path, ROW)
    assert _notes(tmp_path) == []


@pytest.mark.parametrize("extra, says", [
    ('\n[[ladder]]\nzone = [[-100, -200], [100, -200], [100, -300], [-100, -300]]\nnavigable = true\n'
     'top_action = "field"\ntop_field = "hub"\n', "a ladder can't be shut, and there may be no hub to go to"),
    ('\n[[platform]]\nzone = [[-100, -200], [100, -200], [100, -300], [-100, -300]]\nrise = 400\nwarp_to = "end"\n',
     "a lift can't be shut, and there may be no hub to go to"),
    (DOOR.format('"hub"', 1000), "entrance = 1000 must be 0..999"),
    (DOOR.format('"hub"', '"two"'), "entrance = 'two' must be 0..999"),
    (SCENE + "then_entrance = -1\n", "then_entrance = -1 must be 0..999"),
    (DOOR.format('"hub"', 2) + "ate = true\n", "a forced-ATE exit (ate = true) leads to one scene, and can't lead home"),
    (KEEPER.format("keeper", 0) + '\n[[choice]]\nnpc = "keeper"\nprompt = "?"\n[[choice.options]]\ntext = "Go home"\n'
     'warp = "hub"\n', "[[choice]] #0: every row leads home, so without the hub the menu would be empty"),
])
def test_what_can_not_be(tmp_path, extra, says):
    _aerie(tmp_path, extra={"YARD": extra})
    room = tmp_path / "aerie" / "YARD" / "YARD.field.toml"
    assert says in _said(room)
    _write(tmp_path, ROW)
    assert says in _said(room)


@pytest.mark.parametrize("word", ['"home"', '"hubb"', '""'])
def test_a_word_that_is_none_names_the_ones_there_are(tmp_path, word):
    _aerie(tmp_path, extra={"YARD": DOOR.format(word, 0)})
    assert '"hub" and "end"' in _said(tmp_path / "aerie" / "YARD" / "YARD.field.toml")


def test_the_hub_itself_has_no_way_home(tmp_path):
    _aerie(tmp_path)
    p = _own_hub(tmp_path, ROW, KEEPER.format("keeper", 0) + MENU + DOOR.format('"hub"', 0))
    assert "this room is the hub. Whoever is in it is home already." in _said(tmp_path / "HOME" / "HOME.field.toml")
    assert [e for e in _lint(p, rooms=True)[0] if "this room is the hub" in e]


def test_a_journey_that_says_its_start_in_its_row_has_none(tmp_path):
    """The hub keeps no place of it, so there would be nothing to go on with. A plain field id still works."""
    _aerie(tmp_path, card="", extra={"YARD": DOOR.format('"hub"', 0), "HALL": DOOR.format(HUB_ID, 0)})
    p = _write(tmp_path, '\n[[journey]]\nid = "aerie"\nname = "A"\ncampaigns = ["aerie"]\n'
                         'entry = { campaign = "aerie", field = "LIFT" }\n')
    said = [e for e in _lint(p, rooms=True)[0]]
    assert len(said) == 1 and "journey 'aerie' says in the journeys.toml how it starts (`entry`)" in said[0]


def test_a_journeys_file_that_can_not_be(tmp_path):
    _aerie(tmp_path, extra={"YARD": DOOR.format('"hub"', 0)})
    (tmp_path / "journeys.toml").write_text('[hub]\nroom = "nowhere.field.toml"\n\n' + ROW, encoding="utf-8")
    said = _said(tmp_path / "aerie" / "YARD" / "YARD.field.toml")
    assert '[[gateway]] #0 to = "hub": journeys.toml: [hub] room' in said


def test_a_story_that_nobody_can_leave(tmp_path):
    """Said once by the check of the file, and by its plan."""
    p = _write(tmp_path, ROW)

    def said() -> list:
        return [w for w in _lint(p)[1] if "none of its rooms leads back to the hub" in w]
    _aerie(tmp_path)
    assert len(said()) == 1 and "back to the hub from: nowhere yet   finished in: no room yet" in _plan(p)
    _aerie(tmp_path, extra={"YARD": SAVE, "HALL": SCENE})
    assert said() == [] and "back to the hub from: YARD, HALL   finished in: HALL" in _plan(p)
    _aerie(tmp_path, extra={"YARD": DOOR.format(HUB_ID, 0)})                # by its number
    assert said() == [] and "back to the hub from: YARD   finished in: no room yet" in _plan(p)
    for none in ("home = false\n", "dialogue = false\n"):                  # that one has no menu to put a row in
        _aerie(tmp_path, extra={"YARD": SAVE + none})
        assert len(said()) == 1
    _aerie(tmp_path, extra={"YARD": SAVE})
    assert said() == []
    _aerie(tmp_path)
    assert "A [[savepoint]] has a row for that by itself" in said()[0]
    p.write_text(p.read_text(encoding="utf-8").replace("\n\n[[journey]]", "\nsavepoints = false\n\n[[journey]]"), encoding="utf-8")
    assert "[[savepoint]]" not in said()[0] and 'A [[gateway]] can say to = "hub"' in said()[0]
    _aerie(tmp_path, extra={"YARD": SAVE})
    assert len(said()) == 1


def test_no_save_point_is_advised_where_there_can_be_none(tmp_path):
    """A room that copies a real one whole ignores a [[savepoint]]."""
    p, whole = _write(tmp_path, ROW), '\n[verbatim_eb]\nbin = "donor.bin"\n'

    def said(*rooms) -> bool:
        _aerie(tmp_path, extra=dict.fromkeys(rooms, whole))
        return "A [[savepoint]]" in next(w for w in _lint(p)[1] if "none of its rooms leads back to the hub" in w)
    assert (said(), said("LIFT", "YARD"), said("LIFT", "YARD", "HALL")) == (True, True, False)


# ---------------------------------------------------------------- what the app and the graph of rooms say of them
@pytest.mark.parametrize("value, says", [
    ("hub", "the hub"), (" END ", "the hub, with the story finished"), ("WorldMap", "the world map"), ("the docks", ""),
    (4201, ""), (None, ""), ("4201", ""),
])
def test_a_place_without_a_field_id_has_a_name(value, says):
    assert hometoml.place_said(value) == says


def test_the_places_a_room_leads_to_besides_other_rooms():
    raw = {"gateway": [{"to": 6001, "later": [{"to": "end"}, {"to": "hub"}]}, {"to": "HUB"}, {"to": "worldmap"}, {"to": "worldmap"},
                       {"to": "hub", "ate": True}],
           "choice": [{"options": [{"warp": "hub"}, {"warp": 6001}, {"worldmap": {"arrive": [0, 0]}}, {}]}],
           "ate": {"options": [{"warp": "end"}]}, "cutscene": [{"then_warp": "end"}, {"then_warp": 6001}],
           "ladder": [{"top_action": "worldmap"}, {"top_action": "field", "top_field": "hub"}], "platform": [{"warp_to": "hub"}]}
    over = "the hub, with the story finished"
    assert hometoml.places_out(raw) == [("door", over), ("door", "the hub"), ("menu", "the hub"), ("menu", over), ("scene", over),
                                        ("door", "the world map"), ("menu", "the world map"), ("ladder", "the world map")]
    assert hometoml.places_out({"ferry": [{"destination": [{}]}]}) == [("menu", "the world map")]
    assert hometoml.places_out({"gateway": [{"to": 1}, {}, 5], "choice": {}, "cutscene": 3, "ladder": [{"top_action": "floor"}]}) == []


def test_the_graph_of_rooms_shows_the_ways_home(tmp_path, capsys):
    """...so a last room is no dead end there, and the Map says that it leads out."""
    rooms = {"YARD": '\n[[gateway]]\nto = "worldmap"\nzone = [[0, 0], [9, 0], [9, 9], [0, 9]]\n' + DOOR.format('"hub"', 0)}
    _aerie(tmp_path, extra=rooms | {"HALL": SCENE})
    plan = campaign.load_campaign(tmp_path / "aerie" / "campaign.toml")
    g = campaign.campaign_graph(plan)
    leads = {n.name: [(s["kind"], campaign.leads_to(s)) for s in n.seams] for n in g.nodes}
    assert leads == {"LIFT": [], "YARD": [("door", "the hub"), ("door", "the world map")],
                     "HALL": [("scene", "the hub, with the story finished")]}
    assert g.by_name["HALL"].out_edges == [] and g.dead_ends == ["LIFT"]
    card = infohub.detail(next(e for e in infohub.browse("HALL", kinds=["field"], campaign_context=plan)), campaign_context=plan)
    assert ("scene", "-> the hub, with the story finished") in card.facts and "dead_end" not in dict(card.facts)
    main(["lint-campaign", str(tmp_path / "aerie" / "campaign.toml"), "--graph"])
    out = capsys.readouterr().out
    assert "    ~> the hub (door)\n    ~> the world map (door)\n" in out and "    ~> the hub, with the story finished (scene)\n" in out


def test_a_way_out_that_the_campaigns_file_lists_is_shown_once(tmp_path):
    """A forked room's exit to the world map stands as a ``[[seam]]`` row with the note of the fork."""
    _aerie(tmp_path, extra={"YARD": '\n[[gateway]]\nto = "worldmap"\nzone = [[0, 0], [9, 0], [9, 9], [0, 9]]\n' + DOOR.format('"hub"', 0)})
    p = tmp_path / "aerie" / "campaign.toml"
    p.write_text(p.read_text(encoding="utf-8") + '\n[[seam]]\nfrom = "YARD"\nto_real = "WORLDMAP"\nkind = "overworld"\nnote = "the gate"\n',
                 encoding="utf-8")
    node = campaign.campaign_graph(campaign.load_campaign(p)).by_name["YARD"]
    assert [(s["kind"], campaign.leads_to(s), s["note"]) for s in node.seams] == [("overworld", "WORLDMAP", "the gate"), ("door", "the hub", "")]


def _plan(path) -> str:
    return journey.render_journey_plan(journey.load_journeys(path))


def test_the_save_points_switch_is_true_or_false(tmp_path):
    _aerie(tmp_path)
    p = _write(tmp_path, ROW)
    p.write_text(p.read_text(encoding="utf-8").replace("\n\n[[journey]]", '\nsavepoints = "no"\n\n[[journey]]'), encoding="utf-8")
    assert "[hub] savepoints must be true or false (got 'no')" in _lint(p)[0]
    assert main(["lint-journey", str(p)]) == 2


def test_a_clock_stops_on_the_way_home(tmp_path):
    """The clock of a [behavior] timer runs on into the next room unless the way out stops it."""
    clock = ('\n[behavior]\ntimer = 60\n[[behavior.unit]]\nnpc = "keeper"\n[[behavior.unit.branch]]\n'
             'do = { hold = [0, -400] }\n')
    g = _picked(tmp_path, {"YARD": ASKS + SAVE + DOOR.format('"hub"', 0) + clock})
    assert [m.count(TIMER_DISARM) for m in g.menus[6001]] == [1, 1] and g.doors[6001][-1].count(TIMER_DISARM) == 1


def test_the_spelling_check_knows_the_words(tmp_path):
    later = DOOR.format(6002, 3) + 'later = [{ to = "hub" }]\n'
    _aerie(tmp_path, extra={"YARD": later + ASKS + SCENE + SAVE + "home = true\n"})
    _write(tmp_path, ROW)
    assert build.lint_unknown_keys(_yard(tmp_path)) == [] and _said(tmp_path / "aerie/YARD/YARD.field.toml") == ""
