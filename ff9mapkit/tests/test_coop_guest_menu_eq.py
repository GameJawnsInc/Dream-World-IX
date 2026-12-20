"""[ff9mapkit netsync s180] THE GUEST'S MAIN MENU, RUNG 2 (equipment) -- THE KIT CORE (studies/field-coop/S180-DESIGN.md sections 3-8, 9's
"Kit side" and 10): battlewire's s180 twins, fakegame's opt-in `guestmenu_eq` rung, coop_peer's `--intent-eq`, cb.fingerprint's equipment.

  * THE TWINS (pure): the kind-2 codec against bytes (the proof's own codec.eq_* vectors), the s179 reader keeping kind 2 raw, results
    16-18, the per-kind applyMask and policy bits, the `check` words, THE CONSERVATION RULE and `host.conserve`, the bag twins, THE PLAN's
    order rule, THE GATES one code each, THE APPLY with its tripwires and the in-place rollback, the per-kind LEDGER (kind 2 routed, the
    fresh-ledger STALE), the guest's HEAD / TAIL / chain / wait, section 1's slots, the words.
  * THE ENGINE PINS, by stage: a clone named by FF9_S180_CLONE carrying the s180 tag, else an s180 patch on the stack, else the WIP patch
    over the s179 image (studies/field-coop/s180/wip/s180-wip.patch), else SKIP. Constants, closed sets, literals, the catch literal's
    `guestmenu` at BW.GUEST_MENU_SENTINELS_S180, the proof's tallies DERIVED, the GM2 mutant/row pairs, and the proof's own rows EVALUATED.
  * THE STAND-IN: one GM2 row per fault; the clean s180 stand-in greens every row and each GUEST_MENU_EQ_FAULTS fault reddens ITS row.
  * COOP_PEER and cb.fingerprint.
"""
import json
import pathlib
import re
import sys
import tempfile

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
from harness import battlewire as BW                                   # noqa: E402
from harness import coop_peer as CP                                    # noqa: E402
from harness import fakegame as FG                                     # noqa: E402
from harness.fakegame import FakeGame                                  # noqa: E402

_LIT = re.compile(r'"((?:[^"\\]|\\.)*)"')
NO = BW.EQ_NO_ITEM


# ================================================================================================ THE TWINS (pure)
def _q(seq, char, flags, before, after):
    return BW.gm_eq_entry(seq, char, flags, before, after)


def test_the_s180_constants_and_names():
    assert (BW.GM_KIND_EQ_SET, BW.GM_APPLY_MASK_EQ_SET, BW.GM_POLICY_RUNG2, BW.GM_POLICY_S180, BW.GM_APPLY_MASK_S180) == (2, 0x02, 0x04, 0x06, 0x03)
    assert BW.GM_APPLY_MASK_EQ_SET & BW.GM_APPLY_MASK_SA_SET == 0 and BW.GM_POLICY_RUNG2 & BW.GM_POLICY_RUNG1 == 0
    assert (BW.GM_EQ_SLOTS, BW.GM_EQ_SET_LEN, BW.GM_RING_ENTRY_HEAD_LEN + BW.GM_EQ_SET_LEN) == (5, 22, 27)
    assert (BW.EQ_GONE, BW.EQ_BAG_FULL, BW.EQ_NOT_EQUIPPABLE, BW.EQ_LOCAL_WAIT, BW.EQ_LOCAL_STALE_ROW, NO) == (16, 17, 18, 36, 37, 255)
    assert [BW.sa_result_name_s180(c) for c in (16, 17, 18, 19)] == ["gone", "bag_full", "not_equippable", "result_19"]
    assert BW.sa_result_name(16) == "result_16" and BW.sa_result_name_by_stage(179, 17) == "result_17"     # s179 FROZEN
    assert BW.sa_result_name_by_stage(180, 17) == "bag_full" and BW.SA_RESULT_NAMES_S180[:16] == BW.SA_RESULT_NAMES
    assert [BW.sa_refusal_name_s180(c) for c in (36, 37, 32, 16, -1)] == ["wait", "stale_row", "link", "gone", "unlisted"]
    assert BW.EQ_LOCAL_WAIT > BW.SA_LOCAL_HOLD


def test_the_flags_rule():
    assert [BW.eq_flags_rule(f) for f in (0, 1, 3)] == [True, True, True]
    assert not any(BW.eq_flags_rule(f) for f in (2, 4, 5, 0x80, 0x81, 0xFF))


def test_the_eq_codec_round_trips_as_the_proofs_vector():
    """codec.eq_roundtrip: a kind-1 entry beside a kind-2 one; every slot u16 LE (300 and 65535 survive, NoItem 255), flags kept, 22 B."""
    a = BW.gm_ring_entry(9, 3, [40, 3], [3])
    bf, af = [1, NO, 300, 65535, NO], [1, 256, NO, 0, 229]
    p = BW.gm_write_ring_s180(0x1234, [a, _q(10, 5, 0x03, bf, af)])
    own = BW.gm_write_eq_set(5, 0x03, bf, af)
    assert own == bytes((5, 3)) + b"".join(v.to_bytes(2, "little") for v in bf + af) and len(own) == 22
    assert len(p) == 4 + 5 + 15 + 5 + 22 and p[24 + 2] == 2 and int.from_bytes(p[27:29], "little") == 22 and p[29:] == own
    g = BW.gm_try_read_ring_s180(p)
    assert g["epoch"] == 0x1234 and g["entries"][0]["before"] == [3, 40] and g["entries"][0]["flags"] == 0
    e = g["entries"][1]
    assert (e["seq"], e["kind"], e["char"], e["flags"], e["before"], e["after"], e["malformed"]) == (10, 2, 5, 3, bf, af, False)
    for fl in (0, 1, 3):
        assert BW.gm_try_read_ring_s180(BW.gm_write_ring_s180(2, [_q(1, 0, fl, bf, af)]))["entries"][0]["flags"] == fl
    # the s179 writer carries the precomputed body byte for byte (a kind it does not implement keeps its body)
    assert BW.gm_write_ring(0x1234, [a, _q(10, 5, 0x03, bf, af)]) == p


def test_the_eq_codec_refusals_as_the_proofs_vector():
    """codec.eq_refusals: the writer refuses flags 0x04 / 0x02 / 0x80, a short vector, None, a negative or >65535 slot (the WHOLE ring);
    the strict reader refuses a cut, a tail and a bad flags byte; the lenient walk flags each, naming its member (Body[0])."""
    ok, ok2 = [1, NO, NO, NO, NO], [2, NO, NO, NO, NO]

    def writes(fl, x, y):
        return BW.gm_write_ring_s180(1, [_q(1, 4, fl, x, y) if x is not None and y is not None else
                                         {"seq": 1, "kind": 2, "char": 4, "flags": fl, "before": x, "after": y, "body": None}]) is not None
    assert not writes(0x04, ok, ok2) and not writes(0x02, ok, ok2) and not writes(0x80, ok, ok2) and not writes(0, [0] * 4, ok2)
    assert not writes(0, ok, None) and not writes(0, [-1, 1, 1, 1, 1], ok2) and not writes(0, ok, [65536, 1, 1, 1, 1])
    assert writes(0, ok, ok2) and writes(1, ok, ok2) and writes(3, ok, ok2) and BW.gm_write_eq_set(4, 0x02, ok, ok2) is None
    good = BW.gm_write_eq_set(4, 0x01, ok, ok2)

    def one(body):
        return bytes((1, 7, 0, 1)) + (1).to_bytes(2, "little") + bytes((2,)) + len(body).to_bytes(2, "little") + body
    for bad in (good[:-1], good + b"\x00", good[:1] + b"\x04" + good[2:], good[:1] + b"\x02" + good[2:], good[:1] + b"\x81" + good[2:]):
        assert BW.gm_try_read_ring_s180(one(bad)) is None
        w = BW.gm_try_walk_ring_s180(one(bad))
        assert w["entries"][0]["malformed"] and w["entries"][0]["char"] == 4 and w["entries"][0]["before"] is None
    assert BW.gm_try_read_ring_s180(one(good))["entries"][0]["flags"] == 1
    empty = BW.gm_try_walk_ring_s180(one(b""))
    assert empty["entries"][0]["malformed"] and empty["entries"][0]["char"] == 0
    # the codec mutants
    assert BW.gm_write_eq_set(4, 0x04, ok, ok2, mut=("no_flags",)) is not None
    assert len(BW.gm_write_eq_set(4, 1, ok, ok2, mut=("u8",))) == 12
    assert BW.gm_try_read_eq_set(BW.gm_write_eq_set(4, 1, [300] * 5, ok2, mut=("u8",)), mut=("u8",))["before"] == [44] * 5


def test_the_eq_ring_cap_as_the_proofs_vector():
    """codec.eq_ring_cap: four kind-2 entries are 112 B; a fifth is refused; a mixed ring rides."""
    v = [1, 2, 3, 4, 5]
    four = [_q(k + 1, k, 0, v, v) for k in range(4)]
    p = BW.gm_write_ring_s180(1, four)
    assert len(p) == 112 == BW.GM_RING_HEAD_LEN + BW.GM_RING_CAP * 27 and BW.gm_try_read_ring_s180(p)["entries"][3]["char"] == 3
    assert BW.gm_write_ring_s180(1, four + [_q(5, 4, 0, v, v)]) is None
    assert BW.gm_write_ring_s180(1, [four[0], BW.gm_ring_entry(5, 0, [], []), four[2]]) is not None


def test_the_s179_reader_keeps_kind2_raw_and_reads_results_16_18():
    """codec.s179_reader_keeps_kind2_raw and codec.result_16_18_s179_reader."""
    s1 = BW.gm_ring_entry(1, 6, [], [2])
    eq = BW.gm_write_eq_set(7, 1, [1, 2, 3, 4, 5], [1, 2, 3, 4, 6])
    p = BW.gm_write_ring(2, [s1, BW.gm_ring_entry(2, 0, None, None, kind=2, body=eq), BW.gm_ring_entry(3, 0, None, None, kind=2, body=b"\x09\x08\x07")])
    old = BW.gm_try_read_ring(p)
    assert old["entries"][1]["before"] is None and old["entries"][1]["char"] == 0 and old["entries"][1]["body"][0] == 7
    assert BW.gm_try_read_ring_s180(p, mut=("s179_reader",))["entries"][2]["malformed"] is False
    assert BW.gm_try_read_ring_s180(p) is None
    walk = BW.gm_try_walk_ring_s180(p)
    assert walk["entries"][1]["char"] == 7 and not walk["entries"][1]["malformed"] and walk["entries"][2]["malformed"]
    assert walk["entries"][2]["char"] == 9
    l = BW.host_ledger()
    calls = []
    BW.ledger_intake(l, p, lambda e: (calls.append(e) or (BW.SA_ALREADY, False)))
    assert len(calls) == 1 and [a["result"] for a in l["last"][1:]] == [BW.SA_OLDER, BW.SA_OLDER] and l["through"] == 3
    three = [BW.gm_sa_answer(k + 1, 2, 16 + k, kind=2) for k in range(3)]
    a = BW.gm_try_read_answers(BW.gm_write_answers(4, 3, three))
    assert [x["result"] for x in a["answers"]] == [16, 17, 18] and a["answers"][1]["kind"] == 2
    assert all(BW.sa_refused_rule(c) and BW.sa_answer_buzz_rule(c) and BW.sa_line_rule(c, "Vivi") == "FF9 co-op: " + BW.SA_WORDS_REFUSED_CHANGE
               for c in (16, 17, 18))


def test_the_ring_by_stage():
    a = _q(1, 2, 0, [1, NO, NO, NO, NO], [1, NO, NO, NO, 40])
    assert BW.gm_write_ring_by_stage(180, 1, [a]) == BW.gm_write_ring_by_stage(179, 1, [a])
    p = BW.gm_write_ring_by_stage(180, 1, [a])
    assert BW.gm_try_read_ring_by_stage(179, p)["entries"][0]["after"] is None
    assert BW.gm_try_read_ring_by_stage(180, p)["entries"][0]["after"] == [1, NO, NO, NO, 40]


