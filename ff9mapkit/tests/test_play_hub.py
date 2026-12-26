"""The hub test (studies/story-hub/play_hub.py) on a stand-in for the game that plays the hub's real scripts (_hubgame.py).

It has to say RIGHT of a hub that works, and to find each way in which one could be wrong."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest

from ff9mapkit import abilities, build, campaign, journey, save

from ._playthrough import stand_in
from .test_home_hub import cam, guide

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [p for p in (str(REPO / "tools"), str(REPO / "studies" / "story-hub")) if p not in sys.path]

from ._hubgame import HubGame, lived                                                                      # noqa: E402
import hubplayer                                                                                   # noqa: E402
import play_hub                                                                                    # noqa: E402
from harness import Session                                                                        # noqa: E402

HUB, TOWN = 4650, 31080
ON_THE_WAY = {HUB, 31700, 31701, 31600, 31603, TOWN, 31081, 31082, 31083, 31090, 31091, 31092}
KNOWN = {4: ("Lancer", "Reis's Wind"), 3: ("Minus Strike", "Cover")}
ALL = [part for start in play_hub.starts_of("") for part in start]


@pytest.fixture(scope="module")
def game(tmp_path_factory):
    """A game folder with the hub, the rooms on the way and a register of them, built from the projects' real files."""
    mp, root = pytest.MonkeyPatch(), tmp_path_factory.mktemp("game")
    stand_in(mp)
    pools = {who: [abilities.Ability(k, 100 + 10 * who + k, "", "SA", 1, n) for k, n in enumerate(names)]
             for who, names in KNOWN.items()}
    mp.setattr(abilities, "_POOL_CACHE", {n: pools.get(n, False) for n in abilities.PRESET_NAMES})
    mp.setattr(abilities, "_GLOBAL_NAMES", None)
    whole = build.build_mod
    mp.setattr(build, "build_mod", lambda projects, out, **kw: whole([p for p in projects if p.id in ON_THE_WAY], out, **kw))
    manifest, *others = map(journey.load_journeys, (play_hub.JOURNEYS, *(d / "journeys.toml" for d in (play_hub.TOWN, play_hub.HALL))))
    mods = []
    for n, step in enumerate(s for m in (manifest, *others) for s in journey.build_deploy_plan(m).campaign_steps):
        mods.append(root / f"FF9CustomMap-{n}")
        campaign.build_campaign(step.campaign_path, out=mods[-1], flag_base=step.flag_base, own_text_blocks=True,
                                joined=step.joined)
    room = root / "story-hub"
    room.mkdir()
    shutil.copy(play_hub.STUDIES / "story-hub" / "story_hub.field.toml", room)
    (room / "camera.bgx").write_text(cam.format_bgx_camera(guide.make_camera(45.0, 4500.0, fov_x_deg=42.2)), encoding="utf-8")
    mods.append(root / "FF9CustomMap-hub")
    build.build_mod([build.FieldProject.load(room / "story_hub.field.toml", home=journey.home_of(manifest).place(None, HUB))],
                    mods[-1], mod_name="hub")
    things = root / "FF9CustomMap"                                   # the test room: its menu is the stand-in's own
    shutil.copytree(mods[-1], things)
    for p in things.rglob("*STORY_HUB*.eb.bytes"):
        p.rename(p.with_name(p.name.replace("STORY_HUB", "OWNTHINGS")))
    (things / "DictionaryPatch.txt").write_text("FieldScene 31070 11 OWNTHINGS OWNTHINGS 31070\n", encoding="utf-8")
    (root / "x64").mkdir()
    (root / "x64" / "FF9.exe").write_bytes(b"MZ")
    names = ", ".join(f'"{m.name}"' for m in [*mods, things])
    (root / "Memoria.ini").write_text(f"[Mod]\nFolderNames = {names}\n[SaveFile]\nDisableAutoSave = 0\n", encoding="utf-8")
    yield root, mods
    mp.undo()


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    """The waits that are for a real game's sake."""
    monkeypatch.setattr(play_hub, "FILM_S", 3.0)
    monkeypatch.setattr(sys.modules["harness.session"], "TITLE_SETTLE", 0.0)
    monkeypatch.setattr(play_hub, "TITLE_S", 0.0)
    monkeypatch.setattr(play_hub, "OPENING_S", 0.0)
    monkeypatch.setattr(hubplayer, "SETTLE_S", 0.25)
    monkeypatch.setattr(hubplayer, "LOAD_S", 6.0)


