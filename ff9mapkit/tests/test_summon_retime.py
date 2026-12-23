r"""``summons.retime`` -- THE RETIME: one phase of a stock summon's cinematic made longer or shorter.

TWO LANES, the suite's game-gated pattern:

  * PURE LOGIC -- always runs.  Every test SYNTHESISES its own effect: a MIPS state-machine image
    (the encoder below), a sequence stream and SFX camera blocks, assembled into a whole
    ``ef###``-shaped container, plus a fake game root under ``tmp_path`` holding the two text
    sequences the outer clock is read from.  No install, no extracted corpus, no stock bytes -- so the
    spec reader, the target resolver, all four clocks' edits, every refusal, the self-check, the
    engine-record gate, the staging ledger, the scaffold and the whole CLI ladder are exercised on
    bytes this file wrote.
  * INSTALL-GATED -- the byte-identity acceptance.  Bahamut's entrance (ef227, machine c0, state 0)
    at +48 ticks must rebuild the container that was cast in game, pinned by HASH; and the one phase
    with a NOT-CLEAN engine record (c0 state 2) must be refused.  Skips cleanly when the install,
    UnityPy or the install's ef227 is absent.

THE ENGINE RECORD.  A length builds without question only when a clean run of the phase AT THAT
LENGTH on the game's own effect engine is on record, and no synthetic phase has any run on record.
So every spec here that is meant to build states ``acknowledge_engine_record = true`` (``_spec`` does
it; ``engine=False`` leaves it out), and the tests of the record itself plant a row for the fixture's
own program image (``_plant_record``) for the length of one test.

TWO THINGS NO TEST HERE MAY TOUCH, and an autouse fixture that makes a slip loud instead of silent:

  * the machine's real install -- ``config.find_game_path(p)`` trusts ``p`` only if it EXISTS and
    otherwise auto-detects the real game, so the fall-through is closed for the whole module and the
    install-gated tests name the install explicitly;
  * the kit's shared staging root -- every ``stage`` / CLI call passes ``mod_root=`` / ``work_dir=`` /
    ``--out`` under ``tmp_path``, and the default base is pinned to a trap folder that must not exist
    when the test ends.

The camera-block builders are imported from ``test_summons_camera.py`` (the way ``test_summon_compose``
and ``test_summon_texanim`` share their neighbours' builders).  The MIPS encoder and the state-machine
assembler have no kit-test home yet, so they live here, carried from the study's own test helpers
and importing only ``ff9mapkit``: hand-assembled instruction words, never a byte of a stock program.

    py -m pytest tests/test_summon_retime.py -q          # from ff9mapkit/
"""
from __future__ import annotations

import hashlib
import re
import struct
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from ff9mapkit import cli
from ff9mapkit import config
from ff9mapkit.summons import camera as W
from ff9mapkit.summons import container as C
from ff9mapkit.summons import mips as M
from ff9mapkit.summons import phases as S
from ff9mapkit.summons import rescore as R
from ff9mapkit.summons import retime as T
from tests.test_summons_camera import CAMPOS, FOCAL, TGTPOS, camera_block, code, synth


# ============================================================ the gates
def _real_install():
    """The install, resolved ONCE here, before any test closes the fall-through: the install-gated
    tests pass it explicitly, so no call in this module ever auto-detects the game."""
    try:
        g = Path(config.find_game_path(None))
        return g if (g / "StreamingAssets").is_dir() else None
    except Exception:
        return None


def _have_unitypy() -> bool:
    try:
        import UnityPy                                          # noqa: F401
        return True
    except Exception:
        return False


REAL_GAME = _real_install()

needs_install = pytest.mark.skipif(REAL_GAME is None, reason="no FF9 install resolvable")
needs_unitypy = pytest.mark.skipif(not _have_unitypy(),
                                   reason="UnityPy not importable (the `assets` extra)")

#: Bahamut's entrance at +48 ticks -- the container that was cast in game.  A hash, not data.
EF227_RETIMED_SHA = "692ec8cb328fa7ae294e188b5f7eff6bfe82c988c036d498128121d3716c0f7b"


@pytest.fixture(autouse=True)
def _never_the_real_install_never_the_shared_staging_root(tmp_path, monkeypatch):
    """A missing game path RAISES instead of finding the real game, and a ``stage`` call that forgot
    its ``mod_root`` lands in a trap under ``tmp_path`` -- and fails the test that made it."""
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])
    trap = tmp_path / "THE-DEFAULT-STAGING-ROOT"
    monkeypatch.setattr(T, "STAGING_BASE", trap)
    yield
    assert not trap.exists(), "a test staged into the DEFAULT staging root (pass mod_root= / --out)"


def test_a_missing_game_path_raises_instead_of_finding_the_real_install(tmp_path):
    """The guard above, proven: without it this returns the machine's own install."""
    with pytest.raises(config.ConfigError):
        config.find_game_path(tmp_path / "not-made-yet")


# ============================================================ a tiny MIPS encoder
PSX = 0x801E7700
ORIGIN = 4                      # word 0 of an image is its own header pointer, never an instruction
ZERO, V0, V1, A0, A1, A3 = 0, 2, 3, 4, 5, 7
S3, T9, SP, RA = 19, 25, 29, 31


def addiu(rt, rs, imm):
    return 0x24000000 | rs << 21 | rt << 16 | (imm & 0xFFFF)


def lui(rt, imm):
    return 0x3C000000 | rt << 16 | (imm & 0xFFFF)


def lw(rt, off, base):
    return 0x8C000000 | base << 21 | rt << 16 | (off & 0xFFFF)


def sw(rt, off, base):
    return 0xAC000000 | base << 21 | rt << 16 | (off & 0xFFFF)


def slti(rt, rs, imm):
    return 0x28000000 | rs << 21 | rt << 16 | (imm & 0xFFFF)


def sltiu(rt, rs, imm):
    return 0x2C000000 | rs << 21 | rt << 16 | (imm & 0xFFFF)


def sll(rd, rt, sa):
    return rt << 16 | rd << 11 | sa << 6


def addu(rd, rs, rt):
    return rs << 21 | rt << 16 | rd << 11 | 0x21


def jr(rs):
    return rs << 21 | 0x08


def nop():
    return 0


