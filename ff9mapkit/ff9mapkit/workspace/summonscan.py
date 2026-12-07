"""The Summons tab's Qt-free half: what a stock effect container holds, and the spec an edit saves.

Everything the tab shows is DERIVED here, in memory, from one container read out of the user's own
install -- the texture pages ``summon-reskin export-art`` can decode, the palette rows ``summon-reskin
scaffold`` declares, the camera shots ``summon-rescore read`` prints -- through the kit's own decoders
(:mod:`ff9mapkit.summons.reskin` / ``repaint`` / ``camera``). Nothing in this module writes a file
except :func:`save_spec`, and that writes a spec: a hash and a list of numbers, never a stock byte.

Three things this module is built around:

* **The container bytes stay in memory.** A fresh CLI process pays the install read and the scenery
  derivation on every verb (4 to 10 seconds); :class:`Loaded` holds the bytes, so a rebuild on a knob
  move is the kit's own :func:`ff9mapkit.summons.repaint.build_spec` on bytes already read (about
  0.05 s) and the pages are re-coloured from the container that build returned.
* **The build reads the text Save would write.** :func:`build` parses :func:`spec_text`'s own output
  and hands THAT to the kit, so the sha256 the tab shows is the sha256 ``summon-reskin plan`` prints
  for the saved file by construction, not by two code paths agreeing.
* **No gate lives here.** A refusal is whatever the kit raised, passed on as it was worded. The only
  thing this module declines to do itself is open or overwrite a spec that carries tables the tab does
  not edit (texel rows, an orthogonality table), because saving would silently drop them.
"""
from __future__ import annotations

import hashlib
import json
import re
import struct
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

#: the eidolons, as Memoria's ``SpecialEffect`` enum spells them. The summon LIST is derived from the
#: generated names table through these stems (``Ramuh__Full``, ``Carbuncle_Ruby__Short``), never from
#: a table of ids: a renumbered enum would move an id table silently and cannot move this.
EIDOLONS = ("Shiva", "Ifrit", "Ramuh", "Atomos", "Odin", "Leviathan", "Bahamut", "Ark", "Carbuncle",
            "Fenrir", "Phoenix", "Madeen")
_SUMMON_RE = re.compile(r"^(%s)(_[A-Za-z]+)*__(Full|Short)$" % "|".join(EIDOLONS))
#: summon cinematics the ``__Full`` / ``__Short`` spelling does not cover
_SUMMON_EXTRA = ("Phoenix_Rebirth_Flame",)

#: the suffix the CLI resolves ``--ef N`` to (``ef186_reskin.toml``)
SPEC_SUFFIX = "reskin"


class SummonScanError(RuntimeError):
    """This module's own refusals: a spec the tab cannot carry, a file it will not overwrite."""


# ================================================================================ the effect list
@dataclass(frozen=True)
class EffectRow:
    id: int
    raw: str                      # the enum's spelling, verbatim
    title: str                    # "Ramuh (full)"
    summon: bool

    @property
    def label(self) -> str:
        return "%s  ·  ef%03d" % (self.title, self.id)

    @property
    def haystack(self) -> str:
        return ("%s %s ef%03d %d" % (self.title, self.raw, self.id, self.id)).lower()


def is_summon(raw: str) -> bool:
    return bool(_SUMMON_RE.match(raw or "")) or raw in _SUMMON_EXTRA


def effect_rows() -> List[EffectRow]:
    """Every NAMED effect id, summons flagged. Reads the packaged names table only -- no install."""
    from .. import soundcat
    from .._effectnames import EFFECT_NAMES
    rows = [EffectRow(int(i), n, soundcat.effect_title(n), is_summon(n))
            for i, n in EFFECT_NAMES.items() if not str(n).startswith("Unused_")]
    rows.sort(key=lambda r: (r.title.lower(), r.id))
    return rows


def default_spec_name(effect: int) -> str:
    return "ef%03d_%s.toml" % (int(effect), SPEC_SUFFIX)


