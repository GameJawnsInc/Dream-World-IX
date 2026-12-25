"""The ``format = N`` line: every loader of an authored file refuses a newer format, reads a missing line as
format 1, and runs the migration steps for an older one. And the writers stamp the current format.

The refusal is the 1.0 promise's other half: an older kit must never read a newer file's reshaped keys as
absent and build something else without a word."""

from __future__ import annotations

import pytest

from ff9mapkit import campaign, fieldschema, fileformat, hub, journey, pack, storyfile
from ff9mapkit.battle.build import BattleProject
from ff9mapkit.build import FieldProject
from ff9mapkit.editor.model import FieldDoc

NEWER = {kind: n + 1 for kind, n in fileformat.CURRENT.items()}


def _write(path, text):
    path.write_text(text, encoding="utf-8")
    return path


def _new_field(tmp_path, name="ROOMF"):
    proj = pack.new_project(name, tmp_path, field_id=30000)
    return proj / f"{name.lower()}.field.toml"


def _with_format(path, n):
    """The file with its format line set to ``n`` (added at the top when it has none)."""
    text = path.read_text(encoding="utf-8")
    line = fileformat.stamp("field")
    text = text.replace(line, f"format = {n}") if line in text else f"format = {n}\n" + text
    return _write(path, text)


# ---------------------------------------------------------------- the rule itself

def test_a_file_with_no_format_line_is_format_one():
    for kind in fileformat.CURRENT:
        assert fileformat.version({}, kind) == 1


@pytest.mark.parametrize("bad", [0, -1, "1", 1.0, True])
def test_a_format_line_that_is_not_a_whole_number_is_refused(bad):
    with pytest.raises(fileformat.FileFormatError, match="not a format number"):
        fileformat.version({"format": bad}, "field", where="x.field.toml")


def test_a_newer_format_is_refused_in_words_that_say_to_update():
    with pytest.raises(fileformat.FileFormatError) as e:
        fileformat.version({"format": NEWER["field"]}, "field", where="room.field.toml")
    msg = str(e.value)
    assert "room.field.toml" in msg and "update the kit" in msg and "newer" in msg


def test_every_older_format_has_its_migration_step():
    """Bumping CURRENT without the step that upgrades the previous format would refuse nothing and upgrade
    nothing: the file would be read as if it were already current."""
    for kind, cur in fileformat.CURRENT.items():
        for n in range(1, cur):
            assert (kind, n) in fileformat.MIGRATIONS, f"{kind} format {n} -> {n + 1} has no migration step"
    for kind, n in fileformat.MIGRATIONS:
        assert kind in fileformat.CURRENT and 1 <= n < fileformat.CURRENT[kind]


def test_an_older_format_is_upgraded_step_by_step(monkeypatch):
    seen = []
    monkeypatch.setitem(fileformat.CURRENT, "field", 3)
    monkeypatch.setitem(fileformat.MIGRATIONS, ("field", 1), lambda d: seen.append(1) or d.update(a=1))
    monkeypatch.setitem(fileformat.MIGRATIONS, ("field", 2), lambda d: seen.append(2) or d.update(b=2))
    doc = fileformat.upgrade({"field": {}}, "field")
    assert seen == [1, 2] and doc["format"] == 3 and doc["a"] == 1 and doc["b"] == 2


def test_a_current_file_is_left_exactly_as_read():
    doc = {"field": {"id": 1}}
    assert fileformat.upgrade(doc, "field") == {"field": {"id": 1}}


# ---------------------------------------------------------------- every loader spends it

def test_field_loaders_refuse_a_newer_field_toml(tmp_path):
    p = _with_format(_new_field(tmp_path), NEWER["field"])
    with pytest.raises(fileformat.FileFormatError, match=p.name):
        FieldProject.load(p)
    with pytest.raises(fileformat.FileFormatError, match=p.name):
        FieldDoc.load(p)


def test_field_loaders_read_a_file_with_no_format_line(tmp_path):
    p = _new_field(tmp_path)
    _write(p, p.read_text(encoding="utf-8").replace(fileformat.stamp("field"), ""))
    assert "format" not in FieldProject.load(p).raw
    assert FieldDoc.load(p).data["field"]["id"] == 30000


