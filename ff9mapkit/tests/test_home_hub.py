"""The hub that is a home, built and played: its menu ([journey_menu], or `journey` rows on a [[choice]]), the rooms of
its stories, and a hub that is a room of your own.

Unlike test_home.py, which plays the script pieces, these build whole rooms and read the scripts and the texts out of the
built mod. The build needs pieces of the game; ``standin`` stands in for them, so they run on any checkout."""
from __future__ import annotations

import pytest

from ff9mapkit import build, campaign, flags, home, hometoml, hub, journey
from ff9mapkit.cli import main
from ff9mapkit.content import choice
from ff9mapkit.content.behavior import TIMER_DISARM
from ff9mapkit.scene import cam, guide

from ._playthrough import Built, stand_in
from .test_journey_doors import BODY, DOOR, _install
from .test_journeystart import _campaign, _write
from .test_startcard import CARD, HUB_ID, ROWS, STEINER, FREYA, VIVI, ZIDANE, _aerie, _lint, _village, _with_card
from .test_tile_animation import _blank

OLD_ROW = ('\n[[journey]]\nid = "dali"\nname = "Dali"\nentry = 30840\nentrance = 2\nset_scenario = 2600\n'
           'party_add = ["vivi"]\n')
AERIE, VILLAGE, STAY = "Highgale Heights", "village", home.WORDS["stay"]
KEEPER = '\n[[npc]]\nname = "{0}"\nmodel = 220\npos = [{1}, -400]\n'
MENU = '\n[journey_menu]\nnpc = "keeper"\n'


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    stand_in(monkeypatch)


def _room(root, extra, *, fid=HUB_ID, name="HOME", folder="HOME"):
    """A room you designed, in a folder of its own."""
    (root / folder).mkdir(exist_ok=True)
    p = root / folder / f"{name}.field.toml"
    p.write_text(f'[field]\nid = {fid}\nname = "{name}"\narea = 11\n\n{BODY}{extra}', encoding="utf-8", newline="\n")
    return p


def _own_hub(root, rows, extra=KEEPER.format("keeper", 0) + MENU, *, keys=""):
    """journeys.toml whose hub is a room of yours; ``keys`` = more of its [hub]."""
    _room(root, extra)
    p = root / "journeys.toml"
    p.write_text(f'[hub]\nroom = "HOME/HOME.field.toml"\n{keys}\n{rows}', encoding="utf-8", newline="\n")
    return p


def _camera(root):
    (root / "c.bgx").write_text(cam.format_bgx_camera(guide.make_camera(45.0, 4500.0, fov_x_deg=42.2)), encoding="utf-8")


def _stories(path) -> list:
    """The campaigns of the file as a deploy builds them; returns the built folders."""
    out = []
    for i, step in enumerate(journey.build_deploy_plan(journey.load_journeys(path)).campaign_steps):
        out.append(path.parent / f"dist{i}")
        campaign.build_campaign(step.campaign_path, out=out[-1], flag_base=step.flag_base,
                                own_text_blocks=True, joined=step.joined)
    return out


def _play(path, **kw) -> Built:
    """The whole file, installed: every campaign and the hub. The player stands in the hub."""
    _camera(path.parent)
    info = journey.generate_hub(path)
    dist = path.parent / "dist_hub"
    build.build_mod([journey.hub_project(info)], dist, mod_name="hub")
    return Built(*_stories(path), dist, **kw).enter(info["spec"].id, 0)


def _two(root, rows=ROWS):
    _aerie(root)
    _village(root)
    return _write(root, rows)


def _load(path, **kw):
    return build.FieldProject.load(path, **kw)


def test_a_room_knows_whose_hub_it_is(tmp_path):
    """For the app, which opens a room by itself: the file that names it, wherever it lies near the room."""
    _aerie(tmp_path)
    p = _own_hub(tmp_path, ROWS.split("\n\n")[0])
    room = tmp_path / "HOME" / "HOME.field.toml"
    assert journey.hub_of(room).path == p.resolve() == journey.hub_of(str(room)).path
    assert journey.hub_of(tmp_path / "aerie" / "LIFT" / "LIFT.field.toml") is None         # a room of a story
    assert journey.hub_of(_room(tmp_path, "", fid=4600, name="ELSE", folder="ELSE")) is None
    p.write_text('[hub]\nid = 4500\nname = "H"\n' + ROWS, encoding="utf-8")               # the hub is a generated one
    assert journey.hub_of(room) is None
    p.write_text("[hub\n", encoding="utf-8")
    assert journey.hub_of(room) is None


# ---------------------------------------------------------------- the generated hub, played
def test_begin_go_home_and_continue(tmp_path):
    g = _play(_two(tmp_path))
    g.talk(AERIE, "Begin")
    assert g.shown == [("Kupo! Which journey will you take?", [AERIE, VILLAGE, STAY]),
                       ("Two knights and a very old lift.", ["Begin", "Not now"])]
    assert (g.at, g.party, g["Global.UInt16[0]"], g.flags(11000)) == (6000, [FREYA, STEINER], 300, [1])
    g.enter(6002, 7).enter(HUB_ID, 0)
    assert (g.party, g["Global.UInt16[0]"]) == ([ZIDANE], 0)
    g.talk(VILLAGE)                                                      # no blurb: the pick begins it at once
    assert (g.at, g.party) == (6100, [ZIDANE])
    g.enter(HUB_ID, 0).talk(AERIE, "Continue")
    assert g.shown[-1] == (AERIE, ["Continue", "Start over", "Not now"])
    assert (g.at, g["Global.Int16[2]"], g.party, g["Global.UInt16[0]"]) == (6002, 7, [FREYA, STEINER], 300)


