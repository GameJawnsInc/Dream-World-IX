"""Verbatim-.eb fork (docs/FORK_FIDELITY.md, the entry-0 carry): ship a real field's WHOLE event script
instead of re-synthesizing, remapping only the Field() destinations."""
from __future__ import annotations

import pytest

from ff9mapkit import data
from ff9mapkit.content import gateway as _gw
from ff9mapkit.content import verbatim as _vb
from ff9mapkit.eb import EbScript, edit, opcodes


def _fields(eb_bytes):
    s = EbScript.from_bytes(eb_bytes)
    return [i.imm(0) for e in s.entries if not e.empty for f in e.funcs
            for i in s.instrs(f) if i.op == 0x2B]


def test_startup_applies_to_verbatim_eb():
    # REGRESSION (review #1): [startup] presets must reach a verbatim .eb too. build_field ships the verbatim
    # bytes WITHOUT calling build_script, so it must apply _apply_startup itself -- else the documented
    # "pair with [startup] to boot a beat" is a silent no-op and the fork boots at scenario-zero.
    from ff9mapkit import build

    class _P:                          # _apply_startup reads project.raw + project.field (the outpost write)
        def __init__(self, raw):
            self.raw = raw
            self.field = raw.get("field", {})

    blank = data.blank_field_bytes("us")
    assert build._apply_startup(_P({}), blank) == blank        # no [startup] -> byte-identical
    booted = build._apply_startup(_P({"startup": {"scenario": 2600}}), blank)
    assert booted != blank and len(booted) > len(blank)        # the ScenarioCounter preset was injected


def test_on_entry_arms_into_verbatim_bytes():
    # CONVERGENCE with story_flags' [[on_entry]]: like [startup], a field-load hook must fire in a verbatim
    # fork too -- build_field applies the shared _apply_on_entry to the verbatim bytes (the synthesize path's
    # build_script bypasses it). The helper arms a gated, once code entry into Main_Init.
    from ff9mapkit import build
    from ff9mapkit.build import _FlagAlloc
    from ff9mapkit.eb import EbScript

    class _P:
        name = "DV"

        def __init__(self, raw):
            self.raw = raw

    blank = data.blank_field_bytes("us")
    n0 = sum(1 for e in EbScript.from_bytes(blank).entries if not e.empty)
    assert build._apply_on_entry(_P({}), blank, {}, _FlagAlloc(None)) == blank   # no [[on_entry]] -> identical
    # a gated state-advance hook arms as one more code entry (the InitCode-in-Main_Init entry-beat hook)
    armed = build._apply_on_entry(_P({"on_entry": [{"set_scenario": 2600, "requires_scenario": 2000}]}),
                                  blank, {}, _FlagAlloc(None))
    assert armed != blank and len(armed) > len(blank)
    assert sum(1 for e in EbScript.from_bytes(armed).entries if not e.empty) == n0 + 1
    # verbatim drop_messages: a message hook drops the narration (warned) but STILL arms its state-advance
    warns = []
    armed_m = build._apply_on_entry(_P({"on_entry": [{"message": "Hi", "set_scenario": 2600}]}),
                                    blank, {0: 1234}, _FlagAlloc(None), drop_messages=True, warnings=warns)
    assert armed_m != blank and any("dropped" in w for w in warns)


def test_render_retarget_live_table_vs_template():
    # single-field import (no id_remap): the commented-out fill-in template, count 0 (byte-identical golden)
    txt, n = _vb.render_retarget([100, 200], None)
    assert n == 0 and txt == "# (this field's exits: 100, 200)\n# retarget = { 100 = 0 }\n"
    assert _vb.render_retarget([], None) == ("# (this field has no Field() exits)\n", 0)
    # id_remap with NO in-chain dest -> still the template (nothing to wire), count 0
    assert _vb.render_retarget([100], {999: 4100})[1] == 0
    # import-chain: a LIVE table for the in-chain dest; the rest noted as live seams
    txt, n = _vb.render_retarget([100, 200], {100: 4100})
    assert n == 1
    assert txt == ("retarget = { 100 = 4100 }\n"
                   "# (the rest are live seams back into the real game -- not in this chain: 200)\n")
    # every dest in-chain -> no live-seam note
    assert _vb.render_retarget([100], {100: 4100}) == ("retarget = { 100 = 4100 }\n", 1)


def test_remap_fields_patches_destinations():
    # a gateway region warps Field(100); remap_fields retargets it (the verbatim-fork destination remap)
    eb = _gw.inject_gateway(data.blank_field_bytes("us"), 100,
                            zone=_gw.quad_zone([(0, 0), (10, 0), (10, 10), (0, 10)]))
    assert 100 in _fields(eb)
    out = _vb.remap_fields(eb, {100: 4100})
    assert 4100 in _fields(out) and 100 not in _fields(out)
    assert EbScript.from_bytes(out).to_bytes() == out          # still a valid, round-tripping eb
    # ids not in the map stay as live seams; an empty map is a byte-identical no-op
    assert _vb.remap_fields(eb, {999: 4100}) == eb
    assert _vb.remap_fields(eb, {}) == eb


def _change_disc_eb(packed):
    """A valid .eb whose entry 0 runs ``ChangeDisc(packed)`` (stock 1800: 34580 = disc 2, field 1812)."""
    return edit.add_function(data.blank_field_bytes("us"), 0, 30,
                             opcodes.encode(_vb.CHANGE_DISC_OP, packed) + opcodes.RETURN)


def _disc_changes(eb_bytes):
    s = EbScript.from_bytes(eb_bytes)
    return [i.imm(0) for e in s.entries if not e.empty for f in e.funcs
            for i in s.instrs(f) if i.op == _vb.CHANGE_DISC_OP]


def test_remap_fields_retargets_a_change_disc_and_keeps_its_disc():
    # REGRESSION: the remap only knew Field(), so a verbatim fork of 70/1800/2750 kept ChangeDisc's STOCK
    # destination and the disc-change scene warped out of the mod into the real game. The field rides the
    # low 14 bits; the disc bits above it must survive the swap.
    eb = _change_disc_eb(34580)
    assert _disc_changes(eb) == [34580]
    out = _vb.remap_fields(eb, {1812: 4812})
    assert _disc_changes(out) == [(2 << 14) | 4812]
    assert EbScript.from_bytes(out).to_bytes() == out
    assert _vb.remap_fields(eb, {1812: 4812}, change_disc=False) == eb      # the New-Game override's form
    assert _vb.remap_fields(eb, {34580: 4812}) == eb                         # keyed on the FIELD, not the word
    assert _vb.remap_fields(eb, {1800: 4812}) == eb                          # another dest -> a live seam


def test_remap_fields_refuses_a_change_disc_target_past_14_bits():
    # the engine reads only map_id = v & 16383: a 30000-band fork id would land on a different field
    eb = _change_disc_eb(34580)
    with pytest.raises(ValueError, match="14 bits"):
        _vb.remap_fields(eb, {1812: 30812})
    with pytest.raises(ValueError, match="14 bits"):
        _vb.remap_fields(eb, {1812: 16384})                                  # the first id that cannot fit
    assert _disc_changes(_vb.remap_fields(eb, {1812: 16383})) == [(2 << 14) | 16383]   # the last that can
    assert _disc_changes(_vb.remap_fields(eb, {1812: 9500})) == [(2 << 14) | 9500]     # >8191: bit 13 kept
    assert _vb.unencodable_disc_targets(eb, {1812: 16384}) == [(1812, 16384)]
    assert _vb.unencodable_disc_targets(eb, {1812: 16383, 2850: 30000}) == []   # 2850 is no disc change here


def test_warp_dests_lists_both_kinds_and_filters_by_op():
    eb = edit.add_function(_gw.inject_gateway(data.blank_field_bytes("us"), 2850, zone=_zone(10)), 0, 30,
                           opcodes.encode(_vb.CHANGE_DISC_OP, 34580) + opcodes.RETURN)   # 1800's two exits
    assert _vb.warp_dests(eb) == [1812, 2850]
    assert _vb.warp_dests(eb, (_vb.CHANGE_DISC_OP,)) == [1812]
    assert _vb.warp_dests(eb, (_vb.FIELD_OP,)) == [2850]


