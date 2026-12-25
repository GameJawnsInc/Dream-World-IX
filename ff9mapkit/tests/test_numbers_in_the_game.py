"""Numbers that moved are noticed against what saves were made with: the game's copy of the same rooms, and for a zip the last
one (stamp.rooms_in, deploy.moved_numbers, pack.numbers_moved). And they can be put back: `write-numbers --from`.

A build was compared with the last one in its own dist folder only. On another computer, or in a fresh checkout, there is
none, so rows that had changed places went into the game without a word.

The installs are real ones into a made-up game folder, and the zips are real too; only the rooms' scripts are stood in for."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path

import pytest

from ff9mapkit import campaign, deploy, flags, journey, rearrange, reid, savenumbers, stamp
from ff9mapkit.campaign import CampaignError
from ff9mapkit.cli import main

from ._playthrough import stand_in
from .test_flag_rows import SCENE, _numbered, _plan
from .test_home_hub import _own_hub
from .test_hub_room_deploy import _load
from .test_journey_doors import BODY, _game
from .test_startcard import _lint
from .test_write_numbers import LAMP, MILL, RAIN, ROW, _all, _made, _read, _said, _saves, _text, _three

F = flags.FIRST_SAFE_FLAG
FOLDERS = {f: f"FF9CustomMap-{f}" for f in ("lamp", "rain", "mill")}


@pytest.fixture
def game(tmp_path, monkeypatch):
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    root = _game(tmp_path, monkeypatch)
    monkeypatch.setenv("FF9_GAME_PATH", str(root))
    return root


def _put(root, path, *, apply=True, **kw) -> int:
    """Deploy a hub or a campaign. Returns the exit code."""
    shutil.rmtree(root / "b", ignore_errors=True)                                        # a backup is named by the second
    kw = dict(game=root / "game", apply=apply, backups_dir=root / "b", reverts_dir=root / "r") | kw
    if path.name == "journeys.toml":
        return deploy.deploy_journey(path, **{"single_folder": None, **kw})["rc"]
    return deploy.deploy_campaign(path, **{"no_warp": True, **kw})["rc"]


def _elsewhere(root):
    """As on another computer: the files are there, and nothing was built from them yet."""
    for d in root.glob("*/dist"):
        shutil.rmtree(d)


def _turn(toml):
    """The first two rooms of a campaign change places in its file, by hand."""
    head, a, b, *rest = _text(toml).split("[[field]]")
    toml.write_text("[[field]]".join([head, b.rstrip() + "\n\n", a.rstrip() + "\n\n", *rest]), encoding="utf-8", newline="\n")


def _stories(path, order):
    """The stories of a hub change places in its file, by hand."""
    head, *rows = _text(path).split("[[journey]]")
    path.write_text("[[journey]]".join([head, *(rows[i].rstrip() + "\n\n" for i in order)]), encoding="utf-8", newline="\n")


def _built(path) -> dict:
    """``{room: (what a save knows it by, its script)}`` of a hub's campaigns, as a deploy builds them."""
    out = {}
    for s in journey.build_deploy_plan(journey.load_journeys(path)).campaign_steps:
        dist = path.parent / "built" / s.folder
        campaign.build_campaign(s.campaign_path, out=dist, flag_base=s.flag_base, own_text_blocks=True, joined=s.joined)
        for m in stamp.members(dist):
            eb = next(p for p in sorted(dist.rglob(f"EVT_{m['name']}*")) if p.is_file())
            out[m["name"]] = ({k: v for k, v in m.items() if k != "text_block"}, hashlib.sha1(eb.read_bytes()).hexdigest())
    shutil.rmtree(path.parent / "built")
    return out


def _copies(path) -> stamp.Copies:
    """What a build of the hub's campaigns says, as if it were in the game."""
    return stamp.Copies({"mod": [m for m, _eb in _built(path).values()]}, ("mod",), "in the mod")