# ================================================================================ one loaded effect
@dataclass
class PageView:
    """One decodable page, as the bytes a picture is made of -- never a file."""
    name: str
    kind: str                     # "creature" | "scenery"
    w: int
    h: int
    bpp: int
    palette_name: str             # "" at 15bpp (the texels are the colour)
    clut_offset: Optional[int]
    clut_entries: Optional[int]
    indices: bytes = field(default=b"", repr=False)    # one byte per texel (4/8bpp)
    rgba: bytes = field(default=b"", repr=False)       # RGBA8888 (15bpp direct)

    @property
    def direct(self) -> bool:
        return self.bpp == 15

    @property
    def caption(self) -> str:
        return "%s  %dx%d  %dbpp" % (self.name, self.w, self.h, self.bpp)


@dataclass
class PaletteStat:
    """One declared palette row with the measurements the scaffold prints beside its knobs."""
    name: str
    alias: str
    entries: int
    bpp: int
    vram: Tuple[int, int]
    offset: int
    shared: bool
    shared_reason: str
    slot: int
    hazard: str                   # "" | "multi-writer" | "dual-depth" | both
    words: Tuple[int, ...] = field(default=(), repr=False)
    live: int = 0
    mean_h: float = 0.0
    mean_s: float = 0.0
    mean_v: float = 0.0
    peak: int = 0

    @property
    def headroom(self) -> int:
        return 31 - self.peak

    @property
    def creature(self) -> bool:
        return self.slot < 0

    @property
    def facts(self) -> str:
        return ("%d entries, %dbpp, VRAM (%d,%d)  ·  %d live, mean H %.1f S %.2f V %.2f  ·  "
                "peak %d/31, headroom %d"
                % (self.entries, self.bpp, self.vram[0], self.vram[1], self.live, self.mean_h,
                   self.mean_s, self.mean_v, self.peak, self.headroom))


@dataclass
class ShotView:
    """One statically resolved camera shot: where it fires, how long it runs, its focal keyframes."""
    letter: str
    kind: str
    slot: int
    subfile: int
    seq_tick: int
    span: int
    n_sequences: int
    alternates_differ: bool
    n_keyframes: int
    focal: Tuple[Tuple[int, int, int], ...]        # (local frame, H, duration)
    moves: Tuple[Tuple[int, int, str], ...]        # (local frame, duration, ease) -- camera moves
    cuts: int

    @property
    def head(self) -> str:
        tracks = ""
        if self.n_sequences > 1:
            tracks = "  ·  %d tracks%s" % (self.n_sequences,
                                            " (they DIFFER)" if self.alternates_differ else " (same)")
        return ("Shot %s  ·  fires at tick %d  ·  runs %d frames  ·  %d keyframes%s"
                % (self.letter, self.seq_tick, self.span, self.n_keyframes, tracks))

    @property
    def focal_line(self) -> str:
        if not self.focal:
            return "focal distance: no focal keyframe in this shot (the lens it starts with holds)"
        return "focal distance: " + ",  ".join(
            "H %d at f%d%s" % (h, f, (" over %d fr" % d) if d else " (instant)")
            for f, h, d in self.focal)

    @property
    def move_line(self) -> str:
        if not self.moves:
            return "camera moves: none (%d placement%s)" % (self.cuts, "" if self.cuts == 1 else "s")
        return "camera moves: " + ",  ".join("%d fr %s from f%d" % (d, e, f)
                                             for f, d, e in self.moves)


@dataclass
class Row:
    """One ``[[reskin.target]]`` row's AUTHORED decisions -- the knobs, and nothing derived."""
    name: str
    enabled: bool = True
    mode: str = "rotate"          # "rotate" (hue_rotate, a delta) | "to" (hue_to, absolute)
    hue_rotate: float = 0.0
    hue_to: float = 0.0
    saturation: float = 1.0
    value: float = 1.0
    ack_shared: bool = False
    ack_headroom: bool = False
    note: str = ""

    @property
    def key(self) -> tuple:
        """What this row SAYS in a spec. The hue of the form it is not in is not part of it: a row in
        ``rotate`` form says nothing about ``hue_to``, so two rows that write the same lines are equal."""
        return (self.name, self.enabled, self.mode, self.hue_to if self.mode == "to" else self.hue_rotate,
                self.saturation, self.value, self.ack_shared, self.ack_headroom, self.note)