#: both stories begun, and the player at home: Highgale stands in the Cloister, by the door from the lift
#: the tale begun, and the player in the town's square: the tale stands in the hut, by the door from the road
TALE = [("enter", TOWN, 0), ("talk", "The short tale", "Begin"), ("enter", 31083, 1), ("enter", TOWN, 0)]
BEGUN = [("enter", HUB, 0), ("talk", "Highgale Heights", "Begin"), ("watch",), ("enter", 31701, 1), ("watch",),
         ("enter", HUB, 0), ("talk", "Black Lantern Village", "Begin"), ("enter", 31603, 1), ("enter", HUB, 0)]


def played(game, tmp_path, parts="", faults=(), begun=(), monkeypatch=None, only="", hub=HUB, lent=None):
    """Play those parts (all of them if none is named) and return the report. ``begun`` = what has been played before."""
    root, mods = game
    (root / "x64" / "Memoria.log").write_text("started\n", encoding="utf-8")
    world = play_hub.World()
    assert play_hub.in_the_way(root, world, only) == []
    rooms = {r.id: r for r in [*world.rooms(""), *world.rooms("own")]}
    if parts:
        starts = [[p for p in start if p[0] in parts.split()] for start in play_hub.starts_of(only)]
        monkeypatch.setattr(play_hub, "starts_of", lambda only: [s for s in starts if s])
    report = hubplayer.Report(tmp_path / "report", "The hub, played on a stand-in", play_hub.what_is_played(world, only))
    save = [lived(mods, *begun)] if begun else []

    def start(n):
        fake = HubGame(root, mods, rooms, hub, faults, begun=save.pop() if save else None)
        return Session(label=f"hub-{n}", game_path=root, run_dir=tmp_path / f"start-{n}", save_dir=tmp_path / "player",
                       verbose=False, pid_probe=lambda: [], launcher=lambda exe: fake.start(), boot_timeout=15.0)
    play_hub.play(world, report, only, start, lent)
    return report


def came(report) -> dict:
    return {p["no"]: report.came_out(p) for p in report.parts}


def found(report) -> set:
    """What the report says NO to."""
    return {r["what"] for p in report.parts for r in p["rows"] if not r["ok"]}


# ---------------------------------------------------------------- a hub that works
@pytest.mark.parametrize("parts, begun, checks", [
    ("1", (), 5), ("2 3", (), 15), ("4", BEGUN[:6], 9), ("5", BEGUN, 7), ("6 8", BEGUN, 9), ("7a 7b", BEGUN, 13),
    ("2 3 9", (), 19), ("A B", BEGUN, 9), ("T1", (), 4), ("T2 T3", (), 9), ("T4 T5", TALE, 5), ("O1 O2 O3 O4 O5 O6 O7", (), 19)])
def test_a_hub_that_works(game, tmp_path, monkeypatch, parts, begun, checks):
    report = played(game, tmp_path, parts, begun=begun, monkeypatch=monkeypatch, only="own" if "O" in parts else "")
    assert came(report) == {no: "RIGHT" for no in parts.split()} and report.right, report.text()
    assert sum(len(p["rows"]) for p in report.parts) == checks, [r["what"] for p in report.parts for r in p["rows"]]
    pictures = [k["picture"] for p in report.parts for k in p["looks"]]
    assert all((report.folder / name).stat().st_size for name in pictures) and len(set(pictures)) == len(pictures)


