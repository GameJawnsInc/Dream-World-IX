"""Tests for P2 (campaign.py + the extract.py id_remap retarget).

The pure tests need no game: the retarget is exercised by monkeypatching eventscan.scan_content; id/name
assignment uses the STATIC field table (extract.ID_TO_FBG, baked from Memoria source -- no p0data); TOML
validity is checked with tomllib. A final real-bytes test forks the actual Ice Cavern and is skipped when
the FF9 install / UnityPy is absent."""

import shutil
import tomllib
from collections import OrderedDict
from pathlib import Path

import pytest

from ff9mapkit import campaign, chain, extract


def test_remap_text_blocks_disjoint_window_preserves_sharing():
    """JOURNEY cure: distinct donor blocks -> a packed custom window; members that SHARE a block stay shared
    (remapped together); each field is marked for MesDB registration (build_mod emits its MessageFile line)."""
    class _P:                                       # a minimal FieldProject stand-in (text_block + raw['field'])
        def __init__(self, b): self.raw = {"field": {"text_block": b}}
        @property
        def text_block(self): return int(self.raw["field"].get("text_block", 1073))
    a, b, c = _P(2), _P(2), _P(3)                   # a + b share donor block 2; c is on block 3
    remap = campaign._remap_text_blocks([a, b, c], 20000)
    assert remap == {2: 20000, 3: 20001}            # distinct originals -> packed window
    assert a.text_block == 20000 and b.text_block == 20000 and c.text_block == 20001   # sharing preserved
    assert all(p.raw["field"]["register_text_block"] for p in (a, b, c))


# ---- retarget logic (monkeypatched scan_content, no game) -------------------------------
def _fake_content(gateways, encounter=None):
    return {"gateways": gateways, "music": None, "encounter": encounter,
            "control_direction": None, "ladders": []}


def test_imported_content_retarget(monkeypatch):
    Z, Z2 = [[0, 0], [1, 0], [1, 1], [0, 1]], [[5, 0], [6, 0], [6, 1], [5, 1]]      # two doorways (one spot with
    gws = [{"to": 301, "entrance": 1, "zone": Z}, {"to": 999, "entrance": 2, "zone": Z2}]   # two exits: test_gateway_later)
    # encounter scene 301 == a field id on purpose: must NOT be retargeted (it's a battle scene)
    monkeypatch.setattr(extract.eventscan, "scan_content",
                        lambda eb: _fake_content(gws, encounter={"scenes": [301, 301, 301, 301], "freq": 40}))

    blocks, _cd, summ = extract._imported_content_toml(b"EVxx", id_remap={301: 6001})
    assert "to = 6001" in blocks                       # in-chain retargeted 301 -> 6001
    assert "# SEAM (out-of-chain): real field 999" in blocks
    assert "\nto = 999" not in blocks                  # 999 only appears commented (# to = 999)
    assert "scene = 301" in blocks                     # battle scene id left ALONE
    assert summ["gateways_retargeted"] == 1 and summ["gateways_seamed"] == 1

    live, _c, s2 = extract._imported_content_toml(b"EVxx", id_remap={301: 6001}, live_seams=True)
    assert "SEAM (live)" in live and "\nto = 999" in live   # live door kept

    plain, _c, s0 = extract._imported_content_toml(b"EVxx")  # id_remap=None -> unchanged behavior
    assert "to = 301" in plain and "to = 999" in plain
    assert s0["gateways_retargeted"] == 0 and s0["gateways_seamed"] == 0


# ---- a synthetic walk over REAL Ice Cavern ids (in the static table; no game) ------------
def _synthetic_result():
    Z = [[0, 0], [1, 0], [1, 1], [0, 1]]
    Z2 = [[5, 5], [6, 5], [6, 6], [5, 6]]

    def node(zone, edges, wm=None):
        return {"zone": zone, "found": True, "edges": edges, "overworld_exits": wm or [],
                "encounter": None, "music": None, "hop": 0}

    nodes = OrderedDict()
    nodes[300] = node("iccv", [{"to": 301, "kind": chain.WALK_IN, "entrance": 0, "zone": Z,
                                "story_conditional": False}], wm=[9000])
    nodes[301] = node("iccv", [
        {"to": 300, "kind": chain.WALK_IN, "entrance": 1, "zone": Z, "story_conditional": False},
        {"to": 302, "kind": chain.WALK_IN, "entrance": 1, "zone": Z2, "story_conditional": True},   # stacked
        {"to": 303, "kind": chain.WALK_IN, "entrance": 1, "zone": Z2, "story_conditional": True}])
    nodes[302] = node("iccv", [{"to": 301, "kind": chain.WALK_IN, "entrance": 2, "zone": Z,
                                "story_conditional": False}])
    nodes[303] = node("iccv", [{"to": 301, "kind": chain.WALK_IN, "entrance": 3, "zone": Z,
                                "story_conditional": False}])
    return chain.GraphResult(
        nodes=nodes, portals=[],
        seams=[{"from": 302, "to": 652, "entrance": 99, "trigger": "cutscene-loop", "to_zone": "kuin"}],
        unforkable=[{"from": 300, "to": 108}], seeds=[300], allowed_zones={"iccv"},
        truncated=False, remaining=0,
        bounds={"max_hops": 20, "max_fields": 25, "zones": ["iccv"], "follow_scripted": False,
                "stop_at_zone_boundary": True})


def test_member_name_rule():
    taken = set()
    assert campaign.member_name("fbg_n05_iccv_map085_ic_ent_0", 0, taken) == "IC_ENT"
    assert campaign.member_name("fbg_n06_vgdl_map097_dl_viw_0", 1, taken) == "DL_VIW"
    # collision -> zone-prefixed
    n1 = campaign.member_name("fbg_n05_iccv_map085_ic_ent_0", 2, taken)
    assert n1 != "IC_ENT" and n1 not in (set() | {"IC_ENT", "DL_VIW"})


def test_member_name_prefix_namespaces_globally():
    # --name-prefix makes the deployed FBG/EVT name globally unique (cross-worktree collision fix). The prefix
    # is normalized (uppercased, trailing _ stripped) and byte-identical to the base when empty.
    assert campaign.member_name("fbg_n06_vgdl_map102_dl_inn_1", 0, set()) == "DL_INN"  # no prefix unchanged
    assert campaign.member_name("fbg_n06_vgdl_map102_dl_inn_1", 0, set(), "DC") == "DC_DL_INN"
    assert campaign.member_name("fbg_n06_vgdl_map102_dl_inn_1", 0, set(), "dc_") == "DC_DL_INN"
    # assign_ids threads the prefix to every member
    _, _, name_of = campaign.assign_ids(_synthetic_result(), id_base=4100, name_prefix="DC")
    assert all(n.startswith("DC_") for n in name_of.values())


def test_assign_ids_contiguous_and_named():
    members_ids, new_id, name_of = campaign.assign_ids(_synthetic_result(), id_base=6000)
    assert members_ids == [300, 301, 302, 303]
    assert new_id == {300: 6000, 301: 6001, 302: 6002, 303: 6003}
    assert all(v >= 4000 for v in new_id.values()) and len(set(new_id.values())) == 4
    assert name_of[300] == "IC_ENT" and name_of[303] == "IC_JMP"


def test_assign_ids_fresh_matches_legacy():
    # prior=None / {} reproduces the original index-based allocation byte-for-byte (no behavior change on a
    # first fork).
    a = campaign.assign_ids(_synthetic_result(), id_base=6000)
    b = campaign.assign_ids(_synthetic_result(), id_base=6000, prior=None)
    c = campaign.assign_ids(_synthetic_result(), id_base=6000, prior={})
    assert a[1] == b[1] == c[1] == {300: 6000, 301: 6001, 302: 6002, 303: 6003}
    assert a[2] == b[2] == c[2]


def test_assign_ids_stable_reuses_prior_and_appends_above_max():
    # STABLE-ID re-fork: a re-discovered donor keeps its exact prior id+name; a net-new donor appends ABOVE
    # every prior id -- INCLUDING an unseen hand-appended one (6010) the walk doesn't rediscover -- so a stale
    # save can never land on the wrong field.
    prior = {300: (6000, "IC_ENT"), 301: (6001, "IC_STP"), 999: (6010, "OOB_DCK")}
    members_ids, new_id, name_of = campaign.assign_ids(_synthetic_result(), id_base=6000, prior=prior)
    assert members_ids == [300, 301, 302, 303]
    assert new_id[300] == 6000 and new_id[301] == 6001                  # frozen ids
    assert name_of[300] == "IC_ENT" and name_of[301] == "IC_STP"        # prior names reused verbatim
    assert new_id[302] == 6011 and new_id[303] == 6012                  # appended above max prior id (6010)
    assert 6010 not in new_id.values()                                 # never reuses a prior (even unseen) id
    assert len(set(new_id.values())) == 4


def test_assign_ids_reserved_protects_sourceless_prior_id():
    # a source-less prior member (a blank-room/logic member with no real donor) isn't in `prior`, but its id
    # must still be protected from reuse by a net-new donor -- passed via reserved_ids.
    prior = {300: (6000, "IC_ENT")}                 # one real donor frozen
    reserved = {6000, 6001}                          # 6001 = a source-less prior member's id (not in `prior`)
    _, new_id, _ = campaign.assign_ids(_synthetic_result(), id_base=6000, prior=prior, reserved_ids=reserved)
    assert new_id[300] == 6000                       # frozen
    assert 6001 not in new_id.values()               # the reserved source-less id is never re-allocated
    assert sorted(v for k, v in new_id.items() if k != 300) == [6002, 6003, 6004]   # net-new above max reserved


def test_assign_ids_new_name_disambiguates_against_prior():
    # a net-new member whose natural name was already claimed by a prior member must disambiguate (the `taken`
    # set is seeded with every prior name) -- else two members collide on the deployed FBG/EVT token.
    _, _, base = campaign.assign_ids(_synthetic_result(), id_base=6000)
    nat302 = base[302]
    prior = {300: (6000, nat302)}                                       # prior already holds 302's natural name
    _, _, name_of = campaign.assign_ids(_synthetic_result(), id_base=6000, prior=prior)
    assert name_of[300] == nat302
    assert name_of[302] != nat302
    assert len(set(name_of.values())) == 4


def test_collect_edges_and_seams():
    r = _synthetic_result()
    members_ids, new_id, name_of = campaign.assign_ids(r, id_base=6000)
    edges, seams = campaign._collect_edges_seams(r, members_ids, new_id, name_of)
    pairs = {(e["frm"], e["to"]) for e in edges}
    assert ("IC_ENT", "IC_STP") in pairs and ("IC_STP", "IC_TER") in pairs
    # the two stacked same-zone exits are flagged story-conditional
    sc = {(e["frm"], e["to"]) for e in edges if e["story_conditional"]}
    assert sc == {("IC_STP", "IC_TER"), ("IC_STP", "IC_JMP")}
    kinds = {s["kind"] for s in seams}
    assert {"scripted", "overworld", "menu"} <= kinds
    assert any(s["kind"] == "overworld" and s["to_real"] == "WORLDMAP" for s in seams)
    assert any(s["kind"] == "scripted" and s["to_real"] == 652 for s in seams)


