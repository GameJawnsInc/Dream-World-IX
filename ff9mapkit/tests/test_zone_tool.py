"""tools/zone.py: a zone's plan as data, and the faults a program can see in it (the skill planning-ff9-zones).

A check that cannot fail is worth nothing, so each one is held from both sides: a sound plan raises nothing above a note, and the
same plan with ONE thing wrong raises exactly the finding that names it. The narrow-way check is held on floors with a known
answer, because its first version found nothing in the very room that had trapped a walker.
"""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
if not (TOOLS / "zonekit").is_dir():
    pytest.skip("tools/zonekit is not part of this checkout", allow_module_level=True)
if str(TOOLS) not in sys.path:
    sys.path.append(str(TOOLS))

from zonekit import borrow, builders, checks, registry, scaffold, status, views  # noqa: E402

SOUND = '''
[zone]
title = "Try"
prefix = "ZT"
entry = "start"
flag_base = 12000
story_flags = 12100
sun = [0.55, 0.30, -0.78]

[[room]]
key = "start"
id = 32000
title = "Try, the start"
camera = "ext"
exits = { to_hub = ["hub", 1], to_hub_after = ["hub_after", 1] }
subject = "the way in"
leader = "vivi"
light = "morning"

[[room]]
key = "hub"
id = 32001
title = "Try, the hub"
camera = "ext_wide"
exits = { to_start = ["start", 1], to_cave = ["cave", 1] }
subject = "the square"
leader = "vivi"
light = "morning"
save = true
wide_because = "crossed four times"

[[room]]
key = "cave"
id = 32002
title = "Try, the cave"
kind = "cave"
camera = "cave"
exits = { to_hub = ["hub", 2], to_hub_after = ["hub_after", 2] }
subject = "the boss's ground"
leader = "vivi"
fights = "boss"

[[room]]
key = "hub_after"
id = 32003
state_of = "hub"
from = "flood"
changes = "water stands in the square"
exits = { to_start = ["start", 1], to_cave = ["cave", 1] }
leader = "vivi"
light = "evening"

[[beat]]
id = "S01"
room = "start"
leader = "vivi"
light = "morning"
what = "They come in."
sets = ["arrived"]

[[beat]]
id = "S02"
room = "hub"
what = "They meet the keeper."

[[beat]]
id = "S03"
room = "cave"
needs = ["arrived"]
sets = ["flood"]
what = "The fight."

[[beat]]
id = "S04"
room = "hub_after"
light = "evening"
what = "The square under water."

[[show]]
room = "start"
what = "the gate"
at = [0, 300, 0]
high = 400
from = [[0, -500]]
faces = "south"
sunlit = true

[[gap]]
room = "cave"
what = "the chasm"
width = 1200
cross = "no"

[[gap]]
room = "start"
what = "the ditch"
width = 400
cross = "jump"

[[pair]]
rooms = ["start", "cave"]
what = "the cave's mouth, across the marsh"
first = "cave"
'''


@pytest.fixture(autouse=True)
def _own_names():
    """The studies import each other by bare names (hm, rooms, planlib): put back what a test loaded."""
    path, mods = list(sys.path), {k: sys.modules.get(k) for k in ("hm", "rooms", "planlib")}
    yield
    sys.path[:] = path
    for k, m in mods.items():
        sys.modules.pop(k, None)
        if m is not None:
            sys.modules[k] = m


def _zone(tmp_path, text=SOUND, name="try-zone"):
    d = tmp_path / "studies" / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "zone.toml").write_text(text, encoding="utf-8")
    return d


def _run(tmp_path, text=SOUND, live=None):
    return checks.run(registry.load(_zone(tmp_path, text)), live={} if live is None else live, others=[], repo=tmp_path)


# --------------------------------------------------------------------------- the plan's checks
def test_a_sound_plan_raises_nothing_above_a_note(tmp_path):
    got = _run(tmp_path)
    assert [str(f) for f in got if f.level != "note"] == []


