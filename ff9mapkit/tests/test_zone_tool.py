"""tools/zone.py: a zone's plan as data, and the faults a program can see in it (the skill planning-ff9-zones).

A check that cannot fail is worth nothing, so each one is held from both sides: a sound plan raises nothing above a note, and the
same plan with ONE thing wrong raises the finding that names it. ``test_no_finding_is_without_a_case`` reads checks.py and fails
when a finding is added that no case here provokes. The narrow-way check is held on floors with a known answer, because a limit
raised for one reading silenced it on the very floor that had trapped a walker.
"""
import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
if not (TOOLS / "zonekit").is_dir():
    pytest.skip("tools/zonekit is not part of this checkout", allow_module_level=True)
if str(TOOLS) not in sys.path:
    sys.path.append(str(TOOLS))

from zonekit import borrow, builders, checks, registry, scaffold, sizes, sketch, status, views  # noqa: E402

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
exits = { to_hub = ["hub", 1] }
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
exits = { to_hub = ["hub", 2] }
subject = "the boss's ground"
leader = "vivi"
fights = "boss"

[[room]]
key = "hub_after"
id = 32003
state_of = "hub"
from = "flood"
changes = "water stands in the square"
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
does = "asks round"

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


def _live(old, new):
    """What the sound plan's (id, name) pairs find in the game."""
    return _edit(old, new, {32002: [("FF9CustomMap", "ZT_CAVE"), ("FF9CustomMap-x", "OTHER_CAVE")]})


def _twice(first="flood", second="dawn"):
    """The sound plan with a hub that changes a second time: the later room stands first in the table, and the beats say which flag comes first."""
    text = SOUND.replace('[[room]]\nkey = "hub_after"', '[[room]]\nkey = "hub_last"\nid = 32004\nstate_of = "hub"\nfrom = "dawn"\nchanges = "dry again"\nleader = "vivi"\n\n'
                         '[[room]]\nkey = "hub_after"', 1)
    text = text.replace('sets = ["flood"]', f'sets = ["{first}"]').replace('[[beat]]\nid = "S04"', f'[[beat]]\nid = "S05"\nroom = "cave"\nsets = ["{second}"]\nwhat = "On."\n\n[[beat]]\nid = "S04"')
    return text.replace("[[battle]]", '[[flag]]\nname = "dawn"\nindex = 12102\n\n[[battle]]', 1)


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


IDS = {"start": 32000, "hub": 32001, "cave": 32002, "hub_after": 32003, "a": 32000, "b": 32001}


def _room(key, body="", who="VIV", field=""):
    name = f"ZT_{key.upper()}"
    model = f'[player]\nmodel = "GEO_MAIN_F0_{who}"\n' if who else ""
    return {f"{name}/{name.lower()}.field.toml": f"[field]\n{field or f'id = {IDS[key]}'}\n{model}{body}"}


def _drawn(key, *rows, doors=True):
    """A ground plan for a room of the sound zone: a plain floor with its doors and arrivals, then ``rows``."""
    base = ['P.exit("to_hub", L.door_zone("west", -500, 150, 250)(-800))', "P.arrival(1, (-300, -500), 0)"] if doors else []
    return {f"blockout/plans/{key}.py": "\n".join(["import planlib as L", f'P = L.Plan("{key}")', "P.walk.poly(L.rect(-800, -1500, 800, 400))",
                                                   "P.arrival(0, (0, -500), 0)", *base, *rows]) + "\n"}


def _story(scene="", rest=""):
    return {"story.toml": '[story]\ntitle = "Try"\n[[character]]\nname = "Vivi"\n[[character]]\nname = "Quina"\n[[act]]\nid = "I"\ntitle = "One"\n'
                          '[[scene]]\nid = "S01"\nact = "I"\ntitle = "In"\nroom = "ZT_START"\nplayer = "Vivi"\ncast = ["Vivi"]\n'
                          'sets = ["arrived", "flood"]\n' + scene + 'lines = [\n  { who = "Vivi", say = "Um..." },\n]\n' + rest}


def _scene(sid, room, *sets):
    """One more scene for ``_story``'s ``rest``."""
    return (f'[[scene]]\nid = "{sid}"\nact = "I"\ntitle = "a"\nroom = "ZT_{room.upper()}"\nplayer = "Vivi"\ncast = ["Vivi"]\nsets = [{", ".join(chr(34) + f + chr(34) for f in sets)}]\n'
            'lines = [{ who = "Vivi", say = "Um..." }]\n')


def _cp1252(tmp):
    """A file as Windows PowerShell's Set-Content writes it: the curly apostrophe is one byte."""
    d = _zone(tmp)
    f = d / "ZT_HUB" / "zt_hub.field.toml"
    f.parent.mkdir(parents=True)
    f.write_bytes("[field]\nid = 32001\n# the hub\u2019s\n".encode("cp1252"))
    return checks.run(registry.load(d), live={}, others=[], repo=tmp)


FLOOD = '[[flag]]\nname = "flood"\nindex = 12101\n'
ROPE = '[[flag]]\nname = "rope"\nindex = 12010\n'                                  # a flag that no beat sets: a chest gives the rope
HOLE = SOUND.replace('exits = { to_hub = ["hub", 1] }', 'exits = { to_hub = ["hub", 1], to_hole = ["hub_after", 5] }')
TURNS = FLOOD + '[[gateway]]\nname = "to_hub"\nlater = [{ requires_flag = "flood", to = 32003 }]\n'
OTHER = ('[zone]\ntitle = "O"\nprefix = "OO"\nentry = "a"\n[[room]]\nkey = "a"\nid = 32002\n[[battle]]\nid = 32001\nname = "OO_FIGHT"\n')
NEAR = '[zone]\ntitle = "O"\nprefix = "ZT"\nentry = "hub"\nflag_base = 12100\n[[room]]\nkey = "hub"\nid = 32900\n'
CAMP = '[campaign]\nname = "Try"\nmod_folder = "{0}"\nflag_base = {1}\nflags_per_field = {2}\n[[field]]\nname = "{3}"\nid = 32000\n'
BEHIND = '[[room]]\nkey = "well"\nid = 32005\ntitle = "Try, the well"\nexits = { to_cave = ["cave", 3] }\nsubject = "water"\nleader = "vivi"\nsave = true\n'
TWO_STATES = ('[[beat]]\nid = "S01"', '[[room]]\nkey = "hub_last"\nid = 32004\nstate_of = "hub"\nfrom = "flood"\nchanges = "dry again"\nleader = "vivi"\n\n'
                                     '[[beat]]\nid = "S01"')

