"""``[[bed]]`` (content/bed.py) -- a full rest, built from the stock inn's own rest sequence.

The byte pins below are written out by hand from the stock inn scripts' disassembly (Dali's inn, field 351;
field 1860; the Black Mage Village inn, field 3053 -- all three run the same sequence), NOT read back from
the kit's encoders, so a change to an encoder or an operand fails here. One install-gated test then checks
the kit's bytes against the stock scripts themselves. What none of this proves is how the rest looks and
feels in the game: that is a playtest.
"""
from __future__ import annotations

import pytest

from ff9mapkit.content import bed as _bed
from ff9mapkit.eb import EbScript, opcodes

# --- the stock sequence, by hand ---------------------------------------------------------------------
_ORDER = (0, 1, 3, 2, 4, 5, 7, 6, 8)                     # the inns' character order; Beatrix (8) last
RESTORE = (b"".join(bytes([0xF1, 0x00, k, 0x0F, 0x27]) for k in _ORDER)     # SetHP(k, 9999)
           + b"".join(bytes([0xF2, 0x00, k, 0xE7, 0x03]) for k in _ORDER)   # SetMP(k, 999)
           + b"".join(bytes([0xD9, 0x00, k, 0x7B]) for k in _ORDER))        # CureStatus(k, 123)
REST_OUT = bytes.fromhex(
    "c7 00 0186 0000 400000 00"        # RunSoundCode2(34305, 0, 64, 0)   every song to volume 0 over 64 ticks
    "ec 00 06 18 80 ff ff 80"          # FadeFilter(6, 24, 128, 255, 255, 128)
    "22 00 10"                         # Wait(16)
    "c8 00 00d0 ce04 000000 80 7d"     # RunSoundCode3(53248, 1230, 0, 128, 125)   the rest chime
    "22 00 08"                         # Wait(8)
    "ec 00 06 08 80 ff ff ff"          # FadeFilter(6, 8, 128, 255, 255, 255)
    "22 00 08")                        # Wait(8)
REST_BACK = bytes.fromhex(
    "22 00 88"                         # Wait(136)
    "c7 00 0186 0000 600000 7f"        # RunSoundCode2(34305, 0, 96, 127)   the music back, at the kit's 127
    "a9 00 fa"                         # CalculateScreenPosition(250)
    "ec 00 07 20 ff 00 00 00"          # FadeFilter(7, 32, 255, 0, 0, 0)
    "22 00 20")                        # Wait(32)
REST = REST_OUT + RESTORE + REST_BACK
PAY_50 = bytes.fromhex("c8 00 00d0 1504 000000 80 7d"   # RunSoundCode3(53248, 1045, 0, 128, 125)   the coin
                       "22 00 1e"                        # Wait(30)
                       "cf 00 320000")                   # RemoveGil(50)
GIL_GE_50 = bytes.fromhex("05 7a06 7d3200 1b 7f")        # if (GetGil >= 50)
CHOICE_IS_0 = bytes.fromhex("05 7a09 7d0000 20 7f")      # if (GetDialogChoice() == 0)
MOVEMENT_GATE = bytes.fromhex("05 7a02 7f 03 0100 04")   # ifnot (usercontrol) return
LOCK, UNLOCK = bytes.fromhex("2d ab"), bytes.fromhex("aa 2e")   # DisableMove DisableMenu / EnableMenu EnableMove
RET = b"\x04"
FLAG_8800 = bytes.fromhex("05 e4 6022 7f")                # GLOB bit 8800 (long index 0x2260)


def _window(txid: int) -> bytes:
    return bytes([0x1F, 0x00, 0x01, 0x80]) + txid.to_bytes(2, "little")   # WindowSync(1, 128, txid)


def _jmp_ifnot(n: int) -> bytes:
    return bytes([0x02]) + n.to_bytes(2, "little")


# --- the restore and the rest --------------------------------------------------------------------------
def test_restore_is_the_stock_inns_27_commands():
    """HP to maximum, MP to maximum, statuses mask 123 (all but Virus), for characters 0..8 in the inns'
    order, Beatrix last (the slot that makes Memoria heal the custom characters too)."""
    assert _bed.restore_body() == RESTORE


def test_restore_has_no_ko_guard():
    """The inn revives a fallen character: the rest holds no condition and no jump at all (the Tent row's
    donor tests ``CURHP(slot) != 0`` before each heal, so a tent never revives)."""
    from ff9mapkit.eb import disasm
    body = _bed.rest_body()
    ops = {i.op for i in disasm.iter_code(body, 0, len(body))}
    assert not ops & {0x01, 0x02, 0x03, 0x05}, sorted(ops)    # JMP / JMP_IFNOT / JMP_IF / an expression
    assert _bed.INN_STATUS_MASK == 0x7B and not _bed.INN_STATUS_MASK & 0b100   # Virus (bit 2) is left


