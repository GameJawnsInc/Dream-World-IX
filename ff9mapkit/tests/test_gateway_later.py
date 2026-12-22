"""[[gateway]] later -- one door that leads elsewhere once a story flag is set.

A room that comes back changed used to need two gateways behind each other under opposite flags: on ONE spot the
second never fires, because EventEngine.TreadQuad asks the first armed region that holds the player and stops, and a
flag gate sits inside that region's own function. ``later`` is stock's own answer (field 2753's entry 15: one region,
``if (condition) { the whole exit to A } the whole exit to B``).

The tests WALK the built door: :func:`_walk` runs the region's Range function the way the engine does -- the same
jumps, the same tests on save variables -- and says where it leads for a given set of story flags. That is a second
reading of the bytes, not a comparison with the function that wrote them.
"""
from __future__ import annotations

import struct

import pytest

from ff9mapkit import build as B
from ff9mapkit import data
from ff9mapkit.build import FieldProject, build_mod, lint_all, lint_logic, validate
from ff9mapkit.config import LANGS, ModLayout
from ff9mapkit.content import gateway as gw
from ff9mapkit.content import region
from ff9mapkit.eb import EbScript, opcodes
from ff9mapkit.eb._exprtable import EXPR_OP_NAMES
from ff9mapkit.eb.disasm import instr_expr_tokens, jump_target
from ff9mapkit.eb.exprsem import OP_SEMANTICS

BASE = """
[field]
id = 4003
name = "EXITROOM"
area = 11
text_block = 1073

[camera]
pitch = 45

[walkmesh]
quad = [[-1000, -100], [1000, -100], [1000, -1000], [-1000, -1000]]

[player]
spawn = [0, -600]

[[flag]]
name = "bells_down"
index = 8801

[[flag]]
name = "dawn"
index = 8802
"""

_GW = """
[[gateway]]
to = 30005
entrance = 5
zone = [[-200, -100], [200, -100], [200, -400], [-200, -400]]
"""
LATER = ('later = [{ requires_flag = "bells_down", to = 30006 }, '
         '{ requires_flag = "dawn", to = 30007, entrance = 7 }]\n')
CONTROL, ENTRANCE, SCENARIO = "control", (0xD8, 2), (0xDC, 0)


def _game_ready():
    try:
        import UnityPy  # noqa: F401
        from ff9mapkit import config
        return (config.find_game_path(None) / "StreamingAssets").is_dir()
    except Exception:                                      # noqa: BLE001
        return False


# ------------------------------------------------------------------------------------------- walking a built door
def _value(toks, env):
    """One expression in ``env`` (an assignment writes it); a variable, or anything else it does not hold, reads 0."""
    st = []

    def pop():
        v = st.pop() if st else 0
        return env.get(v, 0) if isinstance(v, tuple) else v

    for o, v in toks:
        if o == 0x7F:
            break
        if o in (0x7D, 0x7E):
            st.append(v - 0x10000 if o == 0x7D and v >= 0x8000 else v)
        elif o == 0x7A:
            st.append(env.get(CONTROL, 1) if v == 2 else 0)
        elif o >= 0xC0 and o != 0xD3:
            st.append((o & 0xDF, v))
        elif o == 0x2C:
            val, key = pop(), st.pop()
            env[key] = val
            st.append(val)
        elif o in (0x20, 0x21, 0x18, 0x19, 0x1A, 0x1B, 0x24, 0x27, 0x28):
            b, a = pop(), pop()
            st.append(int({0x20: a == b, 0x21: a != b, 0x18: a < b, 0x19: a > b, 0x1A: a <= b, 0x1B: a >= b,
                           0x24: a & b, 0x27: a and b, 0x28: a or b}[o]))
        elif o == 0x0E:
            st.append(int(not pop()))
        else:
            for _ in range(OP_SEMANTICS.get(EXPR_OP_NAMES.get(o, ""), (0, ""))[0]):
                pop()
            st.append(0)
    return pop()


