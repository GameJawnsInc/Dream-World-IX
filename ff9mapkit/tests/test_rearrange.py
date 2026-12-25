"""Rename, take out, put back and move the rooms of a campaign (rearrange.py).

A room's story flags are numbered from the place of its [[field]] row, and a save holds the numbers. So the one thing
every test here comes back to: whatever is done to one room, no other room gets other numbers. All pure: hand-made
campaigns, no game install."""
from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

from ff9mapkit import build, campaign, deploy, extract, fsutil, journey, rearrange, reid, stamp, tomltext
from ff9mapkit.campaign import CampaignError
from ff9mapkit.deploystack import dictionary_ids_at

from .test_campaign import _synthetic_result
from .test_journey_doors import BODY, DOOR, _game
from .test_journeystart import _campaign, _script, _write

STORY = 'title = "Aerie"\n\n[[room]]\nname = "HG_LIFT"\n\n[[room]]\nname = "HG_YARD"\n\n[[scene]]\nid = "S01"\nroom = "HG_YARD"\n'
NOTE = "# the yard is where the drill is\n"


@pytest.fixture
def aerie(tmp_path):
    """Three rooms in a row, HG_LIFT (6000) <-> HG_YARD (6001) <-> HG_HALL (6002), each with a line and a flag of its own."""
    talk = '\n[[npc]]\nname = "guard"\npreset = "vivi"\npos = [0, -200]\ndialogue = "Here is {}."\n\n[[event]]\nname = "once"\n' \
           'zone = [[-100, -400], [100, -400], [100, -500], [-100, -500]]\nmessage = "A bell."\n'
    ways = {"HG_LIFT": DOOR.format(6001, 0), "HG_YARD": DOOR.format(6000, 0) + DOOR.format(6002, 0), "HG_HALL": DOOR.format(6001, 0)}
    cdir = _campaign(tmp_path, "aerie", 6000, list(ways), extra={r: BODY + d + talk.format(r) for r, d in ways.items()})
    toml = cdir / "campaign.toml"
    toml.write_text(toml.read_text(encoding="utf-8").replace('[[field]]\nname = "HG_YARD"', NOTE + '[[field]]\nname = "HG_YARD"')
                    + '\n[[edge]]\nfrom = "HG_LIFT"\nto = "HG_YARD"\nentrance = 0\n', encoding="utf-8", newline="\n")
    (cdir / "story.toml").write_text(STORY, encoding="utf-8", newline="\n")
    return toml


def _files(root) -> dict:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in Path(root).rglob("*") if p.is_file()}


def _names(toml, what="members"):
    return [m.name for m in getattr(campaign.load_campaign(toml), what)]


def _stamp(toml, monkeypatch) -> dict:
    """The numbers that a build of the campaign gives its rooms. Only the game's blank room is stood in."""
    monkeypatch.setattr(build, "build_script", lambda *a, **k: _script(b"\x04"))
    out = toml.parent / "dist"
    campaign.build_campaign(toml, out=out)
    return stamp.read(out)


def _numbers(got) -> dict:
    return {m["id"]: (m["flag_lo"], m["flag_hi"], m["text_block"]) for m in got["members"]}


# ---------------------------------------------------------------- take out, put back
def test_a_room_that_is_taken_out_moves_no_other_room(aerie, monkeypatch):
    before = _stamp(aerie, monkeypatch)
    raw = aerie.read_text(encoding="utf-8")
    for name, way in (("HG_LIFT", ""), ("HG_HALL", "")):                      # nothing may lead there any more
        f = aerie.parent / name / f"{name}.field.toml"
        f.write_text(f.read_text(encoding="utf-8").replace(DOOR.format(6001, 0), way), encoding="utf-8")
    rearrange.take_out_room(aerie, "HG_YARD").apply()
    assert _names(aerie) == ["HG_LIFT", "HG_HALL"] and _names(aerie, "removed") == ["HG_YARD"]
    now = aerie.read_text(encoding="utf-8")
    assert NOTE in now and [ln for ln in now.splitlines() if ln not in raw.splitlines()] == [
        f"removed = true   {campaign._REMOVED_SAYS}"]

    after = _stamp(aerie, monkeypatch)
    assert _numbers(after) == {i: n for i, n in _numbers(before).items() if i != 6001}
    assert stamp.diff(before, after).removed == ["HG_YARD"]                  # the build went on without being told to
    dist = aerie.parent / "dist"
    assert "6001" not in (dist / "DictionaryPatch.txt").read_text(encoding="utf-8") and not list(dist.rglob("*HG_YARD*"))
    assert (aerie.parent / "HG_YARD" / "HG_YARD.field.toml").is_file()

    rearrange.put_back_room(aerie, "HG_YARD").apply()
    assert aerie.read_text(encoding="utf-8") == raw
    assert _numbers(_stamp(aerie, monkeypatch)) == _numbers(before)


