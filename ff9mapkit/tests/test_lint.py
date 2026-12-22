"""The unified offline lint pass (`ff9mapkit lint` / build.lint_all).

`lint_all` folds every offline validator into one structured report -- schema (validate), story/flag
logic (lint_logic), reserved flag-band use (lint_flag_bands), walkmesh geometry + content placement
(verify_walkmesh), and camera pitch. These tests pin the new flag-band check and prove the geometry /
placement / camera sections now surface through `lint` (they used to be reachable only via `walkmesh
verify` or a full build), without false-positives on unmapped free bits (e.g. 8000-8191).
"""

from __future__ import annotations

import pytest

from ff9mapkit.build import FieldProject, LintReport, lint_all, lint_flag_bands, shared_text_block_hint_for


def test_shared_text_block_hint_flags_dialogue_edit_on_a_real_block():
    """The text pre-flight: a dialogue rewrite on a REAL location's block is merged OVER that location's own
    dialogue (the base game is in the engine's cumulative merge) and is additionally shadow-prone."""
    txt = [{"kind": "text", "entry": 0, "tag": 1, "txid": 34, "old": "Sure is dark...", "text": "Sure is spooky..."}]
    assert shared_text_block_hint_for(txt, 1073)                     # 1073 = Black Mage Village -> hint
    assert "REAL FF9 block" in shared_text_block_hint_for(txt, 1073)
    assert "3050-3059" in shared_text_block_hint_for(txt, 1073)      # names the location it would overwrite
    assert shared_text_block_hint_for(txt, 8)                        # 8 = Ice Cavern (the old "safe" pick)
    assert shared_text_block_hint_for(txt, 7001) is None             # a custom block -> owned by nobody -> clear
    # None means "no block resolved yet"; the derived default is the field's own id, which is never a real
    # block for a custom field, so there is nothing to warn about (the caller resolves it before asking).
    assert shared_text_block_hint_for(txt, None) is None
    assert shared_text_block_hint_for([{"kind": "field", "to": 5}], 1073) is None   # non-text edit -> clear
    assert shared_text_block_hint_for([], 1073) is None              # no edits -> clear
    assert shared_text_block_hint_for(None, 1073) is None            # robust to None

# A minimal, fully-offline custom scene (quad walkmesh + pitch camera -> resolves with no art/install).
# Spawn centred, NPC well inside the floor -> no placement noise. Flag 200 is unmapped free space.
CLEAN = """
[field]
id = 4003
name = "LINTROOM"
area = 11

[camera]
pitch = 45

[walkmesh]
quad = [[-1200, -100], [1200, -100], [1200, -1400], [-1200, -1400]]

[player]
spawn = [0, -700]

[[event]]
zone = [[300, -600], [700, -600], [700, -1000], [300, -1000]]
set_flag = [{set_flag}, 1]
message = "*click*"

[[npc]]
name = "Guard"
preset = "vivi"
pos = [-400, -700]
dialogue = "Hi."
requires_flag = {requires_flag}
"""


def _load(tmp_path, *, set_flag=200, requires_flag=200, body=None):
    p = tmp_path / "lint.field.toml"
    p.write_text(body if body is not None else
                 CLEAN.format(set_flag=set_flag, requires_flag=requires_flag), encoding="utf-8")
    return FieldProject.load(p)


# ---------------------------------------------------------------- lint_flag_bands (the new check)

def test_flag_bands_clean_on_unmapped_free_space(tmp_path):
    """Unmapped bits (8000-8191, and the 200 used by the docs example) are free space -- NOT reserved --
    so an explicit write/read there draws no flag warning. (8000+ was the pre-b18 event auto band; the
    auto bands now live in the safe band, but these bits themselves are still stock-clear.)"""
    assert lint_flag_bands(_load(tmp_path, set_flag=8001, requires_flag=8000)) == []
    assert lint_flag_bands(_load(tmp_path, set_flag=200, requires_flag=200)) == []