def _walk(eb: EbScript, slot: int, flags=(), **env):
    """Tread on region ``slot`` with these story flags set. ``(to, entrance, save, calls)``: the field it leads to
    (None: it stayed shut), the entrance written, the save variables afterwards, and the player functions it ran."""
    env = {(0xC4, f): 1 for f in flags} | {SCENARIO: env.pop("beat", 0)} | env
    func = eb.entry(slot).func_by_tag(region.RANGE_TAG)
    code = {i.off: i for i in eb.instrs(func)}
    pos, last, calls = func.abs_start, 0, []
    for _ in range(4000):
        ins = code[pos]                                    # a jump off an instruction boundary is a KeyError here
        pos = ins.end
        if ins.op == 0x05:
            last = _value(instr_expr_tokens(eb.data, ins)[0], env)
        elif ins.op == 0x01 or (ins.op in (0x02, 0x03) and bool(last) == (ins.op == 0x03)):
            pos = jump_target(ins)
        elif ins.op == 0x04:
            return None, None, env, calls
        elif ins.op == 0x2B:
            return ins.imm(0), env.get(ENTRANCE), env, calls
        elif ins.op in (0x10, 0x12, 0x14):
            calls.append(ins.imm(2))
    raise AssertionError("the Range function never ends")


def _door(eb: EbScript, to=30005) -> int:
    """The region entry whose Range holds ``Field(to)``."""
    return next(e.index for e in eb.entries if not e.empty and (f := e.func_by_tag(region.RANGE_TAG)) is not None
                and any(i.op == 0x2B and i.imm(0) == to for i in eb.instrs(f)))


def _project(tmp_path, body: str) -> FieldProject:
    tmp_path.mkdir(parents=True, exist_ok=True)
    p = tmp_path / "f.field.toml"
    p.write_text(BASE + body, encoding="utf-8")
    return FieldProject.load(p)


def _ebs(tmp_path, body: str) -> dict:
    proj = _project(tmp_path, body)
    assert validate(proj) == []
    out = tmp_path / "mod"
    build_mod([proj], out, mod_name="FF9CustomMap")
    return {lang: EbScript.from_bytes(ModLayout(out).eb_path(lang, "EVT_EXITROOM.eb.bytes").read_bytes())
            for lang in LANGS}


def _eb(tmp_path, body: str) -> EbScript:
    return _ebs(tmp_path, body)["us"]


def _leads(eb, flags=(), **env):
    return _walk(eb, _door(eb), flags, **env)[:2]


# ------------------------------------------------------------------------------------------- where it leads
def test_the_door_turns_with_the_story_in_every_language(tmp_path):
    for lang, eb in _ebs(tmp_path, _GW + LATER).items():
        assert _leads(eb) == (30005, 5), lang                    # its own `to` until a flag is set
        assert _leads(eb, [8801]) == (30006, 5), lang            # no entrance of its own: the door's
        assert _leads(eb, [8801, 8802]) == (30007, 7), lang      # both set by now: the LAST row wins
        assert _leads(eb, [8802]) == (30007, 7), lang


def test_nothing_happens_without_the_players_control(tmp_path):
    eb = _eb(tmp_path, _GW + LATER + "set_flags = [{ flag = 8810, value = 1 }]\n")
    for flags in ([], [8801], [8802]):
        to, _ent, save, _calls = _walk(eb, _door(eb), flags, control=0)
        assert to is None and (0xC4, 8810) not in save


def test_the_rows_are_tested_last_first_and_each_is_a_whole_exit(tmp_path):
    eb = _eb(tmp_path, _GW + LATER)
    e = eb.entry(_door(eb))
    f = e.func_by_tag(region.RANGE_TAG)
    rng = eb.data[f.abs_start:f.abs_end]
    plain = _eb(tmp_path / "p", _GW)
    pf = plain.entry(_door(plain)).func_by_tag(region.RANGE_TAG)

    def branch(flag, to, ent):
        return region.if_block(region.cond_truthy(region.GLOB_BOOL, flag), gw.exit_code(to, ent) + opcodes.RETURN)

    head = region.MOVEMENT_GATE + branch(8802, 30007, 7) + branch(8801, 30006, 5)
    assert rng == head + plain.data[pf.abs_start:pf.abs_end]      # ...and the plain door stands behind them, whole
    # a branch IS that door's exit with the two operands changed: the walk-out, the fade, the sounds and all
    own = plain.data[pf.abs_start:pf.abs_end]
    guard = len(region.MOVEMENT_GATE)
    want = bytearray(own[guard:-1])
    struct.pack_into("<H", want, gw.REL_ENTRANCE - gw.REL_RANGE - guard, 7)
    struct.pack_into("<H", want, gw.REL_FIELD - gw.REL_RANGE - guard, 30007)
    assert gw.exit_code(30007, 7) == bytes(want)


