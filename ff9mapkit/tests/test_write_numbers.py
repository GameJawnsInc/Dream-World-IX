"""`ff9mapkit write-numbers`: the numbers that a save knows a mod by, written into files that say none yet (savenumbers.py).

In such a file they follow from the places of the rows. The command writes down what follows from them today, so the game has
to get the very same files before and after it. With ``--new-flags`` a campaign gets other story flags instead, where two
that were made apart have the same ones.

All pure: hand-made campaigns, and the hubs are built as in test_home_hub.py, on any checkout."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import tomllib
from pathlib import Path

import pytest

from ff9mapkit import build, campaign, flags, home, journey, rearrange, savenumbers, tomlcache, tomltext
from ff9mapkit.campaign import CampaignError
from ff9mapkit.cli import main

from ._playthrough import stand_in
from .test_flag_rows import CHEST, EVENT, SCENE, _numbered, _plan
from .test_home_hub import KEEPER, MENU, _own_hub, _room, _stories
from .test_journey_doors import BODY
from .test_journeystart import _campaign, _write
from .test_rearrange_stories import DALI
from .test_startcard import _lint, _with_card

F = flags.FIRST_SAFE_FLAG
LAMP, RAIN, MILL = F, F + 1024, F + 2048                 # where the campaigns of _three lie, as the hub's file counts them
ZONE = "zone = [[-100, -200], [100, -200], [100, -300], [-100, -300]]\n"
WALK = '\n[[choice]]\ntrigger = "walk"\nprompt = "Go?"\noptions = [{ text = "Yes" }, { text = "No" }]\n' + ZONE
ROW = '[[journey]]\nid = "{0}"\ncampaigns = ["{0}"]   # {0}, mine\n\n'


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    stand_in(monkeypatch)


def _made(root, folder, base, rooms, **kw):
    """A campaign of rooms that have a floor; ``rooms`` = {room: what else is in it}."""
    return _campaign(root, folder, base, list(rooms), extra={r: BODY + more for r, more in rooms.items()}, **kw)


def _three(root):
    """A hub with three stories and a room that the game has, in files that say no numbers."""
    _made(root, "lamp", 6000, {"GATE": SCENE.format("the gate") + EVENT.format(0) + EVENT.format(1), "WELL": WALK})
    _made(root, "rain", 6100, {"ROOF": CHEST.format(RAIN + 63) + EVENT.format(0)})
    _made(root, "mill", 6200, {"WHEEL": SCENE.format("the wheel"), "ATTIC": EVENT.format(0)})
    return _own_hub(root, ROW.format("lamp") + ROW.format("rain") + DALI + "\n" + ROW.format("mill"))


def _text(path) -> str:
    return path.read_text(encoding="utf-8")


def _read(path) -> dict:
    return tomllib.loads(_text(path))


def _said(cdir) -> dict:
    """``{room: what its row says of its story flags}``."""
    return {f["name"]: f.get("flags") for f in _read(cdir / "campaign.toml")["field"]}


def _saves(path) -> dict:
    return {j.id: j.save for j in journey.load_journeys(path).rows}


def _known(path) -> dict:
    """``{story: (its record in a save, the story flags of its campaigns)}``."""
    h = journey.home_of(journey.load_journeys(path))
    return {s.id: (s.record, [h.spans[f] for f in j.campaigns]) for j, s in zip(h.rows, h.stories)}


def _game(path) -> dict:
    """What the game gets from a hub and its stories: ``{file: its bytes, as a digest}``."""
    journey.generate_hub(path)
    dists = _stories(path)
    man = journey.load_journeys(path)
    if man.hub_room:
        dists.append(path.parent / "dist_hub")
        build.build_mod([build.FieldProject.load(man.hub_room)], dists[-1], mod_name="hub")
    out = {}
    for d in dists:
        for p in sorted(d.rglob("*")):
            if not p.is_file():
                continue
            key = f"{d.name}/{p.relative_to(d).as_posix()}"
            out[key] = (json.loads(p.read_text(encoding="utf-8"))["members"] if p.name == ".ff9build.json" else
                        hashlib.sha1(p.read_bytes()).hexdigest())
        shutil.rmtree(d)
    return out


def _all(root) -> dict:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def _slots(plan, name) -> dict:
    """``{row: its automatic story flag}`` of a room, as a build of the campaign gives them."""
    return {who: n for n, rows in campaign.flag_uses(plan, plan.root).items() for auto, who in rows
            if auto and who.startswith(name)}


# ---------------------------------------------------------------- nothing moves
def test_the_game_gets_the_very_same_files(tmp_path):
    path = _three(tmp_path)
    before, known = _game(path), _known(path)
    assert known["rain"] == (home.Record(2, home.mark_of("rain")), [[(RAIN, RAIN + 63)]])
    savenumbers.write(path).apply()
    assert _known(path) == known and _lint(path)[0] == []
    assert _game(path) == before
    assert savenumbers.write(path).edits == [] == savenumbers.write(tmp_path / "rain").edits          # and it is done


def test_every_row_says_its_number_and_nothing_else_changes(tmp_path):
    path = _three(tmp_path)
    hub, lamp = _text(path), _text(tmp_path / "lamp" / "campaign.toml")
    savenumbers.write(path).apply()
    assert _said(tmp_path / "lamp") == {"GATE": LAMP, "WELL": LAMP + 64} and _said(tmp_path / "rain") == {"ROOF": RAIN}
    assert _said(tmp_path / "mill") == {"WHEEL": MILL, "ATTIC": MILL + 64}
    assert _saves(path) == {"lamp": 1, "rain": 2, "dali": None, "mill": 4}
    now = _text(path)
    assert now.count(journey.SAVE_SAYS) == 3 and _read(path)["format"] == 2
    assert [ln for ln in now.splitlines() if ln.strip() and "save = " not in ln and "format" not in ln] == [
        ln for ln in hub.splitlines() if ln.strip()]
    now = _text(tmp_path / "lamp" / "campaign.toml")
    assert "flag_base" not in now and "flags_per_field" in now
    assert [ln for ln in now.splitlines() if not ln.startswith(("flags = ", "format = "))] == [
        ln for ln in lamp.splitlines() if not ln.startswith(("flag_base", "format = "))]


def test_what_happens_once_says_its_flag_in_the_room(tmp_path):
    _three(tmp_path)
    savenumbers.write(tmp_path / "journeys.toml").apply()
    gate, well = (_read(tmp_path / "lamp" / r / f"{r}.field.toml") for r in ("GATE", "WELL"))
    assert [gate["cutscene"][0]["flag"], *(e["flag"] for e in gate["event"])] == [F, F + 1, F + 2]
    assert well["choice"][0]["flag"] == F + 64 + 32
    assert _read(tmp_path / "rain" / "ROOF" / "ROOF.field.toml")["event"][0]["flag"] == RAIN + 1
    assert _slots(_plan(tmp_path / "lamp"), "GATE") == {}


def test_a_campaign_by_itself(tmp_path):
    cdir = _made(tmp_path, "lamp", 6000, {"GATE": EVENT.format(0), "WELL": ""})
    was = _slots(_plan(cdir), "GATE")
    out = savenumbers.write(cdir / "campaign.toml")
    assert [p.name for p, _b, _a in out.edits] == ["campaign.toml", "GATE.field.toml"]
    out.apply()
    assert _said(cdir) == {"GATE": F, "WELL": F + 64} and was == {"GATE's [[event]] e0": F + 1}
    assert _read(cdir / "GATE" / "GATE.field.toml")["event"][0]["flag"] == F + 1


def test_a_campaign_that_a_hub_lists_brings_the_hub_along(tmp_path):
    """With one of them written down, the ones below it would count from other places."""
    path = _three(tmp_path)
    known = _known(path)
    assert savenumbers.write(tmp_path / "mill").edits == savenumbers.write(path).edits
    savenumbers.write(tmp_path / "mill" / "campaign.toml").apply()
    assert _known(path) == known and _saves(path)["lamp"] == 1


def test_a_hub_that_can_not_be_read_comes_first(tmp_path):
    path = _three(tmp_path)
    path.write_text(_text(path).replace("[hub]", "[hub"), encoding="utf-8")
    with pytest.raises(ValueError, match="journeys.toml"):
        savenumbers.write(tmp_path / "mill")


def test_rows_can_be_moved_and_cut_out_afterwards(tmp_path):
    """What it is good for."""
    path = _three(tmp_path)
    savenumbers.write(path).apply()
    known = _known(path)
    head, *rows = _text(path).split("[[journey]]")
    path.write_text("[[journey]]".join([head, rows[3] + "\n", rows[1], rows[2]]), encoding="utf-8")       # lamp is gone
    assert _known(path) == {i: n for i, n in known.items() if i != "lamp"}
    toml = tmp_path / "mill" / "campaign.toml"
    head, wheel, attic = _text(toml).split("[[field]]")
    toml.write_text("[[field]]".join([head, attic + "\n", wheel]), encoding="utf-8")
    assert _said(tmp_path / "mill") == {"ATTIC": MILL + 64, "WHEEL": MILL} and _lint(path)[0] == []


# ---------------------------------------------------------------- what was taken out
def test_a_story_that_is_out_keeps_its_numbers(tmp_path):
    path = _three(tmp_path)
    rearrange.take_out_story(path, "rain").apply()
    rearrange.order_stories(path, ["mill", "lamp", "dali"]).apply()
    assert journey.REMOVED_SAYS in _text(path) and journey.ORDER_SAYS in _text(path)
    known, game = _known(path), _game(path)
    savenumbers.write(path).apply()
    assert (_known(path), _game(path)) == (known, game)
    assert _saves(path) == {"lamp": 1, "rain": 2, "dali": None, "mill": 4}
    assert _read(path)["journey"][1]["removed"] == [{"rooms": 1, "flags_per_field": 64, "flags": [[RAIN, RAIN + 63]]}]
    assert _said(tmp_path / "rain") == {"ROOF": RAIN}                          # its files are there, and say them too
    text = _text(path)
    assert journey.REMOVED_SAYS not in text and journey.REMOVED_NUMBERED in text and journey.ORDER_SAYS not in text
    rearrange.put_back_story(path, "rain").apply()
    assert _known(path)["rain"] == (home.Record(2, home.mark_of("rain")), [[(RAIN, RAIN + 63)]]) and _lint(path)[0] == []


def test_a_story_whose_files_are_gone_keeps_them_too(tmp_path):
    path = _three(tmp_path)
    rearrange.take_out_story(path, "rain").apply()
    shutil.rmtree(tmp_path / "rain")
    known = _known(path)
    savenumbers.write(path).apply()
    assert _known(path) == known and savenumbers.write(path).edits == []
    assert _read(path)["journey"][1]["removed"] == [{"rooms": 1, "flags_per_field": 64, "flags": [[RAIN, RAIN + 63]]}]
    assert set(range(RAIN, RAIN + 64)) <= journey.flags_near(tmp_path / "lamp").taken          # nobody else gets them


def test_a_room_that_was_added_to_a_story_that_is_out(tmp_path):
    """The rows below were told how many rooms it had. This one gets story flags that nobody has."""
    path = _three(tmp_path)
    rearrange.take_out_story(path, "rain").apply()
    cdir = tmp_path / "rain"
    p = cdir / "campaign.toml"
    p.write_text(_text(p) + '\n[[field]]\nid = 6101\nname = "SHED"\nmode = "editable"\narea = 11\ntoml = "SHED/SHED.field.toml"\n'
                 'source = 0\n', encoding="utf-8")
    (cdir / "SHED").mkdir()
    (cdir / "SHED" / "SHED.field.toml").write_text('[field]\nid = 6101\nname = "SHED"\narea = 11\n\n' + BODY + EVENT.format(0),
                                                   encoding="utf-8")
    known = _known(path)
    savenumbers.write(path).apply()
    assert _known(path) == known and _said(cdir) == {"ROOF": RAIN, "SHED": RAIN + 128}
    assert _read(cdir / "SHED" / "SHED.field.toml")["event"][0]["flag"] == RAIN + 129
    assert _read(path)["journey"][1]["removed"][0]["flags"] == [[RAIN, RAIN + 63], [RAIN + 128, RAIN + 191]]


def test_a_story_that_changed_while_it_was_out_has_to_be_put_right_first(tmp_path):
    path = _three(tmp_path)
    rearrange.take_out_story(path, "lamp").apply()
    p = tmp_path / "lamp" / "campaign.toml"
    p.write_text(_text(p).replace("flags_per_field = 64", "flags_per_field = 32"), encoding="utf-8")
    assert _plan(tmp_path / "lamp").flags_per_field == 32
    with pytest.raises(CampaignError, match="it had 2 rooms with 64 story flags each then. Put that back first"):
        savenumbers.write(path)


def test_a_room_that_is_out_keeps_them(tmp_path):
    cdir = _made(tmp_path, "lamp", 6000, {"GATE": "", "WELL": EVENT.format(0), "MILL": ""})
    p = cdir / "campaign.toml"
    rearrange.take_out_room(p, "WELL").apply()
    rearrange.order_rooms(p, ["MILL", "GATE"]).apply()
    assert campaign._REMOVED_SAYS in _text(p) and campaign._ORDER_SAYS in _text(p)
    savenumbers.write(p).apply()
    assert _said(cdir) == {"GATE": F, "WELL": F + 64, "MILL": F + 128}
    assert campaign._REMOVED_SAYS not in _text(p) and campaign._REMOVED_NUMBERED in _text(p)
    assert campaign._ORDER_SAYS not in _text(p) and [m.name for m in _plan(cdir).members] == ["MILL", "GATE"]
    assert _read(cdir / "WELL" / "WELL.field.toml")["event"][0]["flag"] == F + 65


# ---------------------------------------------------------------- rows that have none yet
def test_a_row_without_a_number_among_rows_with_one(tmp_path):
    """A room and a story that were typed in by hand, or by an older kit."""
    _numbered(tmp_path, "lamp", 6000, ["GATE", "WELL", "NEW"], [10000, 10016, None], extra=dict.fromkeys(["GATE", "WELL", "NEW"], BODY))
    _numbered(tmp_path, "rain", 6100, ["ROOF"], [10032], extra={"ROOF": BODY})
    path = _own_hub(tmp_path, ROW.format("lamp").replace('"]   #', '"]\nsave = 3   #', 1) + ROW.format("rain"))
    assert any("journey 'rain': its row says no number for a save" in e for e in _lint(path)[0])
    assert any("NEW" in e and "says no story flags" in e for e in campaign.lint_campaign(_plan(tmp_path / "lamp"), tmp_path / "lamp")[0])
    savenumbers.write(path).apply()
    assert _said(tmp_path / "lamp") == {"GATE": 10000, "WELL": 10016, "NEW": 10048}
    assert _saves(path) == {"lamp": 3, "rain": 1} and _lint(path)[0] == []


@pytest.mark.parametrize("rows, wants", [
    (SCENE.format("one") + SCENE.format("two") + SCENE.format("three"), {"cutscene": [F, F + 15, F + 14]}),
    (CHEST.format(F + 15) + CHEST.format(0).replace("flag = 0\n", "") + EVENT.format(0), {"chest": [F + 15, F + 14], "event": [F + 1]}),
    ("".join(EVENT.format(i) for i in range(17)), {"event": [*range(F + 1, F + 16), F + 80, F + 81]}),
    (WALK + WALK.replace("Go?", "Really?"), {"choice": [F + 15, F + 14]}),
    ('\n[[on_entry]]\nset_flag = [12000, 1]\n', {"on_entry": [F + 15]}),
    ('\n[ate]\ntitle = "A tale"\nrows = []\n', {"ate": F + 15}),
    (EVENT.format(0) + '\n[[logic_add]]\nkind = "give_gil"\nentry = 0\ntag = 0\namount = 5\n' * 2,
     {"event": [F + 1], "logic_add": [F, F + 2]}),
], ids=["scenes", "chest", "events", "choices", "on_entry", "ate", "gift"])
def test_what_the_build_gives_no_flag_gets_one_of_the_room(tmp_path, rows, wants):
    """The check stopped at these, and names this command. A room that has too few gets another block."""
    cdir = _campaign(tmp_path, "lamp", 6000, ["GATE", "WELL", "MILL", "YARD", "HALL"],
                     extra=dict.fromkeys(["GATE", "WELL", "MILL", "YARD", "HALL"], BODY) | {"GATE": BODY + rows})
    p = cdir / "campaign.toml"
    p.write_text(_text(p).replace("flags_per_field = 64", "flags_per_field = 16"), encoding="utf-8")
    was = _slots(_plan(cdir), "GATE")
    savenumbers.write(p).apply()
    raw = _read(cdir / "GATE" / "GATE.field.toml")
    got = {t: [r.get("flag", r.get("guard")) for r in raw[t]] if isinstance(raw[t], list) else raw[t]["flag"] for t in wants}
    assert got == wants
    assert _said(cdir)["GATE"] == ([F, F + 80] if len(wants.get("event", ())) > 15 else F)
    assert set(was.values()) <= set(flags.authored_flag_indices(raw))
    errors = campaign.lint_campaign(_plan(cdir), cdir, rooms=True)[0]
    assert [e for e in errors if "story flag" in e] == []


# ---------------------------------------------------------------- where it can't, or only in part
def test_two_that_share_their_flags_are_put_apart_first(tmp_path):
    """Written down, the rooms would share them for good. The message says what to do, and that works."""
    _made(tmp_path, "village", 6100, {"GATE": "", "HALL": EVENT.format(0)})
    _numbered(tmp_path, "lamp", 6000, ["YARD", "WELL"], [F + 64, 9016], extra={"YARD": BODY + SCENE.format("yard"), "WELL": BODY})
    path = _own_hub(tmp_path, ROW.format("village") + ROW.format("lamp"))
    before = _all(tmp_path)
    with pytest.raises(CampaignError, match=r"(lamp/YARD and village/HALL|village/HALL and lamp/YARD) have some of the same story "
                                            r"flags today \(8776-8791\).*`ff9mapkit write-numbers lamp/campaign.toml --new-flags`"):
        savenumbers.write(path)
    assert _all(tmp_path) == before
    savenumbers.new_flags(tmp_path / "lamp" / "campaign.toml").apply()
    assert _said(tmp_path / "lamp") == {"YARD": 9032, "WELL": 9016}
    savenumbers.write(path).apply()
    assert _said(tmp_path / "village") == {"GATE": F, "HALL": F + 64} and _lint(path)[0] == []


def test_flags_that_reach_into_the_kits_own(tmp_path):
    cdir = _made(tmp_path, "lamp", 6000, {"GATE": "", "WELL": ""})
    p = cdir / "campaign.toml"
    p.write_text(re.sub(rf"flag_base += {F}", "flag_base = 14600", _text(p)), encoding="utf-8")
    with pytest.raises(CampaignError, match="The story flags of its rooms go up to 14727, and mods have 8712-14663"):
        savenumbers.write(p)


@pytest.mark.parametrize("name", ["stolen-ember", "stolen-ember/campaign.toml"])
def test_the_kits_own_examples_stay_as_they_are(name):
    path = Path(__file__).resolve().parents[2] / "examples" / name
    if not path.exists():
        pytest.skip("stolen-ember example not present")
    with pytest.raises(CampaignError, match="can't be changed: that is a bundled example"):
        savenumbers.write(path)


@pytest.mark.parametrize("text, says", [
    ('[mod]\nname = "x"\n', "x.toml is no journeys.toml, no campaign.toml and no room's field.toml"),
    ("[field\n", r"x.toml: Expected '\]'"),
])
def test_a_file_that_is_none_of_them(tmp_path, text, says):
    (tmp_path / "x.toml").write_text(text, encoding="utf-8")
    for change in (savenumbers.write, savenumbers.new_flags):
        with pytest.raises(CampaignError, match=says):
            change(tmp_path / "x.toml")


def test_a_campaign_that_a_program_writes_is_left_to_it(tmp_path):
    cdir = _made(tmp_path, "lamp", 6000, {"GATE": EVENT.format(0)})
    p = cdir / "campaign.toml"
    p.write_text("# Written by tools/zone.py rooms from zone.toml. Change the plan, not this file.\n" + _text(p), encoding="utf-8")
    with pytest.raises(CampaignError, match="Change the plan, not this file"):
        savenumbers.write(p)


def test_a_room_that_a_program_writes_goes_on_counting(tmp_path):
    """The next run of the program would take the numbers out again. Its row holds the room's flags in any case."""
    cdir = _made(tmp_path, "lamp", 6000, {"GATE": EVENT.format(0) + SCENE.format("gate"), "WELL": EVENT.format(0)})
    p = cdir / "GATE" / "GATE.field.toml"
    p.write_text("# Written by gate.py. Change that, not this file.\n" + _text(p), encoding="utf-8")
    was, text = _slots(_plan(cdir), "GATE"), _text(p)
    out = savenumbers.write(cdir)
    assert out.says[0] == ("GATE/GATE.field.toml: [[event]] e0 and [[cutscene]] #0 go on without a number in the file, and their "
                           "story flag follows from the place there, as before. GATE.field.toml begins with \"Written by gate.py. "
                           "Change that, not this file.\"")
    out.apply()
    assert _text(p) == text and _slots(_plan(cdir), "GATE") == was
    assert _read(cdir / "WELL" / "WELL.field.toml")["event"][0]["flag"] == F + 65