def test_flag_bands_warns_mognet_mailbox_write(tmp_path):
    """A raw write into the stock Mognet MAILBOX (Byte[1024-1045] = bits 8192-8367 -- live letter slots,
    whole-byte-written by ordinary play; where the pre-b18 on_entry/ate auto band landed) is flagged."""
    w = lint_flag_bands(_load(tmp_path, set_flag=8300, requires_flag=200))
    assert len(w) == 1
    assert "mognet_mailbox" in w[0] and "8300" in w[0]


def test_flag_bands_warns_chest_write(tmp_path):
    """A raw write into the Mognet lock band (8376-8511) -- the exact collision the
    [[flag]] validator guards, here reached via a literal set_flag -- is flagged and named."""
    w = lint_flag_bands(_load(tmp_path, set_flag=8400, requires_flag=200))
    assert len(w) == 1
    assert "mognet_give_locks" in w[0] and "8400" in w[0]


def test_flag_bands_advises_chest_read(tmp_path):
    """Gating on a chest bit (no static per-chest identity) is an advisory, not a hard write warning."""
    w = lint_flag_bands(_load(tmp_path, set_flag=200, requires_flag=8400))
    assert len(w) == 1
    assert "8400" in w[0] and "advisory" in w[0]


def test_flag_bands_warns_handshake_and_scratch(tmp_path):
    """The byte-23 menu handshake (bit 184) and the choice-mask scratch (16320) are reserved too."""
    assert lint_flag_bands(_load(tmp_path, set_flag=184, requires_flag=200))      # field_menu_guard
    assert lint_flag_bands(_load(tmp_path, set_flag=16320, requires_flag=200))     # choice_scratch


# ---------------------------------------------------------------- lint_logic: model-bucket encounter scene
def test_lint_warns_on_model_bucket_encounter_scene(tmp_path):
    from ff9mapkit.build import lint_logic
    body = '[field]\nid = 4003\nname = "T"\narea = 11\n\n[encounter]\nscene = {scene}\n'
    assert any("MODEL-BUCKET" in w for w in lint_logic(_load(tmp_path, body=body.format(scene=472))))   # BSC_B3_*
    assert not any("MODEL-BUCKET" in w for w in lint_logic(_load(tmp_path, body=body.format(scene=67))))  # real EF


# ---------------------------------------------------------------- lint_logic: story-branch doors (#2)

def test_lint_warns_on_two_gateways_at_one_spot_gated_or_not(tmp_path):
    # #2 (FORK_FIDELITY.md): a story-branch door written out as 2+ gateways at one zone. The engine asks only the
    # first region that holds the player, open or shut, so the others are dead whatever they are gated with (this
    # warning used to ADVISE gating each). One gateway with `later` is the form that works.
    from ff9mapkit.build import lint_logic
    Z = "[[300, -600], [700, -600], [700, -1000], [300, -1000], [300, -1000]]"
    base = ('[field]\nid = 4003\nname = "LR"\narea = 11\ntext_block = 1073\n\n'
            '[camera]\npitch = 45\n\n'
            '[walkmesh]\nquad = [[-1200, -100], [1200, -100], [1200, -1400], [-1200, -1400]]\n\n'
            '[player]\nspawn = [0, -700]\n\n')

    def _warns(body):
        return [x for x in lint_logic(_load(tmp_path, body=body)) if "share one zone" in x]

    # two exits sharing one zone, both ungated -> warns and names both destinations
    w = _warns(base + f'[[gateway]]\nto = 4100\nzone = {Z}\n\n[[gateway]]\nto = 4200\nzone = {Z}\n')
    assert len(w) == 1 and "4100" in w[0] and "4200" in w[0]
    # opposite gates do not save it: the shut door still answers for the spot
    w = _warns(base + f'[[gateway]]\nto = 4100\nzone = {Z}\nrequires_flag = 8720\n\n'
                      f'[[gateway]]\nto = 4200\nzone = {Z}\nrequires_flag_clear = 8720\n')
    assert len(w) == 1 and "later = [" in w[0]
    # the form it names -> no warning
    assert _warns(base + f'[[gateway]]\nto = 4200\nzone = {Z}\nlater = [{{ requires_flag = 8720, to = 4100 }}]\n') == []
    # a single door at the zone -> nothing to disambiguate
    assert _warns(base + f'[[gateway]]\nto = 4100\nzone = {Z}\n') == []