def test_a_door_without_later_rows_is_byte_identical(tmp_path):
    zone = gw.quad_zone([(-200, -100), (200, -100), (200, -400), (-200, -400)])
    blank = data.blank_field_bytes("us")
    kw = dict(entrance=5, zone=zone, gate_flag=8800, on_exit_body=region.set_var(region.GLOB_BOOL, 8810, 1))
    assert gw.inject_gateway(blank, 30005, later=(), **kw) == gw.inject_gateway(blank, 30005, **kw)
    assert gw.later_exits([], b"\x01") == b""
    # and a plain door's Range is still the shipped template with its two operands set
    out = EbScript.from_bytes(gw.inject_gateway(blank, 30005, entrance=5, zone=zone))
    f = out.entry(_door(out)).func_by_tag(region.RANGE_TAG)
    tpl = bytearray(data.region_template())
    struct.pack_into("<H", tpl, gw.REL_ENTRANCE, 5)
    struct.pack_into("<H", tpl, gw.REL_FIELD, 30005)
    assert out.data[f.abs_start:f.abs_end] == bytes(tpl[gw.REL_RANGE:])


# ------------------------------------------------------------------------------------------- with the door's other keys
def test_the_doors_own_gate_shuts_every_destination(tmp_path):
    eb = _eb(tmp_path, _GW + LATER + "requires_flag = 8800\n")
    assert _leads(eb) == (None, None) and _leads(eb, [8801, 8802]) == (None, None)
    assert _leads(eb, [8800]) == (30005, 5)
    assert _leads(eb, [8800, 8801]) == (30006, 5)
    clear = _eb(tmp_path / "c", _GW + LATER + "requires_flag_clear = 8800\n")
    assert _leads(clear, [8802]) == (30007, 7) and _leads(clear, [8800, 8802]) == (None, None)


def test_a_closed_door_turns_the_player_back_whatever_it_would_lead_to(tmp_path):
    eb = _eb(tmp_path, _GW + LATER + 'requires_flag = 8800\nblocked = true\nblocked_say = "Shut."\n')
    for flags in ([], [8801], [8801, 8802]):
        to, _ent, _save, calls = _walk(eb, _door(eb), flags)
        assert to is None and calls == [gw.BLOCK_TAG_FLOOR], flags
    to, _ent, _save, calls = _walk(eb, _door(eb), [8800, 8801])
    assert to == 30006 and calls == []


def test_the_on_exit_writes_go_with_every_destination(tmp_path):
    eb = _eb(tmp_path, _GW + LATER + "set_scenario = 2700\nset_flags = [{ flag = 8810, value = 1 }]\n")
    for flags, to in (([], 30005), ([8801], 30006), ([8802], 30007)):
        dest, _ent, save, _calls = _walk(eb, _door(eb), flags)
        assert dest == to and save[SCENARIO] == 2700 and save[(0xC4, 8810)] == 1, flags


def test_a_door_that_sets_its_own_flag_turns_the_next_time(tmp_path):
    """The flags are read before the door's writes: the first walk leads to `to`, and the one after it elsewhere."""
    eb = _eb(tmp_path, _GW + 'later = [{ requires_flag = "bells_down", to = 30006 }]\n'
                             'set_flags = [{ flag = "bells_down", value = 1 }]\n')
    to, _ent, save, _calls = _walk(eb, _door(eb))
    assert to == 30005 and save[(0xC4, 8801)] == 1
    assert _leads(eb, [8801]) == (30006, 5)


def test_the_long_form_builds_the_same_door(tmp_path):
    inline = _eb(tmp_path / "a", _GW + LATER)
    long = _eb(tmp_path / "b", _GW + '\n[[gateway.later]]\nrequires_flag = "bells_down"\nto = 30006\n'
                                     '\n[[gateway.later]]\nrequires_flag = 8802\nto = 30007\nentrance = 7\n')
    assert inline.data == long.data


@pytest.mark.parametrize("home", ["field", "scene"])
def test_a_door_split_over_two_files_turns_too(tmp_path, home):
    """How a room made in Blender or by the zone tools is written: the door's `to`, entrance and zone in the
    scene.toml, its flags in the field.toml, joined by name. The rows may stand in either."""
    whole = _eb(tmp_path / "whole", _GW + LATER)
    placed = _GW.replace("[[gateway]]\n", '[[gateway]]\nname = "street"\n')
    named = '\n[[gateway]]\nname = "street"\n'
    d = tmp_path / "split"
    d.mkdir()
    (d / "f.scene.toml").write_text(placed + (LATER if home == "scene" else ""), encoding="utf-8")
    eb = _eb(d, named + (LATER if home == "field" else ""))
    assert [_leads(eb, f) for f in ([], [8801], [8801, 8802])] == [(30005, 5), (30006, 5), (30007, 7)]
    assert eb.data == whole.data