def test_a_row_in_the_scene_file_goes_on_counting(tmp_path):
    """An event that Blender placed is not in the field.toml. Either all the events of a room say their flag or none."""
    cdir = _made(tmp_path, "lamp", 6000, {"GATE": EVENT.format(0) + SCENE.format("gate")})
    (cdir / "GATE" / "GATE.scene.toml").write_text(EVENT.format("Blend"), encoding="utf-8")
    was = _slots(_plan(cdir), "GATE")
    assert sorted(was.values()) == [F, F + 1, F + 2]
    out = savenumbers.write(cdir)
    out.apply()
    raw = _read(cdir / "GATE" / "GATE.field.toml")
    assert raw["cutscene"][0]["flag"] == F and "flag" not in raw["event"][0]
    assert _slots(_plan(cdir), "GATE") == {who: n for who, n in was.items() if "event" in who}
    assert any("Its scene.toml has a row that this file has not." in s for s in out.says), out.says


def test_a_room_that_can_not_be_read_is_named(tmp_path):
    cdir = _made(tmp_path, "lamp", 6000, {"GATE": EVENT.format(0), "WELL": ""})
    (cdir / "WELL" / "WELL.field.toml").write_text("[field\n", encoding="utf-8")
    out = savenumbers.write(cdir)
    assert any(s == "lamp: WELL can't be read, so nothing in there gets a number. The check says why." for s in out.says)
    out.apply()
    assert _said(cdir) == {"GATE": F, "WELL": F + 64}


