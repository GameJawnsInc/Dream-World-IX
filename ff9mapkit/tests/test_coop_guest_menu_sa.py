"""[ff9mapkit netsync s179] THE GUEST'S MAIN MENU, RUNG 1 (support abilities) -- THE KIT CORE (studies/field-coop/S168-DESIGN.md decisions
22-30, "Grounding on the new base (s179)" (d), "As built (s179 W1 + review)"): battlewire's s179 twins, fakegame's opt-in `guestmenu_sa`
rung, coop_peer's type-8 ring, section-13 decoder and serve-guest `--intent-at`.

  * THE TWINS (pure): the ring and section-13 codecs against the C# proof's own vectors (codec.ring_roundtrip, ring_refusals,
    ring_cap_boundary, answers_roundtrip, order_13_before_7), the u16 seq, THE LEDGER (once per seq, the epoch start-over, THE GAP SKIP,
    FRESH ADOPTION, OLDER / MALFORMED) with each ledger mutant reddening its row, the gates 1-13 and `check off`, the ring owner (down /
    full / cap / the CAS chain / the epoch draw / the bench release), THE ANSWER READER (resolve, the chain drop, the hold, the host epoch,
    the late window, the deferred re-seat, `intent drop`, the voids) with each reader mutant reddening its row, the words.
  * THE ENGINE PINS, by stage: a clone named by FF9_S179_CLONE carrying the s179 tag, else an s179 patch on this branch's stack, else
    SKIP. Constants, the closed sets, the usage / ack literals, the catch literal's `guestmenu` at BW.GUEST_MENU_SENTINELS_S179 (with
    `sa.buzzes`), AppendGuestMenu's writer order, the proof's tallies DERIVED (520 / 319 after the GM1-CUT fix) -- and the proof's own single-expression rows
    EVALUATED against the twins.
  * THE STAND-IN: one GM1 row per fault; the clean s179 stand-in greens every row and each GUEST_MENU_SA_FAULTS fault reddens ITS row;
    the release set covers every lever (s168's twelve and s179's two) and restarts the bench ring; the key tree is the sentinels'.
  * COOP_PEER: TYPE_RING, the section-13 decoder in describe_frame, serve-guest's intent (sent, re-sent, answered by `through`).
"""
import json
import os
import pathlib
import re
import sys
import tempfile

import pytest

from ._patchstack import msr

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
from harness import battlewire as BW                                   # noqa: E402
from harness import coop_peer as CP                                    # noqa: E402
from harness import fakegame as FG                                     # noqa: E402
from harness.fakegame import FakeGame                                  # noqa: E402

_LIT = re.compile(r'"((?:[^"\\]|\\.)*)"')


# ================================================================================================ THE TWINS (pure)
def _e(seq, before=(), after=(), char=0):
    return BW.gm_ring_entry(seq, char, before, after)


def test_the_s179_constants_and_names():
    assert (BW.TYPE_RING, BW.SECTION_MENU_ANSWERS, BW.GM_APPLY_MASK_SA_SET, BW.GM_POLICY_RUNG1) == (8, 13, 0x01, 0x02)
    assert (BW.GM_RING_CAP, BW.GM_ANS_CAP, BW.GM_HOLD_MS, BW.GM_ANS_LIVE_MS, BW.GM_HOST_LINE_MS) == (4, 8, 3000, 5000, 4000)
    assert BW.GM_SEC13_MAX == 49 and BW.GM_TRAIL_RESERVE_S179 == 479 and BW.gm_trail_reserve_of_s179() == 479
    assert BW.gm_trail_reserve_by_stage(168) == 430 and BW.gm_trail_reserve_by_stage(179) == 479 and BW.gm_trail_reserve_of() == 430
    assert len(BW.SA_RESULT_NAMES) == 16 and BW.sa_result_name(BW.SA_NOT_IN_PARTY) == "not_in_party" and BW.sa_result_name(16) == "result_16"
    assert all(n == n.lower() for n in BW.SA_RESULT_NAMES)                   # D-5: lowercase, the harness's why idiom
    assert [BW.sa_refusal_name(c) for c in (32, 33, 34, 35, -1, 2)] == ["link", "ring_full", "view_only", "no_answer", "unlisted", "stale"]
    assert BW.sa_check_gate_index("allowed") == 5 and BW.sa_check_gate_index("none") == -1 and BW.sa_check_gate_index("x") == -1
    assert BW.sa_check_gates_text(BW.SA_CHECK_ALLOWED) == "9 and 10" and BW.sa_check_gates_text(BW.SA_CHECK_LEARNED) == "11"
    assert BW.OVERLAY_NAME_HOST_MENU == "host_menu" and BW.SESSION_OVERLAY_S179 == ("guest_menu", "host_menu")
    assert BW.ww_overlay_name_s179(30) == "host_menu" and BW.ww_overlay_name_s179(29) == "guest_menu"
    assert BW.GM_REGISTRY["sections"][13] == "the menu answers" and BW.GM_REGISTRY["frame_types"][8] == "the shared ring"


def test_the_seq_rules_wrap_and_seq_before():
    """seq.wrap_65535_to_1 and the review's SaSeqBeforeRule."""
    assert [BW.sa_intake_seq_rule(t) for t in (65535, 0, 7, 65534)] == [1, 1, 8, 65535]
    assert BW.gm_seq_after(1, 65535) and not BW.gm_seq_after(65535, 1) and not BW.gm_seq_after(5, 5)
    assert BW.sa_seq_before_rule(1) == 65535 and BW.sa_seq_before_rule(8) == 7 and BW.sa_intake_seq_rule(BW.sa_seq_before_rule(1)) == 1


def test_the_ring_round_trips_as_the_proofs_vector():
    """codec.ring_roundtrip: HashSet order in, ascending on the wire; a kind this build does not implement kept raw."""
    a = BW.gm_ring_entry(65535, 3, [40, 3, 17], [])
    c = BW.gm_ring_entry(1, 0, None, None, kind=2, body=bytes((9, 8, 7)))
    p = BW.gm_write_ring(0xBEEF, [a, c])
    assert p[:4] == bytes((1, 0xEF, 0xBE, 2)) and len(p) == 4 + 5 + 3 + 12 + 5 + 3 and int.from_bytes(p[11:15], "little") == 3
    g = BW.gm_try_read_ring(p)
    assert g["epoch"] == 0xBEEF and g["entries"][0]["seq"] == 65535 and g["entries"][0]["char"] == 3
    assert g["entries"][0]["before"] == [3, 17, 40] and g["entries"][0]["after"] == []
    assert g["entries"][1]["kind"] == 2 and g["entries"][1]["before"] is None and g["entries"][1]["body"] == bytes((9, 8, 7))
    assert len(BW.gm_write_ring(1, [])) == BW.GM_RING_HEAD_LEN


def test_the_ring_refusals_as_the_proofs_vector():
    """codec.ring_refusals: the writer refuses None, five entries, a negative / duplicate id, 256 ids, a None set or entry; the reader
    refuses fmt, n over the cap, a len past the end, a bad nBefore, a negative id, a duplicate id, a cut and a tail -- and never raises."""
    ok1 = _e(1, [1], [1, 2])
    assert BW.gm_write_ring(1, None) is None and BW.gm_write_ring(1, [ok1] * 5) is None
    assert BW.gm_write_ring(1, [_e(1, [-1], [])]) is None and BW.gm_write_ring(1, [_e(1, [4, 4], [])]) is None
    assert BW.gm_write_ring(1, [_e(1, range(256), [])]) is None and BW.gm_write_ring(1, [_e(1, None, [])]) is None
    assert BW.gm_write_ring(1, [None]) is None and BW.gm_write_ring(1, [ok1]) is not None
    good = BW.gm_write_ring(7, [ok1])
    assert BW.gm_try_read_ring(good) is not None
    for i, v in ((0, 2), (3, 5), (7, good[7] + 1), (10, 2), (14, 0xFF), (20, 1)):
        bad = bytearray(good)
        bad[i] = v & 0xFF
        assert BW.gm_try_read_ring(bytes(bad)) is None, i
    assert BW.gm_try_read_ring(good[:-1]) is None and BW.gm_try_read_ring(good + b"\x00") is None
    assert BW.gm_try_read_ring(None) is None and BW.gm_try_read_ring(bytes(3)) is None
    import random
    rnd = random.Random(179)
    for _ in range(200):
        junk = bytearray(rnd.randrange(256) for _ in range(rnd.randrange(40)))
        if junk:
            junk[0] = 1
        BW.gm_try_read_ring(bytes(junk))                                  # never raises


def test_the_ring_cap_boundary_as_the_proofs_vector():
    """codec.ring_cap_boundary: four entries totalling 2039 ids land exactly on MaxPayload; 2040 is refused; four u8-maximum entries are
    refused, three pass."""
    def four(total):
        es = []
        for k in range(4):
            n = total // 4 + (1 if k < total % 4 else 0)
            nb = min(n, 255)
            es.append(_e(k + 1, range(nb), range(n - nb), char=k))
        return es
    at = BW.gm_write_ring(1, four(2039))
    assert at is not None and len(at) == BW.WIRE_MAX_PAYLOAD and len(BW.gm_try_read_ring(at)["entries"]) == 4
    assert BW.gm_write_ring(1, four(2040)) is None
    u8 = _e(0, range(255), range(255))
    assert BW.gm_write_ring(1, [u8] * 4) is None and BW.gm_write_ring(1, [u8] * 3) is not None


def test_the_answers_round_trip_as_the_proofs_vector():
    """codec.answers_roundtrip."""
    eight = [BW.gm_sa_answer(65528 + k, k, k * 2) for k in range(8)]
    b = BW.gm_write_answers(0x1234, 65535, eight)
    a = BW.gm_try_read_answers(b)
    assert len(b) == 46 and len(b) + 3 == 49 and a["guest_epoch"] == 0x1234 and a["through"] == 65535 and b[1:3] == bytes((0x34, 0x12))
    assert a["answers"][7] == {"seq": 65535, "kind": 1, "char": 7, "result": 14} and a["answers"][0]["seq"] == 65528
    assert BW.gm_write_answers(1, 1, [eight[0]] * 9) is None and BW.gm_write_answers(1, 1, None) is None
    nine = bytearray(b + b"\x00")
    nine[5] = 9
    for bad in (b[:-1], b + b"\x00", bytes((2,)) + b[1:], bytes(nine), None):
        assert BW.gm_try_read_answers(bad) is None
    empty = BW.gm_write_answers(1, 0, [])
    assert len(empty) == BW.GM_SEC13_HEAD_LEN and BW.gm_try_read_answers(empty)["answers"] == []


def test_the_section_order_law_with_13():
    """codec.order_13_before_7: 13 after 12 and before 7, 13 may ride without 12, 8 last right after 7."""
    assert BW.gm_section_order_rule(BW.GM_SECTION_ORDER_S179) and BW.gm_section_order_rule([0, 1, 11, 13, 7, 8])
    for bad in ([12, 7, 8, 13], [13, 12, 7, 8], [12, 13, 8, 7], [12, 13, 13, 7, 8], [12, 13, 8], [14], None):
        assert not BW.gm_section_order_rule(bad), bad
    f = b""
    for sid in BW.GM_SECTION_ORDER_S179:
        f = BW.append_section(f, sid, BW.gm_write_answers(1, 1, []) if sid == 13 else bytes((sid, 1)))
    assert [sid for sid, _b in BW.walk_sections(f)[0]] == list(BW.GM_SECTION_ORDER_S179)
    assert BW.gm_try_read_answers(BW.old_try_read_section(f, 13)) is not None
    assert BW.gm_section_order_by_stage(168) == BW.GM_SECTION_ORDER_S168 and BW.gm_section_order_by_stage(179) == BW.GM_SECTION_ORDER_S179


