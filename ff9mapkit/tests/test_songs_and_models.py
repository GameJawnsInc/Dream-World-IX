"""The songs and models that rooms bring (sound.room_song, sound.share_lists, campaignassets.py), all the way into a game.

Every campaign used to count its songs from 1000 up. In one mod folder the rooms of one story then played those of another,
in folders of their own only the topmost folder's list of songs was read, and each build left the songs of the last one.

``heard`` stands in for the engine, by its own code (Memoria v2026.11.09): AssetManager.LoadString takes the list of the
highest mod folder that has one, SoundMetaData.IndexingSoundData adds each number to a dictionary (one number twice is an
exception), and SoundLoaderResources looks for the audio in every folder and leaves a copy in its own format beside it, which
it takes first from then on. The songs are text files that say whose they are."""
from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

import pytest

from ff9mapkit import build, campaign, campaignassets, cli, deploy, deployfield, journey, pack, sound, stamp
from ff9mapkit.campaignassets import Model, clashes
from ff9mapkit.config import ModLayout
from ff9mapkit.deploystack import model_ids_at, parse_folder_names
from ff9mapkit.soundcat import scan_field_sounds

from ._playthrough import stand_in
from .test_home_hub import KEEPER, MENU, _camera, _own_hub
from .test_hub_room_deploy import SHARED, _load
from .test_journey_doors import BODY, _game
from .test_journeystart import _campaign
from .test_same_rooms import _said

BUILD_SCRIPT = build.build_script                                             # _game puts an empty one in its place
STOCK = [{"id": 0, "resource_id": "Sounds01/BGM_/music006", "type": "Music"},
         {"id": 9, "resource_id": "Sounds01/BGM_/music013", "type": "Music"}]
SONG = '\n[music]\nfile = "theme.ogg"\n'
BOAT = '\n[[mint]]\nid = {}\nname = "GEO_ACC_F0_{}"\nfbx = "boat.fbx"\n'
ROWS = '[[journey]]\ncampaigns = ["lamp"]\n\n[[journey]]\ncampaigns = ["rain"]\n'
LAMP, RAIN = "FF9CustomMap-lamp", "FF9CustomMap-rain"


def _copy(src, dest, **_kw):
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    stand_in(monkeypatch)
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    monkeypatch.setattr(sound, "read_manifest", lambda *a, **k: [dict(r) for r in STOCK])
    monkeypatch.setattr(sound, "encode_ogg", _copy)
    monkeypatch.setattr(sound, "ini_volume", lambda *a, **k: 10)


def _story(root, folder, first, *, extra=(SONG, SONG)):
    """A campaign of two rooms, each with a song of its own that says which room it belongs to."""
    names = [f"{folder.upper()}_{k}" for k in range(len(extra))]
    cdir = _campaign(root, folder, first, names, extra={n: BODY + more for n, more in zip(names, extra)})
    for n in names:
        (cdir / n / "theme.ogg").write_text(f"the song of {n}", encoding="utf-8")
        (cdir / n / "boat.fbx").write_text(f"; the boat of {folder}, painted with boat.png", encoding="utf-8")
        (cdir / n / "boat.png").write_bytes(b"PNG")
    return cdir


def _build(cdir):
    return campaign.build_campaign(cdir / "campaign.toml")


def _added(mod) -> dict:
    """{number: what its audio says} of the songs that a mod's list adds."""
    return {e["id"]: (mod / sound.override_rel_path(e["resource_id"])).read_text(encoding="utf-8") for e in sound.songs_at(mod)}


def _oggs(mod) -> list:
    return sorted(p.name for p in mod.rglob("*.ogg"))


def _edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")


