"""Rows that stand too close (``ff9mapkit.crowding``) -- the rule Check reports and the Inspector draws.

THE ORACLE is the built script: every reach the rule uses is read back off the object's own
``SetObjectLogicalSize`` in a real build (``4 * collRad``, EventCollision.cs). The rule was first written
from the "two characters jam under 192" figure, and the built script said otherwise -- a kit NPC is no
longer a player clone, so most of them reach 56, not 96.
"""
from __future__ import annotations

import math
from pathlib import Path

import pytest

from ff9mapkit import build, crowding
from ff9mapkit.eb import EbScript

BASE = ('[field]\nid = 4003\nname = "R"\nscript_id = "R"\n\n'
        '[camera]\npitch = 48\ndistance = 4500\nfov = 42.2\n\n'
        '[walkmesh]\nquad = [[-2000,-2000],[2000,-2000],[2000,2000],[-2000,2000]]\n\n')
FAR = '[player]\nspawn = [1900, -1900]\n\n'              # a spawn clear of everything the tests place


def load(tmp_path, body, *, player=FAR, tag="z"):
    p = tmp_path / f"{tag}.field.toml"
    p.write_text(BASE + player + body, encoding="utf-8")
    return build.FieldProject.load(p)


def npc(name, x, z, extra=""):
    return f'[[npc]]\nname = "{name}"\npreset = "vivi"\npos = [{x}, {z}]\n{extra}\n'


def pairs(tmp_path, body, **kw):
    return [{c.a.label, c.b.label} for c in crowding.crowded(load(tmp_path, body, **kw).raw)]


# =========================================================================== the oracle: the built script
ROWS = [
    ("npc", '[[npc]]\nname = "Bare"\npos = [-1500, 1500]\n'),
    ("npc", '[[npc]]\nname = "Vivi"\npos = [-1000, 1500]\npreset = "vivi"\n'),
    ("npc", '[[npc]]\nname = "Moog"\npos = [-500, 1500]\nmodel = "GEO_NPC_F0_MOG"\n'),
    ("npc", '[[npc]]\nname = "Bar"\npos = [0, 1500]\nmodel = "GEO_NPC_F0_BAR"\n'),
    ("prop", '[[prop]]\nname = "Barrel"\npos = [500, 1500]\nprop = "barrel"\n'),
    ("chest", '[[chest]]\npos = [1000, 1500]\ngil = 5\nflag = 8720\n'),
]


def _built_reaches(tmp_path):
    """``{(x, z): 4 * collRad}`` for every object the build seats, read off its Init's
    SetObjectLogicalSize (0x4B: size, collRad, talkRad) and its CreateObject position consts."""
    proj = load(tmp_path, "\n".join(r for _s, r in ROWS), player='[player]\nspawn = [0, 0]\n\n')
    tx = build.collect_text(proj)
    eb = build.build_script(proj, "us", tx[1], event_txids=tx[2], cutscene_txids=tx[3], choice_txids=tx[4],
                            on_entry_txids=tx[5], ate_txids=tx[6], chest_txids=tx[7])
    s = EbScript.from_bytes(eb)
    out = []
    for e in s.entries:
        if e.empty or e.func_by_tag(0) is None:
            continue
        ins = list(s.instrs(e.func_by_tag(0)))
        ls = next((i for i in ins if i.op == 0x4B), None)
        if ls is not None:
            out.append(4 * int(ls.args[1]))
    return out


def test_every_reach_is_the_one_the_built_script_gives(tmp_path):
    """Objects are seated in file order after the player: the player, then each row of ROWS."""
    built = _built_reaches(tmp_path)
    import tomllib
    rows = [(s, tomllib.loads(r)[s][0]) for s, r in ROWS]
    assert built[0] == crowding.PLAYER_REACH, f"the player's reach is {built[0]}, the rule says {crowding.PLAYER_REACH}"
    assert built[1:] == [crowding.reach(s, r) for s, r in rows], built
    assert sorted(set(built)) == [56, 80, 96, 160], "calibration: the four sizes this field holds"


def test_two_vivis_jam_under_112_not_192(tmp_path):
    """The figure the rule was first written from (two characters, 192) is the PLAYER's twice."""
    assert pairs(tmp_path, npc("a", 0, 0) + npc("b", 111, 0)) == [{"NPC 'a'", "NPC 'b'"}]
    assert pairs(tmp_path, npc("a", 0, 0) + npc("b", 112, 0), tag="edge") == [], "exactly the reach is clear"
    assert pairs(tmp_path, npc("a", 0, 0) + npc("b", 150, 0), tag="far") == []


