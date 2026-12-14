"""The fourth docs walk: the front page, the fork/engine/overworld references and every example README run
for real. Each test pins one thing a walker hit that the kit got wrong (not the docs)."""
from __future__ import annotations

import argparse
import inspect

import pytest

from ff9mapkit import build, cli, extract, forkreport, pack
from ff9mapkit.editor.model import protected_reason


def test_new_with_a_path_makes_the_room_inside_that_folder(tmp_path, capsys):
    """`ff9mapkit new C:/rooms/arch` wrote arch's toml BESIDE the folder and named the field after the whole
    path (FBG_N11_C:/...)."""
    rc = cli.main(["new", str(tmp_path / "rooms" / "arch"), "--area", "11"])
    assert rc == 0
    toml = tmp_path / "rooms" / "arch" / "arch.field.toml"
    assert toml.is_file()
    text = toml.read_text(encoding="utf-8")
    assert 'name = "arch"' in text and ":" not in text.split('name = "', 1)[1].split('"', 1)[0]


def _room(tmp_path):
    return pack.new_project("ROOM", tmp_path, area=11) / "room.field.toml"


def test_a_split_inline_table_says_why_it_does_not_parse(tmp_path):
    """TOML 1.0 forbids an inline table across lines; tomllib's own words ("Invalid initial character for a key
    part") point at the wrong thing. SCRIPTS_DLL.md shipped four such snippets."""
    t = _room(tmp_path)
    t.write_text(t.read_text(encoding="utf-8")
                 + '\n[[npc]]\nname = "a"\npos = [0, -900]\ntalk = { text = "hi",\n  face = true }\n',
                 encoding="utf-8")
    with pytest.raises(build.FieldTomlError, match="must stay on one line"):
        build.FieldProject.load(t)


def test_an_unrelated_parse_error_gets_no_inline_table_hint(tmp_path):
    t = _room(tmp_path)
    t.write_text(t.read_text(encoding="utf-8") + "\nbroken = \n", encoding="utf-8")
    with pytest.raises(Exception) as ei:
        build.FieldProject.load(t)
    assert "one line" not in str(ei.value)


def test_a_once_flag_below_the_custom_band_is_flagged(tmp_path):
    """SHOWCASE (the "start here" example) kept its cutscene's once-flag at 8100 and lint said nothing."""
    t = _room(tmp_path)
    base = t.read_text(encoding="utf-8")
    t.write_text(base + '\n[cutscene]\nonce = true\nflag = 8100\nsteps = [{ say = "hi" }]\n', encoding="utf-8")
    assert any("8100" in w and "below the custom band" in w for w in build.lint_flag_bands(build.FieldProject.load(t)))
    t.write_text(base + '\n[cutscene]\nonce = true\nflag = 8714\nsteps = [{ say = "hi" }]\n', encoding="utf-8")
    assert not any("below the custom band" in w for w in build.lint_flag_bands(build.FieldProject.load(t)))


def test_the_showcase_example_lints_clean():
    from pathlib import Path
    t = Path(__file__).resolve().parents[1] / "examples" / "SHOWCASE" / "showcase.field.toml"
    assert not any("below the custom band" in w for w in build.lint_flag_bands(build.FieldProject.load(t)))


def test_the_repo_root_examples_are_write_protected_too():
    """The Workspace guarded ff9mapkit/examples/ but would Save over the shipped stolen-ember campaign."""
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    assert protected_reason(root / "examples" / "stolen-ember" / "campaign.toml")
    assert protected_reason(root / "ff9mapkit" / "examples" / "SHOWCASE" / "showcase.field.toml")


def test_a_missing_mint_fbx_is_a_lint_error_not_a_build_traceback(tmp_path):
    """boletta linted OK and then the build died on a FileNotFoundError traceback (before its generator ran)."""
    t = _room(tmp_path)
    t.write_text(t.read_text(encoding="utf-8")
                 + '\n[[mint]]\nid = 6300\nname = "GEO_NPC_F0_ZZZ"\ngroup = "npc"\nfbx = "creature/6300.fbx"\n',
                 encoding="utf-8")
    problems = build.validate(build.FieldProject.load(t))
    assert any("fbx not found" in p and "6300.fbx" in p for p in problems), problems