@dataclass
class Loaded:
    """Everything the tab knows about one effect, derived from one read of its container."""
    effect: int
    blob: bytes = field(repr=False)
    source: str = ""
    sha256: str = ""
    pages: List[PageView] = field(default_factory=list)
    refused: List[Tuple[str, str]] = field(default_factory=list)   # (cell name, refusal class)
    pages_note: str = ""          # why a surface is missing (no creature package, a refused derivation)
    palettes: List[PaletteStat] = field(default_factory=list)
    palettes_note: str = ""       # why no recolour spec exists for this container
    shots: List[ShotView] = field(default_factory=list)
    camera_head: str = ""
    camera_note: str = ""
    spans: List[Tuple[str, int, int, str]] = field(default_factory=list)   # name, offset, size, source
    derivation: List[str] = field(default_factory=list)
    rows: List[Row] = field(default_factory=list)                  # the scaffold's identity rows

    def palette(self, name: str) -> Optional[PaletteStat]:
        return next((p for p in self.palettes if p.name == name), None)

    def pages_of(self, pal: PaletteStat) -> List[PageView]:
        """The decodable pages one palette row colours (matched on the CLUT's own file offset)."""
        return [p for p in self.pages if p.clut_offset is not None and p.clut_offset == pal.offset]

    @property
    def refused_summary(self) -> str:
        by: Dict[str, int] = {}
        for _n, k in self.refused:
            by[k] = by.get(k, 0) + 1
        return ", ".join("%s x%d" % (k, n) for k, n in sorted(by.items()))


def read_install(effect: int, game=None) -> Tuple[bytes, str]:
    """The stock container out of the user's install -- the kit's own reader, unchanged."""
    from ..summons import rescore
    return rescore.read_stock_effect(int(effect), game)


def color_table(words: Sequence[int]) -> List[int]:
    """BGR555 CLUT words -> ARGB32 ints (``0x0000`` is the cutout: alpha 0)."""
    from ..summons import texture as KT
    out = []
    for w in words:
        r, g, b, a = KT.bgr555_rgba(w)
        out.append((a << 24) | (r << 16) | (g << 8) | b)
    return out


def words_at(blob: bytes, offset: int, entries: int) -> Tuple[int, ...]:
    return struct.unpack_from("<%dH" % entries, blob, offset)


def _direct_rgba(raw: bytes, w: int, h: int) -> bytes:
    from ..summons import texture as KT
    out = bytearray(4 * w * h)
    for i, wd in enumerate(struct.unpack_from("<%dH" % (w * h), raw, 0)):
        r, g, b, _stp = KT.direct15_split(wd)
        out[4 * i:4 * i + 4] = bytes((r, g, b, 0 if wd == KT.DIRECT15_CUTOUT else 255))
    return bytes(out)


def _page_view(blob: bytes, p) -> PageView:
    from ..summons import repaint as rp
    raw = bytes(blob[p.page_offset:p.page_offset + p.page_bytes])
    pv = PageView(name=p.name, kind=p.kind, w=p.w, h=p.h, bpp=p.bpp, palette_name=p.palette_name or "",
                  clut_offset=p.clut_offset, clut_entries=p.clut_entries)
    if p.bpp == 15:
        pv.rgba = _direct_rgba(raw, p.w, p.h)
    elif p.bpp == 4:
        pv.indices = rp.unpack4(raw)
    else:
        pv.indices = raw[:p.w * p.h]
    return pv