def test_starting_over_asks_once_more(tmp_path):
    g = _play(_two(tmp_path)).talk(AERIE, "Begin")
    g["Global.Bit[11000]"] = 0
    g.enter(6002, 7).enter(HUB_ID, 0)
    assert g.talk(AERIE, "Start over", "No").at == HUB_ID
    assert g.shown[-1][0].startswith("Begin it again from the start?")
    g.talk(AERIE, "Start over", "Yes, start over")
    assert (g.at, g["Global.UInt16[0]"], g.flags(11000)) == (6000, 300, [1])


def test_one_story_begun_or_begun_again_keeps_what_was_done_in_the_other(tmp_path):
    """The chest that the village's room numbers itself has a number among those the first story of the file gets."""
    path = _two(tmp_path)
    well = tmp_path / "village" / "WELL" / "WELL.field.toml"
    well.write_text(well.read_text(encoding="utf-8") + '\n[[chest]]\npos = [0, -300]\nitem = "Potion"\nflag = 8720\n',
                    encoding="utf-8")
    g = _play(path).talk(VILLAGE)
    g["Global.Bit[8720]"] = g["Global.Bit[8725]"] = 1
    g.enter(HUB_ID, 0).talk(AERIE, "Begin")
    assert (g.at, g.flags(8720, 8725)) == (6000, [1, 0])
    g.enter(HUB_ID, 0).talk(AERIE, "Start over", "Yes, start over")
    assert (g.at, g.flags(8720)) == (6000, [1])
    g.enter(HUB_ID, 0).talk(VILLAGE, "Start over", "Yes, start over")
    assert (g.at, g.flags(8720)) == (6100, [0])


def test_a_finished_story_is_marked_in_the_menu(tmp_path):
    g = _play(_two(tmp_path)).talk(AERIE, "Begin").enter(HUB_ID, home.END_ENTRANCE + 3)
    assert g["Global.Int16[2]"] == 3
    g.talk(STAY)
    assert g.shown[-1][1] == [f"{AERIE} (finished)", VILLAGE, STAY] and g.at == HUB_ID
    assert g.talk(f"{AERIE} (finished)", "Continue").at == 6000


def test_cancel_is_the_row_that_does_nothing(tmp_path):
    """Whichever rows are on show: the player's Cancel picks the last one there is."""
    g = _play(_two(tmp_path))
    before = g.save[:home.CURRENT_BYTE + 1]
    assert g.talk().at == HUB_ID and g.save[:home.CURRENT_BYTE + 1] == before


def test_a_row_that_warps_into_a_room_stands_beside_the_stories(tmp_path):
    """A [[journey]] row with an `entry` starts anew at every pick, as it always did, in the order of the file."""
    aerie, village = ROWS.split("\n\n")
    g = _play(_two(tmp_path, aerie + "\n" + OLD_ROW + "\n" + village))
    g.rooms[30840] = b"\x04"
    g.talk("Dali")
    assert g.shown[-1][1] == [AERIE, "Dali", VILLAGE, STAY]
    assert (g.at, g["Global.Int16[2]"], g["Global.UInt16[0]"], g.party) == (30840, 2, 2600, [ZIDANE, VIVI])
    assert not g.flags(home.AWAY_FLAG)[0]                                # it is in no story: the hub keeps nothing of it
    assert g.enter(HUB_ID, 0).talk(AERIE, "Begin").party == [FREYA, STEINER]
    assert g.enter(HUB_ID, 0).party == [ZIDANE, VIVI]                    # ... so who came home from it is who sets out


def test_a_story_that_starts_fresh_every_time(tmp_path):
    """It forgets what was done in it. A normal game in the same save is none of its business: that keeps its flags."""
    p = _two(tmp_path)
    _with_card(tmp_path / "village", '[journey]\nresume = false\nblurb = "One morning in the village."\nscenario = 50\n')
    own = journey.home_of(journey.load_journeys(p)).windows["village"][0]
    g = _play(p)
    g["Global.UInt16[0]"], g["Global.Bit[2090]"] = 6200, 1
    g.enter(HUB_ID, 0).talk(VILLAGE, "Begin")
    assert (g.at, g["Global.UInt16[0]"]) == (6100, 50)
    g["Global.UInt16[0]"], g[f"Global.Bit[{own}]"] = 70, 1
    g.enter(6101, 2).enter(HUB_ID, 0)
    assert g["Global.UInt16[0]"] == 6200
    g.talk(VILLAGE, "Begin")
    assert g.shown[-1][1] == ["Begin", "Not now"]
    assert (g.at, g["Global.UInt16[0]"], g.flags(own, 2090)) == (6100, 50, [0, 1])


def test_a_copy_of_the_real_game_asks_before_it_clears_a_normal_game(tmp_path):
    p = _two(tmp_path)
    f = tmp_path / "village" / "campaign.toml"
    f.write_text(f.read_text(encoding="utf-8").replace("[campaign]\n", "[campaign]\nverbatim = true\n", 1), encoding="utf-8")
    g = _play(p).talk(VILLAGE)                                           # a New Game led to the hub: nothing to lose
    assert g.at == 6100
    g["Global.Bit[2090]"] = 1
    g.enter(HUB_ID, 0)
    g["Global.UInt16[0]"] = 6200                                         # as when the hub stands in a normal game
    assert g.talk(VILLAGE, "Not now").at == HUB_ID and g.flags(2090) == [1]
    assert g.shown[-1][0].replace("\n", " ") == home.WORDS["own_game"]
    assert g.talk(VILLAGE, "Begin anyway").at == 6100 and g.flags(2090) == [0]
    said = [w for w in _lint(p, rooms=False, deep=False)[1] if "copies rooms of the original game" in w]
    assert len(said) == 1 and said[0].startswith("journey 'village' ") and "asks them first" in said[0]


