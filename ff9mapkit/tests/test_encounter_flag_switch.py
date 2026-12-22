"""The ``[encounter]`` story-flag switch: random battles that run only while a story flag is clear
(``requires_flag_clear``) or only once it is set (``requires_flag``).

Each way into the room's script is pinned twice: by its BYTES, written out by hand below (not by the helpers
under test), and by RUNNING those bytes against both flag states with :func:`_rate_after`, a stepper that
follows the jumps and reports the rate the path leaves the room at. The ways in:

* entering the room AND loading a save there -- both run Main_Init, which arms the code entry (its tag 0).
  A save load goes ``EventEngine.ReplaceLoadMap`` -> ``InitEvents``: fresh contexts, a cold start;
* a battle return -- the engine copies the pre-battle context back (rate included) and runs entry-0 tag 10;
* the player standing in the room when the flag changes (a ``[behavior]`` battle's ``after`` writes run after
  tag 10 has returned) -- the code entry's tag 1, re-applying the rate every frame.

A room WITHOUT the key builds what the pre-switch code built: the old injector is kept below as the oracle.
"""

from __future__ import annotations

import struct
import warnings

import pytest

from ff9mapkit import build, cli, provision
from ff9mapkit.content import encounter, reinit
from ff9mapkit.eb import EbScript, edit, opcodes
from ff9mapkit.eb.disasm import iter_code

FLAG = 8800
FREQ = 64

# ---- THE BYTES, by hand -------------------------------------------------------------------------------------
# 05 E4 60 22 7F   read Global.Bit[8800]: C4 = Global.Bit (the save-backed bool every kit gate reads),
#                  | 0x20 = a two-byte index, 0x2260 = 8800 -- the read field 1422 makes of Global.Bit[3243]
# 02 06 00         JMP_IFNOT +6 (to the else arm)
# 57 00 xx         SetRandomBattleFrequency(xx)
# 01 03 00         JMP +3 (over the else arm)
# 57 00 yy         SetRandomBattleFrequency(yy)
_READ = bytes.fromhex("05e460227f")


def _two_arm(when_set: int, when_clear: int) -> bytes:
    return (_READ + bytes.fromhex("020600") + bytes([0x57, 0x00, when_set]) + bytes.fromhex("010300")
            + bytes([0x57, 0x00, when_clear]))


OFF_ONCE_SET = _two_arm(0, FREQ)        # requires_flag_clear: battles while clear, none once set
ON_ONCE_SET = _two_arm(FREQ, 0)         # requires_flag: none while clear, battles once set
_SET_BATTLES = bytes.fromhex("3c0001") + bytes.fromhex("4300") * 4     # SetRandomBattles(1, 67, 67, 67, 67)
_WAIT_1 = bytes.fromhex("220001")                                      # Wait(1)
_EXPECT = {"requires_flag_clear": (OFF_ONCE_SET, {False: FREQ, True: 0}),
           "requires_flag": (ON_ONCE_SET, {False: 0, True: FREQ})}


# ---- the stepper ---------------------------------------------------------------------------------------------
def _rate_after(code: bytes, start: int, end: int, flag_set: bool):
    """Run ``code[start:end]`` with ``Global.Bit[FLAG] = flag_set`` and return the last
    ``SetRandomBattleFrequency`` value it executes (None: none ran). Follows JMP_IFNOT / JMP_IF / JMP the way
    the engine does (``EBin.beq`` / ``bra``: relative to the end of the instruction; JMP signed, the
    conditional ones unsigned). Stops at a return, at a backward jump (one pass of a loop), or at the first
    expression that is not the switch's own read -- past the part under test, where this stepper knows no
    more. Calibrated by :func:`test_the_stepper_reads_hand_written_bytes`."""
    pc, cond, rate = start, None, None
    for _ in range(1000):
        if not start <= pc < end:
            break
        ins = next(iter_code(code, pc, end))
        nxt = ins.end
        if ins.op == 0x57:
            rate = ins.args[0]
        elif ins.op == 0x05:
            if code[ins.off + 1:ins.end] != bytes([0xE4]) + struct.pack("<H", FLAG) + b"\x7f":
                break
            cond = flag_set
        elif ins.op in (0x02, 0x03):
            assert cond is not None, f"a conditional jump at {ins.off} with no read before it"
            skip = struct.unpack_from("<H", code, ins.off + 1)[0]
            if cond == (ins.op == 0x03):
                nxt = ins.end + skip
            cond = None
        elif ins.op == 0x01:
            skip = struct.unpack_from("<h", code, ins.off + 1)[0]
            if skip < 0:
                break
            nxt = ins.end + skip
        elif ins.op == 0x04:
            break
        pc = nxt
    return rate