def test_rest_is_the_stock_sequence():
    assert _bed.rest_body() == REST


# --- the question ---------------------------------------------------------------------------------------
def test_free_offer_rests_on_row_0_only():
    """WindowSync(1, 128, prompt); if (choice == 0) { rest }. Row 1 (No / cancel) has no body: one jump."""
    assert _bed.offer_body(501) == _window(501) + CHOICE_IS_0 + _jmp_ifnot(len(REST)) + REST


def test_priced_offer_pays_then_rests_or_says_no_gil():
    """if (GetGil >= price) { coin ; Wait(30) ; RemoveGil(price) ; rest } else { the no-gil line }."""
    then = PAY_50 + REST
    accept = (GIL_GE_50 + _jmp_ifnot(len(then) + 3) + then
              + bytes.fromhex("01 0600") + _window(503))         # the hop over the 6-byte else line
    assert _bed.accept_body(50, 503) == accept
    assert _bed.offer_body(501, price=50, no_gil_txid=503) == (
        _window(501) + CHOICE_IS_0 + _jmp_ifnot(len(accept)) + accept)


def test_price_reaches_the_test_and_the_removal():
    a = _bed.accept_body(7, 503)
    assert bytes.fromhex("05 7a06 7d0700 1b 7f") in a and bytes.fromhex("cf 00 070000") in a
    assert _bed.accept_body(0) == REST                       # free: no test, no coin, no removal


def test_price_bounds_and_the_missing_no_gil_line_raise():
    with pytest.raises(ValueError):
        _bed.gil_at_least(_bed.MAX_PRICE + 1)
    with pytest.raises(ValueError):
        _bed.accept_body(50, None)


# --- the story gate ---------------------------------------------------------------------------------------
def test_zone_press_carries_the_gate():
    """A closed zone does nothing: ifnot (usercontrol) return; ifnot (gate) return; lock; offer; unlock."""
    offer = _bed.offer_body(501)
    clear = _bed.zone_action_body(501, gate=(8800, False))
    assert clear == (MOVEMENT_GATE + FLAG_8800 + bytes.fromhex("02 0100 04")     # proceed while CLEAR
                     + LOCK + offer + UNLOCK + RET)
    is_set = _bed.zone_action_body(501, gate=(8800, True))
    assert is_set == MOVEMENT_GATE + FLAG_8800 + bytes.fromhex("03 0100 04") + LOCK + offer + UNLOCK + RET
    assert _bed.zone_action_body(501) == MOVEMENT_GATE + LOCK + offer + UNLOCK + RET


def test_npc_talk_says_its_own_line_while_closed():
    """if (!flag) { offer } else { the NPC's dialogue window }, inside the move + menu lock."""
    offer = _bed.offer_body(502)
    closed = _window(500)
    body = _bed.npc_talk_body(502, gate=(8800, False), closed_line=closed)
    assert body == (LOCK + bytes.fromhex("05 e4 6022 0e 7f") + _jmp_ifnot(len(offer) + 3) + offer
                    + bytes.fromhex("01") + len(closed).to_bytes(2, "little") + closed + UNLOCK + RET)
    assert _bed.npc_talk_body(502) == LOCK + offer + UNLOCK + RET


def test_zone_entry_gates_the_bubble_too():
    """The "!" over a closed bed would promise a rest the press refuses: the tread func is gated alike."""
    from ff9mapkit import data
    from ff9mapkit.content import region as _region
    eb, slot = _bed.inject_bed_zone(data.blank_field_bytes("us"), [(0, 0), (100, 0), (100, 100), (0, 100)],
                                    501, gate=(8800, False))
    s = EbScript.from_bytes(eb)
    assert s.to_bytes() == eb
    e = s.entry(slot)
    tread = e.func_by_tag(_region.RANGE_TAG)
    assert eb[tread.abs_start:tread.abs_end] == MOVEMENT_GATE + FLAG_8800 + bytes.fromhex("02 0100 04") + \
        bytes.fromhex("68 00 01") + RET                                           # Bubble(1)
    press = e.func_by_tag(_region.INTERACT_TAG)
    assert eb[press.abs_start:press.abs_end] == _bed.zone_action_body(501, gate=(8800, False))


