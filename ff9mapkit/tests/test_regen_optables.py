"""The opcode-table generator (``eb/_regen_optables.py``) reads Memoria's CUSTOM opcodes off the source.

Why this file exists: up to Memoria v2026.11.09 the custom page (``PLAYER_EQUIP`` onward) was a dict typed
by hand into the generator, and nothing compared it with the engine's opcode enum. Upstream added four
opcodes; the generator ran clean and left them out, so the kit's tables still counted 287 and a script
using one of the four would have decoded as a zero-operand op followed by garbage. The generator now
derives the page from ``enum event_code_binary`` plus each opcode's own case body, and STOPS on any shape
it cannot vouch for.

The offline tests build a tiny Memoria-shaped source tree (three files, written here); the last two read
the real shared clone when it is present.
"""
from __future__ import annotations

import pathlib

import pytest

from ff9mapkit import _regen_stamp as S
from ff9mapkit import memoria
from ff9mapkit.eb import _optables as T
from ff9mapkit.eb import _regen_optables as R

MEMORIA = pathlib.Path(r"C:\gd\FFIX\Memoria")
STATIC_N = 0x112                                   # the static tables' length: stock + the BS*/BA* block

#: the 13 custom opcodes of the old base, as the hand-typed dict had them -- the derivation must still say so
OLD_CUSTOM_PAGE = {
    0x112: ("SetCharacterEquipment", 3), 0x113: ("SetCharacterLevel", 2), 0x114: ("SetCharacterExp", 2),
    0x115: ("AddShopItem", 3), 0x116: ("AddShopSynthesis", 3), 0x117: ("WalkEx", 6),
    0x118: ("TurnTowardObjectEx", 3), 0x119: ("SetLogicalAnimationEx", 3), 0x11A: ("ClearMemoriaVector", 1),
    0x11B: ("ClearMemoriaDictionary", 1), 0x11C: ("SetTilePositionTimed", 5), 0x11D: ("AddBattleStatus", 6),
    0x11E: ("RemoveBattleStatus", 3),
}
#: what Memoria v2026.11.09 added (EventEngine.DoEventCode.cs: six, six, six and four getv3 reads)
NEW_CUSTOM_PAGE = {
    0x11F: ("SetDefaultFieldLight", 6), 0x120: ("SetWalkpathLight", 6), 0x121: ("SetModelLight", 6),
    0x122: ("ChangeElementalAffinity", 4),
}


# ------------------------------------------------------------------ a Memoria-shaped source tree
def _case(member: str, comment: str, *body: str) -> str:
    lines = [f"            case EBin.event_code_binary.{member}: {comment}", "            {"]
    lines += [f"                {ln}" for ln in body]
    lines += ["            }"]
    return "\n".join(lines)


ALPHA = _case("ALPHA", '// "AlphaOp" Three plain operands',
              "Int32 a = this.getv3(); // first", "Int32 b = this.getv3();", "UInt32 c = this.getv3u();",
              "return 0;")
BETA = _case("BETA", '// "BetaOp" An object and a speed',
             "Actor who = this.GetObj3() as Actor; // the object",
             "Int32 speed = this.getv3();",
             "if (who == null)", "    return 0;",
             "return 0;")


def _tree(tmp_path, cases, members, *, table_n=STATIC_N, marker=True) -> pathlib.Path:
    """Write the three files the generator reads. ``members``: the custom enum members, in order;
    ``cases``: the C# case blocks for them (and anything else the test wants in the switch);
    ``table_n``: how many rows the static operand tables hold (the enum always has STATIC_N stock members)."""
    root = tmp_path / "Memoria"
    engine = root.joinpath("Assembly-CSharp", "Global", "Event", "Engine")
    engine.mkdir(parents=True)
    stock = ["NOP,"] + [f"rsv{i:02X}," for i in range(1, 0xFF)] + ["EXT, // 0xFF"]
    stock += [f"BS{i:02X}," for i in range(STATIC_N - 0x100)]
    enum = ["    public enum event_code_binary", "    {"] + [f"        {m}" for m in stock]
    if marker:
        enum.append("        // Custom Memoria codes")
    enum += [f"        {m}," for m in members]
    enum += ["    }", "", "    public enum flexible_varfunc : ushort", "    {", "        ITEM_REGULAR_TO_ID,", "    }"]
    (root / "Assembly-CSharp" / "Global" / "EBin.cs").write_text(
        "public class EBin\n{\n" + "\n".join(enum) + "\n}\n", encoding="utf-8")
    counts = ", ".join(["0", "1"] + ["0"] * (table_n - 2))
    sizes = ", ".join(["null", "new Byte[]{ 2 }"] + ["null"] * (table_n - 2))
    (engine / "EventEngineUtils.cs").write_text(
        "static SByte[] opArgCount = new SByte[]\n{\n    " + counts + "\n};\n\n"
        "static Byte[][] opArgSize = new Byte[][]\n{\n    " + sizes + "\n};\n", encoding="utf-8")
    switch = ["        switch (eventCodeBinary)", "        {",
              '            case EBin.event_code_binary.NOP: // 0x00, "NOTHING", "Do nothing."',
              "                return 1;",
              '            case EBin.event_code_binary.rsv01: // 0x01, "JMP", "Skip."',
              "            {", "                Int32 d = this.getv2();", "                return 0;", "            }"]
    switch += list(cases)
    switch += ["            default:", "            {", "                return 1;", "            }", "        }"]
    (engine / "EventEngine.DoEventCode.cs").write_text("\n".join(switch) + "\n", encoding="utf-8")
    return root


