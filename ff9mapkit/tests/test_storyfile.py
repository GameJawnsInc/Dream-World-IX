"""The story file (``story.toml``, ff9mapkit/storyfile.py): parse, round-trip, and every lint rule broken once.

A rule test breaks the clean fixture in one place and asserts the problem it names; the clean fixture is asserted
problem-free first, so every rule is proved able to fail and able to pass (a check that cannot fail is no check).
"""

from __future__ import annotations

import copy
import tomllib

import pytest

from ff9mapkit import cli, storyfile
from ff9mapkit.editor.model import SaveRefused

MEMBERS = ["HG_LIFT", "HG_CLOISTER", "HG_TOWER"]

CAMPAIGN = """\
[campaign]
name = "Test Heights"
mod_folder = "FF9CustomMap"
id_base = 31700
entry_field = "HG_LIFT"

[[field]]
name = "HG_LIFT"
id = 31700
toml = "HG_LIFT/hg_lift.field.toml"

[[field]]
name = "HG_CLOISTER"
id = 31701
toml = "HG_CLOISTER/hg_cloister.field.toml"

[[field]]
name = "HG_TOWER"
id = 31702
toml = "HG_TOWER/hg_tower.field.toml"
"""

# Clean: every short and long form, every line kind, every table, and no problem at all.
GOOD = '''\
[story]
title = "Test Heights"
when = "After the war."

[[side]]
name = "Burmecian"
color = "#2f5f8f"

[[side]]
name = "Alexandrian"
color = "#8f2f2f"

[[character]]
name = "Freya"
side = "Burmecian"

[[character]]
name = "Steiner"
side = "Alexandrian"

[[character]]
name = "Pell"
side = "Burmecian"
npc = "Old_Pell"

[[character]]
name = "Lotte"

[[room]]
name = "HG_YARD_H"
planned = true
note = "the yard with the airship landed"

[[room]]
name = "HG_LIFT"
short = "M1"

[[act]]
id = "I"
title = "The Bells"

[[act]]
id = "II"
title = "The Spur"

[[scene]]
id = "S01"
act = "I"
title = "Up out of the Mist"
requires_clear = ["arrived"]
sets = ["arrived"]
staging = """
The party arrives on the lift platform.
Pell is at the winch."""
room = "HG_LIFT"
cast = ["Pell", "Steiner"]
player = "Freya"
lines = [
  {who = "Pell", do = "cranks, then stops", say = "Last turn... and... there."},
  {who = "Steiner", do = "salute"},
  {who = "Freya", say = "He is with me."},
  {narration = "The basket swings and settles."},
  {wait = 30, note = "let it settle"},
]

[[scene]]
id = "S02"
act = "II"
title = "Nine bells"
starts = "after"
after_scene = "S01"
sets = ["bells_armed"]

[[scene.part]]
label = "the loft"
room = "HG_TOWER"
cast = ["Lotte"]
lines = [
  {caption = "The Bells."},
  {who = "Lotte", say = "A light on the spur!"},
]

[[scene.part]]
label = "the terraces"
room = "HG_YARD_H"
cast = ["Pell"]
lines = [
  {direction = "the knights' spears come up"},
  {blackout = "And for nine days after, nobody did anything but build."},
]

[[scene]]
id = "S03"
act = "II"
title = "The tower"
starts = "talk"
talk_to = "Lotte"
requires = ["bells_armed"]
room = "HG_TOWER"
cast = ["Lotte"]
player = "Steiner"
lines = [
  {who = "Lotte", say = "Visitors!"},
]

[[ate]]
id = "ATE-A"
title = "Pell writes a letter"
note = "Two letters, two rooms."

[[ate.part]]
label = "the letter"
room = "HG_CLOISTER"
requires = ["arrived"]
lines = [
  {who = "Pell", say = "Dear Lotte..."},
]

[[ate.part]]
label = "the reply"
room = "HG_TOWER"
requires = ["bells_armed"]
lines = [
  {who = "Lotte", say = "Dear Pell..."},
]

[[talk]]
id = "B1"
act = "I"
room = "HG_CLOISTER"
where = "the terrace stair"
requires = ["lever_pulled"]
lines = [
  {who = "Steiner", say = "Freya. Why did you stop me?"},
  {who = "Freya", say = "Because I won't promise before I've seen it."},
]

[[line_change]]
room = "HG_CLOISTER"
npc = "Old_Pell"
after = "bells_armed"
say = "Five spears."

[[line_change]]
room = "HG_TOWER"
npc = "Lotte"
after = "arrived"
absent = true
note = "she is on the wall"

[[examine_change]]
room = "HG_TOWER"
event = "logbook"
after = "bells_armed"
mode = "add"
text = "Night 1. Every lamp lit."

[[flag]]
name = "lever_pulled"
set_by = "the lever in HG_CLOISTER"
'''