# ---------------------------------------------------------------- rooms of no campaign
def test_a_room_by_itself(tmp_path):
    p = _room(tmp_path, EVENT.format(0) + SCENE.format("home") + WALK + CHEST.format(0).replace("flag = 0\n", ""))
    was = build.auto_flag_slots(build.FieldProject.load(p).raw, build._FlagAlloc.for_project(build.FieldProject.load(p)))
    savenumbers.write(p).apply()
    raw = _read(p)
    assert was == {raw["event"][0]["flag"]: "[[event]] e0", raw["cutscene"][0]["flag"]: "[[cutscene]] #0",
                   raw["choice"][0]["flag"]: "walk-[[choice]] #0"}
    assert raw["event"][0]["flag"] == flags.KIT_STANDING_FLOOR and raw["chest"][0]["flag"] not in was
    assert savenumbers.write(p).edits == []


def test_a_room_of_a_campaign_is_written_with_the_campaign(tmp_path):
    cdir = _made(tmp_path, "lamp", 6000, {"GATE": EVENT.format(0)})
    with pytest.raises(CampaignError, match="GATE.field.toml is a room of lamp. Name its campaign.toml"):
        savenumbers.write(cdir / "GATE" / "GATE.field.toml")


def test_the_room_that_is_the_hub(tmp_path):
    """It is in no campaign, and what happens once in it has flags of its own. It can ask for a flag of the hub's file."""
    _made(tmp_path, "lamp", 6000, {"GATE": ""})
    asks = EVENT.format(0) + 'requires_flag = "bell"\n'
    path = _own_hub(tmp_path, ROW.format("lamp") + '[[flag]]\nname = "bell"\nindex = 14000\n',
                    KEEPER.format("keeper", 0) + MENU + asks)
    before = _game(path)
    savenumbers.write(path).apply()
    room = tmp_path / "HOME" / "HOME.field.toml"
    assert _read(room)["event"][0]["flag"] == flags.KIT_STANDING_FLOOR and _game(path) == before
    room.write_text(_text(room).replace(f"flag = {flags.KIT_STANDING_FLOOR}\n", ""), encoding="utf-8")
    assert [p.name for p, _b, _a in savenumbers.write(room).edits] == ["HOME.field.toml"]