# ------------------------------------------------------------------ the derivation
def test_a_custom_opcode_the_enum_gains_lands_in_the_tables(tmp_path):
    """THE regression: an opcode exists as soon as the enum and the switch say so -- nothing to type by hand."""
    counts, sizes, names = R.parse_tables(_tree(tmp_path, [ALPHA, BETA], ["ALPHA", "BETA"]))
    assert len(counts) == len(sizes) == STATIC_N + 2
    assert (names[STATIC_N], counts[STATIC_N], sizes[STATIC_N]) == ("AlphaOp", 3, [3, 3, 3])
    assert (names[STATIC_N + 1], counts[STATIC_N + 1], sizes[STATIC_N + 1]) == ("BetaOp", 2, [3, 3])
    assert names[0x00] == "NOTHING" and names[0x01] == "JMP"      # the static page is read as before
    assert names[0x100] == "0x100"                                 # the BS*/BA* block keeps its placeholders

    gamma = _case("GAMMA", '// "GammaOp" One more', "Int32 only = this.getv3();", "return 0;")
    more = R.parse_tables(_tree(tmp_path / "next", [ALPHA, BETA, gamma], ["ALPHA", "BETA", "GAMMA"]))
    assert len(more[0]) == STATIC_N + 3 and more[2][STATIC_N + 2] == "GammaOp" and more[1][STATIC_N + 2] == [3]


def test_a_member_with_no_case_stops_the_run(tmp_path):
    """The other half of the old failure: an enum member the switch does not handle is not skipped."""
    with pytest.raises(R.RegenError, match=r"BETA \(0x113\) has no case"):
        R.parse_tables(_tree(tmp_path, [ALPHA], ["ALPHA", "BETA"]))


def test_labels_that_share_a_block_share_its_shape(tmp_path):
    shared = ('            case EBin.event_code_binary.ALPHA: // "AlphaOp" first of two\n'
              '            case EBin.event_code_binary.BETA: // "BetaOp" second of two\n'
              "            {\n                Int32 a = this.getv3();\n                return 0;\n            }")
    counts, sizes, names = R.parse_tables(_tree(tmp_path, [shared], ["ALPHA", "BETA"]))
    assert (names[STATIC_N], names[STATIC_N + 1]) == ("AlphaOp", "BetaOp")
    assert counts[STATIC_N:] == [1, 1] and sizes[STATIC_N:] == [[3], [3]]


def test_comments_and_string_literals_are_not_code(tmp_path):
    """A reader named in a comment, and a brace or a '//' inside a literal, change nothing."""
    tricky = _case("ALPHA", '// "AlphaOp" reads one',
                   'Log.Message("{ this.getv3() // not a read");   // nor is this.getv3() here',
                   "Char open = '{';",
                   "Int32 a = this.getv3(); // the one operand",
                   "return 0;")
    counts, _sizes, _names = R.parse_tables(_tree(tmp_path, [tricky], ["ALPHA"]))
    assert counts[STATIC_N] == 1


def test_a_case_with_no_quoted_name_uses_the_declared_fallback(tmp_path):
    """ADD_STATUS / REMOVE_STATUS: their comments are prose, so the name is declared by ENUM MEMBER."""
    add = _case("ADD_STATUS", "// Apply a status to a unit in battle", "Int32 a = this.getv3();", "return 0;")
    _c, _s, names = R.parse_tables(_tree(tmp_path, [add], ["ADD_STATUS"]))
    assert names[STATIC_N] == "AddBattleStatus"
    nameless = _case("ALPHA", '// Sets the "mood" of the field', "Int32 a = this.getv3();", "return 0;")
    with pytest.raises(R.RegenError, match="CUSTOM_NAME_FALLBACK"):      # a quote mid-comment is not a name
        R.parse_tables(_tree(tmp_path / "nameless", [nameless], ["ALPHA"]))


@pytest.mark.parametrize("body,why", [
    (["if (this.gMode == 2)", "{", "    Int32 a = this.getv3();", "}", "return 0;"], "inside a nested block"),
    (["Int32 a = this.getv1();", "return 0;"], "not 3 bytes wide"),
    (["Obj o = this.GetObj1();", "return 0;"], "not 3 bytes wide"),
    (["if (this.gMode != 2)", "    return 0;", "Int32 a = this.getv3();", "return 0;"], "after a `return`"),
])
def test_a_shape_the_derivation_cannot_vouch_for_stops_the_run(tmp_path, body, why):
    """A read in a branch, a read a path can skip, a narrower read: the count would be a guess. Refuse."""
    with pytest.raises(R.RegenError, match=why):
        R.parse_tables(_tree(tmp_path, [_case("ALPHA", '// "AlphaOp" x', *body)], ["ALPHA"]))