# ---------------------------------------------------------------- known before anything is built
def test_the_numbers_are_known_without_a_build(tmp_path, monkeypatch):
    stand_in(monkeypatch)
    path = _three(tmp_path)
    rearrange.rename_room(tmp_path / "lamp" / "campaign.toml", "WELL", "SPRING").apply()
    lone = _numbered(tmp_path / "far", "alone", 6300, ["YARD", "SHED"], [[9000, 12000], 9016], extra={"YARD": BODY, "SHED": BODY})
    steps = [(s.campaign_path, dict(joined=s.joined, flag_base=s.flag_base, own_text_blocks=True))
             for s in journey.build_deploy_plan(journey.load_journeys(path)).campaign_steps]
    for toml, kw in [*steps, (tmp_path / "rain" / "campaign.toml", {}), (lone / "campaign.toml", {})]:
        campaign.build_campaign(toml, **kw)
        was, now = stamp.read(toml.parent / "dist"), campaign.numbers(_plan(toml.parent), toml.parent, **kw)
        assert [m | {"text_block": None} for m in was["members"]] == now["members"] and was["context"] == now["context"]
        assert not stamp.diff(was, now).changed
        shutil.rmtree(toml.parent / "dist")
    assert now["members"][0]["more_flags"] == [12000]
    assert campaign.numbers(_plan(tmp_path / "rain"), tmp_path / "rain")["members"][0]["story"] == 2


# ---------------------------------------------------------------- a deploy
@pytest.mark.parametrize("single, where", [(None, "FF9CustomMap-lamp"), ("", "FF9CustomMap-home")])
def test_a_room_that_changed_places_is_noticed_on_another_computer(game, tmp_path, capsys, single, where):
    path = _three(tmp_path)
    assert _put(tmp_path, path, single_folder=single) == 0
    _elsewhere(tmp_path)
    assert _put(tmp_path, path, single_folder=single) == 0                                  # the same again is no move
    _elsewhere(tmp_path)
    _turn(tmp_path / "lamp" / "campaign.toml")
    before = _all(game)
    capsys.readouterr()
    for apply, says in ((False, "--apply would stop here: "), (True, "ABORT (no game files touched): ")):
        assert _put(tmp_path, path, single_folder=single, apply=apply) == 2
        said = capsys.readouterr().err
        assert says + stamp.MOVES in said and f"(compared with what the game has now, in {where})" in said
        assert f"GATE: story-flag window {LAMP}-{LAMP + 63} -> {LAMP + 64}-{LAMP + 127}" in said and "WHEEL" not in said
        assert "write-numbers <campaign.toml or journeys.toml> --from game`" in said
    assert _all(game) == before and not (tmp_path / "lamp" / "dist").exists()            # it asks before it builds anything
    assert _put(tmp_path, path, single_folder=single, apply=False, allow_reflow=True) == 0
    assert _put(tmp_path, path, single_folder=single, allow_reflow=True) == 0
    assert _put(tmp_path, path, single_folder=single) == 0                                  # and from now on these are the numbers


def test_a_story_that_changed_places_too(game, tmp_path, capsys):
    path = _three(tmp_path)
    assert _put(tmp_path, path) == 0
    _elsewhere(tmp_path)
    _stories(path, [1, 0, 2, 3])
    assert _put(tmp_path, path) == 2
    said = capsys.readouterr().err
    assert "its story has the number 1 in a save now, and had 2" in said and "has the number 2 in a save now, and had 1" in said


def test_a_campaign_by_itself(game, tmp_path, capsys):
    toml = _made(tmp_path, "lamp", 6000, {"GATE": "", "WELL": "", "MILL": ""}) / "campaign.toml"
    assert _put(tmp_path, toml) == 0
    _elsewhere(tmp_path)
    _turn(toml)
    capsys.readouterr()
    assert _put(tmp_path, toml, apply=False) == _put(tmp_path, toml) == 2
    said = capsys.readouterr().err
    assert "--apply would stop here: " + stamp.MOVES in said and "in FF9CustomMap-lamp)" in said and "MILL" not in said
    assert _put(tmp_path, toml, allow_reflow=True) == 0