def test_the_masks_policy_and_check_words():
    """block.apply_mask_per_kind, lever.frame_policy_mask, the `check` words, CheckLeverActsRule (review guest-1)."""
    assert [BW.host_apply_mask_kind_rule(a, b) for a, b in ((0, 0), (1, 0), (0, 1), (1, 1))] == [3, 2, 1, 0]
    assert BW.host_apply_mask_rule_s180(True) == 0 and BW.host_apply_mask_rule_s180(False) == 3 and BW.host_apply_mask_rule(False) == 1
    assert BW.bench_policy_mask_rule(-1, 3) == 3 and BW.bench_policy_mask_rule(0x02, 3) == 1 and BW.bench_policy_mask_rule(0x06, 2) == 2
    assert BW.bench_policy_mask_rule(0x00, 3) == 0 and BW.bench_policy_mask_rule(0x04, 3) == 2
    assert BW.gm_bench_block_bits_s180() == (6, 3) and BW.gm_bench_block_bits_s180(eq_off=True) == (6, 1)
    assert BW.gm_bench_block_bits_s180(frame_policy=2) == (2, 1)
    assert BW.SA_CHECK_GATE_NAMES_S180[7:] == ("owned", "wearable", "weapon", "room", "conserve") and len(BW.SA_CHECK_GATE_NAMES_S180) == 12
    assert [BW.check_gate_index_s180(w) for w in ("owned", "conserve", "learned", "none", "x")] == [7, 11, 1, -1, -1]
    assert [g for g in range(1, 14) if BW.eq_check_skips_rule(BW.EQ_CHECK_OWNED, g)] == [10]
    assert [g for g in range(1, 14) if BW.eq_check_skips_rule(BW.EQ_CHECK_WEAPON, g)] == [8]
    assert not any(BW.eq_check_skips_rule(BW.EQ_CHECK_CONSERVE, g) for g in range(1, 14))
    assert not any(BW.sa_check_skips_rule(c, g) for c in range(7, 12) for g in range(1, 14))       # kind-2 words never touch kind 1
    assert BW.check_lever_acts_rule(11, False) == 0 and BW.check_lever_acts_rule(11, True) == 11 and BW.check_lever_acts_rule(7, False) == 7
    assert BW.log_guestmenu_check_off_s180("owned").startswith("[NetSync] harness: guestmenu check off owned -- MUTANT: the host gates skip "
                                                               "the equipment gate 10 (")
    assert "none: the apply's conservation tripwire TWE1 is off" in BW.log_guestmenu_check_off_s180("conserve")
    assert BW.log_guestmenu_check_off_s180("allowed") == BW.log_guestmenu_check_off("allowed")


def test_the_conservation_rule_and_the_conserve_key():
    bag = [[40, 1], [30, 0], [10, 2], [NO, 5]]
    roster = [{"equip": [1, 10, NO, 30, NO], "party": True}, {"equip": [1, NO, NO, NO, 40], "party": False}]
    assert BW.eq_conserve_of(bag, roster) == {40: 2, 10: 3, 1: 2, 30: 1}
    assert BW.eq_conserve_of(bag, roster, party_only=True) == {40: 1, 10: 3, 1: 1, 30: 1}     # the mutant: benched gear uncounted
    before = BW.eq_conserve_rows_of(bag, roster, [40, NO, 10])
    assert before == [40, 1, 1, 10, 2, 1]
    rec = BW.eq_conserve_record_rule(before, [40, 0, 2, 10, 2, 1])
    assert rec == [40, 1, 1, 0, 2, 10, 2, 1, 2, 1] and BW.eq_conserve_ok_rule(rec)
    assert not BW.eq_conserve_ok_rule([40, 1, 1, 0, 1]) and not BW.eq_conserve_ok_rule(None)
    assert BW.eq_conserve_record_rule([40, 1, 1], [41, 1, 1]) is None and BW.eq_conserve_record_rule([40, 1], [40, 1]) is None
    assert BW.eq_conserve_key(rec) == {"40": [1, 1, 0, 2], "10": [2, 1, 2, 1], "ok": True}
    assert BW.eq_conserve_key(None) == {"ok": False}


def test_the_bag_twins_match_stocks_body():
    """eq.bag_twin_matches_stock: top up a live row (clamped at 99), else the FIRST hole, else append; remove from the first live row."""
    bag = [[1, 98], [2, 0], [3, 0]]
    seen = []
    assert BW.eq_bag_add(bag, 1, 5, lambda i, n: seen.append((i, n))) == 1 and bag[0] == [1, 99] and seen == [(1, 99)]
    assert BW.eq_bag_add(bag, 7, 1) == 1 and bag[1] == [7, 1] and len(bag) == 3
    assert BW.eq_bag_add(bag, 8, 120) == 99 and bag[2] == [8, 99]
    assert BW.eq_bag_add(bag, 9, 1) == 1 and bag[3] == [9, 1] and BW.eq_bag_add(bag, NO, 1) == 0
    assert BW.eq_bag_add([[2, 0]], 7, 1, mut=("no_hole_reuse",)) == 1
    nb = [[2, 0]]
    BW.eq_bag_add(nb, 7, 1, mut=("no_hole_reuse",))
    assert nb == [[2, 0], [7, 1]]
    assert BW.eq_bag_remove(bag, 7, 3) == 1 and bag[1] == [7, 0] and BW.eq_bag_remove(bag, 7, 1) == 0
    assert BW.eq_bag_get(bag, 7) is None and BW.eq_bag_get(bag, 9) is bag[3]


def test_the_plans_order_rule_counterexamples():
    """eq.apply_order_counterexamples: X moving between slots over no stack (bag 0) must add first; over a full stack (99) remove first;
    a moved id adds first unless bag + released passes 99 (review save-2); each mutant breaks one."""
    pl = BW.eq_plan_of([], [1, 10, NO, NO, NO], [1, NO, NO, NO, 10])
    assert pl["ids"] == [10] and pl["taken"] == {10: 1} and pl["released"] == {10: 1} and pl["remove_first"][10] is False
    assert BW.eq_net_of(pl, 10) == 0
    full = BW.eq_plan_of([[10, 99]], [1, 10, NO, NO, NO], [1, NO, NO, NO, 10])
    assert full["remove_first"][10] is True and BW.eq_net_of(full, 10) == 99
    assert BW.eq_plan_of([], [1, 10, NO, NO, NO], [1, NO, NO, NO, 10], mut=("removes_first",))["remove_first"][10] is True
    assert BW.eq_plan_of([[10, 99]], [1, 10, NO, NO, NO], [1, NO, NO, NO, 10], mut=("offs_first",))["remove_first"][10] is False
    assert BW.eq_plan_of([[10, 1]], [1, 10, NO, NO, NO], [1, NO, NO, NO, 10], mut=("have_rule",))["remove_first"][10] is True
    swap = BW.eq_plan_of([[11, 1]], [1, 10, NO, NO, NO], [1, 11, NO, NO, NO])
    assert swap["ids"] == [10, 11] and swap["remove_first"] == {10: True, 11: True} and BW.eq_net_of(swap, 10) == 1


def _world(equip=(1, 10, NO, 30, NO), bag=None, char=2):
    p = BW.eq_player(char, equip, name="BENCH7", capa=5, max_capa=9)
    party = [p, None, None, None]
    bag = [[1, 3], [11, 1], [40, 1], [30, 99], [3, 1]] if bag is None else bag
    items = FG.fake_eq_items()
    f = BW.eq_facts(party=party, items=items)
    return f, p, BW.eq_world(bag, [p], 0, FG.FAKE_EQ_MOONSTONE)


def _gate(after, before=None, deleted=(), mut=(), **kw):
    f, p, w = _world(**kw)
    e = {"before": list(before if before is not None else p["equip"]), "after": list(after)}
    return BW.eq_host_gates(f, p, w["bag"], e, deleted=deleted, mut=mut)


def test_the_gates_one_code_each_and_each_deleted_gate_passes():
    """eqgate.*: one refusal per gate, cheapest first; each case's gate deleted passes it (the INV mutants)."""
    base = [1, 10, NO, 30, NO]
    cases = {"unknown": ([1, 10, NO, 30, 300], (), BW.SA_UNKNOWN, 5), "stale": ([1, 11, NO, 30, NO], [1, NO, NO, 30, NO], BW.SA_STALE, 7),
             "already": (base, [1, 11, NO, 30, NO], BW.SA_ALREADY, None), "weapon": ([NO, 10, NO, 30, NO], (), BW.SA_NOT_ALLOWED, 8),
             "wrong_slot": ([1, 10, NO, 30, 11], (), BW.EQ_NOT_EQUIPPABLE, 9), "unwearable": ([3, 10, NO, 30, NO], (), BW.EQ_NOT_EQUIPPABLE, 9),
             "potion": ([1, 10, NO, 30, 236], (), BW.EQ_NOT_EQUIPPABLE, 9), "gone": ([1, 10, NO, 31, NO], (), BW.EQ_GONE, 10),
             "bag_full": ([1, 10, NO, NO, NO], (), BW.EQ_BAG_FULL, 11)}
    for name, (after, before, want, gate) in cases.items():
        assert _gate(after, before or None) == want, name
        if gate is not None:
            assert _gate(after, before or None, deleted=(gate,)) != want, name
    assert _gate([1, 10, NO, 30, 40]) == BW.SA_PASS and _gate([1, 11, NO, 30, 40]) == BW.SA_PASS
    assert _gate([NO, 10, NO, 30, NO], before=[NO, 10, NO, 30, NO], equip=(NO, 10, NO, 30, NO)) == BW.SA_ALREADY
    f, p, w = _world()
    for kw, want in (({"apply_mask": 1}, BW.SA_LEVER), ({"caps_on": False}, BW.SA_LEVER), ({"gmode": 2}, BW.SA_BATTLE),
                     ({"ui_state": "Shop"}, BW.SA_BUSY), ({"ui_state": "PartySetting"}, BW.SA_BUSY), ({"host_scene": True}, BW.SA_BUSY),
                     ({"no_control_hud": True}, BW.SA_BUSY), ({"ui_state": "BattleHUD"}, BW.SA_BATTLE)):
        g = BW.eq_facts(party=f["party"], items=f["items"], **kw)
        assert BW.eq_host_gates(g, p, w["bag"], {"before": p["equip"], "after": [1, 10, NO, 30, 40]}) == want, kw
    g = BW.eq_facts(party=f["party"], items=f["items"], ui_state="Shop")
    assert BW.eq_host_gates(g, p, w["bag"], {"before": p["equip"], "after": [1, 10, NO, 30, 40]}, mut=("shop_passes",)) == BW.SA_PASS
    assert BW.eq_host_gates(f, None, w["bag"], {"before": p["equip"], "after": p["equip"]}) == BW.SA_NOT_IN_PARTY
    assert BW.eq_host_gates(f, p, w["bag"], {"before": [1], "after": p["equip"]}) == BW.SA_MALFORMED
    g = BW.eq_facts(party=f["party"], items=f["items"], check_off=BW.EQ_CHECK_OWNED)
    assert BW.eq_host_gates(g, p, w["bag"], {"before": p["equip"], "after": [1, 10, 21, 30, NO]}) == BW.SA_PASS
    assert BW.eq_host_gates(g, p, w["bag"], {"before": p["equip"], "after": [1, 10, NO, 31, NO]}) == BW.EQ_BAG_FULL   # the next gate
    assert BW.eq_ui_busy_rule("Shop") and not BW.eq_ui_busy_rule("Equip")
    assert BW.eq_no_control_hud_rule(False, "FieldHUD") and not BW.eq_no_control_hud_rule(False, "Equip")


def test_the_wide_cas_answers_stale():
    """GM2-WIDE (offline): a host wearing 65536 + k against a guest `before` of k answers STALE; the u16 cast (the mutant) does not."""
    after = [1, 10, NO, 30, 40]
    assert _gate(after, before=[1, 10, NO, 30, NO], equip=(1, 10, NO, 30 + 65536, NO)) == BW.SA_STALE
    assert _gate(after, before=[1, 10, NO, 30, NO], equip=(1, 10, NO, 30 + 65536, NO), mut=("u16_cas",)) != BW.SA_STALE


def _apply(after, mut=(), check=BW.SA_CHECK_NONE, **kw):
    f, p, w = _world(**kw)
    e = {"before": list(p["equip"]), "after": list(after)}
    rows = list(w["bag"])
    res, wrote, why, rec = BW.eq_apply(p, w, e, check, mut)
    return res, why, rec, p, w, rows