# (what goes wrong, how it is made, the level, words the finding must have)
CASES = [
    # ids, doors, flags
    ("two rooms with one id", _edit("id = 32002", "id = 32001"), "error", "already hub's"),
    ("a battle with a room's id", _edit("id = 32050", "id = 32002"), "error", "already cave's"),
    ("a battle with no name", _edit('name = "ZT_BOSS"\n', ""), "error", "needs an id (a whole number) and a name"),
    ("a battle in no room", _edit('name = "ZT_BOSS"\nroom = "cave"', 'name = "ZT_BOSS"\nroom = "cellar"'), "error", "no room is called 'cellar'"),
    ("an id outside the bands", _edit("id = 32002", "id = 9005"), "error", "outside the bands"),
    ("an id the game has", _live("id = 32002", "id = 32002"), "error", "is registered in FF9CustomMap-x as OTHER_CAVE"),
    ("two rooms of one name", _edit('state_of = "hub"', 'state_of = "hub"\nname = "ZT_Hub"'), "error", "and so is hub: they would share one folder"),
    ("a room named as another zone's", _files({}, others=[NEAR]), "error", "is called ZT_HUB, and so is other-0's hub"),
    ("an id another zone has", _files({}, others=[OTHER]), "error", "id 32002 is other-0's room a"),
    ("an id another zone's battle has", _files({}, others=[OTHER]), "error", "id 32001 is other-0's battle OO_FIGHT"),
    ("an id another campaign has", _files({}, elsewhere={"old/campaign.toml": CAMP.format("x", 9000, 8, "OLD_ROOM")}), "error", "id 32000 is OLD_ROOM in"),
    ("nobody has looked in the game", lambda tmp: checks.run(registry.load(_zone(tmp)), live=None, others=[], repo=tmp), "note", "nobody has looked"),
    ("a door to nowhere", _edit('to_cave = ["cave", 1] }\nsubject', 'to_cave = ["cellar", 1] }\nsubject'), "error", "unknown room 'cellar'"),
    ("a door with no way back", _edit('exits = { to_hub = ["hub", 2] }', "exits = {}"), "error", "no door back to hub"),
    ("a room that comes back without its doors", _files({}, SOUND.replace('changes = "water stands', 'exits = { to_cave = ["cave", 1] }\nchanges = "water stands')
                                                            .replace('room = "cave"\nneeds = ["arrived"]', 'room = "start"\nneeds = ["arrived"]')), "warning",
     "start.to_hub: hub_after, where it leads once flood is set, has no door back to start"),
    ("a second door to what the room becomes", _edit('exits = { to_hub = ["hub", 1] }', 'exits = { to_hub = ["hub", 1], to_hub_after = ["hub_after", 1] }'), "error",
     "start.to_hub_after: is one door too many. start.to_hub leads to hub_after by itself once flood is set"),
    ("a door into what comes later", _files({}, HOLE), "note",
     "the door to_hole leads to hub_after, which is there only once flood is set: `zone.py rooms` writes it shut until then. If a door to hub stands there from the start, name hub"),
    ("a door that is open too early", _files(_room("start", TURNS), HOLE), "error", "the door to_hole is open while flood is not set, and leads to hub_after, which is not there then"),
    ("two doors, one entrance", _edit('exits = { to_hub = ["hub", 2]', 'exits = { to_hub = ["hub", 1]'), "error", "entrance 1 is written by both"),
    ("two doors of one room, one entrance", _edit('exits = { to_hub = ["hub", 1] }', 'exits = { to_hub = ["hub", 1], to_hub_b = ["hub", 1] }'), "error",
     "entrance 1 is written by both start.to_hub and start.to_hub_b"),
    ("a room no door leads to", _edit('exits = { to_hub = ["hub", 1] }', "exits = {}"), "error", "no way from the entry (start) to: hub"),
    ("a door that writes entrance 0", _edit('to_start = ["start", 1], to_cave = ["cave", 1] }\nsubject',
                                            'to_start = ["start", 0], to_cave = ["cave", 1] }\nsubject'), "error", "entrance 0 is the default spawn"),
    ("story flags inside the rooms' blocks", _edit("story_flags = 12100", "story_flags = 12010"), "error", "inside the rooms' own blocks"),
    ("no flags at all", _edit("flag_base = 12000\n", ""), "warning", "no flag_base"),
    ("two rooms with the same flags", _edit('[[room]]\nkey = "cave"\n', '[[room]]\nkey = "den"\nid = 32009\nflags = 12057\n\n[[room]]\nkey = "cave"\nflags = 12050\n'),
     "error", "has the flags 12050-12057, and some of them are also of den"),
    ("a room with the same flags twice", _edit('key = "cave"\n', 'key = "cave"\nflags = [12030, 12034]\n'), "error", "some of them are its own already"),
    ("flags among the moogles' letters", _edit("flag_base = 12000", "flag_base = 8512"), "error", "(8512-8543) leave the flags a campaign may use, 8712 to 14663"),
    ("shared flags among the kit's own", _edit("index = 12101", "index = 14700"), "error", "the shared flags (12100-14700) leave"),
    ("flags another zone has", _files({}, others=[NEAR]), "warning", "run into other-0's, the rooms' blocks (12100-12107)"),
    ("blocks that run into another campaign's", _files({}, elsewhere={"old/campaign.toml": CAMP.format("x", 12000, 8, "OLD")}), "note", "run into old's"),
    ("a shared flag with no number", _edit("index = 12101", 'index = "next"'), "error", "needs a name and an index"),
    ("a shared flag written twice", _edit('name = "flood"\nindex = 12101', 'name = "arrived"\nindex = 12101'), "error", "is written twice"),
    ("two shared flags, one number", _edit("index = 12101", "index = 12100"), "error", "already arrived's"),
    ("one flag in two spellings", _edit('sets = ["flood"]', 'sets = ["Flood"]'), "error", "is also written Flood: write it one way everywhere"),
    ("a shared flag in a room's block", _edit("index = 12101", "index = 12009"), "error", "lies in the rooms' own blocks"),
    ("a room that numbers a shared flag its own way", _files(_room("cave", '[[flag]]\nname = "flood"\nindex = 12017\n')), "error", "the plan has flood at 12101"),
    ("two rooms that number a flag apart", _files({**_room("cave", '[[flag]]\nname = "x"\nindex = 12050\n'),
                                                    **_room("hub", '[[flag]]\nname = "x"\nindex = 12051\n')}), "error", "has it at"),
    ("one number under two names", _files({**_room("cave", '[[flag]]\nname = "x"\nindex = 12050\n'),
                                           **_room("hub", '[[flag]]\nname = "y"\nindex = 12050\n')}), "error", "one number is one flag"),
    ("a flag in nobody's block", _files(_room("cave", '[[flag]]\nname = "mine"\nindex = 12050\n')), "error", "uses the flag 12050 (mine), which lies in no room's block"),
    ("a room's file that still names its old block", _files(_room("cave", "# This room's own flags are 12000-12007; none used yet.\n")), "warning",
     "says that this room's own flags are 12000-12007, and the plan gives it 12016-12023"),
    ("a room that uses a shared number for something else", _files(_room("cave", '[[flag]]\nname = "mine"\nindex = 12101\n')), "error", "the plan has flood there"),
    # campaign.toml
    ("a campaign file with a merge mark in it", _files({"campaign.toml": "<<<<<<< HEAD\n"}), "error", "cannot be read"),
    ("a campaign file of ours that is older than the plan", _files({"campaign.toml": scaffold.GENERATED + "\n"}), "warning", "is older than the plan: py tools/zone.py rooms"),
    ("a campaign with a room the plan lacks", _files({"campaign.toml": CAMP.format("FF9CustomMap-t", 12000, 8, "ZT_ATTIC")}), "error", "lists ZT_ATTIC"),
    ("a campaign with another id", _files({"campaign.toml": CAMP.format("FF9CustomMap-t", 12000, 8, "ZT_HUB")}), "error", "has ZT_HUB at id 32000, and the plan at 32001"),
    ("a campaign that starts elsewhere", _files({"campaign.toml": CAMP.format("FF9CustomMap-t", 12000, 8, "ZT_START").replace("[[field]]", 'entry_field = "ZT_HUB"\n[[field]]')}),
     "error", "entry_field is ZT_HUB, and the plan starts in ZT_START"),
    ("a campaign with other flags", _files({"campaign.toml": CAMP.format("FF9CustomMap-t", 12800, 8, "ZT_HUB")}), "error", "flag_base is 12800"),
    ("a campaign that gives a room other flags", _files({"campaign.toml": CAMP.format("FF9CustomMap-t", 12800, 8, "ZT_START") + "flags = 12400\n"}), "error",
     "has ZT_START's story flags from 12400 on, and the plan from 12000. Write flags = 12400 into the room's row of the plan: a save holds those"),
    ("a campaign that shares the folder", _files({"campaign.toml": CAMP.format("FF9CustomMap", 12000, 8, "ZT_HUB")}), "note", "replaces that whole folder"),
    # the rooms' logic files
    ("a room file with a slip in it", _files(_room("cave", body="x = \n")), "error", "zt_cave.field.toml cannot be read: Invalid value"),
    ("a room file with an old id", _files(_room("cave", field="id = 32009")), "error", "has the id 32009, and the plan 32002"),
    ("a room file with an old title", _files(_room("cave", field='title = "The Hole"')), "warning", "has the title 'The Hole'"),
    ("a room built under nobody's sun", _files({"blockout/scenes/start.py": ""}, SOUND.replace("sun = [0.40, 0.50, -0.77]\n", "")), "warning", "the light is Highgale's"),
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
    ("a beat in a room that is no longer there", _edit('room = "hub_after"\nlight = "evening"', 'room = "hub"'), "warning", "plays in hub, which has been hub_after since flood was set"),
    ("beats in which the player only watches", _edit('\ndoes = "asks round"', ""), "note", "nobody says what the player does"),
    ("a placement file with a merge mark in it", _files({**_drawn("start"), "ZT_START/zt_start.scene.toml": "<<<<<<< HEAD\n"}), "error", "zt_start.scene.toml cannot be read"),
    ("a person the logic file does not know", _files({**_drawn("start", 'P.npc("Moss", (300, -900), 0)'), **_room("start", TURNS)}), "error",
     "the plan places the person Moss, and zt_start.field.toml has no [[npc]] of that name"),
    ("a person the ground plan does not place", _files({**_drawn("start"), **_room("start", TURNS + '[[npc]]\nname = "Moss"\npreset = "old_man"\n')}), "error",
     "has a [[npc]] Moss that the plan does not place"),
    ("a floor that is too narrow everywhere", _files({"blockout/plans/start.py": 'import planlib as L\nP = L.Plan("start")\nP.walk.poly(L.rect(-80, -1500, 80, 400))\n'
                                                                                  "P.arrival(0, (0, -500), 0)\n"}), "warning", "nowhere wide enough to turn round in"),
    ("a thing sunk in a floor that was raised", _files(_drawn("start", "P.terrace(L.rect(-300, 100, 300, 400), 150)")), "warning",
     "its foot stands at 0, and the floor of start lies at 150 there"),
    ("a look-at on the very rim", _files(_drawn("start", 'P.event("well", L.rect(740, -400, 790, -300))')), "warning", "within 80 of the floor's edge"),
    ("random fights out of four the plan does not know", _files(_room("cave", "[encounter]\nscenes = [31999, 31999, 31998, 31998]\n")), "error", "starts the battle 31998"),
    ("a gate that waits for a name its file does not have", _files(_room("start", TURNS.removeprefix(FLOOD))), "error",
     "the kit cannot load zt_start.field.toml: unknown flag name 'flood'"),
    ("a person who waits for a name the file does not have", _files(_room("start", TURNS + '[[npc]]\nname = "Moss"\npreset = "old_man"\nrequires_flag = "floood"\n')), "error",
     "the kit cannot load zt_start.field.toml: unknown flag name 'floood'"),
    ("a door row in one bracket", _files(_room("start", TURNS.replace("[[gateway]]", "[gateway]"))), "error",
     "zt_start.field.toml writes [gateway] for [[gateway]]: the kit cannot use a file like that"),
    ("a player in two brackets", _files({f: t.replace("[player]", "[[player]]") for f, t in _room("start", TURNS).items()}), "error", "writes [[player]] for [player]"),
    ("a room file that is not UTF-8", _cp1252, "error", "zt_hub.field.toml cannot be read: 'utf-8' codec can't decode byte 0x92"),
    ("a leader written as a number", _files(_room("start", '[player]\nmodel = 5489\n' + TURNS, who=None)), "error", "makes the player GEO_MAIN_F0_STN"),
    ("a misspelled word in a camera of the zone's own", _edit("[[gap]]", "[camera.near]\npitch = 20\ndistanse = 4000\n[[gap]]"), "warning",
     "nothing reads 'distanse': is it 'distance'?"),
    ("a beat too early, with the script written", _files(_story(), SOUND.replace('what = "They meet the keeper."', 'what = "They meet the keeper."\nneeds = ["flood"]')), "error",
     "needs flood, and no beat before it sets that"),
    ("files of a room that is gone", _files({"blockout/plans/well.py": "", "ZT_WELL/zt_well.field.toml": ""}), "warning",
     "no room or battle of the plan owns blockout/plans/well.py, ZT_WELL"),
    ("a gate on a door that is gone", _files(_room("start", TURNS + '[[gateway]]\nname = "to_well"\nrequires_flag = "flood"\n')), "error",
     "has a [[gateway]] to_well that is no door of this room"),
    ("a fight the plan does not know", _files(_room("cave", '[[cutscene]]\nsteps = [{ battle = 31999 }]\n[encounter]\nscene = 22\n')), "error",
     "starts the battle 31999, and the plan has "),
    ("a flag by its number, out of another room's block", _files(_room("hub", "[[event]]\nflag = 12001\n")), "error", "uses the flag 12001, which lies in the block of start"),
    ("a flag out of another room's block", _files(_room("hub", '[[flag]]\nname = "mine"\nindex = 12001\n')), "error", "which lies in the block of start"),
    ("a view from a height where there is no floor", _files(_drawn("start"), SOUND.replace("from = [[0, -500]]", "from = [[0, -500, 300]]")), "warning",
     "do not lie on its floor: (0, -500, 300), and the floor stands at 0"),
    ("a floor that runs off the picture", _files(_drawn("start", "P.walk.poly(L.rect(-3000, -1500, 3000, 400))")), "warning", "leaves the painted canvas"),
    ("a look-at nobody can stand in", _files(_drawn("start", 'P.event("well", L.rect(2000, 2000, 2100, 2100))')), "warning", "the look-at well lies off the floor"),
    ("two halves of a room joined by a crack", _files(_drawn("start", "P.walk.cut_poly(L.rect(-100, -1600, 100, -560))", "P.walk.cut_poly(L.rect(-100, -440, 100, 500))")),
     "warning", "the only way is narrower than 200"),
    ("a door that never turns", _files({**_room("start"), **_room("hub_after")}), "error",
     "these doors do not lead here yet once flood is set: start.to_hub. Each takes, in the field.toml of the room it stands in, a [[gateway]] row with its name and later = [{ requires_flag = \"flood\", "
     "to = 32003 }], and a [[flag]] row for flood"),
    ("a door to a later room that is not built", _files(_room("start")), "note", "when it is built, these doors must turn to it: start.to_hub. Each takes"),
    ("a door that turns to a room nobody has made", _files(_room("start", TURNS)), "note", "these doors turn to it once flood is set, and it has no files yet: start.to_hub"),
    ("a door that turns to another entrance", _files(_room("start", TURNS.replace("to = 32003", "to = 32003, entrance = 2"))), "error",
     "the door to_hub leads to hub_after by entrance 2 in zt_start.field.toml, and to hub by 1"),
    ("a row that the plan has done with", _files(_room("start", TURNS), SOUND.replace('from = "flood"', 'from = "flood"\nby_scene = true')), "error",
     "the door to_hub leads to hub_after in zt_start.field.toml when the plan has it lead to hub (flood set). Take its `later` rows out"),
    ("a gate that the changed room forgot", _files({**_room("hub", ROPE + '[[gateway]]\nname = "to_cave"\nrequires_flag = "rope"\n'), **_room("hub_after")}), "warning",
     "the door to_cave stands open here, and zt_hub.field.toml shuts it (requires_flag = 'rope'): a later room has the old room's doors and not their gates"),
    ("a flag row without a number", _files(_room("start", '[[flag]]\nname = "flood"\n')), "error", "the kit cannot load zt_start.field.toml: [[flag]] #0: needs both `name` and `index`"),
    ("a door that turns by another flag", _files(_room("start", TURNS.replace('requires_flag = "flood"', "requires_flag = 12005"))), "error",
     "the door to_hub leads to hub in zt_start.field.toml when the plan has it lead to hub_after (flood set). It takes later = [{ requires_flag = \"flood\", to = 32003 }]"),
    ("a door that turns behind the plan's back", _files(_room("hub", FLOOD + '[[gateway]]\nname = "to_cave"\nlater = [{ requires_flag = "flood", to = 32009 }]\n')), "error",
     "the door to_cave turns to 32009 by flood in zt_hub.field.toml, and no room has that id: whoever takes it by then lands in nothing. Take the row out"),
    ("a door that turns to another place", _files(_room("hub", FLOOD + '[[gateway]]\nname = "to_cave"\nlater = [{ requires_flag = "flood", to = 32000 }]\n')), "warning",
     "the door to_cave turns to 32000 by flood in zt_hub.field.toml, and the plan does not know of it. So nobody checks"),
    ("a door that turns to another zone's room", _files(_room("hub", FLOOD + '[[gateway]]\nname = "to_cave"\nlater = [{ requires_flag = "flood", to = 32055 }]\n'),
                                                         others=[OTHER.replace("32002", "32055").replace("32001", "32056")]), "warning",
     "the door to_cave turns to 32055 by flood in zt_hub.field.toml, and the plan does not know of it"),
    ("a door that turns by a flag the story does not tell of", _files(_room("start", ROPE + TURNS.replace("}]", '}, { requires_flag = "rope", to = 32003 }]'))), "warning",
     "the door to_hub turns to hub_after by rope in zt_start.field.toml, and in the plan that room is there by flood"),
    ("a door that changes the flag it turns by", _files(_room("cave", TURNS.replace("later", 'set_flags = [{ flag = "flood", value = 1 }]\nlater'))), "error",
     "the door to_hub changes the story's flags in zt_cave.field.toml (set_flags), and a door does that after it has chosen its way: whoever takes it comes into hub, which is hub_after by then"),
    ("a door that only the file knows", _files(_room("start", TURNS + '[[gateway]]\nname = "crack"\nto = 32002\nentrance = 1\nzone = [[0, 0], [9, 0], [9, 9], [0, 9]]\n')), "warning",
     "zt_start.field.toml has a door of its own (crack) to 32002, which is cave: the plan does not have it"),
    ("a door that only the file knows, to nowhere", _files(_room("start", TURNS + "[[gateway]]\nto = 32077\nentrance = 1\nzone = [[0, 0], [9, 0], [9, 9], [0, 9]]\n")), "error",
     "zt_start.field.toml has a door of its own to 32077, and no room has that id"),
    ("a gate that nobody opens any more", _files({**_room("start", TURNS), **_room("hub", ROPE + '[[gateway]]\nname = "to_cave"\nrequires_flag = "rope"\n'), **_room("cave", TURNS),
                                                   **_room("hub_after")}), "warning", "the door to_cave waits for rope, and no beat, no scene and no room's file sets that: it never opens"),
    ("a flag that nobody clears", _files({**_room("start", TURNS + '[[cutscene]]\nset_flags = [{ flag = 12100 }]\nsteps = []\n'), **_room("hub"), **_room("cave", TURNS), **_room("hub_after")}, SOUND.replace('light = "evening"\nwhat', 'clears = ["arrived"]\nwhat')),
     "warning", "the beat S04 (hub_after) clears it, says the plan, and no room's file does: it stays set for good. Clear it where that beat plays"),
    ("a scene that stayed behind in the room as it was", _files({**_room("hub", '[[cutscene]]\nflag = "mended"\nsteps = []\n'), **_room("hub_after")}, SOUND.replace(
        'light = "evening"\nwhat', 'sets = ["mended"]\nwhat')), "warning", "is set in hub_after, says the plan, and zt_hub.field.toml sets it instead. A scene does not move with its beat"),
    ("a flag that another room's file sets as well", _files(_room("start", TURNS + '[[cutscene]]\nset_flags = [{ flag = "flood" }]\nsteps = []\n')), "warning",
     "is set by the beat S03 (cave), says the plan, and zt_start.field.toml sets it too. The doors are judged by the plan"),
    ("a chest that has another flag in the changed room", _files({**_room("hub", ROPE), **_room("hub_after", ROPE.replace("12010", "12026"))}), "warning",
     "calls 12026 the flag rope, and hub has it at 12010: a chest, a scene or a gate that a room and its later state both have is one thing and keeps its number"),
    ("a changed room's file that was copied", _files(_room("hub_after", "# This room's own flags are 12008-12015.\n")), "warning",
     "it is a copy of hub's. Change that line. A chest, a find or a scene that both rooms have keeps its flag"),
    ("a changed room's file with the block of another room", _files(_room("hub_after", "# This room's own flags are 12000-12007.\n")), "warning",
     "change that line, and every flag the room took from the old block"),
    ("a scene that goes back to the room as it was", _files(_room("cave", FLOOD + '[[cutscene]]\nthen_warp = 32001\nthen_entrance = 2\nset_flags = [{ flag = "flood" }]\nsteps = []\n')),
     "warning", "a scene of zt_cave.field.toml leads to hub, which is hub_after by then: write 32003. A scene does not turn as a door does"),
    ("a scene that leads to no room", _files(_room("start", "[[cutscene]]\nthen_warp = 32077\nsteps = []\n")), "error", "leads to 32077, and no room has that id"),
    ("a scene that ends in another room and does not say where", _files(_room("start", '[[cutscene]]\nname = "in"\nthen_warp = 32002\nsteps = []\n')), "warning",
     "the scene 'in' of zt_start.field.toml leads to cave and does not say where"),
    ("a menu row that does not say where", _files(_room("start", '[[choice]]\noptions = [{ text = "Stay" }, { text = "Go", warp = 32002 }]\n')), "warning",
     "the menu row 'Go' of zt_start.field.toml leads to cave and does not say where"),
    ("a scene that ends at a spot nobody planned", _files(_room("start", "[cutscene]\nthen_warp = 32002\nthen_entrance = 7\nsteps = []\n")), "warning",
     "a scene of zt_start.field.toml leads to cave by entrance 7, which no door uses and the plan does not know: put scene_entrances = [7] into cave's row"),
    ("a beat that nobody can get to", _files({**_room("start", TURNS.replace("later", "blocked = true\nlater")), **_room("hub"), **_room("cave", TURNS), **_room("hub_after")}), "warning",
     "plays in hub, and nobody can get there from where the story is before it (start): every door on the way is shut by then, or opens only later, and no scene ends there (then_warp)"),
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
    ("a state whose flag no beat sets", _edit('from = "flood"', 'from = "floodd"'), "warning",
     "nobody says when it is set: no beat does, and hub_after waits for it. So it is taken to come last of all, and the doors of the room where that happens are not looked at"),
    ("a state whose flag no scene sets either", _files(_story(), SOUND.replace('from = "flood"', 'from = "floodd"')), "warning",
     "nobody says when it is set: no beat does, and no scene of story.toml, and hub_after waits for it"),
    ("a state whose flag the script forgot", _files({"story.toml": _story()["story.toml"].replace('"arrived", "flood"', '"arrived"')}), "warning", "nothing in story.toml sets it, and hub_after waits for it"),
    ("a change of which nobody says when it comes", _files(_story(rest=_scene("Dawn", "cave", "dawn")), _twice().replace('sets = ["dawn"]\n', "")), "warning",
     "nothing says whether the scene Dawn comes before or after S03 of the plan's beats, and rooms change there: the order is a guess, in the doors' rows too"),
    ("a story that begins in a room nobody comes into yet", _edit('subject = "the way in"', 'subject = "the way in"\nfrom = "flood"'), "error",
     "the story begins here, so it cannot wait for the flag flood"),
    ("a door from the evening into the morning", _files({}), "note",
     "its light is evening, and its open doors lead into rooms that still have the morning from before: to_start (start)"),
    ("the old room while the changed one is there", _files({}, SOUND.replace('from = "flood"', 'from = "flood"\nby_scene = true')), "note",
     "the player can walk out of it, and while it is there these doors lead back into hub as it was: start.to_hub, cave.to_hub"),
    ("two states by one flag", _edit(*TWO_STATES), "error", "hub_after and hub_last are both what it is once flood is set"),
    ("a state whose flag has no number", _edit('[[flag]]\nname = "flood"\nindex = 12101\n', ""), "warning", "has no number yet ([[flag]]), and hub_after waits for it: `zone.py rooms` would write the rows"),
    ("two states and nobody says which comes first", lambda tmp: _run(tmp, _twice().replace('sets = ["arrived"]\n', "").replace('sets = ["flood"]\n', "").replace('sets = ["dawn"]\n', "")
                                                                      .replace('needs = ["arrived"]\n', "")), "warning", "nobody says when it is set: no beat does, and hub_last waits for it"),
    ("a later room nobody gets into", _files({}, SOUND.replace('changes = "water stands', 'exits = { to_start = ["start", 1] }\nchanges = "water stands').replace(
        '[[beat]]\nid = "S01"', '[[room]]\nkey = "cave_after"\nid = 32006\nstate_of = "cave"\nfrom = "flood"\nchanges = "wet"\nleader = "vivi"\n\n[[beat]]\nid = "S01"', 1)), "warning",
     "nobody gets into this room: no door that the player can use leads here once it is there"),
    # rests
    ("a boss and no save", _edit("save = true\n", ""), "warning", "no save anywhere"),
    ("a save that comes after the boss", _files({}, SOUND.replace("save = true\n", "").replace('from = "flood"', 'from = "flood"\nsave = true')), "warning",
     "a boss, and no save is there by then: hub_after comes later or has changed before"),
    ("a boss whose save has gone when the party comes back", _files({}, SOUND.replace('id = "S02"\nroom = "hub"', 'id = "S02"\nroom = "cave"').replace(
        'id = "S04"\nroom = "hub_after"\nlight = "evening"', 'id = "S04"\nroom = "cave"')), "note",
     "a boss, and at one of the beats here (flood set) no save is there: right only if the fight is another beat"),
    ("a save no door leads from", _files({}, SOUND.replace("save = true\n", "").replace('subject = "the way in"', 'subject = "the way in"\none_way = ["to_well"]')
                                         .replace('exits = { to_hub = ["hub", 1] }', 'exits = { to_hub = ["hub", 1], to_well = ["well", 1] }')
                                         + BEHIND.replace('exits = { to_cave = ["cave", 3] }', "exits = {}")), "warning", "a boss, and no save leads to it (well)"),
    ("a boss two doors from the save", _files({}, SOUND.replace("save = true\n", "").replace('subject = "the way in"', 'subject = "the way in"\nsave = true')),
     "warning", "the nearest save is 2 doors away (start)"),
    ("a save behind the boss", _files({}, SOUND.replace("save = true\n", "").replace('exits = { to_hub = ["hub", 2] }', 'exits = { to_hub = ["hub", 2], '
                                                                                     'to_well = ["well", 1] }') + BEHIND), "note", "(well) lies behind it"),
    ("a save the room's file lacks", _files(_room("hub")), "note", "the room's file has none yet"),
    # what the pictures must show
    ("a thing in no room", _edit('[[show]]\nroom = "start"', '[[show]]\nroom = "attic"'), "error", "no room is called 'attic'"),
    ("a thing nobody placed", _edit("at = [0, 300, 0]\n", ""), "note", "nobody has looked whether the game shows it"),
    ("a thing seen from an unknown place", _edit("from = [[0, -500]]", 'from = ["door to_hub"]'), "note", "has no place until start has a plan"),
    ("a thing seen from outside the floor", _files(_drawn("start"), SOUND.replace("from = [[0, -500]]", "from = [[0, -1900]]")), "warning", "which is off the floor of start"),
    ("a thing seen from behind the camera", _edit("from = [[0, -500]]", "from = [[0, -20000]]"), "warning", "whoever stands there is behind the camera"),
    ("a named place nobody looked up", lambda tmp: checks.run(registry.load(_zone(tmp, SOUND.replace("from = [[0, -500]]", 'from = "arrival 1"'))), live={}, others=[],
                                                              plans=False, repo=tmp), "note", "1 place that is named after a spot of a plan"),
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
    ("a room file with another leader", _files(_room("cave", who="STN")), "error", "has vivi lead here, and zt_cave.field.toml makes the player GEO_MAIN_F0_STN"),
    ("a plan with no floor yet", _files({"blockout/plans/cave.py": 'import planlib as L\nP = L.Plan("cave")\n'}), "error", "the plan has no floor yet"),
    ("a plan with an arrival off the floor", _files(_drawn("cave", "P.arrival(1, (2200, 0), 0)")), "warning", "is OFF the walkable floor"),
    ("a plan that a check was not made for", _files(_drawn("cave", 'P.npc("Moss", (300, 0), 0)', 'P.events["stone"] = None')), "error", "this check stopped (TypeError"),
    ("a plan that does not run", _files({"blockout/plans/cave.py": "1 / 0\n"}), "error", "its plan does not run: ZeroDivisionError"),
    ("a plan without a door", _files(_drawn("cave", doors=False)), "error", "the plan draws no door zone for the exit to_hub"),
    ("a plan with a door too many", _files(_drawn("cave", 'P.exit("to_attic", L.door_zone("east", 0, 150, 250)(800))')), "error", "a door to_attic that the zone"),
    ("a plan with nowhere to arrive", _files(_drawn("cave", "del P.arrivals[1]")), "error", "nobody has a place to arrive by entrance 1, which hub.to_cave and hub_after.to_cave use"),
    ("two doors on one spot", _files(_drawn("cave", 'P.exits["to_well"] = P.exits["to_hub"]')), "error", "to_hub and to_well lie on one spot"),
    ("a pocket", _files(_drawn("cave", "P.walk.ribbon([(700, 0), (1500, 0)], 70, smooth=False)")), "warning", "the last place with room to turn"),
    ("a person inside a look-at's reach", _files(_drawn("cave", 'P.npc("Moss", (300, 0), 0)', 'P.event("stone", L.rect(400, -50, 500, 50))')), "note",
     "Moss is within reach (about 400) on 100% of the floor of the look-at stone"),
    ("placement older than the plan", _files({**_drawn("cave"), "ZT_CAVE/zt_cave.scene.toml": "[player]\nspawn = [9, 9]\n"}), "warning", "is older than the plan"),
    # what else is in the repository
    ("a zone that cannot be read", lambda tmp: (_zone(tmp, "[zone\n", "half-typed"), checks.run(registry.load(_zone(tmp)), live={}, repo=tmp))[1], "warning",
     "the zone half-typed cannot be read"),
    # the story
    ("a story with a slip in it", _files({"story.toml": '[story]\ntitle = "Try\n'}), "error", "cannot be read"),
    ("a script that tells it the other way round", _files(_story(rest=_scene("S04", "hub_after") + _scene("S03", "cave", "flood"))), "warning",
     "has the scene S04 before S03, and the plan has those beats the other way round. The doors are judged by the plan"),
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
    old = registry.load(_unplanned(tmp_path / "old"))
    list(checks.check_leaders(old, checks.room_files(old)))
    calls = [c for c in ast.walk(ast.parse(Path(checks.__file__).read_text(encoding="utf-8"))) if isinstance(c, ast.Call) and getattr(c.func, "id", "") == "Finding"]
    assert len(calls) > 60
    silent = [c.lineno for c in calls if not any(c.lineno <= n <= c.end_lineno for n in said)]
    assert silent == [], f"no case provokes the findings at checks.py lines {silent}"


def test_a_flag_that_the_file_over_the_zone_names_is_nobodys_mistake(tmp_path):
    """A ``journeys.toml`` names flags for all of its stories, and they lie in no zone's blocks. Any other number still does not pass."""
    over = '[hub]\nid = 4650\n[[flag]]\nname = "for_all"\nindex = {0}\n[[journey]]\nid = "try"\ncampaigns = ["{1}"]\n'
    room, words = _room("cave", "[[on_entry]]\nflag = 12050\n"), "uses the flag 12050, which lies in no room's block"

    def said(where, **more):
        got = _files({"campaign.toml": CAMP.format("FF9CustomMap-t", 12000, 8, "ZT_START"), **room}, **more)(tmp_path / where)
        return [f for f in got if words in f.text]
    folder = _zone(tmp_path / "name").name
    assert said("alone")
    assert said("another number", elsewhere={"journeys.toml": over.format(12060, folder)})
    assert said("another zone's", elsewhere={"journeys.toml": over.format(12050, "somewhere-else")})
    assert not said("named", elsewhere={"journeys.toml": over.format(12050, folder)})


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
    z = registry.load(_unplanned(tmp_path))
    got = list(checks.check_leaders(z, checks.room_files(z)))
    assert [(f.level, f.where) for f in got] == [("error", "b")] and "draws Zidane" in got[0].text


def test_a_view_that_goes_one_way_only_asks_the_room_that_looks(tmp_path):
    seen = SOUND.replace('rooms = ["start", "cave"]', 'rooms = ["hub", "start"]').replace('first = "cave"', 'first = "hub"\none_way = true')
    assert any("start shows it and does not change" in f.text for f in _run(tmp_path, seen))
    assert not any("does not change" in f.text for f in _run(tmp_path, seen.replace("one_way = true", 'one_way = true\nunseen = ["flood"]')))
    looks = seen.replace('rooms = ["hub", "start"]', 'rooms = ["start", "hub"]')
    assert not any("does not change" in f.text for f in _run(tmp_path, looks))


def test_a_room_only_a_scene_reaches_and_a_room_without_flags(tmp_path):
    by_scene = SOUND.replace('from = "flood"', 'from = "flood"\nby_scene = true')
    for n, (text, turned) in enumerate(((SOUND, ["hub_after"]), (by_scene, []))):
        z = registry.load(_zone(tmp_path / str(n), text))
        assert registry.turns(z, "hub") == turned and ("later" in scaffold.field_toml(z, "start")) == bool(turned)
        assert set(registry.incoming(z, "hub_after")) == ({1, 2} if turned else set())
        got = _files({**_room("start"), **_room("hub_after")}, text)(tmp_path / str(n))
        assert any("do not lead here yet" in f.text for f in got) == bool(turned)
    full = SOUND.replace("story_flags = 12100", "story_flags = 12024").replace("index = 12100", "index = 12024").replace("index = 12101", "index = 12025")
    assert any("inside the rooms' own blocks (12000-12031)" in f.text for f in _run(tmp_path, full))
    late = full.replace('from = "flood"', 'from = "flood"\nno_flags = true')
    assert not [str(f) for f in _run(tmp_path, late) if f.level == "error"]
    z = registry.load(_zone(tmp_path, late))
    assert z.flag_spans == [(12000, 12023)] and z.flag_windows("hub_after") == [] and z.flag_windows("cave") == [(12016, 12023)]


def test_a_room_whose_row_says_its_flags_keeps_them(tmp_path):
    """Whatever is put in before it: the others take the next ones that are free, in the order of the rooms."""
    plan = SOUND.replace('key = "cave"\n', 'key = "cave"\nflags = 12016\n')
    late = plan.replace('[[room]]\nkey = "hub"\n', '[[room]]\nkey = "lane"\nid = 32007\n\n[[room]]\nkey = "hub"\n')
    for n, (text, want) in enumerate(((plan, {"start": 12000, "hub": 12008, "cave": 12016, "hub_after": 12024}),
                                      (late, {"start": 12000, "lane": 12008, "hub": 12024, "cave": 12016, "hub_after": 12032}),
                                      (plan.replace("flags = 12016", "flags = [12040, 12100]").replace("flag_base = 12000\n", ""),
                                       {"start": 12048, "hub": 12056, "cave": 12040, "hub_after": 12064}))):
        z = registry.load(_zone(tmp_path / str(n), text))
        assert {k: w[0][0] for k in z.rooms for w in [z.flag_windows(k)]} == want
    assert z.flag_windows("cave") == [(12040, 12047), (12100, 12107)] and z.flag_spans == [(12040, 12071), (12100, 12107)]
    full = registry.load(_zone(tmp_path / "full", SOUND.replace('key = "cave"\n', 'key = "cave"\nflags = 12003\n')))
    assert {k: w[0][0] for k in full.rooms for w in [full.flag_windows(k)]} == {"start": 12016, "hub": 12024, "cave": 12003, "hub_after": 12032}


def test_a_flag_that_a_beat_clears_gives_the_room_back(tmp_path):
    """The glassworks plan: the furnaces are out for one night, and the next beat is in the lit room again."""
    back = SOUND.replace('room = "hub_after"\nlight = "evening"\nwhat = "The square under water."', 'room = "hub_after"\nwhat = "Water."\nclears = ["flood"]\n\n[[beat]]\n'
                         'id = "S05"\nroom = "hub"\nwhat = "Dry again."')
    assert back != SOUND and not [str(f) for f in _run(tmp_path, back) if f.level != "note"]
    assert any("which has been hub_after since" in f.text for f in _run(tmp_path, back.replace('\nclears = ["flood"]', "")))
    late = back.replace('what = "Dry again."', 'what = "Dry again."\nneeds = ["flood"]')
    assert any("no beat before it sets that, for good: one clears it again" in f.text for f in _run(tmp_path, late))


def test_a_door_that_turns_by_the_plans_flag_is_right(tmp_path):
    """By name (in the kit's reading of names) or by number, with the entrance said or not. A door that is shut by then, for good or by an earlier flag that
    stays set, has nothing to turn to. A number the plan does not have yet is taken from the file; another name is not."""
    gate = FLOOD + '[[flag]]\nname = "arrived"\nindex = 12100\n[[gateway]]\nname = "to_hub"\n{0}\n'
    right = (TURNS, TURNS.replace('requires_flag = "flood"', "requires_flag = 12101"), TURNS.replace('requires_flag = "flood"', 'requires_flag = "12101"'),
             TURNS.replace('requires_flag = "flood"', 'requires_flag = "Flood"'), TURNS.replace("to = 32003", "to = 32003, entrance = 1"),
             gate.format('requires_flag_clear = "flood"'), gate.format('requires_flag_clear = "arrived"\nblocked = true'), gate.format("blocked = true"))
    wrong = (gate.format("blocked = true\nblocked_scenario_max = 40"), ROPE + gate.format('requires_flag = "rope"'), ROPE + gate.format('requires_flag_clear = "rope"'),
             gate.format('requires_flag = "arrived"'), TURNS.replace("to = 32003", "to = 32001"))
    for n, (rows, fine) in enumerate([(r, True) for r in right] + [(r, False) for r in wrong]):
        got = _files({**_room("start", rows), **_room("hub_after")})(tmp_path / str(n))
        assert bool([f for f in got if "to_hub" in f.text]) != fine, (rows, got)
    unnumbered = SOUND.replace('[[flag]]\nname = "flood"\nindex = 12101\n', "")
    for n, (row, fine) in enumerate(((TURNS.replace(FLOOD, "").replace('"flood"', "12077"), True), (ROPE + TURNS.replace(FLOOD, "").replace('"flood"', '"rope"'), False))):
        got = _files({**_room("start", row), **_room("hub_after")}, unnumbered)(tmp_path / f"unnumbered-{n}")
        assert unnumbered != SOUND and bool([f for f in got if "to_hub" in f.text]) != fine, got


def test_a_scene_that_ends_where_the_plan_knows_is_right(tmp_path):
    """By a door's entrance, by one the plan lists, in the room the scene plays in, or outside the zone."""
    text = SOUND.replace('subject = "the boss\'s ground"', 'subject = "the boss\'s ground"\nscene_entrances = [7]')
    for n, end in enumerate(("then_warp = 32001\nthen_entrance = 2", "then_warp = 32002\nthen_entrance = 7", "then_warp = 32000", "then_warp = 100", "then_warp = 32003\nthen_entrance = 1")):
        got = _files(_room("start", f"[[cutscene]]\n{end}\nsteps = []\n"), text)(tmp_path / str(n))
        assert not [f for f in got if " leads to " in f.text], got


def test_the_changed_room_is_no_way_round_the_room_it_was(tmp_path):
    """Highgale's Shrine: its save stands behind the boss, and the Shrine of the epilogue has the same doors."""
    boss = SOUND.replace('exits = { to_hub = ["hub", 2] }', 'exits = { to_hub = ["hub", 2], to_well = ["well", 1] }').replace("save = true\n", "") + BEHIND
    boss = boss.replace('[[beat]]\nid = "S01"', '[[room]]\nkey = "cave_after"\nid = 32006\nstate_of = "cave"\nfrom = "flood"\nchanges = "wet"\nleader = "vivi"\n\n[[beat]]\nid = "S01"', 1)
    z = registry.load(_zone(tmp_path, boss))
    assert "well" in registry.doors_from(z, "start") and "well" not in registry.doors_from(z, "start", without="cave")
    assert any("(well) lies behind it" in f.text for f in _run(tmp_path, boss))


def test_a_room_that_changes_twice_is_turned_to_in_the_storys_order(tmp_path):
    """Of the rows whose flag is set the last wins, so the order of the rows is the story's and not the table's."""
    for n, (text, order) in enumerate(((_twice(), [12101, 12102]), (_twice("dawn", "flood"), [12102, 12101]))):
        z = registry.load(_zone(tmp_path / str(n), text))
        rows = registry.tomllib.loads(scaffold.field_toml(z, "start"))
        number = {f["name"]: f["index"] for f in rows["flag"]}
        assert [number[r["requires_flag"]] for r in rows["gateway"][0]["later"]] == order
        at = {12101: "to = 32003", 12102: "to = 32004"}
        for want, right in ((order, True), (order[::-1], False)):
            body = FLOOD + '[[gateway]]\nname = "to_hub"\nlater = [' + ", ".join(f"{{ requires_flag = {f}, {at[f]} }}" for f in want) + "]\n"
            got = _files({**_room("start", body), **_room("hub_after")}, text)(tmp_path / f"{n}-{right}")
            assert any("in this order: of the rows whose flag is set the last wins" in f.text for f in got) != right, got
        half = FLOOD + f'[[gateway]]\nname = "to_hub"\nlater = [{{ requires_flag = {order[0]}, {at[order[0]]} }}]\n'
        got = [f for f in _files(_room("start", half), text)(tmp_path / f"{n}-half") if "these doors must turn to it" in f.text]
        names = [{12101: "hub_after", 12102: "hub_last"}[f] for f in order]
        assert [f.where for f in got] == [names[1]] and f"One list a door, in the order {', '.join(names)}" in got[0].text
    assert registry.turns(registry.load(_zone(tmp_path / "from-between", _twice())), "hub_after") == ["hub_last"]


def test_the_built_doors_lead_where_the_plan_says(tmp_path):
    """From zone.toml to the script the game runs: tread on a door under each set of the story's flags. (Skipped where the kit's templates are missing.)"""
    pytest.importorskip("scipy")
    from .test_gateway_later import _door, _walk

    from ff9mapkit.build import FieldProject, build_mod
    from ff9mapkit.config import ModLayout
    from ff9mapkit.eb import EbScript
    z = _scaffolded(tmp_path, _twice())
    flood, dawn = 12101, 12102
    for key, door, leads in (("start", 32001, {(): (32001, 1), (flood,): (32003, 1), (dawn,): (32004, 1), (flood, dawn): (32004, 1)}),
                             ("cave", 32001, {(): (32001, 2), (flood,): (32003, 2), (flood, dawn): (32004, 2)}),
                             ("hub_after", 32000, {(flood,): (32000, 1), (flood, dawn): (32000, 1)})):
        _tool(z, "blockout/hm.py", "wire", "--room", key)
        build_mod([FieldProject.load(z.file(key, "toml"))], tmp_path / "mod" / key, mod_name="FF9CustomMap")
        eb = EbScript.from_bytes(ModLayout(tmp_path / "mod" / key).eb_path("us", f"EVT_{z.rooms[key]['name']}.eb.bytes").read_bytes())
        assert {flags: _walk(eb, _door(eb, door), flags)[:2] for flags in leads} == leads, key


def test_a_later_room_has_the_doors_of_the_room_it_was(tmp_path):
    """Word for word, and they lead to what the next room is by then; its own when it says so, and none when it says none."""
    both = SOUND.replace('[[beat]]\nid = "S01"', '[[room]]\nkey = "start_after"\nid = 32004\nstate_of = "start"\nfrom = "flood"\nchanges = "wet"\nleader = "vivi"\n\n[[beat]]\nid = "S01"', 1)
    z = registry.load(_zone(tmp_path, both))
    assert z.rooms["hub_after"]["exits"] == z.rooms["hub"]["exits"] == {"to_start": ("start", 1), "to_cave": ("cave", 1)} and registry.door_problems(z) == []
    assert registry.leads(z, "start", {"flood"}) == "start_after" and registry.leads(z, "hub", {"flood"}) == "hub_after"
    alone = registry.load(_zone(tmp_path, both.replace('changes = "wet"', 'changes = "wet"\nexits = {}')))
    assert alone.rooms["start_after"]["exits"] == {} and registry.door_problems(alone) == []
    assert [(src, ex, to) for src, ex, to, _flags in registry.later_dead_ends(alone)] == [("hub_after", "to_start", "start_after")]


def test_an_entrance_that_only_a_scene_uses_needs_its_place_too(tmp_path):
    pytest.importorskip("scipy")
    text = SOUND.replace('subject = "the boss\'s ground"', 'subject = "the boss\'s ground"\nscene_entrances = [7]')
    for n, (rows, missing) in enumerate((((), True), (("P.arrival(7, (300, -500), 0)",), False))):
        got = _files(_drawn("cave", *rows), text)(tmp_path / str(n))
        assert any("nobody has a place to arrive by entrance 7" in f.text for f in got) == missing, got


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
    taken = _run(tmp_path, live={32002: [("FF9CustomMap", "OTHER_CAVE")]})
    assert any(f.level == "error" and f.where == "cave" and "OTHER_CAVE" in f.text for f in taken)
    ours = _run(tmp_path, live={32002: [("FF9CustomMap", "ZT_CAVE")]})
    assert not [f for f in ours if f.level == "error"]
    z = registry.load(_zone(tmp_path))
    assert any("nobody has looked" in f.text for f in checks.run(z, live=None, others=[], repo=tmp_path))


def test_live_ids_reads_fields_and_battles(tmp_path):
    for folder, text in (("FF9CustomMap", "FieldScene 31700 11 HG_LIFT HG_LIFT 31700\nBattleScene 31720 HG_STORMROC BBG_B905\n"),
                         ("FF9CustomMap-x", "FieldScene 31700 11 MINE MINE 31700\n")):
        (tmp_path / "game" / folder).mkdir(parents=True)
        (tmp_path / "game" / folder / "DictionaryPatch.txt").write_text(text, encoding="utf-8")
    assert checks.live_ids(tmp_path / "game") == {31700: [("FF9CustomMap", "HG_LIFT"), ("FF9CustomMap-x", "MINE")], 31720: [("FF9CustomMap", "HG_STORMROC")]}


def test_the_flag_band_is_the_kits():
    from ff9mapkit import flags
    assert (checks.SAFE_FLAGS.start, checks.SAFE_FLAGS.stop) == (flags.FIRST_SAFE_FLAG, flags.KIT_STANDING_FLOOR)


def test_one_person_has_one_model_whatever_the_name(tmp_path):
    """Garnet leads a room that the plan gives to Dagger; Vivi does not."""
    d = _zone(tmp_path, SOUND.replace('leader = "vivi"', 'leader = "dagger"'))
    (d / "story.toml").write_text(_story()["story.toml"].replace("Vivi", "Garnet").replace("[[character]]\nname = \"Quina\"\n", ""), encoding="utf-8")
    assert not [str(f) for f in checks.run(registry.load(d), live={}, others=[], repo=tmp_path) if f.level == "error"]


def test_a_neighbor_that_turns_with_the_room_needs_no_row(tmp_path):
    """Two rooms that come back by one flag: by then nobody stands in the old one. Unless the flag is set while the party is there."""
    both = SOUND.replace('[[beat]]\nid = "S01"', '[[room]]\nkey = "start_after"\nid = 32004\nstate_of = "start"\nfrom = "flood"\nchanges = "wet"\nleader = "vivi"\n\n[[beat]]\nid = "S01"', 1)
    there = both.replace('room = "cave"\nneeds = ["arrived"]', 'room = "start"\nneeds = ["arrived"]')
    for n, (text, asked) in enumerate(((both, False), (there, True))):
        got = _files({**_room("start"), **_room("hub_after")}, text)(tmp_path / str(n))
        assert any("do not lead here yet once flood is set: start.to_hub." in f.text for f in got) == asked, got


REFUSED = [
    ("a missing quote", ('title = "Try"', 'title = "Try'), "zone.toml: "),
    ("no title", ('title = "Try"\n', ""), r"\[zone\] needs title"),
    ("no rooms", ("[[room]]", "[[rooms]]"), r"no \[\[room\]\] rows"),
    ("a key of two words", ('key = "cave"', 'key = "the cave"'), "one plain word"),
    ("two rooms with one key", ('key = "cave"', 'key = "hub"'), "two rooms are called hub"),
    ("an id in words", ("id = 32002", 'id = "next"'), r"room cave needs an id \(a whole number\)"),
    ("exits as a list", ('exits = { to_hub = ["hub", 2] }', 'exits = ["hub"]'), "room cave: exits are written"),
    ("an exit without its entrance", ('to_hub = ["hub", 2]', 'to_hub = "hub"'), "room cave, exit to_hub"),
    ("a state of nothing", ('state_of = "hub"', 'state_of = "hall"'), "which is not a room"),
    ("one bracket", ("[[gap]]\nroom = \"cave\"", "[gap]\nroom = \"cave\""), "zone.toml: "),
    ("one bracket, alone", ("[[pair]]", "[pair]"), r"write \[\[pair\]\], two brackets"),
    ("flags in quotes", ("flag_base = 12000", 'flag_base = "12000"'), "flag_base holds a whole number"),
    ("a room's flags in quotes", ('key = "cave"', 'key = "cave"\nflags = "12000"'), "room cave: flags holds a whole number or a list of them"),
    ("a height in words", ("high = 400", 'high = "tall"'), "show the gate: high holds a number"),
    ("a place of one number", ("at = [0, 300, 0]", "at = [0]"), r"at holds a place, \[east, north, up\]"),
    ("yes for true", ("save = true", 'save = "yes"'), "room hub: save holds true or false"),
    ("a camera without a pitch", ("[[battle]]", "[camera.steep]\nfov = 30.0\n[[battle]]"), r"\[camera.steep\] needs a pitch"),
    ("a room called like a tool", ('key = "cave"', 'key = "people"'), "artpass/people.py is a tool"),
]


@pytest.mark.parametrize("edit,words", [r[1:] for r in REFUSED], ids=[r[0] for r in REFUSED])
def test_a_plan_of_the_wrong_shape_is_refused_by_name(tmp_path, edit, words):
    assert edit[0] in SOUND, "the case's own edit no longer applies"
    text = SOUND.replace(*edit) if edit[0] == "[[room]]" else SOUND.replace(*edit, 1)
    with pytest.raises(registry.ZoneError, match=words):
        registry.load(_zone(tmp_path, text))


def test_a_camera_of_the_zones_own_reaches_a_later_state_of_the_older_kind(tmp_path):
    d = _unplanned(tmp_path)
    (d / "zone.toml").write_text('[zone]\nrooms_from = "blockout/rooms.py"\n[camera.steep]\npitch = 40.0\n[[room]]\nkey = "a2"\nid = 32009\nstate_of = "a"\n'
                                 'camera = "steep"\nexits = {}\n', encoding="utf-8")
    assert registry.load(d).cameras["steep"] == {"pitch": 40.0}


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
             'room = "ZT_START"\nplayer = "Vivi"\ncast = ["Vivi"]\nsets = ["arrived"]\nlines = [\n  { who = "Vivi", say = "Um..." },\n]\n[[flag]]\nname = "flood"\nset_by = "the fight"\n')

    def said(old="", new=""):
        assert old in story
        (d / "story.toml").write_text(story.replace(old, new) if old else story, encoding="utf-8")
        return [str(f) for f in checks.run(registry.load(d), live={}, others=[], repo=tmp_path) if f.level != "note"]
    assert said() == []
    assert any(g.startswith("error") and "has Quina as the player" in g for g in said('player = "Vivi"', 'player = "Quina"'))
    assert any("the plan's beat is in start" in g for g in said('room = "ZT_START"', 'room = "ZT_CAVE"'))
    assert any("is set by the beat S03 (cave), says the plan, and the scene S01 of story.toml sets it too" in g for g in said('sets = ["arrived"]', 'sets = ["arrived", "flood"]'))     # the plan has it in S03
    assert any("nothing in story.toml sets it, and hub_after waits for it" in g for g in said('[[flag]]\nname = "flood"\nset_by = "the fight"\n'))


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