def test_the_menu_speaks_the_hubs_own_words(tmp_path):
    p = _two(tmp_path)
    p.write_text(p.read_text(encoding="utf-8").replace("\n\n[[journey]]", '\nprompt = "Wohin?"\nstay_text = "Ich bleibe."\n'
                 'words = { continue = "Weiter", finished = " (geschafft)" }\n\n[[journey]]', 1), encoding="utf-8")
    g = _play(p)
    assert g.talk("Ich bleibe.").shown[-1] == ("Wohin?", [AERIE, VILLAGE, "Ich bleibe."])
    g.talk(AERIE, "Begin").enter(HUB_ID, home.END_ENTRANCE).talk(f"{AERIE} (geschafft)", "Weiter")
    assert g.at == 6000


def test_a_hub_without_stories_is_written_as_before(tmp_path):
    """The generated file, and with it the built hub, only change for a file that has a story."""
    path = _write(tmp_path, OLD_ROW)
    text = journey.generate_hub(path)["path"].read_text(encoding="utf-8")
    assert "[journey_menu]" not in text and "[[choice]]" in text and "warp = 30840" in text
    _two(tmp_path)
    text = journey.generate_hub(path)["path"].read_text(encoding="utf-8")
    assert "[journey_menu]" in text and "[[choice]]" not in text and "ff9mapkit assemble-journey" in text


def test_a_hub_written_far_from_its_journeys_says_so(tmp_path):
    p = _two(tmp_path)
    far = tmp_path / "a" / "b" / "c"
    far.mkdir(parents=True)
    info = journey.generate_hub(p, far / "hub.field.toml")
    assert [w for w in info["warnings"] if "beside it, or one or two folders up" in w]
    assert build.validate(_load(info["path"], home=info["home"])) != []  # only the camera is missing
    assert not [e for e in build.validate(_load(info["path"], home=info["home"])) if "journey" in e]
    assert [e for e in build.validate(_load(info["path"])) if "there is no journeys.toml" in e]
    near = journey.generate_hub(p, tmp_path / "a" / "hub.field.toml")
    assert not [w for w in near["warnings"] if "folders up" in w]


# ---------------------------------------------------------------- a hub that is a room of yours
def test_a_room_of_yours_is_the_hub(tmp_path):
    _aerie(tmp_path)
    _village(tmp_path)
    two = (KEEPER.format("keeper", 0) + KEEPER.format("guard", 500)
           + '\n[[journey_menu]]\nnpc = "keeper"\nprompt = "Where to?"\nstay = "Nowhere"\n'
             '\n[[journey_menu]]\nnpc = "guard"\njourneys = ["village"]\n')
    p = _own_hub(tmp_path, ROWS, two)
    errors, warnings = _lint(p, rooms=True)
    assert errors == [] and not [w for w in warnings if "[hub]" in w or "the hub's room" in w]
    g = _play(p)
    assert not (tmp_path / "hub.field.toml").exists()                    # nothing is written for it
    assert [len(m) for m in g.menus.values()].count(2) == 1
    g.talk("village", who=1)
    assert g.shown[-1] == (home.WORDS["prompt"], [VILLAGE, STAY]) and g.at == 6100
    g.enter(HUB_ID, 0).talk(AERIE, "Begin")
    assert g.shown[-2] == ("Where to?", [AERIE, VILLAGE, "Nowhere"]) and g.party == [FREYA, STEINER]


def test_a_journey_row_among_rows_of_your_own(tmp_path):
    """A hand-written [[choice]]: its own rows work as they do, `cancel` still means the row it named."""
    _aerie(tmp_path)
    _village(tmp_path)
    menu = ('\n[[choice]]\nnpc = "keeper"\nprompt = "Hm?"\ncancel = 3\n'
            '[[choice.options]]\ntext = "Take a potion"\nset_flag = [13000, 1]\n'
            '[[choice.options]]\njourney = "aerie"\ntext = "Up the mountain"\nrequires_flag = 13000\n'
            '[[choice.options]]\njourney = "village"\n'
            '[[choice.options]]\ntext = "Nothing"\n')
    g = _play(_own_hub(tmp_path, ROWS, KEEPER.format("keeper", 0) + menu))
    g.talk("Take a potion")
    assert g.shown[-1][1] == ["Take a potion", VILLAGE, "Nothing"]
    g.talk("Up the mountain", "Not now")
    assert g.shown[-2][1] == ["Take a potion", "Up the mountain", VILLAGE, "Nothing"] and g.at == HUB_ID
    ch = _load(tmp_path / "HOME" / "HOME.field.toml").raw["choice"][0]
    assert ch["cancel"] == 5 and ch["options"][5]["text"] == "Nothing"


def test_a_row_may_have_a_text_of_its_own(tmp_path):
    """Also one that is no story, and one whose name the hub's file has not written well."""
    _aerie(tmp_path)
    menu = ('\n[[choice]]\nnpc = "keeper"\nprompt = "?"\n[[choice.options]]\njourney = "dali"\ntext = "To Dali"\n'
            '[[choice.options]]\njourney = "aerie"\n[[choice.options]]\ntext = "No"\n')
    g = _play(_own_hub(tmp_path, ROWS.split("\n\n")[0] + "\n" + OLD_ROW, KEEPER.format("keeper", 0) + menu))
    g.rooms[30840] = b"\x04"
    g.talk("To Dali")
    assert g.shown[-1][1] == ["To Dali", AERIE, "No"] and (g.at, g["Global.UInt16[0]"]) == (30840, 2600)