def _shot_views(blob: bytes, source: str) -> Tuple[List[ShotView], str]:
    """The shots ``summon-rescore read`` lists, as rows -- same extraction, same letters."""
    from ..summons import camera as cam
    from ..summons import rescore as rs
    ex = cam.extract_shots(blob, source)
    out: List[ShotView] = []
    for i, s in enumerate(ex.shots):
        ks = cam.keyframes(s.camera, 0)
        focal, moves, cuts = [], [], 0
        for k in ks:
            f = k.focal()
            if f:
                focal.append((k.local_frame, int(f["distance"]), int(f["duration"])))
            mv = k.movement("cammove")
            if mv:
                moves.append((k.local_frame, int(mv["duration"]), str(mv["ease"])))
            elif k.is_cut:
                cuts += 1
        sig = rs.alternates_signature(s)
        out.append(ShotView(
            letter=cam._SHOT_LETTERS[i % 26], kind=s.op.kind, slot=s.slot, subfile=s.index,
            seq_tick=s.op.seq_tick, span=cam.shot_span(s.camera),
            n_sequences=len(s.camera["sequences"]), alternates_differ=any(not x for x in sig[1:]),
            n_keyframes=len(ks), focal=tuple(focal), moves=tuple(moves), cuts=cuts))
    w = ex.walk
    head = ("%d camera op%s: %d resolved shot%s, %d runtime-chosen (dynamic)  ·  %d authored ticks"
            % (len(w.ops), "" if len(w.ops) == 1 else "s", len(ex.shots),
               "" if len(ex.shots) == 1 else "s", ex.dynamic, w.total_ticks))
    return out, head


def describe(effect: int, blob: bytes, source: str = "") -> Loaded:
    """Derive everything the tab shows from one container's bytes. Reads no file, writes none."""
    from ..summons import container as EC
    from ..summons import repaint as rp
    from ..summons import reskin as rk
    effect = int(effect)
    ld = Loaded(effect=effect, blob=bytes(blob), source=str(source),
                sha256=hashlib.sha256(bytes(blob)).hexdigest())

    # ---- the pages export-art can decode: creature pages, then the scenery cells it would write
    notes: List[str] = []
    pages = list(rp.creature_texel_pages(blob))
    if not pages:
        why = rp.creature_refusal(blob)
        if why:
            notes.append(why.split("  ")[0].strip())
    scen, refusals = [], []
    try:
        scen, refusals = rp.scenery_surface(blob, effect, channels=rp.EDIT_CHANNELS)
    except (rk.ReskinError, rp.RepaintError, EC.ContainerError, ValueError, struct.error) as e:
        notes.append("the scenery derivation refused on this container: %s" % e)
    blocked = {r.name for r in refusals if r.klass in rp._EXPORT_BLOCKING}
    for p in pages + [c for c in scen if c.name not in blocked]:
        if p.bpp != 15 and (p.clut_offset is None or not p.clut_entries):
            ld.refused.append((p.name, "no-palette-in-container"))
            continue
        ld.pages.append(_page_view(blob, p))
    ld.refused += [(r.name, r.klass) for r in refusals]
    ld.pages_note = "  ".join(notes)

    # ---- the palette rows a recolour addresses, and the scaffold's own identity rows
    try:
        text, pmap = rk.scaffold(effect, blob=blob, source=source)
    except (rk.ReskinError, rp.RepaintError, EC.ContainerError, ValueError, struct.error) as e:
        ld.palettes_note = str(e)
    else:
        hz = pmap.hazards
        for p in pmap.palettes:
            res = rk.apply_palette(blob, p, rk.Transform())
            cell = hz.get(p.vram)
            hazard = " + ".join(n for n, on in (("multi-writer", cell and cell.multi_writer),
                                                ("dual-depth", cell and cell.dual_depth)) if on)
            ld.palettes.append(PaletteStat(
                name=p.name, alias=p.alias, entries=p.entries, bpp=p.bpp, vram=tuple(p.vram),
                offset=p.off, shared=bool(p.shared), shared_reason=p.shared_reason or p.note or "",
                slot=p.slot, hazard=hazard, words=words_at(blob, p.off, p.entries), live=res.live,
                mean_h=res.hue_before, mean_s=res.sat_before, mean_v=res.val_before,
                peak=res.peak_stock))
        ld.spans = [(s.name, s.lo, s.size, s.source) for s in pmap.spans]
        ld.derivation = [ln.strip() for ln in rk.derivation_lines(blob, pmap) if ln.strip()]
        ld.rows = rows_from_spec(ld, tomllib.loads(text), resolve=pmap.resolve)

    # ---- the camera shots `summon-rescore read` prints
    try:
        ld.shots, ld.camera_head = _shot_views(blob, source)
    except Exception as e:                           # noqa: BLE001 -- a read-out, never a blocker
        ld.camera_note = "the camera archive could not be read on this container: %s: %s" % (
            type(e).__name__, e)
    return ld