# ---------------------------------------------------------------- what is said about it
def test_what_stood_beside_the_flag_base_is_said(tmp_path):
    cdir = _made(tmp_path, "lamp", 6000, {"GATE": ""})
    p = cdir / "campaign.toml"
    line = next(ln for ln in _text(p).splitlines() if ln.startswith("flag_base"))
    p.write_text(_text(p).replace(line, "# past the other one's\nflag_base = 9000   # rooms from here"), encoding="utf-8")
    out = savenumbers.write(cdir)
    assert any(s.startswith("campaign.toml loses its flag_base, and what stood beside it:") and "past the other one's" in s
               and "rooms from here" in s for s in out.says), out.says
    out.apply()
    assert _said(cdir) == {"GATE": 9000} and "past the other" not in _text(p)


def test_a_campaign_that_was_built_by_itself_is_told(tmp_path):
    """A row with an entry of its own: built alone, the campaign counted from its own flag_base and not the hub's."""
    _made(tmp_path, "lamp", 6000, {"GATE": ""})
    _made(tmp_path, "rain", 6100, {"ROOF": ""})
    path = _write(tmp_path, "".join(f'[[journey]]\nid = "{f}"\nname = "{f}"\ncampaigns = ["{f}"]\n'
                                    f'entry = {{ campaign = "{f}", field = "{r}" }}\n\n' for f, r in (("lamp", "GATE"), ("rain", "ROOF"))))
    out = savenumbers.write(path)
    assert out.says[0] == (f"rain, built by itself, had its story flags from {F} on. From now on it has the journey's there too "
                           f"({F + 1024}-{F + 1087}).")
    out.apply()
    assert _said(tmp_path / "rain") == {"ROOF": F + 1024} and _said(tmp_path / "lamp") == {"GATE": F}