def test_the_pocket_line_stays_where_it_catches_the_real_traps():
    """The Offering Shrine's floor before 9d99a3915 had two pockets the test walk could not leave, 143 and 267 past the last turning
    spot, and its neck between the bridge's posts, 102 wide, still holds that walk. A corner that a walker can only lean into (a short
    stub) is no pocket."""
    pytest.importorskip("scipy")
    assert checks.POCKET <= 143 and checks.SQUEEZE <= 102
    assert len(checks.narrow_ways(_floor(((900, 0), (1290, 0), 51)))) == 1
    assert len(checks.narrow_ways(_floor(((900, 0), (1270, 0), 80)))) == 1
    assert checks.narrow_ways(_floor(((900, 0), (1090, 0), 80))) == []


def test_a_shopkeepers_island_is_not_a_pocket():
    pytest.importorskip("scipy")
    P = _floor()
    P.island((1115, 0), 70, "behind the counter")
    assert checks.narrow_ways(P) == []


def test_reach_is_measured_over_the_look_ats_floor_and_not_from_its_middle():
    """The Bell Loft's telescope: Ondine stood 407 from the zone's middle and within 400 of two fifths of it."""
    pytest.importorskip("scipy")
    P = _floor()
    P.npc("Ondine", (-407, 0), 0)
    P.event("telescope", checks.planlib().rect(-150, -100, 150, 100))
    share = checks.talk_share(P, P.events["telescope"], (-407, 0))
    assert 0.3 < share < 0.5
    assert checks.talk_share(P, P.events["telescope"], (-600, 0)) == 0.0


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
    assert any(e[:2] == ("S (blockout)", "scatter") for e in builders.find(["scatter"]))