def load_effect(effect: int, game=None, *, read_fn=None) -> Loaded:
    """Read one effect out of the install and describe it. ``read_fn(effect) -> (bytes, source)`` is
    the seam a test or a snap replaces, so neither can reach this machine's install."""
    blob, source = (read_fn or (lambda ef: read_install(ef, game)))(int(effect))
    return describe(effect, blob, source)


# ================================================================================ rows <-> spec
#: the tables of a ``[reskin]`` spec this tab does not edit. A spec that carries one is neither opened
#: nor overwritten here: Save would drop it without a word.
_UNCARRIED = ("texel", "orthogonality", "readership", "allow_unguarded", "acknowledge_texanim")


def _num(d: dict, defaults: dict, key: str, dflt: float) -> float:
    v = d.get(key, defaults.get(key, dflt))
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        raise SummonScanError("`%s` must be a number, got %r" % (key, v))
    return float(v)


def rows_from_spec(ld: Loaded, spec: dict, *, resolve=None) -> List[Row]:
    """A parsed spec's ``[[reskin.target]]`` rows as :class:`Row`, in the container's own order.

    A palette the spec does not name comes back OFF at identity (``enabled = false`` states an intent
    and splices nothing), so a hand-written three-row spec opens without gaining an edit."""
    r = spec.get("reskin") or {}
    defaults = r.get("defaults") or {}
    by: Dict[str, dict] = {}
    for d in r.get("target") or []:
        name = str(d.get("name", ""))
        by[resolve(name) if resolve else name] = d
    unknown = sorted(set(by) - {p.name for p in ld.palettes})
    if unknown:
        raise SummonScanError("the spec names %s, which this container does not declare"
                              % ", ".join(unknown))
    out: List[Row] = []
    for p in ld.palettes:
        d = by.get(p.name)
        if d is None:
            out.append(Row(name=p.name, enabled=False, hue_to=round(p.mean_h, 1)))
            continue
        if "hue_to" in d and "hue_rotate" in d:
            raise SummonScanError("%s declares BOTH hue_to and hue_rotate -- the kit refuses that row"
                                  % p.name)
        absolute = "hue_to" in d or ("hue_to" in defaults and "hue_rotate" not in d)
        out.append(Row(
            name=p.name, enabled=bool(d.get("enabled", True)), mode="to" if absolute else "rotate",
            hue_rotate=0.0 if absolute else _num(d, defaults, "hue_rotate", 0.0),
            hue_to=_num(d, defaults, "hue_to", 0.0) if absolute else round(p.mean_h, 1),
            saturation=_num(d, defaults, "saturation", 1.0), value=_num(d, defaults, "value", 1.0),
            ack_shared=d.get("acknowledge_shared") is True,
            ack_headroom=d.get("acknowledge_headroom") is True, note=str(d.get("note", ""))))
    return out


def _toml_str(s: str) -> str:
    """A TOML basic string. JSON's escapes are a subset of TOML's; DEL is the one char JSON leaves raw
    that TOML forbids."""
    return json.dumps(str(s), ensure_ascii=False).replace("\x7f", "\\u007F")


def _toml_num(x: float) -> str:
    return repr(float(x))


_BARE_KEY = re.compile(r"^[A-Za-z0-9_-]+$")


