"""tools/zone.py: a zone's plan as data, and the faults a program can see in it (the skill planning-ff9-zones).

A check that cannot fail is worth nothing, so each one is held from both sides: a sound plan raises nothing above a note, and the
same plan with ONE thing wrong raises the finding that names it. ``test_no_finding_is_without_a_case`` reads checks.py and fails
when a finding is added that no case here provokes. The narrow-way check is held on floors with a known answer, because its first
version found nothing in the very room that had trapped a walker.
"""
import ast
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

from zonekit import borrow, builders, checks, registry, scaffold, sizes, status, views  # noqa: E402

SOUND = '''
[zone]
title = "Try"
prefix = "ZT"
entry = "start"
flag_base = 12000
story_flags = 12100
sun = [0.40, 0.50, -0.77]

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

[[flag]]
name = "arrived"
index = 12100

[[flag]]
name = "flood"
index = 12101

[[battle]]
id = 32050
name = "ZT_BOSS"
room = "cave"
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


def _edit(old, new, live=None):
    """The sound plan with one thing changed."""
    def make(tmp):
        assert old in SOUND, "the case's own edit no longer applies"
        return _run(tmp, SOUND.replace(old, new, 1), live)
    return make


def _files(files, text=SOUND, others=(), elsewhere=None):
    """The sound plan (or ``text``) with some of the zone's files beside it, and other studies' files (``elsewhere``)."""
    def make(tmp):
        d = _zone(tmp, text)
        for root, some in ((d, files), (tmp / "studies", elsewhere or {})):
            for rel, body in some.items():
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_text(body, encoding="utf-8")
        theirs = [registry.load(_zone(tmp, t, f"other-{n}")) for n, t in enumerate(others)]
        return checks.run(registry.load(d), live={}, others=theirs, repo=tmp)
    return make


def _room(key, body="", who="VIV"):
    name = f"ZT_{key.upper()}"
    model = f'[player]\nmodel = "GEO_MAIN_F0_{who}"\n' if who else ""
    return {f"{name}/{name.lower()}.field.toml": f"[field]\nid = 32000\n{model}{body}"}


def _drawn(key, *rows, doors=True):
    """A ground plan for a room of the sound zone: a plain floor with its doors and arrivals, then ``rows``."""
    base = {"cave": ['P.exit("to_hub", L.door_zone("west", -500, 150, 125)(-800))', 'P.exit("to_hub_after", L.door_zone("west", -500, 150, 125)(-675))',
                     "P.arrival(1, (-300, -500), 0)"]}[key] if doors else []
    return {f"blockout/plans/{key}.py": "\n".join(["import planlib as L", f'P = L.Plan("{key}")', "P.walk.poly(L.rect(-800, -1500, 800, 400))",
                                                   "P.arrival(0, (0, -500), 0)", *base, *rows]) + "\n"}


def _story(scene="", rest=""):
    return {"story.toml": '[story]\ntitle = "Try"\n[[character]]\nname = "Vivi"\n[[character]]\nname = "Quina"\n[[act]]\nid = "I"\ntitle = "One"\n'
                          '[[scene]]\nid = "S01"\nact = "I"\ntitle = "In"\nroom = "ZT_START"\nplayer = "Vivi"\ncast = ["Vivi"]\n'
                          'sets = ["arrived", "flood"]\n' + scene + 'lines = [\n  { who = "Vivi", say = "Um..." },\n]\n' + rest}


OTHER = ('[zone]\ntitle = "O"\nprefix = "OO"\nentry = "a"\n[[room]]\nkey = "a"\nid = 32002\n[[battle]]\nid = 32001\nname = "OO_FIGHT"\n')
CAMP = '[campaign]\nname = "Try"\nmod_folder = "{0}"\nflag_base = {1}\nflags_per_field = {2}\n[[field]]\nname = "{3}"\nid = 32000\n'
BEHIND = '[[room]]\nkey = "well"\nid = 32005\ntitle = "Try, the well"\nexits = { to_cave = ["cave", 3] }\nsubject = "water"\nleader = "vivi"\nsave = true\n'
TWO_STATES = ('[[beat]]\nid = "S01"', '[[room]]\nkey = "hub_last"\nid = 32004\nstate_of = "hub"\nfrom = "flood"\nchanges = "dry again"\nexits = '
                                     '{ to_start = ["start", 1], to_cave = ["cave", 1] }\nleader = "vivi"\n\n[[beat]]\nid = "S01"')

# (what goes wrong, how it is made, the level, words the finding must have)
CASES = [
    # ids, doors, flags
    ("two rooms with one id", _edit("id = 32002", "id = 32001"), "error", "already hub's"),
    ("a battle with a room's id", _edit("id = 32050", "id = 32002"), "error", "already cave's"),
    ("a battle with no name", _edit('name = "ZT_BOSS"\n', ""), "error", "needs an id (a whole number) and a name"),
    ("a battle in no room", _edit('name = "ZT_BOSS"\nroom = "cave"', 'name = "ZT_BOSS"\nroom = "cellar"'), "error", "no room is called 'cellar'"),
    ("an id outside the bands", _edit("id = 32002", "id = 9005"), "error", "outside the bands"),
    ("an id the game has", _edit("id = 32002", "id = 32002", {32002: ("FF9CustomMap", "OTHER_CAVE")}), "error", "is registered in FF9CustomMap as OTHER_CAVE"),
    ("an id another zone has", _files({}, others=[OTHER]), "error", "id 32002 is other-0's room a"),
    ("an id another zone's battle has", _files({}, others=[OTHER]), "error", "id 32001 is other-0's battle OO_FIGHT"),
    ("an id another campaign has", _files({}, elsewhere={"old/campaign.toml": CAMP.format("x", 9000, 8, "OLD_ROOM")}), "error", "id 32000 is OLD_ROOM in"),
    ("nobody has looked in the game", lambda tmp: checks.run(registry.load(_zone(tmp)), live=None, others=[], repo=tmp), "note", "nobody has looked"),
    ("a door to nowhere", _edit('to_cave = ["cave", 1] }\nsubject', 'to_cave = ["cellar", 1] }\nsubject'), "error", "unknown room 'cellar'"),
    ("a door with no way back", _edit('exits = { to_hub = ["hub", 2], to_hub_after = ["hub_after", 2] }', "exits = {}"), "error", "no door back to hub"),
    ("two doors, one entrance", _edit('exits = { to_hub = ["hub", 2]', 'exits = { to_hub = ["hub", 1]'), "error", "entrance 1 is written by both"),
    ("a door that writes entrance 0", _edit('to_start = ["start", 1], to_cave = ["cave", 1] }\nsubject',
                                            'to_start = ["start", 0], to_cave = ["cave", 1] }\nsubject'), "error", "entrance 0 is the default spawn"),
    ("story flags inside the rooms' blocks", _edit("story_flags = 12100", "story_flags = 12010"), "error", "inside the rooms' own blocks"),
    ("no flags at all", _edit("flag_base = 12000\n", ""), "warning", "no flag_base"),
    ("blocks that run into another campaign's", _files({}, elsewhere={"old/campaign.toml": CAMP.format("x", 12000, 8, "OLD")}), "note", "run into old's"),
    ("a shared flag with no number", _edit("index = 12101", 'index = "next"'), "error", "needs a name and an index"),
    ("a shared flag written twice", _edit('name = "flood"\nindex = 12101', 'name = "arrived"\nindex = 12101'), "error", "is written twice"),
    ("two shared flags, one number", _edit("index = 12101", "index = 12100"), "error", "already arrived's"),
    ("a shared flag in a room's block", _edit("index = 12101", "index = 12009"), "error", "lies in the rooms' own blocks"),
    ("a room that numbers a shared flag its own way", _files(_room("cave", '[[flag]]\nname = "flood"\nindex = 12017\n')), "error", "the plan has flood at 12101"),
    ("two rooms that number a flag apart", _files({**_room("cave", '[[flag]]\nname = "x"\nindex = 12016\n'),
                                                    **_room("hub", '[[flag]]\nname = "x"\nindex = 12017\n')}), "error", "has it at"),
    ("a room that uses a shared number for something else", _files(_room("cave", '[[flag]]\nname = "mine"\nindex = 12101\n')), "error", "the plan has flood there"),
    # campaign.toml
    ("a campaign with a room the plan lacks", _files({"campaign.toml": CAMP.format("FF9CustomMap-t", 12000, 8, "ZT_ATTIC")}), "error", "lists ZT_ATTIC"),
    ("a campaign with other flags", _files({"campaign.toml": CAMP.format("FF9CustomMap-t", 12800, 8, "ZT_HUB")}), "error", "flag_base is 12800"),
    ("a campaign that shares the folder", _files({"campaign.toml": CAMP.format("FF9CustomMap", 12000, 8, "ZT_HUB")}), "note", "replaces that whole folder"),
    # the columns
    ("a column nobody reads", _edit('fights = "boss"', 'fight = "boss"'), "warning", "nothing reads 'fight': is it 'fights'?"),
    ("a table nobody reads", _edit("[[show]]", "[[shows]]"), "warning", "nothing reads 'shows': is it 'show'?"),
    ("a fight of no known kind", _edit('fights = "boss"', 'fights = "random"'), "error", "is not \"set\" or \"boss\""),
    ("a camera nobody has", _edit('camera = "cave"', 'camera = "sky"'), "error", "no camera is called sky"),
    ("a kind nobody has", _edit('kind = "cave"', 'kind = "cellar"'), "error", "kind 'cellar' is not one of"),
    ("a room with no title", _edit('title = "Try, the cave"', 'title = "..."'), "warning", "no title"),
    ("nothing to show", _edit('subject = "the way in"', 'subject = "..."'), "warning", "no subject"),
    ("nobody leads", _edit('subject = "the way in"\nleader = "vivi"', 'subject = "the way in"'), "warning", "no leader"),
    ("a wide room for no reason", _edit('wide_because = "crossed four times"', ""), "warning", "no wide_because"),
    # beats
    ("two beats with one id", _edit('id = "S02"', 'id = "S01"'), "error", "two beats have this id"),
    ("a beat in no room", _edit('room = "hub"\nwhat = "They meet', 'room = "attic"\nwhat = "They meet'), "error", "no room is called 'attic'"),
    ("a beat led by somebody else", _edit('room = "start"\nleader = "vivi"\nlight = "morning"', 'room = "start"\nleader = "quina"\nlight = "morning"'), "error",
     "has leader quina"),
    ("a beat at another hour", _edit('room = "start"\nleader = "vivi"\nlight = "morning"', 'room = "start"\nleader = "vivi"\nlight = "night"'), "warning",
     "one picture has one hour"),
    ("a beat before its flag", _edit('needs = ["arrived"]', 'needs = ["bell_heard"]'), "error", "no beat before it sets that"),
    ("a beat in a room that is not there yet", _edit('room = "hub"\nwhat = "They meet', 'room = "hub_after"\nwhat = "They meet'), "warning",
     "is there only after flood"),
    ("a room nothing happens in", _edit('id = "S01"\nroom = "start"', 'id = "S01"\nroom = "hub"'), "note", "what is the room for?"),
    # gaps and pairs
    ("a gap in no room", _edit('room = "cave"\nwhat = "the chasm"', 'room = "well"\nwhat = "the chasm"'), "error", "no room is called 'well'"),
    ("a gap nobody decided on", _edit('cross = "jump"', ""), "error", "say how it is crossed"),
    ("a gap of no width", _edit("width = 1200\n", ""), "error", "needs a width"),
    ("a gap one could jump", _edit("width = 1200", "width = 670"), "warning", "1.3 persons"),
    ("a jump longer than the chasm", _edit("width = 400", "width = 1300"), "warning", "the party jumps 1300"),
    ("a pair with a stranger", _edit('rooms = ["start", "cave"]', 'rooms = ["start", "well"]'), "error", "must name two of this zone's rooms"),
    ("a pair that shows nothing", _edit('what = "the cave\'s mouth, across the marsh"\n', ""), "warning", "say what is seen"),
    ("a pair with no first", _edit('first = "cave"', ""), "warning", "first = which"),
    ("a view of a room that changes", _edit('rooms = ["start", "cave"]', 'rooms = ["start", "hub"]'), "warning", "start shows it and does not change"),
    # later states
    ("a state that changes nothing", _edit('changes = "water stands in the square"', ""), "warning", "say what changes"),
    ("a state nothing brings", _edit('from = "flood"\n', ""), "warning", "which story flag turns the room into this"),
    ("a state whose flag no beat sets", _edit('from = "flood"', 'from = "floodd"'), "warning", "no beat sets the flag floodd"),
    ("a state whose flag no scene sets", _files(_story(), SOUND.replace('from = "flood"', 'from = "floodd"')), "warning",
     "nothing in story.toml sets the flag floodd"),
    ("a door past a later state", _edit(', to_hub_after = ["hub_after", 1] }', " }"), "warning", "start.to_hub (entrance 1). Each needs a second door just behind it"),
    ("two states of one room", _edit(*TWO_STATES), "note", "set at the first change and stays set"),
    # rests
    ("a boss and no save", _edit("save = true\n", ""), "warning", "no save anywhere"),
    ("a boss two doors from the save", _files({}, SOUND.replace("save = true\n", "").replace('subject = "the way in"', 'subject = "the way in"\nsave = true')),
     "warning", "the nearest save is 2 doors away (start)"),
    ("a save behind the boss", _files({}, SOUND.replace("save = true\n", "").replace('to_hub_after = ["hub_after", 2] }', 'to_hub_after = ["hub_after", 2], '
                                                                                     'to_well = ["well", 1] }') + BEHIND), "note", "(well) lies behind it"),
    ("a save the room's file lacks", _files(_room("hub")), "note", "the room's file has none yet"),
    # what the pictures must show
    ("a thing in no room", _edit('[[show]]\nroom = "start"', '[[show]]\nroom = "attic"'), "error", "no room is called 'attic'"),
    ("a thing nobody placed", _edit("at = [0, 300, 0]\n", ""), "note", "nobody has looked whether the game shows it"),
    ("a thing seen from an unknown place", _edit("from = [[0, -500]]", 'from = ["door to_hub"]'), "note", "has no place until start has a plan"),
    ("a thing over the window", _edit("at = [0, 300, 0]", "at = [0, 300, 1500]"), "warning", "the game shows rows"),
    ("a thing beside the window", _edit("at = [0, 300, 0]", "at = [5000, 300, 0]"), "warning", "the game shows columns"),
    ("a thing too small to read", _edit("high = 400", "high = 30"), "warning", "will not read as itself"),
    ("a side nobody has heard of", _edit('faces = "south"', 'faces = "left"'), "error", "is not one of south"),
    ("a thing edge-on", _edit('faces = "south"\nsunlit = true', 'faces = "west"'), "warning", "edge-on"),
    ("a thing from behind", _edit('faces = "south"\nsunlit = true', 'faces = "north"'), "warning", "from behind"),
    ("sun on a side in shade", _edit('faces = "south"\nsunlit = true', 'faces = "southeast"\nsunlit = true'), "warning", "gives that side 7% of its light"),
    ("sun, and no sun decided", _edit("sun = [0.40, 0.50, -0.77]\n", ""), "note", "nobody has looked whether it falls there"),
    # the rooms' files
    ("a room file that draws Zidane", _files(_room("cave", who="")), "error", "has vivi lead here, and zt_cave.field.toml has no [player] model"),
    ("a plan that does not run", _files({"blockout/plans/cave.py": "1 / 0\n"}), "error", "its plan does not run: ZeroDivisionError"),
    ("a plan without a door", _files(_drawn("cave", doors=False)), "error", "the plan draws no door zone for the exit to_hub"),
    ("a plan with a door too many", _files(_drawn("cave", 'P.exit("to_attic", L.door_zone("east", 0, 150, 250)(800))')), "error", "a door to_attic that the zone"),
    ("a plan with nowhere to arrive", _files(_drawn("cave", "del P.arrivals[1]")), "error", "nobody has a place to arrive by entrance 1"),
    ("two doors on one spot", _files(_drawn("cave", 'P.exits["to_hub_after"] = P.exits["to_hub"]')), "error", "to_hub and to_hub_after lie on one spot"),
    ("a pocket", _files(_drawn("cave", "P.walk.ribbon([(700, 0), (1500, 0)], 70, smooth=False)")), "warning", "the last place with room to turn"),
    ("a person inside a look-at's reach", _files(_drawn("cave", 'P.npc("Moss", (300, 0), 0)', 'P.event("stone", L.rect(400, -50, 500, 50))')), "note",
     "Moss stands 150 from the look-at stone"),
    ("placement older than the plan", _files({**_drawn("cave"), "ZT_CAVE/zt_cave.scene.toml": "[player]\nspawn = [9, 9]\n"}), "warning", "is older than the plan"),
    # the story
    ("a scene in a room the plan lacks", _files({"story.toml": _story()["story.toml"].replace("ZT_START", "ZT_ATTIC")}), "error", "plays in ZT_ATTIC"),
    ("a scene with somebody else as the player", _files({"story.toml": _story()["story.toml"].replace('player = "Vivi"', 'player = "Quina"')}), "error",
     "has Quina as the player"),
    ("a scene away from its beat", _files({"story.toml": _story()["story.toml"].replace("ZT_START", "ZT_CAVE")}), "error", "the plan's beat is in start"),
    ("a needed scene one can walk past", _files(_story('starts = "talk"\ntalk_to = "Vivi"\n'), SOUND.replace('sets = ["arrived"]', 'sets = ["arrived"]\nneeded = true')),
     "warning", "they can walk past it"),
    ("a changed line for nobody", _files({**_story(rest='[[line_change]]\nroom = "ZT_CAVE"\nnpc = "Moss"\nafter = "flood"\nsay = "Wet."\n'), **_room("cave")}),
     "warning", "the room has no [[npc]] of that name"),
]


@pytest.mark.parametrize("make,level,words", [c[1:] for c in CASES], ids=[c[0] for c in CASES])
def test_one_fault_is_found_and_named(tmp_path, make, level, words):
    if "plans" in str(make.__closure__ and [c.cell_contents for c in make.__closure__]):
        pytest.importorskip("scipy")
    got = make(tmp_path)
    assert any(f.level == level and words in f.text for f in got), [str(f) for f in got]


def test_no_finding_is_without_a_case(tmp_path, monkeypatch):
    """Every ``Finding(...)`` in checks.py is provoked by a case above: a check that nobody has seen fail is not known to work."""
    pytest.importorskip("scipy")
    said, real = set(), checks.Finding

    def spy(*a):
        said.add(sys._getframe(1).f_lineno)
        return real(*a)
    monkeypatch.setattr(checks, "Finding", spy)
    for n, (_name, make, _level, _words) in enumerate(CASES):
        make(tmp_path / str(n))
    list(checks.check_leaders(registry.load(_unplanned(tmp_path / "old"))))
    calls = [c for c in ast.walk(ast.parse(Path(checks.__file__).read_text(encoding="utf-8"))) if isinstance(c, ast.Call) and getattr(c.func, "id", "") == "Finding"]
    assert len(calls) > 60
    silent = [c.lineno for c in calls if not any(c.lineno <= n <= c.end_lineno for n in said)]
    assert silent == [], f"no case provokes the findings at checks.py lines {silent}"


def _unplanned(tmp):
    """A zone of the older kind (rooms.py, no planning columns) in which one room sets the player's model and one does not."""
    d = tmp / "studies" / "old"
    rows = ", ".join(f'"{k}": {{"id": {n}, "name": "ZT_{k.upper()}", "title": "{k}", "kind": "exterior", "camera": "ext", "mood": [], "exits": {{}}}}'
                     for n, k in ((32000, "a"), (32001, "b")))
    for rel, body in {"blockout/rooms.py": f'CAMERAS = {{"ext": {{"pitch": 28.0}}}}\nROOMS = {{{rows}}}\n', **_room("a"), **_room("b", who="")}.items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(body, encoding="utf-8")
    return d


def test_one_room_of_the_older_kind_that_forgets_the_leader(tmp_path):
    got = list(checks.check_leaders(registry.load(_unplanned(tmp_path))))
    assert [(f.level, f.where) for f in got] == [("error", "b")] and "draws Zidane" in got[0].text


def test_a_view_that_goes_one_way_only_asks_the_room_that_looks(tmp_path):
    seen = SOUND.replace('rooms = ["start", "cave"]', 'rooms = ["hub", "start"]').replace('first = "cave"', 'first = "hub"\none_way = true')
    assert any("start shows it and does not change" in f.text for f in _run(tmp_path, seen))
    assert not any("does not change" in f.text for f in _run(tmp_path, seen.replace("one_way = true", 'one_way = true\nunseen = ["flood"]')))
    looks = seen.replace('rooms = ["hub", "start"]', 'rooms = ["start", "hub"]')
    assert not any("does not change" in f.text for f in _run(tmp_path, looks))


def test_a_room_only_a_scene_reaches_and_a_room_without_flags(tmp_path):
    shut = SOUND.replace(', to_hub_after = ["hub_after", 1] }', " }").replace(', to_hub_after = ["hub_after", 2] }', " }")
    assert any("second door just behind it" in f.text for f in _run(tmp_path, shut))
    assert not any("second door" in f.text for f in _run(tmp_path, shut.replace('from = "flood"', 'from = "flood"\nby_scene = true')))
    full = SOUND.replace("story_flags = 12100", "story_flags = 12024").replace("index = 12100", "index = 12024").replace("index = 12101", "index = 12025")
    assert any("inside the rooms' own blocks (12000-12031)" in f.text for f in _run(tmp_path, full))
    late = full.replace('from = "flood"', 'from = "flood"\nno_flags = true')
    assert not [str(f) for f in _run(tmp_path, late) if f.level == "error"]
    z = registry.load(_zone(tmp_path, late))
    assert z.flag_span == (12000, 12023) and z.flag_window("hub_after") is None and z.flag_window("cave") == (12016, 12023)


def test_sun_is_promised_only_where_it_falls(tmp_path):
    away = SOUND.replace("sun = [0.40, 0.50, -0.77]", "sun = [0.30, -0.55, -0.78]")        # it travels south: that face is in its own shade
    assert any("is promised sun" in f.text for f in _run(tmp_path, away))
    weak = SOUND.replace("sun = [0.40, 0.50, -0.77]", "sun = [0.55, 0.30, -0.78]")         # Highgale's: 30% on a south wall was not enough
    assert any("gives that side 30% of its light" in f.text for f in _run(tmp_path, weak))
    assert [round(views.sun_on((0.55, 0.30, -0.78), f), 2) for f in ("up", "west", "south", "east", "north", "southwest")] == [0.78, 0.55, 0.30, 0.0, 0.0, 0.60]
    with pytest.raises(registry.ZoneError, match="its last number is below 0"):
        _run(tmp_path, SOUND.replace("sun = [0.40, 0.50, -0.77]", "sun = [0.40, 0.50, 0.77]"))


def test_a_side_face_is_a_line_in_the_middle_and_shows_at_the_end_of_a_wide_canvas():
    """The captain's door on Highgale's Drill Yard is in an east side, 1,500 west of the middle, and can be read."""
    eye = views.Eye(registry.CAMERAS["ext_wide"])
    assert eye.turned("east", (0, 0, 0)) < views.EDGE_ON < eye.turned("east", (-2000, 0, 0))
    assert eye.turned("south", (0, 0, 0)) > 0.8 and eye.turned("east", (2000, 0, 0)) < 0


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
    first = registry.read_toml(z.file("start", "toml"))                         # the door to a room that changes: shut and open by one flag
    assert [(g["name"], g.get("requires_flag_clear"), g.get("requires_flag")) for g in first["gateway"]] == [("to_hub", "flood", None), ("to_hub_after", None, "flood")]
    assert first["flag"] == [{"name": "flood", "index": 12101}]
    assert "S.sun(direction=(0.4, 0.5, -0.77)" in z.file("start", "scene").read_text(encoding="utf-8")
    assert registry.read_toml(z.file("cave", "toml"))["player"]["model"] == "GEO_MAIN_F0_VIV"
    assert scaffold.make_rooms(z) == []                                          # a second run writes nothing
    mine = z.file("cave", "plan")
    mine.write_text("# mine\n", encoding="utf-8")
    scaffold.make_rooms(z)
    assert mine.read_text(encoding="utf-8") == "# mine\n"


def test_a_door_without_a_numbered_flag_is_written_switched_off(tmp_path):
    z = registry.load(_zone(tmp_path, SOUND.replace("index = 12101", 'index = 0', 1).replace('name = "flood"\nindex = 0', 'name = "other"\nindex = 12101')))
    text = scaffold.field_toml(z, "start")
    assert "gateway" not in registry.tomllib.loads(text) and "switched off until the flag has a number" in text
    two = registry.load(_zone(tmp_path, SOUND.replace(*TWO_STATES, 1).replace("to_hub_after = [\"hub_after\", 1] }", "to_hub_after = [\"hub_after\", 1], to_hub_last = "
                                                                             "[\"hub_last\", 1] }", 1)))
    text = scaffold.field_toml(two, "start")
    assert "gateway" not in registry.tomllib.loads(text) and "a flag of its own that the next change clears" in text


def test_two_doors_behind_each_other_share_no_ground():
    L = checks.planlib()
    old, new = L.door_zone("west", -500, 150, 125)(-800), L.door_zone("west", -500, 150, 125)(-675)
    assert checks._meet(old, old) and not checks._meet(old, new)
    assert checks._meet(old, L.door_zone("west", -400, 150, 250)(-800))
    slant = [(-700, -300), (-500, -300), (-400, -200), (-600, -200)]
    assert not checks._meet(old, slant) and checks._meet(new, [(-650, -500), (-600, -450), (-650, -400), (-700, -450)])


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
        if key == "start":                                                       # walking west, he comes to the room as it was first
            assert checks._mid(P.exits["to_hub"])[0] > checks._mid(P.exits["to_hub_after"])[0]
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


def test_a_later_state_may_use_its_base_rooms_entrance_in_highgales_table(monkeypatch):
    """blockout/rooms.py stopped the neighbors from wiring as soon as a later state was given its row."""
    spec = importlib.util.spec_from_file_location("_hg_rooms", ROOT / "studies" / "aerie-campaign" / "blockout" / "rooms.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    before = {k: mod.incoming(k) for k in mod.ORDER}
    mod.ROOMS["yard_h"] = {**mod.ROOMS["yard"], "id": 31714, "name": "HG_YARD_H", "state_of": "yard"}
    assert {k: mod.incoming(k) for k in before} == before
    mod.ROOMS["yard_h"].pop("state_of")
    with pytest.raises(ValueError, match="entrance 2 is written by both"):
        mod.incoming("gate")


def test_people_are_known_by_name_and_strangers_refused():
    assert [sizes.model(n) for n in ("Quina", "geo_npc_f0_buc", "old_man")] == ["GEO_MAIN_F0_KUI", "GEO_NPC_F0_BUC", "GEO_NPC_F0_JJY"]
    with pytest.raises(registry.ZoneError, match="nobody is called"):
        sizes.model("the ferryman's aunt")


def test_a_scene_counts_as_wired_by_its_id_and_title():
    text = ('# S01 "In" is a remark at the top of the file\n\n[field]\nid = 1\n\n# S08 "Red cloth", the fight, and S09 "The flock scatters". Not staged yet: her part\n'
            '# of S15.\n[[cutscene]]\nonce = false\n\n[[npc]]\n# S10 "Cut" is spoken of here\nname = "x"\n')
    assert status._wired(text, ["S01", "S08", "S09", "S10", "S15"]) == ["S08", "S09"]


def test_status_names_the_work_that_only_another_branch_has(tmp_path):
    import subprocess
    d = _zone(tmp_path)

    def git(*a):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)
    git("init", "-b", "main")
    git("add", ".")
    git("commit", "-m", "the plan")
    git("checkout", "-b", "elsewhere")
    (d / "README.md").write_text("more\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-m", "the boss's entrance")
    git("checkout", "main")
    z = registry.load(d)
    assert [(b, s) for _sha, _day, b, s in status.elsewhere(z)] == [("elsewhere", "the boss's entrance")]
    assert "elsewhere: the boss's entrance" in status.table(z, {})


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