def test_a_second_hub_that_lists_it_is_told(tmp_path):
    path = _three(tmp_path)
    (tmp_path / "other").mkdir()
    other = tmp_path / "other" / "journeys.toml"
    _room(tmp_path / "other", KEEPER.format("keeper", 0) + MENU, fid=4600)
    other.write_text('[hub]\nroom = "HOME/HOME.field.toml"\n\n[[journey]]\ncampaigns = ["../rain"]\n', encoding="utf-8")
    assert journey.load_journeys(other).rows[0].campaigns == ["../rain"]
    out = savenumbers.write(other)
    assert [s for s in out.says if f"{path} lists ../rain too, and there its story flags began at {RAIN}" in s], out.says


# ---------------------------------------------------------------- other story flags
HALL = SCENE.format("the hall").replace("\nsteps", f"\nflag = {F}\nsteps") + CHEST.format(F + 15) + f"""
[[event]]
name = "bell"
message = "It rings."
flag = {F + 1}
requires_flag = 14000
{ZONE}
[[gateway]]
to = 6001
entrance = 0
requires_flag = "{F + 1}"                    # once it rang
later = [{{ requires_flag = {F + 16}, to = 6001, entrance = 1 }}]
{ZONE}
[[npc]]
name = "keeper"
model = 220
pos = [0, -400]

[[choice]]
npc = "keeper"
prompt = "Ring it?"
options = [
  {{ text = "Yes", set_flag = [{F + 1}, 1] }},        # the bell
  {{ text = "No" }},
]
"""


