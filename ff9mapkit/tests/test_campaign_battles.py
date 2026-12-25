"""A campaign's own battles: the ``[[battle]]`` rows of campaign.toml (campaignbattles.py).

A boss that a story starts used to be nobody's business but its author's: the story's check didn't mention it, its deploy
left it out (and took out one that had been put into its folder), and the zip for players was made without it.

All pure: the rooms are built with stand-ins for the game's bytes, and the battles are made-up files of the right names."""
from __future__ import annotations

import re
import tomllib

import pytest

from ff9mapkit import build, campaign, campaignbattles, journey, stamp
from ff9mapkit.battle.build import BattleProject, build_battle_mod, validate_battle
from ff9mapkit.campaign import Battle, CampaignError
from ff9mapkit.config import LANGS, ModLayout

from ._playthrough import stand_in
from .test_battle import _write_scene
from .test_home_hub import _camera
from .test_journey_doors import BODY
from .test_journeystart import _campaign, _write

FIGHT = '\n[encounter]\nscene = {}\nfreq = 60\n'
OWN = '[battlemap]\nbbg = "{bbg}"\nfbx = "{bbg}.fbx"\nscene_id = {number}\nscene_name = "{name}"\n'
TUNED = '\n[[battle_enemy]]\nname = "Lamp Moth"\nlevel = 9\n'


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    stand_in(monkeypatch)