def test_a_campaigns_shared_flag_name_turns_a_door(tmp_path):
    p = tmp_path / "f.field.toml"
    p.write_text(BASE + _GW + 'later = [{ requires_flag = "rescued_dagger", to = 30006 }]\n', encoding="utf-8")
    proj = FieldProject.load(p, flag_names={"rescued_dagger": 8900})
    assert validate(proj) == [] and proj.raw["gateway"][0]["later"][0]["requires_flag"] == 8900


def test_a_door_added_to_a_verbatim_fork_turns_too(tmp_path):
    donor = gw.inject_gateway(data.blank_field_bytes("us"), 1907,
                              zone=gw.quad_zone([(700, -700), (900, -700), (900, -900), (700, -900)]))
    (tmp_path / "d.bin").write_bytes(donor)
    proj = _project(tmp_path, '\n[verbatim_eb]\nbin = "d.bin"\ndonor = 1911\n' + _GW + LATER + "requires_flag = 8800\n")
    eb = EbScript.from_bytes(B._inject_verbatim_gateways(proj, donor, warnings=[]))
    assert _leads(eb, [8800]) == (30005, 5) and _leads(eb, [8800, 8801]) == (30006, 5)
    assert _leads(eb, [8800, 8802]) == (30007, 7) and _leads(eb, [8802]) == (None, None)
    assert _walk(eb, _door(eb, 1907))[0] == 1907                  # the donor's own door is untouched


# ------------------------------------------------------------------------------------------- what is refused
@pytest.mark.parametrize("extra, needle", [
    ("later = []\n", "later must be a list of rows"),
    ("later = 30006\n", "later must be a list of rows"),
    ("later = [30006]\n", "later must be a list of rows"),
    ("later = [{ requires_flag = 8801 }]\n", "later #0 needs a `to`"),
    ('later = [{ requires_flag = 8801, to = "worldmap" }]\n', "must be a field id, 1..32767"),
    ("later = [{ requires_flag = 8801, to = 0 }]\n", "must be a field id, 1..32767"),
    ("later = [{ requires_flag = 8801, to = true }]\n", "must be a field id, 1..32767"),
    ("later = [{ to = 30006 }]\n", "later #0 needs requires_flag"),
    ("later = [{ requires_flag_clear = 8801, to = 30006 }]\n", "takes requires_flag, not requires_flag_clear"),
    ("later = [{ requires_flag = 8801, to = 30006, entrance = -1 }]\n", "entrance must be 0..32767"),
    ("ate = true\nlater = [{ requires_flag = 8801, to = 30006 }]\n", "a forced-ATE exit"),
])
def test_validate_names_each_bad_shape(tmp_path, extra, needle):
    assert any(needle in m for m in validate(_project(tmp_path, _GW + extra)))


def test_a_world_exit_takes_no_later_rows(tmp_path):
    body = _GW.replace("to = 30005\nentrance = 5\n", 'to = "worldmap"\n') + LATER
    assert any("later" in m and "worldmap" in m for m in validate(_project(tmp_path, body)))


def test_a_flag_nobody_named_and_a_misspelt_key_are_refused(tmp_path):
    with pytest.raises(ValueError, match="unknown flag name"):
        _project(tmp_path, _GW + 'later = [{ requires_flag = "bells_donw", to = 30006 }]\n')
    for blank in ('""', "true"):                          # as for every flag reference: the project does not load
        with pytest.raises(ValueError, match="flag"):
            _project(tmp_path, _GW + f"later = [{{ requires_flag = {blank}, to = 30006 }}]\n")
    typo = lint_all(_project(tmp_path, _GW + "later = [{ requires_flag = 8801, too = 30006 }]\n"))
    assert any("later #0 needs a `to`" in m for m in typo.errors)
    assert any("too" in m and "did you mean 'to'" in m for m in typo.unknown), typo.unknown


# ------------------------------------------------------------------------------------------- what Check says
def _door_findings(tmp_path, body):
    return [m for m in lint_logic(_project(tmp_path, body)) if "gateway" in m]