def test_the_next_deploy_takes_it_out_of_the_game(aerie, tmp_path, monkeypatch, capsys):
    """...without the warning about rooms that the folder is about to lose: the row says that it was on purpose."""
    game = _game(tmp_path, monkeypatch)
    for k, name in enumerate((None, "HG_HALL")):
        if name:
            f = aerie.parent / "HG_YARD" / "HG_YARD.field.toml"
            f.write_text(f.read_text(encoding="utf-8").replace(DOOR.format(6002, 0), ""), encoding="utf-8")
            rearrange.take_out_room(aerie, name).apply()
        report = deploy.deploy_campaign(aerie, game=game, apply=True, no_warp=True, backups_dir=tmp_path / f"b{k}",
                                        reverts_dir=tmp_path / "r")
        assert report["rc"] == 0
    assert set(dictionary_ids_at(game / "FF9CustomMap-aerie")) == {6000, 6001}
    said = capsys.readouterr()
    assert "DROPS DictionaryPatch" not in said.out + said.err


def test_a_row_that_is_cut_out_by_hand_does_move_them(aerie, monkeypatch):
    """What the test above would look like if a removed room lost its row: the build refuses it."""
    before = _stamp(aerie, monkeypatch)
    plan = campaign.load_campaign(aerie)
    head, _yard, tail = aerie.read_text(encoding="utf-8").partition(NOTE)
    aerie.write_text(head + tail[tail.index("[[field]]", 5):].replace('[[edge]]\nfrom = "HG_LIFT"\nto = "HG_YARD"\nentrance = 0\n', ""),
                     encoding="utf-8")
    for name in ("HG_LIFT", "HG_HALL"):
        f = aerie.parent / name / f"{name}.field.toml"
        f.write_text(f.read_text(encoding="utf-8").replace(DOOR.format(6001, 0), ""), encoding="utf-8")
    assert len(campaign.load_campaign(aerie).rows) == len(plan.rows) - 1
    with pytest.raises(build.BuildError, match="HG_HALL: story-flag window"):
        _stamp(aerie, monkeypatch)
    assert stamp.read(aerie.parent / "dist") == before


def test_it_says_what_still_speaks_of_the_room(aerie):
    said = " ".join(rearrange.take_out_room(aerie, "HG_YARD").says)
    assert "HG_LIFT's door and HG_HALL's door still lead there. Change those" in said
    assert "story.toml still has 1 scene there" in said and "HG_YARD/" in said and "floor plan" not in said
    rearrange.take_out_room(aerie, "HG_YARD").apply()
    errors, _warnings = campaign.lint_campaign(campaign.load_campaign(aerie), aerie.parent)
    assert [e for e in errors if "HG_YARD" in e and "taken out" in e], errors       # and the check stops the build


def test_a_drawn_room_is_still_on_the_floor_plan(aerie):
    (aerie.parent / "floorplan.json").write_text(json.dumps({"rooms": [{"name": "HG_YARD", "id": 6001}]}), encoding="utf-8")
    assert "the next Compose puts it back" in " ".join(rearrange.take_out_room(aerie, "HG_YARD").says)
    assert "Compose" not in " ".join(rearrange.take_out_room(aerie, "HG_HALL").says)


