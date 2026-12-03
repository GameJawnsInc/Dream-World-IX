"""The ``.ebs`` SOURCE form — whole-file, byte-exact `.eb` round-trip (eb-roundtrip Rungs 2-3).

:func:`write_source` decompiles a complete field event binary to re-assemblable text;
:func:`assemble_source` is its exact inverse. Function bodies ride the proven
:mod:`ff9mapkit.eb.cmdasm` labeled source (jump/switch targets as ``L<n>`` labels); this module
adds the FILE ENVELOPE: header, the per-language name block, the entry table, and func tables.

Grammar v1 — frozen by the Rung-1 census (``studies/eb-roundtrip/FINDINGS.md``; measured over
all 818 field EVTs x 7 languages), hardened by the adversarial review (see git log):

    .ebs 1                                 format version (required, first directive)
    .container 3 mode=M                    the file is in Memoria's version-3 container (see below);
                                           absent = the stock container (header byte [2] = 2, which
                                           every stock binary says: 9753 of 9753)
    .byte2 N                               N = 0 or 1 only: a stock-layout file whose byte [2] is not
                                           2. No real file is one; hand-built fixtures are. Memoria
                                           v2026.11.09 would not load it (the writer says so)
    .name <248 hex chars>                  the 124-byte name block [0x04..0x80), STORED VERBATIM
                                           (per-language; jp carries a 2nd name + binary blob)
    .entry I EMPTY [off=N]                 an empty entry-table slot
    .entry I type=T loc=L flags=F [pad=P] [off=N]     a non-empty slot
    .entry I loc=L flags=F [pad=P] [off=N] raw=<hex>  ESCAPE HATCH: the whole entry blob
                                           (type byte + func table + bodies) verbatim, for an
                                           entry whose func table cannot be represented
                                           structurally (e.g. the kit's blank-template entry 0)
    .gap off=N raw=<hex>                   ESCAPE HATCH: file bytes covered by NO entry's
                                           declared span, verbatim. The kit's blank-template
                                           lineage declares entry 0 SMALLER than its func
                                           table's reach, so its Main_Loop body physically
                                           lives between entries -- the engine reads funcs by
                                           fpos and never consults the size, so those orphan
                                           bytes are live code and must survive the round trip
    .func TAG                              a function of the current (non-raw) entry
    <cmdasm source lines>                  the function body (may be absent = zero-length func)

THE VERSION-3 CONTAINER (Memoria v2026.11.09 reads it, Hades Workshop 0.52+ writes it; the layout,
its sources and what was checked: ``studies/eb-container/PLAN.md``). ``.container 3 mode=M`` comes
before ``.name`` and the first ``.entry``. ``mode=0`` is a whole script; any other mode is an APPEND
file -- a patch the engine merges into the field's whole script -- which has no name block, so no
``.name``. Every ``.entry`` line then also carries the three values each 17-byte row stores:

    id=K        memoria_id (i32): 0-999 names an entry of the stock script, 1000+ one a mod added
    link=P      the playable character the entry is (i32; negative = none)
    append=A    bit 0: the row carries a body the merge takes; bit 1: the engine starts the entry

and an ``EMPTY`` row may carry ``loc=``/``flags=``/``pad=`` (a row that only NAMES a base entry still
stores them). Offsets count from the END of the entry table, bodies are placed in slot order from
offset 0, and an ``EMPTY`` row's derived ``off`` is where the next body would go -- or 0 for a row
of an append file whose ``append`` bit 0 is clear. That is what Hades Workshop's writer does; no file
it wrote was available, so ``off=`` covers any that differ. The stock grammar is unchanged, except
that ``.byte2 N`` no longer carries byte [2] as an opaque value: that byte is the container version,
so ``.byte2 3`` and above (stock rows under a header that says otherwise) are refused.

``#`` starts a comment anywhere; a leading UTF-8 BOM is tolerated. Every slot index
``0..slots-1`` must appear exactly once (max index 254 — the header slot count is a u8).
Everything not stored is DERIVED, per the census: entry bodies contiguous in slot order from
the table end; func tables canonical (``fpos[0] == funcCount*4``, ascending); an EMPTY slot's
``off`` = the next non-empty entry's off, trailing empties park at the LAST non-empty entry's
off (proven 38325/38325). The ``off=`` overrides exist because KIT-BUILT/EDITED files deviate
(stale parked offs after length-changing edits; append_entry places a middle slot's body at
EOF): the writer emits an override exactly where a file deviates from the derived layout, so
the toolkit's own output round-trips too — stock files emit none.

Safety stance: :func:`write_source` always SELF-VERIFIES — it reassembles its own output and
raises :class:`EbSrcError` on any byte difference — and every failure on either side
(unparseable input bytes, hand-authored source errors) is an :class:`EbSrcError` naming where,
never a raw traceback.

Rung 4 adds trailing ``#`` COMMENTS from the kit's own offline semantic layers (the logic map,
the model/item/scene/field catalogs, an optional parsed ``.mes``) — see the enrichment section
below. They are PRESENTATION: both parsers strip ``#`` before they see a token, so the
self-verify above reassembles the COMMENTED text and still demands byte equality.

Rung 6 adds :func:`assemble_against` — EDIT-THROUGH-SOURCE. Instead of rebuilding the file,
it SPLICES only the functions whose source changed into the donor's original bytes (via the
in-game-proven :func:`ff9mapkit.eb.edit.replace_function_body`), so an edit to one function
cannot perturb another region even in principle and the donor→output diff is minimal. It
refuses ANY structural difference from the donor and self-verifies three ways (see there).
"""
from __future__ import annotations

import re
from struct import error as struct_error

from . import cmdasm, disasm, edit, exprasm
from .model import (APPEND_INCLUDE, ENTRY_SLOT_SIZE, ENTRY_TABLE_OFF, MEMORIA_SLOT_SIZE, NAME_BLOCK_LEN,
                    VERSION_MEMORIA, VERSION_STOCK, EbScript, pack_entry, read_layout)
from ..binutils import set_u16, u16
from ..eventscan import INIT_OPS, PARTY_UIDS, armed_slot

NAME_END = ENTRY_TABLE_OFF                  # the name block is [0x04..0x80)
NAME_LO = 4
NAME_LEN = NAME_END - NAME_LO               # 124 bytes
FORMAT_VERSION = 1
MAX_SLOT = 254                              # slot count lives in a u8: 255 slots -> max index 254
_STOCK = (VERSION_STOCK, 0)                 # (container version, mode) of a source with no .container
_I32 = (-(1 << 31), (1 << 31) - 1)
# the playable characters a version-3 row's link= names (Memoria.Data.CharacterId)
_CHARACTERS = ("Zidane", "Vivi", "Garnet", "Steiner", "Freya", "Quina", "Eiko", "Amarant", "Cinna",
               "Marcus", "Blank", "Beatrix")

# error classes the per-function assembler can raise on hand-authored bodies; all are converted
# to EbSrcError with entry/tag context (exprasm.AssembleError is a ValueError but NOT a
# CmdAsmError; a non-numeric immediate raises int()'s ValueError; a malformed operand list can
# IndexError inside the encoder)
_BODY_ERRORS = (cmdasm.CmdAsmError, exprasm.AssembleError, ValueError, IndexError)


class EbSrcError(ValueError):
    pass


class _NotStock(Exception):
    """The enrichment's own signal that a naming layer does not apply to this container."""


# --------------------------------------------------------------------------- comment enrichment
#
# Everything below only ever APPENDS ``  # <one line>`` to a source line. It cannot move a byte:
# ``_parse`` and ``cmdasm._parse_line`` both do ``line.split("#", 1)[0]`` before they tokenize, so
# write_source's self-verify reassembles the commented text and still demands equality. The whole
# layer is OFFLINE -- no install access happens in this module; the caller passes any parsed
# ``.mes`` entries / manifest field names in (the CLI reads them, ebsrc never does).