def _twins(root):
    """Two campaigns of two rooms that were made apart, so that both say the same story flags, in one hub."""
    for folder, base, (hall, attic) in (("lamp", 6000, ("HALL", "ATTIC")), ("rain", 6100, ("NAVE", "LOFT"))):
        cdir = _numbered(root, folder, base, [hall, attic], [F, F + 16], flags=[{"name": "bell", "index": 12000}],
                         extra={hall: BODY + HALL.replace("6001", str(base + 1)), attic: BODY + EVENT.format(0)})
        _with_card(cdir, f'\n[journey]\nname = "{folder}"\nflags = [{{ flag = {F + 1}, value = 0 }}, {{ flag = "bell", value = 1 }}]\n')
    return _own_hub(root, ROW.format("lamp") + ROW.format("rain") + '[[flag]]\nname = "met"\nindex = 14000\n')


def test_a_campaign_gets_other_flags_wherever_it_says_one(tmp_path):
    path = _twins(tmp_path)
    assert len([e for e in _lint(path)[0] if "some of the same story flags" in e]) == 1
    others = {p: b for p, b in _all(tmp_path).items() if not p.startswith("rain/")}
    known = {i: s for i, (s, _f) in _known(path).items()}
    out = savenumbers.new_flags(tmp_path / "rain")
    out.apply()
    at = F + 32
    assert _said(tmp_path / "rain") == {"NAVE": at, "LOFT": at + 16}
    assert {p: b for p, b in _all(tmp_path).items() if not p.startswith("rain/")} == others
    raw = _read(tmp_path / "rain" / "NAVE" / "NAVE.field.toml")
    assert (raw["cutscene"][0]["flag"], raw["chest"][0]["flag"], raw["event"][0]["flag"]) == (at, at + 15, at + 1)
    assert (raw["gateway"][0]["requires_flag"], raw["gateway"][0]["later"][0]["requires_flag"]) == (str(at + 1), at + 16)
    assert raw["choice"][0]["options"][0]["set_flag"] == [at + 1, 1]
    assert raw["event"][0]["requires_flag"] == 14000                             # the hub's own, which it only asks for
    text = _text(tmp_path / "rain" / "NAVE" / "NAVE.field.toml")
    assert "# once it rang" in text and "# the bell" in text and len(text.splitlines()) == len(
        _text(tmp_path / "lamp" / "HALL" / "HALL.field.toml").splitlines())
    mine = _read(tmp_path / "rain" / "campaign.toml")
    assert mine["flag"][0]["name"] == "bell" and mine["flag"][0]["index"] not in (12000, *range(F, F + 64))
    assert mine["journey"]["flags"] == [{"flag": at + 1, "value": 0}, {"flag": "bell", "value": 1}]
    assert out.leaves == [] and _lint(path)[0] == [] and {i: s for i, (s, _f) in _known(path).items()} == known
    assert savenumbers.new_flags(tmp_path / "rain").edits == [] == savenumbers.new_flags(tmp_path / "lamp").edits


def test_only_the_rooms_that_clash_get_others(tmp_path):
    """The rest of a save still fits."""
    _numbered(tmp_path, "lamp", 6000, ["HALL"], [10000], extra={"HALL": BODY})
    _numbered(tmp_path, "rain", 6100, ["ROOF", "SHED"], [10000, 10016], extra={"ROOF": BODY + EVENT.format(0), "SHED": BODY})
    path = _own_hub(tmp_path, ROW.format("lamp") + ROW.format("rain"))
    out = savenumbers.new_flags(tmp_path / "rain")
    assert out.says == ["A save made in rain forgets what happened in ROOF."]
    assert out.tells == [("ROOF", "story flags 10032-10047 (before 10000-10015)")]
    out.apply()
    assert _said(tmp_path / "rain") == {"ROOF": 10032, "SHED": 10016} and _lint(path)[0] == []


def test_a_story_that_is_out_says_its_new_flags_too(tmp_path):
    path = _twins(tmp_path)
    savenumbers.write(path).apply()
    rearrange.take_out_story(path, "rain").apply()
    savenumbers.new_flags(tmp_path / "rain").apply()
    assert _read(path)["journey"][1]["removed"] == [{"rooms": 2, "flags_per_field": 16, "flags": [[F + 32, F + 63]]}]
    rearrange.put_back_story(path, "rain").apply()
    assert _lint(path)[0] == []


def test_a_room_of_another_campaign_that_asks_for_one_is_named(tmp_path):
    _numbered(tmp_path, "lamp", 6000, ["HALL"], [10000], extra={"HALL": BODY})
    _numbered(tmp_path, "rain", 6100, ["ROOF"], [10000], extra={"ROOF": BODY})
    _numbered(tmp_path, "mill", 6200, ["WHEEL"], [10100], extra={"WHEEL": BODY + EVENT.format(0) + "requires_flag = 10003\n"})
    _own_hub(tmp_path, ROW.format("lamp") + ROW.format("rain") + ROW.format("mill"))
    out = savenumbers.new_flags(tmp_path / "rain")
    assert "mill/WHEEL has the story flag 10003. If that is rain's, change it to 10019." in out.says, out.says