def test_the_apply_loop_swap_off_and_optimize_conserve():
    """GM2-LOOP-E1 / -SWAP / -OFF / -OPT host halves: applied, every touched id's total unchanged."""
    res, why, rec, p, w, _r = _apply([1, 10, NO, 30, 40])
    assert res == BW.SA_APPLIED and p["equip"][4] == 40 and BW.eq_bag_live(w["bag"], 40) == 0 and BW.eq_conserve_ok_rule(rec)
    res, why, rec, p, w, _r = _apply([1, 11, NO, 30, NO])
    assert res == BW.SA_APPLIED and BW.eq_bag_live(w["bag"], 10) == 1 and BW.eq_bag_live(w["bag"], 11) == 0 and BW.eq_conserve_ok_rule(rec)
    res, why, rec, p, w, _r = _apply([1, NO, NO, 30, NO])
    assert res == BW.SA_APPLIED and BW.eq_bag_live(w["bag"], 10) == 1 and p["equip"][1] == NO
    res, why, rec, p, w, _r = _apply([1, 11, NO, 30, 40])
    assert res == BW.SA_APPLIED and BW.eq_conserve_ok_rule(rec) and rec[0::5] == [10, 11, 40]
    # the stand-in's bench mutants: the old piece written over / never added back -- TWE1 catches each
    for m in ("slot_before_moves", "off_no_bag_add"):
        res, why, rec, p, w, _r = _apply([1, NO, NO, 30, NO], mut=(m,))
        assert res == BW.SA_ENGINE and "TWE1" in why and p["equip"] == [1, 10, NO, 30, NO], m


def test_the_trip_short_return_and_the_rollback_in_place():
    """GM2-TRIP / GM2-ROLLBACK-BAG / GM2-ROLLBACK-CAPA: `check off owned` + a not-owned piece -- the remove twin moves 0 and the apply aborts
    to ENGINE; the bag's rows are the SAME objects with the same ids and counts, the slots and capa back. The bare Change alone stays ENGINE
    (TWE1); with the tripwires off too the mint lands (the falsifier)."""
    res, why, rec, p, w, rows = _apply([1, 10, 21, 30, NO])
    assert res == BW.SA_ENGINE and why == "remove" and all(a is b for a, b in zip(w["bag"], rows)) and len(w["bag"]) == len(rows)
    assert [list(r) for r in w["bag"]] == [[1, 3], [11, 1], [40, 1], [30, 99], [3, 1]] and p["equip"] == [1, 10, NO, 30, NO]
    res, why, *_ = _apply([1, 10, 21, 30, NO], mut=("bare_change",))
    assert res == BW.SA_ENGINE and "TWE1" in why
    res, why, rec, p, w, rows = _apply([1, 10, 21, 30, NO], mut=("bare_change", "tripwire_off"))
    assert res == BW.SA_APPLIED and not BW.eq_conserve_ok_rule(rec)
    res, why, rec, p, w, rows = _apply([1, 10, 21, 30, NO], mut=("object_swap_rollback",))
    assert res == BW.SA_ENGINE and [list(r) for r in w["bag"]] == [list(r) for r in rows] and not all(a is b for a, b in zip(w["bag"], rows))


def test_the_hole_and_the_moonstone():
    """GM2-HOLE: an Off of a piece with no live row while an earlier hole exists reuses the hole -- applied (TWE4 over LIVE rows), engine
    under the `twe4_every_row` mutant. GM2-MOON: the counter nets to 0 over an applied Off; a rolled-back Off restores it."""
    bag = [[7, 0], [1, 3]]
    res, why, rec, p, w, rows = _apply([1, NO, NO, 30, NO], bag=bag)
    assert res == BW.SA_APPLIED and w["bag"][0] == [10, 1] and w["bag"][0] is rows[0]
    res, why, *_ = _apply([1, NO, NO, 30, NO], bag=[[7, 0], [1, 3]], mut=("twe4_every_row",))
    assert res == BW.SA_ENGINE and "TWE4" in why
    moon = FG.FAKE_EQ_MOONSTONE
    res, why, rec, p, w, rows = _apply([1, 10, NO, 30, NO], equip=(1, 10, NO, 30, moon), bag=[[1, 3]])
    assert res == BW.SA_APPLIED and w["moon"] == 0 and BW.eq_bag_live(w["bag"], moon) == 1
    for m in ((), ("moon_not_restored",)):                                # an abort at 99: the clamped add still raises it (stock)
        res, why, rec, p, w, rows = _apply([1, 10, NO, 30, NO], equip=(1, 10, NO, 30, moon), bag=[[moon, 99]], check=BW.EQ_CHECK_ROOM, mut=m)
        assert res == BW.SA_ENGINE and why == "add" and w["moon"] == 0, m
    for m, want in (((), 0), (("moon_not_restored",), -1)):              # the achievement call throws after the counter went down
        f, p, w = _world(equip=(1, 10, NO, 30, moon), bag=[[1, 3]])
        w["ach_throws"] = True
        res, _wr, why, _rec = BW.eq_apply(p, w, {"before": list(p["equip"]), "after": [1, 10, NO, 30, NO]}, mut=m)
        assert res == BW.SA_ENGINE and why == "fault" and w["moon"] == want and p["equip"][4] == moon, m


def test_the_rollback_restores_capa():
    """GM2-ROLLBACK-CAPA: the snapshot's cur/max capa come back (step 5: a loaded save may hold a non-derived capa); the mutant keeps the
    apply's re-derived values."""
    for m, want in (((), (5, 9)), (("capa_not_restored",), (20, 20))):
        f, p, w = _world()
        p["basis_capa"] = 20
        snap_rows = [(r, r[0], r[1]) for r in w["bag"]]
        snap = {"len": len(w["bag"]), "equip": list(p["equip"]), "capa": 5, "max_capa": 9, "moon": 0}
        p["capa"], p["max_capa"] = 0, 0                                   # the apply's FF9Play_Update re-derived them
        BW.eq_roll_back(p, w, snap_rows, snap, m)
        assert (p["capa"], p["max_capa"]) == want, m


def test_the_ledger_routes_kind2_and_answers_a_kept_ring_stale():
    """ledger.kind2_routed (kind 1 unchanged, kind 2 to its own decision, kind 3 OLDER; eq_to_sa reddens it) and ledger.fresh_kind2_stale
    (a ring kept across this host's transport start answers its kind 2 STALE without deciding; a later seq is decided; one spent arm)."""
    v = [1, NO, NO, NO, NO]
    p = BW.gm_write_ring_s180(5, [BW.gm_ring_entry(1, 6, [], [2]), _q(2, 7, 0, v, [1, 10, NO, NO, NO]),
                                  BW.gm_ring_entry(3, 0, None, None, kind=3, body=b"\x01")])
    sa, eq = [], []
    l = BW.host_ledger_s180()
    lines = []
    BW.ledger_intake_eq(l, p, lambda e: (sa.append(e["seq"]) or (BW.SA_APPLIED, True)), lambda e: (eq.append(e["seq"]) or (BW.SA_APPLIED, True)),
                        on_line=lines.append)
    assert sa == [1] and eq == [2] and [a["result"] for a in l["last"]] == [0, 0, BW.SA_OLDER] and l["apply_count"] == 2
    assert (l["eq_intents_rx"], l["eq_applied"], l["eq_apply_count"], l["eq_last_char"], l["last_kind"]) == (1, 1, 1, 7, 3)
    assert lines == ["[NetSync] guest menu: support abilities for character 0 refused (older) seq 3"]
    l2, sa2, eq2 = BW.host_ledger_s180(), [], []
    BW.ledger_intake_eq(l2, p, lambda e: (sa2.append(e["seq"]) or (BW.SA_APPLIED, True)), lambda e: (eq2.append(e) or (BW.SA_APPLIED, True)),
                        mut=("eq_to_sa",))
    assert sa2 == [1, 2] and eq2 == []
    l3 = BW.host_ledger_s180()
    BW.ledger_intake_eq(l3, p, lambda e: (BW.SA_ALREADY, False), None)
    assert l3["last"][1]["result"] == BW.SA_OLDER                          # an s179 host: kind 2 OLDER
    # the fresh-ledger rule
    l4 = BW.host_ledger_s180()
    ring = BW.gm_write_ring_s180(9, [_q(4, 2, 0, v, [1, 10, NO, NO, NO])])
    decided = []
    BW.ledger_intake_eq(l4, ring, lambda e: (0, False), lambda e: (decided.append(e["seq"]) or (BW.SA_APPLIED, True)))
    BW.ledger_reset_for_transport(l4)
    BW.ledger_reset_for_transport(l4)                                      # two starts before a ring walks keep the arm (review save-1)
    lines = []
    BW.ledger_intake_eq(l4, ring, lambda e: (0, False), lambda e: (decided.append(e["seq"]) or (BW.SA_APPLIED, True)), on_line=lines.append)
    assert decided == [4] and l4["last"][-1]["result"] == BW.SA_STALE and lines == [BW.log_eq_fresh_stale(2, 4)]
    ring2 = BW.gm_write_ring_s180(9, [_q(4, 2, 0, v, [1, 10, NO, NO, NO]), _q(5, 2, 0, [1, 10, NO, NO, NO], v)])
    BW.ledger_intake_eq(l4, ring2, lambda e: (0, False), lambda e: (decided.append(e["seq"]) or (BW.SA_APPLIED, True)))
    assert decided == [4, 5]
    l5 = BW.host_ledger_s180()
    BW.ledger_intake_eq(l5, ring, lambda e: (0, False), lambda e: (BW.SA_APPLIED, True))
    BW.ledger_reset_for_transport(l5)
    BW.ledger_reset_for_transport(l5, mut=("transport_disarms",))
    BW.ledger_intake_eq(l5, ring, lambda e: (0, False), lambda e: (BW.SA_APPLIED, True))
    assert l5["last"][-1]["result"] == BW.SA_APPLIED                       # the mutant disarmed it


def test_the_guest_head_tail_chain_and_wait():
    view = {"eq_editable": True, "wire_equip": [1, NO, NO, NO, NO]}
    H = BW.eq_head_rule
    assert H(True, True, 6, 3, view, False, 0, False) == 0
    assert H(False, True, 6, 3, view, False, 0, False) == BW.SA_LOCAL_LINK and H(True, True, -1, -1, view, False, 0, False) == BW.SA_LOCAL_LINK
    assert H(True, True, 2, 1, view, False, 0, False) == BW.SA_OLDER and H(True, False, 6, 3, view, False, 0, False) == BW.SA_OLDER
    assert H(True, True, 2, 1, view, False, 0, False, mask_only=True) == BW.SA_LEVER                 # the mutant reads LEVER
    assert H(True, True, 6, 1, view, False, 0, False) == BW.SA_LEVER
    assert H(True, True, 6, 3, None, False, 0, False) == BW.SA_LOCAL_VIEW_ONLY
    assert H(True, True, 6, 3, dict(view, eq_editable=False), False, 0, False) == BW.SA_LOCAL_VIEW_ONLY
    assert H(True, True, 6, 3, view, True, 0, False) == BW.EQ_LOCAL_WAIT and H(True, True, 6, 3, view, False, 4, False) == BW.SA_LOCAL_FULL
    assert H(True, True, 6, 3, view, False, 0, True) == BW.EQ_LOCAL_STALE_ROW
    assert BW.eq_tail_equal_rule([1, 2, 3, 4, 5], [1, 2, 3, 4, 5], [[9, 99]], [[9, 99]])
    assert not BW.eq_tail_equal_rule([1, 2, 3, 4, 5], [1, 2, 3, 4, 5], [[9, 99]], [[9, 98]])
    pend = [_q(1, 2, 0, [1, NO, NO, NO, NO], [1, 10, NO, NO, NO]), BW.gm_ring_entry(2, 3, [], [4])]
    assert BW.eq_chain_before_rule(pend, 2, [0] * 5) == [1, 10, NO, NO, NO] and BW.eq_chain_before_rule(pend, 3, [7] * 5) == [7] * 5
    assert BW.eq_wait_rule(pend, 4, 2) and not BW.eq_wait_rule(pend, 2, 2)                  # another member's equipment waits; C chains
    assert BW.eq_wait_rule(pend, 2, 1) and BW.eq_wait_rule(pend, 3, 2) and not BW.eq_wait_rule(pend, 3, 1)