def test_the_first_room_stays(aerie):
    before = _files(aerie.parent)
    with pytest.raises(CampaignError, match="is the campaign's first room. Make another room the first one"):
        rearrange.take_out_room(aerie, "HG_LIFT")
    with pytest.raises(CampaignError, match="no room called NOWHERE"):
        rearrange.take_out_room(aerie, "NOWHERE")
    rearrange.first_room(aerie, "HG_YARD").apply()
    rearrange.take_out_room(aerie, "HG_LIFT").apply()
    assert _names(aerie) == ["HG_YARD", "HG_HALL"] and campaign.load_campaign(aerie).entry_name == "HG_YARD"
    with pytest.raises(CampaignError, match="out of the campaign already"):
        rearrange.take_out_room(aerie, "HG_LIFT")
    with pytest.raises(CampaignError, match="Put it back first"):
        rearrange.first_room(aerie, "HG_LIFT")
    rearrange.put_back_room(aerie, "HG_LIFT").apply()
    rearrange.first_room(aerie, "HG_LIFT").apply()
    assert _files(aerie.parent) == before


def test_a_room_whose_place_was_given_away_cannot_come_back(aerie):
    rearrange.take_out_room(aerie, "HG_HALL").apply()
    with open(aerie, "a", encoding="utf-8") as f:
        f.write('\n[[field]]\nname = "OTHER"\nsource = 0\nid = 6002\nmode = "editable"\ntoml = "OTHER/OTHER.field.toml"\n')
    with pytest.raises(CampaignError, match="by now OTHER has it too"):
        rearrange.put_back_room(aerie, "HG_HALL")


def test_a_room_whose_files_are_gone_cannot_come_back(aerie):
    rearrange.take_out_room(aerie, "HG_HALL").apply()
    (aerie.parent / "HG_HALL" / "HG_HALL.field.toml").unlink()
    with pytest.raises(CampaignError, match="is not there any more"):
        rearrange.put_back_room(aerie, "HG_HALL")


# ---------------------------------------------------------------- the order
def test_the_order_is_a_list_of_its_own(aerie, monkeypatch):
    before, raw = _stamp(aerie, monkeypatch), aerie.read_text(encoding="utf-8")
    rearrange.order_rooms(aerie, ["HG_HALL", "HG_LIFT", "HG_YARD"]).apply()
    assert _names(aerie) == ["HG_HALL", "HG_LIFT", "HG_YARD"] and _names(aerie, "rows") == ["HG_LIFT", "HG_YARD", "HG_HALL"]
    assert NOTE in aerie.read_text(encoding="utf-8")
    assert _numbers(_stamp(aerie, monkeypatch)) == _numbers(before)
    rearrange.take_out_room(aerie, "HG_YARD").apply()
    assert _names(aerie) == ["HG_HALL", "HG_LIFT"]
    rearrange.put_back_room(aerie, "HG_YARD").apply()
    assert _names(aerie) == ["HG_HALL", "HG_LIFT", "HG_YARD"]                 # where it was in the list too
    rearrange.order_rooms(aerie, ["HG_LIFT", "HG_YARD", "HG_HALL"]).apply()   # the file's own order needs no list
    assert aerie.read_text(encoding="utf-8") == raw
    assert rearrange.order_rooms(aerie, ["HG_LIFT", "HG_YARD", "HG_HALL"]).edits == []


@pytest.mark.parametrize("names", [["HG_LIFT"], ["HG_LIFT", "HG_YARD", "HG_YARD"], ["HG_LIFT", "HG_YARD", "HG_HALL", "X"]])
def test_an_order_names_every_room_once(aerie, names):
    with pytest.raises(CampaignError, match="every room of the campaign, and each of them once"):
        rearrange.order_rooms(aerie, names)