def test_a_name_already_taken_stops_the_run(tmp_path):
    dup = _case("ALPHA", '// "NOTHING" collides with opcode 0', "return 0;")
    with pytest.raises(R.RegenError, match="already an opcode's"):
        R.parse_tables(_tree(tmp_path, [dup], ["ALPHA"]))


def test_the_enum_and_the_static_tables_must_meet(tmp_path):
    """The custom page starts where the static tables end. If upstream grows either side alone, stop."""
    for name, table_n in (("short", STATIC_N - 1), ("long", STATIC_N + 1)):
        with pytest.raises(R.RegenError, match="no longer meet"):
            R.parse_tables(_tree(tmp_path / name, [ALPHA], ["ALPHA"], table_n=table_n))
    with pytest.raises(R.RegenError, match="no `// Custom Memoria codes` marker"):
        R.parse_tables(_tree(tmp_path / "b", [ALPHA], ["ALPHA"], marker=False))
    with pytest.raises(R.RegenError, match="not a bare name"):
        R.parse_tables(_tree(tmp_path / "c", [ALPHA], ["ALPHA = 0x200"]))


def test_main_refuses_without_touching_the_table(tmp_path, monkeypatch, capsys):
    """A refused run exits 2 and writes nothing (the table it would have written is the kit's own)."""
    out_dir = tmp_path / "pkg"
    out_dir.mkdir()
    monkeypatch.setattr(R, "__file__", str(out_dir / "_regen_optables.py"))
    bad = _tree(tmp_path, [ALPHA], ["ALPHA", "BETA"])
    assert R.main(["--memoria", str(bad)]) == 2
    assert "BETA" in capsys.readouterr().out and not (out_dir / "_optables.py").exists()
    good = _tree(tmp_path / "good", [ALPHA, BETA], ["ALPHA", "BETA"])
    assert R.main(["--memoria", str(good)]) == 0
    text = (out_dir / "_optables.py").read_text(encoding="utf-8")
    assert "0x112: 'AlphaOp'," in text and "0x113: 'BetaOp'," in text
    capsys.readouterr()


# ------------------------------------------------------------------ the committed table
def test_the_committed_table_holds_the_whole_custom_page():
    """Offline: the shipped table carries the 13 old custom opcodes unchanged and the four new ones."""
    assert len(T.OP_ARG_COUNT) == len(T.OP_ARG_SIZE) >= 0x123
    for op, (name, argc) in {**OLD_CUSTOM_PAGE, **NEW_CUSTOM_PAGE}.items():
        assert (T.OP_NAMES[op], T.OP_ARG_COUNT[op], T.OP_ARG_SIZE[op]) == (name, argc, [3] * argc), hex(op)


def test_the_committed_table_was_generated_at_the_pinned_engine_base():
    """The table's stamp names the Memoria revision it was read from; the kit pins one base
    (``memoria.BASE_COMMIT``). Moving the pin without regenerating the opcodes fails here."""
    text = (pathlib.Path(T.__file__)).read_text(encoding="utf-8")
    stamps = [S.read_stamp(ln) for ln in text.splitlines() if ln.startswith("# generated-from:")]
    assert len(stamps) == 1 and stamps[0] is not None
    source, generator = stamps[0]
    assert generator == "eb/_regen_optables.py"
    assert source.startswith("Memoria@" + memoria.BASE_COMMIT), (source, memoria.BASE_COMMIT)


def _clone_or_skip() -> pathlib.Path:
    if not (MEMORIA / "Assembly-CSharp" / "Global" / "EBin.cs").is_file():
        pytest.skip(f"needs the Memoria source clone at {MEMORIA}")
    return MEMORIA


def test_the_clone_regenerates_the_committed_table():
    """The shared engine clone and the committed table agree -- content, not the stamp line. A clone that
    gained an opcode the table lacks (the v2026.11.09 miss) is red here until the generator is re-run."""
    counts, sizes, names = R.parse_tables(_clone_or_skip())
    assert counts == T.OP_ARG_COUNT
    assert sizes == T.OP_ARG_SIZE
    assert names == T.OP_NAMES


def test_the_clone_enum_ends_where_the_table_does():
    """Independent of ``parse_tables``: count the enum's members straight off EBin.cs."""
    src = (_clone_or_skip() / "Assembly-CSharp" / "Global" / "EBin.cs").read_text(encoding="utf-8", errors="replace")
    members, custom_start = R.parse_enum(src)
    assert custom_start == STATIC_N and members[custom_start] == "PLAYER_EQUIP"
    assert len(members) == len(T.OP_ARG_COUNT)
    assert members[0x11F:0x123] == ["MCF_DEFAULT", "MCF_FLOOR", "MCF_MODEL", "ELEMENT_AFFINITY"]
