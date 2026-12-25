"""Mod-folder STACK analysis -- the text-block SHADOW guard.

A field loads its dialogue by **mesID** (``text_block``), keyed into ONE FLAT GLOBAL NUMERIC NAMESPACE
shared by every real FF9 field, every stacked mod folder, AND the base-game archive. Two distinct
collisions follow, and this module guards both.

**How the engine really resolves it (source-verified, and NOT "first folder wins"):**
``FF9TextTool.ImportStrtWithCumulativeModFiles`` iterates ``AssetManager.LoadStringMultiple(path).Reverse()``
and calls ``ExtractSentense`` on EVERY file into ONE shared dict; ``LoadStringMultiple`` walks
``FolderHighToLow`` and then unconditionally appends the BASE GAME asset via ``Resources.Load``. After the
``.Reverse()`` the base game is applied FIRST and the highest-priority folder LAST, and ``ExtractSentense``
writes ``table[id++]``. So it is a **per-txid CUMULATIVE MERGE, last writer wins**, not a whole-file pick.

1. **CROSS-FOLDER shadow** -- when several stacked folders (per-worktree ``FF9CustomMap-*`` test slots) all
   define the same block, the *lower*-priority folder's lines lose. (This bit an ``[[on_entry]]`` playtest: a
   probe in ``FF9CustomMap-sf`` showed ``FF9CustomMap``'s stale "Rally-ho!" instead of its authored line.)
2. **VANILLA squat** -- because the base game is always in the merge, a custom field's ``.mes`` on a REAL
   block overwrites *the shipping game's dialogue* for that location, in a single folder, with no stacking
   required. The overwrite is PARTIAL (a short custom file replaces only the leading txids and leaves the
   vanilla tail intact), which is exactly why it goes unnoticed. The kit default **1073 is not a free id --
   it is ``MES_MAGE2``, Black Mage Village** (real fields 3050-3059); ``8`` is Ice Cavern, ``22`` Lindblum
   Castle. Guarding (1) by "pick another real block" is what CAUSES (2), so the two checks must ship together.

The cure for BOTH is a mesID that belongs to nobody: a CUSTOM block registered via a DictionaryPatch
``MessageFile <id> <name>`` line (``DataPatchers`` parses it as a plain ``Int32``, no range check, no engine
rebuild), which satisfies the ``FieldScene`` gate ``!FF9DBAll.MesDB.ContainsKey(mesID)``. That is what
:func:`suggest_text_blocks` proposes and what ``register_text_block`` emits.

A **verbatim/native fork is exempt from (2) by construction** -- it re-ships its donor's own byte-identical
text on the donor's own block, so the "overwrite" is a no-op. Pass ``verbatim=True``. Remapping such a fork
off its donor block would be actively HARMFUL: voice-acting clips resolve off the same mesID
(``VoicePlayer``) and ``UniversalTextId``'s dual-language remap is keyed by a table of real mesIDs.

(2) also needs a ``.mes`` to be WRITTEN. A field whose build ships no ``field/<block>.mes`` -- an
``import --editable`` fork without ``--carry-text``, or any field with no dialogue -- still names the block in
its FieldScene line, but it only READS that location's text; nothing lands in the merge. The single-field
deploy therefore passes ``writes_mes`` from the files it actually copies, never from the textid alone.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from . import stamp
from ._fieldtext import EVENT_ID_TO_MES
from .config import LANGS, ModLayout


# Where the CUSTOM text blocks start that this module proposes. A room that names none is filed under its own id
# (``build.default_text_block``), and in a journey every room is (``campaign._own_text_blocks``), so a block picked by
# hand belongs where no released room has its id: in the scratch band. (``examples/stolen-ember`` picked 30100-30102 by
# hand.) The ``MessageFile`` directive is a bare ``Int32.TryParse``, but the engine USES the number as Int16, so nothing
# above 32767 shows any dialogue.
SCRATCH_TEXT_BLOCK_BASE = 30000


def _vanilla_index() -> dict:
    """``block -> tuple(real field ids)`` -- the reverse of :data:`EVENT_ID_TO_MES`. Every key is a REAL
    shipping FF9 text block by construction (the table is generated from the engine's own ``eventIDToMESID``),
    so no id-range heuristic is needed -- and none would be correct: the table also holds the real overworld
    dispatchers 9000-9012 (block 68), which a ``field_id < 4000`` filter would wrongly exclude."""
    out: dict = {}
    for fid, blk in EVENT_ID_TO_MES.items():
        out.setdefault(int(blk), []).append(int(fid))
    return {b: tuple(sorted(f)) for b, f in out.items()}


_VANILLA: dict = _vanilla_index()


def vanilla_fields_on(text_block: int) -> tuple:
    """The REAL FF9 field ids whose dialogue lives in ``text_block`` (``()`` when the block is not a shipping
    one). A custom field deploying on a non-empty block overwrites that location's text -- see the VANILLA
    squat note in the module docstring."""
    return _VANILLA.get(int(text_block), ())


def describe_vanilla(text_block: int) -> str:
    """A compact human label for the real fields a block owns -- ``"10 real fields 3050-3059"``. Deliberately
    id-based, NOT name-based: ``reference/field-manifest.tsv`` lives at the repo root and is not shipped as
    package data, so an installed user has no name lookup, whereas the id table always ships."""
    ids = vanilla_fields_on(text_block)
    if not ids:
        return ""
    if len(ids) == 1:
        return "1 real field {}".format(ids[0])
    # only render a dash SPAN when the ids are actually contiguous -- a few real blocks own gapped id sets,
    # and "600-620" for 21 fields that skip several would overstate the reach of the message.
    contiguous = len(ids) == ids[-1] - ids[0] + 1
    where = f"{ids[0]}-{ids[-1]}" if contiguous else f"incl. {ids[0]}, {ids[-1]}"
    return f"{len(ids)} real fields {where}"


def suggest_text_blocks(taken=(), n: int = 3, base: int = SCRATCH_TEXT_BLOCK_BASE) -> list:
    """``n`` CUSTOM mesIDs that belong to nobody: not owned by a real FF9 field and not defined by any folder
    in ``taken``. These REQUIRE ``register_text_block = true`` (a DictionaryPatch ``MessageFile`` line) --
    without it ``DataPatchers`` fails the ``MesDB.ContainsKey`` gate and SKIPS the whole FieldScene (black
    screen), which is a strictly worse failure than the wrong text this guard is about.

    This deliberately does NOT propose "a real block no higher folder defines" (the guard's original advice).
    That advice is what put custom text on Ice Cavern and Lindblum Castle: every real block is owned by a real
    location, so re-pointing at one only MOVES the corruption."""
    busy = {int(b) for b in taken}
    out: list = []
    cur = int(base)
    while len(out) < max(0, int(n)):
        if cur not in busy and cur not in _VANILLA:
            out.append(cur)
        cur += 1
    return out


@dataclass
class ShadowReport:
    """The result of :func:`check_text_block_shadow`, covering BOTH collisions in the module docstring.

    ``shadowed_by`` is the first higher-priority folder that also defines ``text_block`` (``None`` => no
    cross-folder shadow). ``vanilla_fields`` is the real FF9 fields the block belongs to, non-empty only when
    this deploy would OVERWRITE their shipping dialogue -- it is left empty for a ``verbatim`` fork, which
    re-ships the donor's own text and is therefore harmless, and for a deploy that writes no ``.mes`` for the
    block at all (it only reads the location's text). ``suggestions`` are free CUSTOM mesIDs (they
    require ``register_text_block = true``). ``order`` is the parsed ``FolderNames`` stack."""
    target_folder: str
    text_block: int
    lang: str
    shadowed_by: str | None
    suggestions: list
    order: list
    vanilla_fields: tuple = ()

    @property
    def squats_vanilla(self) -> bool:
        """Would this deploy overwrite a REAL FF9 location's dialogue? (The base game is always in the
        cumulative merge, so this needs no stacked folder at all.)"""
        return bool(self.vanilla_fields)

    @property
    def ok(self) -> bool:
        """Clear on BOTH axes. NOTE this is deliberately stricter than the pre-fix guard, which considered a
        block "clear" while it was silently overwriting Black Mage Village."""
        return self.shadowed_by is None and not self.vanilla_fields


def parse_folder_names(memoria_ini_text: str) -> list:
    """The ordered mod-folder priority list from a ``Memoria.ini``'s ``FolderNames = "A", "B", ...`` line
    (highest priority first). ``[]`` if the key is absent. Skips comment lines (``;``). NOTE: the stock ini
    comment calling ``Priorities`` "only a hint" is WRONG -- the Memoria Launcher treats Priorities as the
    MASTER order and rewrites FolderNames from it when it starts and at every change made in it, so any WRITER must
    set both keys in the same order (:func:`ff9mapkit.coop.mod_order_updates`); reading FolderNames alone stays correct."""
    for line in memoria_ini_text.splitlines():
        s = line.strip()
        if s.startswith(";") or "=" not in s:
            continue
        key, _, value = s.partition("=")
        if key.strip().lower() == "foldernames":
            return re.findall(r'"([^"]+)"', value)
    return []


def blocks_at(root, lang: str = "us") -> set:
    """The field text-block ids (``.mes`` file stems) a mod/dist ROOT defines for ``lang`` -- mirrors
    :func:`eb_names_at` / :func:`scene_names_at`, so a built campaign dist can be checked before install."""
    d = ModLayout(Path(root)).text_field_dir(lang)
    out = set()
    if d.is_dir():
        for p in d.glob("*.mes"):
            try:
                out.add(int(p.stem))
            except ValueError:
                pass
    return out


def _blocks_in(game_dir: Path, folder: str, lang: str) -> set:
    """The field text-block ids (``.mes`` file stems) a mod folder defines for ``lang``."""
    return blocks_at(Path(game_dir) / folder, lang)


def donor_block_for(project_raw) -> int | None:
    """The DONOR's real text block for a fork's ``field.toml`` raw dict, or ``None`` when the project is not a
    fork (or its donor is unknown/not a real field). Mirrors ``build._verbatim_donor_id``'s three recorded
    donor forms -- ``[verbatim_eb] donor`` (verbatim), ``[field] source_field`` (native/editable/BG-borrow),
    ``[field] borrow_field`` (the World Hub) -- deliberately NOT just the verbatim one: a ``--native`` fork also
    carries its donor's text and is equally exempt from the vanilla axis.

    Kept here (rather than inlined at a call site) so the predicate is unit-testable: an earlier version of
    this guard tested ``"verbatim_eb" in raw``, which both false-positived every native fork AND blanket-
    suppressed the vanilla axis for verbatim forks sitting on a block that was NOT their donor's."""
    fld = (project_raw.get("field") or {}) if hasattr(project_raw, "get") else {}
    for blk, key in (("verbatim_eb", "donor"), ("field", "source_field"), ("field", "borrow_field")):
        v = (project_raw.get(blk) or {}).get(key) if blk != "field" else fld.get(key)
        if isinstance(v, bool):
            continue
        if isinstance(v, str) and v.isdigit():
            v = int(v)
        if isinstance(v, int):
            blkid = EVENT_ID_TO_MES.get(v)
            return int(blkid) if blkid is not None else None
    return None


def fork_donor_blocks_at(root) -> set:
    """The text blocks a built dist's FORKS legitimately own -- the donor block of every ``<forkId>
    <donorRealId>`` row in its ``ForkDonorPatch.txt``. Feeds ``check_text_block_shadows(verbatim_blocks=)``.

    The rule this encodes: squatting is putting text on a real location's block you have NO relationship to.
    A fork of donor D writing D's block is re-shipping D's OWN text (byte-identical when ``--verbatim``,
    edited-in-place when native) -- it is not overwriting a third party. ``{}`` when the file is absent, which
    is the correct conservative default: a dist with no forks has no exemptions to claim."""
    out: set = set()
    p = Path(root) / "ForkDonorPatch.txt"
    if not p.is_file():
        return out
    for line in p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():   # -sig: a Notepad BOM must not hide line 1
        parts = line.split("#", 1)[0].split()
        if len(parts) < 2:
            continue
        try:
            donor = int(parts[1])
        except ValueError:
            continue
        blk = EVENT_ID_TO_MES.get(donor)
        if blk is not None:
            out.add(int(blk))
    return out


def check_text_block_shadow(game_dir, target_folder: str, text_block: int, lang: str = "us",
                            folder_names: list | None = None, verbatim_blocks=(),
                            writes_mes: bool = True) -> ShadowReport:
    """Is a field's ``text_block`` deployed into ``target_folder`` in collision -- either SHADOWED by a
    higher-priority mod folder, or squatting a REAL FF9 location's block? Reads ``Memoria.ini``
    ``FolderNames`` (unless ``folder_names`` is passed) + each folder's ``field/*.mes``.

    ``verbatim_blocks`` are blocks a FORK legitimately owns -- pass ``{donor_block_for(project.raw)}``. A fork
    re-ships its donor's own text on the donor's own block, so the vanilla axis is suppressed for THAT block
    (the overwrite is a no-op) while the cross-folder axis still applies -- two forks of the SAME donor in two
    stacked folders genuinely do fight. This is a set of blocks and NOT a boolean on purpose: a boolean
    suppresses the vanilla axis for whatever block the fork happens to carry, so a fork left on the kit
    default (1073 = Black Mage Village) would be waved through while really overwriting it.

    ``writes_mes`` says whether the deploy actually ships ``field/<text_block>.mes``. When it does not, the
    field only READS the block, so the vanilla axis is suppressed -- the observed false alarm was an
    ``--editable`` fork of 1607 (block 358, no ``--carry-text``) that shipped no ``.mes`` at all. The default is
    ``True`` so a caller that cannot see the built files stays loud. The cross-folder axis is NOT gated by it:
    a higher folder's ``.mes`` on the block still changes what this field shows.

    Degrades gracefully when the stack can't be read; if the target isn't listed in ``FolderNames`` nothing is
    treated as higher-priority (no false alarm). The VANILLA axis needs no stack at all, so it still reports."""
    game_dir = Path(game_dir)
    order = folder_names
    if order is None:
        ini = game_dir / "Memoria.ini"
        order = parse_folder_names(ini.read_text(encoding="utf-8", errors="ignore")) if ini.is_file() else []
    higher = order[:order.index(target_folder)] if target_folder in order else []
    blocks = {f: _blocks_in(game_dir, f, lang) for f in order}
    shadowed_by = next((f for f in higher if text_block in blocks.get(f, set())), None)
    # Alternatives are free CUSTOM ids, NOT "a real block no higher folder defines" -- see suggest_text_blocks.
    taken = set().union(*blocks.values()) if blocks else set()
    suggestions = suggest_text_blocks(taken | {text_block}, 3)
    exempt = not writes_mes or int(text_block) in {int(b) for b in verbatim_blocks}
    vanilla = () if exempt else vanilla_fields_on(text_block)
    return ShadowReport(target_folder, text_block, lang, shadowed_by, suggestions, order, vanilla)


def _fix_hint(report: ShadowReport) -> str:
    """The shared remediation sentence: a free custom block + the registration that makes it legal."""
    if not report.suggestions:
        return ("Fix: set text_block to a custom mesID no folder defines, with register_text_block = true.")
    alts = ", ".join(str(s) for s in report.suggestions)
    return (f"Fix: text_block = {report.suggestions[0]} with register_text_block = true "
            f"(free custom ids: {alts}) -- the build then emits a DictionaryPatch `MessageFile` line so the "
            f"FieldScene MesDB gate passes. Do NOT just pick another REAL block: every one is owned by a real "
            f"location, so that only moves the corruption.")


def shadow_warning(report: ShadowReport, mod_folder: str | None = None) -> str | None:
    """A human-readable warning for a colliding text block, or ``None`` when clear on both axes.
    ``mod_folder`` overrides the report's ``target_folder`` label (they match in normal use)."""
    if report.ok:
        return None
    target = mod_folder or report.target_folder
    lang = f" [lang {report.lang}]" if report.lang != "us" else ""
    lines = []
    if report.shadowed_by is not None:
        lines.append(f"TEXT SHADOWED{lang}: block {report.text_block} is also defined by "
                     f"'{report.shadowed_by}', which is HIGHER priority than '{target}' in Memoria.ini "
                     f"FolderNames -- the engine will show '{report.shadowed_by}'s text, not yours.")
    if report.squats_vanilla:
        lines.append(f"TEXT OVERWRITES VANILLA{lang}: block {report.text_block} is a REAL FF9 text block "
                     f"({describe_vanilla(report.text_block)}) -- the base game is part of the engine's "
                     f"cumulative text merge, so this deploy replaces that location's own dialogue for the "
                     f"whole playthrough (partially: the leading txids only, which is why it looks fine).")
    lines.append(_fix_hint(report))
    return " ".join(lines)


def check_text_block_shadows(game_dir, target_folder: str, text_blocks, lang: str | None = "us",
                             folder_names: list | None = None, verbatim_blocks=()) -> list:
    """Batch :func:`check_text_block_shadow` -- which of ``text_blocks`` deployed into ``target_folder`` collide,
    either SHADOWED by a higher-priority folder or squatting a REAL location's block? Returns only the COLLIDING
    :class:`ShadowReport`\\ s (``[]`` => all clear), reading the ``FolderNames`` stack ONCE (vs once per block).
    Used by ``deploy_campaign`` to give every member's text block the guard a single-field deploy already runs.

    ``lang=None`` checks EVERY language in :data:`LANGS` and reports per-language, which is what a caller
    gathering blocks across all languages must do -- comparing an all-language block set against only the ``us``
    subtree mismatches in both directions. A novel field's text is identical across languages so its findings
    are symmetric (deduped here); a VERBATIM fork's per-language bodies come from genuinely lang-asymmetric
    donor data, so it can legitimately collide in one language only.

    ``verbatim_blocks`` are blocks carried by a verbatim/native fork -- exempt from the vanilla check (they
    re-ship the donor's own text), still subject to the cross-folder check.

    Degrades to ``[]`` when the stack can't be read; the vanilla axis needs no stack and still reports."""
    game_dir = Path(game_dir)
    order = folder_names
    if order is None:
        ini = game_dir / "Memoria.ini"
        order = parse_folder_names(ini.read_text(encoding="utf-8", errors="ignore")) if ini.is_file() else []
    higher = order[:order.index(target_folder)] if target_folder in order else []
    langs = list(LANGS) if lang is None else [lang]
    vb = {int(b) for b in verbatim_blocks}
    wanted = sorted({int(b) for b in text_blocks})
    per_lang = {L: {f: _blocks_in(game_dir, f, L) for f in order} for L in langs}
    taken = set().union(*(bs for bf in per_lang.values() for bs in bf.values())) if order else set()
    out: list = []
    # Accumulates ids already handed to an EARLIER finding in this same run, so two colliding blocks in one
    # deploy get DIFFERENT alternatives. Without it every row suggested the same id and a user applying the
    # advice to both offenders would create a fresh collision -- caused by this tool's own recommendation.
    handed: set = set()
    for tb in wanted:
        # The SHADOW axis is per-language: a fork's per-language bodies are genuinely asymmetric, so report
        # the first language that collides and any FURTHER language whose shadowing folder DIFFERS. (A novel
        # field's text is identical across langs, so its finding is symmetric and collapses to one row.)
        seen_shadow: set = set()
        for L in langs:
            by_folder = per_lang[L]
            shadowed_by = next((f for f in higher if tb in by_folder.get(f, set())), None)
            if shadowed_by is None or shadowed_by in seen_shadow:
                continue
            seen_shadow.add(shadowed_by)
            sug = suggest_text_blocks(taken | handed | {tb}, 3)
            handed.update(sug[:1])                        # reserve only the id the message actually names
            out.append(ShadowReport(target_folder, tb, L, shadowed_by, sug, order, ()))
        # The VANILLA axis is language-INDEPENDENT -- it is a property of the block ID, not of any file on
        # disk -- so it is evaluated ONCE per block. Folding it into the per-language loop above emits one
        # spurious duplicate per language that happens not to collide.
        vanilla = () if tb in vb else vanilla_fields_on(tb)
        if vanilla:
            sug = suggest_text_blocks(taken | handed | {tb}, 3)
            handed.update(sug[:1])
            out.append(ShadowReport(target_folder, tb, langs[0], None, sug, order, vanilla))
    return out


# --------------------------------------------------------------- the atlas tile size (Moguri or not)
def native_tile_sizes(mod_root) -> dict:
    """``{tile size: [room name, ...]}`` of the forked rooms a built mod folder ships with their real art as an
    ``atlas.png`` + ``.bgs``: 32 is the game's own art, 64 Moguri Mod's (:func:`extract._derive_native_tile_size`).

    THE TILE-SIZE LAW: the engine cuts EVERY atlas by one setting, ``Memoria.ini [Graphics] TileSize`` (Moguri's
    own ini sets 64), and never looks at how an atlas is packed. A room forked with Moguri installed is scrambled
    without it, and the other way round (both played 2026-12-22). Layered (``.bgx``) and BG-borrowed rooms have no
    atlas of their own and are not affected. An unreadable scene is skipped."""
    from .extract import _derive_native_tile_size
    out: dict = {}
    for atlas in sorted(Path(mod_root).glob("StreamingAssets/assets/resources/FieldMaps/FBG_*/atlas.png")):
        try:
            from PIL import Image
            bgs = next(atlas.parent.glob("*.bgs.bytes"))
            with Image.open(atlas) as im:
                size = _derive_native_tile_size(bgs.read_bytes(), *im.size)
        except Exception:                                  # noqa: BLE001 -- a guard never breaks a deploy or a zip
            continue
        out.setdefault(size, []).append(atlas.parent.name.split("_", 2)[-1])
    return out


def _rooms(names) -> str:
    names = list(names)
    return f"{len(names)} room(s) ({', '.join(names[:4])}{', ...' if len(names) > 4 else ''})"


def tile_size_warning(game, mod_root) -> str | None:
    """A deploy whose forked rooms will be scrambled on THIS install (:func:`native_tile_sizes`), or None."""
    from .extract import _active_tilesize
    sizes = native_tile_sizes(mod_root)
    if not sizes:
        return None
    here = _active_tilesize(str(game))
    bad = [n for size, names in sizes.items() if size != here for n in names]
    if not bad:
        return None
    was, now = ("without Moguri Mod", "has it") if here > 32 else ("with Moguri Mod installed", "does not have it")
    return (f"SCRAMBLED BACKGROUND: {_rooms(bad)} were forked {was} and this game {now}, so their art will be cut in "
            f"the wrong places. Fork them again on this install (TileSize {here} here, "
            f"{'/'.join(str(s) for s in sorted(sizes) if s != here)} in the rooms).")


def tile_size_share_note(mod_root) -> list[str]:
    """What to know before sharing a zip of ``mod_root``: who will see its forked rooms scrambled. ``[]`` when it
    ships none with art of their own."""
    out = []
    for size, names in sorted(native_tile_sizes(mod_root).items()):
        who = "do not use Moguri Mod" if size > 32 else "use Moguri Mod"
        art = "Moguri Mod's art" if size > 32 else "the game's standard art"
        out.append(f"{_rooms(names)} carry {art}. Players who {who} will see their backgrounds scrambled. Pack "
                   f"with --moguri both to make a zip for each kind of player.")
    return out


def text_shadow_warning(reports: list, target_folder: str) -> str | None:
    """A human-readable multi-line warning for colliding text blocks (the batch analogue of
    :func:`shadow_warning`), or ``None`` when clear."""
    if not reports:
        return None
    shadowed = [r for r in reports if r.shadowed_by is not None]
    squat = [r for r in reports if r.squats_vanilla]
    # count distinct BLOCKS, not rows: one block failing both axes emits a row per axis.
    n = len({r.text_block for r in reports})
    lines = [f"TEXT BLOCK COLLISION: {n} text block(s) this deploy puts in '{target_folder}' "
             f"collide -- dialogue (incl. [[logic_edit]] text rewrites) will be wrong:"]
    # each row names its OWN alternative -- a single blanket id would have every offender move onto the
    # same block, which is a fresh collision this tool would have caused.
    for r in shadowed:
        lang = f", lang {r.lang}" if r.lang != "us" else ""
        alt = f" -> use {r.suggestions[0]}" if r.suggestions else ""
        lines.append(f"  - block {r.text_block} SHADOWED by higher-priority '{r.shadowed_by}'{lang} "
                     f"-- the engine serves that folder's .mes, so yours shows the OLD text{alt}")
    for r in squat:
        alt = f" -> use {r.suggestions[0]}" if r.suggestions else ""
        lines.append(f"  - block {r.text_block} OVERWRITES VANILLA ({describe_vanilla(r.text_block)}) "
                     f"-- the base game is in the engine's cumulative merge, so this replaces that "
                     f"location's own dialogue for the whole playthrough{alt}")
    lines.append("Fix: give each field above its OWN listed block with register_text_block = true -- the "
                 "build then emits a DictionaryPatch `MessageFile` line so the FieldScene MesDB gate passes. "
                 "Do NOT re-point at another REAL block: every one is owned by a real location, so that only "
                 "moves the corruption.")
    if shadowed:
        lines.append("(For the shadowed rows you may instead deploy this folder HIGHER in Memoria.ini "
                     "FolderNames, or remove the higher folder's copy of the block.)")
    return "\n".join(lines)


# Relative paths (within a mod folder) of the CSVs the engine reads HIGHEST-PRIORITY-WINS (whole-file): the
# starting bag (GetCsvWithHighestPriority) and the 99-row growth curve (Leveling.csv, ff9level.cs:53). A single
# folder's whole file wins outright -> a higher-priority stacked folder SHADOWS the lower one's copy entirely.
# The other CSVs (ShopItems / DefaultEquipment / BaseStats / Actions / StatusData) MERGE low->high by id, so a
# stacked folder only collides per-id, NOT whole-file -- they are deliberately NOT listed here.
_PRESET_STEMS = ("Zidane", "Vivi", "Garnet", "Steiner", "Freya", "Quina", "Eiko", "Amarant", "Cinna1", "Cinna2",
                 "Marcus1", "Marcus2", "Blank1", "Blank2", "Beatrix1", "Beatrix2", "StageZidane", "StageCinna",
                 "StageMarcus", "StageBlank")
HIGHEST_WINS_CSVS = ("StreamingAssets/Data/Items/InitialItems.csv",
                     "StreamingAssets/Data/Characters/Leveling.csv",
                     *(f"StreamingAssets/Data/Characters/Abilities/{s}.csv" for s in _PRESET_STEMS))  # [[learn]] lists


def check_csv_shadow(game_dir, target_folder: str, csv_relpath: str,
                     folder_names: list | None = None) -> str | None:
    """Will a HIGHEST-PRIORITY-WINS CSV (``InitialItems.csv``) deployed into ``target_folder`` be SHADOWED by a
    higher-priority mod folder that also ships it? Unlike a ``.mes`` (per-block) or a MERGED CSV (per-id), a
    highest-wins WHOLE file is silently ignored if ANY higher folder ships its own copy -> the starting bag is
    dropped with no error. Mirrors :func:`check_text_block_shadow`. Returns a one-line warning, or ``None`` when
    clear / unreadable / the target isn't in the stack (no false alarm). The MERGED CSVs need no such check."""
    game_dir = Path(game_dir)
    order = folder_names
    if order is None:
        ini = game_dir / "Memoria.ini"
        order = parse_folder_names(ini.read_text(encoding="utf-8", errors="ignore")) if ini.is_file() else []
    if target_folder not in order:
        return None
    higher = order[:order.index(target_folder)]
    rel = csv_relpath.replace("\\", "/")
    shadowed_by = next((f for f in higher if (game_dir / f / rel).is_file()), None)
    if shadowed_by is None:
        return None
    name = rel.rsplit("/", 1)[-1]
    return (f"{name} SHADOWED: '{shadowed_by}' is HIGHER priority than '{target_folder}' in Memoria.ini "
            f"FolderNames and also ships {name}, which is read HIGHEST-PRIORITY-WINS -- the engine uses "
            f"'{shadowed_by}'s {name}, not yours (your starting bag is silently dropped). Deploy to the "
            f"highest-priority folder, or remove the higher folder's {name}.")


# ---- cross-folder NAME-collision guard (scene/.eb files resolve BY NAME, highest-folder-wins) ----
# A field's scene (``FBG_*``) and event script (``EVT_*.eb.bytes``) are looked up by NAME, and -- exactly like
# the highest-wins CSV above -- the engine serves the copy from the FIRST FolderNames folder that has it. So two
# worktrees/campaigns that fork the SAME source field deploy IDENTICALLY-named FBG/EVT into different folders;
# the higher folder's (WRONG) fork wins -> a torn load / black screen. (This bit the Dali chain until
# ``import-chain --name-prefix`` namespaced every member.) This guard catches the collision at deploy time.

@dataclass
class NameCollision:
    """One scene/.eb name a deploy would put in ``target_folder`` that ANOTHER live FolderNames folder already
    ships. ``kind`` is ``"eb"`` or ``"scene"``; ``name`` is the on-disk base name (``EVT_DC_DL_ENT`` /
    ``FBG_N11_DC_DL_ENT``). ``relation``: ``"shadows_us"`` (the other folder is higher priority -> it serves its
    copy, ours is dead), ``"we_shadow"`` (we are higher -> we break the other), ``"ambiguous"`` (the target isn't
    listed in FolderNames yet, so whichever order it lands in decides the winner)."""
    kind: str
    name: str
    other_folder: str
    relation: str


def eb_names_at(root) -> set:
    """The EVT base names (``EVT_*.eb.bytes`` stems, extension stripped) a mod/dist root ships, across all langs: a room's
    ``EVT_<NAME>``, a battle's ``EVT_BATTLE_<NAME>``."""
    at = ModLayout(Path(root))
    return {p.name[:-len(".eb.bytes")] for d in (at.eventbinary_field_dir, at.eventbinary_battle_dir) if d.is_dir()
            for p in d.rglob("*.eb.bytes")}


def script_names(rooms: dict) -> set:
    """The names of the scripts of what :func:`rooms_at` (or somebody before the build) says of a mod."""
    return {f"EVT_{'BATTLE_' * (who[0] == 'BattleScene')}{who[1]}" for who in rooms.values()}


def scene_names_at(root) -> set:
    """The FBG scene-dir names a mod/dist root ships."""
    d = ModLayout(Path(root)).fieldmaps_dir
    return {p.name for p in d.iterdir() if p.is_dir()} if d.is_dir() else set()


def _other_folders(game_dir, target_folder: str, folder_names: list | None) -> list:
    """``[(folder, relation)]`` of every folder in the list but ``target_folder``, the highest first; ``relation`` as in
    :class:`NameCollision`. Reads ``Memoria.ini`` unless the list is passed, and is ``[]`` when it can't be read. Upper and
    lower case are the same folder, as on Windows."""
    order = folder_names
    if order is None:
        ini = Path(game_dir) / "Memoria.ini"
        order = parse_folder_names(ini.read_text(encoding="utf-8", errors="ignore")) if ini.is_file() else []
    names, us = [f.lower() for f in order], target_folder.lower()
    at = names.index(us) if us in names else None
    return [(f, "ambiguous" if at is None else "shadows_us" if i < at else "we_shadow")
            for i, f in enumerate(order) if names[i] != us]


def check_name_collisions(game_dir, target_folder: str, eb_names, scene_names,
                          folder_names: list | None = None, *, same=()) -> list:
    """Do any EVT/.eb or FBG-scene names a deploy puts in ``target_folder`` collide (same name) with one a
    DIFFERENT live FolderNames folder already ships? Returns a list of :class:`NameCollision` (``[]`` => clear).
    Reads ``Memoria.ini`` ``FolderNames`` (unless ``folder_names`` is passed); degrades to ``[]`` when the stack
    can't be read. The TARGET folder is EXCLUDED -- a redeploy of the same campaign replaces its own files in
    place, which is not a collision. Only folders actually in the stack are checked (others aren't loaded).
    ``same`` = the :func:`same_rooms` of this deploy, whose files are no collision either."""
    game_dir = Path(game_dir)
    want = {"eb": set(eb_names), "scene": set(scene_names)}
    out: list = []
    for f, rel in _other_folders(game_dir, target_folder, folder_names):
        have = {"eb": eb_names_at(game_dir / f), "scene": scene_names_at(game_dir / f)}
        theirs = {name for s in same if s.other_folder == f for _i, name in (*s.rooms, *s.there)}
        for kind in ("eb", "scene"):
            for nm in sorted(want[kind] & have[kind]):
                if not theirs & {re.sub(r"^(EVT|FBG_N\d+)_", "", nm), re.sub(r"^EVT_BATTLE_", "", nm)}:
                    out.append(NameCollision(kind, nm, f, rel))
    return out


def name_collision_warning(collisions: list, target_folder: str) -> str | None:
    """A human-readable multi-line warning for cross-folder name collisions, or ``None`` when clear."""
    if not collisions:
        return None
    by_folder: dict = {}
    for c in collisions:
        by_folder.setdefault(c.other_folder, []).append(c)
    rel_tag = {
        "shadows_us": "is HIGHER priority -> it shadows YOURS (your fields won't load)",
        "we_shadow":  "is LOWER priority -> YOURS shadows it (you break that campaign)",
        "ambiguous":  f"is in the stack ('{target_folder}' isn't listed yet -> FolderNames order decides)",
    }
    lines = [f"NAME COLLISION: {len(collisions)} scene/.eb name(s) this deploy puts in '{target_folder}' are "
             f"ALSO shipped by another Memoria.ini FolderNames folder -- these resolve BY NAME, "
             f"highest-folder-wins, so the WRONG fork loads (a silent shadow -> torn load / black screen):"]
    for f, cs in by_folder.items():
        names = ", ".join(c.name for c in cs[:8]) + (" ..." if len(cs) > 8 else "")
        lines.append(f"  - vs '{f}' ({rel_tag[cs[0].relation]}): {names}")
    lines.append("Fix: re-fork the chain with a campaign-unique prefix -- `ff9mapkit import-chain <seed> "
                 "--name-prefix <TAG>` -- so every FBG/EVT name is globally unique; or drop the colliding "
                 "folder from Memoria.ini FolderNames."
                 + (" A battle (EVT_BATTLE_...) gets another scene_name in its battle.toml."
                    if any(c.name.startswith("EVT_BATTLE_") for c in collisions) else ""))
    return "\n".join(lines)


# ---- cross-folder ID-collision guard (FF9DBAll.EventDB[id] is GLOBAL across folders) ----
# A field/battle id is the KEY into the global ``FF9DBAll.EventDB`` (id -> eb-name), which DataPatchers populates
# from EVERY FolderNames folder's ``DictionaryPatch.txt`` at boot. Two folders that register the SAME id collide:
# ``EventDB[id]`` ends up holding ONE name, so the OTHER registration's field/battle loads the WRONG ``.eb`` ->
# ``loadEventData`` null -> ``EventEngine.StartEvents(ebFileData=null)`` -> black screen. This cost a multi-hour
# debug: ``-ate``'s ``FieldScene 30011 TEST30011`` collided with ``-bb``'s ``BattleScene 30011 CAMKEYS``, so
# warping to field 30011 tried to load ``EVT_BATTLE_CAMKEYS`` from the FIELD path (not there) -> null. Because the
# names DIFFER (``TEST30011`` vs ``CAMKEYS``), the NAME guard above does NOT catch it -- this id guard does.
# NOTE: which registration "wins" ``EventDB[id]`` is DataPatchers processing-order dependent (in the 30011 case
# the battle won despite ``-bb`` being a higher-priority folder), so EITHER side can break -> flag ANY collision
# and don't assert a winner. (Memory: project-ff9-eventdb-id-collision.)

@dataclass
class IdCollision:
    """One field/scene id a deploy registers that ANOTHER live FolderNames folder's ``DictionaryPatch.txt``
    already uses. ``other_kind`` is ``"FieldScene"``/``"BattleScene"``; ``other_name`` is that line's field NAME /
    scene name (for the message)."""
    field_id: int
    other_folder: str
    other_kind: str
    other_name: str


def dictionary_ids_at(root) -> dict:
    """Map ``id -> (kind, name)`` for every ``FieldScene``/``BattleScene`` line in a mod/dist root's
    ``DictionaryPatch.txt`` (``{}`` if absent/unreadable). ``kind`` = the leading token; ``name`` = the field's
    NAME (``FieldScene`` field 4 -- field 3 is the borrowed-art map id, which the collision reports used to
    print as if it were a name; a short legacy line falls back to its last column) or the scene name
    (``BattleScene`` field 2). On a duplicate id within one file the last line wins (mirrors the engine's
    last-writer-wins)."""
    out: dict = {}
    p = Path(root) / "DictionaryPatch.txt"
    if not p.is_file():
        return out
    for line in p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():   # -sig: a Notepad BOM must not hide line 1
        parts = line.split()
        if len(parts) < 2 or parts[0] not in ("FieldScene", "BattleScene"):
            continue
        try:
            fid = int(parts[1])
        except ValueError:
            continue
        # the human name sits at a DIFFERENT field by kind: FieldScene <id> <area> <MAPID> <NAME> <txt> (field 4
        # = NAME, the emitter's `project.name`); BattleScene <id> <NAME> <BBG> (field 2 = scene name).
        if parts[0] == "FieldScene":
            name = parts[4] if len(parts) > 4 else (parts[3] if len(parts) > 3 else "")
        else:
            name = parts[2] if len(parts) > 2 else ""
        out[fid] = (parts[0], name)
    return out


def rooms_at(root) -> dict:
    """:func:`dictionary_ids_at`, and behind the name of a room what it was called before, as the build of that folder wrote
    it down (:mod:`ff9mapkit.stamp`): ``{id: (kind, name, earlier name, ...)}``."""
    was = {(m.get("id"), m.get("name")): m.get("was") or () for m in stamp.members(root)}
    return {i: (*who, *was.get((i, who[1]), ())) for i, who in dictionary_ids_at(root).items()}


def battles_in(game_dir, folder_names: list | None = None) -> dict:
    """``{battle number: mod folder}`` of the battles that the mods in the game's list bring, the highest folder where
    several do. ``folder_names`` = that list, None = read it. ``{}`` when the game or its list can't be read."""
    order = folder_names
    if order is None:
        try:
            order = parse_folder_names((Path(game_dir) / "Memoria.ini").read_text(encoding="utf-8", errors="ignore"))
        except (OSError, TypeError):
            return {}
    return {i: f for f in reversed(order) for i, (kind, _name) in dictionary_ids_at(Path(game_dir) / f).items()
            if kind == "BattleScene"}


def _room_scripts(root):
    """``(a room's name, its built script)`` for the rooms of the mod at ``root``, each in one language."""
    d = ModLayout(Path(root)).eventbinary_field_dir
    for name, p in sorted({p.name: p for p in (d.rglob("*.eb.bytes") if d.is_dir() else ())}.items()):
        yield re.sub(r"^EVT_", "", name[:-len(".eb.bytes")]), p.read_bytes()


def battles_missing(root, game_dir=None, folder_names: list | None = None) -> dict:
    """``{battle number: [the name of a room, ...]}`` of the battles that the rooms of the mod at ``root`` start and that
    neither the mod nor the original game has; with ``game_dir``, nor another mod in the game's list. It reads the rooms'
    built scripts, so it also sees what a fork carries, and does not see a number that a script works out as it runs."""
    from . import catalog
    from .eventscan import scan_battle_numbers
    have = {i for i, (kind, _name) in dictionary_ids_at(root).items() if kind == "BattleScene"}
    have |= set(battles_in(game_dir, folder_names)) if game_dir is not None else set()
    out: dict = {}
    for room, script in _room_scripts(root):
        try:
            numbers = scan_battle_numbers(script)
        except Exception:                                    # noqa: BLE001 -- no script the kit can read: nothing to say
            continue
        for n in numbers:
            if n not in have and catalog.scene_name(n) is None:
                out.setdefault(n, []).append(room)
    return out


def songs_played(root) -> dict:
    """``{(kind, number): [who, ...]}`` of the songs and sounds with a number beyond the game's own that the mod at ``root``
    plays: its rooms, by their built scripts, and its battles, by ``BattlePatch.txt``."""
    from .sound import MINT_ID_BASE
    from .soundcat import scan_field_sounds
    out: dict = {}
    for room, script in _room_scripts(root):
        try:
            for kind, n in scan_field_sounds(script):
                if n >= MINT_ID_BASE.get(kind, n + 1):
                    out.setdefault((kind, n), []).append(room)
        except Exception:                                    # noqa: BLE001 -- no script the kit can read: nothing to say
            continue
    patch, battle = ModLayout(Path(root)).battle_patch, ""
    for line in patch.read_text(encoding="utf-8-sig", errors="ignore").splitlines() if patch.is_file() else ():
        key, _, value = (part.strip() for part in line.partition(":"))
        battle = value if key == "Battle" else battle
        if key == "Music" and value.isdigit() and int(value) >= MINT_ID_BASE["music"]:
            out.setdefault(("music", int(value)), []).append(f"battle {battle}")
    return out


def songs_missing(root, game_dir=None, folder_names=()) -> dict:
    """Those of :func:`songs_played` that the mod at ``root`` does not have; with ``game_dir``, nor another mod in the
    game's list (``folder_names``)."""
    from .sound import MINT_ID_BASE, songs_at
    mods = [Path(root), *(Path(game_dir) / f for f in folder_names if game_dir is not None)]
    have = {(kind, e["id"]) for kind in MINT_ID_BASE for mod in mods for e in songs_at(mod, kind)}
    return {song: who for song, who in songs_played(root).items() if song not in have}


def registered_field_ids(game_dir) -> set:
    """Every id a ``DictionaryPatch.txt`` registers in ANY mod folder of the install (each direct subfolder
    holding one, so a folder the launcher has not activated yet counts too), FieldScene and BattleScene
    alike -- the engine's registries are global, and the two kinds have collided before. ``set()`` when the
    install is unknown or unreadable: a suggestion must never fail an import."""
    out: set = set()
    try:
        game = Path(game_dir)
        folders = [p for p in game.iterdir() if p.is_dir() and (p / "DictionaryPatch.txt").is_file()]
    except (OSError, TypeError):
        return out
    for folder in folders:
        out.update(dictionary_ids_at(folder))
    return out


def fork_donor_rows_for(game_dir, fid, folder_names: list | None = None, extra=()) -> list:
    """Every live ``ForkDonorPatch.txt`` row that maps ``fid`` -- ``[(folder, row)]`` -- across the Memoria.ini
    ``FolderNames`` stack plus ``extra`` folders (a deploy's target, stacked or not). The engine loads EVERY
    stacked folder's rows into one map (``DataPatchers.cs`` ForkDonorMap), so any of them rewrites ``fid``'s
    effective id -- and with it every ``effMapNo``-keyed hotfix branch. ``[]`` when clear; the stack degrades to
    ``[]`` when Memoria.ini is unreadable (``extra`` is still read)."""
    from .forkdonor import own_row
    game_dir = Path(game_dir)
    order = folder_names
    if order is None:
        ini = game_dir / "Memoria.ini"
        order = parse_folder_names(ini.read_text(encoding="utf-8", errors="ignore")) if ini.is_file() else []
    out: list = []
    for f in dict.fromkeys([*order, *extra]):
        p = game_dir / f / "ForkDonorPatch.txt"
        if p.is_file():
            row = own_row(p.read_text(encoding="utf-8-sig", errors="ignore"), fid)
            if row is not None:
                out.append((f, row))
    return out


def check_id_collisions(game_dir, target_folder: str, ids, folder_names: list | None = None, *, same=()) -> list:
    """Do any field/scene ``ids`` a deploy registers into ``target_folder`` collide with an id ANOTHER live
    FolderNames folder's ``DictionaryPatch`` already uses? (``EventDB`` is GLOBAL -> a shared id makes one side
    load the wrong ``.eb`` -> black screen.) Returns a list of :class:`IdCollision` (``[]`` => clear). Reads
    ``Memoria.ini`` ``FolderNames`` (unless ``folder_names`` passed); degrades to ``[]`` when unreadable. The
    TARGET folder is EXCLUDED (a redeploy reuses its own id, not a collision); only folders actually in the stack
    are checked (others aren't loaded). Distinct from :func:`check_name_collisions` -- that catches same-NAME
    files; this catches same-ID registrations whose names may DIFFER (the case that guard misses). ``same`` = the
    :func:`same_rooms` of this deploy, whose ids are no collision either."""
    game_dir = Path(game_dir)
    want = sorted({int(i) for i in ids})
    out: list = []
    for f, _rel in _other_folders(game_dir, target_folder, folder_names):
        their, ours = dictionary_ids_at(game_dir / f), {i for s in same if s.other_folder == f for i, _name in s.rooms}
        for i in want:
            if i in their and i not in ours:
                kind, name = their[i]
                out.append(IdCollision(i, f, kind, name))
    return out


def id_collision_warning(collisions: list, target_folder: str) -> str | None:
    """A human-readable multi-line warning for cross-folder id collisions, or ``None`` when clear."""
    if not collisions:
        return None
    lines = [f"ID COLLISION: {len(collisions)} id(s) this deploy registers in '{target_folder}' are ALSO used by "
             f"another Memoria.ini FolderNames folder. FF9DBAll.EventDB is GLOBAL across folders, so a shared id "
             f"maps to ONE .eb -- one side loads the WRONG script (null .eb -> StartEvents(null) -> black screen):"]
    for c in collisions:
        lines.append(f"  - id {c.field_id} vs '{c.other_folder}' ({c.other_kind} '{c.other_name}')")
    lines.append("Fix: use an id no other stacked folder registers -- e.g. your worktree's `.ff9deploy.toml` "
                 "scratch/campaign band. (Diagnose: grep -rn '<id>' FF9CustomMap*/DictionaryPatch.txt.)")
    return "\n".join(lines)


def renamed_hint(collisions: list, rooms: dict) -> str:
    """What such a collision may be as well, for the deploy of a campaign (``rooms`` = its :func:`rooms_at`): this very room,
    from before somebody gave it another name by hand. Other ids would take it out of every save. ``""`` for none."""
    from .deployfield import sandbox_name
    for c in collisions:
        kind, name, *_was = rooms.get(c.field_id, ("", ""))
        if kind == c.other_kind == "BattleScene":
            return (f"But if {name} is the battle that was called {c.other_name}, undo the old deploy into '{c.other_folder}', or "
                    f"give it back its old scene_name.")
        if kind == c.other_kind == "FieldScene" and c.other_name != sandbox_name(c.field_id):
            return (f"But if {name} is the room that was called {c.other_name}, keep its id and write the old name into its row "
                    f"in campaign.toml: was = [\"{c.other_name}\"].")
    return ""


# ---- the same room in two folders ----
# A room that was installed by itself (`deploy --id` into the folder that everybody shares, or as part of its campaign) and
# is installed again with its journey stands in two folders under the same id AND the same name. Nothing is torn by that:
# the ids are registered folder by folder from the lowest up, the last one staying (DataPatchers), and every file of a room
# is looked up by name from the highest folder down (AssetManager), so all of it comes out of the folder that stands
# higher. What counts is which one does, and that the other one is not thrown out for it: it may hold more than these.
#
# A room that got another name since then is the same one too: the id decides which name is asked for, so the files under the
# other one just lie there. Whoever renamed it wrote the old name down (campaign.Member.was), and that is how it is known.
#
# All of that is true of a battle as well, which has its number in the same list and its files under its name.

@dataclass
class SameRooms:
    """The rooms and battles of a deploy that one OTHER folder of the list has too: same id, and a name that the room has or
    had. ``relation`` as in :class:`NameCollision`; ``others`` = how many more fields and battles that folder registers."""
    other_folder: str
    relation: str
    rooms: tuple                 # ((id, name), ...)
    others: int = 0
    there: tuple = ()            # ((id, the name in that folder), ...) of those that have another one there
    battles: int = 0             # how many of ``rooms`` are battles

    @property
    def what(self) -> str:
        """``rooms``, ``battles``, or ``rooms and battles``."""
        return " and ".join(w for w, n in (("rooms", len(self.rooms) - self.battles), ("battles", self.battles)) if n)


def same_rooms(game_dir, target_folder: str, registered: dict, folder_names: list | None = None) -> list:
    """What of ``registered`` (``{id: (kind, name, earlier name, ...)}``, as :func:`rooms_at` reads it off a build) the
    other folders of the list have as well: one :class:`SameRooms` a folder, the highest first. A room in a test slot has
    the slot's name, not its own, so two of those on one id are two rooms and stay a collision."""
    from .deployfield import sandbox_name
    rooms = {i: who for i, who in registered.items() if who[1] != sandbox_name(i)}
    out: list = []
    for f, rel in _other_folders(game_dir, target_folder, folder_names):
        their = rooms_at(Path(game_dir) / f)
        same = [(i, who[1], their[i][1]) for i, who in sorted(rooms.items())
                if i in their and their[i][0] == who[0] and set(their[i][1:]) & set(who[1:])]
        if same:
            out.append(SameRooms(f, rel, tuple((i, ours) for i, ours, _there in same), len(their) - len(same),
                                 tuple((i, there) for i, ours, there in same if there != ours),
                                 sum(rooms[i][0] == "BattleScene" for i, _ours, _there in same)))
    return out


def shown_instead(game_dir, target_folder: str, field_id, names,
                  folder_names: list | None = None) -> "SameRooms | None":
    """The other folder whose copy of this room the game would go on showing after a deploy into ``target_folder``: it
    stands above, or the target is not in the list at all (``relation``). None = the deploy would show. The deploy of a
    campaign or a journey puts a room there. ``names`` = the room's name, and behind it what it was called before.
    ``folder_names`` = the list as the deploy will leave it, None = as it is."""
    return next((s for s in same_rooms(game_dir, str(target_folder), {int(field_id): ("FieldScene", *names)}, folder_names)
                 if s.relation != "we_shadow"), None)


def same_rooms_hide_us(same) -> bool:
    """Does the game go on showing somebody else's copy of a room after this deploy?"""
    return any(s.relation == "shadows_us" for s in same)


def same_rooms_note(same, target_folder: str) -> str | None:
    """What the deploy says about :func:`same_rooms`, a line for each folder, or None."""
    lines = []
    for s in same:
        there = dict(s.there)
        names = [f"{name} ({there[i]} there)" if i in there else name for i, name in s.rooms]
        has = (f"'{s.other_folder}' has {names[0]} too" if len(names) == 1 else
               f"'{s.other_folder}' has {len(names)} of these {s.what} too ({', '.join(names[:3])}"
               f"{f' and {len(names) - 3} more' if len(names) > 3 else ''})")
        if s.relation == "shadows_us":
            lines.append(f"{has}, and it stands above '{target_folder}' in Memoria.ini: the game goes on showing its copies. "
                         f"Put '{target_folder}' above '{s.other_folder}', in FolderNames and in Priorities.")
        elif s.relation == "we_shadow":
            one = "a " + " or a ".join(w.removesuffix("s") for w in s.what.split(" and "))
            lines.append(f"{has}. The game uses the folder that stands higher in Memoria.ini, which is '{target_folder}'. "
                         f"While it is in the list, {one} that you deploy into '{s.other_folder}' alone does not show.")
        else:
            keep = (f"Keep '{s.other_folder}' in the list: it has {s.others} other field{'s'[:s.others != 1]} or "
                    f"battle{'s'[:s.others != 1]}." if s.others else
                    f"'{s.other_folder}' has no other field or battle.")
            lines.append(f"{has}. The game uses the folder that stands higher in Memoria.ini, so put '{target_folder}' above "
                         f"it. {keep}")
    return "\n".join(lines) or None


def other_battle_maps(game_dir, target_folder: str, dist_root, folder_names: list | None = None, *, same=(),
                      only: "str | None" = None) -> str | None:
    """What a deploy says about its battle maps that another folder of the list has too, made differently: the game looks a
    map up by its name, so both folders' battles are fought on the one in the higher folder. None = there is none. ``same``
    = the :func:`same_rooms` of the deploy: the copy of a battle that is in both folders is said there. ``only`` = the one map
    that this deploy made."""
    def maps(root) -> dict:
        d = ModLayout(Path(root)).battlemap_all_dir
        return {m.name: {f.name.lower(): f.read_bytes() for f in sorted(m.iterdir()) if f.is_file()}
                for m in sorted(d.iterdir()) if m.is_dir() and only in (None, m.name)} if d.is_dir() else {}

    ours, lines = maps(dist_root), []
    for f, rel in _other_folders(game_dir, target_folder, folder_names) if ours else ():
        both = {i for s in same if s.other_folder == f for i, _name in s.rooms}
        twice = {p[3] for p in map(str.split, _lines_at(dist_root)) if p[:1] == ["BattleScene"] and len(p) > 3
                 and p[1].isdigit() and int(p[1]) in both}
        differ = [m for m, files in maps(Path(game_dir) / f).items() if m in ours and m not in twice and files != ours[m]]
        if differ:
            lines.append(f"'{f}' has the battle map{'s'[:len(differ) != 1]} {', '.join(differ)} too, made differently. The game "
                         + ("goes by the order of its mod list, so one of the two folders' battles would be"
                            if rel == "ambiguous" else
                            f"uses the one in {repr(target_folder) if rel == 'we_shadow' else repr(f)}, which stands higher, so "
                            f"the other folder's battles are") + " fought on the wrong map. Give yours a number of its own "
                         "([battlemap] bbg in battle.toml, and the name of the fbx file).")
    return "\n".join(lines) or None


def _lines_at(root) -> list:
    """The lines of a mod's DictionaryPatch.txt."""
    p = Path(root) / "DictionaryPatch.txt"
    return p.read_text(encoding="utf-8-sig", errors="ignore").splitlines() if p.is_file() else []


# ---- cross-folder 3DModel ID-collision guard (FF9BattleDB.GEO is GLOBAL -- and it is NOT EventDB) ----
# A ``3DModel <id> <NAME>`` DictionaryPatch line registers a minted GEO id (band 6000-32767 --
# battle/skinmint.py + models/mint.py) into ``FF9BattleDB.GEO`` (DataPatchers.cs:574) -- a DIFFERENT global
# id->name DB from the ``FF9DBAll.EventDB`` the FieldScene/BattleScene guard above covers. Two stacked
# folders registering the same GEO id collide THERE: the id ends up mapped to ONE name, so the losing
# folder's [[mint]]/[[npc]] placement or battle skin loads the WRONG model (no error, just the wrong mesh).
# Deliberately its OWN guard, never merged into :func:`dictionary_ids_at`: the mint band 6000+ genuinely
# overlaps the custom field band 4000-9899, so a 3DModel id equal to a foreign FieldScene/BattleScene id is
# routine and NOT a collision (different DBs) -- folding the two together would mint false positives on
# exactly the ids the bands share.

@dataclass
class ModelIdCollision:
    """One minted GEO id a deploy registers (a ``3DModel`` line) that ANOTHER live FolderNames folder's
    ``DictionaryPatch.txt`` also registers with its own ``3DModel`` line. ``other_name`` is that line's GEO
    name (for the message)."""
    model_id: int
    other_folder: str
    other_name: str


def model_ids_at(root) -> dict:
    """Map ``id -> GEO name`` for every ``3DModel`` line in a mod/dist root's ``DictionaryPatch.txt``
    (``{}`` if absent/unreadable). The kind-aware sibling of :func:`dictionary_ids_at`, kept SEPARATE because
    these ids key a different global DB (``FF9BattleDB.GEO``, not ``EventDB``). Exact-directive match:
    ``3DModelAnimation`` keys a third DB again (the AnimationDB) and is not parsed here. On a duplicate id
    within one file the last line wins (mirrors the engine's last-writer-wins)."""
    out: dict = {}
    p = Path(root) / "DictionaryPatch.txt"
    if not p.is_file():
        return out
    for line in p.read_text(encoding="utf-8-sig", errors="ignore").splitlines():   # -sig: a Notepad BOM must not hide line 1
        parts = line.split()
        if len(parts) < 2 or parts[0] != "3DModel":
            continue
        try:
            mid = int(parts[1])
        except ValueError:
            continue
        out[mid] = parts[2] if len(parts) > 2 else ""
    return out


def check_model_id_collisions(game_dir, target_folder: str, ids, folder_names: list | None = None, *,
                              root=None) -> list:
    """Do any minted GEO ``ids`` a deploy registers (its ``3DModel`` lines) into ``target_folder`` collide
    with a ``3DModel`` id ANOTHER live FolderNames folder already registers? (``FF9BattleDB.GEO`` is GLOBAL
    -> a shared id maps to ONE GEO name, so one side's placements load the WRONG model.) Returns a list of
    :class:`ModelIdCollision` (``[]`` => clear). Same contract as :func:`check_id_collisions`: reads
    ``Memoria.ini`` ``FolderNames`` (unless ``folder_names`` is passed), degrades to ``[]`` when unreadable,
    EXCLUDES the target folder (a redeploy replaces its own line in place), and checks only folders actually
    in the stack. 3DModel-vs-3DModel ONLY: a foreign ``FieldScene``/``BattleScene`` on the same number lives
    in a different DB and is deliberately NOT flagged. ``root`` = the built mod that is deployed: a model that is the very
    same in the other folder (the same room, deployed there before) is no collision either."""
    from .campaignassets import built_models, same_model
    game_dir = Path(game_dir)
    ours = built_models(root) if root is not None else {}
    order = folder_names
    if order is None:
        ini = game_dir / "Memoria.ini"
        order = parse_folder_names(ini.read_text(encoding="utf-8", errors="ignore")) if ini.is_file() else []
    others = [f for f in order if f != target_folder]
    if not others:
        return []
    want = sorted({int(i) for i in ids})
    out: list = []
    for f in others:
        their = model_ids_at(game_dir / f)
        made = built_models(game_dir / f) if ours and set(want) & set(their) else {}
        for i in want:
            if i in their and not (i in ours and i in made and same_model(ours[i], made[i])):
                out.append(ModelIdCollision(i, f, their[i]))
    return out


def model_id_collision_warning(collisions: list, target_folder: str) -> str | None:
    """A human-readable multi-line warning for cross-folder 3DModel id collisions, or ``None`` when clear."""
    if not collisions:
        return None
    lines = [f"3DMODEL ID COLLISION: {len(collisions)} minted GEO id(s) this deploy registers in "
             f"'{target_folder}' are ALSO registered as `3DModel` by another Memoria.ini FolderNames folder. "
             f"FF9BattleDB.GEO is GLOBAL across folders, so a shared id maps to ONE GEO name -- one side's "
             f"[[mint]]/[[npc]]/skin loads the WRONG model (no error, just the wrong mesh in battle/field):"]
    for c in collisions:
        lines.append(f"  - id {c.model_id} vs '{c.other_folder}' (3DModel '{c.other_name}')")
    lines.append("Fix: mint a different id in the 6000-32767 band that no other stacked folder registers. "
                 "(Diagnose: grep -n '3DModel' FF9CustomMap*/DictionaryPatch.txt.)")
    return "\n".join(lines)