def test_check_is_silent_on_the_right_form(tmp_path):
    proj = _project(tmp_path, _GW + LATER)
    rep = lint_all(proj)
    assert [m for m in [*rep.logic, *B.lint_region_overlaps(proj)] if "gateway" in m or "later" in m] == []


ROW = "[[gateway]]\nto = {to}\nzone = [{zone}]\n{gate}\n"
CORNERS = ["[-200, -100]", "[200, -100]", "[200, -400]", "[-200, -400]"]


@pytest.mark.parametrize("second", [
    CORNERS,                                              # the same row of corners
    CORNERS[2:] + CORNERS[:2],                            # begun at another corner
    CORNERS + CORNERS[-1:],                               # five points, the last one doubled
])
@pytest.mark.parametrize("gates", [("", ""), ("requires_flag_clear = 8801", "requires_flag = 8801")])
def test_check_is_clear_about_two_doors_on_one_spot(tmp_path, gates, second):
    body = (ROW.format(to=30005, zone=", ".join(CORNERS), gate=gates[0])
            + ROW.format(to=30006, zone=", ".join(second), gate=gates[1]))
    said = [m for m in lint_logic(_project(tmp_path, body)) if "share one zone" in m]
    assert len(said) == 1 and "30005" in said[0] and "30006" in said[0]
    assert "later = [" in said[0] and "do not help" in said[0]
    # said once: the overlap check leaves a shared spot to this one
    assert not [m for m in B.lint_region_overlaps(_project(tmp_path, body)) if "gateway" in m]


def test_which_of_two_doors_on_one_spot_answers_is_an_accident_of_the_room(tmp_path):
    """Why no advice about the pair can be right: the engine asks the region armed FIRST, and an NPC in the same room
    turns that order round (Main_Init's fillers are taken in turn, everything past them goes in at its start)."""
    from ff9mapkit import eventscan
    pair = "".join(ROW.format(to=to, zone=", ".join(CORNERS), gate="") for to in (30005, 30006))

    def first(sub, extra=""):
        eb = _eb(tmp_path / sub, pair + extra)
        slots = {g["entry"]: g["to"] for g in eventscan.scan_gateways(eb.data)}
        return next(slots[i.imm(0)] for i in eb.instrs(eb.entry(0).func_by_tag(0)) if i.op == 0x08 and i.imm(0) in slots)

    assert first("alone") == 30005
    assert first("npc", '[[npc]]\nname = "g"\npreset = "vivi"\npos = [-800, -900]\n') == 30006


def test_overlapping_doors_that_are_not_one_spot_are_still_reported(tmp_path):
    body = (ROW.format(to=30005, zone=", ".join(CORNERS), gate="")
            + ROW.format(to=30006, zone="[-100, -100], [300, -100], [300, -400], [-100, -400]", gate=""))
    proj = _project(tmp_path, body)
    assert not [m for m in lint_logic(proj) if "share one zone" in m]
    over = [m for m in B.lint_region_overlaps(proj) if "OVERLAP" in m]
    assert len(over) == 1 and "`later`" in over[0]


@pytest.mark.parametrize("extra, needle", [
    ('requires_flag_clear = "bells_down"\nlater = [{ requires_flag = "bells_down", to = 30006 }]\n', "shuts when flag"),
    ('requires_flag = "bells_down"\nlater = [{ requires_flag = "bells_down", to = 30006 }]\n', "never leads to 30005"),
    ("later = [{ requires_flag = 8801, to = 30006 }, { requires_flag = 8801, to = 30007 }]\n", "never leads to 30006"),
    ('requires_flag = "bells_down"\nlater = [{ requires_flag = "bells_down", to = 30005 }]\n', "to 30005, where it leads anyway. That row does nothing"),
])
def test_check_names_a_destination_nobody_can_reach(tmp_path, extra, needle):
    setter = '\n[[event]]\nname = "e"\nset_flag = ["bells_down", 1]\nzone = [[600, -600], [800, -600], [800, -800], [600, -800]]\n'
    said = _door_findings(tmp_path, _GW + extra + setter)
    assert len(said) == 1 and needle in said[0], said