def test_a_chest_and_the_player_take_more_room(tmp_path):
    chest = '[[chest]]\npos = [0, 0]\ngil = 5\nflag = 8720\n\n'
    assert pairs(tmp_path, chest + npc("a", 200, 0)) == [{"chest #0", "NPC 'a'"}], "56 + 160 = 216"
    assert pairs(tmp_path, chest, player='[player]\nspawn = [250, 0]\n\n', tag="p") == \
        [{"chest #0", "the player's spawn"}], "96 + 160 = 256"
    assert pairs(tmp_path, npc("a", 0, 0), player='[player]\nspawn = [140, 0]\n\n', tag="s") == \
        [{"NPC 'a'", "the player's spawn"}], "56 + 96 = 152"


# =========================================================================== never on the floor together
def test_opposite_gates_on_one_flag_never_stand_together(tmp_path):
    flag = '[[flag]]\nname = "met"\nindex = 8720\n\n'
    before, after = 'requires_flag_clear = "met"\n', 'requires_flag = "met"\n'
    assert pairs(tmp_path, flag + npc("a", 0, 0, before) + npc("b", 50, 0, after)) == [], "before/after pair"
    assert pairs(tmp_path, flag + npc("a", 0, 0, after) + npc("b", 50, 0, after), tag="same"), "both after"
    assert pairs(tmp_path, npc("a", 0, 0, "requires_flag = 8720\n") + npc("b", 50, 0, "requires_flag = 8721\n"),
                 tag="two"), "two different flags can both be set"
    assert pairs(tmp_path, flag + npc("a", 0, 0, after) + npc("b", 50, 0), tag="one") == \
        [{"NPC 'a'", "NPC 'b'"}], "a gate and no gate can be there together"


@pytest.mark.parametrize("other", [8720, "8720", "Met", " met "])
def test_a_name_and_its_number_are_one_flag_in_the_workspaces_raw_buffer(other):
    """The build resolves names (case and spacing aside) before the rule sees them; the Workspace's open
    buffer does not -- so the card and Check would disagree unless the rule matches them the same way."""
    raw = {"flag": [{"name": "met", "index": 8720}],
           "npc": [{"name": "a", "preset": "vivi", "pos": [0, 0], "requires_flag": "met"},
                   {"name": "b", "preset": "vivi", "pos": [50, 0], "requires_flag_clear": other}]}
    assert crowding.crowded(raw) == []


def test_beat_windows_that_never_meet_never_stand_together(tmp_path):
    early, late = 'scenario_max = 2000\n', 'scenario_min = 2000\n'
    assert pairs(tmp_path, npc("a", 0, 0, early) + npc("b", 50, 0, late)) == [], "half-open: [_, 2000) + [2000, _)"
    assert pairs(tmp_path, npc("a", 0, 0, early) + npc("b", 50, 0, 'scenario_min = 1999\n'), tag="ov"), \
        "overlapping windows meet at 1999"


def test_a_rotating_cast_on_one_spot_is_the_rotating_cast_lints(tmp_path):
    """Same spot + overlapping windows: _lint_rotating_cast says it, in its own words, once."""
    body = npc("a", 0, 0, 'scenario_max = 2001\n') + npc("b", 0, 0, 'scenario_min = 2000\n')
    lints = build.lint_logic(load(tmp_path, body))
    assert not [s for s in lints if "jam" in s], lints
    assert any("OVERLAPPING beat windows" in s for s in lints), lints


def test_the_players_placements_are_one_actor(tmp_path):
    player = ('[player]\nspawn = [0, 0]\n\n'
              '[[player.arrival]]\nentrance = 1\npos = [0, 0]\n\n'
              '[[player.arrival]]\nentrance = 2\npos = [40, 0]\n\n')
    assert pairs(tmp_path, "", player=player) == [], "the spawn and the arrivals are never all there"
    got = pairs(tmp_path, npc("a", 600, 100), player=player + '[[player.arrival]]\nentrance = 3\npos = [600, 0]\n\n',
                tag="arr")
    assert got == [{"NPC 'a'", "the player's arrival from entrance 3"}]


