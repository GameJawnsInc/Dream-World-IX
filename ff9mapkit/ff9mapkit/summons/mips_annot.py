"""Function segmentation over a walked program image -- the part of the study's annotator a retime needs.

:func:`walk` runs :class:`ff9mapkit.summons.mips.ImageWalker` and keeps the walker, and
:func:`segment_functions` cuts the reached code into functions and marks the program entries.  The
phase recovery in :mod:`ff9mapkit.summons.phases` starts from those entries.

THIS IS A CARRY, NOT A REWRITE.  Every definition below the imports is taken unchanged, by dependency
closure, from ``studies/custom-summons/tier-r/tier_r_annot.py``.  The study module is mostly something
else: it builds a dictionary of the plugin's 216 host calls from the plugin DLL.  None of that is
here.  The kit passes an EMPTY dictionary wherever the study passes that one, and that is a measured
choice, not a shortcut: over all 85 clock-guarded phases in the 372 stock effects the retime
derivation reads the same sites, the same guards and the same edits with the dictionary and without
it (``studies/custom-summons/tier-w/retime_kit_parity.py`` re-runs that comparison).  The dictionary
names what a phase DRAWS; a retime needs when it ENDS.
"""
from __future__ import annotations

import collections
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

from . import mips as T


CALL_NAMES = ("jal", "jalr", "bltzal", "bgezal")


def walk(img: T.Id3Image, hle_names: Optional[Dict[int, str]] = None
         ) -> Tuple[T.ImageWalker, T.WalkResult]:
    """R1's walk, keeping the walker so its block decomposition can be reused."""
    w = T.ImageWalker(img.payload, img.psx_base, img.header_rel, img.live_programs,
                      name=img.label, hle_names=hle_names)
    return w, w.run()


_WRITES_FIRST_OPERAND = frozenset((
    "lui", "addiu", "addi", "ori", "li", "andi", "xori", "move", "addu", "add", "or", "sll", "sra",
    "srl", "sllv", "srlv", "srav", "and", "xor", "nor", "sub", "subu", "slt", "sltu", "slti",
    "sltiu", "lw", "lb", "lh", "lbu", "lhu", "lwl", "lwr", "mfhi", "mflo", "mfc0", "mfc1", "mfc2",
    "mfc3", "cfc0", "cfc1", "cfc2", "cfc3",
))


def _written_reg(ins: T.Instr) -> Optional[int]:
    if ins.entry is None or ins.entry.name not in _WRITES_FIRST_OPERAND:
        return None
    if not ins.entry.ex or ins.entry.ex[0] not in (T.Ex.RD, T.Ex.RT):
        return None
    return ins.ops[0] or None


def _ops_of(c: T.CallSite) -> List[int]:
    if c.kind == "hle":
        return [c.hle_op]
    if c.kind == "hle_multi" and "table[" in c.detail:
        return [int(t) for t in c.detail.split("table[")[1].rstrip("]").split(",")]
    return []


_LOAD_NAMES = frozenset(("lw", "lb", "lh", "lbu", "lhu", "lwl", "lwr", "lwc0", "lwc1", "lwc2",
                         "lwc3"))


_STORE_NAMES = frozenset(("sw", "sb", "sh", "swl", "swr", "swc0", "swc1", "swc2", "swc3"))


# ===========================================================================  (C) function roles
#: Which HLE ops make a function a member of each behavioural class.  Membership is a FACT (the
#: function literally contains that call); the class LABEL is the inference, and is named as one.
def role_tag_map(ops: Dict[int, dict]) -> Dict[str, Set[int]]:
    """{tag: ops}.  Global-derived tags use only DIRECT touches.

    Going two call levels deep instead makes every ``Hi_Register*`` op a "primitive emitter",
    because registration shares the geometry parser with the draw path -- a tag that broad labels
    everything and therefore distinguishes nothing.
    """
    tags: Dict[str, Set[int]] = collections.defaultdict(set)
    for op, row in ops.items():
        name = (row.get("name") or "").lower()
        direct = set(row.get("touches") or [])
        if "bonematrix" in name or "bonepos" in name:
            tags["bone"].add(op)
        if "draw" in name:
            tags["draw"].add(op)
        if "motion" in name or "motframe" in name:
            tags["motion"].add(op)
        if "register" in name or "subfile" in name or "arena" in name:
            tags["load"].add(op)
        if name.startswith(("rsin", "rcos")):
            tags["trig"].add(op)
        if "texanim" in name:
            tags["texanim"].add(op)
        if direct & {"gteH", "gteOFX", "gteOFY"}:
            tags["projection"].add(op)
        if direct & {"curCam", "viewMatrix", "cam13Floats", "cameraKeyframeFlag"}:
            tags["camera-struct"].add(op)
        if direct & {"otzArray", "screenXYArray"}:
            tags["primitive"].add(op)
        if direct & {"gteRotationMatrix", "gteTranslation", "gteVertexBank"}:
            tags["gte-globals"].add(op)
        if direct & {"summonModels"}:
            tags["summon-slot"].add(op)
        if direct & {"seqPtr", "channelFlags", "curChunkSlot"}:
            tags["sequence"].add(op)
    return dict(tags)


GTE_INSTRS = frozenset(("cop2", "mfc2", "mtc2", "cfc2", "ctc2", "lwc2", "swc2"))