def test_the_bag_reconcile_in_place_and_the_order_free_word():
    seated = [[1, 3], [40, 0], [11, 1]]
    rows = list(seated)
    got = BW.eq_reconcile_bag(seated, [[1, 3], [11, 2], [40, 1], [99, 1]])
    assert got is seated and all(a is b for a, b in zip(seated, rows)) and seated == [[1, 3], [40, 1], [11, 2], [99, 1]]
    assert BW.eq_reconcile_bag([[1, 3]], [[1, 2]], ("replace_list",)) == [[1, 2]]
    assert BW.bag_unordered_word([[11, 1], [1, 3], [1, 2], [5, 0]]) == "1:5,11:1" and BW.eq_bag_totals([]) == {}


def test_section_1_carries_the_slots():
    def seat(c, equip, sa=()):
        return (bytes((1, c, 0, 1, 0)) + bytes(16) + b"".join(int(v).to_bytes(2, "little") for v in equip) + bytes((1,)) + b"X"
                + bytes(BW._SEAT_V9) + bytes((len(sa),)) + b"".join(int(v).to_bytes(4, "little") for v in sa))
    body = seat(0, [1, 10, NO, 30, 65535], [3]) + bytes((0,)) + seat(3, [2, NO, NO, 31, 40]) + bytes((0,))
    assert BW.party_slot_equip(body) == [(0, [1, 10, 255, 30, 65535]), None, (3, [2, 255, 255, 31, 40]), None]
    assert BW.party_slot_sa(body)[0] == (0, [3]) and BW.party_slot_equip(body[:-3]) is None
    assert BW.frame_slot_equip(BW.append_section(b"", BW.SECTION_PARTY, body))[2][1][4] == 40


def test_the_words():
    L, E = BW.sa_line_rule_s180, BW.eq_line_rule
    assert L(BW.EQ_LOCAL_WAIT, "Vivi") == "FF9 co-op: Your change to Vivi is still on its way. Try again in a moment."
    assert L(BW.EQ_LOCAL_STALE_ROW) == "FF9 co-op: That item is gone. The list has been refreshed." and L(BW.SA_STALE, "V") == BW.sa_line_rule(2, "V")
    assert E(BW.SA_STALE, "Vivi") == "FF9 co-op: Your partner changed Vivi's equipment first. Try again."
    assert E(BW.EQ_GONE) == "FF9 co-op: Your partner's game no longer has that item."
    assert E(BW.EQ_BAG_FULL) == "FF9 co-op: Your partner already carries 99 of those."
    assert E(BW.EQ_NOT_EQUIPPABLE, "") == "FF9 co-op: That party member can't equip that in your partner's game."
    assert E(BW.SA_NOT_ALLOWED, "Steiner") == "FF9 co-op: Steiner must keep a weapon."
    assert E(BW.SA_OLDER) == "FF9 co-op: Your partner's co-op build can't change equipment yet."
    assert E(BW.SA_STONES) == "FF9 co-op: " + BW.SA_WORDS_REFUSED_CHANGE and E(BW.SA_BATTLE) == BW.sa_line_rule(BW.SA_BATTLE)
    assert E(BW.SA_LOCAL_VIEW_ONLY, "Vivi") == "FF9 co-op: Vivi's equipment differs from your partner's: view only."
    assert E(BW.SA_APPLIED) is None and E(BW.SA_LOCAL_HOLD) == BW.sa_line_rule(BW.SA_LOCAL_HOLD)
    K = BW.kind_answer_line_rule
    assert K(2, 0, True, "Vivi") == "FF9 co-op: Your earlier change to Vivi's equipment reached your partner's game after all."
    assert K(1, 0, True, "Vivi") == BW.sa_answer_line_rule(0, True, "Vivi") and K(2, BW.EQ_GONE, False, None) == E(BW.EQ_GONE)
    H = BW.host_eq_line_rule
    assert H([1, NO, NO, NO, NO], [1, NO, NO, NO, 40], 0, FG.fake_eq_name, "Zidane") == "FF9 co-op: Your partner put Desert Boots on Zidane."
    assert H([1, 10, NO, NO, NO], [1, NO, NO, NO, NO], 0, FG.fake_eq_name, "Zidane") == "FF9 co-op: Your partner took Leather Hat off Zidane."
    assert H(None, None, 1, None, "Zidane") == "FF9 co-op: Your partner optimized Zidane's equipment."
    assert H(None, None, 3, None, "") == "FF9 co-op: Your partner set a party member's equipment for learning abilities."
    assert H([1, 10, NO, NO, NO], [2, 11, NO, NO, NO], 0, FG.fake_eq_name, "Z") == "FF9 co-op: Your partner changed Z's equipment."
    assert BW.eq_diff_text([1, NO, NO, NO, NO], [1, NO, NO, NO, 229]) == "slot 4: 255 -> 229" and BW.eq_diff_text([1] * 5, [1] * 5) == "no change"


def test_the_harness_literals_sentinels_and_the_release_set():
    assert BW.GUESTMENU_USAGE_S180.startswith(BW.GUESTMENU_USAGE_S179) and BW.GUESTMENU_USAGE_S180.endswith(
        "; from s180 apply off|on [sa|eq|all], check off owned|wearable|weapon|room (any role), or check off conserve, shift on|off, frame "
        "policy <hex>|off (the selftest bench)")
    assert BW.guestmenu_usage_by_stage_s180(179) == BW.GUESTMENU_USAGE_S179 and BW.guestmenu_ops_by_stage_s180(180)[-1] == "shift"
    lv = BW.GUEST_MENU_LEVER_DEFAULTS_S180
    assert list(lv)[-5:] == ["apply", "check", "apply_mask", "shift", "frame_policy"] and lv["apply_mask"] == 3 and lv["frame_policy"] == "-"
    assert set(BW.GUEST_MENU_RELEASE_SET_S180) == set(lv) == set(BW.GUEST_MENU_LEVER_WORDS_S180)
    s = BW.GUEST_MENU_SENTINELS_S180
    assert list(s)[-3:] == ["host", "sa", "eq"] and tuple(s["lever"]) == tuple(lv) and list(s["host"])[-3:] == ["last_kind", "eq", "conserve"]
    assert s["fp"]["bag_unordered"] == {"before": None, "after": None} and list(s["seat_fp"])[-1] == "bag_unordered"
    assert list(s["eq"]) == ["pending", "sent", "last_answer", "reseats", "bag_reseats", "snapbacks", "local_refusals", "view_only"]
    assert "eq" not in BW.GUEST_MENU_SENTINELS_S179 and "bag_unordered" not in BW.GUEST_MENU_SENTINELS_S179["fp"]        # s179 FROZEN
    assert BW.guest_menu_sentinels_by_stage_s180(179) is BW.GUEST_MENU_SENTINELS_S179
    assert BW.guest_menu_proof_by_stage_s180(180) == (613, 395) and BW.guest_menu_proof_by_stage_s180(179) == (520, 319)
    assert BW.GUEST_MENU_PROOF_LINES_S180[2] == BW.guest_menu_proof_line(613, 395)
    assert BW.log_guestmenu_apply_s180(True, None, 0).startswith(BW.GUESTMENU_ACKS_S179[("apply", "off")])
    assert BW.log_guestmenu_apply_s180(False, None, 3) == "[NetSync] harness: guestmenu apply on"
    assert "applyMask 0x01 (b0 support abilities, b1 equipment;" in BW.log_guestmenu_apply_s180(True, "eq", 1)
    assert "stamps policy 0x02 and the applyMask a host of that policy stamps (0x01 now;" in BW.log_guestmenu_frame_policy(2, 1)
    assert len(BW.GM2_PROOF_MUTANT_ROWS) >= 70 and BW.GM2_PROOF_MUTANT_ROWS["ledger_eq_falls_to_sa"] == "ledger.kind2_routed"


# ================================================================================================ THE ENGINE PINS (by stage)
def _engine_text(file_name: str) -> str:
    text = FG.s180_engine_source(file_name)
    if text is None:
        pytest.skip(f"no s180 engine source for {file_name} -- set {FG.S180_CLONE_ENV}=<the clone's Assembly-CSharp>")
    return text


def _consts(text: str, names) -> dict:
    return {m.group(1): int(m.group(2), 0) for m in re.finditer(r"\b(" + "|".join(names) + r")\s*=\s*(0x[0-9A-Fa-f]+|-?\d+)\b(?![.\w])", text)}


EQ_CONSTANTS = {"KindEqSet": BW.GM_KIND_EQ_SET, "ApplyMaskEqSet": BW.GM_APPLY_MASK_EQ_SET, "PolicyRung2": BW.GM_POLICY_RUNG2,
                "EqSlots": BW.GM_EQ_SLOTS, "EqSetLen": BW.GM_EQ_SET_LEN, "EqFlagOptimize": BW.GM_EQ_FLAG_OPTIMIZE,
                "EqFlagAbility": BW.GM_EQ_FLAG_ABILITY, "EqGone": BW.EQ_GONE, "EqBagFull": BW.EQ_BAG_FULL,
                "EqNotEquippable": BW.EQ_NOT_EQUIPPABLE, "EqLocalWait": BW.EQ_LOCAL_WAIT, "EqLocalStaleRow": BW.EQ_LOCAL_STALE_ROW,
                "CheckOwned": BW.EQ_CHECK_OWNED, "CheckWearable": BW.EQ_CHECK_WEARABLE, "CheckWeapon": BW.EQ_CHECK_WEAPON,
                "CheckRoom": BW.EQ_CHECK_ROOM, "CheckConserve": BW.EQ_CHECK_CONSERVE, "ApplyMaskSaSet": BW.GM_APPLY_MASK_SA_SET,
                "PolicyRung1": BW.GM_POLICY_RUNG1, "RingCap": BW.GM_RING_CAP, "RingEntryHeadLen": BW.GM_RING_ENTRY_HEAD_LEN}


def test_s180_the_engine_source_resolves_without_the_clone():
    """The WIP patch applies over the s179 image (no clone needed); a clone named by the env var wins when it carries the tag."""
    gm = FG.s180_engine_source("NetSyncGuestMenu.cs", {})
    if gm is None:
        pytest.skip("no s180 patch on this branch (neither memoria-patches/s180-* nor the WIP patch)")
    assert FG.S180_TAG in gm and "internal const Byte KindEqSet = 2;" in gm


def test_s180_engine_source_reads_a_clone_by_its_tag(tmp_path):
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "Foo.cs").write_bytes(b"// [ff9mapkit netsync s180] hi\r\n")
    assert FG.s180_engine_source("Foo.cs", {FG.S180_CLONE_ENV: str(tmp_path)}) == "// [ff9mapkit netsync s180] hi\n"
    (tmp_path / "x" / "Foo.cs").write_bytes(b"// s179\r\n")
    assert FG.s180_engine_source("Foo.cs", {FG.S180_CLONE_ENV: str(tmp_path)}, wip=tmp_path / "none.patch") is None


def test_s180_the_constants_are_the_engines():
    gm = _engine_text("NetSyncGuestMenu.cs")
    got = _consts(gm, EQ_CONSTANTS)
    assert got == EQ_CONSTANTS, {k: (got.get(k), v) for k, v in EQ_CONSTANTS.items() if got.get(k) != v}
    assert "internal const Byte PolicyS180 = (Byte)(PolicyRung1 | PolicyRung2);" in gm
    assert re.search(r"EqPartMask = \{ ItemType\.Weapon, ItemType\.Helmet, ItemType\.Armlet, ItemType\.Armor, ItemType\.Accessory \}", gm)


def _array(text: str, name: str) -> list:
    m = re.search(name + r"\s*=\s*\{(.*?)\};", text, re.S)
    assert m, name
    return [_LIT.fullmatch(t.strip()).group(1) for t in re.sub(r"//[^\n]*", "", m.group(1)).split(",") if t.strip()]


