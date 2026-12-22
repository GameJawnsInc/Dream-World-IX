"""Verbatim-`.eb` fork -- ship a real field's WHOLE event script instead of re-synthesizing it.

The faithful realization of "entry-0 carry" (docs/FORK_FIDELITY.md): a story field's entry-0 ``Main_Init``
arms its objects/regions and gates the cast by ScenarioCounter, and the gated doors read MAP vars it sets --
so the only way those references resolve is to keep the donor's WHOLE entry layout. This mode does exactly
that: the build ships the donor's `.eb` verbatim (entry-0 + every object + every gateway, slots intact) and
only **remaps the warp destinations** (``Field()`` and ``ChangeDisc``); the field then runs its real logic.
Proven in-game on Dali Inn (the gated door opens, the cast gates by story beat).

The declarative content blocks ([[npc]]/[[gateway]]/...) are NOT used in this mode -- the `.eb` is whole, so
there is nothing to synthesize. Pair with a `[startup]` block to boot a chosen beat. LIMITS (vs a perfect
clone): the donor `.mes` text is a separate carry (TXIDs may not resolve until then), and a fork reached by
debug-menu warp has no entrance fade to mask first-frame model streaming.

PER-LANGUAGE bytecode. A field's event script is NOT language-identical: only 238 of 818 stock fields match
across the 7 languages once the name block is masked -- dialogue-window operands, text-pacing waits and voice
sound ids differ, and 94 fields differ in LENGTH (studies/eb-roundtrip/FINDINGS.md). So ``bin`` holds the
``us`` donor and import captures every other language's own donor beside it as ``<bin stem>.<lang><ext>``
(``X.verbatim_eb.bin`` -> ``X.verbatim_eb.jp.bin``; :func:`lang_bin_rel`). The build ships each language its
own donor, each Field()-remapped the same way; a language with no captured donor falls back to ``us`` and the
build says so. The siblings are found by name, so an older fork's toml needs no edit -- re-import it (or
``fetch-assets --force`` for a campaign) to capture them.
"""
from __future__ import annotations

import json
import struct

from ..config import LANGS
from ..eb import EbScript

FIELD_OP = 0x2B           # Field(dest) -- the warp; dest is a 2-byte literal at instruction offset +2
# ChangeDisc(packed) is a warp too: the same 2-byte literal at +2 packs the destination field into its low 14
# bits and the disc into the top 2 (DoEventCode.cs DISCCHANGE: map_id = v & 16383, disc = v >> 14 & 3; the
# engine sets FieldMapNo = map_id and the field loop changes field). Stock: 70 -> 800, 1800 -> 1812, 2750 -> 3052.
CHANGE_DISC_OP = 0xAC
DISC_FIELD_MASK = 0x3FFF  # a ChangeDisc destination's bits -- a field id above 16383 cannot be one
WARP_OPS = (FIELD_OP, CHANGE_DISC_OP)
BASE_LANG = "us"          # the language ``[verbatim_eb] bin`` holds; every other language is a sibling of it


def warp_dest(ins) -> int | None:
    """The destination field of a literal warp instruction -- ``Field(N)`` -> N, ``ChangeDisc(v)`` -> its
    14-bit field -- else ``None`` (any other op, or a computed/expression operand)."""
    if ins.op not in WARP_OPS:
        return None
    v = ins.imm(0)
    if v is None:
        return None
    return int(v) & DISC_FIELD_MASK if ins.op == CHANGE_DISC_OP else int(v)


def warp_dests(eb_bytes, ops=WARP_OPS) -> list:
    """The sorted distinct literal destinations of the script's warps whose opcode is in ``ops`` (default both
    ``Field()`` and ``ChangeDisc``; pass ``(CHANGE_DISC_OP,)`` / ``(FIELD_OP,)`` for one kind)."""
    eb = EbScript.from_bytes(bytes(eb_bytes))
    return sorted({d for e in eb.entries if not e.empty for f in e.funcs for i in eb.instrs(f)
                   if i.op in ops and (d := warp_dest(i)) is not None})