# ------------------------------------------------- lint_logic: synth content dropped on a verbatim fork

def test_lint_warns_synth_content_dropped_on_verbatim_fork(tmp_path):
    # a verbatim fork ([verbatim_eb]) runs the donor's real .eb -> build_script (which injects [cutscene]/
    # [[choice]]/...) is bypassed, so that authored synth content is silently dropped. Warn before the user
    # wonders why their added cutscene never takes effect. (NOTE: [[npc]]/[[gateway]] seat below the party band
    # and [music] REPLACES the donor BGM in place -- none of those are dropped -- so this asserts a STILL-ignored
    # block.)
    from ff9mapkit.build import lint_logic
    body = ('[field]\nid = 4003\nname = "VTEST"\narea = 11\n\n'
            '[verbatim_eb]\nbin = "donor.bin"\n\n'
            '[encounter]\nscene = 67\n\n'
            '[cutscene]\nsteps = []\n')
    w = lint_logic(_load(tmp_path, body=body))
    assert any("verbatim fork" in s and "[cutscene]" in s for s in w), w           # synth content dropped
    assert any("does NOT add random battles" in s for s in w), w                  # encounter: BGM only here


def test_lint_warns_every_build_script_only_block_dropped_on_verbatim_fork(tmp_path):
    """REGRESSION (scout F10): the ignore set named ONE block ([[marker]]) while six more content injectors
    live only inside build_script -- ladder / jump / platform / savepoint / ate / object -- so authoring any
    of them on a verbatim fork built clean and did nothing in game. An AST census of every raw.get() read
    in build.py is the source of the list; the blocks validate() REFUSES on a verbatim fork ([[qte]],
    [[numeric_input]], [siege], [behavior]) and the ones wired on both paths are deliberately absent."""
    from ff9mapkit.build import lint_logic
    body = ('[field]\nid = 4003\nname = "VTEST"\narea = 11\n\n'
            '[verbatim_eb]\nbin = "donor.bin"\n\n'
            '[[ladder]]\nzone = [[0,0],[1,0],[1,1]]\nto = [0, 0]\n\n'
            '[[jump]]\nzone = [[0,0],[1,0],[1,1]]\nto = [0, 0]\n\n'
            '[[platform]]\nzone = [[0,0],[1,0],[1,1]]\n\n'
            '[[savepoint]]\nzone = [[0,0],[1,0],[1,1]]\n\n'
            '[[ate]]\nzone = [[0,0],[1,0],[1,1]]\n\n'
            '[[object]]\nname = "x"\n')
    w = lint_logic(_load(tmp_path, body=body))
    dropped = [s for s in w if "verbatim fork" in s and "ignored -- the field runs the donor" in s]
    assert len(dropped) == 1, w
    for lbl in ("[[ladder]]", "[[jump]]", "[[platform]]", "[[savepoint]]", "[[ate]]", "[[object]]"):
        assert lbl in dropped[0], (lbl, dropped[0])


def test_lint_report_tagged_is_the_one_print_seam():
    """REGRESSION (scout F11): `ff9mapkit lint` and the deploy pre-flight each carried their own tuple of
    (label, slot) pairs, and the deploy one had dropped `unknown` (the typo'd-key check) -- five of six
    slots printed. One property owns the order and the labels; both loops iterate it and `warnings` is
    derived from it, so a slot added to the dataclass is printed everywhere or nowhere."""
    import dataclasses
    import inspect
    from ff9mapkit import cli, deploy
    from ff9mapkit.build import LintReport
    rep = LintReport(errors=["e"], logic=["l"], flags=["f"], placement=["p"], camera=["c"], unknown=["u"])
    advisory = {f.name for f in dataclasses.fields(LintReport) if f.default_factory is list} - {"errors"}
    assert [tag for tag, _ in rep.tagged] == ["schema", "logic", "flags", "placement", "camera"]
    assert {id(items) for _, items in rep.tagged} == {id(getattr(rep, s)) for s in advisory}   # every slot, once
    assert rep.warnings == ["u", "l", "f", "p", "c"]
    for fn in (cli._cmd_lint, deploy.deploy_field):
        src = inspect.getsource(fn)
        assert "rep.tagged" in src and '("logic", rep.logic)' not in src, fn.__name__


