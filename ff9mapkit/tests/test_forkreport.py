"""fork-report -- preview what a fork of a real field will/won't reproduce (docs/FORK_FIDELITY.md).

The pure analysis (analyze_eb / scenario_gates / format_report / resolve_field_id) is tested OFFLINE against
the shipped ALEX100 .eb fixture + synthetic bytes. The full id->report path + the director/rotating-cast
signals (which need the install's p0data) are gated behind the install, mirroring test_eventscan.
"""
from __future__ import annotations

import struct
from pathlib import Path

import pytest

from ff9mapkit import forkreport as FR

FIX = Path(__file__).parent / "fixtures"
ALEX100 = (FIX / "alex100-us.eb.bytes").read_bytes()


def _game_ready():
    try:
        from ff9mapkit.extract import EventBundle
        EventBundle()
        return True
    except Exception:
        return False


# ---- scenario gate extraction (pure) ----
def test_scenario_gates_finds_comparison_not_write():
    gate = b"\xDC\x00\x7D" + struct.pack("<H", 2500) + b"\x1B"   # SC >= 2500  (0x1B = >=, a comparison)
    write = b"\xDC\x00\x7D" + struct.pack("<H", 9999) + b"\x2C"  # SC = 9999   (0x2C = assign, NOT a gate)
    blob = b"\x00\x01\x02" + gate + b"\x10\x11" + write + b"\xff"
    assert FR.scenario_gates(blob) == [2500]                     # the comparison value; the write is excluded


def test_scenario_gates_empty_when_none():
    assert FR.scenario_gates(b"\x00\x01\x02\x03no gates here") == []


# ---- roster-by-beat (#13): ScenarioCounter condition decode + symbolic Main_Init walk (pure) ----
class _I:                                                 # a minimal Instr stand-in for the control-flow walk
    def __init__(self, op, off, length, *args):
        self.op, self.off, self.end, self._a = op, off, off + length, list(args)
        self.arg_is_expr = [False] * len(args)        # the real Instr surface eb.disasm.jump_target reads

    def imm(self, i):
        return self._a[i] if i < len(self._a) else None


def test_sc_cond_decodes_simple_scenario_compare():
    data = b"\x05\xDC\x00\x7D" + struct.pack("<H", 2600) + b"\x20\x7F"     # 05 DC 00 7D <2600> 20(==) 7F
    assert FR._sc_cond(data, 0) == (0x20, 2600)
    assert FR._sc_cond(b"\x05\xC4\x10\x7F", 0) is None                     # a flag read, not ScenarioCounter
    assert FR._sc_cond(b"\x00\x00", 0) is None                            # not an EXPR statement


def test_eval_cmp_each_operator():
    assert FR._eval_cmp(2600, (0x20, 2600)) and not FR._eval_cmp(2601, (0x20, 2600))   # ==
    assert FR._eval_cmp(2600, (0x1B, 2600)) and not FR._eval_cmp(2599, (0x1B, 2600))   # >=
    assert FR._eval_cmp(2599, (0x18, 2600)) and not FR._eval_cmp(2600, (0x18, 2600))   # <


def test_jump_signedness_matches_the_engine():
    """The walk reads jumps through eb.disasm.jump_target -- the ONE owner of the engine's rule, and the
    authority test_eb.py names: JMP (0x01) / JMP_IF (0x03) read a SIGNED i16, JMP_IFNOT (0x02) reads its
    skip UNSIGNED. This file once pinned 0x02 as signed too, so two green tests asserted opposite laws."""
    from ff9mapkit.eb import disasm as D
    assert D.jump_target(_I(FR.JMP_FALSE, 8, 3, 2)) == 8 + 3 + 2               # forward skip 2
    assert D.jump_target(_I(FR.JMP_UNCOND, 20, 3, 0xFFFC)) == 20 + 3 - 4       # 0x01: signed, backward
    assert D.jump_target(_I(FR.JMP_TRUE, 20, 3, 0xFFFC)) == 20 + 3 - 4         # 0x03: signed, backward
    assert D.jump_target(_I(FR.JMP_FALSE, 20, 3, 0xFFFC)) == 20 + 3 + 0xFFFC   # 0x02: UNSIGNED, far forward


def test_a_far_forward_jmp_ifnot_ends_the_walk():
    # a 0x02 whose skip reads >= 0x8000 is a ~64KB FORWARD jump to the engine -- past the function, so
    # nothing after it runs. The old signed reading called it backward and FELL THROUGH into the guarded
    # body instead ([30]). eblint's 676-field sweep (jump bounds via the same jump_target) proves no
    # shipping field carries one, so this only ever decided synthetic input -- but the law the walk
    # encodes must be the engine's, not a second one.
    instrs = [_I(FR.EXPR_STMT_OP, 0, 8),                  # EXPR SC==2600
              _I(FR.JMP_FALSE, 8, 3, 0xFFF8),             # taken when SC != 2600 -> target 11 + 0xFFF8
              _I(FR.INITOBJ_OP, 11, 2, 30)]
    conds = {0: (0x20, 2600)}
    assert FR._spawned_slots(instrs, conds, 9999) == []      # taken: the walk ends
    assert FR._spawned_slots(instrs, conds, 2600) == [30]    # not taken: the body runs


def test_spawned_slots_dispatch_chain_per_beat():
    # if(SC==2600){InitObject(10)}  if(SC==8800){InitObject(20)}  -- a director dispatch chain
    instrs = [_I(FR.EXPR_STMT_OP, 0, 8),                  # EXPR SC==2600
              _I(FR.JMP_FALSE, 8, 3, 2),                  # skip InitObject (len 2) when SC != 2600
              _I(FR.INITOBJ_OP, 11, 2, 10),
              _I(FR.EXPR_STMT_OP, 13, 8),                 # EXPR SC==8800
              _I(FR.JMP_FALSE, 21, 3, 2),                 # target 26 = past end -> terminate when SC != 8800
              _I(FR.INITOBJ_OP, 24, 2, 20)]
    conds = {0: (0x20, 2600), 13: (0x20, 8800)}
    assert FR._spawned_slots(instrs, conds, 2600) == [10]
    assert FR._spawned_slots(instrs, conds, 8800) == [20]
    assert FR._spawned_slots(instrs, conds, 0) == []      # neither gate matches -> empty cast


def test_spawned_slots_if_else_via_unconditional_jump():
    # if(SC==2600){InitObject(10)} else {InitObject(20)} -- the 0x01 unconditional jump steps over the else
    instrs = [_I(FR.EXPR_STMT_OP, 0, 8),
              _I(FR.JMP_FALSE, 8, 3, 5),                  # SC != 2600 -> jump to the else body (off 16)
              _I(FR.INITOBJ_OP, 11, 2, 10),              # then-branch
              _I(FR.JMP_UNCOND, 13, 3, 2),                # 0x01: skip the else body (jump past off 16)
              _I(FR.INITOBJ_OP, 16, 2, 20)]              # else-branch
    conds = {0: (0x20, 2600)}
    assert FR._spawned_slots(instrs, conds, 2600) == [10]    # then
    assert FR._spawned_slots(instrs, conds, 9999) == [20]    # else


def test_spawned_slots_non_sc_gate_falls_through():
    # a NON-ScenarioCounter conditional (a flag, absent from conds) is unknown -> the walk runs the body
    instrs = [_I(FR.EXPR_STMT_OP, 0, 4),
              _I(FR.JMP_FALSE, 4, 3, 2),
              _I(FR.INITOBJ_OP, 7, 2, 30)]
    assert FR._spawned_slots(instrs, {}, 2600) == [30]      # flag gates assumed satisfied (documented)