def unencodable_disc_targets(eb_bytes, retarget: dict) -> list:
    """``[(dest, fork_id)]`` for each ChangeDisc destination ``retarget`` maps above 16383 -- the ones
    :func:`remap_fields` refuses, because the engine reads only 14 bits of a disc change's field. ``validate``
    reports the same pairs, so lint and the Workspace Check refuse the table before a build does."""
    return [(d, int(retarget[d])) for d in warp_dests(eb_bytes, (CHANGE_DISC_OP,))
            if d in retarget and not 0 <= int(retarget[d]) <= DISC_FIELD_MASK]


def remap_fields(eb_bytes: bytes, retarget: dict, *, change_disc: bool = True) -> bytes:
    """Patch every warp literal whose destination is in ``retarget`` (real destination -> fork id): each
    ``Field(id)`` and, with ``change_disc`` (the default), each ``ChangeDisc`` -- its 14-bit field is swapped
    and its disc bits are kept. Ids NOT in the map are left as live seams (the door warps back into the real
    game). Empty ``retarget`` -> unchanged. Raises ValueError when a ChangeDisc's destination maps to a fork id
    above 16383: the engine reads only 14 bits, so the disc change would land on a different field."""
    if not retarget:
        return eb_bytes
    eb = EbScript.from_bytes(eb_bytes)
    buf = bytearray(eb_bytes)
    for e in eb.entries:
        if e.empty:
            continue
        for f in e.funcs:
            for i in eb.instrs(f):
                if i.op == FIELD_OP and i.imm(0) in retarget:
                    struct.pack_into("<H", buf, i.off + 2, int(retarget[i.imm(0)]) & 0xFFFF)
                elif change_disc and i.op == CHANGE_DISC_OP and warp_dest(i) in retarget:
                    dest, new = warp_dest(i), int(retarget[warp_dest(i)])
                    if not 0 <= new <= DISC_FIELD_MASK:
                        raise ValueError(
                            f"ChangeDisc({dest}) cannot be retargeted to field {new}: a disc change packs its "
                            f"destination into 14 bits (max {DISC_FIELD_MASK}), so the game would land on field "
                            f"{new & DISC_FIELD_MASK}. Give that fork an id of {DISC_FIELD_MASK} or below "
                            f"(e.g. the 4000-9899 band).")
                    struct.pack_into("<H", buf, i.off + 2, (int(i.imm(0)) & ~DISC_FIELD_MASK & 0xFFFF) | new)
    return bytes(buf)


def render_retarget(dests, id_remap=None):
    """The ``[verbatim_eb] retarget`` portion for a verbatim fork's ``Field()`` exits, plus the count of
    exits actually retargeted.

    ``dests`` = the field's distinct warp destinations (real ids, ``Field()`` and ``ChangeDisc`` alike --
    :func:`warp_dest`). With ``id_remap`` (a
    ``{real_id: fork_id}`` map from import-chain) this emits a LIVE ``retarget = {...}`` table for the
    in-chain destinations and a comment listing the rest (left as live seams back into the real game) --
    so a forked CHAIN's doors warp into its OWN member forks. Without ``id_remap`` (single-field
    ``import --verbatim``) it emits a commented-out ONE-LINE template the author edits by hand, with the exits
    listed above it. One line, because uncommenting is the instruction: the old multi-line ``{ ... }`` template
    was not TOML once uncommented (an inline table must stay on one line), and every exit it listed sat at
    ``= 0``, a warp to field 0 (the build now refuses 0). Returns ``(toml_text, n_retargeted)``."""
    dests = list(dests)
    if id_remap:
        inchain = [(d, int(id_remap[d])) for d in dests if d in id_remap]
        if inchain:
            seams = [d for d in dests if d not in id_remap]
            tbl = "retarget = { " + ", ".join(f"{a} = {b}" for a, b in inchain) + " }\n"
            note = ("# (the rest are live seams back into the real game -- not in this chain: "
                    + ", ".join(map(str, seams)) + ")\n") if seams else ""
            return tbl + note, len(inchain)
    if not dests:
        return "# (this field has no Field() exits)\n", 0
    return (f"# (this field's exits: {', '.join(map(str, dests))})\n"
            f"# retarget = {{ {dests[0]} = 0 }}\n"), 0