def test_render_is_valid_toml():
    r = _synthetic_result()
    members_ids, new_id, name_of = campaign.assign_ids(r, id_base=6000)
    edges, seams = campaign._collect_edges_seams(r, members_ids, new_id, name_of)
    members = [campaign.Member(rid, new_id[rid], name_of[rid], "editable", 5, extract.ID_TO_FBG[rid],
                               f"{name_of[rid]}/{name_of[rid]}.field.toml", True) for rid in members_ids]
    plan = campaign.CampaignPlan(name="ICE", mod_folder="FF9CustomMap-ow", id_base=6000, flag_base=campaign.FIRST_SAFE_FLAG,
                                 flags_per_field=64, entry_name=name_of[members_ids[0]], entry_entrance=0,
                                 members=members, edges=edges, seams=seams)
    d = tomllib.loads(campaign.render_campaign_toml(plan))     # must parse
    assert d["campaign"]["id_base"] == 6000 and d["campaign"]["entry_field"] == "IC_ENT"
    assert [f["id"] for f in d["field"]] == [6000, 6001, 6002, 6003]
    names = {f["name"] for f in d["field"]}
    for e in d["edge"]:                                        # every edge resolves to a member name
        assert e["from"] in names and e["to"] in names
    assert not any(e["to"] in {"300", "301", "302", "303"} for e in d["edge"])   # never a raw real id
    assert {s["kind"] for s in d["seam"]} >= {"scripted", "overworld", "menu"}


# ---- real-bytes: fork the actual Ice Cavern (skip without the game) ----------------------
def _game_ready():
    try:
        import UnityPy  # noqa: F401
        from ff9mapkit import config
        return (config.find_game_path(None) / "StreamingAssets").is_dir()
    except Exception:
        return False


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_real_ice_cavern_campaign(tmp_path):
    from ff9mapkit import eventscan
    bundle = extract.EventBundle()

    def zone_fn(fid):
        return chain.zone_label(extract.ID_TO_FBG.get(int(fid)))

    def scan_fn(fid):
        eb = bundle.eb_for_id(fid)
        if eb is None:
            return {"found": False}
        w = eventscan.scan_all_warps(eb)
        edges = [{"to": g["to"], "kind": chain.WALK_IN, "entrance": g["entrance"], "zone": g["zone"],
                  "story_conditional": g["story_conditional"]} for g in w["walk_in"]]
        edges += [{"to": s["to"], "kind": chain.SCRIPTED, "entrance": s["entrance"],
                   "trigger": s["trigger"]} for s in w["scripted"]]
        return {"found": True, "edges": edges, "overworld_exits": w["overworld_exits"],
                "encounter": eventscan.scan_encounter(eb), "music": eventscan.scan_music(eb)}

    result = chain.walk(300, scan_fn, zone_fn,
                        forkable_fn=lambda f: int(f) in extract.ID_TO_FBG, zones=["iccv", "vgdl"])
    plan = campaign.write_campaign(result, tmp_path, id_base=6000, name="ICE_CAVERN",
                                   mod_folder="FF9CustomMap-ow")
    d = tomllib.loads((tmp_path / "campaign.toml").read_text(encoding="utf-8"))

    assert len(d["field"]) == 13
    assert [f["id"] for f in d["field"]] == list(range(6000, 6013))
    assert [f["source"] for f in d["field"]] == list(range(300, 313))
    assert d["campaign"]["entry_field"] == "IC_ENT"
    names = {f["name"] for f in d["field"]}
    for e in d["edge"]:
        assert e["from"] in names and e["to"] in names
    # every member toml's live gateway points at a 6000-band id (the retarget invariant)
    member_ids = {f["id"] for f in d["field"]}
    for f in d["field"]:
        text = (tmp_path / f["toml"]).read_text(encoding="utf-8")
        for line in text.splitlines():
            ls = line.strip()
            if ls.startswith("to =") and not ls.startswith("#"):
                assert int(ls.split("=", 1)[1].strip()) in member_ids
    # IC_WAF (308) has no walk-in gateway -> a scripted seam, not an edge
    assert any(s["kind"] == "scripted" for s in d["seam"])
    # all 13 are area<10 -> NATIVE fork (own atlas+.bgs, no .bgx; seamless, no in-game export needed)
    assert all(f["mode"] == "native" for f in d["field"])
    assert not any(f.get("needs_export") for f in d["field"])   # native ships bundle/mod art -> no stubs


def _ice_walk():
    from ff9mapkit import eventscan
    bundle = extract.EventBundle()

    def scan_fn(fid):
        eb = bundle.eb_for_id(fid)
        if eb is None:
            return {"found": False}
        w = eventscan.scan_all_warps(eb)
        edges = [{"to": g["to"], "kind": chain.WALK_IN, "entrance": g["entrance"], "zone": g["zone"],
                  "story_conditional": g["story_conditional"]} for g in w["walk_in"]]
        edges += [{"to": s["to"], "kind": chain.SCRIPTED, "entrance": s["entrance"],
                   "trigger": s["trigger"]} for s in w["scripted"]]
        return {"found": True, "edges": edges, "overworld_exits": w["overworld_exits"],
                "encounter": eventscan.scan_encounter(eb), "music": eventscan.scan_music(eb)}

    return chain.walk(300, scan_fn, lambda fid: chain.zone_label(extract.ID_TO_FBG.get(int(fid))),
                      forkable_fn=lambda f: int(f) in extract.ID_TO_FBG, zones=["iccv", "vgdl"])


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_write_campaign_stable_reuse_append_and_carry(tmp_path):
    # Re-fork on top of an existing campaign: re-discovered donors keep their ids (saves survive), a prior
    # member the walk doesn't re-discover (a hand-appended out-of-band fork) is CARRIED at its id, and net-new
    # donors append ABOVE every prior id. Members are emitted id-sorted (so flag windows stay position-stable).
    result = _ice_walk()
    # VERBATIM (the real fork mode): exercises the edge-synth that crashed on a carried Field() destination.
    plan1 = campaign.write_campaign(result, tmp_path, id_base=6000, name="ICE", mod_folder="FF9CustomMap-ow",
                                    verbatim=True)
    ids1 = {m.real_id: m.new_id for m in plan1.members}

    # A synthetic prior: freeze two real donors at their fork-1 ids + a HAND-APPENDED out-of-band member (real
    # id 506, fork 6500) whose dir exists on disk but the walk never visits (mirrors the cargo-deck 506 fix).
    oob = tmp_path / "OOB_DCK"
    oob.mkdir()
    (oob / "OOB_DCK.field.toml").write_text("[field]\nid = 6500\n", encoding="utf-8")
    blank = tmp_path / "BLANK_RM"          # a SOURCE-LESS prior member (real_id 0) -- must still be protected+carried
    blank.mkdir()
    (blank / "BLANK_RM.field.toml").write_text("[field]\nid = 6499\n", encoding="utf-8")
    # A carried member that a RE-FORKED verbatim member warps to: Ice Cavern 306 has Field(652), and 652 (kuin)
    # is out-of-zone so it's carried -> the edge-synth must resolve name_of[652] (regressions the KeyError where a
    # carried id was in new_id but not name_of).
    kuin = tmp_path / "KUIN_X"
    kuin.mkdir()
    (kuin / "KUIN_X.field.toml").write_text("[field]\nid = 6498\n", encoding="utf-8")
    prior = campaign.CampaignPlan(
        name="ICE", mod_folder="FF9CustomMap-ow", id_base=6000, flag_base=campaign.FIRST_SAFE_FLAG,
        flags_per_field=64, entry_name="IC_ENT", entry_entrance=0,
        members=[campaign.Member(300, ids1[300], "IC_ENT", "native", 0, "", "IC_ENT/IC_ENT.field.toml", False),
                 campaign.Member(301, ids1[301], "IC_STP", "native", 0, "", "IC_STP/IC_STP.field.toml", False),
                 campaign.Member(506, 6500, "OOB_DCK", "native", 0, "", "OOB_DCK/OOB_DCK.field.toml", False),
                 campaign.Member(652, 6498, "KUIN_X", "native", 0, "", "KUIN_X/KUIN_X.field.toml", False),
                 campaign.Member(0, 6499, "BLANK_RM", "editable", 0, "", "BLANK_RM/BLANK_RM.field.toml", False)])

    plan2 = campaign.write_campaign(result, tmp_path, id_base=6000, name="ICE",
                                    mod_folder="FF9CustomMap-ow", verbatim=True, prior_plan=prior)
    ids2 = {m.real_id: m.new_id for m in plan2.members}
    assert ids2[300] == ids1[300] and ids2[301] == ids1[301]    # frozen -> in-fork saves survive
    assert ids2[506] == 6500 and "OOB_DCK" in plan2.carried     # the out-of-band fork carried, not dropped
    assert "BLANK_RM" in plan2.carried                          # the SOURCE-LESS prior member carried too
    assert "KUIN_X" in plan2.carried                            # the warped-to carried member (306->Field(652))
    assert any(e["to"] == "KUIN_X" for e in plan2.edges)        # edge-synth resolved name_of[652] (no KeyError)
    assert plan2.entry_name == "IC_ENT"                         # prior entry preserved
    carried_reals = (506, 652)                                  # carried prior members (+ source-less real_id 0)
    newd = [m for m in plan2.members if m.real_id and m.real_id not in (300, 301, *carried_reals)]
    assert newd and all(m.new_id > 6500 for m in newd)          # net-new donors append above EVERY prior id (incl 6499)
    assert {6498, 6499, 6500}.isdisjoint(m.new_id for m in newd)  # carried/source-less ids reserved, never reused
    assert [m.new_id for m in plan2.members] == sorted(m.new_id for m in plan2.members)   # id-sorted
    assert len({m.new_id for m in plan2.members}) == len(plan2.members)                   # all distinct
    # the carried members are in the written manifest at their frozen ids
    d2 = tomllib.loads((tmp_path / "campaign.toml").read_text(encoding="utf-8"))
    carried = next(f for f in d2["field"] if f["source"] == 506)
    assert carried["id"] == 6500 and carried["name"] == "OOB_DCK"
    assert any(f["name"] == "BLANK_RM" and f["id"] == 6499 for f in d2["field"])


# ---- P3: load_campaign + build_campaign -------------------------------------------------
def test_load_campaign_round_trips(tmp_path):
    r = _synthetic_result()
    members_ids, new_id, name_of = campaign.assign_ids(r, id_base=6000)
    edges, seams = campaign._collect_edges_seams(r, members_ids, new_id, name_of)
    members = [campaign.Member(rid, new_id[rid], name_of[rid], "editable", 5, extract.ID_TO_FBG[rid],
                               f"{name_of[rid]}/{name_of[rid]}.field.toml", rid == 300) for rid in members_ids]
    plan = campaign.CampaignPlan(name="ICE", mod_folder="FF9CustomMap-ow", id_base=6000, flag_base=campaign.FIRST_SAFE_FLAG,
                                 flags_per_field=64, entry_name="IC_ENT", entry_entrance=0,
                                 members=members, edges=edges, seams=seams)
    p = tmp_path / "campaign.toml"
    p.write_text(campaign.render_campaign_toml(plan), encoding="utf-8")

    loaded = campaign.load_campaign(p)
    assert loaded.name == "ICE" and loaded.mod_folder == "FF9CustomMap-ow"
    assert loaded.id_base == 6000 and loaded.entry_name == "IC_ENT"
    assert [m.new_id for m in loaded.members] == [6000, 6001, 6002, 6003]
    assert [m.name for m in loaded.members] == ["IC_ENT", "IC_STP", "IC_TER", "IC_JMP"]
    assert all(m.mode == "editable" for m in loaded.members)
    assert loaded.members[0].needs_export and not any(m.needs_export for m in loaded.members[1:])
    assert sum(1 for e in loaded.edges if e["story_conditional"]) == 2     # the 307-style stacked pair
    assert seams and all("frm" in s for s in loaded.seams)                 # seams normalized like edges
    g = campaign.campaign_graph(loaded)                                    # graph sees the loaded seams
    assert sum(len(n.seams) for n in g.nodes) == len(loaded.seams)         # (none dropped on the 'from' key)


