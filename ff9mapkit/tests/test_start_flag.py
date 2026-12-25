"""A start card has a story flag of its own that says "this has happened": ``start_flag`` in the [journey] table.

Where no hub starts a story, its first room does, once per save. All cards had one bit for that, so with two campaigns in
one game the second story began without its party and its story point. That bit still counts for a card that names none, and
it is the one that a visit to a hub sets: whoever has been there starts their stories there.

All pure: hand-made campaigns, and the scripts are played through as in test_startcard.py."""
from __future__ import annotations

import tomllib

import pytest

from ff9mapkit import campaign, flags, home, journey, savenumbers

from ._playthrough import Game
from .test_flag_rows import CHEST, EVENT, F, SCENE, _numbered, _plan
from .test_journey_doors import BODY, DOOR
from .test_journeystart import _write
from .test_startcard import FREYA, HUB_ID, STEINER, VIVI, ZIDANE, _lint, _rooms, _stub, _with_card

SHARED = flags.JOURNEY_START_FLAG
LAMP, RAIN = F, F + 1024                                 # where the rooms of the two campaigns have their flags


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    _stub(monkeypatch)


def _text(cdir) -> str:
    return (cdir / "campaign.toml").read_text(encoding="utf-8")


def _start(cdir, **card) -> dict:
    """Give a campaign a card, as the dialog does: the ``[journey]`` table that its file has then."""
    plan = _plan(cdir)
    text = campaign.set_start(_text(cdir), room=plan.entry_name, entrance=0, card=card, folder=cdir)
    (cdir / "campaign.toml").write_text(text, encoding="utf-8", newline="\n")
    return tomllib.loads(text)["journey"]


def _two(root, *, own=True) -> list:
    """Two campaigns, each with a card. ``own`` = as the kit makes one now; else the cards name no number."""
    lamp = _numbered(root, "lamp", 6000, ["GATE", "WELL"], [LAMP, LAMP + 16], extra=dict.fromkeys(["GATE", "WELL"], BODY))
    rain = _numbered(root, "rain", 6100, ["ROOF"], [RAIN], extra={"ROOF": BODY})
    if own:
        _start(lamp, party=["freya", "steiner"], scenario=300)
        _start(rain, party=["vivi"], scenario=700)
    else:
        _with_card(lamp, '[journey]\nparty = ["freya", "steiner"]\nscenario = 300\n')
        _with_card(rain, '[journey]\nparty = ["vivi"]\nscenario = 700\n')
    return [lamp, rain]


def _alone(cdirs) -> Game:
    """The game with these campaigns in it, each built by itself and none with a hub."""
    rooms = {}
    for cdir in cdirs:
        campaign.build_campaign(cdir / "campaign.toml", out=cdir / "dist")
        rooms.update(_rooms(cdir / "dist"))
    return Game(rooms)


def _now(g) -> tuple:
    return g.party, g["Global.UInt16[0]"]


# ---------------------------------------------------------------- what the rooms do
@pytest.mark.parametrize("own", [True, False])
def test_two_stories_in_one_game_without_a_hub(tmp_path, own):
    g = _alone(_two(tmp_path, own=own)).enter(6000, 0)
    assert _now(g) == ([FREYA, STEINER], 300)
    g["Global.UInt16[0]"] = 350
    g.enter(6100, 0)                                                    # out of the one, into the other
    assert _now(g) == (([VIVI], 700) if own else ([FREYA, STEINER], 350))
    g["Global.UInt16[0]"], g.places = 720, [ZIDANE, None, None, None]
    for room in (6000, 6100, 6001, 6100):                               # each of them once
        assert _now(g.enter(room, 1)) == ([ZIDANE], 720)
    assert g.flags(SHARED) == [int(not own)]