def heard(game, room) -> "str | None":
    """What the player hears in a room: see above. None = silence."""
    mods = [game / f for f in parse_folder_names((game / "Memoria.ini").read_text(encoding="utf-8"))]
    script = next(p for m in mods if (p := ModLayout(m).eb_path("us", f"EVT_{room}.eb.bytes")).is_file())
    number = {n for kind, n in scan_field_sounds(script.read_bytes()) if kind == "music"}
    text = next((p.read_text(encoding="utf-8") for m in mods if (p := sound.manifest_override_path(m)).is_file()),
                sound.serialize_manifest(STOCK))
    index = {}
    for e in json.loads(text)["data"]:
        assert int(e["soundIndex"]) not in index, "one number twice: the engine stops reading its sounds"
        index[int(e["soundIndex"])] = e["name"]
    assert {0, 9} <= set(index), "the list takes the place of the game's own, so it has to have those too"
    assert len(number) == 1
    name = index.get(*number)
    oggs = [m / sound.override_rel_path(name) for m in mods if name]
    if made := next((p for ogg in oggs if (p := ogg.with_name(ogg.stem + ".akb.bytes")).is_file()), None):
        return made.read_text(encoding="utf-8")            # PriorityToOGG = 0, as Memoria comes: its own copy goes first
    ogg = next((p for p in oggs if p.is_file()), None)
    return ogg.with_name(ogg.stem + ".akb.bytes").write_text(said := ogg.read_text(encoding="utf-8"),
                                                             encoding="utf-8") and said if ogg else None


# ---------------------------------------------------------------- the number of a song
def test_a_song_has_the_number_of_its_room():
    assert [sound.room_song(n)["id"] for n in (4100, 6000, 32767)] == [4100, 6000, 32767]
    real = [sound.room_song(n)["id"] for n in (50, 1000, 3100)]              # a fork in place of its original
    assert real == [10050, 11000, 13100]                                    # ... not among the game's songs (to 136)
    assert [sound.room_of(sound.room_song(n)) for n in (50, 4100)] == [50, 4100]
    assert sound.room_of({"resource_id": "Sounds01/BGM_/custom1000"}) is None
    assert sound.room_of({"resource_id": "Sounds01/BGM_/fieldwork"}) is None


def test_a_campaign_keeps_its_songs_and_no_more(tmp_path):
    """Each build gave its songs new numbers and kept those of the last one: two songs were six after the third."""
    cdir = _story(tmp_path, "lamp", 6000)
    for _again in range(3):
        _build(cdir)
        assert _added(cdir / "dist") == {6000: "the song of LAMP_0", 6001: "the song of LAMP_1"}
        assert _oggs(cdir / "dist") == ["field6000.ogg", "field6001.ogg"]
    (cdir / "LAMP_0" / "theme.ogg").write_text("another take", encoding="utf-8")
    _build(cdir)
    assert _added(cdir / "dist")[6000] == "another take"


def test_a_song_goes_with_its_room(tmp_path):
    cdir = _story(tmp_path, "lamp", 6000)
    _build(cdir)
    _edit(cdir / "LAMP_1/LAMP_1.field.toml", SONG, "")
    _build(cdir)
    assert _added(cdir / "dist") == {6000: "the song of LAMP_0"} and _oggs(cdir / "dist") == ["field6000.ogg"]
    _edit(cdir / "LAMP_0/LAMP_0.field.toml", SONG, "")
    _build(cdir)                                         # a list without a song of its own would hide those of other mods
    assert not sound.manifest_override_path(cdir / "dist").exists() and _oggs(cdir / "dist") == []


def test_what_older_builds_left_is_taken_out(tmp_path):
    """...but a song that somebody added by hand, and that a room plays, stays."""
    cdir = _story(tmp_path, "lamp", 6000, extra=(SONG, "\n[music]\nsong = 1500\n"))
    _build(cdir)
    (tmp_path / "old.ogg").write_text("old", encoding="utf-8")
    for n in (1000, 1001, 1500):
        sound.mint_song(tmp_path / "old.ogg", cdir / "dist", new_id=n, set_priority=False)
    said = _build(cdir)["warnings"]
    assert sorted(_added(cdir / "dist")) == [1500, 6000]
    assert [w for w in said if "took out songs 1000, 1001, which nothing in this mod plays: earlier builds left them" in w]
    assert not [w for w in _build(cdir)["warnings"] if "took out" in w]
    assert stamp.verify(cdir / "dist").clean


# ---------------------------------------------------------------- two campaigns in one mod folder
def test_in_one_folder_each_room_has_its_own(tmp_path):
    dists = [_build(_story(tmp_path, n, first))["out"] for n, first in (("lamp", 6000), ("rain", 6100))]
    journey.merge_dists(dists, out=tmp_path / "both", folder_name="both")
    assert _added(tmp_path / "both") == {6000: "the song of LAMP_0", 6001: "the song of LAMP_1",
                                         6100: "the song of RAIN_0", 6101: "the song of RAIN_1"}
    assert [e["id"] for e in sound.parse_manifest(sound.manifest_override_path(tmp_path / "both").read_text())][:2] == [0, 9]