def test_a_program_that_writes_a_room_has_to_say_them_too(tmp_path):
    """The room gets the new numbers, for a game that is built now. The next run of the program would put the old ones back."""
    _numbered(tmp_path, "lamp", 6000, ["HALL"], [10000], extra={"HALL": BODY})
    cdir = _numbered(tmp_path, "rain", 6100, ["ROOF"], [10000], extra={"ROOF": BODY + CHEST.format(10015)})
    _own_hub(tmp_path, ROW.format("lamp") + ROW.format("rain"))
    p = cdir / "ROOF" / "ROOF.field.toml"
    p.write_text("# Written by roof.py. Change that, not this file.\n" + _text(p), encoding="utf-8")
    (cdir / "roof.py").write_text("CHEST = 10015\n", encoding="utf-8")
    out = savenumbers.new_flags(cdir)
    assert any(s.startswith("ROOF.field.toml says \"Written by roof.py.") and "Change the numbers there too" in s for s in out.says)
    assert out.leaves == ["roof.py"] and savenumbers.report(out, new=True).endswith(
        "These files of the campaign have one of the old numbers too. Look whether it means a story flag there:\n  roof.py")
    out.apply()
    assert _read(p)["chest"][0]["flag"] == 10031


def test_an_older_campaign_joins_a_hub_that_says_its_numbers(tmp_path):
    """Its rows say none, so the hub counts for them from the bottom, where the others' are. The check named this command, and
    the command wanted them written down first, which it refused as long as somebody else had them."""
    path = _three(tmp_path)
    savenumbers.write(path).apply()
    others, saves = _all(tmp_path), _saves(path)
    own = SCENE.format("the vault") + CHEST.format(F + 63) + EVENT.format(0) + EVENT.format(1) + f"requires_flag = {F + 1}\n"
    cdir = _made(tmp_path, "salt", 6300, {"VAULT": own, "SHAFT": EVENT.format(0)}, flags=[{"name": "deep", "index": F + 200}])
    _with_card(cdir, '\n[journey]\nname = "salt"\nflags = [{ flag = "deep", value = 1 }, { flag = %d, value = 1 }]\n' % (F + 65))
    path.write_text(journey.with_row(_text(path), journey.story_row(journey.load_journeys(path), ["salt"])), encoding="utf-8")
    before = _all(tmp_path)
    assert any("`ff9mapkit write-numbers salt/campaign.toml --new-flags`" in e for e in _lint(path)[0])
    with pytest.raises(CampaignError, match="Written down, they would share them for good. `ff9mapkit write-numbers "
                                            "salt/campaign.toml --new-flags` gives salt others"):
        savenumbers.write(path)
    out = savenumbers.new_flags(cdir)
    assert _all(tmp_path) == before
    out.apply()
    at = _said(cdir)["VAULT"]
    assert _said(cdir) == {"VAULT": at, "SHAFT": at + 64} and at not in range(F, F + 128) and _lint(path)[0] == []
    raw = _read(cdir / "VAULT" / "VAULT.field.toml")
    assert (raw["cutscene"][0]["flag"], raw["chest"][0]["flag"]) == (at, at + 63)
    assert [e["flag"] for e in raw["event"]] == [at + 1, at + 2] and raw["event"][1]["requires_flag"] == at + 1
    assert _read(cdir / "campaign.toml")["journey"]["flags"] == [{"flag": "deep", "value": 1}, {"flag": at + 65, "value": 1}]
    assert out.tells[0] == ("salt/campaign.toml", f"every room's row says its story flags ({at}-{at + 127})")
    said = next(what for file, what in out.tells if file == "salt/VAULT/VAULT.field.toml")
    assert sorted(re.findall(r"\d{4,}", said)) == [str(at), str(at + 1), str(at + 2)], said
    assert out.says == ["A save made in salt doesn't fit any more: it finds nothing of what happened there.",
                        "salt/campaign.toml needs this kit or a newer one from now on. An older one doesn't know the numbers and "
                        "would build others."]
    now = _all(tmp_path)
    assert {p: b for p, b in now.items() if p in others and p != "journeys.toml"} == {
        p: b for p, b in others.items() if p != "journeys.toml"} and {k: _saves(path)[k] for k in saves} == saves


def test_one_that_does_not_fit_below_the_records(tmp_path):
    """The file hands flags out below the place of its highest number. A campaign whose rows say theirs has room above it too."""
    cdir = _made(tmp_path, "salt", 6000, {"VAULT": "", "SHAFT": "", "DEEP": ""})
    _made(tmp_path, "rain", 6100, {"ROOF": ""})
    path = _own_hub(tmp_path, ROW.format("salt").rstrip() + "\nsave = 40\n\n" + ROW.format("rain").rstrip() + "\nsave = 1\n")
    p, text = cdir / "campaign.toml", _text(cdir / "campaign.toml")
    p.write_text(text.replace("flags_per_field = 64", "flags_per_field = 2048"), encoding="utf-8")
    with pytest.raises(CampaignError, match=r"not enough story flags left for salt. With a smaller flags_per_field \(2048 now\) its "
                                            "3 rooms need fewer"):
        savenumbers.new_flags(cdir)
    p.write_text(text.replace("flags_per_field = 64", "flags_per_field = 512"), encoding="utf-8")
    salt, both = (next(e for e in _lint(path)[0] if said in e) for said in ("need the flags up to 10247", "story flags run out"))
    assert salt.endswith("`ff9mapkit write-numbers salt/campaign.toml --new-flags` gives salt any that are free.")
    assert both.endswith("`ff9mapkit write-numbers rain/campaign.toml --new-flags` gives rain any that are free.")
    savenumbers.new_flags(cdir).apply()
    assert _lint(path)[0] == [] and max(_said(cdir).values()) >= home.Record(40).flags[-1]


