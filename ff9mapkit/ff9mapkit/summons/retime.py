r"""RETIME a stock summon in place: make one phase of its cinematic longer or shorter.

    ff9mapkit summon-retime clocks   --ef 227          # what could be retimed here, and what could not
    ff9mapkit summon-retime scaffold --ef 227 --machine c0 --state 0 --out ef227_retime.toml
    ff9mapkit summon-retime plan     ef227_retime.toml # build in memory, print every gate
    ff9mapkit summon-retime build    ef227_retime.toml # stage under a local-only root
    ff9mapkit summon-retime deploy   ef227_retime.toml # write the override through the ledger
    ff9mapkit summon-retime revert   --ef 227

WHAT A RETIME IS.  A summon cinematic runs on FOUR CLOCKS that its author kept aligned by
construction.  Lengthening one phase by N ticks (15 ticks to the second) means moving all four, in
one build, or the cinematic comes apart:

=====  ================================  ===========================================================
 tag    the clock                         what moves
=====  ================================  ===========================================================
 E1     the effect PROGRAM                the phase's threshold, and the reciprocals that normalise
                                          its ramps to the phase's length (:mod:`.retime_program`)
 E2     the SEQUENCE stream               ONE byte: the ``WAIT`` whose span ends on the cut.  Time in
                                          the stream is pure delta, so every later op follows
 E3     the CAMERA's frame words          every keyframe at or after the cut, in each shot installed
                                          before it.  A shot installed after the cut rides E2
 E4     the OUTER text ``Sequence.seq``   ONE ``Wait: Time=`` line.  The engine re-issues the sounds,
                                          fades and the damage cue from this separate file, so a
                                          container-only retime leaves them on the old schedule
=====  ================================  ===========================================================

WHICH PHASES CAN BE RETIMED.  Few.  The program has to be one clean ``switch`` over a state variable
(16 program images in the 372 stock effects are), the phase has to end on a clock threshold, its
ramps have to be mechanically readable, the boundary has to have a camera event locked to it, and the
sequence has to have a ``WAIT`` ending exactly on the cut.  ``clocks`` prints all of that per boundary
and says RETIMABLE or names what is missing.  Every "no" is a refusal with its reason, never a guess.

WHAT IS PROVEN, AND WHAT IS NOT.  The build re-derives both clocks from the PATCHED bytes and holds
them to a lock table taken from the stock bytes: every camera-versus-phase lead must be kept, and
every pair after the cut must have moved by N on both clocks.  It then drops the program edit and
shows the same table DRIFT by N, which proves the check could have failed.  It does not replay the
phase tick by tick.

THOSE CHECKS ARE NOT ENOUGH, AND THE MODULE KNOWS IT.  Bahamut's ``c0`` state 2 passes every one of
them.  Run on the game's own effect engine, the creature keeps moving for the added ticks and stays
384 units per tick off its path until the next program takes over.  The motion is a plain per-tick
rate with no reciprocal to find, so nothing this module reads can see it.  :data:`ENGINE_RECORD`
therefore carries, for every phase the byte-level checks pass, what the engine did with it (the
lengths run, and a rule for the others), and a length the record does not call clean is refused
unless the spec acknowledges that.  Bahamut's entrance (``ef227`` ``c0`` state 0) is clean at every
length run; it was cast in game at +48, and this module builds that cast container byte for byte.
One phase of Ark (``ef381`` ``c3`` state 4) is clean only at a multiple of 8 ticks, because it leaves
an emitter that fires every 8 frames.

WHAT IT REFUSES.  A changed byte it cannot name down to the field; any byte in a duration; a frame
word outside 1..1023 or whose flag bits moved; a ``WAIT`` outside the stock envelope [1, 240]; a
camera block installed more than once; and, each unless acknowledged in the spec: a camera op before
the cut whose block is chosen at run time, a program before the cut that this module cannot read, a
caster script with timed beats after the boundary, and a phase with no clean engine record.

THE CARRIED HALF.  Sections (0) to (8b) are the study's ``studies/custom-summons/tier-w/retime.py``,
taken unchanged by dependency closure: the sequence anchor, the frame-word edits and their guards,
the text clock, the lock table and the two-clocks report.  Section (K) is the kit's own: a target
named by ``(machine, state)`` instead of Bahamut's hand-recorded offsets, the build, the self-check
and the staging.

PROVENANCE.  The container is read at run time from the user's own install; the text sequences are
read from the same install.  Every staged byte is stock-derived and lands under the kit's local-only
summon root.  This file and a spec carry offsets, counts, small scalar guards and hashes only.
"""
from __future__ import annotations

import difflib
import hashlib
import os
import re
import struct
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from . import camera as W
from . import container as EC
from . import export
from . import mips as T
from . import phases as S
from . import rescore as R
from . import retime_program as RD
from .ledger import Ledger


#: the binary container's override lane (rescore.MOD_SUBPATH: extensionless, LoadFromDisc reads it raw)
MOD_SUBPATH = R.MOD_SUBPATH                                  # "FF9_Data/SpecialEffects"


#: the loose-TEXT lane the rung-2/rung-4 overrides used (AssetManager.LoadString, re-read every cast)
TEXT_SUBPATH = "StreamingAssets/Data/SpecialEffects"


#: THE WRITE MASKS (module docstring).  The engine's stepper masks the frame number with 0x3FF and
#: folds bits 10-15 into a flags composite; the per-block frame counter saturates at 1023, and the
#: fire test is an EQUALITY compare, so an unmatchable frame parks the cursor and kills every later
#: keyframe in the block -- silently.
FRAME_NUM_MASK = 0x3FF


FRAME_FLAG_MASK = 0xFC00


FRAME_MIN, FRAME_MAX = 1, 1023


#: the frame-word bit that FREEZES the camera clock (A3 section 5.2).  A Code carrying it makes every
#: later Code in the track unreachable, so shifting them would be a silent no-op.
FRAME_PAUSE_BIT = 0x4000


#: WAIT ``arg2`` is a u8 (mechanical ceiling 255).  The corpus envelope over 1,931 non-blocking WAITs
#: in 372 files is [1, 240] and ``arg2 == 0`` occurs ZERO times -- treat 0 as unattested and unsafe.
WAIT_MIN, WAIT_MAX = 1, 240


#: sequence opcodes this module needs by name (summon_camera owns the rest)
OP_END, OP_WAIT, OP_RUN_PROGRAM = W.OP_END, W.OP_WAIT, W.OP_RUN_PROGRAM


#: a Code sub-block field whose name matches this is a CLOCK the retime must not touch
_DURATION_RE = re.compile(r"duration", re.I)


class RetimeError(RuntimeError):
    pass


# ============================================================ (0) small helpers
def _u16(b: bytes, off: int) -> int:
    return struct.unpack_from("<H", b, off)[0]


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def frame_num(word: int) -> int:
    """The Code frame word's NUMBER, with the engine's own 10-bit mask (module docstring)."""
    return word & FRAME_NUM_MASK


def frame_flags(word: int) -> int:
    """The frame word's flags composite -- preserved verbatim through every write."""
    return word & FRAME_FLAG_MASK


def apply_writes(blob: bytes, writes: Sequence[Tuple[int, bytes, str]]) -> bytes:
    """Splice a set of same-length in-place writes into a COPY.  Overlaps and length changes raise."""
    out = bytearray(blob)
    seen: Dict[int, str] = {}
    for off, raw, why in writes:
        if off < 0 or off + len(raw) > len(out):
            raise RetimeError("write at %#x (%d B) is outside the container" % (off, len(raw)))
        for i in range(len(raw)):
            if off + i in seen:
                raise RetimeError("two edits write byte %#x (%s / %s)" % (off + i, seen[off + i], why))
            seen[off + i] = why
        out[off:off + len(raw)] = raw
    if len(out) != len(blob):                                # pragma: no cover - belt and braces
        raise RetimeError("container length changed: %d -> %d" % (len(blob), len(out)))
    return bytes(out)


# ============================================================ (1) E2 -- the sequence stream
@dataclass(frozen=True)
class SeqOp:
    at: int
    code: int
    arg1: int
    arg2: int
    tick: int


def seq_ops(blob: bytes) -> List[SeqOp]:
    """The whole 3-byte op stream with its accumulated DELTA clock.

    ``summon_camera.walk_camera_ops``'s strict clock, kept op-for-op instead of camera-ops-only:
    ``WAIT arg1 == 0`` adds ``arg2`` ticks, a BLOCKING wait (``arg1 != 0``) has no statically known
    duration and is counted as zero (ef227 has exactly one, at tick 0, before everything).
    """
    out: List[SeqOp] = []
    tick = 0
    for op in EC.parse_op_stream(blob):
        out.append(SeqOp(op.at, op.code, op.arg1, op.arg2, tick))
        if op.code == OP_WAIT and op.arg1 == 0:
            tick += op.arg2
        if op.code == OP_END:
            break
    return out


@dataclass(frozen=True)
class SeqAnchor:
    """The ONE ``WAIT.arg2`` byte whose value shifts every op at ``cut_tick`` and later."""
    op_at: int                  # file offset of the 3-byte WAIT record
    arg_at: int                 # file offset of its arg2 -- the single byte this rung writes
    old: int
    new: int
    from_tick: int
    to_tick: int                # == cut_tick

    @property
    def write(self) -> Tuple[int, bytes, str]:
        return (self.arg_at, bytes([self.new]),
                "E2 SEQUENCE: WAIT @%#x arg2 %d -> %d (spans tick %d -> %d); every op at tick >= %d "
                "fires %+d later, and NOT ONE of their own bytes changes"
                % (self.op_at, self.old, self.new, self.from_tick, self.to_tick,
                   self.to_tick, self.new - self.old))


def find_seq_anchor(blob: bytes, cut_tick: int, n: int) -> SeqAnchor:
    """Derive the anchor WAIT from the stream: the one whose span ENDS on the cut tick.

    A1 section 4 calls this anchor **B**.  It is the lead-preserving choice: the tick-81 pair (the
    ``0x2A`` background-intensity op and shot A's f71 keyframe) is authored *to* the end of the
    entrance phase, so it must ride the phase's end rather than stay parked N ticks before it.
    Deriving it rather than trusting an offset is the point -- the spec's ``expect_wait_offset`` /
    ``expect_wait_time`` are then GUARDS on a derivation, not the derivation itself.
    """
    ops = seq_ops(blob)
    waits = [o for o in ops if o.code == OP_WAIT and o.arg1 == 0]
    hits = [o for o in waits if o.tick + o.arg2 == cut_tick]
    if len(hits) != 1:
        raise RetimeError(
            "expected exactly one non-blocking WAIT whose span ends on tick %d; found %d. The "
            "stream is not the stream this retime was derived against." % (cut_tick, len(hits)))
    w = hits[0]
    # it must be the LAST op before the first op at >= cut_tick, or the shift set is not "tick >= cut"
    after = [o for o in ops if o.at > w.at]
    if not after or after[0].tick != cut_tick:
        raise RetimeError("the WAIT at %#x is not immediately followed by the first op at tick %d"
                          % (w.at, cut_tick))
    new = w.arg2 + n
    if not WAIT_MIN <= new <= WAIT_MAX:
        raise RetimeError(
            "WAIT arg2 would become %d; the field is a u8 and the stock corpus envelope over 1,931 "
            "non-blocking WAITs is [%d, %d] (arg2 == 0 occurs ZERO times in 372 files, so 0 is the "
            "shrink floor, not 'no wait')" % (new, WAIT_MIN, WAIT_MAX))
    return SeqAnchor(w.at, w.at + 2, w.arg2, new, w.tick, w.tick + w.arg2)


def op_tick_map(blob: bytes) -> Dict[int, int]:
    """``{op file offset: seq tick}`` -- the whole stream, for the before/after shift proof."""
    return {o.at: o.tick for o in seq_ops(blob)}


# ============================================================ (2) E3 -- the camera frame words
@dataclass(frozen=True)
class CodeSite:
    """One Code, located inside its block with the byte offsets a WRITER needs."""
    seq_index: int
    code_index: int
    blk_off: int                # the frame word's block-relative offset
    file_off: int
    word: int
    flags: int
    body_len: int

    @property
    def local(self) -> int:
        return frame_num(self.word)


def code_sites(shot: W.Shot) -> List[CodeSite]:
    """Walk every declared track's Code stream and record each Code's own offsets.

    ``camera_codec`` SLICES (it hands back verbatim sub-block bytes); a retime must SPLICE, so it
    needs the offsets the slicer walked past.  The walk mirrors ``serialize_sequence`` exactly --
    ``frame u16``, ``flags u16``, then the body -- and every recovered offset is cross-checked
    against the block's own bytes, so a codec change breaks this loudly instead of writing into the
    wrong two bytes.
    """
    out: List[CodeSite] = []
    groups = {name: (lo, hi) for name, lo, hi in W.block_layout(shot.block)}
    for si, seq in enumerate(shot.camera["sequences"]):
        key = "sequence%d" % si
        if key not in groups:                                # pragma: no cover - codec/layout drift
            raise RetimeError("block layout has no %s group" % key)
        off, hi = groups[key]
        for ci, c in enumerate(seq):
            word = c.get("frame") or 0
            if not word:
                break                                        # the frame-0 terminator
            if off + 4 > hi:                                 # pragma: no cover
                raise RetimeError("Code %d of %s runs past its group" % (ci, key))
            if _u16(shot.block, off) != word or _u16(shot.block, off + 2) != c["flags"]:
                raise RetimeError(
                    "Code %d of %s does not sit at block+%d -- the codec's stream walk and this "
                    "module's offset walk disagree, so no write is safe" % (ci, key, off))
            body = len(c.get("block", b""))
            out.append(CodeSite(si, ci, off, shot.lo + off, word, c["flags"], body))
            off += 4 + body
    return out