@pytest.fixture
def late(game, tmp_path):
    """The player's save folder with a save from late in the game, as slot 2/0: (the file, its place)."""
    root, mods = game
    fake = HubGame(root / "elsewhere", mods, {}, HUB)
    life, main, block = fake.life, tmp_path / "SavedData_ww.dat", save.block_index(2, 0)
    life.gil, life.places = 27138, [0, 1, 4, 7]
    life.levels, life.on = {0: 22, 3: 17, 4: 17}, {0: {23, 25}, 3: {36}, 4: {43, 44}}
    life.bag.update({229: 2, 16: 2, 256 + 5: 1, 256 + 9: 1})             # Moonstones, swords, two key items
    life.knows = {(0, 101), (4, 143)}
    fake.write_autosave(HUB)
    shutil.copyfile(fake.autosave, save.extra_file_path(main, block))
    data = save.FF9Save(bytes(save.BASE_SAVE_BLOCK_OFFSET + (block + 2) * save.SAVE_BLOCK_SIZE))
    data._encrypt_block(block, made_in(1865))
    data.write(main)
    return main, block


def made_in(room: int, mode: int = 1) -> bytes:
    """The game's own half of a save, as far as the test reads it."""
    return (b"SAVE" + bytes(5) + room.to_bytes(2, "little") + bytes([mode])).ljust(save.SAVE_BLOCK_SIZE, b"\0")


@pytest.mark.parametrize("only, parts, checks", [("own", "O1 O2 O3 O4 O5 O6 O7", 25), ("things", "A B", 14)])
def test_with_a_save_of_the_players(game, tmp_path, monkeypatch, late, only, parts, checks):
    """The copy is what Continue loads, all of it comes back, and the player's files stay as they are."""
    before = {p.name: p.read_bytes() for p in tmp_path.glob("SavedData*")}
    report = played(game, tmp_path, parts, monkeypatch=monkeypatch, only=only, lent=late)
    assert came(report) == {no: "RIGHT" for no in parts.split()} and report.right, report.text()
    rows = [r for p in report.parts for r in p["rows"]]
    assert len(rows) == checks, [r["what"] for r in rows]
    assert any("27138 gil" in r["what"] and "2 key items, levels up to 22" in r["what"] for r in rows)
    assert {p.name: p.read_bytes() for p in tmp_path.glob("SavedData*")} == before


@pytest.mark.parametrize("faults, wrong", [
    ("dull", {"Everybody still knows what they had learned", "Whoever is in no story has the same support abilities on"}),
    ("keyless", {"At the door out of the hub the player has their own things again"})])
def test_a_fault_with_a_save_of_the_players_is_found(game, tmp_path, monkeypatch, late, faults, wrong):
    report = played(game, tmp_path, "O1 O2 O3 O5", faults.split(), monkeypatch=monkeypatch, only="own", lent=late)
    assert wrong <= found(report) and not report.right, report.text()


def test_the_cursor_of_the_title_may_start_elsewhere(game, tmp_path, monkeypatch, late):
    """The first run in the game with a save: the menu was there before the save was found, and the button opened Load Game."""
    monkeypatch.setattr(play_hub, "CURSOR_S", 0.05)
    report = played(game, tmp_path, "A", ["slow title"], monkeypatch=monkeypatch, only="things", lent=late)
    assert came(report) == {"A": "RIGHT"}, report.text()
    report = played(game, tmp_path / "stuck", "A", ["stuck"], monkeypatch=monkeypatch, only="things", lent=late)
    assert came(report) == {"A": "WRONG"} and "would not go to Continue" in report.text()