# ---------------------------------------------------------------- another name
def test_a_new_name_goes_everywhere_and_the_numbers_stay(aerie, monkeypatch):
    before = _stamp(aerie, monkeypatch)
    folder = aerie.parent
    (folder / "HG_YARD" / "HG_YARD.scene.toml").write_text('[camera]\nart = "HG_YARD.back.png"\n', encoding="utf-8")
    (folder / "HG_YARD" / "HG_YARD.back.png").write_bytes(b"painted")
    (folder / "NOTES.md").write_text("HG_YARD has the drill. HG_YARDS are elsewhere.\n", encoding="utf-8")
    hub = _write(folder.parent, '[[journey]]\nid = "a"\ncampaigns = ["aerie"]\nentry = { campaign = "aerie", field = "HG_YARD" }\n')
    was = _files(folder.parent)
    del was["aerie/dist/.ff9build.json"]

    change = rearrange.rename_room(aerie, "HG_YARD", "HG_COURT")
    assert "6001, which stays" in change.says[0] and "restart" in change.says[1]
    assert change.leaves == ["HG_COURT/HG_COURT.field.toml", "NOTES.md"]      # a line in the room says it: the author's words
    change.apply()
    plan = campaign.load_campaign(aerie)
    assert _names(aerie) == ["HG_LIFT", "HG_COURT", "HG_HALL"] and [(e["frm"], e["to"]) for e in plan.edges] == [("HG_LIFT", "HG_COURT")]
    assert plan.members[1].toml_rel == "HG_COURT/HG_COURT.field.toml" and not (folder / "HG_YARD").exists()
    assert tomllib.loads((folder / "HG_COURT" / "HG_COURT.field.toml").read_text(encoding="utf-8"))["field"]["name"] == "HG_COURT"
    assert "HG_COURT.back.png" in (folder / "HG_COURT" / "HG_COURT.scene.toml").read_text(encoding="utf-8")
    assert (folder / "HG_COURT" / "HG_COURT.back.png").read_bytes() == b"painted"
    assert (folder / "story.toml").read_text(encoding="utf-8") == STORY.replace("HG_YARD", "HG_COURT")
    assert journey.load_journeys(hub).journeys[0].entry.field == "HG_COURT"
    assert NOTE in aerie.read_text(encoding="utf-8") and plan.members[1].was == ("HG_YARD",)

    (folder / "HG_COURT" / "HG_COURT.scene.toml").unlink()
    assert _numbers(_stamp(aerie, monkeypatch)) == _numbers(before)
    (folder / "HG_COURT" / "HG_COURT.scene.toml").write_text('[camera]\nart = "HG_COURT.back.png"\n', encoding="utf-8")
    rearrange.rename_room(aerie, "HG_COURT", "HG_YARD").apply()
    note = f'was = ["HG_COURT"]   {campaign._WAS_SAYS}\n'                     # it may have been deployed under that name
    assert aerie.read_text(encoding="utf-8").count(note) == 1
    aerie.write_text(aerie.read_text(encoding="utf-8").replace(note, ""), encoding="utf-8", newline="\n")
    assert {k: v for k, v in _files(folder.parent).items() if "/dist/" not in k} == {
        k: v for k, v in was.items() if "/dist/" not in k}


@pytest.mark.parametrize("by_hand", ["", 'was = "HG_FIELD"\n', "was = []\n"])
def test_a_room_keeps_every_name_it_had(aerie, monkeypatch, by_hand):
    """...with the row, for a mod folder from any of those times has it under the name of that time."""
    first = (["HG_FIELD"] if "FIELD" in by_hand else [])
    text = aerie.read_text(encoding="utf-8")
    aerie.write_text(text.replace('name = "HG_YARD"\n', 'name = "HG_YARD"\n' + by_hand), encoding="utf-8", newline="\n")
    now = "HG_YARD"
    for new, was in (("HG_COURT", ["HG_YARD"]), ("HG_PLACE", ["HG_YARD", "HG_COURT"]), ("HG_COURT", ["HG_YARD", "HG_PLACE"])):
        assert "campaign.toml" not in rearrange.rename_room(aerie, now, new).leaves
        rearrange.rename_room(aerie, now, new).apply()
        assert campaign.load_campaign(aerie).members[1].was == (*first, *was)
        now = new
    assert [m.get("was") for m in _stamp(aerie, monkeypatch)["members"]] == [None, [*first, "HG_YARD", "HG_PLACE"], None]
    again = campaign.render_campaign_toml(campaign.load_campaign(aerie))      # what the app writes for a new door or room
    aerie.write_text(again, encoding="utf-8", newline="\n")
    plan = campaign.load_campaign(aerie)
    assert again.count("was = ") == 1 and plan.members[1].was == (*first, "HG_YARD", "HG_PLACE")
    assert build.FieldProject.load(aerie.parent / "HG_COURT/HG_COURT.field.toml").was == plan.members[1].was