def test_a_campaign_that_joins_a_hub_after_it_was_played_by_itself(game, tmp_path, capsys):
    """Its saves hold the story flags that its own file counts from. The hub's file gives it others."""
    _three(tmp_path)
    hub = tmp_path / "journeys.toml"
    listed = _text(hub)
    hub.unlink()
    assert _put(tmp_path, tmp_path / "rain" / "campaign.toml") == 0
    hub.write_text(listed, encoding="utf-8")
    capsys.readouterr()
    assert _put(tmp_path, hub) == 2
    assert f"ROOF: story-flag window {F}-{F + 63} -> {RAIN}-{RAIN + 63}" in capsys.readouterr().err


def test_a_last_build_that_never_got_into_the_game_counts_too(game, tmp_path, capsys):
    """It may have gone to players in a zip. It was compared only once the build had begun, and never in a dry run."""
    path = _three(tmp_path)
    for s in journey.build_deploy_plan(journey.load_journeys(path)).campaign_steps:
        campaign.build_campaign(s.campaign_path, flag_base=s.flag_base, own_text_blocks=True, joined=s.joined)
    _turn(tmp_path / "mill" / "campaign.toml")
    for where in (game, None):                                                          # also where no game is installed
        assert _put(tmp_path, path, apply=False, game=where) == 2
        said = capsys.readouterr().err
        assert f"--apply would stop here: {stamp.MOVES}" in said and f"the last build in {tmp_path / 'mill' / 'dist'}" in said


def _record(game, folder, *rows):
    stamp.write(game / folder, {"stamp_version": 1, "context": "journey", "members": [
        {"name": n, "id": i, "text_block": i, "flag_lo": lo, "flag_hi": lo + 63} for n, i, lo in rows]})


def test_the_copy_that_the_game_shows_is_the_one(game, tmp_path):
    """Of two copies it is the one in the higher folder. What a lower one says was over long ago."""
    toml = _made(tmp_path, "lamp", 6000, {"GATE": "", "WELL": ""}) / "campaign.toml"
    new, old = [("GATE", 6000, F), ("WELL", 6001, F + 64)], [("GATE", 6000, F + 640), ("WELL", 6001, F + 704)]
    _record(game, "FF9CustomMap-hub", *new)
    _record(game, "FF9CustomMap-lamp", *old)
    _load(game, "FF9CustomMap-hub", "MoguriMain", "FF9CustomMap-lamp")
    assert _put(tmp_path, toml, apply=False) == 0
    _load(game, "FF9CustomMap-lamp", "FF9CustomMap-hub")
    assert _put(tmp_path, toml, apply=False) == 2
    _load(game, "MoguriMain")                                  # neither is on: the folder that this deploy replaces counts
    assert _put(tmp_path, toml, apply=False) == 2


def test_the_same_name_in_somebody_elses_mod_is_no_copy(game, tmp_path):
    toml = _made(tmp_path, "lamp", 6000, {"GATE": "", "WELL": ""}) / "campaign.toml"
    _record(game, "SomeMod", ("GATE", 7000, F + 640), ("OTHER", 6001, F))
    _load(game, "SomeMod")
    assert _put(tmp_path, toml) == 0


def test_a_campaign_with_new_ids_is_known_by_its_names(game, tmp_path, capsys):
    """In the folder that it replaces, by the deploy and by what it tells its author to run."""
    toml = _made(tmp_path, "lamp", 6000, {"GATE": "", "WELL": ""}) / "campaign.toml"
    assert _put(tmp_path, toml) == 0
    _elsewhere(tmp_path)
    reid.apply_reid(reid.plan_reid(toml, id_base=6400))
    assert [m.new_id for m in _plan(toml.parent).members] == [6400, 6401]
    assert _put(tmp_path, toml, apply=False) == 0
    _turn(toml)
    capsys.readouterr()
    assert _put(tmp_path, toml, apply=False) == 2 and "GATE: story-flag window" in capsys.readouterr().err
    savenumbers.write(toml, deploy.in_the_game()).apply()
    assert _said(toml.parent) == {"GATE": F, "WELL": F + 64} and _put(tmp_path, toml) == 0


