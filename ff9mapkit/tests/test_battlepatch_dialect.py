"""``BattlePatch.txt`` is spelled for the engine that will read it (``battlepatch`` dialects).

Memoria v2026.11.09 retyped the enemy element fields, an attack's ``Elements`` and the enemy ``Category`` from a
bitmask byte to a set parsed as a comma list of enum tokens -- and a token may be a number, so the older mask still
parses there, as the wrong thing. These tests pin both spellings, the refusal of a value the newer engine cannot be
told, and the probe that picks the dialect from an install's own engine DLL.
"""
from __future__ import annotations

import pytest

from ff9mapkit import memoria
from ff9mapkit.battle import battlepatch as BP

ENEMY = [{"name": "Probe", "weak": ["Fire", "Ice"], "absorb": ["Dark"], "null": ["Holy"], "half": ["Water"],
          "bonus_element": ["Wind"], "category": 5, "max_hp": 500}]
ATTACK = [{"name": "Poke", "element": ["Thunder", "Earth"], "power": 9}]


def test_the_mask_dialect_is_the_bytes_the_kit_always_wrote():
    lines, _w = BP.build_lines(None, ENEMY, ATTACK, dialect="mask")
    assert lines == ["AnyEnemyByName: Probe", "WeakElement 3", "AbsorbElement 128", "GuardElement 64", "HalfElement 16",
                     "BonusElement 32", "Category 5", "MaxHP 500", "AnyAttackByName: Poke", "Elements 12", "Power 9"]


def test_the_list_dialect_names_the_engines_own_tokens():
    lines, _w = BP.build_lines(None, ENEMY, ATTACK, dialect="list")
    assert lines == ["AnyEnemyByName: Probe", "WeakElement Fire,Cold", "AbsorbElement Darkness", "GuardElement Holy",
                     "HalfElement Aqua", "BonusElement Wind", "Category Humanoid,Devil", "MaxHP 500",
                     "AnyAttackByName: Poke", "Elements Thunder,Earth", "Power 9"]


def test_only_the_set_typed_fields_differ_between_dialects():
    other = [{"name": "Probe", "max_hp": 9, "resist_status": ["Poison"], "level": 3, "drop": ["none"] * 4}]
    assert BP.build_lines(None, other, None, dialect="list") == BP.build_lines(None, other, None, dialect="mask")
    # an ATTACK's category is still a plain byte on both engines (only the ENEMY's became a set)
    atk = [{"name": "Poke", "category": 5}]
    assert BP.build_lines(None, None, atk, dialect="list")[0] == ["AnyAttackByName: Poke", "Category 5"]


@pytest.mark.parametrize("field", ["weak", "absorb", "half", "null", "bonus_element"])
def test_an_empty_set_is_refused_where_the_engine_cannot_be_told_it(field):
    blk = [{"name": "Probe", field: []}]
    assert BP.build_lines(None, blk, None, dialect="mask")[0][1].endswith(" 0")       # the older engine: 0 = none
    with pytest.raises(BP.BattlePatchError, match="EMPTY set"):
        BP.build_lines(None, blk, None, dialect="list")                              # the newer one: "0" would be Fire
    assert "EMPTY set" in BP.validate_blocks(None, blk, None, dialect="list")[0]
    with pytest.raises(BP.BattlePatchError, match="EMPTY set"):
        BP.build_lines(None, [{"name": "Probe", "category": 0}], None, dialect="list")


def test_the_dialect_is_explicit_then_the_environment(monkeypatch):
    monkeypatch.setenv(BP.DIALECT_ENV, "list")
    assert BP.resolve_dialect() == "list"
    assert BP.resolve_dialect("mask") == "mask"
    monkeypatch.setenv(BP.DIALECT_ENV, "bogus")
    with pytest.raises(BP.BattlePatchError):
        BP.resolve_dialect()
    with pytest.raises(BP.BattlePatchError):
        BP.resolve_dialect("bitmask")


def test_no_install_to_ask_means_the_older_spelling(monkeypatch):
    monkeypatch.delenv(BP.DIALECT_ENV, raising=False)
    import ff9mapkit.config as config

    def no_game(_game=None):
        raise RuntimeError("no install")
    monkeypatch.setattr(config, "find_game_path", no_game)
    assert BP.resolve_dialect() == "mask"


def _fake_install(tmp_path, payload):
    for arch in ("x64", "x86"):
        d = tmp_path / arch / "FF9_Data" / "Managed"
        d.mkdir(parents=True)
        (d / "Assembly-CSharp.dll").write_bytes(payload)
    return tmp_path


def test_the_probe_reads_the_engine_dll(tmp_path):
    # the type name is folded into the tail of a longer one in a real build, so only the trailing NUL is certain
    new = _fake_install(tmp_path / "new", b"MZ...\x00_wwBenchBuiltSet\x00EmptyElementSet\x00Dispose\x00")
    old = _fake_install(tmp_path / "old", b"MZ...\x00EffectElement\x00ElementSetting\x00Dispose\x00")
    assert memoria.battlepatch_dialect(new) == "list"
    assert memoria.battlepatch_dialect(old) == "mask"
    assert memoria.battlepatch_dialect(tmp_path / "nothing-here") is None


def test_the_install_decides_when_nothing_else_does(monkeypatch, tmp_path):
    monkeypatch.delenv(BP.DIALECT_ENV, raising=False)
    import ff9mapkit.config as config
    game = _fake_install(tmp_path / "new", b"\x00EmptyElementSet\x00")
    monkeypatch.setattr(config, "find_game_path", lambda _game=None: game)
    assert BP.resolve_dialect() == "list"
    assert BP.build_lines(None, [{"name": "Probe", "weak": ["Fire"]}], None)[0][1] == "WeakElement Fire"