def test_s180_the_closed_sets_and_the_words_are_the_engines():
    gm = _engine_text("NetSyncGuestMenu.cs")
    assert tuple(_array(gm, "SaResultNames")) == BW.SA_RESULT_NAMES_S180
    assert tuple(_array(gm, "CheckGateNames")) == BW.SA_CHECK_GATE_NAMES_S180
    lits = {s.replace('\\"', '"') for s in _LIT.findall(gm)}
    for words in ("Your partner's game no longer has that item.", "Your partner already carries 99 of those.",
                  " can't equip that in your partner's game.", " must keep a weapon.", "Your partner's game doesn't have that item.",
                  "Your partner's co-op build can't change equipment yet.", "That item is gone. The list has been refreshed.",
                  "'s equipment differs from your partner's: view only.", "'s equipment first. Try again.", "Your partner optimized ",
                  "'s equipment for learning abilities.", "'s equipment reached your partner's game after all.",
                  " is still on its way. Try again in a moment.", "none: the apply's conservation tripwire TWE1 is off", "the equipment ",
                  " (one gate at a time; `check on` re-arms it; released with the harness)", "[NetSync] guest menu: applied equipment for ",
                  ") -- nothing written", " answered stale without deciding (seq ",
                  ": a ring kept across my transport start) -- the guest presses again", " TRIPPED ", "-- rolled back, answered engine",
                  " moved no copy after the dry run passed: rolled ", "back, answered engine"):
        assert words in lits, words
    assert ("case EqLocalWait: return \"wait\";" in gm) and ("case EqLocalStaleRow: return \"stale_row\";" in gm)


def test_s180_the_harness_literals_and_acks_are_the_engines():
    gm = _engine_text("NetSyncGuestMenu.cs")
    lits = {s.replace('\\"', '"') for s in _LIT.findall(gm)}
    tail = BW.GUESTMENU_USAGE_S180[len(BW.GUESTMENU_USAGE_S179):]
    assert tail in lits
    for key in (("shift", "on"), ("shift", "off"), ("frame", "policy", "off")):
        assert BW.GUESTMENU_ACKS_S180[key] in lits, key
    off = BW.log_guestmenu_apply_s180(True, None, 0)
    assert " [s180: and b1 -- the equipment presses too; applyMask 0x" in lits and off.endswith("]")
    kind = BW.log_guestmenu_apply_s180(True, "eq", 1)
    assert " (b0 support abilities, b1 equipment; a cleared kind is refused as lever by its guest, an entry in flight answered lever; released " \
           "with the harness)" in lits and kind.startswith("[NetSync] harness: guestmenu apply off eq -- LEVER: as a host this machine stamps ")
    fp = BW.log_guestmenu_frame_policy(2, 1)
    assert " and the applyMask a host of that policy stamps (0x" in lits and fp.startswith("[NetSync] harness: guestmenu frame policy 02 -- LEVER")


def _catch_guestmenu() -> dict:
    """The catch literal's `guestmenu` block: from the clone's HarnessAgent when named, else the s180 patch's added catch line."""
    agent = FG.s180_engine_source("HarnessAgent.cs")
    lines = agent.split("\n") if agent is not None else FG.s180_patch_added("HarnessAgent.cs")
    catch = [ln for ln in lines if re.search(r'outer\.Append\("\\"netsync\\":\{\\"enabled', ln)]
    if not catch:
        pytest.skip("no s180 HarnessAgent catch literal (set FF9_S180_CLONE, or keep the s180 patch on this branch)")
    lit = "".join(_LIT.findall(catch[-1])).replace('\\"', '"')
    at = lit.rindex('"guestmenu":') + len('"guestmenu":')
    depth, end = 0, at
    for k in range(at, len(lit)):
        depth += {"{": 1, "}": -1}.get(lit[k], 0)
        if depth == 0:
            end = k + 1
            break
    return json.loads(lit[at:end])


def test_s180_the_catch_literal_carries_guestmenu_at_the_s180_sentinels():
    """THE CATCH LITERAL IS PART OF EVERY KEY ADDITION: `guestmenu` at BW.GUEST_MENU_SENTINELS_S180, key for key IN ORDER."""
    got = _catch_guestmenu()
    assert json.dumps(got) == json.dumps(BW.GUEST_MENU_SENTINELS_S180)


def test_s180_append_guest_menu_writes_the_sentinels_keys_in_order():
    from .test_coop_guest_menu import _flat_writer_keys
    agent = FG.s180_engine_source("HarnessAgent.cs")
    if agent is None:
        pytest.skip(f"AppendGuestMenu's whole body needs the clone: set {FG.S180_CLONE_ENV}")
    i = agent.index("private static void AppendGuestMenu(StringBuilder sb)")
    body = agent[i:agent.index("\n        }\n", i)]
    got = [a or b for a, b in re.findall(r'(?:Str|Num|Bool|IntList)\(sb, "(\w+)"|\\"(\w+)\\":', body) if (a or b) != "components"]
    want = _flat_writer_keys(BW.GUEST_MENU_SENTINELS_S180)
    want.remove("ok")                                                       # `conserve`: the id loop, then `ok`
    want.insert(want.index("conserve") + 1, "ok")
    assert got == ["guestmenu"] + want, got


def test_s180_the_proofs_tallies_and_mutant_rows_are_derived_from_the_source():
    gm = _engine_text("NetSyncGuestMenu.cs")
    assert BW.selftest_proof_counts(gm) == BW.GUEST_MENU_PROOF_S180 == FG.guest_menu_proof_tallies_s180(gm)
    a, b = gm.find("MutantNames = {"), gm.find("MutantRows = {")
    names = re.findall(r'"([a-z0-9_]+)"', re.sub(r"//[^\n]*", "", gm[a:gm.index("};", a)]))
    rows = re.findall(r'"([a-z0-9_.]+)"', re.sub(r"//[^\n]*", "", gm[b:gm.index("};", b)]))
    pairs = dict(zip(names, rows))
    for mutant, row in BW.GM2_PROOF_MUTANT_ROWS.items():
        assert pairs.get(mutant) == row, (mutant, pairs.get(mutant), row)


def test_s180_the_twins_pass_the_guest_menu_proofs_own_rows():
    """THE PROOF'S OWN ROWS on the s180 source: every evaluable single-expression row holds for the twins (s168's and s179's included, the
    rung-2 re-keys through the s180 twins) -- and the s180 rows the twins own are among the evaluated."""
    from .test_coop_guest_menu import _gm_py, _gm_rows
    from .test_coop_guest_menu_sa import _sa_ns
    gm = _engine_text("NetSyncGuestMenu.cs")
    ns = _sa_ns(gm)

    class _Arr(tuple):
        @property
        def Length(self):                                                 # noqa: N802 -- the C# member
            return len(self)
    ns.update(EQ_CONSTANTS)
    ns.update({"PolicyS180": BW.GM_POLICY_S180, "SaResultNames": _Arr(BW.SA_RESULT_NAMES_S180), "SaResultName": BW.sa_result_name_s180,
               "CheckGateNames": _Arr(BW.SA_CHECK_GATE_NAMES_S180), "CheckGateIndex": BW.check_gate_index_s180,
               "SaRefusalName": BW.sa_refusal_name_s180, "HostApplyMaskRule": BW.host_apply_mask_rule_s180,
               "HostApplyMaskKindRule": BW.host_apply_mask_kind_rule, "BenchPolicyMaskRule": BW.bench_policy_mask_rule,
               "EqFlagsRule": BW.eq_flags_rule, "EqCheckSkipsRule": BW.eq_check_skips_rule, "CheckLeverActsRule": BW.check_lever_acts_rule,
               "EqLineRule": BW.eq_line_rule, "EqViewOnlyLineRule": BW.eq_view_only_line_rule, "KindAnswerLineRule": BW.kind_answer_line_rule,
               "SaLineRule": BW.sa_line_rule_s180, "EqConserveRecordRule": BW.eq_conserve_record_rule, "EqConserveOkRule": BW.eq_conserve_ok_rule,
               "EqUiBusyRule": BW.eq_ui_busy_rule})
    strs = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'')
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
    for row in ("line.eq_local_words", "lever.check_words_eq"):            # the s180 rows the twins own outright
        assert row in passed, row


# ------------------------------------------------------------------------------------------------ THE TWINS AGAINST THE ENGINE'S OWN BODIES
# review twin-1: the codec, gate and check-skip twins were pinned only to vectors copied by hand, and the proof's multi-statement rows
# (codec.eq_roundtrip, codec.eq_refusals, codec.eq_ring_cap, the gate and apply rows) are lambdas the row evaluator cannot run. These tests
# DERIVE the shape from the engine's method bodies (the byte layout, the per-gate verdicts in order, the check -> gate table) and hold the
# twins to it, so an engine edit that changes behaviour without renumbering a constant turns the kit red.
def _cs_method(src: str, signature: str) -> str:
    """The brace-balanced body of the C# method whose declaration contains ``signature`` (comments stripped)."""
    i = src.index(signature)
    j = src.index("{", src.index(")", i))
    depth = 0
    for k in range(j, len(src)):
        depth += {"{": 1, "}": -1}.get(src[k], 0)
        if depth == 0:
            return re.sub(r"//[^\n]*", "", src[j:k + 1])
    raise AssertionError(f"unbalanced body: {signature}")


def _engine_eq_codec(gm: str):
    """(encode, decode) built from EqSetBodyImpl / TryReadEqSetImpl / W16 / R16 as the engine source has them (mut 0)."""
    w = _cs_method(gm, "private static Byte[] EqSetBodyImpl(")
    head = re.findall(r"b\.Add\((\w+)\);", w[:w.index("for (")])
    order = re.search(r"Int32\[\] vec = v == 0 \? (\w+) : (\w+);", w)
    assert set(head) == {"charId", "flags"} and order and set(order.groups()) == {"before", "after"} and "W16(b, vec[s])" in w, w
    w16 = _cs_method(gm, "private static void W16(")
    lo_first = w16.index("(Byte)(v & 0xFF)") < w16.index("(Byte)((v >> 8) & 0xFF)")

    def encode(char, flags, before, after):
        vals = {"charId": char, "flags": flags, "before": before, "after": after}
        out = bytearray(vals[n] & 0xFF for n in head)
        for vec in order.groups():
            for v in vals[vec]:
                lo, hi = v & 0xFF, (v >> 8) & 0xFF
                out += bytes((lo, hi) if lo_first else (hi, lo))
        return bytes(out)

    r = _cs_method(gm, "private static Boolean TryReadEqSetImpl(")
    char_at = int(re.search(r"e\.CharId = b\[(\d+)\];", r).group(1))
    flags_at = int(re.search(r"e\.Flags = b\[(\d+)\];", r).group(1))
    offs = {m.group(1): m.group(2) for m in re.finditer(r"(before|after)\[s\] = w == 1 \? b\[[^\]]+\] : R16\(b, ([^)]+)\);", r)}
    assert set(offs) == {"before", "after"}, r
    r16 = _cs_method(gm, "private static Int32 R16(")
    assert "b[at] | (b[at + 1] << 8)" in r16, r16

    def decode(b):
        at = {k: [eval(x, {"EqSlots": BW.GM_EQ_SLOTS, "s": s}) for s in range(BW.GM_EQ_SLOTS)] for k, x in offs.items()}   # noqa: S307
        return {"char": b[char_at], "flags": b[flags_at], "before": [b[o] | (b[o + 1] << 8) for o in at["before"]],
                "after": [b[o] | (b[o + 1] << 8) for o in at["after"]]}
    return encode, decode


_EQ_VECTORS = [(5, 0x03, [1, NO, 300, 65535, NO], [1, 256, NO, 0, 229]), (0, 0x00, [1, 2, 3, 4, 5], [5, 4, 3, 2, 1]),
               (7, 0x01, [NO] * 5, [0x1234, 0xABCD, 0, 1, 0xFF00]), (255, 0x01, [9, 8, 7, 6, 5], [NO, NO, 300, 301, 302])]


def test_s180_the_eq_codec_twin_matches_the_engines_own_layout():
    """EqSetBodyImpl's write order and TryReadEqSetImpl's read offsets, derived from the source: the twin writes the engine's bytes and reads
    them back as the engine reads them (a reordered head, swapped vectors or a moved offset reddens this, not only a renumbered constant)."""
    encode, decode = _engine_eq_codec(_engine_text("NetSyncGuestMenu.cs"))
    for char, flags, bf, af in _EQ_VECTORS:
        mine = BW.gm_write_eq_set(char, flags, bf, af)
        assert mine == encode(char, flags, bf, af), (char, flags)
        assert len(mine) == BW.GM_EQ_SET_LEN
        assert BW.gm_try_read_eq_set(mine) == decode(mine) == {"char": char, "flags": flags, "before": bf, "after": af}
    raw = bytes((9, 0x01)) + bytes(range(40, 60))                               # an arbitrary body with legal flags
    assert BW.gm_try_read_eq_set(raw) == decode(raw)


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).upper()