@pytest.mark.parametrize("pairs, rooms, wants", [
    # A room that has another name since: by its number and the name it had. The new room with that name is not it.
    ([("GATE", 1, 0)], [("ARCH", 1, ["GATE"]), ("GATE", 2, [])], [0, None]),
    ([("GATE", 1, 0), ("WELL", 2, 64)], [("WELL", 1, ["GATE"]), ("GATE", 2, ["WELL"])], [0, 64]),
    # With another number, only in a copy whose place it takes. Its own name comes first.
    ([("GATE", 9, 0)], [("GATE", 1, [])], [0]),
    ([("GATE", 9, 0), ("ARCH", 8, 64)], [("ARCH", 1, ["GATE"])], [64]),
    ([("GATE", 9, 0)], [("ARCH", 1, ["GATE"])], [0]),
])
def test_which_room_is_which(pairs, rooms, wants):
    rows = [{"name": n, "id": i, "flag_lo": lo} for n, i, lo in pairs]
    now = [{"name": n, "id": i, "was": was} for n, i, was in rooms]
    found, where = stamp.rooms_in(stamp.Copies({"a": [], "b": rows}, ("b",)), now)
    assert [row and row["flag_lo"] for row in found] == wants and where == [None if w is None else "b" for w in wants]
    if rows[0]["id"] == 9:
        assert stamp.rooms_in(stamp.Copies({"b": rows}), now) == ([None] * len(now), [None] * len(now))


# ---------------------------------------------------------------- a zip for players
def _pack(root, out, *more) -> int:
    return main(["pack", str(root), "--out", str(out), "--name", "FF9CustomMap-lamp", *more])


def _zip_says(path) -> dict:
    (_folder, record), = stamp.zipped(path)
    return {m["name"]: m["flag_lo"] for m in record["members"]}


@pytest.fixture
def packed(tmp_path, monkeypatch, capsys):
    """A campaign that was zipped once. Its rooms change places after that, and the build was told to go on."""
    stand_in(monkeypatch)
    toml = _made(tmp_path, "lamp", 6000, {"GATE": "", "WELL": ""}) / "campaign.toml"
    out = tmp_path / "out" / "lamp-1.zip"
    out.parent.mkdir()
    campaign.build_campaign(toml)
    assert _pack(toml.parent / "dist", out) == 0 and _zip_says(out) == {"GATE": F, "WELL": F + 64}
    _turn(toml)
    campaign.build_campaign(toml, allow_reflow=True)
    capsys.readouterr()
    return out


def test_a_new_version_whose_numbers_moved_is_not_zipped(packed, tmp_path, capsys):
    """Players have saves that they made with the last one, and nobody's dist or game says so any more."""
    dist, was = tmp_path / "lamp" / "dist", packed.read_bytes()
    for out in (packed.with_name("lamp-2.zip"), packed):                                # under a new name, or over the last
        assert _pack(dist, out) == 2
        said = capsys.readouterr().err
        assert said.startswith("error: no zip was made: " + stamp.MOVES) and "(compared with the last zip, lamp-1.zip)" in said
        assert f"--from {packed}`" in said
    assert packed.read_bytes() == was and [p.name for p in packed.parent.iterdir()] == ["lamp-1.zip"]
    assert _pack(dist, packed.with_name("lamp-2.zip"), "--reflow-flags") == 0
    assert _pack(dist, packed.with_name("lamp-3.zip")) == 0                             # the last one is lamp-2 now
    assert _pack(dist, tmp_path / "elsewhere.zip") == 0                                 # and there is none here