def test_spawned_slots_backward_jump_falls_through_not_followed():
    # BACKWARD jumps (loops) are NOT followed: the walk runs the body once then CONTINUES past the loop, so
    # it still covers the rest of Main_Init (the right heuristic for real fields, whose backward jumps are
    # short non-SC loops). Following them would break at the loop and under-include everything after.
    instrs = [_I(FR.INITOBJ_OP, 0, 2, 10),
              _I(FR.JMP_UNCOND, 2, 3, 0xFFFB),             # 0x01 backward to off 0 (end 5 + signed -5) -- a loop
              _I(FR.INITOBJ_OP, 5, 2, 20)]                 # code after the back-jump
    assert FR._spawned_slots(instrs, {}, 0) == [10, 20]    # loop body once, then continue (no infinite walk)


# ---- analyze_eb on the real ALEX100 fixture (offline) ----
def test_analyze_eb_alex100_is_static_roster():
    rep = FR.analyze_eb(ALEX100, field_id=100, fbg_name="fbg_n01_alxt_map016_at_msa_0")
    assert rep.has_script
    assert rep.n_objects == rep.n_props + rep.n_talkable
    assert rep.roster_class == "static-roster"        # no Field()-warp directors, few/no SC gates
    assert rep.directors == []
    assert sum(rep.safety.values()) == rep.n_objects  # every carried object is classified


def test_analyze_eb_alex100_reports_vivi_as_a_non_zidane_player():
    # ALEX100 (Alexandria street, field 100) is played as VIVI -- the player axis reports who you control,
    # that it's a single-PC non-Zidane field, and switches the suggested recipe to --verbatim (the graft
    # path would drop Vivi's wrong-rig clips). Proven faithful in-game (memory project-ff9-non-zidane-donors).
    rep = FR.analyze_eb(ALEX100, field_id=100, fbg_name="fbg_n01_alxt_map016_at_msa_0")
    assert rep.player_models and rep.player_models[0][1] == 8      # GEO_MAIN_F0_VIV
    assert rep.player_models[0][2] == "Vivi"
    assert rep.non_zidane and not rep.multi_pc
    out = FR.format_report(rep)
    assert "Player        : Vivi" in out and "non-Zidane" in out
    # the SUGGESTED-AUTHORING command line uses --verbatim, NOT the graft recipe (which drops Vivi's funcs)
    cmd = next(l for l in out.splitlines() if "ff9mapkit import" in l)
    assert "--verbatim" in cmd and "--graft-player-funcs" not in cmd


def test_analyze_eb_alex100_reports_per_door_arrival_table():
    # #9: Alexandria Main Street positions the player by which door they came in through (a multi-block D8:2
    # arrival table). fork-report surfaces it as the per-door-spawn fidelity signal -- a SYNTH fork collapses
    # it to one [player] spawn; --verbatim ships the real table. (Pure: the shipped ALEX100 fixture.)
    rep = FR.analyze_eb(ALEX100, field_id=100, fbg_name="fbg_n01_alxt_map016_at_msa_0")
    assert rep.arrival_spots >= 3                                  # several distinct door arrivals
    out = FR.format_report(rep)
    assert "Arrival" in out and "per-door spawn" in out and "--verbatim" in out


def test_player_name_falls_back_to_geo_model_name():
    assert FR.player_name(8) == "Vivi" and FR.player_name(98) == "Zidane"
    assert FR.player_name(None) == "none"
    assert FR.player_name(192) == "Freya"


def test_controlled_player_single_pc_is_the_one_entry():
    # ALEX100 is single-PC (Vivi, entry 19); controlled_player returns it with high confidence.
    from ff9mapkit.eb import EbScript
    eb = EbScript.from_bytes(ALEX100)
    entry, conf = FR.controlled_player(eb)
    assert entry == 19 and conf == "high"


def test_player_line_swap_friendliness_tag():
    # the Player axis previews whether a field is a good --swap-player target: a CUTSCENE field's player
    # gestures glitch on a swapped rig (ALEX100 = 15), a free-roam field is swap-clean.
    rep = FR.analyze_eb(ALEX100, field_id=100, fbg_name="fbg_n01_alxt_map016_at_msa_0")
    assert rep.swap_gesture_count > 0                         # the Vivi opening has scripted player gestures
    line = next(l for l in FR.format_report(rep).splitlines() if l.strip().startswith("Player"))
    assert "gesture(s) glitch" in line
    # a free-roam field (no scripted player gestures) -> swap-clean
    clean = FR.ForkReport(field_id=10, fbg_name="x")
    clean.player_models = [(1, 98, "Zidane")]
    clean.swap_gesture_count = 0
    cl = next(l for l in FR.format_report(clean).splitlines() if l.strip().startswith("Player"))
    assert "swap-clean" in cl


# ---- the Camera axis: the lens the fork plays through (close/medium/wide) ----
def test_camera_line_buckets_by_fov():
    # FOV buckets the "zoom feel": a narrow FOV = an intimate close room, a wide FOV = an establishing shot.
    close = FR.ForkReport(field_id=1, cam_pitch=38.0, cam_fov=29.5)
    assert FR._camera_line(close).strip() == "Camera        : close (FOV 29.5 deg, pitch 38 deg)".strip()
    med = FR.ForkReport(field_id=2, cam_pitch=30.0, cam_fov=45.0)
    assert "medium" in FR._camera_line(med) and "FOV 45 deg" in FR._camera_line(med)
    wide = FR.ForkReport(field_id=3, cam_pitch=42.0, cam_fov=61.3)
    assert "wide" in FR._camera_line(wide)


def test_camera_line_notes_scrolling_and_multicam():
    rep = FR.ForkReport(field_id=4, cam_pitch=40.0, cam_fov=55.0, cam_scrolling=True, cam_count=3)
    line = FR._camera_line(rep)
    assert "scrolling" in line and "3 cameras" in line


def test_camera_line_omitted_when_not_read():
    # the pure .eb-only path (analyze_eb) never sets cam_pitch -> no Camera line (report stays .eb-faithful)
    rep = FR.analyze_eb(ALEX100, field_id=100, fbg_name="fbg_n01_alxt_map016_at_msa_0")
    assert rep.cam_pitch is None
    assert FR._camera_line(rep) == ""
    assert not any(l.strip().startswith("Camera") for l in FR.format_report(rep).splitlines())


def test_camera_line_distant_label_for_telephoto():
    # FF9 projection is orthographic-like, so a sub-10 "FOV" is zoomed FAR OUT (a telephoto), not close.
    rep = FR.ForkReport(field_id=2151, cam_pitch=20.0, cam_fov=4.2)
    assert "distant" in FR._camera_line(rep) and "close" not in FR._camera_line(rep)


# ---- the room finder: best swap/demo test rooms (single-PC + swap-clean + a close 3/4 camera) ----
def _room_rep(**kw):
    rep = FR.ForkReport(field_id=kw.pop("fid", 1), fbg_name=kw.pop("fbg", "fbg_n01_x_map001_y_0"))
    rep.player_models = [(1, 98, "Zidane")]
    for k, v in kw.items():
        setattr(rep, k, v)
    return rep


def test_room_score_accepts_a_close_3q_room_and_prefers_the_anchor():
    anchor = _room_rep(cam_fov=29.5, cam_pitch=28.8, cam_range_h=336)   # field 1200 ac_rst_x (proven good)
    s = FR.room_score(anchor)
    assert s is not None and s < 2.0                                    # right on the 30/28 ideal
    flatter = _room_rep(cam_fov=29.9, cam_pitch=15.5, cam_range_h=300)  # clean but flatter (less detail)
    assert FR.room_score(flatter) > s                                  # the 3/4 anchor outranks the flat lens