def _gate_verdicts(body: str, opener: str, ret: str) -> list:
    """[(gate, [returned names...])] in source order: each `on(N)` block up to the next one."""
    marks = [(m.start(), int(m.group(1))) for m in re.finditer(opener, body)]
    out = []
    for k, (at, g) in enumerate(marks):
        end = marks[k + 1][0] if k + 1 < len(marks) else len(body)
        out.append((g, re.findall(ret, body[at:end])))
    return out


def test_s180_the_gates_twin_answers_the_engines_verdict_per_gate():
    """HostEqGatesImpl's gates in order and the result each one returns, derived from the source, against BW.eq_host_gates' own: a gate
    that answers another code (gate 8's NOT_ALLOWED turned GONE), a reordered or a new gate reddens this."""
    import inspect
    gm = _engine_text("NetSyncGuestMenu.cs")
    eng = _gate_verdicts(_cs_method(gm, "private static Byte HostEqGatesImpl("), r"if \(on\((\d+)\)", r"return (\w+);")
    twin = _gate_verdicts(inspect.getsource(BW.eq_host_gates), r"if on\((\d+)\)", r"return (\w+)")
    assert [g for g, _ in eng] == [g for g, _ in twin] == list(BW.EQ_GATE_NUMBERS), (eng, twin)
    names = {n for _, rs in eng for n in rs}
    vals = _consts(gm, sorted(names))
    assert set(vals) == names, names - set(vals)
    for (g, er), (_, tr) in zip(eng, twin):
        assert [vals[n] for n in er] == [getattr(BW, n) for n in tr], (g, er, tr)
        assert [_snake(n) for n in er] == tr, (g, er, tr)


def test_s180_the_check_skips_twin_is_the_engines_table():
    """EqCheckSkipsRule's `case CheckX: return gate == N;` table, resolved through the source's constants, against the twin on every code."""
    gm = _engine_text("NetSyncGuestMenu.cs")
    body = _cs_method(gm, "internal static Boolean EqCheckSkipsRule(")
    cases = re.findall(r"case (\w+): return gate == (\d+);", body)
    assert cases and "return false;" in body, body
    vals = _consts(gm, [c for c, _ in cases])
    table = {vals[c]: int(g) for c, g in cases}
    for check in range(0, 13):
        for gate in range(0, 15):
            assert BW.eq_check_skips_rule(check, gate) == (table.get(check) == gate), (check, gate)


def test_s180_the_eq_wait_twin_is_the_engines_rule_on_every_kind():
    """review twin-2: EqWaitRuleImpl waits on a cross-kind entry only when one side is kind 2; the twin agrees for kinds 0..4 (a pending
    kind-3 entry never holds a kind-1 press)."""
    gm = _engine_text("NetSyncGuestMenu.cs")
    body = _cs_method(gm, "private static Boolean EqWaitRuleImpl(")
    assert "e.CharId == c && e.Kind != kind && (e.Kind == KindEqSet || kind == KindEqSet)" in body, body
    assert "kind == KindEqSet && e.Kind == KindEqSet && e.CharId != c" in body, body
    k2 = BW.GM_KIND_EQ_SET

    def engine(pending, c, kind):
        for e in pending:
            if kind == k2 and e["kind"] == k2 and e["char"] != c:
                return True
            if e["char"] == c and e["kind"] != kind and (e["kind"] == k2 or kind == k2):
                return True
        return False
    for pk in range(5):
        for pc in (1, 2):
            for kind in range(5):
                pend = [{"kind": pk, "char": pc}]
                assert BW.eq_wait_rule(pend, 2, kind) == engine(pend, 2, kind), (pk, pc, kind)
    assert BW.eq_wait_rule([{"kind": 3, "char": 2}], 2, 1) is False


# ================================================================================================ THE STAND-IN (GM2 rows, one per fault)
def _root():
    t = pathlib.Path(tempfile.mkdtemp(prefix="gmeq_"))
    (t / "x64").mkdir()
    (t / "x64" / "FF9.exe").write_bytes(b"MZ")
    (t / "Memoria.log").write_text("fake log\n", encoding="utf-8")
    return t


#: the bench seat: slot 0 the impostor char 2 'BENCH7' wearing a Dagger, a Leather Hat and a Leather Shirt; the bag holds swap stock
#: (Feather Hat), the Desert Boots, an x99 Leather Shirt stack, a Steiner-only Iron Sword and a Vivi-only Mage Staff
SEAT_EQUIP = [1, 10, NO, 30, NO]
SEAT_BAG = [[1, 3], [2, 1], [236, 2], [11, 1], [40, 1], [30, 99], [3, 1]]


def _fake(faults=(), **knobs) -> FakeGame:
    f = FakeGame(_root(), render_fps=30.0)
    f.swap_qpc = None
    f.dir.mkdir(parents=True, exist_ok=True)
    (f.dir / "arm").write_text("", encoding="utf-8")
    f.armed = True
    f.state_every = 1 << 30
    FG.guest_menu_eq_stand_in(f, faults=faults)
    f.field_id, f.ui_state, f.control = 100, "FieldHUD", True
    f.save_party[0]["sa"] = [10, 3]
    f.save_party[1]["sa"] = [5]
    f.save_party[0]["equip"] = list(SEAT_EQUIP)
    f.save_party[1]["equip"] = [3, NO, NO, NO, NO]
    f._gm_state["bag"] = [list(r) for r in SEAT_BAG]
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


def _seated(faults=(), before_frame=None, **knobs):
    f = _fake(faults, **knobs)
    f._netsync(["selftest", "1"])
    f._netsync(["bench", "1"])
    _step(f, 2)
    for op in before_frame or ():
        f._netsync(["guestmenu", *op])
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


def _host(f, c=2):
    return next(p for p in f._gm_sa["bench_host"] if p is not None and p["index"] == c)


def _hbag(f):
    return f._gm_eq["bag"]


def _totals(f):
    """The bench host's item totals, bag + worn (the conservation the save carries)."""
    return BW.eq_conserve_of(_hbag(f), [p for p in f._gm_sa["bench_host"] if p is not None])


def _hex(f, *entries):
    return BW.gm_write_ring_s180(_gm(f)["sa"]["epoch"], list(entries)).hex()


def _crafted(f, after, before=None, char=2, seq=1, flags=0):
    b = list(before) if before is not None else list(_host(f, char)["equip"]) if char == 2 else [NO] * 5
    _intent(f, _hex(f, _q(seq, char, flags, b, after)))
    return _gm(f)["host"]["eq"]["last_why"]


def gm2_loop_e1(faults=()):
    f = _seated(faults)
    t0 = _totals(f)
    code = f.gm_eq_press(2, [1, 10, NO, 30, 40])
    queued = code == 0 and _gm(f)["eq"]["pending"] == 1 and _gm(f)["eq"]["sent"] == 1
    _intent(f)
    gm = _gm(f)
    return (queued and gm["eq"]["last_answer"] == {"seq": 1, "kind": 2, "result": "applied"} and gm["eq"]["pending"] == 0
            and _host(f)["equip"][4] == 40 and BW.eq_bag_live(_hbag(f), 40) == 0 and gm["host"]["conserve"]["ok"] and _totals(f) == t0
            and gm["host"]["eq"]["applied"] == 1 and gm["host"]["eq"]["gen"] == 1 and _member(f)["equip"][4] == 40
            and gm["sa"]["reseats"] == 1 and gm["eq"]["reseats"] == 0         # [ff9mapkit netsync s180] every re-seat vs a CHANGED C (GM:6980, :7392)
            and gm["impactful"] == 1 and gm["host"]["line"] == "FF9 co-op: Your partner put Desert Boots on BENCH7.")


def gm2_loop_swap(faults=()):
    f = _seated(faults)
    t0 = _totals(f)
    f.gm_eq_press(2, [1, 11, NO, 30, NO])
    _intent(f)
    return (_gm(f)["eq"]["last_answer"]["result"] == "applied" and _host(f)["equip"][1] == 11 and BW.eq_bag_live(_hbag(f), 10) == 1
            and BW.eq_bag_live(_hbag(f), 11) == 0 and _totals(f) == t0)


def gm2_loop_off(faults=()):
    f = _seated(faults)
    f.gm_eq_press(2, [1, NO, NO, 30, NO], site="E2")
    _intent(f)
    return _gm(f)["eq"]["last_answer"]["result"] == "applied" and _host(f)["equip"][1] == NO and BW.eq_bag_live(_hbag(f), 10) == 1


def gm2_off_empty(faults=()):
    """review bench-3: an Off on an EMPTY slot 1-4 arms E2's HEAD (captures +1: the engine's `eqpress.off_empty`), buzzes, sends nothing; an
    Off on the weapon slot never reaches the HEAD (captures +0)."""
    f = _seated(faults)
    c0 = _gm(f)["captures"]
    code = f.gm_eq_press(2, list(SEAT_EQUIP), site="E2", off_slot=2)
    c1 = _gm(f)["captures"]
    weapon = f.gm_eq_press(2, list(SEAT_EQUIP), site="E2", off_slot=0)
    return (code == 0 and weapon == 0 and _gm(f)["eq"]["sent"] == 0 and f._gm_eq["stock_buzzes"] == 2 and c1 == c0 + 1
            and _gm(f)["captures"] == c1)


def gm2_off_weapon(faults=()):
    f = _seated(faults)
    return _crafted(f, [NO, 10, NO, 30, NO]) == "not_allowed" and _host(f)["equip"][0] == 1


def gm2_opt(faults=()):
    f = _seated(faults)
    t0 = _totals(f)
    f.gm_eq_press(2, [1, 11, NO, 30, 40], site="E3")
    sent = _gm(f)["eq"]["sent"]
    _intent(f)
    return sent == 1 and _host(f)["equip"] == [1, 11, NO, 30, 40] and _totals(f) == t0 and \
        f._gm_sa["host_line"]["text"] == "FF9 co-op: Your partner optimized BENCH7's equipment."


def gm2_opt_noop(faults=()):
    f = _seated(faults)
    return f.gm_eq_press(2, list(SEAT_EQUIP), site="E3") == 0 and _gm(f)["eq"]["sent"] == 0


def gm2_opt_ability(faults=()):
    f = _seated(faults)
    f._netsync(["guestmenu", "shift", "on"])
    f.gm_eq_press(2, [1, NO, NO, 30, 40], site="E3")                     # an emptied slot 1-4 is accepted
    r = f._gm_sa["ring"]["entries"]
    if len(r) != 1 or r[0]["flags"] != 0x03:
        return False
    _intent(f)
    return _host(f)["equip"] == [1, NO, NO, 30, 40] and _gm(f)["eq"]["last_answer"]["result"] == "applied"


def gm2_samerow_99(faults=()):
    f = _seated(faults)
    code = f.gm_eq_press(2, list(SEAT_EQUIP), reequip=3)
    st = f._gm_state["bag"]
    return code == 0 and _gm(f)["eq"]["sent"] == 0 and _gm(f)["eq"]["snapbacks"] == 1 and BW.eq_bag_live(st, 30) == 99 \
        and _member(f)["equip"] == SEAT_EQUIP


def gm2_staterow(faults=()):
    f = _seated(faults)
    code = f.gm_eq_press(2, [1, 10, NO, 30, 40], stale_row=True)
    return code == BW.EQ_LOCAL_STALE_ROW and _gm(f)["eq"]["sent"] == 0 and _gm(f)["line"]["text"] == BW.sa_line_rule_s180(37) \
        and _member(f)["equip"] == SEAT_EQUIP