def beq(rs, rt, here, there):
    return 0x10000000 | rs << 21 | rt << 16 | (((there - here) // 4 - 1) & 0xFFFF)


def bne(rs, rt, here, there):
    return 0x14000000 | rs << 21 | rt << 16 | (((there - here) // 4 - 1) & 0xFFFF)


def j(target):
    return 0x08000000 | (((PSX + target) >> 2) & 0x3FFFFFF)


def image(words, progs=(ORIGIN,), tail=b""):
    """Assemble a synthetic program image: ``words[i]`` lands at ``ORIGIN + 4*i``, then ``tail``
    (embedded data), the two-word header and the 16-entry program table (an absent slot is 0)."""
    pay = bytearray(struct.pack("<I", 0))
    for w in words:
        pay += struct.pack("<I", w)
    pay += tail
    header_rel = len(pay)
    pay[0:4] = struct.pack("<I", PSX + header_rel)
    pay += struct.pack("<II", 0, 0)
    table = [0] * 16
    for i, p in enumerate(progs):
        table[i] = PSX + p
    for v in table:
        pay += struct.pack("<I", v)
    pay += b"\0" * ((-len(pay)) % W.SECTOR)
    return M.Id3Image("synth", 0, PSX, header_rel, bytes(pay),
                      tuple((v & 0x0FFFFFFF) - (PSX & 0x0FFFFFFF) if v else 0 for v in table))


def machine(cases):
    """A whole per-tick program: describe / init / tick(switch) + one clock-guarded case per state.

    ``cases`` is ``[(next state, threshold)]`` in state order.  The state variable is ``0($a1)``, the
    clock is ``*($a3)``, and a case ends on ``slti clock,N / bne -> STAY / addiu next / sw 0($a1) /
    sw -1,0($a3)`` -- so state k lasts ``threshold + 1`` ticks.  ``(None, None)`` is a case with NO
    transition: a terminal state, which ends when something else ends it.  The jump table sits after
    the code, below the header.
    """
    n = len(cases)
    words = []

    def at(i):
        return ORIGIN + 4 * i

    i_initchk = 8
    i_init = i_initchk + 4
    i_tick = i_init + 4
    i_case = [i_tick + 11 + 10 * k for k in range(n)]
    i_tail = i_tick + 11 + 10 * n
    i_exit = i_tail + 3
    total = i_exit + 2
    table_at = ORIGIN + 4 * total

    # entry: mode != 0 -> the init check; the delay slot copies the state pointer
    words += [bne(A0, ZERO, at(0), at(i_initchk)), addu(S3, A1, ZERO), nop(), nop()]
    # describe: *(stack arg) = the state block's size
    words += [lw(V1, 16, SP), addiu(V0, ZERO, 168), j(at(i_exit)), sw(V0, 0, V1)]
    # init check, then init: state = 0
    words += [addiu(V0, ZERO, 1), bne(A0, V0, at(i_initchk + 1), at(i_tick)), nop(), nop()]
    words += [sw(ZERO, 0, S3), nop(), j(at(i_exit)), nop()]
    # tick: load the state and the clock, bound-check, dispatch through the table
    words += [lw(V1, 0, S3), lw(T9, 0, A3), sltiu(V0, V1, n),
              beq(V0, ZERO, at(i_tick + 3), at(i_tail)),
              lui(V0, (PSX + table_at) >> 16), addiu(V0, V0, (PSX + table_at) & 0xFFFF),
              sll(V1, V1, 2), addu(V1, V1, V0), lw(V0, 0, V1), jr(V0), nop()]
    for k, (nxt, thr) in enumerate(cases):
        if nxt is None:
            words += [nop()] * 6
        else:
            words += [slti(V0, T9, thr), bne(V0, ZERO, at(i_case[k] + 1), at(i_tail)),
                      addiu(V0, ZERO, nxt), sw(V0, 0, S3), addiu(V0, ZERO, -1), sw(V0, 0, A3)]
        words += [j(at(i_exit)), nop(), nop(), nop()]
    words += [nop(), j(at(i_exit)), nop()]                    # the tail
    words += [jr(RA), nop()]                                  # the exit
    assert len(words) == total, (len(words), total)
    table = b"".join(struct.pack("<I", PSX + at(i_case[k])) for k in range(n))
    return image(words, progs=(at(0),), tail=table)


# ============================================================ synthetic effects
RUN, CAM, WAIT, LOAD = W.OP_RUN_PROGRAM, W.OP_PLAY_CAMERA, W.OP_WAIT, W.OP_LOAD_CHUNK
SEQ_AT = 0x400                  # where the builders below write the sequence stream

#: a Code carrying a focal duration of 7 from local frame 1 -- it has COMPLETED well before the cut
ESTABLISH_LIKE = code(1, 0x0809, CAMPOS + TGTPOS + FOCAL)


def _plain(frame, marks=0):
    """A minimal Code with no duration field (flags 0x8000, 4 opaque bytes): a frame word and
    nothing else a retime could care about."""
    return code(frame | marks, 0x8000, b"\x11\x22\x33\x44")


#: state 0 of the stretched machine hands over when its clock reaches this; the phase is T0 + 1 ticks
T0 = 10
#: the shot the boundary is locked to: installed at tick 0, its local-11 keyframe is tick 10 -- one
#: tick AHEAD of the beat at tick 11 (lead -1) -- and local 15 follows it
LOCK_SHOT = (ESTABLISH_LIKE, _plain(11), _plain(15))
LOCK_BLOCK = camera_block([list(LOCK_SHOT)])


def _id2_payload(subs):
    table, body, cur = bytearray(), bytearray(), 4 * len(subs)
    for s in subs:
        table += struct.pack("<i", cur)
        body += s
        cur += len(s)
    payload = bytes(table) + bytes(body)
    sectors = max(1, (len(payload) + W.SECTOR - 1) // W.SECTOR)
    return payload.ljust(sectors * W.SECTOR, b"\x00")


def _prog(cases):
    return (3, machine(cases).payload)


def _cams(*blocks):
    """An id-2 archive of camera blocks, with one trailing pad sub-file (a camera block is never the
    last sub-file of its chunk, so its end is always a real directory delta)."""
    return (2, _id2_payload(list(blocks) + [b"\x00" * 8]))


def _container(seq_ops, resources):
    """A whole ``ef###``-shaped container: ``resources`` is ``{chunk slot: [(resource id, payload)]}``."""
    head = bytearray(struct.pack("<h", len(resources)))
    for slot in sorted(resources):
        head += struct.pack("<hh", slot, len(resources[slot]))
        for rid, payload in resources[slot]:
            assert len(payload) % W.SECTOR == 0
            head += struct.pack("<bbh", rid, 0, len(payload) // W.SECTOR)
    assert len(head) <= SEQ_AT
    blob = bytearray(head.ljust(W.SECTOR, b"\x00"))
    seq = b"".join(bytes(op) for op in seq_ops) + bytes((W.OP_END, 0, 0))
    assert SEQ_AT + len(seq) <= W.SECTOR
    blob[SEQ_AT:SEQ_AT + len(seq)] = seq
    for slot in sorted(resources):
        for _rid, payload in resources[slot]:
            blob += payload
    return bytes(blob)


def one_machine(ops=None, cases=None, blocks=None):
    """ONE chunk: a machine whose state 0 ends at ``T0`` and the shot locked to that boundary."""
    return _container(ops or [(RUN, 0, 0), (CAM, 0, 0), (WAIT, 0, T0)],
                      {0: [_prog(cases or [(1, T0), (1, 4)]), _cams(*(blocks or [LOCK_BLOCK]))]})


def two_machines(ops, cases2, codes2=None):
    """The stretched machine in chunk 0 and a second one in chunk 2.  Chunk 1 is EMPTY padding: an
    image's jumps are encoded against the even-slot program base, so the second machine needs an
    even slot to be recovered at all."""
    chunk2 = [_prog(cases2)]
    if codes2 is not None:
        chunk2.append(_cams(camera_block([list(codes2)])))
    return _container(ops, {0: [_prog([(1, T0), (1, 4)]), _cams(LOCK_BLOCK)], 1: [], 2: chunk2})


def two_clock_container():
    """THE TWO-CLOCK FIXTURE.  Machine c0 starts at tick 0 and its state 0 ends at tick 11; the WAIT
    ends on the cut (tick 10); machine c2 and its shot start AT the cut, so they ride the sequence
    shift whole and their leads must not move."""
    return two_machines([(RUN, 0, 0), (CAM, 0, 0), (WAIT, 0, T0),
                         (LOAD, 2, 0), (RUN, 0, 0), (CAM, 0, 0)],
                        [(1, 3), (1, 3)], [_plain(1)])


def dynamic_before_the_cut():
    """The one-machine effect plus a camera op whose block is chosen at RUN TIME, at tick 0."""
    return one_machine([(RUN, 0, 0), (CAM, 0, 0), (CAM, 1, W.ARG2_TABLE), (WAIT, 0, T0)])


def unread_with_no_lock_pair():
    """A second clean machine started BEFORE the cut whose state 1 begins at tick 13, after it --
    and NO camera in its chunk, so nothing pairs with that beat."""
    return two_machines([(RUN, 0, 0), (CAM, 0, 0), (LOAD, 2, 0), (RUN, 0, 0), (LOAD, 0, 0),
                         (WAIT, 0, T0)], [(1, 12), (1, 3)])


def unread_with_a_lock_pair(installed: str):
    """The same second machine, now WITH a camera keyframe on its tick-13 beat.  ``installed`` says
    where its shot is installed: ``"before"`` the cut (its frame words are moved) or ``"at"`` the cut
    (it rides the sequence shift).  Either way the camera moves and that machine's clock does not."""
    if installed == "before":
        return two_machines([(RUN, 0, 0), (CAM, 0, 0), (LOAD, 2, 0), (RUN, 0, 0), (CAM, 0, 0),
                             (WAIT, 0, T0)], [(1, 12), (1, 3)], [_plain(1), _plain(14)])
    return two_machines([(RUN, 0, 0), (CAM, 0, 0), (LOAD, 2, 0), (RUN, 0, 0), (WAIT, 0, T0),
                         (CAM, 0, 0)], [(1, 12), (1, 3)], [_plain(1), _plain(4)])


# ------------------------------------------------------------ the fake install (the text clock)
#: boundary tick 11 falls inside the SECOND Wait (10 -> 30); one Wait follows it
SEQ_TEXT = ("Marker: Name=opening\n"
            "Wait: Time=10\n"
            "Wait: Time=20\n"
            "Marker: Name=late\n"
            "Wait: Time=5\n")
#: a caster script whose own clock reaches tick 17 -- past the boundary at 11
PLAYER_PAST = "Wait: Time=8\nTween: Time=4\nWait: Time=9\n"
#: ... and one that stops at tick 8, short of it
PLAYER_SHORT = "Marker: Name=ready\nWait: Time=8\n"


def _fake_install(tmp_path, seq=SEQ_TEXT, player=None, effect=999, name="GAME") -> Path:
    """A game root under ``tmp_path`` holding the text sequences (``seq=None``: the folder, no file)."""
    root = tmp_path / name
    d = root.joinpath(*T.TEXT_SUBPATH.split("/"), "ef%03d" % effect)
    d.mkdir(parents=True)
    if seq is not None:
        (d / "Sequence.seq").write_bytes(seq.encode("utf-8"))
    if player is not None:
        (d / "PlayerSequence.seq").write_bytes(player.encode("utf-8"))
    return root


def _spec(ticks=5, machine_name="c0", state=0, effect=999, expect=None, text=None, engine=True,
          **retime):
    """A retime spec for the fixture's phase.  ``engine=True`` states the engine-record
    acknowledgement every SYNTHETIC phase needs (no run of it is on record); ``engine=False`` leaves
    the key out, for the tests of that gate and for a phase that has a clean record."""
    r = {"effect": effect, "machine": machine_name, "state": state, "ticks": ticks}
    if engine:
        r["acknowledge_engine_record"] = True
    r.update(retime)
    if expect is not None:
        r["expect"] = dict(expect)
    if text is not None:
        r["text"] = dict(text)
    return {"retime": r}


def _build(blob, game, **kw):
    return T.build_retime(_spec(**kw), "t", blob=blob, game_root=game)


def _failed(b):
    return ["%s -- %s" % (c.title, c.detail) for c in b.checks if not c.ok and not c.skipped]


def _program_image(blob, slot=0) -> bytes:
    """The bytes of a chunk's program image, read off the container's own resource table."""
    res = next(r for r in C.parse_header(blob, strict=True).chunks[slot].resources if r.id == 3)
    return blob[res.offset:res.offset + res.nbytes]


#: the lengths a planted record says ran clean: the read-out's probe, ``_spec``'s default and the
#: CLI tests' length
PLANTED_CLEAN = (1, 5, 7)


def _plant_record(monkeypatch, blob, clean=PLANTED_CLEAN, not_clean=(), said=None, program=None,
                  period=None):
    """Put engine runs of the fixture's phase (ef999 c0 state 0) ON RECORD for the length of one
    test -- keyed, as the real rows are, to the sha256 of the program image the runs were made on.
    ``clean`` and ``not_clean`` are the lengths that were run; ``period`` is the rule a length that
    was NOT run is judged by (default: 1, every length, if anything ran clean; else 0, none)."""
    run = T.EngineRun(clean=tuple(clean), not_clean=tuple(not_clean),
                      period=(1 if clean else 0) if period is None else period,
                      program_sha256=_sha(_program_image(blob) if program is None else program),
                      said=said or "A synthetic phase, planted by a test.")
    monkeypatch.setitem(T.ENGINE_RECORD, (999, "c0", 0), run)
    return run


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _diff(a: bytes, b: bytes):
    assert len(a) == len(b)
    return [i for i in range(len(a)) if a[i] != b[i]]


def _manifest(root) -> dict:
    root = Path(root)
    if not root.exists():
        return {}
    return {p.relative_to(root).as_posix(): _sha(p.read_bytes())
            for p in root.rglob("*") if p.is_file()}


# ------------------------------------------------------------ where the fixture's sites are,
#     found INDEPENDENTLY of the module under test (by searching for the bytes the builders wrote)
def _threshold_site(blob, slot, threshold):
    """``(file offset of the slti that ends the phase, (image lo, image hi))``."""
    res = next(r for r in C.parse_header(blob, strict=True).chunks[slot].resources if r.id == 3)
    img = blob[res.offset:res.offset + res.nbytes]
    needle = struct.pack("<I", slti(V0, T9, threshold))
    assert img.count(needle) == 1, "the fixture's threshold must be unique in its image"
    return res.offset + img.find(needle), (res.offset, res.offset + res.nbytes)


def _wait_byte(op_index):
    """The file offset of the tick byte of the ``op_index``-th sequence op."""
    return SEQ_AT + 3 * op_index + 2


def _frame_word_at(blob, frame):
    needle = _plain(frame)
    assert blob.count(needle) == 1, "the fixture's keyframe must be unique in the container"
    return blob.find(needle)


def test_the_fixture_is_what_the_tests_below_say_it_is():
    """Calibrate the instrument first: two clean machines, two shots, and the lock pair at tick 10/11."""
    blob = two_clock_container()
    recs = {r.image: r for r in S.recover_container(blob, "ef999")}
    assert sorted(recs) == ["ef999:c0", "ef999:c2"]
    assert all(r.verdict == "clean" for r in recs.values())
    spine = [(p.state, p.next_state, p.start_tick) for p in recs["ef999:c0"].machine.phases]
    assert spine == [(0, 1, 0), (1, 1, T0 + 1)]
    ex = W.extract_shots(blob, "ef999")
    assert [(s.slot, s.op.seq_tick) for s in ex.shots] == [(0, 0), (2, T0)] and not ex.dynamic
    assert ex.walk.program_starts == {(0, 0): 0, (2, 0): T0}
    row = next(r for r in T.lock_table(blob, "ef999")
               if (r.ident.machine, r.ident.state) == ("ef999:c0", 1))
    assert (row.beat, row.cam, row.lead) == (T0 + 1, T0, -1)


# ============================================================ (1) the spec's shape
@pytest.mark.parametrize("where, spec, bad", [
    ("the top level", {**_spec(), "rescore": {}}, "rescore"),
    ("[retime]", _spec(tick=5), "tick"),
    ("[retime.expect]", _spec(expect={"cut_tik": 10}), "cut_tik"),
    ("[retime.text]", _spec(text={"acknowledge": True}), "acknowledge"),
])
def test_an_unknown_key_is_refused_and_named(where, spec, bad):
    """A key this reader ignores is a line of the spec that does nothing."""
    with pytest.raises(T.RetimeError, match="unknown key") as e:
        T.check_spec(spec)
    assert repr(bad) in str(e.value), where


def test_a_spec_with_no_retime_table_is_refused():
    with pytest.raises(T.RetimeError, match=r"no \[retime\] table"):
        T.check_spec({})
    with pytest.raises(T.RetimeError, match=r"no \[retime\] table"):
        T.check_spec({"retime": "c0"})


@pytest.mark.parametrize("missing", ["machine", "state", "ticks", "effect"])
def test_a_spec_missing_its_target_or_its_ticks_is_refused(missing):
    spec = _spec()
    del spec["retime"][missing]
    with pytest.raises(T.RetimeError, match="needs `%s`" % missing):
        T.check_spec(spec)


@pytest.mark.parametrize("bad", ["5", 5.0, True])
def test_ticks_that_are_not_a_whole_number_are_refused(bad):
    with pytest.raises(T.RetimeError, match=r"ticks must be a whole number"):
        T.check_spec(_spec(ticks=bad))


def test_a_state_given_as_text_and_a_machine_given_as_a_number_are_refused():
    with pytest.raises(T.RetimeError, match=r"state must be a whole number"):
        T.check_spec(_spec(state="0"))
    with pytest.raises(T.RetimeError, match=r"machine must name a program image"):
        T.check_spec(_spec(machine_name=0))


@pytest.mark.parametrize("spec", [
    _spec(acknowledge_dynamic_ops="false"),
    _spec(acknowledge_unread_programs="false"),
    _spec(acknowledge_engine_record="false"),
    _spec(text={"acknowledge_uncoretimed": "false"}),
], ids=["dynamic_ops", "unread_programs", "engine_record", "uncoretimed"])
def test_an_acknowledgement_given_as_the_string_false_is_refused(spec, tmp_path):
    """A safety acknowledgement is stated, never inferred from a truthy string -- and the check is
    on BOTH entry paths, because an in-memory spec never passes through the file reader."""
    with pytest.raises(T.RetimeError, match="must be a BOOLEAN"):
        T.check_spec(spec)
    with pytest.raises(T.RetimeError, match="must be a BOOLEAN"):
        T.build_retime(spec, "t", blob=two_clock_container(), game_root=_fake_install(tmp_path))


def test_the_file_reader_applies_the_same_checks(tmp_path):
    good = tmp_path / "good.toml"
    good.write_text('[retime]\neffect = 999\nmachine = "c0"\nstate = 0\nticks = 5\n'
                    "[retime.expect]\ncut_tick = 10\n", encoding="utf-8")
    assert T.load_spec(good) == _spec(expect={"cut_tick": 10}, engine=False)
    bad = tmp_path / "bad.toml"
    bad.write_text('[retime]\neffect = 999\nmachine = "c0"\nstate = 0\nticks = "5"\n',
                   encoding="utf-8")
    with pytest.raises(T.RetimeError, match="whole number"):
        T.load_spec(bad)
    bad.write_text('[retime]\neffect = 999\nmachine = "c0"\nstate = 0\nticks = 5\nstretch = 1\n',
                   encoding="utf-8")
    with pytest.raises(T.RetimeError, match="unknown key") as e:
        T.load_spec(bad)
    assert "'stretch'" in str(e.value) and str(bad) in str(e.value)


# ============================================================ (2) the target: one phase boundary
def test_resolve_finds_the_boundary_on_both_clocks():
    blob = two_clock_container()
    t = T.resolve(blob, 999, "c0", 0)
    assert (t.image, t.slot, t.state, t.next_state) == ("ef999:c0", 0, 0, 1)
    assert (t.origin, t.beat, t.cut_tick, t.lead) == (0, T0 + 1, T0, -1)
    # the image may be named in full as well
    assert T.resolve(blob, 999, "ef999:c0", 0).cut_tick == T0


def test_a_wrong_machine_name_lists_the_images_that_exist():
    with pytest.raises(T.RetimeError, match="no program image") as e:
        T.resolve(two_clock_container(), 999, "c7", 0)
    assert "'c7'" in str(e.value)
    assert "ef999:c0" in str(e.value) and "ef999:c2" in str(e.value)


def test_a_wrong_state_lists_the_states_on_the_spine():
    blob = one_machine(cases=[(1, T0), (2, 4), (2, 4)])
    with pytest.raises(T.RetimeError, match=r"no state 5") as e:
        T.resolve(blob, 999, "c0", 5)
    assert "0, 1, 2" in str(e.value)


@pytest.mark.parametrize("last_case, why", [
    ((None, None), "last phase"),                 # no transition at all
    ((1, 4), "loops on itself"),                  # a transition to itself
])
def test_a_terminal_state_is_refused(last_case, why):
    blob = one_machine(cases=[(1, T0), last_case])
    assert T.resolve(blob, 999, "c0", 0).beat == T0 + 1      # the phase before it has a boundary
    with pytest.raises(T.RetimeError, match="no boundary to move") as e:
        T.resolve(blob, 999, "c0", 1)
    assert why in str(e.value)


def test_a_boundary_with_no_camera_keyframe_inside_the_lock_window_is_refused():
    """The phase ends at tick 31; the nearest keyframe is at tick 10, twenty-one ticks away."""
    blob = one_machine(ops=[(RUN, 0, 0), (CAM, 0, 0), (WAIT, 0, 30)], cases=[(1, 30), (1, 4)],
                       blocks=[camera_block([[_plain(1), _plain(11)]])])
    with pytest.raises(T.RetimeError, match="NO LOCK PAIR") as e:
        T.resolve(blob, 999, "c0", 0)
    assert "tick 31" in str(e.value) and str(T.LOCK_WINDOW) in str(e.value)


def test_a_boundary_whose_camera_keyframe_trails_the_beat_is_refused():
    """The keyframe at local 14 is tick 13, two ticks AFTER the beat at 11: a cut taken there would
    leave ticks 11..12 on the old schedule."""
    blob = one_machine(blocks=[camera_block([[_plain(1), _plain(14)]])])
    with pytest.raises(T.RetimeError, match="TRAILS") as e:
        T.resolve(blob, 999, "c0", 0)
    assert "lead +2" in str(e.value)


def test_a_program_that_is_not_a_clean_state_machine_is_refused_by_name():
    linear = _container([(RUN, 0, 0), (WAIT, 0, T0)],
                        {0: [(3, image([addiu(SP, SP, -16), jr(RA), addiu(SP, SP, 16)]).payload)]})
    with pytest.raises(T.RetimeError, match="not recovered as a clean state machine"):
        T.resolve(linear, 999, "c0", 0)
    assert T.recover_machines(linear, "ef999") == ()


# ============================================================ (3) a full build at +N
def test_a_stretch_changes_exactly_the_program_site_one_sequence_byte_and_the_frame_words(tmp_path):
    blob = two_clock_container()
    b = _build(blob, _fake_install(tmp_path), ticks=5)
    site, _image = _threshold_site(blob, 0, T0)
    wait = _wait_byte(2)                                       # the third op of the stream
    fw11, fw15 = _frame_word_at(blob, 11), _frame_word_at(blob, 15)

    assert b.orig == blob and len(b.patched) == len(blob)
    assert b.changed_offsets == sorted([wait, site, fw11, fw15])
    assert struct.unpack_from("<I", b.patched, site)[0] == slti(V0, T9, T0 + 5)
    assert b.patched[wait] == T0 + 5
    assert [struct.unpack_from("<H", b.patched, o)[0] for o in (fw11, fw15)] == [16, 20]

    # ... and each clock's domain owns exactly its own bytes
    own = {d.tag: set(d.offsets) for d in b.domains}
    assert sorted(own) == ["E1", "E2", "E3"]
    assert own["E1"] and own["E1"] <= set(range(site, site + 4))
    assert own["E2"] == {wait}
    assert own["E3"] == {fw11, fw11 + 1, fw15, fw15 + 1}
    assert (b.anchor.arg_at, b.anchor.old, b.anchor.new) == (wait, T0, T0 + 5)
    assert [(s.letter, s.cut_local, len(s.edits)) for s in b.shots] == [("A", 11, 2)]
    assert b.sha_in == _sha(blob) and b.sha_out == _sha(b.patched)


def test_every_gate_passes_on_the_two_clock_container(tmp_path):
    b = _build(two_clock_container(), _fake_install(tmp_path), ticks=5)
    assert b.ok, _failed(b)
    assert b.checks and not [c for c in b.checks if c.skipped]
    # the second machine starts AT the cut, so nothing about it needed stating
    assert b.unread == () and b.dynamic == () and b.player is None
    assert b.engine is None                                    # no run of a synthetic phase is on record
    # the far end of the WAIT's envelope builds too: 10 + 230 = 240
    far = _build(two_clock_container(), _fake_install(tmp_path, name="G2"), ticks=230)
    assert far.ok, _failed(far)
    assert far.patched[_wait_byte(2)] == 240


def test_the_unprogrammed_container_differs_from_the_patched_one_only_inside_the_program(tmp_path):
    """``unprogrammed`` is the presentation moved and the creature's clock left alone -- the container
    the alignment gate is shown to FAIL on.  It is never staged."""
    blob = two_clock_container()
    b = _build(blob, _fake_install(tmp_path), ticks=5)
    site, (lo, hi) = _threshold_site(blob, 0, T0)
    apart = _diff(b.unprogrammed, b.patched)
    assert apart == [site] and all(lo <= o < hi for o in apart)
    assert _diff(b.unprogrammed, blob) == sorted(
        [_wait_byte(2), _frame_word_at(blob, 11), _frame_word_at(blob, 15)])
    assert b.unprogrammed[lo:hi] == blob[lo:hi]


def test_the_text_edit_changes_exactly_one_wait_line(tmp_path):
    b = _build(two_clock_container(), _fake_install(tmp_path), ticks=5)
    stock = SEQ_TEXT.splitlines(keepends=True)
    new = b.text.data.decode("utf-8").splitlines(keepends=True)
    assert len(new) == len(stock)
    assert [(a, c) for a, c in zip(stock, new) if a != c] == [("Wait: Time=20\n", "Wait: Time=25\n")]
    assert (b.text.anchor.index, b.text.anchor.time, b.text.new_time, b.text.delta) == (1, 20, 25, 5)
    assert (b.text.stock_total, b.text.new_total) == (35, 40)
    assert b.text.stock_sha == _sha(SEQ_TEXT.encode("utf-8")) and b.text.new_sha == _sha(b.text.data)
    assert b.text.dest_rel == "StreamingAssets/Data/SpecialEffects/ef999/Sequence.seq"


def test_describe_names_the_target_every_clock_and_every_gate(tmp_path):
    b = _build(two_clock_container(), _fake_install(tmp_path), ticks=5)
    full = T.describe(b)
    text = "\n".join(full)
    assert "ef999:c0 state 0 by +5 ticks" in text
    for tag in ("E1 PROGRAM", "E2 SEQUENCE", "E3 CAMERA", "E4 OUTER TEXT", "ENGINE RECORD",
                "SELF-CHECK"):
        assert tag in text, tag
    assert b.sha_in in text and b.sha_out in text
    for c in b.checks:
        assert "[ok] %s" % c.title in text and c.detail in text
    # --brief keeps every gate's verdict and drops the passing gates' measurements
    brief = "\n".join(T.describe(b, brief=True))
    assert len(brief) < len(text)
    for c in b.checks:
        assert "[ok] %s" % c.title in brief and c.detail not in brief


# ============================================================ (4) identity
def test_ticks_zero_leaves_the_container_and_the_text_byte_identical(tmp_path):
    blob = two_clock_container()
    b = _build(blob, _fake_install(tmp_path), ticks=0)
    assert b.patched == blob and b.unprogrammed == blob and b.changed_offsets == []
    assert b.sha_out == b.sha_in
    assert b.text.data == SEQ_TEXT.encode("utf-8") and b.text.new_sha == b.text.stock_sha
    assert b.ok, _failed(b)


def test_at_identity_the_alignment_gate_is_skipped_and_never_counted_as_a_pass(tmp_path):
    """At ``ticks = 0`` nothing moves, so there is no alignment to hold.  The gate says so, and the
    report's "N of M" counts only the gates that RAN."""
    b = _build(two_clock_container(), _fake_install(tmp_path), ticks=0)
    skipped = [c for c in b.checks if c.skipped]
    ran = [c for c in b.checks if not c.skipped]
    assert len(skipped) == 1 and "clocks" in skipped[0].title
    text = "\n".join(T.describe(b))
    m = re.search(r"(\d+) of (\d+) gate\(s\) pass(?:, (\d+) skipped)?", text)
    assert m and (int(m.group(1)), int(m.group(2))) == (len(ran), len(ran))
    assert m.group(3) == "1"
    assert "[--] %s" % skipped[0].title in text and "[ok] %s" % skipped[0].title not in text

    # a real stretch runs every gate, and its count has no "skipped" tail
    moved = _build(two_clock_container(), _fake_install(tmp_path, name="G2"), ticks=5)
    m = re.search(r"(\d+) of (\d+) gate\(s\) pass(?:, (\d+) skipped)?", "\n".join(T.describe(moved)))
    assert m and int(m.group(2)) == len(moved.checks) > len(ran) and m.group(3) is None


def test_a_skipped_gate_that_reports_not_ok_does_not_fail_the_build(tmp_path):
    """``Build.ok`` reads the gates that ran: a skipped row is reported, never counted either way."""
    b = _build(two_clock_container(), _fake_install(tmp_path), ticks=0)
    b.checks.append(T.Check(False, "a gate with nothing to hold", "not run", skipped=True))
    assert b.ok
    b.checks.append(T.Check(False, "a gate that ran and failed", "x"))
    assert not b.ok


# ============================================================ (5) shrinking, and the two envelopes
def test_a_negative_ticks_builds_a_shorter_phase(tmp_path):
    blob = two_clock_container()
    b = _build(blob, _fake_install(tmp_path), ticks=-3)
    site, _image = _threshold_site(blob, 0, T0)
    fw11, fw15 = _frame_word_at(blob, 11), _frame_word_at(blob, 15)
    assert b.changed_offsets == sorted([_wait_byte(2), site, fw11, fw15])
    assert struct.unpack_from("<I", b.patched, site)[0] == slti(V0, T9, T0 - 3)
    assert b.patched[_wait_byte(2)] == T0 - 3
    assert [struct.unpack_from("<H", b.patched, o)[0] for o in (fw11, fw15)] == [8, 12]
    assert b.text.new_time == 17 and (b.text.stock_total, b.text.new_total) == (35, 32)
    # every gate that reads the CONTAINER passes (the outer text gate has its own test below)
    assert [f for f in _failed(b) if "outer text" not in f] == []


def test_a_shrink_passes_the_outer_text_gate_when_one_wait_follows_the_anchor(tmp_path):
    """Found writing these tests: `text_edit` counted a later Wait as moved only when its NEW start
    was at or after the anchor's STOCK end, so on a shortening the Wait right after the anchor was
    never counted and the outer-text gate failed with 0 beats moved."""
    game = _fake_install(tmp_path)
    stretch = T.text_edit(game, 999, T0 + 1, +3)
    shrink = T.text_edit(game, 999, T0 + 1, -3)
    assert stretch.moved_beats == 1
    assert shrink.moved_beats == stretch.moved_beats           # the same one Wait follows the anchor
    b = _build(two_clock_container(), game, ticks=-3)
    assert b.ok, _failed(b)


def test_a_shrink_that_would_take_the_anchor_wait_below_one_is_refused(tmp_path):
    """Here the WAIT ending on the cut holds 4 ticks (the stream waits 6, then 4), so -4 would leave
    it at ZERO -- which occurs nowhere in the stock corpus and is not "no wait"."""
    blob = one_machine(ops=[(RUN, 0, 0), (CAM, 0, 0), (WAIT, 0, 6), (WAIT, 0, 4)])
    game = _fake_install(tmp_path)
    ok = _build(blob, game, ticks=-3)
    assert (ok.anchor.old, ok.anchor.new, ok.anchor.from_tick, ok.anchor.to_tick) == (4, 1, 6, T0)
    for n, becomes in ((-4, 0), (-5, -1)):
        with pytest.raises(T.RetimeError, match=r"WAIT arg2 would become %d\b" % becomes) as e:
            _build(blob, game, ticks=n)
        assert "E2" in str(e.value)


def test_a_stretch_that_would_take_the_anchor_wait_above_240_is_refused(tmp_path):
    blob, game = two_clock_container(), _fake_install(tmp_path)
    assert T.WAIT_MAX == 240
    with pytest.raises(T.RetimeError, match=r"WAIT arg2 would become 241\b") as e:
        _build(blob, game, ticks=231)
    assert "E2" in str(e.value)


def test_a_shrink_past_the_programs_own_floor_is_refused_as_the_program(tmp_path):
    """The program half's refusal reaches the author as E1, by name, with its own reason attached."""
    with pytest.raises(T.RetimeError, match=r"E1, the effect PROGRAM") as e:
        _build(two_clock_container(), _fake_install(tmp_path), ticks=-T0)
    assert "ef999:c0 state 0" in str(e.value) and "N = -10" in str(e.value)


def test_a_cut_that_falls_inside_a_wait_is_refused_because_it_would_split_the_record(tmp_path):
    """The stream waits 30 ticks in ONE record and does nothing at the cut (tick 10)."""
    blob = one_machine(ops=[(RUN, 0, 0), (CAM, 0, 0), (WAIT, 0, 30)])
    with pytest.raises(T.RetimeError, match="no WAIT that ends on the cut") as e:
        _build(blob, _fake_install(tmp_path))
    assert "E2" in str(e.value) and "0 -> 30" in str(e.value)


# ============================================================ (6) the shared camera block
def test_a_camera_block_installed_twice_that_needs_edits_is_refused(tmp_path):
    """A block's frame words are counted from EACH install: moving them for the install before the
    cut would move them for the one after it too."""
    blob = one_machine(ops=[(RUN, 0, 0), (CAM, 0, 0), (WAIT, 0, T0), (CAM, 0, 0)])
    ex = W.extract_shots(blob, "ef999")
    assert len(ex.shots) == 2 and (ex.shots[0].lo, ex.shots[0].hi) == (ex.shots[1].lo, ex.shots[1].hi)
    with pytest.raises(T.RetimeError, match="installed by 2 camera ops") as e:
        T.shot_edits(ex, T0, 5)
    assert "shots A, B" in str(e.value)
    with pytest.raises(T.RetimeError, match="installed by 2 camera ops"):
        _build(blob, _fake_install(tmp_path))


def test_a_twice_installed_block_with_no_keyframe_after_the_cut_is_left_alone(tmp_path):
    """The refusal is for a shared block that NEEDS edits.  This one's keyframes (local 1 and 3,
    installed at ticks 0 and 4) have all fired before the cut at tick 10."""
    early = camera_block([[_plain(1), _plain(3)]])
    blob = one_machine(ops=[(RUN, 0, 0), (CAM, 0, 0), (CAM, 1, 0), (WAIT, 0, 4), (CAM, 1, 0),
                            (WAIT, 0, 6)], blocks=[LOCK_BLOCK, early])
    b = _build(blob, _fake_install(tmp_path))
    assert b.ok, _failed(b)
    assert [(s.letter, len(s.edits)) for s in b.shots] == [("A", 2)]
    lo = blob.find(early)
    assert blob.count(early) == 1 and b.patched[lo:lo + len(early)] == early


# ============================================================ (7) a run-time-chosen camera op
def test_a_run_time_chosen_camera_op_before_the_cut_is_refused_without_the_acknowledgement(tmp_path):
    blob = dynamic_before_the_cut()
    ex = W.extract_shots(blob, "ef999")
    assert [o.resolution for o in ex.walk.ops] == ["literal", "dynamic"]
    assert len(R.dynamic_ops(ex)) == 1
    game = _fake_install(tmp_path)
    for spec in (_spec(), _spec(acknowledge_dynamic_ops=False)):
        with pytest.raises(T.RetimeError, match="chosen at run time") as e:
            T.build_retime(spec, "t", blob=blob, game_root=game)
        assert "acknowledge_dynamic_ops = true" in str(e.value)


def test_the_acknowledgement_lets_a_run_time_chosen_camera_op_build_and_the_report_says_so(tmp_path):
    b = _build(dynamic_before_the_cut(), _fake_install(tmp_path), acknowledge_dynamic_ops=True)
    assert b.ok, _failed(b)
    assert len(b.dynamic) == 1 and b.dynamic[0].seq_tick == 0 and b.ack_dynamic
    assert re.search(r"ACKNOWLEDGED\s*: 1 run-time-chosen camera op", "\n".join(T.describe(b)))


def test_a_run_time_chosen_camera_op_at_or_after_the_cut_needs_no_acknowledgement(tmp_path):
    """Whatever block it picks is installed after the cut and rides the sequence shift whole."""
    blob = one_machine(ops=[(RUN, 0, 0), (CAM, 0, 0), (WAIT, 0, T0), (CAM, 1, W.ARG2_TABLE)])
    b = _build(blob, _fake_install(tmp_path))
    assert b.ok, _failed(b)
    assert b.dynamic == () and "run-time-chosen" not in "\n".join(T.describe(b))


# ============================================================ (8) a second machine before the cut
def test_unread_programs_names_only_a_program_started_before_the_cut_with_a_beat_after_it():
    assert T.unread_programs(two_clock_container(), 999,
                             T.resolve(two_clock_container(), 999, "c0", 0)) == []
    blob = unread_with_no_lock_pair()
    (line,) = T.unread_programs(blob, 999, T.resolve(blob, 999, "c0", 0))
    assert "ef999:c2" in line and "started at tick 0" in line and "state 1 at tick 13" in line


def test_a_second_machine_started_before_the_cut_is_refused_without_the_acknowledgement(tmp_path):
    game = _fake_install(tmp_path)
    for blob in (unread_with_no_lock_pair(), unread_with_a_lock_pair("before")):
        with pytest.raises(T.RetimeError, match="before the cut whose clocks") as e:
            _build(blob, game)
        assert "ef999:c2" in str(e.value)
        assert "acknowledge_unread_programs = true" in str(e.value)


@pytest.mark.parametrize("installed", ["before", "at"])
def test_acknowledged_with_a_lock_pair_after_the_cut_the_lead_gate_fails(tmp_path, installed):
    """THE ACKNOWLEDGEMENT IS NOT A PASS.  The second machine keeps its tick-13 beat while the camera
    keyframe paired with it moves by N, so its lead drifts from 0 to +5 -- and the self-check says so
    whichever way the camera moved (its own frame words, or the sequence shift)."""
    b = _build(unread_with_a_lock_pair(installed), _fake_install(tmp_path),
               acknowledge_unread_programs=True)
    assert len(b.unread) == 1 and b.ack_unread
    assert not b.ok
    failed = {c.title: c.detail for c in b.checks if not c.ok and not c.skipped}
    assert sorted(failed) == ["every camera-versus-phase lead is kept",
                              "the pairs after the cut moved by N on BOTH clocks"]
    assert "ef999:c2 s1 +0 -> +5" in failed["every camera-versus-phase lead is kept"]
    with pytest.raises(T.RetimeError, match="refusing to stage"):
        T.stage(b, mod_root=tmp_path / "mod", work_dir=tmp_path / "work")
    assert not (tmp_path / "mod").exists()


def test_acknowledged_with_no_lock_pair_after_the_cut_the_build_passes(tmp_path):
    """With no camera event paired to the second machine's late beat there is no lead to hold, so
    nothing in the self-check can see the drift: the acknowledgement is all that records it."""
    blob = unread_with_no_lock_pair()
    assert not [r for r in T.lock_table(blob, "ef999") if r.ident.machine == "ef999:c2"]
    b = _build(blob, _fake_install(tmp_path), acknowledge_unread_programs=True)
    assert b.ok, _failed(b)
    assert len(b.unread) == 1 and "ef999:c2" in b.unread[0]
    assert re.search(r"ACKNOWLEDGED\s*: ef999:c2", "\n".join(T.describe(b)))


# ============================================================ (9) the outer text clock
def test_an_effect_with_no_sequence_seq_is_refused(tmp_path):
    game = _fake_install(tmp_path, seq=None)
    with pytest.raises(T.RetimeError, match="no text sequence") as e:
        _build(two_clock_container(), game)
    assert "Sequence.seq" in str(e.value)
    with pytest.raises(T.RetimeError, match="no text sequence"):
        T.text_edit(game, 999, T0 + 1, 5)


def test_a_build_with_no_game_root_is_refused(tmp_path):
    with pytest.raises(T.RetimeError, match="needs the game install"):
        T.build_retime(_spec(), "t", blob=two_clock_container(), game_root=None)


def test_of_two_identical_wait_lines_the_anchor_is_the_one_whose_span_covers_the_boundary(tmp_path):
    """Found by its SPAN, never by its text: both lines read ``Wait: Time=56``."""
    seq = "Wait: Time=56\nMarker: Name=between\nWait: Time=56\nWait: Time=7\n"
    game = _fake_install(tmp_path, seq=seq)
    first = T.text_edit(game, 999, 10, 5)
    assert (first.anchor.index, first.anchor.line_no, first.anchor.start, first.anchor.end) == \
        (0, 0, 0, 56)
    assert first.data == b"Wait: Time=61\nMarker: Name=between\nWait: Time=56\nWait: Time=7\n"
    second = T.text_edit(game, 999, 60, 5)
    assert (second.anchor.index, second.anchor.line_no, second.anchor.start, second.anchor.end) == \
        (1, 2, 56, 112)
    assert second.data == b"Wait: Time=56\nMarker: Name=between\nWait: Time=61\nWait: Time=7\n"
    # a span is half-open: tick 56 belongs to the second line, not the first
    assert T.text_edit(game, 999, 55, 5).anchor.index == 0
    assert T.text_edit(game, 999, 56, 5).anchor.index == 1


def test_a_boundary_past_the_end_of_the_script_is_refused(tmp_path):
    game = _fake_install(tmp_path)                             # the script ends at tick 35
    assert T.text_edit(game, 999, 34, 5).anchor.index == 2
    with pytest.raises(T.RetimeError, match="expected exactly one `Wait: Time=` line") as e:
        T.text_edit(game, 999, 35, 5)
    assert "found 0" in str(e.value)


def test_the_text_edit_rewrites_the_number_and_nothing_else_on_its_line(tmp_path):
    seq = "Wait: Time=10\r\n  Wait : Time = 20\r\nWait: Time=5\r\n"
    t = T.text_edit(_fake_install(tmp_path, seq=seq), 999, T0 + 1, 5)
    assert t.data == b"Wait: Time=10\r\n  Wait : Time = 25\r\nWait: Time=5\r\n"


def test_the_text_wait_may_not_shrink_to_zero_or_below(tmp_path):
    game = _fake_install(tmp_path, seq="Wait: Time=10\nWait: Time=2\nWait: Time=5\n")
    assert T.text_edit(game, 999, 11, -1).new_time == 1
    for n in (-2, -3):
        with pytest.raises(T.RetimeError, match="may not take a Wait to zero or below"):
            T.text_edit(game, 999, 11, n)


def test_a_caster_script_that_passes_the_boundary_is_refused_unless_acknowledged(tmp_path):
    blob = two_clock_container()
    game = _fake_install(tmp_path, player=PLAYER_PAST)
    with pytest.raises(T.RetimeError, match="TIMED BEATS AFTER THE BOUNDARY") as e:
        _build(blob, game)
    assert "PlayerSequence.seq" in str(e.value) and "acknowledge_uncoretimed = true" in str(e.value)
    with pytest.raises(T.RetimeError, match="TIMED BEATS AFTER THE BOUNDARY"):
        _build(blob, game, text={"acknowledge_uncoretimed": False})

    b = _build(blob, game, text={"acknowledge_uncoretimed": True})
    assert b.ok, _failed(b)
    assert b.player.needs_retime and b.player.acknowledged and b.player.ok
    assert (b.player.n_wait_lines, b.player.max_tick, b.player.boundary) == (2, 17, T0 + 1)
    assert "acknowledge_uncoretimed" in "\n".join(T.describe(b))
    # the caster's script is audited, never written: the build carries one text override, not two
    assert b.text.dest_rel.endswith("/Sequence.seq")


def test_a_caster_script_that_stops_short_of_the_boundary_is_audited_and_left_alone(tmp_path):
    b = _build(two_clock_container(), _fake_install(tmp_path, player=PLAYER_SHORT))
    assert b.ok, _failed(b)
    assert not b.player.needs_retime and not b.player.acknowledged and b.player.ok
    assert (b.player.n_wait_lines, b.player.max_tick) == (1, 8)
    assert b.player.sha == _sha(PLAYER_SHORT.encode("utf-8"))


@pytest.mark.parametrize("key, value, needle", [
    ("expect_sha256", "0" * 64, "Sequence.seq"),
    ("expect_player_sha256", "0" * 64, "PlayerSequence.seq"),
    ("expect_wait_index", 0, "#1"),
    ("expect_wait_time", 19, "Time=20"),
])
def test_a_wrong_text_guard_is_refused(tmp_path, key, value, needle):
    blob = two_clock_container()
    game = _fake_install(tmp_path, player=PLAYER_SHORT)
    right = {"expect_sha256": _sha(SEQ_TEXT.encode("utf-8")),
             "expect_player_sha256": _sha(PLAYER_SHORT.encode("utf-8")),
             "expect_wait_index": 1, "expect_wait_time": 20}
    assert _build(blob, game, text=right).ok
    with pytest.raises(T.RetimeError) as e:
        _build(blob, game, text={**right, key: value})
    assert needle in str(e.value) and str(value) in str(e.value)


# ============================================================ (10) the [retime.expect] guards
RIGHT_GUARDS = {"threshold": T0, "beat": T0 + 1, "cut_tick": T0, "lead": -1,
                "wait_offset": SEQ_AT + 8, "wait_time": T0, "shots": "A", "frame_words": 2}


def test_the_right_guards_build(tmp_path):
    assert set(RIGHT_GUARDS) <= T._EXPECT_KEYS
    assert _build(two_clock_container(), _fake_install(tmp_path), expect=RIGHT_GUARDS).ok


@pytest.mark.parametrize("key, wrong", [
    ("cut_tick", T0 - 1), ("threshold", T0 + 1), ("frame_words", 3),
    ("beat", T0 + 2), ("lead", 0), ("wait_offset", SEQ_AT + 9), ("wait_time", T0 + 1),
    ("shots", "AB"),
])
def test_a_wrong_guard_is_refused_and_names_the_key(tmp_path, key, wrong):
    """A guard is what the derivation must FIND, not an instruction: one wrong number refuses."""
    with pytest.raises(T.RetimeError, match=r"\[retime\.expect\]\.%s\b" % key) as e:
        _build(two_clock_container(), _fake_install(tmp_path), expect={**RIGHT_GUARDS, key: wrong})
    assert repr(wrong) in str(e.value) and repr(RIGHT_GUARDS[key]) in str(e.value)


# ============================================================ THE ENGINE RECORD
# Every byte-level gate can pass on a phase the game's own effect engine then breaks, so a length is
# built without question only when a CLEAN run of the phase AT THAT LENGTH is on record.  No
# synthetic phase has any run on record.
def test_a_phase_with_no_engine_run_on_record_is_refused_without_the_acknowledgement(tmp_path):
    blob, game = two_clock_container(), _fake_install(tmp_path)
    assert not [k for k in T.ENGINE_RECORD if k[0] == 999]
    for spec in (_spec(engine=False), _spec(engine=False, acknowledge_engine_record=False)):
        with pytest.raises(T.RetimeError, match="ENGINE RECORD") as e:
            T.build_retime(spec, "t", blob=blob, game_root=game)
        assert re.search(r"no run of this phase .* is on record", str(e.value))
        assert "acknowledge_engine_record = true" in str(e.value)
        assert "ef999:c0 state 0" in str(e.value)
    # the identity is not exempt: a scaffold must not look buildable by saying nothing
    with pytest.raises(T.RetimeError, match="ENGINE RECORD"):
        T.build_retime(_spec(0, engine=False), "t", blob=blob, game_root=game)


def test_with_the_acknowledgement_it_builds_and_the_report_carries_the_record(tmp_path):
    b = _build(two_clock_container(), _fake_install(tmp_path))
    assert b.ok, _failed(b)
    assert b.engine is None and "on record" in b.engine_said
    text = "\n".join(T.describe(b))
    assert "ENGINE RECORD" in text and "acknowledge_engine_record = true" in text
    assert re.search(r"no run of this phase", text)


def test_a_length_that_ran_clean_on_the_engine_needs_no_acknowledgement(tmp_path, monkeypatch):
    blob, game = two_clock_container(), _fake_install(tmp_path)
    run = _plant_record(monkeypatch, blob, clean=(5,), not_clean=(3,), period=5,
                        said="Planted-statement-7f3.")
    b = T.build_retime(_spec(5, engine=False), "t", blob=blob, game_root=game)
    assert b.ok, _failed(b)
    assert b.engine is run
    text = "\n".join(T.describe(b))
    assert "Planted-statement-7f3." in text and "acknowledge_engine_record" not in text
    assert "+5 was run on the engine and ran clean" in text
    # the identity a scaffold is written at builds too, for a phase with a clean length on record
    assert T.build_retime(_spec(0, engine=False), "t", blob=blob, game_root=game).changed_offsets == []


def test_a_length_that_was_not_run_is_judged_by_the_records_rule_and_says_so(tmp_path, monkeypatch):
    """Ark's phase is clean when the length is a multiple of 8, and nobody ran +16.  The rule lets
    +16 through and the report says it was NOT run; +12 (run, not clean) and +20 (not run, not a
    multiple) are refused, and so is +32, a multiple of 8 OUTSIDE the lengths that ran clean."""
    blob, game = two_clock_container(), _fake_install(tmp_path)
    _plant_record(monkeypatch, blob, clean=(8, 24), not_clean=(12,), period=8)
    b = T.build_retime(_spec(16, engine=False), "t", blob=blob, game_root=game)
    assert b.ok, _failed(b)
    text = "\n".join(T.describe(b))
    assert "+16 was NOT run on the engine" in text and "multiple of 8" in text
    assert "acknowledge_engine_record = true" not in text
    for n, why in ((12, "ran NOT clean"), (20, "NOT run on the engine"),
                   (32, "outside the lengths run")):
        with pytest.raises(T.RetimeError, match="ENGINE RECORD") as e:
            T.build_retime(_spec(n, engine=False), "t", blob=blob, game_root=game)
        assert why in str(e.value)


@pytest.mark.parametrize("ticks, why", [(3, "ran NOT clean"), (4, "NOT run on the engine")],
                         ids=["ran-not-clean", "not-run-and-the-rule-says-no"])
def test_a_length_that_did_not_run_clean_is_refused_even_on_a_phase_that_has_a_clean_one(
        tmp_path, monkeypatch, ticks, why):
    """CLEAN CAN BE A PROPERTY OF A LENGTH, not of a phase: +5 ran clean here, +3 ran and was not,
    and +4 was never run and is not a multiple of the rule's 5.  Each is its own answer."""
    blob, game = two_clock_container(), _fake_install(tmp_path)
    _plant_record(monkeypatch, blob, clean=(5,), not_clean=(3,), period=5,
                  said="Planted-statement-7f3.")
    with pytest.raises(T.RetimeError, match="ENGINE RECORD") as e:
        T.build_retime(_spec(ticks, engine=False), "t", blob=blob, game_root=game)
    assert why in str(e.value) and "Planted-statement-7f3." in str(e.value)
    assert "acknowledge_engine_record = true" in str(e.value)
    b = _build(blob, game, ticks=ticks)                          # acknowledged: it builds
    assert b.ok, _failed(b)
    assert "acknowledge_engine_record = true" in "\n".join(T.describe(b))


def test_an_engine_record_belongs_to_one_phase_not_to_the_effect(tmp_path, monkeypatch):
    """A three-state machine whose state 1 is retimable too (it ends at tick 16, its keyframe at
    local 15 is tick 14, and a WAIT ends there).  State 0 has runs on record; state 1 has none."""
    game = _fake_install(tmp_path)
    blob3 = one_machine(ops=[(RUN, 0, 0), (CAM, 0, 0), (WAIT, 0, T0), (WAIT, 0, 4)],
                        cases=[(1, T0), (2, 4), (2, 4)])
    _plant_record(monkeypatch, blob3)
    assert T.build_retime(_spec(engine=False), "t", blob=blob3, game_root=game).ok
    with pytest.raises(T.RetimeError, match="ENGINE RECORD") as e:
        T.build_retime(_spec(engine=False, state=1), "t", blob=blob3, game_root=game)
    assert "ef999:c0 state 1" in str(e.value)
    assert _build(blob3, game, state=1).ok


def test_a_phase_with_no_clean_length_on_record_is_refused_with_the_records_own_statement(
        tmp_path, monkeypatch):
    blob, game = two_clock_container(), _fake_install(tmp_path)
    _plant_record(monkeypatch, blob, clean=(), not_clean=(5, 7), said="Planted-statement-91c.")
    for ticks in (5, 0):                           # no clean length: the identity is not exempt
        with pytest.raises(T.RetimeError, match="ENGINE RECORD") as e:
            T.build_retime(_spec(ticks, engine=False), "t", blob=blob, game_root=game)
        assert "Planted-statement-91c." in str(e.value)
        assert "acknowledge_engine_record = true" in str(e.value)
    b = _build(blob, game)
    assert b.ok, _failed(b)
    assert b.engine is not None and not b.engine.clean
    text = "\n".join(T.describe(b))
    assert "Planted-statement-91c." in text and "acknowledge_engine_record = true" in text


def test_a_record_made_on_another_program_does_not_apply_to_this_container(tmp_path, monkeypatch):
    """A row is keyed to the sha256 of the program image it was run on: an effect whose program is
    not that program (a container another lever rewrote, another build of the game) has NO record."""
    blob, game = two_clock_container(), _fake_install(tmp_path)
    _plant_record(monkeypatch, blob, program=b"some other program image")
    with pytest.raises(T.RetimeError, match="ENGINE RECORD") as e:
        T.build_retime(_spec(engine=False), "t", blob=blob, game_root=game)
    assert "does not apply" in str(e.value)
    assert _build(blob, game).engine is None


def test_the_engine_record_carries_hashes_and_statements_never_data():
    assert T.ENGINE_RECORD, "the table is empty"
    for (effect, machine_name, state), run in T.ENGINE_RECORD.items():
        assert isinstance(effect, int) and isinstance(state, int)
        assert re.fullmatch(r"c\d+", machine_name), "keyed by the SHORT image name build_retime looks up"
        assert re.fullmatch(r"[0-9a-f]{64}", run.program_sha256)
        assert run.said.strip()
        ran = tuple(run.clean) + tuple(run.not_clean)
        assert ran and all(isinstance(n, int) and n != 0 for n in ran)
        assert [run.verdict(n) for n in run.clean] == [True] * len(run.clean)
        assert [run.verdict(n) for n in run.not_clean] == [False] * len(run.not_clean)
        assert not run.was_run(max(ran) + 1)
    # every row's runs agree with its own rule
    assert T.check_record() == []
    # Bahamut's entrance ran clean at the length that was cast and at every length run; Ark's phase
    # is clean at multiples of 8; and the phase this table exists for is clean at none
    entrance, ark, second = (T.ENGINE_RECORD[k] for k in ((227, "c0", 0), (381, "c3", 4), (227, "c0", 2)))
    assert 48 in entrance.clean and entrance.period == 1 and not entrance.not_clean
    assert ark.period == 8 and ark.verdict(16) and not ark.verdict(20)
    # Ark at -16 is a multiple of 8 and ran NOT clean: the rule speaks only between the shortest and
    # the longest clean length run, and -16 is below it
    assert -16 in ark.not_clean and not ark.in_span(-16) and not ark.verdict(-24)
    assert not entrance.verdict(max(entrance.clean) + 8), "past the lengths run is not clean"
    assert second.period == 0 and not second.clean and not second.verdict(0)


def test_check_record_catches_a_row_that_contradicts_its_own_rule():
    run = T.EngineRun(clean=(8, 12, 24), not_clean=(16,), period=8, program_sha256="0" * 64,
                      said="x")
    bad = T.check_record({(1, "c0", 0): run})
    assert any("+12 ran clean" in x for x in bad) and any("+16 ran NOT clean" in x for x in bad)
    both = T.EngineRun(clean=(5,), not_clean=(5,), period=1, program_sha256="0" * 64, said="x")
    assert any("both clean and not clean" in x for x in T.check_record({(1, "c0", 0): both}))


# ============================================================ (11) stage, verify, revert
def _staged(tmp_path, **kw):
    b = _build(two_clock_container(), _fake_install(tmp_path), **kw)
    assert b.ok, _failed(b)
    mod = tmp_path / "mod"
    return b, mod, T.stage(b, mod_root=mod, work_dir=tmp_path / "work", game_root=tmp_path / "GAME")


def test_stage_writes_the_extensionless_container_and_the_text_override(tmp_path):
    b, mod, out = _staged(tmp_path)
    container = mod / "FF9_Data" / "SpecialEffects" / "ef999"
    text = mod / "StreamingAssets" / "Data" / "SpecialEffects" / "ef999" / "Sequence.seq"
    assert container.suffix == "" and container.read_bytes() == b.patched
    assert text.read_bytes() == b.text.data
    assert sorted(_manifest(mod)) == ["FF9_Data/SpecialEffects/ef999",
                                      "StreamingAssets/Data/SpecialEffects/ef999/Sequence.seq"]
    assert Path(out["dest"]) == container.resolve() and Path(out["text_dest"]) == text.resolve()
    assert out["sha256"] == b.sha_out and out["text_sha256"] == b.text.new_sha
    assert out["bytes"] == len(b.patched)
    # ONE ledger owns both writes, so ONE revert script puts both back -- outside the mod folder
    script = Path(out["revert_script"])
    assert script.parent == (tmp_path / "work").resolve() and script.is_file()
    assert script.name == "%s_999.py" % T.DEPLOY_REVERT_PREFIX
    # the unprogrammed container is a proof artifact: it is never written anywhere
    assert _sha(b.unprogrammed) not in set(_manifest(tmp_path).values())


def test_a_staged_tree_and_a_live_deploy_name_their_revert_scripts_apart(tmp_path):
    b = _build(two_clock_container(), _fake_install(tmp_path))
    work = tmp_path / "work"
    live = T.stage(b, mod_root=tmp_path / "MOD", work_dir=work)
    was = Path(live["revert_script"]).read_bytes()
    local = T.stage(b, mod_root=work / "mod", work_dir=work, revert_prefix=T.STAGED_REVERT_PREFIX)
    assert T.STAGED_REVERT_PREFIX != T.DEPLOY_REVERT_PREFIX
    assert local["revert_script"] != live["revert_script"]
    assert Path(live["revert_script"]).read_bytes() == was


def test_verify_passes_on_what_was_just_staged(tmp_path):
    b, mod, _out = _staged(tmp_path)
    res = T.verify(b, mod_root=mod)
    assert res["ok"]
    assert [(what, sha, why) for what, _path, sha, why in res["files"]] == [
        ("container", b.sha_out, "matches the rebuild"),
        ("text sequence", b.text.new_sha, "matches the rebuild")]


@pytest.mark.parametrize("which", ["container", "text sequence"])
def test_verify_fails_and_names_the_file_after_one_byte_of_it_is_changed(tmp_path, which):
    b, mod, out = _staged(tmp_path)
    victim = Path(out["dest"] if which == "container" else out["text_dest"])
    raw = bytearray(victim.read_bytes())
    raw[len(raw) // 2] ^= 0x01
    victim.write_bytes(bytes(raw))
    res = T.verify(b, mod_root=mod)
    assert not res["ok"]
    verdict = {what: (Path(path), why) for what, path, _sha256, why in res["files"]}
    assert sorted(verdict) == ["container", "text sequence"]
    for what, (path, why) in verdict.items():
        if what == which:
            assert path == victim and "DIVERGES" in why
        else:
            assert path != victim and why == "matches the rebuild"


def test_verify_says_nothing_is_staged_in_an_empty_folder(tmp_path):
    b = _build(two_clock_container(), _fake_install(tmp_path))
    res = T.verify(b, mod_root=tmp_path / "never-staged")
    assert not res["ok"]
    assert [(what, sha, why) for what, _p, sha, why in res["files"]] == [
        ("container", None, "nothing staged here"), ("text sequence", None, "nothing staged here")]


@pytest.mark.parametrize("seed_existing", [False, True], ids=["fresh-folder", "over-an-override"])
def test_the_revert_script_restores_the_folder_exactly(tmp_path, seed_existing):
    """Run as a SUBPROCESS, the way ``summon-retime revert`` runs it: the script is the offline
    handoff artifact, stdlib only.  A file the stage CREATED is deleted; one it REPLACED comes back
    byte for byte; a bystander is never touched."""
    mod = tmp_path / "mod"
    container = mod / "FF9_Data" / "SpecialEffects" / "ef999"
    text = mod / "StreamingAssets" / "Data" / "SpecialEffects" / "ef999" / "Sequence.seq"
    (mod / "FF9_Data" / "SpecialEffects").mkdir(parents=True)
    (mod / "FF9_Data" / "SpecialEffects" / "ef998").write_bytes(b"a bystander override")
    if seed_existing:
        container.write_bytes(b"an earlier container override that must come back untouched")
        text.parent.mkdir(parents=True)
        text.write_bytes(b"Wait: Time=3\nMarker: Name=an-earlier-text-override\n")
    before = _manifest(mod)

    b, _mod, out = _staged(tmp_path)
    assert container.read_bytes() == b.patched and text.read_bytes() == b.text.data
    assert T.verify(b, mod_root=mod)["ok"]
    assert _manifest(mod) != before

    p = subprocess.run([sys.executable, out["revert_script"]], capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    assert _manifest(mod) == before
    assert container.exists() == text.exists() == seed_existing
    assert not T.verify(b, mod_root=mod)["ok"]

    # a second revert is idempotent
    p = subprocess.run([sys.executable, out["revert_script"]], capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    assert _manifest(mod) == before


# ============================================================ (12) what stage refuses
def test_stage_refuses_a_build_whose_self_check_failed(tmp_path):
    b = _build(two_clock_container(), _fake_install(tmp_path))
    b.checks.append(T.Check(False, "a gate that failed", "by hand, in this test"))
    assert not b.ok
    with pytest.raises(T.RetimeError, match="refusing to stage: the self-check failed"):
        T.stage(b, mod_root=tmp_path / "mod", work_dir=tmp_path / "work")
    assert not (tmp_path / "mod").exists() and not (tmp_path / "work").exists()


def test_stage_refuses_a_destination_inside_a_git_checkout(tmp_path):
    """No stock-derived byte lands anywhere committable -- by ANCESTRY, a ``.git`` directory (a clone)
    or a ``.git`` file (a worktree) alike, for the mod root and for the work dir."""
    b = _build(two_clock_container(), _fake_install(tmp_path))
    (tmp_path / "clone" / ".git").mkdir(parents=True)
    (tmp_path / "wt").mkdir()
    (tmp_path / "wt" / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
    for mod, work in ((tmp_path / "clone" / "out" / "mod", tmp_path / "work"),
                      (tmp_path / "wt" / "mod", tmp_path / "work"),
                      (tmp_path / "mod", tmp_path / "clone" / "work")):
        with pytest.raises(R.RescoreError, match="under the repo"):
            T.stage(b, mod_root=mod, work_dir=work)
    assert not (tmp_path / "mod").exists() and not (tmp_path / "work").exists()
    assert sorted(_manifest(tmp_path / "clone")) == [] and sorted(_manifest(tmp_path / "wt")) == [".git"]
    # ... and the real tree this test lives in
    with pytest.raises(R.RescoreError, match="under the repo"):
        T.stage(b, mod_root=Path(__file__).resolve().parent / "scratch-out" / "mod",
                work_dir=tmp_path / "work")


def test_stage_refuses_the_install_unless_explicitly_allowed(tmp_path):
    game = _fake_install(tmp_path)
    b = _build(two_clock_container(), game)
    with pytest.raises(R.RescoreError, match="inside the game install"):
        T.stage(b, mod_root=game / "FF9CustomMap", work_dir=tmp_path / "work", game_root=game)
    assert not (game / "FF9CustomMap").exists()
    out = T.stage(b, mod_root=game / "FF9CustomMap", work_dir=tmp_path / "work", game_root=game,
                  allow_install=True)
    assert Path(out["dest"]).read_bytes() == b.patched


def test_the_deploy_posture_refuses_a_mod_folder_that_carries_a_modfilelist(tmp_path):
    b = _build(two_clock_container(), _fake_install(tmp_path))
    mod = tmp_path / "MOD"
    mod.mkdir()
    (mod / "ModFileList.txt").write_text("something/else\n", encoding="utf-8")
    before = _manifest(mod)
    with pytest.raises(T.RetimeError, match="ModFileList.txt"):
        T.stage(b, mod_root=mod, work_dir=tmp_path / "work", refuse_modfilelist=True)
    assert _manifest(mod) == before


# ============================================================ (13) the scaffold
_ACK_LINE = re.compile(r"^\s*(acknowledge_\w+)\s*=\s*(\w+)", re.M)


def _ack_table(spec, key):
    """The table of a parsed spec that an acknowledgement key lives in."""
    return spec["retime"]["text"] if key == "acknowledge_uncoretimed" else spec["retime"]


def test_the_scaffold_of_a_synthetic_phase_parses_and_is_the_identity_once_the_engine_record_is_acknowledged(
        tmp_path):
    blob, game = two_clock_container(), _fake_install(tmp_path)
    text = T.scaffold_text(blob, 999, "c0", 0, game)
    # no run of this phase is on record: the scaffold SAYS so, in comment lines, and pre-seeds the
    # key false -- it states the risk and does not decide it
    assert dict(_ACK_LINE.findall(text)) == {"acknowledge_engine_record": "false"}
    assert re.search(r"(?m)^#.*ENGINE RECORD", text) and re.search(r"(?m)^#.*on record", text)
    spec = tomllib.loads(text)
    assert T.check_spec(spec) is spec
    r = spec["retime"]
    assert (r["effect"], r["machine"], r["state"], r["ticks"]) == (999, "c0", 0, 0)
    assert r["acknowledge_engine_record"] is False
    assert r["expect_sha256"] == _sha(blob)
    assert r["text"]["expect_sha256"] == _sha(SEQ_TEXT.encode("utf-8"))
    assert (r["text"]["expect_wait_index"], r["text"]["expect_wait_time"]) == (1, 20)
    # every guard it wrote is one this file can derive by hand
    assert r["expect"] and all(RIGHT_GUARDS[k] == v for k, v in r["expect"].items())

    # as written it does not build ...
    with pytest.raises(T.RetimeError, match="acknowledge_engine_record"):
        T.build_retime(spec, "scaffold", blob=blob, game_root=game)
    # ... and with that ONE line true it is the identity
    r["acknowledge_engine_record"] = True
    b = T.build_retime(spec, "scaffold", blob=blob, game_root=game)
    assert b.ok and b.changed_offsets == [] and b.patched == blob
    assert b.text.data == SEQ_TEXT.encode("utf-8")
    assert b.guard == "the spec's expect_sha256"

    # ... and a working spec: move `ticks`, and nothing else, and it builds
    r["ticks"] = 5
    moved = T.build_retime(spec, "scaffold", blob=blob, game_root=game)
    assert moved.ok and len(moved.changed_offsets) == 4


def test_the_scaffold_survives_the_file_reader(tmp_path):
    blob, game = two_clock_container(), _fake_install(tmp_path)
    path = tmp_path / "ef999_retime.toml"
    text = T.scaffold_text(blob, 999, "c0", 0, game)
    path.write_text(text.replace("acknowledge_engine_record = false",
                                 "acknowledge_engine_record = true"), encoding="utf-8", newline="\n")
    b = T.build_retime(T.load_spec(path), str(path), blob=blob, game_root=game)
    assert b.ok and b.changed_offsets == []


@pytest.mark.parametrize("record", ["no-run-on-record", "a-clean-run-on-record"])
@pytest.mark.parametrize("which, own", [
    ("plain", None),
    ("dynamic", "acknowledge_dynamic_ops"),
    ("unread", "acknowledge_unread_programs"),
    ("player", "acknowledge_uncoretimed"),
])
def test_the_scaffold_carries_an_acknowledgement_line_only_for_what_the_phase_needs(
        tmp_path, monkeypatch, which, own, record):
    """Pre-seeded ``false``, never ``true``.  A key is there exactly when the phase needs it, the
    spec refuses while ANY of them is unstated, and with all of them stated it is the identity."""
    blob = {"plain": two_clock_container, "dynamic": dynamic_before_the_cut,
            "unread": unread_with_no_lock_pair, "player": two_clock_container}[which]()
    game = _fake_install(tmp_path, player=PLAYER_PAST if which == "player" else None)
    want = {own} if own else set()
    if record == "a-clean-run-on-record":
        _plant_record(monkeypatch, blob, said="CLEAN. Planted-statement-c41.")
    else:
        want.add("acknowledge_engine_record")

    text = T.scaffold_text(blob, 999, "c0", 0, game)
    assert dict(_ACK_LINE.findall(text)) == {k: "false" for k in want}
    # the record's own statement is in the scaffold either way, as a comment
    assert re.search(r"(?m)^#.*(Planted-statement-c41\.|on record)", text)

    for missing in sorted(want):                               # every key but one stated: refused
        spec = T.check_spec(tomllib.loads(text))
        for k in want - {missing}:
            _ack_table(spec, k)[k] = True
        with pytest.raises(T.RetimeError) as e:
            T.build_retime(spec, "scaffold", blob=blob, game_root=game)
        assert missing in str(e.value), "the refusal must name the key still unstated"

    spec = T.check_spec(tomllib.loads(text))
    for k in want:
        assert _ack_table(spec, k)[k] is False
        _ack_table(spec, k)[k] = True
    b = T.build_retime(spec, "scaffold", blob=blob, game_root=game)
    assert b.ok and b.changed_offsets == []


def test_the_scaffold_refuses_a_phase_that_cannot_be_the_cut(tmp_path):
    with pytest.raises(T.RetimeError, match="no boundary to move"):
        T.scaffold_text(two_clock_container(), 999, "c0", 1, _fake_install(tmp_path))


# ============================================================ the read-out: retimable / clocks
def test_a_phase_that_builds_with_no_clean_engine_run_on_record_is_not_retimable(tmp_path,
                                                                               monkeypatch):
    """RETIMABLE is two things: the builder made a real build with every gate passing, AND a clean
    run on the game's own effect engine is on record.  The first without the second is a "no"."""
    game = _fake_install(tmp_path)
    blob = two_clock_container()
    assert _build(blob, game, ticks=T.VERDICT_PROBE_N).ok        # it builds ...
    ok, why, acks = T.retimable(blob, 999, "c0", 0, game)       # ... and that is not a yes
    assert not ok and acks == []
    assert "engine record" in why and re.search(r"no run of this phase .* is on record", why)

    # runs on record, none of them clean: still a no, with the record's own statement
    _plant_record(monkeypatch, blob, clean=(), not_clean=(1, 5), said="Planted-statement-2ab.")
    ok, why, _acks = T.retimable(blob, 999, "c0", 0, game)
    assert not ok and "Planted-statement-2ab." in why

    # one clean length on record: a yes (which lengths is the row's business, and `plan`'s)
    _plant_record(monkeypatch, blob, clean=(5,), not_clean=(1,), period=5)
    assert T.retimable(blob, 999, "c0", 0, game) == (True, "", [])


def test_retimable_is_the_builders_own_answer(tmp_path, monkeypatch):
    game = _fake_install(tmp_path)
    blob = two_clock_container()
    _plant_record(monkeypatch, blob)
    assert T.retimable(blob, 999, "c0", 0, game) == (True, "", [])
    ok, why, acks = T.retimable(blob, 999, "c0", 1, game)
    assert not ok and "no boundary to move" in why and acks == []
    # no install: not probed, and never a guess
    ok, why, acks = T.retimable(blob, 999, "c0", 0, None)
    assert not ok and "not probed" in why
    # a gate that fails at +1 is a "no", with the gate's name -- a clean record does not outvote it
    late = unread_with_a_lock_pair("before")
    _plant_record(monkeypatch, late)
    ok, why, _acks = T.retimable(late, 999, "c0", 0, game)
    assert not ok and "self-check" in why and "lead is kept" in why


def test_retimable_lists_the_acknowledgements_a_phase_would_need(tmp_path, monkeypatch):
    game = _fake_install(tmp_path, player=PLAYER_PAST)
    _plant_record(monkeypatch, dynamic_before_the_cut())        # every fixture's c0 is one program
    assert _program_image(dynamic_before_the_cut()) == _program_image(unread_with_no_lock_pair())
    ok, _why, acks = T.retimable(dynamic_before_the_cut(), 999, "c0", 0, game)
    assert ok and [a.split()[0] for a in acks] == ["acknowledge_dynamic_ops",
                                                   "acknowledge_uncoretimed"]
    ok, _why, acks = T.retimable(unread_with_no_lock_pair(), 999, "c0", 0, game)
    assert ok and [a.split()[0] for a in acks] == ["acknowledge_unread_programs",
                                                   "acknowledge_uncoretimed"]


def _verdict_rows(lines):
    """``{(image, state): the verdict text}`` from the VERDICT block of a clocks read-out."""
    at = next(i for i, ln in enumerate(lines) if "VERDICT PER BOUNDARY" in ln)
    rows = {}
    for ln in lines[at + 1:]:
        m = re.match(r"\s*(ef\d+:c\d+)\s+state\s+(\d+)\s*:\s*(.*)", ln)
        if m:
            rows[(m.group(1), int(m.group(2)))] = m.group(3)
    return rows


def test_clocks_says_no_with_the_engine_records_reason_for_a_phase_that_only_builds(tmp_path):
    lines = T.clocks_lines(two_clock_container(), 999, _fake_install(tmp_path))
    rows = _verdict_rows(lines)
    assert sorted(rows) == [("ef999:c0", 0), ("ef999:c2", 0)]
    row = rows[("ef999:c0", 0)]
    assert row.startswith("no") and "RETIMABLE" not in row
    assert "engine record" in row and re.search(r"no run of this phase .* is on record", row)
    # the second machine's own boundary has no span before its camera event: a "no" of another kind
    assert rows[("ef999:c2", 0)].startswith("no") and "engine record" not in rows[("ef999:c2", 0)]
    assert any("0 of 2 boundaries can be retimed" in ln for ln in lines)


def test_clocks_gives_the_scaffold_command_for_a_phase_with_a_clean_run_on_record(tmp_path,
                                                                                  monkeypatch):
    blob = two_clock_container()
    _plant_record(monkeypatch, blob, clean=(4, 8), not_clean=(3,), period=4)
    lines = T.clocks_lines(blob, 999, _fake_install(tmp_path))
    rows = _verdict_rows(lines)
    assert rows[("ef999:c0", 0)].startswith("RETIMABLE")
    assert "summon-retime scaffold --ef 999 --machine c0 --state 0" in rows[("ef999:c0", 0)]
    assert rows[("ef999:c2", 0)].startswith("no")
    assert any("1 of 2 boundaries can be retimed" in ln for ln in lines)
    # ... and the row says the rule, which lengths ran clean, and which did not
    under = "\n".join(_under_the_row(lines, "ef999:c0"))
    assert "multiple of 4" in under and "+4, +8" in under and "+3" in under


def _under_the_row(lines, image):
    """The lines a clocks read-out prints under one RETIMABLE row, up to the next verdict row."""
    at = next(i for i, ln in enumerate(lines) if "RETIMABLE" in ln and image in ln)
    out = []
    for ln in lines[at + 1:]:
        if not ln.strip() or re.match(r"\s*ef\d+:c\d+\s+state", ln):
            break
        out.append(ln)
    return out


def test_clocks_names_the_acknowledgement_under_the_row_that_needs_it(tmp_path, monkeypatch):
    blob = unread_with_no_lock_pair()
    _plant_record(monkeypatch, blob)
    lines = T.clocks_lines(blob, 999, _fake_install(tmp_path))
    assert any("needs acknowledge_unread_programs" in ln for ln in _under_the_row(lines, "ef999:c0"))


def test_clocks_without_an_install_says_not_probed_instead_of_guessing(tmp_path):
    rows = _verdict_rows(T.clocks_lines(two_clock_container(), 999, None))
    assert rows and all(v.startswith("no") and "not probed" in v for v in rows.values())


# ============================================================ (14) the CLI ladder, end to end
def _cli(*argv) -> int:
    return cli.main(["summon-retime"] + [str(a) for a in argv])


def _cli_world(tmp_path, blob=None, **install):
    """``(the container file, the fake game root, the two flags every sub-verb is given)``."""
    game = _fake_install(tmp_path, **install)
    ef = tmp_path / "ef999.bytes"
    ef.write_bytes(blob or two_clock_container())
    return ef, game, ["--from", ef, "--game", game]


def _set_ticks(spec: Path, n: int) -> None:
    text, k = re.subn(r"(?m)^ticks\s*=\s*-?\d+", "ticks = %d" % n, spec.read_text(encoding="utf-8"))
    assert k == 1
    spec.write_text(text, encoding="utf-8", newline="\n")


def _acknowledge_engine_record(spec: Path) -> None:
    """Flip the ONE line a scaffold of a synthetic phase is written with: ``false`` -> ``true``."""
    text = spec.read_text(encoding="utf-8")
    assert text.count("acknowledge_engine_record = false") == 1
    spec.write_text(text.replace("acknowledge_engine_record = false",
                                 "acknowledge_engine_record = true"), encoding="utf-8", newline="\n")


def _scaffolded(tmp_path, common, ticks=None, acknowledge=True) -> Path:
    spec = tmp_path / "ef999_retime.toml"
    assert _cli("scaffold", "--ef", 999, "--machine", "c0", "--state", 0, "--out", spec,
                *common) == 0
    if acknowledge:
        _acknowledge_engine_record(spec)
    if ticks is not None:
        _set_ticks(spec, ticks)
    return spec


def _rebuilt(spec, ef, game):
    """What the spec builds, through the library -- the bytes the CLI's files are held to."""
    return T.build_retime(T.load_spec(spec), str(spec), blob=ef.read_bytes(), game_root=game)


def test_cli_clocks_says_no_with_the_engine_records_reason_on_the_synthetic_container(tmp_path,
                                                                                    capsys):
    ef, _game, common = _cli_world(tmp_path)
    before = _manifest(tmp_path)
    assert _cli("clocks", "--ef", 999, *common) == 0
    out = capsys.readouterr().out
    assert str(ef) in out
    row = _verdict_rows(out.splitlines())[("ef999:c0", 0)]
    assert row.startswith("no") and "engine record" in row
    assert "RETIMABLE  ->" not in out
    assert _manifest(tmp_path) == before, "a read-out wrote something"


def test_cli_clocks_prints_a_retimable_row_with_its_scaffold_command(tmp_path, capsys, monkeypatch):
    """The yes row needs a clean engine run on record, so one is planted for the fixture's program:
    +7 ran clean, +3 ran and did not, and nothing else was run."""
    ef, _game, common = _cli_world(tmp_path)
    _plant_record(monkeypatch, ef.read_bytes(), clean=(7,), not_clean=(3,), period=7)
    assert _cli("clocks", "--ef", 999, *common) == 0
    out = capsys.readouterr().out
    row = next(ln for ln in out.splitlines() if "RETIMABLE" in ln and "ef999:c0" in ln)
    assert "summon-retime scaffold --ef 999 --machine c0 --state 0" in row
    # the spec that command writes has no acknowledgement to state, and plans as written ...
    spec = _scaffolded(tmp_path, common, acknowledge=False)
    assert _ACK_LINE.findall(spec.read_text(encoding="utf-8")) == []
    assert _cli("plan", spec, *common) == 0
    # ... and at the length that ran clean; any other length is refused by name
    _set_ticks(spec, 7)
    assert _cli("plan", spec, *common) == 0
    capsys.readouterr()
    for ticks in (3, 6):
        _set_ticks(spec, ticks)
        assert _cli("plan", spec, *common) == 2, ticks
        err = capsys.readouterr().err
        assert "REFUSED" in err and "ENGINE RECORD" in err


def test_cli_scaffold_still_writes_a_spec_for_a_phase_with_no_engine_run_and_plan_refuses_it_as_written(
        tmp_path, capsys):
    """``scaffold`` does not refuse: it writes the ``false`` line, with the reason above it."""
    _ef, _game, common = _cli_world(tmp_path)
    spec = _scaffolded(tmp_path, common, acknowledge=False)
    text = spec.read_text(encoding="utf-8")
    assert dict(_ACK_LINE.findall(text)) == {"acknowledge_engine_record": "false"}
    assert T.load_spec(spec)["retime"]["acknowledge_engine_record"] is False
    capsys.readouterr()
    for verb in ("plan", "build", "deploy"):
        assert _cli(verb, spec, "--out", tmp_path / "stage", "--root", tmp_path / "MOD",
                    *common) == 2, verb
        err = capsys.readouterr().err
        assert "REFUSED" in err and "ENGINE RECORD" in err
        assert "acknowledge_engine_record = true" in err
    assert not (tmp_path / "stage").exists() and not (tmp_path / "MOD").exists()


def test_cli_scaffold_writes_a_spec_that_plans_at_identity_and_again_after_ticks_change(tmp_path,
                                                                                         capsys):
    ef, game, common = _cli_world(tmp_path)
    spec = _scaffolded(tmp_path, common)
    assert T.load_spec(spec)["retime"]["expect_sha256"] == _sha(ef.read_bytes())
    capsys.readouterr()

    before = _manifest(tmp_path)
    assert _cli("plan", spec, *common) == 0
    out = capsys.readouterr().out
    assert "(0 bytes differ)" in out and "plan only -- nothing written" in out
    assert re.search(r"\d+ of \d+ gate\(s\) pass, 1 skipped", out)

    _set_ticks(spec, 7)
    before = {**before, spec.name: _sha(spec.read_bytes())}
    assert _cli("plan", spec, *common) == 0
    out = capsys.readouterr().out
    assert "by +7 ticks" in out and "(4 bytes differ)" in out
    assert _rebuilt(spec, ef, game).sha_out in out
    assert re.search(r"(\d+) of \1 gate\(s\) pass\s*$", out, re.M)
    assert _manifest(tmp_path) == before, "plan wrote something"

    # --brief keeps the verdict and every gate's title
    assert _cli("plan", spec, "--brief", *common) == 0
    assert len(capsys.readouterr().out) < len(out)


def test_cli_scaffold_needs_a_phase_and_never_overwrites_a_spec_without_force(tmp_path, capsys):
    _ef, _game, common = _cli_world(tmp_path)
    assert _cli("scaffold", "--ef", 999, *common) == 2
    assert "--machine and --state" in capsys.readouterr().err
    spec = _scaffolded(tmp_path, common, ticks=7)
    authored = spec.read_bytes()
    assert _cli("scaffold", "--ef", 999, "--machine", "c0", "--state", 0, "--out", spec,
                *common) == 2
    assert "already exists" in capsys.readouterr().err and spec.read_bytes() == authored
    assert _cli("scaffold", "--ef", 999, "--machine", "c0", "--state", 0, "--out", spec, "--force",
                *common) == 0
    assert spec.read_bytes() != authored
    # with no --out the spec is streamed, and it is the same text
    capsys.readouterr()
    assert _cli("scaffold", "--ef", 999, "--machine", "c0", "--state", 0, *common) == 0
    assert capsys.readouterr().out == spec.read_text(encoding="utf-8")


def test_cli_build_stages_under_out_and_verify_reads_it_back(tmp_path, capsys):
    ef, game, common = _cli_world(tmp_path)
    spec = _scaffolded(tmp_path, common, ticks=7)
    stage = tmp_path / "stage"
    assert _cli("build", spec, "--out", stage, *common) == 0
    assert "STAGED" in capsys.readouterr().out
    b = _rebuilt(spec, ef, game)
    container = stage / "mod" / "FF9_Data" / "SpecialEffects" / "ef999"
    text = stage / "mod" / "StreamingAssets" / "Data" / "SpecialEffects" / "ef999" / "Sequence.seq"
    assert container.read_bytes() == b.patched and text.read_bytes() == b.text.data
    assert sorted(_manifest(stage)) == [
        "mod/FF9_Data/SpecialEffects/ef999",
        "mod/StreamingAssets/Data/SpecialEffects/ef999/Sequence.seq",
        "%s_999.py" % T.STAGED_REVERT_PREFIX]

    assert _cli("verify", spec, "--out", stage, *common) == 0
    assert "VERIFY  PASS" in capsys.readouterr().out
    text.write_bytes(text.read_bytes().replace(b"Time=27", b"Time=28"))
    assert _cli("verify", spec, "--out", stage, *common) == 1
    out = capsys.readouterr().out
    assert "VERIFY  FAIL" in out and "DIVERGES" in out
    # a build stages a local tree: there is no live deploy here for `revert` to undo
    assert _cli("revert", "--ef", 999, "--out", stage) == 2
    assert "nothing to revert" in capsys.readouterr().err


def test_cli_deploy_dry_run_writes_only_under_the_dry_run_folder(tmp_path, capsys):
    ef, game, common = _cli_world(tmp_path)
    spec = _scaffolded(tmp_path, common, ticks=7)
    stage = tmp_path / "stage"
    before = _manifest(tmp_path)
    assert _cli("deploy", spec, "--dry-run", "--out", stage, *common) == 0
    out = capsys.readouterr().out
    assert "DRY RUN" in out and str(stage / "dry-run") in out
    after = _manifest(tmp_path)
    assert {k: v for k, v in after.items() if k in before} == before
    new = sorted(set(after) - set(before))
    assert new == ["stage/dry-run/mod/FF9_Data/SpecialEffects/ef999",
                   "stage/dry-run/mod/StreamingAssets/Data/SpecialEffects/ef999/Sequence.seq",
                   "stage/dry-run/%s_999.py" % T.DEPLOY_REVERT_PREFIX]
    b = _rebuilt(spec, ef, game)
    assert after[new[0]] == b.sha_out and after[new[1]] == b.text.new_sha
    # the rehearsal can rehearse its revert too -- from ITS root, never the one above it
    assert _cli("revert", "--ef", 999, "--out", stage) == 2
    capsys.readouterr()
    assert _cli("revert", "--ef", 999, "--out", stage / "dry-run") == 0
    assert sorted(set(_manifest(tmp_path)) - set(before)) == [
        "stage/dry-run/%s_999.py" % T.DEPLOY_REVERT_PREFIX,
        "stage/dry-run/%s_999.py.reverted" % T.DEPLOY_REVERT_PREFIX]      # it has run (ledger rule 7)


def test_cli_revert_after_a_deploy_into_a_tmp_mod_folder_restores_it(tmp_path, capsys):
    ef, game, common = _cli_world(tmp_path)
    spec = _scaffolded(tmp_path, common, ticks=7)
    stage, mod = tmp_path / "stage", tmp_path / "MOD"
    container = mod / "FF9_Data" / "SpecialEffects" / "ef999"
    text = mod / "StreamingAssets" / "Data" / "SpecialEffects" / "ef999" / "Sequence.seq"
    container.parent.mkdir(parents=True)
    container.write_bytes(b"an earlier override that must come back untouched")
    (mod / "bystander.txt").write_bytes(b"somebody else's file")
    before = _manifest(mod)

    assert _cli("deploy", spec, "--out", stage, "--root", mod, *common) == 0
    assert "DEPLOYED" in capsys.readouterr().out
    b = _rebuilt(spec, ef, game)
    assert container.read_bytes() == b.patched and text.read_bytes() == b.text.data
    script = stage / ("%s_999.py" % T.DEPLOY_REVERT_PREFIX)
    was = script.read_bytes()

    # a later local build from the same staging root must not replace the live deploy's revert
    assert _cli("build", spec, "--out", stage, *common) == 0
    capsys.readouterr()
    assert script.read_bytes() == was, "a build rewrote the revert script of a LIVE deploy"

    assert _cli("revert", "--ef", 999, "--out", stage) == 0
    assert _manifest(mod) == before
    assert not text.exists()


def test_cli_a_refusal_exits_2_and_a_failed_gate_exits_1_and_neither_stages(tmp_path, capsys):
    blob = unread_with_a_lock_pair("before")
    _ef, _game, common = _cli_world(tmp_path, blob=blob)
    spec = tmp_path / "s.toml"
    lines = ["[retime]", "effect = 999", 'machine = "c0"', "state = 0", "ticks = 5",
             "acknowledge_engine_record = true", ""]
    spec.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    stage = tmp_path / "stage"

    # refused: the second machine is not acknowledged
    for verb in ("plan", "build", "deploy"):
        assert _cli(verb, spec, "--out", stage, "--root", tmp_path / "MOD", *common) == 2
        err = capsys.readouterr().err
        assert "REFUSED" in err and "acknowledge_unread_programs" in err

    # acknowledged: it builds, and a gate FAILS -- exit 1, the failing gate printed whole
    lines.insert(-1, "acknowledge_unread_programs = true")
    spec.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    assert _cli("plan", spec, "--brief", *common) == 1
    out = capsys.readouterr().out
    assert "[XX] every camera-versus-phase lead is kept" in out and "ef999:c2 s1 +0 -> +5" in out
    for verb in ("build", "deploy"):
        assert _cli(verb, spec, "--out", stage, "--root", tmp_path / "MOD", *common) == 1
        assert "REFUSING TO STAGE" in capsys.readouterr().err
    assert not stage.exists() and not (tmp_path / "MOD").exists()


def test_cli_a_from_file_that_is_not_the_one_the_spec_was_scaffolded_on_is_refused(tmp_path, capsys):
    ef, _game, common = _cli_world(tmp_path)
    spec = _scaffolded(tmp_path, common, ticks=7)
    other = tmp_path / "other.bytes"
    raw = bytearray(ef.read_bytes())
    raw[-1] ^= 0x01                                             # one byte of sector padding
    other.write_bytes(bytes(raw))
    capsys.readouterr()
    assert _cli("plan", spec, "--from", other, "--game", common[-1]) == 2
    err = capsys.readouterr().err
    assert "REFUSED" in err and "--from" in err and str(other) in err
    assert _sha(ef.read_bytes()) in err and _sha(bytes(raw)) in err and "expect_sha256" in err


def test_cli_without_an_install_clocks_still_reads_and_every_building_verb_refuses(tmp_path, capsys):
    """The outer text clock is read from the install.  ``clocks`` says it was not probed; a build is
    refused -- and neither goes looking for the machine's own game."""
    ef, _game, common = _cli_world(tmp_path)
    spec = _scaffolded(tmp_path, common, ticks=7)
    capsys.readouterr()
    assert _cli("clocks", "--ef", 999, "--from", ef) == 0
    out = capsys.readouterr().out
    assert "not probed" in out and "RETIMABLE  ->" not in out
    for verb in ("plan", "build", "verify", "deploy"):
        assert _cli(verb, spec, "--from", ef, "--out", tmp_path / "stage") == 2, verb
        assert "REFUSED" in capsys.readouterr().err
    assert not (tmp_path / "stage").exists()
    # a --game folder that does not exist is not quietly replaced by an auto-detected one
    assert _cli("plan", spec, "--from", ef, "--game", tmp_path / "no-such-game") == 2
    assert "REFUSED" in capsys.readouterr().err


# ============================================================ (15) nothing to retime
@pytest.mark.parametrize("kind", ["no-program", "linear-program"])
def test_cli_clocks_on_a_container_with_no_state_machine_says_there_is_nothing_to_retime(
        tmp_path, capsys, kind):
    if kind == "no-program":                       # cameras only: no program image at all
        blob = synth([b"\xaa" * 8, camera_block([[_plain(1), _plain(11)]]), b"\xbb" * 8],
                     [(WAIT, 0, 10), (CAM, 1, 0), (WAIT, 0, 20)])
        said = "no effect program"
    else:                                          # a program with no switch in it
        blob = _container([(RUN, 0, 0), (WAIT, 0, T0)],
                          {0: [(3, image([addiu(SP, SP, -16), jr(RA),
                                          addiu(SP, SP, 16)]).payload)]})
        said = "ef999:c0"
    lines = T.clocks_lines(blob, 999, None)
    assert "NOTHING TO RETIME" in lines[0] and any(said in ln for ln in lines)

    _ef, _game, common = _cli_world(tmp_path, blob=blob)
    assert _cli("clocks", "--ef", 999, *common) == 0
    out = capsys.readouterr().out
    assert "NOTHING TO RETIME" in out and said in out and "RETIMABLE" not in out
    # ... and asking for a scaffold of it is a refusal, not a traceback
    assert _cli("scaffold", "--ef", 999, "--machine", "c0", "--state", 0, *common) == 2
    assert "REFUSED" in capsys.readouterr().err


# ============================================================ (16) INSTALL-GATED ACCEPTANCE
# Bahamut's entrance, +48 ticks: the kit must rebuild the container that was CAST IN GAME, byte for
# byte, from a five-line spec.  Pinned by hash, not by "it built".
@pytest.fixture(scope="module")
def ef227_stock():
    """The install's own ef227 -- or a clean skip when this install does not carry it."""
    if REAL_GAME is None:
        pytest.skip("no FF9 install resolvable")
    try:
        blob, _source = R.read_stock_effect(227, REAL_GAME)
    except R.RescoreError as e:
        pytest.skip("this install's ef227 cannot be read: %s" % str(e).splitlines()[0])
    if not REAL_GAME.joinpath(*T.TEXT_SUBPATH.split("/"), "ef227", "Sequence.seq").is_file():
        pytest.skip("this install carries no text Sequence.seq for ef227 (not a Memoria install?)")
    return blob


@needs_install
@needs_unitypy
def test_bahamuts_entrance_at_plus_48_builds_the_container_that_was_cast(ef227_stock):
    """Five lines of spec and NO acknowledgement: this phase has a clean engine run on record."""
    spec = _spec(48, effect=227, engine=False)
    assert sorted(spec["retime"]) == ["effect", "machine", "state", "ticks"]
    b = T.build_retime(spec, "ef227", game=REAL_GAME, game_root=REAL_GAME)
    assert b.orig == ef227_stock and "resources.assets" in b.source
    assert b.sha_in == R.EXPECTED_STOCK_SHA[227] and b.guard == "the registered stock sha256"
    assert b.sha_out == EF227_RETIMED_SHA
    assert len(b.changed_offsets) == 24 and len(b.patched) == len(b.orig)
    assert b.ok, _failed(b)
    assert b.checks and not [c for c in b.checks if c.skipped]
    assert (b.target.image, b.target.state, b.n) == ("ef227:c0", 0, 48)
    assert b.unread == () and b.dynamic == ()
    assert b.engine is T.ENGINE_RECORD[(227, "c0", 0)] and b.engine.clean
    assert b.text.delta == 48 and b.text.new_time == b.text.anchor.time + 48


@needs_install
@needs_unitypy
def test_bahamuts_entrance_at_zero_ticks_changes_no_byte(ef227_stock):
    b = T.build_retime(_spec(0, effect=227, engine=False), "ef227", blob=ef227_stock,
                       game_root=REAL_GAME)
    assert b.changed_offsets == [] and b.patched == ef227_stock
    assert b.sha_out == R.EXPECTED_STOCK_SHA[227]
    assert b.text.new_sha == b.text.stock_sha
    assert b.ok, _failed(b)


@needs_install
@needs_unitypy
def test_bahamuts_c0_state_2_is_refused_on_the_engine_record_unless_acknowledged(ef227_stock):
    """THE PHASE THE TABLE EXISTS FOR.  Every byte-level gate passes on it, and on the game's own
    effect engine the creature leaves the stage -- so the refusal carries the record's own statement,
    and the acknowledged build is green on the bytes while its record still says NOT CLEAN."""
    with pytest.raises(T.RetimeError, match="ENGINE RECORD") as e:
        T.build_retime(_spec(24, effect=227, state=2, engine=False), "ef227", blob=ef227_stock,
                       game_root=REAL_GAME)
    assert "creature" in str(e.value)                           # the record's own statement
    assert "acknowledge_engine_record = true" in str(e.value)

    b = T.build_retime(_spec(24, effect=227, state=2), "ef227", blob=ef227_stock,
                       game_root=REAL_GAME)
    assert b.ok, _failed(b)
    assert b.engine is T.ENGINE_RECORD[(227, "c0", 2)] and not b.engine.clean
    assert "creature" in "\n".join(T.describe(b))
    # ... and the read-out says "no" for it, with the same statement -- it never says RETIMABLE
    ok, why, _acks = T.retimable(ef227_stock, 227, "c0", 2, REAL_GAME)
    assert not ok and "creature" in why