_PREVIEW_WIDTH = 60          # dialogue preview budget in characters (logic_map._line_text's default)
_MAX_COMMENT = 200           # hard ceiling: a comment is always ONE readable line

_FIELD_OP = 0x2B             # Field(dest)                    -- a field-to-field warp
_BATTLE_OP = 0x2A            # Battle(rush, btlId)            -- scene = btlId & 0x7FFF, arg 1
_BATTLE_EX_OP = 0x8C         # BattleEx(rush, group, btlId)   -- same mask, btlId at arg 2
_RANDOM_BATTLES_OP = 0x3C    # SetRandomBattles(pattern, s1..s4)
_SET_MODEL_OP = 0x2F         # SetModel(model, animset)
_ADD_ITEM_OP = 0x48          # AddItem(item, count)
_REMOVE_ITEM_OP = 0x49       # RemoveItem(item, count)
_INIT_OBJECT_OP = 0x09       # InitObject(entry, arg)         -- one of eventscan.INIT_OPS
_BATTLE_SCENE_MASK = 0x7FFF  # btlId bit 15 is Steiner's state, not the scene (eventscan)
_BATTLE_ARG = {_BATTLE_OP: 1, _BATTLE_EX_OP: 2}      # where each battle op's btlId sits

# The THREE ops that arm an entry (``eventscan.INIT_OPS``, operand 0 = the entry index): what each
# says, and how it reads when the operand is an expression the engine only resolves at runtime.
# An entry armed by ANY of them is live -- reading only InitObject calls 77% of the corpus's labeled
# entries "defined, not spawned" when the field arms them as code (0x07) or as a region (0x08).
_INIT_FACT = {
    0x09: ("spawn entry", "spawns an entry chosen at runtime"),
    0x07: ("arm code entry", "arms a code entry chosen at runtime"),
    0x08: ("arm region entry", "arms a region entry chosen at runtime"),
}

# a GLOB story-flag index inside a pretty-printed expression operand -- the ONE place this layer
# reads decoded TEXT rather than an opcode, because a flag ref is a token of the expression tree,
# not an instruction operand of its own.
_FLAG_RE = re.compile(r"Global\.Bit\[(\d+)\]")

_GAP_NOTE = ("gap: bytes covered by NO entry's declared span -- live code the engine reaches by "
             "func fpos, kept verbatim")


def _one_line(text, width: int = _MAX_COMMENT) -> str:
    """Any text -> ONE comment-safe line. A ``#`` inside a comment is harmless; a NEWLINE would
    turn the tail into a source line, so every whitespace run (incl. newlines/tabs) collapses to a
    single space and the result is truncated."""
    s = " ".join(str(text).split())
    return (s[:max(width - 3, 0)] + "...") if len(s) > width else s


def _annot(line: str, comment) -> str:
    """``line`` with a trailing ``# comment`` (or unchanged when there is nothing to say)."""
    c = _one_line(comment) if comment else ""
    return f"{line}  # {c}" if c else line