def test_the_blockout_runner_spares_finished_art(tmp_path):
    zone = tmp_path / "studies" / "z"
    for f in ("blockout/plans/a.py", "blockout/plans/b.py", "artpass/a.py"):
        (zone / f).parent.mkdir(parents=True, exist_ok=True)
        (zone / f).write_text("", encoding="utf-8")
    for argv in ("run.py --room a", "run.py --all", "run.py --room a --only finish,build", "run.py --room=a", "run.py --ro a", "run.py --al",
                 "run.py --room b --room a", "run.py --room a --only build --only finish", "hm.py finish --room a", "hm.py finish --room=a --tag x"):
        with pytest.raises(SystemExit, match="over its art"):
            borrow._spare_the_art(zone, argv.split())
    for argv in ("run.py --room b", "run.py --room a --only rewire,build", "hm.py finish --room b", "hm.py wire --room a", "run.py --room a --over-art"):
        got = argv.split()
        borrow._spare_the_art(zone, got)
        assert "--over-art" not in got
    borrow._spare_the_art(zone, "hm.py finish --room a".split())                 # the word was given to run.py, which starts this one


@pytest.fixture(autouse=True)
def _no_word_left_over():
    """``--over-art`` is handed on to the programs a runner starts: not to the next test."""
    yield
    os.environ.pop("ZONE_OVER_ART", None)