def _by_hand(mod, n, said, resource=None, kind="music"):
    """What `audio-import --new-song --id N` puts into a mod folder."""
    src = mod.parent / f"{mod.name}{n}.wav"
    src.parent.mkdir(parents=True, exist_ok=True)
    src.write_text(said, encoding="utf-8")
    sound.mint_song(src, mod, kind=kind, new_id=n, resource_id=resource, set_priority=False)


@pytest.mark.parametrize("theirs, says", [
    ("Sounds01/BGM_/other", "a and b both have a song with the number 1500, and they are two songs"),
    (None, "a and b both ship StreamingAssets/Assets/Resources/Sounds/Sounds01/BGM_/custom1500.ogg, and the two differ"),
])
def test_two_songs_on_one_number_do_not_go_into_one_folder(tmp_path, theirs, says):
    _by_hand(tmp_path / "a", 1500, "one")
    _by_hand(tmp_path / "b", 1500, "two", theirs)
    with pytest.raises(journey.JourneyError, match=says):
        journey.merge_dists([tmp_path / "a", tmp_path / "b"], out=tmp_path / "both", folder_name="both")


def test_sounds_are_joined_as_songs_are(tmp_path):
    _by_hand(tmp_path / "a", 100000, "a bell", kind="sfx")
    _by_hand(tmp_path / "b", 100001, "a gong", kind="sfx")
    journey.merge_dists([tmp_path / "a", tmp_path / "b"], out=tmp_path / "both", folder_name="both")
    assert [e["id"] for e in sound.songs_at(tmp_path / "both", "sfx")] == [100000, 100001]


# ---------------------------------------------------------------- the whole way into the game
@pytest.fixture
def stories(tmp_path, monkeypatch):
    """Two stories with a song for each room, their hub with one of its own, and a game."""
    _story(tmp_path, "lamp", 6000)
    _story(tmp_path, "rain", 6100)
    _camera(tmp_path)
    path = _own_hub(tmp_path, ROWS, KEEPER.format("keeper", 400) + MENU + SONG)
    (tmp_path / "HOME" / "theme.ogg").write_text("the song of HOME", encoding="utf-8")
    _load(_game(tmp_path, monkeypatch), SHARED, "MoguriMain")
    monkeypatch.setattr(build, "build_script", BUILD_SCRIPT)
    stand_in(monkeypatch)
    return path


ROOMS = ("LAMP_0", "LAMP_1", "RAIN_0", "RAIN_1")


def _journey(path, single, n=0):
    root = path.parent
    return deploy.deploy_journey(path, game=root / "game", apply=True, single_folder=single, backups_dir=root / f"b{n}",
                                 reverts_dir=root / f"r{n}")["rc"]


def _install(cdir, n=0, **kw):
    root = cdir.parent
    return deploy.deploy_campaign(cdir / "campaign.toml", game=root / "game", apply=True, no_warp=True,
                                  backups_dir=root / f"b{n}", reverts_dir=root / f"r{n}", **kw)["rc"]


@pytest.mark.parametrize("single", ["", None])
def test_every_room_of_a_journey_plays_its_own_song(stories, capsys, single):
    game = stories.parent / "game"
    for n in range(2):
        assert _journey(stories, single, n) == 0
        assert {r: heard(game, r) for r in (*ROOMS, "HOME")} == {r: f"the song of {r}" for r in (*ROOMS, "HOME")}
    said = _said(capsys)
    assert "is two songs" not in said and "would be silent" not in said and "COLLISION" not in said


def test_a_campaign_deployed_beside_another_one(stories, capsys):
    """Two deploys that know nothing of each other. The game reads only the list of the folder that stands higher."""
    root = stories.parent
    game = root / "game"
    stories.unlink()                                                          # no journey: two campaigns
    assert _install(root / "lamp") == 0 and _install(root / "rain", 1) == 0
    assert {r: heard(game, r) for r in ROOMS} == {r: f"the song of {r}" for r in ROOMS}
    assert "songs 6000, 6001 -> the list of" in _said(capsys)
    for f in (LAMP, RAIN):                                                    # the kit's own change is none to warn of
        assert stamp.verify(game / f).clean
    _load(game, *(f for f in (RAIN, LAMP) if (game / f).is_dir()))            # the other one on top
    assert {r: heard(game, r) for r in ROOMS} == {r: f"the song of {r}" for r in ROOMS}
    shutil.rmtree(game / RAIN)                                                # ... and one that is gone
    _load(game, LAMP)
    assert [heard(game, r) for r in ROOMS[:2]] == ["the song of LAMP_0", "the song of LAMP_1"]