def test_the_block_bits_by_stage_and_the_send_and_fit_rules():
    assert BW.gm_bench_block_bits_by_stage(168) == (0, 0) and BW.gm_bench_block_bits_by_stage(179) == (2, 1)
    assert BW.gm_bench_block_bits_by_stage(179, apply_off=True) == (2, 0)
    blk = BW.gm_write_menu_block(2, 0, 5, (), [BW.gm_member(0, 0, 1, 0, 0)])
    assert BW.sa_block_bits_rule(BW.append_section(b"", 12, blk)) == (2, 0) and BW.sa_block_bits_rule(b"") == (-1, -1)
    assert BW.sa_has_seat_section_rule(BW.append_section(b"", 12, blk)) and not BW.sa_has_seat_section_rule(b"")
    c = BW.CAPS_S168
    assert BW.gm_sec13_send_rule(True, True, c, c, True, True, -1) and BW.gm_sec13_send_rule(True, True, c, c, True, False, 4999)
    assert not BW.gm_sec13_send_rule(True, True, c, c, True, False, 5000) and not BW.gm_sec13_send_rule(True, True, c, c, True, False, -1)
    assert not BW.gm_sec13_send_rule(True, False, c, c, True, True, 0) and not BW.gm_sec13_send_rule(True, True, c, BW.CAPS_S167, True, True, 0)
    assert BW.gm_sec13_fits_rule(BW.WIRE_MAX_PAYLOAD - 3 - 46 - 430, 46) and not BW.gm_sec13_fits_rule(BW.WIRE_MAX_PAYLOAD - 3 - 46 - 429, 46)


# ---- THE LEDGER
def _ring(epoch, *entries):
    return BW.gm_write_ring(epoch, list(entries))


def _decider(seen, res=BW.SA_ALREADY, wrote=False):
    def d(e):
        seen.append(e["seq"])
        return res, wrote
    return d


def _row_once(mut=()):
    l, seen = BW.host_ledger(), []
    d = _decider(seen, BW.SA_APPLIED, True)
    one, two = _ring(7, _e(1, [], [10])), _ring(7, _e(1, [], [10]), _e(2, [10], [10, 11]))
    c = [BW.ledger_intake(l, x, d, t, mut) for x, t in ((one, 100), (one, 110), (two, 120), (two, 130))]
    return c == [True, False, True, False] and seen == [1, 2] and l["apply_count"] == 2 and l["intents_rx"] == 2 and l["through"] == 2 \
        and [a["seq"] for a in l["last"]] == [1, 2] and l["last_why"] == "applied" and l["last_answer_tick"] == 120


def _row_epoch(mut=()):
    l, seen = BW.host_ledger(), []
    d = _decider(seen)
    BW.ledger_intake(l, _ring(7, _e(1), _e(2)), d, 0, mut)
    moved = BW.ledger_intake(l, _ring(9, _e(1)), d, 0, mut)
    over = moved and seen == [1, 2, 1] and l["guest_epoch"] == 9 and l["through"] == 1 and len(l["last"]) == 1 and l["resets"] == 1
    BW.ledger_reset(l)
    return over and BW.host_answers_body_of(l) is None and not l["have_epoch"]


def _row_gap(mut=()):
    l, seen = BW.host_ledger(), []
    d = _decider(seen)
    BW.ledger_intake(l, _ring(6, _e(1)), d, 0, mut)
    skipped = BW.ledger_intake(l, _ring(6, _e(3)), d, 0, mut) and l["through"] == 3 and seen == [1, 3] and l["gap_skips"] == 1
    BW.ledger_intake(l, _ring(6, _e(4), _e(6)), d, 0, mut)
    middle = seen == [1, 3, 4, 6] and l["through"] == 6 and l["gap_skips"] == 2
    repeat = not BW.ledger_intake(l, _ring(6, _e(4), _e(6)), d, 0, mut) and len(seen) == 4
    return skipped and middle and repeat and l["intents_rx"] == 4


def _row_fresh(mut=()):
    l, seen = BW.host_ledger(), []
    d = _decider(seen)
    BW.ledger_intake(l, _ring(7, _e(1), _e(2), _e(3)), d, 0, mut)
    BW.ledger_reset(l)
    low = BW.ledger_intake(l, _ring(7, _e(8)), d, 0, mut) and seen[3:] == [8] and l["through"] == 8 and l["gap_skips"] == 0
    BW.ledger_reset(l)
    high = BW.ledger_intake(l, _ring(7, _e(40000), _e(40001)), d, 0, mut) and seen[4:] == [40000, 40001] and l["through"] == 40001
    return low and high


def _row_older_malformed(mut=()):
    body = bytes((1, 4, 0, 2)) + bytes((1, 0, 2, 1, 0, 9)) + bytes((2, 0, 1, 2, 0, 120, 5))
    l, seen = BW.host_ledger(), []
    changed = BW.ledger_intake(l, body, _decider(seen, BW.SA_APPLIED), 0, mut)
    return changed and BW.gm_try_read_ring(body) is None and seen == [] and l["through"] == 2 \
        and [(a["result"], a["kind"]) for a in l["last"]] == [(BW.SA_OLDER, 2), (BW.SA_MALFORMED, 1)] and l["last"][1]["char"] == 120 \
        and l["refused"] == 2 and l["apply_count"] == 0


def _row_wrap(mut=()):
    l, seen = BW.host_ledger(), []
    d = _decider(seen)
    BW.ledger_intake(l, _ring(3, _e(65534), _e(65535)), d, 0, mut)
    BW.ledger_intake(l, _ring(3, _e(65535), _e(1)), d, 0, mut)
    return seen == [65534, 65535, 1] and l["through"] == 1 and l["gap_skips"] == 0


LEDGER_ROWS = {"ledger.once_per_seq": _row_once, "ledger.epoch_reset": _row_epoch, "ledger.gap_skipped": _row_gap,
               "ledger.host_restart_adopts_ring": _row_fresh, "ledger.older_and_malformed_answered": _row_older_malformed,
               "ledger.wrap_65535_to_1": _row_wrap}


def test_the_ledger_rows_hold():
    assert {name: fn() for name, fn in LEDGER_ROWS.items()} == dict.fromkeys(LEDGER_ROWS, True)


@pytest.mark.parametrize("mut, row", [("repeats", "ledger.once_per_seq"), ("no_epoch_reset", "ledger.epoch_reset"),
                                      ("gap_waits", "ledger.gap_skipped"), ("fresh_unseeded", "ledger.host_restart_adopts_ring"),
                                      ("strict", "ledger.older_and_malformed_answered"), ("plus_one", "ledger.wrap_65535_to_1")])
def test_each_ledger_mutant_fails_its_own_row(mut, row):
    assert LEDGER_ROWS[row]((mut,)) is False


def test_the_ledger_logs_the_gap_and_the_epoch_lines():
    lines, l = [], BW.host_ledger()
    BW.ledger_intake(l, _ring(6, _e(1)), _decider([]), 0, on_line=lines.append)
    BW.ledger_intake(l, _ring(6, _e(3)), _decider([]), 0, on_line=lines.append)
    BW.ledger_intake(l, _ring(8, _e(1)), _decider([]), 0, on_line=lines.append)
    assert lines == [BW.log_sa_gap_skip(1, 3), BW.log_sa_epoch_changed(6, 8, 3)]
    assert lines[0] == ("[NetSync] guest menu: the guest's support-ability ring skips from seq 1 to 3 (entries it dropped unanswered) -- "
                        "evaluated from there")


# ---- THE GATES
def _gate_world(**pkw):
    kw = dict({"hierarchies": [(10, 11, 12)], "gem": {10: 3, 3: 4, 11: 4, 12: 1, 7: 4}, "max_capa": 20}, **pkw)
    p = BW.sa_player(5, [10, 3], **kw)
    other = BW.sa_player(2, [1])
    return BW.sa_facts(party=[other, p, None, None]), p


