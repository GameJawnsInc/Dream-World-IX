"""The dialogue spine -- the READ side of FF9 field text, plus a UI-agnostic view of a field's lines.

The kit has always been able to *write* dialogue (an NPC line / event message / choice menu / cutscene
``say`` becomes a ``.mes`` entry + a ``WindowSync`` opcode, via :mod:`ff9mapkit.content.text` and
:func:`ff9mapkit.build.collect_text`). It could never *read* it back. This module closes the loop and is
the core every dialogue frontend (the CLI ``dialogue`` commands, the standalone editor, a Campaign-Editor
tab) sits on -- so the data logic is written and tested once, independent of any UI. It is **read-only**
authoring infrastructure: it never changes the proven write path (:func:`ff9mapkit.content.text.build_mes`
/ ``wrap_text`` stay byte-for-byte identical, so the golden ``.eb`` is untouched).

It answers three questions:

  * ``parse_mes(body)``            -> WHAT text does a ``.mes`` block hold? (txid -> :class:`MesEntry`)
  * ``scan_dialogue(eb)``          -> WHICH lines does a field's ``.eb`` SHOW, and at what txid?
  * ``read_local_dialogue`` /      -> JOIN the two: "this NPC says <text>" for a built mod folder, or
    ``read_field_dialogue``           for a real FF9 field read live from the install.

Plus :func:`project_dialogue` (the authored lines of a ``field.toml``, for the viewer/editor) and the
formatting helpers (:func:`wrap_preview` / :func:`overflow` / :func:`format_lines`) that wrap the existing
:mod:`content.text` wrapper so simple dialogue stays well-formatted.

Engine facts this relies on (verified against Memoria source + the kit's own data):
  * ``.mes`` grammar: ``_[TXID=n][STRT=a,b][TAIL=code]<text>[ENDN]`` -- the exact inverse of
    :func:`content.text.mes_entry`; ``<text>`` may span ``\\n`` (wrapped) and hold ``[PAGE]``.
  * a field's text file is ``<fieldZoneId>.mes`` (``FF9TextTool.GetFieldTextFileName`` == the zone id as a
    string); the zone id is the DictionaryPatch FieldScene 6th token (1073 for the hut; the field's own
    text-zone id for a real field). Battle text uses the same ``<id>.mes`` convention in resources.assets.
  * dialogue window opcodes carry the txid as an immediate operand: ``WindowSync``/``WindowAsync``
    (0x1F/0x20) at operand 2, the ``...Ex`` variants (0x95/0x96) at operand 3.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field as _dc_field
from pathlib import Path
from typing import Optional

from .content import text as _text
from .eb import EbScript

# dialogue window opcodes -> the operand index that carries the text id (eb/opcodes.py + _optables.py).
WINDOW_OPS = {0x1F: 2, 0x20: 2, 0x95: 3, 0x96: 3}


def lang_txid_map(us_eb, lang_eb) -> dict:
    """``{us txid: that line's txid in the other language}`` for one field's two event scripts.

    THE TXID LAW: a line's number belongs to ONE language's script + text block. 363 of the 818 stock fields
    number at least one line differently in another language (field 552's old man is 494 in us, 510 in fr, 514 in
    jp, where 494 is somebody else's line), so a us txid must never index another language's ``.mes`` directly.
    The same routine opens the same windows in the same order in every language, so the numbers pair up by
    position; over all 818 fields and 6 languages no us txid ever pairs with two different ones.

    A line only routines that do NOT line up show (10 fields have one) is left out: its number is unknown -- unless
    every line that does pair up keeps its number, when the two scripts number alike and it is taken to as well."""
    from .eb import EbScript

    def windows(data):
        eb = EbScript.from_bytes(bytes(data))
        return {(n, f.tag): [ins.imm(WINDOW_OPS[ins.op]) for ins in eb.instrs(f) if ins.op in WINDOW_OPS]
                for n in range(eb.entry_count) if not eb.entry(n).empty for f in eb.entry(n).funcs}
    us, other = windows(us_eb), windows(lang_eb)
    out: dict = {}
    for key, txids in us.items():
        pair = other.get(key)
        if pair is not None and len(pair) == len(txids):
            for a, b in zip(txids, pair):
                if a is not None and b is not None:
                    out.setdefault(int(a), int(b))
    if all(a == b for a, b in out.items()):
        out.update({int(t): int(t) for txids in us.values() for t in txids if t is not None})
    return out
SET_MODEL = 0x2F                  # SetModel(model:u16, animset:u8) -- the NPC's model lives in operand 0
TALK_TAG = 3                      # an NPC's _SpeakBTN func tag (the "press to talk" handler)


# --------------------------------------------------------------------------- data ---
@dataclass(frozen=True)
class MesEntry:
    """One parsed ``.mes`` entry. ``text`` is verbatim (tags intact, may hold ``\\n``/``[PAGE]``)."""
    txid: int
    text: str
    tail: Optional[str] = None
    strt: Optional[str] = None


@dataclass(frozen=True)
class DialogueCall:
    """One dialogue-window call decoded from a field's ``.eb``: which entry/func shows which txid (and,
    best-effort for a kit-built NPC, the model + floor position the entry creates itself at)."""
    entry_idx: int
    func_tag: int
    txid: Optional[int]          # None when the text id is an expression (computed at runtime)
    x: Optional[int] = None
    z: Optional[int] = None
    model: Optional[int] = None
    op: int = 0x1F
    flags: Optional[int] = None  # the window flags operand; the 0x80 bit marks a real dialogue box

    @property
    def kind(self) -> str:
        # an NPC's talk handler is func tag 3; everything else (Init / region / code entry) is "scene"
        return "npc" if self.func_tag == TALK_TAG else "scene"

    @property
    def is_system(self) -> bool:
        # real dialogue carries the 0x80 (text-box) flag; flags==0 windows are system/notification overlays
        # (the field's error guard, the "Received item!" popup) -- not conversation.
        return self.flags is not None and not (self.flags & 0x80)


@dataclass
class ViewedLine:
    """One joined, human-viewable line -- what a frontend lists. ``text`` is None when the ``.mes`` had no
    entry for this txid (the call was found but its text couldn't be resolved)."""
    source: str                  # 'npc' / 'event' / 'cutscene' / 'choice' / 'scene' / 'text'
    who: str                     # a human label (the NPC/event name, or "entry 7")
    txid: Optional[int]
    text: Optional[str]
    tail: Optional[str] = None
    pos: Optional[tuple] = None
    entry: Optional[int] = None  # the source .eb entry (for de-duping a line shown from several funcs)
    system: bool = False         # a system/notification window (flags lacking the dialogue-box bit), not dialogue
    model: Optional[int] = None  # the speaking object's model id (for emitting an editable [[npc]] stub)


# ------------------------------------------------------------------- .mes parse ---
# .mes layout (mirrors Memoria's FF9TextTool.ExtractSentense): a stream of `[STRT=a,b]...text...[ENDN]`
# entries whose txid is the entry's 0-based POSITION -- base-game field text carries NO `[TXID=]` tags. An
# optional `[TXID=n]` marker RE-INDEXES the running id (the kit's mod-add trick emits one per line); ids
# increment from there. So we split on `[TXID=` (re-index points), then on `[STRT=` (entries), as the engine
# does. This reads real FF9 field text (index-implicit) AND round-trips the kit's explicit `[TXID=n]` output.
_TAIL_RE = re.compile(r"\[TAIL=([^\]]*)\]")


def _parse_entry(seg: str):
    """One entry from a ``[STRT=`` split segment (``"a,b]<...>text[ENDN]..."``) -> ``(strt, tail, text)``. The
    text is everything after the STRT (and an optional leading TAIL) tag up to ``[ENDN]`` (verbatim -- keeps
    embedded colour/name tags + ``\\n``/``[PAGE]``); a missing ``[ENDN]`` takes the rest of the segment."""
    bracket = seg.find("]")
    if bracket < 0:
        return None
    strt, rest = seg[:bracket], seg[bracket + 1:]
    tail = None
    mt = _TAIL_RE.match(rest)
    if mt:
        tail, rest = mt.group(1), rest[mt.end():]
    end = rest.find("[ENDN]")
    return strt, tail, (rest[:end] if end >= 0 else rest)


def parse_mes(body: str) -> dict:
    """Parse a ``.mes`` block into ``{txid: MesEntry}`` -- the reader the kit never had. Handles BOTH the
    base game's index-implicit entries (txid = position) and the kit's explicit ``[TXID=n]`` re-index form,
    so it reads real FF9 field text AND round-trips :func:`content.text.build_mes` exactly."""
    out: dict = {}
    for bi, block in enumerate(("" if body is None else body).split("[TXID=")):
        idx = 0
        if bi > 0:                                    # a `[TXID=n]` re-index marker -> `n]` then the entries
            end = block.find("]")
            if end < 0:
                continue
            try:
                idx = int(block[:end])
            except ValueError:
                continue
            block = block[end + 1:]
        for seg in block.split("[STRT=")[1:]:         # each `[STRT=` starts one entry; [0] is pre-entry junk
            parsed = _parse_entry(seg)
            if parsed is not None:
                strt, tail, text = parsed
                out[idx] = MesEntry(txid=idx, text=text, tail=tail or None, strt=strt or None)
            idx += 1
    return out


def strip_tags(text: str) -> str:
    """A readable rendering of one line: drop FF9 control tags, render ``[PAGE]`` as a separator, and turn a
    renameable name tag (``[VIVI]``) into its plain code. For a 'clean' preview, not for re-building."""
    if text is None:
        return ""
    t = text.replace("[PAGE]", "\n---\n")

    def _sub(m):
        code = m.group(0)[1:-1].split("=", 1)[0].strip().upper()
        return code.title() if code in _text._NAME_TAGS else ""
    return _text._TAG_RE.sub(_sub, t)


# ----------------------------------------------------------------- .eb scan ---
def _signed16(v: int) -> int:
    return v - 0x10000 if v >= 0x8000 else v


def _var_const(body: bytes, var_index: int):
    """The 2-byte signed const a ``SetVar D9(var_index) = const`` assigns, or None. Pattern (the kit's
    player-clone NPC sets its x at D9(0), z at D9(4)): ``05 D9 <var> 7D <lo> <hi>`` -- mirrors
    :func:`content.npc._find_var_const` but never raises."""
    pat = bytes([0x05, 0xD9, var_index & 0xFF, 0x7D])
    i = body.find(pat)
    if i < 0 or i + len(pat) + 1 >= len(body):
        return None
    j = i + len(pat)
    return _signed16(body[j] | (body[j + 1] << 8))


def _entry_pos_model(eb: EbScript, entry):
    """Best-effort ``(x, z, model)`` an entry's Init (tag-0) func creates itself at. Reliable for kit-built
    NPCs (player-object clones); a real-field NPC that positions itself differently just yields Nones."""
    f0 = entry.func_by_tag(0)
    if f0 is None:
        return None, None, None
    body = eb.data[f0.abs_start:f0.abs_end]
    model = None
    for ins in eb.instrs(f0):
        if ins.op == SET_MODEL:
            model = ins.imm(0)
            break
    return _var_const(body, 0), _var_const(body, 4), model


def scan_dialogue(eb) -> list:
    """Every dialogue-window call in a field's ``.eb``, in entry/func/code order -- a list of
    :class:`DialogueCall`. ``eb`` may be raw bytes or an :class:`EbScript`. NPC talk lines are
    ``func_tag == 3`` (kind 'npc'); event/cutscene/region lines are other tags (kind 'scene')."""
    if isinstance(eb, (bytes, bytearray)):
        eb = EbScript.from_bytes(bytes(eb))
    calls: list = []
    for entry in eb.entries:
        if entry.empty:
            continue
        pos_model = None
        for func in entry.funcs:
            for ins in eb.instrs(func):
                opnd = WINDOW_OPS.get(ins.op)
                if opnd is None:
                    continue
                if pos_model is None:
                    pos_model = _entry_pos_model(eb, entry)
                x, z, model = pos_model
                calls.append(DialogueCall(entry.index, func.tag, ins.imm(opnd), x, z, model, ins.op,
                                          ins.imm(1)))   # operand 1 = window flags (0x80 = dialogue box)
    return calls


# ------------------------------------------------------------------- join ---
def _who(call: DialogueCall, field_label: str) -> str:
    if call.kind == "npc":
        tail = f", model {call.model}" if call.model is not None else ""
        return f"NPC (entry {call.entry_idx}{tail})"
    return f"{field_label} (entry {call.entry_idx}, func {call.func_tag})"


def join(calls, mes_map: dict, *, field_label: str = "field", trust_positions: bool = True) -> list:
    """JOIN decoded ``.eb`` calls (:func:`scan_dialogue`) with parsed ``.mes`` text (:func:`parse_mes`) on
    txid -> ordered :class:`ViewedLine`s (LOSSLESS -- every call, system windows flagged, no de-dup; use
    :func:`present` for the clean reading view). A call whose txid has no ``.mes`` entry keeps ``text=None``.
    ``trust_positions=False`` drops the ``(x,z)`` -- the position heuristic is the kit player-clone's
    ``D9(0)/D9(4)`` convention, which is meaningless on a real field's own NPCs (set it False for those)."""
    out = []
    for c in calls:
        e = mes_map.get(c.txid) if c.txid is not None else None
        pos = (c.x, c.z) if (trust_positions and c.x is not None and c.z is not None) else None
        out.append(ViewedLine(
            source=c.kind, who=_who(c, field_label), txid=c.txid,
            text=(e.text if e else None), tail=(e.tail if e else None),
            pos=pos, entry=c.entry_idx, system=c.is_system, model=c.model))
    return out


def present(lines, *, show_system: bool = False, dedupe: bool = True) -> list:
    """The clean reading view over the lossless :func:`join` output: hide system/notification windows (the
    ``flags=0`` error/'Received item!' overlays) unless ``show_system``, and collapse a line referenced from
    several funcs of the SAME object to one row (preferring its NPC-talk representation over a scene/init
    one). Distinct objects that share a txid stay separate (two NPCs may speak the same line)."""
    rows = [ln for ln in lines if show_system or not ln.system]
    if not dedupe:
        return rows
    out, seen = [], {}
    for ln in rows:
        key = (ln.entry, ln.txid, ln.text)
        if key not in seen:
            seen[key] = len(out)
            out.append(ln)
        elif out[seen[key]].source != "npc" and ln.source == "npc":
            out[seen[key]] = ln                        # prefer the NPC-talk row as the representative
    return out


# ---------------------------------------------------------- read: a mod folder (offline) ---
def _parse_dictionary_patch(path: Path) -> list:
    """The ``FieldScene <id> <area> <mapid> <name> <textid>`` rows of a mod's DictionaryPatch.txt."""
    rows = []
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return rows
    for ln in lines:
        t = ln.split()
        if len(t) >= 6 and t[0] == "FieldScene" and t[1].lstrip("-").isdigit() and t[5].lstrip("-").isdigit():
            rows.append({"id": int(t[1]), "area": t[2], "mapid": t[3], "name": t[4], "textid": int(t[5])})
    return rows


def _match_scene(rows: list, field):
    """Pick the FieldScene row for ``field`` (a numeric id, or a name/mapid substring; case-insensitive)."""
    s = str(field).strip()
    if s.lstrip("-").isdigit():
        fid = int(s)
        return next((r for r in rows if r["id"] == fid), None)
    sl = s.lower()
    exact = [r for r in rows if sl in (r["name"].lower(), r["mapid"].lower())]
    if exact:
        return exact[0]
    sub = [r for r in rows if sl in r["name"].lower() or sl in r["mapid"].lower()]
    return sub[0] if len(sub) == 1 else (None if not sub else sub[0])


def _local_eb_bytes(layout, name: str, lang: str):
    """The ``.eb`` bytes a mod folder holds for a field NAME, trying ``EVT_<NAME>``/``evt_<name>`` then any
    file in the lang dir whose stem contains the name (forked fields keep their original evt name)."""
    d = layout.eventbinary_field_dir / lang
    cands = [f"EVT_{name}.eb.bytes", f"evt_{name.lower()}.eb.bytes"]
    for c in cands:
        p = d / c
        if p.is_file():
            return p.read_bytes()
    if d.is_dir():
        key = name.lower()
        for p in sorted(d.glob("*.eb.bytes")):
            if key in p.name.lower():
                return p.read_bytes()
    return None


def read_local_dialogue(mod_folder, field, lang: str = "us") -> list:
    """Read + join the dialogue of a field in a BUILT mod folder on disk (no game install, no UnityPy) --
    the offline 'view this field's dialogue' path (and the demo: the kit's own ``release/FF9CustomMap`` hut
    shows 'NPC ... -> "I miss you Zidane"'). Resolves the field via the mod's DictionaryPatch."""
    from .config import ModLayout
    layout = ModLayout(Path(mod_folder))
    rows = _parse_dictionary_patch(layout.dictionary_patch)
    if not rows:
        raise FileNotFoundError(f"no FieldScene rows in {layout.dictionary_patch} (is {mod_folder} a built mod?)")
    row = _match_scene(rows, field)
    if row is None:
        names = ", ".join(sorted(r["name"] for r in rows))
        raise FileNotFoundError(f"field {field!r} not in {mod_folder} (have: {names})")
    eb_bytes = _local_eb_bytes(layout, row["name"], lang)
    if eb_bytes is None:
        raise FileNotFoundError(f"no .eb for {row['name']!r} in {layout.eventbinary_field_dir / lang}")
    mes_path = layout.mes_path(lang, row["textid"])
    mes_map = parse_mes(mes_path.read_text(encoding="utf-8", errors="replace")) if mes_path.is_file() else {}
    return join(scan_dialogue(eb_bytes), mes_map, field_label=row["mapid"])


# ------------------------------------------------------- read: a real FF9 field (install) ---
def _resolve_field_id(field) -> int:
    """A field id from a numeric id or a unique FBG-folder substring (e.g. 'alexandria', 'iccv')."""
    from . import extract
    s = str(field).strip()
    if s.lstrip("-").isdigit():
        return int(s)
    sl = s.lower()
    hits = sorted(fid for fid, folder in extract.ID_TO_FBG.items() if sl in folder)
    if not hits:
        raise FileNotFoundError(f"no field id or FBG folder matches {field!r}. Try: ff9mapkit list-fields {sl}")
    if len(hits) > 1:
        raise ValueError(f"{field!r} matches {len(hits)} fields; pass an id or a more specific name "
                         f"(e.g. {hits[:6]}).")
    return hits[0]


_MES_NAME_RE = re.compile(r"^(\d+)\.mes$", re.I)


def _resources_assets(game=None):
    """The resources.assets that holds the base ``<n>.mes`` field/battle text (x64 build, else flat)."""
    from .config import find_game_path
    g = find_game_path(game)
    for cand in (g / "x64" / "FF9_Data" / "resources.assets", g / "FF9_Data" / "resources.assets"):
        if cand.exists():
            return cand
    return None


# THE ENGINE ADDRESSES A FIELD TEXT BLOCK BY RESOURCE PATH, NEVER BY CONTENT: FF9TextTool loads
# "EmbeddedAsset/Text/<LANG>/Field/<block>.mes" through Resources.Load, and the ResourceManager's m_Container
# (in mainData; its PPtrs resolve into resources.assets) maps that path to one TextAsset. Measured on the
# install: every `<n>.mes` TextAsset in resources.assets is claimed by some container path (0 of 4383
# unclaimed), and all 64 real field blocks ship all 7 languages. us and uk are DIFFERENT assets in every one
# of them (Theater/Theatre, favor/favour, ...), which a stopword score can't tell apart: it handed both
# English locales the SAME body in all 64 blocks (the UK copy to us in 35, the US copy to uk in 29). So the
# path is the pick, as battle.extract._read_battle_text already does for battle text; the content scores
# below are only the fallback for an install whose ResourceManager can't be read.
_FIELD_MES_PATH_RE = re.compile(r"^embeddedasset/text/([a-z]+)/field/(\d+)\.mes$")

# FALLBACK ONLY. Common function words per language -- the signal for picking a language among the name-
# scanned copies of a `<zone>.mes` when there is no resource path (they share entry indices, so coverage
# can't tell them apart). Raw letter counts DON'T work (German/French are wordier than English and would win
# on length); whole-word stopword hits separate them cleanly. They can NOT split us from uk -- see
# _EN_SPELLINGS for that.
_STOPWORDS = {
    "en": ("the", "you", "and", "to", "of", "is", "it", "that", "have", "with", "this", "what", "your",
           "are", "for", "but", "was", "not", "they", "here", "there", "will", "don't", "i'm", "we"),
    "fr": ("le", "la", "les", "je", "ne", "pas", "vous", "est", "une", "des", "que", "qui", "pour", "tu",
           "il", "ce", "mais", "c'est", "moi", "tout"),
    "it": ("che", "di", "non", "il", "per", "sono", "una", "gli", "sei", "ho", "ti", "mi", "questo",
           "come", "qui", "ma", "anche", "siamo"),
    "es": ("que", "el", "los", "las", "una", "por", "con", "esto", "eres", "pero", "como", "para", "tu",
           "muy", "aqui", "esta", "soy"),
    "de": ("der", "die", "das", "und", "ist", "nicht", "ein", "ich", "zu", "es", "mit", "du", "war",
           "sein", "wir", "aber", "auch", "hier", "wie"),
}
# kit lang code -> stopword set (uk==us==en; gr is German)
_LANG_ALIAS = {"us": "en", "uk": "en", "gr": "de", "fr": "fr", "it": "it", "es": "es"}
_WORD_RE = re.compile(r"[a-zàâäçéèêëîïôûùüöñ']+")
# FALLBACK ONLY: (US, UK) spellings -- the most frequent single-word swaps measured between the us and uk copies
# of the 64 real field blocks. The net US-minus-UK count ranks the us copy strictly above the uk copy in all 64.
_EN_SPELLINGS = (("theater", "theatre"), ("favor", "favour"), ("favorite", "favourite"), ("armor", "armour"),
                 ("color", "colour"), ("honorable", "honourable"), ("honor", "honour"), ("rumor", "rumour"),
                 ("rumors", "rumours"), ("harbor", "harbour"), ("apologize", "apologise"), ("realize", "realise"),
                 ("realized", "realised"), ("traveling", "travelling"), ("center", "centre"),
                 ("defense", "defence"), ("civilization", "civilisation"), ("judgment", "judgement"),
                 ("savior", "saviour"), ("mommy", "mummy"))
_US_WORDS = frozenset(us for us, _uk in _EN_SPELLINGS)
_UK_WORDS = frozenset(uk for _us, uk in _EN_SPELLINGS)


def _lang_score(text: str, lang: str) -> int:
    """A 'is this block the requested language' score, to disambiguate the per-language copies of a
    ``<zone>.mes`` when there is no resource path (FALLBACK -- see :func:`_text_blocks`). ``jp`` = the CJK
    block; every other language is picked by how many of its common function words (the/und/que/...) appear
    as whole words. Best-effort but reliably separates English from German/French/Italian/Spanish on real
    field text; us and uk score ALIKE (see :func:`_scored_block_bodies`)."""
    cjk = sum(1 for c in text if "぀" <= c <= "鿿")
    if lang == "jp":
        return cjk
    sw = set(_STOPWORDS.get(_LANG_ALIAS.get(lang, "en"), _STOPWORDS["en"]))
    hits = sum(1 for w in _WORD_RE.findall(text.lower()) if w in sw)
    return hits - 3 * cjk                              # a CJK block is never a romance/germanic match


def _us_spelling(text: str) -> int:
    """Net US-minus-UK spelling count (FALLBACK only): above 0 reads as the us copy, below 0 as the uk one."""
    words = _WORD_RE.findall(text.lower())
    return sum(w in _US_WORDS for w in words) - sum(w in _UK_WORDS for w in words)


def _scored_block_bodies(raws, block, *, warn: bool = True) -> dict:
    """FALLBACK only (no resource paths): assign the name-scanned copies of ONE ``<block>.mes`` to languages by
    CONTENT -> ``{lang: body}``. Each language takes its best :func:`_lang_score`; but the stopwords score the
    us and uk copies alike (both would take the same one), so the block's two strongest DISTINCT English
    copies (a battle ``<n>.mes`` sharing the name scores far lower) are then split by spelling
    (:data:`_EN_SPELLINGS`). When the spelling can't split them either, the two locales share one copy -- and
    ``warn`` says so on stderr rather than let it pass silently."""
    from .config import LANGS
    # the real per-language blocks, not padding stubs; each distinct copy scored ONCE for every language
    real = list(dict.fromkeys(r for r in raws if len(r) > 1000) or dict.fromkeys(r for r in raws if r))
    score = {r: {L: _lang_score(r, L) for L in LANGS} for r in real}
    out: dict = {}
    for L in LANGS:
        best = max(real, key=lambda r: score[r][L], default=None)
        if best:
            out[L] = best
    english = sorted((r for r in real if max(score[r], key=score[r].get) in ("us", "uk")),
                     key=lambda r: score[r]["us"], reverse=True)[:2]
    if len(english) == 2:
        us, uk = sorted(english, key=_us_spelling, reverse=True)
        if _us_spelling(us) > _us_spelling(uk):
            out["us"], out["uk"] = us, uk
        elif warn:
            import sys
            print(f"warning: text block {block}: the install's resource paths are unreadable and the "
                  f"{len(english)} English copies can't be told apart by spelling -- us and uk get the SAME "
                  f"copy, so one of them ships the other locale's text", file=sys.stderr)
    return out


_MES_PATH_INDEX: dict = {}   # {resources.assets path: {block: {lang: raw .mes body}}} -- read ONCE, reused


def _mes_path_index(game=None) -> Optional[dict]:
    """``{block: {lang: raw .mes body}}`` for every FIELD text block, keyed by the resource path the engine
    loads it by (``embeddedasset/text/<lang>/field/<block>.mes``) -- the exact per-language asset, no guessing.
    One mainData + resources.assets load (a fraction of :func:`_mes_index`'s full typetree scan), cached by
    path. ``None`` -- the ONLY case the content-scored fallback runs -- when the install, UnityPy or the
    ResourceManager can't be read; like :func:`_mes_index`, a missing install is honored on every call."""
    from . import extract
    ra = _resources_assets(game)
    if ra is None:
        return None
    key = str(ra)
    cached = _MES_PATH_INDEX.get(key)
    if cached is not None:
        return cached
    idx: dict = {}
    try:
        UnityPy = extract._unitypy()
        env = UnityPy.load(str(ra.parent / "mainData"), key)   # mainData + resources.assets so the PPtrs resolve
        rm = next((o.read() for o in env.objects if o.type.name == "ResourceManager"), None)
        for path, ptr in (rm.m_Container if rm is not None else ()):
            m = _FIELD_MES_PATH_RE.match(str(path).lower())
            if m:
                body = extract._raw_bytes(ptr.read())
                idx.setdefault(int(m.group(2)), {})[m.group(1)] = body.decode("utf-8", "replace") if body else ""
    except Exception:                                  # noqa: BLE001 -- all or nothing: a partial index would
        return None                                    # silently drop a language, so fall back whole instead
    if not idx:
        return None
    _MES_PATH_INDEX[key] = idx
    return idx


def _text_blocks(game=None, zone_id: Optional[int] = None) -> dict:
    """``{block: {lang: raw .mes body}}`` -- just the block ``zone_id`` (``{}`` when the install has no such
    field block), or every field block when ``zone_id`` is None. The ONE place a language is resolved: by
    resource path (:func:`_mes_path_index`) whenever the install's ResourceManager reads -- each language its
    own asset, and a language a block doesn't ship is simply absent, never another language's copy. Only
    without it, the content-scored fallback over :func:`_mes_index` (:func:`_scored_block_bodies`)."""
    pidx = _mes_path_index(game)
    if pidx is not None:
        if zone_id is None:
            return pidx
        bodies = pidx.get(int(zone_id))
        return {int(zone_id): bodies} if bodies else {}
    idx = _mes_index(game)
    zones = idx if zone_id is None else {z: idx[z] for z in (int(zone_id),) if z in idx}
    return {z: _scored_block_bodies(raws, z, warn=zone_id is not None) for z, raws in zones.items()}


_MES_INDEX: dict = {}    # {resources.assets path: {zone_id: [raw .mes body, ...]}} -- scanned ONCE, reused


def _mes_index(game=None) -> dict:
    """``{zone_id: [raw .mes body, ...]}`` from resources.assets, scanned ONCE and cached by path. FALLBACK
    only (:func:`_text_blocks`): it is keyed by TextAsset NAME, which carries no language (and battle text
    shares the bare ``<n>.mes`` names), so the copies must be told apart by content.

    Reading every TextAsset's typetree out of resources.assets is the dominant cost of a verbatim fork's
    text carry (~half the wall time), and `import-chain` paid it afresh for every language of every member.
    Building this index once turns each later lookup -- any language, any of a chain's ~80 members -- into a
    dict lookup instead of a full UnityPy scan. ``{}`` when the install/UnityPy can't be read; a ``None``
    resources.assets is honored on EVERY call (checked before the cache), so a missing install isn't masked
    by a prior successful build."""
    from . import extract
    ra = _resources_assets(game)
    if ra is None:
        return {}
    key = str(ra)
    cached = _MES_INDEX.get(key)
    if cached is not None:
        return cached
    idx: dict = {}
    try:
        UnityPy = extract._unitypy()
        env = UnityPy.load(key)
    except Exception:                                  # noqa: BLE001 -- missing UnityPy / unreadable asset
        return {}
    for o in env.objects:
        if o.type.name != "TextAsset":
            continue
        try:
            d = o.read()
            m = _MES_NAME_RE.match(getattr(d, "m_Name", "") or "")
            if not m:
                continue
            body = extract._raw_bytes(d)
            idx.setdefault(int(m.group(1)), []).append(body.decode("utf-8", "replace") if body else "")
        except Exception:                              # noqa: BLE001 -- skip an unreadable block
            continue
    _MES_INDEX[key] = idx
    return idx


def _field_text_blocks(want_txids, lang: str, game=None, zone_id: Optional[int] = None) -> list:
    """Sorted candidate ``.mes`` blocks for a field in ``lang``: ``(coverage, lang_score, raw_body,
    {txid: MesEntry})``, best first. A field's text file is ``<zone-id>.mes`` (named by the field's text-zone
    id, not its map id). With ``zone_id`` it is that block's ``lang`` copy (at most one candidate); otherwise
    every block's ``lang`` copy, ranked by how well it covers ``want_txids`` (a field references a contiguous
    range, so the best-overlap block is its own). The LANGUAGE is resolved per block by :func:`_text_blocks`
    (the resource path), never by this ranking. Returns ``[]`` -- never raises. Backs :func:`_load_field_text`."""
    want = set(t for t in (want_txids or []) if t is not None)
    cands = []                                         # (coverage, lang_score, raw, parsed)
    for bodies in _text_blocks(game, zone_id).values():
        raw = bodies.get(lang)
        if not raw:
            continue
        parsed = parse_mes(raw)
        cov = len(want & set(parsed)) if want else len(parsed)
        if zone_id is None and want and cov == 0:      # auto-detect: ignore blocks that share no txid at all
            continue
        cands.append((cov, _lang_score(raw, lang), raw, parsed))
    cands.sort(key=lambda c: (c[0], c[1]), reverse=True)   # best coverage, then best language match
    return cands


def _load_field_text(want_txids, lang: str, game=None, zone_id: Optional[int] = None) -> dict:
    """Best-effort ``{txid: MesEntry}`` for a real field's text, read live from the install. Returns ``{}``
    when nothing resolves, so the caller still shows the decoded calls. See :func:`_field_text_blocks`."""
    cands = _field_text_blocks(want_txids, lang, game=game, zone_id=zone_id)
    return cands[0][3] if cands else {}


def extract_field_mes(field, lang: str = "us", game=None, zone_id: Optional[int] = None) -> Optional[str]:
    """The donor field's WHOLE ``.mes`` text body for ``lang`` -- to ship VERBATIM with a verbatim-`.eb` fork
    (docs/FORK_FIDELITY.md) so its index-based txids resolve into it directly (no remap, unlike `--carry-text`
    which appends to authored text). Picks the block via the engine's field-id -> text-block table
    (``EVENT_ID_TO_MES``) and the language by that block's resource path (:func:`_text_blocks`). Returns
    ``None`` -- never raises -- when the install/UnityPy can't read it or the block ships no ``lang`` copy."""
    return extract_field_mes_all_langs(field, game=game, zone_id=zone_id).get(lang)


def extract_field_mes_all_langs(field, game=None, zone_id: Optional[int] = None) -> dict:
    """``{lang: body}`` for EVERY language at once -- the verbatim fork's text carry, and the single path
    :func:`extract_field_mes` reads through (so the two can't disagree). Each language is its OWN asset, the
    one the engine loads by resource path (:func:`_text_blocks`): us and uk are different text in every real
    block, and a fork that shipped one as the other overwrote that locale's dialogue. One cached index serves
    every language of every member of an import-chain. Returns only the languages that resolve to a non-empty
    body."""
    from ._fieldtext import EVENT_ID_TO_MES
    from .config import LANGS
    fid = _resolve_field_id(field)
    if zone_id is None:
        zone_id = EVENT_ID_TO_MES.get(fid)
    if zone_id is None:
        return {}
    bodies = _text_blocks(game, zone_id).get(int(zone_id), {})
    return {L: bodies[L] for L in LANGS if bodies.get(L)}


def read_field_dialogue(field, lang: str = "us", game=None, zone_id: Optional[int] = None) -> list:
    """Read + join a REAL FF9 field's dialogue, live from the install (needs UnityPy). Decodes the field's
    ``.eb`` for its dialogue calls and resolves the text block ``<zone_id>.mes`` -- ``zone_id`` defaults to
    the engine's own field-map-id -> text-id table (:data:`_fieldtext.EVENT_ID_TO_MES`, i.e. Memoria's
    ``eventIDToMESID``), so the RIGHT block + language is read (txids are 0-based positions every field's text
    shares, so they can't pick the block). Unresolved text stays ``None`` (the calls + txids still show). This
    is the 'import a real field's dialogue to prove plausibility' path."""
    from . import extract
    from ._fieldtext import EVENT_ID_TO_MES
    fid = _resolve_field_id(field)
    eb_bytes = extract.EventBundle(game=game, lang=lang).eb_for_id(fid)
    if eb_bytes is None:
        raise FileNotFoundError(f"no field event script for {field!r} (id {fid}) -- a world/special field?")
    calls = scan_dialogue(eb_bytes)
    txids = [c.txid for c in calls]
    if zone_id is None:                                # the AUTHORITATIVE field -> text-block id (the engine's
        zone_id = EVENT_ID_TO_MES.get(fid)            # own eventIDToMESID); txids alone can't pick the block
    mes_map = _load_field_text(txids, lang, game=game, zone_id=zone_id)
    folder = extract.ID_TO_FBG.get(fid, str(fid))
    # real fields don't use the kit's D9(0)/D9(4) spawn convention -> the (x,z) heuristic is noise here
    return join(calls, mes_map, field_label=folder, trust_positions=False)


def text_source_status(game=None) -> str:
    """A one-line reason the live ``<zone>.mes`` text source can't be read -- the diagnostic
    ``dialogue-import`` prints when a real field's lines come back unresolved. Distinguishes the two
    install/dependency failure modes that make ALL text unresolvable (``UnityPy`` not installed, or the
    game install / ``resources.assets`` not found) from a healthy source. Returns ``"ok"`` when the source
    looks readable -- in which case unresolved txids just mean the field's own ``.mes`` block didn't cover
    them (try ``--zone-id``). Never raises (so the caller can always print it)."""
    from . import extract
    try:
        extract._unitypy()
    except Exception:                                  # noqa: BLE001 -- ImportError/RuntimeError = not installed
        return "UnityPy is not installed (pip install UnityPy), so live game text can't be read"
    try:
        ra = _resources_assets(game)
    except Exception:                                  # noqa: BLE001 -- find_game_path raises if no install
        ra = None
    if ra is None:
        return "the game install (resources.assets) wasn't found -- pass --game <FF9 folder>"
    return "ok"


# ---------------------------------------------------------- read: an authored field.toml ---
def _iter_txids(obj, prefix=""):
    """Yield ``(label, txid)`` for every int leaf in a collect_text txid map (dict/list, possibly nested --
    a choice maps its prompt + per-option reply ids)."""
    if isinstance(obj, dict):
        items = obj.items()
    elif isinstance(obj, (list, tuple)):
        items = enumerate(obj)
    else:
        return
    for k, v in items:
        lbl = f"{prefix}{k}"
        if isinstance(v, int):
            yield lbl, v
        else:
            yield from _iter_txids(v, prefix=f"{lbl}.")


def project_dialogue(project) -> list:
    """The authored dialogue of a loaded ``field.toml`` (a ``build.FieldProject``), as ordered
    :class:`ViewedLine`s with the FINAL wrapped text -- so the viewer/editor shows exactly what ships. Built
    by running the unchanged :func:`build.collect_text` and parsing its ``.mes`` back, so it can never drift
    from the real build output."""
    from . import build as _build
    (mes_body, npc_txids, ev_txids, cs_txids, ch_txids, oe_txids, _ate_txids, _chest_txids, _gw_txids,
     _coop_txids, _savepoint_txids, _behavior_txids, _numinput_txids) = _build.collect_text(project)
    mes = parse_mes(mes_body)
    raw = getattr(project, "raw", {}) or {}
    npcs, events = raw.get("npc", []), raw.get("event", [])

    label: dict = {}                                   # txid -> (source, who)
    for k, t in _iter_txids(npc_txids):
        i = int(str(k).split(".")[0]) if str(k).split(".")[0].isdigit() else None
        label.setdefault(t, ("npc", _name(npcs, i, f"NPC #{k}")))
    for k, t in _iter_txids(ev_txids):
        i = int(str(k).split(".")[0]) if str(k).split(".")[0].isdigit() else None
        label.setdefault(t, ("event", _name(events, i, f"event #{k}")))
    for k, t in _iter_txids(cs_txids):
        label.setdefault(t, ("cutscene", f"cutscene say {k}"))
    for k, t in _iter_txids(ch_txids):
        label.setdefault(t, ("choice", f"choice {k}"))
    for k, t in _iter_txids(oe_txids):
        label.setdefault(t, ("on_entry", f"on_entry {k}"))

    out = []
    for txid in sorted(mes):
        src, who = label.get(txid, ("text", f"txid {txid}"))
        e = mes[txid]
        out.append(ViewedLine(src, who, txid, e.text, e.tail, None))
    return out


def _name(lst, i, fallback):
    if i is not None and isinstance(lst, list) and 0 <= i < len(lst):
        return lst[i].get("name") or fallback
    return fallback


# ----------------------------------------------------- read: a whole campaign ---
@dataclass
class FieldDialogue:
    """One member field's authored dialogue, for the campaign-wide review. ``error`` is set (and ``lines``
    is empty) when that member's field.toml couldn't be loaded -- a broken member never aborts the review."""
    label: str
    lines: list = _dc_field(default_factory=list)   # ViewedLine
    error: Optional[str] = None


def campaign_dialogue(members) -> list:
    """The authored dialogue of every member of a campaign, in member order. ``members`` is an iterable of
    ``(label, project_or_None, error_or_None)`` -- the caller resolves the campaign.toml to loaded
    ``FieldProject``s (keeping the path/sandbox logic out of the spine); this just runs the unchanged
    :func:`project_dialogue` per field, so the campaign view can never drift from the single-field one.
    Returns one :class:`FieldDialogue` per member (a load failure becomes an ``error`` row, not an abort)."""
    out = []
    for label, project, err in members:
        if err or project is None:
            out.append(FieldDialogue(label, [], err or "could not load"))
        else:
            out.append(FieldDialogue(label, project_dialogue(project)))
    return out


# ----------------------------------------------------- editable refs (for the GUI) ---
@dataclass(frozen=True)
class TextRef:
    """A pointer to ONE editable dialogue line in a field.toml's data, so a UI can list + edit every line
    in one place without knowing the section shapes. ``path`` locates the text value; ``speaker_path`` /
    ``tail_path`` (when present) locate its sibling speaker name + window tail. The dialogue editor renders
    one of these per row."""
    section: str                 # 'npc' / 'event' / 'choice' / 'reply' / 'cutscene'
    label: str
    path: tuple
    speaker_path: Optional[tuple] = None
    tail_path: Optional[tuple] = None


def collect_text_refs(data: dict) -> list:
    """Every editable dialogue line in a field.toml ``data`` dict, in author order -- NPC lines, event
    messages, choice prompts + per-option replies, and cutscene ``say`` steps. The unified list the
    dialogue editor edits (placement/structure stays the Logic Editor's; this owns the WORDS)."""
    refs: list = []
    for i, n in enumerate(data.get("npc", []) or []):
        if "dialogue" in n:
            refs.append(TextRef("npc", f"NPC: {n.get('name') or '#' + str(i)}", ("npc", i, "dialogue"),
                                ("npc", i, "speaker"), ("npc", i, "tail")))
    for i, e in enumerate(data.get("event", []) or []):
        if "message" in e:
            refs.append(TextRef("event", f"Event: {e.get('name') or '#' + str(i)}", ("event", i, "message"),
                                ("event", i, "speaker"), ("event", i, "tail")))
    for i, c in enumerate(data.get("choice", []) or []):
        who = c.get("npc") or ("zone" if "zone" in c else "#" + str(i))
        if "prompt" in c:
            refs.append(TextRef("choice", f"Choice {who}: prompt", ("choice", i, "prompt"),
                                ("choice", i, "speaker"), ("choice", i, "tail")))
        for j, o in enumerate(c.get("options", []) or []):
            refs.append(TextRef("reply", f"Choice {who}: reply to “{o.get('text') or '#' + str(j)}”",
                                ("choice", i, "options", j, "reply")))
    cs = data.get("cutscene")
    if isinstance(cs, dict):                       # the legacy [cutscene] singleton (path has no block index)
        for k, st in enumerate(cs.get("steps", []) or []):
            if "say" in st:
                refs.append(TextRef("cutscene", f"Cutscene: say #{k}", ("cutscene", "steps", k, "say")))
    elif isinstance(cs, list):                     # the [[cutscene]] dispatch -- one ref set per block
        for b, blk in enumerate(cs):
            if not isinstance(blk, dict):
                continue
            for k, st in enumerate(blk.get("steps", []) or []):
                if "say" in st:
                    refs.append(TextRef("cutscene", f"Cutscene #{b}: say #{k}",
                                        ("cutscene", b, "steps", k, "say")))
    for k, h in enumerate(data.get("on_entry", []) or []):
        if isinstance(h, dict) and "message" in h:
            refs.append(TextRef("on_entry", f"On-entry beat #{k}", ("on_entry", k, "message"),
                                ("on_entry", k, "speaker"), ("on_entry", k, "tail")))
    return refs


def get_text(data: dict, path: tuple):
    """The value at ``path`` (a collect_text_refs path) in ``data``, or None if any step is missing."""
    cur = data
    for k in path:
        if isinstance(cur, dict):
            cur = cur.get(k)
        elif isinstance(cur, list) and isinstance(k, int) and 0 <= k < len(cur):
            cur = cur[k]
        else:
            return None
    return cur


def set_text(data: dict, path: tuple, value) -> bool:
    """Set (or, for an empty/None ``value``, REMOVE) the dict-keyed leaf at ``path``. Intermediate list/dict
    steps must already exist (they do for a collect_text_refs path -- only the final key may be absent, e.g.
    adding a ``speaker``/``reply``). Returns True on success."""
    cur = data
    for k in path[:-1]:
        if isinstance(cur, dict):
            cur = cur.get(k)
        elif isinstance(cur, list) and isinstance(k, int) and 0 <= k < len(cur):
            cur = cur[k]
        else:
            return False
        if cur is None:
            return False
    last = path[-1]
    if not isinstance(cur, dict):
        return False
    if value is None or value == "":
        cur.pop(last, None)
    else:
        cur[last] = value
    return True


# ------------------------------------------------------------------- formatting ---
def wrap_preview(text: str, width=None) -> str:
    """How a line breaks on the FF9 screen (the proportional approximation -- see content.text). Reuses the
    exact build-time wrapper so the preview matches what ships."""
    return _text.wrap_text(text or "", width if width is not None else _text.DEFAULT_WRAP_WIDTH)[0]


def overflow(text: str, width=None) -> list:
    """Final wrapped lines that still exceed ``width`` -- an unbreakable over-wide word. Empty = it fits."""
    return _text.overflow_lines(text or "", width if width is not None else _text.DEFAULT_WRAP_WIDTH)


def flag_overflow(lines, width=None) -> list:
    """The :class:`ViewedLine`s whose final wrapped text still overflows the window (an unbreakable wide
    word) -- the 'check this in-game' set, shared by the single-field and campaign dialogue reviews."""
    return [ln for ln in lines if ln.text and overflow(ln.text, width)]


def format_lines(lines, *, clean: bool = False, show_system: bool = False, dedupe: bool = True) -> str:
    """Render :class:`ViewedLine`s as a readable block (the CLI viewer's output), through :func:`present`
    (hide system windows + de-dupe by default; ``show_system`` / ``dedupe=False`` give the raw view).
    ``clean=True`` strips FF9 control tags from the text for a plain read; otherwise tags are kept verbatim."""
    out = []
    for ln in present(lines, show_system=show_system, dedupe=dedupe):
        meta = []
        meta.append(f"txid {ln.txid}" if ln.txid is not None else "txid <expr>")
        if ln.tail:
            meta.append(f"tail {ln.tail}")
        if ln.pos:
            meta.append(f"@ {ln.pos[0]}, {ln.pos[1]}")
        if ln.system:
            meta.append("system")
        out.append(f"[{ln.source}] {ln.who}   ({', '.join(meta)})")
        if ln.text is None:
            out.append("    (text not resolved)")
        else:
            shown = strip_tags(ln.text) if clean else ln.text
            out.extend("    " + part for part in shown.split("\n"))
        out.append("")
    return "\n".join(out).rstrip() + "\n"


# --------------------------------------------------- editable [[npc]] stubs (import --dialogue) ---
def _toml_str(s: str) -> str:
    """A TOML basic-string literal (escape backslash + quote; the value is single-line by the time it's here)."""
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _npc_model_ref(model_id) -> Optional[str]:
    """The GEO model NAME for a real NPC's model id IF it renders as a field NPC (so the kit auto-resolves its
    anims), else None -> the stub falls back to a safe preset. Keeps an emitted stub buildable as-is."""
    if model_id is None:
        return None
    try:
        from . import catalog as _cat
        m = _cat.model(model_id)
        if m and getattr(m, "field", False) and _cat.npc_anims(m.id):
            return m.name
    except Exception:                                  # noqa: BLE001 -- a catalog hiccup -> preset fallback
        pass
    return None


def npc_stub_toml(lines, *, field_ref: str = "this field", commented: bool = True) -> str:
    """Emit a real field's NPC dialogue as editable ``[[npc]]`` blocks for the ``import --dialogue``
    re-authoring workflow: one block per distinct NPC-talk line -- a placeholder name, the real model (by
    GEO name when it renders as a field NPC, else a ``vivi`` preset), the line as clean editable text (tags
    stripped, single line -- the kit re-wraps at build), and a ``pos = [0, 0]`` placeholder.

    ``commented=True`` (the default the importer uses) prefixes every block line with ``# `` so they do NOT
    duplicate the field's verbatim-carried ``[[object]]`` NPCs nor stack live at the origin -- they're a
    ready-to-use re-authoring reference the author uncomments + edits selectively. ``commented=False`` emits
    live blocks (what the GUI's deliberate 'Insert NPC stubs' uses)."""
    npcs = [ln for ln in present(lines) if ln.source == "npc" and ln.text]
    out = [
        f"# === Dialogue imported from {field_ref} ({'editable [[npc]] stubs, COMMENTED' if commented else 'editable [[npc]] stubs'}) ===",
        "# Each block is one real NPC line as a ready [[npc]] -- a starting point for RE-AUTHORING this",
        "# field's script. They PARALLEL the verbatim-carried [[object]] NPCs (object-carry renders those;",
        "# their original text isn't shipped). To use one: " + ("uncomment its lines, " if commented else "")
        + "reposition (pos), tweak the model/preset, rewrite",
        "# the text -- and remove the matching [[object]] if you're replacing it. Full script (tags intact):",
        f"#   ff9mapkit dialogue-import {field_ref}",
    ]
    pre = "# " if commented else ""
    for i, ln in enumerate(npcs):
        txt = " ".join(strip_tags(ln.text).split())    # clean + single-line so the kit re-wraps it
        mref = _npc_model_ref(ln.model)
        out.append("")
        out += [pre + b for b in ("[[npc]]", f'name = "imported_{i}"',
                                  (f"model = {_toml_str(mref)}" if mref else 'preset = "vivi"'),
                                  f"dialogue = {_toml_str(txt)}", "pos = [0, 0]")]
    return "\n".join(out) + "\n"