def _plan_with_ids(ids):
    members = [campaign.Member(0, i, f"F{i}", "borrow", 11, "", f"F{i}/F{i}.field.toml", False) for i in ids]
    return campaign.CampaignPlan(name="X", mod_folder="M", id_base=4000, flag_base=campaign.FIRST_SAFE_FLAG, flags_per_field=64,
                                 entry_name="A", entry_entrance=0, members=members)


def test_validate_ids_refuses_the_engine_reserved_world_hole():
    """EventDB[9000..9012] are the world-state dispatchers (EVT_WORLD_WORLD00..12), so a FieldScene there
    clobbers the world scripts. The journey tier, the floorplan pre-flight and reid all guarded this --
    the CAMPAIGN lane, which every one of them ultimately builds through, did not."""
    for band in ([9000], [9012], [8999, 9005]):
        with pytest.raises(campaign.CampaignError, match="world-map hole"):
            campaign.validate_ids(_plan_with_ids(band))
    campaign.validate_ids(_plan_with_ids([8999, 9013]))           # either side of the hole is fine


def test_no_room_gets_the_id_the_engine_plays_its_ending_for(tmp_path):
    """HonoluluFieldMain compares every field jump with 16000 (FLDSCRPT_EVTNO_ENDING) before it looks for a room, and
    plays the ending on a match. A room at 16000 built and installed like any other."""
    with pytest.raises(campaign.CampaignError, match="the game's ending"):
        campaign.validate_ids(_plan_with_ids([15999, 16000]))
    # an added room steps over the ids the engine keeps, instead of taking one the build refuses
    assert campaign._next_member_id(_plan_with_ids([15999])) == 16001
    assert campaign._next_member_id(_plan_with_ids([8999])) == 9013
    # and a finished field cannot bring one in
    plan = campaign.new_campaign("C", "FF9CustomMap-c", tmp_path / "c", id_base=6000)
    for fid, why in ((16000, "the game's ending"), (9004, "world-map hole")):
        p = tmp_path / f"R{fid}" / f"R{fid}.field.toml"
        p.parent.mkdir()
        p.write_text(f'[field]\nid = {fid}\nname = "R{fid}"\narea = 11\n', encoding="utf-8")
        with pytest.raises(campaign.CampaignError, match=why):
            campaign.add_existing_field(plan, tmp_path / "c", p)
    assert not (tmp_path / "c" / "R16000").exists()                # refused before anything is copied


def test_a_fork_past_the_engines_ids_steps_over_them():
    from types import SimpleNamespace
    from ff9mapkit import extract
    reals = [i for i in sorted(extract.ID_TO_FBG)][:4]
    walk = SimpleNamespace(nodes={r: {"found": True} for r in reals})
    _members, new_id, _names = campaign.assign_ids(walk, id_base=15998)
    assert [new_id[r] for r in reals] == [15998, 15999, 16001, 16002]


def test_validate_ids():
    campaign.validate_ids(_plan_with_ids([6000, 6001, 6002]))            # ok
    for bad in ([6000, 6000], [3999], [40000], []):
        with pytest.raises(campaign.CampaignError):
            campaign.validate_ids(_plan_with_ids(bad))


# ---- P5: campaign lint -------------------------------------------------------------------
def _lint_plan(tmp_path, *, members=None, edges=None, seams=None, entry="A", member_content=None):
    members = members if members is not None else [
        campaign.Member(300, 6000, "A", "borrow", 11, "", "A/A.field.toml", False),
        campaign.Member(301, 6001, "B", "borrow", 11, "", "B/B.field.toml", False)]
    plan = campaign.CampaignPlan(name="C", mod_folder="M", id_base=6000, flag_base=campaign.FIRST_SAFE_FLAG,
                                 flags_per_field=64, entry_name=entry, entry_entrance=0,
                                 members=members, edges=edges or [], seams=seams or [])
    for m in members:                                      # materialize minimal member field.tomls
        d = tmp_path / m.name
        d.mkdir(parents=True, exist_ok=True)
        extra = (member_content or {}).get(m.name, "")
        (d / f"{m.name}.field.toml").write_text(
            f'[field]\nid = {m.new_id}\nname = "{m.name}"\narea = 11\n{extra}', encoding="utf-8")
    return plan


def test_a_freshly_built_campaign_verifies_clean(tmp_path):
    """★ THE GATE CAUGHT ITS OWN AUTHOR. build_mod finalizes the content digest when IT finishes, and
    build_campaign then writes ForkDonorPatch.txt into the same dist -- so the digest described a folder
    that no longer existed and a BRAND-NEW build reported drift. A drift check that cries wolf on a fresh
    build is one nobody believes, which makes it worse than none."""
    pytest.importorskip("ff9mapkit.build")
    from ff9mapkit import stamp
    ember = Path(__file__).resolve().parents[2] / "examples" / "stolen-ember"
    if not (ember / "campaign.toml").is_file():
        pytest.skip("stolen-ember example not present")
    # A tracked checkout ships only the authored tomls: the example's fork sidecars (camera.bgx /
    # walkmesh.bgi / TRAIL's native scene) are SE-derived, gitignored, and NOT produced by
    # extract-templates -- so a fresh clone/worktree cannot build the example at all. Skip LOUDLY,
    # naming the one command that materializes them (extract-templates also runs it in a checkout).
    missing = campaign.missing_assets(campaign.load_campaign(ember / "campaign.toml"), ember)
    if missing:
        pytest.skip(f"stolen-ember's SE-derived sidecars are not materialized in this checkout "
                    f"(gitignored; extract-templates alone does not produce them): missing {missing}. "
                    f"Regenerate from your own install:  py -m ff9mapkit fetch-assets {ember / 'campaign.toml'}")
    work = tmp_path / "se"
    shutil.copytree(ember, work)
    out = tmp_path / "dist"
    campaign.build_campaign(work / "campaign.toml", out=out)
    assert (out / "ForkDonorPatch.txt").is_file(), "fixture must exercise the post-build write"
    rep = stamp.verify(out)
    assert rep.clean, rep.render()


def _sidecars(plan, root, *names):
    for m in plan.members:
        for n in names:
            (root / m.name / n).write_bytes(b"SE")


def test_missing_assets_requires_the_mapconfig_a_member_toml_declares(tmp_path):
    # Both fork writers emit `[field] mapconfig = "mapconfig.bytes"`, and validate() refuses a build whose
    # MCF is absent -- so a member whose art is present but whose MCF is not must be reported, or
    # fetch_assets (which skips a member whose required set is complete) never restores it. A member forked
    # before the writer emitted the key reads no MCF and must NOT be asked for one.
    plan = _lint_plan(tmp_path, member_content={"A": 'mapconfig = "mapconfig.bytes"\n'})
    _sidecars(plan, tmp_path, "camera.bgx", "walkmesh.bgi")
    assert campaign.missing_assets(plan, tmp_path) == {"A": ["mapconfig.bytes"]}
    (tmp_path / "A" / "mapconfig.bytes").write_bytes(b"MCF")
    assert campaign.missing_assets(plan, tmp_path) == {}


def test_missing_assets_mapconfig_on_native_and_verbatim_members(tmp_path):
    members = [campaign.Member(300, 6000, "A", "native", 1, "", "A/A.field.toml", False)]
    plan = _lint_plan(tmp_path, members=members, member_content={"A": 'mapconfig = "mapconfig.bytes"\n'})
    _sidecars(plan, tmp_path, "camera.bgx", "walkmesh.bgi", "scene.bgs.bytes", "atlas.png")
    assert campaign.missing_assets(plan, tmp_path) == {"A": ["mapconfig.bytes"]}
    plan.verbatim = True
    assert campaign.missing_assets(plan, tmp_path) == {"A": ["A.verbatim_eb.bin", "mapconfig.bytes"]}


@pytest.mark.parametrize("value", ['"../elsewhere.bytes"', '"C:/abs.bytes"', "true", '""'])
def test_missing_assets_ignores_a_mapconfig_value_no_member_file_can_satisfy(tmp_path, value):
    # a path out of the member folder is the build's own refusal (FieldProject.path), not a sidecar
    plan = _lint_plan(tmp_path, member_content={"A": f"mapconfig = {value}\n"})
    _sidecars(plan, tmp_path, "camera.bgx", "walkmesh.bgi")
    assert campaign.missing_assets(plan, tmp_path) == {}


def test_fetch_assets_restores_a_member_missing_only_its_mapconfig(tmp_path, monkeypatch):
    plan =_lint_plan(tmp_path, member_content={"A": 'mapconfig = "mapconfig.bytes"\n'})
    _sidecars(plan, tmp_path, "camera.bgx", "walkmesh.bgi")
    authored = (tmp_path / "A" / "A.field.toml").read_bytes()
    calls = []

    def _writer(donor, out_dir, *, name, **kw):                   # stands in for the BG-borrow fork writer
        calls.append(name)
        for n, b in (("camera.bgx", b"NEW"), ("walkmesh.bgi", b"NEW"), ("mapconfig.bytes", b"MCF")):
            (Path(out_dir) / n).write_bytes(b)
        (Path(out_dir) / f"{name}.field.toml").write_text("[field]\n", encoding="utf-8")
        return {}, Path(out_dir) / f"{name}.field.toml"

    monkeypatch.setattr(extract, "write_field_project", _writer)
    written = campaign.fetch_assets(plan, tmp_path)
    assert calls == ["A"] and written == {"A": ["mapconfig.bytes"]}     # B declares no MCF: left alone
    assert (tmp_path / "A" / "mapconfig.bytes").read_bytes() == b"MCF"
    assert (tmp_path / "A" / "camera.bgx").read_bytes() == b"SE"          # present sidecars untouched
    assert (tmp_path / "A" / "A.field.toml").read_bytes() == authored     # the authored toml too
    assert campaign.missing_assets(plan, tmp_path) == {}


def test_lint_refuses_a_flag_width_below_one(tmp_path):
    """★ At flags_per_field = 0 the window [base+i*K, base+i*K+K-1] degenerates to hi = lo-1: an EMPTY range
    that satisfies every band check while EVERY member sits on the SAME base -- member 2's cutscene
    once-flag IS member 1's. Nothing anywhere had a floor, so it linted clean with zero errors and built."""
    plan = _lint_plan(tmp_path)
    plan.flags_per_field = 0
    errs = campaign.lint_campaign(plan, tmp_path)[0]
    assert any("flags_per_field" in e and "at least 1 bit" in e for e in errs), errs
    plan.flags_per_field = 1                                      # 1 bit = a lone [[cutscene]]: legal
    assert campaign.lint_campaign(plan, tmp_path)[0] == []