def test_the_stepper_reads_hand_written_bytes():
    """CALIBRATION. The stepper is the instrument every path test judges with, so it is shown to tell the two
    arms apart on bytes written by hand -- and to report the WRONG answer when the arms are swapped."""
    for flag_set, want in ((False, FREQ), (True, 0)):
        assert _rate_after(OFF_ONCE_SET, 0, len(OFF_ONCE_SET), flag_set) == want
        assert _rate_after(ON_ONCE_SET, 0, len(ON_ONCE_SET), flag_set) == (FREQ if flag_set else 0)
    # it stops at a backward jump (one pass of a loop) and at an expression that is not the switch's read
    loop = OFF_ONCE_SET + _WAIT_1 + bytes([0x01]) + struct.pack("<h", -(len(OFF_ONCE_SET) + 6))
    assert _rate_after(loop, 0, len(loop), True) == 0
    other = bytes.fromhex("057a027f") + bytes([0x57, 0x00, 9])     # IsMovementEnabled, then a rate
    assert _rate_after(other, 0, len(other), False) is None


def test_rate_gate_is_the_two_armed_test_written_by_hand():
    """:func:`encounter.rate_gate` emits exactly the bytes above, both ways round."""
    assert encounter.rate_gate(FLAG, False, FREQ) == OFF_ONCE_SET
    assert encounter.rate_gate(FLAG, True, FREQ) == ON_ONCE_SET


# ---- building a room -----------------------------------------------------------------------------------------
_ROOM = ('[field]\nid = 30990\nname = "FlagSwitch"\narea = 11\n'
         "\n[camera]\npitch = 45\nfov = 42.2\n"
         "\n[walkmesh]\nquad = [[-1200, -50], [1200, -50], [1200, -1000], [-1200, -1000]]\n"
         "\n[player]\nspawn = [0, -300]\n"
         "\n[music]\nsong = 9\n"                       # the BGM resume is prepended to tag 10 too
         '\n[[flag]]\nname = "stormroc_down"\nindex = 8800\n')
_ENCOUNTER = "\n[encounter]\nscene = 67\nfreq = 64\n"


def _need_templates():
    if not provision.templates_present():
        msg = ("test_encounter_flag_switch: base templates not extracted -- the build tests did NOT run. "
               "Run `py -m ff9mapkit extract-templates` (from ff9mapkit/) or run in the main repo.")
        warnings.warn(msg)
        pytest.skip(msg)


def _project(tmp_path, extra: str, name: str = "room", **load):
    p = tmp_path / f"{name}.field.toml"
    p.write_text(_ROOM + extra, encoding="utf-8")
    return build.FieldProject.load(p, **load)


def _built(tmp_path, extra: str, name: str = "room") -> bytes:
    _need_templates()
    proj = _project(tmp_path, extra, name)
    assert build.validate(proj) == []
    return build.build_script(proj, "us", {})


def _encounter_entry(built: bytes):
    """The code entry the injection appended: the one type-0 entry whose tag 0 opens with SetRandomBattles."""
    eb = EbScript.from_bytes(built)
    hits = [e for e in eb.entries if not e.empty and e.type == 0 and e.index != 0
            and e.func_by_tag(0) is not None and built[e.func_by_tag(0).abs_start] == 0x3C]
    assert len(hits) == 1, f"expected one encounter code entry, found {[e.index for e in hits]}"
    return eb, hits[0]


def _body(built: bytes, f) -> bytes:
    return built[f.abs_start:f.abs_end]


@pytest.mark.parametrize("key", ["requires_flag_clear", "requires_flag"])
def test_entering_the_room_or_loading_a_save(tmp_path, key):
    """Main_Init arms the code entry; its tag 0 sets the battles, then the rate for the flag as it stands."""
    built = _built(tmp_path, _ENCOUNTER + f'{key} = "stormroc_down"\n')
    eb, ent = _encounter_entry(built)
    gate, want = _EXPECT[key]
    init = ent.func_by_tag(0)
    assert _body(built, init) == _SET_BATTLES + gate + opcodes.RETURN
    for flag_set in (False, True):
        assert _rate_after(built, init.abs_start, init.abs_end, flag_set) == want[flag_set], flag_set
    main_init = _body(built, eb.entry(0).func_by_tag(0))
    assert bytes([0x07, ent.index, 0x00]) in main_init, "Main_Init does not arm the encounter entry"