@pytest.fixture
def campaign_dir(tmp_path):
    (tmp_path / "campaign.toml").write_text(CAMPAIGN, encoding="utf-8")
    (tmp_path / "story.toml").write_text(GOOD, encoding="utf-8")
    return tmp_path


def good():
    story, probs = storyfile.parse(GOOD)
    assert probs == []
    return story


def problems(story, members=MEMBERS):
    return storyfile.lint(story, members=members)


def texts(probs, level=None):
    return [p.text for p in probs if level is None or p.level == level]


# --------------------------------------------------------------------------- the clean story
def test_the_clean_story_has_no_problem():
    assert problems(good()) == []


def test_check_reads_the_campaign_beside_it(campaign_dir):
    story, probs = storyfile.check(campaign_dir / "campaign.toml")
    assert probs == []
    assert [s["id"] for s in story["scene"]] == ["S01", "S02", "S03"]


def test_story_path_resolves_a_folder_a_campaign_and_a_story(campaign_dir):
    want = campaign_dir / "story.toml"
    assert storyfile.story_path(campaign_dir) == want
    assert storyfile.story_path(campaign_dir / "campaign.toml") == want
    assert storyfile.story_path(want) == want


def test_normalized_every_beat_holds_its_lines_in_parts():
    story = good()
    s01, s02 = story["scene"][0], story["scene"][1]
    assert "room" not in s01 and "lines" not in s01
    assert s01["part"] == [{"room": "HG_LIFT", "cast": ["Pell", "Steiner"], "player": "Freya",
                            "lines": s01["part"][0]["lines"]}]
    assert len(s01["part"][0]["lines"]) == 5
    assert [p["label"] for p in s02["part"]] == ["the loft", "the terraces"]
    assert story["talk"][0]["lines"][1]["who"] == "Freya"
    bare, probs = storyfile.parse('[story]\ntitle = "Bare"\n')
    assert probs == [] and all(bare[k] == [] for k in storyfile.ARRAYS)


def test_short_and_long_forms_read_the_same():
    long_form = GOOD.replace('''room = "HG_LIFT"
cast = ["Pell", "Steiner"]
player = "Freya"
lines = [''', '''
[[scene.part]]
room = "HG_LIFT"
cast = ["Pell", "Steiner"]
player = "Freya"
lines = [''')
    assert long_form != GOOD
    story, probs = storyfile.parse(long_form)
    assert probs == []
    assert story == good()


def test_all_lines_walks_every_line_once():
    rows = list(storyfile.all_lines(good()))
    assert len(rows) == 5 + 2 + 2 + 1 + 1 + 1 + 2
    assert rows[5][:2] == ("scene", good()["scene"][1]) and rows[5][2:4] == (0, 0)


# --------------------------------------------------------------------------- round trip
def test_dumps_round_trips_and_is_stable():
    story = good()
    text = storyfile.dumps(story)
    back, probs = storyfile.parse(text)
    assert probs == []
    assert back == story
    assert storyfile.dumps(back) == text


def test_dumps_writes_the_short_form_for_one_plain_part_only():
    text = storyfile.dumps(good())
    assert text.count("[[scene.part]]") == 2              # S02's two parts; S01 and S03 are short
    assert text.count("[[ate.part]]") == 2
    assert '\nroom = "HG_LIFT"\ncast = ["Pell", "Steiner"]\nplayer = "Freya"\nlines = [\n' in text


def test_dumps_writes_one_script_line_per_text_line():
    text = storyfile.dumps(good())
    assert '  {who = "Pell", do = "cranks, then stops", say = "Last turn... and... there."},\n' in text
    assert '  {wait = 30, note = "let it settle"},\n' in text


def test_awkward_text_survives_the_round_trip():
    story = good()
    story["scene"][0]["staging"] = 'Quotes """ and \\ backslashes\nand a tab\there, ending in a quote"'
    story["scene"][0]["part"][0]["lines"][2]["say"] = 'He said "no".\nTwice.'
    back, probs = storyfile.parse(storyfile.dumps(story))
    assert probs == [] and back == story