def test_lint_does_not_warn_supported_blocks_dropped_on_verbatim_fork(tmp_path):
    # [[npc]]/[[gateway]] (seated below the party band) and [music] (REPLACES the donor BGM in place) are NOW
    # supported on a verbatim fork, so none may be reported as dropped -- the regression guard for removing
    # them from _VERBATIM_IGNORED_BLOCKS.
    from ff9mapkit.build import lint_logic
    body = ('[field]\nid = 4003\nname = "VTEST"\narea = 11\n\n'
            '[verbatim_eb]\nbin = "donor.bin"\n\n'
            '[music]\nsong = 9\n\n'
            '[[npc]]\nname = "Guy"\npos = [0, 0]\n\n'
            '[[gateway]]\nto = 4100\nzone = [[0,0],[1,0],[1,1],[0,1]]\n')
    w = lint_logic(_load(tmp_path, body=body))
    assert not any(("[[npc]]" in s or "[[gateway]]" in s) and "ignored" in s for s in w), w
    assert not any("[music]" in s and "ignored" in s for s in w), w               # [music] no longer dropped


def test_lint_no_verbatim_warning_on_a_synthesized_field(tmp_path):
    # the SAME blocks on a synthesized field (no [verbatim_eb]) ARE injected -> no verbatim warning
    from ff9mapkit.build import lint_logic
    body = ('[field]\nid = 4003\nname = "STEST"\narea = 11\n\n'
            '[encounter]\nscene = 67\n\n'
            '[[npc]]\nname = "Guy"\n')
    assert not any("verbatim fork" in s for s in lint_logic(_load(tmp_path, body=body)))


# ---------------------------------------------------------------- validate: the [[ladder]] discriminant

def test_validate_refuses_an_unknown_ladder_key_with_a_hint(tmp_path):
    """REGRESSION (scout F13): a [[ladder]] selects its MECHANISM by which keys are present (navigable /
    top+bottom / zone+climb / zone+to), and the harvested key vocabulary does not enforce [[ladder]] (no
    bundled example's ladder completes the offline pipeline), so `navigible = true` silently fell through
    to another mechanism or a confusing form error. An unknown key is now a refusal naming the near miss."""
    from ff9mapkit.build import validate
    body = (CLEAN.format(set_flag=200, requires_flag=200)
            + '\n[[ladder]]\nnavigible = true\nrungs = [[0, 0, 0], [0, 0, 100]]\ntop_action = "floor"\n')
    probs = [p for p in validate(_load(tmp_path, body=body)) if "[[ladder]]" in p]
    assert probs and "unknown key 'navigible'" in probs[0] and "'navigable'" in probs[0], probs


def test_validate_accepts_every_documented_ladder_form(tmp_path):
    from ff9mapkit.build import validate
    (tmp_path / "climb.bin").write_bytes(b"\x07")
    forms = ('[[ladder]]\ntop = [-50, 450]\nbottom = [64, -348]\n',
             '[[ladder]]\nzone = [[0,0],[100,0],[100,100]]\nclimb = "climb.bin"\n',
             '[[ladder]]\nzone = [[0,0],[100,0],[100,100]]\nto = [50, 50, -100]\n',
             '[[ladder]]\nnavigable = true\nbottom = [0, 0, 0]\ntop = [0, 0, 200]\ntop_action = "floor"\n')
    for form in forms:
        body = CLEAN.format(set_flag=200, requires_flag=200) + "\n" + form
        probs = [p for p in validate(_load(tmp_path, body=body)) if "unknown key" in p]
        assert probs == [], (form, probs)


# ---------------------------------------------------------------- lint_all (the unified pass)