# (what goes wrong, the text it replaces, the text put there, the level, words the finding must have)
FAULTS = [
    ("two rooms with one id", "id = 32002", "id = 32001", "error", "already hub's"),
    ("an id outside the bands", "id = 32002", "id = 9005", "error", "outside the bands"),
    ("a door to nowhere", 'to_cave = ["cave", 1] }\nsubject', 'to_cave = ["cellar", 1] }\nsubject', "error", "unknown room 'cellar'"),
    ("a door with no way back", 'exits = { to_hub = ["hub", 2], to_hub_after = ["hub_after", 2] }', "exits = {}", "error", "no door back to hub"),
    ("two doors, one entrance", 'exits = { to_hub = ["hub", 2]', 'exits = { to_hub = ["hub", 1]', "error", "entrance 1 is written by both"),
    ("a door that writes entrance 0", 'to_start = ["start", 1], to_cave = ["cave", 1] }\nsubject', 'to_start = ["start", 0], to_cave = ["cave", 1] }\nsubject',
     "error", "entrance 0 is the default spawn"),
    ("story flags inside the rooms' blocks", "story_flags = 12100", "story_flags = 12010", "error", "inside the rooms' own blocks"),
    ("no flags at all", "flag_base = 12000\n", "", "warning", "no flag_base"),
    ("a camera nobody has", 'camera = "cave"', 'camera = "sky"', "error", "no camera is called sky"),
    ("nobody leads", 'subject = "the way in"\nleader = "vivi"', 'subject = "the way in"', "warning", "no leader"),
    ("nothing to show", 'subject = "the way in"', 'subject = "..."', "warning", "no subject"),
    ("a wide room for no reason", 'wide_because = "crossed four times"', "", "warning", "no wide_because"),
    ("a beat led by somebody else", 'room = "start"\nleader = "vivi"\nlight = "morning"', 'room = "start"\nleader = "quina"\nlight = "morning"', "error",
     "has leader quina"),
    ("a beat at another hour", 'room = "start"\nleader = "vivi"\nlight = "morning"', 'room = "start"\nleader = "vivi"\nlight = "night"', "warning",
     "one picture has one hour"),
    ("a beat before its flag", 'needs = ["arrived"]', 'needs = ["bell_heard"]', "error", "no beat before it sets that"),
    ("a gap one could jump", "width = 1200", "width = 670", "warning", "1.3 persons"),
    ("a jump longer than the chasm", "width = 400", "width = 1300", "warning", "the party jumps 1300"),
    ("a gap nobody decided on", 'cross = "jump"', "", "error", "say how it is crossed"),
    ("a pair with no first", 'first = "cave"', "", "warning", "first = which"),
    ("a view of a room that changes", 'rooms = ["start", "cave"]', 'rooms = ["start", "hub"]', "warning", "start shows it and does not change"),
    ("a state that changes nothing", 'changes = "water stands in the square"', "", "warning", "say what changes"),
    ("a door past a later state", ', to_hub_after = ["hub_after", 1] }', " }", "warning", "start.to_hub (entrance 1)"),
    ("a boss far from a save", "save = true\n", "", "warning", "no save anywhere"),
    ("a thing over the window", "at = [0, 300, 0]", "at = [0, 300, 1500]", "warning", "the game shows rows"),
    ("a thing beside the window", "at = [0, 300, 0]", "at = [5000, 300, 0]", "warning", "the game shows columns"),
    ("a thing too small to read", "high = 400", "high = 30", "warning", "will not read as itself"),
    ("a thing edge-on", 'faces = "south"\nsunlit = true', 'faces = "west"', "warning", "edge-on"),
    ("a thing from behind", 'faces = "south"\nsunlit = true', 'faces = "north"', "warning", "from behind"),
]