def test_scan_all_warps_reports_a_change_disc_as_a_scripted_warp():
    # REGRESSION (review): import-chain's walker and lint-campaign's forced-leak check read this scan; with
    # Field() only, 2750's Main_Loop ChangeDisc(52204) -> 3052 was invisible, so a chain without 3052 shipped
    # a live warp into the real game that no seam recorded.
    from ff9mapkit import eventscan
    got = eventscan.scan_all_warps(_change_disc_eb(52204))["scripted"]
    assert [(r["to"], r.get("via")) for r in got] == [(3052, "ChangeDisc")]


def test_validate_refuses_a_change_disc_retarget_past_14_bits(tmp_path):
    # import-chain writes the retarget table; lint / the Workspace Check must refuse an id the build refuses
    from ff9mapkit import build
    bad = _langv(tmp_path, {"us": _change_disc_eb(34580)}, verbatim_extra="retarget = { 1812 = 30812 }\n")
    probs = [p for p in build.validate(bad) if "ChangeDisc" in p]
    assert len(probs) == 1 and "retarget 1812 = 30812" in probs[0] and "14 bits" in probs[0]
    ok = _langv(tmp_path, {"us": _change_disc_eb(34580)}, verbatim_extra="retarget = { 1812 = 4812 }\n")
    assert not [p for p in build.validate(ok) if "ChangeDisc" in p]


def test_the_retarget_template_uncommented_is_toml_and_a_zero_is_refused(tmp_path):
    # the import's template is the instruction ("uncomment the retarget line"): uncommented it must PARSE (the old
    # multi-line { ... } did not -- an inline table stays on one line) and, left at `= 0`, the build must say so
    # rather than ship a warp to field 0
    import tomllib
    from ff9mapkit import build
    txt, _n = _vb.render_retarget([1812, 1813], None)
    line = [ln for ln in txt.splitlines() if ln.startswith("# retarget")][0][2:]
    assert tomllib.loads(line) == {"retarget": {"1812": 0}}
    assert "1812, 1813" in txt                                   # every exit named, for the author to pick from
    zero = _langv(tmp_path, {"us": _change_disc_eb(34580)}, verbatim_extra=line + "\n")
    probs = [p for p in build.validate(zero) if "retarget 1812 = 0" in p]
    assert len(probs) == 1 and "your own field's id" in probs[0]
    ok = _langv(tmp_path, {"us": _change_disc_eb(34580)}, verbatim_extra="retarget = { 1812 = 4812 }\n")
    assert not [p for p in build.validate(ok) if "retarget" in p]


def test_build_ships_the_retargeted_change_disc(tmp_path):
    # end to end through build_mod: the shipped .eb's disc change lands on the fork, disc bits intact
    project = _langv(tmp_path, {"us": _change_disc_eb(34580)}, verbatim_extra="retarget = { 1812 = 4812 }\n")
    shipped, _warns = _ship(tmp_path, project, langs=["us"])
    assert _disc_changes(shipped["us"]) == [(2 << 14) | 4812]


def test_warp_dest_reads_field_and_change_disc():
    s = EbScript.from_bytes(_change_disc_eb((3 << 14) | 3052))               # stock 2750: disc 3, field 3052
    ins = [i for e in s.entries if not e.empty for f in e.funcs for i in s.instrs(f)]
    assert [d for d in map(_vb.warp_dest, ins) if d is not None] == [3052]
    gw = _gw.inject_gateway(data.blank_field_bytes("us"), 100, zone=_gw.quad_zone([(0, 0), (10, 0), (10, 10), (0, 10)]))
    s = EbScript.from_bytes(gw)
    assert 100 in {_vb.warp_dest(i) for e in s.entries if not e.empty for f in e.funcs for i in s.instrs(f)}


def test_fork_donor_id_reads_native_source_field():
    """deploy_field auto-emits ForkDonorPatch for NATIVE/SYNTH forks too: build._verbatim_donor_id resolves the
    donor from `[field] source_field` (the native import's record), not only `[verbatim_eb] donor`."""
    from ff9mapkit.build import _verbatim_donor_id

    class _P:
        def __init__(self, raw):
            self.raw = raw

    assert _verbatim_donor_id(_P({"field": {"source_field": 351}})) == 351   # native fork
    assert _verbatim_donor_id(_P({"verbatim_eb": {"donor": 1860}})) == 1860  # verbatim fork (unchanged)
    assert _verbatim_donor_id(_P({"field": {"borrow_field": 100}})) == 100   # BG-borrow form
    assert _verbatim_donor_id(_P({"field": {}})) is None                     # a non-fork synth field -> no emit


