"""A room's story flags are a number in its ``[[field]]`` row: ``flags = N`` (campaign.CampaignPlan.flags_of).

They used to follow from the place of the row, and a player's save holds them. So a row could not be moved, taken out or
put between two others, and two people could not each add a room, without handing one room's flags to another. A file that
says no numbers goes on that way, which tests/test_rearrange.py and tests/test_journey_ranges.py hold.

All pure: hand-made campaigns and stand-ins for what a build takes from the game."""
from __future__ import annotations

import re
import tomllib

import pytest

from ff9mapkit import build, campaign, extract, flags, home, journey, rearrange, savenumbers, stamp
from ff9mapkit.campaign import CampaignError
from ff9mapkit.cli import main

from ._playthrough import stand_in
from .test_campaign import _synthetic_result
from .test_home_hub import HUB_ID, KEEPER, MENU, _own_hub, _play
from .test_hub_room_deploy import HUB
from .test_journey_doors import BODY
from .test_journeystart import _campaign
from .test_room_alone import _install, _of_the_rooms
from .test_same_rooms import _alone
from .test_startcard import CARD, _lint, _village, _with_card

F = flags.FIRST_SAFE_FLAG
SCENE = '\n[[cutscene]]\nsteps = [{{ say = "This is {}." }}]\n'
EVENT = '\n[[event]]\nname = "e{0}"\nmessage = "Click."\nonce = true\nzone = [[-100, -200], [100, -200], [100, -300], [-100, -300]]\n'
CHEST = '\n[[chest]]\npos = [0, -200]\nitem = ["Potion", 1]\nflag = {}\n'


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    stand_in(monkeypatch)