def test_the_questions_of_a_pick_look_like_their_menu(tmp_path):
    _aerie(tmp_path)
    look = 'speaker = "Mog"\nwindow_pos = [40, 60]\nbox = [9, 3]\nstyle = "plain"\ninstant = false\n'
    p = _own_hub(tmp_path, ROWS.split("\n\n")[0], KEEPER.format("keeper", 0) + MENU + look)
    _play(p)
    body = next((tmp_path / "dist_hub").rglob("us/field/4500.mes")).read_text(encoding="utf-8")
    windows = body.split("[TXID=")[1:]
    assert len(windows) == 4 and all("[STRT=9,3]" in w and "[MPOS=40,60]" in w and "Mog" in w and "[IMME]" not in w
                                     for w in windows)


def test_a_pick_stops_the_rooms_clock(tmp_path):
    """The clock of a [behavior] timer runs on into the next room unless the way out stops it."""
    _aerie(tmp_path)
    clock = ('\n[behavior]\ntimer = 60\n[[behavior.unit]]\nnpc = "keeper"\n[[behavior.unit.branch]]\n'
             'do = { hold = [0, -400] }\n')
    g = _play(_own_hub(tmp_path, ROWS.split("\n\n")[0], KEEPER.format("keeper", 0) + MENU + clock))
    menu, = g.menus[HUB_ID]
    assert menu.count(TIMER_DISARM) == 3                                 # begin, continue, start over


def test_a_menu_in_a_zone_on_the_floor(tmp_path):
    """A menu that opens when the player walks there: once per visit, and again at the next one."""
    _aerie(tmp_path)
    zone = '\n[journey_menu]\nzone = [[-100, -200], [100, -200], [100, -300], [-100, -300]]\ntrigger = "walk"\n'
    p = _own_hub(tmp_path, ROWS.split("\n\n")[0] + "\n", zone)
    assert _load(tmp_path / "HOME" / "HOME.field.toml").raw["choice"][0]["once"] is False
    g = _play(p)
    g.talk(STAY).talk()
    assert len(g.shown) == 1
    assert g.enter(HUB_ID, 0).talk(AERIE, "Begin").at == 6000


def test_a_forked_room_offers_them_too(tmp_path):
    """The game's own script runs there, whole; the moogle and his menu are added to it, with texts above its own."""
    _aerie(tmp_path)
    _village(tmp_path)
    p = _own_hub(tmp_path, ROWS, '\n[verbatim_eb]\nbin = "donor.bin"\ndonor = 350\ntext = "donor.json"\n'
                 + KEEPER.format("keeper", 0) + MENU
                 + '\n[[prop]]\nname = "sign"\nprop = "barrel"\npos = [600, -400]\ndialogue = "A sign."\n')
    (tmp_path / "HOME" / "donor.bin").write_bytes(_blank())
    (tmp_path / "HOME" / "donor.json").write_text('{"us": "[STRT=10,1]Its own line.[ENDN]"}', encoding="utf-8")
    g = _play(p).talk(AERIE, "Begin")
    assert (g.at, g.party) == (6000, [FREYA, STEINER]) and g.shown[0][1] == [AERIE, VILLAGE, STAY]
    g.enter(6001, 2).enter(HUB_ID, 0).talk(AERIE, "Start over", "No").talk(AERIE, "Continue")
    assert (g.at, g["Global.Int16[2]"]) == (6001, 2)
    texts = g.texts_of[HUB_ID]
    assert texts[0] == ("Its own line.", []) and min(k for k in texts if k) >= 1000
    says = [t for t, _rows in texts.values()]
    assert says.count("A sign.") == 1 and len(says) == 1 + 1 + 5 + 1     # its own, the menu, two stories, the sign


def test_a_hub_that_offers_nothing_itself_is_still_home(tmp_path):
    """The journeys may be picked in the room next door. Whoever comes home by a door is home all the same."""
    _aerie(tmp_path)
    p = _own_hub(tmp_path, ROWS.split("\n\n")[0], "")
    cdir = _town(tmp_path)
    campaign.build_campaign(cdir / "campaign.toml", out=tmp_path / "town_dist")
    g = _play(p).install(tmp_path / "town_dist").enter(6500, 0).talk(AERIE, "Begin")
    assert g.enter(HUB_ID, 0).party == [ZIDANE] and not g.flags(home.AWAY_FLAG)[0]


def test_stories_without_a_hub(tmp_path):
    """A journeys.toml may join campaigns and have no hub. The card counts once, nothing is recorded or offered."""
    _aerie(tmp_path, extra={"YARD": KEEPER.format("keeper", 0)})
    cdir = _town(tmp_path)
    p = tmp_path / "journeys.toml"
    p.write_text(ROWS.split("\n\n")[0], encoding="utf-8")
    g = Built(*_stories(p)).enter(6000, 0)
    assert (g.party, g["Global.UInt16[0]"]) == ([FREYA, STEINER], 300)
    g.enter(6001, 2)
    assert not any(g.save[home.Record(1).base:home.CURRENT_BYTE + 1])
    assert "[journey_menu]: the journeys.toml has no [hub] with an id" in _said(cdir / "SQUARE" / "SQUARE.field.toml")