def test_room_score_rejects_telephoto_topdown_flat_distant_wide_and_cutscene():
    assert FR.room_score(_room_rep(cam_fov=4.2, cam_pitch=20, cam_range_h=500)) is None     # telephoto (FOV floor)
    assert FR.room_score(_room_rep(cam_fov=30, cam_pitch=66.7, cam_range_h=300)) is None    # near-top-down
    assert FR.room_score(_room_rep(cam_fov=30, cam_pitch=-3.8, cam_range_h=300)) is None    # flat/side-on (no 3/4)
    assert FR.room_score(_room_rep(cam_fov=30, cam_pitch=28, cam_range_h=592)) is None      # camera too far back
    assert FR.room_score(_room_rep(cam_fov=61.3, cam_pitch=20, cam_range_h=224)) is None    # wide establishing lens
    assert FR.room_score(_room_rep(cam_fov=30, cam_pitch=28, cam_range_h=300,
                                   event_name="EVT_LIND3_CS_LB_LPF_0")) is None             # _CS_ cutscene field
    assert FR.room_score(_room_rep(cam_fov=None, cam_pitch=None)) is None                   # no readable camera


def test_room_score_scrolling_is_a_demerit_not_a_disqualifier():
    base = FR.room_score(_room_rep(cam_fov=30, cam_pitch=28, cam_range_h=300))
    scroll = FR.room_score(_room_rep(cam_fov=30, cam_pitch=28, cam_range_h=300, cam_scrolling=True))
    assert scroll is not None and scroll > base                        # ranked lower, still a room


def test_is_real_fbg_filters_placeholders():
    assert FR._is_real_fbg("fbg_n02_alxc_map878a_ac_rst_x")
    assert not FR._is_real_fbg("invalidfieldmapid") and not FR._is_real_fbg("")


def test_format_room_table_ascii_and_empty():
    a = _room_rep(fid=1200, fbg="fbg_n02_alxc_map878a_ac_rst_x", cam_fov=29.5, cam_pitch=28.8, cam_count=2)
    out = FR.format_room_table(FR.RoomSweep(rooms=[a], scanned=675, swap_clean=109))
    out.encode("cp1252")                                              # must be console-safe
    assert "1200" in out and "ac_rst_x" in out and "1 room" in out and "2cam" in out
    empty = FR.format_room_table(FR.RoomSweep(rooms=[], scanned=675, swap_clean=109))
    assert "no rooms matched" in empty


# ---- "who do you play as" listing (list-fields --players / --non-zidane) ----
def test_player_label_single_and_multi_pc():
    z = FR.ForkReport(field_id=1); z.player_models = [(1, 98, "Zidane")]; z.non_zidane = False
    assert FR.player_label(z) == ("Zidane", False)
    v = FR.ForkReport(field_id=2); v.player_models = [(1, 8, "Vivi")]; v.non_zidane = True
    assert FR.player_label(v) == ("Vivi", True)
    # multi-PC with Zidane present -> control likely routes to the Zidane leader, NOT the first entry (Blank)
    mz = FR.ForkReport(field_id=3); mz.player_models = [(1, 11, "Blank"), (2, 98, "Zidane")]
    mz.multi_pc = True; mz.non_zidane = False
    assert FR.player_label(mz) == ("Zidane +1", False)
    # multi-PC with NO Zidane -> the computed binder name
    mg = FR.ForkReport(field_id=4); mg.player_models = [(1, 185, "Garnet"), (2, 443, "Eiko")]
    mg.multi_pc = True; mg.non_zidane = True; mg.controlled_name = "Eiko"
    assert FR.player_label(mg) == ("Eiko +1", True)
    assert FR.player_label(FR.ForkReport(field_id=5)) == ("(no player)", False)   # no DefinePlayerCharacter


def test_player_label_multi_pc_keeps_nonzidane_flag_without_a_binder_name():
    # regression: a no-Zidane multi-PC field with an EMPTY controlled_name must STAY non-Zidane (don't
    # fall through to "Zidane +N"/False) -- decouples the display name from the classification.
    r = FR.ForkReport(field_id=9); r.player_models = [(1, 185, "Garnet"), (2, 443, "Eiko")]
    r.multi_pc = True; r.non_zidane = True; r.controlled_name = ""
    label, nz = FR.player_label(r)
    assert nz is True and label == "Garnet +1"                     # falls back to the first PC, keeps the flag


def test_zidane_models_covers_every_zidane_field_form():
    # regression for the review finding: the ZDD disguise (532) + ZDN LOD forms (203/432/668-670) were
    # NOT in ZIDANE_MODELS, so Zidane fields (401 "Zidane(ZDD)", 3009) leaked into the non-Zidane lists.
    from ff9mapkit import eventscan as es
    from ff9mapkit._modeldb import MODELS
    zidane_forms = {i for i, n in MODELS.items()
                    if n.startswith("GEO_MAIN") and ("_ZDN" in n or "_ZDD" in n)}
    assert zidane_forms and zidane_forms <= es.ZIDANE_MODELS       # every Zidane field model classifies Zidane


def test_player_is_playable_distinguishes_cast_from_geo_drivers():
    cast = FR.ForkReport(field_id=1); cast.player_models = [(1, 8, "Vivi")]
    assert FR._player_is_playable(cast)
    driver = FR.ForkReport(field_id=2); driver.player_models = [(1, 109, "GEO_SUB_F0_BLN")]
    assert not FR._player_is_playable(driver)                      # a cutscene-driver model is not a swap donor


# ---- the Party axis: what a verbatim fork does to your party ----
def test_scan_party_ops_on_alex100_adds_vivi_and_resets():
    # ALEX100 (field 100) is the disc-1 opening: it strips the party and adds Vivi (CharacterOldIndex 1).
    ops = FR.scan_party_ops(ALEX100)
    assert 1 in ops["adds"]                            # adds Vivi
    assert FR.PARTY_NONE not in ops["adds"]            # the NONE sentinel is filtered out
    assert ops["reset"]                                # SetPartyReserve -> rebuilds the recruitable roster


def test_party_char_name_maps_old_index():
    assert FR.party_char_name(1) == "Vivi" and FR.party_char_name(3) == "Steiner"
    assert FR.party_char_name(99) == "#99"             # unknown -> a raw marker, never crashes


def test_analyze_eb_alex100_reports_a_party_line():
    rep = FR.analyze_eb(ALEX100, field_id=100, fbg_name="fbg_n01_alxt_map016_at_msa_0")
    assert "Vivi" in rep.party_adds
    out = FR.format_report(rep)
    line = next(l for l in out.splitlines() if l.strip().startswith("Party"))
    assert "adds" in line and "Vivi" in line


def test_party_line_omitted_when_party_neutral():
    rep = FR.ForkReport(field_id=10, fbg_name="x", roster_class="static-roster")  # no party ops set
    assert FR._party_line(rep) == ""
    assert not any(l.strip().startswith("Party") for l in FR.format_report(rep).splitlines())


# ---- the 'Party need' axis: cast a field GATES scenes on (B_PARTYCHK) -> seed [party] to the beat ----
def test_scan_party_ops_required_gated_char():
    # ALEX100 gates a (dormant Quina, CharacterOldIndex 5) scene on party membership via a B_PARTYCHK inside an
    # EXPR_STMT (05 7D <id> 6B 7F) -- grounds the party-required signature on REAL bytecode, not a synthetic buffer.
    ops = FR.scan_party_ops(ALEX100)
    assert 5 in ops["required"]                        # a genuine EXPR_STMT B_PARTYCHK, EXPR_STMT-bounded
    assert FR.PARTY_NONE not in ops["required"]        # NONE sentinel filtered like adds/removes
    assert set(ops["required"]).issubset(set(range(12)))  # only valid CharacterOldIndex, no 0x6b-byte noise


