"""A room of a campaign that is checked, built or deployed by itself is the room that its campaign builds.

It knew nothing of its campaign. A room that names one of the campaign's shared flags did not load; the scenes that have no
flag of their own took the same story flags in every room, so that of two such scenes one never played; and the lines of a
story's room could go to another dialogue block than the one the game has them under. Its place in the campaign gives the
flags now (campaign.MemberOf), and a deploy keeps to the numbers of the copy in the game.

All pure: hand-made campaigns, a made-up game, and stand-ins for what a build takes from the real one."""
from __future__ import annotations

import pytest

from ff9mapkit import build, campaign, deployfield, newgame, provision, rearrange, reverttmpl, stamp
from ff9mapkit.cli import main
from ff9mapkit.editor import jobs

from ._playthrough import Built, stand_in
from .test_deployfield_at_id import _run_revert
from .test_home_hub import KEEPER, MENU, _own_hub, _room, _stories
from .test_hub_room_deploy import HUB, SHARED, _files, _load
from .test_journey_doors import BODY, DOOR, _game
from .test_journeystart import _campaign, _write
from .test_same_rooms import _alone, _journey
from .test_startcard import CARD, HUB_ID, ROWS, _aerie, _with_card

SCENE = '\n[[cutscene]]\nsteps = [{{ say = "This is {}." }}]\n'
SAYS = '\n[[npc]]\nname = "{0}"\nmodel = 220\npos = [300, -400]\ndialogue = "{0} speaks."\n'
LEVER = '\n[[event]]\nzone = [[-100, -200], [100, -200], [100, -300], [-100, -300]]\nset_flag = ["bridge_down", 1]\nonce = true\n'
BRIDGE = [{"name": "bridge_down", "index": 12000}]
ROOMS = {"ONE": SCENE.format("one"), "TWO": SCENE.format("two") + SAYS.format("clown"),
         "GATE": SAYS.format("guard") + DOOR.format(6100, 0) + 'requires_flag = "bridge_down"\n'}
#: what says something of a whole mod folder, not of one room
OF_THE_FOLDER = (".ff9build.json", ".ff9journey", "ModDescription.xml", "DictionaryPatch.txt", "BattlePatch.txt",
                 "JournalPatch.txt")


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    stand_in(monkeypatch)


def _ember(root, rooms=ROOMS, *, base=6100, flags=BRIDGE, card=""):
    cdir = _campaign(root, "ember", base, list(rooms), flags=flags, extra={r: BODY + more for r, more in rooms.items()})
    return _with_card(cdir, card) if card else cdir


def _on_the_block_of(cdir, *rooms, block=8):
    """The rooms' files name the dialogue block of a real place (the Ice Cavern's), as the copy of a real room does."""
    for room in rooms:
        p = cdir / room / f"{room}.field.toml"
        p.write_text(p.read_text(encoding="utf-8").replace("area = 11\n", f"area = 11\ntext_block = {block}\n", 1),
                     encoding="utf-8")
    return cdir


def _member(root, room, folder="ember"):
    return build.FieldProject.load(root / folder / room / f"{room}.field.toml")


def _of_the_rooms(dist) -> dict:
    return {rel: data for rel, data in _files(dist).items() if not rel.startswith(OF_THE_FOLDER) and not rel.endswith(".lock")}


def _lines(dist) -> list:
    return (dist / "DictionaryPatch.txt").read_text(encoding="utf-8").splitlines()


def _is_the_same(root, whole, room, folder="ember", *, block=None):
    """The room's own build, against the build of its campaign: every file, and what registers the room. ``block``: the
    dialogue block that a deploy found for it."""
    dist, proj = root / f"alone_{room}", _member(root, room, folder)
    proj.block = block
    build.build_mod([proj], dist, mod_name="M")
    files = _of_the_rooms(whole)
    assert {rel: data for rel, data in _of_the_rooms(dist).items() if files.get(rel) != data} == {}
    assert set(_lines(dist)) <= set(_lines(whole)) and any(ln.startswith("FieldScene") for ln in _lines(dist))
    return dist


# ---------------------------------------------------------------- the same room
def test_a_room_built_alone_is_the_one_that_its_campaign_builds(tmp_path):
    cdir = _ember(tmp_path)
    campaign.build_campaign(cdir / "campaign.toml", out=tmp_path / "whole")
    for room in ROOMS:
        _is_the_same(tmp_path, tmp_path / "whole", room)