def test_the_hub_in_a_test_slot(tmp_path):
    """The Build tab builds the room at the test slot's id. The menu is all there, and it puts a story away too."""
    p = _two(tmp_path)
    _camera(tmp_path)
    project = _load(journey.generate_hub(p)["path"])
    project.raw["field"]["id"] = 4003
    build.build_mod([project], tmp_path / "slot", mod_name="slot")
    g = Built(*_stories(p), tmp_path / "slot").enter(4003, 0).talk(AERIE, "Begin").enter(6001, 2).enter(4003, 0)
    assert g.party == [ZIDANE] and g.talk(AERIE, "Continue").at == 6001


# ---------------------------------------------------------------- somebody in a town of the game's own offers them
def _town(root, card="", *, extra="", flag_base=14000):
    """A campaign that no row lists, with a moogle in its square who offers the journeys."""
    cdir = _campaign(root, "town", 6500, ["SQUARE", "SHOP"],
                     extra={"SQUARE": BODY + KEEPER.format("keeper", 0) + MENU + extra, "SHOP": BODY})
    plan = campaign.load_campaign(cdir / "campaign.toml")
    plan.flag_base = flag_base
    (cdir / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8", newline="\n")
    return _with_card(cdir, card) if card else cdir


@pytest.mark.parametrize("card", ["", '[journey]\nname = "Town"\nparty = ["vivi"]\nscenario = 10\n'])
def test_a_moogle_in_a_town_offers_the_journeys(tmp_path, card):
    p = _two(tmp_path)
    cdir = _town(tmp_path, card)
    errors, _w = campaign.lint_campaign(campaign.load_campaign(cdir / "campaign.toml"), cdir, rooms=True)
    assert errors == []
    campaign.build_campaign(cdir / "campaign.toml", out=tmp_path / "town_dist")
    who, beat = ([VIVI], 10) if card else ([ZIDANE], 0)
    g = Built(*_stories(p), tmp_path / "town_dist").enter(6500, 0)       # New Game into the town
    assert (g.party, g["Global.UInt16[0]"]) == (who, beat)
    g.talk(AERIE, "Begin")
    assert (g.at, g.party, g["Global.UInt16[0]"]) == (6000, [FREYA, STEINER], 300)
    g.enter(6500, 1)
    assert (g.party, g["Global.UInt16[0]"]) == (who, beat)               # who they were there, and its card once only
    assert g.talk(AERIE, "Continue").at == 6000


def test_the_towns_flags_must_not_be_the_stories(tmp_path):
    p = _two(tmp_path)
    cdir = _town(tmp_path, flag_base=8712)

    def said():
        return campaign.lint_campaign(campaign.load_campaign(cdir / "campaign.toml"), cdir)[0]
    first = said()
    assert len(first) == 1 and "offer the journeys of journeys.toml" in first[0] and "Set flag_base = " in first[0]
    base = int(first[0].split("Set flag_base = ")[1].split()[0])
    plan = campaign.load_campaign(cdir / "campaign.toml")
    plan.flag_base = base
    (cdir / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8", newline="\n")
    assert said() == []                                                  # the advice is one that helps
    lo, hi, _k = journey.home_near(cdir).windows["village"]
    assert base > hi and p
    _town(tmp_path, flag_base=home.floor(2) - 64)
    assert "keeps the player's place in each story" in said()[0]


def test_a_town_for_which_no_flags_are_left(tmp_path):
    """The advice never names a number that would lead into the records."""
    p = _two(tmp_path)
    cdir = _town(tmp_path)
    plan = campaign.load_campaign(cdir / "campaign.toml")
    plan.flag_base, plan.flags_per_field = 8712, 2600
    (cdir / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8", newline="\n")
    said = journey.flags_beside(plan, cdir)
    assert len(said) == 1 and "There are none left that would fit" in said[0] and "flag_base =" not in said[0]
    assert p.is_file()


def test_a_town_that_offers_nothing_is_checked_as_before(tmp_path):
    """Two campaigns side by side that are never in one save may have the same flags."""
    _two(tmp_path)
    cdir = _campaign(tmp_path, "town", 6500, ["SQUARE"], extra={"SQUARE": BODY})
    assert campaign.lint_campaign(campaign.load_campaign(cdir / "campaign.toml"), cdir)[0] == []


# ---------------------------------------------------------------- what is wrong is said, in the file's own words
def _said(path, **kw) -> str:
    return "\n".join(build.validate(_load(path, **kw)))


def test_journeys_without_a_file_that_lists_them(tmp_path):
    room = _room(tmp_path, KEEPER.format("keeper", 0) + MENU)
    assert "[journey_menu]: there is no journeys.toml that lists a journey beside this room" in _said(room)
    assert "[[choice]]" not in _said(room)


def test_the_nearest_file_is_not_the_one_whose_hub_the_room_is(tmp_path):
    _aerie(tmp_path)
    room = _room(tmp_path, KEEPER.format("keeper", 0) + MENU)
    row = '\n[[journey]]\nid = "{}"\nentry = 4100\n'
    (tmp_path / "journeys.toml").write_text('[hub]\nname = "A"\nid = 4700\n' + row.format("far"), encoding="utf-8")
    (tmp_path / "HOME" / "journeys.toml").write_text(f'[hub]\nname = "B"\nid = {HUB_ID}\n' + row.format("near"),
                                                     encoding="utf-8")
    assert [o["text"] for o in _load(room).raw["choice"][0]["options"]] == ["Near", STAY]
    room.write_text(room.read_text(encoding="utf-8").replace(str(HUB_ID), "4700"), encoding="utf-8")
    assert [o["text"] for o in _load(room).raw["choice"][0]["options"]] == ["Far", STAY]


def test_a_town_beside_a_hub_that_can_not_be_read(tmp_path):
    _aerie(tmp_path)
    cdir = _town(tmp_path)
    (tmp_path / "journeys.toml").write_text('[hub]\nroom = "nowhere.field.toml"\n\n' + ROWS.split("\n\n")[0],
                                            encoding="utf-8")
    said = _said(cdir / "SQUARE" / "SQUARE.field.toml")
    assert "[journey_menu]: journeys.toml: [hub] room = 'nowhere.field.toml': there is no such file" in said


def test_a_story_without_a_first_room(tmp_path):
    cdir = _aerie(tmp_path)
    toml = cdir / "campaign.toml"
    toml.write_text(toml.read_text(encoding="utf-8").replace('entry_field     = "LIFT"', 'entry_field     = "LIFTT"', 1),
                    encoding="utf-8")
    _own_hub(tmp_path, ROWS.split("\n\n")[0])
    assert "journey 'aerie' has no first room" in _said(tmp_path / "HOME" / "HOME.field.toml")


def test_a_menu_with_journeys_starts_on_its_first_row(tmp_path):
    _aerie(tmp_path)
    _own_hub(tmp_path, ROWS.split("\n\n")[0], KEEPER.format("keeper", 0) + '\n[[choice]]\nnpc = "keeper"\nprompt = "?"\n'
             'default = 1\n[[choice.options]]\njourney = "aerie"\n[[choice.options]]\ntext = "No"\n')
    said = build.validate(_load(tmp_path / "HOME" / "HOME.field.toml"))
    assert len(said) == 1 and "[[choice]] #0: default = 1 can't be kept" in said[0]


def test_a_menu_too_long_to_leave_rows_out(tmp_path):
    rows = "".join(f'[[choice.options]]\ntext = "{i}"\n' for i in range(16))
    p = _room(tmp_path, KEEPER.format("keeper", 0) + '\n[[choice]]\nnpc = "keeper"\nprompt = "?"\n' + rows)
    assert _said(p) == ""
    p.write_text(p.read_text(encoding="utf-8") + '[[choice.options]]\ntext = "x"\nrequires_flag = 9000\n', encoding="utf-8")
    assert "[[choice]] #0 has 17 rows and can leave some of them out" in _said(p)


def test_the_lint_calls_the_menu_by_its_name(tmp_path):
    """Everywhere: some of its lines say `choice #0`, others `[[choice]] #0`."""
    _aerie(tmp_path)
    _own_hub(tmp_path, ROWS.split("\n\n")[0],
             KEEPER.format("keeper", 0) + MENU + 'prompt = "Where{/} to?"\nstyle = "dark"\n')
    project = _load(tmp_path / "HOME" / "HOME.field.toml")
    assert "[journey_menu] prompt: {/} with no colour span open" in build.lint_logic(project)
    assert "[journey_menu] unknown window style 'dark'" in "\n".join(build.validate(project))


def test_a_room_of_a_story_can_not_offer_them(tmp_path):
    _aerie(tmp_path, extra={"YARD": KEEPER.format("keeper", 0) + MENU})
    p = _write(tmp_path, '[[journey]]\ncampaigns = ["aerie"]\n')
    assert "this room is in the story 'aerie'" in _said(tmp_path / "aerie" / "YARD" / "YARD.field.toml")
    assert [e for e in _lint(p, rooms=True)[0] if "YARD" in e and "this room is in the story 'aerie'" in e]


@pytest.mark.parametrize("menu, says", [
    ('journeys = ["highgale"]', "there is no journey 'highgale' in the journeys.toml. It has 'aerie', 'village'."),
    ('journeys = "aerie"', "journeys must be a list of ids"),
    ('journeys = []', "journeys must be a list of ids"),
    ('npc = "nobody"', "[journey_menu]"),
])
def test_a_wrong_menu_is_named_as_the_file_has_it(tmp_path, menu, says):
    _aerie(tmp_path)
    _village(tmp_path)
    text = MENU.replace('npc = "keeper"', menu) if menu.startswith("npc") else MENU + menu + "\n"
    p = _own_hub(tmp_path, ROWS, KEEPER.format("keeper", 0) + text)
    said = _said(tmp_path / "HOME" / "HOME.field.toml")
    assert says in said and "[[choice]] #" not in said
    assert [e for e in _lint(p, rooms=True)[0] if says in e]
    assert main(["lint-journey", str(p)]) == 2


def test_the_spelling_check_knows_the_menu(tmp_path):
    _aerie(tmp_path)
    keys = 'prompt = "?"\nstay = "No"\njourneys = ["aerie"]\n'
    _own_hub(tmp_path, ROWS.split("\n\n")[0], KEEPER.format("keeper", 0) + MENU + keys)
    assert build.lint_unknown_keys(_load(tmp_path / "HOME" / "HOME.field.toml")) == []
    _own_hub(tmp_path, ROWS.split("\n\n")[0], KEEPER.format("keeper", 0) + MENU + keys.replace("stay", "sty"))
    said = build.lint_unknown_keys(_load(tmp_path / "HOME" / "HOME.field.toml"))
    assert len(said) == 1 and "sty" in said[0] and "[journey_menu]" in said[0]


@pytest.mark.parametrize("row, says", [
    ('journey = "aerie"\nwarp = 6000', "can't also have warp. How the story starts is in the [journey] table"),
    ('journey = "aerie"\nset_flags = [{ flag = 9000, value = 1 }]', "can't also have set_flags"),
    ('journey = "mill"', "there is no journey 'mill'"),
])
def test_a_wrong_journey_row(tmp_path, row, says):
    _aerie(tmp_path)
    _village(tmp_path)
    _own_hub(tmp_path, ROWS, KEEPER.format("keeper", 0) + '\n[[choice]]\nnpc = "keeper"\nprompt = "?"\n'
             f'[[choice.options]]\n{row}\n[[choice.options]]\ntext = "No"\n')
    assert "[[choice]] #0 option 0: " in _said(tmp_path / "HOME" / "HOME.field.toml")
    assert says in _said(tmp_path / "HOME" / "HOME.field.toml")


def test_a_journey_can_not_be_picked_from_an_ate(tmp_path):
    _aerie(tmp_path)
    _own_hub(tmp_path, ROWS.split("\n\n")[0], '\n[ate]\nprompt = "?"\n[[ate.options]]\njourney = "aerie"\ntext = "A"\n')
    assert "[ate]: a row can't have `journey`" in _said(tmp_path / "HOME" / "HOME.field.toml")


def test_two_menus_on_one_person(tmp_path):
    _aerie(tmp_path)
    _village(tmp_path)
    _own_hub(tmp_path, ROWS, KEEPER.format("keeper", 0) + '\n[[journey_menu]]\nnpc = "keeper"\njourneys = ["aerie"]\n'
             '\n[[journey_menu]]\nnpc = "keeper"\njourneys = ["village"]\n')
    notes = build.lint_logic(_load(tmp_path / "HOME" / "HOME.field.toml"))
    assert [n for n in notes if "NPC 'keeper' has 2 menus ([[journey_menu]] #0, [[journey_menu]] #1): only "
                                "[[journey_menu]] #1 opens" in n]


def test_more_stories_than_the_mark_has_room_for(tmp_path):
    """16 rows are what the game can leave out of a menu; past that the marks go, and the menu says so."""
    rows = []
    for i in range(9):
        _campaign(tmp_path, f"c{i}", 6000 + 10 * i, [f"R{i}"], extra={f"R{i}": BODY})
        rows.append(f'[[journey]]\ncampaigns = ["c{i}"]\n')
    _own_hub(tmp_path, "\n".join(rows))
    project = _load(tmp_path / "HOME" / "HOME.field.toml")
    ch = project.raw["choice"][0]
    assert len(ch["options"]) == 10 and not choice.can_hide(ch["options"])
    assert [n for n in build.lint_logic(project) if "doesn't show which stories are finished" in n]
    assert build.validate(project) == []


def test_a_campaign_that_is_not_made_yet(tmp_path):
    """The rest of the menu works, and the file's own check says what is missing."""
    _aerie(tmp_path)
    _own_hub(tmp_path, ROWS)
    project = _load(tmp_path / "HOME" / "HOME.field.toml")
    assert build.validate(project) == [] and [o["text"] for o in project.raw["choice"][0]["options"]][0] == AERIE
    assert [n for n in build.lint_logic(project) if "without 'village', whose campaign is not made yet" in n]
    (tmp_path / "aerie" / "campaign.toml").unlink()
    assert "no journey can be offered yet" in _said(tmp_path / "HOME" / "HOME.field.toml")


# ---------------------------------------------------------------- the check of a hub that is a room
@pytest.mark.parametrize("hub_line, says", [
    ('room = "HOME/nowhere.field.toml"', "there is no such file"),
    ('room = "HOME"', "[hub] room = 'HOME'"),
    ('room = "HOME/empty.field.toml"', "has no [field] with an id and a name"),
    ('room = "HOME/HOME.field.toml"\nid = 4600', "The room's own file says it"),
])
def test_a_hub_room_that_can_not_be_read(tmp_path, hub_line, says):
    _aerie(tmp_path)
    p = _own_hub(tmp_path, ROWS.split("\n\n")[0])
    (tmp_path / "HOME" / "empty.field.toml").write_text("[camera]\n", encoding="utf-8")
    p.write_text(p.read_text(encoding="utf-8").replace('room = "HOME/HOME.field.toml"', hub_line, 1), encoding="utf-8")
    errors, _w = _lint(p)
    assert len(errors) == 1 and says in errors[0]
    if "nowhere" in hub_line or "4600" in hub_line:                      # its stories would be built without a hub
        with pytest.raises(ValueError, match="hub"):
            campaign.build_campaign(tmp_path / "aerie" / "campaign.toml", out=tmp_path / "d")


def test_a_hub_that_is_also_a_room_of_a_campaign(tmp_path):
    _aerie(tmp_path)
    p = _write(tmp_path, "")
    p.write_text('[hub]\nroom = "aerie/YARD/YARD.field.toml"\n\n' + ROWS.split("\n\n")[0], encoding="utf-8")
    errors, _w = _lint(p)
    assert len(errors) == 1 and "is a room of the campaign in" in errors[0] and "take its [[field]] out" in errors[0]
    assert "which is the story 'aerie'" in errors[0]


def _hub_lint(tmp_path, extra="", *, keys="", menu=MENU, **kw):
    _aerie(tmp_path)
    _village(tmp_path)
    return _lint(_own_hub(tmp_path, ROWS, KEEPER.format("keeper", 0) + menu + extra, keys=keys), **kw)


def test_keys_of_the_generated_hub_are_the_rooms_own_now(tmp_path):
    errors, warnings = _hub_lint(tmp_path, keys='prompt = "Hm?"\nnarrator_pos = [1, 2]\nwords = { stay = "No" }\n')
    assert errors == [] and [w for w in warnings if "[hub] prompt, narrator_pos: nothing reads them" in w]


def test_a_hub_that_offers_nothing(tmp_path):
    assert [w for w in _hub_lint(tmp_path, menu="")[1] if "offers no journey" in w]


def test_a_door_from_the_hub_into_a_story(tmp_path):
    """It leads there, but nobody has begun it."""
    said = [w for w in _hub_lint(tmp_path, DOOR.format(6001, 0))[1] if "a door leads into field 6001" in w]
    assert len(said) == 1 and "'aerie'" in said[0] and "[journey_menu]" in said[0]
    assert not [w for w in _hub_lint(tmp_path, DOOR.format(6500, 0))[1] if "leads into field" in w]


@pytest.mark.parametrize("flag, why", [
    (8720, "that the rooms of campaign 'aerie' get"), (11000, "also that of the shared flag 'lift_down'"),
    (home.Record(1).finished, "keeps the player's place in each story"),
])
def test_a_flag_of_the_hubs_room_that_is_taken(tmp_path, flag, why):
    event = ('\n[[event]]\nzone = [[-10, -200], [10, -200], [10, -210], [-10, -210]]\nmessage = "x"\nflag = {}\n')
    errors, _w = _hub_lint(tmp_path, event.format(flag))
    assert len(errors) == 1 and why in errors[0] and f"sets story flag {flag}" in errors[0]
    free = int(errors[0].split("for example ")[1].rstrip("."))
    assert _hub_lint(tmp_path, event.format(free))[0] == []


def test_the_hubs_room_can_name_a_shared_flag_of_its_journeys(tmp_path, monkeypatch):
    """"unknown flag name", said the check of the hub, and its deploy: only the campaigns were given the names. Nor does a
    check say that nothing sets it when a room of a story does."""
    _aerie(tmp_path, extra={"HALL": '\n[[on_entry]]\nonce = false\nset_flags = [{ flag = "fair_open" }]\n'})
    clown = '\n[[npc]]\nname = "clown"\nmodel = 220\npos = [300, -400]\nrequires_flag = "fair_open"\n'
    p = _own_hub(tmp_path, ROWS.split("\n\n")[0] + '\n[[flag]]\nname = "fair_open"\nindex = 14000\n',
                 KEEPER.format("keeper", -400) + MENU + clown)
    errors, _warnings = journey.lint_manifest(journey.load_journeys(p), rooms=True)
    assert errors == []
    room = tmp_path / "HOME" / "HOME.field.toml"
    for hub_room in (_load(room), journey.hub_project(journey.generate_hub(p))):
        assert next(n for n in hub_room.raw["npc"] if n["name"] == "clown")["requires_flag"] == 14000
        assert build.lint_logic(hub_room) == []
    assert main(["lint", str(room)]) == 0
    rc, ids = _install(p, tmp_path, monkeypatch, "")
    assert rc == 0 and HUB_ID in [i for folder in ids.values() for i in folder]


def test_a_flag_name_the_hubs_room_doesnt_know(tmp_path):
    errors, _w = _hub_lint(tmp_path, '\n[[on_entry]]\nset_flags = [{ flag = "nope", value = 1 }]\n')
    assert len(errors) == 1 and "nope" in errors[0] and "the hub's room" in errors[0]


# ---------------------------------------------------------------- the whole deploy
@pytest.mark.parametrize("single", [None, ""])
def test_the_deploy_installs_a_hub_of_your_own(tmp_path, monkeypatch, capsys, single):
    _aerie(tmp_path, extra={"HALL": DOOR.format(HUB_ID, 0)})
    _village(tmp_path)
    p = _own_hub(tmp_path, ROWS)
    before = (tmp_path / "HOME" / "HOME.field.toml").read_bytes()
    rc, got = _install(p, tmp_path, monkeypatch, single)
    assert rc == 0 and set().union(*got.values()) == {HUB_ID, 6000, 6001, 6002, 6100, 6101}
    assert (tmp_path / "HOME" / "HOME.field.toml").read_bytes() == before and not (tmp_path / "hub.field.toml").exists()
    assert "Traceback" not in capsys.readouterr().err


def test_the_command_says_that_the_hub_is_yours(tmp_path, capsys):
    _aerie(tmp_path)
    _village(tmp_path)
    p = _own_hub(tmp_path, ROWS)
    assert main(["assemble-journey", str(p)]) == 0
    assert "is your own room" in capsys.readouterr().out
    assert main(["gen-hub", str(p)]) == 2
    assert "[hub] room" in capsys.readouterr().err


# ---------------------------------------------------------------- what a second start leaves alone
def test_a_table_that_two_campaigns_keep_is_not_emptied(tmp_path):
    table = ('\n[[npc]]\nname = "keeper"\nmodel = "GEO_NPC_F0_CSO"\npos = [0, -400]\n\n[behavior]\n[[behavior.table]]\n'
             'name = "visits"\nid = 6004880\nvalues = [3, 4]\npersist = true\n[[behavior.unit]]\nnpc = "keeper"\n'
             '[[behavior.unit.branch]]\ndo = { hold = [0, -400] }\n')
    _aerie(tmp_path, extra={"YARD": table})
    _village(tmp_path)
    p = _write(tmp_path, ROWS)

    def emptied():
        m = journey.load_journeys(p)
        return journey.Home(m, journey.load_campaign_plans(m)).place("aerie", 6000).story.clears.tables
    assert emptied() == (6004880,)
    _campaign(tmp_path, "village", 6100, ["GATE", "WELL"], extra={"GATE": BODY + table, "WELL": BODY})
    assert emptied() == ()