def _hubs(root, *, hub_beside: bool) -> tuple:
    """The same two as the stories of a hub, whose room is there or not. New Game goes straight into the first."""
    _two(root)
    man = journey.load_journeys(_write(root, '[[journey]]\ncampaigns = ["lamp"]\n\n[[journey]]\ncampaigns = ["rain"]\n'))
    rooms = {}
    for i, step in enumerate(journey.build_deploy_plan(man).campaign_steps):
        campaign.build_campaign(step.campaign_path, out=root / f"d{i}", flag_base=step.flag_base, own_text_blocks=True,
                                joined=step.joined, adopt=hub_beside and not i)
        rooms.update(_rooms(root / f"d{i}"))
    stories = journey.Home(man, journey.load_campaign_plans(man)).stories
    if hub_beside:
        rooms[HUB_ID] = home.arrival_body(stories)
    return Game(rooms).enter(6000, 0), *stories


def test_the_stories_of_a_hub_that_is_not_installed(tmp_path):
    g, _lamp, _rain = _hubs(tmp_path, hub_beside=False)
    assert _now(g) == ([FREYA, STEINER], 300) and _now(g.enter(6100, 0)) == ([VIVI], 700)
    assert not any(g.save[home.HOME.base:home.CURRENT_BYTE + 1])


def test_with_the_hub_there_only_a_pick_starts_a_story(tmp_path):
    """New Game went straight into the first story, so that one counts as picked. Whoever gets into the first room of the
    other one some other way has not begun it."""
    g, lamp, rain = _hubs(tmp_path, hub_beside=True)
    assert _now(g) == ([FREYA, STEINER], 300) and g.flags(SHARED) == [1]
    assert _now(g.enter(6100, 0)) == ([FREYA, STEINER], 300)
    g.enter(6001, 2).enter(HUB_ID, 0)
    assert g.party == [ZIDANE]
    g.enter(HUB_ID, 0).run(home.begin_body(rain))
    assert (g.at, *_now(g)) == (6100, [VIVI], 700)
    g.enter(HUB_ID, 0).run(home.continue_body(lamp))
    assert (g.at, *_now(g)) == (6001, [FREYA, STEINER], 300)
    g.enter(HUB_ID, 0).run(home.begin_body(lamp))                       # over again: its flags are cleared, that one too
    g["Global.UInt16[0]"] = 350
    assert g.enter(6000, 1)["Global.UInt16[0]"] == 350


# ---------------------------------------------------------------- where the number comes from
def test_a_new_card_says_a_free_flag_of_its_first_room(tmp_path):
    cdir = _numbered(tmp_path, "lamp", 6000, ["GATE", "WELL"], [LAMP, LAMP + 16],
                     extra={"GATE": BODY + SCENE.format("the gate") + CHEST.format(LAMP + 15),
                            "WELL": BODY + CHEST.format(LAMP + 14)})
    assert _start(cdir, party=["vivi"]) == {"party": ["vivi"], "start_flag": LAMP + 13}
    line = next(ln for ln in _text(cdir).splitlines() if ln.startswith("start_flag"))
    assert line == f"start_flag = {LAMP + 13}   {campaign._USED_SAYS}"
    assert campaign.lint_campaign(_plan(cdir), cdir)[0] == []
    # it is taken from now on: by the picks of new flags, and beside the campaign too
    raw = campaign.load_room(cdir / "GATE" / "GATE.field.toml")
    assert campaign.pick_member_flag(_plan(cdir), "GATE", raw, also_taken={LAMP + 14}) == LAMP + 12
    assert {LAMP + 13} <= journey.flags_near(tmp_path / "rain").beside


def test_a_first_room_that_has_used_all_of_its_flags(tmp_path):
    cdir = _numbered(tmp_path, "lamp", 6000, ["GATE", "WELL"], [LAMP, LAMP + 16],
                     extra={"GATE": BODY + "".join(CHEST.format(LAMP + i) for i in range(16)), "WELL": BODY})
    assert _start(cdir, name="A")["start_flag"] == LAMP + 32            # behind the campaign's own
    assert campaign.lint_campaign(_plan(cdir), cdir)[0] == []