def test_unknown_keys_are_kept_by_a_save(tmp_path):
    text = GOOD.replace('title = "Up out of the Mist"', 'title = "Up out of the Mist"\nmood = "grey"')
    story, probs = storyfile.parse(text)
    assert any("unknown key mood" in p.text for p in probs)
    back, _ = storyfile.parse(storyfile.dumps(story))
    assert back["scene"][0]["mood"] == "grey"


def test_save_writes_the_canonical_text(tmp_path):
    path = tmp_path / "story.toml"
    assert storyfile.save(path, good()) is None
    assert path.read_text(encoding="utf-8") == storyfile.dumps(good())
    assert not (tmp_path / "story.toml.bak").exists()


def test_save_keeps_a_commented_original(tmp_path):
    path = tmp_path / "story.toml"
    path.write_text("# my notes\n" + GOOD, encoding="utf-8")
    note = storyfile.save(path, good())
    assert note and "story.toml.bak" in note
    assert (tmp_path / "story.toml.bak").read_text(encoding="utf-8").startswith("# my notes")


def test_save_refuses_a_story_that_would_not_read_back(tmp_path):
    path = tmp_path / "story.toml"
    path.write_text(GOOD, encoding="utf-8")
    story = good()
    story["ate"][0]["room"] = "HG_TOWER"                 # beside an empty part list: reads back as a part
    story["ate"][0]["part"] = []
    with pytest.raises(SaveRefused, match="unchanged"):
        storyfile.save(path, story)
    assert path.read_text(encoding="utf-8") == GOOD
    story = good()
    story["story"]["when"] = {1, 2}                      # not a TOML value at all
    with pytest.raises(SaveRefused, match="unchanged"):
        storyfile.save(path, story)
    assert path.read_text(encoding="utf-8") == GOOD


def test_empty_is_a_clean_start():
    story = storyfile.empty("New")
    back, probs = storyfile.parse(storyfile.dumps(story))
    assert probs == [] and back == story
    assert problems(story) == []


def test_not_toml_is_a_story_error(tmp_path):
    with pytest.raises(storyfile.StoryError, match="not valid TOML"):
        storyfile.parse("[story\n")
    with pytest.raises(storyfile.StoryError, match="no story file"):
        storyfile.load(tmp_path / "story.toml")


# --------------------------------------------------------------------------- shape rules, each broken once
SHAPE_BREAKS = [
    ("unknown key, with a guess", 'title = "Up out of the Mist"', 'tittle = "Up out of the Mist"',
     "scene S01: unknown key tittle -- did you mean title?"),
    ("unknown root table", '[[flag]]\nname = "lever_pulled"', '[[flags]]\nname = "lever_pulled"',
     "unknown key flags -- did you mean flag?"),
    ("wrong type", 'sets = ["arrived"]', 'sets = "arrived"', "scene S01: sets must be a list of names"),
    ("a required key", 'id = "II"\ntitle = "The Spur"', 'id = "II"', "act II: needs a title"),
    ("story title", 'title = "Test Heights"\nwhen', 'when', "[story]: needs a title"),
    ("two kinds on one line", '{narration = "The basket swings and settles."}',
     '{narration = "The basket swings and settles.", caption = "x"}', "is narration and caption at once"),
    ("say without who", '{who = "Freya", say = "He is with me."}', '{say = "He is with me."}',
     "scene S01, line 3: say needs a who"),
    ("who on a narration", '{narration = "The basket', '{who = "Pell", narration = "The basket',
     "a narration line has no who"),
    ("a line that says nothing", '{wait = 30, note = "let it settle"}', '{note = "let it settle"}',
     "scene S01, line 5: says nothing"),
    ("an empty line", '{who = "Lotte", say = "Visitors!"}', '{who = "Lotte", say = "  "}', "its say is empty"),
    ("a wait of no frames", '{wait = 30,', '{wait = 0,', "wait is in frames and must be more than 0"),
    ("short form and parts at once", 'sets = ["bells_armed"]\n', 'sets = ["bells_armed"]\nroom = "HG_TOWER"\n',
     "scene S02: write room either on the scene itself or in its parts, not both"),
    ("a part needs a room", 'label = "the loft"\nroom = "HG_TOWER"\n', 'label = "the loft"\n',
     "scene S02, part 1: needs a room"),
    ("a change needs its keys", 'event = "logbook"\n', '', "examine change #1 (HG_TOWER ?): needs a event"),
]


@pytest.mark.parametrize("why,old,new,want", SHAPE_BREAKS, ids=[b[0] for b in SHAPE_BREAKS])
def test_a_shape_rule_fires_when_broken(why, old, new, want):
    assert old in GOOD, why
    story, probs = storyfile.parse(GOOD.replace(old, new, 1))
    assert any(want in p.text and p.level == "error" for p in probs), texts(probs)