def gm2_once(faults=()):
    f = _seated(faults)
    f.gm_eq_press(2, [1, 10, NO, 30, 40])
    f._netsync(["guestmenu", "intent", "duplicate"])
    f._netsync(["guestmenu", "intent", "duplicate"])
    gm = _gm(f)
    decided = [ln for ln in _log(f).splitlines() if "BENCH7" in ln and "seq 1" in ln and ("applied equipment" in ln or "already matches" in ln)]
    return gm["host"]["eq"]["intents_rx"] == 1 and gm["host"]["eq"]["apply_count"] == 1 and len(decided) == 1


def gm2_fresh(faults=()):
    """GM2-ONCE's offline half (section 4.7): the host's transport start, then the same ring again -- STALE without deciding."""
    f = _seated(faults)
    f.gm_eq_press(2, [1, 11, NO, 30, NO])
    _intent(f)
    _host(f)["equip"][1] = 10                                              # the ABA: the host undid it inside the hold
    BW.eq_bag_add(_hbag(f), 11, 1)
    BW.eq_bag_remove(_hbag(f), 10, 1)
    BW.ledger_reset_for_transport(f._gm_sa["ledger"])
    f._netsync(["guestmenu", "intent", f._gm_sa["ring_last"].hex()])
    return _gm(f)["host"]["eq"]["last_why"] == "stale" and _gm(f)["host"]["eq"]["apply_count"] == 1 and _host(f)["equip"][1] == 10


def gm2_hold(faults=()):
    f = _seated(faults)
    f.gm_eq_press(2, [1, 10, NO, 30, 40])
    _step(f, 100)                                                          # past HoldMs
    gm = _gm(f)
    return gm["eq"]["pending"] == 0 and gm["line"]["text"] == BW.sa_line_rule(BW.SA_LOCAL_HOLD) and _member(f)["equip"] == SEAT_EQUIP \
        and BW.eq_bag_live(f._gm_state["bag"], 40) == 1


def gm2_linkdown(faults=()):
    f = _seated(faults, gm_sa_link_live=False)
    code = f.gm_eq_press(2, [1, 10, NO, 30, 40])
    return code == BW.SA_LOCAL_LINK and _gm(f)["eq"]["sent"] == 0 and _gm(f)["eq"]["local_refusals"] == 1


def gm2_wait(faults=()):
    f = _seated(faults)
    f.gm_eq_press(2, [1, 10, NO, 30, 40])
    other = f.gm_eq_press(1, [3, 10, NO, NO, NO])
    sa = f.gm_sa_press(2, add=[5])
    return other == BW.EQ_LOCAL_WAIT and sa == BW.EQ_LOCAL_WAIT and _gm(f)["eq"]["sent"] == 1 and len(f._gm_sa["ring"]["entries"]) == 1


def gm2_inv_unwearable(faults=()):
    f = _seated(faults)
    return _crafted(f, [3, 10, NO, 30, NO]) == "not_equippable" and _host(f)["equip"][0] == 1


def gm2_inv_gone(faults=()):
    f = _seated(faults)
    return _crafted(f, [1, 10, NO, 31, NO]) == "gone" and _host(f)["equip"][3] == 30


def gm2_inv_bag_full(faults=()):
    f = _seated(faults)
    return _crafted(f, [1, 10, NO, NO, NO]) == "bag_full" and _host(f)["equip"][3] == 30


def gm2_stale_slot(faults=()):
    f = _seated(faults)
    _host(f)["equip"][1] = NO                                              # the host took the hat off first (its own menu)
    BW.eq_bag_add(_hbag(f), 10, 1)
    f.gm_eq_press(2, [1, 11, NO, 30, NO])
    _intent(f)
    gm = _gm(f)
    return gm["eq"]["last_answer"]["result"] == "stale" and _host(f)["equip"][1] == NO and _member(f)["equip"][1] == NO \
        and gm["line"]["text"] == BW.eq_line_rule(BW.SA_STALE, "BENCH7")


def gm2_wide(faults=()):
    f = _seated(faults)
    _host(f)["equip"][3] = 30 + 65536
    return _crafted(f, [1, 10, NO, 30, 40], before=[1, 10, NO, 30, NO]) == "stale" and BW.eq_bag_live(_hbag(f), 40) == 1


def gm2_slot(faults=()):
    f = _seated(faults)
    f._gm_sa["bench_host"].reverse()                                       # a host party reorder: char 2 is no longer slot 0
    return _crafted(f, [1, 10, NO, 30, 40]) == "applied" and _host(f)["equip"][4] == 40


def gm2_impact(faults=()):
    f = _seated(faults)
    _crafted(f, [1, 10, NO, 30, 40])
    return _gm(f)["impactful"] == 0


def gm2_trip(faults=()):
    f = _seated(faults)
    f._netsync(["guestmenu", "check", "off", "owned"])
    t0 = _totals(f)
    why = _crafted(f, [1, 10, 21, 30, NO])
    return why == "engine" and _totals(f) == t0 and _host(f)["equip"] == SEAT_EQUIP


def gm2_rollback_bag(faults=()):
    f = _seated(faults)
    f._netsync(["guestmenu", "check", "off", "owned"])
    rows = list(_hbag(f))
    _crafted(f, [1, 10, 21, 30, NO])
    return len(_hbag(f)) == len(rows) and all(a is b for a, b in zip(_hbag(f), rows))


def gm2_rollback_capa(faults=()):
    f = _seated(faults)
    f._netsync(["guestmenu", "check", "off", "owned"])
    _host(f)["capa"], _host(f)["max_capa"] = 4, 9
    _crafted(f, [1, 10, 21, 30, NO])
    return (_host(f)["capa"], _host(f)["max_capa"]) == (4, 9)


def gm2_hole(faults=()):
    f = _seated(faults)
    _hbag(f).insert(0, [7, 0])                                             # an earlier count-0 hole of an untouched id
    return _crafted(f, [1, NO, NO, 30, NO]) == "applied" and _hbag(f)[0] == [10, 1]


def gm2_moon(faults=()):
    f = _seated(faults)
    moon = FG.FAKE_EQ_MOONSTONE
    _host(f)["equip"][4] = moon
    f.gm_eq_ach_throws = True                                              # the rollback-in-the-path case (GmEqBenchFx.Throw)
    before = f._gm_eq["moon"]
    why = _crafted(f, [1, 10, NO, 30, NO], before=[1, 10, NO, 30, moon])
    kept = _host(f)["equip"][4] == moon and f._gm_eq["moon"] == before
    f.gm_eq_ach_throws = False
    off = _crafted(f, [1, 10, NO, 30, NO], before=[1, 10, NO, 30, moon], seq=2)
    return why == "engine" and kept and off == "applied" and _host(f)["equip"][4] == NO and f._gm_eq["moon"] == before


def gm2_reseat_bag(faults=()):
    f = _seated(faults)
    st = f._gm_state["bag"]
    rows = list(st)
    _hbag(f).append([99, 4])                                               # the host gained a row under the open menu
    f.gm_eq_press(2, [1, 10, NO, 30, 40])
    _intent(f)
    st2 = f._gm_state["bag"]
    return st2 is st and all(a is b for a, b in zip(st2, rows)) and BW.eq_bag_totals(st2) == BW.eq_bag_totals(_hbag(f)) \
        and _gm(f)["eq"]["bag_reseats"] == 1


def gm2_head_older(faults=()):
    f = _seated(faults, before_frame=(("frame", "policy", "02"),))
    code = f.gm_eq_press(2, [1, 10, NO, 30, 40])
    return code == BW.SA_OLDER and _gm(f)["eq"]["sent"] == 0 and _gm(f)["line"]["text"] == BW.eq_line_rule(BW.SA_OLDER)


def gm2_lever(faults=()):
    f = _seated(faults, before_frame=(("apply", "off", "eq"),))
    eq = f.gm_eq_press(2, [1, 10, NO, 30, 40])
    sa = f.gm_sa_press(2, add=[5])
    return eq == BW.SA_LEVER and sa == 0 and _gm(f)["lever"]["apply"] == "off" and _gm(f)["lever"]["apply_mask"] == 1


def gm2_busy_shop(faults=()):
    f = _seated(faults)
    f.gm_eq_host_ui = "Shop"
    first = _crafted(f, [1, 10, NO, 30, 40])
    f.gm_eq_host_ui = None
    second = _crafted(f, [1, 10, NO, 30, 40], seq=2)
    return first == "busy" and second == "applied"


def gm2_oldhost(faults=()):
    """Kind 2 is ROUTED (W1b): a crafted kind-2 entry reaches the equipment decision, never the SA one."""
    f = _seated(faults)
    return _crafted(f, [1, 10, NO, 30, 40]) == "applied" and _gm(f)["host"]["last_kind"] == 2


def gm2_viewonly(faults=()):
    f = _seated(faults, gm_eq_view_only_chars={2})
    view = _gm(f)["eq"]["view_only"]
    code = f.gm_eq_press(2, [1, 10, NO, 30, 40])
    return view == [2] and code == BW.SA_LOCAL_VIEW_ONLY and _gm(f)["eq"]["sent"] == 0


GM2_ROWS = {"GM2-LOOP-E1": gm2_loop_e1, "GM2-LOOP-SWAP": gm2_loop_swap, "GM2-LOOP-OFF": gm2_loop_off, "GM2-OFF-EMPTY": gm2_off_empty,
            "GM2-OFF-WEAPON": gm2_off_weapon, "GM2-OPT": gm2_opt, "GM2-OPT-NOOP": gm2_opt_noop, "GM2-OPT-ABILITY": gm2_opt_ability,
            "GM2-SAMEROW-99": gm2_samerow_99, "GM2-STALEROW": gm2_staterow, "GM2-ONCE": gm2_once, "GM2-FRESH": gm2_fresh,
            "GM2-HOLD": gm2_hold, "GM2-LINKDOWN": gm2_linkdown, "GM2-WAIT": gm2_wait, "GM2-INV-UNWEARABLE": gm2_inv_unwearable,
            "GM2-INV-GONE": gm2_inv_gone, "GM2-INV-BAG-FULL": gm2_inv_bag_full, "GM2-STALE-SLOT": gm2_stale_slot, "GM2-WIDE": gm2_wide,
            "GM2-SLOT": gm2_slot, "GM2-IMPACT": gm2_impact, "GM2-TRIP": gm2_trip, "GM2-ROLLBACK-BAG": gm2_rollback_bag,
            "GM2-ROLLBACK-CAPA": gm2_rollback_capa, "GM2-HOLE": gm2_hole, "GM2-MOON": gm2_moon, "GM2-RESEAT-BAG": gm2_reseat_bag,
            "GM2-HEAD-OLDER": gm2_head_older, "GM2-LEVER": gm2_lever, "GM2-BUSY-SHOP": gm2_busy_shop, "GM2-OLDHOST": gm2_oldhost,
            "GM2-VIEWONLY-EQ": gm2_viewonly}
#: each fault -> the row it reddens (a tuple: GM2-TRIP's falsifier is the pair)
FAULT_ROW = {"eq_to_sa": "GM2-OLDHOST", "cas_deleted": "GM2-STALE-SLOT", "u16_cas": "GM2-WIDE", "weapon_deleted": "GM2-OFF-WEAPON",
             "wearable_deleted": "GM2-INV-UNWEARABLE", "owned_deleted": "GM2-INV-GONE", "room_deleted": "GM2-INV-BAG-FULL",
             "shop_passes": "GM2-BUSY-SHOP", "slot_index_decoder": "GM2-SLOT", "impactful_on_apply": "GM2-IMPACT",
             "object_swap_rollback": "GM2-ROLLBACK-BAG", "moon_not_restored": "GM2-MOON", "capa_not_restored": "GM2-ROLLBACK-CAPA",
             "twe4_every_row": "GM2-HOLE", "slot_before_moves": "GM2-LOOP-SWAP", "off_no_bag_add": "GM2-LOOP-OFF",
             "fresh_decides_eq": "GM2-FRESH", "once_ledger_off": "GM2-ONCE", "mask_ignored": "GM2-LEVER", "head_mask_only": "GM2-HEAD-OLDER",
             "send_while_down": "GM2-LINKDOWN", "cross_kind_chain": "GM2-WAIT", "no_row_check": "GM2-STALEROW", "batch_partial": "GM2-OPT",
             "equal_tail_enqueues": "GM2-OPT-NOOP", "capture_one_optimizer": "GM2-OPT-ABILITY", "off_empty_forwards": "GM2-OFF-EMPTY",
             "tail_ignores_bag": "GM2-SAMEROW-99", "replace_list": "GM2-RESEAT-BAG", "no_eq_member_check": "GM2-VIEWONLY-EQ",
             "no_hold_expiry": "GM2-HOLD"}