def test_so_is_a_room_of_a_story(tmp_path):
    """The second of two stories: a journey gives it other story flags than its own file says. It files a room's lines
    under the room's id, also where the file names the block of a real place. That holds in its own mod folder only: a
    deploy finds the number there (below)."""
    _aerie(tmp_path)
    _on_the_block_of(_ember(tmp_path, card=CARD.replace("lift_down", "bridge_down")), "GATE")
    path = _own_hub(tmp_path, ROWS.replace("village", "ember"), KEEPER.format("keeper", 0) + MENU)
    whole = _stories(path)[1]
    rows = stamp.members(whole)
    assert rows[0]["flag_lo"] > 8712 and [m["text_block"] for m in rows] == [m["id"] for m in rows]
    for room in ROOMS:
        mine = next(m for m in rows if m["name"] == room)
        assert _member(tmp_path, room).text_block == (8 if room == "GATE" else mine["id"])
        dist = _is_the_same(tmp_path, whole, room, block=mine["text_block"] if room == "GATE" else None)
        assert [stamp.members(dist)[0][k] for k in ("flag_lo", "flag_hi", "text_block")] == \
            [mine[k] for k in ("flag_lo", "flag_hi", "text_block")]


def test_each_of_two_scenes_plays_when_the_rooms_are_deployed_one_by_one(tmp_path):
    """The one that was seen first took the flag of the other."""
    _ember(tmp_path)
    for room in ("ONE", "TWO"):
        build.build_mod([_member(tmp_path, room)], tmp_path / room, mod_name="M")
    g = Built(tmp_path / "ONE", tmp_path / "TWO")
    g.enter(6100, 0).watch().enter(6101, 0).watch()
    assert [says for says, _rows in g.shown] == ["This is one.", "This is two."]
    g.enter(6100, 0).watch().enter(6101, 0).watch()
    assert len(g.shown) == 2                                                 # once each


def test_a_room_of_no_campaign_is_built_as_ever(tmp_path):
    p = _room(tmp_path, SCENE.format("a room"), fid=6500, name="ELSE", folder="ELSE")
    alone = build.FieldProject.load(p)
    given = build.FieldProject.load(p, home=None)                            # nothing is looked up for this one
    assert alone.member is None
    assert (alone.flag_base, alone.flags_per_field, alone.text_block) == (given.flag_base, given.flags_per_field, 6500)


# ---------------------------------------------------------------- the names of the shared flags
def test_the_check_of_one_room_knows_what_the_other_rooms_set(tmp_path, capsys):
    """A door that another room opens. The check refused the name, and with its number it said that nothing sets it."""
    cdir = _ember(tmp_path, {**ROOMS, "ONE": LEVER})
    gate = str(cdir / "GATE" / "GATE.field.toml")
    assert _member(tmp_path, "GATE").raw["gateway"][0]["requires_flag"] == 12000
    assert main(["lint", gate]) == 0
    assert "requires flag" not in capsys.readouterr().out
    (cdir / "ONE" / "ONE.field.toml").write_text('[field]\nid = 6100\nname = "ONE"\narea = 11\n\n' + BODY, encoding="utf-8")
    assert main(["lint", gate]) == 1                                         # nobody sets it now: that is still said
    assert "requires flag 12000, but nothing here sets it" in capsys.readouterr().out


def test_a_flag_of_the_journey_is_set_somewhere_in_it(tmp_path, capsys):
    cdir = _ember(tmp_path, {**ROOMS, "GATE": DOOR.format(6100, 0) + 'requires_flag = "fair_open"\n'})
    _write(tmp_path, '[[journey]]\ncampaigns = ["ember"]\n\n[[flag]]\nname = "fair_open"\nindex = 14000\n')
    assert _member(tmp_path, "GATE").raw["gateway"][0]["requires_flag"] == 14000
    assert main(["lint", str(cdir / "GATE" / "GATE.field.toml")]) == 0
    assert "requires flag" not in capsys.readouterr().out


def test_a_table_of_flags_that_cannot_be_read_is_named(tmp_path):
    p = _ember(tmp_path) / "campaign.toml"
    p.write_text(p.read_text(encoding="utf-8").replace("12000", '"twelve"'), encoding="utf-8")
    with pytest.raises(ValueError, match=r"unknown flag name 'bridge_down'.*shared flags in ember/campaign\.toml: "):
        _member(tmp_path, "GATE")
    assert _member(tmp_path, "ONE").member.unread                            # a room that names no flag still loads