def test_only_a_zip_of_the_same_mod_is_asked(packed, tmp_path):
    dist, d = tmp_path / "lamp" / "dist", packed.parent
    (d / "broken.zip").write_bytes(b"PK\x03\x04 cut off")
    with zipfile.ZipFile(d / "holiday.zip", "w") as z:
        z.writestr("a.txt", "b")
        z.writestr("SomeMod/.ff9build.json", "no record")
    assert _pack(dist, d / "new.zip") == 2
    packed.unlink()
    with zipfile.ZipFile(d / "other.zip", "w") as z:                                    # another mod that has a GATE too
        z.writestr("SomeMod/.ff9build.json", json.dumps({"built_utc": "2099", "members": [
            {"name": "GATE", "id": 7000, "flag_lo": F, "flag_hi": F + 63}]}))
    assert _pack(dist, d / "new.zip") == 0


# ---------------------------------------------------------------- the old numbers, back into the files
@pytest.fixture
def moved(tmp_path, monkeypatch):
    """A hub that was built, whose rows of rooms and of stories changed places after that: ``(its file, what the build says,
    what it was)``."""
    stand_in(monkeypatch)
    path = _three(tmp_path)
    was, there = _built(path), _copies(path)
    _turn(tmp_path / "lamp" / "campaign.toml")
    _stories(path, [3, 1, 0, 2])
    return path, there, was


def test_a_hub_gets_the_numbers_back(moved, tmp_path):
    path, there, was = moved
    now = _built(path)
    assert [r for r in was if now[r] == was[r]] == ["ROOF"]                              # its story is where it was
    change = savenumbers.write(path, there)
    assert change.says[0] == "WHEEL, ATTIC, WELL, GATE and 2 more have other numbers in the mod than the files give today."
    assert savenumbers.unlike(path, there) == change.says[0] + " Saves were made with those."
    change.apply()
    assert _built(path) == was and _lint(path)[0] == []
    assert _saves(path) == {"mill": 4, "rain": 2, "lamp": 1, "dali": None}
    assert _said(tmp_path / "lamp") == {"WELL": LAMP + 64, "GATE": LAMP} and _said(tmp_path / "rain") == {"ROOF": RAIN}
    gate = _read(tmp_path / "lamp" / "GATE" / "GATE.field.toml")
    assert [gate["cutscene"][0]["flag"], *(e["flag"] for e in gate["event"])] == [LAMP, LAMP + 1, LAMP + 2]
    assert savenumbers.write(path, there).edits == [] and savenumbers.unlike(path, there) == ""


def test_a_campaign_gets_them_back_with_the_whole_hub(moved, tmp_path):
    """The numbers of all of them are counted together, so they are written together."""
    path, there, was = moved
    savenumbers.write(tmp_path / "rain", there).apply()
    assert _built(path) == was


def test_a_campaign_that_was_played_by_itself_before_it_joined(tmp_path, monkeypatch):
    stand_in(monkeypatch)
    path = _three(tmp_path)
    p = tmp_path / "rain" / "ROOF" / "ROOF.field.toml"                                   # (its chest says where the hub puts it)
    p.write_text(_text(p).replace(f"flag = {RAIN + 63}", f"flag = {F + 63}"), encoding="utf-8")
    there = stamp.Copies({"rain": [{"name": "ROOF", "id": 6100, "flag_lo": F, "flag_hi": F + 63}]}, (), "in the game")
    change = savenumbers.write(tmp_path / "rain" / "campaign.toml", there)
    assert change.says[:2] == [
        "ROOF has other numbers in the game than the files give today.",
        "GATE gets free story flags, for another room has the ones in the game that the files give it today."]
    change.apply()
    assert _said(tmp_path / "rain") == {"ROOF": F} and _said(tmp_path / "mill") == {"WHEEL": MILL, "ATTIC": MILL + 64}
    lamp = _said(tmp_path / "lamp")                              # its first room had them by its place, and moves away
    assert lamp["WELL"] == LAMP + 64 and lamp["GATE"] not in range(F - 63, F + 128) and _lint(path)[0] == []
    assert _saves(path) == {"lamp": 1, "rain": 2, "dali": None, "mill": 4}