class _Enrichment:
    """The offline semantic layer behind the writer's comments: ONE
    :func:`ff9mapkit.logic_map.build_logic_map` over the whole file (entry roles, per-routine
    summaries, flag banding) plus a per-instruction pass joined to the disassembler BY ABSOLUTE
    OFFSET (``func.abs_start + rel_off == Instr.off``). Pure and deterministic: same bytes + same
    ``mes_entries``/``field_names`` -> same text.

    EVERY comment is computed HERE, in ``__init__`` -- the accessors are dict lookups that cannot
    raise. That is deliberate: :func:`_build_enrichment` guards construction, so precomputing puts
    the whole naming layer inside that guard and leaves no path where a catalog defect reaches the
    line emitter (and the byte-exact round trip) mid-write."""

    def __init__(self, data: bytes, eb: EbScript, *, mes_entries=None, field_names=None):
        from .. import logic_map as _lm
        self._lm = _lm
        self.degraded = ""
        try:
            if not eb.layout.stock:
                # the logic map (and the scanners under it) index the STOCK entry table by hand; it
                # refuses this container by name, and that refusal is not a defect to report
                raise _NotStock("the logic map reads the stock container only")
            self.lm = _lm.build_logic_map(data, entries=mes_entries, field_names=field_names)
        except _NotStock as ex:
            self.lm = _lm.LogicMap()
            self.degraded = f"entry/routine labels are not derived for a version-3 container ({ex})"
        except Exception as ex:      # noqa: BLE001 -- keep the per-instruction half
            # A whole-file scan that fails on a malformed file. (The kit's past-end fpos no longer
            # trips it: the model ends every function at its entry's end.) The per-instruction pass
            # below clamps per func, so it survives: keep those comments, drop only the structural
            # labels, and SAY SO.
            self.lm = _lm.LogicMap()
            self.degraded = f"entry/routine labels unavailable ({type(ex).__name__}: {ex})"
        self.info = {e.index: e for e in self.lm.entries}
        # build_logic_map appends exactly one Node per func, in entry-then-func order -- so a
        # POSITIONAL join is exact even when an entry repeats a tag (which a (entry, tag) key
        # would silently collapse)
        self.nodes: dict = {}
        for n in self.lm.nodes:
            self.nodes.setdefault(n.entry, []).append(n)
        self.mes = mes_entries or {}
        self.names = field_names or {}
        # `iter_code` gives the TYPED operands (imm/expr) but renders an expression in the RAW
        # `opC4(191)` token form; a flag ref is only recognizable in the NAMED `Global.Bit[191]`
        # form, which comes from the pretty renderer. So walk both and join by offset -- exactly
        # what cmdasm.disassemble_items does. Both walks are KEPT (`self.decoded`, keyed on the
        # func's raw (abs_start, abs_end)) and handed back to `disassemble_items` via its
        # `predecoded=` kwarg, so the writer decodes each function ONCE instead of twice.
        from ..battle.battleai import _decode_func_pretty
        self.instr: dict[int, str] = {}
        self.decoded: dict = {}
        self.armed: dict = {}      # entry index -> how many Init* calls anywhere in the file arm it
        for e in eb.entries:
            if e.empty:
                continue
            for f in e.funcs:
                # clamp exactly as disassemble_items does, so the two walks stay aligned on a
                # forked/truncated .eb whose func claims bytes past the buffer
                lo, hi = f.abs_start, min(f.abs_end, len(data))
                try:
                    pretty = {off: (mn, ops) for off, mn, ops in _decode_func_pretty(data, lo, hi)}
                    instrs = list(disasm.iter_code(data, lo, hi))
                    # keyed on the RAW (abs_start, abs_end) the writer will ask with; the decode
                    # itself used the clamped hi, exactly as disassemble_items clamps
                    self.decoded[(f.abs_start, f.abs_end)] = (instrs, pretty)
                    for ins in instrs:
                        if ins.op in INIT_OPS:
                            self._note_arm(ins)
                        c = self._instr_comment(ins, (pretty.get(ins.off) or ("", ()))[1])
                        if c:
                            self.instr[ins.off] = c
                except (IndexError, ValueError, KeyError):
                    continue          # a lying func table walks garbage -- that entry emits raw=
        self.entry_c = {e.index: self._entry_comment(e.index) for e in self.lm.entries}
        self.func_c = {(ei, fi): self._func_comment(ei, fi)
                       for ei, ns in self.nodes.items() for fi in range(len(ns))}
        self.header = self._header_comment()

    # -- the emitted lines (pure lookups) ------------------------------------
    def header_comment(self) -> str:
        return self.header

    def entry_comment(self, index: int) -> str:
        return self.entry_c.get(index, "")

    def func_comment(self, entry_index: int, func_index: int) -> str:
        return self.func_c.get((entry_index, func_index), "")

    def instr_comment(self, abs_off: int) -> str:
        return self.instr.get(abs_off, "")

    def predecoded(self, abs_start: int, abs_end: int):
        """This func's already-decoded ``(instrs, pretty)`` for :func:`cmdasm.disassemble_items`,
        or None when it was never decodable here (the writer then decodes it itself and gets the
        same ``CmdAsmError`` -> ``raw=`` fallback it always did)."""
        return self.decoded.get((abs_start, abs_end))

    # -- the armed-entry set -------------------------------------------------
    def _note_arm(self, ins) -> None:
        """Record that this ``Init*`` instruction ARMS its operand-0 entry. The WHICH-slot decision
        is :func:`ff9mapkit.eventscan.armed_slot` -- the ONE owner of the armed semantics (all three
        ``INIT_OPS`` anywhere in the file; ``InitObject``'s 251-254 party selectors arm nothing) --
        shared with ``logic_map.EntryInfo.spawns``. Only the COUNTING lives here, fused into the
        comment walk so each function decodes once."""
        slot = armed_slot(ins)
        if slot is not None:
            self.armed[slot] = self.armed.get(slot, 0) + 1

    # -- how each is worded --------------------------------------------------
    _TAIL = "Comments are informational -- eb-asm strips every '#'."

    def _header_comment(self) -> str:
        if self.degraded:
            return f"{self.degraded}; per-instruction comments only. {self._TAIL}"
        used = sum(1 for e in self.lm.entries if e.role != "empty")
        text = "dialogue previews from the .mes" if self.mes else "no .mes given -- no line previews"
        return f"{used} entries, {len(self.lm.nodes)} routines; {text}. {self._TAIL}"

    def _entry_comment(self, index: int) -> str:
        e = self.info.get(index)
        if e is None or e.role == "empty":
            return ""
        head = self._lm.entry_label(e)
        if e.model_name:
            head += f" ({e.model_name})"
        elif e.model_id is not None:
            head += f" (model {e.model_id})"
        bits = [head]
        if e.talkable:
            bits.append("talkable")
        # self.armed, not EntryInfo.spawns: same semantics (both from eventscan.armed_slot), but
        # THIS walk is clamped + per-func fault-tolerant, so it still counts on a truncated .eb
        # where the whole-file scanner degraded
        arms = self.armed.get(index, 0)
        if e.role not in ("main", "player") and not arms:
            bits.append("defined, not spawned")
        elif arms > 1:
            bits.append(f"armed x{arms}")
        return ", ".join(bits)

    def _func_comment(self, entry_index: int, func_index: int) -> str:
        n = self.nodes[entry_index][func_index]
        label = self._lm.kind_label(n.kind)
        summary = self._lm.node_summary(n)
        return f"{label} -- {summary}" if summary else label

    # -- the per-instruction joins -------------------------------------------
    def _instr_comment(self, ins, pretty_ops=()) -> str:
        """The facts this instruction states, keyed on its OPCODE + decoded operands (never on the
        rendered mnemonic text -- the sole exception is a flag ref, which lives inside an
        expression, hence ``pretty_ops``). Several facts join with '; '."""
        op, facts = ins.op, []
        if op == _FIELD_OP:
            facts.append(self._field_fact(ins.imm(0)))
        elif op in _BATTLE_ARG:                          # Battle / BattleEx, same mask
            btl = ins.imm(_BATTLE_ARG[op])
            if btl is not None:
                facts.append(self._scene_fact(int(btl) & _BATTLE_SCENE_MASK))
        elif op == _RANDOM_BATTLES_OP:
            picks, named = [ins.imm(i) for i in range(1, 5)], []
            for s in picks:                             # the 4 slots often repeat ONE scene
                if s is not None and int(s) not in named:
                    named.append(int(s))
            if named:
                facts.append("random encounters: "
                             + ", ".join(self._scene_fact(s) for s in named))
        elif op == _SET_MODEL_OP:
            mid = ins.imm(0)
            if mid is not None:
                from .._modeldb import MODELS
                facts.append(MODELS.get(int(mid)) or f"unnamed model {int(mid)}")
        elif op in (_ADD_ITEM_OP, _REMOVE_ITEM_OP):
            iid = ins.imm(0)
            if iid is not None:
                from ..forkreport import item_label
                facts.append(item_label(int(iid)))
        elif op in _INIT_FACT:
            facts.append(self._init_fact(op, ins.imm(0)))
        elif op in self._lm.WINDOW_OPS and self.mes:
            txid = ins.imm(self._lm.WINDOW_OPS[op])
            preview = self._lm._line_text(self.mes, txid, _PREVIEW_WIDTH) if txid is not None else None
            if preview:
                facts.append(f'"{preview}"')
        facts.extend(self._flag_facts(pretty_ops))
        return "; ".join(f for f in facts if f)

    def _field_fact(self, dest) -> str:
        if dest is None:
            return "-> warp target computed at runtime"
        from .._fieldtable import FIELD_BY_ID
        fid = int(dest)
        row = FIELD_BY_ID.get(fid)
        friendly, evt = self.names.get(fid) or "", (row[1] if row else "")
        if friendly and evt:
            return f"-> {friendly} ({evt})"
        return f"-> {friendly or evt}" if (friendly or evt) else ""

    def _scene_fact(self, scene_id: int) -> str:
        from .. import catalog
        name = catalog.scene_name(scene_id)
        out = f"scene {scene_id}" + (f" {name}" if name else "")
        if catalog.is_model_bucket_scene(scene_id):     # a BSC_B3_* holder crashes as an encounter
            out += " -- NOT fightable (model bucket)"
        return out

    def _init_fact(self, op: int, slot) -> str:
        """What an ``Init*`` call arms, in that op's own words: an object SPAWNS, code and regions
        are ARMED. ``InitObject`` alone reads 251-254 as PARTY SLOTS (engine: ``partyUID[sid-251]``
        — a member of the CURRENT party, not entry 251), so those name the slot instead."""
        head, at_runtime = _INIT_FACT[op]
        if slot is None:
            return at_runtime
        slot = int(slot)
        if op == _INIT_OBJECT_OP and slot in PARTY_UIDS:
            return f"spawn party member (slot {PARTY_UIDS.index(slot)})"
        e = self.info.get(slot)
        bits = [self._lm.entry_label(e)] if (e is not None and e.role != "empty") else []
        if e is not None and e.model_name:
            bits.append(e.model_name)
        return f"{head} {slot}" + (f" ({', '.join(bits)})" if bits else "")

    def _flag_facts(self, pretty_ops) -> list:
        """``flag_phrase`` for each DISTINCT GLOB story-flag index this instruction's (pretty-
        rendered) operands touch -- the band (kit / Mognet lock / read-mail scratch) is what a
        reader needs, and it is the difference between a donor's own story bit and one this fork
        added."""
        out, seen = [], []
        for arg in pretty_ops:
            for m in _FLAG_RE.finditer(str(arg)):
                idx = int(m.group(1))
                if idx not in seen:
                    seen.append(idx)
                    out.append(self._lm.flag_phrase(idx))
        return out


def _build_enrichment(data: bytes, eb: EbScript, mes_entries, field_names):
    """``(_Enrichment, "")`` or ``(None, note)``. Comments are cosmetic and the whole-corpus gate
    runs through this path, so a defect in a NAMING layer must never cost the byte-exact round
    trip -- but the degradation is REPORTED in the output's header, never swallowed silently."""
    try:
        return _Enrichment(data, eb, mes_entries=mes_entries, field_names=field_names), ""
    except Exception as ex:                    # noqa: BLE001 -- presentation must not fail the writer
        return None, f"comments unavailable ({type(ex).__name__}: {ex})"


# --------------------------------------------------------------------------- writer (decompile)