# ---------------------------------------------------------------- deployed alone
def _forks(root):
    """Two forks of one place name its dialogue block, and the campaign writes one file for both."""
    more = {r: BODY + SAYS.format(who) for r, who in (("HALL", "guard"), ("YARD", "guard"), ("WELL", "clown"))}
    cdir = _with_card(_campaign(root, "ember", 6100, list(more), extra=more), CARD.replace("lift_down", "met")
                      .replace('flags = [{ flag = "met", value = 1 }]\n', ""))
    _on_the_block_of(cdir, "HALL", "YARD")
    return _own_hub(root, '[[journey]]\ncampaigns = ["ember"]\n', KEEPER.format("keeper", 400) + MENU)


def _a_game(tmp_path, monkeypatch):
    """A made-up game, for rooms with the scripts that a build writes."""
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    real = build.build_script
    game = _game(tmp_path, monkeypatch)
    monkeypatch.setattr(build, "build_script", real)
    return game


def _install(path, tmp_path, monkeypatch):
    """A journey in a made-up game, in one folder above the shared one."""
    game = _a_game(tmp_path, monkeypatch)
    assert _journey(path) == 0
    _load(game, HUB, SHARED)
    return game


def _record(game, folder) -> dict:
    """The rows of the folder's build record: {room: (first flag, last flag, dialogue block)}."""
    return {m["name"]: (m["flag_lo"], m["flag_hi"], m["text_block"]) for m in stamp.members(game / folder)}


@pytest.fixture
def played(tmp_path, monkeypatch, capsys):
    """Two stories and their hub in the game, and somebody else's room in the shared folder. By its own file, GATE has the
    dialogue block of a real place."""
    _aerie(tmp_path)
    _on_the_block_of(_ember(tmp_path, card=CARD.replace("lift_down", "bridge_down")), "GATE")
    path = _own_hub(tmp_path, ROWS.replace("village", "ember"), KEEPER.format("keeper", 400) + MENU)
    _install(path, tmp_path, monkeypatch)
    _room(tmp_path, "", fid=7000, name="ELSE", folder="ELSE")
    assert _alone(tmp_path, SHARED, 7000, "ELSE", "ELSE")["rc"] == 0
    capsys.readouterr()
    return path


def _insert(root):
    """A room more in the campaign, in front of the others and with a lower id: from now on they have other numbers."""
    p = root / "ember" / "campaign.toml"
    head, sep, rest = p.read_text(encoding="utf-8").partition("[[field]]")
    row = '\nid = 6090\nname = "NEW"\nmode = "editable"\narea = 11\ntoml = "NEW/NEW.field.toml"\nsource = 0\n\n'
    p.write_text(head + sep + row + sep + rest, encoding="utf-8")
    (root / "ember" / "NEW").mkdir()
    (root / "ember" / "NEW" / "NEW.field.toml").write_text('[field]\nid = 6090\nname = "NEW"\narea = 11\n\n' + BODY
                                                          + SCENE.format("new") + SAYS.format("newcomer"), encoding="utf-8")


def _blocks(dist, name) -> str:
    return next(ln for ln in _lines(dist) if ln.startswith("FieldScene") and ln.split()[4] == name).split()[5]


def test_a_deploy_keeps_the_numbers_that_the_game_has(played, capsys):
    """A room was added in front of this one since the last deploy of the whole: the saves, and the other rooms in the
    game, go by the old numbers."""
    root, game = played.parent, played.parent / "game"
    before, files = _record(game, HUB)["TWO"], _of_the_rooms(game / HUB)
    _insert(root)
    now = _member(root, "TWO")
    assert now.flag_base != before[0]
    assert deployfield.plan_field_at_id(root / "ember/TWO/TWO.field.toml", field_id=6101, name="TWO", mod_folder=HUB,
                                        reverts_dir=root / "r", game=game)["rc"] == 0
    assert f"  text block: {before[2]}\n" in capsys.readouterr().out
    assert _alone(root, HUB, 6101, "ember/TWO", "TWO")["rc"] == 0
    out = capsys.readouterr().out
    assert (f"note: TWO keeps the story flags {before[0]}-{before[1]} (now {now.flag_base}-{now.flag_base + 63}), as in the "
            f"game's copy of its campaign.") in out
    assert f"ff9mapkit write-numbers {root / 'ember/campaign.toml'} --from game --apply" in out
    assert f"= MessageFile {before[2]} " in out and "RELAUNCH" not in out    # Reload field shows it
    assert _of_the_rooms(game / HUB) == files                                # the very same room, for nothing else changed
    assert _blocks(game / HUB, "TWO") == str(before[2])