def test_a_save_from_a_room_that_is_gone(game, tmp_path, late):
    """The second run: the save was made in a room of a mod that is no longer there, and the game stayed black."""
    root, (main, block) = game[0], late
    assert play_hub.no_way_back(root, main, block) == ""
    data = save.FF9Save.load(main)
    for told, why in ((made_in(4005), "room 4005, which is not in the game"), (made_in(1865, 3), "not made in a room"),
                      (bytes(save.SAVE_BLOCK_SIZE), "There is no save in that place"), (made_in(HUB), "")):
        data._encrypt_block(block, told)
        data.write(main)
        got = play_hub.no_way_back(root, main, block)
        assert why in got and bool(why) == bool(got), got


def test_an_empty_place_is_no_save(tmp_path, late):
    with pytest.raises(hubplayer.HarnessError, match="There is no save in that place"):
        play_hub.lend(late[0], save.block_index(0, 3), tmp_path / "sandbox")


def test_all_the_parts_are_played_and_none_twice(monkeypatch):
    whole, hub, things, town, own = ([p for start in play_hub.starts_of(only) for p in start]
                                     for only in ("", "hub", "things", "town", "own"))
    assert sorted(whole) == sorted(hub + things + town) and [p[0] for p in hub] == "1 2 3 4 5 6 8 9 7a 7b".split()
    assert [p[0] for p in whole[-5:]] == ["T1", "T2", "T3", "T4", "T5"]              # nothing leads back from the original game
    assert [len(play_hub.starts_of(only)) for only in ("", "hub", "things", "town", "own")] == [4, 2, 2, 1, 2]
    assert all(callable(getattr(play_hub.HubTest, part)) for _no, _title, part, _needs in [*whole, *own])
    assert not {p[0] for p in own} & {p[0] for p in whole}, "the hall is played only when it is asked for"


def test_the_shrine_is_in_the_picture(game, tmp_path, monkeypatch):
    """From where the player comes into the square, the lantern cage is above the picture's upper edge. The test goes to a
    place from which all of its light shows, and starts no scene on the way."""
    taken, look = [], hubplayer.Report.look

    def seen(self, question, **kw):
        st = self.g.state
        taken.append((question, (st.player_x, st.player_z), st.control and not st.dialog_open))
        look(self, question, **kw)
    monkeypatch.setattr(hubplayer.Report, "look", seen)
    report = played(game, tmp_path, "8", begun=BEGUN, monkeypatch=monkeypatch)
    assert report.right, report.text()
    (question, (x, z), free), = taken
    assert question == "Does the stone glow in its cage?" and free
    _root, mods = game
    view = cam.parse_bgx_cameras_text(next(p for m in mods for p in m.rglob("*HM_SQUARE*.bgx")).read_text(encoding="utf-8"))[0]
    light = next(row for row in play_hub.World().square.raw["layers"] if row["image"].endswith("light_shrine.png"))

    def shows(x, z) -> bool:
        """The game keeps a point 40 pixels above the feet in the middle (measured in its pictures of this square)."""
        left, right, top, bottom = view.viewport
        cx, cy = cam.to_canvas((x, 0, z), view)
        cx, cy = min(max(cx, left), right), min(max(cy - 40, top), bottom)
        (lx, ly), (w, h) = light["position"], light["size"]
        return cx - 160 <= lx and lx + w <= cx + 160 and cy - 112 <= ly and ly + h <= cy + 112
    assert shows(x, z) and not shows(*play_hub.World().square.arrivals[0])


def test_the_report_says_when_the_rooms_were_built(game):
    """Not when their folder was: a room that is put into a folder by itself leaves that date as it was."""
    root, _mods = game
    world = play_hub.World()
    world.things.look_up(root)
    os.utime(next((root / "FF9CustomMap").rglob("us/EVT_OWNTHINGS.eb.bytes")), (1_700_000_000,) * 2)
    said = play_hub.datetime.datetime.fromtimestamp(1_700_000_000)
    world.things.look_up(root)
    assert play_hub.what_is_played(world, "things") == f"OWNTHINGS from FF9CustomMap, built {said:%Y-%m-%d %H:%M}"