def _structured_funcs(data: bytes, e, ctx=None) -> "tuple[list[str] | None, str]":
    """``(the .func source lines, "")`` for a well-formed entry, or ``(None, why)`` when the
    entry cannot be represented structurally — the caller then falls back to ``raw=`` and the
    reason ships as a comment ON the raw= line, so a fallback is never silent (an unexplained
    surge of raw= entries is how an encoder regression would otherwise hide — the gate bounds
    the count, this names each case). With ``ctx`` the lines carry explanatory comments
    (``disassemble_items`` gives one tuple per source line, so an instruction's comment joins on
    ``f.abs_start + rel_off``; a ``L<n>:`` label line has ``rel_off is None`` and never takes
    one) — and each body is handed the decode ``ctx`` already did, so enriching costs no second
    pass over the bytecode."""
    fp = [f.fpos for f in e.funcs]
    if not fp or fp[0] != e.func_count * 4 or any(b <= a for a, b in zip(fp, fp[1:])):
        return None, "non-canonical func table"
    if any(f.abs_start > f.abs_end or f.abs_end > e.abs_end for f in e.funcs):
        return None, "a func range lies outside the entry"
    lines: list[str] = []
    for f in e.funcs:
        head = f".func {f.tag}"
        lines.append(_annot(head, ctx.func_comment(e.index, f.index)) if ctx else head)
        if f.length:
            try:
                items = cmdasm.disassemble_items(
                    data, f.abs_start, f.abs_end,
                    predecoded=ctx.predecoded(f.abs_start, f.abs_end) if ctx else None)
                # Encode-verify the body: re-assembling the decoded source must reproduce the
                # exact bytes. The decoder consults only argFlag bits 0..argc-1 and the encoder
                # zeroes the rest, so a file carrying NOISE in the unused bits (2 jp-only world
                # binaries in the whole 9753-file corpus) decodes cleanly but would not re-encode
                # byte-exact -- such an entry ships as raw= instead of silently normalizing.
                body = cmdasm.assemble_block("\n".join(text for _off, text in items))
                if body != data[f.abs_start:f.abs_end]:
                    return None, (f"tag {f.tag} does not re-encode byte-exact "
                                  f"(unused argFlag bits, or an encoder defect)")
            except _BODY_ERRORS as ex:
                return None, f"tag {f.tag} disassembly refused ({_one_line(ex, 80)})"
            if ctx is None:
                lines.append("\n".join(text for _off, text in items))
            else:
                lines.append("\n".join(
                    text if off is None else _annot(text, ctx.instr_comment(f.abs_start + off))
                    for off, text in items))
    return lines, ""


def _container_comment(mode: int) -> str:
    """What a ``.container 3`` line means, in one line (Memoria v2026.11.09's loader)."""
    if mode == 0:
        return ("Memoria container version 3, a whole script: each row stores its id, player link and "
                "append bits; the engine ignores the append bits of a whole script")
    return ("Memoria container version 3, an APPEND file: no name block; the engine merges it into the "
            "field's whole script row by row -- it is not a script by itself")


def _row_comment(mode: int, e) -> str:
    """What one version-3 row's id / link / append values make the engine do with it
    (``EventEngineUtils.SetupEventData``)."""
    bits = []
    stock_id = 0 <= e.memoria_id < 1000
    if mode:
        if e.included:
            bits.append(f"replaces the whole script's entry with id {e.memoria_id} (a new entry if it has none)"
                        if stock_id else "added as a new entry")
            if e.autostart:
                bits.append("started by the engine after Main_Init")
        else:
            bits.append(f"names the whole script's entry with id {e.memoria_id}; carries no body" if stock_id
                        else "carries no body and names no stock entry: nothing in this file can reach it")
    if e.player_link >= 0:
        who = _CHARACTERS[e.player_link] if e.player_link < len(_CHARACTERS) else f"character {e.player_link}"
        bits.append(f"playable character: {who}")
    return "; ".join(bits)


def write_source(data: bytes, *, title: str = "", enrich: bool = True, mes_entries=None,
                 field_names=None) -> str:
    """Decompile a whole ``.eb`` to ``.ebs`` source. ``title`` becomes a leading comment line.
    ALWAYS self-verifies: the returned text reassembles (:func:`assemble_source`) to exactly
    ``data``, or this raises :class:`EbSrcError` (with the first differing offset).

    ``enrich`` (default on) appends explanatory ``#`` comments from the kit's offline semantic
    layers; ``enrich=False`` emits the bare grammar. ``mes_entries`` is a parsed ``.mes``
    (``{txid: MesEntry}``) so a dialogue window can preview its line, ``field_names`` a
    ``{field_id: friendly}`` map so a ``Field()`` warp can name its destination — both optional,
    both supplied by the CALLER (this module never touches the install)."""
    try:
        eb = EbScript.from_bytes(data, memoria=True)     # this reader knows both containers
    except (ValueError, IndexError, struct_error) as ex:
        raise EbSrcError(f"not a parseable .eb: {ex}") from ex
    lay = eb.layout
    v3 = not lay.stock
    ctx, note = _build_enrichment(data, eb, mes_entries, field_names) if enrich else (None, "")
    lines: list[str] = []
    if title:
        lines.append(f"# {_one_line(title)}")
    if ctx is not None or note:
        lines.append(f"# {_one_line(note or ctx.header_comment())}")
    lines.append(f".ebs {FORMAT_VERSION}")
    if v3:
        lines.append(_annot(f".container {lay.version} mode={lay.mode}",
                            _container_comment(lay.mode) if enrich else ""))
    elif lay.version != VERSION_STOCK:                  # a fixture's 0 or 1: carried, and said out loud
        lines.append(_annot(f".byte2 {lay.version}", lay.version_note() if enrich else ""))
    if lay.name_off is not None:
        lines.append(f".name {eb.name_block.hex()}")

    nonempty = [e for e in eb.entries if not e.empty]
    if not nonempty and not v3:
        raise EbSrcError("this .eb has no non-empty entries -- nothing to decompile")
    # the assembler's placement cursor, replayed on the ACTUAL offs: an entry (or empty slot)
    # matching the derived value emits no off=; a deviating one gets an explicit override
    pos = 0 if v3 else eb.entry_count * ENTRY_SLOT_SIZE
    for e in eb.entries:
        row = lay.slot_off(e.index) + lay.slot_size - ENTRY_SLOT_SIZE     # the stock 8 bytes of the row
        pad = u16(data, row + 6)
        ids = f" id={e.memoria_id} link={e.player_link} append={e.append_mode}" if v3 else ""
        row_note = _row_comment(lay.mode, e) if (v3 and enrich) else ""
        if e.empty:
            head = f".entry {e.index} EMPTY"
            if v3:
                want = 0 if (lay.mode and not e.included) else pos
                head += "".join(f" {k}={v}" for k, v in (("loc", e.loc), ("flags", e.flags), ("pad", pad)) if v)
            else:
                nxt = next((n for n in eb.entries[e.index + 1:] if not n.empty), None)
                want = nxt.off if nxt is not None else nonempty[-1].off
            if e.off != want:
                head += f" off={e.off}"
            lines.append(_annot(head + ids, row_note))
            continue
        head = f".entry {e.index} type={e.type} loc={e.loc} flags={e.flags}"
        if pad:
            head += f" pad={pad}"
        if e.off != pos:
            head += f" off={e.off}"
        head += ids
        pos = max(pos, e.off + e.size)
        funcs, why = _structured_funcs(data, e, ctx)
        comment = "; ".join(c for c in (ctx.entry_comment(e.index) if ctx else "", row_note) if c)
        if funcs is None:                    # the escape hatch: entry blob verbatim, reason NAMED
            blob = data[e.abs_start:e.abs_end].hex()
            note = f"kept verbatim: {why}" + (f" -- {comment}" if comment else "")
            lines.append(_annot(head.replace(f" type={e.type}", "", 1) + f" raw={blob}", note))
        else:
            lines.append(_annot(head, comment))
            lines.extend(funcs)

    # bytes covered by NO entry span (blank-template overhang code, EOF slack) -> .gap records
    covered = bytearray(len(data))
    covered[:lay.table_end] = b"\x01" * min(lay.table_end, len(data))
    for e in nonempty:
        covered[e.abs_start:e.abs_end] = b"\x01" * (e.abs_end - e.abs_start)
    i = 0
    while i < len(data):
        if covered[i]:
            i += 1
            continue
        j = i
        while j < len(data) and not covered[j]:
            j += 1
        lines.append(_annot(f".gap off={i - lay.body_base} raw={data[i:j].hex()}",
                            _GAP_NOTE if ctx else ""))
        i = j
    src = "\n".join(lines) + "\n"

    out = assemble_source(src)
    if out != data:
        n = min(len(out), len(data))
        at = next((i for i in range(n) if out[i] != data[i]), n)
        raise EbSrcError(
            f"self-verify failed: reassembly differs at byte {at} "
            f"(source {len(data)}B, reassembled {len(out)}B) -- this file has a layout the "
            f".ebs grammar cannot yet express (uncovered gap bytes or EOF slack?); please "
            f"report it (studies/eb-roundtrip/FINDINGS.md)")
    return src