def _game_ready():
    try:
        import UnityPy  # noqa: F401,PLC0415
        from ff9mapkit import config  # noqa: PLC0415
        return config.find_game_path(None) is not None
    except Exception:
        return False


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_import_verbatim_ships_the_whole_donor_eb(tmp_path):
    # import --verbatim emits a [verbatim_eb] block + sidecar; the build ships the donor's WHOLE .eb
    # (Field-remapped) instead of synthesizing -- so the field runs its real logic (in-game proven on Dali Inn).
    from ff9mapkit import build, extract
    meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)
    assert meta["imported_content"]["verbatim_eb"]
    body = toml.read_text()
    assert "[verbatim_eb]" in body
    # #43: a verbatim fork ships a ready-to-uncomment [startup] stub (a fork boots at scenario 0; this is where
    # you set the beat). It's commented so the build IGNORES it (the donor .eb runs as-is)...
    assert "# [startup]" in body and "# scenario = 0" in body, "verbatim toml carries a commented [startup] stub"
    assert "startup" not in build.FieldProject.load(toml).raw, "the stub is commented -> not active until uncommented"
    # ...and uncommenting [startup]+scenario is well-formed TOML of the expected shape (the [startup] VALIDATOR
    # itself is covered by test_startup.py).
    import tomllib
    su = tomllib.loads("[startup]\nscenario = 0\nflags = [ { flag = 184, value = 1 } ]\n"
                       "words = [ { byte = 236, value = 0 } ]\n")["startup"]
    assert su["scenario"] == 0 and su["flags"][0]["flag"] == 184 and su["words"][0]["byte"] == 236
    project = build.FieldProject.load(toml)
    donor = extract.extract_event_script("fbg_n06_vgdl_map101_dl_inn_0")
    assert _vb.verbatim_eb(project) == donor                    # no retarget -> the whole donor .eb, verbatim
    # P2 text: the donor's WHOLE .mes ships too, and the verbatim .eb's index-txids resolve into it (no remap)
    from ff9mapkit import dialogue
    assert meta["imported_content"]["text"]
    us = _vb.verbatim_mes(project, "us")
    assert us == dialogue.extract_field_mes("fbg_n06_vgdl_map101_dl_inn_0", "us")
    shown = {c.txid for c in dialogue.scan_dialogue(EbScript.from_bytes(donor)) if c.txid is not None}
    assert shown and shown <= set(dialogue.parse_mes(us))       # every line the .eb shows resolves in the text
    # with a retarget, that destination is patched in the shipped .eb (the rest stay live seams)
    exits = meta["imported_content"]["field_exits"]
    assert exits                                                # Dali Inn has Field() exits
    project.raw["verbatim_eb"]["retarget"] = {exits[0]: 4100}
    shipped = _vb.verbatim_eb(project)
    assert 4100 in _fields(shipped) and exits[0] not in _fields(shipped)


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_native_import_records_donor_for_forkdonorpatch(tmp_path):
    # A NATIVE (non-verbatim) import now records `[field] source_field = <donor real id>`, so deploy_field can
    # auto-emit ForkDonorPatch (name-keyed occlusion/location fidelity) -- no more hand-written `<fork> <donor>`.
    from ff9mapkit import extract
    from ff9mapkit.build import FieldProject, _verbatim_donor_id
    from ff9mapkit.dialogue import _resolve_field_id
    fbg = "fbg_n06_vgdl_map101_dl_inn_0"
    donor = _resolve_field_id(fbg)
    _m, toml = extract.write_native_project(fbg, tmp_path, name="DV")    # native scene, NOT verbatim
    proj = FieldProject.load(toml)
    assert "verbatim_eb" not in proj.raw                                 # it's a native fork
    assert proj.raw["field"].get("source_field") == donor               # donor recorded in [field]
    assert _verbatim_donor_id(proj) == donor                            # -> deploy_field emits ForkDonorPatch


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_build_field_verbatim_with_logic_edit_end_to_end(tmp_path):
    # REGRESSION: a FULL build of a verbatim fork must run build_field's per-language loop (which reads
    # _verbatim.verbatim_mes) AND apply [[logic_edit]] through compose_verbatim_eb -- the path the GUI panel
    # authors into. Exercises the whole pipe end-to-end (build_mod -> build_field), not just the unit helpers.
    from ff9mapkit import build, extract
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)
    donor = EbScript.from_bytes(extract.extract_event_script("fbg_n06_vgdl_map101_dl_inn_0"))
    site = next(((e.index, f.tag, ins.imm(0))
                 for e in donor.entries if not e.empty for f in e.funcs
                 for ins in donor.instrs(f) if ins.op == 0x2B and ins.imm(0) is not None), None)
    assert site, "Dali Inn has a literal Field() exit"
    ent, tag, dest = site
    project = build.FieldProject.load(toml)
    project.raw["logic_edit"] = [{"kind": "field", "entry": ent, "tag": tag, "op": 0x2B,
                                  "old": dest, "new": 6300, "nth": 0}]
    assert build.validate(project) == []                        # the GUI dry-run's offline gate agrees
    out = tmp_path / "mod"
    build.build_mod([project], out, mod_name="FF9CustomMap")     # must NOT raise (the _verbatim NameError site)
    ebs = list(out.rglob("*.eb.bytes"))
    assert ebs and any(6300 in _fields(p.read_bytes()) for p in ebs), "the [[logic_edit]] field retarget shipped"


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_build_field_verbatim_with_npc_end_to_end(tmp_path):
    # Add a NEW self-contained [[npc]] to a verbatim fork: build must (1) seat the NPC entry BELOW the donor's
    # 9-slot party-character band (so the entry count grows by 1 and the NPC is below the band), (2) ship a
    # _SpeakBTN WindowSync at a high appended txid, and (3) APPEND the NPC's dialogue line to every language's
    # .mes at that txid. This is the [[npc]]-on-verbatim wiring (was in _VERBATIM_IGNORED_BLOCKS).
    from ff9mapkit import build, extract, dialogue
    from ff9mapkit.eb import EbScript
    from ff9mapkit.content import object as _object
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)
    donor = EbScript.from_bytes(extract.extract_event_script("fbg_n06_vgdl_map101_dl_inn_0"))
    project = build.FieldProject.load(toml)
    project.raw["npc"] = [{"name": "Guide", "preset": "vivi", "pos": [100, 200],
                           "dialogue": "Welcome to the modded fork!"}]
    assert build.validate(project) == []                        # Check agrees offline (incl. the txid plan)
    out = tmp_path / "mod"
    build.build_mod([project], out, mod_name="FF9CustomMap")     # must not raise
    ebs = [p for p in out.rglob("*.eb.bytes")]
    assert ebs
    # the NPC seated below the band -> one more entry than the donor, NPC at slot N_donor-9
    band_lo = donor.entry_count - _object.PARTY_BAND_SIZE
    win_txids = set()
    for p in ebs:
        s = EbScript.from_bytes(p.read_bytes())
        assert s.entry_count == donor.entry_count + 1, "the NPC entry was added below the band"
        assert not s.entry(band_lo).empty and s.entry(band_lo).func_by_tag(3) is not None, "NPC talk at band_lo"
        for e in s.entries:
            if e.empty:
                continue
            for f in e.funcs:
                for i in s.instrs(f):
                    if i.op == 0x1F and i.imm(2) is not None and i.imm(2) >= 1000:
                        win_txids.add(i.imm(2))
    assert win_txids, "the NPC _SpeakBTN WindowSync was injected at an appended txid"
    mes = [p for p in out.rglob("*.mes")]
    assert mes and any("Welcome to the modded fork!" in p.read_text(encoding="utf-8") for p in mes), \
        "the NPC dialogue shipped in the appended .mes"


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_build_field_verbatim_with_opens_shop_end_to_end(tmp_path):
    # A shopkeeper [[npc]] opens_shop ADDED to a verbatim fork: the NPC seated below the band gets a tag-3 talk
    # body that (greets, then) opens the shop -- Menu(2, id) (op 0x75) -- and the custom [[shop]] inventory ships
    # in ShopItems.csv. The verbatim opener wiring (was warned + skipped; now passes speak_body to inject_npc).
    from ff9mapkit import build, extract
    from ff9mapkit.eb import EbScript
    from ff9mapkit.content import object as _object
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)
    donor = EbScript.from_bytes(extract.extract_event_script("fbg_n06_vgdl_map101_dl_inn_0"))
    project = build.FieldProject.load(toml)
    project.raw["shop"] = [{"id": 40, "comment": "Test", "sells": ["Potion", "Hi-Potion", "Phoenix Down"]}]
    project.raw["npc"] = [{"name": "Merchant", "preset": "vivi", "pos": [100, 200],
                           "dialogue": "Care to buy?", "opens_shop": 40}]
    assert build.validate(project) == []                         # Check agrees offline
    out = tmp_path / "mod"
    build.build_mod([project], out, mod_name="FF9CustomMap")     # must not raise
    band_lo = donor.entry_count - _object.PARTY_BAND_SIZE
    ebs = [p for p in out.rglob("*.eb.bytes")]
    assert ebs
    for p in ebs:
        s = EbScript.from_bytes(p.read_bytes())
        assert s.entry_count == donor.entry_count + 1            # merchant seated below the band
        tag3 = s.entry(band_lo).func_by_tag(3)
        assert tag3 is not None, "merchant has a tag-3 talk body"
        menus = [(i.imm(0), i.imm(1)) for i in s.instrs(tag3) if i.op == 0x75]
        assert (2, 40) in menus, f"merchant tag-3 should open shop 40 via Menu(2,40); got {menus}"
        assert any(i.op == 0x1F for i in s.instrs(tag3)), "the dialogue greeting (WindowSync) precedes the shop open"
    csv = list(out.rglob("ShopItems.csv"))
    assert csv and ";40;" in csv[0].read_text(encoding="utf-8"), "the custom shop 40 inventory shipped to ShopItems.csv"


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_build_field_verbatim_with_npc_choice_end_to_end(tmp_path):
    # An NPC dialogue [[choice]] ADDED to a verbatim fork: the below-band NPC's tag-3 talk body opens a menu
    # (a WindowSync prompt + a GetChoose branch) whose rows give an item / gil; the prompt + option rows +
    # replies ship on the appended-.mes channel (a [CHOO] entry). The verbatim choice wiring (was dropped).
    from ff9mapkit import build, extract
    from ff9mapkit.eb import EbScript
    from ff9mapkit.content import object as _object
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)
    donor = EbScript.from_bytes(extract.extract_event_script("fbg_n06_vgdl_map101_dl_inn_0"))
    project = build.FieldProject.load(toml)
    project.raw["npc"] = [{"name": "Quizzer", "preset": "vivi", "pos": [100, 200]}]
    project.raw["choice"] = [{"npc": "Quizzer", "prompt": "What'll it be?", "options": [
        {"text": "A Potion", "give_item": ["Potion", 1], "reply": "Here you go!"},
        {"text": "Some gil", "gil": 100, "reply": "Spend it well."},
        {"text": "Nothing"}]}]
    assert build.validate(project) == []                         # Check agrees offline
    out = tmp_path / "mod"
    build.build_mod([project], out, mod_name="FF9CustomMap")     # must not raise
    band_lo = donor.entry_count - _object.PARTY_BAND_SIZE
    ebs = [p for p in out.rglob("*.eb.bytes")]
    assert ebs
    for p in ebs:
        s = EbScript.from_bytes(p.read_bytes())
        assert s.entry_count == donor.entry_count + 1            # the choice NPC seated below the band
        tag3 = s.entry(band_lo).func_by_tag(3)
        assert tag3 is not None, "the choice NPC has a tag-3 talk body"
        ops = [i.op for i in s.instrs(tag3)]
        assert 0x1F in ops, "the choice prompt WindowSync"
        assert 0x48 in ops, "option 0 gives an item (AddItem)"
        assert 0xCE in ops, "option 1 gives gil (give_gil)"
    mes = [p for p in out.rglob("*.mes")]
    blob = "".join(p.read_text(encoding="utf-8") for p in mes)
    assert "What'll it be?" in blob and "A Potion" in blob and "Here you go!" in blob, "the choice text shipped"
    assert "[CHOO]" in blob, "the [CHOO] menu tag is in the appended choice entry"


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_build_field_verbatim_with_cutscene_conductor_end_to_end(tmp_path):
    # A MULTI-ACTOR [cutscene] conductor ADDED to a verbatim fork: a below-band DIRECTOR code entry drives two
    # additive NPCs (by their below-band uids) + the player (250) via the *Ex opcodes; say lines ship on the
    # appended-.mes channel. (Previously [cutscene] was dropped entirely on a verbatim fork.)
    from ff9mapkit import build, extract
    from ff9mapkit.eb import EbScript
    from ff9mapkit.content import object as _object
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)
    donor = EbScript.from_bytes(extract.extract_event_script("fbg_n06_vgdl_map101_dl_inn_0"))
    project = build.FieldProject.load(toml)
    project.raw["npc"] = [{"name": "lefty", "preset": "vivi", "pos": [100, 200], "dialogue": "."},
                          {"name": "righty", "preset": "vivi", "pos": [300, 200], "dialogue": "."}]
    project.raw["cutscene"] = {"once": True, "actors": ["lefty", "righty", "player"], "steps": [
        {"actor": "lefty", "walk": [800, 200]},                  # walk on a verbatim fork (a tag on lefty's below-band entry)
        {"actor": "lefty", "turn": 128},
        {"actor": "lefty", "say": "We exist on a verbatim fork."},
        {"actor": "righty", "animation": "glad"},
        {"actor": "righty", "say": "Driven by one below-band conductor."},
        {"actor": "player", "say": "Neat."}]}
    assert build.validate(project) == []                         # Check agrees offline
    out = tmp_path / "mod"
    build.build_mod([project], out, mod_name="FF9CustomMap")     # must not raise
    band_lo = donor.entry_count - _object.PARTY_BAND_SIZE        # lefty=band_lo, righty=band_lo+1, conductor=band_lo+2
    ebs = [p for p in out.rglob("*.eb.bytes")]
    assert ebs
    for p in ebs:
        s = EbScript.from_bytes(p.read_bytes())
        assert s.entry_count == donor.entry_count + 4            # 2 NPCs + the control WATCHDOG + 1 conductor (a walk = a TAG, not an entry)
        wd = s.entry(band_lo + 2).func_by_tag(0)                 # the shared control watchdog (late-grant re-lock)
        assert wd is not None
        assert 0x2D in [i.op for i in s.instrs(wd)]              # its DisableMove re-lock
        cond = s.entry(band_lo + 3).func_by_tag(0)               # the conductor's single director function
        assert cond is not None
        speak_uids = {i.imm(0) for i in s.instrs(cond) if i.op == 0x95}   # WindowSyncEx targets, by uid
        assert band_lo in speak_uids and 250 in speak_uids       # lefty (below-band uid) + the player speak by id
        ops = [i.op for i in s.instrs(cond)]
        assert 0xBB in ops and 0xBD in ops                       # TimedTurnEx + RunAnimationEx (drive actors by id)
        assert 0x2D in ops and 0x2E in ops                       # control lock + release
        # the walk beat: lefty's below-band entry got a walk tag (20), and the conductor RunScriptSyncs into it
        assert s.entry(band_lo).func_by_tag(20) is not None, "walk tag on lefty's below-band entry"
        runscripts = [(i.imm(0), i.imm(1), i.imm(2)) for i in s.instrs(cond) if i.op == 0x14]
        assert (2, band_lo, 20) in runscripts                    # RunScriptSync(level=2, uid=lefty, tag=20)
    blob = "".join(p.read_text(encoding="utf-8") for p in out.rglob("*.mes"))
    assert "We exist on a verbatim fork." in blob and "Neat." in blob    # say lines shipped on the appended channel


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_build_field_verbatim_parallel_walk_end_to_end(tmp_path):
    # Two additive NPCs walk SIMULTANEOUSLY on a verbatim fork (the 2nd beat with_prev): each below-band entry
    # gets a walk tag (20) AND a bare-RETURN join tag (19); the below-band conductor forks BOTH async
    # (RunScriptAsync) then drains BOTH (RunScriptSync into tag 19) -- the engine's async barrier on a fork.
    from ff9mapkit import build, extract
    from ff9mapkit.eb import EbScript
    from ff9mapkit.content import object as _object
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)
    donor = EbScript.from_bytes(extract.extract_event_script("fbg_n06_vgdl_map101_dl_inn_0"))
    project = build.FieldProject.load(toml)
    project.raw["npc"] = [{"name": "lefty", "preset": "vivi", "pos": [100, 200], "dialogue": "."},
                          {"name": "righty", "preset": "vivi", "pos": [300, 200], "dialogue": "."}]
    project.raw["cutscene"] = {"once": True, "actors": ["lefty", "righty"], "steps": [
        {"actor": "lefty", "walk": [800, 200]},
        {"actor": "righty", "walk": [600, 400], "with_prev": True}]}   # righty walks together with lefty
    assert build.validate(project) == []
    out = tmp_path / "mod"
    build.build_mod([project], out, mod_name="FF9CustomMap")          # must not raise
    band_lo = donor.entry_count - _object.PARTY_BAND_SIZE             # lefty=band_lo, righty=band_lo+1, conductor=band_lo+2
    ebs = [p for p in out.rglob("*.eb.bytes")]
    assert ebs
    for p in ebs:
        s = EbScript.from_bytes(p.read_bytes())
        assert s.entry_count == donor.entry_count + 4                 # 2 NPCs + watchdog + conductor below the band (walks = TAGS)
        for sl in (band_lo, band_lo + 1):                             # both NPC entries got a walk tag AND a join tag
            assert s.entry(sl).func_by_tag(20) is not None and s.entry(sl).func_by_tag(19) is not None
        cond = s.entry(band_lo + 3).func_by_tag(0)
        forks = sorted((i.imm(1), i.imm(2)) for i in s.instrs(cond) if i.op == 0x10)   # RunScriptAsync(level, uid, tag)
        drains = sorted((i.imm(1), i.imm(2)) for i in s.instrs(cond) if i.op == 0x14)  # RunScriptSync(level, uid, tag)
        assert forks == [(band_lo, 20), (band_lo + 1, 20)]           # both walks forked async, by below-band uid
        assert drains == [(band_lo, 19), (band_lo + 1, 19)]          # then both drained via the bare-RETURN join tag


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_build_field_verbatim_player_walk_end_to_end(tmp_path):
    # The PLAYER walks in a conductor on a verbatim fork: the walk tag lands on the DONOR's player entry
    # (DefinePlayerCharacter), NOT a below-band slot, and the conductor RunScriptSyncs into uid 250.
    from ff9mapkit import build, extract
    from ff9mapkit.eb import EbScript
    from ff9mapkit.content import object as _object, player as _player
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)
    donor = EbScript.from_bytes(extract.extract_event_script("fbg_n06_vgdl_map101_dl_inn_0"))
    pe = _player.find_player_entry(donor)
    project = build.FieldProject.load(toml)
    project.raw["npc"] = [{"name": "lefty", "preset": "vivi", "pos": [100, 200], "dialogue": "."}]
    project.raw["cutscene"] = {"once": True, "actors": ["lefty", "player"], "steps": [
        {"actor": "lefty", "say": "Come here."},
        {"actor": "player", "walk": [400, 300]}]}                    # the player walks (a tag on the donor's player entry)
    assert build.validate(project) == []
    out = tmp_path / "mod"
    build.build_mod([project], out, mod_name="FF9CustomMap")         # must not raise (tag 20 free on the player entry)
    band_lo = donor.entry_count - _object.PARTY_BAND_SIZE            # lefty=band_lo, watchdog=band_lo+1, conductor=band_lo+2
    ebs = [p for p in out.rglob("*.eb.bytes")]
    assert ebs
    for p in ebs:
        s = EbScript.from_bytes(p.read_bytes())
        assert s.entry(pe).func_by_tag(20) is not None              # the walk tag is on the DONOR player entry (index unchanged)
        cond = s.entry(band_lo + 2).func_by_tag(0)
        calls = [(i.imm(0), i.imm(1), i.imm(2)) for i in s.instrs(cond) if i.op == 0x14]
        assert (2, 250, 20) in calls                                # conductor RunScriptSync(2, player=250, 20)


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_build_field_verbatim_conductor_exit_warp_end_to_end(tmp_path):
    # A conductor on a verbatim fork with `exit_warp`: the below-band director ENDS with a fade + Field(target)
    # (the warp-back) instead of EnableMove -- the player is warped out after the scene (the same lever the
    # forced-ATE scene uses to return the player). exit_warp sits OUTSIDE the once-gate so it always fires.
    from ff9mapkit import build, extract
    from ff9mapkit.eb import EbScript
    from ff9mapkit.content import event as _event
    from ff9mapkit.content import object as _object
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)
    donor = EbScript.from_bytes(extract.extract_event_script("fbg_n06_vgdl_map101_dl_inn_0"))
    project = build.FieldProject.load(toml)
    project.raw["npc"] = [{"name": "lefty", "preset": "vivi", "pos": [100, 200], "dialogue": "."}]
    project.raw["cutscene"] = {"once": True, "actors": ["lefty"], "then_warp": 1153, "then_entrance": 3,
                               "steps": [{"actor": "lefty", "say": "The scene ends -- and out you go."}]}
    assert build.validate(project) == []
    out = tmp_path / "mod"
    build.build_mod([project], out, mod_name="FF9CustomMap")         # must not raise
    band_lo = donor.entry_count - _object.PARTY_BAND_SIZE            # lefty=band_lo, watchdog=band_lo+1, conductor=band_lo+2
    ebs = [p for p in out.rglob("*.eb.bytes")]
    assert ebs
    for p in ebs:
        s = EbScript.from_bytes(p.read_bytes())
        cond = s.entry(band_lo + 2).func_by_tag(0)
        ops = [i.op for i in s.instrs(cond)]
        assert 1153 in [i.imm(0) for i in s.instrs(cond) if i.op == 0x2B]   # ends with Field(exit_warp) -- the warp-back
        assert _event.warp(1153, 3, fade=True) in s.data[cond.abs_start:cond.abs_end]      # ...at the entrance it names
        assert 0x2E not in ops                                      # NO EnableMove (the destination restores control)


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_build_field_verbatim_with_readable_prop_end_to_end(tmp_path):
    # A readable [[prop]] (dialogue=) ADDED to a verbatim fork: the below-band prop object is NON-bare -- it
    # gets a tag-3 WindowSync into the appended-.mes channel, so it reads when examined (vs silent set-dressing).
    from ff9mapkit import build, extract
    from ff9mapkit.eb import EbScript
    from ff9mapkit.content import object as _object
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)
    donor = EbScript.from_bytes(extract.extract_event_script("fbg_n06_vgdl_map101_dl_inn_0"))
    project = build.FieldProject.load(toml)
    project.raw["prop"] = [{"prop": "chest", "pos": [100, 200], "dialogue": "A weathered old chest. It won't budge."}]
    assert build.validate(project) == []                         # Check agrees offline
    out = tmp_path / "mod"
    build.build_mod([project], out, mod_name="FF9CustomMap")     # must not raise
    band_lo = donor.entry_count - _object.PARTY_BAND_SIZE
    ebs = [p for p in out.rglob("*.eb.bytes")]
    assert ebs
    for p in ebs:
        s = EbScript.from_bytes(p.read_bytes())
        assert s.entry_count == donor.entry_count + 1            # a single readable prop seated below the band
        tag3 = s.entry(band_lo).func_by_tag(3)
        assert tag3 is not None, "the readable prop has a tag-3 talk body (NOT bare set-dressing)"
        assert any(i.op == 0x1F for i in s.instrs(tag3)), "the prop's dialogue WindowSync"
    mes = [p for p in out.rglob("*.mes")]
    assert any("A weathered old chest." in p.read_text(encoding="utf-8") for p in mes), "prop dialogue shipped in .mes"


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_build_field_verbatim_with_chest_end_to_end(tmp_path):
    # A real [[chest]] on a verbatim fork: ONE object below the band with a flag-gated pose Init (the two
    # SetStandAnimation open/closed = the savable open-state), a tag-3 open handler (RunAnimation lid 7336 +
    # AddItem 0x48 + window-7 Received), and a "Received [ITEM=0]!" line appended to the .mes.
    from ff9mapkit import build, extract
    from ff9mapkit.eb import EbScript
    from ff9mapkit.content import object as _object
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)
    donor = EbScript.from_bytes(extract.extract_event_script("fbg_n06_vgdl_map101_dl_inn_0"))
    project = build.FieldProject.load(toml)
    project.raw["chest"] = [{"pos": [0, 0], "item": "Potion", "count": 1, "flag": 8720}]
    assert build.validate(project) == []
    out = tmp_path / "mod"
    build.build_mod([project], out, mod_name="FF9CustomMap")
    band_lo = donor.entry_count - _object.PARTY_BAND_SIZE
    ebs = [p for p in out.rglob("*.eb.bytes")]
    assert ebs
    for p in ebs:
        s = EbScript.from_bytes(p.read_bytes())
        assert s.entry_count == donor.entry_count + 1
        e = s.entry(band_lo)
        poses = [i.imm(0) for i in s.instrs(e.func_by_tag(0)) if i.op == 0x33]
        assert 7338 in poses and 7339 in poses, poses              # the open/closed savable pose branch
        assert any(i.op == 0x40 and i.imm(0) == 7336 for i in s.instrs(e.func_by_tag(3))), "lid animation"
        assert any(i.op == 0x48 for i in s.instrs(e.func_by_tag(3))), "AddItem"
    mes = [p for p in out.rglob("*.mes")]
    assert mes and any("Received" in p.read_text(encoding="utf-8") for p in mes), "Received line shipped"


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_build_field_verbatim_with_prop_end_to_end(tmp_path):
    # Add a VISIBLE [[prop]] (a chest model) to a verbatim fork: build must seat the prop object below the
    # band (SetModel 0x2F present, no talk tag-3) and lint clean.
    from ff9mapkit import build, extract
    from ff9mapkit.eb import EbScript
    from ff9mapkit.content import object as _object
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)
    donor = EbScript.from_bytes(extract.extract_event_script("fbg_n06_vgdl_map101_dl_inn_0"))
    project = build.FieldProject.load(toml)
    project.raw["prop"] = [{"prop": "chest", "pos": [0, 0]}]
    assert build.validate(project) == []
    out = tmp_path / "mod"
    build.build_mod([project], out, mod_name="FF9CustomMap")
    ebs = [p for p in out.rglob("*.eb.bytes")]
    assert ebs
    band_lo = donor.entry_count - _object.PARTY_BAND_SIZE
    for p in ebs:
        s = EbScript.from_bytes(p.read_bytes())
        assert s.entry_count == donor.entry_count + 1
        pr = s.entry(band_lo)
        assert not pr.empty and pr.func_by_tag(3) is None and any(
            i.op == 0x2F for f in pr.funcs for i in s.instrs(f)), "bare prop with a SetModel, below the band"


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_build_field_verbatim_prop_stock_disables_is_switched_off_under_the_donor_mcf(tmp_path):
    # A verbatim fork ships its donor's MCF, which shadows every actor. A kit [[prop]] of a model stock
    # disables (the tent) gets stock's DisableShadow into its Init RETURN; one stock lets cast (the cask) gets
    # nothing. Without the MCF neither gets an op -- the verbatim path casts no kit shadow ops at all.
    from ff9mapkit import build, extract
    from ff9mapkit.eb import EbScript
    from ff9mapkit.content import object as _object
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)
    donor = EbScript.from_bytes(extract.extract_event_script("fbg_n06_vgdl_map101_dl_inn_0"))
    band_lo = donor.entry_count - _object.PARTY_BAND_SIZE

    def prop_inits(with_mcf):
        project = build.FieldProject.load(toml)
        assert bool(project.field.get("mapconfig")), "the verbatim import ships the donor MCF"
        if not with_mcf:
            del project.raw["field"]["mapconfig"]
        project.raw["prop"] = [{"prop": "tent", "pos": [0, 0]}, {"prop": "cask", "pos": [100, 0]}]
        assert build.validate(project) == []
        out = tmp_path / f"mod{int(with_mcf)}"
        build.build_mod([project], out, mod_name="FF9CustomMap")
        s = EbScript.from_bytes(next(out.rglob("EVT_DV.eb.bytes")).read_bytes())
        props = [s.entry(i) for i in range(band_lo, band_lo + 2)]
        return {next(i.imm(0) for i in s.instrs(e.func_by_tag(0)) if i.op == 0x2F):
                [i.op for i in s.instrs(e.func_by_tag(0))] for e in props}

    tent, cask = 225, 241
    on, off = prop_inits(True), prop_inits(False)
    assert on[tent][-2:] == [0x80, 0x04] and 0x80 not in on[cask]
    assert 0x80 not in off[tent] and 0x80 not in off[cask]
    assert on[tent][:-2] == off[tent][:-1] and on[cask] == off[cask]    # the one op, nothing else


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_build_field_verbatim_shadow_false_npc_and_chest_under_the_donor_mcf(tmp_path):
    # The same lever on a verbatim fork's kit [[npc]] and [[chest]]: under the donor MCF a `shadow = false`
    # gets stock's DisableShadow into its Init RETURN; without the MCF (and for an absent key) nothing.
    from ff9mapkit import build, extract
    from ff9mapkit.eb import EbScript
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)

    def inits(with_mcf):
        project = build.FieldProject.load(toml)
        if not with_mcf:
            del project.raw["field"]["mapconfig"]
        project.raw["npc"] = [{"name": "off", "model": "GEO_NPC_F0_CSO", "pos": [0, 0], "shadow": False},
                              {"name": "on", "model": "GEO_NPC_F0_MOG", "pos": [100, 0]}]
        project.raw["chest"] = [{"pos": [200, 0], "item": "Potion", "flag": 8712, "shadow": False}]
        assert build.validate(project) == []
        out = tmp_path / f"mod{int(with_mcf)}"
        build.build_mod([project], out, mod_name="FF9CustomMap")
        s = EbScript.from_bytes(next(out.rglob("EVT_DV.eb.bytes")).read_bytes())
        got = {}
        for e in s.entries:
            f0 = None if e.empty else e.func_by_tag(0)
            ops = [i.op for i in s.instrs(f0)] if f0 is not None else []
            sm = next((i for i in s.instrs(f0) if i.op == 0x2F), None) if f0 is not None else None
            if sm is not None and sm.imm(0) in (217, 220, 75):
                got.setdefault(sm.imm(0), []).append(ops)
        return got

    cso, mog, chest = 217, 220, 75
    on, off = inits(True), inits(False)
    assert on[cso][-1][-2:] == [0x80, 0x04] and on[chest][-1][-2:] == [0x80, 0x04]
    assert all(0x80 not in ops for ops in on[mog])                    # absent key: the MCF casts it
    assert all(0x80 not in ops for k in (cso, chest) for ops in off[k][-1:])


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_build_field_verbatim_with_event_end_to_end(tmp_path):
    # Add a NEW [[event]] chest to a verbatim fork: build must seat the event region(s) BELOW the band, give
    # the item (AddItem 0x48), and APPEND the "found" message to every language's .mes at a high txid.
    from ff9mapkit import build, extract
    from ff9mapkit.eb import EbScript
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)
    donor = EbScript.from_bytes(extract.extract_event_script("fbg_n06_vgdl_map101_dl_inn_0"))
    project = build.FieldProject.load(toml)
    project.raw["event"] = [{"zone": [[0, 0], [100, 0], [100, 100], [0, 100]], "give_item": ["Potion", 1],
                             "message": "You found a Potion!", "once": True}]
    assert build.validate(project) == []
    out = tmp_path / "mod"
    build.build_mod([project], out, mod_name="FF9CustomMap")
    ebs = [p for p in out.rglob("*.eb.bytes")]
    assert ebs
    for p in ebs:
        s = EbScript.from_bytes(p.read_bytes())
        assert s.entry_count >= donor.entry_count + 2          # >=1 event region + the shared arm entry
        assert any(i.op == 0x48 for e in s.entries if not e.empty for f in e.funcs for i in s.instrs(f)), "AddItem"
    mes = [p for p in out.rglob("*.mes")]
    assert mes and any("You found a Potion!" in p.read_text(encoding="utf-8") for p in mes), "event .mes shipped"


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_build_field_verbatim_with_show_line_end_to_end(tmp_path):
    # Phase 4b show_line: a [[logic_add]] that SHOWS a line must (1) build clean, (2) ship a WindowSync into
    # the verbatim .eb at a txid ABOVE the donor text, and (3) APPEND that line to every language's .mes at
    # the same txid -- the give_item "Received..." gap closed via the [[on_entry]]-style .mes channel.
    from ff9mapkit import build, extract, dialogue
    from ff9mapkit.eb import EbScript
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV", verbatim=True)
    project = build.FieldProject.load(toml)
    project.raw["logic_add"] = [{"kind": "give_item", "entry": 0, "tag": 0, "item": "Potion",
                                 "message": "SHOW LINE TEST!"}]
    assert build.validate(project) == []                        # Check agrees offline (incl. the txid plan)
    out = tmp_path / "mod"
    build.build_mod([project], out, mod_name="FF9CustomMap")     # must not raise
    # the shipped .eb has a WindowSync (0x1F) to a high (appended) txid, and gives the Potion (0x48)
    ebs = [p for p in out.rglob("*.eb.bytes")]
    assert ebs
    win_txids = set()
    for p in ebs:
        s = EbScript.from_bytes(p.read_bytes())
        for e in s.entries:
            if e.empty:
                continue
            for f in e.funcs:
                for i in s.instrs(f):
                    if i.op == 0x1F and i.imm(2) is not None and i.imm(2) >= 1000:
                        win_txids.add(i.imm(2))
    assert win_txids, "the show_line WindowSync was injected at an appended txid"
    # the appended .mes line is present at that txid in the shipped text
    mes = [p for p in out.rglob("*.mes")]
    assert mes
    hit = False
    for p in mes:
        parsed = dialogue.parse_mes(p.read_text(encoding="utf-8"))
        for t in win_txids:
            if t in parsed and "SHOW LINE TEST!" in parsed[t].text:
                hit = True
    assert hit, "the show_line text shipped in the .mes at the WindowSync's txid"


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_import_chain_verbatim_wires_a_connected_slice(tmp_path):
    # import-chain --verbatim forks a CONNECTED slice: every member ships its donor's WHOLE .eb (run as-is),
    # with the IN-CHAIN Field() exits retargeted to sibling forks + each member's donor .mes at the donor's
    # OWN registered textid (EVENT_ID_TO_MES -- a valid MesDB key). A 2-field slice: the Dali Inn (FieldScene
    # id 351) -> the Dali Wheel (350, one of its real exits). The inn's Field(350) must point at the wheel's
    # NEW id; the inn's out-of-chain exits stay live seams; both get the donor's registered textid.
    from collections import OrderedDict

    from ff9mapkit import build, campaign
    from ff9mapkit.chain import WALK_IN, GraphResult
    from ff9mapkit._fieldtext import EVENT_ID_TO_MES

    INN, WHEEL = 351, 350                                      # FieldScene ids (ID_TO_FBG keys), not event ids
    nodes = OrderedDict()
    nodes[INN] = {"zone": "vgdl", "found": True, "hop": 0, "overworld_exits": [], "encounter": None,
                  "music": None, "edges": [{"to": WHEEL, "kind": WALK_IN, "entrance": 0,
                                            "zone": [(0, 0), (1, 0), (1, 1), (0, 1)], "story_conditional": False}]}
    nodes[WHEEL] = {"zone": "vgdl", "found": True, "hop": 1, "overworld_exits": [], "encounter": None,
                    "music": None, "edges": []}
    result = GraphResult(nodes=nodes, portals=[], seams=[], unforkable=[], seeds=[INN],
                         allowed_zones={"vgdl"}, truncated=False, remaining=0,
                         bounds={"max_hops": 20, "max_fields": 25, "zones": ["vgdl"],
                                 "follow_scripted": False, "stop_at_zone_boundary": True})

    plan = campaign.write_campaign(result, tmp_path, id_base=6000, name="DALI", mod_folder="FF9CustomMap-ow",
                                   verbatim=True)
    by_real = {m.real_id: m for m in plan.members}
    inn, wheel = by_real[INN], by_real[WHEEL]
    assert inn.new_id == 6000 and wheel.new_id == 6001 and inn.mode == "native"

    # each member is a verbatim fork at its donor's OWN registered textid (a valid MesDB key, so the
    # FieldScene line registers). Same-zone members share it -- and ship IDENTICAL zone text, so no clobber.
    inn_proj = build.FieldProject.load(tmp_path / inn.toml_rel)
    wheel_proj = build.FieldProject.load(tmp_path / wheel.toml_rel)
    assert "verbatim_eb" in inn_proj.raw and "verbatim_eb" in wheel_proj.raw
    assert inn_proj.text_block == EVENT_ID_TO_MES[INN]         # the donor's own registered textid, not 1073
    assert wheel_proj.text_block == EVENT_ID_TO_MES[WHEEL]
    if inn_proj.text_block == wheel_proj.text_block:           # same zone -> the shipped .mes must be identical
        assert (_vb.verbatim_mes(inn_proj, "us") == _vb.verbatim_mes(wheel_proj, "us"))

    # the LIVE retarget: the inn's in-chain exits (Field(350)->wheel, Field(351)->itself) point at the forks;
    # its OUT-of-chain exits stay live seams back into the real game.
    inn_eb = _vb.verbatim_eb(inn_proj)
    rt = inn_proj.raw["verbatim_eb"]["retarget"]              # TOML inline-table keys are strings
    assert {int(k): int(v) for k, v in rt.items()} == {WHEEL: 6001, INN: 6000}
    assert 6001 in _fields(inn_eb) and 6000 in _fields(inn_eb)
    assert WHEEL not in _fields(inn_eb) and INN not in _fields(inn_eb)
    for seam in (352, 450):                                    # out-of-chain exits untouched (warp to live game)
        assert seam in _fields(inn_eb)


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_import_chain_swap_player_swaps_every_member(tmp_path):
    # import-chain --swap-player: every verbatim member's controlled player rig is swapped to the chosen
    # character, so you play as that character across the whole chain; plan.swap_player records it.
    from collections import OrderedDict

    from ff9mapkit import build, campaign, eventscan
    from ff9mapkit.chain import GraphResult

    INN = 351
    nodes = OrderedDict()
    nodes[INN] = {"zone": "vgdl", "found": True, "hop": 0, "overworld_exits": [], "encounter": None,
                  "music": None, "edges": []}
    result = GraphResult(nodes=nodes, portals=[], seams=[], unforkable=[], seeds=[INN],
                         allowed_zones={"vgdl"}, truncated=False, remaining=0,
                         bounds={"max_hops": 20, "max_fields": 25, "zones": ["vgdl"],
                                 "follow_scripted": False, "stop_at_zone_boundary": True})
    plan = campaign.write_campaign(result, tmp_path, id_base=6000, name="DALI", mod_folder="FF9CustomMap-ow",
                                   verbatim=True, swap_player="steiner")
    assert plan.swap_player == "steiner"
    proj = build.FieldProject.load(tmp_path / plan.members[0].toml_rel)
    es = EbScript.from_bytes(_vb.verbatim_eb(proj))
    models = [eventscan._player_model(es, p) for p in eventscan.resolve_player_entries(es)]
    assert 5489 in models                                      # Steiner (model 5489) now among the player entries


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_native_fork_carries_donor_sps_assets(tmp_path):
    # A field's SPS effect bins (.sps) + texture (spt.tcb) load by the RUNNING scene name, so a fork (custom
    # scene name) must ship the donor's under its OWN FBG folder -- else RunSPSCode finds no bin and the effect
    # (fire/smoke/magic) never draws (the forked Ice Cavern lost Vivi's melt-fire until we carried these).
    from ff9mapkit import build, extract
    # Ice Cavern "ic_jmp" (field 303): its melt cutscene loads the fire SPS 2266-2269.
    meta, toml = extract.write_native_project("fbg_n05_iccv_map088_ic_jmp_0", tmp_path / "m", name="ICJ", verbatim=True)
    fire = {"2266.sps.bytes", "2267.sps.bytes", "2268.sps.bytes", "2269.sps.bytes"}
    assert meta["sps"] > 0
    staged = {p.name for p in (tmp_path / "m" / "sps").iterdir()}
    assert "spt.tcb.bytes" in staged and fire <= staged        # the importer stages the donor's SPS sidecar
    out = tmp_path / "mod"
    build.build_mod([build.FieldProject.load(toml)], out)       # ...and the build copies it into the FBG folder
    fbg = next(p for p in out.rglob("FieldMaps/*") if p.is_dir() and "ICJ" in p.name)
    shipped = {p.name for p in fbg.iterdir()}
    assert "spt.tcb.bytes" in shipped and fire <= shipped