def spec_text(ld: Loaded, rows: Sequence[Row], *, label: str = "") -> str:
    """The ``ef###_reskin.toml`` these rows say -- an ordinary spec the CLI reads unchanged.

    Every GUARD (``expect_sha256``, the spans, each row's ``expect_*``) is the loaded container's own
    derivation, written out the way ``summon-reskin scaffold`` writes it; the rows carry the authored
    decisions. At the scaffold's rows this parses to the scaffold's own tables (fenced by a test)."""
    L = ["# Written by the Dream World IX Workspace (Summons tab) for ef%03d." % ld.effect,
         "# An ordinary summon-reskin spec -- the CLI reads it unchanged:",
         "#     ff9mapkit summon-reskin plan %s" % default_spec_name(ld.effect),
         "# GUARDS (`expect_*`, `expect_sha256`) are DERIVED from the container's own headers: they",
         "# instruct nothing, they refuse.  Do not retype them.  The AUTHORED lines are `enabled`,",
         "# `hue_rotate` / `hue_to`, `saturation`, `value`, the two acknowledgements and `note`.",
         "#",
         "# source: %s" % (ld.source or "(caller-supplied bytes)"),
         "#"]
    L += ["# " + ln for ln in ld.derivation]
    L += ["",
          "[reskin]",
          "effect = %d" % ld.effect,
          "label  = %s" % _toml_str(label or "ef%03d-workspace" % ld.effect),
          "# the drift guard: sha256 of the stock container this edit was derived against.  A HASH,",
          "# not data.",
          'expect_sha256 = "%s"' % ld.sha256,
          ""]
    for name, lo, size, source in ld.spans:
        key = name if _BARE_KEY.match(name) else _toml_str(name)
        L += ["[reskin.spans.%s]" % key,
              "offset = %#08x    # %s" % (lo, source),
              "length = %d" % size,
              ""]
    L += ["[reskin.defaults]",
          "hue_rotate = 0.0",
          "saturation = 1.0",
          "value      = 1.0",
          ""]
    by = {r.name: r for r in rows}
    for p in ld.palettes:
        r = by.get(p.name) or Row(name=p.name)
        L += ["[[reskin.target]]",
              "name = %s%s" % (_toml_str(p.name), ("    # = %s" % p.alias) if p.alias else ""),
              "expect_entries = %d" % p.entries,
              "expect_vram = [%d, %d]" % p.vram,
              "expect_offset = %#08x" % p.offset]
        if not r.enabled:
            L.append("enabled = false")
        if p.shared or r.ack_shared:
            L.append("acknowledge_shared = %s" % ("true" if r.ack_shared else "false"))
        if r.ack_headroom:
            L.append("acknowledge_headroom = true")
        if r.mode == "to":
            L.append("hue_to = %s" % _toml_num(r.hue_to))
        else:
            L.append("hue_rotate = %s" % _toml_num(r.hue_rotate))
        L += ["saturation = %s" % _toml_num(r.saturation),
              "value      = %s" % _toml_num(r.value),
              "# measured: %s" % p.facts.replace("  ·  ", " | "),
              "note = %s" % _toml_str(r.note),
              ""]
    return "\n".join(L)


@dataclass
class Result:
    """One in-memory build of the rows: the text it read, and what the kit made of it."""
    text: str
    spec_build: object = None             # ff9mapkit.summons.repaint.SpecBuild, or None on a refusal
    refusal: str = ""                     # the kit's own refusal, as worded ("" when it built)
    refusal_kind: str = ""

    @property
    def built(self) -> bool:
        return self.spec_build is not None

    @property
    def clut(self):
        return self.spec_build.clut if self.spec_build is not None else None

    @property
    def patched(self) -> bytes:
        return self.spec_build.patched if self.spec_build is not None else b""

    @property
    def sha_out(self) -> str:
        c = self.clut
        return c.sha_out if c is not None else ""

    @property
    def ok(self) -> bool:
        return self.spec_build is not None and self.spec_build.ok

    @property
    def changed(self) -> int:
        c = self.clut
        return len(c.check.changed) if c is not None and c.check is not None else 0

    @property
    def gate_line(self) -> str:
        """The self-check's own header line, as ``plan`` prints it."""
        from ..summons import reskin as rk
        c = self.clut
        return rk.gate_header(c.check.gates).strip() if c is not None and c.check is not None else ""

    @property
    def failing(self) -> List[str]:
        return list(self.spec_build.failing) if self.spec_build is not None else []