# --------------------------------------------------------------------------- parser + assembler

def _int_attr(lineno: int, k: str, v: str) -> int:
    try:
        return int(v, 0)
    except ValueError as ex:
        raise EbSrcError(f"line {lineno}: attribute {k}={v!r} is not an integer") from ex


_ROW_IDS = ("id", "link", "append")         # what a version-3 row stores before the stock 8 bytes


def _check_row_ids(lineno: int, idx: int, out: dict, v3: bool) -> None:
    """A version-3 ``.entry`` line carries id= link= append=; a stock one carries none of them."""
    have = [k for k in _ROW_IDS if k in out]
    if not v3:
        if have:
            raise EbSrcError(f"line {lineno}: .entry {idx} has {have[0]}=, which only a version-3 container "
                             f"stores (declare it with '.container 3 mode=M' before the first .entry)")
        return
    missing = [k for k in _ROW_IDS if k not in out]
    if missing:
        raise EbSrcError(f"line {lineno}: .entry {idx} of a version-3 container needs "
                         f"{' '.join(k + '=' for k in missing)} (every row stores id, link and append)")
    for k in ("id", "link"):
        if not _I32[0] <= out[k] <= _I32[1]:
            raise EbSrcError(f"line {lineno}: .entry {idx}: {k}={out[k]} out of i32 range")
    if not 0 <= out["append"] <= 255:
        raise EbSrcError(f"line {lineno}: .entry {idx}: append={out['append']} out of u8 range")


def _parse_entry_attrs(lineno: int, idx: int, tokens, v3: bool = False) -> dict:
    """The key=value tail of a non-EMPTY .entry line -> {ints... , 'raw': bytes|None}."""
    out: dict = {"raw": None}
    seen: set = set()
    for t in tokens:
        if "=" not in t:
            raise EbSrcError(f"line {lineno}: malformed attribute {t!r} (want key=value)")
        k, _, v = t.partition("=")
        if k in seen:
            raise EbSrcError(f"line {lineno}: duplicate attribute {k!r}")
        seen.add(k)
        if k == "raw":
            try:
                out["raw"] = bytes.fromhex(v)
            except ValueError as ex:
                raise EbSrcError(f"line {lineno}: raw= is not valid hex") from ex
        elif k in ("type", "loc", "flags", "pad", "off") + _ROW_IDS:
            out[k] = _int_attr(lineno, k, v)
        else:
            raise EbSrcError(f"line {lineno}: unknown attribute {k!r}")
    _check_row_ids(lineno, idx, out, v3)
    if out["raw"] is not None:
        if "type" in out:
            raise EbSrcError(f"line {lineno}: a raw= entry carries no type= "
                             f"(the type byte is inside the raw blob)")
        if len(out["raw"]) < 2:
            raise EbSrcError(f"line {lineno}: raw= blob must be at least 2 bytes (type + funcCount)")
    elif "type" not in out:
        raise EbSrcError(f"line {lineno}: .entry {idx} needs type= (or raw=/EMPTY)")
    return out