def test_a_hidden_companion_is_not_there_when_the_player_is_placed(tmp_path):
    spawn = '[player]\nspawn = [0, 0]\n[[player.arrival]]\nentrance = 1\npos = [0, -900]\nface = 0\n\n'
    for z in (90, -850):                                       # on the spawn; on the arrival
        assert pairs(tmp_path, npc("Freya", 0, z), player=spawn) != []
        assert pairs(tmp_path, npc("Freya", 0, z, "hidden = true"), player=spawn) == []
    # a scene can show it where it stands, so against anything else that stands there it still counts
    assert pairs(tmp_path, npc("Freya", 0, 600, "hidden = true") + npc("B", 80, 600), player=spawn) == [{"NPC 'Freya'", "NPC 'B'"}]


def test_what_takes_no_room_is_left_out(tmp_path):
    held = '[[prop]]\nprop = "barrel"\nattach_to = "a"\npos = [0, 0]\n\n'
    through = '[[prop]]\nprop = "barrel"\ncollision = false\npos = [10, 0]\n\n'
    assert pairs(tmp_path, npc("a", 0, 0) + held + through) == [], "a held prop and a walk-through prop"
    pooled = ('[behavior]\n[[behavior.unit]]\nnpc = "ghost"\npooled = true\n'
              '[[behavior.unit.branch]]\nwhen = [{ flag = "kill" }]\ndo = { die = true }\n\n')
    raw = {"npc": [{"name": "a", "preset": "vivi", "pos": [0, 0]}, {"name": "ghost", "preset": "vivi", "pos": [0, 0]}],
           "behavior": {"unit": [{"npc": "ghost", "pooled": True}]}}
    assert crowding.crowded(raw) == [], "a pooled unit is not on the floor until it is spawned"
    raw["behavior"]["unit"][0]["pooled"] = False
    assert len(crowding.crowded(raw)) == 1, "...and an ordinary unit is"
    assert pooled                                       # (the toml shape the raw above stands for)


def test_the_blender_scene_moves_an_npc_as_the_build_merges_it():
    raw = {"npc": [{"name": "a", "preset": "vivi", "pos": [0, 0]}, {"name": "b", "preset": "vivi", "pos": [900, 0]}]}
    assert crowding.crowded(raw) == []
    got = crowding.crowded(raw, {("npc", "b"): [60, 0]})
    assert [(c.a.label, c.b.label, round(c.apart)) for c in got] == [("NPC 'a'", "NPC 'b'", 60)]


# =========================================================================== Check says it
def test_check_reports_each_pair_in_the_rules_own_words(tmp_path):
    proj = load(tmp_path, npc("a", 0, 0) + npc("b", 80, 0))
    lints = build.lint_logic(proj)
    want = [crowding.lint_words(c) for c in crowding.crowded(proj.raw)]
    assert len(want) == 1 and want[0] in lints, lints
    assert "80 apart where they need 112" in want[0]


def test_the_identity_lookup_names_the_other_row():
    raw = {"npc": [{"name": "a", "preset": "vivi", "pos": [0, 0]}, {"name": "b", "preset": "vivi", "pos": [60, 0]}]}
    (c,) = crowding.crowded(raw)
    assert c.other(raw["npc"][0]).label == "NPC 'b'" and c.other(raw["npc"][1]).label == "NPC 'a'"
    assert c.other({"name": "a", "preset": "vivi", "pos": [0, 0]}) is None, "an equal dict is not the row"


@pytest.mark.parametrize("apart", [0.0, 55.9, 111.9])
def test_the_pairs_are_ordered_tightest_first(apart):
    raw = {"npc": [{"name": "a", "preset": "vivi", "pos": [0, 0]}, {"name": "b", "preset": "vivi", "pos": [apart, 0]},
                   {"name": "c", "preset": "vivi", "pos": [1000, 0]}, {"name": "d", "preset": "vivi", "pos": [1100, 0]}]}
    got = crowding.crowded(raw)
    assert [c.apart / c.need for c in got] == sorted(c.apart / c.need for c in got)
    assert math.isclose(got[0].apart, apart) or got[0].apart < apart