@pytest.mark.parametrize("key", ["requires_flag_clear", "requires_flag"])
def test_coming_back_from_a_battle(tmp_path, key):
    """Tag 10 applies the rate for the flag as it stands at the return, before it hands control back (the
    return restored the PRE-battle rate with the rest of the context)."""
    built = _built(tmp_path, _ENCOUNTER + f'{key} = "stormroc_down"\n')
    eb = EbScript.from_bytes(built)
    gate, want = _EXPECT[key]
    f10 = eb.entry(0).func_by_tag(10)
    assert f10 is not None, "no after-battle handler"
    body = _body(built, f10)
    assert body.count(gate) == 1
    assert body.index(gate) < body.index(reinit.GRANT_GATE), "the rate must be right before control returns"
    for flag_set in (False, True):
        assert _rate_after(built, f10.abs_start, f10.abs_end, flag_set) == want[flag_set], flag_set


@pytest.mark.parametrize("key", ["requires_flag_clear", "requires_flag"])
def test_standing_in_the_room_when_the_flag_changes(tmp_path, key):
    """Tag 1 of the code entry: the rate, Wait(1), and a jump back to its own first byte -- every frame."""
    built = _built(tmp_path, _ENCOUNTER + f'{key} = "stormroc_down"\n')
    _eb, ent = _encounter_entry(built)
    gate, want = _EXPECT[key]
    loop = ent.func_by_tag(1)
    assert loop is not None, "no per-frame watcher"
    back = -(len(gate) + len(_WAIT_1) + 3)
    assert _body(built, loop) == gate + _WAIT_1 + bytes([0x01]) + struct.pack("<h", back)
    assert loop.abs_end + back == loop.abs_start, "the loop does not jump back to its own start"
    for flag_set in (False, True):
        assert _rate_after(built, loop.abs_start, loop.abs_end, flag_set) == want[flag_set], flag_set


# ---- a room without the key ----------------------------------------------------------------------------------
def _old_battle_entry(pattern, scenes, freq):
    """The pre-switch ``encounter._battle_entry``, verbatim."""
    scenes = list(scenes)
    code = opcodes.set_random_battles(pattern, *scenes) + opcodes.set_random_battle_frequency(freq) \
        + opcodes.RETURN
    return bytes([0x00, 0x01]) + struct.pack("<HH", 0, 4) + code


def _old_inject_encounter(eb_bytes, *, scene, freq=255, pattern=1, scenes=None, slot=None, spawn_wait_n=2,
                          spawn_wait_occurrence=0, gate=None):
    """The pre-switch ``encounter.inject_encounter``, verbatim (``gate`` accepted so the build can call it, and
    refused if it is ever anything but None)."""
    assert gate is None, "a room without the key handed the injector a gate"
    if scenes is None:
        scenes = (scene,) * 4
    eb = EbScript.from_bytes(eb_bytes)
    if slot is None:
        slot = eb.first_free_slot()
    out = edit.append_entry(eb_bytes, slot, _old_battle_entry(pattern, scenes, freq))
    return edit.activate(out, opcodes.init_code(slot, 0), spawn_wait_n=spawn_wait_n,
                         spawn_wait_occurrence=spawn_wait_occurrence)


def test_a_room_without_the_key_builds_what_it_always_built(tmp_path, monkeypatch):
    """The whole script, byte for byte, against the same room built with the pre-switch injector and the
    pre-switch after-battle handler (nothing in its restore but the footsteps)."""
    now = _built(tmp_path, _ENCOUNTER, "now")
    monkeypatch.setattr(build._enc, "inject_encounter", _old_inject_encounter)
    monkeypatch.setattr(build, "_encounter_rate_gate", lambda raw: b"")
    before = _built(tmp_path, _ENCOUNTER, "before")
    assert now == before
    _eb, ent = _encounter_entry(now)
    assert [f.tag for f in ent.funcs] == [0], "a room without the key got a watcher"


# ---- the key's name, the lint and the schema -----------------------------------------------------------------
def test_a_flag_name_resolves_like_every_other_gate(tmp_path):
    """The key takes a [[flag]] name or a raw index, and a campaign's shared name (``flag_names``) too."""
    proj = _project(tmp_path, _ENCOUNTER + 'requires_flag_clear = "Stormroc_DOWN"\n')   # case does not count
    assert build._encounter_gate(proj.raw) == (FLAG, False)
    proj = _project(tmp_path, _ENCOUNTER + "requires_flag = 8801\n", "raw")
    assert build._encounter_gate(proj.raw) == (8801, True)
    shared = tmp_path / "member.field.toml"
    shared.write_text(_ROOM.replace('\n[[flag]]\nname = "stormroc_down"\nindex = 8800\n', "")
                      + _ENCOUNTER + 'requires_flag_clear = "roc_down"\n', encoding="utf-8")
    proj = build.FieldProject.load(shared, flag_names={"roc_down": 9000})
    assert build._encounter_gate(proj.raw) == (9000, False)