# ---------------------------------------------------------------- hubs that don't
@pytest.mark.parametrize("parts, begun, faults, wrong", [
    ("1", (), "elsewhere", {"New Game leads to the hub"}),
    ("2", (), "alone weak rich untaught tired throws", {
        "The game's logs have no new errors",
        "The party is Freya and Steiner", "Steiner is at level 22", "Freya has full HP and MP", "Steiner has full HP and MP",
        "Freya knows Lancer and Reis's Wind", "Steiner knows Cover and Minus Strike", "There are 2500 gil",
        "The bag holds 10 Potion, 4 HiPotion, 3 PhoenixDown, 1 Tent"}),
    ("4", BEGUN[:6], "still", {"At home the party was Zidane again"}),
    ("5", BEGUN, "replay", {"No scene plays again in the Cloister"}),
    ("5", BEGUN, "door", {"The player stands where the door from the lift leads"}),
    ("6", BEGUN, "remembers spills", {"What happened in the village is forgotten", "What happened in Highgale is not"}),
    ("8", BEGUN, "ending", {"Stiltzkin calls the village finished"}),
    ("7a 7b", BEGUN, "forgets", {"The moogle in HG_CLOISTER offers to go home"}),
    ("2 3 5", (), "grows", {"They have the levels, gear, items and gil they had"}),
    ("2 3 4 5", (), "untraded", {"Black Lantern Village begins with the levels, gear, items and gil of a New Game"}),
    ("A", BEGUN, "wrong blind", {
        "Into the story: nothing is wrong on arrival", "Home again: nothing is wrong on arrival",
        "Sixty trips: nothing is wrong on arrival", "Into the story once more: nothing is wrong on arrival",
        "All five mistakes made on purpose are found"}),
    ("T1", (), "door early", {"The door leads into the inn", "The door leads back into the square",
                              "Nobody waits for the end of the tale yet"}),
    ("T2", (), "abroad loses", {
        "Whoever gets into the inn out of the tale is home: the story point is the hub's again", "The party is Zidane alone",
        "The save remembers the tale's place, the hut"}),
    ("T3", TALE, "door", {"The player stands in the hut, where the door from the road leads"}),
    ("T4", TALE, "ending", {"The keeper calls the tale finished", "Somebody who waited for the end of the tale is in the inn now"}),
    ("T4 T5", TALE, "late stale", {"Somebody who waited for the end of the tale is in the inn now",
                                   "What an earlier game left in the save is forgotten"}),
    ("T5", TALE, "astray", {"The original game begins, in field 50"}),
    ("O1 O2 O3 O5", (), "untraded", {
        "The north begins with the levels, gear, items and gil of a New Game", "Then its first room gives what it has for them",
        "The south begins with the levels, gear, items and gil of a New Game",
        "At the door out of the hub the player has their own things again"}),
    ("O1 O2", (), "robs", {"The north begins with the levels, gear, items and gil of a New Game", "Whoever is not in it is as before"}),
    ("O1 O2", (), "homesick", {"Then its first room gives what it has for them"}),
    ("O1 O2 O3 O5", (), "open", {"At the door out of the hub the player has their own things again"}),
    ("O1 O2 O3 O5 O6", (), "listless", {"The north still has the things that were left there",
                                        "And the player gets their own at the door out"}),
    ("A B", BEGUN, "thief", {"After all of them the save holds what it held before",
                             "The save holds what it held before the test room"})])
def test_a_fault_is_found(game, tmp_path, monkeypatch, parts, begun, faults, wrong):
    report = played(game, tmp_path, parts, faults.split(), begun, monkeypatch, only="own" if "O" in parts else "")
    assert found(report) == wrong and not report.right, report.text()
    assert "WRONG" in came(report).values() and "NOT TRIED" not in came(report).values()