def test_a_mod_of_somebody_else_that_stands_higher(stories, capsys):
    """Its list is the one that the game reads, so the songs have to be in there. Below, it is left alone."""
    root, theirs = stories.parent, sound.manifest_override_path(stories.parent / "game" / "TheirMusic")
    theirs.parent.mkdir(parents=True)
    theirs.write_text(sound.serialize_manifest([*STOCK, {"id": 200, "resource_id": "theirs", "type": "Music"}]), encoding="utf-8")
    before = theirs.read_bytes()
    _load(root / "game", LAMP, "TheirMusic")
    assert _install(root / "lamp") == 0 and theirs.read_bytes() == before
    _load(root / "game", "TheirMusic", LAMP)
    assert heard(root / "game", "LAMP_0") is None
    capsys.readouterr()
    assert _install(root / "lamp", 1) == 0
    assert heard(root / "game", "LAMP_0") == "the song of LAMP_0"
    assert "songs 6000, 6001 -> the list of 'TheirMusic', which is the one that the game reads" in _said(capsys)
    assert 200 in {e["id"] for e in sound.parse_manifest(theirs.read_text(encoding="utf-8"))}
    assert [p.read_bytes() for p in (root / "b1").glob("TheirMusic.MusicMetaData.txt.*")] == [before]


def test_songs_that_still_have_one_number_are_named(tmp_path, capsys):
    """What two campaigns look like that an older kit built, before either is deployed again."""
    said = []
    _by_hand(tmp_path / "A", 1000, "one")
    _by_hand(tmp_path / "B", 1000, "two")
    _by_hand(tmp_path / "C", 1000, "three", "Sounds01/BGM_/other")
    sound.share_lists(tmp_path, ["A", "B", "C"], out=said.append)
    assert any("Song 1000 is in 'A' and in 'B', and the two are not the same audio" in w for w in said)
    assert any("Song 1000 is two songs: one in 'A' and another in 'C'" in w for w in said)
    _by_hand(tmp_path / "D", 1000, "one")
    said.clear()
    assert sound.share_lists(tmp_path, ["A", "D"], out=said.append) == [] and said == []


def test_a_song_whose_audio_is_gone_does_not_travel(tmp_path):
    _by_hand(tmp_path / "A", 1000, "one")
    _by_hand(tmp_path / "B", 1001, "two")
    (tmp_path / "B" / sound.override_rel_path("Sounds01/BGM_/custom1001")).unlink()
    assert sound.share_lists(tmp_path, ["A", "B"], out=lambda _s: None) == ["B"]
    assert [e["id"] for e in sound.songs_at(tmp_path / "A")] == [1000]


# ---------------------------------------------------------------- a room deployed by itself
def _alone(root, folder, room, fid, n=0, name=None):
    return deployfield.deploy_field_at_id(root / folder / room / f"{room}.field.toml", field_id=fid, name=name or room,
                                          mod_folder=SHARED, game=root / "game", backups_dir=root / f"b{n}",
                                          reverts_dir=root / "r")


def test_two_rooms_in_one_shared_folder(stories, capsys):
    """Each deploy builds into an empty folder, where the first free number was always 1000: the second room's song took the
    place of the first one's, and both rooms played it."""
    root = stories.parent
    stories.unlink()
    game = root / "game"
    assert _alone(root, "lamp", "LAMP_0", 6000)["rc"] == 0 and "+ [music] song 6000 -> RELAUNCH" in _said(capsys)
    rep = _alone(root, "rain", "RAIN_0", 6100)
    assert [heard(game, r) for r in ("LAMP_0", "RAIN_0")] == ["the song of LAMP_0", "the song of RAIN_0"]
    (root / "lamp/LAMP_0/theme.ogg").write_text("another take", encoding="utf-8")
    capsys.readouterr()
    assert _alone(root, "lamp", "LAMP_0", 6000, 1)["rc"] == 0 and "= [music] song 6000 (RELAUNCH to hear" in _said(capsys)
    assert [heard(game, r) for r in ("LAMP_0", "RAIN_0")] == ["another take", "the song of RAIN_0"]
    assert rep["revert"] is not None