def test_lint_all_reports_a_behavior_that_validates_but_cannot_compile(tmp_path):
    """REGRESSION (scout F13): validate() runs the behavior VALIDATOR, but the compiler's own refusals (166
    BehaviorError sites -- a blackboard band exhausted, an unroutable auto route, ...) live past it, and the
    first thing that ran the compiler was the build. lint_all now dry-compiles (placeholder slots, zero
    txids, after the walkmesh resolve) and reports a refusal as an ERROR, since the build would raise."""
    names = ", ".join(f'"p{i}"' for i in range(97))                  # the flag band holds 96
    body = (CLEAN.format(set_flag=200, requires_flag=200)
            + '\n[[npc]]\nname = "pest"\npos = [0, -700]\n\n'
            + f'[behavior]\npublic_flags = [{names}]\n\n'
            + '[[behavior.unit]]\nnpc = "pest"\n\n[[behavior.unit.branch]]\ndo = { hold_post = true }\n')
    rep = lint_all(_load(tmp_path, body=body))
    assert any("[behavior] does not compile" in e and "flag band exhausted" in e for e in rep.errors), rep.errors
    ok = lint_all(_load(tmp_path, body=body.replace(f"[{names}]", '["p0"]')))
    assert not any("[behavior]" in e for e in ok.errors), ok.errors


def test_lint_all_clean_field_is_ok(tmp_path):
    rep = lint_all(_load(tmp_path))
    assert isinstance(rep, LintReport)
    assert rep.errors == [] and rep.flags == []
    assert rep.source == "custom scene"
    assert rep.ok


def test_lint_all_surfaces_geometry_placement(tmp_path):
    """An off-walkmesh NPC must now show up through `lint` (it used to need `walkmesh verify`)."""
    rep = lint_all(_load(tmp_path, body=CLEAN.format(set_flag=200, requires_flag=200)
                         .replace("pos = [-400, -700]", "pos = [9000, 9000]")))
    assert any("off the walkmesh" in w for w in rep.placement)
    assert not rep.ok


def test_lint_all_surfaces_flag_band(tmp_path):
    rep = lint_all(_load(tmp_path, set_flag=8400, requires_flag=200))
    assert any("mognet_give_locks" in w for w in rep.flags)
    assert not rep.ok


def test_lint_all_surfaces_camera_pitch(tmp_path):
    """A pitch outside the supported (0, 50) range surfaces in the camera section (cam.pitch_warning)."""
    body = CLEAN.format(set_flag=200, requires_flag=200).replace("pitch = 45", "pitch = 72")
    rep = lint_all(_load(tmp_path, body=body))
    assert rep.camera and any("pitch" in w for w in rep.camera)


def test_lint_all_errors_dont_mask_logic(tmp_path):
    """A schema error (area < 10) is reported, and the pass still completes (no crash)."""
    body = CLEAN.format(set_flag=200, requires_flag=200).replace("area = 11", "area = 3")
    rep = lint_all(_load(tmp_path, body=body))
    assert any("area" in e for e in rep.errors)
    assert not rep.ok


# ---------------------------------------------------------------- review-driven hardening

def test_flag_bands_tolerates_bare_int_set_flag(tmp_path):
    """A malformed `set_flag = N` (a bare int, not the documented [idx, val] list) must NOT crash the
    lint -- the index is still extracted and band-checked."""
    body = CLEAN.format(set_flag=200, requires_flag=200).replace("set_flag = [200, 1]", "set_flag = 8400")
    w = lint_flag_bands(_load(tmp_path, body=body))
    assert len(w) == 1 and "mognet_give_locks" in w[0]
    # an empty list is tolerated too (no index, no crash)
    body2 = CLEAN.format(set_flag=200, requires_flag=200).replace("set_flag = [200, 1]", "set_flag = []")
    assert lint_flag_bands(_load(tmp_path, body=body2)) == []


PROP = """
[field]
id = 4003
name = "PROPROOM"
area = 11
text_block = 1073

[camera]
pitch = 45

[walkmesh]
quad = [[-1000, -100], [1000, -100], [1000, -1000], [-1000, -1000]]

[player]
spawn = [0, -500]

[[prop]]
prop = "chest"
pos = [-300, -500]
requires_flag = 8400
"""


