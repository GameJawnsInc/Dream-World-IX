"""The script-language additions of Memoria v2026.11.09, as the kit's ``.eb`` tooling reads and writes them.

Four opcodes on the custom page (every operand a 3-byte immediate or an expression, like the rest of it):

  ============================  =====  ===========================================================
  SetDefaultFieldLight          0x11F  kind (1 default light, 2 ladder light), r, g, b, shadow
                                       intensity, shadow scale
  SetWalkpathLight              0x120  walkpath index, r, g, b, shadow intensity, shadow scale
  SetModelLight                 0x121  model id (-1 = every model), r, g, b, shadow intensity,
                                       shadow scale
  ChangeElementalAffinity       0x122  target unit(s), kind (0 immune, 1 absorb, 2 half, 3 weak,
                                       4 boosted), element, add (non-zero) or remove; battle only
  ============================  =====  ===========================================================

and three expression functions (``0xD3`` flexible functions, one argument each, pure reads):
``B_CATEGORY_KILL_COUNT`` (23), ``B_MODEL_KILL_COUNT`` (24), ``B_ABILITY_USE_COUNT`` (25).

Everything here is KIT-AUTHORED bytes, offline. Without the change each test fails: the old tables gave
the four opcodes no operands (so a script using one decoded as garbage) and no names, and the three
functions printed as ``flex(23,1)`` .. ``flex(25,1)``. **No script using any of these has been run in the
game** -- these tests prove the bytes and the text agree, not what the engine does with them.
"""
from __future__ import annotations

import argparse

import pytest

from ff9mapkit import eblint
from ff9mapkit.battle import battleai
from ff9mapkit.eb import cmdasm, exprasm, exprsem, opcodes
from ff9mapkit.eb import disasm as D
from ff9mapkit.eb.ebsrc import assemble_source, write_source
from ff9mapkit.eb.model import EbScript

from .test_ebsrc import _eb_file

RET = b"\x04"
#: mnemonic -> (opcode, immediates that are all different, so a swapped operand shows)
NEW_OPS = {
    "SetDefaultFieldLight": (0x11F, (1, 200, 150, 100, 40, 16)),
    "SetWalkpathLight": (0x120, (2, 10, 20, 30, 40, 50)),
    "SetModelLight": (0x121, (98, 255, 128, 64, 32, 8)),
    "ChangeElementalAffinity": (0x122, (4096, 3, 2, 1)),
}
NEW_FNS = {"B_CATEGORY_KILL_COUNT": 23, "B_MODEL_KILL_COUNT": 24, "B_ABILITY_USE_COUNT": 25}


def _imm3(v: int) -> bytes:
    return (v & 0xFFFFFF).to_bytes(3, "little")


# ------------------------------------------------------------------ the four opcodes
@pytest.mark.parametrize("name", sorted(NEW_OPS))
def test_a_new_opcode_encodes_to_its_engine_bytes_and_decodes_back(name):
    """``0xFF <low byte>``, the arg-flag byte, then one 3-byte little-endian immediate per operand --
    what EventEngine.getv3 reads."""
    op, args = NEW_OPS[name]
    body = opcodes.encode(name, *args)
    assert body == bytes([0xFF, op & 0xFF, 0x00]) + b"".join(_imm3(a) for a in args)
    assert opcodes.resolve(name) == op
    ins = list(D.iter_code(body, 0, len(body)))
    assert len(ins) == 1 and ins[0].end == len(body)
    assert ins[0].op == op and list(ins[0].args) == list(args) and not any(ins[0].arg_is_expr)
    assert str(ins[0]).endswith(f"{name}({', '.join(str(a) for a in args)})")


def test_a_negative_three_byte_operand_round_trips():
    """SetModelLight's model id may be -1 (every model). The tables carry a width, not a signedness, so
    the source shows the unsigned reading -- and assembles back to the same three ``FF`` bytes."""
    body = opcodes.encode("SetModelLight", -1, 0, 0, 0, -20, 16)
    assert body[3:6] == b"\xFF\xFF\xFF" and body[15:18] == _imm3(-20)
    text = cmdasm.disassemble_block(body, 0, len(body))
    assert text == "SetModelLight(16777215, 0, 0, 0, 16777196, 16)"
    assert cmdasm.assemble_block(text) == body