def test_a_room_that_the_game_does_not_have_yet(played, capsys):
    """Its numbers are another room's there until the campaign is deployed again. Its lines must not replace that room's."""
    root, game = played.parent, played.parent / "game"
    taken = _record(game, HUB)["ONE"]
    _insert(root)
    assert _alone(root, HUB, 6090, "ember/NEW", "NEW")["rc"] == 0
    assert ("warning: the game's copy of the campaign does not have NEW yet, and gives ONE the story flags that this room's "
            "scenes use") in capsys.readouterr().out
    assert _blocks(game / HUB, "NEW") == "6090" and _blocks(game / HUB, "ONE") == str(taken[2])


def test_a_story_that_changed_its_place_in_the_file_is_not_deployed_by_the_room(played, capsys):
    """The room would write the player's place where the game's copy keeps the other story's."""
    root = played.parent
    text = played.read_text(encoding="utf-8")
    rows = ROWS.replace("village", "ember")
    swapped = "\n\n".join(reversed(rows.strip().split("\n\n"))) + "\n"
    played.write_text(text.replace(rows, swapped), encoding="utf-8")
    before = _files(root / "game" / HUB)
    assert _alone(root, HUB, 6101, "ember/TWO", "TWO")["rc"] == 2
    err = capsys.readouterr().err
    assert "is from before journeys.toml gave its stories these numbers" in err and "write-numbers" in err
    assert _files(root / "game" / HUB) == before


@pytest.mark.parametrize("fid, name, block, lands", [
    (4003, "TESTROOM", None, 4003),                                          # a copy in a test slot has the slot's own
    (6101, "TWO", 6500, 6500),                                               # --text-block at the room's own id
    (6101, "TWO", None, None),
])
def test_the_dialogue_block_of_a_deploy(played, fid, name, block, lands):
    root, game = played.parent, played.parent / "game"
    there = _record(game, HUB)["TWO"][2]
    assert deployfield.deploy_field_at_id(root / "ember/TWO/TWO.field.toml", field_id=fid, name=name, text_block=block,
                                          mod_folder=HUB, game=game, backups_dir=root / "b", reverts_dir=root / "r")["rc"] == 0
    assert _blocks(game / HUB, name) == str(lands or there)
    assert f"MessageFile {lands or there} " in "".join(ln + " " for ln in _lines(game / HUB))


def test_in_another_folder_the_room_stays_on_its_own_block(played, capsys):
    """The shared folder had the room before there was a journey. With the number that the journey gives it, a change there
    showed no lines until the game was started again."""
    root, game = played.parent, played.parent / "game"
    capsys.readouterr()
    for _again in range(2):
        assert _alone(root, SHARED, 6102, "ember/GATE", "GATE")["rc"] == 0
        assert _blocks(game / SHARED, "GATE") == "8" and _blocks(game / HUB, "GATE") == "6102"
        assert "MessageFile 8 " not in capsys.readouterr().out               # the game has block 8 in its own list


def test_a_room_that_goes_back_to_its_block_needs_a_restart(played, capsys):
    """The block is in the folder's list all along, but the game has the room under the other number."""
    root = played.parent
    capsys.readouterr()
    for block, says in ((6500, "+ MessageFile 6500 "), (None, "+ MessageFile 6101 "), (None, "= MessageFile 6101 ")):
        assert deployfield.deploy_field_at_id(root / "ember/TWO/TWO.field.toml", field_id=6101, name="TWO", mod_folder=HUB,
                                              text_block=block, game=root / "game", backups_dir=root / "b",
                                              reverts_dir=root / "r")["rc"] == 0
        out = capsys.readouterr().out
        assert says in out and ("RELAUNCH to register" in out) is says.startswith("+")