def test_the_walk_agrees_with_the_unreachable_findings(tmp_path):
    """What those three findings claim, walked: no combination of the flags reaches the destination they name."""
    shut = _eb(tmp_path / "a", _GW + 'requires_flag_clear = 8801\nlater = [{ requires_flag = 8801, to = 30006 }]\n')
    first = _eb(tmp_path / "b", _GW + 'requires_flag = 8801\nlater = [{ requires_flag = 8801, to = 30006 }]\n')
    assert {_leads(shut, f)[0] for f in ([], [8801])} == {None, 30005}
    assert {_leads(first, f)[0] for f in ([], [8801])} == {None, 30006}


def test_a_later_flag_in_a_reserved_band_is_flagged(tmp_path):
    said = B.lint_flag_bands(_project(tmp_path, _GW + "later = [{ requires_flag = 8400, to = 30006 }]\n"))
    assert any("8400" in m for m in said), said


# ------------------------------------------------------------------------------------------- what import writes back
def _import(eb: bytes, **kw) -> str:
    from ff9mapkit import extract
    return extract._imported_content_toml(eb, **kw)[0]


def _three_way() -> bytes:
    return gw.inject_gateway(data.blank_field_bytes("us"), 100, entrance=5, later=[(8801, 101, 6), (8802, 102, 7)],
                             zone=gw.quad_zone([(-200, -100), (200, -100), (200, -400), (-200, -400)]))


def test_import_writes_one_door_with_its_other_exits_as_later_rows():
    """A script with several exits on one spot comes back as ONE door: `to` is where it leads before anything has
    happened, and the rest stand in story order in a comment that is one flag name away from working."""
    import tomllib
    text = _import(_three_way())
    doc = tomllib.loads(text)
    assert [(g["to"], g["entrance"]) for g in doc["gateway"]] == [(100, 5)]
    stub = next(ln for ln in text.splitlines() if ln.startswith("# later = "))
    rows = tomllib.loads(stub[2:])["later"]
    assert [(r["to"], r["entrance"]) for r in rows] == [(101, 6), (102, 7)]
    assert {r["requires_flag"] for r in rows} == {""}               # the author names the flag; blank is refused
    assert "before anything has happened" in text


def test_the_imported_comment_is_a_working_door_once_the_flags_are_named(tmp_path):
    text = _import(_three_way())
    for flag in ("bells_down", "dawn"):
        text = text.replace('requires_flag = ""', f'requires_flag = "{flag}"', 1)
    eb = _eb(tmp_path, "\n" + text.replace("# later = ", "later = "))
    assert [_walk(eb, _door(eb, 100), f)[:2] for f in ([], [8801], [8801, 8802])] == [(100, 5), (101, 6), (102, 7)]
    with pytest.raises(ValueError, match="unknown flag name ''"):    # uncommented without naming them: refused
        _project(tmp_path / "u", "\n" + _import(_three_way()).replace("# later = ", "later = "))


def test_import_leads_where_the_door_starts_when_that_is_not_the_last_exit(tmp_path):
    """Stock's other form, `if (beat < N) A; else if (beat < M) B; else C`: the door starts at the FIRST exit written
    there, and the story walks down the list. The import keeps that, and its comment turns the same way."""
    import tomllib
    eb = gw.inject_gateway(data.blank_field_bytes("us"), 103, entrance=8,
                           zone=gw.quad_zone([(-200, -100), (200, -100), (200, -400), (-200, -400)]))
    slot = _door(EbScript.from_bytes(eb), 103)
    for flag, to, ent in ((8802, 102, 7), (8801, 101, 6)):            # prepended, so 101's test ends up in front
        eb = region.prepend_range_gate(eb, slot, region.if_block(region.cond_not(region.GLOB_BOOL, flag),
                                                                 gw.exit_code(to, ent) + opcodes.RETURN))
    text = _import(eb)
    assert [(g["to"], g["entrance"]) for g in tomllib.loads(text)["gateway"]] == [(101, 6)]
    for flag in ("bells_down", "dawn"):
        text = text.replace('requires_flag = ""', f'requires_flag = "{flag}"', 1)
    ours = _eb(tmp_path, "\n" + text.replace("# later = ", "later = "))
    for flags in ([], [8801], [8801, 8802]):                          # the author's door and the real one agree
        assert _walk(ours, _door(ours, 101), flags)[:2] == _walk(EbScript.from_bytes(eb), slot, flags)[:2], flags