def test_flag_bands_scans_prop_gates(tmp_path):
    """Props gate exactly like NPCs (requires_flag) -- a chest-band prop gate is flagged (was a gap)."""
    p = tmp_path / "prop.field.toml"
    p.write_text(PROP, encoding="utf-8")
    w = lint_flag_bands(FieldProject.load(p))
    assert any("8400" in m and "advisory" in m for m in w)


# ---------------------------------------------------------------- lint_flag_bands: [[qte]] (was a gap)

def _qte_proj(**qte):
    """A raw-only project (lint_flag_bands touches nothing but .raw) carrying one [[qte]] block."""
    p = FieldProject.__new__(FieldProject)
    p.raw = {"field": {"id": 4003, "name": "Q", "area": 11},
             "qte": [{"name": "duel", **qte}]}
    return p


def test_flag_bands_walks_qte_finale_flag():
    """A [[qte]] finale `flag` in a reserved region is flagged like any other literal write (the
    bench's original 8300 sat on a live Mognet letter-slot byte)."""
    w = lint_flag_bands(_qte_proj(result=2000, flag=8300))
    assert len(w) == 1
    assert "[[qte]]" in w[0] and "mognet_mailbox" in w[0] and "8300" in w[0]


def test_flag_bands_walks_qte_result_word():
    """The result Int16 spans TWO bytes; the straddle case -- byte 1046 free, byte 1047 in the
    Mognet lock band -- must still be caught."""
    w = lint_flag_bands(_qte_proj(result=1046))
    assert len(w) == 1
    assert "[[qte]]" in w[0] and "mognet_give_locks" in w[0]


def test_flag_bands_walks_qte_result_into_nameplate_words():
    """THE MASTER-RED REGRESSION (172c8b98): bytes 2006-2017 became the LIVE nameplate explored
    words (overworld visited state, written by the deployed dispatchers), so a result word there
    is a genuine save clobber -- the walk must name the region. Result 2006 was this suite's own
    pinned example until the band landed."""
    w = lint_flag_bands(_qte_proj(result=2006))
    assert len(w) == 1
    assert "[[qte]]" in w[0] and "nameplate_explored_words" in w[0]


def test_flag_bands_qte_clean_and_malformed(tmp_path):
    """A safe-band flag + clear result draws no warning; a malformed block never crashes the lint."""
    assert lint_flag_bands(_qte_proj(result=2000, flag=8712)) == []
    assert lint_flag_bands(_qte_proj(result=None)) == []
    p = FieldProject.__new__(FieldProject)
    p.raw = {"field": {"id": 4003}, "qte": ["not-a-dict"]}
    assert lint_flag_bands(p) == []


def test_lint_all_missing_borrow_does_not_crash(tmp_path):
    """A field that borrows a camera .bgx absent on disk (a fork whose game-derived input isn't copied in
    yet) must yield a clean reported error, NOT a traceback -- the pitch loop used to re-raise the
    FileNotFoundError. Calling lint_all without an exception IS the assertion."""
    body = """
[field]
id = 4003
name = "BORROWROOM"
area = 21

[camera]
borrow = "nope.bgx"

[walkmesh]
quad = [[-500, -500], [500, -500], [500, 500], [-500, 500]]
"""
    rep = lint_all(_load(tmp_path, body=body))          # must not raise
    assert rep.errors and not rep.ok


def _placement_warnings(tmp_path, npc_xz):
    from ff9mapkit.build import verify_walkmesh
    body = CLEAN.format(set_flag=200, requires_flag=200).replace(
        "pos = [-400, -700]", f"pos = [{npc_xz[0]}, {npc_xz[1]}]")
    rep = verify_walkmesh(_load(tmp_path, body=body))
    return [w for w in rep["warnings"] if "off the walkmesh" in w]


def test_npc_just_off_back_edge_is_not_flagged(tmp_path):
    """A back-wall NPC just past the floor edge (within talk reach) is a NORMAL placement -- no warning.
    The walkmesh quad spans z in [-1400, -100]; an NPC at z=-50 sits ~50u beyond the edge, reachable."""
    assert _placement_warnings(tmp_path, (0, -50)) == []