def test_who_gets_none(tmp_path):
    lamp, rain = _two(tmp_path, own=False)
    assert "start_flag" not in _start(lamp, name="A")                   # a card that is there: a save may know it by 8608
    old = _numbered(tmp_path, "mill", 6200, ["WHEEL"], [None], extra={"WHEEL": BODY})
    assert "start_flag" not in _start(old, name="M")                    # rows without numbers: a hub moves their rooms' flags
    gone = _numbered(tmp_path, "dusk", 6300, ["LANE"], [F + 4096], extra={"LANE": BODY})
    (gone / "LANE" / "LANE.field.toml").write_text("[field\n", encoding="utf-8")
    assert _start(gone, name="D") == {"name": "D"}                      # nobody can tell which are free
    assert _plan(rain).start_flag == SHARED and _plan(old).start_flag == SHARED
    assert "start_flag" not in tomllib.loads(campaign.set_start(_text(rain), room="ROOF", entrance=0, card={}))["journey"]


def test_the_number_goes_along_when_the_flags_are_exchanged(tmp_path):
    """`write-numbers --new-flags`, where another campaign near this one has the same flags."""
    lamp = _two(tmp_path)[0]
    twin = _numbered(tmp_path, "twin", 6400, ["YARD"], [LAMP], extra={"YARD": BODY})
    assert _start(twin, name="T")["start_flag"] == LAMP + 15 == _plan(lamp).start_flag
    savenumbers.new_flags(twin / "campaign.toml").apply()
    plan = _plan(twin)
    first = plan.members[0].flags[0]
    assert plan.start_flag == first + 15 and first != LAMP and _plan(lamp).start_flag == LAMP + 15


# ---------------------------------------------------------------- the checks
@pytest.mark.parametrize("line, says", [
    ("start_flag = 200", "start_flag: 200 is no story flag of yours. Those are 8712-14663"),
    ("start_flag = 14664", "start_flag: 14664 is no story flag of yours"),
    ('start_flag = "lit"', "start_flag must be a whole number (got 'lit')"),
    ('party = ["frey"]', "party: unknown party member 'frey'"),
    ("scenario = 40000", "scenario 40000 out of range"),
    ('flags = [{ flag = "nobody" }]', "flags: unknown flag name 'nobody'"),
])
def test_a_wrong_value_shows_in_the_campaigns_own_check(tmp_path, line, says):
    """Only a hub's check read the cards: a campaign without one built with a misspelled name left out."""
    cdir = _with_card(_numbered(tmp_path, "lamp", 6000, ["GATE"], [LAMP], extra={"GATE": BODY}), f"[journey]\n{line}\n")
    errors, _w = campaign.lint_campaign(_plan(cdir), cdir)
    assert len(errors) == 1 and errors[0].startswith("[journey] ") and says in errors[0]
    with pytest.raises(campaign.CampaignError, match="lint"):
        campaign.build_campaign(cdir / "campaign.toml", out=tmp_path / "d")
    _write(tmp_path, '[[journey]]\ncampaigns = ["lamp"]\n')              # ... and it says so as a hub's story too
    if "must be" not in says:                                           # (with that one the journeys file can't be read)
        assert says in campaign.lint_campaign(_plan(cdir), cdir)[0][0]
        assert len([e for e in _lint(tmp_path / "journeys.toml")[0] if says in e]) == 1


def test_a_key_nothing_reads_and_a_first_room_with_a_start_of_its_own(tmp_path):
    cdir = _with_card(_numbered(tmp_path, "lamp", 6000, ["GATE"], [LAMP], extra={"GATE": BODY + "\n[startup]\nscenario = 50\n"}),
                      '[journey]\nscenario = 300\npartie = ["vivi"]\n')
    errors, warnings = campaign.lint_campaign(_plan(cdir), cdir)
    assert errors == []
    assert [w for w in warnings if "nothing reads 'partie'" in w and "'party'" in w]
    assert [w for w in warnings if "its first room GATE sets its own starting state every time" in w and "story 50, not 300" in w]


