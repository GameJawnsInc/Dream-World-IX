"""Regenerate ``_optables.py`` from a local Memoria source checkout.

This is a *maintainer* tool, not part of the runtime. The opcode tables are baked into
``_optables.py`` so the kit needs no Memoria source at runtime. Run this only when updating
to a newer Memoria that changed the opcode tables:

    python -m ff9mapkit.eb._regen_optables --memoria "C:/path/to/Memoria"

It reads three files and rewrites ``_optables.py`` in place:

  * ``Assembly-CSharp/Global/Event/Engine/EventEngineUtils.cs`` -- ``opArgCount`` / ``opArgSize``,
    the STATIC operand tables (the stock opcodes and the BS*/BA* block);
  * ``Assembly-CSharp/Global/EBin.cs`` -- ``enum event_code_binary``, which gives every opcode its
    number (a member's position in the enum);
  * ``Assembly-CSharp/Global/Event/Engine/EventEngine.DoEventCode.cs`` -- the opcode names, and the
    operand shape of Memoria's CUSTOM opcodes (see below).

**The custom page.** Memoria's own opcodes (``PLAYER_EQUIP`` onward, the enum members under its
``// Custom Memoria codes`` marker) never appear in the static tables. The engine dispatches them ad
hoc, and each case body reads its operands itself with ``getv3()`` / ``getv3u()`` / ``GetObj3()``
(3-byte immediates, expression-flagged like any operand). So their shape is DERIVED here: one
operand per read in the case body, width 3. Up to Memoria v2026.11.09 this page was a hand-typed
dict in this file, and nothing compared it with the enum -- so when upstream added four opcodes the
generator ran clean and silently left them out. Nothing is typed by hand now except a name for the
two cases whose comment carries none (:data:`CUSTOM_NAME_FALLBACK`); every shape the derivation
cannot vouch for stops the run (:class:`RegenError`) instead of guessing.
"""

from __future__ import annotations

import argparse

from .._regen_stamp import memoria_stamp
import re
from pathlib import Path

#: mnemonics for the custom opcodes whose DoEventCode case comment carries no quoted name, keyed by
#: the ENUM MEMBER (so a renumbering upstream cannot move them). Cosmetic: the operand shape of
#: these two is derived like every other custom opcode's.
CUSTOM_NAME_FALLBACK = {
    "ADD_STATUS": "AddBattleStatus",        # target, status, permanent?, a1, a2, a3
    "REMOVE_STATUS": "RemoveBattleStatus",  # target, status, permanent?
}

#: the enum comment that opens Memoria's custom opcodes (EBin.cs, inside event_code_binary)
CUSTOM_MARKER = "Custom Memoria codes"
#: an operand read on the custom page: every one is 3 bytes wide (EventEngine.cs getv3 / getv3u,
#: and GetObj3 = GetObjByUID(getv3(), ...))
CUSTOM_OPERAND_WIDTH = 3
_READ3 = re.compile(r"\bthis\.(?:getv3u?|GetObj3)\(\)")
#: any OTHER operand reader (1- or 2-byte, or a raw byte): a custom case that used one would have a
#: shape this generator does not derive
_READ_OTHER = re.compile(r"\bthis\.(?:getv1|getv2|GetObj1|geti)\(\)")
_CASE = re.compile(r"^(\s*)case EBin\.event_code_binary\.(\w+):(.*)$")
#: a static opcode's name: the case comment opens `// 0xNN, "Name"`. Anchored at the label on purpose:
#: OVAL's comment is doubled (`//  // 0xDF, "SetObjectOvalRatio"`), so 0xDF has always come out unnamed
#: (`op_DF`) and committed sources spell it that way -- naming it is its own change, not a side effect
_STATIC_NAME = re.compile(r'case EBin\.event_code_binary\.(\w+):\s*//\s*(0x[0-9A-Fa-f]+),\s*"([^"]+)"')
#: a custom opcode's name: the case comment opens `// "Name" ...` (no number -- the enum gives it)
_QUOTED_NAME = re.compile(r'^\s*//\s*"([^"]+)"')
_ENGINE_DIR = ("Assembly-CSharp", "Global", "Event", "Engine")


class RegenError(Exception):
    """The Memoria source has a shape this generator cannot transcribe faithfully."""