def test_npc_grossly_off_is_flagged(tmp_path):
    """An NPC far outside the floor footprint is still flagged as a misplacement."""
    w = _placement_warnings(tmp_path, (9000, 9000))
    assert len(w) == 1 and "far off the walkmesh" in w[0]


# An L-shaped floor: a wide front strip (z -1400..-900) and a left wing (x -1200..-200, z -900..-100).
# Its bounding box is the whole x -1200..1200, z -1400..-100, so the box's back-right corner is EMPTY.
_L_OBJ = """o floor_0
v -1200 0 -1400
v 1200 0 -1400
v 1200 0 -900
v -200 0 -900
v -200 0 -100
v -1200 0 -100
v -1200 0 -900
f 1 2 3
f 1 3 4
f 1 4 7
f 7 4 5
f 7 5 6
"""


def _l_room_warnings(tmp_path, npc_xz):
    from ff9mapkit.build import verify_walkmesh
    (tmp_path / "l_room.obj").write_text(_L_OBJ, encoding="utf-8")
    body = (CLEAN.format(set_flag=200, requires_flag=200)
            .replace('quad = [[-1200, -100], [1200, -100], [1200, -1400], [-1200, -1400]]', 'obj = "l_room.obj"')
            .replace("spawn = [0, -700]", "spawn = [0, -1150]")
            .replace("pos = [-400, -700]", f"pos = [{npc_xz[0]}, {npc_xz[1]}]"))
    rep = verify_walkmesh(_load(tmp_path, body=body))
    return [w for w in rep["warnings"] if "far off the walkmesh" in w]


def test_npc_in_the_empty_corner_of_an_l_shaped_floor_is_flagged(tmp_path):
    """The box test let this through: (900, -200) is inside the floor's bounding box but ~700u from the
    floor itself -- the NPC would stand in empty space. Tutorials 01/C1/C2 shipped exactly this (an NPC
    983u off glgv_map792's floor) with a clean lint. Lint now measures to the floor, not the box."""
    w = _l_room_warnings(tmp_path, (900, -200))
    assert len(w) == 1 and "Guard" in w[0]


def test_npc_just_past_an_l_shaped_floors_inner_edge_is_not_flagged(tmp_path):
    """...and the back-wall rule still holds against the real floor: 60u past the wing's right edge
    (inside talk reach) is a normal placement."""
    assert _l_room_warnings(tmp_path, (-140, -400)) == []


_TALK = '\n[[npc]]\nname = "V"\npos = [0, 0]\ndialogue = "Hello."\n'


def _mk_text_project(extra="", talk=True):
    """A dict-built project (no files) for the text-block lint. ``talk`` gives it one line of NPC dialogue,
    so its build WRITES ``field/<text_block>.mes`` -- the only way custom text reaches the engine's merge."""
    import tomllib
    p = FieldProject.__new__(FieldProject)
    p.raw = tomllib.loads('[field]\nid = 30250\nname = "X"\narea = 11\n' + extra + (_TALK if talk else ""))
    return p


def test_lint_text_block_flags_a_real_location_offline():
    """The OFFLINE half of the vanilla-squat guard: needs no game install (a bundled table lookup), so a
    real-block squat is catchable at `ff9mapkit lint`, not only at deploy time."""
    from ff9mapkit.build import lint_text_block
    mk = _mk_text_project

    assert lint_text_block(mk()) == []                       # derived block (= the field id) -> clean
    assert lint_text_block(mk("text_block = 7001\n")) == []   # a custom block nobody owns -> clean

    hit = lint_text_block(mk("text_block = 22\n"))            # 22 = Lindblum Castle
    assert hit and "REAL FF9 text block" in hit[0] and "600-620" in hit[0]
    assert lint_text_block(mk("text_block = 8\n"))            # 8 = Ice Cavern (the old "safe" pick)

    # a FORK on its OWN donor's block is exempt -- required, not merely allowed (voice-acting keys off it)
    assert lint_text_block(mk("text_block = 22\nsource_field = 600\n")) == []
    assert lint_text_block(mk("text_block = 8\nsource_field = 302\n")) == []
    # ...but a fork parked on some OTHER real block is NOT exempt: the exemption is donor-block-scoped,
    # so a fork left on the retired 1073 default still gets caught.
    assert lint_text_block(mk("text_block = 1073\nsource_field = 600\n"))