def build(ld: Loaded, rows: Sequence[Row], *, spec_path: str = "", label: str = "") -> Result:
    """Build the rows in memory the way ``summon-reskin plan`` builds the saved file.

    It parses :func:`spec_text`'s own output and calls the kit's ONE implementation of "what a
    ``[reskin]`` spec builds" on the bytes already in memory. A refusal the kit raises is returned as
    the kit worded it -- this function decides nothing."""
    from .. import config
    from ..summons import camera as _cam
    from ..summons import ledger as _led
    from ..summons import repaint as rp
    from ..summons import reskin as rk
    text = spec_text(ld, rows, label=label)
    refusals = (rk.ReskinError, rp.RepaintError, rk.R.RescoreError, _cam.SummonCameraError,
                _led.LedgerError, config.ConfigError, ValueError, OSError)
    try:
        sb = rp.build_spec(tomllib.loads(text), spec_path or default_spec_name(ld.effect), None,
                           blob=ld.blob)
    except refusals as e:
        return Result(text=text, refusal=str(e),
                      refusal_kind=getattr(e, "REFUSAL_LABEL", type(e).__name__))
    return Result(text=text, spec_build=sb)


# ================================================================================ spec files
def read_spec(ld: Loaded, path) -> Tuple[List[Row], str]:
    """Open a saved spec for the loaded effect: ``(rows, label)``.

    Refuses a spec this tab cannot carry whole, and one derived against other bytes -- each with the
    reason, because the alternative is a Save that quietly changes what the file means."""
    from ..summons import reskin as rk
    p = Path(path)
    try:
        spec = rk.load_spec(p)
    except (rk.ReskinError, tomllib.TOMLDecodeError, OSError, ValueError) as e:
        raise SummonScanError("%s could not be read as a reskin spec: %s" % (p.name, e))
    r = spec["reskin"]
    if int(r.get("effect", -1)) != ld.effect:
        raise SummonScanError("%s is a spec for ef%03d, and ef%03d is the effect loaded here. Pick "
                              "that effect in the list, then open it."
                              % (p.name, int(r.get("effect", -1)), ld.effect))
    carried = [k for k in _UNCARRIED if r.get(k)]
    if carried:
        raise SummonScanError(
            "%s carries %s, which this tab does not edit and would drop on Save. Keep editing it by "
            "hand and run it from the command line."
            % (p.name, ", ".join("[reskin] %s" % k for k in carried)))
    want = r.get("expect_sha256")
    if want and str(want).lower() != ld.sha256:
        raise SummonScanError(
            "%s was derived against a different container (its expect_sha256 is %s…, this install's "
            "ef%03d is %s…). The kit's drift guard would refuse it."
            % (p.name, str(want)[:12], ld.effect, ld.sha256[:12]))
    pmap = rk.palette_map(ld.blob, effect=ld.effect)
    return rows_from_spec(ld, spec, resolve=pmap.resolve), str(r.get("label", ""))


def owns(path, own_paths: Sequence[str] = ()) -> bool:
    """Did this session open or write ``path``? (One spelling of a file is as good as another.)"""
    return bool(path) and (str(Path(path).resolve()).lower()
                           in {str(Path(o).resolve()).lower() for o in own_paths})


def overwrite_refusal(path, own_paths: Sequence[str] = ()) -> str:
    """Why Save will not write over ``path`` (``""`` when it may).

    A file this session opened or wrote is the tab's to rewrite. Anything else that already exists is
    somebody's finished work, and replacing it unasked is the most destructive thing Save could do."""
    p = Path(path)
    if not p.exists():
        return ""
    if owns(p, own_paths):
        return ""
    return ("%s already exists in that folder and this tab did not open or write it in this session. "
            "Open it to continue it, or save under another name." % p.name)


def save_spec(path, text: str) -> Path:
    """Write the spec text (LF newlines, atomically). The one file this module writes."""
    from .. import fsutil
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fsutil.atomic_write_text(p, text, encoding="utf-8", newline="\n")
    return p