def _strip_comment(line: str) -> str:
    """The CODE of one C# line: its ``//`` comment dropped and the contents of its string and char
    literals emptied, so a brace, a ``//`` or a reader's name inside a literal is never counted."""
    out = []
    quote = ""
    i = 0
    while i < len(line):
        c = line[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = ""
                out.append(c)
        elif c in "\"'":
            quote = c
            out.append(c)
        elif c == "/" and line[i + 1:i + 2] == "/":
            break
        else:
            out.append(c)
        i += 1
    return "".join(out)


def parse_enum(ebin_src: str):
    """``(members, custom_start)`` of ``enum event_code_binary``: every member in order (its index
    IS its opcode), and the index of the first member under the ``// Custom Memoria codes`` marker."""
    m = re.search(r"\benum\s+event_code_binary\b[^{]*\{(.*?)\n\s*\}", ebin_src, re.S)
    if not m:
        raise RegenError("EBin.cs: no `enum event_code_binary` found")
    members: list[str] = []
    custom_start = None
    for raw in m.group(1).splitlines():
        if CUSTOM_MARKER in raw and raw.strip().startswith("//"):
            if custom_start is not None:
                raise RegenError(f"EBin.cs: event_code_binary has two `{CUSTOM_MARKER}` markers")
            custom_start = len(members)
            continue
        for tok in _strip_comment(raw).split(","):
            tok = tok.strip()
            if not tok:
                continue
            if not re.fullmatch(r"[A-Za-z_]\w*", tok):
                # an explicit `NAME = value` (or anything else) breaks "position in the enum is the opcode"
                raise RegenError(f"EBin.cs: event_code_binary member {tok!r} is not a bare name -- the "
                                 f"opcode numbering can no longer be read off the member order")
            members.append(tok)
    if custom_start is None:
        raise RegenError(f"EBin.cs: event_code_binary has no `// {CUSTOM_MARKER}` marker")
    if len(set(members)) != len(members):
        raise RegenError("EBin.cs: event_code_binary has a duplicate member")
    ext = members.index("EXT") if "EXT" in members else -1
    if ext != 0xFF:
        raise RegenError(f"EBin.cs: EXT is member {ext:#x}, expected 0xff (the page prefix)")
    return members, custom_start


def parse_cases(doc_src: str) -> dict:
    """``{enum member: (label comment, [body lines])}`` for every ``case EBin.event_code_binary.X:``
    of DoEventCode. A body runs to the next such label (or the switch's own ``default:``); labels
    that fall through to a shared block all get that block."""
    lines = doc_src.splitlines()
    labels = []                                    # (line index, indent, member, rest of the label line)
    for i, line in enumerate(lines):
        mm = _CASE.match(line)
        if mm:
            labels.append((i, mm.group(1), mm.group(2), mm.group(3)))
    out: dict = {}
    pending: list = []                             # labels stacked on one block (fall-through)
    for k, (i, indent, member, rest) in enumerate(labels):
        end = labels[k + 1][0] if k + 1 < len(labels) else len(lines)
        body = []
        for line in lines[i + 1:end]:
            if line.startswith(indent + "default:"):    # the OUTER switch's default (same indent as its cases)
                break
            body.append(line)
        if member in out or any(member == p[0] for p in pending):
            raise RegenError(f"DoEventCode.cs: two cases for {member}")
        pending.append((member, rest))
        if any(_strip_comment(line).strip() for line in body):
            for mem, rst in pending:
                out[mem] = (rst, body)
            pending = []
    if pending:
        raise RegenError(f"DoEventCode.cs: case {pending[-1][0]} has no body")
    return out


def custom_operand_count(member: str, body) -> int:
    """How many operands a custom opcode's case body reads. Every read must be a 3-byte one, at the
    top level of the case block, before any ``return`` -- a read inside a branch or a loop, or one
    a path can skip, would make the count depend on run-time state, which a table cannot carry."""
    depth = 0
    count = 0
    returned = False
    for line in body:
        code = _strip_comment(line)
        if _READ_OTHER.search(code):
            raise RegenError(f"custom opcode {member}: reads an operand that is not 3 bytes wide "
                             f"({code.strip()!r}) -- derive its shape by hand and teach this generator")
        for mm in _READ3.finditer(code):
            before = code[:mm.start()]
            if depth + before.count("{") - before.count("}") > 1:
                raise RegenError(f"custom opcode {member}: an operand is read inside a nested block "
                                 f"({code.strip()!r}) -- its operand count is not a constant")
            if returned or re.search(r"\breturn\b", before):
                raise RegenError(f"custom opcode {member}: an operand is read after a `return` "
                                 f"({code.strip()!r}) -- a path can leave operands unread")
            count += 1
        depth += code.count("{") - code.count("}")
        if re.search(r"\breturn\b", code):
            returned = True
    return count


def parse_tables(memoria_root: Path):
    engine = Path(memoria_root).joinpath(*_ENGINE_DIR)
    src = (engine / "EventEngineUtils.cs").read_text(encoding="utf-8", errors="replace")
    doc_src = (engine / "EventEngine.DoEventCode.cs").read_text(encoding="utf-8", errors="replace")
    ebin_src = (Path(memoria_root) / "Assembly-CSharp" / "Global" / "EBin.cs").read_text(
        encoding="utf-8", errors="replace")

    m = re.search(r"opArgCount\s*=\s*new\s+SByte\[\]\s*\{(.*?)\}", src, re.S)
    op_arg_count = [int(x) for x in re.findall(r"-?\d+", m.group(1))]

    m = re.search(r"opArgSize\s*=\s*new\s+Byte\[\]\[\]\s*\{(.*?)\n\s*\};", src, re.S)
    body = (m.group(1).replace("new Byte[]{", "[").replace("new Byte[] {", "[")
            .replace("}", "]").replace("null", "None"))
    op_arg_size = eval("[" + body + "]")  # noqa: S307 - trusted, generated from source we control

    names: dict[int, str] = {}
    for line in doc_src.splitlines():
        mm = _STATIC_NAME.search(line)
        if mm:
            names[int(mm.group(2), 16)] = mm.group(3)

    # the custom page: every enum member past the static tables, shaped from its own case body
    members, custom_start = parse_enum(ebin_src)
    if not len(op_arg_count) == len(op_arg_size) == custom_start:
        raise RegenError(f"the static tables hold {len(op_arg_count)} / {len(op_arg_size)} opcodes but the "
                         f"enum's `{CUSTOM_MARKER}` start at {custom_start:#x} -- they no longer meet")
    cases = parse_cases(doc_src)
    for op in range(custom_start, len(members)):
        member = members[op]
        if member not in cases:
            raise RegenError(f"custom opcode {member} ({op:#x}) has no case in DoEventCode.cs")
        label, case_body = cases[member]
        mm = _QUOTED_NAME.search(label)
        name = mm.group(1) if mm else CUSTOM_NAME_FALLBACK.get(member)
        if not name:
            raise RegenError(f"custom opcode {member} ({op:#x}): its case comment quotes no name -- "
                             f"add one to CUSTOM_NAME_FALLBACK")
        if name in names.values():
            raise RegenError(f"custom opcode {member} ({op:#x}): the name {name!r} is already an opcode's")
        argc = custom_operand_count(member, case_body)
        op_arg_count.append(argc)
        op_arg_size.append([CUSTOM_OPERAND_WIDTH] * argc)
        names[op] = name
    # extended-page ops with no parsed name keep their hex placeholder (the
    # historical convention for the BS*/BA* block)
    for k in range(0x100, len(op_arg_count)):
        names.setdefault(k, f"0x{k:X}")
    return op_arg_count, op_arg_size, names


def render(op_arg_count, op_arg_size, names, *, stamp: str) -> str:
    def fmt_count(lst, perline=20):
        rows = []
        for i in range(0, len(lst), perline):
            rows.append("    " + ", ".join(repr(x) for x in lst[i:i + perline]) + ",")
        return "\n".join(rows)

    header = ('"""Auto-generated FF9 event-script opcode tables (snapshot of Memoria source).\n\n'
              "DO NOT EDIT BY HAND. Regenerate with:  python -m ff9mapkit.eb._regen_optables\n"
              "Source: Memoria  Assembly-CSharp/Global/Event/Engine/EventEngineUtils.cs (opArgCount, opArgSize),\n"
              "        Assembly-CSharp/Global/EBin.cs (enum event_code_binary: the opcode numbering)\n"
              "        and EventEngine.DoEventCode.cs (opcode names; the custom opcodes' operands).\n\n"
              "  OP_ARG_COUNT[op]  : number of operands. Negative => variable (count read from the stream).\n"
              "  OP_ARG_SIZE[op]   : per-operand byte width (None where unused / variable).\n"
              "  OP_NAMES[op]      : human-readable mnemonic (cosmetic; missing entries fall back to op_XX).\n"
              '"""\n')
    out = header + stamp + "\n" + "\n"
    out += "OP_ARG_COUNT = [\n" + fmt_count(op_arg_count) + "\n]\n\n"
    out += "OP_ARG_SIZE = [\n" + "\n".join(f"    {x!r}," for x in op_arg_size) + "\n]\n\n"
    out += "OP_NAMES = {\n" + "\n".join(f"    0x{k:02X}: {v!r}," for k, v in sorted(names.items())) + "\n}\n"
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Regenerate eb/_optables.py from Memoria source.")
    ap.add_argument("--memoria", required=True, help="path to a Memoria source checkout")
    args = ap.parse_args(argv)
    try:
        counts, sizes, names = parse_tables(Path(args.memoria))
    except RegenError as ex:
        print(f"_regen_optables: {ex}")
        return 2
    text = render(counts, sizes, names, stamp=memoria_stamp(Path(args.memoria), "eb/_regen_optables.py"))
    target = Path(__file__).with_name("_optables.py")
    target.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {target}  (OP_ARG_COUNT={len(counts)}, OP_ARG_SIZE={len(sizes)}, OP_NAMES={len(names)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