# --- through the build --------------------------------------------------------------------------------------
_FIELD = """
[field]
id = 30999
name = "BEDTEST"
area = 11
text_block = 30999
register_text_block = true

[camera]
pitch = 45
fov = 42.2

[walkmesh]
quad = [[-600,-600],[600,-600],[600,600],[-600,600]]

[player]
spawn = [0, 0]

[[flag]]
name = "hunters_landed"
index = 8800

[[npc]]
name = "Quartermaster"
preset = "steiner"
pos = [300, 300]
dialogue = "No bunks tonight."

[[bed]]
zone = [[-400,-400],[-200,-400],[-200,-200],[-400,-200]]

[[bed]]
npc = "Quartermaster"
price = 50
prompt = "A bunk is {price} gil. Rest?"
yes_row = "Rest"
no_row = "Leave"
no_gil = "Come back with gil."
requires_flag_clear = "hunters_landed"
"""


def _load(tmp_path, text=_FIELD):
    from ff9mapkit import build
    p = tmp_path / "bed.field.toml"
    p.write_text(text, encoding="utf-8")
    return build.FieldProject.load(p)


def test_build_writes_the_question_text(tmp_path):
    from ff9mapkit import build
    proj = _load(tmp_path)
    assert proj.raw["bed"][1]["requires_flag_clear"] == 8800          # the [[flag]] name resolved
    mes, *rest = build.collect_text(proj)
    tx = {k: v for k, v in rest[11].items() if k[0] == "bed"}
    assert tx == {("bed", 0, "prompt"): 501, ("bed", 1, "prompt"): 502, ("bed", 1, "no_gil"): 503}
    assert "[PCHC=2,1]Rest here?\n[CHOO][MOVE=18,0]Yes\n[MOVE=18,0]No[IMME]" in mes
    assert "[PCHC=2,1]A bunk is 50 gil. Rest?\n[CHOO][MOVE=18,0]Rest\n[MOVE=18,0]Leave[IMME]" in mes
    assert "Come back with gil." in mes


def test_build_wires_the_zone_and_the_npc(tmp_path):
    from ff9mapkit import build
    proj = _load(tmp_path)
    mes, npc_tx, ev_tx, *rest = build.collect_text(proj)
    eb = build.build_script(proj, "us", npc_tx, event_txids=ev_tx, numinput_txids=rest[9])
    assert EbScript.from_bytes(eb).to_bytes() == eb
    zone = _bed.zone_action_body(501)
    talk = _bed.npc_talk_body(502, price=50, no_gil_txid=503, gate=(8800, False), closed_line=_window(500))
    assert eb.count(zone) == 1 and eb.count(talk) == 1
    assert eb.count(RESTORE) == 2
    # called without the text (a bare build_script), a bed opens no window the .mes does not carry
    bare = build.build_script(proj, "us", {})
    assert RESTORE not in bare


def test_a_field_without_a_bed_mints_no_bed_text(tmp_path):
    from ff9mapkit import build
    text = _FIELD.split("[[bed]]")[0]
    mes, *rest = build.collect_text(_load(tmp_path, text))
    assert not [k for k in rest[11] if k[0] == "bed"] and "[PCHC=2,1]" not in mes


def test_bed_npc_needs_no_silent_line_on_the_synthesize_path_only(tmp_path):
    from ff9mapkit import build
    text = _FIELD.replace('dialogue = "No bunks tonight."\n', "")
    proj = _load(tmp_path, text)
    n = proj.raw["npc"][0]
    assert build._npc_needs_default_talk(proj, n) is False         # the bed replaces its talk
    proj.raw["verbatim_eb"] = {"bin": "donor.bin"}
    assert build._npc_needs_default_talk(proj, n) is True          # not wired on a verbatim fork


# --- the lint ---------------------------------------------------------------------------------------------
def _problems(tmp_path, bed_lines: str, extra: str = ""):
    from ff9mapkit import build
    text = _FIELD.split("[[bed]]")[0] + extra + "[[bed]]\n" + bed_lines
    return [p for p in build.validate(_load(tmp_path, text)) if "[[bed]]" in p]


def test_lint_accepts_both_documented_forms(tmp_path):
    from ff9mapkit import build
    assert not [p for p in build.validate(_load(tmp_path)) if "bed" in p.lower()]