def test_a_chain_import_leaves_an_exit_outside_the_chain_as_a_note():
    import tomllib
    text = _import(_three_way(), id_remap={100: 6100, 102: 6102})
    doc = tomllib.loads(text)
    assert [g["to"] for g in doc["gateway"]] == [6100]
    assert "to = 6102" in text and "real field 101 via the door above" in text
    # the exit it starts with is the one outside: the door keeps to what the chain has
    late = _import(_three_way(), id_remap={101: 6101, 102: 6102})
    assert [g["to"] for g in tomllib.loads(late)["gateway"]] == [6101]
    assert "real field 100 via the door above" in late and "one of them" in late


# ------------------------------------------------------------------------------------------- the scan behind it
def test_exits_at_start_follows_the_script_on_an_empty_save():
    from ff9mapkit import eventscan
    eb = _three_way()
    rows = eventscan.scan_gateways(eb)
    assert [r["to"] for r in rows] == [102, 101, 100]               # the script tests the last row first
    assert [r["to"] for r in eventscan.exits_at_start(eb, rows)] == [100]
    shut = gw.inject_gateway(data.blank_field_bytes("us"), 100, later=[(8801, 101, 0)], gate_flag=8800,
                             zone=gw.quad_zone([(0, 0), (9, 0), (9, 9), (0, 9)]))
    assert eventscan.exits_at_start(shut, eventscan.scan_gateways(shut)) == []       # locked at the start


def test_exits_at_start_leaves_a_question_open_that_a_save_does_not_answer():
    """154's door goes by where the player stands, and many by a variable the room sets: neither is known here."""
    from ff9mapkit import eventscan
    zone = gw.quad_zone([(0, 0), (9, 0), (9, 9), (0, 9)])
    eb = gw.inject_gateway(data.blank_field_bytes("us"), 100, zone=zone)
    slot = eventscan.scan_gateways(eb)[0]["entry"]
    room_var = region.if_block(region.cond_truthy(region.MAP_BOOL, 40), gw.exit_code(101) + opcodes.RETURN)
    eb = region.prepend_range_gate(eb, slot, room_var)
    rows = eventscan.scan_gateways(eb)
    assert [r["to"] for r in eventscan.exits_at_start(eb, rows)] == [101, 100]


def test_exits_at_start_sees_which_of_two_regions_the_room_arms():
    """Stock's other form (350): two regions on one spot, and Main_Init arms one of them by the story."""
    from ff9mapkit import eventscan
    from ff9mapkit.content import object as _object
    from ff9mapkit.eb import edit
    zone = gw.quad_zone([(0, 0), (9, 0), (9, 9), (0, 9)])
    eb, slots = data.blank_field_bytes("us"), []
    for to in (100, 101):
        one = gw.inject_gateway(data.blank_field_bytes("us"), to, zone=zone)
        eb, slot = _object.seat_entry(eb, eventscan.scan_gateway_entries(one)[0]["entry_bytes"])
        slots.append(slot)
    arm = (region.if_block(region.cond_truthy(region.GLOB_BOOL, 8801), opcodes.init_region(slots[1], 0))
           + region.if_block(region.cond_not(region.GLOB_BOOL, 8801), opcodes.init_region(slots[0], 0)))
    eb = edit.insert_in_function(eb, 0, 0, 0, arm)
    rows = eventscan.scan_gateways(eb)
    assert [r["to"] for r in rows] == [100, 101]
    assert [r["to"] for r in eventscan.exits_at_start(eb, rows)] == [100]


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_the_walk_reads_stocks_own_two_way_doors():
    """The instrument, calibrated on doors the kit did not write. 307 (Ice Cavern) leads to 308 at one beat of the
    story and to 309 at any other; 350 (Dali) keeps two regions on one spot and arms one of them."""
    from ff9mapkit import eventscan
    from ff9mapkit.extract import EventBundle
    raw = EventBundle().eb_for_id(307)
    eb = EbScript.from_bytes(raw)
    door = next(g["entry"] for g in eventscan.scan_gateways(raw) if g["to"] == 308)
    assert _walk(eb, door)[:2] == (309, 7)
    assert _walk(eb, door, beat=2510)[:2] == (308, 7)
    assert _walk(eb, door, control=0)[0] is None
    rows = [g for g in eventscan.scan_gateways(raw) if g["entry"] == door]
    assert [g["to"] for g in eventscan.exits_at_start(raw, rows)] == [309]
    dali = EventBundle().eb_for_id(350)
    both = [g for g in eventscan.scan_gateways(dali) if g["to"] == 353]
    assert len(both) == 2 and len(eventscan.exits_at_start(dali, both)) == 1