def test_a_zone_that_is_forked_again_keeps_the_names(tmp_path, monkeypatch):
    def fork(_donor, mdir, *, name, field_id, **_kw):
        (mdir / f"{name}.field.toml").write_text(f'[field]\nid = {field_id}\nname = "{name}"\narea = 11\n', encoding="utf-8")
        return {}, mdir / f"{name}.field.toml"
    monkeypatch.setattr(extract, "write_native_project", fork)
    toml, kw = tmp_path / "campaign.toml", dict(id_base=6000, name="ICE", mod_folder="FF9CustomMap-ice", verbatim=True)
    campaign.write_campaign(_synthetic_result(), tmp_path, **kw)
    old = _names(toml)[1]
    rearrange.rename_room(toml, old, "ICE_BRIDGE").apply()
    campaign.write_campaign(_synthetic_result(), tmp_path, prior_plan=campaign.load_campaign(toml), **kw)
    again = campaign.load_campaign(toml).members
    assert (again[1].name, again[1].new_id, again[1].was) == ("ICE_BRIDGE", 6001, (old,))
    assert not any(m.was for m in again if m is not again[1]) and not (tmp_path / old).exists()


def test_the_first_room_and_a_room_in_the_list_can_be_renamed(aerie):
    rearrange.order_rooms(aerie, ["HG_HALL", "HG_LIFT", "HG_YARD"]).apply()
    rearrange.rename_room(aerie, "HG_LIFT", "hg_lift").apply()                 # only the case: the same place on Windows
    plan = campaign.load_campaign(aerie)
    assert plan.entry_name == "hg_lift" and _names(aerie) == ["HG_HALL", "hg_lift", "HG_YARD"]
    assert (aerie.parent / plan.members[1].toml_rel).is_file()


def test_a_room_that_is_out_can_be_renamed_too(aerie):
    rearrange.take_out_room(aerie, "HG_HALL").apply()
    rearrange.rename_room(aerie, "HG_HALL", "HG_BARN").apply()
    rearrange.put_back_room(aerie, "HG_BARN").apply()
    assert _names(aerie) == ["HG_LIFT", "HG_YARD", "HG_BARN"]


@pytest.mark.parametrize("new, says", [
    ("HG_YARD", "called HG_YARD already"), ("HG_HALL", "has a room called HG_HALL already"), ("hg_hall", "a room called HG_HALL already"),
    ("THE YARD", "a space in its name"), ("a/b", "path separators"), ("", "name"), ("CAVE", "cave has a room called CAVE"),
    ("HG_NEW", "HG_NEW is there already"),
])
def test_a_name_that_cannot_be_is_refused(aerie, new, says):
    _campaign(aerie.parent.parent, "cave", 6100, ["CAVE"], extra={"CAVE": BODY})
    _write(aerie.parent.parent, '[[journey]]\nid = "a"\ncampaigns = ["aerie", "cave"]\nentry = { campaign = "aerie", field = "HG_LIFT" }\n')
    (aerie.parent / "HG_NEW").mkdir()
    before = _files(aerie.parent.parent)
    with pytest.raises(CampaignError, match=says):
        rearrange.rename_room(aerie, "HG_YARD", new)
    assert _files(aerie.parent.parent) == before


def test_a_file_that_a_program_writes_is_left_to_it(aerie):
    """`tools/zone.py rooms` writes a zone's campaign.toml again from its plan: a change here would be gone the next time."""
    aerie.write_text("# Written by tools/zone.py rooms from zone.toml. Change the plan, not this file.\n"
                     + aerie.read_text(encoding="utf-8"), encoding="utf-8")
    for change in (lambda: rearrange.take_out_room(aerie, "HG_YARD"), lambda: rearrange.rename_room(aerie, "HG_YARD", "A"),
                   lambda: rearrange.first_room(aerie, "HG_YARD"), lambda: rearrange.order_rooms(aerie, ["HG_HALL", "HG_LIFT", "HG_YARD"])):
        with pytest.raises(CampaignError, match="Change the plan, not this file"):
            change()