def lang_bin_rel(bin_rel: str, lang: str) -> str:
    """Where ``lang``'s own donor `.eb` sits beside the ``us`` ``bin``: the language goes before the extension
    (``X.verbatim_eb.bin`` -> ``X.verbatim_eb.jp.bin``; no extension -> ``X.jp``). ``us`` is ``bin`` itself."""
    if lang == BASE_LANG:
        return bin_rel
    cut = max(bin_rel.rfind("/"), bin_rel.rfind("\\")) + 1
    head, base = bin_rel[:cut], bin_rel[cut:]
    stem, dot, ext = base.rpartition(".")
    return head + (f"{stem}.{lang}.{ext}" if dot and stem else f"{base}.{lang}")


def has_lang_donor(project, lang: str) -> bool:
    """Does this verbatim fork carry ``lang``'s OWN donor `.eb`? ``us`` always does (it is ``bin``); any other
    language only when import captured its sibling (:func:`lang_bin_rel`). ``False`` for a non-verbatim
    project."""
    spec = project.raw.get("verbatim_eb")
    if not spec or not spec.get("bin"):
        return False
    return lang == BASE_LANG or project.path(lang_bin_rel(spec["bin"], lang)).is_file()


def verbatim_eb(project, lang: str = BASE_LANG):
    """The verbatim `.eb` to ship for ``project`` in ``lang`` (from its ``[verbatim_eb]`` block, ``bin`` +
    optional ``retarget``), Field-remapped -- or ``None`` if the project isn't a verbatim fork (the build then
    synthesizes from the field.toml as usual). The bytecode is per-language (see the module docstring): this
    reads ``lang``'s own captured donor, or the ``us`` ``bin`` when that language has none
    (:func:`has_lang_donor` tells the two apart; the build warns on the fallback). The retarget is applied to
    whichever file is read -- :func:`remap_fields` self-locates, so it is right for every language's layout."""
    spec = project.raw.get("verbatim_eb")
    if not spec or not spec.get("bin"):
        return None
    retarget = {int(k): int(v) for k, v in (spec.get("retarget") or {}).items()}
    rel = lang_bin_rel(spec["bin"], lang) if has_lang_donor(project, lang) else spec["bin"]
    return remap_fields(project.path(rel).read_bytes(), retarget)


def lang_txid_maps(project) -> dict:
    """``{lang: {us txid: that language's txid}}`` for a fork that ships each language its own script
    (:func:`dialogue.lang_txid_map`). A language with no script of its own runs the ``us`` one, so its numbers are
    the us ones and it is left out."""
    from ..dialogue import lang_txid_map
    us = verbatim_eb(project)
    if us is None:
        return {}
    return {lang: lang_txid_map(us, verbatim_eb(project, lang))
            for lang in LANGS if lang != BASE_LANG and has_lang_donor(project, lang)}


def verbatim_mes(project, lang: str):
    """The donor field's WHOLE `.mes` text body to ship for ``lang`` (from the ``[verbatim_eb] text`` JSON
    sidecar, ``{lang: body}``) -- the verbatim `.eb`'s index-txids resolve straight into it. Falls back to the
    ``us`` body for a language the dialogue reader couldn't distinguish. ``None`` if the fork carries no text."""
    spec = project.raw.get("verbatim_eb") or {}
    tf = spec.get("text")
    if not tf:
        return None
    data = json.loads(project.path(tf).read_text(encoding="utf-8"))
    return data.get(lang) or data.get("us")