def test_lint_refuses_a_wide_band_member(tmp_path):
    """Lane D (2026-08): the wide Blackboard band (flags 9520-9759 + bytes 1220-1989) sits INSIDE the
    campaign lane [8712, 14664), and a wide-band field's Main_Init clears its allocations there -- wiping
    SIBLING members' per-member once-flags in a live save. The standalone-only contract lived ONLY in a
    content/behavior.py comment; nothing refused a campaign member that opted in ('a law in a docstring
    is a wish'). [siege] desugars to exactly that band, so it is refused the same way."""
    plan = _lint_plan(tmp_path, member_content={"A": '\n[behavior]\nbyte_band = "wide"\n'})
    errs = campaign.lint_campaign(plan, tmp_path)[0]
    assert any("wide" in e and "STANDALONE-only" in e and "member A" in e for e in errs), errs
    plan2 = _lint_plan(tmp_path, member_content={"B": "\n[siege]\nphases = []\n"})
    errs2 = campaign.lint_campaign(plan2, tmp_path)[0]
    assert any("siege" in e and "STANDALONE-only" in e and "member B" in e for e in errs2), errs2
    # the safe default band stays legal on a member
    plan3 = _lint_plan(tmp_path, member_content={"A": '\n[behavior]\nbyte_band = "safe"\n'})
    assert not any("STANDALONE-only" in e for e in campaign.lint_campaign(plan3, tmp_path)[0])


def _persist_member(values, *, name="memo", tid=6004242):
    return ('\n[[npc]]\nname = "u"\npos = [0, 0]\n'
            "\n[behavior]\n"
            f'\n[[behavior.table]]\nname = "{name}"\nid = {tid}\npersist = true\nvalues = {values}\n'
            '\n[[behavior.unit]]\nnpc = "u"\n[[behavior.unit.branch]]\ndo = { hold = [0, 0] }\n')


def test_lint_persistent_tables_must_agree(tmp_path):
    """(e4) A persistent table id is save-GLOBAL and its guard hashes name + length: two members that
    declare one id with a different length (or name) re-seed each other's copy on every alternating
    entry, and no single member's build can see it -- so the campaign lint refuses it."""
    errs, _ = campaign.lint_campaign(_lint_plan(tmp_path, member_content={
        "A": _persist_member("[1, 2, 3]"), "B": _persist_member("[1, 2, 3, 4]")}), tmp_path)
    assert any("declare persistent table id 6004242 differently" in e and "RE-SEEDS" in e
               for e in errs), errs
    errs, _ = campaign.lint_campaign(_lint_plan(tmp_path / "n", member_content={
        "A": _persist_member("[1, 2, 3]"), "B": _persist_member("[1, 2, 3]", name="other")}),
        tmp_path / "n")
    assert any("differently" in e for e in errs), errs
    errs, warns = campaign.lint_campaign(_lint_plan(tmp_path / "v", member_content={
        "A": _persist_member("[1, 2, 3]"), "B": _persist_member("[9, 9, 9]")}), tmp_path / "v")
    assert not any("persistent" in e for e in errs), errs
    assert any("seeds different values" in w for w in warns), warns
    errs, warns = campaign.lint_campaign(_lint_plan(tmp_path / "i", member_content={
        "A": _persist_member("[1]"), "B": _persist_member("[1]", tid=6004243)}), tmp_path / "i")
    assert any("at different ids [6004242, 6004243]" in w for w in warns), warns
    errs, warns = campaign.lint_campaign(_lint_plan(tmp_path / "s", member_content={
        "A": _persist_member("[1, 2]"), "B": _persist_member("[1, 2]")}), tmp_path / "s")
    assert not any("persistent" in x for x in errs + warns), (errs, warns)   # one shared ledger: clean


def test_lint_structural_pass(tmp_path):
    plan = _lint_plan(tmp_path, edges=[{"frm": "A", "to": "B", "entrance": 0}])
    errors, warnings = campaign.lint_campaign(plan, tmp_path)
    assert errors == []


# ---- new_campaign over an EXISTING manifest ----------------------------------------------
# render_campaign_toml is the only writer and it RENDERS a plan, never merges into the text, so a
# fresh plan silently drops [[flag]]/[[seam]] rows and resets a tuned flag_base/flags_per_field --
# and an allocation reset moves every member's story-flag window (a live-save corrupter).
def _authored(tmp_path):
    plan = campaign.new_campaign("D", "M", tmp_path, id_base=30200)
    plan.flag_base, plan.flags_per_field, plan.verbatim = 9000, 16, True
    plan.flags = [{"name": "boss_defeated", "index": 9100}]
    plan.seams = [{"frm": "R", "to_real": 1001, "kind": "portal", "note": "the way out"}]
    plan.entry_name, plan.entry_entrance = "R", 3
    campaign._save_plan(plan, tmp_path)
    return plan


def test_new_campaign_refuses_over_an_existing_manifest(tmp_path):
    _authored(tmp_path)
    with pytest.raises(campaign.CampaignError) as ex:
        campaign.new_campaign("D", "M", tmp_path, id_base=30200)
    assert "already exists" in str(ex.value)
    assert isinstance(ex.value, ValueError), "the Workspace catches ValueError at its own call site"


def test_new_campaign_preserve_carries_authored_manifest_state(tmp_path):
    _authored(tmp_path)
    campaign.new_campaign("D", "M", tmp_path, id_base=30200, on_existing="preserve")
    after = campaign.load_campaign(tmp_path / "campaign.toml")
    assert after.flag_base == 9000, "a tuned flag_base survives -- resetting it moves every flag window"
    assert after.flags_per_field == 16
    assert [f["name"] for f in after.flags] == ["boss_defeated"]
    assert len(after.seams) == 1 and after.seams[0]["to_real"] == 1001
    assert after.verbatim is True
    assert after.entry_name == "R" and after.entry_entrance == 3
    assert after.members == [], "members/edges are the caller's to rebuild"


def test_new_campaign_replace_is_the_historical_overwrite(tmp_path):
    _authored(tmp_path)
    campaign.new_campaign("D", "M", tmp_path, id_base=30200, on_existing="replace")
    after = campaign.load_campaign(tmp_path / "campaign.toml")
    assert after.flags == [] and after.seams == []
    assert after.flags_per_field == campaign.NEW_FLAGS_PER_FIELD and after.flag_base == campaign.FIRST_SAFE_FLAG


def test_new_campaign_rejects_a_bad_on_existing(tmp_path):
    with pytest.raises(campaign.CampaignError):
        campaign.new_campaign("D", "M", tmp_path, id_base=30200, on_existing="clobber")


# ---- (e3) manifest <-> artifact reconciliation ------------------------------------------
# The only lint that compares the manifest to the FILES it describes. A member's field id is stored
# twice and the two copies are read by different consumers (build_mod registers the MEMBER's; the
# entry/journey wiring targets the MANIFEST's), so a divergence boots at an unregistered id.
def test_lint_reconciles_member_id_against_manifest(tmp_path):
    plan = _lint_plan(tmp_path)
    assert campaign.lint_campaign(plan, tmp_path)[0] == []            # baseline: the two copies agree
    (tmp_path / "B" / "B.field.toml").write_text(
        '[field]\nid = 6500\nname = "B"\narea = 11\n', encoding="utf-8")
    errors, _ = campaign.lint_campaign(plan, tmp_path)
    assert any("id mismatch" in e and "6001" in e and "6500" in e for e in errors)


def test_lint_member_missing_field_id(tmp_path):
    plan = _lint_plan(tmp_path)
    (tmp_path / "B" / "B.field.toml").write_text('[field]\nname = "B"\narea = 11\n', encoding="utf-8")
    assert any("has no [field] id" in e for e in campaign.lint_campaign(plan, tmp_path)[0])


def test_lint_gateway_target_must_be_a_member_or_a_seam(tmp_path):
    """A custom-band door to an id no member owns is the residue a half-finished id move leaves."""
    gw = '\n[[gateway]]\nto = 6999\nentrance = 0\n'
    errors, _ = campaign.lint_campaign(_lint_plan(tmp_path, member_content={"A": gw}), tmp_path)
    assert any("6999" in e and "no member of this campaign has that id" in e for e in errors)
    ok = _lint_plan(tmp_path, member_content={"A": gw},          # declared as a seam -> intentional
                    seams=[{"frm": "A", "to_real": 6999, "kind": "portal", "note": ""}])
    assert campaign.lint_campaign(ok, tmp_path)[0] == []


def test_lint_gateway_to_real_field_is_a_leak_warning_not_an_error(tmp_path):
    """A door to a REAL (un-forked) field is the (c2) leak class -- advisory, never a build blocker."""
    plan = _lint_plan(tmp_path, member_content={"A": '\n[[gateway]]\nto = 1001\nentrance = 0\n'})
    errors, warnings = campaign.lint_campaign(plan, tmp_path)
    assert errors == []
    assert any("1001" in w and "REAL" in w for w in warnings)


_DEFEAT = ("\n[deathrules]\non_defeat = {{ warp_to = {v}, hp = 0.2 }}\n",
           "\n[deathrules.on_defeat]\nwarp_to = {v}\nhp = 0.2\n")


@pytest.mark.parametrize("block", _DEFEAT)
def test_lint_a_defeat_warp_must_lead_to_a_room_somebody_has(tmp_path, block):
    """A lost fight that warps to an id nothing registers is a black screen, as a door to one is."""
    def lint(v, **kw):
        plan = _lint_plan(tmp_path, member_content={"A": block.format(v=v)}, seams=kw.pop("seams", None))
        return campaign.lint_campaign(plan, tmp_path, **kw)
    errors, _ = lint(6999)
    assert len(errors) == 1 and "[deathrules] on_defeat warp_to 6999" in errors[0] and "lost fight" in errors[0]
    assert lint(6001) == ([], [])                                 # a member
    assert lint(1001) == ([], [])                                 # one of the game's own fields: allowed, no door to fork
    assert lint(6999, seams=[{"frm": "A", "to_real": 6999, "kind": "scripted", "to_member": None}])[0] == []
    assert lint(6999, in_journey=True)[0] == []                   # a sibling campaign's room, as for a door


def test_a_defeat_warp_is_not_a_way_between_rooms(tmp_path):
    """Being sent somewhere after a defeat is no door: it draws no line on the Map, makes no room reachable, and
    does not stand in for the exit of a story-dependent door that nobody made."""
    plan = _lint_plan(tmp_path, member_content={"A": _DEFEAT[0].format(v=6001)})
    plan.root = tmp_path                                          # the Map reads the rooms' own files there
    assert campaign.connections(plan) == [] and campaign.campaign_graph(plan).unreachable == ["B"]
    w = _stacked_warnings(tmp_path, _DEFEAT[0].format(v=6001))
    assert len(w) == 1 and "leads to B, A" in w[0]