def test_it_goes_on_after_a_part_that_stops(game, tmp_path, monkeypatch):
    """No moogle leads home. Each part says so, with a menu left open, and the next one starts all the same."""
    report = played(game, tmp_path, "3 4 6", ["no-way-home"], BEGUN, monkeypatch)
    assert came(report) == {"3": "WRONG", "4": "WRONG", "6": "RIGHT"}, report.text()
    assert "has no row 'Go home', but these: Save / Cancel." in report.parts[0]["stopped"]
    assert "Traceback" in (report.folder / "stops.txt").read_text(encoding="utf-8")


def test_a_game_that_closes(game, tmp_path, monkeypatch):
    report = played(game, tmp_path, "2 3 7b B", ["closes"], (), monkeypatch)
    assert came(report) == {"2": "WRONG", "3": "NOT TRIED", "7b": "NOT TRIED", "B": "NOT TRIED"}, report.text()
    assert [p["not_tried"] for p in report.parts[1:]] == ["The game has closed.", play_hub.NOT_LEFT, play_hub.NOT_LEFT]


def nothing(tmp_path, open_game):
    report = hubplayer.Report(tmp_path / "report", "The hub")
    play_hub.play(play_hub.World(), report, "", open_game)
    return report


def test_a_game_that_does_not_start_is_tried_once(tmp_path):
    tried = []

    def start(n):
        tried.append(n)
        raise hubplayer.HarnessError("the agent never came up")
    report = nothing(tmp_path, start)
    assert tried == [1] and came(report) == {no: "NOT TRIED" for no, *_rest in ALL} and not report.right
    assert {p["not_tried"] for p in report.parts} == {"the agent never came up"}


def test_stopped_by_hand(tmp_path):
    def start(n):
        raise KeyboardInterrupt
    report = nothing(tmp_path, start)
    assert {p["not_tried"] for p in report.parts} == {"The test was stopped by hand."} and len(report.parts) == len(ALL)


# ---------------------------------------------------------------- the report
def test_the_report(tmp_path):
    class Game:
        def __init__(self):
            self.shots = 0

        def shot(self, name):
            (tmp_path / "shot.png").write_bytes(b"PNG")
            return tmp_path / "shot.png"

        def check(self, *a):
            pass

        def log_mark(self):
            return None

        def exceptions_since(self, mark):
            return []

    report = hubplayer.Report(tmp_path / "out", "The hub, played", "HG_LIFT from FF9CustomMap-story_hub, built today")
    report.g = Game()

    def good():
        report.ok(True, "It rains", "drops")
        report.look("Is it <wet>?")

    def bad():
        report.ok(True, "It rains")
        report.ok(False, "It is warm", "3 degrees")
        raise hubplayer.Stop("The door is shut.")
    assert report.part("1", "Rain", good) and not report.part("2", "Warmth", bad)
    assert not report.part("3", "Nothing at all", lambda: None) and not report.part("4", "Later", None, needs="Too late.")
    page = report.write().read_text(encoding="utf-8")
    assert report.text().splitlines() == [
        "The hub, played", "1 right, 2 wrong, 1 not tried", "Rooms: HG_LIFT from FF9CustomMap-story_hub, built today", "",
        "RIGHT      1. Rain",
        "WRONG      2. Warmth", "           - yes  It rains", "           - NO   It is warm  [3 degrees]",
        "           Stopped: The door is shut.",
        "WRONG      3. Nothing at all",                              # a part that checked nothing has shown nothing
        "NOT TRIED  4. Later", "           Why: Too late."]
    assert "Is it &lt;wet&gt;?" in page and '<img src="01-1.png">' in page and (tmp_path / "out" / "01-1.png").is_file()
    assert page.index("Please look at these yourself") < page.index("1. Rain: right")