@pytest.mark.parametrize("name,old,new,level,words", FAULTS, ids=[f[0] for f in FAULTS])
def test_one_fault_is_found_and_named(tmp_path, name, old, new, level, words):
    assert old in SOUND, "the test's own edit no longer applies"
    got = _run(tmp_path, SOUND.replace(old, new, 1))
    assert any(f.level == level and words in f.text for f in got), [str(f) for f in got]


def test_a_view_that_goes_one_way_only_asks_the_room_that_looks(tmp_path):
    seen = SOUND.replace('rooms = ["start", "cave"]', 'rooms = ["hub", "start"]').replace('first = "cave"', 'first = "hub"\none_way = true')
    assert any("start shows it and does not change" in f.text for f in _run(tmp_path, seen))
    looks = seen.replace('rooms = ["hub", "start"]', 'rooms = ["start", "hub"]')
    assert not any("does not change" in f.text for f in _run(tmp_path, looks))


def test_sun_is_promised_only_where_it_falls(tmp_path):
    east = SOUND.replace("sun = [0.55, 0.30, -0.78]", "sun = [0.0, 0.95, -0.30]")          # it travels north: a south face is square to it
    assert not [f for f in _run(tmp_path, east) if f.level == "warning"]
    away = SOUND.replace("sun = [0.55, 0.30, -0.78]", "sun = [0.30, -0.55, -0.78]")        # it travels south: that face is in its own shade
    assert any("is promised sun" in f.text for f in _run(tmp_path, away))
    assert [round(views.sun_on((0.55, 0.30, -0.78), f), 2) for f in ("up", "west", "south", "east", "north")] == [0.78, 0.55, 0.30, 0.0, 0.0]


def test_an_id_somebody_registered_is_refused_and_no_install_is_said(tmp_path):
    taken = _run(tmp_path, live={32002: ("FF9CustomMap", "OTHER_CAVE")})
    assert any(f.level == "error" and f.where == "cave" and "OTHER_CAVE" in f.text for f in taken)
    ours = _run(tmp_path, live={32002: ("FF9CustomMap", "ZT_CAVE")})
    assert not [f for f in ours if f.level == "error"]
    z = registry.load(_zone(tmp_path))
    assert any("nobody has looked" in f.text for f in checks.run(z, live=None, others=[], repo=tmp_path))


def test_live_ids_reads_fields_and_battles(tmp_path):
    d = tmp_path / "game" / "FF9CustomMap"
    d.mkdir(parents=True)
    (d / "DictionaryPatch.txt").write_text("FieldScene 31700 11 HG_LIFT HG_LIFT 31700\nBattleScene 31720 HG_STORMROC BBG_B905\n", encoding="utf-8")
    assert checks.live_ids(tmp_path / "game") == {31700: ("FF9CustomMap", "HG_LIFT"), 31720: ("FF9CustomMap", "HG_STORMROC")}


def test_a_room_file_that_draws_zidane(tmp_path):
    d = _zone(tmp_path)
    (d / "ZT_CAVE").mkdir()
    toml = d / "ZT_CAVE" / "zt_cave.field.toml"
    toml.write_text('[field]\nid = 32002\n', encoding="utf-8")
    z = registry.load(d)
    assert any(f.level == "error" and "draws Zidane" in f.text for f in checks.run(z, live={}, others=[], repo=tmp_path))
    toml.write_text('[field]\nid = 32002\n[player]\nmodel = "GEO_MAIN_F0_VIV"\n', encoding="utf-8")
    assert not any("draws Zidane" in f.text for f in checks.run(z, live={}, others=[], repo=tmp_path))