@pytest.mark.parametrize("lines, says", [
    ('zone = [[0,0],[1,0],[1,1],[0,1]]\nbeds = 2\n', "unknown key 'beds'"),
    ('zone = [[0,0],[1,0],[1,1],[0,1]]\nnpc = "Quartermaster"\n', "both zone and npc"),
    ('price = 5\n', "needs a zone"),
    ('zone = [[0,0],[1,0],[1,1]]\n', "4 or 5 [x, z] points"),
    ('npc = "Nobody"\n', "names no [[npc]]"),
    ('npc = "Quartermaster"\nbubble = true\n', "bubble applies to a zone bed"),
    ('zone = [[0,0],[1,0],[1,1],[0,1]]\nprice = -1\n', "price must be a whole number"),
    ('zone = [[0,0],[1,0],[1,1],[0,1]]\nprice = 40000\n', "price must be a whole number"),
    ('zone = [[0,0],[1,0],[1,1],[0,1]]\nprice = true\n', "price must be a whole number"),
    ('zone = [[0,0],[1,0],[1,1],[0,1]]\nno_gil = "x"\n', "the bed is free"),
    ('zone = [[0,0],[1,0],[1,1],[0,1]]\nprompt = "{price}?"\n', "names {price}"),
    ('zone = [[0,0],[1,0],[1,1],[0,1]]\nprompt = 3\n', "prompt must be a string"),
    ('zone = [[0,0],[1,0],[1,1],[0,1]]\nrequires_flag = 8800\nrequires_flag_clear = 8800\n', "BOTH requires_flag"),
])
def test_lint_refuses(tmp_path, lines, says):
    probs = _problems(tmp_path, lines)
    assert any(says in p for p in probs), probs


def test_lint_refuses_an_npc_that_already_talks(tmp_path):
    extra = '[[choice]]\nnpc = "Quartermaster"\nprompt = "?"\noptions = [{ text = "a" }, { text = "b" }]\n\n'
    assert any("also has a [[choice]]" in p for p in _problems(tmp_path, 'npc = "Quartermaster"\n', extra))


def test_lint_warns_a_bed_waiting_on_a_flag_nothing_sets(tmp_path):
    from ff9mapkit import build
    text = _FIELD.split("[[bed]]")[0] + "[[bed]]\nzone = [[0,0],[1,0],[1,1],[0,1]]\nrequires_flag = 8800\n"
    w = build.lint_logic(_load(tmp_path, text))
    assert any("[[bed]]" in s and "requires flag 8800" in s for s in w), w


def test_lint_warns_a_bed_gated_in_the_mognet_band(tmp_path):
    """A raw index in the Mognet lock band couples the bed to the player's mail; the band lint reads beds."""
    from ff9mapkit import build
    text = _FIELD.split("[[bed]]")[0] + "[[bed]]\nzone = [[0,0],[1,0],[1,1],[0,1]]\nrequires_flag_clear = 8400\n"
    w = build.lint_flag_bands(_load(tmp_path, text))
    assert any("[[bed]]" in s and "gates on flag 8400" in s for s in w), w


def test_lint_says_a_bed_is_not_wired_on_a_verbatim_fork(tmp_path):
    from ff9mapkit import build
    proj = _load(tmp_path)
    proj.raw["verbatim_eb"] = {"bin": "donor.bin"}
    assert any("[[bed]]" in s and "ignored" in s for s in build.lint_logic(proj))


def test_the_harvested_schema_knows_every_bed_key(tmp_path):
    from ff9mapkit import fieldschema
    p = tmp_path / "bed.field.toml"
    p.write_text(_FIELD.replace("[[bed]]\nzone", "[[bed]]\nname = \"cot\"\nbubble = false\nspeaker = \"S\"\nzone"),
                 encoding="utf-8")
    assert fieldschema.check_path(p) == []
    vocab, enforced = fieldschema.load_schema()
    assert set(_bed.KEYS) <= set(vocab["bed"]) and "bed" in enforced
    # ...and it is CHECKED: a misspelt key in a [[bed]] is reported (an unenforced path never is)
    p.write_text(_FIELD.replace("[[bed]]\nzone", "[[bed]]\nzon = 1\nzone"), encoding="utf-8")
    assert any("unknown key 'zon'" in f for f in fieldschema.check_path(p))


# --- against the stock scripts themselves ---------------------------------------------------------------------
def _game_ready() -> bool:
    try:
        from ff9mapkit.extract import EventBundle
        EventBundle()
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_the_stock_inns_send_these_bytes():
    """Fields 351 (Dali's inn), 1860 and 3053 (the Black Mage Village inn) each hold the kit's rest, from the
    music fade-out through the restore and the 136-frame hold, byte for byte; the paid ones hold the coin and
    its Wait(30). (Read from the install into memory; nothing is written.)"""
    from ff9mapkit import extract
    rest, restore = _bed.rest_body(), _bed.restore_body()       # the KIT's bytes, not this file's constants
    stock_part = rest[:rest.index(restore) + len(restore)] + opcodes.wait(_bed.REST_HOLD)
    coin = _bed.pay_body(120)[:-len(opcodes.remove_gil(120))]   # the coin sound + Wait(30); stock's price is computed
    for fid, paid in ((351, True), (1860, True), (3053, False)):
        src = extract.extract_event_script(fid, lang="us")
        assert stock_part in src, fid
        assert (coin in src) is paid, fid