def _battle(folder, number=31720, name="LAMP_MOTH", bbg="BBG_B320", *, more="", files=None, shape="; a map\n"):
    """A battle with a scene and a map of its own; ``files`` = the folder of what comes from the game, None = this one."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "battle.toml").write_text(OWN.format(bbg=bbg, number=number, name=name) + more, encoding="utf-8")
    at = files or folder
    at.mkdir(parents=True, exist_ok=True)
    (at / f"{bbg}.fbx").write_text(shape, encoding="ascii")
    (at / "image0.png").write_bytes(b"PNG " + name.encode())
    _write_scene(at)
    return folder / "battle.toml"


def _lamp(root, *rows, extra=FIGHT.format(31720), folder="lamp", first=6000):
    """A campaign of two rooms, the second with ``extra``, that lists ``rows`` = the paths of its battles, or whole rows."""
    a, b = folder.upper(), f"{folder.upper()}_1"
    cdir = _campaign(root, folder, first, [a, b], extra={a: BODY, b: BODY + extra})
    _camera(root)
    _say(cdir, *rows)
    return cdir


def _say(cdir, *rows):
    plan = _plan(cdir)
    plan.battles = [r if isinstance(r, Battle) else Battle(r) for r in rows]
    (cdir / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8", newline="\n")


def _plan(cdir):
    return campaign.load_campaign(cdir / "campaign.toml")


def _build(cdir, **kw):
    return campaign.build_campaign(cdir / "campaign.toml", **kw)


def _lint(cdir):
    return campaign.lint_campaign(_plan(cdir), cdir)


def _files(root) -> dict:
    return {f.relative_to(root).as_posix(): f.read_bytes() for f in root.rglob("*") if f.is_file()}


def _line(dist, start) -> list:
    return [ln for ln in (dist / "DictionaryPatch.txt").read_text(encoding="utf-8").splitlines() if ln.startswith(start)]


# ---------------------------------------------------------------- the rows
def test_the_rows_are_written_and_read_again(tmp_path):
    cdir = _lamp(tmp_path, "MOTH/battle.toml", Battle("OWL/battle.toml", "out/owl"))
    text = (cdir / "campaign.toml").read_text(encoding="utf-8")
    assert tomllib.loads(text)["battle"] == [{"toml": "MOTH/battle.toml"}, {"toml": "OWL/battle.toml", "files": "out/owl"}]
    assert tomllib.loads(text)["format"] == 2                           # an older kit says so, and doesn't pass over them
    assert _plan(cdir).battles == [Battle("MOTH/battle.toml"), Battle("OWL/battle.toml", "out/owl")]
    assert text == campaign.render_campaign_toml(_plan(cdir))
    _say(cdir)
    assert "battle" not in tomllib.loads((cdir / "campaign.toml").read_text(encoding="utf-8"))


@pytest.mark.parametrize("typed, says", [
    ('[battle]\ntoml = "MOTH/battle.toml"\n', r"\[\[battle\]\]"),
    ("[[battle]]\n", "toml"),
    ("[[battle]]\ntoml = 5\n", "toml"),
    ('[[battle]]\ntoml = "MOTH/battle.toml"\nfiles = 5\n', "files"),
])
def test_a_row_that_says_nothing_useful_is_refused_in_words(tmp_path, typed, says):
    cdir = _lamp(tmp_path)
    p = cdir / "campaign.toml"
    p.write_text(p.read_text(encoding="utf-8") + "\n" + typed, encoding="utf-8")
    with pytest.raises(CampaignError, match=says):
        campaign.load_campaign(p)


# ---------------------------------------------------------------- one build for the rooms and their battles
def test_the_campaign_s_mod_has_its_battle(tmp_path):
    cdir = _lamp(tmp_path, "MOTH/battle.toml")
    toml = _battle(cdir / "MOTH", more=TUNED)
    info, dist = _build(cdir), cdir / "dist"

    build_battle_mod([BattleProject.load(toml)], tmp_path / "alone")                # what `battle-build` makes of it
    alone = {f: data for f, data in _files(tmp_path / "alone").items() if "/" in f}
    assert alone and alone.items() <= _files(dist).items()
    assert _line(dist, "BattleScene") == ["BattleScene 31720 LAMP_MOTH BBG_B320"]
    assert len(_line(dist, "FieldScene")) == 2
    assert "AnyEnemyByName: Lamp Moth" in (dist / "BattlePatch.txt").read_text(encoding="utf-8")

    (row,) = info["battles"]
    assert (row["id"], row["name"], row["bbg"]) == (31720, "LAMP_MOTH", "BBG_B320") and set(row["files"]) == set(alone)
    assert stamp.battles_of(stamp.read(dist)) == [row] and stamp.verify(dist).clean


def test_building_again_changes_nothing(tmp_path):
    cdir = _lamp(tmp_path, "MOTH/battle.toml", "OWL/battle.toml")
    _battle(cdir / "MOTH", more=TUNED)
    _battle(cdir / "OWL", 31721, "LAMP_OWL", "BBG_B321", more=TUNED.replace("Moth", "Owl"))
    _build(cdir)
    first = {f: d for f, d in _files(cdir / "dist").items() if f != stamp.STAMP_NAME}
    _build(cdir)
    assert {f: d for f, d in _files(cdir / "dist").items() if f != stamp.STAMP_NAME} == first


def test_a_battle_that_was_taken_out_leaves_nothing_behind(tmp_path):
    cdir = _lamp(tmp_path)
    _build(cdir)
    without = {f: d for f, d in _files(cdir / "dist").items() if f != stamp.STAMP_NAME}
    folders = {d for d in (cdir / "dist").rglob("*") if d.is_dir()}
    _battle(cdir / "MOTH", more=TUNED)
    _say(cdir, "MOTH/battle.toml")
    _build(cdir)
    assert _line(cdir / "dist", "BattleScene")
    _say(cdir)
    _build(cdir)
    assert {f: d for f, d in _files(cdir / "dist").items() if f != stamp.STAMP_NAME} == without
    assert {d for d in (cdir / "dist").rglob("*") if d.is_dir()} == folders
    assert "battles" not in stamp.read(cdir / "dist")


def test_a_battle_that_was_renamed_leaves_no_old_files(tmp_path):
    cdir = _lamp(tmp_path, "MOTH/battle.toml")
    _battle(cdir / "MOTH")
    _build(cdir)
    _battle(cdir / "MOTH", name="LAMP_WASP")
    _build(cdir)
    assert not [f for f in _files(cdir / "dist") if "LAMP_MOTH" in f]
    assert _line(cdir / "dist", "BattleScene") == ["BattleScene 31720 LAMP_WASP BBG_B320"]


def test_the_game_s_files_may_lie_elsewhere(tmp_path):
    """battle.toml belongs into a repository, and what was forked from the game doesn't."""
    cdir = _lamp(tmp_path, Battle("MOTH/battle.toml", "out/moth"))
    toml = _battle(cdir / "MOTH", files=cdir / "out" / "moth")
    p = BattleProject.load(toml)
    assert (p.base_dir, p.beside, p.missing) == (cdir / "out" / "moth", cdir / "MOTH", [])
    _build(cdir)
    assert _line(cdir / "dist", "BattleScene") == ["BattleScene 31720 LAMP_MOTH BBG_B320"]
    assert campaignbattles.campaign_of(toml)[1] == cdir
    (cdir / "out" / "moth" / "battle.toml").write_text(toml.read_text(encoding="utf-8"), encoding="utf-8")
    assert campaignbattles.campaign_of(cdir / "out" / "moth" / "battle.toml")[2] == Battle("MOTH/battle.toml", "out/moth")
    assert campaignbattles.campaign_of(_battle(tmp_path / "ELSE")) is None