def test_every_field_in_the_repo_is_clean_but_the_hub(tmp_path):
    """CALIBRATION on the repo's own 99 fields: only the World Hub's Stiltzkin, 76 from the spawn, is
    flagged. A rule that lit up the bundled examples would be a rule nobody reads. (`.harness-runs` holds
    ARCHIVED copies of whole checkouts -- in the main repo 28 more World Hubs, which are not the repo's
    own fields and turned this red there only.)"""
    root = Path(__file__).resolve().parents[2]
    hits = []
    for p in sorted(root.rglob("*.field.toml")):
        if {".claude", ".harness-runs", "node_modules", "scroll_out"} & set(p.relative_to(root).parts):
            continue
        try:
            proj = build.FieldProject.load(p)
        except Exception:                               # noqa: BLE001 -- a campaign member needs its plan
            continue
        hits += [(p.name, c.a.label, c.b.label) for c in crowding.crowded(proj.raw, base=proj.base_dir)]
    assert hits == [("hub.field.toml", "NPC 'Stiltzkin'", "the player's spawn")], hits


# =========================================================================== the donor's own: carried [[object]]
def _carried_bin(path, coll=20):
    """A carried entry's blob whose init (tag 0) sizes it ``SetObjectLogicalSize(1, coll, 30)`` -- after a
    first, different size, so the LAST one in the init is the one that counts."""
    from ff9mapkit.content import region
    from ff9mapkit.eb import opcodes
    body = opcodes.encode(0x4B, 14, 14, 22) + opcodes.encode(0x4B, 1, coll, 30)
    path.write_bytes(region.pack_entry_funcs([(0, body)], entry_type=2))
    return path.name


def _carried(ref, x, z, kind="npc", idx=5):
    return {"bin": ref, "kind": kind, "donor_idx": idx, "instances": [{"arg": 0, "x": x, "z": z}]}


def test_a_carried_object_stands_where_the_import_recorded_it_at_its_scripts_own_size(tmp_path):
    raw = {"object": [_carried(_carried_bin(tmp_path / "a.bin"), 100, 200),
                      {"bin": "none.bin", "kind": "npc", "instances": [{"arg": 0}]},    # no spot recorded
                      _carried("a.bin", 0, 0, kind="ladder")]}                         # not a solid kind
    (s,) = [s for s in crowding.standers(raw, base=tmp_path) if s.stock]
    assert s.key == "object:0" and s.xz == (100.0, 200.0) and s.label == "the donor's NPC (entry 5)"
    assert s.reach == 80.0, "4 x the collRad of the LAST SetObjectLogicalSize in its init"
    (s2,) = [s for s in crowding.standers(raw) if s.stock]
    assert s2.reach == 56.0, "no folder named: the common size, not a guess at a file"


def test_a_carried_script_outside_the_fields_folder_is_never_read(tmp_path):
    inside = tmp_path / "field"
    inside.mkdir()
    _carried_bin(tmp_path / "outside.bin", coll=40)
    raw = {"object": [_carried("../outside.bin", 0, 0)]}
    (s,) = crowding.standers(raw, base=inside)
    assert s.reach == 56.0, "the build's containment rule: a ref that climbs out is not read"


def test_the_donors_own_count_against_the_author_but_never_against_each_other(tmp_path):
    ref = _carried_bin(tmp_path / "a.bin")
    raw = {"object": [_carried(ref, 0, 0, idx=5), _carried(ref, 60, 0, idx=6)],       # the donor's own pair
           "npc": [{"name": "mine", "preset": "vivi", "pos": [0, 120]}]}            # 120 < 80 + 56
    got = [{c.a.label, c.b.label} for c in crowding.crowded(raw, base=tmp_path)]
    assert {"NPC 'mine'", "the donor's NPC (entry 5)"} in got
    assert {"the donor's NPC (entry 5)", "the donor's NPC (entry 6)"} not in got, "the donor's layout"


def test_check_reads_the_carried_scripts_from_the_fields_own_folder():
    """Every caller names the field's folder, so the room's rings, the Behavior drag guide and Check judge a
    carried NPC at ONE size -- its own script's."""
    import inspect
    pytest.importorskip("PySide6")
    from ff9mapkit.workspace import behaviordoc, shell
    assert "crowded(raw, base=project.base_dir)" in inspect.getsource(build._lint_logic)
    assert "self._member_dir(member)" in inspect.getsource(shell.Workspace._crowds)
    assert "self._member_dir(member)" in inspect.getsource(shell.Workspace._feed_room_map)
    assert "Path(self._path).parent" in inspect.getsource(behaviordoc.BehaviorDoc._render)