def test_a_failed_member_build_names_its_file_and_the_fetch_step(tmp_path):
    """build-all on a fresh stolen-ember clone said only "camera.bgx not found" -- not which member, nor that
    `fetch-assets` gets it."""
    t = _room(tmp_path)
    text = t.read_text(encoding="utf-8")
    t.write_text(text.replace("[camera]", '[camera]\nborrow = "camera.bgx"', 1), encoding="utf-8")
    proj = build.FieldProject.load(t)
    with pytest.raises(build.BuildError) as ei:
        build.build_mod([proj], tmp_path / "out", mod_name="X")
    msg = str(ei.value)
    assert "room.field.toml" in msg and "fetch-assets" in msg


def test_build_warnings_are_listed_once_not_once_per_language():
    """The script compiles once per language and each pass re-appended its notes: siege printed one warning 7x."""
    assert "warnings = list(dict.fromkeys(warnings))" in inspect.getsource(build.build_field)


def test_explain_reads_the_script_in_the_same_language_as_its_text():
    """`fork-report 354 --explain --lang fr` read the US .eb against the French .mes and gave each NPC another
    NPC's lines (the bytecode, text ids included, differs per language)."""
    assert "EventBundle(game, lang=lang)" in inspect.getsource(forkreport.explain)


def test_the_arrival_line_does_not_promise_rows_the_import_cannot_write():
    rep = forkreport.ForkReport(field_id=354, arrival_spots=2, arrival_rows=0)
    line = next(ln for ln in forkreport.format_report(rep).splitlines() if "Arrival" in ln)
    assert "without naming a door" in line and "emits it as [[player.arrival]] rows" not in line
    rep = forkreport.ForkReport(field_id=2803, arrival_spots=3, arrival_rows=3)
    line = next(ln for ln in forkreport.format_report(rep).splitlines() if "Arrival" in ln)
    assert "per-door spawn points" in line


SHARED = "fbg_n11_ldbm_map160_lb_in1_0"           # Lindblum inn: fields 553 / 1303 / 2103


def test_a_shared_name_import_continues_as_the_id_it_warned_about(monkeypatch, capsys):
    """`import <shared name> --verbatim` re-resolved the name later, hit the ambiguity half-way and refused after
    writing the .eb files -- no field.toml. It now imports the field it warned it would."""
    extract._SHARED_FBG_WARNED.clear()

    class _Stop(Exception):
        pass

    seen = {}

    def _stop(*a, **k):
        raise _Stop()

    monkeypatch.setattr(extract, "build_field_index", lambda game=None, **k: {SHARED: "a.bin"})
    monkeypatch.setattr(extract, "write_field_project", _stop)
    args = argparse.Namespace(field="lb_in1_0", out=".", name=None, id=4003, game=None, atlas=False,
                              native=False, editable=False, graft_player_funcs=False, carry_text=False,
                              save_moogle=False, dialogue=False, verbatim=False)
    try:
        with pytest.raises(_Stop):
            cli._cmd_import(args)
    finally:
        extract._SHARED_FBG_WARNED.clear()
    seen["field"] = args.field
    winner = extract.FBG_TO_EVT[SHARED][0]
    assert seen["field"] == str(winner)
    assert f"importing field {winner}" in capsys.readouterr().err


def test_lint_sends_a_campaign_manifest_to_lint_campaign(capsys):
    """`ff9mapkit lint campaign.toml` crashed inside the field validator ("'list' object has no attribute 'get'")."""
    from pathlib import Path
    camp = Path(__file__).resolve().parents[2] / "examples" / "stolen-ember" / "campaign.toml"
    assert cli.main(["lint", str(camp)]) == 2
    assert "lint-campaign" in capsys.readouterr().err