@pytest.mark.parametrize("room, lands", [("YARD", 6101), ("HALL", 1322)])
def test_a_room_that_shares_its_dialogue_block_takes_one_of_its_own_when_it_is_alone(tmp_path, monkeypatch, room, lands):
    """Its file would replace the lines of the other room in the game. Both are under the first one's id: that one gets a
    number that no room can have for its id."""
    game = _install(_forks(tmp_path), tmp_path, monkeypatch)
    rooms = {"HALL": 6100, "YARD": 6101, "WELL": 6102}
    before, files = {r: _blocks(game / HUB, r) for r in rooms}, _of_the_rooms(game / HUB)
    assert before == {"HALL": "6100", "YARD": "6100", "WELL": "6102"}
    assert not build.is_real_text_block(1322) and 1322 < 4000                             # below every custom room's
    p = tmp_path / f"ember/{room}/{room}.field.toml"
    p.write_text(p.read_text(encoding="utf-8").replace("guard speaks.", "guard sings."), encoding="utf-8")
    for r, to in ((room, str(lands)), ("WELL", before["WELL"]), (room, str(lands))):      # again: the same one
        assert _alone(tmp_path, HUB, rooms[r], f"ember/{r}", r)["rc"] == 0
        assert _blocks(game / HUB, r) == to
    now = _of_the_rooms(game / HUB)
    assert {rel for rel in now.keys() | files.keys() if now.get(rel) != files.get(rel) and f"EVT_{room}" not in rel} == \
        {rel for rel in now if rel.endswith(f"/{lands}.mes")} != set()


def test_a_block_that_the_author_writes_into_the_file_counts(tmp_path, monkeypatch):
    """The game's copy of a campaign that is in no journey has the number of the file as it was then."""
    cdir, game = _ember(tmp_path), _a_game(tmp_path, monkeypatch)
    campaign.build_campaign(cdir / "campaign.toml", out=game / SHARED)
    p = cdir / "TWO" / "TWO.field.toml"
    p.write_text(p.read_text(encoding="utf-8").replace("area = 11\n", "area = 11\ntext_block = 6600\n", 1), encoding="utf-8")
    assert _alone(tmp_path, SHARED, 6101, "ember/TWO", "TWO")["rc"] == 0
    assert _blocks(game / SHARED, "TWO") == "6600"


def test_a_first_room_that_new_game_leads_into_is_still_a_picked_story(tmp_path, monkeypatch, capsys):
    """``deploy-journey --newgame entry``: the room counts its story as picked, so the hub has a *Continue* for it. The same
    room deployed again by itself did not, and nothing led home from there."""
    _aerie(tmp_path)
    path = _own_hub(tmp_path, '[[journey]]\ncampaigns = ["aerie"]\n', KEEPER.format("keeper", 400) + MENU)
    led = {}
    monkeypatch.setattr(newgame, "live_entry", lambda g: led.get("to"))
    game = _install(path, tmp_path, monkeypatch)
    plain = _of_the_rooms(game / HUB)
    led["to"] = ("FF9CustomMap-home", 6000)
    assert _alone(tmp_path, HUB, 6000, "aerie/LIFT", "LIFT")["rc"] == 0
    changed = [rel for rel, data in _of_the_rooms(game / HUB).items() if plain.get(rel) != data]
    assert changed and all("EVT_LIFT.eb" in rel for rel in changed)
    g = Built(game / HUB).enter(6000, 0)
    assert g.enter(HUB_ID, 0).talk("Highgale Heights", "Continue").at == 6000
    for to in (("FF9CustomMap-home", HUB_ID), None):                         # New Game leads to the hub, or to neither
        led["to"] = to
        assert _alone(tmp_path, HUB, 6000, "aerie/LIFT", "LIFT")["rc"] == 0
        assert _of_the_rooms(game / HUB) == plain