def test_a_room_alone_below_a_mod_with_songs(stories):
    root = stories.parent
    stories.unlink()
    _by_hand(root / "game" / "FF9CustomMap-top", 1000, "top")
    _load(root / "game", "FF9CustomMap-top", SHARED)
    assert _alone(root, "lamp", "LAMP_0", 6000)["rc"] == 0
    assert heard(root / "game", "LAMP_0") == "the song of LAMP_0"


def test_a_new_take_is_heard_wherever_the_old_one_was(stories):
    """The game goes on playing its own copy of the first take, also one in a folder below the one that has the new take."""
    root = stories.parent
    stories.unlink()
    game = root / "game"
    assert _alone(root, "lamp", "LAMP_0", 6000)["rc"] == 0 and heard(game, "LAMP_0") == "the song of LAMP_0"
    (root / "lamp/LAMP_0/theme.ogg").write_text("another take", encoding="utf-8")
    assert _install(root / "lamp") == 0
    assert heard(game, "LAMP_0") == "another take"


def test_a_number_that_somebody_took_by_hand_stops_it_before_it_begins(stories, capsys):
    root = stories.parent
    stories.unlink()
    _by_hand(root / "game" / SHARED, 6000, "mine")
    before = {p: p.read_bytes() for p in (root / "game").rglob("*") if p.is_file()}
    assert _alone(root, "lamp", "LAMP_0", 6000)["rc"] == 2
    assert "has another song under that number (Sounds01/BGM_/custom6000)" in _said(capsys)
    assert {p: p.read_bytes() for p in (root / "game").rglob("*") if p.is_file()} == before


def test_a_room_that_asks_for_a_song_nobody_has(stories, capsys):
    root = stories.parent
    stories.unlink()
    _edit(root / "lamp/LAMP_0/LAMP_0.field.toml", SONG, "\n[music]\nsong = 1500\n")
    assert _alone(root, "lamp", "LAMP_0", 6000)["rc"] == 0
    assert "LAMP_0 plays song 1500, which no mod in the game's list has: it would be silent there." in _said(capsys)
    _by_hand(root / "game" / SHARED, 1500, "mine")
    assert _alone(root, "lamp", "LAMP_0", 6000, 1)["rc"] == 0 and "would be silent" not in _said(capsys)
    assert heard(root / "game", "LAMP_0") == "mine"


# ---------------------------------------------------------------- songs that nobody brings
def _lint(cdir):
    return campaign.lint_campaign(campaign.load_campaign(cdir / "campaign.toml"), cdir)


def test_the_check_names_a_song_that_only_the_author_has(tmp_path):
    more = "\n[music]\nsong = 1500\n" + '\n[encounter]\nscene = 67\nfreq = 60\nbattle_music = 1501\n'
    cdir = _story(tmp_path, "lamp", 6000, extra=(SONG, more))
    errors, warnings = _lint(cdir)
    assert errors == [] and [w[:62] for w in warnings if w.startswith("song ")] == [
        "song 1500 is asked for by LAMP_1 ([music] song), but neither t", "song 1501 is asked for by LAMP_1 ([encounter] battle_music), b"]
    _edit(cdir / "LAMP_1/LAMP_1.field.toml", more, "\n[music]\nsong = 6000\n")            # the song of the room next door
    assert [w for w in _lint(cdir)[1] if w.startswith("song ")] == []
    _edit(cdir / "LAMP_1/LAMP_1.field.toml", "song = 6000", "song = 9")
    assert [w for w in _lint(cdir)[1] if w.startswith("song ")] == []


def test_a_story_may_play_the_song_of_another_one(stories):
    root = stories.parent
    _edit(root / "rain/RAIN_1/RAIN_1.field.toml", SONG, "\n[music]\nsong = 6000\n")
    _edit(root / "rain/RAIN_0/RAIN_0.field.toml", SONG, "\n[music]\nsong = 4999\n")
    said = [w for w in journey.lint_manifest(journey.load_journeys(stories))[1] if "song " in w]
    assert len(said) == 1 and "song 4999 is asked for by RAIN_0" in said[0]