def test_party_need_line_renders_and_steers_verdict():
    rep = FR.ForkReport(field_id=302, fbg_name="x", roster_class="static-roster", party_required=["Vivi"])
    line = FR._party_line(rep)                          # renders even with NO adds/removes/menu (need-only field)
    assert "Party need" in line and "Vivi" in line and "[party]" in line
    verdict = FR._verdict_line(rep)                     # the bottom-line steer names the gap + the fix
    assert "party-gated scenes" in verdict and "[party] seed" in verdict
    assert any(l.strip().startswith("Party need") for l in FR.format_report(rep).splitlines())


# ---- the 'Story writes' axis: gEventGlobal state a field advances -> seed a downstream fork's [startup] ----
def test_scan_story_writes_drops_exactly_the_kit_population_mask():
    # the axis filters through flags.non_story_bits (the noise + the moogle-latch side state), not a
    # local range: the old 184-191 + 8376-8511 hid stock-clear byte23_spare (186) and the lock margin's
    # clear bits (8505), and let the Mognet mailbox (8200), read-mail payload (8520) and the kit's
    # behavior Blackboard (14864) through; the payload hole (outpost word 8600, clear 8620) stays visible
    from tests.test_ebcfg import _eb_field
    bits = (184, 186, 189, 191, 770, 3458, 8200, 8400, 8505, 8508, 8511, 8520, 8600, 8620, 14864, 14976)
    src = "\n".join(f"SET({{Global.Bit[{b}] const(1) B_LET B_EXPR_END}})" for b in bits) + "\nRET()"
    sw = FR.scan_story_writes(_eb_field([(0, [(0, src)])]))
    assert sw == [(186, "byte23_spare"), (770, "worldmap_unlocks"), (3458, "ipsen_ice_cavern_events"),
                  (8505, "mognet_lock_margin"), (8600, "deathrules_outpost_word"),
                  (8620, "readmail_payload_hole"), (14976, "kit_world_flags")]


def test_scan_story_writes_labels_and_drops_noise():
    # ALEX100 writes a real alexandria_events once-bit (3718) plus byte-23 handshake noise -> only the real
    # bit survives, region-labeled. Grounds the scan+filter on real bytecode, not a synthetic buffer.
    from ff9mapkit import eventscan, flags
    assert {184, 191} <= {i for i, _ in eventscan.scan_flags_set(ALEX100)}   # the noise is there to drop
    sw = FR.scan_story_writes(ALEX100)
    assert sw == [(3718, "alexandria_events")]
    assert not any(i in flags.non_story_bits() for i, _ in sw)


def test_story_writes_line_renders_and_omits():
    rep = FR.ForkReport(field_id=302, fbg_name="x",
                        story_writes=[(3458, "ipsen_ice_cavern_events"), (7269, None)])
    line = FR._story_writes_line(rep)
    assert "Story writes" in line and "3458 (ipsen_ice_cavern_events)" in line and "[startup]" in line
    assert FR._story_writes_line(FR.ForkReport(field_id=1)) == ""   # no writes -> axis omitted


def test_analyze_eb_no_script():
    rep = FR.analyze_eb(b"", field_id=1)
    assert not rep.has_script
    assert "nothing to fork" in rep.notes[0]
    # renders without crashing
    assert "field 1" in FR.format_report(rep)


def test_analyze_eb_invalid_magic_is_graceful():
    """Garbage bytes (bad .eb magic) report has_script=False rather than crashing the preview."""
    rep = FR.analyze_eb(b"NOTANEB\x00\x01\x02\x03", field_id=7)
    assert not rep.has_script
    assert "parseable" in rep.notes[0]
    assert "field 7" in FR.format_report(rep)


def test_format_report_edge_cases_render_ascii():
    # props-only (no talkable NPCs)
    pr = FR.ForkReport(field_id=10, fbg_name="x", roster_class="static-roster")
    pr.n_objects = pr.n_props = 3
    pr.safety = {"clean": 3}
    out = FR.format_report(pr)
    out.encode("ascii")
    assert "no talkable NPCs" in out
    # all-refuse + a gated door, no SC gates
    rf = FR.ForkReport(field_id=11, fbg_name="y", roster_class="story-event")
    rf.n_objects = rf.n_talkable = 2
    rf.safety = {"refuse": 2}
    rf.gated_doors = 1
    rf.directors = [3]
    out2 = FR.format_report(rf)
    out2.encode("ascii")
    assert "2 stub" in out2 and "1 gated door" in out2 and "no ScenarioCounter gates" in out2


# ---- #5 preview: the speaking-NPC (text-carry) axis ----
def test_analyze_eb_reports_speaking_npcs_subset_of_talkable():
    # the TEXT axis: carried NPCs whose tag-3 talk SHOWS dialogue (-> need --carry-text). It's a subset of
    # the talkable NPCs, and each speaking NPC shows >= 1 distinct line. (Fixture-independent invariants.)
    rep = FR.analyze_eb(ALEX100, field_id=100, fbg_name="fbg_n01_alxt_map016_at_msa_0")
    assert 0 <= rep.n_speaking <= rep.n_talkable
    assert rep.n_dialogue_lines >= rep.n_speaking
    out = FR.format_report(rep)
    if rep.n_speaking:
        line = next(l for l in out.splitlines() if l.strip().startswith("Dialogue"))
        assert "carry-text" in line and "#5" in line


def test_format_report_dialogue_line_present_and_absent():
    rep = FR.ForkReport(field_id=12, fbg_name="z", roster_class="static-roster")
    rep.n_objects = rep.n_talkable = rep.n_speaking = 2
    rep.n_dialogue_lines = 5
    rep.safety = {"clean": 2}
    out = FR.format_report(rep)
    out.encode("ascii")                                       # ASCII-safe for cp1252 consoles
    assert "2 NPC(s) speak 5 line(s)" in out and "carry-text" in out and "#5" in out
    # no speaking NPCs -> no Dialogue line at all
    rep.n_speaking = rep.n_dialogue_lines = 0
    assert not any(l.strip().startswith("Dialogue") for l in FR.format_report(rep).splitlines())


# ---- format_report (pure render; must be ASCII-safe for cp1252 consoles) ----
def _sample_report():
    rep = FR.ForkReport(field_id=354, fbg_name="fbg_n06_vgdl_map103_dl_shp_0", event_name="EVT_DALI")
    rep.n_objects, rep.n_talkable, rep.n_props = 5, 4, 1
    rep.directors = [4]
    rep.stacked = [4]
    rep.safety = {"clean": 3, "init_only": 1, "refuse": 1}
    rep.sc_gates = [(2600, (2600, "Dali")), (11090, (10930, "Pandemonium"))]
    rep.suggested_scenario = 2600
    rep.roster_class = "story-event"
    rep.notes = ["content gates on 11 story beats -- this field ROTATES its cast/content"]
    return rep


def test_format_report_ascii_and_content():
    out = FR.format_report(_sample_report())
    out.encode("ascii")                                # ASCII-only (no em-dash / arrows that break cp1252)
    assert "STORY-EVENT" in out
    assert "director" in out
    assert "scenario = 2600" in out and "Dali" in out  # the suggested home beat (earliest gate)
    assert "--graft-player-funcs --carry-text" in out  # the faithful-fork recipe is suggested


def test_format_report_static_roster_verdict():
    rep = FR.ForkReport(field_id=557, fbg_name="lb_tmp", roster_class="static-roster")
    rep.n_objects = rep.n_talkable = rep.n_interactive = 6   # 6 NPCs, all graft-clean (Lindblum Church)
    rep.safety = {"clean": 6}
    out = FR.format_report(rep)
    assert "CLEAN static-roster" in out
    assert "6 of 6 NPC(s) keep their interactions" in out


# ---- field id/name resolution (baked table, offline) ----
def test_resolve_field_id_digit():
    assert FR.resolve_field_id("100") == 100


def test_resolve_field_id_substring():
    assert FR.resolve_field_id("dl_shp") == 354          # the Dali Weapon Shop (unique substring)