# --- per-language donors: the event bytecode is NOT language-identical ------------------------------------------
# Only 238 of 818 stock fields match across the 7 languages once the name block is masked (dialogue-window
# operands, text pacing and voice ids differ; 94 fields differ in LENGTH -- studies/eb-roundtrip/FINDINGS.md), so a
# verbatim fork ships each language its OWN donor, captured beside `bin` as <bin stem>.<lang><ext>.
_LANGS = ("us", "uk", "fr", "gr", "it", "es", "jp")

_LANGV = """
[field]
id = 30990
name = "LANGV"
area = 11
text_block = 30990

[camera]
pitch = 45

[walkmesh]
quad = [[-1000, -100], [1000, -100], [1000, -1000], [-1000, -1000]]

[player]
spawn = [0, -300]

[verbatim_eb]
bin = "LANGV.verbatim_eb.bin"
"""


def _zone(s):
    return _gw.quad_zone([(0, 0), (s, 0), (s, s), (0, s)])


def _lang_donors():
    """``(us, fr, jp)`` donors shaped like the stock cases. fr = the us bytes with its own NAME block (field 50's
    fr: nothing differs inside the code). jp = its own blank, the 100 exit on a different zone (same instruction
    shape, other constants) plus a second exit to 300 -- different code AND length (field 52's jp)."""
    us = _gw.inject_gateway(data.blank_field_bytes("us"), 100, zone=_zone(10))
    fr = bytearray(us)
    fr[0x04:0x0A] = b"FRENCH"
    jp = _gw.inject_gateway(_gw.inject_gateway(data.blank_field_bytes("jp"), 100, zone=_zone(20)),
                            300, zone=_zone(30))
    return us, bytes(fr), jp


