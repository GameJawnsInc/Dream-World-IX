"""A journey's starting state: one reader, whichever command builds the hub (journeystart.py).

gen-hub kept a row's own keys and dropped its [journey.seed] table; assemble-journey and deploy-journey kept the table
and dropped set_flags, set_words, party_add and party_remove. The same file gave two different hubs, and neither said
what it had left out. All pure: hand-written campaigns, no game install."""
from __future__ import annotations

import struct
import tomllib
from pathlib import Path

import pytest

from ff9mapkit import build, campaign, eblint, flags, hub, journey, journeystart
from ff9mapkit.campaign import CampaignPlan, Member
from ff9mapkit.cli import main
from ff9mapkit.config import ModLayout
from ff9mapkit.content import choice, region
from ff9mapkit.eb import EbScript
from ff9mapkit.flags import FIRST_SAFE_FLAG

from ._ebengine import Engine

HUB = ('[hub]\nname = "H"\nid = 4500\narea = 21\nborrow_bg = "GRGR_MAP420_GR_CEN_0"\ncamera = "c.bgx"\n'
       'player_spawn = [404, 127]\nnarrator_pos = [600, 127]\n\n')
#: every way a row can say its starting state, at once
FULL_ROW = ('[[journey]]\nid = "dali"\nname = "Dali"\nentry = 30840\nentrance = 2\nset_scenario = 2600\n'
            'set_flags = [{ flag = 2647, value = 1 }, { flag = "MET_VIVI", value = 0 }]\n'
            'set_words = [{ byte = 297, value = 1 }]\nparty_add = ["garnet", 12]\nparty_remove = ["zidane"]\n'
            '[journey.seed]\nscenario = 2610\nflags = [{ flag = "met_vivi" }]\nparty = ["Vivi", "Garnet"]\n\n')
JOURNEY_FLAG = '[[flag]]\nname = "met_vivi"\nindex = 12000\n\n'


def _write(root, body, name="journeys.toml"):
    p = Path(root) / name
    p.write_text(HUB + body, encoding="utf-8", newline="\n")
    return p