def test_resolve_field_id_not_found():
    with pytest.raises(ValueError, match="no field matches"):
        FR.resolve_field_id("zzz_nope_nope")


def test_resolve_field_id_invalid_digit():
    # a bare number that is NOT a real field id must error (not silently read as 'nothing to fork') --
    # and the message warns it's a FIELD id, not a map number (the fork-report vs import token footgun).
    with pytest.raises(ValueError, match="no field with id 99999"):
        FR.resolve_field_id("99999")


def test_resolve_field_id_ambiguous():
    with pytest.raises(ValueError, match="matches"):
        FR.resolve_field_id("alxt")                      # many Alexandria fields, no exact match


# ---- install-gated: the director / rotating-cast signals on real fields ----
@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_analyze_dali_shop_is_story_event():
    rep = FR.analyze(354)                                # the real Dali Weapon Shop (rotating cast + a director)
    assert rep.roster_class == "story-event"
    assert rep.directors                                 # >= 1 cutscene-director object
    assert len(rep.sc_gates) >= FR._ROTATING_GATE_COUNT  # gates content across many beats


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_analyze_dali_shop_roster_rotates_by_beat():
    # #13 in-game finding, made offline: the Dali Weapon Shop's carried cast differs by ScenarioCounter beat
    rep = FR.analyze(354)
    assert rep.beat_roster                               # the rotating-cast table is populated
    by_beat = {beat: frozenset(n for _s, n, _d in entries) for beat, _m, entries in rep.beat_roster}
    assert 2600 in by_beat and 11090 in by_beat
    assert by_beat[2600] != by_beat[11090]               # the cast genuinely rotates (Dali vs Pandemonium)
    assert any(d for _b, _m, entries in rep.beat_roster for _s, _n, d in entries)   # a director is flagged


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_analyze_daguerreo_is_static_roster():
    rep = FR.analyze(2803)                               # Daguerreo 2F -- a clean static-roster field
    assert rep.roster_class == "static-roster"
    assert rep.directors == []
    # the #5 text axis: all 6 carried NPCs speak (36 lines) -> the report tells you to fork with --carry-text
    assert rep.n_speaking == 6 and rep.n_dialogue_lines == 36
    assert "6 NPC(s) speak 36 line(s)" in FR.format_report(rep)


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_analyze_populates_camera_axis_from_the_scene():
    # the Camera axis needs the install (it reads the scene .bgs, not the .eb). analyze() must fill it in;
    # Daguerreo 2F is a real, non-scrolling field -> a sane pitch/FOV + a rendered Camera line.
    rep = FR.analyze(2803)
    assert rep.cam_pitch is not None and rep.cam_fov is not None
    assert 0 < rep.cam_fov < 120 and rep.cam_count >= 1
    line = next(l for l in FR.format_report(rep).splitlines() if l.strip().startswith("Camera"))
    assert any(feel in line for feel in ("close", "medium", "wide")) and "pitch" in line


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_import_and_fork_report_resolve_a_numeric_token_to_the_same_field():
    # the reconcile fix: `import <id>` (extract.resolve_field) and `fork-report <id>` (resolve_field_id)
    # must target the SAME field. Was broken -- "100" substring-matched the map100 Dali folder for import
    # while fork-report used field id 100 (Alexandria); the .eb/.mes shipped mismatched.
    from ff9mapkit import extract
    fid = FR.resolve_field_id("100")
    assert fid == 100
    assert extract.resolve_field("100")[0] == extract.ID_TO_FBG[fid]              # same folder
    assert extract.extract_event_script("100") == extract.EventBundle(None).eb_for_id(100)  # same .eb bytes


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_field_camera_info_exposes_range_and_analyze_populates_it():
    from ff9mapkit import extract
    ci = extract.field_camera_info("fbg_n02_alxc_map878a_ac_rst_x")    # the proven anchor (field 1200)
    assert ci and ci.get("range_h", 0) > 0                             # the new range_h signal is exposed
    rep = FR.analyze(1200)
    assert rep.cam_range_h > 0                                         # analyze() carries it onto the report
    assert FR.room_score(rep) is not None                             # 1200 is a genuine room (passes the gates)


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_find_rooms_ranks_the_anchor_first_among_known_fields():
    # scope the sweep to a handful so it's fast: the proven anchor 1200 vs known-bad donors
    # (650 near-top-down, 2151 telephoto, 1357 wide Hangar, 816 a submarine vehicle "player").
    # Only 1200 should survive, ranked #1.
    sweep = FR.find_rooms(ids=[1200, 650, 2151, 1357, 816], limit=10)
    out_ids = [r.field_id for r in sweep.rooms]
    assert out_ids and out_ids[0] == 1200                             # the proven room is found + ranks best
    assert not ({650, 2151, 1357, 816} & set(out_ids))                # bad framings + the vehicle player excluded
    # the rendered table is console-safe and cites the room
    FR.format_room_table(sweep).encode("cp1252")


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_field_players_resolves_vivi_and_alternate_script_variants():
    # id-centric: an alternate event script on a shared background is its OWN row -- so the Steiner
    # `_b` variant (2050) surfaces next to its Zidane `_a` twin on the same map. Vivi street (100) is
    # the in-game-proven non-Zidane case.
    rows, scanned = FR.field_players(pattern="alxt")
    assert scanned > 10
    by_id = {fp.field_id: fp for fp in rows}
    assert by_id[100].player == "Vivi" and by_id[100].non_zidane
    assert "Steiner" in by_id[2050].player and by_id[2050].non_zidane
    assert any(not fp.non_zidane and fp.player.startswith("Zidane") for fp in rows)  # disc-3 Zidane twin present


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_field_players_non_zidane_only_filters():
    rows, scanned = FR.field_players(pattern="alxt", non_zidane_only=True)
    assert rows and all(fp.non_zidane for fp in rows)
    assert any(fp.field_id == 100 for fp in rows)                  # Vivi survives the filter
    assert scanned > len(rows)                                     # the Zidane fields were filtered out


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_field_players_does_not_flag_zidane_disguise_form():
    # field 401 (Desert Palace) plays as Zidane's ZDD disguise form (model 532) -- it must NOT be flagged
    # non-Zidane (the review caught it leaking into --non-zidane as "Zidane(ZDD) *").
    rows, _ = FR.field_players(pattern="udft")
    by_id = {fp.field_id: fp for fp in rows}
    assert 401 in by_id and not by_id[401].non_zidane


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_analyze_multipc_nonzidane_names_the_controlled_pc():
    # field 2003 (ac_alt) defines Garnet + Eiko (no Zidane). The engine binds control to the LAST
    # DefinePlayerCharacter executed = Eiko (Garnet's is gated, Eiko's is unconditional + spawned later).
    # fork-report must NAME Eiko as the controlled PC, not the first-entry Garnet (the old pents[0] guess).
    rep = FR.analyze(2003)
    assert rep.multi_pc and rep.non_zidane
    assert rep.controlled_name == "Eiko"                 # NOT "Garnet" (entry 7 binds, not the first entry 3)
    out = FR.format_report(rep)
    assert "controls Eiko" in out and "--verbatim" in out


# ---- the Items axis: treasure / gil / shops a verbatim fork reproduces (a plain fork DROPS) ----
from ff9mapkit import data                                                     # noqa: E402
from ff9mapkit.eb import edit, opcodes                                         # noqa: E402

CLEAN = data.blank_field_bytes("us")


def _entry(body):
    """A minimal type-1 entry (one tag-0 function at fpos 4) carrying `body` -- the test-eventscan idiom."""
    return bytes([1, 1]) + struct.pack("<HH", 0, 4) + body