def test_the_story_and_the_plan_say_the_same(tmp_path):
    d = _zone(tmp_path)
    story = ('[story]\ntitle = "Try"\n[[character]]\nname = "Vivi"\n[[act]]\nid = "I"\ntitle = "One"\n[[scene]]\nid = "S01"\nact = "I"\ntitle = "In"\n'
             'room = "ZT_START"\nplayer = "Vivi"\ncast = ["Vivi"]\nsets = ["flood"]\nlines = [\n  { who = "Vivi", say = "Um..." },\n]\n')
    path = d / "story.toml"
    path.write_text(story, encoding="utf-8")
    z = registry.load(d)
    assert not [str(f) for f in checks.run(z, live={}, others=[], repo=tmp_path) if f.level != "note"]
    path.write_text(story.replace('player = "Vivi"', 'player = "Quina"'), encoding="utf-8")
    assert any(f.level == "error" and "has Quina as the player" in f.text for f in checks.run(z, live={}, others=[], repo=tmp_path))
    path.write_text(story.replace('room = "ZT_START"', 'room = "ZT_CAVE"'), encoding="utf-8")
    assert any("the plan's beat is in start" in f.text for f in checks.run(z, live={}, others=[], repo=tmp_path))
    path.write_text(story.replace('sets = ["flood"]', ""), encoding="utf-8")
    assert any("nothing in story.toml sets the flag flood" in f.text for f in checks.run(z, live={}, others=[], repo=tmp_path))


# --------------------------------------------------------------------------- the floor
def _floor(*shapes):
    L = checks.planlib()
    P = L.Plan("t")
    P.walk.poly(L.rect(-1000, -1000, 1000, 1000))
    for a, b, half in shapes:
        P.walk.ribbon([a, b], half, smooth=False)
    P.arrival(0, (0, 0), 0)
    return P


def test_a_narrow_pocket_is_found_and_a_wide_one_is_not():
    pytest.importorskip("scipy")
    tight = checks.narrow_ways(_floor(((900, 0), (1600, 0), 70)))
    assert len(tight) == 1 and 130 <= tight[0]["width"] <= 150 and tight[0]["x"] > 1000
    assert checks.narrow_ways(_floor(((900, 0), (1600, 0), 110))) == []            # 220 wide: he can turn in it
    assert checks.narrow_ways(_floor(((900, 0), (1600, 0), 40))) == []             # 80 wide: he cannot get in
    assert checks.narrow_ways(_floor()) == []


def test_the_pocket_line_stays_where_it_catches_both_real_traps():
    """The Offering Shrine's floor before 9d99a3915 had two pockets the test walk could not leave, 143 and 267 past the last turning
    spot. A corner that a walker can only lean into (a short stub) is no pocket."""
    pytest.importorskip("scipy")
    assert checks.POCKET <= 143 and checks.SQUEEZE <= 125
    assert len(checks.narrow_ways(_floor(((900, 0), (1270, 0), 80)))) == 1
    assert checks.narrow_ways(_floor(((900, 0), (1090, 0), 80))) == []


def test_a_shopkeepers_island_is_not_a_pocket():
    pytest.importorskip("scipy")
    P = _floor()
    P.island((1500, 0), 70, "behind the counter")
    assert checks.narrow_ways(P) == []


# --------------------------------------------------------------------------- the window
def test_the_window_is_the_one_the_art_tool_prints():
    """studies/aerie-campaign/artpass/art.py window, on the high camera with the walker at (0, -400): feet at row 256, rows 121 to 344."""
    eye = views.Eye(registry.CAMERAS["high"])
    assert round(eye.at((0, -400, 0))[1]) == 256
    left, top = eye.window((0, -400, 0))
    assert (round(left), round(top)) == (0, 121)
    assert round(views.Eye(registry.CAMERAS["ext"]).horizon) == -88             # no sky at pitch 28
    assert views.Eye(registry.CAMERAS["low"]).horizon > 0


# --------------------------------------------------------------------------- the two zones, and the shared tools
def test_the_two_zones_read_and_their_doors_hold():
    zones, bad = registry.zones()
    assert bad == {}
    for slug, rooms in (("aerie-campaign", 14), ("village-cave-campaign", 11)):
        z = zones[slug]
        assert len(z.rooms) - len(z.states) == rooms
        assert registry.door_problems(z) == []
        assert status.table(z, {}).startswith(z.title)