def _parse(text: str):
    """Parse ``.ebs`` text -> (container, name_bytes, entries, gaps). ``container`` is
    ``(version, mode)`` -- ``(2, 0)`` for the stock layout; ``name_bytes`` is None for a version-3
    append file. ``entries`` is a dense list over slots 0..N-1 of dicts —
    ``{'empty': True, 'off': int|None}`` or
    ``{'empty': False, type/loc/flags/pad/off, 'raw': bytes|None, 'funcs': [(tag, [lines])]}`` —
    each with ``id``/``link``/``append`` (and, when EMPTY, any ``loc``/``flags``/``pad``) in a
    version-3 source."""
    text = text.lstrip(chr(0xFEFF))     # tolerate a UTF-8 BOM from Windows editors
    container = _STOCK
    seen_container = False
    name: bytes | None = None
    seen_version = False
    entries: dict[int, dict] = {}
    gaps: list[tuple[int, bytes]] = []      # (rel off, verbatim bytes) uncovered by any entry
    cur: dict | None = None                 # the open structured (non-raw) entry
    cur_func: list | None = None            # its open function's body-line list

    for lineno, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        if not line.startswith("."):
            # a cmdasm body line (instruction or L<n>: label) of the open function
            if cur_func is None:
                raise EbSrcError(f"line {lineno}: instruction outside a .func block: {line!r}")
            cur_func.append(line)
            continue
        tok = line.split()
        d = tok[0]
        if not seen_version:
            if d != ".ebs":
                raise EbSrcError(f"line {lineno}: the first directive must be '.ebs {FORMAT_VERSION}'")
            if len(tok) != 2 or tok[1] != str(FORMAT_VERSION):
                raise EbSrcError(f"line {lineno}: unsupported .ebs version {tok[1:]!r} "
                                 f"(this tool reads version {FORMAT_VERSION})")
            seen_version = True
            continue
        if d == ".ebs":
            raise EbSrcError(f"line {lineno}: duplicate .ebs directive")
        if d == ".byte2":
            # header byte [2] is the container VERSION. In the stock layout it is 2; a hand-built
            # fixture may say 0 or 1 (model.Layout.version_note). Above 2 it is another layout.
            if len(tok) != 2:
                raise EbSrcError(f"line {lineno}: .byte2 takes one integer")
            b2 = _int_attr(lineno, ".byte2", tok[1])
            if not 0 <= b2 <= VERSION_STOCK:
                raise EbSrcError(
                    f"line {lineno}: .byte2 {tok[1]}: header byte 2 is the container version, and a file in "
                    f"the stock layout says {VERSION_STOCK} (every stock binary does) or less. Memoria's "
                    f"version-3 container has a different header and 17-byte rows: declare it with "
                    f"'.container 3 mode=M'")
            if seen_container:
                raise EbSrcError(f"line {lineno}: .byte2 in a source that declares its container")
            container = (b2, 0)
        elif d == ".container":
            if seen_container:
                raise EbSrcError(f"line {lineno}: duplicate .container")
            if container != _STOCK:
                raise EbSrcError(f"line {lineno}: .container in a source that says .byte2")
            if entries or name is not None:
                raise EbSrcError(f"line {lineno}: .container must come before .name and the first .entry")
            mode = None
            if len(tok) == 3 and tok[2].startswith("mode=") and tok[2][5:]:
                mode = _int_attr(lineno, "mode", tok[2][5:])
            if mode is None:
                raise EbSrcError(f"line {lineno}: .container takes a version and mode=M "
                                 f"('.container {VERSION_MEMORIA} mode=0')")
            ver = _int_attr(lineno, ".container version", tok[1])
            if ver != VERSION_MEMORIA:
                raise EbSrcError(f"line {lineno}: .container {ver}: the only container this directive "
                                 f"declares is version {VERSION_MEMORIA} (Memoria's); the stock layout, "
                                 f"version {VERSION_STOCK}, is a source with no .container line")
            if not 0 <= mode <= 255:
                raise EbSrcError(f"line {lineno}: .container mode={mode} out of u8 range")
            container, seen_container = (ver, mode), True
        elif d == ".name":
            if name is not None:
                raise EbSrcError(f"line {lineno}: duplicate .name")
            if len(tok) != 2:
                raise EbSrcError(f"line {lineno}: .name takes one hex string")
            try:
                name = bytes.fromhex(tok[1])
            except ValueError as ex:
                raise EbSrcError(f"line {lineno}: .name is not valid hex") from ex
            if len(name) != NAME_LEN:
                raise EbSrcError(f"line {lineno}: .name must be {NAME_LEN} bytes ({NAME_LEN * 2} hex chars), "
                                 f"got {len(name)}")
            if container[1]:
                raise EbSrcError(f"line {lineno}: a version-3 append file (.container mode={container[1]}) "
                                 f"has no name block -- drop .name, or say mode=0 for a whole script")
        elif d == ".entry":
            if len(tok) < 3:
                raise EbSrcError(f"line {lineno}: .entry needs an index and EMPTY or attributes")
            idx = _int_attr(lineno, "entry index", tok[1])
            if idx < 0 or idx > MAX_SLOT:
                raise EbSrcError(f"line {lineno}: entry index {idx} out of range 0..{MAX_SLOT} "
                                 f"(the slot count is a u8, so {MAX_SLOT} is the highest index)")
            if idx in entries:
                raise EbSrcError(f"line {lineno}: duplicate .entry {idx}")
            v3 = container[0] == VERSION_MEMORIA
            if tok[2] == "EMPTY":
                # a stock EMPTY slot is all zeros but its parked off; a version-3 row still stores
                # its ids, and one that only names a base entry keeps that entry's loc/flags
                allowed = ("off", "loc", "flags", "pad") + _ROW_IDS if v3 else ("off",)
                got: dict = {}
                for t in tok[3:]:
                    k, _, v = t.partition("=")
                    if k not in allowed or not v:
                        raise EbSrcError(
                            f"line {lineno}: .entry EMPTY takes only "
                            + ("off= loc= flags= pad= id= link= append=" if v3 else "an off= override")
                            + (f" ({k}= is what a version-3 container stores: declare it with "
                               f"'.container 3 mode=M' before the first .entry)"
                               if (k in _ROW_IDS and not v3) else ""))
                    if k in got:
                        raise EbSrcError(f"line {lineno}: duplicate attribute {k!r}")
                    got[k] = _int_attr(lineno, k, v)
                _check_row_ids(lineno, idx, got, v3)
                entries[idx] = {"empty": True, "off": got.pop("off", None), **got}
                cur, cur_func = None, None
            else:
                attrs = _parse_entry_attrs(lineno, idx, tok[2:], v3)
                e = {"empty": False, "type": attrs.get("type"), "loc": attrs.get("loc", 0),
                     "flags": attrs.get("flags", 0), "pad": attrs.get("pad", 0),
                     "off": attrs.get("off"), "raw": attrs["raw"], "funcs": [],
                     **{k: attrs[k] for k in _ROW_IDS if k in attrs}}
                entries[idx] = e
                if e["raw"] is not None:
                    cur, cur_func = None, None    # a raw entry has no .func blocks
                else:
                    cur, cur_func = e, None
        elif d == ".gap":
            g_off, g_raw = None, None
            for t in tok[1:]:
                k, _, v = t.partition("=")
                if k == "off" and g_off is None and v:
                    g_off = _int_attr(lineno, "off", v)
                elif k == "raw" and g_raw is None and v:
                    try:
                        g_raw = bytes.fromhex(v)
                    except ValueError as ex:
                        raise EbSrcError(f"line {lineno}: .gap raw= is not valid hex") from ex
                else:
                    raise EbSrcError(f"line {lineno}: .gap takes exactly off= and raw=")
            if g_off is None or g_raw is None or not g_raw:
                raise EbSrcError(f"line {lineno}: .gap takes exactly off= and raw= (non-empty)")
            gaps.append((g_off, g_raw))
        elif d == ".func":
            if cur is None:
                raise EbSrcError(f"line {lineno}: .func outside a non-empty structured .entry "
                                 f"(EMPTY and raw= entries take no .func blocks)")
            if len(tok) != 2:
                raise EbSrcError(f"line {lineno}: .func takes one tag integer")
            tag = _int_attr(lineno, ".func tag", tok[1])
            if not 0 <= tag <= 0xFFFF:
                raise EbSrcError(f"line {lineno}: .func tag {tag} out of u16 range")
            cur_func = []
            cur["funcs"].append((tag, cur_func))
        else:
            raise EbSrcError(f"line {lineno}: unknown directive {d!r}")

    if not seen_version:
        raise EbSrcError("empty source (missing .ebs directive)")
    if name is None and not container[1]:
        raise EbSrcError("missing .name directive")
    if not entries:
        raise EbSrcError("no .entry directives")
    slots = max(entries) + 1
    missing = [i for i in range(slots) if i not in entries]
    if missing:
        raise EbSrcError(f"missing .entry for slot(s) {missing} (every slot 0..{slots - 1} must appear)")
    return container, name, [entries[i] for i in range(slots)], gaps