def _numbered(root, folder, base, rooms, starts, *, k=16, **kw):
    """A hand-made campaign whose rows say their flags: ``starts`` = one number a room, or a list of them."""
    cdir = _campaign(root, folder, base, rooms, **kw)
    plan = campaign.load_campaign(cdir / "campaign.toml")
    plan.flags_per_field, plan.flag_base = k, F
    for m, n in zip(plan.members, starts):
        m.flags = tuple(n) if isinstance(n, list) else (n,) if n else ()
    (cdir / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8", newline="\n")
    return cdir


def _plan(cdir):
    return campaign.load_campaign(cdir / "campaign.toml")


def _rows(cdir) -> dict:
    return {f["name"]: f.get("flags") for f in tomllib.loads((cdir / "campaign.toml").read_text(encoding="utf-8"))["field"]}


def _built(cdir, name="dist", **kw) -> dict:
    """``{room: [its blocks]}`` as a build of the campaign records them."""
    campaign.build_campaign(cdir / "campaign.toml", out=cdir / name, **kw)
    return {m["name"]: stamp.blocks(m) for m in stamp.members(cdir / name)}


def _swap_rows(cdir, order):
    """The rows of the file in another order, as an editor would leave them."""
    p = cdir / "campaign.toml"
    head, *rows = re.split(r"(?m)^(?=\[\[field\]\])", p.read_text(encoding="utf-8"))
    p.write_text(head + "".join(rows[i].rstrip("\n") + "\n\n" for i in order), encoding="utf-8")


# ---------------------------------------------------------------- a new campaign
def test_a_new_campaign_writes_the_flags_of_each_room(tmp_path):
    cdir = tmp_path / "lamp"
    plan = campaign.new_campaign("Lamp Street", "FF9CustomMap-lamp", cdir, id_base=6000)
    for name in ("GATE", "WELL", "HALL"):
        campaign.add_field(plan, cdir, name=name)
    start = flags.start_for("Lamp Street", below=home.floor(home.ROOM_FOR_STORIES))
    assert _rows(cdir) == {"GATE": start, "WELL": start + 16, "HALL": start + 32}
    text = (cdir / "campaign.toml").read_text(encoding="utf-8")
    assert "\nformat = 2 " in text and "flag_base" not in text and "flags_per_field = 16" in text
    assert _built(cdir) == {"GATE": [(start, start + 15)], "WELL": [(start + 16, start + 31)], "HALL": [(start + 32, start + 47)]}
    assert campaign.lint_campaign(_plan(cdir), cdir)[0] == []


def test_two_new_campaigns_start_at_different_numbers():
    """One hub may join them one day, and one save then holds both."""
    names = ["Lamp Street", "Rain Hall", "The Long Night", "Copper Hill", "Seven Wells", "Salt Road"]
    starts = [flags.start_for(n, below=home.floor(home.ROOM_FOR_STORIES)) for n in names]
    assert len(set(starts)) == len(names) and all(n % 8 == 0 and F <= n < 13200 for n in starts)


def test_a_new_room_keeps_clear_of_the_campaigns_beside_it_and_of_the_hub_they_are_in(tmp_path):
    start = flags.start_for("Lamp", below=home.floor(home.ROOM_FOR_STORIES))
    _numbered(tmp_path, "beside", 6200, ["YARD"], [start])                          # just where this one would start
    plan = campaign.new_campaign("Lamp", "FF9CustomMap-lamp", tmp_path / "lamp", id_base=6000)
    campaign.add_field(plan, tmp_path / "lamp", name="GATE")
    assert _rows(tmp_path / "lamp") == {"GATE": start + 16}
    (tmp_path / "journeys.toml").write_text(
        '[hub]\nid = 4600\n\n[[flag]]\nname = "met"\nindex = {}\n\n[[journey]]\ncampaigns = ["lamp"]\n'.format(start + 32),
        encoding="utf-8")
    campaign.add_field(_plan(tmp_path / "lamp"), tmp_path / "lamp", name="WELL")
    assert _rows(tmp_path / "lamp")["WELL"] == start + 40                            # past the shared flag, on a whole byte


def test_the_author_can_say_where_a_campaign_starts(tmp_path):
    plan = campaign.new_campaign("Lamp", "M", tmp_path, id_base=6000, flag_base=10000, flags_per_field=8)
    campaign.add_field(plan, tmp_path, name="GATE")
    campaign.add_field(plan, tmp_path, name="WELL")
    assert _rows(tmp_path) == {"GATE": 10000, "WELL": 10008}


def test_a_room_that_joins_gets_as_many_as_its_rows_need(tmp_path):
    """Forty events want forty-one numbers, and a scene the first."""
    from .test_journey_doors import BODY
    made = tmp_path / "made" / "HALL.field.toml"
    made.parent.mkdir()
    made.write_text('[field]\nid = 6500\nname = "HALL"\narea = 11\n\n' + BODY + "".join(EVENT.format(i) for i in range(20)),
                    encoding="utf-8")
    plan = campaign.new_campaign("Lamp", "M", tmp_path / "lamp", id_base=6000, flag_base=10000)
    campaign.add_existing_field(plan, tmp_path / "lamp", made)
    campaign.add_field(plan, tmp_path / "lamp", name="GATE")
    assert _rows(tmp_path / "lamp") == {"HALL": [10000, 10016], "GATE": 10032}
    assert campaign.lint_campaign(_plan(tmp_path / "lamp"), tmp_path / "lamp")[0] == []


def test_a_campaign_whose_rows_say_none_goes_on_that_way(tmp_path):
    """Its saves hold the numbers that follow from the places, and an older kit can still read it."""
    cdir = _campaign(tmp_path, "old", 6000, ["GATE", "WELL"], extra=dict.fromkeys(("GATE", "WELL"), BODY))
    campaign.add_field(_plan(cdir), cdir, name="HALL")
    assert _rows(cdir) == {"GATE": None, "WELL": None, "HALL": None}
    assert "\nformat = 1 " in (cdir / "campaign.toml").read_text(encoding="utf-8")
    assert _built(cdir) == {r: [(F + 64 * i, F + 64 * i + 63)] for i, r in enumerate(("GATE", "WELL", "HALL"))}


def _forked(monkeypatch):
    """A fork without the game: an empty room."""
    def fork(_donor, mdir, *, name, field_id, **_kw):
        (mdir / f"{name}.field.toml").write_text(f'[field]\nid = {field_id}\nname = "{name}"\narea = 11\n', encoding="utf-8")
        return {}, mdir / f"{name}.field.toml"
    monkeypatch.setattr(extract, "write_native_project", fork)


def test_a_place_that_is_forked_again_keeps_its_flags(tmp_path, monkeypatch):
    """The walk finds a room more, and one of ours is in the campaign as well: whatever is new gets new numbers."""
    _forked(monkeypatch)
    kw = dict(id_base=6000, name="ICE", mod_folder="FF9CustomMap-ice", verbatim=True)
    tmp_path = tmp_path / "ice"                                                     # with nobody else's campaign beside it
    plan = campaign.write_campaign(_synthetic_result(), tmp_path, **kw)
    was = _rows(tmp_path)
    start = flags.start_for("ICE", below=home.floor(home.ROOM_FOR_STORIES))
    assert list(was.values()) == [start + 16 * i for i in range(len(plan.members))]
    p, gone = tmp_path / "campaign.toml", plan.members[1].name
    text = p.read_text(encoding="utf-8")
    p.write_text("[[field]]\n".join(part for part in text.split("[[field]]\n") if f'name = "{gone}"' not in part), encoding="utf-8")
    campaign.add_field(_plan(tmp_path), tmp_path, name="HUT")
    hut = _rows(tmp_path)["HUT"]
    again = campaign.write_campaign(_synthetic_result(), tmp_path, prior_plan=_plan(tmp_path), flags_per_field=64, **kw)
    now = _rows(tmp_path)
    assert {k: now[k] for k in was if k != gone} == {k: v for k, v in was.items() if k != gone} and now["HUT"] == hut
    new = {k: v for k, v in now.items() if k not in was and k != "HUT"} or {gone: now[gone]}
    assert len(new) == 1 and [*new.values()] == [hut + 16] and again.flags_per_field == 16


# ---------------------------------------------------------------- the rows can change
def test_no_room_gets_other_flags_when_the_rows_change(tmp_path):
    rooms = ["GATE", "WELL", "HALL"]
    cdir = _numbered(tmp_path, "lamp", 6000, rooms, [10000, 10016, 10032], extra={r: BODY + SCENE.format(r) for r in rooms})
    before = _built(cdir)
    _swap_rows(cdir, [2, 0, 1])                                                     # moved
    assert _built(cdir) == before and list(_rows(cdir)) == ["HALL", "GATE", "WELL"]
    _swap_rows(cdir, [0, 1])                                                        # WELL cut out whole
    assert _built(cdir) == {k: v for k, v in before.items() if k != "WELL"}
    campaign.add_field(_plan(cdir), cdir, name="YARD")
    assert _built(cdir) == {"HALL": before["HALL"], "GATE": before["GATE"], "YARD": [(10048, 10063)]}


def test_a_room_that_is_taken_out_keeps_its_flags(tmp_path):
    cdir = _numbered(tmp_path, "lamp", 6000, ["GATE", "WELL", "HALL"], [10000, 10016, 10032],
                     extra=dict.fromkeys(("GATE", "WELL", "HALL"), BODY))
    out = rearrange.take_out_room(cdir / "campaign.toml", "HALL")
    out.apply()
    assert any("so that no other room gets its story flags" in s for s in out.says)
    assert f"removed = true   {campaign.removed_says(_plan(cdir))}" in (cdir / "campaign.toml").read_text(encoding="utf-8")
    campaign.add_field(_plan(cdir), cdir, name="YARD")
    assert _rows(cdir) == {"GATE": 10000, "WELL": 10016, "HALL": 10032, "YARD": 10048}
    rearrange.put_back_room(cdir / "campaign.toml", "HALL").apply()
    assert _built(cdir)["HALL"] == [(10032, 10047)]


def test_the_list_of_rooms_needs_no_warning(tmp_path):
    """The comment that says why the rows must not move is for files whose rows say no flags."""
    cdir = _numbered(tmp_path, "lamp", 6000, ["GATE", "WELL"], [10000, 10016])
    rearrange.order_rooms(cdir / "campaign.toml", ["WELL", "GATE"]).apply()
    text = (cdir / "campaign.toml").read_text(encoding="utf-8")
    assert 'order = ["WELL", "GATE"]' in text and campaign._ORDER_SAYS not in text
    assert campaign._ORDER_SAYS not in campaign.render_campaign_toml(_plan(cdir))


# ---------------------------------------------------------------- what is wrong with a row
def test_a_row_without_a_number_is_named_with_one_that_is_free(tmp_path, capsys):
    cdir = _numbered(tmp_path, "lamp", 6000, ["GATE", "WELL"], [10000, None], extra={"GATE": BODY, "WELL": BODY})
    errors = campaign.lint_campaign(_plan(cdir), cdir)[0]
    assert [e for e in errors if "says no story flags" in e] == [
        "member WELL: its row says no story flags, and the others do. Give it some, for example flags = 10016."]
    with pytest.raises(CampaignError, match="room WELL has no `flags` in its row of campaign.toml"):
        build.FieldProject.load(cdir / "WELL" / "WELL.field.toml")
    assert build.FieldProject.load(cdir / "GATE" / "GATE.field.toml").flag_base == 10000
    capsys.readouterr()
    assert main(["lint", str(cdir / "WELL" / "WELL.field.toml")]) != 0               # said, and no crash
    assert "room WELL has no `flags`" in "".join(capsys.readouterr())
    assert campaign.pick_member_flag(_plan(cdir), "WELL", {}) is None


@pytest.mark.parametrize("starts, says", [
    ([10000, 10000], "members GATE and WELL have some of the same story flags (10000-10015)"),
    ([10000, 10008], "members GATE and WELL have some of the same story flags (10008-10023)"),
    ([10000, [10016, 10024]], "member WELL: two of its blocks of 16 story flags overlap (flags = [10016, 10024])."),
    ([10000, 8600], "member WELL: flag block 8600-8615 dips below the safe floor 8712"),
    ([10000, 14656], "member WELL: flag block 14656-14671"),
])
def test_a_number_that_cannot_be_is_an_error(tmp_path, starts, says):
    cdir = _numbered(tmp_path, "lamp", 6000, ["GATE", "WELL"], starts, extra={"GATE": BODY, "WELL": BODY})
    errors = campaign.lint_campaign(_plan(cdir), cdir)[0]
    assert any(e.startswith(says) for e in errors), errors
    if "the same" in says:
        assert any("A row that was copied needs a number of its own, for example flags = 100" in e for e in errors), errors


@pytest.mark.parametrize("said", ['"8712"', "true", "[]", '["a"]', "87.5"])
def test_a_row_that_says_something_else_is_refused(tmp_path, said):
    cdir = _numbered(tmp_path, "lamp", 6000, ["GATE"], [10000], extra={"GATE": BODY})
    p = cdir / "campaign.toml"
    p.write_text(p.read_text(encoding="utf-8").replace("flags = 10000", f"flags = {said}"), encoding="utf-8")
    with pytest.raises(CampaignError, match="room 'GATE' says flags = .* It should be the number of the room's first story flag"):
        _plan(cdir)


def test_a_flag_base_beside_the_numbers_does_nothing_and_says_so(tmp_path):
    cdir = _numbered(tmp_path, "lamp", 6000, ["GATE"], [10000], extra={"GATE": BODY})
    p = cdir / "campaign.toml"
    p.write_text(p.read_text(encoding="utf-8").replace("flags_per_field", "flag_base = 12000\nflags_per_field", 1), encoding="utf-8")
    assert _built(cdir) == {"GATE": [(10000, 10015)]}
    assert any("flag_base = 12000 does nothing" in w for w in campaign.lint_campaign(_plan(cdir), cdir)[1])
    with pytest.raises(CampaignError, match="flag_base = 9000 does nothing here"):
        campaign.build_campaign(p, out=cdir / "dist", flag_base=9000)


# ---------------------------------------------------------------- a room that needs more
def test_a_full_room_gets_another_block_and_keeps_what_it_has(tmp_path):
    cdir = _numbered(tmp_path, "lamp", 6000, ["GATE", "WELL"], [10000, 10004], k=4,
                     extra={"GATE": BODY + SCENE.format("gate") + EVENT.format(0) + CHEST.format(10003) + CHEST.format(10002),
                            "WELL": BODY})
    plan, raw = _plan(cdir), campaign.load_room(cdir / "GATE" / "GATE.field.toml")
    was = build.auto_flag_slots(raw, build._FlagAlloc(10000, width=4))
    assert set(was) == {10000, 10001} and campaign.pick_member_flag(plan, "GATE", raw) is None
    savenumbers.another_block(cdir / "campaign.toml", "GATE").apply()
    assert _rows(cdir) == {"GATE": [10000, 10008], "WELL": 10004}
    plan = _plan(cdir)
    assert campaign.pick_member_flag(plan, "GATE", raw) == 10011
    assert build.auto_flag_slots(raw, build._FlagAlloc(10000, more=(10008,), width=4)) == was
    assert _built(cdir)["GATE"] == [(10000, 10003), (10008, 10011)]
    text = (cdir / "campaign.toml").read_text(encoding="utf-8")
    savenumbers.another_block(cdir / "campaign.toml", "GATE").apply()
    now = (cdir / "campaign.toml").read_text(encoding="utf-8")
    assert now == text.replace("flags = [10000, 10008]", "flags = [10000, 10008, 10012]")      # and not a byte more


def test_more_events_than_one_block_holds_go_on_in_the_next(tmp_path):
    rooms = {"GATE": BODY + "".join(EVENT.format(i) for i in range(5)), "WELL": BODY + SCENE.format("well")}
    cdir = _numbered(tmp_path, "lamp", 6000, list(rooms), [10000, 10004], k=4, extra=rooms)
    errors = campaign.lint_campaign(_plan(cdir), cdir, rooms=True)[0]
    assert any(e.startswith("member GATE: [[event]] e3, [[event]] e4: give each of them a story flag (flag = N, for example "
                            "10000)") and "a room's first scene and first 3 events get one by themselves" in e for e in errors), errors
    savenumbers.another_block(cdir / "campaign.toml", "GATE").apply()
    assert campaign.lint_campaign(_plan(cdir), cdir, rooms=True)[0] == []
    proj = build.FieldProject.load(cdir / "GATE" / "GATE.field.toml")
    assert sorted(build.auto_flag_slots(proj.raw, build._FlagAlloc.for_project(proj))) == [10001, 10002, 10003, 10008, 10009]


@pytest.mark.parametrize("rows, named, k", [
    (SCENE.format("one") + SCENE.format("two"), "[[cutscene]] #1", 16),
    ('\n[[on_entry]]\nset_flag = [12000, 1]\n', "[[on_entry]] #0", 64),
    ('\n[ate]\ntitle = "A tale"\nrows = []\n', "[ate]", 64),
    ('\n[[choice]]\ntrigger = "walk"\nprompt = "Go?"\nzone = [[-100, -200], [100, -200], [100, -300], [-100, -300]]\n'
     'options = [{ text = "Yes" }, { text = "No" }]\n', "walk-[[choice]] #0", 16),
])
def test_a_row_that_gets_no_flag_by_itself_is_named_before_a_build_stops_at_it(tmp_path, rows, named, k):
    """The check said nothing, and the build then refused the room."""
    cdir = _numbered(tmp_path, "lamp", 6000, ["GATE"], [10000], k=k, extra={"GATE": BODY + rows})
    said = [e for e in campaign.lint_campaign(_plan(cdir), cdir, rooms=True)[0] if e.startswith(f"member GATE: {named}: give it")]
    assert len(said) == 1 and "`ff9mapkit write-numbers <campaign.toml>` writes them for you" in said[0]
    p = cdir / "GATE" / "GATE.field.toml"                                          # a room of no campaign has a band for each
    assert not [e for e in build.validate(build.FieldProject.load(p, home=None)) if "give it a story flag" in e]


def test_a_campaign_that_counts_its_rows_gets_no_block_for_one_room(tmp_path):
    cdir = _campaign(tmp_path, "old", 6000, ["GATE", "WELL"])
    with pytest.raises(CampaignError, match="The rows of old say no story flags"):
        savenumbers.another_block(cdir / "campaign.toml", "GATE")


def test_no_more_flags_is_said(tmp_path):
    rooms = [f"R{i}" for i in range(5)]
    cdir = _numbered(tmp_path, "lamp", 6000, rooms, [F + 1184 * i for i in range(5)], k=1184)
    with pytest.raises(CampaignError, match="There are no 1184 story flags left for R0, in one piece."):
        savenumbers.another_block(cdir / "campaign.toml", "R0")
    with pytest.raises(CampaignError, match="there are not enough story flags left for 1 more room, at 1184 for each"):
        campaign.add_field(_plan(cdir), cdir, name="R5")


def test_a_new_shared_flag_goes_where_no_room_has_one(tmp_path):
    cdir = _numbered(tmp_path, "lamp", 6000, ["GATE", "WELL"], [10000, 10016], extra={"GATE": BODY + CHEST.format(10034), "WELL": BODY},
                     flags=[{"name": "bell", "index": 10033}])
    floor, taken = campaign.shared_flag_reservation(_plan(cdir), cdir)
    assert floor == 10032 and {10000, 10031, 10033, 10034} <= taken and 10032 not in taken
    plan = _plan(cdir)
    plan.flags = [{"name": "bell", "index": 10020}]
    assert any("shared flag 'bell' (index 10020)" in e and "it is one of WELL's own" in e
               for e in campaign.lint_campaign(plan, cdir)[0])


# ---------------------------------------------------------------- in a hub
LAMP, VILLAGE = "Lamp Street", "The Village"


def _hub(root, *, lamp=(9000, 9016), old_first=True):
    """A story whose rows say their flags, and one that counts them."""
    card = CARD.replace('flags = [{ flag = "lift_down", value = 1 }]\n', "")
    _with_card(_numbered(root, "lamp", 6000, ["YARD", "HALL"], list(lamp),
                         extra={r: BODY + SCENE.format(r) for r in ("YARD", "HALL")}), card.replace("Highgale Heights", LAMP))
    _village(root, card.replace("Highgale Heights", VILLAGE))
    rows = ['[[journey]]\ncampaigns = ["village"]\n', '[[journey]]\ncampaigns = ["lamp"]\n']
    return _own_hub(root, "\n".join(rows if old_first else rows[::-1]), KEEPER.format("keeper", 400) + MENU)


@pytest.mark.parametrize("old_first", [True, False])
def test_a_numbered_campaign_moves_no_other_story_of_the_hub(tmp_path, old_first):
    path = _hub(tmp_path, old_first=old_first)
    man = journey.load_journeys(path)
    there = journey.Home(man, journey.load_campaign_plans(man))
    assert there.windows == {"village": (F, F + 127, 64)}                           # what it would have by itself
    assert there.spans == {"village": [(F, F + 127)], "lamp": [(9000, 9031)]}
    steps = {s.folder: s.flag_base for s in journey.build_deploy_plan(man).campaign_steps}
    assert steps == {"village": F, "lamp": None}
    assert [e for e in _lint(path)[0] if "flag" in e] == []
    proj = build.FieldProject.load(tmp_path / "lamp" / "HALL" / "HALL.field.toml")
    assert (proj.flag_base, proj.flags_per_field) == (9016, 16)                      # built alone, it is the same room


@pytest.mark.parametrize("old_first", [True, False])
def test_both_kinds_are_played_in_one_save(tmp_path, old_first):
    """A story that begins again forgets what was done in it, and nothing else."""
    g = _play(_hub(tmp_path, old_first=old_first)).talk(LAMP, "Begin").watch()
    assert (g.at, g.flags(9000, 9016)) == (6000, [1, 0])
    g.enter(6001, 0).watch().enter(HUB_ID, 0).talk(VILLAGE, "Begin")
    g["Global.Bit[8720]"] = 1
    assert (g.at, g.flags(9000, 9016)) == (6100, [1, 1])
    g.enter(HUB_ID, 0).talk(LAMP, "Start over", "Yes, start over")
    assert (g.at, g.flags(9000, 9016, 8720)) == (6000, [0, 0, 1])
    g.watch().enter(HUB_ID, 0).talk(VILLAGE, "Start over", "Yes, start over")
    assert (g.at, g.flags(9000, 9016, 8720)) == (6100, [1, 0, 0])


def test_two_campaigns_with_the_same_numbers_are_an_error_in_a_hub(tmp_path):
    path = _hub(tmp_path, lamp=(F + 64, 9016))
    errors = [e for e in _lint(path)[0] if "some of the same story flags" in e]
    assert len(errors) == 1 and "'village'" in errors[0] and "'lamp'" in errors[0], errors
    assert "write-numbers" in errors[0] and "--new-flags" in errors[0]


def test_a_campaign_beside_a_hub_is_told_when_it_shares_its_numbers(tmp_path):
    """It is in no row, but one save holds it and the stories: its room offers them."""
    path = _hub(tmp_path)
    _numbered(tmp_path, "square", 6300, ["PLAZA"], [9000], extra={"PLAZA": BODY + KEEPER.format("keeper", 0) + MENU})
    errors = [e for e in campaign.lint_campaign(_plan(tmp_path / "square"), tmp_path / "square")[0] if "story flags" in e]
    assert path.is_file() and len(errors) == 1 and "9000-9015" in errors[0] and "'lamp'" in errors[0], errors
    assert "--new-flags" in errors[0]


# ---------------------------------------------------------------- one room by itself
def test_a_room_deployed_alone_keeps_the_flags_that_the_game_has(tmp_path, monkeypatch, capsys):
    """A room in front of it moves nothing any more, and a block that it got since goes along. Only a number that somebody
    changed waits for the deploy of the whole."""
    game = _install(_hub(tmp_path), tmp_path, monkeypatch) / HUB
    cdir, was = tmp_path / "lamp", _of_the_rooms(game)
    p = cdir / "campaign.toml"

    def deploy(room="HALL", fid=6001):
        capsys.readouterr()
        assert _alone(tmp_path, HUB, fid, f"lamp/{room}", room)["rc"] == 0
        now = _of_the_rooms(game)
        return {rel for rel in now if now[rel] != was.get(rel)}, capsys.readouterr().out

    head, sep, rest = p.read_text(encoding="utf-8").partition("[[field]]")
    row = '\nid = 6090\nname = "NEW"\nmode = "editable"\narea = 11\ntoml = "NEW/NEW.field.toml"\nsource = 0\nflags = 9100\n\n'
    p.write_text(head + sep + row + sep + rest, encoding="utf-8")
    (cdir / "NEW").mkdir()
    (cdir / "NEW" / "NEW.field.toml").write_text('[field]\nid = 6090\nname = "NEW"\narea = 11\n\n' + BODY + SCENE.format("new"),
                                                 encoding="utf-8")
    changed, out = deploy()
    assert changed == set() and "story flags" not in out
    savenumbers.another_block(p, "HALL").apply()
    changed, out = deploy()
    assert _rows(cdir)["HALL"] == [9016, 9120] and changed == set() and "story flags" not in out
    text = p.read_text(encoding="utf-8")
    p.write_text(text.replace("flags = [9016, 9120]", "flags = 9200"), encoding="utf-8")
    changed, out = deploy()
    assert changed == set()                                                     # its scene is still 9016's
    assert "note: HALL keeps the story flags 9016-9031 (now 9200-9215), as in the game's copy of its campaign." in out
    changed, out = deploy("NEW", 6090)
    assert changed and "story flags" not in out                                 # its flags are nobody else's


# ---------------------------------------------------------------- the record of a build
def test_one_block_more_is_no_move_and_another_number_is(tmp_path):
    cdir = _numbered(tmp_path, "lamp", 6000, ["GATE", "WELL"], [10000, 10016], extra={"GATE": BODY, "WELL": BODY})
    _built(cdir)
    first = stamp.read(cdir / "dist")
    savenumbers.another_block(cdir / "campaign.toml", "GATE").apply()
    assert _built(cdir)["GATE"] == [(10000, 10015), (10032, 10047)]                 # it went on without being told to
    assert stamp.diff(first, stamp.read(cdir / "dist")).moved_flags == []
    p = cdir / "campaign.toml"
    p.write_text(p.read_text(encoding="utf-8").replace("flags = 10016", "flags = 10100"), encoding="utf-8")
    with pytest.raises(build.BuildError, match="WELL: story-flag window 10016-10031 -> 10100-10115"):
        _built(cdir)
    assert _built(cdir, allow_reflow=True)["WELL"] == [(10100, 10115)]