# ---------------------------------------------------------------- the folder it goes into
@pytest.mark.parametrize("order, room, fid, name, lands", [
    ((HUB, SHARED), "ember/TWO", 6101, "TWO", HUB),                          # its journey's folder stands above
    ((HUB,), "ember/TWO", 6101, "TWO", HUB),                                 # the shared one is not in the game's list
    ((SHARED, HUB), "ember/TWO", 6101, "TWO", SHARED),                       # it shows from there
    ((HUB, SHARED), "ember/TWO", 4003, "TESTROOM", SHARED),                  # a test slot
    ((HUB, SHARED), "ELSE", 7000, "ELSE", SHARED),                           # a room of no journey
    ((HUB, SHARED), "HOME", HUB_ID, "HOME", HUB),                            # the hub's own room
])
def test_a_deploy_without_a_folder_goes_where_the_game_shows_the_room(played, capsys, order, room, fid, name, lands):
    """It went into the shared folder, below the journey's, and the change did not show."""
    root, game = played.parent, played.parent / "game"
    _load(game, *order)
    before = {f: _files(game / f) for f in (HUB, SHARED)}
    toml = root / room / f"{room.split('/')[-1]}.field.toml"
    note = f"note: the game shows {name} from '{HUB}', so that is where this goes. In '{SHARED}' it would not show."
    kw = {"field_id": fid, "name": name, "mod_folder": None, "game": game, "reverts_dir": root / "r"}
    plan = deployfield.plan_field_at_id(toml, **kw)
    out = capsys.readouterr().out
    assert (plan["rc"], plan["mod_folder"]) == (0, lands) and f"in the SHARED mod folder '{lands}'" in out
    assert (note in out) is (lands == HUB) and "would not show:" not in out
    report = deployfield.deploy_field_at_id(toml, backups_dir=root / "b", **kw)
    out = capsys.readouterr().out
    assert (report["rc"], report["mod_folder"]) == (0, lands)
    assert (note in out) is (lands == HUB) and "does not show" not in out and "COLLISION" not in out
    assert _blocks(game / lands, name)
    other = SHARED if lands == HUB else HUB
    assert _files(game / other) == before[other]


def test_a_room_that_was_renamed_since_the_whole_was_deployed(played, monkeypatch, capsys):
    """It is the same room: it goes where the game has it, keeps its numbers there, and its undo brings the old name back."""
    root, game = played.parent, played.parent / "game"
    record, before, lines = _record(game, HUB)["TWO"], _of_the_rooms(game / HUB), sorted(_lines(game / HUB))
    shared = _files(game / SHARED)
    _insert(root)                                                            # ...which moved its numbers in the files
    rearrange.rename_room(root / "ember/campaign.toml", "TWO", "DUO").apply()
    toml = root / "ember/DUO/DUO.field.toml"
    kw = {"field_id": 6101, "name": "DUO", "mod_folder": None, "game": game, "reverts_dir": root / "r"}
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    assert jobs.room_shown_from(SHARED, 6101, "DUO", path=toml, repo=root) == HUB       # the Build tab's own-id route
    assert jobs.room_shown_from(SHARED, 6101, "DUO", repo=root) == ""
    plan = deployfield.plan_field_at_id(toml, **kw)
    out = capsys.readouterr().out
    assert (plan["rc"], plan["mod_folder"]) == (0, HUB) and f"note: the game shows DUO from '{HUB}'" in out
    assert f"  text block: {record[2]}\n" in out
    assert deployfield.deploy_field_at_id(toml, backups_dir=root / "b", **kw)["mod_folder"] == HUB
    out = capsys.readouterr().out
    assert f"note: {HUB} had this room as TWO. Restart the game to see DUO: until then it looks for the room under the old name." in out
    assert f"note: DUO keeps the story flags {record[0]}-{record[1]} (now " in out and "another room" not in out
    assert "COLLISION" not in out and "does not show" not in out
    assert _blocks(game / HUB, "DUO") == str(record[2]) and _files(game / SHARED) == shared
    assert not [ln for ln in _lines(game / HUB) if ln.split()[4:5] == ["TWO"]]
    out = _undo(root / "r" / "revert_deploy_6101.py")
    assert _of_the_rooms(game / HUB) == before and sorted(_lines(game / HUB)) == lines and "!!" not in out


def test_the_copy_under_the_old_name_stays_in_the_other_folder(played, capsys):
    """Its undo was taken for the undo of another room in this slot, and ran."""
    root, game = played.parent, played.parent / "game"
    assert _alone(root, SHARED, 6101, "ember/TWO", "TWO")["rc"] == 0
    shared = _of_the_rooms(game / SHARED)
    rearrange.rename_room(root / "ember/campaign.toml", "TWO", "DUO").apply()
    capsys.readouterr()
    assert _alone(root, HUB, 6101, "ember/DUO", "DUO")["rc"] == 0
    assert f"note: DUO is in the mod folder {SHARED} too. That copy stays, and its undo is kept as " in capsys.readouterr().out
    assert _of_the_rooms(game / SHARED) == shared and _blocks(game / SHARED, "TWO")