# ---------------------------------------------------------------- whole or not at all
def test_a_change_that_fails_half_way_is_undone(aerie, monkeypatch):
    before = _files(aerie.parent)
    change = rearrange.rename_room(aerie, "HG_YARD", "HG_COURT")
    real = Path.rename

    def busy(self, to):
        if self.is_dir() and Path(to).name == "HG_COURT":                    # Explorer has the folder open
            raise PermissionError(13, "Permission denied", str(self))
        return real(self, to)

    monkeypatch.setattr(Path, "rename", busy)
    monkeypatch.setattr(fsutil.time, "sleep", lambda _s: None)
    with pytest.raises(CampaignError, match="Everything is as it was"):
        change.apply()
    assert _files(aerie.parent) == before


def test_what_is_open_for_a_moment_is_waited_for(aerie, monkeypatch):
    """On Windows nobody can rename a folder while a file in it is being read, as the app's thumbnails do."""
    real, refused = Path.rename, []

    def read_just_now(self, to):
        if self.is_dir() and len(refused) < 3:
            refused.append(self)
            raise PermissionError(13, "Permission denied", str(self))
        return real(self, to)

    monkeypatch.setattr(Path, "rename", read_just_now)
    monkeypatch.setattr(fsutil.time, "sleep", lambda _s: None)
    rearrange.rename_room(aerie, "HG_YARD", "HG_COURT").apply()
    assert len(refused) == 3 and (aerie.parent / "HG_COURT").is_dir() and "HG_COURT" in _names(aerie)


@pytest.mark.parametrize("inside", [".", "art"])
def test_the_app_steps_out_of_a_folder_that_gets_another_name(aerie, monkeypatch, inside):
    """An "Open" window of Windows leaves the app in the folder of the file one picked there, and Windows does not rename a
    folder that a program is in."""
    real = Path.rename

    def as_windows_does(self, to):
        if self.is_dir() and self in (Path.cwd(), *Path.cwd().parents):
            raise PermissionError(13, "Permission denied", str(self))
        return real(self, to)

    room = aerie.parent / "HG_YARD"
    (room / inside).mkdir(exist_ok=True)
    monkeypatch.chdir(room / inside)
    monkeypatch.setattr(Path, "rename", as_windows_does)
    rearrange.rename_room(aerie, "HG_YARD", "HG_COURT").apply()
    assert (aerie.parent / "HG_COURT").is_dir() and not room.exists() and Path.cwd() == aerie.parent


def test_a_file_that_changed_in_the_meantime_is_not_written_over(aerie):
    change = rearrange.take_out_room(aerie, "HG_YARD")
    with open(aerie, "a", encoding="utf-8") as f:
        f.write("# more\n")
    before = _files(aerie.parent)
    with pytest.raises(CampaignError, match="changed by something else"):
        change.apply()
    assert _files(aerie.parent) == before


# ---------------------------------------------------------------- the floor plan, and a move to other field ids
def test_the_floor_plan_follows_a_new_name_and_a_new_first_room(aerie):
    plan = aerie.parent / "floorplan.json"
    plan.write_text(json.dumps({"entry": "HG_LIFT", "rooms": [{"name": "HG_LIFT", "id": 6000}, {"name": "HG_YARD", "id": 6001}],
                                "doors": [{"a": "HG_LIFT", "b": "HG_YARD"}]}), encoding="utf-8")
    rearrange.rename_room(aerie, "HG_YARD", "HG_COURT").apply()
    rearrange.first_room(aerie, "HG_COURT").apply()
    got = json.loads(plan.read_text(encoding="utf-8"))
    assert [r["name"] for r in got["rooms"]] == ["HG_LIFT", "HG_COURT"] and got["doors"] == [{"a": "HG_LIFT", "b": "HG_COURT"}]
    assert got["entry"] == "HG_COURT"
    rearrange.first_room(aerie, "HG_HALL").apply()                            # it is not drawn: Compose has its own first room
    assert json.loads(plan.read_text(encoding="utf-8"))["entry"] == "HG_COURT"


def test_the_record_of_a_room_made_from_a_picture_follows(aerie):
    """The Trace tab generates the room again from it: under the name it says, with the pictures it names."""
    yard, photo = aerie.parent / "HG_YARD", aerie.parent.parent / "yard.jpg"
    was = {"image": str(yard / "art" / "base.png"), "name": "HG_YARD", "id": "6001", "floor": [[1.5, 2.0]],
           "fg": [{"image": str(photo)}, {"image": None}], "regions": [{"message": "HG_YARD//"}]}
    (yard / "yard.trace.json").write_text(json.dumps(was, indent=2), encoding="utf-8")
    change = rearrange.rename_room(aerie, "HG_YARD", "HG_COURT")
    change.apply()
    now = json.loads((aerie.parent / "HG_COURT" / "yard.trace.json").read_text(encoding="utf-8"))
    assert now == {**was, "image": str(aerie.parent.resolve() / "HG_COURT" / "art" / "base.png"), "name": "HG_COURT"}
    assert "HG_COURT/yard.trace.json" in change.leaves                       # a message of its author's own says the old name