def _field_site(eb_bytes, dest):
    """``(entry, tag)`` of the function holding ``Field(dest)``."""
    s = EbScript.from_bytes(eb_bytes)
    return next((e.index, f.tag) for e in s.entries if not e.empty for f in e.funcs
                for i in s.instrs(f) if i.op == 0x2B and i.imm(0) == dest)


def _langv(tmp_path, donors, *, verbatim_extra="", extra=""):
    from ff9mapkit import build
    for lang, eb in donors.items():
        (tmp_path / _vb.lang_bin_rel("LANGV.verbatim_eb.bin", lang)).write_bytes(eb)
    p = tmp_path / "LANGV.field.toml"
    p.write_text(_LANGV + verbatim_extra + extra, encoding="utf-8")
    return build.FieldProject.load(p)


def _ship(tmp_path, project, langs=_LANGS):
    """Build ``project`` -> ``({lang: shipped .eb}, build warnings)``."""
    from ff9mapkit import build
    from ff9mapkit.config import ModLayout
    out = tmp_path / "mod"
    res = build.build_mod([project], out, mod_name="FF9CustomMap", langs=langs)
    lay = ModLayout(out)
    return {L: lay.eb_path(L, "EVT_LANGV.eb.bytes").read_bytes() for L in langs}, res["warnings"]


