"""``[[playable]] available_when`` -> ``Data/Characters/BenchFlags.txt`` (custom engine patch s172).

The engine reads ``<CharacterId> <gEventGlobal bit>`` lines (ff9play.LoadBenchFlags: '#' and '//' comments, ids
12-254, bits 0-16383). Pure: nothing here reads the install."""
from __future__ import annotations

import copy
from types import SimpleNamespace

import pytest

from ff9mapkit import build
from ff9mapkit import flags as F
from ff9mapkit.content import benchflags as BF
from ff9mapkit.content import playable as PL


def _rows(text):
    return [l for l in text.splitlines() if l and not l.startswith("#")]


def test_parse_takes_a_bit_and_defaults_to_none():
    assert PL.parse_playable({"name": "Iviv", "borrow": "vivi"})["available_when"] is None
    assert PL.parse_playable({"name": "Iviv", "borrow": "vivi", "available_when": 8712})["available_when"] == 8712
    # a real stock story bit is a fair gate (a character who turns up once the story reaches a beat)
    assert PL.parse_playable({"name": "Iviv", "borrow": "vivi", "available_when": 1000})["available_when"] == 1000


@pytest.mark.parametrize("bad", [True, -1, 16384, 2.5, [8712]])
def test_parse_refuses_what_is_not_a_bit(bad):
    with pytest.raises(PL.PlayableError, match="available_when"):
        PL.parse_playable({"name": "X", "borrow": "vivi", "available_when": bad})


def test_parse_refuses_engine_and_kit_state():
    reserved = next(b for b in range(F.FIRST_SAFE_FLAG - 400, F.FIRST_SAFE_FLAG) if F.is_reserved(b))
    with pytest.raises(PL.PlayableError, match="reserved"):
        PL.parse_playable({"name": "X", "borrow": "vivi", "available_when": reserved})
    with pytest.raises(PL.PlayableError, match="ScenarioCounter|value"):
        PL.parse_playable({"name": "X", "borrow": "vivi", "available_when": 3})     # byte 0: the scenario counter


def test_an_unresolved_name_says_how_to_define_it():
    with pytest.raises(PL.PlayableError, match=r"\[\[flag\]\] name = 'in_guild'"):
        PL.parse_playable({"name": "X", "borrow": "vivi", "available_when": "in_guild"})


def test_a_flag_name_resolves_at_load():
    raw = {"flag": [{"name": "grumbol_in_guild", "index": 8712}],
           "playable": [{"id": 40, "name": "Grumbol", "borrow": "steiner", "available_when": "grumbol_in_guild"}]}
    F.resolve_project_flags(raw)
    assert raw["playable"][0]["available_when"] == 8712
    assert 8712 in F.collect_safe_flag_indices(raw)        # reserved from the auto once-flag allocator


def test_an_unknown_flag_name_fails_at_load():
    raw = {"flag": [{"name": "grumbol_in_guild", "index": 8712}],
           "playable": [{"id": 40, "name": "Grumbol", "borrow": "steiner", "available_when": "grumbol_in_gild"}]}
    with pytest.raises(ValueError, match="grumbol_in_guild"):            # the near-miss hint
        F.resolve_project_flags(copy.deepcopy(raw))


def test_file_body_is_sorted_and_skips_characters_without_a_flag():
    specs = [{"id": 63, "available_when": 8713}, {"id": 26, "available_when": None}, {"id": 40, "available_when": 8712}]
    text = BF.build_file(specs)
    assert text.startswith("#") and _rows(text) == ["40 8712", "63 8713"]
    assert BF.build_file([{"id": 12, "available_when": None}]) == ""


def test_build_emits_the_file_into_the_mod(tmp_path):
    from ff9mapkit.config import ModLayout
    layout = ModLayout(tmp_path)
    projects = [SimpleNamespace(raw={"playable": [{"name": "Iviv", "borrow": "vivi"},
                                                  {"id": 40, "name": "Grumbol", "borrow": "steiner",
                                                   "available_when": 8712}]})]
    warns = build._emit_bench_flags(projects, layout)
    assert layout.bench_flags_txt.parts[-3:] == ("Data", "Characters", "BenchFlags.txt")
    assert _rows(layout.bench_flags_txt.read_text(encoding="utf-8")) == ["40 8712"]
    assert any("s172" in w and "RELAUNCH" in w for w in warns)


def test_build_writes_nothing_without_a_flag(tmp_path):
    from ff9mapkit.config import ModLayout
    layout = ModLayout(tmp_path)
    assert build._emit_bench_flags([SimpleNamespace(raw={})], layout) == []
    assert build._emit_bench_flags([SimpleNamespace(raw={"playable": [{"name": "Iviv", "borrow": "vivi"}]})],
                                   layout) == []
    assert not layout.bench_flags_txt.exists()


def test_a_recruit_with_a_flag_nothing_sets_is_warned(tmp_path):
    """recruit = true sets no flag, so with available_when the character leaves the bench the first time it leaves
    the active party -- unless something in the build sets that flag."""
    from ff9mapkit.config import ModLayout
    grumbol = {"id": 40, "name": "Grumbol", "borrow": "quina", "recruit": True, "available_when": 14000}
    warns = build._emit_bench_flags([SimpleNamespace(raw={"playable": [dict(grumbol)]})], ModLayout(tmp_path))
    assert any("Grumbol" in w and "does not set" in w for w in warns)
    setters = ({"startup": {"flags": [{"flag": 14000, "value": 1}]}},
               {"event": [{"steps": [{"set_flag": [14000, 1]}]}]},
               {"gateway": [{"set_flags": [{"flag": 14000, "value": 1}]}]})
    for other in setters:
        projects = [SimpleNamespace(raw={"playable": [dict(grumbol)]}), SimpleNamespace(raw=other)]
        warns = build._emit_bench_flags(projects, ModLayout(tmp_path / "x"))
        assert not any("does not set" in w for w in warns), other
    # a CLEAR of the flag is not a setter
    projects = [SimpleNamespace(raw={"playable": [dict(grumbol)], "event": [{"set_flag": [14000, 0]}]})]
    assert any("does not set" in w for w in build._emit_bench_flags(projects, ModLayout(tmp_path / "y")))