# --------------------------------------------------------------------------- a new zone
def test_a_new_zone_from_plan_to_rooms(tmp_path):
    folder, done = scaffold.new_zone("glass-flats", 'The "Glass" Flats', "GF", repo=tmp_path, live={31000: [("x", "y")]})
    assert [p.name for p in done] == ["zone.toml", "README.md"]
    z = registry.load(folder)
    assert z.rooms["start"]["id"] == 31100                                      # the block of 31000 has somebody in it
    fresh = checks.run(z, live={}, others=[], repo=tmp_path)
    assert not [f for f in fresh if f.level == "error"] and any("no subject" in f.text for f in fresh)
    assert z.title == 'The "Glass" Flats'
    with pytest.raises(registry.ZoneError, match="fill in title and leader of start"):
        scaffold.make_rooms(z)
    again, _done = scaffold.new_zone("mill-valley", "The Mill Valley", "MV", repo=tmp_path, live={})
    a, b = z.flag_claims(), registry.load(again).flag_claims()
    assert b[0][0] > max(hi for _lo, hi, _what in a) and registry.load(again).flag_base >= z.story_flags + 200          # neither ids nor flags twice
    (again / "zone.toml").write_text("[zone\n", encoding="utf-8")
    with pytest.raises(registry.ZoneError, match="mill-valley cannot be read"):
        scaffold.new_zone("salt-pans", "The Salt Pans", "SP", repo=tmp_path, live={})
    shutil.rmtree(again)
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
    assert {(e["from"], e["to"]) for e in camp["edge"] if e.get("story_conditional")} == {("ZT_START", "ZT_HUB_AFTER"), ("ZT_CAVE", "ZT_HUB_AFTER")}
    first = registry.read_toml(z.file("start", "toml"))                         # the door to a room that changes: one door, turned by the flag
    assert first["gateway"] == [{"name": "to_hub", "later": [{"requires_flag": "flood", "to": 32003}]}]
    assert first["flag"] == [{"name": "flood", "index": 12101}]
    assert "S.sun(direction=rooms.ZONE.sun or" in z.file("start", "scene").read_text(encoding="utf-8")
    assert registry.read_toml(z.file("cave", "toml"))["player"]["model"] == "GEO_MAIN_F0_VIV"
    assert scaffold.make_rooms(z) == [] and scaffold.make_rooms(registry.load(z.dir)) == []        # a second run writes nothing
    mine = z.file("cave", "plan")
    mine.write_text("# mine\n", encoding="utf-8")
    scaffold.make_rooms(z)
    assert mine.read_text(encoding="utf-8") == "# mine\n"


