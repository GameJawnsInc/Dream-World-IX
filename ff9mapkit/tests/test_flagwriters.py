"""Who sets a story flag (editor rung C30, ``ff9mapkit.flagwriters``): the static read of the scripts the game loads
from its mod folders, its cache, the ``flags-writers`` verb and the world verbs' ``set_by``."""
from __future__ import annotations

import json
import os

import pytest

from ff9mapkit import flagwriters as FW
from tests.test_ebcfg import _eb_field

SCRIPTS = ("StreamingAssets", "assets", "resources", "commonasset", "eventengine", "eventbinary")


def _eb(*lines) -> bytes:
    return _eb_field([(0, [(0, "\n".join(lines) + "\nRET()")])])


def _put(game, folder, kind, lang, name, data):
    p = game.joinpath(folder, *SCRIPTS, kind, lang, f"EVT_{name}.eb.bytes")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return p


def _set(bit, value):
    return f"SET({{Global.Bit[{bit}] const({value}) B_LET B_EXPR_END}})"


@pytest.fixture
def game(tmp_path):
    """Two mod folders, ModA first. ModA: field SETTER (30911) sets 9531, clears 9532, computes 9533; a battle script
    (in a ``Battle`` folder) computes 9534. ModB: its own SETTER (shadowed by ModA's) sets 9600; a world script writes
    byte 1250 = 5 whole (bits 10000-10007: 10000 and 10002 set, the rest clear); a field only in French sets 9700."""
    g = tmp_path / "game"
    g.mkdir()
    (g / "Memoria.ini").write_text('[Mod]\nFolderNames = "ModA", "ModB"\n', encoding="utf-8")
    _put(g, "ModA", "field", "us", "SETTER", _eb(_set(9531, 1), _set(9532, 0),
                                               "SET({Global.Bit[9533] Global.Bit[700] B_LET B_EXPR_END})"))
    (g / "ModA" / "DictionaryPatch.txt").write_text("FieldScene 30911 11 SETTER SETTER 30911\n", encoding="utf-8")
    _put(g, "ModA", "Battle", "us", "BATTLE_LEDGER", _eb("SET({Global.Bit[9534] Global.Bit[701] B_LET B_EXPR_END})"))
    _put(g, "ModB", "field", "us", "SETTER", _eb(_set(9600, 1)))
    _put(g, "ModB", "world", "us", "WORLD_WORLD11", _eb("SET({Global.Byte[1250] const(5) B_LET B_EXPR_END})"))
    _put(g, "ModB", "field", "fr", "FRONLY", _eb(_set(9700, 1)))
    return g


def test_script_writes_reads_sets_clears_computed_and_whole_bytes():
    ws = FW.script_writes(_eb(_set(9531, 1), _set(9532, 0), "SET({Global.Bit[9533] Global.Bit[700] B_LET B_EXPR_END})",
                              "SET({Global.Byte[1250] const(5) B_LET B_EXPR_END})",
                              "SET({Global.Bit[700] Global.Bit[9531] B_ANDAND B_EXPR_END})"))   # a read: no write
    bits = {w["bit"]: w["value"] for w in ws if "bit" in w}
    assert bits == {9531: 1, 9532: 0, 9533: None}
    (word,) = [w for w in ws if "byte" in w]
    assert (word["byte"], word["width"], word["value"]) == (1250, 1, 5)


def test_the_loaded_scripts_are_the_engines_first_folder_per_name_one_language(game):
    got = {(s["folder"], s["kind"], s["name"]) for s in FW.loaded_scripts(game)}
    assert got == {("ModA", "field", "SETTER"), ("ModA", "battle", "BATTLE_LEDGER"),
                   ("ModB", "world", "WORLD_WORLD11"), ("ModB", "field", "FRONLY")}   # ModB's SETTER is shadowed
    assert FW.field_ids(game)["SETTER"] == 30911 and FW.field_ids(game)["ALEX1_TS_OPENING"] == 70   # stock names