def test_lint_reconciles_verbatim_retarget_values(tmp_path):
    """A retarget table is {<donor real id> = <this campaign's fork id>} -- the VALUES are ours."""
    plan = _lint_plan(tmp_path, member_content={
        "A": '\n[verbatim_eb]\nbin = "x.eb"\n\n[verbatim_eb.retarget]\n"300" = 6999\n'})
    errors, _ = campaign.lint_campaign(plan, tmp_path)
    assert any("6999" in e and "no member of this campaign has that id" in e for e in errors)


def test_lint_foreign_target_allowed_inside_a_journey(tmp_path):
    """in_journey: a SIBLING campaign's member reads as foreign here, so the check defers to
    journey.campaign_connectivity (mirrors the (c2) suppression)."""
    plan = _lint_plan(tmp_path, member_content={"A": '\n[[gateway]]\nto = 6999\nentrance = 0\n'})
    assert any("6999" in e for e in campaign.lint_campaign(plan, tmp_path)[0])
    assert not any("6999" in e for e in campaign.lint_campaign(plan, tmp_path, in_journey=True)[0])


def test_lint_dangling_edge_and_entry(tmp_path):
    plan = _lint_plan(tmp_path, edges=[{"frm": "A", "to": "GHOST", "entrance": 0}], entry="NOPE")
    errors, _ = campaign.lint_campaign(plan, tmp_path)
    assert any("GHOST" in e and "not a campaign member" in e for e in errors)
    assert any("entry_field" in e for e in errors)


def test_lint_bad_seam(tmp_path):
    bad = _lint_plan(tmp_path, seams=[{"frm": "A", "to_real": "FOO", "kind": "scripted"}])
    assert any("to_real" in e for e in campaign.lint_campaign(bad, tmp_path)[0])
    ok = _lint_plan(tmp_path, seams=[{"frm": "A", "to_real": "WORLDMAP", "kind": "overworld"},
                                     {"frm": "B", "to_real": 652, "kind": "scripted"}])
    assert campaign.lint_campaign(ok, tmp_path)[0] == []


def test_lint_flags_leak_to_unforked_field(tmp_path):
    # a SCRIPTED seam to a field NO member forks (to_member absent/None) = a FORCED leak (the Qu's Marsh class)
    leak = _lint_plan(tmp_path, seams=[{"frm": "A", "to_real": 652, "kind": "scripted"}])
    _, w = campaign.lint_campaign(leak, tmp_path)
    assert any("652" in x and "FORCED" in x for x in w), w
    # a PORTAL (out-of-chain door) is the softer 'walk-out door' phrasing
    door = _lint_plan(tmp_path, seams=[{"frm": "B", "to_real": 700, "kind": "portal"}])
    assert any("700" in x and "door" in x for x in campaign.lint_campaign(door, tmp_path)[1])
    # a seam to a MEMBER (to_member set) is NOT a leak
    ok = _lint_plan(tmp_path, seams=[{"frm": "A", "to_real": 6001, "kind": "scripted", "to_member": "B"}])
    assert not any("leak" in x.lower() for x in campaign.lint_campaign(ok, tmp_path)[1])
    # menu (shop) + overworld/world-map seams are NOT leaks (the engine returns / intended boundary)
    benign = _lint_plan(tmp_path, seams=[{"frm": "A", "to_real": 100, "kind": "menu"},
                                         {"frm": "A", "to_real": "WORLDMAP", "kind": "overworld"}])
    assert not any("leak" in x.lower() or "door" in x for x in campaign.lint_campaign(benign, tmp_path)[1])
    # SUPPRESSED inside a multi-campaign journey (sibling targets read as non-members here)
    assert not any("leak" in x.lower() for x in campaign.lint_campaign(leak, tmp_path, in_journey=True)[1])


def test_lint_duplicate_member_names(tmp_path):
    dup = [campaign.Member(300, 6000, "A", "borrow", 11, "", "A/A.field.toml", False),
           campaign.Member(301, 6001, "A", "borrow", 11, "", "A/A.field.toml", False)]   # same name
    plan = _lint_plan(tmp_path, members=dup)
    errors, _ = campaign.lint_campaign(plan, tmp_path)
    assert any("duplicate member names" in e and "'A'" in e for e in errors)


def test_lint_missing_member_file(tmp_path):
    plan = _lint_plan(tmp_path)
    (tmp_path / "B" / "B.field.toml").unlink()              # remove one member's toml
    assert any("not found" in e for e in campaign.lint_campaign(plan, tmp_path)[0])


_STACKED = [{"frm": "A", "to": "B", "entrance": 0, "story_conditional": True},
            {"frm": "A", "to": "A", "entrance": 0, "story_conditional": True}]
_SPOT = "zone = [[0, 0], [100, 0], [100, 100], [0, 100]]\n"


def _stacked_warnings(tmp_path, content):
    plan = _lint_plan(tmp_path, edges=_STACKED, member_content={"A": content})
    return [w for w in campaign.lint_campaign(plan, tmp_path)[1] if "stacked same-zone" in w]


def test_lint_ungated_stacked_door_warns(tmp_path):
    w = _stacked_warnings(tmp_path, "")                         # the file makes nothing of the real door's exits
    assert len(w) == 1 and "nothing in its field.toml leads to B, A" in w[0] and "later = [" in w[0]
    # one exit made, the other forgotten: only that one is named
    w = _stacked_warnings(tmp_path, "[[gateway]]\nto = 6001\n" + _SPOT)
    assert len(w) == 1 and "leads to A" in w[0] and "leads to B" not in w[0]
    # both made, as two doors on the one spot -- which this warning used to ask for (gate each with requires_flag)
    w = _stacked_warnings(tmp_path, "[[gateway]]\nto = 6001\nrequires_flag = 8720\n" + _SPOT
                          + "[[gateway]]\nto = 6000\nrequires_flag_clear = 8720\n" + _SPOT)
    assert len(w) == 1 and "stand on one spot" in w[0]


def test_lint_a_stacked_door_made_with_later_is_settled(tmp_path):
    assert _stacked_warnings(tmp_path, "[[gateway]]\nto = 6001\n" + _SPOT
                             + "later = [{ requires_flag = 8720, to = 6000 }]\n") == []
    # or as two doors in two places, or as a door carried whole out of the donor's script
    assert _stacked_warnings(tmp_path, "[[gateway]]\nto = 6001\n" + _SPOT + "[[gateway]]\nto = 6000\n"
                             + "zone = [[500, 0], [600, 0], [600, 100], [500, 100]]\n") == []
    assert _stacked_warnings(tmp_path, '[[gateway_carry]]\nbin = "g.bin"\nretarget = { 300 = 6000, 301 = 6001 }\n') == []


def test_a_later_flag_nobody_sets_is_asked_about_across_the_campaign(tmp_path):
    turn = "[[gateway]]\nto = 6001\n" + _SPOT + "later = [{ requires_flag = 8720, to = 6000 }]\n"
    _, w = campaign.lint_campaign(_lint_plan(tmp_path, member_content={"A": turn}), tmp_path)
    assert any("8720" in x for x in w), w
    setter = '[[event]]\nname = "x"\nzone = [[0, 0]]\ngil = 1\nset_flag = [8720, 1]\n'
    _, w = campaign.lint_campaign(_lint_plan(tmp_path, member_content={"A": turn, "B": setter}), tmp_path)
    assert not any("8720" in x for x in w), w


def test_lint_stacked_door_suppressed_for_verbatim(tmp_path):
    # A --verbatim fork ships the donor's WHOLE .eb, so an if(flag){A}else{B} story-conditional door is
    # carried + resolved by the engine -- there's no authored [[gateway]] to gate, so the (g) warning is a
    # false positive and must be suppressed. (The advice "set requires_flag in its field.toml" only applies
    # to a declarative fork that re-authors gateways from the [[edge]]s.)
    edges = [{"frm": "A", "to": "B", "entrance": 0, "story_conditional": True},
             {"frm": "A", "to": "A", "entrance": 0, "story_conditional": True}]
    plan = _lint_plan(tmp_path, edges=edges)
    plan.verbatim = True
    _, warnings = campaign.lint_campaign(plan, tmp_path)
    assert not any("stacked same-zone" in w for w in warnings)


def test_lint_stacked_door_fires_for_degraded_verbatim_member(tmp_path):
    # A verbatim chain whose member DEGRADED to a logic-only stub (needs_export) re-authors DECLARATIVE gateways,
    # so its stacked story-conditional door is genuinely ungated -- the warning must STILL fire even though the
    # plan is verbatim (the per-member fix; whole-plan suppression was a false-negative the review caught).
    mem = [campaign.Member(300, 6000, "A", "native", 11, "", "A/A.field.toml", True),     # needs_export stub
           campaign.Member(301, 6001, "B", "native", 11, "", "B/B.field.toml", False)]
    plan = _lint_plan(tmp_path, members=mem, edges=[
        {"frm": "A", "to": "B", "entrance": 0, "story_conditional": True},
        {"frm": "A", "to": "A", "entrance": 0, "story_conditional": True}])
    plan.verbatim = True
    _, warnings = campaign.lint_campaign(plan, tmp_path)
    assert any("stacked same-zone" in w and "member A" in w for w in warnings), warnings


def test_verbatim_story_conditional_marker_survives_roundtrip(tmp_path):
    # the explicit `story_conditional = true` marker must round-trip even for a VERBATIM plan (which omits the
    # gated_by placeholder), so a re-loaded plan's degraded member still trips the stacked-door warning.
    mem = [campaign.Member(300, 6000, "A", "native", 11, "", "A/A.field.toml", True)]
    plan = campaign.CampaignPlan(name="C", mod_folder="M", id_base=6000, flag_base=campaign.FIRST_SAFE_FLAG,
                                 flags_per_field=64, entry_name="A", entry_entrance=0, members=mem, verbatim=True,
                                 edges=[{"frm": "A", "to": "A", "entrance": 0, "story_conditional": True},
                                        {"frm": "A", "to": "A", "entrance": 1, "story_conditional": True}])
    text = campaign.render_campaign_toml(plan)
    assert "story_conditional = true" in text and "gated_by" not in text   # verbatim: marker yes, gated_by no
    p = tmp_path / "campaign.toml"
    p.write_text(text, encoding="utf-8")
    loaded = campaign.load_campaign(p)
    assert sum(1 for e in loaded.edges if e["story_conditional"]) == 2 and loaded.verbatim is True


def test_campaign_toml_roundtrips_verbatim_flag(tmp_path):
    # the verbatim marker must PERSIST (render -> load) so lint stays verbatim-aware on a re-read campaign.toml.
    plan = campaign.CampaignPlan(name="C", mod_folder="M", id_base=6000, flag_base=campaign.FIRST_SAFE_FLAG,
                                 flags_per_field=64, entry_name="A", entry_entrance=0,
                                 members=[campaign.Member(300, 6000, "A", "native", 11, "", "A/A.field.toml", False)],
                                 verbatim=True)
    text = campaign.render_campaign_toml(plan)
    assert "verbatim        = true" in text
    p = tmp_path / "campaign.toml"
    p.write_text(text, encoding="utf-8")
    assert campaign.load_campaign(p).verbatim is True
    # a non-verbatim plan emits no verbatim line + loads False (back-compat with existing campaign.tomls)
    plan.verbatim = False
    assert "verbatim" not in campaign.render_campaign_toml(plan)


