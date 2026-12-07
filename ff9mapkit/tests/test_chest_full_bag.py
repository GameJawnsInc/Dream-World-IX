"""A chest checks the bag before it gives -- stock's full-bag arm (Dali/Storage 407).

Before: a chest opened with 99 of its item already held said "Received", latched open and gave nothing
(AddItem clamps at 99), so the item was lost for good. Stock opens the lid, and only with room gives,
latches and says "Received"; without room it says "Cannot carry another X.", plays the lid backwards
and stays unopened, so the player can come back.

THE ORACLE is stock's own bytes: the lid-close arm is copied from Dali/Storage 407 byte-for-byte, and
the "Cannot carry" line is stock's txid 55 entry with its own box geometry.
"""
from __future__ import annotations

import pytest

from ff9mapkit import build, dialogue, items
from ff9mapkit.content import chest as C
from ff9mapkit.content import event as E
from ff9mapkit.content import region as R
from ff9mapkit.eb import opcodes

BASE = ('[field]\nid = 4003\nname = "Z"\nscript_id = "Z"\n\n'
        '[camera]\npitch = 48\ndistance = 4500\nfov = 42.2\n\n'
        '[player]\nspawn = [1900, -1900]\n\n'
        '[walkmesh]\nquad = [[-2000,-2000],[2000,-2000],[2000,2000],[-2000,2000]]\n\n')

# Dali/Storage 407 (field 407), the full-bag arm's lid close: SetAnimationInOut(GetAnimDuration(7336) - 1, 0)
# + SetAnimationFlags(0, 0) + RunAnimation(7336) + WaitAnimation() + SetAnimationInOut(0, 255)
STOCK_LID_CLOSE = bytes.fromhex("3d017da81c6a7d0100157f00" "3f000000" "4000a81c" "41" "3d0000ff")
STOCK_ROOM_GUARD = bytes.fromhex("057dec00647d6300187f")       # GetItemCount(236) < 99 (field 407's chest)


def load(tmp_path, body, tag="z"):
    p = tmp_path / f"{tag}.field.toml"
    p.write_text(BASE + body, encoding="utf-8")
    return build.FieldProject.load(p)


def built(tmp_path, body, tag="z"):
    proj = load(tmp_path, body, tag)
    tx = build.collect_text(proj)
    eb = build.build_script(proj, "us", tx[1], chest_txids=tx[7])
    return proj, tx[0], tx[7], eb


def arms(handler, item_id, count=1):
    """``(then_arm, else_arm)`` of the room check in a handler: cond + 02 <len(then)+3> then 01 <len(else)> else."""
    cond = R.cond_item_count_lt(item_id, 100 - count)
    i = handler.index(cond) + len(cond)
    assert handler[i] == R.JMP_FALSE
    then_len = int.from_bytes(handler[i + 1:i + 3], "little", signed=True) - 3
    then = handler[i + 3:i + 3 + then_len]
    hop = handler[i + 3 + then_len:i + 6 + then_len]
    assert hop[0] == 0x01, "the then-arm ends in the hop over the else-arm"
    else_len = int.from_bytes(hop[1:3], "little", signed=True)
    return then, handler[i + 6 + then_len:i + 6 + then_len + else_len]


# =========================================================================== the handler, against stock
def test_the_lid_closes_with_stocks_own_bytes():
    assert C.lid_close(7336) == STOCK_LID_CLOSE
    assert R.cond_item_count_lt(236, C.ITEM_CAP + 1 - 1) == STOCK_ROOM_GUARD


def test_with_room_it_gives_and_latches_without_room_it_says_so_and_stays_shut():
    give = E.give_item(236, 1)
    h = C.build_chest_open(8720, give=give, received_text_id=600, payload_value=236,
                           space_item=236, count=1, full_text_id=601)
    then, other = arms(h, 236)
    latch = R.set_var(C.CHEST_FLAG_CLASS, 8720, 1)
    assert give in then and latch in then and opcodes.window_sync(7, 0, 600) in then
    assert opcodes.set_stand_animation(C.OPEN_POSE) in then, "the open pose is held only when looted"
    assert give not in other and latch not in other and opcodes.set_stand_animation(C.OPEN_POSE) not in other
    assert other == opcodes.set_text_variable(0, 236) + opcodes.window_sync(7, 0, 601) + C.lid_close(C.OPEN_ANIM)
    assert h.index(opcodes.run_animation(C.OPEN_ANIM)) < h.index(R.cond_item_count_lt(236, 99)), \
        "the lid opens first, as in stock -- the check comes after"


@pytest.mark.parametrize("count,limit", [(1, 99), (5, 95), (99, 1)])
def test_the_check_counts_the_whole_gift(count, limit):
    """AddItem clamps at 99: a check for one item would still lose the rest of a bigger gift."""
    h = C.build_chest_open(8720, give=E.give_item(236, count), received_text_id=600, payload_value=236,
                           space_item=236, count=count, full_text_id=601)
    assert R.cond_item_count_lt(236, limit) in h