def test_a_room_with_files_keeps_its_flags_whatever_the_plan_gets_later(tmp_path):
    """``rooms`` writes them into the plan's rows. By then a scene of the room can have one, and somebody's save."""
    from ff9mapkit import campaign
    from ff9mapkit.flags import FIRST_SAFE_FLAG, KIT_STANDING_FLOOR
    from ff9mapkit import home
    assert (checks.SAFE_FLAGS.start, checks.SAFE_FLAGS.stop, checks.HUB_FLAGS) == (FIRST_SAFE_FLAG, KIT_STANDING_FLOOR, home.floor(home.ROOM_FOR_STORIES))
    z = registry.load(_zone(tmp_path, SOUND, "try-zone"))
    assert scaffold.make_rooms(z, ["cave"])[-2:] == [z.dir / "zone.toml", z.dir / "campaign.toml"]
    plan = (z.dir / "zone.toml").read_text(encoding="utf-8")
    assert [ln for ln in plan.splitlines() if ln not in SOUND.splitlines()] == ["flags = 12016"] and registry.load(z.dir).rooms["cave"]["flags"] == 12016
    assert "own flags are 12016-12023." in z.file("cave", "toml").read_text(encoding="utf-8")
    kit = campaign.load_campaign(z.dir / "campaign.toml")                        # the kit counted the rows of its file, and gave this one 12000
    assert kit.numbered and kit.flag_blocks() == [(12016, 12023, kit.members[0])]

    (z.dir / "zone.toml").write_text(plan.replace('[[room]]\nkey = "hub"\n', '[[room]]\nkey = "lane"\nid = 32007\ntitle = "The lane"\nleader = "vivi"\n'
                                                                              '\n[[room]]\nkey = "hub"\n'), encoding="utf-8")
    z = registry.load(z.dir)
    assert not any(f.where in ("cave", "campaign.toml") and "flags" in f.text for f in checks.run(z, live={}, others=[], repo=tmp_path, plans=False))
    scaffold.make_rooms(z)
    assert {m.name: lo for lo, _hi, m in campaign.load_campaign(z.dir / "campaign.toml").flag_blocks()} == {
        "ZT_START": 12000, "ZT_LANE": 12008, "ZT_HUB": 12024, "ZT_CAVE": 12016, "ZT_HUB_AFTER": 12032}
    text = (z.dir / "campaign.toml").read_text(encoding="utf-8")
    assert "\nformat = 2\n" in text and "flag_base" not in text and "flags_per_field = 8" in text


def test_a_new_zone_finds_a_gap_when_a_campaign_starts_high(tmp_path):
    """Campaigns that the kit makes start anywhere (flags.start_for), not one after another."""
    camp = '[campaign]\nname = "Far"\nmod_folder = "x"\nflags_per_field = 16\n[[field]]\nname = "FAR"\nid = 6000\nflags = {0}\n'
    for n, (starts, want) in enumerate((((9000,), 9300), ((12900,), 8800), ((8800, 9700, 12900), 9100), ((9000, 9100, 12700, 13000), 9400))):
        repo = tmp_path / str(n)
        for i, lo in enumerate(starts):
            f = repo / "studies" / f"far-{i}" / "campaign.toml"
            f.parent.mkdir(parents=True)
            f.write_text(camp.format(lo), encoding="utf-8")
        assert scaffold.free_flags(repo) == want
    assert checks.campaigns(repo)[0] == ("far-0", [(9000, 9015)], {6000: "FAR"})


def test_a_door_without_a_numbered_flag_is_written_switched_off(tmp_path):
    z = registry.load(_zone(tmp_path, SOUND.replace("index = 12101", 'index = 0', 1).replace('name = "flood"\nindex = 0', 'name = "other"\nindex = 12101')))
    text = scaffold.field_toml(z, "start")
    assert "gateway" not in registry.tomllib.loads(text) and "(switched off until flood has a number: a [[flag]] row in zone.toml, and one here)" in text
    on = registry.tomllib.loads("\n".join(line.removeprefix("# ") for line in text.splitlines() if line.startswith(("# [[gateway]]", '# name = "to_hub"', "# later"))))
    assert on["gateway"] == [{"name": "to_hub", "later": [{"requires_flag": "flood", "to": 32003}]}]


def test_two_doors_edge_to_edge_share_no_ground():
    L = checks.planlib()
    old, new = L.door_zone("west", -500, 150, 125)(-800), L.door_zone("west", -500, 150, 125)(-675)
    assert checks._meet(old, old) and not checks._meet(old, new)
    assert checks._meet(old, L.door_zone("west", -400, 150, 250)(-800))
    slant = [(-700, -300), (-500, -300), (-400, -200), (-600, -200)]
    assert not checks._meet(old, slant) and checks._meet(new, [(-650, -500), (-600, -450), (-650, -400), (-700, -450)])


def _scaffolded(tmp_path, text=SOUND):
    """A zone made in a folder of its own, with copies of the room tools it borrows beside it, as in the repository."""
    for rel in ("aerie-campaign/blockout", "aerie-campaign/artpass", "village-cave-campaign/blockout", "village-cave-campaign/artpass", "field-painting/vivi-house"):
        to = tmp_path / "studies" / rel
        to.mkdir(parents=True, exist_ok=True)
        for f in (ROOT / "studies" / rel).glob("*.py"):
            if rel != "aerie-campaign/blockout" or f.name != "rooms.py":         # Highgale itself is not one of the zones here
                shutil.copy(f, to / f.name)
    shutil.copytree(TOOLS / "zonekit", tmp_path / "tools" / "zonekit", ignore=shutil.ignore_patterns("__pycache__"))
    z = registry.load(_zone(tmp_path, text))
    scaffold.make_rooms(z)
    return z


def _command():
    """tools/zone.py itself, as a module."""
    spec = importlib.util.spec_from_file_location("_zone_cli", TOOLS / "zone.py")
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    return cli