def _lang_warnings(warns):
    return [w for w in warns if "donor .eb beside" in w or "per-language donor failed" in w]


def test_lang_bin_rel_puts_the_language_before_the_extension():
    assert _vb.lang_bin_rel("X.verbatim_eb.bin", "us") == "X.verbatim_eb.bin"      # us IS `bin`
    assert _vb.lang_bin_rel("X.verbatim_eb.bin", "jp") == "X.verbatim_eb.jp.bin"
    assert _vb.lang_bin_rel("sub/X.bin", "fr") == "sub/X.fr.bin"
    assert _vb.lang_bin_rel("sub.d\\X", "fr") == "sub.d\\X.fr"                       # a dotted DIR is not the ext
    assert _vb.lang_bin_rel("noext", "jp") == "noext.jp"


def test_verbatim_fork_ships_each_languages_own_donor(tmp_path):
    # REGRESSION: a verbatim fork used to ship the us .eb to all 7 languages, so a jp player ran the English
    # logic (window geometry, pacing, voice ids). Each language now composes onto its OWN donor: the retarget
    # and the [startup] preset land on jp's own (longer, different) layout, and fr keeps its own bytes.
    from ff9mapkit import build
    us, fr, jp = _lang_donors()
    project = _langv(tmp_path, {"us": us, "fr": fr, "jp": jp}, verbatim_extra="retarget = { 100 = 4100 }\n",
                     extra="\n[startup]\nscenario = 2600\n")
    assert _vb.verbatim_eb(project, "jp") == _vb.remap_fields(jp, {100: 4100})     # reads jp's own donor
    shipped, warns = _ship(tmp_path, project)
    for L, donor in (("us", us), ("fr", fr), ("jp", jp)):
        assert shipped[L] == build.compose_verbatim_eb(project, lang=L)[0]
        assert len(shipped[L]) > len(donor)                    # the [startup] preset reached every language
    # jp: its OWN code -- the retarget applied to its layout, its own extra exit kept, its own length
    assert sorted(_fields(shipped["jp"])) == [300, 4100]
    assert sorted(_fields(shipped["us"])) == [4100]
    assert len(shipped["jp"]) != len(shipped["us"])
    # fr: its own donor, which differs from us only in the name block -- the code is the us code
    assert shipped["fr"] != shipped["us"] and shipped["fr"][0x80:] == shipped["us"][0x80:]
    # uk/gr/it/es carry no donor of their own -> the us composition, and the build SAYS so, once
    for L in ("uk", "gr", "it", "es"):
        assert shipped[L] == shipped["us"]
    lw = _lang_warnings(warns)
    assert len(lw) == 1 and "no uk, gr, it, es donor .eb beside LANGV.verbatim_eb.bin" in lw[0]