def test_a_floor_plan_that_is_none_is_left_alone(aerie):
    for text in ("{", "[]", '{"rooms": 3}', '{"rooms": ["HG_YARD"]}'):
        (aerie.parent / "floorplan.json").write_text(text, encoding="utf-8")
        rearrange.take_out_room(aerie, "HG_YARD")
        assert [p.name for p, _a, _b in rearrange.rename_room(aerie, "HG_YARD", "HG_COURT").edits] == [
            "campaign.toml", "HG_YARD.field.toml", "story.toml"]


def test_a_move_to_other_ids_takes_the_rooms_that_are_out_along(aerie):
    """Left behind, the id of a room that is out is one that nothing else may take, in a band the campaign has left."""
    (aerie.parent / "floorplan.json").write_text(json.dumps(
        {"id_base": 6000, "made": [6000, 6001, 6002], "rooms": [{"name": "HG_LIFT", "id": 6000}]}, indent=2), encoding="utf-8")
    for name in ("HG_LIFT", "HG_HALL"):
        f = aerie.parent / name / f"{name}.field.toml"
        f.write_text(f.read_text(encoding="utf-8").replace(DOOR.format(6001, 0), ""), encoding="utf-8")
    rearrange.take_out_room(aerie, "HG_YARD").apply()
    (aerie.parent / "story.toml").unlink()
    reid.apply_reid(reid.plan_reid(aerie, id_base=7000))
    assert [m.new_id for m in campaign.load_campaign(aerie).rows] == [7000, 7001, 7002]
    assert "id = 7001" in (aerie.parent / "HG_YARD" / "HG_YARD.field.toml").read_text(encoding="utf-8")
    drawn = json.loads((aerie.parent / "floorplan.json").read_text(encoding="utf-8"))
    assert drawn["made"] == [7000, 7001, 7002] and drawn["id_base"] == 7000
    rearrange.put_back_room(aerie, "HG_YARD").apply()

    rearrange.take_out_room(aerie, "HG_YARD").apply()
    (aerie.parent / "HG_YARD" / "HG_YARD.field.toml").unlink()                # thrown away by its author
    reid.apply_reid(reid.plan_reid(aerie, id_base=7100))
    assert [m.new_id for m in campaign.load_campaign(aerie).rows] == [7100, 7101, 7102]


# ---------------------------------------------------------------- every value of a file, with its comments
def test_tell_changes_values_and_nothing_else():
    text = ('# a file\r\nname = "x"   # said by hand\r\n\r\n[[row]]   # one\r\nto = [6000,   6001]\r\n\r\n# two\r\n[[row]]\r\n'
            'to = 6001\r\nsub = { a = "HG_YARD", b = 1 }\r\nlist = [\r\n  "HG_YARD",   # the first\r\n  "HG_HALL",\r\n]   # end\r\n')
    want = tomllib.loads(text)
    row = want["row"][1]
    row["to"], row["sub"]["a"], row["list"][0] = 6002, "HG_COURT", "HG_COURT"
    doc = tomltext.Doc(text)
    doc.tell(want)
    assert tomltext.edited(doc, want) == text.replace("to = 6001", "to = 6002").replace("HG_YARD", "HG_COURT")


def test_tell_writes_a_value_anew_where_more_than_a_text_differs():
    text = 'a = ["x", "x"]   # two\nb = "x"\n'
    for want in ({"a": ["y", "x"], "b": "x"}, {"a": ["x", "x", "z"], "b": "x"}, {"a": ["x", "x"], "b": 5}, {"a": "x", "b": "x"}):
        doc = tomltext.Doc(text)
        doc.tell(want)
        assert tomllib.loads(tomltext.edited(doc, want)) == want and "# two" in doc.result()