def test_a_new_opcode_takes_an_expression_operand():
    """getv3 honours the arg-flag bits: any of the operands may be computed."""
    expr = exprasm.assemble("Map.Byte[3] B_EXPR_END")
    body = opcodes.encode("SetWalkpathLight", expr, 10, 20, expr, 40, 50, arg_flags=0b001001)
    ins = list(D.iter_code(body, 0, len(body)))
    assert len(ins) == 1 and ins[0].op == 0x120 and ins[0].arg_is_expr == [True, False, False, True, False, False]
    text = cmdasm.disassemble_block(body, 0, len(body))
    assert text == "SetWalkpathLight({Map.Byte[3] B_EXPR_END}, 10, 20, {Map.Byte[3] B_EXPR_END}, 40, 50)"
    assert cmdasm.assemble_block(text) == body


def test_the_new_opcodes_walk_in_a_mixed_stream():
    """The bug the old tables had: with no operand count, the bytes after a new opcode were read as
    further opcodes. A stream holding all four between ordinary instructions decodes to exactly six."""
    body = (opcodes.encode(0x66, 0, 42)                               # SetTextVariable
            + b"".join(opcodes.encode(n, *a) for n, (_op, a) in sorted(NEW_OPS.items(), key=lambda kv: kv[1][0]))
            + RET)
    assert [i.op for i in D.iter_code(body, 0, len(body))] == [0x66, 0x11F, 0x120, 0x121, 0x122, 0x04]


# ------------------------------------------------------------------ the three functions
@pytest.mark.parametrize("name", sorted(NEW_FNS))
def test_a_new_function_is_named_by_the_disassembler_and_taken_by_the_assembler(name):
    fid = NEW_FNS[name]
    raw = bytes([0x7D, 7, 0, 0xD3, fid, 0, 1, 0x7F])                  # const(7) <fn>(argc 1) end
    text = f"{{const(7) {name} B_EXPR_END}}"
    assert D.pretty_expr(raw, 0) == (text, len(raw))
    assert exprasm.assemble(text) == raw
    assert exprasm.assemble_token(name) == bytes([0xD3, fid, 0, 1])


@pytest.mark.parametrize("name", sorted(NEW_FNS))
def test_the_explicit_spelling_still_assembles_and_another_arity_keeps_it(name):
    """``flex(id,1)`` (what the kit printed before) still assembles to the same bytes, so older source
    stays valid; a non-canonical argc is never hidden behind the name."""
    fid = NEW_FNS[name]
    assert exprasm.assemble_token(f"flex({fid},1)") == exprasm.assemble_token(name)
    odd = bytes([0x7D, 7, 0, 0x7D, 8, 0, 0xD3, fid, 0, 2, 0x7F])
    text, pos = D.pretty_expr(odd, 0)
    assert pos == len(odd) and f"flex({fid},2)" in text and name not in text
    assert exprasm.assemble(text) == odd


@pytest.mark.parametrize("name", sorted(NEW_FNS))
def test_a_new_function_is_a_one_argument_read(name):
    """EBin.expr_customSubCommand: one argument popped, one value pushed, nothing written -- two
    dictionary lookups and ``EventState.GetAAUsageCounter``. Safe on a per-frame ticker."""
    sem = exprsem.token_sem(name)
    assert (sem.pops, sem.pushes, sem.effect) == (1, 1, exprsem.READ)
    assert not exprsem.analyze(f"const(7) {name} B_EXPR_END").unsafe_to_repeat


# ------------------------------------------------------------------ a script that uses all seven
def _script_body() -> bytes:
    """One function: the three light setters, a kill-count-driven affinity change, and a SET that reads
    the other two counters."""
    kills = exprasm.assemble("const(7) B_CATEGORY_KILL_COUNT B_EXPR_END")
    return (opcodes.encode("SetDefaultFieldLight", 1, 200, 150, 100, 40, 16)
            + opcodes.encode("SetWalkpathLight", 2, 10, 20, 30, 40, 50)
            + opcodes.encode("SetModelLight", -1, 255, 128, 64, 32, 8)
            + opcodes.encode("ChangeElementalAffinity", 4096, kills, 2, 1, arg_flags=0b0010)
            + b"\x05" + exprasm.assemble("Map.Int16[4] const(98) B_MODEL_KILL_COUNT const(100) "
                                         "B_ABILITY_USE_COUNT B_PLUS B_LET B_EXPR_END")
            + RET)