def test_the_map_of_a_battle_of_the_game_can_be_the_campaign_s(tmp_path):
    """No number of its own: the file only changes what the game's battle 67 is fought on."""
    cdir = _lamp(tmp_path, "SHED/battle.toml", extra=FIGHT.format(67))
    toml = _battle(cdir / "SHED", bbg="BBG_B013")
    toml.write_text('[battlemap]\nbbg = "BBG_B013"\nrepoint_scene = 67\n', encoding="utf-8")
    info = _build(cdir)
    text = (cdir / "dist" / "BattlePatch.txt").read_text(encoding="utf-8")
    assert "Battle: 67\nBattleBackground BBG_B013" in text and not _line(cdir / "dist", "BattleScene")
    assert [(b["id"], b["name"], b["bbg"]) for b in info["battles"]] == [(None, "BBG_B013", "BBG_B013")]
    assert _lint(cdir) == ([], [])


def test_a_weapon_s_own_model_is_registered_by_a_whole_build(tmp_path, monkeypatch):
    """Its line came out of the build after DictionaryPatch.txt was written, so only a room deployed alone had it."""
    monkeypatch.setattr(build, "_emit_item_data", lambda projects, layout: ([], ["3DModel 31990 GEO_WEP_B1_LAMP"]))
    cdir = _lamp(tmp_path)
    _build(cdir)
    assert _line(cdir / "dist", "3DModel") == ["3DModel 31990 GEO_WEP_B1_LAMP"]


# ---------------------------------------------------------------- what is wrong with them
def test_files_that_are_not_there_stop_the_build_and_not_the_check(tmp_path):
    """As for a room: whoever fetches the repository has none of the game's files yet."""
    cdir = _lamp(tmp_path, "MOTH/battle.toml")
    toml = _battle(cdir / "MOTH")
    for f in (cdir / "MOTH").rglob("*"):
        if f.is_file() and f != toml:
            f.unlink()
    errors, warnings = _lint(cdir)
    assert errors == [] and len(warnings) == 1
    assert "MOTH/battle.toml: the build needs files that are not there: BBG_B320.fbx, scene/dbfile0000" in warnings[0]
    with pytest.raises(CampaignError, match="the build needs files that are not there"):
        _build(cdir)
    assert not (cdir / "dist").exists()
    info = _build(cdir, allow_artless=True)
    assert info["battles"] == [] and any("is not in this build" in w for w in info["warnings"])