def test_a_gil_chest_and_an_unchecked_handler_are_byte_identical_to_before():
    for kw in ({"give": E.give_gil(500), "payload_value": 500}, {"give": E.give_item(236, 1), "payload_value": 236}):
        h = C.build_chest_open(8720, received_text_id=600, **kw)
        assert h == b"".join([
            R.flag_gate(C.CHEST_FLAG_CLASS, 8720, require_set=False), C.chest_lid_sfx(),
            opcodes.run_animation(C.OPEN_ANIM), opcodes.wait_animation(), opcodes.set_stand_animation(C.OPEN_POSE),
            opcodes.encode(C.RUN_SOUND_CODE3, C.SFX_BANK, C.ITEM_JINGLE, *C.SFX_PARAMS), kw["give"],
            opcodes.set_text_variable(0, kw["payload_value"]), opcodes.window_sync(7, 0, 600),
            R.set_var(C.CHEST_FLAG_CLASS, 8720, 1), opcodes.encode(C.SET_OBJECT_FLAGS, C.CHEST_FLAGS_OPEN),
            opcodes.RETURN])


def test_a_check_with_no_box_to_show_is_refused():
    with pytest.raises(ValueError):
        C.build_chest_open(8720, give=E.give_item(236, 1), received_text_id=600, payload_value=236, space_item=236)
    with pytest.raises(ValueError):
        C.build_chest_open(8720, give=E.give_item(236, 100), received_text_id=600, payload_value=236,
                           space_item=236, count=100, full_text_id=601)


# =========================================================================== the build wires it
def test_every_item_chest_the_build_makes_checks_the_bag(tmp_path):
    body = ('[[chest]]\npos = [0, 0]\nitem = ["Potion", 3]\nflag = 8720\n\n'
            '[[chest]]\npos = [900, 0]\nitem = "Ether"\ncount = 2\nflag = 8721\n\n'
            '[[chest]]\npos = [-900, 0]\ngil = 50\nflag = 8722\n\n')
    _p, mes, txids, eb = built(tmp_path, body)
    full = txids[build.CHEST_FULL_KEY]
    potion, ether = items.resolve("Potion"), items.resolve("Ether")
    assert R.cond_item_count_lt(potion, 97) in eb and R.cond_item_count_lt(ether, 98) in eb
    assert eb.count(opcodes.window_sync(7, 0, full)) == 2, "both item chests show the one shared box"
    assert eb.count(C.lid_close(C.OPEN_ANIM)) == 2, "and only they can close again: the gil chest never does"
    entry = dialogue.parse_mes(mes)[full]
    assert (entry.text, entry.strt, entry.tail) == ("[WDTH=0,139,14,0,-1][IMME]\n Cannot carry another [ITEM=0]. \n",
                                                    "139,3", "DEFT"), "stock's txid 55 line, its own box"
    assert mes.count("Cannot carry another") == 1


def test_a_field_with_no_item_chest_has_no_cannot_carry_line(tmp_path):
    _p, mes, txids, eb = built(tmp_path, '[[chest]]\npos = [0, 0]\ngil = 50\nflag = 8720\n\n')
    assert build.CHEST_FULL_KEY not in txids and "Cannot carry" not in mes
    assert C.lid_close(C.OPEN_ANIM) not in eb


def test_the_other_lid_uses_its_own_clip(tmp_path):
    _p, _m, _t, eb = built(tmp_path, '[[chest]]\npos = [0, 0]\nitem = "Potion"\nflag = 8720\nmodel = "F1"\n\n')
    assert C.lid_close(22) in eb and C.lid_close(C.OPEN_ANIM) not in eb


def test_a_verbatim_fork_hands_out_the_same_line(tmp_path):
    proj = build.FieldProject({"chest": [{"pos": [0, 0], "item": "Potion", "flag": 8720},
                                         {"pos": [9, 0], "gil": 5, "flag": 8721}]}, tmp_path)
    ids, suffix = build._verbatim_chest_messages(proj, ["us"])
    assert set(ids) == {0, 1, build.CHEST_FULL_KEY}
    assert ids[build.CHEST_FULL_KEY] == max(v for k, v in ids.items() if k != build.CHEST_FULL_KEY) + 1
    assert "Cannot carry another [ITEM=0]." in suffix["us"]
    assert build._verbatim_chest_message_count(proj) == len(ids) == 3


# =========================================================================== a gift that can never fit
@pytest.mark.parametrize("count,ok", [(0, False), (1, True), (99, True), (100, False)])
def test_a_chest_or_event_holds_one_to_99(tmp_path, count, ok):
    chest = f'[[chest]]\npos = [0, 0]\nitem = ["Potion", {count}]\nflag = 8720\n\n'
    event = f'[[event]]\nzone = [[0,0],[50,0],[50,50],[0,50]]\ngive_item = ["Potion", {count}]\nflag = 8721\n\n'
    for body, tag in ((chest, "c"), (event, "e")):
        probs = [s for s in build.validate(load(tmp_path, body, tag)) if "99" in s]
        assert (not probs) == ok, (tag, count, probs)


def test_an_events_bag_check_counts_its_whole_gift_too(tmp_path):
    body = ('[[event]]\nzone = [[0,0],[50,0],[50,50],[0,50]]\ngive_item = ["Potion", 5]\n'
            'require_space = true\nflag = 8721\n\n')
    _p, _m, _t, eb = built(tmp_path, body)
    assert R.cond_item_count_lt(items.resolve("Potion"), 95) in eb
    assert R.cond_item_count_lt(items.resolve("Potion"), 99) not in eb


def test_the_chest_form_says_how_many_and_what_a_full_bag_does():
    from ff9mapkit.editor import forms
    help_ = next(f for f in forms.CHEST_SPEC if f.key == "item").help
    assert "1 to 99" in help_ and "full" in help_, help_