def test_two_that_were_played_by_themselves_can_not_both_have_them(tmp_path):
    path = _three(tmp_path)
    there = stamp.Copies({f: [{"name": n, "id": i, "flag_lo": F, "flag_hi": F + 63}] for f, n, i in (
        ("lamp", "GATE", 6000), ("rain", "ROOF", 6100))}, (), "in the game")
    with pytest.raises(CampaignError, match=r"lamp/GATE and rain/ROOF have the same story flags there \(8712-8775\), so only one"):
        savenumbers.write(path, there)
    assert "Some numbers are other ones in the game. lamp/GATE and rain/ROOF" in savenumbers.unlike(path, there)
    change = savenumbers.write(tmp_path / "lamp", there)                                 # the one that is named keeps them
    assert change.says[0] == ("ROOF has story flags in the game that a room of lamp has there too, and gets others: a save "
                              "from there doesn't fit it.")
    change.apply()
    assert _said(tmp_path / "lamp")["GATE"] == F and _said(tmp_path / "rain")["ROOF"] == RAIN


def test_a_room_that_is_not_there(tmp_path):
    """It keeps the numbers of its place. Something there may have those: then it gets free ones."""
    cdir = _made(tmp_path, "lamp", 6000, {"GATE": "", "NEW": "", "WELL": "", "MORE": ""})
    there = stamp.Copies({"lamp": [{"name": "GATE", "id": 6000, "flag_lo": F, "flag_hi": F + 63},
                                   {"name": "WELL", "id": 6002, "flag_lo": F + 64, "flag_hi": F + 127}]}, (), "in the game")
    change = savenumbers.write(cdir, there)
    assert change.says[:2] == [
        "WELL has other numbers in the game than the files give today.",
        "NEW gets free story flags, for another room has the ones in the game that the files give it today."]
    change.apply()
    got = _said(cdir)
    assert (got["GATE"], got["WELL"], got["MORE"]) == (F, F + 64, F + 192) and got["NEW"] >= F + 256
    assert campaign.lint_campaign(_plan(cdir), cdir, rooms=True)[0] == []


def test_rows_that_say_their_numbers_get_them_back_too(tmp_path):
    """Two that worked on one campaign: one of them gave a room other flags after the other had deployed it. The scene and
    the door that go by them change along."""
    cdir = _numbered(tmp_path, "lamp", 6000, ["GATE", "WELL", "HALL"], [9000, 9016, 9032], extra={
        "GATE": BODY + SCENE.format("one").replace("\n", "\nflag = 9000\n", 2).replace("\nflag = 9000\n[[", "\n[["),
        "WELL": BODY + "\n[[npc]]\nname = \"m\"\npos = [0, 0]\nrequires_flag = 9000\n", "HALL": BODY})
    assert _read(cdir / "GATE" / "GATE.field.toml")["cutscene"][0]["flag"] == 9000
    there = stamp.Copies({"lamp": [{"name": n, "id": 6000 + i, "flag_lo": lo, "flag_hi": lo + 15}
                                   for i, (n, lo) in enumerate([("GATE", 9016), ("WELL", 9000)])]}, (), "in the game")
    change = savenumbers.write(cdir, there)
    assert change.says == ["GATE and WELL have other numbers in the game than the files give today."]
    assert change.leaves == []                           # both old numbers are new ones too, so there is nothing to look for
    assert change.tells == [("GATE", "story flags 9016-9031 (before 9000-9015)"), ("WELL", "story flags 9000-9015 (before 9016-9031)")]
    change.apply()
    assert _said(cdir) == {"GATE": 9016, "WELL": 9000, "HALL": 9032}
    assert _read(cdir / "GATE" / "GATE.field.toml")["cutscene"][0]["flag"] == 9016
    assert _read(cdir / "WELL" / "WELL.field.toml")["npc"][0]["requires_flag"] == 9016
    assert savenumbers.write(cdir, there).edits == []