def test_each_gate_refuses_its_own_case_cheapest_first():
    f, p = _gate_world(forced={20}, hidden={21}, banish={22}, taught={30}, on_list={3, 10, 11, 12, 7, 30, 31, 20, 21, 22},
                       mastered={7, 11, 12})
    g = lambda before=(3, 10), after=(3, 10, 11), **kw: BW.sa_host_gates(dict(f, **kw), p, list(before), list(after))   # noqa: E731
    assert g() == BW.SA_PASS
    assert g(apply_mask=0) == BW.SA_LEVER and g(caps_on=False) == BW.SA_LEVER                       # gate 1 (D-9: caps off too)
    assert g(gmode=2) == BW.SA_BATTLE and g(gmode=0) == BW.SA_BUSY and g(party=[None] * 4) == BW.SA_BUSY
    assert g(ui_state="BattleHUD") == BW.SA_BATTLE and g(at_title=True) == BW.SA_BUSY and g(ui_state="QuadMist") == BW.SA_BUSY
    assert g(lock=1) == BW.SA_LOCKED and g(lock=3) == BW.SA_LOCKED and g(lock=2) == BW.SA_PASS
    assert BW.sa_host_gates(f, None, [3], [3]) == BW.SA_NOT_IN_PARTY
    twin = BW.sa_player(5, [10, 3])
    assert BW.sa_host_gates(f, twin, [3, 10], [3, 10, 11]) == BW.SA_NOT_IN_PARTY                  # D-11: a twin is not THE member
    assert g(after=(3, 10, 99)) == BW.SA_UNKNOWN and g(after=(3, 10, -1)) == BW.SA_UNKNOWN
    assert g(after=(3, 10)) == BW.SA_ALREADY and g(before=(3,)) == BW.SA_STALE                    # gate 8: ALREADY first (D-10)
    assert g(after=(3, 10, 20)) == BW.SA_NOT_ALLOWED and g(after=(3, 10, 21)) == BW.SA_NOT_ALLOWED  # forced / hidden
    assert g(after=(3, 10, 31)) == BW.SA_NOT_LEARNED and g(after=(3, 10, 30)) == BW.SA_PASS        # taught by equipment passes
    assert g(after=(3, 10, 40)) == BW.SA_NOT_LEARNED                                               # off the preset's list
    assert BW.sa_host_gates(f, p, [3, 10], [3, 10, 11, 12]) == BW.SA_PASS
    f2, p2 = _gate_world(max_capa=8)
    assert BW.sa_host_gates(f2, p2, [3, 10], [3, 10, 11]) == BW.SA_STONES
    assert BW.sa_host_gates(f, p, [3, 10], [3, 10, 12]) == BW.SA_SHAPE                            # 12 without 11
    assert BW.sa_host_gates(f, p, [3, 10], [3, 10, 7, 11]) == BW.SA_SHAPE                         # two hierarchies
    assert BW.sa_host_gates(dict(f, known=lambda i: 1 // 0), p, [3], [3]) == BW.SA_ENGINE           # D-13: a fault answers ENGINE


def test_check_off_skips_exactly_its_gates_and_a_deleted_gate_passes():
    f, p = _gate_world()
    assert BW.sa_host_gates(f, p, [3], [3, 10, 11]) == BW.SA_STALE
    assert BW.sa_host_gates(f, p, [3], [3, 10, 11], deleted=(8,)) == BW.SA_PASS
    assert [g for g in range(1, 14) if BW.sa_check_skips_rule(BW.SA_CHECK_ALLOWED, g)] == [9, 10]
    assert BW.sa_host_gates(f, p, [3, 10], [3, 10, -5], negative_ok=True) in (BW.SA_UNKNOWN,)      # `known` still refuses -5 here


def _stones_case():
    p = BW.sa_player(1, [10], hierarchies=[(10, 11, 12)], gem={10: 3, 11: 9}, max_capa=8)
    return p, [10], [10, 11]


def test_check_off_capacity_on_the_stones_case():
    p, before, after = _stones_case()
    f = BW.sa_facts(party=[p])
    assert BW.sa_host_gates(f, p, before, after) == BW.SA_STONES
    assert BW.sa_host_gates(dict(f, check_off=BW.SA_CHECK_CAPACITY), p, before, after) == BW.SA_PASS


def test_the_member_rules():
    a, b = BW.sa_player(3), BW.sa_player(7)
    party = [b, None, a, None]
    assert BW.sa_member_of_rule(party, 3) is a and BW.sa_member_of_rule(party, 3, slot_keyed=True) is None
    assert BW.sa_one_member_rule(party, a) and not BW.sa_one_member_rule([a, BW.sa_player(3)], a)
    assert BW.sa_diff_text([3, 17], [3, 40]) == "+40 -17" and BW.sa_diff_text([1], [1]) == "no change"


# ---- THE RING OWNER
def _draw():
    seq = iter(range(100, 200))
    return lambda avoid, avoid2: next(v for v in seq if v not in (avoid, avoid2))


def test_the_ring_owner_down_full_cap_chain_and_start():
    r = BW.sa_ring()
    assert BW.sa_ring_enqueue(r, 2, [3], [3, 5], True, 0) == BW.GM_ENQ_DOWN and r["down"] == 1         # no epoch yet
    BW.sa_ring_start(r, _draw())
    out = []
    assert BW.sa_ring_enqueue(r, 2, [3], [3, 5], False, 0, out.append) == BW.GM_ENQ_DOWN and not out   # ring.down_refused
    assert BW.sa_ring_enqueue(r, 2, [3], [3, 5], False, 0, out.append, ("send_while_down",)) == BW.GM_ENQ_OK and out
    assert BW.sa_ring_enqueue(r, 2, [3], [3, 5, 6], True, 10, out.append) == BW.GM_ENQ_OK
    assert r["entries"][1]["before"] == [3, 5] and r["entries"][1]["seq"] == 2                       # ring.chain_before
    r2 = BW.sa_ring()
    BW.sa_ring_start(r2, _draw())
    BW.sa_ring_enqueue(r2, 2, [3], [3, 5], True, 0)
    assert BW.sa_ring_enqueue(r2, 2, [3], [3, 5, 6], True, 0, mut=("no_chain",)) == BW.GM_ENQ_OK and r2["entries"][1]["before"] == [3]
    for k in range(2):
        BW.sa_ring_enqueue(r, 1, [], [k], True, 0)
    assert len(r["entries"]) == 4 and BW.sa_ring_enqueue(r, 1, [], [9], True, 0) == BW.GM_ENQ_FULL and r["ring_full"] == 1
    r3 = BW.sa_ring()
    BW.sa_ring_start(r3, _draw())
    assert BW.sa_ring_enqueue(r3, 1, [], range(256), True, 0) == BW.GM_ENQ_CAP and r3["over_cap"] == 1
    for k in range(3):
        assert BW.sa_ring_enqueue(r3, k, list(range(255)), list(range(255)), True, 0) == BW.GM_ENQ_OK
    assert BW.sa_ring_enqueue(r3, 3, list(range(255)), list(range(255)), True, 0) == BW.GM_ENQ_CAP     # the ring over MaxPayload
    assert BW.sa_ring_enqueue(r3, 3, list(range(255)), list(range(255)), True, 0, mut=("no_cap",)) == BW.GM_ENQ_OK
    e0, voided = r["epoch"], BW.sa_ring_start(r, lambda a, b: 777)
    assert voided == 4 and r["voided_chars"] == [2, 1] and r["entries"] == [] and r["last_seq"] == 0 and r["prev_epoch"] == e0
    seen = []
    BW.sa_ring_start(r, lambda a, b: seen.append((a, b)) or 5)
    assert seen == [(777, e0)]                                                                          # ring.epoch_avoids_prev
    BW.sa_ring_start(r, lambda a, b: seen.append((a, b)) or 6, mut=("avoid_last_only",))
    assert seen[-1] == (5, 5)
    BW.sa_ring_bench_release(r)
    assert not r["have_epoch"] and r["entries"] == [] and r["published"] is None                       # release.bench_ring_restarts
    r["have_epoch"] = True
    BW.sa_ring_bench_release(r, ("keeps_ring",))
    assert r["have_epoch"]


# ---- THE ANSWER READER
def _frame(*, sec13=None, sec12=True, host_epoch=None, party=((2, [3, 10]),)):
    body = bytearray()
    for c, ids in party:
        body += bytes((1, c)) + bytes(BW._SEAT_HEAD - 1) + bytes((1,)) + b"X" + bytes(BW._SEAT_V9) + bytes((len(ids),))
        body += b"".join(int(v).to_bytes(4, "little") for v in ids)
    body += bytes(4 - len(party))
    f = BW.append_section(b"", BW.SECTION_PARTY, bytes(body))
    if host_epoch is not None:
        f = BW.append_section(f, BW.SECTION_DIALOG, BW.dialog_section(host_epoch, 0, 0))
    if sec12:
        f = BW.append_section(f, 12, BW.gm_write_menu_block(2, 1, 0, (), [BW.gm_member(c, 0, 1, 0, 0) for c, _i in party]))
    if sec13 is not None:
        f = BW.append_section(f, 13, sec13)
    return f


def _pending(r, *specs, now=0):
    BW.sa_ring_start(r, lambda a, b: 9)
    for c, before, after in specs:
        assert BW.sa_ring_enqueue(r, c, before, after, True, now) == BW.GM_ENQ_OK


def _ans(r, through, *results):
    return BW.gm_write_answers(r["epoch"], through, [BW.gm_sa_answer(s, c, res) for s, c, res in results])


def _row_resolve(mut=()):
    r = BW.sa_ring()
    _pending(r, (2, [3], [3, 5]), (4, [1], [1, 2]))
    other = BW.gm_write_answers(r["epoch"] + 1, 2, [BW.gm_sa_answer(1, 2, BW.SA_APPLIED)])
    _c, _d, acts0 = BW.sa_reader_step(r, _frame(sec13=other), 100, False, False, mut)
    ch, _d, acts = BW.sa_reader_step(r, _frame(sec13=_ans(r, 1, (1, 2, BW.SA_APPLIED))), 110, False, False, mut)
    return not acts0 and ch and [(a["char"], a["code"], a["from_fresh"]) for a in acts] == [(2, BW.SA_APPLIED, True)] \
        and len(r["entries"]) == 1 and r["last_ans_seq"] == 1 and r["last_ans_result"] == BW.SA_APPLIED


def _row_chain(mut=()):
    r = BW.sa_ring()
    _pending(r, (2, [3], [3, 5]), (2, [3], [3, 5, 6]))
    _c, _d, acts = BW.sa_reader_step(r, _frame(sec13=_ans(r, 1, (1, 2, BW.SA_STALE))), 10, False, False, mut)
    return [(a["char"], a["code"]) for a in acts] == [(2, BW.SA_STALE)] and r["entries"] == [] and r["chain_drops"] == 1


def _row_hold(mut=()):
    r = BW.sa_ring()
    _pending(r, (2, [3], [3, 5]), now=1000)
    _c, _d, a1 = BW.sa_reader_step(r, None, 3999, False, False, mut)
    _c, _d, a2 = BW.sa_reader_step(r, None, 4000, False, False, mut)
    return not a1 and [(a["char"], a["code"], a["from_fresh"]) for a in a2] == [(2, BW.SA_LOCAL_HOLD, False)] and r["hold_drops"] == 1 \
        and r["late_drops"] == [{"seq": 1, "char": 2, "tick": 4000}]


def _row_host_epoch(mut=()):
    r = BW.sa_ring()
    _pending(r, (2, [3], [3, 5]))
    BW.sa_reader_step(r, _frame(host_epoch=7), 1, False, False, mut)
    _c, _d, acts = BW.sa_reader_step(r, _frame(host_epoch=8), 2, False, False, mut)
    return [(a["char"], a["code"]) for a in acts] == [(2, BW.SA_LOCAL_HOLD)] and r["entries"] == [] and r["host_voids"] == 1


def _row_drop(mut=()):
    r = BW.sa_ring()
    _pending(r, (2, [3], [3, 5]))
    f = _frame(sec13=_ans(r, 1, (1, 2, BW.SA_APPLIED)))
    _c, armed, a1 = BW.sa_reader_step(r, f, 1, False, True, mut)
    _c, armed2, a2 = BW.sa_reader_step(r, f, 2, False, armed, mut)
    return armed is False and not a1 and r["swallowed"] == 1 and [a["code"] for a in a2] == [BW.SA_APPLIED]


def _row_voids(mut=()):
    r = BW.sa_ring()
    _pending(r, (2, [3], [3, 5]))
    BW.sa_ring_start(r, lambda a, b: 44)
    _c, _d, acts = BW.sa_reader_step(r, None, 1, False, False, mut)
    return [(a["char"], a["code"], a["seq"]) for a in acts] == [(2, BW.SA_LOCAL_HOLD, -1)] and r["voided_chars"] == []


def _row_late(mut=()):
    r = BW.sa_ring()
    _pending(r, (2, [3], [3, 5]), now=0)
    BW.sa_reader_step(r, None, 3000, False, False, mut)                                        # the hold drops seq 1
    _c, _d, acts = BW.sa_reader_step(r, _frame(sec13=_ans(r, 1, (1, 2, BW.SA_APPLIED))), 3500, False, False, mut)
    return [(a["char"], a["code"], a["late"]) for a in acts] == [(2, BW.SA_APPLIED, True)] and r["late_applied"] == 1 \
        and r["late_drops"] == []


def _row_deferred(mut=()):
    r = BW.sa_ring()
    _pending(r, (2, [3], [3, 5]))
    _c, _d, acts = BW.sa_reader_step(r, _frame(sec12=False, sec13=_ans(r, 1, (1, 2, BW.SA_APPLIED))), 10, False, False, mut)
    waits = [(a["code"], a["deferred"]) for a in acts] == [(BW.SA_APPLIED, True)] and len(r["reseat_wait"]) == 1
    _c, _d, later = BW.sa_reader_step(r, _frame(), 20, False, False, mut)
    return waits and [(a["reseat_only"], a["from_fresh"]) for a in later] == [(True, True)] and r["reseat_wait"] == []


def _row_void_late(mut=()):
    """answer.host_epoch_void_late_applied (the review's round 2, LEDGER2-1): (b) a void keeps the late window and a LATER frame's APPLIED
    re-seats as late; (a) the voiding frame's own APPLIED turns the void act into the late APPLIED (no buzz)."""
    def frame(he, through, *ans):
        return _frame(host_epoch=he, sec13=BW.gm_write_answers(41, through, [BW.gm_sa_answer(*x) for x in ans]))
    g = BW.sa_ring()
    BW.sa_ring_start(g, lambda a, b: 41)
    BW.sa_ring_enqueue(g, 2, [], [40], True, 0)
    BW.sa_reader_step(g, frame(5, 0), 10, False, False, mut)
    _c, _d, acts = BW.sa_reader_step(g, frame(6, 0), 20, False, False, mut)
    voided = [a["code"] for a in acts] == [BW.SA_LOCAL_HOLD] and g["entries"] == [] and len(g["late_drops"]) == 1
    _c, _d, acts = BW.sa_reader_step(g, frame(6, 1, (1, 2, BW.SA_APPLIED)), 30, False, False, mut)
    later = [(a["char"], a["code"], a["late"], a["from_fresh"]) for a in acts] == [(2, BW.SA_APPLIED, True, True)] \
        and g["late_applied"] == 1 and g["late_drops"] == []
    h = BW.sa_ring()
    BW.sa_ring_start(h, lambda a, b: 41)
    BW.sa_ring_enqueue(h, 2, [], [40], True, 0)
    BW.sa_reader_step(h, frame(5, 0), 10, False, False, mut)
    _c, _d, acts = BW.sa_reader_step(h, frame(6, 1, (1, 2, BW.SA_APPLIED)), 20, False, False, mut)
    same = [(a["char"], a["code"], a["late"], a["from_fresh"]) for a in acts] == [(2, BW.SA_APPLIED, True, True)] \
        and h["host_voids"] == 1 and h["late_applied"] == 1 and h["late_drops"] == [] and not BW.sa_answer_buzz_rule(acts[0]["code"])
    return voided and later and same


READER_ROWS = {"answer.host_epoch_void_late_applied": _row_void_late, "answer.resolve_through": _row_resolve, "answer.refusal_drops_chain": _row_chain, "answer.hold_expires": _row_hold,
               "answer.host_epoch_voids": _row_host_epoch, "answer.drop_swallows_one": _row_drop, "answer.voided_reseat": _row_voids,
               "answer.late_applied_reseats": _row_late, "answer.reseat_waits_for_section_12": _row_deferred}


def test_the_reader_rows_hold():
    assert {name: fn() for name, fn in READER_ROWS.items()} == dict.fromkeys(READER_ROWS, True)


@pytest.mark.parametrize("mut, row", [("any_epoch", "answer.resolve_through"), ("chain_kept", "answer.refusal_drops_chain"),
                                      ("no_expiry", "answer.hold_expires"), ("no_host_epoch", "answer.host_epoch_voids"),
                                      ("drop_ignored", "answer.drop_swallows_one"), ("voids_unread", "answer.voided_reseat"),
                                      ("late_ignored", "answer.late_applied_reseats"),
                                      ("reseat_any_frame", "answer.reseat_waits_for_section_12"),
                                      ("void_not_late", "answer.host_epoch_void_late_applied")])
def test_each_reader_mutant_fails_its_own_row(mut, row):
    assert READER_ROWS[row]((mut,)) is False


def test_the_head_rule_the_chain_term_and_the_member_data_rule():
    v = BW.sa_view(2, True, [3])
    assert BW.sa_head_rule(True, True, 2, 1, v, 0) == 0
    assert BW.sa_head_rule(False, True, 2, 1, v, 0) == BW.SA_LOCAL_LINK and BW.sa_head_rule(True, True, -1, -1, v, 0) == BW.SA_LOCAL_LINK
    assert BW.sa_head_rule(True, False, 2, 1, v, 0) == BW.SA_OLDER and BW.sa_head_rule(True, True, 0, 1, v, 0) == BW.SA_OLDER
    assert BW.sa_head_rule(True, True, 2, 0, v, 0) == BW.SA_LEVER and BW.sa_head_rule(True, True, 2, 1, None, 0) == BW.SA_LOCAL_VIEW_ONLY
    assert BW.sa_head_rule(True, True, 2, 1, BW.sa_view(2, False, [3]), 0) == BW.SA_LOCAL_VIEW_ONLY
    assert BW.sa_head_rule(True, True, 2, 1, v, 4) == BW.SA_LOCAL_FULL
    r = BW.sa_ring()
    _pending(r, (2, [3], [3, 5]))
    assert BW.sa_chain_mismatch_rule(r, 2, [3], [3]) and not BW.sa_chain_mismatch_rule(r, 2, [5, 3], [3])
    assert not BW.sa_chain_mismatch_rule(r, 4, [9], [3])
    assert BW.member_data_rule([3, 17, 40], [40, 3, 17], 3) and not BW.member_data_rule([3, 17], [40, 3, 17], 3)
    assert not BW.member_data_rule([3, 17], [3, 17], 255) and not BW.member_data_rule(None, [3], 1)
    assert not BW.member_data_rule([3], [3, -2], 2) and BW.member_data_rule([], [], 0)


def test_the_census_by_stage_cr1():
    """CR-1: A1 / A2 refuse on s168 and FORWARD on s179; every other site the same."""
    for site in range(BW.GM_CENSUS_SITES):
        s168 = BW.gm_census_rule_by_stage(168, site, True, False, True)
        s179 = BW.gm_census_rule_by_stage(179, site, True, False, True)
        assert s168 == BW.GM_CV_REFUSE and s179 == (BW.GM_CV_FORWARD if site in (BW.GM_CENSUS_A1, BW.GM_CENSUS_A2) else BW.GM_CV_REFUSE)
    assert BW.gm_census_rule_s179(BW.GM_CENSUS_A1, True, True, True, False) == BW.GM_CV_PASS
    assert BW.gm_census_rule_s179(BW.GM_CENSUS_A1, False, False, True, False) == BW.GM_CV_STOCK
    assert BW.GM_REFUSE_SITES_S179 == ("I1", "E1") and BW.GM_REFUSE_SITES_S168 == ("I1", "E1", "A1", "A2")


def test_the_words():
    """line.sa_words, view.line_words and the host line's rows (decisions 25, 29, 30; G-24, G-34)."""
    L = BW.sa_line_rule
    assert L(BW.SA_APPLIED, "Vivi") is None and L(BW.SA_ALREADY, "Vivi") is None and L(BW.SA_RESULT_MISSING, "Vivi") is None
    assert L(BW.SA_STALE, "Vivi") == "FF9 co-op: Your partner changed Vivi's abilities first. Try again."
    assert L(BW.SA_NOT_IN_PARTY, "Vivi") == "FF9 co-op: Vivi isn't in your partner's party now."
    assert L(BW.SA_NOT_IN_PARTY, "") == "FF9 co-op: That party member isn't in your partner's party now."
    assert L(BW.SA_BUSY, None) == "FF9 co-op: Your partner's game is busy. Try again in a moment."
    assert L(BW.SA_NOT_LEARNED, "Vivi") == "FF9 co-op: Vivi hasn't learned that ability in your partner's game."
    assert L(BW.SA_NOT_ALLOWED, "Vivi") == "FF9 co-op: That ability can't be changed for Vivi."
    assert L(BW.SA_SHAPE, None) == L(BW.SA_ENGINE, None) == L(BW.SA_LEVER, None) == L(BW.SA_MALFORMED, None) == \
        "FF9 co-op: Your partner's game refused that change."
    assert L(BW.SA_OLDER, None) == "FF9 co-op: Your partner's co-op build can't change abilities yet."
    assert L(BW.SA_LOCAL_HOLD, None) == "FF9 co-op: Your change didn't reach your partner's game."
    assert L(BW.SA_LOCAL_FULL, None) == "FF9 co-op: Your earlier change is still on its way. Try again in a moment."
    assert L(BW.SA_LOCAL_LINK, None) == BW.gm_refusal_line_rule(BW.GM_WHY_LINK) and L(BW.SA_LOCAL_VIEW_ONLY, "Vivi") == \
        BW.sa_view_only_line_rule("Vivi") == "FF9 co-op: Vivi's data differs from your partner's: view only."
    assert BW.sa_view_only_line_rule("") == "FF9 co-op: A party member's data differs from your partner's: view only."
    nm = lambda i: "Auto-Regen" if i == 40 else "" if i == 41 else f"Ability{i}"                  # noqa: E731
    gen = "FF9 co-op: Your partner changed Zidane's support abilities."
    H = BW.host_line_rule
    assert H([3], [3, 40], nm, "Zidane") == "FF9 co-op: Your partner equipped Auto-Regen on Zidane."
    assert H([3, 40], [3], nm, "Zidane") == "FF9 co-op: Your partner removed Auto-Regen from Zidane."
    assert H([3], [40], nm, "Zidane") == H([3], [3, 40, 42], nm, "Zidane") == H([3], [3], nm, "Zidane") == H([3], [3, 41], nm, "Zidane") == gen
    assert H([3], [3, 40], None, "Zidane") == H(None, [3, 40], nm, "Zidane") == gen
    assert H([3], [3, 40], nm, "") == "FF9 co-op: Your partner changed a party member's support abilities."
    assert H([3], [3, 40], lambda i: 1 // 0, "Zidane") == gen
    assert BW.host_line_live_rule(True, 3999, 1, 1) and not BW.host_line_live_rule(True, 4000, 1, 1) and not BW.host_line_live_rule(True, 1, 1, 2)
    A = BW.sa_answer_line_rule                                                                     # line.sa_late_applied (round 2)
    assert A(BW.SA_APPLIED, True, "Vivi") == "FF9 co-op: Your earlier change to Vivi's abilities reached your partner's game after all."
    assert A(BW.SA_APPLIED, True, "") == "FF9 co-op: Your earlier change to that party member's abilities reached your partner's game after all."
    assert A(BW.SA_APPLIED, False, "Vivi") is None and A(BW.SA_STALE, True, "Vivi") == L(BW.SA_STALE, "Vivi")
    assert A(BW.SA_LOCAL_HOLD, False, None) == L(BW.SA_LOCAL_HOLD, None)
    assert BW.sa_answer_buzz_rule(BW.SA_STALE) and BW.sa_answer_buzz_rule(BW.SA_LOCAL_HOLD)
    assert not any(BW.sa_answer_buzz_rule(c) for c in (BW.SA_APPLIED, BW.SA_ALREADY, BW.SA_RESULT_MISSING))


def test_the_harness_literals_sentinels_and_the_release_set():
    assert BW.GUESTMENU_USAGE_S179.startswith(BW.GUESTMENU_USAGE_S168) and BW.GUESTMENU_USAGE_S179.endswith(
        "; from s179 apply off|on, check off <gate>|check on (any role), or intent <hex>|duplicate|drop (the selftest bench)")
    assert BW.guestmenu_usage_by_stage(168) == BW.GUESTMENU_USAGE and BW.guestmenu_ops_by_stage(179)[-3:] == ("apply", "check", "intent")
    lv = BW.GUEST_MENU_LEVER_DEFAULTS_S179
    assert list(lv)[-2:] == ["apply", "check"] and lv["apply"] == lv["check"] == "on" and len(BW.GUEST_MENU_LEVER_DEFAULTS_S168) == 12
    assert set(BW.GUEST_MENU_RELEASE_SET_S179) == set(lv) == set(BW.GUEST_MENU_LEVER_WORDS_S179)
    for key, op in BW.GUEST_MENU_RELEASE_SET_S179.items():
        assert op[0] in BW.GUESTMENU_OPS_S179, key
    s = BW.GUEST_MENU_SENTINELS_S179
    assert list(s)[-5:] == ["outside_settled", "uid0_vars", "sysvar192", "host", "sa"] and tuple(s["lever"]) == tuple(lv)
    assert list(s["sa"]) == ["epoch", "next_seq", "pending", "sent", "ring_full", "last_answer", "reseats", "hold_drops", "buzzes",
                             "view_only"]
    assert BW.GUEST_MENU_SENTINELS_S168 == BW.GUEST_MENU_SENTINELS and "host" not in BW.GUEST_MENU_SENTINELS    # s168 FROZEN
    assert BW.guest_menu_proof_by_stage(179) == (520, 319) and BW.guest_menu_proof_by_stage(168) == (420, 249)
    assert re.fullmatch(BW.GUEST_MENU_PROOF_RE, BW.GUEST_MENU_PROOF_LINES_S179[2][len("[NetSync] "):]).groups() == ("520", "319")
    assert BW.GUEST_MENU_PROOF_LINES_S179[2] == BW.guest_menu_proof_line(520, 319)
    assert BW.GUEST_MENU_PROOF_LINES_S179[1] == BW.seat_bracket_proof_line(19, 7)
    assert BW.parse_hex_rule("0aFF") == b"\x0a\xff" and BW.parse_hex_rule("abc") is None and BW.parse_hex_rule("") is None
    assert BW.parse_hex_rule("zz") is None and BW.parse_hex_rule("00" * 8193) is None
    assert BW.log_guestmenu_check_off("allowed").startswith("[NetSync] harness: guestmenu check off allowed -- MUTANT: the host gates skip "
                                                            "gate 9 and 10 (one gate at a time;")


def test_party_slot_sa_reads_each_members_sa_ids():
    f = _frame(party=((2, [40, 3]), (5, [])))
    assert BW.frame_slot_sa(f) == [(2, [40, 3]), (5, []), None, None]
    body = BW.old_try_read_section(f, BW.SECTION_PARTY)
    assert BW.party_slot_chars(body) == [2, 5, -1, -1]
    assert BW.party_slot_sa(body[:-1]) is None and BW.party_slot_sa(b"") is None


# ================================================================================================ THE ENGINE PINS (by stage)
def _s179_patch_live() -> bool:
    return any(nm.startswith("s179-") and nm not in msr.DEAD for nm in msr.stack())


def _engine_text(file_name: str) -> str:
    text = FG.s179_engine_source(file_name)
    if text is None:
        pytest.skip(f"no s179 engine source (the s178 stage) -- set {FG.S179_CLONE_ENV}=<the clone's Assembly-CSharp>")
    return text


def _consts(text: str, names) -> dict:
    return {m.group(1): int(m.group(2), 0) for m in re.finditer(r"\b(" + "|".join(names) + r")\s*=\s*(0x[0-9A-Fa-f]+|-?\d+)\b(?![.\w])", text)}


SA_CONSTANTS = {
    "ApplyMaskSaSet": BW.GM_APPLY_MASK_SA_SET, "PolicyRung1": BW.GM_POLICY_RUNG1, "RingFmt": BW.GM_RING_FMT, "KindSaSet": BW.GM_KIND_SA_SET,
    "RingCap": BW.GM_RING_CAP, "RingHeadLen": BW.GM_RING_HEAD_LEN, "RingEntryHeadLen": BW.GM_RING_ENTRY_HEAD_LEN,
    "SaSetFixedLen": BW.GM_SA_SET_FIXED_LEN, "SaCountMax": BW.GM_SA_COUNT_MAX, "AnsFmt": BW.GM_ANS_FMT, "AnsCap": BW.GM_ANS_CAP,
    "Sec13HeadLen": BW.GM_SEC13_HEAD_LEN, "Sec13AnsLen": BW.GM_SEC13_ANS_LEN, "HoldMs": BW.GM_HOLD_MS, "AnsLiveMs": BW.GM_ANS_LIVE_MS,
    "HostLineMs": BW.GM_HOST_LINE_MS, "TrailReserve": BW.GM_TRAIL_RESERVE_S179, "SaPass": BW.SA_PASS,
    "SaLocalLink": BW.SA_LOCAL_LINK, "SaLocalFull": BW.SA_LOCAL_FULL, "SaLocalViewOnly": BW.SA_LOCAL_VIEW_ONLY, "SaLocalHold": BW.SA_LOCAL_HOLD,
    "SaResultMissing": BW.SA_RESULT_MISSING, "CvForward": BW.GM_CV_FORWARD, "OvlHostMenuLine": BW.OVL_HOST_MENU_LINE,
    "EnqOk": BW.GM_ENQ_OK, "EnqFull": BW.GM_ENQ_FULL, "EnqCap": BW.GM_ENQ_CAP, "EnqDown": BW.GM_ENQ_DOWN, "EnqBad": BW.GM_ENQ_BAD,
    "TlNone": BW.GM_TL_NONE, "TlEqual": BW.GM_TL_EQUAL, "TlQueued": BW.GM_TL_QUEUED, "TlRefused": BW.GM_TL_REFUSED,
    "RsOk": BW.GM_RS_OK, "RsGated": BW.GM_RS_GATED, "RsViewOnly": BW.GM_RS_VIEW_ONLY,
    **{f"Check{n.capitalize()}": k for k, n in enumerate(BW.SA_CHECK_GATE_NAMES)},
    **{"Sa" + "".join(w.capitalize() for w in n.split("_")): k for k, n in enumerate(BW.SA_RESULT_NAMES)}}


def test_s179_the_constants_are_the_engines():
    gm = _engine_text("NetSyncGuestMenu.cs")
    got = _consts(gm, SA_CONSTANTS)
    assert got == SA_CONSTANTS, {k: (got.get(k), v) for k, v in SA_CONSTANTS.items() if got.get(k) != v}
    assert "public const Byte TypeMenuRing = 8;" in _engine_text("NetSyncSocket.cs")
    assert "public const Byte SectionGuestMenuAnswers = 13;" in _engine_text("NetSyncState.cs")
    m = re.search(r"SectionOrderS179 = \{([^}]*)\}", gm)
    assert tuple(int(v) for v in m.group(1).split(",")) == BW.GM_SECTION_ORDER_S179


def _array(text: str, name: str) -> list:
    m = re.search(name + r"\s*=\s*\{(.*?)\};", text, re.S)
    assert m, name
    return [_LIT.fullmatch(t.strip()).group(1) for t in re.sub(r"//[^\n]*", "", m.group(1)).split(",") if t.strip()]


def test_s179_the_closed_sets_and_the_words_are_the_engines():
    gm = _engine_text("NetSyncGuestMenu.cs")
    assert tuple(_array(gm, "SaResultNames")) == BW.SA_RESULT_NAMES and tuple(_array(gm, "CheckGateNames")) == BW.SA_CHECK_GATE_NAMES
    lits = {s.replace('\\"', '"') for s in _LIT.findall(gm)}
    for words in ("Your partner is in a battle.", "Your partner's game is busy. Try again in a moment.", "Not enough magic stones.",
                  "Your partner's game locks abilities to equipment.", "Your partner's game doesn't have that ability.",
                  "Your partner's co-op build can't change abilities yet.", "Your change didn't reach your partner's game.",
                  "Your earlier change is still on its way. Try again in a moment.", BW.SA_WORDS_REFUSED_CHANGE):
        assert words in lits, words
    assert "'s data differs from your partner's: view only." in lits and "Your partner changed " in lits
    assert ' isn\'t in your partner\'s party now."' in gm and '"Your partner equipped " + name + " on " + member + "."' in gm
    assert 'case OvlHostMenuLine: return "host_menu";' in _engine_text("NetSyncClient.cs")


def test_s179_the_harness_literals_and_acks_are_the_engines():
    gm = _engine_text("NetSyncGuestMenu.cs")
    lits = {s.replace('\\"', '"') for s in _LIT.findall(gm)}
    assert BW.GUESTMENU_USAGE_S168 in lits and "; from s179 apply off|on, check off <gate>|check on (any role), or intent <hex>|duplicate|drop " \
        "(the selftest bench)" in lits
    for key in (("apply", "off"), ("apply", "on"), ("check", "on"), ("intent", "drop")):
        assert BW.GUESTMENU_ACKS_S179[key] in lits, key
    a, b = BW.log_guestmenu_check_off("learned").split("learned", 1)[0], BW.log_guestmenu_check_off("learned").split(" 11", 1)[1]
    assert "[NetSync] harness: guestmenu check off " in lits and " -- MUTANT: the host gates skip gate " in lits and b in lits and a
    for line in (BW.LOG_SA_INTENT_DROP_SPENT,):
        assert line in lits
    for frag in (" (entries it dropped unanswered) -- evaluated from there", ") -- the ledger starts over", " TRIPPED ", "TW1 (the set is not the target) ",
                 "TW2 (the load-wipe equation fails) ", "-- rolled back, answered engine", "[NetSync] guest menu: applied support abilities for ",
                 " already match (seq ", ") -- nothing written", "[NetSync] guest menu: support abilities for "):
        assert frag in lits, frag
    client = _engine_text("NetSyncClient.cs")
    clits = {s.replace('\\"', '"') for s in _LIT.findall(client)}
    assert BW.GUESTMENU_INTENT_NO_HOST in clits and BW.GUESTMENU_INTENT_NO_DUPLICATE in clits
    assert "the bench host's copy retained for `guestmenu intent`" in clits
    assert "a witness frame: no bench host retained (`guestmenu intent` refuses)" in clits


def _catch_netsync() -> dict:
    agent = _engine_text("HarnessAgent.cs")
    lines = agent.split("\n")
    catch = [ln for ln in lines if re.search(r'outer\.Append\("\\"netsync\\":\{\\"enabled', ln)]
    head = [ln for ln in lines if 'NetsyncF3Retired = "' in ln]
    tail = [ln for ln in lines if re.search(r'\+ "\\"align_win', ln)]
    if not (catch and head and tail):
        pytest.skip("this s179 HarnessAgent carries no catch literal lines")
    a, b = _LIT.findall(catch[0])[:2]
    pinned = "".join(_LIT.findall(head[0]) + _LIT.findall(tail[0]))
    return json.loads("{" + (a + pinned + b).replace('\\"', '"') + "}")["netsync"]


def test_s179_the_catch_literal_carries_guestmenu_at_the_s179_sentinels():
    """THE CATCH LITERAL IS PART OF EVERY KEY ADDITION: `guestmenu` at BW.GUEST_MENU_SENTINELS_S179 (lever apply / check, `host`, `sa`
    with the review's `buzzes`), netsync's LAST key."""
    ns = _catch_netsync()
    assert list(ns)[-1] == "guestmenu"
    assert json.dumps(ns["guestmenu"]) == json.dumps(BW.GUEST_MENU_SENTINELS_S179)


def test_s179_append_guest_menu_writes_the_sentinels_keys_in_order():
    from .test_coop_guest_menu import _flat_writer_keys
    agent = _engine_text("HarnessAgent.cs")
    i = agent.index("private static void AppendGuestMenu(StringBuilder sb)")
    body = agent[i:agent.index("\n        }\n", i)]
    got = [a or b for a, b in re.findall(r'(?:Str|Num|Bool|IntList)\(sb, "(\w+)"|\\"(\w+)\\":', body) if (a or b) != "components"]
    assert got == ["guestmenu"] + _flat_writer_keys(BW.GUEST_MENU_SENTINELS_S179), got


def test_s179_the_proofs_tallies_are_derived_from_the_source():
    gm = _engine_text("NetSyncGuestMenu.cs")
    assert BW.selftest_proof_counts(gm) == BW.GUEST_MENU_PROOF_S179 == FG.guest_menu_proof_tallies_s179(gm)
    a, b = gm.find("MutantNames = {"), gm.find("MutantRows = {")
    names = re.findall(r'"([a-z0-9_]+)"', re.sub(r"//[^\n]*", "", gm[a:gm.index("};", a)]))
    rows = re.findall(r'"([a-z0-9_.]+)"', re.sub(r"//[^\n]*", "", gm[b:gm.index("};", b)]))
    pairs = dict(zip(names, rows))
    for mutant, row in BW.GM1_PROOF_MUTANT_ROWS.items():
        assert pairs.get(mutant) == row, (mutant, pairs.get(mutant), row)


def _sa_ns(gm: str) -> dict:
    from .test_coop_guest_menu import _gm_ns

    class _Arr(tuple):
        @property
        def Length(self):                                                 # noqa: N802 -- the C# member
            return len(self)
    ns = _gm_ns(gm)
    ns.update(SA_CONSTANTS)
    ns.update({"TrailReserve": BW.GM_TRAIL_RESERVE_S179, "r_Reserve": BW.GM_TRAIL_RESERVE_S179, "TrailReserveOf": BW.gm_trail_reserve_of_s179,
               "SectionMenuAnswers": 13, "NetSyncWire_TypeMenuRing": 8, "SaResultNames": _Arr(BW.SA_RESULT_NAMES), "Length": None,
               "SaResultName": BW.sa_result_name, "r_IntakeSeq": BW.sa_intake_seq_rule, "NetSyncDialog_SeqAfter": BW.gm_seq_after,
               "SaIntakeSeqRule": BW.sa_intake_seq_rule, "SaSeqBeforeRule": BW.sa_seq_before_rule, "SaLineRule": BW.sa_line_rule,
               "SaViewOnlyLineRule": BW.sa_view_only_line_rule, "r_Census": BW.gm_census_rule_s179, "HostLineMs": BW.GM_HOST_LINE_MS,
               "OvlHostMenuLine": BW.OVL_HOST_MENU_LINE, "SaAnswerBuzzRule": BW.sa_answer_buzz_rule, "HostApplyMaskRule": BW.host_apply_mask_rule,
               "CheckGateIndex": BW.sa_check_gate_index, "CheckSkipsRule": BW.sa_check_skips_rule, "SaRefusalName": BW.sa_refusal_name})
    return ns


def test_s179_the_twins_pass_the_guest_menu_proofs_own_rows():
    """THE PROOF'S OWN ROWS on the s179 source: every evaluable single-expression row holds for the twins (s168's included, re-keyed by
    stage: the s179 census and reserve) -- and the s179 rows the twins own are among the evaluated."""
    from .test_coop_guest_menu import _gm_py, _gm_rows
    gm = _engine_text("NetSyncGuestMenu.cs")
    ns = _sa_ns(gm)
    strs = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'')     # both quote kinds (the s179 words carry apostrophes)
    words = {"and", "or", "not", "lambda", "True", "False", "None", "len", "bytes", "in", "if", "else"}
    passed, failed = [], []
    for name, expr in _gm_rows(gm):
        code = _gm_py(expr)
        if any(n not in ns for n in set(re.findall(r"\b[A-Za-z_]\w*\b", strs.sub("''", code))) - words):
            continue
        try:
            got = eval(code, ns)                                            # noqa: S307 -- the engine's own selftest rows
        except Exception as err:                                            # noqa: BLE001
            got = f"raised {type(err).__name__}: {err}"
        (passed if got is True else failed).append(name if got is True else (name, got))
    assert not failed, failed
    assert len(passed) >= 155, len(passed)
    for row in ("codec.s179_constants", "seq.wrap_65535_to_1", "view.line_words", "line.sa_words", "line.seed_and_state",
                "frame.trail_reserve_recomputed"):
        assert row in passed, row


# ================================================================================================ THE STAND-IN (GM1 rows, one per fault)
def _root():
    t = pathlib.Path(tempfile.mkdtemp(prefix="gmsa_"))
    (t / "x64").mkdir()
    (t / "x64" / "FF9.exe").write_bytes(b"MZ")
    (t / "Memoria.log").write_text("fake log\n", encoding="utf-8")
    return t


def _fake(faults=(), **knobs) -> FakeGame:
    f = FakeGame(_root(), render_fps=30.0)
    f.swap_qpc = None
    f.dir.mkdir(parents=True, exist_ok=True)
    (f.dir / "arm").write_text("", encoding="utf-8")
    f.armed = True
    f.state_every = 1 << 30
    FG.guest_menu_sa_stand_in(f, faults=faults)
    f.field_id, f.ui_state, f.control = 100, "FieldHUD", True
    f.save_party[0]["sa"] = [10, 3]
    f.save_party[1]["sa"] = [5]
    for k, v in knobs.items():
        setattr(f, k, v)
    return f


def _step(f, n=1):
    for _ in range(int(n)):
        f._frame_once()


def _gm(f) -> dict:
    return f._netsync_doc()["guestmenu"]


def _log(f) -> str:
    return (f.game_path / "Memoria.log").read_text(encoding="utf-8")


def _seated(faults=(), **knobs):
    """The S route: the selftest bench, `frame 7` (slot 0 the impostor char 2 'BENCH7' with SA [3, 10]; slot 1 char 1), the Menu press:
    seated."""
    f = _fake(faults, **knobs)
    f._netsync(["selftest", "1"])
    f._netsync(["bench", "1"])
    _step(f, 2)
    f._netsync(["guestmenu", "frame", "7"])
    f._menu_step("menu")
    _step(f, 4)
    assert _gm(f)["seated"], "the bench did not seat"
    return f


def _intent(f, what="duplicate"):
    f._netsync(["guestmenu", "intent", what])
    _step(f, 2)


def _member(f, c=2):
    return f._gm_sa_member(c)


def _host_sa(f, c=2):
    return dict(x for x in BW.frame_slot_sa(f._gm["frame"]["bytes"]) if x is not None)[c]


def _hex(f, *entries, epoch=None):
    ep = _gm(f)["sa"]["epoch"] if epoch is None else epoch
    return BW.gm_write_ring(ep, list(entries)).hex()


def gm1_loop(faults=()):
    f = _seated(faults)
    assert f.gm_sa_press(2, add=[5]) == 0
    sa = _gm(f)["sa"]
    queued = sa["pending"] == 1 and sa["sent"] == 1
    _intent(f)
    gm = _gm(f)
    return queued and gm["sa"]["last_answer"] == {"seq": 1, "result": "applied"} and gm["sa"]["pending"] == 0 \
        and gm["host"]["applied"] == 1 and gm["host"]["apply_count"] == 1 and _member(f)["sa"] == [3, 5, 10] and gm["sa"]["reseats"] == 1 \
        and gm["host"]["line"] == "FF9 co-op: Your partner equipped SA5 on BENCH7." and gm["sa"]["buzzes"] == 0


def gm1_slot(faults=()):
    f = _seated(faults)
    f.gm_sa_press(2, add=[5])
    _intent(f)
    gm = _gm(f)
    return gm["host"]["last_char"] == 2 and gm["host"]["last_why"] == "applied" and _host_sa(f) == [3, 5, 10]


def gm1_impact(faults=()):
    f = _seated(faults)
    f.gm_sa_press(2, add=[5])
    _intent(f)
    return _gm(f)["impactful"] == 1


def _stale(faults):
    f = _seated(faults)
    f._gm_sa["bench_host"][0]["sa"] = {3}                    # the host changed char 2's set underneath (its own menu)
    f.gm_sa_press(2, add=[5])
    _intent(f)
    return f


def gm1_stale(faults=()):
    f = _stale(faults)
    gm = _gm(f)
    return gm["sa"]["last_answer"]["result"] == "stale" and gm["host"]["refused"] == 1 and _member(f)["sa"] == [3] \
        and gm["line"]["text"] == BW.sa_line_rule(BW.SA_STALE, "BENCH7")


def gm1_buzz(faults=()):
    return _gm(_stale(faults))["sa"]["buzzes"] == 1


def gm1_redraw(faults=()):
    f = _stale(faults)
    return f.gm_sa_screen.get(2) == _member(f)["sa"] == [3]


def gm1_hold(faults=()):
    f = _seated(faults)
    f.gm_sa_press(2, add=[5])
    _step(f, 100)                                            # 3.3 s: past HoldMs
    gm = _gm(f)
    return gm["sa"]["pending"] == 0 and gm["sa"]["hold_drops"] == 1 and gm["line"]["text"] == BW.sa_line_rule(BW.SA_LOCAL_HOLD) \
        and _member(f)["sa"] == [3, 10]


def gm1_linkdown(faults=()):
    f = _seated(faults, gm_sa_link_live=False)
    code = f.gm_sa_press(2, add=[5])
    gm = _gm(f)
    return code == BW.SA_LOCAL_LINK and gm["sa"]["sent"] == 0 and gm["line"]["text"] == BW.sa_line_rule(BW.SA_LOCAL_LINK)


def gm1_viewonly(faults=()):
    f = _seated(faults, gm_sa_view_only_chars={2})
    view = _gm(f)["sa"]["view_only"]
    code = f.gm_sa_press(2, add=[5])
    return view == [2] and code == BW.SA_LOCAL_VIEW_ONLY and _gm(f)["sa"]["sent"] == 0


def gm1_once(faults=()):
    f = _seated(faults)
    f.gm_sa_press(2, add=[5])
    f._netsync(["guestmenu", "intent", "duplicate"])
    f._netsync(["guestmenu", "intent", "duplicate"])
    gm = _gm(f)
    lines = [ln for ln in _log(f).splitlines() if "BENCH7" in ln and ("seq 1" in ln) and ("applied support" in ln or "already match" in ln)]
    return gm["host"]["intents_rx"] == 1 and gm["host"]["apply_count"] == 1 and len(lines) == 1


def gm1_trip(faults=()):
    f = _seated(faults)
    f._netsync(["guestmenu", "check", "off", "capacity"])
    f._gm_sa["bench_host"][0]["max_capa"] = 8                # [3, 10] costs 7; + 11 (4) is over
    f.gm_sa_press(2, add=[11])
    _intent(f)
    gm = _gm(f)
    return gm["sa"]["last_answer"]["result"] == "engine" and _host_sa(f) == [3, 10] and _member(f)["sa"] == [3, 10] \
        and BW.log_sa_tripped("BENCH7", True, False) in _log(f)


def gm1_paths(faults=()):
    f = _seated(faults)
    f.gm_sa_press(2, add=[5], site=BW.GM_CENSUS_A1)
    _intent(f)
    f.gm_sa_press(2, remove=[5], site=BW.GM_CENSUS_A2)
    return _gm(f)["sa"]["sent"] == 2


def gm1_gap(faults=()):
    f = _seated(faults)
    _intent(f, _hex(f, _e(1, [3, 10], [3, 10], 2)))
    _intent(f, _hex(f, _e(3, [3, 10], [3, 10], 2)))
    return _gm(f)["host"]["intents_rx"] == 2 and "skips from seq 1 to 3" in _log(f)


def gm1_fresh(faults=()):
    f = _seated(faults)
    _intent(f, _hex(f, _e(40000, [3, 10], [3, 10], 2)))
    return _gm(f)["host"]["intents_rx"] == 1


def gm1_epoch(faults=()):
    f = _seated(faults)
    _intent(f, _hex(f, _e(1, [3, 10], [3, 10], 2), epoch=11))
    _intent(f, _hex(f, _e(1, [3, 10], [3, 10], 2), epoch=12))
    return _gm(f)["host"]["intents_rx"] == 2


def gm1_late(faults=()):
    f = _seated(faults)
    f.gm_sa_press(2, add=[5])
    ring = BW.gm_write_ring(_gm(f)["sa"]["epoch"], [_e(1, [3, 10], [3, 5, 10], 2)])
    _step(f, 100)                                            # the hold drops seq 1; the member snaps back
    snapped = _member(f)["sa"] == [3, 10]
    _intent(f, ring.hex())                                   # ... then the host's APPLIED arrives late
    return snapped and _member(f)["sa"] == [3, 5, 10] and "a LATE answer" in _log(f)


def gm1_no12(faults=()):
    f = _seated(faults)
    f.gm_sa_press(2, add=[5])
    f.gm_sa_frame_no12 = True
    _intent(f)
    return _gm(f)["sa"]["view_only"] == [] and _member(f)["sa"] == [3, 5, 10] and "the re-seat waits for one" in _log(f)


def gm1_chain(faults=()):
    f = _seated(faults)
    f.gm_sa_press(2, add=[5])
    f._menu_step("cancel")
    _step(f, 6)
    f._menu_step("menu")
    _step(f, 4)                                              # reopened inside the hold: re-seated from the frame (no 5)
    code = f.gm_sa_press(2, add=[11])
    gm = _gm(f)
    return gm["seated"] and code == BW.SA_LOCAL_FULL and gm["sa"]["sent"] == 1 and gm["sa"]["ring_full"] == 1


def _trigger(faults):
    f = _seated(faults)
    cat = next(m["category"] for m in f._gm["frame"]["block"]["members"] if m["char"] == 2)
    f.gm_sa_press(2, add=[60])                               # SA 60's feature forces 61 and writes category 9: TW1 trips
    _intent(f)
    return f, cat


def gm1_rollback_forced(faults=()):
    f, _cat = _trigger(faults)
    return _gm(f)["sa"]["last_answer"]["result"] == "engine" and _host_sa(f) == [3, 10]


def gm1_rollback_category(faults=()):
    f, cat = _trigger(faults)
    return next(m["category"] for m in f._gm["frame"]["block"]["members"] if m["char"] == 2) == cat


def gm1_release(faults=()):
    f = _seated(faults)
    f.gm_sa_press(2, add=[5])
    f._netsync(["guestmenu", "clear"])
    sa = _gm(f)["sa"]
    return sa["epoch"] == -1 and sa["pending"] == 0 and sa["next_seq"] == -1


def gm1_reseat_wait(faults=()):
    f = _seated(faults)
    f.gm_sa_press(2, add=[5])
    f.gm_sa_frame_no12 = True
    _intent(f)                                               # APPLIED on a frame with no section 12: the re-seat waits
    f.gm_sa_frame_no12 = False
    f._gm_sa_block(f._gm["frame"])                           # the host's next frame carries 12 again; the reader has not read it yet
    code = f.gm_sa_press(2, add=[11])
    return code == BW.SA_LOCAL_FULL and _gm(f)["sa"]["sent"] == 1 and _gm(f)["sa"]["ring_full"] == 1


def _void(faults):
    f = _seated(faults)
    f.gm_sa_host_epoch = 5
    f._gm_sa_block(f._gm["frame"])
    _step(f, 2)
    f.gm_sa_press(2, add=[5])
    _step(f, 2)
    f.gm_sa_host_epoch = 6                                   # the host restarted, and its fresh ledger adopts the ring
    _intent(f)
    return f


def gm1_void_late(faults=()):
    f = _void(faults)
    gm = _gm(f)
    return _member(f)["sa"] == [3, 5, 10] and gm["sa"]["buzzes"] == 0 and gm["sa"]["pending"] == 0


def gm1_late_line(faults=()):
    f = _seated(faults)
    f.gm_sa_press(2, add=[5])
    ring = BW.gm_write_ring(_gm(f)["sa"]["epoch"], [_e(1, [3, 10], [3, 5, 10], 2)])
    _step(f, 100)
    _intent(f, ring.hex())
    return _gm(f)["line"]["text"] == BW.sa_answer_line_rule(BW.SA_APPLIED, True, "BENCH7")


def gm1_cut_order(faults=()):
    """GM1-CUT's order LINE-THEN-CLOSE (G-33; the bench's red): a support-ability line is up (the link-down refusal stands in for the
    host's BATTLE answer that outran the cut), then the cut's close line arms: the SA line is parked (never under the close line) and
    shows once the close line ends."""
    f = _seated(faults, gm_sa_link_live=False)
    f.gm_sa_press(2, add=[5])
    words = BW.sa_line_rule(BW.SA_LOCAL_LINK, "BENCH7")
    before = _gm(f)["line"]["text"] == words
    _step(f, 4)                                              # ~130 ms: the line armed first, still live
    f._gm_request_close(BW.GM_CAUSE_CUT, 1)
    _step(f, 1)
    gm = _gm(f)
    under = gm["close_line"]["text"] is not None and gm["line"]["text"] is None
    _step(f, 125)                                            # past GuestLineMs: the close line ends, the parked line shows
    gm = _gm(f)
    after = gm["close_line"]["text"] is None and gm["line"]["text"] == words
    return before and under and after


GM1_ROWS = {"GM1-CUT-ORDER": gm1_cut_order, "GM1-RESEAT-WAIT": gm1_reseat_wait, "GM1-VOID-LATE": gm1_void_late, "GM1-LATE-LINE": gm1_late_line, "GM1-LOOP": gm1_loop, "GM1-SLOT": gm1_slot, "GM1-IMPACT": gm1_impact, "GM1-STALE": gm1_stale, "GM1-STALE-BUZZ": gm1_buzz,
            "GM1-REDRAW": gm1_redraw, "GM1-HOLD": gm1_hold, "GM1-LINKDOWN": gm1_linkdown, "GM1-VIEWONLY": gm1_viewonly, "GM1-ONCE": gm1_once,
            "GM1-TRIP": gm1_trip, "GM1-PATHS": gm1_paths, "GM1-GAP": gm1_gap, "GM1-FRESH": gm1_fresh, "GM1-RESTART-O": gm1_epoch,
            "GM1-LATE": gm1_late, "GM1-NO12": gm1_no12, "GM1-CHAIN": gm1_chain, "GM1-ROLLBACK-FORCED": gm1_rollback_forced,
            "GM1-ROLLBACK-CATEGORY": gm1_rollback_category, "GM0-RELEASE-RING": gm1_release}
FAULT_ROW = {"cas_skipped": "GM1-STALE", "no_epoch_reset": "GM1-RESTART-O", "slot_index_decoder": "GM1-SLOT",
             "impactful_on_apply": "GM1-IMPACT", "redraw_off": "GM1-REDRAW", "no_hold_expiry": "GM1-HOLD", "send_while_down": "GM1-LINKDOWN",
             "no_member_check": "GM1-VIEWONLY", "once_ledger_off": "GM1-ONCE", "tripwire_off": "GM1-TRIP", "capture_one_path": "GM1-PATHS",
             "gap_waits": "GM1-GAP", "fresh_unseeded": "GM1-FRESH", "late_ignored": "GM1-LATE", "reseat_any_frame": "GM1-NO12",
             "refusal_silent": "GM1-STALE-BUZZ", "no_chain_check": "GM1-CHAIN", "rollback_keeps_forced": "GM1-ROLLBACK-FORCED",
             "rollback_keeps_category": "GM1-ROLLBACK-CATEGORY", "release_keeps_ring": "GM0-RELEASE-RING",
             "no_reseat_wait_check": "GM1-RESEAT-WAIT", "void_not_late": "GM1-VOID-LATE", "late_line_silent": "GM1-LATE-LINE",
             "close_leaves_sa_line": "GM1-CUT-ORDER"}


def test_every_fault_has_one_row():
    assert set(FAULT_ROW) == set(FG.GUEST_MENU_SA_FAULTS) and set(FAULT_ROW.values()) <= set(GM1_ROWS)


@pytest.mark.parametrize("row", sorted(GM1_ROWS))
def test_the_clean_s179_stand_in_greens_each_gm1_row(row):
    assert GM1_ROWS[row]() is True


@pytest.mark.parametrize("fault", FG.GUEST_MENU_SA_FAULTS)
def test_each_fault_reddens_exactly_its_row(fault):
    """The fault's own row goes red; the LOOP row stays green unless the fault breaks the loop itself (a check that cannot fail is a
    defect; a fault that reddens everything is no row's fault)."""
    own = FAULT_ROW[fault]
    assert GM1_ROWS[own]((fault,)) is False, own
    loop_breakers = {"slot_index_decoder", "redraw_off"}
    if fault not in loop_breakers and own != "GM1-LOOP":
        assert GM1_ROWS["GM1-LOOP"]((fault,)) is True


def test_the_s179_key_tree_is_the_sentinels_and_published_last():
    f = _fake()
    gm = _gm(f)

    def shape(d):
        return {k: shape(v) for k, v in d.items()} if isinstance(d, dict) else None
    want = shape(BW.GUEST_MENU_SENTINELS_S179)
    got = shape(gm)
    for k in ("fp", "seat_fp", "host_fp"):                                 # `components` is null in the sentinels, a dict live
        want[k]["components"] = got[k]["components"] = None
    assert got == want and list(gm)[-2:] == ["host", "sa"]
    assert gm["host"] == BW.GUEST_MENU_HOST_SENTINELS | {"line": None}
    assert gm["sa"] == dict(BW.GUEST_MENU_SA_SENTINELS)
    assert gm["lever"] == BW.GUEST_MENU_LEVER_DEFAULTS_S179


def test_the_release_set_covers_every_s179_lever_and_restarts_the_bench_ring():
    """GM0-RELEASE by stage: each lever set OFF its default by its release-set op shows in `lever`; the harness release puts every one
    back, logs the one line, drops the bench host (its ledger starts over) and restarts the bench ring (G-42)."""
    f = _seated()
    f.gm_sa_press(2, add=[5])
    _intent(f)
    for key, op in BW.GUEST_MENU_RELEASE_SET_S179.items():
        if key == "menu":
            continue                                                       # `old` reroutes the seated press: pinned in rung 0's test
        f._netsync(["guestmenu", *op])
        assert _gm(f)["lever"][key] != BW.GUEST_MENU_LEVER_DEFAULTS_S179[key], key
    f._netsync(["guestmenu", "intent", "drop"])
    f._gm_release()
    gm = _gm(f)
    assert gm["lever"] == BW.GUEST_MENU_LEVER_DEFAULTS_S179
    assert BW.LOG_GUESTMENU_RELEASED in _log(f) and "the support-ability ledger starts over (the bench host released; guest epoch " in _log(f)
    assert f._gm_sa["bench_host"] is None and not f._gm_sa["intent_drop"] and gm["sa"]["epoch"] == -1
    assert gm["host"]["intents_rx"] == 1                                    # monotonic: the counters survive the release


def test_the_s179_ops_refuse_in_the_engines_order():
    f = _fake()
    with pytest.raises(RuntimeError) as err:
        f._netsync(["guestmenu", "apply", "on"])
    assert str(err.value) == BW.GUESTMENU_OFF_REFUSAL
    f._netsync(["selftest", "1"])
    for bad in (["apply"], ["check", "off", "nonesuch"], ["check", "off"], ["intent", "zz"], ["intent"], ["frobnicate"]):
        with pytest.raises(RuntimeError) as err:
            f._netsync(["guestmenu", *bad])
        assert str(err.value) == BW.GUESTMENU_USAGE_S179, bad
    with pytest.raises(RuntimeError) as err:
        f._netsync(["guestmenu", "intent", "drop"])
    assert str(err.value) == BW.GUESTMENU_BENCH_REFUSAL
    f._netsync(["guestmenu", "apply", "off"])                              # ANY role
    f._netsync(["guestmenu", "check", "off", "allowed"])
    assert _gm(f)["lever"]["apply"] == "off" and _gm(f)["lever"]["check"] == "allowed"
    assert BW.log_guestmenu_check_off("allowed") in _log(f) and BW.GUESTMENU_ACKS_S179[("apply", "off")] in _log(f)
    f._netsync(["bench", "1"])
    _step(f, 2)
    with pytest.raises(RuntimeError) as err:
        f._netsync(["guestmenu", "intent", "duplicate"])
    assert str(err.value) == BW.GUESTMENU_INTENT_NO_HOST
    f._netsync(["guestmenu", "frame", "7"])
    with pytest.raises(RuntimeError) as err:
        f._netsync(["guestmenu", "intent", "duplicate"])
    assert str(err.value) == BW.GUESTMENU_INTENT_NO_DUPLICATE


def test_apply_off_reaches_the_press_as_lever_and_the_s168_stand_in_keeps_its_usage():
    f = _seated()
    f._netsync(["guestmenu", "apply", "off"])
    f._menu_step("cancel")
    _step(f, 6)
    f._netsync(["guestmenu", "frame", "8"])                                # "a bench frame takes it at its next build"
    f._menu_step("menu")
    _step(f, 4)
    assert f.gm_sa_press(2, add=[5]) == BW.SA_LEVER and _gm(f)["line"]["text"] == BW.sa_line_rule(BW.SA_LEVER)
    old = FakeGame(_root(), render_fps=30.0)
    FG.guest_menu_stand_in(old)
    old._netsync(["selftest", "1"])
    with pytest.raises(RuntimeError) as err:
        old._netsync(["guestmenu", "apply", "off"])
    assert str(err.value) == BW.GUESTMENU_USAGE                            # OLD: the s168 engine has no `apply`
    assert "host" not in old._netsync_doc()["guestmenu"]


def test_the_proof_block_ends_with_the_s179_tallies():
    f = _fake()
    f._gm_proof()
    assert _log(f).rstrip().endswith(BW.GUEST_MENU_PROOF_LINES_S179[2])


def test_s179_engine_source_reads_a_clone_by_its_tag(tmp_path):
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "NetSyncGuestMenu.cs").write_bytes(b"// [ff9mapkit netsync s179] hi\r\n")
    assert FG.s179_engine_source("NetSyncGuestMenu.cs", {FG.S179_CLONE_ENV: str(tmp_path)}) == "// [ff9mapkit netsync s179] hi\n"
    (tmp_path / "x" / "NetSyncGuestMenu.cs").write_bytes(b"// s178\r\n")
    got = FG.s179_engine_source("NetSyncGuestMenu.cs", {FG.S179_CLONE_ENV: str(tmp_path)})
    assert got is None or FG.S179_TAG in got                               # untagged: falls through to the stack (none on this branch)
    base = "a\nb\nc\nd\n"
    sec = "a/x b/x\n--- a/x\n+++ b/x\n@@ -2,2 +2,3 @@\n b\n+[ff9mapkit netsync s179] new\n c\n"
    assert FG._apply_unified(base, sec) == "a\nb\n[ff9mapkit netsync s179] new\nc\nd\n"
    assert FG._apply_unified(base, sec.replace(" c\n", " z\n")) is None


# ================================================================================================ COOP_PEER
def test_coop_peer_names_the_ring_and_decodes_section_13():
    assert CP.TYPE_RING == 8 and CP.TYPE_NAMES[8] == "menuring" and CP.FREEZE_SLOT_ORDER[-1] == CP.TYPE_RING
    ring = BW.gm_write_ring(0x1234, [_e(7, [3], [3, 5], 2)])
    assert CP.describe_frame(CP.TYPE_RING, ring) == "menuring ring epoch 4660 n 1: seq 7 SA_SET char 2 (+5)"
    assert "does not walk" in CP.describe_frame(CP.TYPE_RING, b"\x02")
    st = _frame(sec13=BW.gm_write_answers(0x1234, 7, [BW.gm_sa_answer(7, 2, BW.SA_STALE)]))
    assert CP.describe_frame(CP.TYPE_STATE, st).endswith("; section 13 (11 B) guest epoch 4660 through 7 answers [7:stale]")


def test_serve_guest_intent_sends_until_through_covers_it():
    m = CP.GuestModel(intent={"at": 0.5, "char": 2, "add": [5], "remove": [3], "seq": 7}, epoch=0x1234)
    st = _frame(party=((2, [9, 3]),))
    m.on_host_frame(CP.TYPE_STATE, st, 0.0)
    assert len(m.outgoing(10.0)) == 1                                     # session second 0: not due
    out = m.outgoing(10.6)
    assert len(out) == 2 and out[-1] == CP.build_frame(CP.TYPE_RING, out[-1][CP.HEADER_SIZE:], wire=out[-1][CP.WIRE_BYTE])
    ring = BW.gm_try_read_ring(out[-1][CP.HEADER_SIZE:])
    assert ring["epoch"] == 0x1234 and ring["entries"][0]["seq"] == 7 and ring["entries"][0]["before"] == [3, 9]
    assert ring["entries"][0]["after"] == [5, 9]
    assert any(ln.startswith("INTENT sent from session second") for ln in m.tick(10.6))
    stale = _frame(party=((2, [9, 3]),), sec13=BW.gm_write_answers(0x1234, 6, []))        # a host restart's ledger short of 7
    assert not any("INTENT answered" in e for e in m.on_host_frame(CP.TYPE_STATE, stale, 10.7))
    assert len(m.outgoing(10.8)) == 2                                     # still re-sent
    other = _frame(party=((2, [9, 3]),), sec13=BW.gm_write_answers(0x9999, 7, [BW.gm_sa_answer(7, 2, 0)]))
    assert not any("INTENT answered" in e for e in m.on_host_frame(CP.TYPE_STATE, other, 10.9))        # another epoch's answers
    done = _frame(party=((2, [9, 3]),), sec13=BW.gm_write_answers(0x1234, 7, [BW.gm_sa_answer(7, 2, BW.SA_APPLIED)]))
    ev = m.on_host_frame(CP.TYPE_STATE, done, 11.0)
    assert CP.INTENT_VERDICT_LINE.format(seq=7, verdict="applied", epoch=0x1234, through=7) in ev
    assert len(m.outgoing(11.1)) == 1 and m.intent_verdict == "applied"


def test_serve_guest_intent_arguments_and_the_hex_form():
    ap = CP.build_parser()
    a = ap.parse_args(["serve-guest", "--intent-at", "2", "--intent", "2:+3,17:-40", "--intent-epoch", "0x55"])
    assert CP._intent_from(a) == {"char": 2, "add": [3, 17], "remove": [40], "at": 2.0, "seq": 1}
    assert "character 2" in CP._intent_text(a) and "85 (pinned)" in CP._intent_text(a)
    assert CP._intent_from(ap.parse_args(["serve-guest"])) is None
    with pytest.raises(ValueError):
        CP._intent_from(ap.parse_args(["serve-guest", "--intent-at", "1"]))
    with pytest.raises(ValueError):
        CP._intent_from(ap.parse_args(["serve-guest", "--intent", "2:+3:-"]))
    for bad in ("2:3:-4", "x:+1:-", "2:+1"):
        with pytest.raises(SystemExit):
            ap.parse_args(["serve-guest", "--intent", bad])
    hx = BW.gm_write_ring(0x0102, [_e(4, [1], [1, 2], 3)]).hex()
    m = CP._model_from(ap.parse_args(["serve-guest", "--intent-at", "0", "--intent-hex", hx]))
    m.pos_frame(5.0)
    out = m.outgoing(5.0)
    assert out[-1][CP.HEADER_SIZE:].hex() == hx and m.ring_epoch == 0x0102
    done = _frame(sec13=BW.gm_write_answers(0x0102, 4, [BW.gm_sa_answer(4, 3, BW.SA_NOT_LEARNED)]))
    assert any("-> not_learned" in e for e in m.on_host_frame(CP.TYPE_STATE, done, 6.0))


class _RingConn:
    """A fake WsConn for GuestSession.run: records each frame sent, stops the session once a type-8 frame went out (or after
    ``max_sends`` frames, so a broken send path can never hang the run); its reader side never yields a host frame."""

    name = "fake host"

    def __init__(self, max_sends=40):
        self.sent, self.closed, self.session, self.max_sends = [], False, None, max_sends

    def send(self, frame, *_a, **_k):
        self.sent.append(bytes(frame))
        if frame[2] == CP.TYPE_RING or len(self.sent) >= self.max_sends:
            self.session.stop("test done")

    def recv(self, poll=None):
        import time
        time.sleep(0.005)
        return None

    def close(self, *_a, **_k):
        self.closed = True


@pytest.mark.parametrize("form", ["char", "hex"])
def test_serve_guest_session_sends_the_ring_with_no_report(form):
    """GM1-INV-UNKNOWN-H / GM1-INV-PARTY-H (the s179 bench's reds): with no --report the frames due are [pos, ring], and
    GuestSession.run took slot 1 as the CONTROL frame -- control_text(None) raised before the send loop, so the ring never left and
    the connection died every intent. The control frame is picked by its type byte now: the type-8 frame goes out, nothing raises."""
    if form == "char":
        m = CP.GuestModel(intent={"at": 0, "char": 0, "add": [200], "remove": [], "seq": 1}, epoch=0x4242)
        m.on_host_frame(CP.TYPE_STATE, _frame(party=((0, [1]),)), 0.0)
    else:
        m = CP.GuestModel(intent={"at": 0, "hex": BW.gm_write_ring(77, [_e(1, [], [0], 11)])})
    lines = []
    clock = [100.0]

    def sleep(dt):
        clock[0] += dt

    conn = _RingConn()
    s = CP.GuestSession(conn, m, log=lines.append, clock=lambda: clock[0], sleep=sleep, wire=CP.WIRE_V15,
                        status_every=1e9)
    conn.session = s
    why = s.run()                                                          # must not raise
    assert why == "test done" and conn.closed
    assert any(f[2] == CP.TYPE_RING for f in conn.sent), [f[2] for f in conn.sent]
    assert conn.sent[0][2] == CP.TYPE_POS and all(f[2] != CP.TYPE_CONTROL for f in conn.sent)
    assert not any("failed" in ln for ln in lines), lines
    assert not any("now sends control" in ln for ln in lines), lines         # no control lane edge logged off the ring
    ring = BW.gm_try_read_ring(next(f for f in conn.sent if f[2] == CP.TYPE_RING)[CP.HEADER_SIZE:])
    assert ring["entries"][0]["seq"] == 1 and ring["entries"][0]["char"] == (0 if form == "char" else 11)