@dataclass(frozen=True)
class FrameEdit:
    site: CodeSite
    new_word: int
    n: int

    @property
    def new_local(self) -> int:
        return frame_num(self.new_word)

    @property
    def write(self) -> Tuple[int, bytes, str]:
        return (self.site.file_off, struct.pack("<H", self.new_word),
                "E3 CAMERA: seq%d Code %d frame word: local %d -> %d (flags %#06x preserved)"
                % (self.site.seq_index, self.site.code_index, self.site.local, self.new_local,
                   frame_flags(self.site.word)))


def _sub_field_name(sub: str, k: int) -> str:
    """Name the k-th byte of a Code sub-block, using ``rescore``'s own field maps.

    Imported rather than re-tabulated on purpose: if the two modules ever disagreed about where a
    duration lives, the duration guard below would be checking the wrong bytes.
    """
    if sub in ("campos", "tgtpos"):
        inv = {v: name for name, v in R.POSE_FIELDS.items()}
        return "%s.%s" % (sub, inv.get(k, "+%d" % k))
    if sub == "focal":
        for name, (rel, width) in R.FOCAL_FIELDS.items():
            if rel <= k < rel + width:
                return "focal.%s" % name
    if sub in ("cammove", "tgtmove"):
        for name, (rel, width) in R.MOVE_FIELDS.items():
            if rel <= k < rel + width:
                return "%s.%s" % (sub, name)
    return "%s+%d" % (sub, k)


def block_field_map(shot: W.Shot) -> Dict[int, str]:
    """``{block-relative offset: a field name a human can check}`` for every byte of every Code.

    This is what turns "3 bytes differ" into "3 bytes differ, and each one is a frame word".  Bytes
    NOT covered here (the outer flags word, the offset table, the selector group, the terminator)
    are deliberately absent, so a stray write into one of them shows up as UNEXPLAINED.
    """
    out: Dict[int, str] = {}
    for s in code_sites(shot):
        out[s.blk_off] = "seq%d Code%d frame.lo" % (s.seq_index, s.code_index)
        out[s.blk_off + 1] = "seq%d Code%d frame.hi" % (s.seq_index, s.code_index)
        out[s.blk_off + 2] = "seq%d Code%d CodeFlags.lo" % (s.seq_index, s.code_index)
        out[s.blk_off + 3] = "seq%d Code%d CodeFlags.hi" % (s.seq_index, s.code_index)
        body = s.blk_off + 4
        for sub, (fo, fsz) in R.code_field_offsets(s.flags).items():
            for k in range(fsz):
                out[body + fo + k] = "seq%d Code%d %s" % (s.seq_index, s.code_index,
                                                          _sub_field_name(sub, k))
    return out


def _straddle_ok(site: CodeSite, body: bytes, cut_local: int) -> Optional[str]:
    """A3 guard 4: a pre-cut Code's interpolation must have COMPLETED by the cut.

    If a movement/focal/unk5 countdown started before the cut and is still running when the timeline
    stretches underneath it, the interpolation is silently re-scoped.  Nothing in shot A does this
    (it starts no movement at all before local frame 121, and the only pre-cut duration is Code 0's
    ``focal.duration`` = 1, giving 1 + 1 = 2 <= 71), but the check is at the call site so a different
    shot cannot slip past.  ``focal``/``unk5`` durations are BYTES; a movement's is a u16 field whose
    runtime read is byte 0 only (A3 section 5.3), and the wider read is the conservative one here.
    """
    if site.local >= cut_local:
        return None
    fields = R.code_field_offsets(site.flags)
    for sub in ("cammove", "tgtmove", "focal", "unk5"):
        if sub not in fields:
            continue
        base, _size = fields[sub]
        dur = _u16(body, base) if sub in ("cammove", "tgtmove") else \
            (body[base] if sub == "focal" else body[base + 2])
        if site.local + dur > cut_local:
            return ("Code at local frame %d starts a %s countdown of %d frames, which straddles the "
                    "cut at local %d" % (site.local, sub, dur, cut_local))
    return None


def find_frame_edits(shot: W.Shot, cut_local: int, n: int) -> List[FrameEdit]:
    """Every frame word at or after the cut, with all six of A3 section 8's guards enforced here."""
    sites = code_sites(shot)
    bodies = {(si, ci): c.get("block", b"")
              for si, seq in enumerate(shot.camera["sequences"])
              for ci, c in enumerate(seq) if c.get("frame")}

    # guard: the loose read-side mask and the engine's own mask must agree on THIS container, or the
    # read-out a human checked and the bytes we write are describing different frames.
    for s in sites:
        if W.frame_number(s.word) != frame_num(s.word):
            raise RetimeError(
                "Code seq%d/%d frame word %#06x reads as %d under summon_camera's 0x1FFF mask and %d "
                "under the engine's 0x3FF mask. Bits 10-12 are set: this container is outside the "
                "corpus envelope W1's gates pin, and a write here would fire at the wrong time."
                % (s.seq_index, s.code_index, s.word, W.frame_number(s.word), frame_num(s.word)))

    out: List[FrameEdit] = []
    by_track: Dict[int, List[CodeSite]] = {}
    for s in sites:
        by_track.setdefault(s.seq_index, []).append(s)

    for si, track in sorted(by_track.items()):
        moved: Dict[int, int] = {}
        # guard 3: a pause bit before the cut makes everything after it unreachable
        for s in track:
            if s.local < cut_local and frame_flags(s.word) & FRAME_PAUSE_BIT:
                raise RetimeError(
                    "seq%d Code %d (local frame %d) carries the FREEZE bit %#06x: it stops the "
                    "block's frame counter, so every later keyframe is unreachable and shifting "
                    "them would be a silent no-op" % (si, s.code_index, s.local, FRAME_PAUSE_BIT))
            why = _straddle_ok(s, bodies[(s.seq_index, s.code_index)], cut_local)
            if why:
                raise RetimeError("THE STRADDLE TEST FAILED: %s" % why)
        for s in track:
            if s.local < cut_local:
                continue
            new_local = s.local + n
            if not FRAME_MIN <= new_local <= FRAME_MAX:
                raise RetimeError(
                    "frame %d + %d = %d is outside 1..1023: the frame field is 10 bits and the "
                    "block's own counter saturates at 1023, and the fire test is an EQUALITY "
                    "compare -- an unmatchable frame parks the cursor and kills every later "
                    "keyframe in the block, silently" % (s.local, n, new_local))
            new_word = frame_flags(s.word) | (new_local & FRAME_NUM_MASK)
            if frame_flags(new_word) != frame_flags(s.word):     # pragma: no cover - by construction
                raise RetimeError("the frame word's 0xFC00 flags did not survive the write")
            moved[s.code_index] = new_local
            out.append(FrameEdit(s, new_word, n))
        # guard 6: frames stay non-decreasing within a track
        after = [moved.get(s.code_index, s.local) for s in track]
        if any(y < x for x, y in zip(after, after[1:])):
            raise RetimeError("seq%d's frame words would stop being non-decreasing after the shift"
                              % si)
    if not out:
        raise RetimeError("no keyframe at or after local frame %d -- nothing to retime" % cut_local)
    return out


# ============================================================ (3) the build
@dataclass
class Domain:
    """One named edit domain: its writes, and the byte offsets they own."""
    tag: str
    what: str
    writes: List[Tuple[int, bytes, str]]

    @property
    def offsets(self) -> List[int]:
        return sorted(o + i for o, raw, _w in self.writes for i in range(len(raw)))


# ============================================================ (4) E4 -- the OUTER text clock
@dataclass(frozen=True)
class WaitLine:
    index: int                  # ordinal among the file's ``Wait: Time=`` lines
    line_no: int                # 0-based line index in the file
    time: int
    start: int                  # cumulative tick BEFORE this wait
    end: int                    # cumulative tick after it


_WAIT_RE = re.compile(r"^\s*Wait\s*:\s*Time\s*=\s*(\d+)\s*$")


_TIME_RE = re.compile(r"(Time\s*=\s*)(\d+)")


def parse_seq_text(text: str) -> Tuple[List[str], List[WaitLine]]:
    """Split a text ``.seq`` into lines and reconstruct its cumulative-tick clock.

    The DSL's only literal tick advance is ``Wait: Time=N`` on the main thread; every other ``Time=``
    is a tween/hold DURATION internal to its own op, and every other wait (``WaitAnimation``,
    ``WaitSFXDone``, ...) is signal-driven and has no static length.  So the file's schedule IS the
    running sum of the ``Wait`` lines -- which is exactly why a single one of them can move every
    beat downstream of it.
    """
    lines = text.splitlines(keepends=True)
    waits: List[WaitLine] = []
    cum = 0
    for i, ln in enumerate(lines):
        m = _WAIT_RE.match(ln.rstrip("\r\n"))
        if not m:
            continue
        t = int(m.group(1))
        waits.append(WaitLine(len(waits), i, t, cum, cum + t))
        cum += t
    return lines, waits


@dataclass
class TextEdit:
    path: str
    dest_rel: str
    stock_sha: str
    new_sha: str
    anchor: WaitLine
    new_time: int
    delta: int
    boundary: int
    stock_total: int
    new_total: int
    moved_beats: int
    diff: str
    data: bytes = field(repr=False)


@dataclass
class PlayerAudit:
    path: str
    sha: str
    n_wait_lines: int
    max_tick: int
    boundary: int
    timed_lines: List[Tuple[int, int, str]]      # (line no, cumulative tick, keyword)
    verdict: str
    #: set only when the spec explicitly states the drift is intended
    acknowledged: bool = False

    @property
    def needs_retime(self) -> bool:
        return self.max_tick > self.boundary

    @property
    def ok(self) -> bool:
        """The self-check's view: clean, or drifting and explicitly acknowledged in the spec."""
        return (not self.needs_retime) or self.acknowledged


def _game_text_path(game_root, ef_id: int, name: str) -> Path:
    return Path(game_root) / TEXT_SUBPATH / ("ef%03d" % ef_id) / name


# ============================================================ (5) THE ALIGNMENT CHECKER (self-check 3)
@dataclass(frozen=True)
class LockId:
    """A lock pair's IDENTITY -- what it is, not where it is.

    The pairing is taken ONCE, on the stock container, and then the same identities are re-timed in
    the patched ones.  Re-running a nearest-neighbour match on a drifted container would silently
    re-pair each cut with whatever beat happens to be closest now, which is precisely how a broken
    lock table can look healthy.
    """
    machine: str
    state: int
    slot: int
    subfile: int
    seq_index: int
    code_index: int


@dataclass(frozen=True)
class LockRow:
    ident: LockId
    beat: int
    cam: int
    local: int
    install: int

    @property
    def lead(self) -> int:
        """cut minus beat: NEGATIVE means the camera event ANTICIPATES the phase boundary."""
        return self.cam - self.beat


#: R3's state-machine recovery costs ~1 s a container and the checker needs three of them several
#: times over.  Keyed by content hash, so a patched container can never be served a stock answer.
_RECOVERY_MEMO: Dict[str, Tuple[W.Extract, List[Tuple[str, int, int, int]], Dict[str, int]]] = {}


def _machines_and_beats(blob: bytes, source: str) -> Tuple[W.Extract, List[Tuple[str, int, int, int]],
                                                           Dict[str, int]]:
    """``(extract, [(image, slot, state, beat tick)], {image: program origin})``, all from the bytes.

    Both columns are derived: the beat from R3's recovered thresholds (re-read out of the PATCHED
    image, so a moved threshold moves the beat) placed at the ``RUN_PROGRAM`` op's own sequence tick,
    which comes from re-walking the PATCHED stream.  Nothing here consults the edit lists.
    """
    key = _sha(blob) + "|" + source
    if key in _RECOVERY_MEMO:
        return _RECOVERY_MEMO[key]
    ex = W.extract_shots(blob, source)
    machines = recover_machines(blob, source)
    beats: List[Tuple[str, int, int, int]] = []
    origins: Dict[str, int] = {}
    for m in machines:
        slot = W._machine_slot(m)
        origin = ex.walk.program_starts.get((slot, 0))
        if origin is None:                                   # pragma: no cover
            continue
        origins[m.image] = origin
        for ph in m.phases:
            beats.append((m.image, slot, ph.state, origin + ph.start_tick))
    _RECOVERY_MEMO[key] = (ex, beats, origins)
    return _RECOVERY_MEMO[key]


def _camera_events(ex: W.Extract) -> Dict[Tuple[int, int, int, int], Tuple[int, int, int]]:
    """``{(slot, subfile, seq, code): (local frame, abs tick, install tick)}``."""
    out: Dict[Tuple[int, int, int, int], Tuple[int, int, int]] = {}
    for s in ex.shots:
        for si, seq in enumerate(s.camera["sequences"]):
            for ci, c in enumerate(seq):
                word = c.get("frame") or 0
                if not word:
                    break
                local = frame_num(word)
                out[(s.slot, s.index, si, ci)] = (local, s.op.seq_tick + local - 1, s.op.seq_tick)
    return out


def lock_table(blob: bytes, source: str = "?", window: int = 6) -> List[LockRow]:
    """The camera-vs-phase lock pairs this container carries -- W1's two-clocks law as a table."""
    ex, beats, _origins = _machines_and_beats(blob, source)
    cams = _camera_events(ex)
    rows: List[LockRow] = []
    for image, slot, state, beat in beats:
        cand = [(k, v) for k, v in cams.items() if k[0] == slot]
        if not cand:
            continue
        (k, v) = min(cand, key=lambda kv: (abs(kv[1][1] - beat), kv[1][1]))
        if abs(v[1] - beat) > window:
            continue
        rows.append(LockRow(LockId(image, state, k[0], k[1], k[2], k[3]), beat, v[1], v[0], v[2]))
    rows.sort(key=lambda r: (r.ident.machine, r.beat))
    return rows