@pytest.mark.parametrize("change, says", [
    (lambda c: _battle(c / "MOTH", 6001), "battle MOTH/battle.toml and room LAMP_1 have the same number (6001)"),
    (lambda c: _battle(c / "MOTH", 700), "scene_id 700 out of the custom band"),
    (lambda c: _battle(c / "MOTH", 9005), "world-map hole"),
    (lambda c: _battle(c / "MOTH", name="LAMP MOTH"), "letters, digits and underscores"),
    (lambda c: _battle(c / "MOTH", name="EF_R007"), "one of the game's own battles"),
    (lambda c: (c / "MOTH" / "battle.toml").unlink(), "there is no such file"),
    (lambda c: (c / "MOTH" / "battle.toml").write_text("[battlemap\n"), "can't be read"),
    (lambda c: (c / "MOTH" / "battle.toml").write_text("bbg = 5\n"), "no [battlemap] table"),
    (lambda c: _say(c, "MOTH/battle.toml", "MOTH/battle.toml"), "listed twice"),
    (lambda c: _say(c, "../MOTH/battle.toml"), "outside of the campaign's folder"),
    (lambda c: _say(c, Battle("MOTH/battle.toml", "../out")), "outside of the campaign's folder"),
])
def test_what_is_wrong_with_a_battle_is_an_error(tmp_path, change, says):
    cdir = _lamp(tmp_path, "MOTH/battle.toml", extra="")
    _battle(cdir / "MOTH")
    assert _lint(cdir) == ([], [])
    change(cdir)
    errors, _warnings = _lint(cdir)
    assert len([e for e in errors if says in e]) == 1, errors
    with pytest.raises((CampaignError, build.BuildError)):
        _build(cdir)


@pytest.mark.parametrize("other, says", [
    (dict(number=31720), "both say scene_id = 31720"),
    (dict(name="lamp_moth"), 'both say scene_name = "lamp_moth"'),
    (dict(bbg="BBG_B320", shape="; another\n"), "both make the map BBG_B320, and make it differently"),
])
def test_two_battles_keep_out_of_each_other_s_way(tmp_path, other, says):
    cdir = _lamp(tmp_path, "MOTH/battle.toml", "OWL/battle.toml")
    _battle(cdir / "MOTH")
    _battle(cdir / "OWL", **{**dict(number=31721, name="LAMP_OWL", bbg="BBG_B321"), **other})
    errors, _warnings = _lint(cdir)
    assert len(errors) == 1 and says in errors[0] and "MOTH/battle.toml and OWL/battle.toml" in errors[0]
    with pytest.raises(CampaignError):
        _build(cdir)
    with pytest.raises(build.BuildError, match=re.escape(says)):                       # ... whoever calls the build
        build.build_mod([build.FieldProject.load(cdir / "LAMP" / "LAMP.field.toml")], tmp_path / "out",
                        battles=[b.project for b in campaignbattles.listed(_plan(cdir))])
    assert not list((tmp_path / "out").rglob("*"))


def test_two_battles_may_share_one_map(tmp_path):
    cdir = _lamp(tmp_path, "MOTH/battle.toml", "OWL/battle.toml")
    _battle(cdir / "MOTH")
    _battle(cdir / "OWL", 31721, "LAMP_OWL")
    (cdir / "OWL" / "image0.png").write_bytes((cdir / "MOTH" / "image0.png").read_bytes())
    assert _lint(cdir) == ([], [])
    _build(cdir)
    assert _line(cdir / "dist", "BattleScene") == ["BattleScene 31720 LAMP_MOTH BBG_B320", "BattleScene 31721 LAMP_OWL BBG_B320"]
    _say(cdir, "OWL/battle.toml")
    _build(cdir)
    assert (ModLayout(cdir / "dist").battlemap_dir("BBG_B320") / "BBG_B320.fbx").is_file()