@dataclass
class Function:
    start: int
    label: str
    offsets: Tuple[int, ...] = ()
    entry: bool = False
    calls: Tuple[int, ...] = ()          # in-image callees
    hle_ops: Tuple[int, ...] = ()
    tags: Tuple[str, ...] = ()
    gte: int = 0
    leaf: bool = False
    switches: int = 0        # compiled `switch` dispatches this function owns
    cases: int = 0           # ... and how many case targets they reach
    hle_calls: int = 0

    @property
    def size(self) -> int:
        return 4 * len(self.offsets)

    @property
    def role(self) -> str:
        if self.entry:
            return "program-entry"
        if self.leaf and not self.hle_ops:
            return "leaf-helper"
        if self.leaf:
            return "leaf-hle-wrapper"
        return "internal"


@dataclass
class Segmentation:
    functions: List[Function]
    owners: Dict[int, Tuple[int, ...]]
    orphans: Tuple[int, ...]
    shared: Tuple[int, ...]
    midbody_targets: Tuple[Tuple[int, int], ...]   # (callSite target, the function it lands inside)

    @property
    def clean(self) -> bool:
        return not self.orphans and not self.shared


def segment_functions(img: T.Id3Image, w: T.ImageWalker, r: T.WalkResult,
                      ops: Optional[Dict[int, dict]] = None) -> Segmentation:
    """Split the reachable code into functions and label each by what it demonstrably does.

    Starts = the program entries plus every in-image call target.  From each start we flood along
    intra-procedural edges only (fall-through, both branch arms, ``j``, and the ``switch`` targets
    of a jump table dispatched inside this function), stopping at any OTHER start.  An instruction
    reached from two starts, or from none, is reported rather than silently assigned -- that is the
    H5 consistency check, and a shared instruction is a real finding about the code (a tail-call
    landing pad, or a call into the middle of another function).
    """
    tagmap = role_tag_map(ops) if ops else {}
    calls_by_site = {c.off: c for c in r.calls}
    starts: Set[int] = set(o for o in r.entries if o in r.instrs)
    for c in r.calls:
        if c.kind == "in_image" and c.target in r.instrs:
            starts.add(c.target)
    jt_by_site = {jt.site: jt for jt in r.jump_tables}
    owners: Dict[int, Set[int]] = collections.defaultdict(set)
    reach: Dict[int, List[int]] = {}
    for s in sorted(starts):
        seen: Set[int] = set()
        stack = [s]
        while stack:
            off = stack.pop()
            if off in seen or off not in r.instrs:
                continue
            if off != s and off in starts:
                continue
            seen.add(off)
            ins = r.instrs[off]
            if ins.entry is None:
                continue
            if not ins.entry.is_transfer:
                stack.append(off + 4)
                continue
            if off + 4 in r.instrs:                       # the delay slot belongs to this function
                seen.add(off + 4)
            name = ins.entry.name
            if name == "jr":
                jt = jt_by_site.get(off)
                if jt:
                    stack.extend(jt.targets)
                continue
            if name in ("jal", "bltzal", "bgezal"):
                stack.append(off + 8)
                continue
            if name == "jalr":
                stack.append(off + 8)
                continue
            if name in ("j", "b"):
                stack.append(ins.ops[0])
                continue
            tgt = ins.op(T.Ex.BTARGET)
            if tgt is not None:
                stack.append(tgt)
            stack.append(off + 8)
        reach[s] = sorted(seen)
        for o in seen:
            owners[o].add(s)
    functions: List[Function] = []
    for s in sorted(starts):
        offs = tuple(reach[s])
        cs = tuple(sorted({calls_by_site[o].target for o in offs
                           if o in calls_by_site and calls_by_site[o].kind == "in_image"
                           and calls_by_site[o].target is not None}))
        hle = tuple(sorted({op for o in offs if o in calls_by_site
                            for op in _ops_of(calls_by_site[o])}))
        gte = sum(1 for o in offs
                  if r.instrs[o].entry is not None and r.instrs[o].entry.name in GTE_INSTRS)
        tags = sorted({t for t, members in tagmap.items() if members & set(hle)})
        if gte:
            tags.append("gte-code")
        mine = [jt for jt in r.jump_tables if jt.site in set(offs)]
        nhle = sum(1 for o in offs if o in calls_by_site
                   and calls_by_site[o].kind in ("hle", "hle_multi"))
        if len(offs) > 1 and mine:
            tags.append("state-machine")
        functions.append(Function(start=s, label=r.labels.get(s, "fn_%04x" % s), offsets=offs,
                                  entry=s in r.entries, calls=cs, hle_ops=hle,
                                  tags=tuple(tags), gte=gte, leaf=not cs,
                                  switches=len(mine), cases=sum(len(jt.targets) for jt in mine),
                                  hle_calls=nhle))
    orphans = tuple(sorted(o for o in r.instrs if o not in owners))
    shared = tuple(sorted(o for o, ow in owners.items() if len(ow) > 1))
    mid = tuple(sorted((t, s) for t in starts for s in starts
                       if s != t and t in owners and s in owners[t]))
    return Segmentation(functions=functions,
                        owners={o: tuple(sorted(v)) for o, v in owners.items()},
                        orphans=orphans, shared=shared, midbody_targets=mid)