def relock(blob: bytes, source: str, idents: Sequence[LockId]) -> Dict[LockId, LockRow]:
    """Re-time a FIXED set of lock identities against another container's bytes."""
    ex, beats, _origins = _machines_and_beats(blob, source)
    bmap = {(image, state): beat for image, _slot, state, beat in beats}
    cams = _camera_events(ex)
    out: Dict[LockId, LockRow] = {}
    for idt in idents:
        beat = bmap.get((idt.machine, idt.state))
        cam = cams.get((idt.slot, idt.subfile, idt.seq_index, idt.code_index))
        if beat is None or cam is None:
            raise RetimeError("lock identity %r vanished from the patched container -- a retime must "
                              "MOVE a pair, never delete one" % (idt,))
        out[idt] = LockRow(idt, beat, cam[1], cam[0], cam[2])
    return out


#: the pairing window ``lock_table`` uses.  Corpus-measured lead distribution over the 48 boundaries
#: that DO pair: |lead| <= 1 on 35 of them, but the tail runs -6..+5.  ef227's uniform -1 is the
#: tightest case in the corpus, not the norm -- so a cut is taken from the boundary's OWN lead.
LOCK_WINDOW = 6


#: the nominal stretch the report probes E2/E3 with.  Small on purpose: the point is whether an
#: anchor and a frame-edit set EXIST at this boundary, not whether some particular N fits.
PROBE_N = 1


@dataclass
class PairQuality:
    """How well this effect's two clocks actually pair -- published, never assumed."""
    beats_total: int
    pairs_found: int
    nn_distances: List[int]                      # |cam - beat| for the nearest camera event, per beat
    duplicate_codes: Dict[Tuple[int, int, int, int], List[str]]
    window: int = LOCK_WINDOW

    @property
    def collisions(self) -> int:
        return sum(1 for v in self.duplicate_codes.values() if len(v) > 1)

    @property
    def verdict(self) -> str:
        if not self.beats_total:
            return "no beats"
        if not self.pairs_found:
            return "NO LOCK -- not one camera event lands within %d ticks of any beat" % self.window
        frac = self.pairs_found / self.beats_total
        tag = "LOCKED" if frac >= 0.75 and not self.collisions else "LOOSELY CORRELATED"
        return ("%s -- %d of %d beats pair (%.0f%%), %d Code collision(s)"
                % (tag, self.pairs_found, self.beats_total, 100 * frac, self.collisions))


@dataclass
class BoundaryFlags:
    """What each of the four clocks could derive at ONE phase boundary.

    A row is the boundary at the END of ``state`` -- the tick its successor begins on.  That is the
    tick every clock in this rung is measured against: the threshold that moves belongs to ``state``,
    but the lock pair, the sequence anchor, the camera cut and the outer text's ``Wait`` are all
    anchored to where the NEXT phase starts.
    """
    machine: str
    state: int
    next_state: Optional[int]
    beat: int                                    # the successor's start tick == the boundary
    cut: Optional[int]                           # the paired camera event's tick, or None
    lead: Optional[int]
    origin: int
    #: if THIS boundary were the cut: the machines whose RUN_PROGRAM fires before it (their clocks
    #: do NOT ride the sequence shift, so an E1-less retime drifts their post-cut leads by N) and
    #: the machines started at or after it (they ride the presentation and their leads survive).
    #: This is the classification ``check_alignment`` now makes -- program origin, never chunk slot.
    upstream_machines: Tuple[str, ...] = ()
    downstream_machines: Tuple[str, ...] = ()
    e1_threshold: str = ""                       # the slti site, or why not
    e1_recips: str = ""                          # reciprocals found / peers / disposition, or refusal
    e2: str = ""                                 # exact | containing (slack k) | none
    e3: str = ""                                 # pass (k words) | straddle | no-shot | ...
    e4: str = ""                                 # anchor + PlayerSequence verdict, or "(no install)"


@dataclass
class EffectReport:
    effect: int
    source: str
    machines: List[Tuple[str, int, int, Optional[int]]]   # (image, phases, total ticks, origin)
    quality: PairQuality
    locks: List[LockRow]
    boundaries: List[BoundaryFlags]
    notes: List[str] = field(default_factory=list)


def _nearest(cams: Dict, slot: int, beat: int) -> Optional[Tuple[Tuple, Tuple]]:
    cand = [(k, v) for k, v in cams.items() if k[0] == slot]
    if not cand:
        return None
    return min(cand, key=lambda kv: (abs(kv[1][1] - beat), kv[1][1]))


def _e2_flag(blob: bytes, cut: int) -> str:
    """Exact / containing / none, and the containing WAIT's slack when there is no exact anchor."""
    try:
        a = find_seq_anchor(blob, cut, PROBE_N)
        return "exact (WAIT @%#x, %d -> %d)" % (a.op_at, a.from_tick, a.to_tick)
    except RetimeError:
        pass
    waits = [o for o in seq_ops(blob) if o.code == OP_WAIT and o.arg1 == 0]
    holding = [w for w in waits if w.tick < cut < w.tick + w.arg2]
    if len(holding) == 1:
        w = holding[0]
        return ("containing (WAIT @%#x spans %d -> %d, slack %d) -- an exact anchor needs the "
                "record SPLIT, a byte insert never cast" % (w.at, w.tick, w.tick + w.arg2,
                                                            w.tick + w.arg2 - cut))
    ending = [w for w in waits if w.tick + w.arg2 == cut]
    if len(ending) > 1:
        return "AMBIGUOUS (%d WAITs end on tick %d)" % (len(ending), cut)
    return "none (no WAIT ends on or contains tick %d)" % cut


def _e3_flag(ex: W.Extract, slot: int, subfile: int, cut: int) -> str:
    shot = next((s for s in ex.shots if s.slot == slot and s.index == subfile), None)
    if shot is None:
        return "no-shot (chunk %d sub-file %d resolves to no camera block)" % (slot, subfile)
    cut_local = cut - shot.op.seq_tick + 1
    try:
        edits = find_frame_edits(shot, cut_local, PROBE_N)
        return "pass (%d frame word(s) at or after local %d)" % (len(edits), cut_local)
    except RetimeError as exc:
        head = str(exc).split(":")[0].split("--")[0].strip()
        if "STRADDLE" in str(exc):
            return "straddle (a pre-cut interpolation is still running at local %d)" % cut_local
        return "refused (%s)" % head[:70]


def _e4_flag(game_root, effect: int, boundary: int) -> str:
    if game_root is None:
        return "(no install -- not probed)"
    src = _game_text_path(game_root, effect, "Sequence.seq")
    if not src.exists():
        return "no Sequence.seq"
    try:
        _lines, waits = parse_seq_text(src.read_bytes().decode("utf-8"))
    except Exception as exc:                                 # pragma: no cover
        return "Sequence.seq unreadable (%s)" % type(exc).__name__
    hits = [w for w in waits if w.start <= boundary < w.end]
    anchor = ("anchor Wait #%d (%d -> %d)" % (hits[0].index, hits[0].start, hits[0].end)
              if len(hits) == 1 else "NO unique Wait spans outer tick %d (%d hits, %d Wait lines)"
              % (boundary, len(hits), len(waits)))
    ps = _game_text_path(game_root, effect, "PlayerSequence.seq")
    if not ps.exists():
        return "%s; no PlayerSequence.seq" % anchor
    try:
        _l2, pw = parse_seq_text(ps.read_bytes().decode("utf-8"))
    except Exception:                                        # pragma: no cover
        return "%s; PlayerSequence.seq unreadable" % anchor
    pmax = pw[-1].end if pw else 0
    return ("%s; PlayerSequence %d Wait line(s) reaching tick %d -- %s"
            % (anchor, len(pw), pmax,
               "CO-RETIME NEEDED" if pmax > boundary else "no beat after the boundary"))


def effect_report(blob: bytes, effect: int, game_root=None, window: int = LOCK_WINDOW,
                  derive: bool = True) -> EffectReport:
    """The per-effect two-clocks alignment report: pairing quality + per-boundary derivability."""
    source = "ef%03d" % effect
    ex, beats, origins = _machines_and_beats(blob, source)
    cams = _camera_events(ex)
    rows = lock_table(blob, source, window)
    machines = recover_machines(blob, source)
    mach_rows = [(m.image, len(m.phases),
                  (m.phases[-1].start_tick if m.phases else 0), origins.get(m.image))
                 for m in machines]

    nn: List[int] = []
    dup: Dict[Tuple[int, int, int, int], List[str]] = {}
    for image, slot, state, beat in beats:
        hit = _nearest(cams, slot, beat)
        if hit is None:
            continue
        k, v = hit
        nn.append(abs(v[1] - beat))
        if abs(v[1] - beat) <= window:
            dup.setdefault(k, []).append("%s s%d" % (image, state))
    quality = PairQuality(len(beats), len(rows), nn, dup, window)

    by_ident = {(r.ident.machine, r.ident.state): r for r in rows}
    beat_of = {(image, state): tick for image, _slot, state, tick in beats}
    bounds: List[BoundaryFlags] = []
    for m in machines:
        origin = origins.get(m.image, 0)
        for ph in m.phases:
            # a terminal phase has no boundary to move -- it ends when something else ends it, and
            # a self-transition is a per-tick loop, not a boundary between two phases
            if ph.next_state is None or ph.next_state == ph.state \
                    or (m.image, ph.next_state) not in beat_of:
                continue
            beat = beat_of[(m.image, ph.next_state)]
            row = by_ident.get((m.image, ph.next_state))
            cut = row.cam if row else None
            lead = row.lead if row else None
            e1_thr, e1_rec = _e1_flags(blob, effect, m.image, ph.state, derive)
            e2 = _e2_flag(blob, cut) if cut is not None else "(no lock pair -- no cut to anchor)"
            e3 = (_e3_flag(ex, row.ident.slot, row.ident.subfile, cut) if row is not None
                  else "(no lock pair -- no shot named)")
            e4 = _e4_flag(game_root, effect, beat)
            ref = cut if cut is not None else beat
            ups = tuple(sorted(k for k, v in origins.items() if v < ref))
            downs = tuple(sorted(k for k, v in origins.items() if v >= ref))
            bounds.append(BoundaryFlags(
                machine=m.image, state=ph.state, next_state=ph.next_state, beat=beat,
                cut=cut, lead=lead, origin=origin,
                upstream_machines=ups, downstream_machines=downs,
                e1_threshold=e1_thr, e1_recips=e1_rec, e2=e2, e3=e3, e4=e4))
    notes = []
    if ex.dynamic:
        notes.append("%d camera op(s) resolve DYNAMICALLY -- their blocks are not statically named, "
                     "so any boundary they carry is invisible to this table" % ex.dynamic)
    if not rows:
        notes.append("NO lock pair anywhere in this effect: the two clocks are not demonstrably "
                     "locked here, and W1's law must not be quoted at it")
    return EffectReport(effect, source, mach_rows, quality, rows, bounds, notes)


def _e1_flags(blob: bytes, effect: int, image: str, state: int, derive: bool) -> Tuple[str, str]:
    """``(threshold site, reciprocal census)`` from :mod:`retime_derive`, or the refusal that stopped it."""
    if not derive:
        return "(not probed)", "(not probed)"
    try:
        from . import retime_program as RD
    except Exception as exc:                                 # pragma: no cover
        return "(unavailable: %s)" % exc, "(unavailable)"
    try:
        t = RD.analyse_target(blob, effect, image, state)
    except RD.DeriveRefusal as exc:
        return "x", "REFUSED: %s" % str(exc).splitlines()[0][:100]
    except Exception as exc:            # one odd phase must not take down a whole effect's report
        return "x", "ERROR in the E1 probe: %s: %s" % (type(exc).__name__, str(exc)[:80])
    thr = "OK  slti imm %d at image %#06x = file %#08x" % (t.threshold, t.guard_off,
                                                           t.guard_file_off)
    if t.derivable:
        # V2's finding: `t.derivable` is the ANALYSIS flag; the WRITER can still refuse (ef381:c4 s4,
        # two retuned ramps wanting the same byte).  The label -- and therefore the --corpus footer,
        # which counts this substring -- must be end-to-end, so run the mandatory N=0 identity gate
        # before calling anything DERIVABLE.
        try:
            RD.assert_identity(t, blob)
        except RD.DeriveRefusal as exc:
            return thr, ("%d reciprocal(s), %d peer copy(ies); WRITER-REFUSED: %s"
                         % (len(t.reciprocals), t.peer_count, str(exc).splitlines()[0][:100]))
        rec = ("%d reciprocal(s), %d peer copy(ies); %d RETUNE, %d KEEP -- DERIVABLE"
               % (len(t.reciprocals), t.peer_count, len(t.retuned),
                  len(t.reciprocals) - len(t.retuned)))
    else:
        rec = ("%d reciprocal(s), %d peer copy(ies); REFUSED: %s"
               % (len(t.reciprocals), t.peer_count, t.refusals[0][:100]))
    return thr, rec