def test_who_sets_a_flag_in_words(game, tmp_path):
    rows = FW.scan(game, cache=tmp_path / "c.json")
    assert FW.label(next(r for r in rows if r["name"] == "SETTER")) == "field 30911 (SETTER)"
    assert FW.describe(9531, FW.writers(rows, 9531)) == ("Story flag 9531 is set by field 30911 (SETTER).", "ok")
    text, state = FW.describe(9532, FW.writers(rows, 9532))
    assert state == "warn" and "field 30911 (SETTER) only clears it, so this never happens in play" in text
    text, state = FW.describe(9534, FW.writers(rows, 9534))
    assert state == "ok" and text == "Story flag 9534 is set by battle script BATTLE_LEDGER (a computed write: it may)."
    text, state = FW.describe(9600, FW.writers(rows, 9600))           # only the shadowed script sets it
    assert state == "warn" and text.startswith("Nothing the game loads sets story flag 9600, so this never happens")
    text, state = FW.describe(10000, FW.writers(rows, 10000))
    assert state == "warn" and "set by world script WORLD_WORLD11" in text and "a byte world script WORLD_WORLD11 " \
        "writes whole" in text
    assert FW.writers(rows, 10001)[0]["clears"] == 1 and FW.writers(rows, 10002)[0]["sets"] == 1
    assert FW.describe(9700, FW.writers(rows, 9700))[1] == "ok"       # a script in one language only is read
    assert sorted(FW.set_flags(rows, 9500, 9999)) == [9531, 9533, 9534, 9700]
    short = {b: FW.describe_short(b, FW.writers(rows, b)) for b in (9531, 9532, 9534, 9600, 10000)}
    assert short == {9531: "Set by field 30911 (SETTER).",
                     9532: "Only field 30911 (SETTER) writes it, to clear it, so this never happens in play.",
                     9534: "Set by battle script BATTLE_LEDGER (maybe: computed).",
                     9600: "Nothing the game loads sets it, so this never happens in play.",
                     10000: "Set by world script WORLD_WORLD11, but inside a byte written whole: not a flag of its "
                            "own."}


def test_the_cache_reads_a_script_once_until_it_changes(game, tmp_path, monkeypatch):
    cache = tmp_path / "c.json"
    first = FW.scan(game, cache=cache)
    assert json.loads(cache.read_text(encoding="utf-8"))["version"] == FW.CACHE_VERSION
    monkeypatch.setattr(FW, "script_writes", lambda data: pytest.fail("an unchanged script was read again"))
    assert FW.scan(game, cache=cache) == first
    p = _put(game, "ModA", "field", "us", "SETTER", _eb(_set(9540, 1), _set(9541, 1)))
    st = p.stat()
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000))
    read = []
    monkeypatch.setattr(FW, "script_writes", lambda data: read.append(1) or [{"bit": 9540, "value": 1, "entry": 0,
                                                                                "tag": 0}])
    rows = FW.scan(game, cache=cache)
    assert read == [1] and FW.writers(rows, 9540)[0]["label"] == "field 30911 (SETTER)"


def test_no_mod_scripts_reads_nothing_and_writes_no_cache(tmp_path):
    g = tmp_path / "bare"
    g.mkdir()
    (g / "Memoria.ini").write_text('[Mod]\nFolderNames = "ModA"\n', encoding="utf-8")
    assert FW.scan(g, cache=tmp_path / "c.json") == [] and not (tmp_path / "c.json").exists()
    assert FW.report(g, 8712)["state"] == "warn"


def test_flags_writers_cli(game, tmp_path, monkeypatch, capsys):
    from ff9mapkit.cli import main
    monkeypatch.setattr(FW, "default_cache", lambda g: tmp_path / "c.json")
    assert main(["--game", str(game), "flags-writers", "9531", "9600", "--report-json", str(tmp_path / "r.json")]) == 0
    out = capsys.readouterr().out
    assert "9531: Story flag 9531 is set by field 30911 (SETTER)." in out
    assert "field 30911 (SETTER) [ModA]: 1 sets" in out and "9600: Nothing the game loads sets" in out
    rep = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert rep["scripts"] == 4 and rep["flags"]["9531"]["state"] == "ok"
    assert main(["--game", str(game), "flags-writers", "--json"]) == 0
    every = json.loads(capsys.readouterr().out)
    assert sorted(int(b) for b in every["flags"]) == [9531, 9533, 9534, 9700]   # a whole byte is no flag