def test_lint_flag_dangling_and_dupwriter(tmp_path):
    # B requires flag 8720 that nobody sets -> dangling; A+B both set 8720 -> covered separately
    dangling = _lint_plan(tmp_path, member_content={
        "B": '[[gateway]]\nto = 6000\nentrance = 0\nzone = [[0,0]]\nrequires_flag = 8720\n'})
    _, w1 = campaign.lint_campaign(dangling, tmp_path)
    assert any("8720" in w and "permanently locked" in w for w in w1)

    dup = _lint_plan(tmp_path, member_content={
        "A": '[[event]]\nname = "x"\nflag = 8720\n', "B": '[[event]]\nname = "y"\nflag = 8720\n'})
    _, w2 = campaign.lint_campaign(dup, tmp_path)
    assert any("8720" in w and "multiple members" in w for w in w2)


def test_lint_empty_forks_have_no_flag_warnings(tmp_path):
    # the import-chain reality: empty rooms -> structural checks pass, zero flag findings
    plan = _lint_plan(tmp_path, edges=[{"frm": "A", "to": "B", "entrance": 0}])
    errors, warnings = campaign.lint_campaign(plan, tmp_path)
    assert errors == [] and not any("flag" in w for w in warnings)


def test_lint_resolves_named_gates(tmp_path):
    # F2: a member gating on a shared flag by NAME is now SEEN by the cross-field check (was skipped).
    # (a) name defined + set by a sibling (its event's once-flag) -> the name-based gate resolves -> clean
    ok = _lint_plan(tmp_path, member_content={
        "A": '[[event]]\nname = "s"\nzone = [[0,0]]\ngil = 1\nflag = "boss_dead"\n',
        "B": '[[gateway]]\nto = 6000\nentrance = 0\nzone = [[0,0]]\nrequires_flag = "boss_dead"\n'})
    ok.flags = [{"name": "boss_dead", "index": 8900}]              # above the 2 member blocks [8712,8839]
    errors, warnings = campaign.lint_campaign(ok, tmp_path)
    assert errors == [] and not any("permanently locked" in w for w in warnings)
    # (b) name defined but nobody SETS it -> dangling warning (name-aware now, not silently skipped)
    dangling = _lint_plan(tmp_path, member_content={
        "B": '[[gateway]]\nto = 6000\nentrance = 0\nzone = [[0,0]]\nrequires_flag = "boss_dead"\n'})
    dangling.flags = [{"name": "boss_dead", "index": 8900}]
    _, w2 = campaign.lint_campaign(dangling, tmp_path)
    assert any("8900" in w and "permanently locked" in w for w in w2)
    # (c) gate on a name defined NOWHERE -> hard error (the build would fail to resolve it too)
    ghost = _lint_plan(tmp_path, member_content={
        "B": '[[gateway]]\nto = 6000\nentrance = 0\nzone = [[0,0]]\nrequires_flag = "ghost_flag"\n'})
    errors3, _ = campaign.lint_campaign(ghost, tmp_path)
    assert any("ghost_flag" in e for e in errors3)


def _joined(**flags):
    """What a journeys.toml with these [[flag]] rows adds to a campaign's own check and build."""
    from ff9mapkit import journey
    rows = [{"name": n, "index": i} for n, i in flags.items()]
    return journey.Joined(journey.JourneyManifest(hub={}, journeys=[], path=Path("journeys.toml"), flags=rows), "", plans={})


def test_lint_resolves_journey_global_gate(tmp_path):
    # The journey-GLOBAL flag tier: a member gating on a flag declared ONLY in journeys.toml (NOT a campaign
    # [[flag]]) must resolve via Joined.flag_names. Before the fix lint_campaign ignored that map, so it rejected
    # the gate as "unknown flag name" -- and because build_campaign lints first, that ERROR blocked the journey
    # deploy end-to-end (lint disagreed with build, which DID propagate the name). Regression guard.
    plan = _lint_plan(tmp_path, member_content={
        "B": '[[gateway]]\nto = 6000\nentrance = 0\nzone = [[0,0]]\nrequires_flag = "gate_b"\n'})
    # (a) WITHOUT the journey-global name (the standalone lint-campaign path) -> the same hard error as a ghost
    errs_no, _ = campaign.lint_campaign(plan, tmp_path)
    assert any("gate_b" in e and "unknown flag name" in e for e in errs_no), errs_no
    # (b) WITH the journey-global name (exactly what the journey deploy passes) -> resolves cleanly, and is NOT
    #     flagged "permanently locked" (its producer is a sibling campaign / the [journey.seed], not in THIS one)
    errs_yes, warns_yes = campaign.lint_campaign(plan, tmp_path, joined=_joined(gate_b=12000))
    assert not any("gate_b" in e for e in errs_yes), errs_yes
    assert not any("permanently locked" in w for w in warns_yes), warns_yes


def test_lint_safe_band_default_is_clean(tmp_path):
    # the new default flag_base (FIRST_SAFE_FLAG=8712) is clear of all real-FF9 usage -> no band errors
    plan = _lint_plan(tmp_path, edges=[{"frm": "A", "to": "B", "entrance": 0}])
    assert plan.flag_base == campaign.FIRST_SAFE_FLAG
    errors, _ = campaign.lint_campaign(plan, tmp_path)
    assert not any(("chest" in e.lower() or "safe floor" in e) for e in errors)


def test_lint_chest_band_collision_errors(tmp_path):
    # the PRE-FIX flag_base=8300 + 64/field collides with real-FF9 chest flags (bits 8376-8511): member A's
    # block dips below the safe floor, member B's intersects the chest band -> save-corruption errors.
    plan = _lint_plan(tmp_path, edges=[{"frm": "A", "to": "B", "entrance": 0}])
    plan.flag_base = 8300
    errors, _ = campaign.lint_campaign(plan, tmp_path)
    assert any("safe floor" in e for e in errors)                 # A: 8300-8363 < 8712
    assert any("Mognet" in e for e in errors)             # B: 8364-8427 hits 8376-8511


def test_lint_explicit_flag_in_chest_band_errors(tmp_path):
    # an explicit story flag inside real-FF9's chest band 8376-8511 -> save corruption, hard error
    plan = _lint_plan(tmp_path, member_content={
        "B": '[[gateway]]\nto = 6000\nentrance = 0\nzone = [[0,0]]\nrequires_flag = 8400\n'})
    errors, _ = campaign.lint_campaign(plan, tmp_path)
    assert any("8400" in e and "Mognet band" in e for e in errors)


def test_lint_shared_flag_valid(tmp_path):
    # a shared [[flag]] ABOVE the two member blocks (8712-8839) and inside the band -> clean
    plan = _lint_plan(tmp_path)
    plan.flags = [{"name": "boss_dead", "index": 8900}]
    errors, _ = campaign.lint_campaign(plan, tmp_path)
    assert not any("flag" in e.lower() for e in errors)


def test_lint_shared_flag_in_chest_band_errors(tmp_path):
    plan = _lint_plan(tmp_path)
    plan.flags = [{"name": "bad", "index": 8400}]            # chest band
    errors, _ = campaign.lint_campaign(plan, tmp_path)
    assert any("Mognet" in e for e in errors)


def test_lint_shared_flag_collides_member_block_errors(tmp_path):
    plan = _lint_plan(tmp_path)                              # members A/B -> auto blocks 8712-8839
    plan.flags = [{"name": "boom", "index": 8720}]          # inside member A's block
    errors, _ = campaign.lint_campaign(plan, tmp_path)
    assert any("per-member auto-flag blocks" in e for e in errors)


def test_campaign_render_roundtrips_shared_flags(tmp_path):
    plan = _lint_plan(tmp_path)
    plan.flags = [{"name": "boss_dead", "index": 8900}]
    f = tmp_path / "campaign.toml"
    f.write_text(campaign.render_campaign_toml(plan), encoding="utf-8")
    assert campaign.load_campaign(f).flags == [{"name": "boss_dead", "index": 8900}]


# ---- P6: creation API (new_campaign / add_field / set_shared_flags; the per-item mutation API
# ----     retired 2026-07-17 with its only caller, the tkinter campaign editor) -----
def test_new_campaign_empty_round_trips(tmp_path):
    plan = campaign.new_campaign("MYGAME", "FF9CustomMap-bb", tmp_path, id_base=30100)
    assert plan.members == [] and plan.entry_name == ""
    assert (tmp_path / "campaign.toml").is_file()
    loaded = campaign.load_campaign(tmp_path / "campaign.toml")        # parses + round-trips
    assert loaded.name == "MYGAME" and loaded.id_base == 30100 and loaded.members == []


def test_set_shared_flags_round_trips_and_validates(tmp_path):
    plan = campaign.new_campaign("ARC", "M", tmp_path, id_base=30100)
    campaign.set_shared_flags(plan, tmp_path, [{"name": "boss_dead", "index": 8730},
                                               {"name": "got_key", "index": "8731"}])   # str index coerced
    assert plan.flags == [{"name": "boss_dead", "index": 8730}, {"name": "got_key", "index": 8731}]
    assert campaign.load_campaign(tmp_path / "campaign.toml").flags == plan.flags         # persisted to disk
    # validation: out-of-band, duplicate name, duplicate index, missing name all rejected
    with pytest.raises(campaign.CampaignError): campaign.validate_shared_flags([{"name": "x", "index": 100}])
    with pytest.raises(campaign.CampaignError):
        campaign.validate_shared_flags([{"name": "a", "index": 8730}, {"name": "a", "index": 8731}])
    with pytest.raises(campaign.CampaignError):
        campaign.validate_shared_flags([{"name": "a", "index": 8730}, {"name": "b", "index": 8730}])
    with pytest.raises(campaign.CampaignError): campaign.validate_shared_flags([{"name": "", "index": 8730}])


def test_add_blank_fields_and_edges_offline(tmp_path):
    plan = campaign.new_campaign("MY", "M", tmp_path, id_base=30100)
    a = campaign.add_field(plan, tmp_path, name="HUB")                 # blank member (no game)
    b = campaign.add_field(plan, tmp_path, name="NORTH")
    assert (a.new_id, b.new_id) == (30100, 30101)                     # next-free ids, contiguous here
    assert plan.entry_name == "HUB"                                    # first add becomes entry
    assert (tmp_path / "HUB" / "hub.field.toml").is_file()             # pack scaffolded a buildable room
    assert (tmp_path / "HUB" / "art" / "back.png").is_file()
    room = tmp_path / "HUB" / "hub.field.toml"
    room.write_text(room.read_text(encoding="utf-8") + "\n[[gateway]]\nto = 30101\nentrance = 1\n"
                    "zone = [[-50, -50], [50, -50], [50, 50], [-50, 50]]\n", encoding="utf-8")
    # reload + lint the whole thing from disk: structurally valid, both ends real, HUB->NORTH resolves
    loaded = campaign.load_campaign(tmp_path / "campaign.toml")
    assert {m.name for m in loaded.members} == {"HUB", "NORTH"}
    errors, _ = campaign.lint_campaign(loaded, tmp_path)
    assert errors == []
    g = campaign.campaign_graph(loaded)
    assert g.by_name["HUB"].out_edges == [{"to": "NORTH", "entrance": 1, "gated": False}]