def test_the_older_ones_around_it_keep_theirs(tmp_path):
    """In a hub where none is written down, all of it is: with one campaign alone, those below it would get others."""
    path = _three(tmp_path)
    known = {i: s for i, (s, _f) in _known(path).items()}
    out = savenumbers.new_flags(tmp_path / "rain")
    assert out.says[0] == "Nothing near rain has a story flag that it has, so no number changes: saves go on."
    out.apply()
    assert (_said(tmp_path / "lamp"), _said(tmp_path / "rain"), _said(tmp_path / "mill")) == (
        {"GATE": LAMP, "WELL": LAMP + 64}, {"ROOF": RAIN}, {"WHEEL": MILL, "ATTIC": MILL + 64})
    assert {i: s for i, (s, _f) in _known(path).items()} == known and _lint(path)[0] == []


def test_new_flags_for_a_campaign_in_no_hub(tmp_path):
    """Two that count from the same number lie side by side, and somebody may put them into one hub."""
    cdir = _made(tmp_path, "lamp", 6000, {"GATE": EVENT.format(0)})
    _made(tmp_path, "rain", 6100, {"ROOF": ""})
    savenumbers.new_flags(cdir).apply()
    at = _said(cdir)["GATE"]
    assert at != F and _read(cdir / "GATE" / "GATE.field.toml")["event"][0]["flag"] == at + 1
    with pytest.raises(CampaignError, match="Name the campaign.toml of the campaign"):
        savenumbers.new_flags(_own_hub(tmp_path, ROW.format("lamp")))


def test_files_as_they_will_be(tmp_path):
    """What the second half of a change reads is what the first half makes, and nobody else sees it."""
    import threading
    p, q = tmp_path / "a.toml", tmp_path / "b.toml"
    p.write_text("n = 1\n", encoding="utf-8")
    q.write_text("n = 5\n", encoding="utf-8")
    seen: list = []

    def look():
        seen.append((tomltext.read(p), tomlcache.load_toml(p), tomlcache.load_toml(q)))
    with tomltext.as_if([(p, "n = 1\n", "n = 2\n")]):
        look()
        with tomltext.as_if([(q, "n = 5\n", "n = 6\n")]):
            look()
            t = threading.Thread(target=look)
            t.start()
            t.join()
    look()
    assert seen == [("n = 2\n", {"n": 2}, {"n": 5}), ("n = 2\n", {"n": 2}, {"n": 6}), *[("n = 1\n", {"n": 1}, {"n": 5})] * 2]


def test_a_row_that_was_copied_by_hand(tmp_path):
    """Which of the two is new, only the author knows."""
    cdir = _numbered(tmp_path, "lamp", 6000, ["GATE", "WELL"], [10000, 10000], extra={"GATE": BODY, "WELL": BODY})
    with pytest.raises(CampaignError, match=r"The rows of GATE and WELL say the same story flags \(10000-10015\). Take `flags` out"):
        savenumbers.new_flags(cdir)
    p = cdir / "campaign.toml"
    head, sep, last = _text(p).rpartition("flags = 10000")
    p.write_text(head + last.lstrip("\n"), encoding="utf-8")
    savenumbers.write(cdir).apply()
    assert _said(cdir) == {"GATE": 10000, "WELL": 10016}


# ---------------------------------------------------------------- the command
def test_the_command_shows_what_it_would_do_first(tmp_path, capsys):
    path = _three(tmp_path)
    before = _all(tmp_path)
    assert main(["write-numbers", str(path)]) == 0
    out = capsys.readouterr().out
    assert _all(tmp_path) == before
    assert "journeys.toml: every story's row says its number in a save (lamp 1, rain 2, mill 4)" in out
    assert f"lamp/campaign.toml: every room's row says its story flags ({LAMP}-{LAMP + 127})" in out
    assert "No number changes: saves go on, and the game gets the same files." in out
    assert "journeys.toml, lamp/campaign.toml, rain/campaign.toml and mill/campaign.toml need this kit or a newer one" in out
    assert "DRY RUN -- nothing was written." in out and "+save = 1" not in out
    assert main(["write-numbers", str(tmp_path), "--diff"]) == 0                        # a folder is the hub in it
    out = capsys.readouterr().out
    assert "+save = 1" in out and f"+flags = {RAIN}" in out and _all(tmp_path) == before
    assert main(["write-numbers", str(path), "--apply"]) == 0
    assert "wrote 9 file(s)." in capsys.readouterr().out and _saves(path)["rain"] == 2
    assert main(["write-numbers", str(path)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Every number is written down already.") and "DRY RUN" not in out


def test_the_command_gives_other_flags_when_asked(tmp_path, capsys):
    _twins(tmp_path)
    assert main(["write-numbers", str(tmp_path / "rain" / "campaign.toml"), "--new-flags", "--apply"]) == 0
    out = capsys.readouterr().out
    assert f"NAVE: story flags {F + 32}-{F + 47} (before {F}-{F + 15})" in out
    assert "A save made in rain doesn't fit any more" in out and "saves go on" not in out
    assert main(["write-numbers", str(tmp_path / "rain" / "campaign.toml"), "--new-flags"]) == 0
    assert capsys.readouterr().out == "Nothing near it has a story flag that this campaign has.\n"
    assert main(["write-numbers", str(tmp_path / "nowhere")]) == 2
    assert "nowhere" in capsys.readouterr().err