def test_the_command_takes_a_folder_that_somebody_named(played, monkeypatch, capsys):
    """...and only without one it looks where the room is."""
    root, game = played.parent, played.parent / "game"
    monkeypatch.chdir(root)                                                  # no checkout's .ff9deploy.toml
    monkeypatch.setattr(provision, "deploy_dirs", lambda: (root / "b", root / "r", None))
    argv = ["deploy", str(root / "ember/TWO/TWO.field.toml"), "--id", "6101", "--name", "TWO", "--game", str(game)]

    def folder(*more):
        assert main([*argv, *more]) == 0
        return capsys.readouterr().out.split("in the SHARED mod folder '")[1].split("'")[0]

    assert folder() == HUB
    assert folder("--mod-folder", SHARED) == SHARED
    monkeypatch.setenv("FF9_MOD_FOLDER", "FF9CustomMap-mine")
    assert folder() == "FF9CustomMap-mine"
    monkeypatch.delenv("FF9_MOD_FOLDER")
    (root / ".ff9deploy.toml").write_text('mod_folder = "FF9CustomMap-pinned"\n', encoding="utf-8")
    assert folder() == "FF9CustomMap-pinned"


# ---------------------------------------------------------------- its undo
def _changed(root):
    """TWO says something else now."""
    p = root / "ember/TWO/TWO.field.toml"
    p.write_text(p.read_text(encoding="utf-8").replace("clown speaks.", "clown sings."), encoding="utf-8")


def _undo(script) -> str:
    r = _run_revert(script)
    assert r.returncode == 0, r.stderr
    return r.stdout


def _says(game, folder) -> str:
    """The lines of the room in this folder."""
    block = _blocks(game / folder, "TWO")
    return next((game / folder).rglob(f"us/field/{block}.mes")).read_text(encoding="utf-8")


def test_the_undo_gives_back_the_room_that_the_folder_had(played):
    """It took the room out, script and picture, and left its line in the folder's list: every door to it led to a black
    screen until the whole journey was deployed again."""
    root, game = played.parent, played.parent / "game"
    before, lines = _of_the_rooms(game / HUB), sorted(_lines(game / HUB))
    _changed(root)
    for _again in range(2):                                                  # the second deploy runs the first one's undo
        assert _alone(root, HUB, 6101, "ember/TWO", "TWO")["rc"] == 0
        now = _of_the_rooms(game / HUB)
        assert now.keys() == before.keys() and any(".mes" in rel for rel in now if now[rel] != before[rel])
    out = _undo(root / "r" / "revert_deploy_6101.py")
    assert _of_the_rooms(game / HUB) == before and sorted(_lines(game / HUB)) == lines
    assert f"field 6101 is back as {HUB} had it before." in out and "!!" not in out


def test_the_undo_of_a_room_that_the_folder_did_not_have_takes_it_out(played):
    root, game = played.parent, played.parent / "game"
    before, lines = _of_the_rooms(game / SHARED), sorted(_lines(game / SHARED))
    assert _alone(root, SHARED, 6101, "ember/TWO", "TWO")["rc"] == 0
    assert "TWO removed." in _undo(root / "r" / "revert_deploy_6101.py")
    assert _of_the_rooms(game / SHARED) == before and sorted(_lines(game / SHARED)) == lines


def test_the_shops_of_the_other_rooms_stay_open(played, capsys):
    """A folder has one table of shops for all its rooms. The room's own table took its place, and the others were empty."""
    root, game = played.parent, played.parent / "game"
    table, before = game / HUB / "StreamingAssets/Data/Items/ShopItems.csv", {}

    def shops():
        return [ln.split(";")[1:3] for ln in table.read_text(encoding="utf-8").splitlines() if not ln.startswith("#")]

    for room, shop, sells in (("ONE", 40, 236), ("TWO", 41, 237)):
        p = root / "ember" / room / f"{room}.field.toml"
        p.write_text(p.read_text(encoding="utf-8") + f"\n[[shop]]\nid = {shop}\nsells = [{sells}]\n", encoding="utf-8")
        before[room] = table.read_bytes() if table.exists() else None
        assert _alone(root, HUB, 6100 + (shop - 40), f"ember/{room}", room)["rc"] == 0
    assert "ShopItems.csv (data delta, beside the rows that the folder has)" in capsys.readouterr().out
    assert before["ONE"] is None and shops() == [["40", "236"], ["41", "237"]]
    _undo(root / "r" / "revert_deploy_6101.py")
    assert table.read_bytes() == before["TWO"] and shops() == [["40", "236"]]