def test_a_hub_with_a_campaign_whose_rows_say_other_ones(moved, tmp_path):
    """Its rooms have to change too, so it is done by itself, and first."""
    path, there, was = moved
    savenumbers.write(path).apply()                                                      # today's, written down too early
    with pytest.raises(CampaignError, match=r"The rows of mill/campaign.toml say other story flags than it has in the mod\. Name"):
        savenumbers.write(path, there)
    with pytest.raises(CampaignError, match="has some of the story flags that rain has in the mod, so rain can't have them"):
        lo = _said(tmp_path / "lamp")["WELL"]
        savenumbers.write(tmp_path / "rain", stamp.Copies({"mod": [
            {"name": "ROOF", "id": 6100, "flag_lo": lo, "flag_hi": lo + 63}]}, (), "in the mod"))
    rows = [ln for ln in _text(path).splitlines() if ln.startswith("save = ")]
    assert len(rows) == 3
    for f in ("lamp",):                                                                  # only its own two changed places
        savenumbers.write(tmp_path / f, stamp.Copies({"mod": [
            m | {"flag_lo": lo, "flag_hi": lo + 63} for m, lo in zip(
                (was["GATE"][0], was["WELL"][0]), reversed([_said(tmp_path / f)[r] for r in ("GATE", "WELL")]))]})).apply()
        assert _lint(path)[0] == []


def test_a_story_whose_row_says_another_number(tmp_path):
    """And a story that is not there gives its number up to the one that has it there."""
    _numbered(tmp_path, "lamp", 6000, ["GATE"], [10000], extra={"GATE": BODY})
    _numbered(tmp_path, "rain", 6100, ["ROOF"], [10016], extra={"ROOF": BODY})
    row = ROW.replace('"]   #', '"]\nsave = {1}   #')
    path = _own_hub(tmp_path, row.format("lamp", 1) + row.format("rain", 2))
    path.write_text("format = 2\n\n" + _text(path), encoding="utf-8")
    there = stamp.Copies({"rain": [{"name": "ROOF", "id": 6100, "flag_lo": 10016, "flag_hi": 10031, "story": 1}]}, (), "in the game")
    change = savenumbers.write(path, there)
    assert change.says == ["rain has other numbers in the game than the files give today."] and len(change.edits) == 1
    change.apply()
    assert _saves(path) == {"lamp": 3, "rain": 1} and "save = 1   # rain, mine" in _text(path) and _lint(path)[0] == []


def test_a_room_that_has_more_flags_than_it_had(tmp_path):
    """Then the file has to say how many as well: the numbers of the other rooms hang on it."""
    cdir = _made(tmp_path, "lamp", 6000, {"GATE": "", "WELL": ""})
    there = stamp.Copies({"lamp": [{"name": "WELL", "id": 6001, "flag_lo": F + 16, "flag_hi": F + 31}]}, (), "in the game")
    with pytest.raises(CampaignError, match=r"WELL has 16 story flags in the game\. Put flags_per_field = 16 into campaign.toml first"):
        savenumbers.write(cdir, there)
    p = cdir / "campaign.toml"
    p.write_text(_text(p).replace("flags_per_field = 64", "flags_per_field = 16"), encoding="utf-8")
    savenumbers.write(cdir, there).apply()
    assert _said(cdir) == {"GATE": F, "WELL": F + 16}


def test_a_story_that_was_taken_out_since(moved, tmp_path):
    """It is still there, and it may come back."""
    path, there, was = moved
    rearrange.take_out_story(path, "rain").apply()
    savenumbers.write(path, there).apply()
    assert _said(tmp_path / "rain") == {"ROOF": RAIN}
    assert _read(path)["journey"][1]["removed"] == [{"rooms": 1, "flags_per_field": 64, "flags": [[RAIN, RAIN + 63]]}]
    rearrange.put_back_story(path, "rain").apply()
    assert _built(path) == was