def test_item_label_regular_key_and_card():
    assert FR.item_label(236) == "Potion"
    assert FR.item_label(232) == "Sapphire"              # the gem, not a Potion (the 232 trap)
    assert FR.item_label(0) == "Hammer"
    assert FR.item_label(300) == "key item #44"          # id % 1000 in 256-511 = important/key space
    assert FR.item_label(600) == "card #88"              # id % 1000 in 512-611 = Tetra Master card


def test_item_label_pool_encoded_ids_match_the_engine():
    # the event AddItem operand is POOL-encoded (id % 1000); these are real ids seen on vanilla fields.
    assert FR.item_label(1010) == "item #1010"           # pool 1, %1000=10 -> extended regular (unnamed)
    assert FR.item_label(31000) == "item #31000"         # field 358's "Received [ITEM=0]!" id (pool 31)
    assert FR.item_label(2610) == "card #98"             # %1000=610 -> a card (field 805)
    assert FR.item_label(3700) == "item #3700 (inert)"   # %1000=700 >= 612 -> engine no-op
    assert FR.item_inert(3700) and not FR.item_inert(2610) and not FR.item_inert(238)


def test_scan_item_ops_excludes_inert_grants():
    # an AddItem whose id is an engine no-op (id % 1000 >= 612) grants nothing -> excluded from gives; a card is kept.
    body = (opcodes.add_item(3700, 1)                    # inert (%1000=700) -> not a grant
            + opcodes.add_item(2610, 1)                  # a card (%1000=610) -> a real grant
            + opcodes.RETURN)
    g = edit.append_entry(CLEAN, 10, _entry(body))
    ops = FR.scan_item_ops(g)
    assert ops["gives"] == [(2610, 1)]                   # 3700 excluded, 2610 kept


def test_scan_item_ops_decodes_and_filters():
    # AddItem grants, gil, and a shop are decoded; NoItem(255) is filtered, RemoveItem is counted not granted,
    # and Menu(4,0) (SAVE) is NOT mistaken for a shop (only Menu(2,id) is).
    body = (opcodes.add_item(236, 1)                     # Potion x1
            + opcodes.add_item(237, 3)                   # Hi-Potion x3
            + opcodes.add_item(255, 1)                   # NoItem -> filtered out
            + opcodes.encode(0x49, 240, 1)               # RemoveItem(Phoenix Down) -> counted, not a give
            + opcodes.add_gil(500) + opcodes.add_gil(250)
            + opcodes.menu(2, 7)                         # opens shop #7
            + opcodes.menu(4, 0)                         # the SAVE menu -> must NOT count as a shop
            + opcodes.RETURN)
    g = edit.append_entry(CLEAN, 10, _entry(body))
    ops = FR.scan_item_ops(g)
    assert ops["gives"] == [(236, 1), (237, 3)]          # sorted by id; NoItem filtered
    assert ops["gil_max"] == 500 and ops["gil_any"] is True   # per-grant max (NOT summed to 750)
    assert ops["shops"] == [7]                           # save menu excluded
    assert ops["removes"] == 1
    assert ops["var_give"] is False


def test_scan_item_ops_flags_computed_item_id():
    # an AddItem whose item id is an EXPRESSION (computed) can't be previewed -> var_give, not a give.
    expr = b"\x7d\x00\x00\x7f"                            # a trivial valid expr operand: B_CONST 0 ; end (0x7F)
    body = opcodes.encode(0x48, expr, 1, arg_flags=0b01) + opcodes.RETURN
    g = edit.append_entry(CLEAN, 10, _entry(body))
    ops = FR.scan_item_ops(g)
    assert ops["var_give"] is True and ops["gives"] == []


def test_scan_item_ops_does_not_sum_across_paths_or_show_overcap_gil():
    # a field runs MUTUALLY-EXCLUSIVE gated paths, so the same chest's grant recurs. The preview must NOT sum:
    # two identical grant sites = ONE Ether (count 1, not 2). And an AddGil literal above the 9,999,999 cap is a
    # scripted sentinel (field 854's ~16.7M), so it is suppressed from gil_max but still flips gil_any.
    one = opcodes.add_item(238, 1) + opcodes.add_gil(16776454)
    g = edit.append_entry(CLEAN, 10, _entry(one + one + opcodes.RETURN))
    ops = FR.scan_item_ops(g)
    assert ops["gives"] == [(238, 1)]                    # distinct item; count NOT summed to 2
    assert ops["gil_max"] == 0 and ops["gil_any"] is True  # over-cap literal -> no amount shown, but flagged


def test_scan_item_ops_flags_computed_shop_id():
    # Menu(2, <expr>) is a story-gated shop whose id is picked at runtime -> var_shop (not a concrete shop id).
    expr = b"\x7d\x00\x00\x7f"                            # a trivial valid expr operand
    body = opcodes.encode(0x75, 2, expr, arg_flags=0b10) + opcodes.RETURN  # Menu(menu_id=2, sub_id=<expr>)
    g = edit.append_entry(CLEAN, 10, _entry(body))
    ops = FR.scan_item_ops(g)
    assert ops["var_shop"] is True and ops["shops"] == []


def test_scan_item_ops_alex100_is_well_formed():
    ops = FR.scan_item_ops(ALEX100)
    assert set(ops) == {"gives", "gil_max", "gil_any", "shops", "removes", "var_give", "var_shop"}
    assert isinstance(ops["gives"], list) and isinstance(ops["shops"], list) and isinstance(ops["gil_max"], int)


def test_analyze_eb_items_axis_present_iff_content():
    # the Items line renders exactly when the field grants something (ALEX100 -- whatever it contains).
    rep = FR.analyze_eb(ALEX100, field_id=100, fbg_name="fbg_n01_alxt_map016_at_msa_0")
    out = FR.format_report(rep)
    out.encode("ascii")
    has = bool(rep.item_gives or rep.item_var_give or rep.item_gil_any or rep.item_shops or rep.item_var_shop)
    assert any(l.strip().startswith("Items") for l in out.splitlines()) == has


def test_format_report_items_line_present_and_absent():
    rep = FR.ForkReport(field_id=20, fbg_name="t", roster_class="static-roster")
    rep.n_objects = rep.n_props = 1
    rep.safety = {"clean": 1}
    rep.item_gives = [(236, 1), (237, 3)]
    rep.item_gil_max = 400
    rep.item_gil_any = True
    rep.item_shops = [7]
    out = FR.format_report(rep)
    out.encode("ascii")                                  # ASCII-safe for cp1252 consoles
    line = next(l for l in out.splitlines() if l.strip().startswith("Items"))
    assert "Potion" in line and "x3" in line             # Hi-Potion x3 (count shown only when != 1)
    assert "up to 400 gil" in line and "shop(s) #7" in line
    assert "DROPS them" in line and "ShopItems.csv" in line
    # absent when the field grants nothing
    rep.item_gives, rep.item_gil_max, rep.item_gil_any, rep.item_shops = [], 0, False, []
    assert not any(l.strip().startswith("Items") for l in FR.format_report(rep).splitlines())


def test_format_report_items_line_scripted_gil_when_overcap():
    # gil present but no plausible amount (over-cap / computed) -> "gil (scripted)", not a bogus number.
    rep = FR.ForkReport(field_id=21, fbg_name="u", roster_class="static-roster")
    rep.n_objects = rep.n_talkable = 1
    rep.safety = {"clean": 1}
    rep.item_gil_any = True
    out = FR.format_report(rep)
    out.encode("ascii")
    line = next(l for l in out.splitlines() if l.strip().startswith("Items"))
    assert "gil (scripted)" in line and "up to" not in line


