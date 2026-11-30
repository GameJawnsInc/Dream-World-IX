"""Recover a summon program's PHASES: the state machine that says when each part of the cinematic ends.

A stock summon's effect program is, in most effects, one ``switch`` over a state variable.  Each case
is a phase; a phase ends when its clock reaches a compiled-in threshold and the case stores the next
state.  :func:`recover` finds that switch in a walked image and returns the phases in order, each with
its start tick, its length, and the offset of the instruction that decides it
(:attr:`Transition.guard_off`).  That offset is what a retime moves.

``verdict`` is the honest part.  ``clean`` means the spine was recovered end to end.  ``trivial``
means the program has no switch (a linear program has no phase to retime).  ``defeated`` means the
dispatch could not be read, and the reason is carried.  Only a ``clean`` machine is ever retimed.

THIS IS A CARRY, NOT A REWRITE.  Every definition below the imports is taken unchanged, by dependency
closure, from ``studies/custom-summons/tier-r/summon_inspect.py``.  What stayed behind is the study's
capture validation, its corpus census and its report writer.  The study validated this recovery
against in-game captures (15 of 15 boundaries on ef227); ``retime_kit_parity.py`` in the tier-w study
holds this copy to the study's over every stock effect.

The host-call dictionary argument (``ops``) is optional and the kit never supplies one: it only names
the calls a phase makes.  See :mod:`ff9mapkit.summons.mips_annot`.
"""
from __future__ import annotations

import collections
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from . import mips as T
from . import mips_annot as A


#: A clock reset writes one of these.  ``-1`` is the interesting one: it only makes sense if the
#: host increments the cell BEFORE the next read, which is what pins the frame model (see §B).
CLOCK_RESET_VALUES = frozenset((0xFFFFFFFF, 0))


#: How far back from a state-variable store to look for the compare that guards it.
GUARD_WINDOW = 8


#: Ops whose presence in a case body is choreographically load-bearing, and what they mean for the
#: phase label.  The MEMBERSHIP is a fact (the call is in the body); the LABEL is the inference.
ROLE_OPS = {
    25: "draws the creature",
    26: "starts a motion clip",
    100: "scrubs the motion clip to a fixed frame",
    65: "recolours the creature",
    24: "draws effect models",
    155: "recolours effect models",
    149: "reads creature bone positions",
    164: "reads creature bone matrices",
    146: "projects vertices",
}


# ===========================================================================  the symbolic tracker
@dataclass(frozen=True)
class Sym:
    """A tiny symbolic value: enough to name an argument, a dereference and a stack slot.

    ``kind``  ``const`` (``v`` = the value) | ``arg`` (``v`` = the argument index) |
              ``deref`` (``base`` + ``v`` = the byte offset) | ``sp`` (``v`` = delta from entry
              ``$sp``) | ``unk``.
    """
    kind: str
    v: int = 0
    base: Optional["Sym"] = None

    def __str__(self) -> str:
        if self.kind == "const":
            return "%d" % T._s32(self.v)
        if self.kind == "arg":
            return "arg%d" % self.v
        if self.kind == "sp":
            return "sp%+d" % self.v
        if self.kind == "deref":
            return "*(%s%+#x)" % (self.base, self.v) if self.v else "*(%s)" % self.base
        return "?"


UNK = Sym("unk")


_ARG_REGS = (4, 5, 6, 7)         # $a0..$a3


_SP = 29


def _sym_const(v: int) -> Sym:
    return Sym("const", v & 0xFFFFFFFF)