def test_nothing_to_take_them_from(tmp_path):
    cdir = _made(tmp_path, "lamp", 6000, {"GATE": ""})
    room = cdir / "GATE" / "GATE.field.toml"
    with pytest.raises(savenumbers.NotThere, match="no record of a build in lamp, so there are no numbers to take"):
        savenumbers.write(cdir, stamp.copies(cdir))
    stranger = stamp.Copies({"SomeMod": [{"name": "GATE", "id": 7000, "flag_lo": F, "flag_hi": F + 63}]}, (), "in the game")
    with pytest.raises(savenumbers.NotThere, match="None of the rooms is in the game"):
        savenumbers.write(cdir, stranger)
    with pytest.raises(CampaignError, match="GATE.field.toml is one room. Name its campaign.toml"):
        savenumbers.write(room, stranger)
    assert savenumbers.unlike(cdir, stranger) == savenumbers.unlike(room, stranger) == ""


# ---------------------------------------------------------------- the command
def _run(capsys, *args):
    capsys.readouterr()
    rc = main(["write-numbers", *map(str, args)])
    said = capsys.readouterr()
    return rc, said.out, said.err


def test_the_way_back_that_the_deploy_names(game, tmp_path, capsys):
    """A deploy stops, its author does what it says, and it goes through."""
    path = _three(tmp_path)
    assert _put(tmp_path, path) == 0
    _elsewhere(tmp_path)
    _turn(tmp_path / "lamp" / "campaign.toml")
    assert _put(tmp_path, path) == 2
    where = re.search(r"write-numbers <campaign.toml or journeys.toml> --from (\S+)`", capsys.readouterr().err)[1]
    rc, out, _err = _run(capsys, path)                                                   # the warning, where they forget it
    assert rc == 0 and "WARNING: WELL and GATE have other numbers in the game than the files give today." in out
    assert "`--from game` writes those down instead." in out
    was = _all(tmp_path / "lamp")
    rc, out, _err = _run(capsys, path, "--from", where)
    assert rc == 0 and "These are the numbers in the game, so saves that were made with those go on." in out
    assert "DRY RUN" in out and "WARNING" not in out and _all(tmp_path / "lamp") == was
    assert _run(capsys, path, "--from", where, "--apply")[0] == 0
    assert _put(tmp_path, path) == 0
    rc, out, _err = _run(capsys, path, "--from", where)
    assert rc == 0 and out == "Every number is written down already, and is the same in the game.\n"
    assert "WARNING" not in _run(capsys, path)[1]


def test_the_numbers_of_a_zip_or_of_a_folder(packed, tmp_path, capsys):
    toml = tmp_path / "lamp" / "campaign.toml"
    rc, out, _err = _run(capsys, toml, "--from", packed)
    assert rc == 0 and "These are the numbers in lamp-1.zip" in out and "WELL and GATE have other numbers in lamp-1.zip" in out
    rc, out, _err = _run(capsys, toml, "--from", tmp_path / "lamp" / "dist")
    assert rc == 0 and "These are the numbers in dist" in out and "have other numbers" not in out
    assert _run(capsys, toml, "--from", packed, "--apply")[0] == 0
    assert _said(toml.parent) == {"WELL": F + 64, "GATE": F}
    campaign.build_campaign(toml, allow_reflow=True)
    assert _pack(tmp_path / "lamp" / "dist", packed.with_name("lamp-2.zip")) == 0


@pytest.mark.parametrize("where, says", [("nowhere.zip", "no record of a build in nowhere.zip"),
                                         (".", "no record of a build in"), ("game", "no record of a build in the game")])
def test_a_place_that_says_none(game, tmp_path, capsys, monkeypatch, where, says):
    cdir = _made(tmp_path, "lamp", 6000, {"GATE": ""})
    monkeypatch.chdir(tmp_path)
    rc, out, err = _run(capsys, cdir, "--from", where, "--apply")
    assert rc == 2 and says in err and out == "" and "flags" not in _said(cdir)
    assert Path(cdir / "campaign.toml").is_file()