def test_lint_text_block_is_quiet_when_the_field_writes_no_mes():
    """The false positive: `import 1607 --editable` without --carry-text keeps text_block 358 (Madain Sari,
    fields 1600-1610) and records no donor key, so the donor exemption cannot see it -- yet its build writes
    NO .mes. It only READS block 358, and lint told it to move off the block anyway."""
    from ff9mapkit.build import lint_text_block
    mk = _mk_text_project

    assert lint_text_block(mk("text_block = 358\n", talk=False)) == []
    assert lint_text_block(mk("text_block = 22\n", talk=False)) == []     # any real block, same rule
    # the same field the moment it authors a line writes 358.mes -- the real corruption, still flagged
    hit = lint_text_block(mk("text_block = 358\n"))
    assert hit and "REAL FF9 text block" in hit[0] and "1600-1610" in hit[0]
    # a carried donor line is text too: [carry_text] ships it in the field's own .mes
    carrier = mk("text_block = 358\n", talk=False)
    carrier.carry_text_plan = lambda: ["a carried line"]
    assert lint_text_block(carrier)
    # a verbatim .eb ships the donor's whole body, so it writes on any block that is not its donor's own
    assert lint_text_block(mk('text_block = 358\n\n[verbatim_eb]\nbin = "x.eb.bytes"\n', talk=False))
    # never-crash: text that cannot be collected counts as written (the loud side), never a traceback
    broken = mk("text_block = 358\n", talk=False)
    broken.raw["npc"] = 5
    assert lint_text_block(broken)


def test_ships_field_mes_agrees_with_what_the_build_writes(tmp_path):
    """The lint predicate must say what `build_field` DOES, or the finding drifts from the build. Real builds:
    the bundled examples that build from the repo alone (writers and readers, custom and real blocks), vivi-hut
    on real block 1073 with and without its NPC, and a [carry_text] sidecar as a field's only text.
    (Byte-level: needs extracted templates.)"""
    import shutil
    from pathlib import Path
    from ff9mapkit.build import build_mod, ships_field_mes
    from ff9mapkit.config import LANGS
    from ff9mapkit.content import textcarry
    from ff9mapkit.deploystack import blocks_at

    ex = Path(__file__).resolve().parents[1] / "examples"
    hut = tmp_path / "vivi-hut"
    shutil.copytree(ex / "vivi-hut", hut)
    textcarry.write_sidecar(hut / "carry.json", [textcarry.CarriedEntry(
        donor_txid=3, new_txid=1000, texts={lang: "A carried line." for lang in LANGS})])

    def silent():
        p = FieldProject.load(hut / "hut_int.field.toml")
        p.raw.pop("npc")
        return p

    def carried():
        p = silent()
        p.raw["carry_text"] = {"bin": "carry.json"}
        return p

    cases = [(n, lambda t=t: FieldProject.load(ex / t)) for n, t in (
        ("capstone", "capstone/capstone.field.toml"), ("items", "items-equipment/items_equipment.field.toml"),
        ("scroll", "scroll-demo/scroll_demo.field.toml"), ("showcase", "SHOWCASE/showcase.field.toml"),
        ("hut", "vivi-hut/hut_int.field.toml"))] + [("hut-silent", silent), ("hut-carried", carried)]
    seen = set()
    for name, load in cases:
        proj = load()
        out = tmp_path / f"mod-{name}"
        build_mod([proj], out)
        wrote = any(proj.text_block in blocks_at(out, L) for L in LANGS)
        assert ships_field_mes(load()) == wrote, name
        seen.add(wrote)
    assert seen == {True, False}                     # both outcomes are exercised, not just one