# --------------------------------------------------------------------------- lint rules, each broken once
def _scene(story, sid):
    return next(s for s in story["scene"] if s["id"] == sid)


LINT_BREAKS = [
    ("duplicate beat id across kinds", lambda s: s["talk"][0].update(id="S01"),
     "talk S01: the id S01 is already scene S01's"),
    ("duplicate act", lambda s: s["act"].append({"id": "I", "title": "Again"}), "act I is defined twice"),
    ("duplicate character", lambda s: s["character"].append({"name": "Pell"}), "character Pell is defined twice"),
    ("unknown act", lambda s: _scene(s, "S03").update(act="III"), "scene S03: no act is called III"),
    ("scene with no act", lambda s: _scene(s, "S03").pop("act"), "scene S03: needs an act"),
    ("bad side colour", lambda s: s["side"][0].update(color="blue"), "side Burmecian: color must be #rrggbb"),
    ("unknown side", lambda s: s["character"][0].update(side="Burmecia"),
     "character Freya: no side is called Burmecia (did you mean Burmecian?)"),
    ("speaker not in the cast", lambda s: _scene(s, "S03")["part"][0]["lines"].append({"who": "Pell", "say": "Hi."}),
     "scene S03, line 2: Pell speaks but is not in this scene's cast"),
    ("speaker not a character", lambda s: s["talk"][0]["lines"].append({"who": "Corvin", "say": "Hi."}),
     "talk B1, line 3: Corvin is not a [[character]]"),
    ("cast not a character", lambda s: _scene(s, "S03")["part"][0]["cast"].append("Ondine"),
     "scene S03: Ondine is in the cast but not a [[character]]"),
    ("room not a member", lambda s: s["talk"][0].update(room="HG_CLOISTR"),
     "talk B1: HG_CLOISTR is not a campaign member (did you mean HG_CLOISTER?)"),
    ("a [[room]] row not a member", lambda s: s["room"][1].update(name="HG_LIFTT"),
     "room HG_LIFTT is not a campaign member"),
    ("a change's room", lambda s: s["line_change"][0].update(room="HG_YARD"), "HG_YARD is not a campaign member"),
    ("flag read, nothing sets it", lambda s: _scene(s, "S03").update(requires=["bells_rung"]),
     "scene S03: reads the flag bells_rung, but nothing in the story sets it"),
    ("a [[flag]] row with no set_by", lambda s: s["flag"][0].pop("set_by"),
     "talk B1: reads the flag lever_pulled, but nothing in the story sets it"),
    ("a change's flag", lambda s: s["examine_change"][0].update(after="logbook_given"),
     "reads the flag logbook_given, but nothing in the story sets it"),
    ("an ATE part's flag", lambda s: s["ate"][0]["part"][1].update(requires=["nope"]),
     "ATE ATE-A, part 2: reads the flag nope"),
    ("unknown start", lambda s: _scene(s, "S03").update(starts="talking"),
     "scene S03: starts is one of entry, talk, step, press, after (did you mean talk?)"),
    ("talk with no talk_to", lambda s: _scene(s, "S03").pop("talk_to"), 'scene S03: starts = "talk" needs talk_to'),
    ("talk_to outside the cast", lambda s: _scene(s, "S03").update(talk_to="Pell"),
     "scene S03: starts by talking to Pell, who is not in its cast"),
    ("zone on an entry scene", lambda s: _scene(s, "S01").update(zone="gust"),
     'scene S01: zone goes with starts = "step" or "press"'),
    ("step with no zone", lambda s: _scene(s, "S01").update(starts="step"), 'scene S01: starts = "step" needs zone'),
    ("after an unknown scene", lambda s: _scene(s, "S02").update(after_scene="S09"),
     "scene S02: no scene is called S09"),
    ("after itself", lambda s: _scene(s, "S02").update(after_scene="S02"), "scene S02: cannot start after itself"),
    ("a beat with no parts", lambda s: s["ate"][0].update(part=[]), "ATE ATE-A: needs a room and its lines"),
    ("absent and say", lambda s: s["line_change"][1].update(say="Hi."),
     "absent and say at once"),
    ("neither absent nor say", lambda s: s["line_change"][0].pop("say"), "needs a say (or absent = true"),
    ("examine mode", lambda s: s["examine_change"][0].update(mode="append"), "mode is replace or add"),
]


