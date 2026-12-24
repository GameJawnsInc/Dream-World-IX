"""A journey's starting state: one reader, whichever command builds the hub (journeystart.py).

gen-hub kept a row's own keys and dropped its [journey.seed] table; assemble-journey and deploy-journey kept the table
and dropped set_flags, set_words, party_add and party_remove. The same file gave two different hubs, and neither said
what it had left out. All pure: hand-written campaigns, no game install."""
from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from ff9mapkit import build, campaign, hub, journey, journeystart
from ff9mapkit.campaign import CampaignPlan, Member
from ff9mapkit.cli import main
from ff9mapkit.flags import FIRST_SAFE_FLAG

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
    warnings = journey.lint_manifest(journey.load_journeys(p))[1]
    assert len(warnings) == 1 and "nothing applies [journey.seed] inventory/equipment here" in warnings[0]


REPO = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("path", ["ff9mapkit/examples/world_hub/journeys.toml",
                                  "studies/overworld-topography/southern-ring/journeys.toml"])
def test_the_hubs_in_this_repo_lint_as_they_did(path):
    if not (REPO / path).is_file():
        pytest.skip("not in this checkout")
    assert journey.lint_manifest(journey.load_journeys(REPO / path)) == ([], [])


# ---------------------------------------------------------------- the words for it
def test_describe():
    assert journeystart.describe(journeystart.Start()) == ""
    s = journeystart.Start(2600, [{"flag": 1, "value": 1}] * 2, [{"byte": 297, "value": 1}], ["Vivi", 12], ["Garnet"])
    assert journeystart.describe(s) == "story 2600, 2 flags, 1 word, party +Vivi +12 -Garnet"