@pytest.mark.parametrize("room, shared, whose", [
    (CHEST.format(LAMP + 5), [], "GATE's [[chest]]"),
    (EVENT.format(0) * 5, [], "GATE's [[event]]"),                       # 8713-8717, which the build hands out
    ("", [{"name": "lit", "index": F + 200}], "the shared flag 'lit'"),
])
def test_one_number_for_two_things_is_an_error(tmp_path, room, shared, whose):
    n = shared[0]["index"] if shared else LAMP + 5
    cdir = _numbered(tmp_path, "lamp", 6000, ["GATE"], [LAMP], extra={"GATE": BODY + room}, flags=shared)
    _with_card(cdir, f"[journey]\nstart_flag = {n}\n")
    said = [e for e in campaign.lint_campaign(_plan(cdir), cdir)[0] if "start_flag" in e]
    assert len(said) == 1 and f"start_flag = {n} is the number of {whose}" in said[0] and "for example 87" in said[0]


@pytest.mark.parametrize("saves, where", [
    (("save = 2\n", "save = 5\n"), "place in the story 'rain'"), (("", ""), "place in each story")])
def test_a_number_in_the_hubs_memory_is_an_error(tmp_path, saves, where):
    """With New Game straight into a story the first room sets it, in a save where the hub has a record of each story."""
    lamp, _rain = _two(tmp_path)
    _write(tmp_path, "\n".join(f'[[journey]]\ncampaigns = ["{f}"]\n{s}' for f, s in zip(("lamp", "rain"), saves)))
    assert not [e for e in campaign.lint_campaign(_plan(lamp), lamp)[0] if "start_flag" in e]
    n = home.Record(5 if saves[0] else 2).flags[7]
    p = lamp / "campaign.toml"
    p.write_text(_text(lamp).replace(f"start_flag = {LAMP + 15}", f"start_flag = {n}"), encoding="utf-8")
    said = [e for e in campaign.lint_campaign(_plan(lamp), lamp)[0] if "start_flag" in e]
    assert len(said) == 1 and f"start_flag = {n} lies in the " in said[0] and where in said[0] and "for example 87" in said[0]
    assert [e for e in _lint(tmp_path / "journeys.toml")[0] if f"start_flag = {n} lies in" in e]


@pytest.mark.parametrize("own, hub, told", [(False, False, True), (True, False, False), (False, True, True), (True, True, False)])
def test_a_door_into_a_story_that_would_not_start(tmp_path, own, hub, told):
    """The first room of a campaign beside this one, whose card counts as used by the time somebody walks in."""
    lamp, _rain = _two(tmp_path, own=own)
    if hub:
        _write(tmp_path, '[[journey]]\ncampaigns = ["lamp"]\n')
    room = lamp / "WELL" / "WELL.field.toml"
    room.write_text(room.read_text(encoding="utf-8") + DOOR.format(6100, 0), encoding="utf-8")
    said = [w for w in campaign.lint_campaign(_plan(lamp), lamp)[1] if "6100 leads to ROOF of campaign 'rain'" in w]
    assert len(said) == 1 and (f"story flag {SHARED}, which says that it has" in said[0]) is told


def test_two_stories_of_a_hub_never_share_it(tmp_path):
    lamp, rain = _two(tmp_path)
    p = rain / "campaign.toml"
    p.write_text(_text(rain).replace(f"start_flag = {RAIN + 15}", f"start_flag = {LAMP + 15}"), encoding="utf-8")
    errors, _w = _lint(_write(tmp_path, '[[journey]]\ncampaigns = ["lamp"]\n\n[[journey]]\ncampaigns = ["rain"]\n'))
    assert [e for e in errors if f"story flag {LAMP + 15}" in e and "the start_flag of its card" in e]