def _campaign(root, folder, base, rooms, *, extra=None, flags=()):
    """A campaign of hand-made rooms; ``extra`` = {room: more toml for its file}."""
    cdir = Path(root) / folder
    plan = CampaignPlan(name=folder, mod_folder=f"FF9CustomMap-{folder}", id_base=base, flag_base=FIRST_SAFE_FLAG,
                        flags_per_field=64, entry_name=rooms[0], entry_entrance=0)
    plan.flags = list(flags)
    for i, name in enumerate(rooms):
        (cdir / name).mkdir(parents=True, exist_ok=True)
        (cdir / name / f"{name}.field.toml").write_text(
            f'[field]\nid = {base + i}\nname = "{name}"\narea = 11\n\n' + (extra or {}).get(name, ""),
            encoding="utf-8", newline="\n")
        plan.members.append(Member(0, base + i, name, "editable", 11, "", f"{name}/{name}.field.toml", False))
    (cdir / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8", newline="\n")
    return cdir


def _options(path):
    """The hub menu's rows, without the trailing stay row."""
    return tomllib.loads(Path(path).read_text(encoding="utf-8"))["choice"][0]["options"][:-1]


# ---------------------------------------------------------------- one file, one hub
def test_both_commands_build_the_same_hub_and_keep_all_of_it(tmp_path):
    p = _write(tmp_path, FULL_ROW + JOURNEY_FLAG)
    a, b = tmp_path / "gen.field.toml", tmp_path / "assembled.field.toml"
    assert main(["gen-hub", str(p), "--out", str(a)]) == 0
    assert main(["assemble-journey", str(p), "--out", str(b)]) == 0
    row = _options(a)[0]
    assert row == {"text": "Dali", "warp": 30840, "entrance": 2, "set_scenario": 2610,
                   "set_flags": [{"flag": 2647, "value": 1}, {"flag": 12000, "value": 0}, {"flag": 12000, "value": 1}],
                   "set_words": [{"byte": 297, "value": 1}],
                   "party_add": ["garnet", 12, "Vivi"], "party_remove": ["zidane"]}
    assert a.read_text(encoding="utf-8") == b.read_text(encoding="utf-8")


def test_the_generated_hub_passes_the_room_builds_own_checks(tmp_path):
    out = tmp_path / "hub.field.toml"
    journey.generate_hub(_write(tmp_path, FULL_ROW + JOURNEY_FLAG), out_path=out)
    (tmp_path / "c.bgx").write_bytes(b"")
    assert build.validate(build.FieldProject.load(out)) == []


def test_a_journey_through_campaigns_keeps_the_rows_keys_too(tmp_path):
    """...and a name is looked up as the first room's own file would: its table, its campaign's, the journey's."""
    _campaign(tmp_path, "ca", 6000, ["A1", "A2"], flags=[{"name": "shared", "index": 12100}],
              extra={"A1": '[[flag]]\nname = "own"\nindex = 12200\n',
                     "A2": '[[playable]]\nid = 13\nname = "Vaan"\nborrow = "zidane"\n'})
    p = _write(tmp_path, '[[journey]]\nid = "arc"\ncampaigns = ["ca"]\nentry = { campaign = "ca", field = "A1" }\n'
                         'set_flags = [{ flag = "own" }, { flag = "shared" }, { flag = "met_vivi" }]\n'
                         'party_remove = ["Zidane"]\n[journey.seed]\nparty = ["vaan", "Vivi"]\n\n' + JOURNEY_FLAG)
    m = journey.load_journeys(p)
    assert journey.lint_manifest(m)[0] == []
    row, = journey.manifest_to_hub_spec(m).journeys
    assert [f["flag"] for f in row.set_flags] == [12200, 12100, 12000]
    assert row.party_add == [13, "Vivi"] and row.party_remove == ["Zidane"]       # the hub has no [[playable]] table


# ---------------------------------------------------------------- a wrong value is said, never left out
@pytest.mark.parametrize("line, says", [
    ('set_scenario = 99999', "set_scenario 99999 out of range"),
    ('set_flags = [{ flag = "nope" }]', "unknown flag name 'nope'"),
    ('set_flags = [{ flag = 20000 }]', "outside the save's story flags"),
    ('set_flags = [{ flag = 8720, value = 2 }]', "must be 0 or 1"),
    ('set_flags = [{ value = 1 }]', "each row is {flag ="),
    ('set_words = [{ byte = 2047, value = 1 }]', "byte = 0-2046"),
    ('set_words = [{ byte = 208, value = 70000 }]', "value = 0-65535"),
    ('party_add = ["Vaan"]', "unknown party member 'Vaan'"),
    ('party_remove = [99]', "party member index 99 out of range"),
])
def test_the_lint_reports_what_the_build_would_refuse(tmp_path, capsys, line, says):
    p = _write(tmp_path, f'[[journey]]\nid = "a"\nentry = 4100\n{line}\n')
    for command in (["lint-journey", str(p)], ["gen-hub", str(p), "--out", str(tmp_path / "x.toml")],
                    ["assemble-journey", str(p), "--out", str(tmp_path / "x.toml")]):
        assert main(command) == 2
        assert says in capsys.readouterr().err, command
    assert not (tmp_path / "x.toml").exists()


@pytest.mark.parametrize("line, says", [
    ('set_scenario = "soon"', "set_scenario must be a whole number"), ('set_scenario = true', "must be a whole number"),
    ('entrance = 1.5', "entrance must be a whole number"), ('set_flags = [2647]', "set_flags must be a list of"),
    ('set_words = "208=0"', "set_words must be a list of"), ('party_add = [["Vivi"]]', "party_add must be a list of"),
    ('party_add = [true]', "party_add must be a list of"), ('seed = 5', "[journey.seed] must be a table"),
])
def test_a_wrong_shape_is_a_sentence_and_not_a_traceback(tmp_path, capsys, line, says):
    p = _write(tmp_path, f'[[journey]]\nid = "a"\nentry = 4100\n{line}\n')
    for command in (["lint-journey", str(p)], ["gen-hub", str(p)], ["assemble-journey", str(p)]):
        assert main(command) == 2
        err = capsys.readouterr().err
        assert "'a'" in err and says in err, command


def test_one_of_a_thing_needs_no_list(tmp_path):
    """`party_add = "vivi"` was read letter by letter, and one flag table on its own crashed."""
    p = _write(tmp_path, '[[journey]]\nid = "a"\nentry = 4100\nset_flags = { flag = 8720 }\nparty_add = "vivi"\n')
    row, = hub.load_journeys(p).journeys
    assert row.set_flags == [{"flag": 8720, "value": 1}] and row.party_add == ["vivi"]


# ---------------------------------------------------------------- a key nothing reads is said too
def test_a_key_nothing_reads_is_reported_with_what_it_was_meant_to_be(tmp_path, capsys):
    p = _write(tmp_path, '[[journey]]\nid = "a"\nentry = 4100\nset_flag = [{ flag = 8720 }]\nscenario = 5\n'
                         '[journey.seed]\nset_flags = [{ flag = 8720 }]\nset_words = []\nentrance = 2\n')
    for command in (["lint-journey", str(p)], ["gen-hub", str(p)], ["assemble-journey", str(p)]):
        assert main(command) == 0
        err = capsys.readouterr().err
        for says in ("reads 'set_flag', so it has no effect -- did you mean 'set_flags'?",
                     "reads 'scenario', so it has no effect -- did you mean 'set_scenario'?",
                     "[journey.seed]: nothing reads 'set_flags', so it has no effect -- did you mean 'flags'?",
                     "reads 'set_words', so it has no effect -- did you mean 'set_words' on the [[journey]] row itself?",
                     "reads 'entrance', so it has no effect -- did you mean 'entrance' on the [[journey]] row itself?"):
            assert err.count(says) == 1, (command, says, err)


def test_two_different_beats_on_one_row_are_reported(tmp_path):
    p = _write(tmp_path, '[[journey]]\nid = "a"\nentry = 4100\nset_scenario = 1\n[journey.seed]\nscenario = 2\n')
    m = journey.load_journeys(p)
    assert any("the second one wins" in w for w in journey.lint_manifest(m)[1])
    assert journey.manifest_to_hub_spec(m).journeys[0].set_scenario == 2


def test_items_on_a_row_nothing_deploys_are_reported(tmp_path):
    p = _write(tmp_path, '[[journey]]\nid = "a"\nentry = 4100\n[journey.seed]\ninventory = [["Potion", 5]]\n')
    (tmp_path / "a.field.toml").write_text("[field]\nid = 4100\n", encoding="utf-8")
    warnings = journey.lint_manifest(journey.load_journeys(p))[1]
    assert len(warnings) == 1 and "nothing applies [journey.seed] inventory/equipment here" in warnings[0]


REPO = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("path, missing", [("ff9mapkit/examples/world_hub/journeys.toml", ["dali"]),
                                           ("studies/overworld-topography/southern-ring/journeys.toml", [])])
def test_the_hubs_in_this_repo_lint_as_they_did(path, missing):
    """...but for the bundled World Hub's first row, whose field (a fork of Dali) no file in the repository makes."""
    if not (REPO / path).is_file():
        pytest.skip("not in this checkout")
    errors, warnings = journey.lint_manifest(journey.load_journeys(REPO / path))
    assert errors == [] and [w.split("'")[1] for w in warnings if "which this project does not make" in w] == missing
    assert len(warnings) == len(missing)


# ---------------------------------------------------------------- New Game straight into the first room
def _script(body: bytes) -> bytes:
    """A one-function event script whose Main_Init is ``body``."""
    head = bytearray(0x80)
    head[:2], head[3] = b"EV", 1
    code = bytes([0, 1]) + struct.pack("<HH", 0, 4) + body
    return bytes(head) + struct.pack("<HHBBH", 8, len(code), 0, 0, 0) + code


def _enter(eb: bytes, save: Engine) -> dict:
    """Walk into the room whose script is ``eb``: run its Main_Init on ``save``. What the save holds afterwards."""
    script = EbScript.from_bytes(eb)
    func = script.entry(0).func_by_tag(0)
    save.run(script.data[func.abs_start:func.abs_end])
    return {"party": set(save.party), **{k: v for k, v in save.scalars.items() if k.startswith("Global.")}}


START = journeystart.Start(2600, [{"flag": 8720, "value": 1}], [{"byte": 297, "value": 1}], ["vivi", "steiner"], ["garnet"])
ROOM = ('[field]\nid = 30000\nname = "FIRST"\narea = 11\ntext_block = 1073\n\n[camera]\npitch = 45\n\n[walkmesh]\n'
        'quad = [[-1000, -100], [1000, -100], [1000, -1000], [-1000, -1000]]\n\n[player]\nspawn = [0, -300]\n')


def _built(tmp_path, monkeypatch, start, *, forked, body=b"\x04"):
    """The first room's script as a build ships it, for a forked room or one from scratch."""
    toml = tmp_path / "first.field.toml"
    toml.write_text(ROOM + ('\n[verbatim_eb]\nbin = "d.bin"\ndonor = 300\n' if forked else ""), encoding="utf-8")
    (tmp_path / "d.bin").write_bytes(_script(body))
    monkeypatch.setattr(build, "build_script", lambda *a, **k: _script(body))      # needs the game's blank room
    project = build.FieldProject.load(toml)
    project.journey_start = start
    out = tmp_path / "mod"
    build.build_mod([project], out, mod_name="FF9CustomMap")
    ebs = {p.read_bytes() for p in out.rglob("EVT_FIRST.eb.bytes")}
    assert len(ebs) == 1 and ModLayout(out).eb_path("us", "EVT_FIRST.eb.bytes").is_file()
    return ebs.pop()


@pytest.mark.parametrize("forked", [False, True])
def test_the_first_room_sets_the_start_once(tmp_path, monkeypatch, forked):
    """It was the room's own [startup] / [party], which run at EVERY entry: walking back in put the story back to its
    first beat, and undid whatever the player had done with the party."""
    eb = _built(tmp_path, monkeypatch, journeystart.option(START), forked=forked)
    assert eblint.lint_eb(eb) == []
    save = Engine()                                                      # New Game clears the save's variables
    save.party = {0, 2}
    assert _enter(eb, save) == {"party": {0, 1, 3}, "Global.UInt16[0]": 2600, "Global.UInt16[297]": 1,
                                "Global.Bit[8720]": 1, f"Global.Bit[{flags.JOURNEY_START_FLAG}]": 1}
    save.party = {0, 2}                                                  # the player plays on, and walks back in
    save.scalars.update({"Global.UInt16[0]": 2660, "Global.UInt16[297]": 7, "Global.Bit[8720]": 0})
    assert _enter(eb, save) == {"party": {0, 2}, "Global.UInt16[0]": 2660, "Global.UInt16[297]": 7,
                                "Global.Bit[8720]": 0, f"Global.Bit[{flags.JOURNEY_START_FLAG}]": 1}


def test_the_room_gets_the_bytes_the_hubs_menu_row_runs(tmp_path, monkeypatch):
    p = _write(tmp_path, FULL_ROW + JOURNEY_FLAG)
    m = journey.load_journeys(p)
    journey.generate_hub(p, out_path=tmp_path / "hub.field.toml")
    row = {k: v for k, v in _options(tmp_path / "hub.field.toml")[0].items() if k not in ("text", "warp", "entrance")}
    start = journeystart.option(journey.starting_state(m.journeys[0], {}, journey.manifest_flag_names(m))[0])
    eb = _built(tmp_path, monkeypatch, start, forked=False)
    assert choice.option_body(row) in eb and len(choice.option_body(row)) > 40


def test_the_start_runs_before_the_rooms_own(tmp_path, monkeypatch):
    """As it does through the hub, where the pick is over before the room loads."""
    own = region.set_var(region.GLOB_UINT16, 0, 2610)
    eb = _built(tmp_path, monkeypatch, journeystart.option(START), forked=True, body=own + b"\x04")
    assert _enter(eb, Engine())["Global.UInt16[0]"] == 2610


@pytest.mark.parametrize("forked", [False, True])
def test_a_room_with_no_start_is_built_as_before(tmp_path, monkeypatch, forked):
    assert _built(tmp_path, monkeypatch, None, forked=forked) == _script(b"\x04")


SEEDED = ('[[journey]]\nid = "{0}"\ncampaigns = ["{1}"]\nentry = {{ campaign = "{1}", field = "A1" }}\n'
          '[journey.seed]\nscenario = {2}\nparty = ["Vivi"]\n\n')


def test_only_new_game_into_the_first_room_puts_the_start_in_it(tmp_path):
    _campaign(tmp_path, "ca", 6000, ["A1", "A2"])
    m = journey.load_journeys(_write(tmp_path, SEEDED.format("a", "ca", 2600)))
    for newgame in ("none", "hub"):
        plan = journey.build_deploy_plan(m, newgame=newgame)
        assert [s.start for s in plan.campaign_steps] == [None], newgame
    step, = journey.build_deploy_plan(m, newgame="entry").campaign_steps
    assert step.start == journeystart.Start(2600, party_add=["Vivi"]) and step.seed_blocks is None


def test_a_campaign_two_journeys_start_in_gives_each_its_own(tmp_path):
    """It was built with the first journey's start in its first room, so the second journey began as the first."""
    _campaign(tmp_path, "ca", 6000, ["A1", "A2"])
    m = journey.load_journeys(_write(tmp_path, SEEDED.format("day", "ca", 2600) + SEEDED.format("night", "ca", 7000)))
    step, = journey.build_deploy_plan(m, newgame="hub").campaign_steps
    assert step.start is None and step.is_entry
    assert [r.set_scenario for r in journey.manifest_to_hub_spec(m).journeys] == [2600, 7000]
    assert journey.lint_manifest(m) == ([], [])


def test_the_new_game_files_of_two_journeys(tmp_path):
    """Each file exists once for the whole hub: the first journey's stands, one only the second writes is kept, and
    the lint says so."""
    _campaign(tmp_path, "ca", 6000, ["A1"])
    body = SEEDED.format("day", "ca", 1) + 'inventory = [["Potion", 5]]\n'
    second = SEEDED.format("night", "ca", 2) + ('inventory = [["Ether", 1]]\nequipment = [{ character = "Vivi" }]\n'
                                                '[[journey.tuning.character]]\ncharacter = "Vivi"\nmagic = 50\n')
    m = journey.load_journeys(_write(tmp_path, body.replace("\n\ninv", "\ninv") + second.replace("\n\ninv", "\ninv")))
    step, = journey.build_deploy_plan(m).campaign_steps
    assert step.seed_blocks == {"start_inventory": {"items": [["Potion", 5]]}, "equipment": [{"character": "Vivi"}],
                                "player_csv": {"character": [{"character": "Vivi", "magic": 50}]}}
    said = [w for w in journey.lint_manifest(m)[1] if "only one of them counts" in w]
    assert len(said) == 1 and "'day', 'night' each set [journey.seed] start_inventory" in said[0]


@pytest.mark.parametrize("room, says", [
    ("[startup]\nscenario = 2610\n", "every time it is entered"),
    ("[startup]\nscenario = 2610\nonce = 8900\n", "the first time it is entered"),
    ('[startup]\nscenario = "Dali"\n', "story "),
    ('[party]\nremove = ["vivi"]\n', "no Vivi in the party"),
])
def test_a_first_room_that_overrides_the_start_is_reported(tmp_path, room, says):
    _campaign(tmp_path, "ca", 6000, ["A1", "A2"], extra={"A1": room})
    m = journey.load_journeys(_write(tmp_path, SEEDED.format("a", "ca", 7000)))
    errors, warnings = journey.lint_manifest(m)
    said = [w for w in warnings if "its first room A1 sets its own starting state" in w]
    assert errors == [] and len(said) == 1 and says in said[0], warnings


@pytest.mark.parametrize("room", ["", "[startup]\nscenario = 7000\n", '[startup]\nflags = [{ flag = 8800 }]\n',
                                  '[party]\nadd = ["vivi", "quina"]\n'])
def test_a_first_room_that_agrees_is_not(tmp_path, room):
    _campaign(tmp_path, "ca", 6000, ["A1", "A2"], extra={"A1": room})
    assert journey.lint_manifest(journey.load_journeys(_write(tmp_path, SEEDED.format("a", "ca", 7000)))) == ([], [])


def test_replaced():
    a = journeystart.Start(2600, [{"flag": 1, "value": 1}, {"flag": 2, "value": 1}], [{"byte": 236, "value": 3}],
                           ["Vivi"], ["Garnet"])
    b = journeystart.Start(2610, [{"flag": 1, "value": 0}, {"flag": 2, "value": 1}], [{"byte": 236, "value": 0}],
                           ["dagger"], [1])
    assert journeystart.replaced(a, b) == ["story 2610, not 2600", "flag 1 = 0, not 1", "word 236 = 0, not 3",
                                           "no Vivi in the party", "Garnet in the party"]
    assert journeystart.replaced(a, journeystart.Start()) == journeystart.replaced(journeystart.Start(), b) == []


# ---------------------------------------------------------------- the words for it
def test_describe():
    assert journeystart.describe(journeystart.Start()) == ""
    s = journeystart.Start(2600, [{"flag": 1, "value": 1}] * 2, [{"byte": 297, "value": 1}], ["Vivi", 12], ["Garnet"])
    assert journeystart.describe(s) == "story 2600, 2 flags, 1 word, party +Vivi +12 -Garnet"