def test_a_battle_s_own_problem_is_the_campaign_s(tmp_path):
    cdir = _lamp(tmp_path, "MOTH/battle.toml", extra="")
    toml = _battle(cdir / "MOTH", more="\n[scene]\ncamera_zoom = 0\n")
    wrong = validate_battle(BattleProject.load(toml))
    assert "[scene] camera_zoom must be > 0 (1.0 = unchanged)" in wrong
    assert _lint(cdir) == ([f"battle MOTH/battle.toml: {w}" for w in wrong], [])
    _battle(cdir / "MOTH", more="\n[scene]\nenemy = 5\n")                            # nothing that a check expects
    (error,), _warnings = _lint(cdir)
    assert error.startswith("battle MOTH/battle.toml: the build could not read it (TypeError")


# ---------------------------------------------------------------- a battle that nobody makes
def test_the_check_names_a_battle_that_a_room_starts_and_nothing_makes(tmp_path):
    scenes = (FIGHT.format(31720) + '\n[[cutscene]]\ntrigger = "auto"\nsteps = [{ battle = 31720 }, { battle = 31721 }]\n')
    cdir = _lamp(tmp_path, extra=scenes)
    errors, warnings = _lint(cdir)
    assert errors == [] and len(warnings) == 2
    assert warnings[0].startswith("battle 31720 is started by LAMP_1 ([encounter] scene), but neither the game nor this")
    assert warnings[1].startswith("battle 31721 is started by LAMP_1 ([[cutscene]] steps battle), but")
    _battle(cdir / "MOTH")
    assert 'MOTH/battle.toml makes it: give it a [[battle]] row in campaign.toml, with toml = "MOTH/battle.toml".' \
        in _lint(cdir)[1][0]
    _say(cdir, "MOTH/battle.toml")
    assert [w[:12] for w in _lint(cdir)[1]] == ["battle 31721"]


def test_the_game_s_own_battles_are_nobody_s_business(tmp_path):
    cdir = _lamp(tmp_path, extra='\n[encounter]\nscene = "EF_R007"\nfreq = 60\n')
    assert _lint(cdir) == ([], [])


# ---------------------------------------------------------------- several campaigns in one folder
def _journeys(root):
    return _write(root, '[[journey]]\nid = "all"\nname = "All"\ncampaigns = ["lamp", "rain"]\n'
                        'entry = { campaign = "lamp", field = "LAMP" }\n')


def test_one_folder_for_two_campaigns_has_the_battles_of_both(tmp_path):
    lamp = _lamp(tmp_path, "MOTH/battle.toml")
    rain = _lamp(tmp_path, "OWL/battle.toml", folder="rain", first=6100, extra=FIGHT.format(31721))
    _battle(lamp / "MOTH", more=TUNED)
    _battle(rain / "OWL", 31721, "RAIN_OWL", "BBG_B321", more=TUNED)
    dists = [_build(c)["root"] for c in (lamp, rain)]
    out = tmp_path / "all"
    info = journey.merge_dists(dists, out=out, folder_name="FF9CustomMap-all")
    assert _line(out, "BattleScene") == ["BattleScene 31720 LAMP_MOTH BBG_B320", "BattleScene 31721 RAIN_OWL BBG_B321"]
    assert (out / "BattlePatch.txt").read_text(encoding="utf-8").count("AnyEnemyByName: Lamp Moth") == 2
    record = stamp.read(out)
    assert stamp.battles_of(record) == info["battles"] and [b["name"] for b in info["battles"]] == ["LAMP_MOTH", "RAIN_OWL"]
    assert stamp.verify(out).clean


def test_two_battles_never_share_a_file_there(tmp_path):
    lamp = _lamp(tmp_path, "MOTH/battle.toml")
    rain = _lamp(tmp_path, "OWL/battle.toml", folder="rain", first=6100)
    _battle(lamp / "MOTH")
    _battle(rain / "OWL", 31721, "RAIN_OWL", shape="; another map\n")
    with pytest.raises(journey.JourneyError, match="a battle of one would get the other's"):
        journey.merge_dists([_build(c)["root"] for c in (lamp, rain)], out=tmp_path / "all", folder_name="FF9CustomMap-all")