def assemble_source(text: str) -> bytes:
    """Assemble ``.ebs`` source -> the complete ``.eb`` bytes (the exact inverse of
    :func:`write_source`). Entry offs/sizes, func-table fpos, and empty-slot offs are derived
    per the census-proven layout rules; explicit ``off=`` / ``raw=`` overrides win where given."""
    (version, mode), name, entries, gaps = _parse(text)
    v3 = version == VERSION_MEMORIA

    # -- per-entry blobs --
    blobs: list[bytes | None] = []
    for idx, e in enumerate(entries):
        if e["empty"]:
            blobs.append(None)
            continue
        if e["raw"] is not None:
            blobs.append(e["raw"])
            continue
        if not 0 <= e["type"] <= 255:
            raise EbSrcError(f"entry {idx}: type {e['type']} out of u8 range")
        fc = len(e["funcs"])
        if not 1 <= fc <= 255:
            raise EbSrcError(f"entry {idx}: needs 1..255 .func blocks, has {fc}")
        funcs = []
        for tag, body_lines in e["funcs"]:
            body = b""
            if body_lines:
                try:
                    body = cmdasm.assemble_block("\n".join(body_lines))
                except _BODY_ERRORS as ex:
                    raise EbSrcError(f"entry {idx} tag {tag}: {ex}") from ex
            funcs.append((tag, body))
        try:
            blobs.append(pack_entry(e["type"], funcs))      # the one serializer -- its u16-fpos guard included
        except ValueError as ex:
            raise EbSrcError(f"entry {idx}: {ex}") from ex

    if all(b is None for b in blobs) and not v3:
        raise EbSrcError("a .eb needs at least one non-empty entry (the empty-slot off rule "
                         "is undefined with none)")

    # -- the container: where the count, the name block and the table sit, and what an entry's off
    #    counts from (model.Layout, derived here from the source instead of from bytes) --
    slots = len(blobs)
    if not v3:
        count_at, name_at, table_off, slot_size = 3, NAME_LO, ENTRY_TABLE_OFF, ENTRY_SLOT_SIZE
        body_base, table_span = ENTRY_TABLE_OFF, slots * ENTRY_SLOT_SIZE     # offs count from the table START
    else:
        count_at, name_at = 4, (5 if mode == 0 else None)
        table_off, slot_size = (5 + NAME_BLOCK_LEN if mode == 0 else 5), MEMORIA_SLOT_SIZE
        body_base, table_span = table_off + slots * MEMORIA_SLOT_SIZE, 0     # ... from the table END

    # -- placement: derived cursor in slot order; an explicit off= wins and the cursor tracks
    #    the furthest end, so out-of-order physical layouts (append_entry) are representable --
    offs: list[int | None] = [None] * slots
    empty_offs: list[int | None] = [None] * slots
    pos = table_span                                      # rel to body_base
    for i, b in enumerate(blobs):
        if b is None:
            if v3:      # Hades Workshop's writer: the running cursor, or 0 for a row an append file leaves out
                explicit = entries[i]["off"]
                derived = 0 if (mode and not entries[i]["append"] & APPEND_INCLUDE) else pos
                empty_offs[i] = explicit if explicit is not None else derived
                if not 0 <= empty_offs[i] <= 0xFFFF:
                    raise EbSrcError(f"entry {i}: empty-slot off {empty_offs[i]} out of u16 range")
            continue
        off = entries[i]["off"]
        offs[i] = off if off is not None else pos
        if not 0 <= offs[i] <= 0xFFFF:
            raise EbSrcError(f"entry {i}: off {offs[i]} out of the u16 offset space")
        if offs[i] < table_span:
            raise EbSrcError(f"entry {i}: off {offs[i]} overlaps the entry table")
        pos = max(pos, offs[i] + len(b))
    if not v3:          # the stock rule looks AHEAD: an empty slot parks at the next body, a trailing one at the last
        nonempty = [i for i, b in enumerate(blobs) if b is not None]
        last_off = offs[nonempty[-1]]
        for i in range(slots):
            if offs[i] is not None:
                continue
            explicit = entries[i]["off"]
            if explicit is not None:
                empty_offs[i] = explicit
            else:
                nxt = next((offs[j] for j in range(i + 1, slots) if offs[j] is not None), None)
                empty_offs[i] = nxt if nxt is not None else last_off
            if not 0 <= empty_offs[i] <= 0xFFFF:
                raise EbSrcError(f"entry {i}: empty-slot off {empty_offs[i]} out of u16 range")

    # -- header + name + table + bodies (placed at their offs; derived layouts are contiguous) --
    # A .gap pins an ABSOLUTE position. If a body's length changed, the re-derived layout can
    # slide an entry under the pin -- writing the gap last would then OVERWRITE relocated
    # bytecode (silently, since the file length may not even change). Refuse instead: this
    # layout cannot be re-derived around its pins.
    spans = [(i, offs[i], offs[i] + len(b)) for i, b in enumerate(blobs) if b is not None]
    for g_off, g_raw in gaps:
        if g_off < table_span:
            raise EbSrcError(f".gap off={g_off} overlaps the entry table")
        g_end = g_off + len(g_raw)
        clash = next((i for i, lo, hi in spans if g_off < hi and lo < g_end), None)
        if clash is not None:
            raise EbSrcError(
                f".gap off={g_off} ({len(g_raw)}B) overlaps entry {clash}'s body after relayout "
                f"-- a .gap pins an absolute position, so a layout whose entry lengths changed "
                f"cannot re-derive around it. Keep the edit length-preserving (eb-asm --against), "
                f"or deliberately remove the .gap/off= records and re-derive the layout")
        pos = max(pos, g_end)
    total = body_base + max(pos, table_span)
    out = bytearray(total)
    out[0:2] = b"EV"
    out[2] = version
    if v3:
        out[3] = mode
    out[count_at] = slots
    if name_at is not None:
        out[name_at:name_at + NAME_LEN] = name
    for i, b in enumerate(blobs):
        e = entries[i]
        off = offs[i] if b is not None else empty_offs[i]
        sz = len(b) if b is not None else 0
        loc = e.get("loc", 0) or 0
        flags = e.get("flags", 0) or 0
        pad = e.get("pad", 0) or 0
        for v, nm in ((sz, "size"), (loc, "loc"), (flags, "flags"), (pad, "pad")):
            hi = 0xFFFF if nm in ("size", "pad") else 0xFF
            if not 0 <= v <= hi:
                raise EbSrcError(f"entry {i}: {nm} {v} out of range")
        base = table_off + i * slot_size
        if v3:                                            # the 9 bytes a version-3 row adds, then the stock 8
            out[base:base + 4] = e["id"].to_bytes(4, "little", signed=True)
            out[base + 4:base + 8] = e["link"].to_bytes(4, "little", signed=True)
            out[base + 8] = e["append"]
            base += MEMORIA_SLOT_SIZE - ENTRY_SLOT_SIZE
        out[base:base + 2] = off.to_bytes(2, "little")
        out[base + 2:base + 4] = sz.to_bytes(2, "little")
        out[base + 4] = loc
        out[base + 5] = flags
        out[base + 6:base + 8] = pad.to_bytes(2, "little")
        if b is not None:
            out[body_base + off: body_base + off + len(b)] = b
    for g_off, g_raw in gaps:
        out[body_base + g_off: body_base + g_off + len(g_raw)] = g_raw
    return bytes(out)


# ------------------------------------------------------------ edit-through-source (Rung 6)
#
# :func:`assemble_source` rebuilds the WHOLE file from source. :func:`assemble_against` instead
# SPLICES only the functions whose source differs into the donor's own bytes: every untouched byte
# stays verbatim, so an edit to one function cannot perturb any other region even in principle, and
# the donor→output diff is the edited body plus the entry/func table fixups that body's length
# change forces. Belt-and-braces for hand edits, and the review artifact `[[logic_edit]]`-class
# changes have lacked.

_STRUCTURAL_TAIL = ("-- --against splices FUNCTION BODIES into the donor's own bytes and can change "
                    "nothing else. Assemble the whole file instead (drop --against).")


def _entry_kind(e: dict) -> str:
    """How one parsed ``.entry`` carries its content: as a slot with no body, as a verbatim blob, or
    as ``.func`` blocks. Only the third is spliceable."""
    if e["empty"]:
        return "EMPTY"
    return "raw=" if e["raw"] is not None else "structured"


def _require_same_envelope(src, donor) -> None:
    """Refuse unless the edited source describes EXACTLY the donor's envelope: same slot count, same
    per-slot shape and metadata, same func tags in the same order, byte-identical ``raw=``/``.gap``
    carriers, same ``.name`` and container. Anything else is a STRUCTURAL edit, which by definition
    moves bytes the splice path promises not to touch — and which the full assembler handles fine.

    ``off`` is compared as the writer EMITS it (``None`` = derived): an off= override is the writer's
    record that this file deviates from the derived layout, so source and donor must agree on both
    the presence and the value, or the two sides are describing different layouts."""
    s_c, s_name, s_entries, s_gaps = src
    d_c, d_name, d_entries, d_gaps = donor
    if s_c != d_c:
        raise EbSrcError(f"the container is version {s_c[0]} mode {s_c[1]} here and version {d_c[0]} mode "
                         f"{d_c[1]} in the donor {_STRUCTURAL_TAIL}")
    if s_name != d_name:
        raise EbSrcError(f".name differs from the donor's (the 124-byte name block is a verbatim "
                         f"carrier) {_STRUCTURAL_TAIL}")
    if len(s_entries) != len(d_entries):
        raise EbSrcError(f"slot count is {len(s_entries)} here and {len(d_entries)} in the donor "
                         f"{_STRUCTURAL_TAIL}")
    for i, (s, d) in enumerate(zip(s_entries, d_entries)):
        sk, dk = _entry_kind(s), _entry_kind(d)
        if sk != dk:
            raise EbSrcError(f".entry {i} is {sk} here and {dk} in the donor {_STRUCTURAL_TAIL}")
        if s["off"] != d["off"]:
            raise EbSrcError(f".entry {i}: off={s['off']} here, off={d['off']} in the donor (the "
                             f"writer emits off= exactly where a file deviates from the derived "
                             f"layout) {_STRUCTURAL_TAIL}")
        if s["empty"]:
            continue
        for k in ("type", "loc", "flags", "pad"):
            if s[k] != d[k]:
                raise EbSrcError(f".entry {i}: {k}={s[k]} here, {k}={d[k]} in the donor "
                                 f"{_STRUCTURAL_TAIL}")
        if d["raw"] is not None:
            if s["raw"] != d["raw"]:
                raise EbSrcError(f".entry {i}: the raw= blob differs from the donor's ({len(s['raw'])}B "
                                 f"vs {len(d['raw'])}B) -- a raw= entry is a VERBATIM carrier for a "
                                 f"func table this grammar cannot express structurally, so editing "
                                 f"its bytes is a structural change {_STRUCTURAL_TAIL}")
            continue
        s_tags = [t for t, _ in s["funcs"]]
        d_tags = [t for t, _ in d["funcs"]]
        if s_tags != d_tags:
            raise EbSrcError(f".entry {i}: .func tags {s_tags} here, {d_tags} in the donor (adding, "
                             f"removing, reordering or re-tagging a function is structural) "
                             f"{_STRUCTURAL_TAIL}")
    if [g for g, _ in s_gaps] != [g for g, _ in d_gaps]:
        raise EbSrcError(f".gap records are at offsets {[g for g, _ in s_gaps]} here and "
                         f"{[g for g, _ in d_gaps]} in the donor {_STRUCTURAL_TAIL}")
    for (g_off, s_raw), (_, d_raw) in zip(s_gaps, d_gaps):
        if s_raw != d_raw:
            raise EbSrcError(f".gap off={g_off}: the raw= bytes differ from the donor's ({len(s_raw)}B "
                             f"vs {len(d_raw)}B) -- a gap is a VERBATIM carrier of live code the "
                             f"engine reaches by func fpos {_STRUCTURAL_TAIL}")