def test_the_rooms_own_doors_decide_how_they_connect(tmp_path):
    """The Map, reachability and the arrival check read the doors in the rooms' files. A campaign.toml [[edge]] row says
    only what a file cannot: it does not keep a door that is gone, nor the old entrance of one that was changed."""
    zone = "zone = [[-50, -50], [50, -50], [50, 50], [-50, 50]]\n"
    rooms = {"HUB": f"[[gateway]]\nto = 6001\nentrance = 3\n{zone}"                        # the row says entrance 1
                    '[[choice]]\nnpc = "Boatman"\noptions = [{ text = "Row out", warp = 6002 }, { text = "Stay" }]\n',
             "HALL": f"[[gateway]]\nto = 6001\nentrance = 9\n{zone}",                       # it leads back into itself
             "ISLE": '[[gateway_carry]]\nbin = "ISLE.gateway3.bin"\nretarget = { 301 = 6001 }\n',   # a fork's door: no entrance here
             "PIER": '[[gateway]]\nname = "out"\nlater = [{ requires_flag = 9000, to = 6001 }]\n'}   # half a door: a planned room
    plan = campaign.CampaignPlan(
        name="ICE", mod_folder="M", id_base=6000, flag_base=campaign.FIRST_SAFE_FLAG, flags_per_field=64, entry_name="HUB",
        entry_entrance=0, seams=[], members=[campaign.Member(0, 6000 + i, n, "editable", 11, "", f"{n}/{n}.field.toml", False)
                                             for i, n in enumerate([*rooms, "GONE"])],
        edges=[{"frm": a, "to": b, "entrance": e, "story_conditional": False} for a, b, e in
               (("HUB", "HALL", 1), ("HALL", "ISLE", 1), ("ISLE", "HALL", 7), ("PIER", "HALL", 5), ("GONE", "HUB", 4))])
    for i, (name, body) in enumerate(rooms.items()):
        (tmp_path / name).mkdir()
        (tmp_path / name / f"{name}.field.toml").write_text(f'[field]\nid = {6000 + i}\nname = "{name}"\n{body}', encoding="utf-8")
    (tmp_path / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8")
    g = campaign.campaign_graph(campaign.load_campaign(tmp_path / "campaign.toml"))
    assert {n.name: [(e["to"], e["entrance"]) for e in n.out_edges] for n in g.nodes} == {
        "HUB": [("HALL", 3), ("ISLE", None)],          # the door as it is now, and the boatman's row, which names no entrance
        "HALL": [],                                    # its old door to ISLE is gone, and one into itself leads nowhere
        "ISLE": [("HALL", 7)],                         # the fork's entrance is only in campaign.toml
        "PIER": [("HALL", 5)],                         # so is this one, until the room's scene.toml places the door
        "GONE": [("HUB", 4)]}                          # no file to read: the row is all there is
    assert g.unreachable == ["PIER", "GONE"] and g.dead_ends == ["HALL"]
    text = campaign.render_graph(campaign.load_campaign(tmp_path / "campaign.toml"))
    assert "    -> ISLE\n" in text and "(was 0)" not in text


def test_add_field_rejects_duplicate_name(tmp_path):
    plan = campaign.new_campaign("MY", "M", tmp_path, id_base=30100)
    campaign.add_field(plan, tmp_path, name="HUB")
    with pytest.raises(campaign.CampaignError):
        campaign.add_field(plan, tmp_path, name="HUB")


def test_lint_rejects_path_traversal(tmp_path):
    plan = campaign.new_campaign("MY", "M", tmp_path, id_base=30100)
    plan.members.append(campaign.Member(0, 30100, "EVIL", "editable", 11, "", "../EVIL/evil.field.toml", False))
    assert any("escapes" in e for e in campaign.lint_campaign(plan, tmp_path)[0])   # _within blocks the read


def test_rel_is_clean_screens_every_escape_shape():
    """The lexical screen behind the syscall-free member loop: every way a relative path can leave its
    base must return False (and fall back to the resolve-based _within); plain member shapes pass."""
    for ok in ("ENT/ENT.field.toml", "a\\b.toml", "x.toml", "", "./a/b.toml"):
        assert campaign._rel_is_clean(ok), ok
    for bad in ("../x", "..\\x", "a/../../x", "/abs/x", "\\abs\\x", "C:/x", "C:\\x", "C:x",
                "//server/share/x", "\\\\server\\share\\x"):
        assert not campaign._rel_is_clean(bad), bad


def test_lint_containment_is_syscall_free_for_clean_members(tmp_path, monkeypatch):
    """The perf half of the guard (measured 2026-07-24: 816 per-member resolves = 15-19% of a warm
    journey open): a WELL-FORMED toml_rel must never reach the resolve-based _within. Re-run with the
    short-circuit removed, this goes red -- it is the fence that keeps the `or` in that order."""
    plan = campaign.new_campaign("MY", "M", tmp_path, id_base=30100)
    campaign.add_field(plan, tmp_path, name="HUB")

    def _boom(*_a, **_k):
        raise AssertionError("a clean toml_rel paid a Path.resolve() containment check")

    monkeypatch.setattr(campaign, "_within", _boom)
    errors, _ = campaign.lint_campaign(plan, tmp_path)
    assert not any("escapes" in e for e in errors)


def test_member_name_validation_rejects_separators(tmp_path):
    plan = campaign.new_campaign("MY", "M", tmp_path, id_base=30100)
    for bad in ("../x", "a/b", "a\\b", "  ", "."):
        with pytest.raises(campaign.CampaignError):
            campaign.add_field(plan, tmp_path, name=bad)
    campaign.add_field(plan, tmp_path, name="OK")                      # a plain token is accepted


def test_campaign_flag_block_overflow_raises(tmp_path):
    # master's _FlagAlloc packs a member's auto once-events into base+1..base+EVENTS_PER_FIELD; Phase D
    # GUARDS the overflow (raise, not silently alias the choice sub-band -> save corruption).
    from ff9mapkit import build
    evs = "".join(f'[[event]]\nname = "e{i}"\nzone = [[{i},0],[{i+1},0],[{i+1},1],[{i},1]]\ngil = 1\n\n'
                  for i in range(build.EVENTS_PER_FIELD + 1))           # one past the per-member event slots
    p = tmp_path / "z.field.toml"
    p.write_text('[field]\nid = 4003\nname = "Z"\narea = 11\ntext_block = 1073\n\n'
                 '[camera]\npitch = 45\nfov = 42.2\n\n'
                 '[walkmesh]\nquad = [[-100,-100],[100,-100],[100,100],[-100,100]]\n\n' + evs, encoding="utf-8")
    proj = build.FieldProject.load(p)
    _m, _t, et, _c, _x, _o, _, _, _gw9, _co10, _sp11, _bh12, _ni13 = build.collect_text(proj)
    build.build_script(proj, "us", {}, event_txids=et)                 # single-field (no block): builds fine
    proj.flag_base = campaign.FIRST_SAFE_FLAG                          # campaign member: now it overflows
    proj.flags_per_field = 64
    with pytest.raises(build.BuildError):
        build.build_script(proj, "us", {}, event_txids=et)


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_add_field_forks_a_real_field(tmp_path):
    # the fork path: add a real field (Ice Cavern entrance 300) by id -- needs the game install
    plan = campaign.new_campaign("ICE", "M", tmp_path, id_base=30100)
    m = campaign.add_field(plan, tmp_path, name="IC_ENT", source=300)
    assert m.real_id == 300 and m.new_id == 30100 and m.mode in ("borrow", "native")
    assert (tmp_path / m.toml_rel).is_file()
    assert campaign.lint_campaign(campaign.load_campaign(tmp_path / "campaign.toml"), tmp_path)[0] == []


def test_resolve_source_id_disambiguates_a_shared_folder():
    # add_field must fork the donor by ID (not the FBG folder), so a field that SHARES its background folder
    # with another (52/3008 -- the same room at different beats) forks ITS OWN .eb, not the folder-key winner
    # (the review's HIGH finding -- the bug write_campaign was fixed for, originally left in add_field). Offline.
    assert campaign._resolve_source_id(3008) == 3008          # an id resolves to itself, not the folder's first id
    assert campaign._resolve_source_id("52") == 52
    with pytest.raises(campaign.CampaignError):               # a SHARED-folder substring matches 52 AND 3008
        campaign._resolve_source_id("tshp_map005_th_met")


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_real_build_all(tmp_path):
    from ff9mapkit import eventscan
    bundle = extract.EventBundle()

    def zone_fn(fid):
        return chain.zone_label(extract.ID_TO_FBG.get(int(fid)))

    def scan_fn(fid):
        eb = bundle.eb_for_id(fid)
        if eb is None:
            return {"found": False}
        w = eventscan.scan_all_warps(eb)
        edges = [{"to": g["to"], "kind": chain.WALK_IN, "entrance": g["entrance"], "zone": g["zone"],
                  "story_conditional": g["story_conditional"]} for g in w["walk_in"]]
        return {"found": True, "edges": edges, "overworld_exits": w["overworld_exits"],
                "encounter": eventscan.scan_encounter(eb), "music": eventscan.scan_music(eb)}

    result = chain.walk(300, scan_fn, zone_fn, forkable_fn=lambda f: int(f) in extract.ID_TO_FBG,
                        zones=["iccv"], max_fields=2)
    camp = tmp_path / "camp"
    campaign.write_campaign(result, camp, id_base=30100, name="ICE2", mod_folder="FF9CustomMap-ow")
    try:
        info = campaign.build_campaign(camp / "campaign.toml", out=tmp_path / "dist")
    except FileNotFoundError as e:                       # base templates not extracted on this machine
        if "extract-templates" in str(e):
            pytest.skip("base templates not extracted (run ff9mapkit extract-templates)")
        raise

    dist = tmp_path / "dist"
    lines = (dist / "DictionaryPatch.txt").read_text(encoding="utf-8").strip().splitlines()
    # 2 FieldScene + the 2 `MessageFile` lines registering each member's custom block. The registration
    # is not optional: an unregistered mesID fails DataPatchers' MesDB gate, which SKIPS the FieldScene.
    assert len(info["dictionary"]) == 2
    assert [l for l in lines if l.startswith("FieldScene")] == info["dictionary"]
    assert sorted(l for l in lines if l.startswith("MessageFile")) == [
        "MessageFile 30100 MES_DWIX_30100", "MessageFile 30101 MES_DWIX_30101"]
    assert len(lines) == 4
    toks = [ln.split() for ln in lines if ln.startswith("FieldScene")]   # <id> <area> <mapid> <name> <textid>
    assert sorted(int(t[1]) for t in toks) == [30100, 30101]            # ids = id_base + i
    # textid = each member's OWN id, registered by the MessageFile lines above. These used to be the shared
    # literal 1073 -- a REAL block (Black Mage Village, fields 3050-3059) whose dialogue they merged over.
    assert [int(t[5]) for t in toks] == [int(t[1]) for t in toks]
    md = (dist / "ModDescription.xml").read_text(encoding="utf-8")
    assert "<InstallationPath>FF9CustomMap-ow</InstallationPath>" in md  # matches Memoria FolderNames
    # fork-fidelity: ForkDonorPatch.txt maps each custom-id fork -> its donor real field id (so the engine's
    # real-fldMapNo-gated behaviors fire on the fork; read by the s24 DataPatchers patch). 300->30100, 301->30101.
    fdp = [ln for ln in (dist / "ForkDonorPatch.txt").read_text(encoding="utf-8").splitlines()
           if ln.strip() and not ln.startswith("#")]
    assert sorted(fdp) == ["30100 300", "30101 301"]


def test_build_campaign_seeds_and_gates_journey_global_flag(tmp_path):
    # The journey deploy's EXACT call: build_campaign(joined=, seed_blocks=) where the entry member
    # GATES a door on a journey-global flag AND the [journey.seed] SETS that flag by NAME. One build exercises
    # the three bugs that broke the journey-global tier end-to-end: (1) lint_campaign ignored the names;
    # (2) build_campaign didn't pass them to its own lint; (3) apply_seed_blocks injected the seed's named
    # [startup] flag AFTER FieldProject.load resolved names, so build.validate saw it as "unknown flag name".
    plan = campaign.new_campaign("XG", "FF9CustomMap-xg", tmp_path, id_base=30100)
    campaign.add_field(plan, tmp_path, name="SETTER")           # blank room (offline), becomes the entry
    campaign.add_field(plan, tmp_path, name="ROOM2")            # door target
    setter = tmp_path / "SETTER" / "setter.field.toml"
    setter.write_text(
        setter.read_text(encoding="utf-8")
        + '\n[[gateway]]\nto = 30101\nentrance = 0\n'
          'zone = [[-1100,-2400],[1100,-2400],[1100,-1750],[-1100,-1750]]\n'
          'requires_flag = "gate_b"\n',                         # the door resolves the journey-global name (bugs 1+2)
        encoding="utf-8", newline="\n")
    joined = _joined(gate_b=12000)                              # journey-global, above the campaign window
    seed = {"startup": {"flags": [{"flag": "gate_b", "value": 1}]}}   # the seed SETS it by NAME (bug 3)
    try:
        campaign.build_campaign(tmp_path / "campaign.toml", out=tmp_path / "dist",
                                joined=joined, seed_blocks=seed)
    except FileNotFoundError as e:                              # base templates not extracted on this machine
        if "extract-templates" in str(e):
            pytest.skip("base templates not extracted (run ff9mapkit extract-templates)")
        raise
    assert (tmp_path / "dist" / "DictionaryPatch.txt").is_file()


# ---- read-only resolved graph (campaign_graph + render_graph; pure, no game) ------------
def _graph_plan(entry="A"):
    """A 4-member synthetic campaign: A->B->C (B->C gated), a DANGLING edge A->GHOST, C has two onward
    SEAMS (overworld + portal), and D is wholly disconnected (unreachable + dead-end)."""
    members = [campaign.Member(300, 6000, "A", "borrow", 11, "", "A/A.field.toml", False),
               campaign.Member(301, 6001, "B", "editable", 5, "", "B/B.field.toml", True),
               campaign.Member(302, 6002, "C", "borrow", 11, "", "C/C.field.toml", False),
               campaign.Member(303, 6003, "D", "borrow", 11, "", "D/D.field.toml", False)]
    edges = [{"frm": "A", "to": "B", "entrance": 1, "story_conditional": False},
             {"frm": "B", "to": "C", "entrance": 2, "story_conditional": True},
             {"frm": "A", "to": "GHOST", "entrance": 0, "story_conditional": False}]      # not a member
    seams = [{"frm": "C", "to_real": "WORLDMAP", "kind": "overworld", "note": "1 op", "to_member": None},
             {"frm": "C", "to_real": 999, "kind": "portal", "note": "zone xx", "to_member": None},
             {"frm": "GHOST2", "to_real": 42, "kind": "scripted", "note": "stale", "to_member": None}]
    return campaign.CampaignPlan(name="ICE", mod_folder="M", id_base=6000, flag_base=8300,
                                 flags_per_field=64, entry_name=entry, entry_entrance=0,
                                 members=members, edges=edges, seams=seams)


def test_campaign_graph_resolves_edges_seams_reachability():
    g = campaign.campaign_graph(_graph_plan())
    by = g.by_name
    assert [n.name for n in g.nodes] == ["A", "B", "C", "D"]            # member (id) order preserved
    assert by["A"].is_entry and by["A"].out_edges == [{"to": "B", "entrance": 1, "gated": False}]
    assert by["B"].in_edges == [{"frm": "A", "entrance": 1, "gated": False}]
    assert by["B"].out_edges[0]["gated"] is True                       # story_conditional -> gated
    assert by["C"].out_edges == [] and len(by["C"].seams) == 2
    assert by["C"].dead_end is False                                   # has onward seams -> not a dead end
    assert by["D"].dead_end is True and by["D"].reachable is False
    assert g.unreachable == ["D"] and g.dead_ends == ["D"]
    assert all(n.reachable for n in g.nodes if n.name != "D")
    assert len(g.dangling_edges) == 1 and g.dangling_edges[0]["to"] == "GHOST"
    assert by["A"].out_edges == [{"to": "B", "entrance": 1, "gated": False}]  # dangling edge NOT an out-edge
    assert len(g.dangling_seams) == 1 and g.dangling_seams[0]["frm"] == "GHOST2"  # surfaced, not dropped
    assert len(by["C"].seams) == 2                                     # only the two member-rooted seams


def test_campaign_graph_verbatim_relaxes_reachability(tmp_path):
    # A VERBATIM fork ships the donor .eb whole, so its real (story-scripted / gated) connectivity is intact --
    # the static walk-in BFS can't see it, so a disconnected member must NOT read as unreachable (the whole-zone
    # red-X flood). A declarative campaign still flags it (its gateways ARE the edges).
    plan = _graph_plan()                                                # D is walk-in-disconnected
    assert campaign.campaign_graph(plan).unreachable == ["D"]           # declarative -> D unreachable (real)
    plan.verbatim = True
    g = campaign.campaign_graph(plan)
    assert g.unreachable == [] and all(n.reachable for n in g.nodes)    # verbatim -> no false-positive flood
    assert g.by_name["D"].reachable is True


def test_campaign_graph_entry_fallback():
    g = campaign.campaign_graph(_graph_plan(entry="NOPE"))
    assert g.entry_valid is False and g.entry == "A"                   # falls back to the first member
    assert g.by_name["A"].is_entry


def test_campaign_graph_tolerates_bad_entrance():
    plan = _graph_plan()
    plan.edges.append({"frm": "C", "to": "D", "entrance": "oops"})     # hand-edited / malformed entrance
    g = campaign.campaign_graph(plan)                                  # must NOT raise (tolerant contract)
    assert g.by_name["C"].out_edges[0]["entrance"] == 0                # coerced to 0, not a crash


def test_render_graph_text():
    txt = campaign.render_graph(_graph_plan())
    assert "campaign ICE" in txt and "entry: A (entrance 0)" in txt
    assert "-> B (entrance 1)" in txt and "[gated]" in txt
    assert "~> seam[overworld] -> WORLDMAP" in txt
    assert "UNREACHABLE FROM ENTRY: D" in txt
    assert "DANGLING EDGES" in txt and "A->GHOST" in txt
    assert "DANGLING SEAMS" in txt and "GHOST2->42" in txt             # stale seam surfaced, not dropped
    assert "needs-export" in txt                                       # B is an artless editable member
    assert "entry_field not a member" in campaign.render_graph(_graph_plan(entry="NOPE"))


def _stub_extract(monkeypatch, *, area=11):
    """Neutralize the two game-touching calls in _emit_logic_only_member so the TOML it EMITS can be
    asserted offline (the real path needs the install + UnityPy)."""
    def _extract_field(folder, out_dir, game=None, **kw):
        return {"field": str(folder), "area": area, "scrolling": False, "player_start": (10, 20),
                "camera": {"pitch_deg": 45.0, "fov_deg": 42.2}}

    def _content(folder, game, **kw):
        return "", None, {}
    monkeypatch.setattr(extract, "extract_field", _extract_field)
    monkeypatch.setattr(extract, "_content_for_import", _content)


def test_logic_only_member_records_its_donor_as_source_field(tmp_path, monkeypatch):
    """An EDITABLE (art-less) member must record `[field] source_field = <donor>`. That key is what
    ForkDonorPatch keys off -- build_mod emits `<forkId> <donorRealId>` from it -- so without it a member
    built standalone via `ff9mapkit build --out` silently lost every fork-donor behavior (off-mesh
    exemptions, name-keyed overlay occlusion, scroll binds). It also completes the pairing the member's
    text_block already assumes: the donor's own block IS granted on the strength of this key."""
    from ff9mapkit.build import _verbatim_donor_id
    _stub_extract(monkeypatch)
    _meta, p = campaign._emit_logic_only_member(
        "600", tmp_path, "MEMBER", 30100, {}, False, None, real_id=600)
    raw = tomllib.loads(p.read_text(encoding="utf-8"))
    assert raw["field"]["source_field"] == 600
    assert raw["field"]["text_block"] == 22          # the donor's own block -- the pairing this key justifies

    class _P:
        def __init__(self, raw): self.raw = raw
    assert _verbatim_donor_id(_P(raw)) == 600        # -> build_mod now emits "30100 600" for this member


def test_logic_only_member_omits_source_field_without_a_donor(tmp_path, monkeypatch):
    """No donor (a hand-authored member with no `source`, which reaches here as real_id 0/None) and a
    SELF-fork (donor == its own id) both emit no key -- mirroring build_campaign's own `real_id and
    new_id != real_id` guard, so the two donor maps agree instead of one inventing a self-mapping."""
    _stub_extract(monkeypatch)
    for real_id in (None, 0, 30100):
        _meta, p = campaign._emit_logic_only_member(
            "600", tmp_path, "MEMBER", 30100, {}, False, None, real_id=real_id)
        raw = tomllib.loads(p.read_text(encoding="utf-8"))
        assert "source_field" not in raw["field"], f"real_id={real_id} should emit no source_field"


def test_lint_persistent_pass_survives_malformed_member_tables(tmp_path):
    """The cross-member persistent pass must never CRASH the campaign lint on one member's typo -- a
    single-bracket [behavior.table], a scalar or nested `values`: it skips the row (the member's own
    validate reports it) and every OTHER member's findings still arrive."""
    unit = '\n[[npc]]\nname = "u"\npos = [0, 0]\n\n[[behavior.unit]]\nnpc = "u"\n[[behavior.unit.branch]]\ndo = { hold = [0, 0] }\n'
    bad = {
        "single-bracket": '\n[behavior]\n[behavior.table]\nname = "memo"\nid = 6004242\npersist = true\nvalues = [1]\n' + unit,
        "scalar values": '\n[behavior]\n[[behavior.table]]\nname = "memo"\nid = 6004242\npersist = true\nvalues = 3\n' + unit,
        "nested values": '\n[behavior]\n[[behavior.table]]\nname = "memo"\nid = 6004242\npersist = true\nvalues = [[1, 2]]\n' + unit,
    }
    for i, (label, text) in enumerate(bad.items()):
        root = tmp_path / str(i)
        plan = _lint_plan(root, member_content={"A": text, "B": _persist_member("[1, 2, 3]")})
        errs, warns = campaign.lint_campaign(plan, root)       # must not raise
        assert isinstance(errs, list), label