def test_the_cameras_are_the_ones_highgale_proved():
    spec = importlib.util.spec_from_file_location("_hg_rooms", ROOT / "studies" / "aerie-campaign" / "blockout" / "rooms.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert registry.CAMERAS == mod.CAMERAS


def test_a_planning_row_may_not_restate_what_rooms_py_owns(tmp_path):
    d = tmp_path / "studies" / "old"
    (d / "blockout").mkdir(parents=True)
    (d / "blockout" / "rooms.py").write_text('CAMERAS = {"ext": {"pitch": 28.0}}\nROOMS = {"a": {"id": 32000, "name": "ZZ_A", "title": "A", "kind": "exterior", '
                                             '"camera": "ext", "mood": [], "exits": {}}}\n', encoding="utf-8")
    (d / "zone.toml").write_text('[zone]\nrooms_from = "blockout/rooms.py"\n[[room]]\nkey = "a"\nleader = "vivi"\n', encoding="utf-8")
    assert registry.load(d).rooms["a"]["leader"] == "vivi"
    (d / "zone.toml").write_text('[zone]\nrooms_from = "blockout/rooms.py"\n[[room]]\nkey = "a"\nid = 32001\n', encoding="utf-8")
    with pytest.raises(registry.ZoneError, match="which blockout/rooms.py owns"):
        registry.load(d)


def test_every_borrowed_tool_and_library_is_there():
    for rel in borrow.TOOLS:
        assert (ROOT / "studies" / borrow.SOURCE / rel).is_file(), rel
    for rel in builders.LIBS.values():
        assert (ROOT / rel).is_file(), rel
    assert len(list(builders.entries())) > 200
    assert any(e[1] == "cliff" for e in builders.find(["cliff"]))


def test_the_blockout_runner_spares_finished_art(tmp_path):
    zone = tmp_path / "studies" / "z"
    for f in ("blockout/plans/a.py", "blockout/plans/b.py", "artpass/a.py"):
        (zone / f).parent.mkdir(parents=True, exist_ok=True)
        (zone / f).write_text("", encoding="utf-8")
    for argv in (["run.py", "--room", "a"], ["run.py", "--all"], ["run.py", "--room", "a", "--only", "finish,build"]):
        with pytest.raises(SystemExit, match="over its art"):
            borrow._spare_the_art(zone, list(argv))
    for argv in (["run.py", "--room", "b"], ["run.py", "--room", "a", "--only", "rewire,build"], ["run.py", "--room", "a", "--over-art"]):
        got = list(argv)
        borrow._spare_the_art(zone, got)
        assert "--over-art" not in got


# --------------------------------------------------------------------------- a new zone
def test_a_new_zone_from_plan_to_rooms(tmp_path):
    folder, done = scaffold.new_zone("glass-flats", "The Glass Flats", "GF", repo=tmp_path, live={31000: ("x", "y")})
    assert [p.name for p in done] == ["zone.toml", "README.md"]
    z = registry.load(folder)
    assert z.rooms["start"]["id"] == 31100                                      # the block of 31000 has somebody in it
    fresh = checks.run(z, live={}, others=[], repo=tmp_path)
    assert not [f for f in fresh if f.level == "error"] and any("no subject" in f.text for f in fresh)
    with pytest.raises(registry.ZoneError, match="already there"):
        scaffold.new_zone("glass-flats", "Again", "GX", repo=tmp_path, live={})
    with pytest.raises(registry.ZoneError, match="is glass-flats's"):
        scaffold.new_zone("other", "Other", "GF", repo=tmp_path, live={})

    z = registry.load(_zone(tmp_path, SOUND, "try-zone"))
    done = scaffold.make_rooms(z)
    assert (z.dir / "campaign.toml") in done and (z.dir / "blockout" / "rooms.py") in done
    for p in done:
        if p.suffix == ".py":
            compile(p.read_text(encoding="utf-8"), str(p), "exec")
    camp = registry.read_toml(z.dir / "campaign.toml")
    assert {(e["from"], e["to"], e["entrance"]) for e in camp["edge"]} >= {("ZT_START", "ZT_HUB", 1), ("ZT_CAVE", "ZT_HUB_AFTER", 2)}
    assert camp["campaign"]["mod_folder"] != "FF9CustomMap"
    assert registry.read_toml(z.file("cave", "toml"))["player"]["model"] == "GEO_MAIN_F0_VIV"
    assert scaffold.make_rooms(z) == []                                          # a second run writes nothing
    mine = z.file("cave", "plan")
    mine.write_text("# mine\n", encoding="utf-8")
    scaffold.make_rooms(z)
    assert mine.read_text(encoding="utf-8") == "# mine\n"


def test_a_starting_floor_passes_its_own_checks(tmp_path):
    pytest.importorskip("scipy")
    L = checks.planlib()
    z = registry.load(_zone(tmp_path))
    for key in z.rooms:
        text = scaffold.plan_py(z, key).replace("import hm  # noqa: E402\n", "").replace("hm.use_our_rooms()\n", "")
        ns = {"__name__": "plan", "__file__": str(z.file(key, "plan"))}
        exec(compile(text, key, "exec"), ns)                                     # noqa: S102 -- the scaffold's own text
        P = ns["P"]
        v, t, loops = P.walkmesh()
        assert P.check(loops, v, t) == []
        assert set(P.exits) == set(z.rooms[key]["exits"])
        assert set(P.arrivals) == {0, *registry.incoming(z, key)}
        assert [f for f in checks.check_plan(z, key, P) if f.level != "note"] == []
        assert L.CELL > 0


def test_a_placement_file_older_than_the_plan(tmp_path):
    pytest.importorskip("scipy")
    L = checks.planlib()
    z = registry.load(_zone(tmp_path))
    P = L.Plan("cave")
    P.walk.poly(L.rect(-800, -1500, 800, 400))
    P.arrival(0, (0, 0), 0)
    P.exit("to_hub", L.door_zone("west", -500, 150, 250)(-800))
    P.exit("to_hub_after", L.door_zone("west", -500, 150, 250)(-800))
    f = z.file("cave", "scene_toml")
    f.parent.mkdir(parents=True)
    zone = [list(p) for p in P.exits["to_hub"]]
    text = f'[player]\nspawn = [0, 0]\n[[gateway]]\nname = "to_hub"\nto = 32001\nentrance = 2\nzone = {zone}\n' \
           f'[[gateway]]\nname = "to_hub_after"\nto = 32003\nentrance = 2\nzone = {zone}\n'
    f.write_text(text, encoding="utf-8")
    assert list(checks.check_placement(z, "cave", P)) == []
    for old, new in (("spawn = [0, 0]", "spawn = [0, 50]"), ("to = 32001", "to = 32000"), ("entrance = 2", "entrance = 3")):
        f.write_text(text.replace(old, new, 1), encoding="utf-8")
        assert "older than the plan" in next(iter(checks.check_placement(z, "cave", P))).text


def test_the_command_line_says_how_it_went(tmp_path, capsys, monkeypatch):
    spec = importlib.util.spec_from_file_location("_zone_cli", TOOLS / "zone.py")
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    monkeypatch.setattr(cli.checks, "live_ids", lambda game=None: {})
    good = _zone(tmp_path)
    assert cli.main(["check", str(good), "--no-floors"]) == 0
    bad = _zone(tmp_path, SOUND.replace("id = 32002", "id = 32001"), "bad-zone")
    assert cli.main(["check", str(bad), "--no-floors"]) == 1
    assert cli.main(["rooms", str(bad)]) == 1 and not (bad / "blockout").exists()    # nothing is built on a plan with errors
    assert cli.main(["status", str(tmp_path)]) == 2
    assert cli.main(["builders", "cliff"]) == 0
    assert "K.cliff(" in capsys.readouterr().out