def _tool(zone, *args, fails=False, stdin=None):
    env = {**os.environ, "PYTHONPATH": str(ROOT / "ff9mapkit"), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
    r = subprocess.run([sys.executable, *map(str, args)], cwd=zone.dir, env=env, input=stdin, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
    assert (r.returncode != 0) == fails, (r.stdout + r.stderr)[-1500:]
    return r.stdout + r.stderr if fails else r.stdout


def test_a_starting_floor_passes_its_own_checks(tmp_path):
    pytest.importorskip("scipy")
    L = checks.planlib()
    z = _scaffolded(tmp_path)
    for key in z.rooms:
        P = checks.load_plan(z, key)
        v, t, loops = P.walkmesh()
        assert P.check(loops, v, t) == []
        assert set(P.exits) == set(z.rooms[key]["exits"])
        assert set(P.arrivals) == {0, *registry.incoming(z, key)}
        assert [f for f in checks.check_plan(z, key, P) if f.level != "note"] == []
        assert L.CELL > 0


def test_a_hub_with_more_doors_than_sides_is_written_and_says_what_is_left(tmp_path):
    many = SOUND + "".join(f'[[room]]\nkey = "r{n}"\nid = {32010 + n}\ntitle = "R"\nexits = {{ to_start = ["start", {n + 2}] }}\nsubject = "x"\nleader = "vivi"\n' for n in range(6))
    many = many.replace('exits = { to_hub = ["hub", 1] }', 'exits = { to_hub = ["hub", 1], ' + ", ".join(f'to_r{n} = ["r{n}", 1]' for n in range(6)) + " }", 1)
    z = _scaffolded(tmp_path, many)
    assert (z.dir / "campaign.toml").is_file() and "STILL TO PLACE" in z.file("start", "plan").read_text(encoding="utf-8")
    got = checks.run(z, live={}, others=[], only=["start"], repo=tmp_path)
    assert any("no door zone for the exit to_r5" in f.text for f in got)


def test_words_with_quotes_and_lines_do_not_break_the_files(tmp_path):
    awkward = SOUND.replace('title = "Try"', "title = 'The \"Try\"'").replace('subject = "the way in"', "subject = " + json.dumps('the board that says "CLOSED"\nby C:\\new'))
    awkward = awkward.replace('title = "Try, the start"', "title = 'Try, \"the\" start'").replace("flag_base = 12000\n", "").replace("index = 12100", "index = 12200")
    z = registry.load(_zone(tmp_path, awkward))
    for p in scaffold.make_rooms(z, ["start"]):
        text = p.read_text(encoding="utf-8")
        compile(text, str(p), "exec") if p.suffix == ".py" else registry.tomllib.loads(text)
    camp = registry.read_toml(z.dir / "campaign.toml")["campaign"]
    assert camp["name"] == 'The "Try"' and "flag_base" not in camp
    assert registry.read_toml(z.file("start", "toml"))["field"]["title"] == 'Try, "the" start'


def test_one_room_made_before_the_entry_can_be_linted(tmp_path):
    z = registry.load(_zone(tmp_path))
    with pytest.raises(registry.ZoneError, match="takes its floor from hub"):
        scaffold.make_rooms(z, ["hub_after"])
    scaffold.make_rooms(z, ["cave"])
    text = (z.dir / "campaign.toml").read_text(encoding="utf-8")
    assert 'entry_field = "ZT_CAVE"' in text and "starts in ZT_START, which has no files yet" in text
    scaffold.make_rooms(z)
    assert 'entry_field = "ZT_START"' in (z.dir / "campaign.toml").read_text(encoding="utf-8")


def test_a_new_zones_rooms_go_through_the_real_tools(tmp_path):
    """Wire two rooms, one of them a later state, draw one blockout and one art scene without Blender: with the plan's sun, and Highgale's
    materials called both ways. (Nothing here renders, deploys or starts the game.)"""
    pytest.importorskip("scipy")
    z = _scaffolded(tmp_path)
    for key in ("hub", "hub_after"):
        _tool(z, "blockout/hm.py", "wire", "--room", key)
    assert [str(f) for f in checks.run(z, live={}, others=[], repo=tmp_path) if f.level != "note"] == []
    placed = registry.read_toml(z.file("hub_after", "scene_toml"))
    assert {(g["name"], g["to"]) for g in placed["gateway"]} == {("to_start", 32000), ("to_cave", 32002)}
    _tool(z, "blockout/hm.py", "cams", "--room", "hub")
    assert "faces" in _tool(z, TOOLS / "zone.py", "dry", z.dir, "hub")
    z.file("hub", "art_scene").write_text("\n".join([
        "import sys", "from pathlib import Path", "sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'blockout'))", "import hm", "hm.use_our_rooms()",
        "import bl_block as BB", "import kit as K", 'S = BB.Stage("hub")', 'K.mat_limestone("a", "#808080")', 'K.H.mat_limestone("b", "#808080")',
        "assert K.SUN == (0.4, 0.5, -0.77) and K.PERSON == 530.0", "S.ground(extent=(-2000, -2000, 2000, 2000))",
        'mb = K.B.MB()', "mb.add([(0, 0, 0), (100, 0, 0), (0, 0, 300)], (0.5, 0.5, 0.5), tris=[(0, 1, 2)])", 'mb.build("rock_0", None)', ""]), encoding="utf-8")
    _tool(z, "artpass/art.py", "dry", "--room", "hub")


def test_a_dry_blockout_is_enough_to_look_behind_things_and_into_doors(tmp_path):
    """Who is hidden, who stands in a door, and all rooms on one sheet: without a render."""
    pytest.importorskip("scipy")
    z = _scaffolded(tmp_path)
    for tool in ("wire", "cams"):
        _tool(z, "blockout/hm.py", tool, "--room", "start")
    _tool(z, TOOLS / "zone.py", "dry", z.dir, "start", "--npz")
    assert (z.dir / "out" / "start" / "render_dry.npz").is_file()
    _tool(z, "artpass/art.py", "occlusion", "--room", "start", "--tag", "dry", "--inset", "80")
    _tool(z, "artpass/people.py", "--room", "start", "--tag", "dry")
    _tool(z, "blockout/hm.py", "sheet")
    assert (z.dir / "out" / "start" / "people.png").is_file() and (z.dir / "out" / "sheet_rooms.png").is_file()
    seen = _tool(z, "artpass/art.py", "window", "--room", "start", "--at", "the gate: its beam:0,-200,300")
    assert "the gate: its beam" in seen and "WARNING" not in seen
    plan, was = z.dir / "zone.toml", z.cameras["ext"]                           # a camera of the same angle, farther off: the old picture is refused
    text = plan.read_text(encoding="utf-8")
    farther = "\n[camera.far]\n" + "".join(f"{k} = {json.dumps(v + 900 if k == 'distance' else 29.25 if k == 'fov' else v)}\n" for k, v in was.items() if not isinstance(v, dict))
    plan.write_text(text.replace('camera = "ext"', 'camera = "far"') + farther, encoding="utf-8")
    assert "run blockout/hm.py wire and cams" in _tool(z, TOOLS / "zone.py", "dry", z.dir, "start", fails=True)
    assert "WARNING" in _tool(z, "artpass/art.py", "window", "--room", "start")
    _tool(z, "blockout/hm.py", "wire", "--room", "start")                       # the lens has two decimals, and scene.toml must keep them
    assert "fov = 29.25" in z.file("start", "scene_toml").read_text(encoding="utf-8")
    plan.write_text(text, encoding="utf-8")
    ground = z.file("start", "plan")
    ground.write_text(ground.read_text(encoding="utf-8").replace("P.walk.poly(", "P.walk.poly(L.rect(-300, 250, 300, 500))\nP.walk.poly(", 1), encoding="utf-8")
    assert "is older than plans/start.py: run blockout/hm.py wire --room start" in _tool(z, TOOLS / "zone.py", "dry", z.dir, "start", fails=True)


def test_a_tool_says_in_a_line_what_is_missing(tmp_path):
    pytest.importorskip("scipy")
    z = _scaffolded(tmp_path)
    for args, words in ((("blockout/hm.py", "wire", "--room", "nosuch"), "no room is called nosuch: --room one of start, hub, cave, hub_after"),
                        (("artpass/art.py", "window"), "no room is called None"),
                        (("artpass/art.py", "window", "--room", "hub"), "blockout/hm.py cams --room <key> makes it"),
                        (("artpass/art.py", "finish", "--room", "start"), "make the room's paint brief"),
                        (("artpass/art.py", "finish", "--room", "start", "--look", "2"), "make the room's paint brief"),       # (its look.py is Highgale's)
                        (("blockout/walk_room.py",), "HG_ROOM is one of start, hub, cave, hub_after")):
        said = _tool(z, *args, fails=True)
        assert words in said and "Traceback" not in said, said


WIRE = """
import runpy, sys
for key in sys.argv[1:]:                                        # hm.py wire for each, in one process
    sys.argv[1:] = ["wire", "--room", key]
    try:
        runpy.run_path("blockout/hm.py", run_name="__main__")
    except SystemExit as e:
        if e.code:
            raise
"""
WALK = """
import json, os, sys, types
os.environ.update(HG_ROOM="start", HG_ONLY="doors")
sys.path.insert(0, "blockout")
import walk_room as W
CASES = json.loads(sys.stdin.read())                            # [the files' texts, door -> [[flag or 0, the room's id], ...]: what the game does, the ids it has, flags already set]

class Game:
    game_path, flags, checks = ".", set(), []
    state = types.SimpleNamespace(field_id=0, player_x=0, player_y=0, player_z=0, player_model="x")
    def flag(self, bit, value=True): (self.flags.add if value else self.flags.discard)(bit)
    def check(self, ok, what, detail=""): self.checks.append([bool(ok), what])
    def warp(self, fid, entrance=0): self.state.field_id = fid; return self.state
    def wait_control(self, timeout=0): return self.state
    def shot(self, name): return name
    def route_cross(self, x, z, expect=None, zone=None, **_):
        name = next(g["name"] for g in DOORS if g["zone"] == zone)
        self.state.field_id = [to for flag, to in self.leads[name] if not flag or flag in self.flags][-1]
        key = next(k for k in W.RM.ORDER if W.RM.ROOMS[k]["id"] == self.state.field_id)
        at = W.RM.Room(key).plan().P.arrivals[next(int(g["entrance"]) for g in DOORS if g["name"] == name)][0]
        self.state.player_x, self.state.player_z = at
    def __getattr__(self, name): return lambda *a, **k: None

DOORS = W.tomllib.load(open(W.RM.Room("start").scene_toml, "rb"))["gateway"]
W.prior_of = W.walkmesh_of = lambda g, room: None
W.region_goal = lambda wm, zone: (0, 0)
W.registered_ids = lambda g: g.ids
W.height_reading = lambda g, st, plan, what: (0, 0)
said = []
for files, leads, ids, already in CASES:
    for path, text in files.items():
        open(path, "w", encoding="utf-8").write(text)
    g = Game()
    g.flags, g.checks, g.leads, g.ids = {*already}, [], leads, {*ids}
    W.run(g)
    said.append({"checks": g.checks, "left": sorted(g.flags), "doors": json.load(open(W.RM.Room("start").out / "walk_doors.json"))["doors"]})
print(json.dumps(said))
"""


def test_the_room_walk_goes_through_a_door_in_each_of_its_turns(tmp_path):
    """A stand-in for the game plays the doors. The walk raises each flag that turns one, expects the later room, and clears the flags again."""
    pytest.importorskip("scipy")
    z = _scaffolded(tmp_path)
    _tool(z, "-c", WIRE, *z.rooms)
    flood, every = next(f["index"] for f in z.flags if f["name"] == "flood"), [r["id"] for r in z.rooms.values()]
    start, hub = (z.file(k, "toml").read_text(encoding="utf-8") for k in ("start", "hub"))
    turns, stays, shut = {"to_hub": [[0, 32001], [flood, 32003]]}, {"to_hub": [[0, 32001]]}, f"requires_flag_clear = {flood}\n"

    def case(leads, gate="", more="", ids=every, already=(), turns=True):
        texts = (start if turns else re.sub(r"later = .*\n", "", start)).replace('name = "to_hub"\n', 'name = "to_hub"\n' + gate), hub + "\n" + more
        return [{z.file(k, "toml").relative_to(z.dir).as_posix(): t for k, t in zip(("start", "hub"), texts)}, leads, ids, already]
    scene = f"[[cutscene]]\nrequires_flag_clear = {flood}\nsteps = []\n"
    right, dead, absent, by_flag, locked, by_scene, both, alone, entry, wet = json.loads(_tool(z, "-c", WALK, stdin=json.dumps([
        case(turns), case(stays), case(stays, ids=every[:3]), case(stays, shut), case(stays, 'blocked = true\nblocked_say = "Locked."\n'), case(turns, more=scene),
        case(stays, shut, scene), case(stays, shut, scene, turns=False), case(turns, more='[[on_entry]]\nflag = 12015\nmessage = "Wet."\n'), case(turns, already=[flood])])).splitlines()[-1])
    assert right["checks"] == [[True, "start door to_hub: lands in ZT_HUB on its entrance-1 arrival"], [True, f"start door to_hub flag {flood}: lands in ZT_HUB_AFTER on its entrance-1 arrival"]]
    assert right["left"] == [] and [(d["to"], d["flags"]) for d in right["doors"]] == [(32001, []), (32003, [flood])]
    assert wet == right                                                                                           # a room behind another door had set the flag
    assert [ok for ok, _what in dead["checks"]] == [True, False]                                                  # a door that does not turn in the game
    assert [[d.get("skipped") for d in got["doors"]] for got in (absent, by_flag, locked)] == [[None, "not deployed"], [None, "shut by then"], ["shut", "shut"]]
    assert [(d["to"], d["field"]) for d in by_scene["doors"]] == [(32003, 32003)] and all(ok for ok, _what in by_scene["checks"]) and by_scene["left"] == [flood]       # its own scene raises it,
    assert [d.get("skipped") for got in (both, alone) for d in got["doors"]] == ["shut by then"] * 2 and entry["left"] == [12015]      # and that may shut the door; an entry row is kept out by its own flag


def test_a_door_that_changed_its_name_can_be_wired_again(tmp_path):
    """The check says wire: then wire must say what is wrong with the plan, not stop at the first name it does not know. And a later state goes by the
    doors of today, with the shapes its base's scene reads."""
    pytest.importorskip("scipy")
    z = _scaffolded(tmp_path)
    base = z.file("hub", "plan")
    base.write_text(base.read_text(encoding="utf-8").replace("P = L.Plan(", "BENCH = (80, -40, 580, 120)\nP = L.Plan(", 1), encoding="utf-8")
    plan = z.dir / "zone.toml"
    plan.write_text(plan.read_text(encoding="utf-8").replace('to_cave = ["cave", 1]', 'to_grotto = ["cave", 1]'), encoding="utf-8")
    said = _tool(z, "blockout/hm.py", "wire", "--room", "hub")
    assert "to_cave" in said and "to_grotto" in said
    base.write_text(base.read_text(encoding="utf-8").replace('"to_cave"', '"to_grotto"'), encoding="utf-8")
    assert "to_cave" not in _tool(z, "blockout/hm.py", "wire", "--room", "hub")
    code = "import sys; sys.path.insert(0, 'blockout'); import hm; R = hm.use_our_rooms(); m = R.Room('hub_after').plan(); print(sorted(m.P.exits), m.BENCH, m.P.key)"
    assert _tool(z, "-c", code).strip() == "['to_grotto', 'to_start'] (80, -40, 580, 120) hub_after"


def test_the_campaign_file_follows_the_plan(tmp_path):
    """It is written by the program, so an old one must not stop the program from writing it again; somebody's own file is left alone and complained about."""
    z = registry.load(_zone(tmp_path))
    scaffold.make_rooms(z)
    plan, camp = z.dir / "zone.toml", z.dir / "campaign.toml"
    plan.write_text(plan.read_text(encoding="utf-8").replace("id = 32002", "id = 32009"), encoding="utf-8")
    for f in (z.file("cave", "toml"),):
        f.write_text(f.read_text(encoding="utf-8").replace("id = 32002", "id = 32009"), encoding="utf-8")
    moved = registry.load(z.dir)
    assert scaffold.written_here(moved) and any("is older than the plan" in f.text for f in checks.run(moved, live={}, others=[], repo=tmp_path, plans=False))
    assert camp in scaffold.make_rooms(moved) and "id = 32009" in camp.read_text(encoding="utf-8")
    assert not any(f.where == "campaign.toml" for f in checks.run(moved, live={}, others=[], repo=tmp_path, plans=False))
    camp.write_text("# mine\n" + camp.read_text(encoding="utf-8").replace("id = 32009", "id = 32002"), encoding="utf-8")
    assert not scaffold.written_here(moved) and any("at id 32002" in f.text for f in checks.run(moved, live={}, others=[], repo=tmp_path, plans=False))


def test_a_zone_without_flag_blocks_and_one_whose_rooms_use_none(tmp_path):
    for n, text in enumerate((SOUND.replace("flag_base = 12000\n", ""), SOUND.replace("flag_base = 12000", "flag_base = 8712").replace("[[room]]\n", "[[room]]\nno_flags = true\n"))):
        z = registry.load(_zone(tmp_path / str(n), text))
        scaffold.make_rooms(z)
        got = [str(f) for f in checks.run(z, live={}, others=[], repo=tmp_path / str(n), plans=False) if f.level == "error"]
        assert got == [], got


def test_a_room_only_a_scene_reaches_need_not_be_a_later_state(tmp_path):
    dream = '[[room]]\nkey = "dream"\nid = 32007\ntitle = "Try, a dream"\nexits = {}\nby_scene = true\nleader = "vivi"\n\n[[beat]]\nid = "S01"'
    z = registry.load(_zone(tmp_path, SOUND.replace('[[beat]]\nid = "S01"', dream, 1)))
    assert not [f for f in checks.check_doors(z) if "no way from the entry" in f.text]


def test_two_doors_between_the_same_rooms_are_two_doorways(tmp_path):
    text = SOUND.replace('to_cave = ["cave", 1] }\nsubject = "the square"', 'to_cave = ["cave", 1], to_cave_low = ["cave", 5] }\nsubject = "the square"')
    pytest.importorskip("scipy")
    P = checks.load_plan(_scaffolded(tmp_path, text), "hub")
    a, b = (checks._mid(P.exits[ex]) for ex in ("to_cave", "to_cave_low"))
    assert checks.math.dist(a, b) > 1000


def test_a_starting_floor_fits_a_camera_that_stands_near(tmp_path):
    for n, (pitch, distance, fov) in enumerate(((12, 1400, 60), (28, 2500, 42))):
        z = registry.load(_zone(tmp_path / str(n), SOUND.replace('camera = "ext"', 'camera = "near"') + f"\n[camera.near]\npitch = {pitch}\ndistance = {distance}\nfov = {fov}\n"))
        half, south, north, middle, up = scaffold.start_floor(z, "start")
        eye = views.Eye(z.cameras["near"])
        assert 500 <= half <= 800 and south < middle < north and up == 0
        assert n == 0 or all(0 <= eye.at(p)[i] <= eye.range[i] for p in ((-half, south, 0), (half, north, 0)) for i in (0, 1))
        compile(scaffold.plan_py(z, "start"), "start.py", "exec")


def test_a_base_room_that_lost_its_name_does_not_hide_the_other_findings(tmp_path):
    pytest.importorskip("scipy")
    z = _scaffolded(tmp_path)
    plan = z.dir / "zone.toml"
    plan.write_text(plan.read_text(encoding="utf-8").replace('key = "hub"', 'key = "square"').replace('["hub", ', '["square", ').replace('room = "hub"', 'room = "square"')
                    .replace('state_of = "hub"', 'state_of = "square"'), encoding="utf-8")
    got = [str(f) for f in checks.run(registry.load(z.dir), live={}, others=[], repo=tmp_path)]
    assert any("hub_after: its plan does not run: SystemExit: no room is called hub" in f for f in got) and any("no room or battle of the plan owns" in f for f in got), got


def test_an_entrance_of_a_scenes_own_is_in_the_starting_plans(tmp_path):
    pytest.importorskip("scipy")
    row = 'subject = "the square"'
    text = SOUND.replace(row, row + "\nscene_entrances = [7]").replace('changes = "water stands in the square"', 'changes = "water stands in the square"\nscene_entrances = [7, 8]')
    z = _scaffolded(tmp_path, text)
    assert 7 in checks.load_plan(z, "hub").arrivals and 7 in checks.load_plan(z, "hub_after").arrivals
    assert "STILL TO PLACE: P.exit for nothing, P.arrival for 8" in z.file("hub_after", "plan").read_text(encoding="utf-8")


def test_a_room_is_written_though_another_rooms_doors_do_not_turn_to_it(tmp_path, capsys, monkeypatch):
    """A later state that came into the plan after its neighbor had a file: the new room is not to blame. And nothing is written where no tool would run."""
    zone = _command()
    monkeypatch.setattr(checks, "live_ids", lambda: {})
    at = SOUND.index('[[room]]\nkey = "hub_after"')
    end = SOUND.index("[[beat]]")
    early = (SOUND[:at] + SOUND[end:]).replace('room = "hub_after"\nlight = "evening"', 'room = "hub"')
    d = _zone(tmp_path, early)
    assert zone.main(["rooms", str(d), "start", "hub"]) == 0
    (d / "zone.toml").write_text(SOUND, encoding="utf-8")
    assert zone.main(["rooms", str(d), "hub_after"]) == 0 and (d / "blockout" / "plans" / "hub_after.py").is_file()
    capsys.readouterr()
    assert zone.main(["check", str(d), "--no-floors"]) == 1 and "these doors do not lead here yet once flood is set: start.to_hub" in capsys.readouterr().out
    away = tmp_path / "elsewhere"
    shutil.copytree(_zone(tmp_path, SOUND, "third"), away)
    with pytest.raises(registry.ZoneError, match="does not stand right under studies/"):
        scaffold.make_rooms(registry.load(away))


def test_a_starting_floor_lies_where_the_views_are_taken_from(tmp_path):
    pytest.importorskip("scipy")
    z = registry.load(_zone(tmp_path, SOUND.replace("from = [[0, -500]]", "from = [[0, -500, 300], [100, -500, 300]]")))
    assert "P.terrace(L.rect(-800, -1500, 800, 300), 300)" in scaffold.plan_py(z, "start") and "P.walk.poly(" in scaffold.plan_py(z, "cave")


def test_a_slanted_doors_neighborhood_is_the_door_and_not_the_box_round_it():
    pytest.importorskip("scipy")
    L = checks.planlib()

    def said(at):
        P = L.Plan("x")
        P.walk.poly(L.rect(-1500, -1500, 1500, 1500))
        P.arrival(0, (900, -900), 0)
        P.arrival(1, at, 0)
        P.exit("slant", [(-1200, 400), (-400, 1200), (-540, 1340), (-1340, 540)])
        v, t, loops = P.walkmesh()
        return [w for w in P.check(loops, v, t) if "within 120" in w]
    assert said((-480, 480)) == [] and said((-720, 760)) != []


def test_a_placement_file_older_than_the_plan(tmp_path):
    pytest.importorskip("scipy")
    L = checks.planlib()
    z = registry.load(_zone(tmp_path))
    P = L.Plan("cave")
    P.walk.poly(L.rect(-800, -1500, 800, 400))
    P.arrival(0, (0, 0), 0)
    P.exit("to_hub", L.door_zone("west", -500, 150, 250)(-800))
    f = z.file("cave", "scene_toml")
    f.parent.mkdir(parents=True)
    zone = [list(p) for p in P.exits["to_hub"]]
    camera = "".join(f"{k} = {json.dumps(v)}\n" for k, v in z.cameras["cave"].items() if not isinstance(v, dict))
    text = f'[player]\nspawn = [0, 0]\n[[gateway]]\nname = "to_hub"\nto = 32001\nentrance = 2\nzone = {zone}\n[camera]\n{camera}'
    f.write_text(text, encoding="utf-8")
    assert list(checks.check_placement(z, "cave", P)) == []
    for old, new in (("spawn = [0, 0]", "spawn = [0, 50]"), ("to = 32001", "to = 32000"), ("entrance = 2", "entrance = 3")):
        f.write_text(text.replace(old, new, 1), encoding="utf-8")
        assert "older than the plan" in next(iter(checks.check_placement(z, "cave", P))).text
    for other in (text.replace(f"pitch = {json.dumps(z.cameras['cave']['pitch'])}", "pitch = 11"), text + "range = [768, 448]\n"):      # a wide one before
        f.write_text(other, encoding="utf-8")
        assert "(the camera, so run cams as well)" in next(iter(checks.check_placement(z, "cave", P))).text
    narrow = [[x, n / 2] for x, n in zone]
    for other, words in ((text + f'[[gateway]]\nname = "to_gone"\nto = 32009\nentrance = 1\nzone = {zone}\n', "(door to_gone)"), (text.replace(str(zone), str(narrow), 1), "(door to_hub)"),
                         (text.replace("spawn = [0, 0]", "spawn = [0, 0]\nface = 64"), "(arrival 0)")):
        f.write_text(other, encoding="utf-8")
        assert words in next(iter(checks.check_placement(z, "cave", P))).text
    f.write_text(text, encoding="utf-8")
    mesh, (v, _t, _loops) = f.with_name("walkmesh.obj"), P.walkmesh()
    for up, words in ((0, None), (90, "(the floor)")):                          # Heights are stored negated, as wire.py writes them.
        mesh.write_text("".join(f"v {x:.3f} {-up:.3f} {n:.3f}\n" for x, n in v), encoding="utf-8")
        got = list(checks.check_placement(z, "cave", P))
        assert (words in got[0].text) if words else got == []
    mesh.unlink()
    P.npc("Moss", (300, -900), 0)
    P.marker("stone", (100, 100))
    P.event("well", L.rect(-300, -300, -200, -200))
    f.write_text(text + '[[npc]]\nname = "Moss"\npos = [300, -800]\n[[event]]\nname = "gone"\nzone = [[0, 0], [1, 0], [1, 1], [0, 1]]\n', encoding="utf-8")
    assert "(person Moss, marker stone, look-at gone, look-at well)" in next(iter(checks.check_placement(z, "cave", P))).text


def test_a_later_state_may_use_its_base_rooms_entrance_in_highgales_table(monkeypatch):
    """blockout/rooms.py stopped the neighbors from wiring as soon as a later state was given its row. The state's own arrivals are its base's."""
    spec = importlib.util.spec_from_file_location("_hg_rooms", ROOT / "studies" / "aerie-campaign" / "blockout" / "rooms.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    before = {k: mod.incoming(k) for k in mod.ORDER}
    mod.ROOMS["yard_h"] = {**mod.ROOMS["yard"], "id": 31714, "name": "HG_YARD_H", "state_of": "yard"}
    assert {k: mod.incoming(k) for k in before} == before
    assert mod.incoming("yard_h") == before["yard"] and mod.check_graph() == []
    mod.ROOMS["yard_h"].pop("state_of")
    with pytest.raises(ValueError, match="entrance 2 is written by both"):
        mod.incoming("gate")


def test_people_are_known_by_name_and_strangers_refused():
    assert [sizes.model(n) for n in ("Quina", "geo_npc_f0_buc", "old_man")] == ["GEO_MAIN_F0_KUI", "GEO_NPC_F0_BUC", "GEO_NPC_F0_JJY"]
    with pytest.raises(registry.ZoneError, match="nobody is called"):
        sizes.model("the ferryman's aunt")


def test_a_sketch_shows_the_plan_where_the_camera_has_it(tmp_path):
    """The post of a [[show]] row stands on the canvas where ``Eye.at`` puts it, the game's window is framed round the leader, and a picture is
    drawn with what lies nearer in front."""
    pytest.importorskip("numpy")
    Image = pytest.importorskip("PIL.Image")
    d = _zone(tmp_path)
    z = registry.load(d)
    out = sketch.draw(z, ["start"])
    assert out == d / "out" / "sketch.png" and Image.open(out).size == (384 + 20, 448 + 40 + 20)
    p = sketch.picture(z, "start")
    img, eye = p.image(), views.Eye(z.cameras["ext"])
    assert p.stand == (0.0, -500.0, 0.0)
    left, top = eye.window((0, -500, 0))
    assert img.getpixel((200, int(top))) == (255, 255, 255)                      # the frame's upper edge
    x, y = eye.at((0, 250, 300))
    r, g, b = img.getpixel((round(x), round(y)))
    assert r > 1.5 * g and r > 1.5 * b                                           # "the gate", 400 high at (0, 300)
    q = sketch.Picture(z, "start")
    q.box(-300, 300, -200, -100, 0, 800, "#00ff00")
    q.box(-300, 300, 200, 300, 0, 800, "#ff0000")                                # behind it, drawn later
    r, g, b = q.image().getpixel(tuple(round(v) for v in eye.at((0, -200, 300))))
    assert g > r


def test_a_zones_own_sketch_draws_its_rooms_and_their_other_pictures(tmp_path):
    pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    d = _zone(tmp_path)
    (d / "sketch.py").write_text("import math\nfrom math import cos\n\ndef hub(p):\n    p.dark(0.1)\n    p.lamp((0, 0, 400))\n    p.floor()\n    p.drum(0, 0, 200, 100, 0, 500, '#888888', lid='#444444')\n"
                                 "    p.dome(400, 0, 150, 0, 200, '#336699')\n    p.stairs(-800, -400, -200, 0, 0, 300, 4, '#777777')\n    p.person(200, -600)\n    p.stand = (0, -900, 0)\n"
                                 "    p.glow((0, -10, 400), '#ff9900', 300)\n\ndef hub__under_water(p):\n    hub(p)\n    p.water([(-3000, -3000, 200), (3000, -3000, 200), (3000, 3000, 200), (-3000, 3000, 200)])\n",
                                 encoding="utf-8")
    z = registry.load(d)
    assert [(k, more, fn is None) for k, more, fn in sketch.scenes(z)] == [("start", "", True), ("hub", "", False), ("hub", "under water", False), ("cave", "", True),
                                                                          ("hub_after", "", True)]
    dry, wet = (sketch.picture(z, "hub", fn) for k, _more, fn in sketch.scenes(z) if k == "hub")
    assert dry.stand == (0.0, -900.0, 0.0) and abs(dry.rgb - wet.rgb).max() > 0.1
    with pytest.raises(registry.ZoneError, match="no room is called attic"):
        sketch.draw(z, ["attic"])


def test_a_sketch_of_a_drawn_room_has_its_floor_doors_and_people(tmp_path):
    pytest.importorskip("scipy")
    pytest.importorskip("PIL")
    d = _zone(tmp_path)
    for rel, text in _drawn("cave", 'P.npc("Moss", (300, 0), 0)', 'P.event("stone", L.rect(400, -50, 500, 50))').items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(text, encoding="utf-8")
    p = sketch.picture(registry.load(d), "cave")
    assert [w for _at, w, _c in p.words] == ["Moss"] and p.stand[:2] == (0.0, -500.0)
    img, eye = p.image(), p.eye
    r, g, b = img.getpixel(tuple(round(v) for v in eye.at((-740, -500, 3))))     # the door in the west, blue
    assert b > r


def test_a_scene_counts_as_wired_by_its_id_and_title():
    text = ('# S01 "In" is a remark at the top of the file\n\n[field]\nid = 1\n\n# S08 "Red cloth", the fight, and S09 "The flock scatters". Not staged yet: her part\n'
            '# of S15.\n[[cutscene]]\nonce = false\n\n[[npc]]\n# S10 "Cut" is spoken of here\nname = "x"\n')
    assert status._wired(text, ["S01", "S08", "S09", "S10", "S15"]) == ["S08", "S09"]


def test_status_counts_what_else_the_script_holds_and_survives_a_broken_one(tmp_path):
    d = _zone(tmp_path)
    (d / "story.toml").write_text(_story(rest='[[line_change]]\nroom = "ZT_CAVE"\nnpc = "Moss"\nafter = "flood"\nsay = "Wet."\n')["story.toml"], encoding="utf-8")
    text = status.table(registry.load(d), {32000: [("FF9CustomMap", "ZT_START")]})
    assert "in story.toml besides, wired or not (look in the rooms' files): 1 changed lines" in text
    assert "3 rooms; ways out 1, 2; rings 0; across 2" in text
    assert [line.split()[-1] for line in text.splitlines()[2:4]] == ["yes", "-"]
    (d / "story.toml").write_text('[story]\ntitle = "Try\n', encoding="utf-8")
    assert "story.toml cannot be read" in status.table(registry.load(d), {})


def test_status_names_the_work_that_only_another_branch_has(tmp_path):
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
    git("worktree", "add", "--detach", str(tmp_path / "side"))
    (tmp_path / "side" / "studies" / "try-zone" / "README.md").write_text("on no branch\n", encoding="utf-8")
    git("-C", "side", "add", ".")
    git("-C", "side", "commit", "-m", "the flag moves")
    assert ("NO BRANCH, only the worktree side", "the flag moves") in [(b, s) for _sha, _day, b, s in status.elsewhere(z)]
    git("commit", "--allow-empty", "-m", "the flag moves")                       # it has been brought over
    assert "the flag moves" not in [s for _sha, _day, _b, s in status.elsewhere(z)]


def test_the_command_line_says_how_it_went(tmp_path, capsys, monkeypatch):
    cli = _command()
    monkeypatch.setattr(cli.checks, "live_ids", lambda game=None: {})
    good = _zone(tmp_path)
    assert cli.main(["check", str(good), "--no-floors"]) == 0
    bad = _zone(tmp_path, SOUND.replace("id = 32002", "id = 32001"), "bad-zone")
    assert cli.main(["check", str(bad), "--no-floors"]) == 1
    assert cli.main(["rooms", str(bad)]) == 1 and not (bad / "blockout").exists()    # nothing is built on a plan with errors
    assert cli.main(["status", str(tmp_path)]) == 2
    assert cli.main(["builders", "cliff"]) == 0
    assert "K.cliff(" in capsys.readouterr().out