def test_an_unknown_flag_name_is_a_lint_error(tmp_path, capsys):
    p = tmp_path / "typo.field.toml"
    p.write_text(_ROOM + _ENCOUNTER + 'requires_flag_clear = "stormroc_dwn"\n', encoding="utf-8")
    assert cli.main(["lint", str(p)]) == 2
    err = capsys.readouterr().err
    assert "unknown flag name 'stormroc_dwn'" in err and "stormroc_down" in err


def test_both_keys_at_once_is_a_problem(tmp_path):
    proj = _project(tmp_path, _ENCOUNTER + 'requires_flag = "stormroc_down"\nrequires_flag_clear = 8801\n')
    assert any("[encounter] can't have BOTH requires_flag and requires_flag_clear" in p
               for p in build.validate(proj))


def test_the_switch_on_a_block_with_no_scene_is_reported_inert(tmp_path):
    proj = _project(tmp_path, '\n[encounter]\nrequires_flag_clear = "stormroc_down"\n')
    assert build._encounter_gate(proj.raw) is None
    assert any("[encounter] has requires_flag_clear but no scene" in w for w in build.lint_logic(proj))


def test_battles_only_once_set_need_a_setter_and_battles_until_set_do_not(tmp_path):
    """``requires_flag`` with nothing in the room setting the flag can never turn the battles on: warned, as
    for a gated NPC. ``requires_flag_clear`` is fine without a setter here (another room sets it)."""
    once = build.lint_logic(_project(tmp_path, _ENCOUNTER + 'requires_flag = "stormroc_down"\n', "once"))
    assert any("[encounter] random battles requires flag 8800, but nothing here sets it" in w for w in once)
    until = build.lint_logic(_project(tmp_path, _ENCOUNTER + 'requires_flag_clear = "stormroc_down"\n', "until"))
    assert not any("8800" in w and "nothing here sets it" in w for w in until)


def test_a_read_in_the_mognet_band_is_flagged(tmp_path):
    proj = _project(tmp_path, _ENCOUNTER + "requires_flag_clear = 8400\n")
    assert any(w.startswith("[encounter] gates on flag 8400") for w in build.lint_flag_bands(proj))


@pytest.mark.parametrize("key", ["requires_flag_clear", "requires_flag"])
def test_the_schema_knows_the_keys(tmp_path, key):
    """The harvested schema has both keys under [encounter], and checks the section (a typo is still caught)."""
    assert build.lint_unknown_keys(_project(tmp_path, _ENCOUNTER + f'{key} = "stormroc_down"\n')) == []
    typo = build.lint_unknown_keys(_project(tmp_path, _ENCOUNTER + f'{key}s = "stormroc_down"\n', "typo"))
    assert any(f"unknown key '{key}s' in [encounter]" in w for w in typo)


@pytest.mark.parametrize("key", ["flag", "set_flag", "set_flags", "steps", "options"])
def test_only_the_two_gate_keys_became_legal(tmp_path, key):
    """The schema is harvested from what the load PROBES. Resolving [encounter] through the content-row walk
    (flags._FLAG_SECTIONS) probed every key that walk reads, and the harvest made them all legal there --
    so the switch resolves its two keys alone, and the rest are still unknown keys on [encounter]."""
    unknown = build.lint_unknown_keys(_project(tmp_path, _ENCOUNTER + f"{key} = 1\n"))
    assert any(f"unknown key '{key}' in [encounter]" in w for w in unknown)


def test_the_workspace_card_and_a_rename_follow_the_key():
    """The flag's card lists the encounter, and renaming the [[flag]] row rewrites the key with it."""
    from ff9mapkit.editor import fieldrefs as fr
    data = {"flag": [{"name": "stormroc_down", "index": FLAG}],
            "encounter": {"scene": 67, "requires_flag_clear": "stormroc_down"}}
    refs = fr.connections(data, "flag:0")
    assert [(r.key, r.verb) for r in refs] == [("encounter", "when set, stops random battles")]
    data["flag"][0]["name"] = "roc_down"
    assert fr.rename_refs(data, "flag", "stormroc_down", "roc_down") == ["encounter"]
    assert data["encounter"]["requires_flag_clear"] == "roc_down"