def test_format_report_items_line_for_var_give_or_var_shop_only():
    # the BUG fix: a field whose ONLY item op is computed (var_give / var_shop) must STILL render the Items line
    # (the render guard previously omitted both, silently dropping a real signal the scanner detected).
    rep = FR.ForkReport(field_id=22, fbg_name="v", roster_class="static-roster")
    rep.n_objects = rep.n_talkable = 1
    rep.safety = {"clean": 1}
    rep.item_var_give = True
    out = FR.format_report(rep)
    out.encode("ascii")
    assert any(l.strip().startswith("Items") for l in out.splitlines())
    assert "computed-id item(s)" in out
    # a var_shop-only field renders the story-gated-shop note + the base-CSV caveat
    rep2 = FR.ForkReport(field_id=23, fbg_name="w", roster_class="static-roster")
    rep2.n_objects = rep2.n_talkable = 1
    rep2.safety = {"clean": 1}
    rep2.item_var_shop = True
    line = next(l for l in FR.format_report(rep2).splitlines() if l.strip().startswith("Items"))
    assert "story-gated shop" in line and "ShopItems.csv" in line


def test_shop_is_synthesis_engine_discriminator(monkeypatch):
    # ff9buy.FF9Buy_GetType: a Menu(2, id) opens as SYNTHESIS iff the id is ABSENT from ShopItems.csv.
    # With the install's buy-id set: membership decides (even a custom id >= 32 added to ShopItems = buy).
    monkeypatch.setattr(FR, "_BUY_IDS_MEMO", [set(range(32)) | {40}])
    assert FR.shop_is_synthesis(7) is False
    assert FR.shop_is_synthesis(38) is True               # a vanilla synthesist (absent from ShopItems)
    assert FR.shop_is_synthesis(40) is False              # present in ShopItems -> buy, id band irrelevant
    # offline (no install): the vanilla split -- exact for real donor fields (they only use vanilla ids)
    monkeypatch.setattr(FR, "_BUY_IDS_MEMO", [None])
    assert FR.shop_is_synthesis(7) is False and FR.shop_is_synthesis(38) is True


def test_format_report_items_line_labels_synthesis_shops(monkeypatch):
    monkeypatch.setattr(FR, "_BUY_IDS_MEMO", [set(range(32))])
    rep = FR.ForkReport(field_id=24, fbg_name="x", roster_class="static-roster")
    rep.n_objects = rep.n_talkable = 1
    rep.safety = {"clean": 1}
    rep.item_shops = [7, 38]                              # one buy shop + one synthesist
    out = FR.format_report(rep)
    out.encode("ascii")
    line = next(l for l in out.splitlines() if l.strip().startswith("Items"))
    assert "opens shop(s) #7" in line and "opens SYNTHESIS shop(s) #38" in line
    assert "ShopItems.csv" in line and "Synthesis.csv" in line
    # synthesis-only: the buy-stock caveat drops away, the recipe caveat stays
    rep.item_shops = [38]
    line = next(l for l in FR.format_report(rep).splitlines() if l.strip().startswith("Items"))
    assert "SYNTHESIS shop(s) #38" in line and "Synthesis.csv" in line
    assert "ShopItems.csv" not in line and "opens shop(s)" not in line


# ---- fork-report --explain: NPC-interaction decoder (#14 closed -> read the quest, not the bits) ----
def test_explain_eb_alex100_structure_only_degrades_without_text():
    # ALEX100 is the opening cutscene field -- 0 static NPCs (2 props), no .mes passed -> the decoder must
    # not crash and must report has_text False (the structure-only path is offline-safe + fixture-stable).
    rep = FR.explain_eb(ALEX100, field_id=100, fbg_name="fbg_n01_alxt_map016_at_msa_0")
    assert rep.has_text is False and rep.npcs == [] and rep.n_props == 2
    out = FR.format_explain(rep)
    out.encode("ascii")                                  # _safe_console-free path stays ascii-clean here
    assert "no carried NPCs" in out


def test_resolve_line_placeholder_text_and_runtime():
    from types import SimpleNamespace
    assert FR._resolve_line(None, 5) == "<line 5>"        # no .mes -> placeholder
    assert FR._resolve_line({}, 5) == "<line 5>"
    assert FR._resolve_line({}, None) == "(text chosen at runtime)"
    entries = {5: SimpleNamespace(text="Hello\nthere, traveler")}
    assert FR._resolve_line(entries, 5) == "Hello / there, traveler"
    assert FR._resolve_line(entries, 7).startswith("<line 7")   # absent txid
    long = {9: SimpleNamespace(text="x" * 200)}
    assert FR._resolve_line(long, 9, width=10).endswith("...") and len(FR._resolve_line(long, 9, width=10)) == 13


def test_explain_call_classifies_uid_space():
    from types import SimpleNamespace
    eb = SimpleNamespace(entry_count=40)
    pents = {32}
    assert FR._explain_call(eb, 19, 255, 3, pents) == ("runs its own routine #3", [19])
    assert FR._explain_call(eb, 19, 250, 7, pents)[0].startswith("directs the player")
    assert FR._explain_call(eb, 19, 32, 7, pents)[0].startswith("directs the player")   # a player ENTRY uid
    assert FR._explain_call(eb, 19, 0, 12, pents) == ("runs shared field logic (Main_Init routine #12)", [0])
    assert FR._explain_call(eb, 19, 20, 16, pents) == ("drives object #20 (routine #16)", [20])
    assert FR._explain_call(eb, 19, 252, 1, pents)[1] == []          # a party slot -> not inlined


def test_explain_reason_reads_refs_to_english():
    # the render-only "why" -- the classified refs on the dropped talk handler -> a human sentence.
    main_init = {"refs": [{"klass": "uncarried", "value": 0, "tag": 12, "op": 0x14}]}
    assert "shared field logic (Main_Init)" in FR._explain_reason(main_init)
    player = {"refs": [{"klass": "player", "tag": 27, "op": 0x12}]}
    assert "scripted player sequence" in FR._explain_reason(player)
    startseq = {"refs": [{"klass": "uncarried", "value": 21, "tag": None, "op": 0x43}]}
    assert "background script" in FR._explain_reason(startseq)
    # self/sibling and a tag-less player turn are SAFE -> contribute no reason (fall through to the generic)
    benign = {"refs": [{"klass": "player", "tag": None, "op": 0x51}, {"klass": "sibling", "op": 0x12}]}
    assert "references something" in FR._explain_reason(benign)


def test_format_explain_renders_verdicts_steps_and_verbatim_hint():
    interactive = FR.NpcExplain(16, "GEO_NPC_F2_APM", "interactive", "",
                                [(0, "say", "Hello."), (0, "give", "Potion x2")])
    renderonly = FR.NpcExplain(19, "GEO_NPC_F0_HUM", "render-only",
                               "its talk routine depends on shared field logic (Main_Init)",
                               [(0, "call", "runs shared field logic (Main_Init routine #12)"),
                                (1, "say", "We're having a debate.")])
    rep = FR.ExplainReport(field_id=2803, fbg_name="dg_2f", npcs=[interactive, renderonly], has_text=True)
    out = FR.format_explain(rep)
    out.encode("ascii")
    assert "2 NPC(s): 1 interactive, 1 render-only" in out
    assert "--verbatim" in out                            # the render-only -> verbatim guidance
    assert '"Hello."' in out and "gives Potion x2" in out
    assert "-> runs shared field logic" in out
    assert "    \"We're having a debate.\"" in out        # depth-1 inlined line is extra-indented


def test_format_explain_no_text_notes_placeholder_mode():
    rep = FR.ExplainReport(field_id=1, npcs=[FR.NpcExplain(5, "GEO_NPC_X", "interactive")], has_text=False)
    assert "<line N>" in FR.format_explain(rep)