PAIRED = {("bare_change", "tripwire_off"): "GM2-TRIP"}


def test_every_fault_has_one_row():
    covered = set(FAULT_ROW) | {f for pair in PAIRED for f in pair}
    assert covered == set(FG.GUEST_MENU_EQ_FAULTS) and set(FAULT_ROW.values()) | set(PAIRED.values()) <= set(GM2_ROWS)


@pytest.mark.parametrize("row", sorted(GM2_ROWS))
def test_the_clean_s180_stand_in_greens_each_gm2_row(row):
    assert GM2_ROWS[row]() is True


@pytest.mark.parametrize("fault", sorted(FAULT_ROW))
def test_each_fault_reddens_exactly_its_row(fault):
    """The fault's own row goes red; the LOOP row stays green unless the fault breaks the loop itself."""
    own = FAULT_ROW[fault]
    assert GM2_ROWS[own]((fault,)) is False, own
    loop_breakers = {"slot_index_decoder", "eq_to_sa", "impactful_on_apply"}
    if fault not in loop_breakers and own != "GM2-LOOP-E1":
        assert GM2_ROWS["GM2-LOOP-E1"]((fault,)) is True


def test_gm2_trip_needs_both_mutants():
    """GM2-TRIP's falsifier: `short_return_ignored` (the bare Change) alone stays ENGINE through TWE1; the tripwires off alone never reach
    a tripwire (the abort precedes them); both together let the mint land."""
    assert gm2_trip(("bare_change",)) is True and gm2_trip(("tripwire_off",)) is True
    assert gm2_trip(("bare_change", "tripwire_off")) is False


def test_the_s180_key_tree_is_the_sentinels_and_published_last():
    f = _fake()
    gm = _gm(f)

    def shape(d):
        return {k: shape(v) for k, v in d.items()} if isinstance(d, dict) else None
    want = shape(BW.GUEST_MENU_SENTINELS_S180)
    got = shape(gm)
    for k in ("fp", "seat_fp", "host_fp"):
        want[k]["components"] = got[k]["components"] = None
    assert got == want and list(gm)[-3:] == ["host", "sa", "eq"]
    assert gm["eq"] == BW.GUEST_MENU_EQ_SENTINELS and gm["host"]["conserve"] == {"ok": False}
    assert gm["host"]["eq"] == BW.GUEST_MENU_HOST_EQ_SENTINELS and gm["host"]["last_kind"] == -1
    assert gm["lever"] == BW.GUEST_MENU_LEVER_DEFAULTS_S180


def test_the_release_set_covers_every_s180_lever():
    f = _seated()
    f.gm_eq_press(2, [1, 10, NO, 30, 40])
    _intent(f)
    for key, op in BW.GUEST_MENU_RELEASE_SET_S180.items():
        if key == "menu":
            continue
        f._netsync(["guestmenu", *op])
        assert _gm(f)["lever"][key] != BW.GUEST_MENU_LEVER_DEFAULTS_S180[key], key
    f._gm_release()
    gm = _gm(f)
    assert gm["lever"] == BW.GUEST_MENU_LEVER_DEFAULTS_S180 and f._gm_eq["bag"] is None
    assert gm["host"]["eq"]["intents_rx"] == 1                             # monotonic: the counters survive the release


def test_the_s180_ops_refuse_in_the_engines_order():
    f = _fake()
    f._netsync(["selftest", "1"])
    for bad in (["apply", "off", "both"], ["check", "off", "nonesuch"], ["shift"], ["frame", "policy", "zz"], ["frobnicate"]):
        with pytest.raises(RuntimeError) as err:
            f._netsync(["guestmenu", *bad])
        assert str(err.value) == BW.GUESTMENU_USAGE_S180, bad
    for bench_only in (["shift", "on"], ["frame", "policy", "02"], ["check", "off", "conserve"]):
        with pytest.raises(RuntimeError) as err:
            f._netsync(["guestmenu", *bench_only])
        assert str(err.value) == BW.GUESTMENU_BENCH_REFUSAL, bench_only
    f._netsync(["guestmenu", "apply", "off", "eq"])                       # ANY role
    f._netsync(["guestmenu", "check", "off", "owned"])
    lv = _gm(f)["lever"]
    assert (lv["apply"], lv["apply_mask"], lv["check"]) == ("off", 1, "owned")
    assert BW.log_guestmenu_apply_s180(True, "eq", 1) in _log(f) and BW.log_guestmenu_check_off_s180("owned") in _log(f)
    f._netsync(["guestmenu", "apply", "on"])
    assert _gm(f)["lever"]["apply_mask"] == 3
    old = FakeGame(_root(), render_fps=30.0)
    FG.guest_menu_sa_stand_in(old)
    old._netsync(["selftest", "1"])
    with pytest.raises(RuntimeError) as err:
        old._netsync(["guestmenu", "shift", "on"])
    assert str(err.value) == BW.GUESTMENU_USAGE_S179                       # OLD: the s179 engine has no `shift`
    assert "eq" not in old._netsync_doc()["guestmenu"]


def test_the_bench_frame_carries_the_s180_bits_and_the_slots():
    f = _seated()
    fr = f._gm["frame"]["bytes"]
    assert BW.sa_block_bits_rule(fr) == (6, 3) and BW.frame_slot_equip(fr)[0] == (2, SEAT_EQUIP)
    f2 = _seated(before_frame=(("apply", "off", "sa"),))
    assert BW.sa_block_bits_rule(f2._gm["frame"]["bytes"]) == (6, 2)
    gm = _gm(f)
    assert gm["seat_fp"]["bag_unordered"] == BW.bag_unordered_word(f._gm_state["bag"]) and gm["fp"]["bag_unordered"]["before"] is not None


def test_the_proof_block_ends_with_the_s180_tallies():
    f = _fake()
    f._gm_proof()
    assert _log(f).rstrip().endswith(BW.GUEST_MENU_PROOF_LINES_S180[2])


# ================================================================================================ COOP_PEER
def _peer_frame(*, sec13=None, party=((2, [1, 10, NO, 30, NO]),)):
    body = bytearray()
    for c, eq in party:
        body += bytes((1, c)) + bytes(19) + b"".join(int(v).to_bytes(2, "little") for v in eq) + bytes((1,)) + b"X" + bytes(BW._SEAT_V9)
        body += bytes((0,))
    body += bytes(4 - len(party))
    fr = BW.append_section(b"", BW.SECTION_PARTY, bytes(body))
    fr = BW.append_section(fr, 12, BW.gm_write_menu_block(6, 3, 0, (), [BW.gm_member(c, 0, 1, 0, 0) for c, _e in party]))
    if sec13 is not None:
        fr = BW.append_section(fr, 13, sec13)
    return fr


def test_coop_peer_describes_kind_2_and_the_new_codes():
    ring = BW.gm_write_ring_s180(0x1234, [_q(7, 2, 1, [1, NO, NO, NO, NO], [1, NO, NO, NO, 40])])
    assert CP.describe_frame(CP.TYPE_RING, ring) == "menuring ring epoch 4660 n 1: seq 7 EQ_SET char 2 flags 0x01 (slot 4: 255 -> 40)"
    st = _peer_frame(sec13=BW.gm_write_answers(0x1234, 7, [BW.gm_sa_answer(7, 2, BW.EQ_GONE, kind=2)]))
    assert CP.describe_frame(CP.TYPE_STATE, st).endswith("answers [7:gone (eq)]")


def test_serve_guest_intent_eq_takes_before_from_section_1():
    m = CP.GuestModel(intent={"eq": True, "char": 2, "flags": 0, "before": None, "after": [1, 10, NO, 30, 40], "at": 0.5, "seq": 3},
                      epoch=0x1234)
    m.pos_frame(10.0)
    assert len(m.outgoing(10.6)) == 1                                     # due, but no section 1 names char 2 yet
    assert any("INTENT waiting" in ln for ln in m.tick(10.6))
    m.on_host_frame(CP.TYPE_STATE, _peer_frame(), 10.7)
    out = m.outgoing(10.8)
    ring = BW.gm_try_read_ring_s180(out[-1][CP.HEADER_SIZE:])
    e = ring["entries"][0]
    assert ring["epoch"] == 0x1234 and (e["seq"], e["kind"], e["char"], e["before"], e["after"]) == (3, 2, 2, [1, 10, NO, 30, NO], [1, 10, NO, 30, 40])
    done = _peer_frame(sec13=BW.gm_write_answers(0x1234, 3, [BW.gm_sa_answer(3, 2, BW.EQ_BAG_FULL, kind=2)]))
    ev = m.on_host_frame(CP.TYPE_STATE, done, 11.0)
    assert CP.INTENT_VERDICT_LINE.format(seq=3, verdict="bag_full", epoch=0x1234, through=3) in ev and m.intent_verdict == "bag_full"


def test_serve_guest_intent_eq_arguments():
    ap = CP.build_parser()
    a = ap.parse_args(["serve-guest", "--intent-at", "2", "--intent-eq", "3:1:2,255,255,31,40>2,255,255,30,40"])
    it = CP._intent_from(a)
    assert it == {"eq": True, "char": 3, "flags": 1, "before": [2, 255, 255, 31, 40], "after": [2, 255, 255, 30, 40], "at": 2.0, "seq": 1}
    assert "character 3 equipment" in CP._intent_text(a)
    for spec in ("0:0:>1,255,255,30,40", "0:0:1,255,255,30,40"):
        assert CP._intent_from(ap.parse_args(["serve-guest", "--intent-at", "1", "--intent-eq", spec]))["before"] is None
    assert "the host's section-1 slots" in CP._intent_text(ap.parse_args(["serve-guest", "--intent-at", "1", "--intent-eq", "0:0:>1,2,3,4,5"]))
    for bad in ("0:0:1,2,3", "0:0:1,2,3,4,5>1,2,3,4,5>1", "x:0:1,2,3,4,5", "0:0:1,2,3,4,70000", "0:256:1,2,3,4,5"):
        with pytest.raises(SystemExit):
            ap.parse_args(["serve-guest", "--intent-eq", bad])
    with pytest.raises(ValueError):
        CP._intent_from(ap.parse_args(["serve-guest", "--intent-at", "1", "--intent-eq", "0:0:1,2,3,4,5", "--intent", "2:+3:-"]))
    m = CP.GuestModel(intent={"eq": True, "char": 2, "flags": 2, "before": [1] * 5, "after": [2] * 5, "at": 0.0, "seq": 1}, epoch=1)
    m.pos_frame(5.0)
    assert len(m.outgoing(5.0)) == 1 and m.intent_verdict == "refused locally"                  # b1 without b0 never encodes


# ================================================================================================ cb.fingerprint
def test_the_fingerprint_carries_equipment_and_item_totals():
    sys.path.insert(0, str(REPO / "studies" / "test-harness" / "scenarios"))
    import _coop_battle as cb
    tree = {"40000_Common": {"players": [{"name": "Zidane", "info": {"slot_no": 0}, "equip": [1, 10, 255, 30, 255]},
                                         {"name": "Vivi", "info": {"slot_no": 1}, "equip": [3, 255, 255, 255, 255]}],
                             "items": [{"id": 40, "count": 1}, {"id": 30, "count": 99}, {"id": 30, "count": 2}, {"id": 7, "count": 0}]}}
    fp = cb._fp_from_tree(tree)
    assert fp["equip"] == [(0, (1, 10, 255, 30, 255)), (1, (3, 255, 255, 255, 255))]
    assert fp["item_totals"] == [(30, 101), (40, 1)]
    moved = json.loads(json.dumps(tree))
    moved["40000_Common"]["players"][0]["equip"][4] = 40
    moved["40000_Common"]["items"][0]["count"] = 0
    fp2 = cb._fp_from_tree(moved)
    assert fp2["equip"] != fp["equip"] and fp2["item_totals"] == [(30, 101)] and fp2["players"] == fp["players"]
    reorder = json.loads(json.dumps(tree))
    reorder["40000_Common"]["items"].reverse()
    assert cb._fp_from_tree(reorder)["item_totals"] == fp["item_totals"]