def test_an_undo_older_than_the_folder_changes_nothing(played):
    """The whole journey was deployed since. The backups are from before that."""
    root, game = played.parent, played.parent / "game"
    record = stamp.read(game / HUB)
    stamp.write(game / HUB, {**record, "built_utc": "2026-01-01T00:00:00+00:00"})       # not in the same second
    _changed(root)
    assert _alone(root, HUB, 6101, "ember/TWO", "TWO")["rc"] == 0
    assert _journey(played) == 0
    before = _files(game / HUB)
    out = _undo(root / "r" / "revert_deploy_6101.py")
    assert out.startswith(f"nothing to undo: {HUB} was deployed as a whole after this deploy of TWO")
    assert _files(game / HUB).items() >= before.items() and "clown sings." in _says(game, HUB)


def test_a_room_that_an_older_undo_had_taken_out_is_named(played):
    """Its line was left in the list, so the folder is no better after this undo than before: that is said."""
    root, game = played.parent, played.parent / "game"
    for p in (game / HUB).rglob("EVT_TWO.eb.bytes"):
        p.unlink()
    assert _alone(root, HUB, 6101, "ember/TWO", "TWO")["rc"] == 0
    assert (f"!! TWO is registered in {HUB}, but its script is not there: deploy its campaign or journey again"
            in _undo(root / "r" / "revert_deploy_6101.py"))


def test_the_copy_in_another_folder_stays_with_its_own_undo(played, capsys):
    """The undo of the one ran before the other was deployed, and the shared folder lost the room for good."""
    root, game = played.parent, played.parent / "game"
    assert _alone(root, SHARED, 6101, "ember/TWO", "TWO")["rc"] == 0
    shared, hub = _of_the_rooms(game / SHARED), _of_the_rooms(game / HUB)
    capsys.readouterr()
    _changed(root)
    assert _alone(root, HUB, 6101, "ember/TWO", "TWO")["rc"] == 0
    assert f"note: TWO is in the mod folder {SHARED} too. That copy stays, and its undo is kept as " in capsys.readouterr().out
    assert _of_the_rooms(game / SHARED) == shared and _of_the_rooms(game / HUB) != hub
    script = {f: reverttmpl.undo_in(root / "r", 6101, game / f) for f in (HUB, SHARED, "FF9CustomMap-mine")}
    assert script[HUB] == root / "r" / "revert_deploy_6101.py" and script[SHARED] not in (None, script[HUB])
    assert script["FF9CustomMap-mine"] is None
    for folder in (HUB, SHARED):                                             # the app lists each folder with its own
        row = next(r for r in jobs.scan_deployed_reverts(game / folder / "DictionaryPatch.txt", root / "r")
                   if (r["kind"], r["id"]) == ("field", "6101"))
        assert row["script"] == str(script[folder])
    _undo(script[HUB])
    assert _of_the_rooms(game / HUB) == hub and _of_the_rooms(game / SHARED) == shared
    assert _alone(root, SHARED, 6101, "ember/TWO", "TWO")["rc"] == 0         # its own undo runs first, and waits no longer
    assert reverttmpl.undo_in(root / "r", 6101, game / SHARED) == root / "r" / "revert_deploy_6101.py"
    assert "clown sings." in _says(game, SHARED)


def test_a_test_slot_is_in_one_folder(played, capsys):
    """Its copy goes along to the next folder: there is only one way into the slot."""
    root, game = played.parent, played.parent / "game"
    for folder, other in ((SHARED, HUB), (HUB, SHARED)):
        assert deployfield.deploy_field_at_id(root / "ember/TWO/TWO.field.toml", field_id=4003, mod_folder=folder, game=game,
                                              backups_dir=root / "b", reverts_dir=root / "r")["rc"] == 0
        assert _blocks(game / folder, "TESTROOM") == "4003"
        assert not any(" TESTROOM " in ln for ln in _lines(game / other))
        assert "That copy stays" not in capsys.readouterr().out