def test_legacy_verbatim_fork_ships_us_everywhere_and_says_so(tmp_path):
    # A fork imported before the per-language capture carries only `bin`: every language ships the us
    # composition (unchanged behaviour) and the build names them -- unless the build ships us alone.
    us, _fr, _jp = _lang_donors()
    project = _langv(tmp_path, {"us": us})
    shipped, warns = _ship(tmp_path, project)
    assert all(shipped[L] == shipped["us"] for L in _LANGS)
    lw = _lang_warnings(warns)
    assert len(lw) == 1 and "no uk, fr, gr, it, es, jp donor .eb" in lw[0]
    only_us, warns_us = _ship(tmp_path, project, langs=("us",))
    assert only_us["us"] == shipped["us"] and _lang_warnings(warns_us) == []


def _alex100():
    """A real, lint-clean field .eb (field 100; Field(101) at entry 15 tag 2) -- the regenerated test fixture."""
    from pathlib import Path
    return (Path(__file__).parent / "fixtures" / "alex100-us.eb.bytes").read_bytes()


_EDIT_101 = '\n[[logic_edit]]\nkind = "field"\nentry = 15\ntag = 2\nop = 43\nold = 101\nnew = 6300\n'


def test_logic_edit_lands_on_each_languages_own_donor(tmp_path):
    # An edit authored against us composes onto jp's own donor when the function it addresses has the same
    # shape there: jp gets the edit AND keeps its own logic (here an extra exit to 300 the us donor lacks).
    us = _alex100()
    assert _field_site(us, 101) == (15, 2)
    jp = bytearray(_gw.inject_gateway(us, 300, zone=_zone(10)))
    jp[0x04:0x0A] = b"JAPAN."
    shipped, warns = _ship(tmp_path, _langv(tmp_path, {"us": us, "jp": bytes(jp)}, extra=_EDIT_101))
    assert 6300 in _fields(shipped["us"]) and 101 not in _fields(shipped["us"])
    assert 6300 in _fields(shipped["jp"]) and 101 not in _fields(shipped["jp"])
    assert 300 in _fields(shipped["jp"]) and 300 not in _fields(shipped["us"])   # jp's own logic survives
    assert shipped["jp"][0x04:0x0A] == b"JAPAN."
    assert not any("per-language donor failed" in w for w in warns)