def test_a_deploy_says_which_song_it_takes_out(stories, capsys):
    root = stories.parent
    stories.unlink()
    assert _install(root / "lamp") == 0
    _by_hand(root / "game" / LAMP, 1500, "mine")
    capsys.readouterr()
    assert _install(root / "lamp", 1) == 0
    assert "takes song 1500 out of it. If you put that there with `audio-import`, give it to the room" in _said(capsys)
    assert _install(root / "lamp", 2) == 0 and "out of it. If" not in _said(capsys)


def test_pack_says_which_song_the_players_would_not_have(tmp_path):
    cdir = _story(tmp_path, "lamp", 6000, extra=(SONG, "\n[music]\nsong = 1500\n"))
    _build(cdir)
    said = [w for w in pack.unfinished_mod_warnings(cdir / "dist") if "song" in w]
    assert len(said) == 1 and said[0].startswith("LAMP_1 plays song 1500, which neither this mod nor the original game has")


def test_the_games_own_copy_of_a_song_is_not_packed(tmp_path):
    """A player who unzips the next version over this one would go on hearing the old take."""
    cdir = _story(tmp_path, "lamp", 6000)
    _build(cdir)
    songs = cdir / "dist" / "StreamingAssets/Assets/Resources/Sounds/Sounds01/BGM_"
    (songs / "field6000.akb.bytes").write_text("made by the game", encoding="utf-8")
    assert pack.unfinished_mod_warnings(cdir / "dist") == []
    (songs / "music013.akb.bytes").write_text("somebody's own version of a song of the game", encoding="utf-8")
    names = {Path(n).name for n in zipfile.ZipFile(pack.pack_mod(cdir / "dist", tmp_path / "out.zip")).namelist()}
    assert {"field6000.ogg", "music013.akb.bytes"} <= names and "field6000.akb.bytes" not in names


def test_a_song_added_by_hand_reaches_the_list_that_the_game_reads(stories, capsys):
    root = stories.parent
    game = root / "game"
    _by_hand(game / "FF9CustomMap-top", 1000, "top")
    _load(game, "FF9CustomMap-top", SHARED)
    (root / "mine.wav").write_text("mine", encoding="utf-8")
    assert cli.main(["audio-import", str(root / "mine.wav"), "--new-song", "--id", "1500", "--no-set-priority",
                     "--deploy", str(game / SHARED)]) == 0
    assert "songs 1500 -> the list of 'FF9CustomMap-top', which is the one that the game reads" in _said(capsys)
    assert [e["id"] for e in sound.songs_at(game / "FF9CustomMap-top")] == [1000, 1500]


# ---------------------------------------------------------------- models
def test_two_models_on_one_number_or_name():
    a, b = Model(6200, "GEO_ACC_F0_BOAT", "1", "A"), Model(6200, "GEO_ACC_F0_BOAT", "2", "B")
    assert clashes([a, a._replace(where="B")]) == [] and clashes([a, b._replace(made="")]) == []    # one and the same
    said = clashes([a, b])
    assert len(said) == 1 and "A and B each have a model with the number 6200, and the two are not the same." in said[0]
    assert "another id, for example 6201, in its [[mint]] and wherever a row says model = 6200." in said[0]
    said = clashes([a, b._replace(id=6300)])
    assert len(said) == 1 and "called GEO_ACC_F0_BOAT, with the numbers 6200 and 6300" in said[0]
    assert clashes([a, Model(6201, "GEO_ACC_F0_CART", "2", "B")]) == []


def _boats(root, *stories):
    """Campaigns whose first room has a model; ``stories`` = (folder, first id, the model's number, its name)."""
    return [_story(root, f, first, extra=(BOAT.format(n, name), "")) for f, first, n, name in stories]


def test_the_check_compares_the_models_of_a_campaign(tmp_path):
    cdir = _story(tmp_path, "lamp", 6000, extra=(BOAT.format(6200, "BOAT"), BOAT.format(6200, "BOAT")))
    assert _lint(cdir)[0] == []                                               # one boat, in two rooms
    (cdir / "LAMP_1" / "layer.png").write_bytes(b"a picture of the room, which the model does not name")
    assert _lint(cdir)[0] == []
    (cdir / "LAMP_1" / "boat.png").write_bytes(b"PNG in red")
    assert ["LAMP_0 and LAMP_1 each have a model with the number 6200" in e for e in _lint(cdir)[0]] == [True]
    with pytest.raises(campaign.CampaignError, match="number 6200"):
        _build(cdir)