# ---- install-gated: the end-to-end decode on a real field (Daguerreo 2F sidequests) ----
@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_explain_daguerreo_decodes_the_three_sidequests():
    # field 2803 is the positive control: 3 interactive NPCs + 3 render-only (the debate, the librarian's
    # book quest, the old man's Excalibur trade). The decoder must (a) split 3/3, (b) attribute each
    # render-only NPC's reason to real field logic, (c) surface the real dialogue + the Excalibur grant.
    rep = FR.explain(2803)
    assert rep.has_text is True and len(rep.npcs) == 6
    interactive = [n for n in rep.npcs if n.verdict == "interactive"]
    renderonly = [n for n in rep.npcs if n.verdict == "render-only"]
    assert len(interactive) == 3 and len(renderonly) == 3
    by_slot = {n.slot: n for n in rep.npcs}
    # the debate young man (slot 19) -> shared Main_Init logic; the old man (slot 23) -> a scripted player seq
    assert "Main_Init" in by_slot[19].reason
    assert "scripted player sequence" in by_slot[23].reason
    # the old man's quest reward (Excalibur) is decoded from his (dropped) talk routine
    assert any(k == "give" and "Excalibur" in t for _d, k, t in by_slot[23].steps)
    # and a real dialogue line resolved into the trace (not a <line N> placeholder)
    assert any(k == "say" and "Old Man" in t for _d, k, t in by_slot[23].steps)
    out = FR.format_explain(rep)
    assert "--verbatim" in out and "3 interactive, 3 render-only" in out


# ---- the synthesized fidelity VERDICT (fork-report v2): mode reco + lost-on-mint steer ----------
def test_verdict_recommends_native_for_clean_field():
    v = FR._verdict_line(FR.ForkReport(field_id=1, roster_class="static-roster"))
    assert "Recommended: --native" in v
    assert "Loses" not in v and "[startup]" not in v


def test_verdict_recommends_verbatim_with_reasons_and_startup():
    v = FR._verdict_line(FR.ForkReport(field_id=1, roster_class="story-event", non_zidane=True,
                                       item_gives=[(232, 1)], arrival_spots=3))
    assert "Recommended: --verbatim" in v
    assert "non-Zidane player" in v
    assert "[startup] beat" in v                       # story-event -> the scenario-zero caveat


def test_verdict_lost_on_mint_steer_skips_auto_reproduced():
    real = FR._verdict_line(FR.ForkReport(field_id=1, lost_on_mint=[("narrow-camera letterbox", "camera 1 ... fork in-place")]))
    assert "Loses narrow-camera letterbox" in real and "fork IN-PLACE" in real
    remap = FR._verdict_line(FR.ForkReport(field_id=1, lost_on_mint=[
        ("narrow-map letterbox", "real width 382 -- reproduced by the engine fork-donor remap on a fork that records its donor")]))
    assert "Loses" not in remap                         # the engine reproduces it -> not a fork-in-place steer
    auto = FR._verdict_line(FR.ForkReport(field_id=1, lost_on_mint=[("walkmesh hotfix", "X (auto-reproduced on fork)")]))
    assert "Loses" not in auto                          # the kit reproduces it -> not a fork-in-place steer


def test_verdict_lost_on_mint_steer_includes_actor_tweak():
    # proves the generic steer picks up the idgated.actor_tweaks axis with ZERO forkreport code changes
    v = FR._verdict_line(FR.ForkReport(field_id=1, lost_on_mint=[("actor camera priority", "... -> fork in-place")]))
    assert "Loses actor camera priority" in v and "fork IN-PLACE" in v


def test_verdict_interactions_count_is_npc_clean_only():
    # numerator = CLEAN NPCs (n_interactive), never the props-inclusive safety['clean']; no "render-only"
    # tail when every talkable NPC grafts clean (the "6 of 4 NPC(s)" / spurious-tail regression).
    allc = FR._verdict_line(FR.ForkReport(field_id=1, n_talkable=4, n_interactive=4, safety={"clean": 6}))
    assert "4 of 4 NPC(s) keep their interactions" in allc and "render-only" not in allc
    some = FR._verdict_line(FR.ForkReport(field_id=1, n_talkable=4, n_interactive=1))
    assert "1 of 4 NPC(s) keep their interactions" in some and "the rest render-only" in some


def test_verdict_verbatim_without_startup_for_item_only():
    # a static-roster field whose ONLY --verbatim reason is item grants -> --verbatim but NO [startup] caveat
    v = FR._verdict_line(FR.ForkReport(field_id=1, roster_class="static-roster", item_gives=[(232, 1)]))
    assert "Recommended: --verbatim" in v and "[startup]" not in v


def test_verdict_truncates_reasons_over_three():
    # 5 reasons fire (story-gated, non-Zidane, party, items, per-door) -> first 3 + "..."
    v = FR._verdict_line(FR.ForkReport(field_id=1, roster_class="story-event", non_zidane=True,
                                       party_adds=["Vivi"], item_gives=[(1, 1)], arrival_spots=2))
    assert "..." in v


def test_entry_settle_flag_only_for_scrolling():
    # the coarse entry-settle flag: shown for a SCROLLING field, absent for a fixed-camera one
    assert FR._entry_settle_line(FR.ForkReport(field_id=1, cam_scrolling=True)).lstrip().startswith("Entry settle")
    assert FR._entry_settle_line(FR.ForkReport(field_id=1, cam_scrolling=False)) == ""
    scroll = FR.format_report(FR.ForkReport(field_id=1, cam_scrolling=True, cam_pitch=4.6, cam_fov=51.6))
    assert "Entry settle" in scroll and 'entry_settle = "auto"' in scroll
    fixed = FR.format_report(FR.ForkReport(field_id=1, cam_scrolling=False, cam_pitch=41.0, cam_fov=26.5))
    assert "Entry settle" not in fixed


def test_is_director_flags_a_change_disc_in_the_loop():
    # stock 1800's Dagger_Loop ends in ChangeDisc(34580) -- a warp (disc 2 -> field 1812), so the object is a
    # cutscene director like a Field() warper, not a plain NPC
    from ff9mapkit.eb import EbScript

    def _two_func_entry(loop_body):
        bodies = [(0, opcodes.RETURN), (1, loop_body + opcodes.RETURN)]
        table, pos = b"", len(bodies) * 4
        for tag, body in bodies:
            table += struct.pack("<HH", tag, pos)
            pos += len(body)
        return bytes([0, len(bodies)]) + table + b"".join(b for _, b in bodies)

    warper = EbScript.from_bytes(edit.append_entry(CLEAN, 10, _two_func_entry(opcodes.encode(0xAC, 34580))))
    plain = EbScript.from_bytes(edit.append_entry(CLEAN, 10, _two_func_entry(b"")))
    assert FR._is_director(warper, 10)
    assert not FR._is_director(plain, 10)


@pytest.mark.parametrize("why", [
    dict(roster_class="story-event"), dict(sc_gates=[(2600, None)]), dict(party_required=["Zidane"]),
    dict(party_adds=["Vivi"]), dict(item_gives=[(232, 1)]), dict(arrival_spots=3), {},
])
def test_the_suggested_command_is_the_mode_the_verdict_recommends(why):
    """Field 2352: the Verdict said --verbatim, and the command under it said --native."""
    rep = FR.ForkReport(field_id=2352, player_models=[(0, 98, "Zidane")], **{"roster_class": "static-roster", **why})
    out = FR.format_report(rep)
    cmd = next(ln for ln in out.splitlines() if "ff9mapkit import" in ln)
    mode = "--verbatim" if why else "--native"
    assert f"Recommended: {mode}" in out and mode in cmd
    assert ("--graft-player-funcs" in cmd) is (not why)


def test_the_room_table_explains_its_marks_and_promises_no_single_screen():
    rep = _room_rep(fid=1200, cam_count=2, cam_scrolling=True)
    out = FR.format_room_table(FR.RoomSweep(rooms=[rep], scanned=1, swap_clean=1))
    assert "single-screen" not in out and "'scroll' =" in out and "'2cam' =" in out