SCRIPT_TEXT = [
    "SetDefaultFieldLight(1, 200, 150, 100, 40, 16)",
    "SetWalkpathLight(2, 10, 20, 30, 40, 50)",
    "SetModelLight(16777215, 255, 128, 64, 32, 8)",
    "ChangeElementalAffinity(4096, {const(7) B_CATEGORY_KILL_COUNT B_EXPR_END}, 2, 1)",
    "SET({Map.Int16[4] const(98) B_MODEL_KILL_COUNT const(100) B_ABILITY_USE_COUNT B_PLUS B_LET B_EXPR_END})",
    "RET()",
]


def _script_eb() -> bytes:
    return _eb_file([(0, [(0, _script_body()), (1, RET)])])


def test_block_round_trip_is_byte_exact():
    body = _script_body()
    text = cmdasm.disassemble_block(body, 0, len(body))
    assert text.splitlines() == SCRIPT_TEXT
    assert cmdasm.assemble_block(text) == body


def test_whole_file_source_round_trip_is_byte_exact():
    """``eb-src`` then ``eb-asm``: the source names all seven, and assembles back to the same file."""
    data = _script_eb()
    src = write_source(data, title="memoria 2026.11 additions")
    lines = [ln.split("  #")[0] for ln in src.splitlines()]
    for want in SCRIPT_TEXT:
        assert want in lines, want
    assert "raw=" not in src and "flex(" not in src and "op_11" not in src and "op_12" not in src
    assert assemble_source(src) == data
    assert write_source(assemble_source(src), title="memoria 2026.11 additions") == src     # a fixpoint


def test_hand_written_source_using_the_new_names_assembles():
    """Authoring, not just round-tripping: source typed by hand produces the same bytes."""
    src = "\n".join([".ebs 1", ".name " + "00" * 124, ".entry 0 type=0 loc=0 flags=0", ".func 0",
                     *SCRIPT_TEXT, ".func 1", "RET()", ""])
    assert assemble_source(src) == _script_eb()


def _ns(**kw):
    kw.setdefault("plain", False)
    return argparse.Namespace(**kw)


def test_cli_eb_src_then_eb_asm_round_trips(tmp_path, capsys):
    from ff9mapkit.cli import _cmd_eb_asm, _cmd_eb_src
    eb_path, src_path, out_path = tmp_path / "new.eb.bytes", tmp_path / "new.ebs", tmp_path / "out.eb"
    eb_path.write_bytes(_script_eb())
    assert _cmd_eb_src(_ns(target=str(eb_path), lang="us", out=str(src_path), verify_all=False)) == 0
    text = src_path.read_text(encoding="utf-8")
    assert all(n in text for n in NEW_OPS) and all(n in text for n in NEW_FNS)
    assert _cmd_eb_asm(_ns(src=str(src_path), out=str(out_path), verify_against=str(eb_path))) == 0
    assert out_path.read_bytes() == _script_eb()
    capsys.readouterr()


def test_cli_disasm_names_the_opcodes(tmp_path, capsys):
    from ff9mapkit.cli import _cmd_disasm
    eb_path = tmp_path / "new.eb.bytes"
    eb_path.write_bytes(_script_eb())
    assert _cmd_disasm(argparse.Namespace(file=str(eb_path), all=False, entry=None)) == 0
    out = capsys.readouterr().out
    for name in NEW_OPS:
        assert f"{name}(" in out, name
    assert "op_11F" not in out and "op_12" not in out
    assert out.count("\n    [") == len(SCRIPT_TEXT) + 1               # six instructions + func 1's RET


def test_the_linter_reads_the_script_clean():
    """Decode to the function boundary with no error -- the old tables ran the decoder into the operands."""
    data = _script_eb()
    assert eblint.errors(eblint.lint_eb(data)) == []
    eb = EbScript.from_bytes(data)
    func = eb.entries[0].funcs[0]
    ops = [ins.op for ins in eb.instrs(func)]
    assert ops == [0x11F, 0x120, 0x121, 0x122, 0x05, 0x04]


def test_the_battle_ai_view_names_them_too():
    """ChangeElementalAffinity only acts in battle; the enemy-AI reader shares the tables."""
    text = battleai.disassemble_ai(_script_eb())
    assert "ChangeElementalAffinity(4096, {const(7) B_CATEGORY_KILL_COUNT B_EXPR_END}, 2, 1)" in text
    assert "B_MODEL_KILL_COUNT" in text and "B_ABILITY_USE_COUNT" in text and "malformed" not in text