@pytest.mark.parametrize("theirs, says", [
    ((6200, "CART"), "lamp/LAMP_0 and rain/RAIN_0 each have a model with the number 6200"),
    ((6300, "BOAT"), "lamp/LAMP_0 and rain/RAIN_0 each have a model called GEO_ACC_F0_BOAT"),
])
def test_two_stories_with_a_model_each(tmp_path, theirs, says):
    lamp, rain = _boats(tmp_path, ("lamp", 6000, 6200, "BOAT"), ("rain", 6100, *theirs))
    path = _own_hub(tmp_path, ROWS, KEEPER.format("keeper", 400) + MENU)
    assert [says in e for e in journey.lint_manifest(journey.load_journeys(path))[0]] == [True]
    dists = [_build(c)["out"] for c in (lamp, rain)]
    with pytest.raises(journey.JourneyError, match="Nothing was installed"):
        journey.merge_dists(dists, out=tmp_path / "both", folder_name="both")


def test_what_is_wrong_inside_a_campaign_is_said_once(tmp_path):
    """...though the number that is free for it is another one once the other campaign's models are counted."""
    _story(tmp_path, "lamp", 6000, extra=(BOAT.format(6200, "BOAT"), BOAT.format(6200, "CART")))
    _boats(tmp_path, ("rain", 6100, 6300, "RAFT"))
    path = _own_hub(tmp_path, ROWS, KEEPER.format("keeper", 400) + MENU)
    assert len([e for e in journey.lint_manifest(journey.load_journeys(path))[0] if "6200" in e]) == 1


def test_the_hubs_model_is_compared_too(tmp_path):
    _boats(tmp_path, ("lamp", 6000, 6200, "BOAT"))
    path = _own_hub(tmp_path, ROWS.partition("\n\n")[0], KEEPER.format("keeper", 400) + MENU + BOAT.format(6200, "CART"))
    (tmp_path / "HOME" / "boat.fbx").write_text("; a cart", encoding="utf-8")
    assert ["lamp/LAMP_0 and the hub's room each have" in e for e in journey.lint_manifest(journey.load_journeys(path))[0]] == [True]


def test_one_model_in_two_stories_is_fine(tmp_path):
    lamp, rain = _boats(tmp_path, ("lamp", 6000, 6200, "BOAT"), ("rain", 6100, 6200, "BOAT"))
    shutil.copy(lamp / "LAMP_0/boat.fbx", rain / "RAIN_0/boat.fbx")
    path = _own_hub(tmp_path, ROWS, KEEPER.format("keeper", 400) + MENU)
    assert journey.lint_manifest(journey.load_journeys(path))[0] == []
    journey.merge_dists([_build(c)["out"] for c in (lamp, rain)], out=tmp_path / "both", folder_name="both")
    assert model_ids_at(tmp_path / "both") == {6200: "GEO_ACC_F0_BOAT"}


def test_a_model_beside_that_of_another_mod(stories, capsys):
    root = stories.parent
    stories.unlink()
    game = root / "game"
    lamp, rain = _boats(root, ("lamp", 6000, 6200, "BOAT"), ("rain", 6100, 6200, "BOAT"))
    assert _install(lamp) == 0 and "3DMODEL" not in _said(capsys)
    assert _install(rain, 1) == 0 and "3DMODEL ID COLLISION" in _said(capsys)                  # two boats, one number
    shutil.rmtree(game / RAIN)
    _load(game, SHARED, LAMP)
    assert _alone(root, "lamp", "LAMP_0", 6000)["rc"] == 0                    # the same room in two folders: one model
    assert "3DMODEL" not in _said(capsys)


def test_what_a_built_mod_says_of_its_models(tmp_path):
    lamp, = _boats(tmp_path, ("lamp", 6000, 6200, "BOAT"))
    _build(lamp)
    made, = campaignassets.built_models(lamp / "dist").values()
    said, = campaignassets.models_of(campaign.rooms_for_models(campaign.load_campaign(lamp / "campaign.toml"), lamp))
    assert campaignassets.same_model(made, said) and made.made == said.made != ""