def test_logic_edit_that_would_land_elsewhere_falls_back_to_us(tmp_path):
    # The guard: an edit is located by op + old value inside its function, so where that function DIFFERS in a
    # language the same-valued instruction may be a different one. Such a language ships the us composition
    # (the old behaviour) and the build names the language + function -- never a silent mis-patch. Covers both
    # the refused edit (jp: `old` is gone) and the one that applies but lands elsewhere (it: one more
    # instruction ahead of it, so the matched Field() is a different ordinal).
    from ff9mapkit.eb import edit as _edit
    from ff9mapkit.eb import opcodes
    us = _alex100()
    jp = _vb.remap_fields(us, {101: 102})
    it = _edit.insert_in_function(us, 15, 2, 0, opcodes.wait(1))
    shipped, warns = _ship(tmp_path, _langv(tmp_path, {"us": us, "jp": jp, "it": it}, extra=_EDIT_101))
    assert 6300 in _fields(shipped["us"])
    assert shipped["jp"] == shipped["us"] and shipped["it"] == shipped["us"]
    failed = [w for w in warns if "per-language donor failed" in w]
    assert len(failed) == 1
    assert "jp (BuildError: [[logic_edit]]" in failed[0]
    assert "it (the [[logic_edit]]/[[logic_add]] in entry 15 tag 2 would not land" in failed[0]


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_import_verbatim_captures_and_ships_every_languages_own_eb(tmp_path):
    # The measured cases (Prima Vista). Stock field 52's jp .eb is 5112 bytes vs us 5124 (161 differing
    # instructions); field 50's jp differs in expression constants and its fr only outside the code. Import
    # captures every language's own donor and the build ships each one -- jp its own bytes, fr its own donor.
    from ff9mapkit import build, extract
    from ff9mapkit.config import ModLayout
    for fid in ("52", "50"):
        d = tmp_path / fid
        name = f"PV{fid}"
        meta, toml = extract.write_native_project(fid, d, name=name, field_id=30990, verbatim=True)
        assert meta["imported_content"]["eb_langs_missing"] == []
        donors = {L: extract.extract_event_script(fid, lang=L) for L in _LANGS}
        assert extract.extract_event_script_all_langs(fid) == donors            # the batched read == per-lang
        project = build.FieldProject.load(toml)
        for L in _LANGS:
            assert _vb.has_lang_donor(project, L) and _vb.verbatim_eb(project, L) == donors[L]
        out = d / "mod"
        res = build.build_mod([project], out, mod_name="FF9CustomMap")
        assert _lang_warnings(res["warnings"]) == []
        shipped = {L: ModLayout(out).eb_path(L, f"EVT_{name}.eb.bytes").read_bytes() for L in _LANGS}
        for L in _LANGS:
            assert shipped[L] == donors[L], f"field {fid} {L} ships its own donor"
        assert shipped["jp"] != shipped["us"]
        if fid == "52":
            assert len(shipped["jp"]) != len(shipped["us"])     # 5112 vs 5124: jp's own layout, not us's
        else:
            assert shipped["fr"] != shipped["us"]               # field 50: fr is its own donor, not the us one


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_import_chain_retarget_applies_to_jp_own_layout(tmp_path):
    # A retarget authored once (import-chain fills it) lands on jp's own donor even where jp is a different
    # LENGTH (field 52): remap_fields self-locates per file, so jp keeps its own layout with the new dest.
    from ff9mapkit import build, extract
    from ff9mapkit.config import ModLayout
    meta, toml = extract.write_native_project("52", tmp_path, name="PV52", field_id=30990, verbatim=True)
    exits = meta["imported_content"]["field_exits"]
    assert exits
    project = build.FieldProject.load(toml)
    project.raw["verbatim_eb"]["retarget"] = {exits[0]: 4100}
    out = tmp_path / "mod"
    build.build_mod([project], out, mod_name="FF9CustomMap")
    jp_donor = extract.extract_event_script("52", lang="jp")
    shipped = ModLayout(out).eb_path("jp", "EVT_PV52.eb.bytes").read_bytes()
    assert shipped == _vb.remap_fields(jp_donor, {exits[0]: 4100})
    assert len(shipped) == len(jp_donor) != len(extract.extract_event_script("52", lang="us"))
    assert 4100 in _fields(shipped) and exits[0] not in _fields(shipped)


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_player_swap_patches_every_captured_language(tmp_path):
    # --swap-player used to patch only the us `bin`; with per-language donors that would ship Steiner in us and
    # Zidane in jp. Every captured language is swapped on its OWN bytes.
    from ff9mapkit import extract, playerswap
    _meta, toml = extract.write_native_project("fbg_n06_vgdl_map101_dl_inn_0", tmp_path, name="DV",
                                               verbatim=True)
    paths = {L: tmp_path / _vb.lang_bin_rel("DV.verbatim_eb.bin", L) for L in _LANGS}
    before = {L: p.read_bytes() for L, p in paths.items()}
    extract.apply_player_swap(toml, "steiner")
    for L, p in paths.items():
        want = playerswap.swap_player(before[L], "steiner",
                                      entry=playerswap.swap_targets(EbScript.from_bytes(before[L])))
        assert p.read_bytes() == want != before[L], f"{L} swapped on its own bytes"