# ---------------------------------------------------------------- the command
@pytest.fixture
def command(game, monkeypatch, tmp_path):
    """play_hub.main on the built game folder. Returns what it did: the deploys, and what it would have played."""
    root, _mods = game
    did = {"deployed": [], "played": [], "opened": []}
    monkeypatch.setattr(play_hub, "bench_blockers", lambda: ([], []))
    monkeypatch.setattr(play_hub, "ff9_pids", lambda: [])
    monkeypatch.setattr(play_hub, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(play_hub, "find_game_path", lambda path=None: Path(path or root))
    monkeypatch.setattr(play_hub, "webbrowser", type("B", (), {"open": staticmethod(did["opened"].append)}))
    monkeypatch.setattr(play_hub, "play", lambda world, report, only, start, lent: did["played"].append((only, lent) if lent
                        else only))
    monkeypatch.setattr(play_hub.subprocess, "run", lambda cmd, **kw: did["deployed"].append([Path(cmd[1]).name, *cmd[2:]])
                        or type("Done", (), {"returncode": did.get("code", 0)}))
    did["root"] = root
    return did


def test_the_command_plays_what_is_there_and_deploys_only_when_asked(command, capsys):
    assert play_hub.main([]) == 1                                    # nothing was checked, so nothing is right
    assert command["played"] == [""] and command["deployed"] == [] and command["opened"][0].endswith("report.html")
    play_hub.main(["--deploy"])
    hub, things, town = command["deployed"]
    assert hub == ["deploy_journey.py", str(play_hub.JOURNEYS), "--newgame", "hub", "--apply"]
    assert things == ["own_things.py"]
    assert town == ["deploy_journey.py", str(play_hub.TOWN / "journeys.toml"), "--separate-folders", "--apply"]
    command["deployed"].clear()
    play_hub.main(["--deploy", "--only", "hub"])
    assert [d[0] for d in command["deployed"]] == ["deploy_journey.py"] and command["played"][-1] == "hub"
    command["deployed"].clear()
    play_hub.main(["--deploy", "--only", "own"])                     # its door leads into the test room
    room, hall = command["deployed"]
    assert room == ["own_things.py"] and hall == ["deploy_journey.py", str(play_hub.HALL / "journeys.toml"), "--apply"]


def test_the_command_takes_a_save(command, late, monkeypatch, capsys):
    monkeypatch.setattr(play_hub.saves, "default_save_dir", lambda: str(late[0].parent))
    play_hub.main(["--only", "own", "--save", "2/0"])
    assert command["played"] == [("own", late)] and command["deployed"] == []
    for wrong in (["--save", "2/0"], ["--only", "hub", "--save", "2/0"], ["--only", "own", "--save", "2/15"]):
        with pytest.raises(SystemExit):
            play_hub.main(wrong)
    assert "--save goes with --only own" in capsys.readouterr().err


def test_the_command_stops_where_nothing_could_come_of_it(command, monkeypatch, capsys):
    command["code"] = 1
    assert play_hub.main(["--deploy"]) == 2 and "did not go through" in capsys.readouterr().err
    monkeypatch.setattr(play_hub, "ff9_pids", lambda: [7])
    assert play_hub.main([]) == 2 and "The game is running" in capsys.readouterr().err
    monkeypatch.setattr(play_hub, "bench_blockers", lambda: (["a test run is going on"], []))
    assert play_hub.main([]) == 2 and "a test run is going on" in capsys.readouterr().err
    assert command["played"] == []


def test_what_is_in_the_way(command, tmp_path, capsys):
    ini = (command["root"] / "Memoria.ini").read_text(encoding="utf-8")
    bare = tmp_path / "bare"
    bare.mkdir()
    (bare / "Memoria.ini").write_text(ini.replace("DisableAutoSave = 0", "DisableAutoSave = 1"), encoding="utf-8")
    assert play_hub.main(["--game", str(bare)]) == 2
    said = capsys.readouterr().err
    assert "DisableAutoSave = 1" in said and "Not in the game: OWNTHINGS (31070). With --deploy" in said
    assert "TT_SQUARE (31080), TT_INN (31081), TT_ROAD (31082), TT_HUT (31083). With --deploy this command puts the test town" in said
    assert "STORY_HUB (4650), HG_LIFT (31700), HG_CLOISTER (31701), HM_SQUARE (31600), HM_INN (31603)" in said