def _incoming_arg(key: int) -> Sym:
    """A load from at-or-above the entry ``$sp`` reads the caller's argument area (MIPS o32).

    ``$a0..$a3`` have reserved shadow slots at ``+0..+12``; arguments 4 and up are passed on the
    stack from ``+16``.  A callee that spills ``$a3`` into its own shadow slot and reloads it later
    is the idiom this exists to follow -- it is how the clock pointer stays nameable across a call.
    """
    if key < 0:
        return UNK
    return Sym("arg", key // 4) if key < 16 else Sym("arg", 4 + (key - 16) // 4)


@dataclass
class Trace:
    """The symbolic register/stack state before every instruction of one function."""
    at: Dict[int, Dict[int, Sym]] = field(default_factory=dict)
    stack_at: Dict[int, Dict[int, Sym]] = field(default_factory=dict)

    def reg(self, off: int, r: int) -> Sym:
        return self.at.get(off, {}).get(r, UNK)


def _step(ins: T.Instr, regs: Dict[int, Sym], stack: Dict[int, Sym]) -> None:
    n = ins.entry.name
    o = ins.ops

    def put(reg: int, val: Sym) -> None:
        if reg:
            regs[reg] = val

    def get(reg: int) -> Sym:
        return _sym_const(0) if reg == 0 else regs.get(reg, UNK)

    if n == "lui":
        put(o[0], _sym_const(o[1] << 16))
    elif n == "li":
        put(o[0], _sym_const(o[1]))
    elif n in ("addiu", "addi"):
        a = get(o[1])
        if a.kind == "const":
            put(o[0], _sym_const(a.v + o[2]))
        elif a.kind == "sp":
            put(o[0], Sym("sp", a.v + o[2]))
        else:
            put(o[0], UNK)
    elif n in ("ori", "andi", "xori"):
        a = get(o[1])
        if a.kind == "const":
            put(o[0], _sym_const(a.v | o[2] if n == "ori" else
                                 a.v & o[2] if n == "andi" else a.v ^ o[2]))
        else:
            put(o[0], UNK)
    elif n == "move":
        put(o[0], get(o[1]))
    elif n in ("addu", "add"):
        a, b = get(o[1]), get(o[2])
        if a.kind == "const" and b.kind == "const":
            put(o[0], _sym_const(a.v + b.v))
        elif a.kind == "const" and a.v == 0:
            put(o[0], b)
        elif b.kind == "const" and b.v == 0:
            put(o[0], a)
        else:
            put(o[0], UNK)
    elif n in A._LOAD_NAMES:
        base = get(ins.base_reg)
        if base.kind == "sp":
            put(o[0], stack.get(base.v + o[1]) or _incoming_arg(base.v + o[1]))
        elif base.kind in ("arg", "deref"):
            put(o[0], Sym("deref", o[1], base))
        else:
            put(o[0], UNK)
    elif n in A._STORE_NAMES:
        base = get(ins.base_reg)
        if base.kind == "sp":
            stack[base.v + o[1]] = get(o[0])
    else:
        dst = A._written_reg(ins)
        if dst is not None:
            put(dst, UNK)
    regs[0] = _sym_const(0)


def _meet_sym(a: Optional[Dict[int, Sym]], b: Dict[int, Sym]) -> Dict[int, Sym]:
    if a is None:
        return dict(b)
    return {k: v for k, v in a.items() if b.get(k) == v}


TRACE_ROUND_CAP = 80


def trace_function(w: T.ImageWalker, r: T.WalkResult, body: Sequence[int]) -> Trace:
    """Fixpoint symbolic trace over the blocks of ONE function.

    Arguments arrive in ``$a0..$a3`` and ``$sp`` is the entry frame pointer; everything else starts
    unknown.  The merge is an intersection on identical values, so a register keeps a meaning only
    when every path into a block agrees -- under-naming, never inventing.  A call clobbers the
    caller-saved registers, exactly as the interpreter's ABI does.

    **The switch edge is modelled here and nowhere else.**  ``ImageWalker.blocks`` stops at ``jr``,
    so a compiled ``switch``'s case bodies have no dataflow predecessor at all -- every case would
    start from a blank state and the state pointer (a callee-saved register set once in the
    prologue) would be lost exactly where the state machine needs it.  The recovered jump tables
    supply those edges.
    """
    own = set(body)
    raw = w.blocks(r)
    blocks = {b: (bd, list(sc)) for b, (bd, sc) in raw.items()
              if b in own and all(o in own for o in bd)}
    jt_by_site = {jt.site: jt for jt in r.jump_tables}
    for b, (bd, succs) in blocks.items():
        for o in bd:
            jt = jt_by_site.get(o)
            if jt:
                succs.extend(t for t in jt.targets if t in blocks and t not in succs)
    preds: Dict[int, Set[int]] = {b: set() for b in blocks}
    for b, (_bd, succs) in blocks.items():
        for s in succs:
            if s in preds:
                preds[s].add(b)
    entry = min(blocks) if blocks else None
    start = {reg: Sym("arg", i) for i, reg in enumerate(_ARG_REGS)}
    start[_SP] = Sym("sp", 0)
    start[0] = _sym_const(0)
    state: Dict[int, Optional[Tuple[Dict[int, Sym], Dict[int, Sym]]]] = {b: None for b in blocks}
    work: List[int] = []
    for b in blocks:
        if not preds[b] or b == entry:
            state[b] = (dict(start), {})
            work.append(b)
    rounds, cap = 0, TRACE_ROUND_CAP * max(1, len(blocks))
    while rounds < cap:
        while work and rounds < cap:
            rounds += 1
            b = work.pop()
            regs, stack = state[b]
            regs, stack = dict(regs), dict(stack)
            call = False
            for off in blocks[b][0]:
                ins = r.instrs.get(off)
                if ins is None or ins.entry is None:
                    continue
                if ins.entry.name in A.CALL_NAMES:
                    call = True
                    continue
                if ins.entry.is_transfer:
                    continue
                _step(ins, regs, stack)
            if call:
                for reg in T.CALLER_SAVED:
                    regs.pop(reg, None)
            for s in blocks[b][1]:
                if s not in state:
                    continue
                if state[s] is None:
                    state[s] = (dict(regs), dict(stack))
                    work.append(s)
                else:
                    m = (_meet_sym(state[s][0], regs), _meet_sym(state[s][1], stack))
                    if m != state[s]:
                        state[s] = m
                        work.append(s)
        left = [b for b in blocks if state[b] is None]
        if not left:
            break
        state[min(left)] = (dict(start), {})
        work.append(min(left))
    tr = Trace()
    for b in sorted(blocks):
        regs, stack = state[b] if state[b] else (dict(start), {})
        regs, stack = dict(regs), dict(stack)
        for off in blocks[b][0]:
            tr.at[off] = dict(regs)
            tr.stack_at[off] = dict(stack)
            ins = r.instrs.get(off)
            if ins is None or ins.entry is None:
                continue
            if ins.entry.name in A.CALL_NAMES:
                for reg in T.CALLER_SAVED:
                    regs.pop(reg, None)
                continue
            if ins.entry.is_transfer:
                continue
            _step(ins, regs, stack)
    return tr


# ===========================================================================  (A) the recovery
@dataclass
class ModeArm:
    mode: Optional[int]          # the ``$a0`` value that reaches this arm (None = the fall-through)
    target: int
    role: str = "?"              # "describe" | "init" | "tick" | "?"
    detail: str = ""


@dataclass
class Transition:
    off: int                     # the store that writes the state variable
    to_state: Optional[int]
    guard_off: Optional[int]     # the ``slti`` that decides it
    threshold: Optional[int]     # ``clock < N`` stays; ``clock >= N`` transitions
    guard_reg_is_clock: bool
    stay_target: Optional[int]   # where the "not yet" branch goes -- this is how the TAIL is found
    clock_reset: bool = False

    @property
    def ticks(self) -> Optional[int]:
        """How many ticks the owning case occupies: clock runs 0..N inclusive -> N+1."""
        return None if self.threshold is None else self.threshold + 1


@dataclass
class HleCall:
    off: int
    op: int
    name: Optional[str]
    confidence: Optional[str]
    args: Tuple[Optional[int], ...]


@dataclass
class Gate:
    """A clock condition that DOMINATES a call site inside a case -- a sub-phase boundary."""
    threshold: int
    sense: str                   # ">=" (the call needs clock >= N) | "<"
    guard_off: int

    def __str__(self) -> str:
        return "clock %s %d" % (self.sense, self.threshold)


@dataclass
class Case:
    slots: Tuple[int, ...]       # the jump-table indices that reach it == the STATE values
    target: int
    label: str
    body: Tuple[int, ...]        # exclusive instructions
    hle: Tuple[HleCall, ...]
    transitions: Tuple[Transition, ...]
    reachable_states: Tuple[int, ...] = ()
    is_tail: bool = False
    gates: Dict[int, Tuple[Gate, ...]] = field(default_factory=dict)   # {callOff: gates}

    @property
    def terminal(self) -> bool:
        return not self.transitions

    def first_gate(self, op: int) -> Optional[Gate]:
        """The earliest tick a call to ``op`` can run in this case, as a gate.

        Every ``clock >=`` gate dominating a site must hold, so a site's own earliest tick is the
        MAXIMUM of its thresholds; across sites the earliest is the MINIMUM of those.
        """
        best: Optional[Gate] = None
        for h in self.hle:
            if h.op != op:
                continue
            ge = [g for g in self.gates.get(h.off, ()) if g.sense == ">="]
            site = max(ge, key=lambda g: g.threshold) if ge else Gate(0, ">=", h.off)
            if best is None or site.threshold < best.threshold:
                best = site
        return best

    def emits_after(self, off: int, opset: Sequence[int]) -> List[HleCall]:
        """Calls to ``opset`` that run AFTER ``off`` -- i.e. in a transition's own tail."""
        return [h for h in self.hle if h.off > off and h.op in opset]

    def ops(self) -> collections.Counter:
        return collections.Counter(c.op for c in self.hle)

    def roles(self) -> List[str]:
        seen = self.ops()
        return [ROLE_OPS[o] for o in sorted(ROLE_OPS) if o in seen]


@dataclass
class Phase:
    state: int
    case: Case
    start_tick: int
    ticks: Optional[int]
    next_state: Optional[int]

    @property
    def end_tick(self) -> Optional[int]:
        return None if self.ticks is None else self.start_tick + self.ticks - 1


@dataclass
class StateMachine:
    image: str
    entry: int
    dispatch_off: int
    table_off: int
    bound: Optional[int]
    state_base: Sym
    state_offset: int
    state_bias: int
    state_block_bytes: Optional[int]
    init_state: Optional[int]
    clock: Optional[Sym]
    clock_reset_sites: Tuple[int, ...]
    arms: Tuple[ModeArm, ...]
    cases: Tuple[Case, ...]
    tail: Optional[Case]
    phases: Tuple[Phase, ...]
    dead_states: Tuple[int, ...]
    bad_targets: Tuple[int, ...]
    notes: Tuple[str, ...] = ()
    #: the walk this machine came out of -- kept only so the report can quote a line verbatim
    walk: Optional[T.WalkResult] = field(default=None, repr=False)

    @property
    def n_slots(self) -> int:
        return sum(len(c.slots) for c in self.cases)

    @property
    def total_ticks(self) -> Optional[int]:
        last = self.phases[-1] if self.phases else None
        return None if last is None else last.start_tick

    def case_of_state(self, state: int) -> Optional[Case]:
        for c in self.cases:
            if state in c.slots:
                return c
        return None


@dataclass
class Recovery:
    image: str
    verdict: str
    reason: str = ""
    machine: Optional[StateMachine] = None


def _runs(slots: Sequence[int]) -> List[List[int]]:
    """Split a sorted slot list into runs of consecutive indices."""
    out: List[List[int]] = []
    for s in sorted(slots):
        if out and s == out[-1][-1] + 1:
            out[-1].append(s)
        else:
            out.append([s])
    return out


def _flood(r: T.WalkResult, start: int, stops: Set[int],
           jt_by_site: Dict[int, T.JumpTable]) -> Set[int]:
    """Intra-procedural flood from ``start``, halting at any offset in ``stops``."""
    seen: Set[int] = set()
    stack = [start]
    while stack:
        off = stack.pop()
        if off in seen or off not in r.instrs:
            continue
        if off != start and off in stops:
            continue
        seen.add(off)
        ins = r.instrs[off]
        if ins.entry is None:
            continue
        if not ins.entry.is_transfer:
            stack.append(off + 4)
            continue
        if off + 4 in r.instrs:
            seen.add(off + 4)
        n = ins.entry.name
        if n == "jr":
            jt = jt_by_site.get(off)
            if jt:
                stack.extend(jt.targets)
            continue
        if n in ("jal", "jalr", "bltzal", "bgezal"):
            stack.append(off + 8)
            continue
        if n in ("j", "b"):
            stack.append(ins.ops[0])
            continue
        tgt = ins.op(T.Ex.BTARGET)
        if tgt is not None:
            stack.append(tgt)
        stack.append(off + 8)
    return seen


def _sub_cfg(r: T.WalkResult, w: T.ImageWalker, body: Set[int],
             jt_by_site: Dict[int, T.JumpTable]) -> Tuple[Dict[int, List[int]], Dict[int, int]]:
    """({blockStart: successors}, {instrOff: blockStart}) restricted to one case body."""
    blocks = {b: bd for b, (bd, _sc) in w.blocks(r).items() if b in body}
    where: Dict[int, int] = {}
    for b, bd in blocks.items():
        for o in bd:
            if o in body:
                where[o] = b
    succ: Dict[int, List[int]] = {}
    for b, bd in blocks.items():
        xfer = None
        for o in bd:
            ins = r.instrs.get(o)
            if ins is not None and ins.entry is not None and ins.entry.is_transfer:
                xfer = ins
                break
        outs: List[int] = []
        if xfer is None:
            nxt = bd[-1] + 4
            if nxt in blocks:
                outs.append(nxt)
        else:
            n = xfer.entry.name
            if n == "jr":
                jt = jt_by_site.get(xfer.off)
                outs.extend(t for t in (jt.targets if jt else ()) if t in blocks)
            elif n in ("j", "b"):
                outs.append(xfer.ops[0])
            elif n in ("jal", "jalr", "bltzal", "bgezal"):
                outs.append(xfer.off + 8)
            else:
                t = xfer.op(T.Ex.BTARGET)
                if t is not None:
                    outs.append(t)
                outs.append(xfer.off + 8)
        succ[b] = [o for o in outs if o in blocks]
    return succ, where


def _dominators(succ: Dict[int, List[int]], entry: int) -> Dict[int, Set[int]]:
    """Classic iterative dominator sets over a small block graph."""
    nodes = set(succ)
    dom = {n: set(nodes) for n in nodes}
    dom[entry] = {entry}
    preds: Dict[int, Set[int]] = {n: set() for n in nodes}
    for b, ss in succ.items():
        for s in ss:
            preds[s].add(b)
    changed = True
    rounds = 0
    while changed and rounds < 200:
        changed = False
        rounds += 1
        for n in sorted(nodes):
            if n == entry:
                continue
            ps = [dom[p] for p in preds[n] if p in dom]
            new = ({n} | set.intersection(*ps)) if ps else {n}
            if new != dom[n]:
                dom[n] = new
                changed = True
    return dom


def _reaches(succ: Dict[int, List[int]], start: int, target: int, avoid: int) -> bool:
    seen, stack = set(), [start]
    while stack:
        n = stack.pop()
        if n in seen or n == avoid:
            continue
        seen.add(n)
        if n == target:
            return True
        stack.extend(succ.get(n, ()))
    return False


def _gates_for(r: T.WalkResult, w: T.ImageWalker, body: Set[int], entry: int,
               sites: Sequence[int], tr: Trace, clock: Optional[Sym],
               jt_by_site: Dict[int, T.JumpTable]) -> Dict[int, Tuple[Gate, ...]]:
    """For each call site, the clock conditions that DOMINATE it inside its case.

    A guard block dominating the site decides the site only if exactly one of its two successors can
    still reach the site; that is what turns "there is a compare in this case" into "this call needs
    ``clock >= 24``".  Anything ambiguous is dropped rather than guessed.
    """
    if clock is None or not sites:
        return {}
    succ, where = _sub_cfg(r, w, body, jt_by_site)
    if entry not in succ:
        return {}
    dom = _dominators(succ, entry)
    out: Dict[int, Tuple[Gate, ...]] = {}
    for site in sites:
        blk = where.get(site)
        if blk is None or blk not in dom:
            continue
        gates: List[Gate] = []
        for d in sorted(dom[blk] - {blk}):
            bd = [o for o in sorted(where) if where[o] == d]
            cmp_ins = brn = None
            for o in bd:
                ins = r.instrs.get(o)
                if ins is None or ins.entry is None:
                    continue
                if ins.entry.name in ("slti", "sltiu") and tr.reg(o, ins.ops[1]) == clock:
                    cmp_ins = ins
                elif ins.entry.is_transfer and ins.entry.name in ("beq", "bne") and cmp_ins is not None \
                        and ins.ops[0] == cmp_ins.ops[0]:
                    brn = ins
            if cmp_ins is None or brn is None:
                continue
            taken = brn.op(T.Ex.BTARGET)
            fall = brn.off + 8
            if taken not in succ or fall not in succ:
                continue
            via_taken = _reaches(succ, taken, blk, fall)
            via_fall = _reaches(succ, fall, blk, taken)
            if via_taken == via_fall:
                continue
            # `slti $x,$clock,N` sets $x=1 when clock < N.  `bne $x,$zero` takes that arm.
            lt_arm = taken if brn.entry.name == "bne" else fall
            needs_lt = (lt_arm == taken) == via_taken
            gates.append(Gate(cmp_ins.ops[2], "<" if needs_lt else ">=", cmp_ins.off))
        if gates:
            out[site] = tuple(gates)
    return out


def _dispatch_index(r: T.WalkResult, site: int) -> Tuple[Optional[int], Optional[int], Optional[int]]:
    """``(indexReg, sltiuBound, lwOffset)`` for the ``switch`` dispatched by the ``jr`` at ``site``."""
    idx_reg = bound = None
    for k in range(1, 25):
        ins = r.instrs.get(site - 4 * k)
        if ins is None or ins.entry is None:
            break
        if ins.entry.name == "sltiu":
            idx_reg, bound = ins.ops[1], ins.ops[2]
            break
    return idx_reg, bound, None


def _state_var(r: T.WalkResult, site: int, idx_reg: int,
               depth: int = 3) -> Optional[Tuple[int, int, int, int]]:
    """The ``lw $idx, K(base)`` that feeds the dispatch -> ``(loadOff, baseReg, K, bias)``.

    A dispatch is often biased -- ``lw $s4,0($s3) ; addiu $v1,$s4,-6 ; sltiu ; ...`` is a switch on
    ``counter - 6``, i.e. a table whose slot 0 is frame 6.  The bias is followed and returned rather
    than treated as an unrecoverable computed dispatch.
    """
    reg, bias = idx_reg, 0
    for _ in range(depth):
        found = None
        for k in range(1, 40):
            ins = r.instrs.get(site - 4 * k)
            if ins is None or ins.entry is None:
                continue
            if ins.entry.name in A._LOAD_NAMES and ins.ops[0] == reg:
                return ins.off, ins.base_reg, ins.ops[1], bias
            if ins.entry.name in ("addiu", "addi", "move") and ins.ops[0] == reg:
                found = ins
                break
        if found is None:
            return None
        reg = found.ops[1]
        bias += found.ops[2] if found.entry.name != "move" else 0
    return None


def _mode_arms(w: T.ImageWalker, r: T.WalkResult, entry: int, tr: Trace,
               limit: int = 8) -> List[ModeArm]:
    """The ``$a0`` compare chain at a program entry: ``bne $a0,$zero`` / ``bne $a0,1`` / ...

    Walked block by block: while the block's terminating branch compares ``$a0`` against a constant,
    the arm it selects is recorded and the walk continues down the other side.  The first block that
    ends on anything else IS the last arm -- the mode the program falls through to.
    """
    arms: List[ModeArm] = []
    blocks = w.blocks(r)
    cur = entry
    for _ in range(limit):
        blk = blocks.get(cur)
        if blk is None:
            break
        xfer = None
        for o in blk[0]:
            ins = r.instrs.get(o)
            if ins is not None and ins.entry is not None and ins.entry.is_transfer:
                xfer = ins
                break
        if xfer is None or xfer.entry.name not in ("bne", "beq"):
            break
        a, b = tr.reg(xfer.off, xfer.ops[0]), tr.reg(xfer.off, xfer.ops[1])
        mode = None
        if a.kind == "arg" and a.v == 0 and b.kind == "const":
            mode = T._s32(b.v)
        elif b.kind == "arg" and b.v == 0 and a.kind == "const":
            mode = T._s32(a.v)
        if mode is None:
            break
        tgt = xfer.op(T.Ex.BTARGET)
        if xfer.entry.name == "bne":
            arms.append(ModeArm(mode, xfer.off + 8))          # equal -> the fall-through
            cur = tgt
        else:
            arms.append(ModeArm(mode, tgt))
            cur = xfer.off + 8
    arms.append(ModeArm(None, cur))
    return arms


def _classify_arms(r: T.WalkResult, arms: List[ModeArm], dispatch_off: int,
                   state_arg: int, state_off: int, tr: Trace,
                   jt_by_site: Dict[int, T.JumpTable]
                   ) -> Tuple[List[ModeArm], Optional[int], Optional[int]]:
    """Name each ``$a0`` arm, and read the state block's size and the initial state off them.

    Nothing here is assumed from the mode NUMBER: an arm is *tick* because the dispatch is inside
    it, *describe* because it writes constants through a caller pointer that is **not** the state
    block and calls nothing, and *init* by elimination.  An init arm that never writes the state
    variable is not a failure -- the host hands out a zero-filled block of the size the describe arm
    reported, so the initial state is 0.
    """
    block_bytes = None
    init_state: Optional[int] = None
    stops = {a.target for a in arms}
    call_offs = {c.off for c in r.calls}
    unclaimed: List[ModeArm] = []
    for arm in arms:
        body = _flood(r, arm.target, stops - {arm.target}, jt_by_site)
        if dispatch_off in body:
            arm.role = "tick"
            arm.detail = "runs the state machine"
            continue
        seeded: Optional[int] = None
        out: Dict[Tuple[int, int], int] = {}
        for o in sorted(body):
            ins = r.instrs.get(o)
            if ins is None or ins.entry is None or ins.entry.name not in A._STORE_NAMES:
                continue
            base = tr.reg(o, ins.base_reg)
            val = tr.reg(o, ins.ops[0])
            if base.kind != "arg" or val.kind != "const":
                continue
            if base.v == state_arg and ins.ops[1] == state_off:
                seeded = T._s32(val.v)
            elif base.v != state_arg:
                out[(base.v, ins.ops[1])] = T._s32(val.v)
        if out and not (body & call_offs):
            arm.role = "describe"
            arm.detail = ("writes %d constant%s through a caller pointer, calls nothing"
                          % (len(out), "" if len(out) == 1 else "s"))
            at_zero = [v for (_a, off), v in out.items() if off == 0]
            block_bytes = at_zero[0] if at_zero else None
        else:
            arm.role = "init"
            arm.detail = ("seeds the state variable to %d" % seeded) if seeded is not None else \
                "sets the state block up; leaves the state variable at the host's zero fill"
            init_state = seeded if seeded is not None else 0
            unclaimed.append(arm)
    if len(unclaimed) > 1:                     # more arms than the two-mode idiom explains
        for arm in unclaimed[1:]:
            arm.role = "?"
    return arms, block_bytes, init_state


def _guard_for(r: T.WalkResult, store_off: int, tr: Trace,
               clock: Optional[Sym]) -> Tuple[Optional[int], Optional[int], bool, Optional[int]]:
    """The ``slti $x, clock, N`` + ``bne $x,$zero,STAY`` pair guarding a state-variable store."""
    for k in range(1, GUARD_WINDOW + 1):
        o = store_off - 4 * k
        ins = r.instrs.get(o)
        if ins is None or ins.entry is None:
            continue
        if ins.entry.name in ("slti", "sltiu"):
            reg_sym = tr.reg(o, ins.ops[1])
            is_clock = clock is not None and reg_sym == clock
            stay = None
            for j in range(1, 4):
                b = r.instrs.get(o + 4 * j)
                if b is not None and b.entry is not None and b.entry.name in ("bne", "beq"):
                    stay = b.op(T.Ex.BTARGET)
                    break
            return o, ins.ops[2], is_clock, stay
    return None, None, False, None


def _clock_candidates(r: T.WalkResult, body: Set[int], tr: Trace,
                      state_arg: int, state_off: int) -> Tuple[Optional[Sym], List[int]]:
    """The clock is the cell a transition RESETS.  Find the reset stores, then name the cell.

    A store of ``-1`` (or ``0``) through a pointer argument, sitting within a few instructions of a
    state-variable store, is the signature.  The same cell read at the top of the tick is the value
    the guards compare -- which the caller cross-checks.
    """
    resets: List[int] = []
    cells: collections.Counter = collections.Counter()
    state_stores = [o for o in sorted(body) if _is_state_store(r, o, tr, state_arg, state_off)]
    for so in state_stores:
        for k in range(0, 8):
            o = so + 4 * k
            ins = r.instrs.get(o)
            if ins is None or ins.entry is None or ins.entry.name not in A._STORE_NAMES:
                continue
            base = tr.reg(o, ins.base_reg)
            val = tr.reg(o, ins.ops[0])
            if base.kind in ("arg", "deref") and val.kind == "const" \
                    and val.v in CLOCK_RESET_VALUES                     and not (base.kind == "arg" and base.v == state_arg):
                cell = Sym("deref", ins.ops[1], base)
                cells[cell] += 1
                resets.append(o)
    if not cells:
        return None, []
    return cells.most_common(1)[0][0], sorted(set(resets))


def _is_state_store(r: T.WalkResult, off: int, tr: Trace, state_arg: int, state_off: int) -> bool:
    ins = r.instrs.get(off)
    if ins is None or ins.entry is None or ins.entry.name not in A._STORE_NAMES:
        return False
    if ins.ops[1] != state_off:
        return False
    base = tr.reg(off, ins.base_reg)
    return base.kind == "arg" and base.v == state_arg


def recover(img: T.Id3Image, ops: Optional[Dict[int, dict]] = None,
            w: Optional[T.ImageWalker] = None,
            r: Optional[T.WalkResult] = None) -> Recovery:
    """Recover the state machine of ``img``'s first switch-driven program entry."""
    ops = ops if ops is not None else {}
    if w is None or r is None:
        w, r = A.walk(img)
    seg = A.segment_functions(img, w, r, ops)
    jt_by_site = {jt.site: jt for jt in r.jump_tables}
    entries = [f for f in seg.functions if f.entry]
    if not entries:
        return Recovery(img.label, "defeated", "no program entry function")
    owner = None
    for f in sorted(entries, key=lambda x: -x.cases):
        if f.switches:
            owner = f
            break
    if owner is None:
        return Recovery(img.label, "trivial", "no switch in any program entry (linear program)")
    body = set(owner.offsets)
    mine = sorted([jt for jt in r.jump_tables if jt.site in body],
                  key=lambda x: -len(x.targets))
    tr = trace_function(w, r, owner.offsets)
    # A program may compile more than one `switch`; the STATE machine's is the one whose index
    # comes out of the caller's own state block.  Try them all, biggest first, and keep the reason
    # the best candidate failed rather than the reason the last one did.
    jt = None
    fail = "switch dispatch has no sltiu bound"
    for cand in mine:
        idx_reg, bound, _ = _dispatch_index(r, cand.site)
        if idx_reg is None:
            continue
        sv = _state_var(r, cand.site, idx_reg)
        if sv is None:
            fail = ("switch index is not loaded from memory "
                    "(computed dispatch, not a state variable)")
            continue
        load_off, base_reg, state_off, bias = sv
        base_sym = tr.reg(load_off, base_reg)
        if base_sym.kind != "arg":
            fail = ("state variable is a stack local, not a field of the caller's state "
                    "block -- an inner switch, not the phase spine")
            continue
        jt = cand
        break
    if jt is None:
        return Recovery(img.label, "defeated", fail)

    clock, reset_sites = _clock_candidates(r, body, tr, base_sym.v, state_off)
    writes_state = [o for o in sorted(body) if _is_state_store(r, o, tr, base_sym.v, state_off)]

    # ---- case bodies: flood, find the shared per-tick TAIL, re-flood exclusively
    targets = list(dict.fromkeys(jt.targets))
    first = {t: _flood(r, t, set(targets) - {t}, jt_by_site) for t in targets}
    counts: collections.Counter = collections.Counter()
    for t, s in first.items():
        counts.update(s)
    shared = {o for o, n in counts.items() if n > 1}
    tail_starts = {o for o in shared if (o - 4) not in shared}
    stops = set(targets) | tail_starts
    bodies = {t: _flood(r, t, stops - {t}, jt_by_site) for t in targets}

    calls = {c.off: c for c in r.calls}

    def hle_of(offs: Iterable[int]) -> Tuple[HleCall, ...]:
        out = []
        for o in sorted(offs):
            c = calls.get(o)
            if c is None or c.kind != "hle" or c.hle_op is None:
                continue
            row = ops.get(c.hle_op, {})
            out.append(HleCall(o, c.hle_op, row.get("name"), row.get("confidence"), c.args))
        return tuple(out)

    slots_of: Dict[int, List[int]] = collections.defaultdict(list)
    for i, t in enumerate(jt.targets):
        slots_of[t].append(i)

    cases: List[Case] = []
    for t in targets:
        offs = sorted(bodies[t])
        trans: List[Transition] = []
        for o in offs:
            if not _is_state_store(r, o, tr, base_sym.v, state_off):
                continue
            val = tr.reg(o, r.instrs[o].ops[0])
            g_off, thr, is_clock, stay = _guard_for(r, o, tr, clock)
            reset = any(abs(x - o) <= 4 * 8 for x in reset_sites)
            trans.append(Transition(o, T._s32(val.v) if val.kind == "const" else None,
                                    g_off, thr, is_clock, stay, reset))
        hl = hle_of(offs)
        gates = _gates_for(r, w, set(offs), t, [h.off for h in hl], tr, clock, jt_by_site)
        cases.append(Case(tuple(slots_of[t]), t, r.labels.get(t, "case_%04x" % t),
                          tuple(offs), hl, tuple(trans),
                          tuple(sorted({x.to_state for x in trans if x.to_state is not None})),
                          gates=gates))

    # A case every transition's "not yet" branch lands on IS the per-tick tail, even when the
    # dispatch table also points at it (ef227:c0 does exactly that with five slots).
    stays = collections.Counter(x.stay_target for c in cases for x in c.transitions
                                if x.stay_target is not None)
    stay_tail = stays.most_common(1)[0][0] if stays else None
    for c in cases:
        if stay_tail is not None and c.target == stay_tail:
            c.is_tail = True

    tail_case = None
    if tail_starts:
        tail_offs = sorted(shared)
        tail_case = Case((), min(tail_starts), "TAIL", tuple(tail_offs), hle_of(tail_offs), (),
                         is_tail=True)

    # ---- the arms, the state block's size, and the initial state
    arms, block_bytes, init_state = _classify_arms(r, _mode_arms(w, r, owner.start, tr), jt.site,
                                                   base_sym.v, state_off, tr, jt_by_site)

    # ---- the phase chain.  With no store to the dispatch index anywhere in the program, the index
    # is not a state the program keeps -- it is the caller's own frame counter, and slot k IS tick k.
    phases: List[Phase] = []
    frame_dispatch = not writes_state
    if frame_dispatch:
        for c in cases:
            for run in _runs(c.slots):
                phases.append(Phase(run[0], c, run[0], len(run), None))
        phases.sort(key=lambda p: p.start_tick)
    seen_states: Set[int] = set()
    state = None if frame_dispatch else init_state
    tick = 0
    while state is not None and state not in seen_states:
        c = None
        for cc in cases:
            if state in cc.slots:
                c = cc
                break
        if c is None:
            break
        seen_states.add(state)
        prim = next((x for x in c.transitions if x.guard_reg_is_clock and x.to_state is not None),
                    c.transitions[0] if c.transitions else None)
        ticks = prim.ticks if prim else None
        phases.append(Phase(state, c, tick, ticks, prim.to_state if prim else None))
        if ticks is None or prim is None or prim.to_state is None:
            break
        tick += ticks
        state = prim.to_state

    live = {p.state for p in phases} if not frame_dispatch else \
        {s for c in cases for s in c.slots}
    dead = tuple(sorted(s for c in cases for s in c.slots if s not in live))
    bad = tuple(sorted({x.to_state for c in cases for x in c.transitions
                        if x.to_state is not None and all(x.to_state not in cc.slots
                                                          for cc in cases)}))
    notes: List[str] = []
    if tail_case is not None:
        notes.append("%d instructions are shared by every case: the per-tick TAIL at %#x"
                     % (len(tail_case.body), tail_case.target))
    if dead:
        notes.append("states %s are table slots no transition ever assigns"
                     % ", ".join(str(s) for s in dead))
    sm = StateMachine(image=img.label, entry=owner.start, dispatch_off=jt.site, table_off=jt.off,
                      bound=bound, state_base=base_sym, state_offset=state_off, state_bias=bias,
                      state_block_bytes=block_bytes, init_state=init_state, clock=clock,
                      clock_reset_sites=tuple(reset_sites), arms=tuple(arms), cases=tuple(cases),
                      tail=tail_case, phases=tuple(phases), dead_states=dead, bad_targets=bad,
                      notes=tuple(notes), walk=r)
    if frame_dispatch:
        return Recovery(img.label, "frame-dispatch",
                        "nothing in the program writes the dispatch index -- it switches on the "
                        "caller's frame counter (%s), so slot k IS frame k" % base_sym, sm)
    if clock is None:
        return Recovery(img.label, "defeated", "no clock cell found (no transition resets one)", sm)
    if not sm.phases:
        return Recovery(img.label, "defeated",
                        "the initial state %s has no case in the dispatch table" % init_state, sm)
    if len(sm.phases) < 2:
        return Recovery(img.label, "defeated",
                        "the chain stops at the first state (its transition is unguarded or "
                        "self-directed) -- no timeline comes out", sm)
    return Recovery(img.label, "clean", "", sm)


def recover_container(blob: bytes, source: str, ops: Optional[Dict[int, dict]] = None
                      ) -> List[Recovery]:
    return [recover(img, ops) for img in T.id3_images(blob, source)]


#: ``Hi_SetSummonMotion`` restarts the clip; ``Hi_SetSummonMotFrame`` scrubs it to a fixed frame.
#: Either one shows up in the capture as the motion counter RESTARTING, which is the only per-frame
#: observable a transition can produce.
MOTION_OPS = (26, 100)


@dataclass
class Boundary:
    """One derived phase boundary and what -- if anything -- it should be visible as."""
    state: int
    tick: int
    frame: Optional[int] = None
    observable: bool = False
    expect_motion: Optional[int] = None    # the motion frame the transition's tail scrubs to
    detail: str = ""


def boundaries(sm: StateMachine) -> List[Boundary]:
    out: List[Boundary] = []
    for prev, p in zip(sm.phases, sm.phases[1:]):
        trans = next((x for x in prev.case.transitions if x.guard_reg_is_clock), None)
        emits = prev.case.emits_after(trans.off, MOTION_OPS) if trans else []
        setf = [h for h in emits if h.op == 100 and h.args[1] is not None]
        b = Boundary(p.state, p.start_tick, observable=bool(emits),
                     expect_motion=(setf[-1].args[1] if setf else (0 if emits else None)))
        b.detail = ("the transition's own tail calls %s"
                    % ", ".join("op %d" % h.op for h in emits)) if emits else \
                   "the transition emits no motion call -- nothing to see in the capture"
        out.append(b)
    return out