def report_lines(rep: EffectReport) -> List[str]:
    L = ["=" * 110,
         "ef%03d -- THE TWO-CLOCKS ALIGNMENT REPORT" % rep.effect,
         "=" * 110,
         "  machines (clean-switch class only):"]
    for image, nph, last, origin in rep.machines:
        L.append("     %-12s %2d phases, last starts at program tick %-4d  RUN_PROGRAM origin = %s"
                 % (image, nph, last, origin))
    q = rep.quality
    L.append("")
    L.append("  PAIRING QUALITY (window %d): %s" % (q.window, q.verdict))
    if q.nn_distances:
        srt = sorted(q.nn_distances)
        L.append("     nearest-neighbour |cam - beat| over %d beats: min %d, median %d, max %d"
                 % (len(srt), srt[0], srt[len(srt) // 2], srt[-1]))
    for k, v in sorted(q.duplicate_codes.items()):
        if len(v) > 1:
            L.append("     COLLISION: camera Code (slot %d sub %d seq %d code %d) is the nearest "
                     "neighbour of %s -- one Code cannot be the lock of two beats"
                     % (k[0], k[1], k[2], k[3], " and ".join(v)))
    L.append("")
    L.append("  PER-BOUNDARY DERIVABILITY")
    for b in rep.boundaries:
        L.append("   %-12s s%-3d -> %-5s beat %-5d cut %-6s lead %-5s  origin %d"
                 % (b.machine, b.state, b.next_state if b.next_state is not None else "term",
                    b.beat, b.cut if b.cut is not None else "--",
                    ("%+d" % b.lead) if b.lead is not None else "--", b.origin))
        L.append("       if this were the cut: %s do NOT ride the sequence shift; %s do"
                 % (", ".join(b.upstream_machines) or "(none)",
                    ", ".join(b.downstream_machines) or "(none)"))
        L.append("       E1 threshold : %s" % b.e1_threshold)
        L.append("       E1 program   : %s" % b.e1_recips)
        L.append("       E2 sequence  : %s" % b.e2)
        L.append("       E3 camera    : %s" % b.e3)
        L.append("       E4 outer text: %s" % b.e4)
    for n in rep.notes:
        L.append("  NOTE: %s" % n)
    return L


# ============================================================ (K) THE KIT LANE -- a target by name
#
# Everything above reads.  This section is the writer: it takes ``(machine, state, ticks)`` and
# nothing else, derives every site from the container, and builds one patched container plus one
# text override.  No offset is ever typed by an author; a spec's ``[retime.expect]`` table holds
# GUARDS (what the derivation must find), written by ``scaffold`` and checked here.

#: THE STAGING BASE -- a per-effect directory lands under it (the reskin and rescore lanes' posture)
STAGING_BASE = export.DEFAULT_OUT_DIR / "retime"
#: the revert script of a live DEPLOY, the name ``summon-retime revert`` looks for
DEPLOY_REVERT_PREFIX = "revert_summon_retime"
#: the revert script of a LOCAL staged tree.  A different name: the two share a work dir, and a
#: staged build must never replace the script that undoes a live override
STAGED_REVERT_PREFIX = "revert_summon_retime_staged"

_SPEC_KEYS = frozenset(("retime",))
_RETIME_KEYS = frozenset(("effect", "label", "expect_sha256", "machine", "state", "ticks",
                          "acknowledge_dynamic_ops", "acknowledge_unread_programs",
                          "acknowledge_engine_record", "expect", "text"))
#: ``program_sites`` is deliberately NOT a guard: how many sites a retime rewrites depends on N (a
#: reciprocal whose shift has to change gains a site), so a count taken at the identity is not the
#: count at any other length.
_EXPECT_KEYS = frozenset(("threshold", "cut_tick", "beat", "lead",
                          "wait_offset", "wait_time", "frame_words", "shots"))
_TEXT_KEYS = frozenset(("delta", "boundary_outer_tick", "expect_sha256", "expect_wait_index",
                        "expect_wait_time", "acknowledge_uncoretimed", "expect_player_sha256"))

#: ticks per second on the sequence clock (``BattleTPS``); used only to print seconds beside ticks
TICKS_PER_SECOND = 15


def staging_root(effect: int, root=None) -> str:
    """The per-effect staging WORK dir, ``<root or STAGING_BASE>/ef###``."""
    return os.path.join(str(root or STAGING_BASE), "ef%03d" % int(effect))


def default_mod_root(effect: int, root=None) -> str:
    return os.path.join(staging_root(effect, root), "mod")


def recover_machines(blob: bytes, source: str):
    """The CLEAN state machines of this container's program images, in chunk order.

    A machine that is not clean (no switch, or a dispatch that could not be read) is not returned:
    nothing in this module retimes a phase it could not recover end to end."""
    out = []
    for rec in S.recover_container(blob, source):
        if rec.machine is not None and rec.verdict == "clean":
            out.append(rec.machine)
    return tuple(out)


def _bool(table: dict, key: str, where: str) -> bool:
    """A safety acknowledgement must be a literal boolean, never inferred from a truthy string."""
    v = table.get(key, False)
    if not isinstance(v, bool):
        raise RetimeError("%s.%s must be a BOOLEAN (true/false), not %r. A safety acknowledgement "
                          "is stated, never inferred from a truthy string." % (where, key, v))
    return v


def _unknown(where: str, got, known) -> None:
    bad = sorted(k for k in got if k not in known)
    if bad:
        raise RetimeError("%s: unknown key(s) %s. Known keys: %s. (A key this reader ignores is a "
                          "line of the spec that does nothing.)"
                          % (where, ", ".join(repr(b) for b in bad), ", ".join(sorted(known))))


def check_spec(spec: dict, where: str = "the spec") -> dict:
    """Validate a retime spec's shape.  Called by :func:`load_spec` AND :func:`build_retime`, because
    the build also takes in-memory specs -- a law checked on one of two entry paths has a hole."""
    _unknown("%s top level" % where, spec, _SPEC_KEYS)
    r = spec.get("retime")
    if not isinstance(r, dict):
        raise RetimeError("%s has no [retime] table" % where)
    _unknown("%s [retime]" % where, r, _RETIME_KEYS)
    for need in ("effect", "machine", "state", "ticks"):
        if need not in r:
            raise RetimeError("[retime] needs `%s`. `ff9mapkit summon-retime clocks --ef N` lists "
                              "the machines and states of an effect." % need)
    for key in ("effect", "state", "ticks"):
        if not isinstance(r[key], int) or isinstance(r[key], bool):
            raise RetimeError("[retime].%s must be a whole number, not %r" % (key, r[key]))
    if not isinstance(r["machine"], str) or not r["machine"].strip():
        raise RetimeError("[retime].machine must name a program image, e.g. \"c0\", not %r"
                          % (r["machine"],))
    _bool(r, "acknowledge_dynamic_ops", "[retime]")
    _bool(r, "acknowledge_unread_programs", "[retime]")
    _bool(r, "acknowledge_engine_record", "[retime]")
    exp = r.get("expect", {})
    if not isinstance(exp, dict):
        raise RetimeError("[retime.expect] must be a table")
    _unknown("%s [retime.expect]" % where, exp, _EXPECT_KEYS)
    txt = r.get("text", {})
    if not isinstance(txt, dict):
        raise RetimeError("[retime.text] must be a table")
    _unknown("%s [retime.text]" % where, txt, _TEXT_KEYS)
    _bool(txt, "acknowledge_uncoretimed", "[retime.text]")
    return spec


def load_spec(path) -> dict:
    """Parse and VALIDATE a retime spec toml.  Every table and key is checked; unknown keys refuse."""
    with open(path, "rb") as fh:
        spec = tomllib.load(fh)
    return check_spec(spec, str(path))


# ---------------------------------------------------------------- the target
@dataclass
class Resolved:
    """One phase boundary, located on both clocks."""
    effect: int
    image: str                  # "ef227:c0"
    slot: int
    state: int
    next_state: int
    threshold_ticks: Optional[int]
    origin: int                 # the tick this machine's RUN_PROGRAM fires on
    beat: int                   # the tick the NEXT phase starts on -- the boundary
    cut_tick: int               # the camera event locked to it; every later tick moves
    lock: LockRow

    @property
    def lead(self) -> int:
        return self.lock.lead


def _image_label(effect: int, machine: str) -> str:
    m = str(machine).strip()
    return m if ":" in m else "ef%03d:%s" % (effect, m)


def resolve(blob: bytes, effect: int, machine: str, state: int) -> Resolved:
    """Find ``(machine, state)``'s END on both clocks, or say exactly why it cannot be the cut."""
    source = "ef%03d" % effect
    image = _image_label(effect, machine)
    recs = S.recover_container(blob, source)
    by_image = {rec.image: rec for rec in recs}
    if image not in by_image:
        raise RetimeError("ef%03d has no program image %r. Its images: %s."
                          % (effect, machine, ", ".join(sorted(by_image)) or "(none)"))
    rec = by_image[image]
    if rec.verdict != "clean" or rec.machine is None:
        raise RetimeError(
            "%s cannot be retimed: its program was not recovered as a clean state machine "
            "(%s%s). A retime moves a phase's threshold, and there is no phase to name here."
            % (image, rec.verdict, (": " + rec.reason) if rec.reason else ""))
    m = rec.machine
    ph = next((p for p in m.phases if p.state == state), None)
    if ph is None:
        raise RetimeError("%s has no state %d on its phase spine. Its states, in order: %s."
                          % (image, state, ", ".join(str(p.state) for p in m.phases)))
    if ph.next_state is None or ph.next_state == ph.state:
        raise RetimeError(
            "%s state %d has no boundary to move: it %s. A retime lengthens a phase that ENDS on "
            "its own clock." % (image, state,
                                "is the last phase (it ends when something else ends it)"
                                if ph.next_state is None else "loops on itself every tick"))
    ex, beats, origins = _machines_and_beats(blob, source)
    beat_of = {(img, st): tick for img, _slot, st, tick in beats}
    if (image, ph.next_state) not in beat_of or image not in origins:
        raise RetimeError("%s state %d's successor (state %d) has no tick on the sequence clock -- "
                          "no RUN_PROGRAM op starts this image's first program"
                          % (image, state, ph.next_state))
    beat = beat_of[(image, ph.next_state)]
    rows = {(r.ident.machine, r.ident.state): r for r in lock_table(blob, source, LOCK_WINDOW)}
    row = rows.get((image, ph.next_state))
    if row is None:
        raise RetimeError(
            "%s state %d -> %d (tick %d) has NO LOCK PAIR: no camera keyframe lands within %d "
            "ticks of that boundary, so there is no camera event to cut at and nothing that shows "
            "the two clocks are locked here. `summon-retime clocks --ef %d` lists the boundaries "
            "that do pair." % (image, state, ph.next_state, beat, LOCK_WINDOW, effect))
    if row.lead > 0:
        raise RetimeError(
            "%s state %d -> %d: the camera event locked to this boundary TRAILS it (keyframe at "
            "tick %d, phase boundary at tick %d, lead %+d). A cut is taken at the camera event, "
            "and here that would leave tick(s) %d..%d -- after the phase has ended -- on the old "
            "schedule. Only a boundary whose camera event anticipates or meets the beat is "
            "retimed; no cast has ever been made of the other kind."
            % (image, state, ph.next_state, row.cam, beat, row.lead, beat, row.cam - 1))
    if row.cam <= origins[image] + ph.start_tick:
        raise RetimeError(
            "%s state %d: the camera event locked to its end (tick %d) is not after the phase's "
            "own start (tick %d) -- there is no span to lengthen"
            % (image, state, row.cam, origins[image] + ph.start_tick))
    return Resolved(effect, image, W._machine_slot(m), state, ph.next_state, ph.ticks,
                    origins[image], beat, row.cam, row)


# ---------------------------------------------------------------- E3, for every shot that needs it
@dataclass
class ShotEdit:
    letter: str
    shot: "W.Shot" = field(repr=False)
    cut_local: int = 0
    edits: List[FrameEdit] = field(default_factory=list)


def shot_edits(ex: "W.Extract", cut_tick: int, n: int) -> List[ShotEdit]:
    """Every camera block whose own frame words must move: installed BEFORE the cut, with a keyframe
    at or after it.  A block installed at or after the cut rides the sequence shift and is untouched.

    THE SHARED-BLOCK REFUSAL.  A block's frame words are counted from its own install.  If one block
    is installed by more than one camera op, moving its words for one install moves them for all, so
    a block that needs edits and is installed twice is refused."""
    by_span: Dict[Tuple[int, int], List[int]] = {}
    for i, s in enumerate(ex.shots):
        by_span.setdefault((s.lo, s.hi), []).append(i)
    out: List[ShotEdit] = []
    for i, s in enumerate(ex.shots):
        if s.op.seq_tick >= cut_tick:
            continue
        cut_local = cut_tick - s.op.seq_tick + 1                 # abs = install + local - 1
        if not any(c.local >= cut_local for c in code_sites(s)):
            continue                                             # every keyframe is before the cut
        letter = W._SHOT_LETTERS[i % 26]
        twins = by_span[(s.lo, s.hi)]
        if len(twins) > 1:
            raise RetimeError(
                "shot %s's camera block (chunk %d sub-file %d) is installed by %d camera ops "
                "(shots %s). Its frame words are counted from each install, so moving them for the "
                "install before the cut would move them for the others too. Refused."
                % (letter, s.slot, s.index, len(twins),
                   ", ".join(W._SHOT_LETTERS[j % 26] for j in twins)))
        try:
            edits = find_frame_edits(s, cut_local, n)
        except RetimeError as exc:
            raise RetimeError("shot %s (chunk %d sub-file %d, installed at tick %d): %s"
                              % (letter, s.slot, s.index, s.op.seq_tick, exc))
        out.append(ShotEdit(letter, s, cut_local, edits))
    return out


# ---------------------------------------------------------------- what else runs before the cut
def unread_programs(blob: bytes, effect: int, target: Resolved) -> List[str]:
    """Programs started before the cut whose clocks this module cannot show are safe.

    A program whose ``RUN_PROGRAM`` fires at or after the cut rides the sequence shift whole.  One
    started BEFORE the cut keeps its own time.  The stretched machine is handled; any other one is
    named here: a clean machine with beats after the cut (they would stay put while the
    presentation moves), a program that is not a clean machine, or a second program of an image
    whose first is the only one recovered."""
    source = "ef%03d" % effect
    ex, beats, origins = _machines_and_beats(blob, source)
    recs = {rec.image: rec for rec in S.recover_container(blob, source)}
    out: List[str] = []
    for (slot, prog), tick in sorted(ex.walk.program_starts.items()):
        image = "%s:c%d" % (source, slot)
        if prog != 0:
            if tick < target.cut_tick or slot == target.slot:
                out.append("%s program %d (started at tick %d): only an image's first program "
                           "is recovered, so this one's clock is unread" % (image, prog, tick))
            continue
        if tick >= target.cut_tick or image == target.image:
            continue
        rec = recs.get(image)
        if rec is None or rec.verdict != "clean" or rec.machine is None:
            out.append("%s (started at tick %d): %s%s -- its clock is unread"
                       % (image, tick, rec.verdict if rec else "not an image",
                          (", " + rec.reason) if rec and rec.reason else ""))
            continue
        late = [(st, t) for img, _s, st, t in beats if img == image and t > target.cut_tick]
        if late:
            out.append("%s (started at tick %d) has %d phase beat(s) after the cut (first: state "
                       "%d at tick %d) -- they keep their ticks while the presentation moves"
                       % (image, tick, len(late), late[0][0], late[0][1]))
    return out


# ---------------------------------------------------------------- E4, general
def text_edit(game_root, effect: int, boundary: int, delta: int,
              expect: Optional[dict] = None) -> TextEdit:
    """E4: the ONE ``Wait: Time=`` line of the install's ``Sequence.seq`` whose span covers the
    boundary, moved by ``delta``.  Found by its SPAN, never by its text."""
    expect = expect or {}
    name = "Sequence.seq"
    src = _game_text_path(game_root, effect, name)
    if not src.exists():
        raise RetimeError(
            "ef%03d has no text sequence at %s. The engine re-issues this effect's sounds, fades "
            "and damage cue from that file; without it there is no outer clock to move with the "
            "retime, and none of the cast-proven route applies." % (effect, src))
    raw = src.read_bytes()
    got = _sha(raw)
    want = expect.get("expect_sha256")
    if want and got != str(want):
        raise RetimeError(
            "%s sha256 %s is not the %s this spec was derived against. The install's text "
            "sequence changed (another mod, or a Memoria update), so the line this edit moves may "
            "no longer be the line that covers the boundary. Re-run `summon-retime scaffold`."
            % (src, got, want))
    text = raw.decode("utf-8")
    lines, waits = parse_seq_text(text)
    if "".join(lines) != text:                               # pragma: no cover
        raise RetimeError("%s: the line split did not round-trip" % src)
    hits = [w for w in waits if w.start <= boundary < w.end]
    if len(hits) != 1:
        raise RetimeError(
            "%s: expected exactly one `Wait: Time=` line spanning outer tick %d; found %d (of %d "
            "Wait lines, the script ends at tick %d). The outer text clock has no single line that "
            "carries everything after this boundary."
            % (src, boundary, len(hits), len(waits), waits[-1].end if waits else 0))
    anchor = hits[0]
    if "expect_wait_index" in expect and int(expect["expect_wait_index"]) != anchor.index:
        raise RetimeError("the Wait covering outer tick %d is #%d, the spec guards #%d"
                          % (boundary, anchor.index, int(expect["expect_wait_index"])))
    if "expect_wait_time" in expect and int(expect["expect_wait_time"]) != anchor.time:
        raise RetimeError("the anchor Wait holds Time=%d, the spec guards %d"
                          % (anchor.time, int(expect["expect_wait_time"])))
    new_time = anchor.time + delta
    if new_time < 1:
        raise RetimeError("the anchor Wait (Time=%d) would become Time=%d; a shrink may not take "
                          "a Wait to zero or below" % (anchor.time, new_time))
    old_line = lines[anchor.line_no]
    new_line, n_sub = _TIME_RE.subn(lambda m: m.group(1) + str(new_time), old_line, count=1)
    if n_sub != 1:                                           # pragma: no cover
        raise RetimeError("could not rewrite the anchor Wait line")
    out = list(lines)
    out[anchor.line_no] = new_line
    new_text = "".join(out)
    changed = [i for i, (a, b) in enumerate(zip(lines, out)) if a != b]
    if changed != ([anchor.line_no] if delta else []) or len(out) != len(lines):
        raise RetimeError("the text edit touched lines %s; exactly one was allowed" % changed)
    _nl, new_waits = parse_seq_text(new_text)
    moved = 0
    for a, b in zip(waits, new_waits):
        want_start = a.start + (delta if a.start >= anchor.end else 0)
        if b.start != want_start:
            raise RetimeError("Wait #%d now starts at tick %d, expected %d"
                              % (a.index, b.start, want_start))
        if a.index != anchor.index and b.time != a.time:
            raise RetimeError("Wait #%d's Time changed and it is not the anchor" % a.index)
        # A beat MOVED if it was after the anchor in the stock file.  Its new start is the wrong
        # thing to test: on a shortening the Wait right after the anchor now starts before the
        # anchor's stock end, and it was never counted (the study's `build_text_edit` has the same
        # test, and was only ever run at +48).
        if a.start >= anchor.end:
            moved += 1
    diff = "".join(difflib.unified_diff(
        lines, out, fromfile="install/%s/ef%03d/%s" % (TEXT_SUBPATH, effect, name),
        tofile="mod/%s/ef%03d/%s" % (TEXT_SUBPATH, effect, name), n=0))
    data = new_text.encode("utf-8")
    return TextEdit(path=str(src), dest_rel="%s/ef%03d/%s" % (TEXT_SUBPATH, effect, name),
                    stock_sha=got, new_sha=_sha(data), anchor=anchor, new_time=new_time,
                    delta=delta, boundary=boundary,
                    stock_total=waits[-1].end if waits else 0,
                    new_total=new_waits[-1].end if new_waits else 0,
                    moved_beats=moved, diff=diff, data=data)


def player_audit(game_root, effect: int, boundary: int, acknowledged: bool,
                 expect_sha: Optional[str] = None) -> Optional[PlayerAudit]:
    """Does the caster's own script (``PlayerSequence.seq``) carry a timed beat after the boundary?

    If it does, that beat keeps its stock tick and drifts by the retime's delta.  This module moves
    one line of ``Sequence.seq`` and never edits the caster's script, so that case is REFUSED unless
    the spec states the drift is intended."""
    name = "PlayerSequence.seq"
    src = _game_text_path(game_root, effect, name)
    if not src.exists():
        return None
    raw = src.read_bytes()
    got = _sha(raw)
    if expect_sha and got != str(expect_sha):
        raise RetimeError("%s sha256 %s is not the %s this spec was derived against. Re-run "
                          "`summon-retime scaffold`." % (src, got, expect_sha))
    lines, waits = parse_seq_text(raw.decode("utf-8"))
    timed: List[Tuple[int, int, str]] = []
    cum = 0
    for i, ln in enumerate(lines):
        s = ln.strip()
        m = _WAIT_RE.match(s)
        if m:
            cum += int(m.group(1))
            timed.append((i, cum, "Wait"))
        elif "Time" in s and "=" in s:
            timed.append((i, cum, s.split(":", 1)[0].strip()))
    max_tick = waits[-1].end if waits else 0
    if max_tick > boundary:
        verdict = ("%d `Wait: Time=` line(s), its clock reaches tick %d, past the boundary at %d"
                   % (len(waits), max_tick, boundary))
        if not acknowledged:
            raise RetimeError(
                "%s CARRIES TIMED BEATS AFTER THE BOUNDARY: %s. A retime moves one line of "
                "Sequence.seq and leaves the caster's script alone, so those beats would keep "
                "their stock ticks and drift by the retime's delta. Set `[retime.text] "
                "acknowledge_uncoretimed = true` to state that the drift is intended."
                % (name, verdict))
    else:
        verdict = ("%d `Wait: Time=` line(s); its clock never passes tick %d, so no beat lands "
                   "after the boundary at %d. Left untouched." % (len(waits), max_tick, boundary))
    return PlayerAudit(str(src), got, len(waits), max_tick, boundary, timed, verdict,
                       acknowledged=acknowledged)


# ---------------------------------------------------------------- the engine record
@dataclass(frozen=True)
class EngineRun:
    """What the game's own effect engine did with one retimed phase, as measured outside the game.

    Three kinds of phase have been found, and ``period`` says which this is:

    * ``1``: clean at every length run.  Bahamut's entrance.
    * ``K > 1``: clean only when N is a multiple of K.  The phase leaves something that cycles every
      K frames, and any other length leaves it out of step.  Ark, with K = 8.
    * ``0``: clean at no length.  The phase leaves a motion running that no length can put back.

    The lengths actually run are listed, and each must agree with the rule (:func:`check_record`).
    A length that was not run is judged by the rule, and every report says it was not run.

    THE RULE SPEAKS ONLY BETWEEN THE SHORTEST AND THE LONGEST CLEAN LENGTH RUN.  Ark was predicted
    clean at every multiple of 8; -8 held and -16 did not (shortened to 9 ticks the phase spawns
    less, and later particles differ for 600 frames).  So a length outside the span of clean runs is
    NOT clean, whatever the period says, until someone runs it."""
    #: the lengths (ticks) at which the retimed run was the stock run, N frames later, after the phase
    clean: Tuple[int, ...]
    #: the lengths at which it was not
    not_clean: Tuple[int, ...]
    #: the rule the runs support (above)
    period: int
    #: sha256 of the program image the runs were made on; a container whose program differs is
    #: not the container this record is about
    program_sha256: str
    said: str

    def verdict(self, n: int) -> bool:
        """Clean at ``n``: what the run said if it was run, else what the rule says."""
        if n in self.clean:
            return True
        if n in self.not_clean:
            return False
        return self.in_span(n) and self.period > 0 and n % self.period == 0

    def was_run(self, n: int) -> bool:
        return n in self.clean or n in self.not_clean

    def in_span(self, n: int) -> bool:
        """Between the shortest and the longest clean length run (n = 0, the identity, always)."""
        return n == 0 or (bool(self.clean) and min(self.clean) <= n <= max(self.clean))

    @property
    def rule(self) -> str:
        if self.period == 0 or not self.clean:
            return "clean at no length"
        span = "from %+d to %+d ticks" % (min(self.clean), max(self.clean))
        if self.period == 1:
            return "clean at every length %s" % span
        return "clean at a multiple of %d ticks, %s" % (self.period, span)


#: THE ENGINE RECORD.  Every phase the byte-level checks pass, with what the native effect engine did
#: when it was handed the retimed container (``studies/custom-summons/tier-w/retime_kit_headless.py``:
#: the plugin stepped outside the game with its random generator pinned, stock beside retimed).
#:
#: A CLEAN retime changes one thing: the phase is N ticks longer.  On the engine that means the run is
#: identical to stock until the phase begins, and identical to stock N frames later from the phase's
#: end to the end of the effect, on every column the host records (the projection distance, the
#: summon slot and bones, the creature's root, the native view matrix, the primitives per frame).
#:
#: WHY THIS TABLE EXISTS.  ``ef227:c0`` state 2 passes every gate in :func:`self_check`.  On the engine
#: the creature keeps moving at the phase's own rate for the added ticks and stays that far off its
#: path until the next program takes over.  Nothing in the bytes this module reads says so: the motion
#: is a plain per-tick rate, not a ramp normalised to the phase's length, so there is no reciprocal to
#: find.  A phase is therefore built without question only when its record says the length asked for
#: is clean.  The study board re-measures each row and fails if this table says otherwise.
#:
#: CLEAN IS SOMETIMES A PROPERTY OF THE LENGTH.  Ark's phase leaves an emitter that fires every 8
#: frames; at a length that is not a multiple of 8 it fires out of step with stock for 73 frames, one
#: primitive more or fewer on about 19 of them.  The rule was registered as a prediction from five runs
#: and then tested at four more (``RETIME-KIT.md`` in the tier-w study).
ENGINE_RECORD: Dict[Tuple[int, str, int], EngineRun] = {
    (227, "c0", 0): EngineRun(
        (-18, -12, -6, 1, 2, 3, 4, 6, 7, 9, 12, 18, 24, 36, 48, 60, 72, 96), (), 1,
        "5131c9c212f72ce25b284a55a8f6807c47f15dabcec963e216a6b5ac820605b7",
        "Bahamut's entrance. At every length run, every recorded column equals the stock run N "
        "frames earlier from the phase's end to the end of the effect. Cast in game at +48 on "
        "2026-07-26."),
    (227, "c0", 2): EngineRun(
        (), (-6, 7, 12, 24, 48), 0,
        "5131c9c212f72ce25b284a55a8f6807c47f15dabcec963e216a6b5ac820605b7",
        "Bahamut, c0 state 2. The creature keeps moving at this phase's own rate for the added "
        "ticks: its root ends 384 units per added tick off the stock path and stays there on all 96 "
        "frames until the next program takes over (-9,216 at +24, -18,432 at +48). At +24, 64 of "
        "those 96 frames draw fewer than half the primitives stock draws."),
    (381, "c3", 4): EngineRun(
        (-8, 24, 48, 72, 96), (-16, -12, -6, 7, 12, 36), 8,
        "c271da0b3fbb435e57d411b6ffaa8073d78d2f517ab4f6b2d3a0754e9ab466ca",
        "Ark. At a multiple of 8 ticks every recorded column equals the stock run N frames earlier "
        "from the phase's end to the end of the effect. At any other length an emitter that fires "
        "every 8 frames is out of step for the 73 frames after the phase: one primitive more or "
        "fewer on about 19 of them, nothing else. Shortened by 16 (9 ticks left) the phase spawns "
        "less: the primitive count differs on 129 frames up to 600 frames later, by up to 22. "
        "Never cast."),
}


def check_record(record: Optional[Dict[Tuple[int, str, int], EngineRun]] = None) -> List[str]:
    """Every row's measured lengths agree with its own rule.  ``[]`` when they do."""
    out = []
    for key, rec in sorted((record or ENGINE_RECORD).items()):
        if rec.period < 0:
            out.append("%r: period %d is not a rule" % (key, rec.period))
        both = set(rec.clean) & set(rec.not_clean)
        if both:
            out.append("%r: %s listed both clean and not clean" % (key, _lengths(both)))
        for n in rec.clean:
            if not (rec.period > 0 and n % rec.period == 0):
                out.append("%r: %+d ran clean, and the rule (%s) says it is not" % (key, n, rec.rule))
        for n in rec.not_clean:
            if rec.in_span(n) and rec.period > 0 and n % rec.period == 0:
                out.append("%r: %+d ran NOT clean, and the rule (%s) says it is" % (key, n, rec.rule))
    return out


def _lengths(ns) -> str:
    return ", ".join("%+d" % n for n in sorted(ns)) or "none"


def engine_clean(rec: Optional[EngineRun], n: int) -> bool:
    """Does the record let a build at ``n`` ticks through without an acknowledgement?

    Only when it says this length is clean.  ``n = 0`` (the identity a scaffold is written at) is
    clean under every rule but "clean at no length", so a scaffold of such a phase builds as written."""
    return rec is not None and rec.verdict(n)


def engine_length_note(rec: Optional[EngineRun], n: int) -> str:
    """One line for a report: what the record says about THIS length, and whether it was run."""
    if rec is None:
        return "no engine record applies"
    if rec.was_run(n):
        return "%+d was run on the engine and %s" % (n, "ran clean" if rec.verdict(n) else
                                                       "ran NOT clean")
    return ("%+d was NOT run on the engine; the record's rule (%s) says %s"
            % (n, rec.rule, "clean" if rec.verdict(n) else
               "NOT clean" if rec.in_span(n) else "NOT clean: it is outside the lengths run"))


def engine_record(blob: bytes, effect: int, image: str, state: int) -> Tuple[Optional[EngineRun], str]:
    """``(the record or None, what to tell the author)`` for one phase of THIS container."""
    machine = image.split(":")[-1]
    rec = ENGINE_RECORD.get((effect, machine, state))
    if rec is None:
        return None, ("no run of this phase on the game's effect engine is on record, so whether "
                      "it is a clean retime is unknown.")
    slot = int(machine[1:]) if machine[1:].isdigit() else -1
    payload = next((i.payload for i in T.id3_images(blob, "ef%03d" % effect)
                    if i.chunk_slot == slot), None)
    if payload is None or hashlib.sha256(payload).hexdigest() != rec.program_sha256:
        return None, ("a run of this phase is on record for the STOCK program, and this "
                      "container's program is not that program, so the record does not apply.")
    return rec, "%s Rule: %s. Run clean at %s; run NOT clean at %s." % (
        rec.said, rec.rule, _lengths(rec.clean), _lengths(rec.not_clean))


# ---------------------------------------------------------------- the build
@dataclass
class Check:
    ok: bool
    title: str
    detail: str
    #: a gate that did not run (it has nothing to hold at this spec) is reported, never counted
    skipped: bool = False


@dataclass
class Build:
    spec_path: str
    effect: int
    label: str
    n: int
    source: str
    sha_in: str
    guard: str
    target: Resolved
    derivation: "RD.Derivation" = field(repr=False)
    anchor: SeqAnchor = field(repr=False)
    shots: List[ShotEdit] = field(repr=False)
    domains: List[Domain] = field(repr=False)
    orig: bytes = field(repr=False)
    patched: bytes = field(repr=False)
    #: E2 + E3 with the program edit left out: the presentation moved, the creature's clock did not.
    #: Never staged.  It exists so the alignment gate can be shown to FAIL on it.
    unprogrammed: bytes = field(repr=False)
    text: Optional[TextEdit] = None
    player: Optional[PlayerAudit] = None
    dynamic: Tuple["W.CameraOp", ...] = ()
    unread: Tuple[str, ...] = ()
    ack_dynamic: bool = False
    ack_unread: bool = False
    #: what a run on the game's effect engine said about this phase (:data:`ENGINE_RECORD`), or None
    engine: Optional["EngineRun"] = None
    engine_said: str = ""
    checks: List[Check] = field(default_factory=list)

    @property
    def sha_out(self) -> str:
        return _sha(self.patched)

    @property
    def ok(self) -> bool:
        return all(c.ok for c in self.checks if not c.skipped)

    @property
    def changed_offsets(self) -> List[int]:
        return [i for i in range(len(self.orig)) if self.orig[i] != self.patched[i]]


def _e2_refusal(blob: bytes, cut: int, exc: Exception) -> str:
    """Why the sequence has no anchor at this cut, in terms of the stream itself."""
    waits = [o for o in seq_ops(blob) if o.code == OP_WAIT and o.arg1 == 0]
    ending = [w for w in waits if w.tick + w.arg2 == cut]
    if len(ending) == 1:
        return "E2, the SEQUENCE: %s" % exc
    if len(ending) > 1:
        return ("E2, the SEQUENCE: %d WAITs end on the cut (tick %d), so no single one carries "
                "everything after it." % (len(ending), cut))
    holding = [w for w in waits if w.tick < cut < w.tick + w.arg2]
    if holding:
        w = holding[0]
        return ("E2, the SEQUENCE, has no WAIT that ends on the cut (tick %d): the WAIT at %#x "
                "spans tick %d -> %d, and the stream does nothing at tick %d. Cutting there would "
                "mean splitting that record in two, which makes the stream one record longer. No "
                "retime that changes the stream's length has ever been cast, so this is refused."
                % (cut, w.at, w.tick, w.tick + w.arg2, cut))
    return ("E2, the SEQUENCE, has no WAIT that ends on or spans the cut (tick %d): the stream's "
            "own clock stops at tick %d." % (cut, max([w.tick + w.arg2 for w in waits] + [0])))


def _guard(exp: dict, key: str, got, what: str) -> None:
    if key in exp and exp[key] != got:
        raise RetimeError(
            "[retime.expect].%s is %r but the container derives %r (%s). The spec was written "
            "against different bytes or a different target; re-run `summon-retime scaffold` "
            "before trusting it." % (key, exp[key], got, what))


def build_retime(spec: dict, spec_path: str = "?", game=None, blob: Optional[bytes] = None,
                 game_root=None, supplied: Optional[str] = None) -> Build:
    """Read the container, derive all four clocks' edits for the named phase, splice, self-check.

    ``game_root`` is the install the two text sequences are read from.  ``blob`` replaces the
    install's container (``--from``); the text still comes from the install.
    """
    check_spec(spec, str(spec_path))
    r = spec["retime"]
    ef = int(r["effect"])
    n = int(r["ticks"])
    state = int(r["state"])
    label = str(r.get("label") or ("ef%03d" % ef))
    exp = r.get("expect", {})
    txt = r.get("text", {})
    if blob is None:
        blob, source = R.read_stock_effect(ef, game)
    else:
        source = R.CALLER_SUPPLIED
    sha_in = R.drift_guard(ef, blob, r.get("expect_sha256"), lane="retime", supplied=supplied)
    guard = ("the spec's expect_sha256" if r.get("expect_sha256") else
             "the registered stock sha256" if ef in R.EXPECTED_STOCK_SHA else "none -- UNGUARDED")
    src_name = "ef%03d" % ef

    tgt = resolve(blob, ef, str(r["machine"]), state)
    _guard(exp, "cut_tick", tgt.cut_tick, "the camera event locked to the boundary")
    _guard(exp, "beat", tgt.beat, "the tick the next phase starts on")
    _guard(exp, "lead", tgt.lead, "cut minus beat")

    # ---- E1: the program.  Its own two self-gates (canonical magic, N=0 identity) run inside.
    try:
        der = RD.derive(blob, ef, tgt.image, state, n)
    except RD.DeriveRefusal as exc:
        raise RetimeError("E1, the effect PROGRAM, cannot be retimed at %s state %d:\n%s"
                          % (tgt.image, state, exc))
    _guard(exp, "threshold", der.target.threshold, "the phase's clock threshold")
    if n and der.target.threshold + n < 1:
        raise RetimeError("the phase's threshold is %d; %+d ticks would leave it at %d"
                          % (der.target.threshold, n, der.target.threshold + n))
    prog_writes = [(off, bytes(nb), why) for off, _ln, nb, why in der.edits]

    # ---- E2: the sequence anchor
    try:
        anchor = find_seq_anchor(blob, tgt.cut_tick, n)
    except RetimeError as exc:
        raise RetimeError(_e2_refusal(blob, tgt.cut_tick, exc))
    _guard(exp, "wait_offset", anchor.arg_at, "the file offset of the anchor WAIT's tick byte")
    _guard(exp, "wait_time", anchor.old, "the anchor WAIT's stock tick count")

    # ---- E3: every shot that straddles the cut
    ex = W.extract_shots(blob, src_name)
    shots = shot_edits(ex, tgt.cut_tick, n)
    _guard(exp, "shots", "".join(s.letter for s in shots), "the shots whose frame words move")
    _guard(exp, "frame_words", sum(len(s.edits) for s in shots), "the frame words that move")

    # ---- what a retime cannot see, stated or refused
    ack_dyn = _bool(r, "acknowledge_dynamic_ops", "[retime]")
    dyn = tuple(o for o in R.dynamic_ops(ex) if o.seq_tick < tgt.cut_tick)
    if dyn and not ack_dyn:
        raise RetimeError(
            "ef%03d plays %d camera op(s) BEFORE the cut whose block is chosen at run time "
            "(at tick(s) %s). Such a block is not named in the container, so if it has a keyframe "
            "after the cut that keyframe cannot be moved and would fire %d tick(s) off the new "
            "schedule. Set `[retime] acknowledge_dynamic_ops = true` to state that this is "
            "accepted." % (ef, len(dyn), ", ".join(str(o.seq_tick) for o in dyn), abs(n)))
    ack_unread = _bool(r, "acknowledge_unread_programs", "[retime]")
    unread = tuple(unread_programs(blob, ef, tgt))
    if unread and not ack_unread:
        raise RetimeError(
            "ef%03d starts program(s) before the cut whose clocks this retime does not move:\n"
            "  - %s\nThey keep their own time while everything after tick %d moves by %+d. Set "
            "`[retime] acknowledge_unread_programs = true` to state that this is accepted."
            % (ef, "\n  - ".join(unread), tgt.cut_tick, n))

    # ---- what the game's own effect engine did with this phase, or that nobody has asked it
    engine, engine_said = engine_record(blob, ef, tgt.image, state)
    ack_engine = _bool(r, "acknowledge_engine_record", "[retime]")
    if not engine_clean(engine, n) and not ack_engine:
        raise RetimeError(
            "%s state %d at %+d ticks passes every check this build can make on the BYTES, and "
            "that is not enough to call it a clean retime.\n  THE ENGINE RECORD: %s\n  THIS "
            "LENGTH: %s.\nA byte-level check cannot see a motion the phase leaves running, or a "
            "cycle left out of step (Bahamut's c0 state 2 passes every one of them, and on the "
            "engine the creature leaves its path). Use a length the record calls clean, or set "
            "`[retime] acknowledge_engine_record = true` to state that you have read this and want "
            "the build anyway."
            % (tgt.image, state, n, engine_said, engine_length_note(engine, n)))

    d_prog = Domain("E1", "the effect program's own clock (%s state %d)" % (tgt.image, state),
                    prog_writes)
    d_seq = Domain("E2", "the sequence stream's delta clock", [anchor.write])
    d_cam = Domain("E3", "the frame words of shot(s) %s"
                   % (", ".join(s.letter for s in shots) or "(none)"),
                   [e.write for s in shots for e in s.edits])
    unprogrammed = apply_writes(blob, d_seq.writes + d_cam.writes)
    patched = apply_writes(blob, d_prog.writes + d_seq.writes + d_cam.writes)

    b = Build(spec_path=str(spec_path), effect=ef, label=label, n=n, source=source, sha_in=sha_in,
              guard=guard, target=tgt, derivation=der, anchor=anchor, shots=shots,
              domains=[d_prog, d_seq, d_cam], orig=blob, patched=patched,
              unprogrammed=unprogrammed, dynamic=dyn, unread=unread,
              ack_dynamic=ack_dyn, ack_unread=ack_unread, engine=engine,
              engine_said=engine_said)

    # ---- E4: the outer text clock, read from the install
    if game_root is None:
        raise RetimeError(
            "a retime needs the game install: the outer text clock (Sequence.seq) is read from "
            "it. Pass --game, or set the install in the kit's config.")
    delta = int(txt.get("delta", n))
    boundary = int(txt.get("boundary_outer_tick", tgt.beat))
    b.text = text_edit(game_root, ef, boundary, delta, txt)
    b.player = player_audit(game_root, ef, boundary,
                            _bool(txt, "acknowledge_uncoretimed", "[retime.text]"),
                            txt.get("expect_player_sha256"))
    b.checks = self_check(b)
    return b


# ---------------------------------------------------------------- the self-check
def _account(b: Build) -> Check:
    """Every differing byte belongs to exactly one clock, and every camera byte is a frame word."""
    owner: Dict[int, str] = {}
    for d in b.domains:
        for off, raw, _why in d.writes:
            for i in range(len(raw)):
                owner[off + i] = d.tag
    fmap: Dict[int, str] = {}
    for s in b.shots:
        for rel, name in block_field_map(s.shot).items():
            fmap[s.shot.lo + rel] = name
    changed = b.changed_offsets
    count = {"E1": 0, "E2": 0, "E3": 0}
    bad: List[str] = []
    for o in changed:
        tag = owner.get(o)
        if tag is None:
            bad.append("%#x is outside every declared edit" % o)
            continue
        count[tag] += 1
        if tag == "E3":
            name = fmap.get(o, "")
            if not name.endswith(("frame.lo", "frame.hi")):
                bad.append("%#x is %s, not a frame word" % (o, name or "outside every Code"))
            if _DURATION_RE.search(name):
                bad.append("%#x is a DURATION (%s)" % (o, name))
    return Check(not bad, "every changed byte is named, and none is a duration",
                 "%d byte(s) differ from the source: program %d, sequence %d, camera %d%s"
                 % (len(changed), count["E1"], count["E2"], count["E3"],
                    "" if not bad else " -- " + "; ".join(bad[:6])))


def _roundtrip(b: Build) -> Check:
    """The patched container re-parses strict and every camera block survives the codec."""
    try:
        c = EC.parse_header(b.patched, strict=True)
    except EC.ContainerError as exc:
        return Check(False, "the patched container re-parses", str(exc))
    ex = W.extract_shots(b.patched, "ef%03d" % b.effect)
    ok = sum(1 for s in ex.shots if s.roundtrip()[0])
    inv_bad: List[str] = []
    for s in b.shots:
        arc = W.id2_directory(b.patched, c, s.shot.slot)
        blk = bytes(b.patched[s.shot.lo:s.shot.hi])
        inv = R.block_invariants(b.patched, arc, s.shot.index, blk)
        inv["block_length_unchanged"] = len(blk) == s.shot.size
        inv_bad += ["shot %s %s" % (s.letter, k) for k, v in inv.items() if not v]
    good = (c.cursor_end == len(b.patched) and len(b.patched) == len(b.orig)
            and ok == len(ex.shots) and not inv_bad)
    return Check(good, "the patched container re-parses and every camera block round-trips",
                 "%d B (unchanged length: %s), parser ends at %#x, %d of %d camera blocks "
                 "byte-exact through the codec%s"
                 % (len(b.patched), len(b.patched) == len(b.orig), c.cursor_end, ok,
                    len(ex.shots), "" if not inv_bad else " -- FAILED: " + ", ".join(inv_bad)))


def _program_reread(b: Build) -> List[Check]:
    """Re-derive the phase from the PATCHED program: its threshold must be the stock one plus N."""
    out: List[Check] = []
    t = b.derivation.target
    try:
        t2 = RD.analyse_target(b.patched, b.effect, b.target.image, b.target.state)
        ok = t2.threshold == t.threshold + b.n and t2.guard_off == t.guard_off
        out.append(Check(ok, "the patched program's own threshold moved by N",
                         "re-read from the patched bytes: %d -> %d (state %d now lasts %d ticks)"
                         % (t.threshold, t2.threshold, b.target.state, t2.threshold + 1)))
    except RD.DeriveRefusal as exc:
        out.append(Check(False, "the patched program re-reads",
                         str(exc).splitlines()[0]))
    bad = [e for e in b.derivation.endpoints if not e.ok]
    out.append(Check(not bad, "every retuned ramp still lands on its stock terminal value",
                     "%d endpoint check(s) over %d retuned ramp(s), %d failed%s"
                     % (len(b.derivation.endpoints), len(t.retuned), len(bad),
                        "" if not bad else " -- " + "; ".join(str(e) for e in bad[:3]))))
    return out


def _alignment(b: Build) -> List[Check]:
    """THE TWO-CLOCKS GATE.  Both clocks are re-derived from the patched bytes -- beats out of the
    program image, cuts out of the camera blocks, the sequence clock re-walked -- and compared with a
    lock table taken ONCE from the source bytes and re-timed by IDENTITY (never re-paired: re-pairing
    a drifted table is how a broken lock looks healthy)."""
    source = "ef%03d" % b.effect
    n, cut = b.n, b.target.cut_tick
    rows = lock_table(b.orig, source, LOCK_WINDOW)
    if n == 0:
        return [Check(True, "the two clocks stay aligned",
                      "ticks = 0: nothing moves, so there is no alignment to hold", skipped=True)]
    idents = [r.ident for r in rows]
    try:
        a = relock(b.patched, source, idents)
        m = relock(b.unprogrammed, source, idents)
    except RetimeError as exc:
        return [Check(False, "the two clocks stay aligned", str(exc))]
    out: List[Check] = []
    bad = [r for r in rows if a[r.ident].lead != r.lead]
    out.append(Check(not bad, "every camera-versus-phase lead is kept",
                     "%d lock pair(s), %d drifted%s"
                     % (len(rows), len(bad), "" if not bad else " -- " + ", ".join(
                         "%s s%d %+d -> %+d" % (x.ident.machine, x.ident.state, x.lead,
                                                a[x.ident].lead) for x in bad[:6]))))
    moved = [r for r in rows if a[r.ident].cam != r.cam or a[r.ident].beat != r.beat]
    wrong = [r for r in moved if a[r.ident].cam - r.cam != n or a[r.ident].beat - r.beat != n]
    out.append(Check(bool(moved) and not wrong,
                     "the pairs after the cut moved by N on BOTH clocks",
                     "%d of %d pair(s) moved %+d on the camera clock and the phase clock (a table "
                     "that did not move would keep its leads trivially)%s"
                     % (len(moved) - len(wrong), len(rows), n,
                        "" if not wrong else " -- %d moved by something else" % len(wrong))))
    stay = [r for r in rows if r.cam < cut and (a[r.ident].cam != r.cam
                                                or a[r.ident].beat != r.beat)]
    out.append(Check(not stay, "nothing before the cut moved",
                     "%d pair(s) before tick %d, %d moved"
                     % (sum(1 for r in rows if r.cam < cut), cut, len(stay))))
    # the falsifier: with the program edit left out, the stretched machine's later pairs MUST drift
    mine = [r for r in rows if r.ident.machine == b.target.image and r.cam >= cut]
    drift = [r for r in mine if m[r.ident].lead - r.lead == n]
    out.append(Check(bool(mine) and len(drift) == len(mine),
                     "the gate can fail: without the program edit the same table drifts",
                     "%d pair(s) of %s at or after the cut; with E1 left out %d of them drift by "
                     "exactly %+d" % (len(mine), b.target.image, len(drift), n)))
    return out


def _bounds(b: Build) -> List[Check]:
    out: List[Check] = []
    got = b.patched[b.anchor.arg_at]
    out.append(Check(got == b.anchor.new and WAIT_MIN <= got <= WAIT_MAX,
                     "the anchor WAIT stays inside the stock envelope",
                     "%d -> %d ticks; stock WAITs span [%d, %d]"
                     % (b.anchor.old, got, WAIT_MIN, WAIT_MAX)))
    bad = []
    edits = [e for s in b.shots for e in s.edits]
    for e in edits:
        w = _u16(b.patched, e.site.file_off)
        if w != e.new_word or not FRAME_MIN <= frame_num(w) <= FRAME_MAX \
                or frame_flags(w) != frame_flags(e.site.word):
            bad.append("%#x" % e.site.file_off)
    out.append(Check(not bad, "every moved frame word is in 1..1023 with its flag bits kept",
                     "%d frame word(s) in %d shot(s)%s"
                     % (len(edits), len(b.shots), "" if not bad else " -- BAD at " + ", ".join(bad))))
    a, c = op_tick_map(b.orig), op_tick_map(b.patched)
    off = [at for at in a if c.get(at) != a[at] + (b.n if a[at] >= b.target.cut_tick else 0)]
    n_moved = sum(1 for at in a if a[at] >= b.target.cut_tick)
    out.append(Check(not off and set(a) == set(c),
                     "the sequence's ticks shifted exactly at the cut",
                     "%d of %d ops fire %+d later, %d stay, %d landed elsewhere"
                     % (n_moved, len(a), b.n, len(a) - n_moved, len(off))))
    if b.text is not None:
        t = b.text
        out.append(Check(t.new_total - t.stock_total == t.delta and (t.moved_beats > 0 or not t.delta),
                         "the outer text clock moved by exactly the delta",
                         "Wait #%d Time=%d -> %d; %d later Wait beat(s) shift %+d; the script's "
                         "end moves %d -> %d"
                         % (t.anchor.index, t.anchor.time, t.new_time, t.moved_beats, t.delta,
                            t.stock_total, t.new_total)))
    if b.player is not None:
        p = b.player
        out.append(Check(p.ok, "the caster's script has no timed beat after the boundary",
                         p.verdict + ("" if not p.needs_retime else
                                      "  (ACKNOWLEDGED: acknowledge_uncoretimed = true)")))
    return out


def self_check(b: Build) -> List[Check]:
    out = [_account(b), _roundtrip(b)]
    out += _program_reread(b)
    out += _alignment(b)
    out += _bounds(b)
    return out


# ---------------------------------------------------------------- staging
def stage(b: Build, mod_root=None, work_dir=None, game_root=None, allow_install: bool = False,
          refuse_modfilelist: bool = False, revert_prefix: str = DEPLOY_REVERT_PREFIX) -> dict:
    """Write the container override, the text override and the revert script.

    The rescore lane's :func:`ff9mapkit.summons.rescore.stage`, with one more file: ONE ledger owns
    both writes, so ONE revert script puts both back."""
    if not b.ok:
        raise RetimeError("refusing to stage: the self-check failed")
    if mod_root is None:
        mod_root = export.assert_local_only(default_mod_root(b.effect))
    mod_root = R._refuse_repo_path(mod_root)
    if not allow_install:
        mod_root = R._refuse_install_path(mod_root, game_root)
    if refuse_modfilelist:
        why = R.modfilelist_refusal(mod_root)
        if why:
            raise RetimeError(why)
    work_dir = Path(work_dir or Path(mod_root).parent)
    R._refuse_repo_path(work_dir)
    dest = Path(mod_root).joinpath(*MOD_SUBPATH.split("/"), "ef%03d" % b.effect)
    ledger = Ledger(Path(work_dir) / "backups", mod_root=mod_root)
    sha = ledger.write_bytes(dest, b.patched)
    listed = ledger.add_list_line(Path(mod_root) / "ModFileList.txt",
                                  "%s/ef%03d" % (MOD_SUBPATH.split("/", 1)[1].lower(), b.effect))
    out = {"dest": str(dest), "sha256": sha, "bytes": len(b.patched), "mod_root": str(mod_root)}
    if b.text is not None:
        tdest = Path(mod_root).joinpath(*b.text.dest_rel.split("/"))
        out["text_dest"] = str(tdest)
        out["text_sha256"] = ledger.write_bytes(tdest, b.text.data)
    revert = ledger.write_revert_script(Path(work_dir), "%d" % b.effect, prefix=revert_prefix)
    out["revert_script"] = str(revert)
    out["modfilelist_updated"] = listed
    out["modfilelist_present"] = (Path(mod_root) / "ModFileList.txt").exists()
    return out


def verify(b: Build, mod_root=None) -> dict:
    """Compare what is ON DISC against a fresh rebuild: the container AND the text override."""
    root = Path(mod_root or default_mod_root(b.effect))
    dest = root.joinpath(*MOD_SUBPATH.split("/"), "ef%03d" % b.effect)
    rows = [("container", dest, b.patched)]
    if b.text is not None:
        rows.append(("text sequence", root.joinpath(*b.text.dest_rel.split("/")), b.text.data))
    out = {"ok": True, "files": []}
    for what, path, want in rows:
        if not path.exists():
            out["ok"] = False
            out["files"].append((what, str(path), None, "nothing staged here"))
            continue
        got = path.read_bytes()
        same = got == want
        out["ok"] = out["ok"] and same
        out["files"].append((what, str(path), hashlib.sha256(got).hexdigest(),
                             "matches the rebuild" if same else
                             "DIVERGES from the rebuild -- a stale build, a hand edit, or another "
                             "tool wrote it"))
    return out


# ---------------------------------------------------------------- reporting
def _secs(ticks: int) -> str:
    return "%.1f s" % (ticks / float(TICKS_PER_SECOND))


def _wrap(text: str, width: int) -> List[str]:
    """Greedy word wrap, for comment lines and report lines."""
    out, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            out.append(line)
            line = word
        else:
            line = (line + " " + word) if line else word
    return out + ([line] if line else [])


def describe(b: Build, brief: bool = False) -> List[str]:
    """The plan report: the target, what each clock moves, and every gate."""
    t = b.derivation.target
    what, sha_label = R.source_labels(b.source)
    tgt = b.target
    L = ["ef%03d  %s  --  RETIME %s state %d by %+d ticks (%s)"
         % (b.effect, b.label, tgt.image, tgt.state, b.n, _secs(abs(b.n))),
         "  %-13s : %s" % (what, b.source),
         "  %-13s : %s   (drift guard: %s)" % (sha_label, b.sha_in, b.guard),
         "  output sha256 : %s   (%d bytes differ)" % (b.sha_out, len(b.changed_offsets)),
         "",
         "  THE PHASE     : state %d runs program ticks 0..%d (%d ticks, %s) and hands over to "
         "state %d" % (tgt.state, t.threshold, t.threshold + 1, _secs(t.threshold + 1),
                       tgt.next_state),
         "                  after the retime: %d ticks (%s)"
         % (t.threshold + 1 + b.n, _secs(t.threshold + 1 + b.n)),
         "  THE BOUNDARY  : tick %d on the sequence clock; the camera keyframe locked to it is at "
         "tick %d (lead %+d)" % (tgt.beat, tgt.cut_tick, tgt.lead),
         "  THE CUT       : tick %d. Everything at or after it moves %+d; everything before it "
         "stays." % (tgt.cut_tick, b.n),
         ""]
    L.append("  E1 PROGRAM    : %d site(s) in %s -- the threshold %d -> %d, %d ramp(s) retuned, "
             "%d kept" % (len(b.domains[0].writes), tgt.image, t.threshold, t.threshold + b.n,
                          len(t.retuned), len(t.reciprocals) - len(t.retuned)))
    if not brief:
        for _off, _raw, why in b.domains[0].writes:
            L.append("                    %s" % why)
    L.append("  E2 SEQUENCE   : the WAIT at %#x, %d -> %d ticks (it spans tick %d -> %d)"
             % (b.anchor.op_at, b.anchor.old, b.anchor.new, b.anchor.from_tick, b.anchor.to_tick))
    if b.shots:
        for s in b.shots:
            L.append("  E3 CAMERA     : shot %s (chunk %d sub-file %d, installed at tick %d): %d "
                     "frame word(s) from local frame %d move %+d"
                     % (s.letter, s.shot.slot, s.shot.index, s.shot.op.seq_tick, len(s.edits),
                        s.cut_local, b.n))
    else:
        L.append("  E3 CAMERA     : no shot installed before the cut has a keyframe after it; "
                 "every later shot rides the sequence shift")
    if b.text is not None:
        tx = b.text
        L.append("  E4 OUTER TEXT : Sequence.seq Wait #%d (line %d), Time=%d -> %d; the script's "
                 "end moves %d -> %d" % (tx.anchor.index, tx.anchor.line_no + 1, tx.anchor.time,
                                         tx.new_time, tx.stock_total, tx.new_total))
        L.append("                  read from %s" % tx.path)
    if b.dynamic:
        L.append("  ACKNOWLEDGED  : %d run-time-chosen camera op(s) before the cut are not retimed"
                 % len(b.dynamic))
    for u in b.unread:
        L.append("  ACKNOWLEDGED  : %s" % u)
    L.append("")
    head = "  ENGINE RECORD : "
    for ln in _wrap(b.engine_said, 96):
        L.append(head + ln)
        head = "                  "
    L.append("  THIS LENGTH   : %s" % engine_length_note(b.engine, b.n))
    if not engine_clean(b.engine, b.n):
        L.append("                  ACKNOWLEDGED (acknowledge_engine_record = true): built anyway.")
    L.append("")
    ran = [c for c in b.checks if not c.skipped]
    L.append("  SELF-CHECK    : %d of %d gate(s) pass%s"
             % (sum(1 for c in ran if c.ok), len(ran),
                "" if len(ran) == len(b.checks) else ", %d skipped" % (len(b.checks) - len(ran))))
    for c in b.checks:
        L.append("    [%s] %s" % ("--" if c.skipped else ("ok" if c.ok else "XX"), c.title))
        if not brief or not c.ok:
            L.append("         %s" % c.detail)
    L.append("")
    L.append("  NOT CHECKED BY THIS BUILD: the gates above read bytes. They do not replay the phase, "
             "so a motion it")
    L.append("  leaves running or a cycle left out of step is invisible to them. The ENGINE RECORD "
             "is the evidence")
    L.append("  for that, and it is a run of the native layer with no sound and no picture. What "
             "the %s"
             % ("longer phase" if b.n > 0 else "shorter phase" if b.n < 0 else "phase"))
    L.append("  LOOKS like is not checked anywhere. Cast it and look.")
    return L


# ---------------------------------------------------------------- the read-out and the scaffold
def _first_sentences(msg: str, limit: int = 240) -> str:
    """A refusal cut to one line for a table row, on a sentence boundary where there is one."""
    flat = " ".join(msg.split())
    if len(flat) <= limit:
        return flat
    cut = flat.rfind(". ", 0, limit)
    return flat[:cut + 1] if cut > 80 else flat[:limit].rstrip() + " ..."


#: the stretch ``clocks`` probes each boundary with.  Small on purpose: the question is whether the
#: builder can retime this boundary at all, not whether some particular length fits.
VERDICT_PROBE_N = 1


def retimable(blob: bytes, effect: int, machine: str, state: int,
              game_root) -> Tuple[bool, str, List[str]]:
    """``(yes, why not, acknowledgements it would need)`` for one phase, BY RUNNING THE BUILDER.

    A verdict read off the report's flags could disagree with what ``plan`` then does, so this asks
    the builder itself: a real build at :data:`VERDICT_PROBE_N` ticks with every acknowledgement
    granted, and every gate of the self-check."""
    if game_root is None:
        return False, "not probed: the install is needed for the outer text clock", []
    spec = {"retime": {"effect": effect, "machine": machine, "state": state,
                       "ticks": VERDICT_PROBE_N, "acknowledge_dynamic_ops": True,
                       "acknowledge_unread_programs": True, "acknowledge_engine_record": True,
                       "text": {"acknowledge_uncoretimed": True}}}
    try:
        b = build_retime(spec, "(clocks)", blob=blob, game_root=game_root)
    except (RetimeError, R.RescoreError, W.SummonCameraError, EC.ContainerError) as exc:
        return False, _first_sentences(str(exc)), []
    bad = [c for c in b.checks if not c.ok and not c.skipped]
    if bad:
        return False, "self-check: %s (%s)" % (bad[0].title, bad[0].detail[:140]), []
    if b.engine is None or b.engine.period == 0:
        # it BUILDS, and that is exactly the case the engine record exists for
        return False, ("every byte-level check passes, but the engine record shows no clean "
                       "length: %s" % b.engine_said), []
    acks = []
    if b.dynamic:
        acks.append("acknowledge_dynamic_ops (%d run-time-chosen camera op(s) before the cut)"
                    % len(b.dynamic))
    if b.unread:
        acks.append("acknowledge_unread_programs (%d program(s) before the cut keep their time)"
                    % len(b.unread))
    if b.player is not None and b.player.needs_retime:
        acks.append("acknowledge_uncoretimed (the caster's script has beats after the boundary)")
    return True, "", acks


def clocks_lines(blob: bytes, effect: int, game_root=None) -> List[str]:
    """``summon-retime clocks``: the two-clocks report, with a verdict per boundary."""
    source = "ef%03d" % effect
    recs = S.recover_container(blob, source)
    L: List[str] = []
    if not any(r.verdict == "clean" and r.machine is not None for r in recs):
        L.append("ef%03d -- NOTHING TO RETIME" % effect)
        if not recs:
            L.append("  this container carries no effect program at all")
        for r in recs:
            L.append("  %-12s %s%s" % (r.image, r.verdict, (": " + r.reason) if r.reason else ""))
        L.append("  A retime needs a program that is one clean switch over a state variable; "
                 "16 program images")
        L.append("  in the 372 stock effects are.")
        return L
    rep = effect_report(blob, effect, game_root, LOCK_WINDOW, True)
    L += report_lines(rep)
    L.append("")
    L.append("  VERDICT PER BOUNDARY (a retime lengthens or shortens the phase BEFORE the boundary)")
    yes = 0
    for bf in rep.boundaries:
        ok, why, acks = retimable(blob, effect, bf.machine.split(":")[-1], bf.state, game_root)
        yes += ok
        L.append("   %-12s state %-3d : %s"
                 % (bf.machine, bf.state,
                    ("RETIMABLE  ->  summon-retime scaffold --ef %d --machine %s --state %d"
                     % (effect, bf.machine.split(":")[-1], bf.state)) if ok
                    else "no  (%s)" % why))
        rec = ENGINE_RECORD.get((effect, bf.machine.split(":")[-1], bf.state))
        if ok and rec is not None:
            L.append("   %-12s             on the engine: %s (run clean at %s; NOT clean at %s)"
                     % ("", rec.rule, _lengths(rec.clean), _lengths(rec.not_clean)))
        for a in acks:
            L.append("   %-12s             needs %s" % ("", a))
    L.append("")
    L.append("  %d of %d boundar%s can be retimed. RETIMABLE means two things: the builder made a real "
             "%+d-tick build of" % (yes, len(rep.boundaries),
                                    "y" if len(rep.boundaries) == 1 else "ies", VERDICT_PROBE_N))
    L.append("  that phase with every gate passing, AND a run on the game's own effect engine is on "
             "record showing")
    L.append("  the retimed cinematic is the stock one, N frames later, from the phase's end on. "
             "Another length can")
    L.append("  still be refused; `plan` says so by name.")
    others = [r for r in recs if r.verdict != "clean" or r.machine is None]
    for r in others:
        L.append("  NOTE: %s was not recovered (%s%s) and has no row above."
                 % (r.image, r.verdict, (": " + r.reason) if r.reason else ""))
    return L


def scaffold_text(blob: bytes, effect: int, machine: str, state: int, game_root,
                  source: str = "") -> str:
    """A guarded retime spec at IDENTITY (``ticks = 0`` builds zero changed bytes).

    Every number under ``[retime.expect]`` is a GUARD read out of this container, not an
    instruction: the build derives each one again and refuses if it finds something else."""
    # A scaffold DERIVES its guards from the bytes it is handed and pins their hash.  It is not held
    # to the registered stock hash: `--from` a staged recolour is how a retime rides on one, and the
    # spec it writes then names that build.
    spec = {"retime": {"effect": effect, "machine": machine, "state": state, "ticks": 0,
                       "expect_sha256": hashlib.sha256(blob).hexdigest(),
                       "acknowledge_dynamic_ops": True, "acknowledge_unread_programs": True,
                       "acknowledge_engine_record": True,
                       "text": {"acknowledge_uncoretimed": True}}}
    b = build_retime(spec, "(scaffold)", blob=blob, game_root=game_root)
    t = b.derivation.target
    tgt = b.target
    thr = t.threshold
    lo = max(-(thr - max([g.imm for g in t.gates] + [0]) - 1), WAIT_MIN - b.anchor.old)
    hi = WAIT_MAX - b.anchor.old
    L = ["# A RETIME of stock ef%03d: %s state %d, the phase that runs %d ticks (%s) and hands"
         % (effect, tgt.image, state, thr + 1, _secs(thr + 1)),
         "# over to state %d at tick %d of the cinematic." % (tgt.next_state, tgt.beat),
         "#",
         "# Written by `ff9mapkit summon-retime scaffold`. It builds ZERO changed bytes as written:",
         "# `ticks = 0` is the identity. Change `ticks`, then run `summon-retime plan` on this file.",
         "#",
         "# 15 ticks are one second. A positive number lengthens the phase, a negative one shortens",
         "# it. The sequence's anchor WAIT allows %+d .. %+d here; the program may allow less, and"
         % (lo, hi),
         "# `plan` says so by name.",
         "",
         "[retime]",
         "effect  = %d" % effect,
         "label   = \"ef%03d-retime\"" % effect,
         "machine = \"%s\"" % tgt.image.split(":")[-1],
         "state   = %d" % state,
         "ticks   = 0",
         "# The drift guard: sha256 of the container this spec was derived against. A hash, not data.",
         "expect_sha256 = \"%s\"" % b.sha_in]
    if b.dynamic:
        L += ["# %d camera op(s) before the cut choose their block at run time. Such a block cannot be"
              % len(b.dynamic),
              "# retimed. `true` states that this is accepted; the scaffold does not decide it for you.",
              "acknowledge_dynamic_ops = false"]
    if b.unread:
        L += ["# Program(s) started before the cut whose clocks a retime does not move:"]
        L += ["#   %s" % u for u in b.unread]
        L += ["acknowledge_unread_programs = false"]
    L += ["# THE ENGINE RECORD for this phase (what the game's own effect engine did with it):"]
    L += ["#   %s" % ln for ln in _wrap(b.engine_said, 92)]
    if b.engine is None or b.engine.period == 0:
        L += ["# The checks `plan` runs are made on the bytes and cannot see this. `true` states that",
              "# you have read the record above and want the build anyway.",
              "acknowledge_engine_record = false"]
    elif b.engine.period > 1:
        L += ["# `ticks` must be a multiple of %d, or the build is refused. To build another length"
              % b.engine.period,
              "# anyway, add `acknowledge_engine_record = true` here."]
    L += ["",
          "# GUARDS. What the build must find in the container. Not instructions: each is derived",
          "# again at build time, and a mismatch refuses.",
          "[retime.expect]",
          "threshold     = %-6d # the phase ends when its clock reaches this" % thr,
          "beat          = %-6d # the tick the next phase starts on" % tgt.beat,
          "cut_tick      = %-6d # the camera keyframe locked to that boundary; later ticks move"
          % tgt.cut_tick,
          "lead          = %-6d # cut minus beat" % tgt.lead,
          "wait_offset   = %-6s # the sequence WAIT whose span ends on the cut (its tick byte)"
          % ("0x%X" % b.anchor.arg_at),
          "wait_time     = %-6d # ... and the ticks it holds now" % b.anchor.old,
          "shots         = \"%s\"%s # the shots whose own frame words move"
          % ("".join(s.letter for s in b.shots), " " * max(0, 4 - len(b.shots))),
          "frame_words   = %-6d # ... and how many of them" % sum(len(s.edits) for s in b.shots),
          "",
          "# THE OUTER TEXT CLOCK. The engine re-issues this effect's sounds, fades and damage cue",
          "# from the install's Sequence.seq, so one `Wait: Time=` line of it moves with the retime.",
          "[retime.text]",
          "expect_sha256     = \"%s\"" % b.text.stock_sha,
          "expect_wait_index = %-4d # the Wait line that covers the boundary (counted from 0)"
          % b.text.anchor.index,
          "expect_wait_time  = %-4d # ... and its Time now" % b.text.anchor.time]
    if b.player is not None:
        L.append("expect_player_sha256 = \"%s\"" % b.player.sha)
        if b.player.needs_retime:
            L += ["# The caster's own script (PlayerSequence.seq) has timed beats after the boundary.",
                  "# A retime does not move them. `true` states that the drift is intended.",
                  "acknowledge_uncoretimed = false"]
    return "\n".join(L) + "\n"