def test_a_newer_scene_toml_is_refused_by_the_build_and_reported_by_the_editor(tmp_path):
    p = _new_field(tmp_path)
    scene = _write(p.with_name(p.name.replace(".field.toml", ".scene.toml")),
                   f"format = {NEWER['scene']}\n")
    with pytest.raises(fileformat.FileFormatError, match=scene.name):
        FieldProject.load(p)
    doc = FieldDoc.load(p)                     # the logic file still opens; the scene's refusal is its notice
    assert doc.scene_data is None and "newer" in doc.scene_error


def test_campaign_journeys_story_and_battle_loaders_refuse_a_newer_file(tmp_path):
    c = _write(tmp_path / "campaign.toml", f"format = {NEWER['campaign']}\n[campaign]\nname = \"C\"\n")
    with pytest.raises(campaign.CampaignError, match="newer"):
        campaign.load_campaign(c)
    j = _write(tmp_path / "journeys.toml", f"format = {NEWER['journeys']}\n[hub]\nname = \"H\"\n")
    with pytest.raises(journey.JourneyError, match="newer"):
        journey.load_journeys(j)
    with pytest.raises(hub.HubError, match="newer"):
        hub.load_journeys(j)
    with pytest.raises(storyfile.StoryError, match="newer"):
        storyfile.parse(f"format = {NEWER['story']}\n[story]\ntitle = \"S\"\n")
    b = _write(tmp_path / "battle.toml", f"format = {NEWER['battle']}\n[battlemap]\nbbg = \"BBG_B001\"\n")
    with pytest.raises(fileformat.FileFormatError, match="newer"):
        BattleProject.load(b)


# ---------------------------------------------------------------- writers stamp it, round trips keep it

def test_a_new_field_is_stamped_with_the_current_format_and_lints_clean(tmp_path):
    p = _new_field(tmp_path)
    assert fileformat.stamp("field") in p.read_text(encoding="utf-8")
    assert FieldProject.load(p).raw["format"] == fileformat.CURRENT["field"]
    assert fieldschema.check_path(p) == []


def test_the_unknown_key_check_still_catches_a_misspelt_format_line(tmp_path):
    p = _new_field(tmp_path)
    _write(p, p.read_text(encoding="utf-8").replace(fileformat.stamp("field"), "formt = 1"))
    assert any("formt" in f for f in fieldschema.check_path(p))


def test_the_editor_keeps_the_format_line_at_the_top_on_save(tmp_path):
    p = _new_field(tmp_path)
    FieldDoc.load(p).save()
    assert p.read_text(encoding="utf-8").startswith(fileformat.stamp("field") + "\n")
    assert FieldDoc.new(tmp_path / "x.field.toml").data["format"] == fileformat.CURRENT["field"]


def test_a_new_campaign_toml_is_stamped_and_reads_back(tmp_path):
    plan = campaign.CampaignPlan(name="C", mod_folder="FF9CustomMap", id_base=30000, flag_base=8712,
                                 flags_per_field=64, entry_name="", entry_entrance=0, members=[])
    text = campaign.render_campaign_toml(plan)
    assert text.count("format = 1 ") == 1, "it has no key that an older kit would pass over, so one may open it"
    assert campaign.load_campaign(_write(tmp_path / "campaign.toml", text)).name == "C"
    plan.members = [campaign.Member(0, 30000, "HALL", "blank", 0, "", "HALL/hall.field.toml", False, flags=(9000,))]
    text = campaign.render_campaign_toml(plan)
    assert fileformat.stamp("campaign") in text and "flags = 9000" in text
    assert campaign.load_campaign(_write(tmp_path / "campaign.toml", text)).members[0].flags == (9000,)


def test_a_story_file_keeps_its_format_line_without_calling_it_unknown():
    story, probs = storyfile.parse("format = 1\n[story]\ntitle = \"S\"\n")
    assert not [p for p in probs if "format" in p.text]
    assert storyfile.dumps(story).startswith("format = 1\n")