@pytest.mark.parametrize("why,brk,want", LINT_BREAKS, ids=[b[0] for b in LINT_BREAKS])
def test_a_lint_rule_fires_when_broken(why, brk, want):
    story = good()
    assert not any(want in t for t in texts(problems(story))), why
    brk(story)
    got = problems(story)
    assert any(want in p.text and p.level == "error" for p in got), texts(got)


WARN_BREAKS = [
    ("no campaign", None, "no campaign.toml beside the story, so its rooms are not checked"),
    ("a planned room that is built", lambda s: s["room"][0].update(name="HG_TOWER"),
     "room HG_TOWER is a campaign member now: drop planned = true"),
    ("an act with no scenes", lambda s: s["act"].append({"id": "III", "title": "Later"}), "act III has no scenes yet"),
    ("a part with no lines", lambda s: _scene(s, "S03")["part"][0].update(lines=[]), "scene S03: no lines yet"),
    ("a flag row nothing reads", lambda s: s["flag"].append({"name": "spare", "set_by": "x"}),
     "flag spare: nothing in the story reads it"),
    ("a word too wide for the window", lambda s: s["talk"][0]["lines"][0].update(say="A" + "W" * 60),
     "talk B1, line 1: too wide for the window even wrapped"),
    ("a change too wide", lambda s: s["examine_change"][0].update(text="W" * 60),
     "examine change #1 (HG_TOWER logbook): too wide"),
]


@pytest.mark.parametrize("why,brk,want", WARN_BREAKS, ids=[b[0] for b in WARN_BREAKS])
def test_a_warning_fires_when_broken(why, brk, want):
    story = good()
    assert not any(want in t for t in texts(problems(story))), why
    members = MEMBERS
    if brk is None:
        members = None
    else:
        brk(story)
    got = problems(story, members)
    assert any(want in p.text and p.level == "warning" for p in got), texts(got)


def test_a_part_with_no_cast_is_a_narration_scene():
    story = good()
    part = _scene(story, "S03")["part"][0]
    part["lines"].append({"who": "Pell", "say": "Hi."})
    assert any("Pell speaks but is not in this scene's cast" in t for t in texts(problems(story)))
    del part["cast"]                                     # narration: speakers carry a name, nobody is staged
    story["scene"][2].update(starts="entry")
    story["scene"][2].pop("talk_to")
    assert problems(story) == []
    part["lines"].append({"who": "Corvin", "say": "Hi."})
    assert any("Corvin is not a [[character]]" in t for t in texts(problems(story, MEMBERS), "error"))


def test_a_problem_carries_the_ref_the_tab_selects_by():
    story = good()
    _scene(story, "S02")["part"][1]["lines"].append({"who": "Lotte", "say": "Hi."})
    (p,) = [p for p in problems(story) if "speaks but" in p.text]
    assert p.ref == ("scene", "S02", 1, 2)
    assert p.text.startswith("scene S02, part 2, line 3:")


def test_the_writer_emits_only_known_tables_in_order():
    text = storyfile.dumps(good())
    heads = [ln for ln in text.splitlines() if ln.startswith("[")]
    order = [h.strip("[]").split(".")[0] for h in heads]
    ranks = [storyfile.ROOT_ORDER.index(k) for k in order]
    assert ranks == sorted(ranks)
    assert tomllib.loads(text)["story"]["title"] == "Test Heights"


def test_parse_does_not_change_its_input():
    raw = tomllib.loads(GOOD)
    keep = copy.deepcopy(raw)
    storyfile.normalize(raw)
    assert raw == keep


# --------------------------------------------------------------------------- the CLI
def test_cli_story_lint_passes_the_clean_story(campaign_dir, capsys):
    assert cli.main(["story", "lint", str(campaign_dir)]) == 0
    out = capsys.readouterr().out
    assert "story 'Test Heights' OK -- 3 scenes, 1 ATEs, 1 talks, 14 lines, 0 warning(s)" in out


def test_cli_story_lint_fails_a_broken_story(campaign_dir, capsys):
    path = campaign_dir / "story.toml"
    path.write_text(GOOD.replace('requires = ["bells_armed"]\nroom', 'requires = ["bells_rung"]\nroom'),
                    encoding="utf-8")
    assert cli.main(["story", "lint", str(path)]) == 2
    err = capsys.readouterr().err
    assert "error: scene S03: reads the flag bells_rung" in err and "FAILED -- 1 error(s)" in err


def test_cli_story_lint_says_when_there_is_no_story(tmp_path, capsys):
    assert cli.main(["story", "lint", str(tmp_path)]) == 2
    assert "no story file here" in capsys.readouterr().err