def _repark_empty_slots(data: bytes, entries) -> bytes:
    """Re-derive the parked ``off`` of every EMPTY slot whose source leaves it DERIVED (no off=).

    :func:`ff9mapkit.eb.edit.replace_function_body` relocates only slots with a body — an empty slot
    has none — so after a length-changing splice a DERIVED parked off is stale, while the full
    assembler would have moved it. Left alone, the two paths disagree on bytes no edit intended.
    Census rule (proven 38325/38325, mirrored from :func:`write_source`): an empty slot parks at the
    NEXT non-empty entry's off, and a trailing empty at the LAST non-empty SLOT's off. A slot the
    source pins with off= is left exactly as written."""
    b = bytearray(data)
    n = b[3]
    offs = [u16(b, ENTRY_TABLE_OFF + i * ENTRY_SLOT_SIZE) for i in range(n)]
    sizes = [u16(b, ENTRY_TABLE_OFF + i * ENTRY_SLOT_SIZE + 2) for i in range(n)]
    nonempty = [i for i in range(n) if sizes[i]]
    last_off = offs[nonempty[-1]]
    for i in range(n):
        if sizes[i] or entries[i]["off"] is not None:
            continue
        nxt = next((offs[j] for j in range(i + 1, n) if sizes[j]), None)
        set_u16(b, ENTRY_TABLE_OFF + i * ENTRY_SLOT_SIZE, nxt if nxt is not None else last_off)
    return bytes(b)


def _require_no_new_lint_errors(donor: bytes, out: bytes) -> None:
    """The spliced file must not lint WORSE than the donor did. Absolute cleanliness would be the
    wrong bar: a kit-built donor whose func table lies (the ``raw=`` lineage) already carries lint
    errors, and refusing a faithful splice of it would punish the edit for the donor's shape. Every
    shipping field lints at 0 errors, so for a stock donor this IS 'the result lints clean'."""
    from .. import eblint
    before = len(eblint.errors(eblint.lint_eb(donor)))
    after = eblint.errors(eblint.lint_eb(out))
    if len(after) > before:
        raise EbSrcError(f"the spliced .eb does not lint clean: {len(after)} structural error(s) "
                         f"(the donor had {before}). First: {after[0]}")


def count_functions(text: str) -> int:
    """How many SPLICEABLE function bodies a ``.ebs`` source declares — what ``--against``'s
    'N spliced, M untouched' counts against. ``raw=`` entries carry their functions verbatim inside
    the blob and are never spliced, so they contribute none."""
    return sum(len(e["funcs"]) for e in _parse(text)[2] if not e["empty"] and e["raw"] is None)


def assemble_against(text: str, donor: bytes) -> "tuple[bytes, list[str]]":
    """Assemble ``.ebs`` source BY SPLICING into ``donor``'s original bytes; returns
    ``(eb_bytes, report)`` where ``report`` names each spliced function
    (``"entry 15 tag 2: 23B -> 27B"``, in slot/func order).

    Only functions whose assembled body DIFFERS from the donor's are touched, one
    :func:`ff9mapkit.eb.edit.replace_function_body` each (the length-changing splice that fixes the
    sibling ``fpos`` table and the entry table, in-game proven across the logic_edit/logic_add
    stack). Every other byte — header, name block, gaps, raw entries, untouched bodies — is the
    donor's own, so no edit can perturb a region it did not name.

    Three self-verifies, all raising :class:`EbSrcError`:

      1. the source's ENVELOPE must match the donor's exactly (:func:`_require_same_envelope`);
      2. the result must not lint worse than the donor (:func:`_require_no_new_lint_errors`);
      3. the SPLICE and the full :func:`assemble_source` of the same text must AGREE byte for byte.

    (3) is the keystone: two independent paths, one answer. They can only diverge when the donor's
    layout is NON-DERIVED (explicit ``off=`` entries, ``.gap`` records) *and* the edit changes a
    body's LENGTH — because such a record pins a position the splice just moved. That combination
    refuses here rather than minting a file only one path believes in; assemble the whole file
    instead, which relayouts it canonically. With no edits at all the result is the donor byte for
    byte, and (3) then also proves :func:`assemble_source` reproduces the donor."""
    donor = bytes(donor)
    try:
        lay = read_layout(donor)
    except ValueError:
        lay = None                                          # not an .eb at all: write_source says so below
    if lay is not None and not lay.stock:
        # the splice is edit.replace_function_body, which indexes the STOCK entry table by hand
        raise EbSrcError(f"the --against donor is in {lay.describe()}. --against splices with the "
                         f"stock-layout editor and cannot touch it; assemble the whole file instead "
                         f"(drop --against)")
    try:
        donor_src = write_source(donor, enrich=False)      # self-verifying
    except EbSrcError as ex:
        raise EbSrcError(f"the --against donor does not round-trip through .ebs source ({ex}) -- a "
                         f"splice can only be verified against a donor this grammar covers") from ex
    parsed = _parse(text)
    _require_same_envelope(parsed, _parse(donor_src))
    entries = parsed[2]

    out, report = donor, []
    eb = EbScript.from_bytes(out)     # the ACCUMULATED view: re-derived after each splice, because
    for idx, e in enumerate(entries):  # a length change shifts every func and entry that follows it
        if e["empty"] or e["raw"] is not None:
            continue
        for fi, (tag, body_lines) in enumerate(e["funcs"]):
            body = b""
            if body_lines:
                try:
                    body = cmdasm.assemble_block("\n".join(body_lines))
                except _BODY_ERRORS as ex:
                    raise EbSrcError(f"entry {idx} tag {tag}: {ex}") from ex
            f = eb.entries[idx].funcs[fi]
            old = out[f.abs_start:f.abs_end]
            if old == body:
                continue
            try:                                            # by INDEX: a tag can repeat in an entry
                out = edit.replace_function_body(out, idx, tag, body, func_index=fi)
            except ValueError as ex:
                raise EbSrcError(f"entry {idx} tag {tag}: could not splice the new body ({ex})") from ex
            eb = EbScript.from_bytes(out)
            report.append(f"entry {idx} tag {tag}: {len(old)}B -> {len(body)}B")

    out = _repark_empty_slots(out, entries)
    if report:                                              # nothing spliced -> out IS the donor
        _require_no_new_lint_errors(donor, out)
    try:
        full = assemble_source(text)
    except EbSrcError as ex:
        # the one honest shape this happens on: the donor pins absolute positions (off=/.gap)
        # and a length-changing edit moved them -- the full assembler now REFUSES that layout
        # (the gap-overlap guard) instead of silently relayouting over it, so neither path will
        # mint these bytes.
        raise EbSrcError(
            f"the full-reassembly self-verify refused this source: {ex}") from ex
    if full != out:
        n = min(len(full), len(out))
        at = next((i for i in range(n) if full[i] != out[i]), n)
        raise EbSrcError(
            f"self-verify failed: the SPLICE and the full reassembly of this source disagree at "
            f"byte {at} (spliced {len(out)}B, reassembled {len(full)}B). With the gap-overlap "
            f"guard in place the two paths should never silently diverge -- please report this "
            f"file (studies/eb-roundtrip/FINDINGS.md).")
    return out, report
