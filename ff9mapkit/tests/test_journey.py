"""Tests for the multi-campaign journey ASSEMBLER (journey.py) -- the offline core.

All pure: fixture campaigns are written by hand (minimal valid campaign.toml + member field.tomls), so the
namespace guarantee (global id disjointness across every campaign of every journey), lint, resolution, and
the hub fold-in are exercised with NO game install. The deploy ORCHESTRATION (build each campaign at its
band, wire links, deploy the hub) is the in-game step and is not tested here."""

import tomllib
from pathlib import Path

import pytest

from ff9mapkit import campaign, hub, journey
from ff9mapkit.campaign import CampaignPlan, Member
from ff9mapkit.flags import CHOICE_SCRATCH_FLOOR, FIRST_SAFE_FLAG


def test_shared_text_blocks_flags_cross_campaign_collisions(tmp_path):
    """A dialogue text block (mesID) shipped by >1 campaign dist collides when the folders stack."""
    import types
    def _dist(name, blocks):
        d = tmp_path / name / "FF9_Data" / "embeddedasset" / "text" / "us" / "field"
        d.mkdir(parents=True)
        for b in blocks:
            (d / f"{b}.mes").write_text("x", encoding="utf-8")
        return tmp_path / name
    dists = {"prim": _dist("prim", [2]), "acas": _dist("acas", [2, 3]), "evil": _dist("evil", [4])}
    steps = [types.SimpleNamespace(folder=k, mod_folder=f"FF9CustomMap-{k}") for k in dists]
    # block 2 is shipped by BOTH prim + acas -> collision; 3 (acas-only) + 4 (evil-only) are clear
    assert journey.shared_text_blocks(steps, dists) == [(2, ("FF9CustomMap-acas", "FF9CustomMap-prim"))]
    assert journey.shared_text_blocks(steps, {}) == []                          # no dists -> nothing to compare
    assert journey.shared_text_blocks(steps, {"prim": dists["prim"]}) == []     # single campaign -> no collision


def test_text_block_windows_disjoint_per_campaign():
    """Each campaign gets a disjoint custom text-block window, laid end-to-end (span = member count) -- so no two
    campaigns can land on the same mesID. The cross-campaign text-shadow cure's window assignment."""
    import types
    j = types.SimpleNamespace(campaigns=["a", "b", "c"])
    plans = {"a": (types.SimpleNamespace(members=[0, 1, 2]), None),     # 3 members -> span 3
             "b": (types.SimpleNamespace(members=[0]), None),           # 1 member  -> span 1
             "c": (types.SimpleNamespace(members=[0, 1]), None)}        # 2 members -> span 2
    base = journey.TEXT_BLOCK_BASE
    assert journey._text_block_windows([j], plans) == {"a": base, "b": base + 3, "c": base + 4}


# ---- fixture builders (no game) ---------------------------------------------------------
def _make_campaign(root, folder, *, members, id_base, flags_per_field=64, entry=None,
                   seams=None, edges=None, mod_folder="FF9CustomMap-test", sources=None):
    """Write a minimal but VALID campaign folder: campaign.toml + a parseable field.toml per member.
    ``sources`` (name -> donor real id) sets a member's real_id (default 0) -- needed to exercise a boundary
    door that lands straight in the NEXT campaign (the precise field_remap path)."""
    cdir = root / folder
    cdir.mkdir(parents=True, exist_ok=True)
    sources = sources or {}
    plan = CampaignPlan(name=folder, mod_folder=mod_folder, id_base=id_base, flag_base=FIRST_SAFE_FLAG,
                        flags_per_field=flags_per_field, entry_name=entry or members[0], entry_entrance=0)
    for i, name in enumerate(members):
        mdir = cdir / name
        mdir.mkdir(parents=True, exist_ok=True)
        (mdir / f"{name}.field.toml").write_text(
            f'[field]\nid = {id_base + i}\nname = "{name}"\narea = 11\ntext_block = 1073\n',
            encoding="utf-8", newline="\n")
        plan.members.append(Member(real_id=int(sources.get(name, 0)), new_id=id_base + i, name=name,
                                   mode="native", src_area=11, folder="",
                                   toml_rel=f"{name}/{name}.field.toml", needs_export=False))
    plan.edges = edges or []
    plan.seams = seams or []
    (cdir / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8", newline="\n")
    return cdir


def _hub_table():
    return ('[hub]\nname = "WORLD_HUB"\nid = 4500\narea = 21\n'
            'borrow_bg = "GRGR_MAP420_GR_CEN_0"\ncamera = "camera_hub.bgx"\ntext_block = 8\n\n')


def _write_manifest(root, body, *, with_hub=True):
    text = (_hub_table() if with_hub else "") + body
    p = root / "journeys.toml"
    p.write_text(text, encoding="utf-8", newline="\n")
    return p


def test_lint_journey_leak_kind_and_exits(tmp_path):
    # ca leaks to 999 via a SCRIPTED warp (-> FORCED) and to 888 via a PORTAL door (-> walk-out); neither is forked
    _make_campaign(tmp_path, "ca", members=["A1", "A2"], id_base=6000, sources={"A1": 100, "A2": 101},
                   seams=[{"frm": "A1", "to_real": 999, "kind": "scripted", "note": ""},
                          {"frm": "A2", "to_real": 888, "kind": "portal", "note": ""}])
    body = ('[[journey]]\nid = "j"\nname = "J"\ncampaigns = ["ca"]\n'
            'entry = { campaign = "ca", field = "A1" }\n')
    _, warns = journey.lint_manifest(journey.load_journeys(_write_manifest(tmp_path, body)))
    assert any("999" in w and "FORCED" in w for w in warns), warns       # scripted leak -> FORCED (softlock)
    assert any("888" in w and "door" in w for w in warns), warns         # portal leak -> walk-out door
    # declaring both as intended boundaries silences them
    m2 = journey.load_journeys(_write_manifest(tmp_path, body + "exits = [999, 888]\n"))
    assert m2.journeys[0].exits == (999, 888)
    _, warns2 = journey.lint_manifest(m2)
    assert not any("999" in w or "888" in w for w in warns2), warns2


# ---- loader (structural) ----------------------------------------------------------------
def test_load_bare_and_multi(tmp_path):
    _make_campaign(tmp_path, "evil_forest", members=["EVF_START", "EVF_EXIT"], id_base=6000,
                   seams=[{"frm": "EVF_EXIT", "to_real": "WORLDMAP", "kind": "overworld", "note": "exit"}])
    _make_campaign(tmp_path, "ice_cavern", members=["IC_ENT", "IC_DEEP"], id_base=6100)
    p = _write_manifest(tmp_path, """
[[journey]]
id = "treno"
name = "Treno, City of Nobles"
entry = 4501
set_scenario = 7550

[[journey]]
id = "escape_ice"
name = "Escape to the Ice Cavern"
campaigns = ["evil_forest", "ice_cavern"]
entry = { campaign = "evil_forest", field = "EVF_START" }
[journey.seed]
scenario = 0
party = ["Zidane", "Vivi"]
[[journey.link]]
from = { campaign = "evil_forest", field = "EVF_EXIT" }
to = { campaign = "ice_cavern", field = "IC_ENT" }
""")
    m = journey.load_journeys(p)
    assert [j.id for j in m.journeys] == ["treno", "escape_ice"]
    treno, ice = m.journeys
    assert treno.is_bare and treno.entry.field == 4501 and treno.set_scenario == 7550
    assert not ice.is_bare and ice.campaigns == ["evil_forest", "ice_cavern"]
    assert ice.entry.campaign == "evil_forest" and ice.entry.field == "EVF_START"
    assert ice.seed.scenario == 0 and ice.seed.party == ["Zidane", "Vivi"]
    assert len(ice.links) == 1 and ice.links[0].src_field == "EVF_EXIT"
    assert ice.links[0].dst.campaign == "ice_cavern" and ice.links[0].dst.field == "IC_ENT"


def test_load_link_seam_alias(tmp_path):
    """The handoff schema's `from = {campaign, seam}` is accepted as an alias for `field`."""
    p = _write_manifest(tmp_path, """
[[journey]]
id = "a"
campaigns = ["c1", "c2"]
entry = { campaign = "c1", field = "ROOT" }
[[journey.link]]
from = { campaign = "c1", seam = "BORDER" }
to = { campaign = "c2", field = "ENTRY" }
""")
    m = journey.load_journeys(p)
    assert m.journeys[0].links[0].src_field == "BORDER"


@pytest.mark.parametrize("body,msg", [
    ('[[journey]]\nname = "x"\nentry = 1\n', "missing required key 'id'"),
    ('[[journey]]\nid = "x"\n', "missing required key 'entry'"),
    ('[[journey]]\nid = "x"\ncampaigns = ["c1"]\nentry = 4501\n', "multi-campaign entry must be"),
    ('[[journey]]\nid = "x"\nentry = { campaign = "c1", field = "A" }\n', "lists no 'campaigns'"),
    ('[[journey]]\nid = "x"\nentry = 4501\n[[journey.link]]\nfrom = { campaign = "c", field = "A" }\n'
     'to = 5\n', "bare single-field journey can't have"),
])
def test_load_structural_errors(tmp_path, body, msg):
    p = _write_manifest(tmp_path, body)
    with pytest.raises(journey.JourneyError, match=msg):
        journey.load_journeys(p)


def test_not_a_manifest(tmp_path):
    p = tmp_path / "x.toml"
    p.write_text("[something]\nelse = 1\n", encoding="utf-8")
    with pytest.raises(journey.JourneyError, match="not a journeys manifest"):
        journey.load_journeys(p)


# ---- resolution -------------------------------------------------------------------------
def test_resolve_multi_campaign(tmp_path):
    _make_campaign(tmp_path, "evil_forest", members=["EVF_START", "EVF_EXIT"], id_base=6000,
                   seams=[{"frm": "EVF_EXIT", "to_real": "WORLDMAP", "kind": "overworld", "note": "exit"}])
    _make_campaign(tmp_path, "ice_cavern", members=["IC_ENT", "IC_DEEP"], id_base=6100, flags_per_field=32)
    p = _write_manifest(tmp_path, """
[[journey]]
id = "escape_ice"
campaigns = ["evil_forest", "ice_cavern"]
entry = { campaign = "evil_forest", field = "EVF_START" }
[[journey.link]]
from = { campaign = "evil_forest", field = "EVF_EXIT" }
to = { campaign = "ice_cavern", field = "IC_ENT" }
""")
    m = journey.load_journeys(p)
    plans = journey.load_campaign_plans(m)
    rj = journey.resolve_journey(m.journeys[0], plans, m.journeys)
    assert rj.entry_id == 6000                                  # EVF_START member id
    assert rj.campaign_ids == {"evil_forest": [6000, 6001], "ice_cavern": [6100, 6101]}
    # flag windows laid end-to-end from FIRST_SAFE_FLAG: forest 2*64, cavern 2*32
    assert rj.flag_windows["evil_forest"] == (FIRST_SAFE_FLAG, FIRST_SAFE_FLAG + 127, 64)
    assert rj.flag_windows["ice_cavern"] == (FIRST_SAFE_FLAG + 128, FIRST_SAFE_FLAG + 191, 32)
    assert rj.links == [{"src_campaign": "evil_forest", "src_field": "EVF_EXIT", "src_id": 6001,
                         "dst_campaign": "ice_cavern", "dst_field": "IC_ENT", "dst_id": 6100,
                         "dst_entrance": 0}]


def test_leftover_boundary_placeholder_is_tolerated(tmp_path):
    # A legacy BOUNDARY_MEMBER placeholder must NOT crash resolve, and is now just an obsolete WARNING -- links
    # auto-wire from the seams, so it's not needed. cb is still reached (via the auto-wired overworld hop).
    _two_campaigns(tmp_path)                                       # ca has an overworld exit; cb forked
    p = _write_manifest(tmp_path, """
[[journey]]
id = "ff9disc1"
campaigns = ["ca", "cb"]
entry = { campaign = "ca", field = "A1" }
[[journey.link]]
from = { campaign = "ca", field = "BOUNDARY_MEMBER" }
to = { campaign = "cb", field = "B1" }
""")
    m = journey.load_journeys(p)
    rj = journey.resolve_journey(m.journeys[0], journey.load_campaign_plans(m), m.journeys)   # must NOT raise
    assert rj.entry_id == 6000
    assert any(l["src_campaign"] == "ca" and l["dst_campaign"] == "cb" for l in rj.links)  # cb auto-wired
    errors, warnings = journey.lint_manifest(m)
    assert not any("BOUNDARY_MEMBER" in e for e in errors)        # no longer an ERROR (obsolete placeholder)
    assert any("placeholder" in w and "auto-wire" in w for w in warnings)
    assert not any("neither a member name nor a field id" in e for e in errors)


def test_campaign_connectivity_from_real_seams(tmp_path):
    # the oracle reads each campaign's REAL .eb seams (not zones/id order): a seam landing in a sibling's donor
    # id -> a cross-campaign edge; one landing nowhere-forked -> external; WORLDMAP -> world map.
    _make_campaign(tmp_path, "ca", members=["A1", "A2"], id_base=6000, sources={"A1": 100, "A2": 101},
                   seams=[{"frm": "A2", "to_real": 200, "kind": "scripted", "note": ""},   # -> cb (real 200)
                          {"frm": "A2", "to_real": 200, "kind": "scripted", "note": ""},   # dup target (dedup display)
                          {"frm": "A1", "to_real": 999, "kind": "scripted", "note": ""}])  # forked by nobody -> external
    _make_campaign(tmp_path, "cb", members=["B1", "B2"], id_base=6100, sources={"B1": 200, "B2": 201},
                   seams=[{"frm": "B1", "to_real": "WORLDMAP", "kind": "overworld", "note": ""}])
    plans = {k: campaign.load_campaign(tmp_path / k / "campaign.toml") for k in ("ca", "cb")}
    conn = journey.campaign_connectivity(["ca", "cb"], plans)
    assert list(conn["ca"]["to"]) == ["cb"] and conn["ca"]["to"]["cb"][0] == ("A2", 200, "scripted")
    assert conn["ca"]["external"] == [("A1", 999, "scripted")]
    assert conn["cb"]["to"] == {} and conn["cb"]["worldmap"] == [("B1", "overworld")]
    assert journey.connection_targets(conn["ca"]) == "cb (via 200 scripted)"   # deduped + warp kind
    # an edge NOT in the wired set is flagged [NOT wired]; the leak id surfaces
    rep = "\n".join(journey.render_connectivity(["ca", "cb"], plans))   # wired empty -> everything flagged
    assert "ca:" in rep and "-> cb (via 200 scripted)" in rep and "[NOT wired]" in rep
    assert "leak(s) to unforked fields (999)" in rep                  # the external 999 surfaces with its id
    # ...and DROPS the tag once that pair IS wired
    rep2 = "\n".join(journey.render_connectivity(["ca", "cb"], plans, wired={("ca", "cb")}))
    assert "-> cb (via 200 scripted)" in rep2 and "[NOT wired]" not in rep2.split("ca:")[1].split("\n")[0]


def test_auto_seam_links_one_per_field_warp(tmp_path):
    # a member warping to SEVERAL fields in a sibling must get ONE link PER field (else the others leak); a
    # Field() to a donor forked by TWO siblings wires ONCE (first sibling -- no conflicting double-remap).
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=6000, sources={"A1": 100},
                   seams=[{"frm": "A1", "to_real": tr, "kind": "scripted", "note": ""} for tr in (200, 201, 202, 300)])
    _make_campaign(tmp_path, "cb", members=["B1", "B2", "B3"], id_base=6100,
                   sources={"B1": 200, "B2": 201, "B3": 202})
    _make_campaign(tmp_path, "cc", members=["C1"], id_base=6300, sources={"C1": 300})
    plain = {k: campaign.load_campaign(tmp_path / k / "campaign.toml") for k in ("ca", "cb", "cc")}
    links = journey.auto_seam_links(["ca", "cb", "cc"], plain)
    a1 = [l for l in links if l["src_field"] == "A1"]
    # 3 distinct warps into cb (200/201/202) + 1 into cc (300) = 4 links, each a DISTINCT arrival id
    assert len(a1) == 4 and len({l["dst_id"] for l in a1}) == 4
    assert {l["dst_field"] for l in a1 if l["dst_campaign"] == "cb"} == {"B1", "B2", "B3"}
    # exclude_members suppresses the whole member
    assert journey.auto_seam_links(["ca", "cb", "cc"], plain, exclude_members={("ca", "A1")}) == []


def test_auto_seam_links_tolerates_orphaned_seam_frm(tmp_path):
    # a seam whose `frm` is NOT a member (a stringified real id from a stale/hand-edited campaign.toml) must NOT
    # KeyError the whole deploy/lint pipeline -- skip it. (review MEDIUM: new_id[a][frm] was a raw subscript.)
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=6000, sources={"A1": 100},
                   seams=[{"frm": "GHOST", "to_real": 200, "kind": "scripted", "note": ""},     # frm not a member
                          {"frm": "999", "to_real": "WORLDMAP", "kind": "overworld", "note": ""}])
    _make_campaign(tmp_path, "cb", members=["B1"], id_base=6100, sources={"B1": 200})
    plain = {k: campaign.load_campaign(tmp_path / k / "campaign.toml") for k in ("ca", "cb")}
    links = journey.auto_seam_links(["ca", "cb"], plain)             # must NOT raise
    assert all(l["src_field"] in {"A1"} for l in links)             # the GHOST/999 orphan seams are skipped


def test_connectivity_shared_donor_names_all_siblings(tmp_path):
    # a donor real id (300) forked by TWO siblings (cb, cc) -> a seam landing there names BOTH, not last-wins.
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=6000, sources={"A1": 100},
                   seams=[{"frm": "A1", "to_real": 300, "kind": "scripted", "note": ""}])
    _make_campaign(tmp_path, "cb", members=["B1"], id_base=6100, sources={"B1": 300})   # forks real 300
    _make_campaign(tmp_path, "cc", members=["C1"], id_base=6200, sources={"C1": 300})   # ALSO forks real 300
    plans = {k: campaign.load_campaign(tmp_path / k / "campaign.toml") for k in ("ca", "cb", "cc")}
    conn = journey.campaign_connectivity(["ca", "cb", "cc"], plans)
    assert set(conn["ca"]["to"]) == {"cb", "cc"}                      # both siblings named (not just the last)


def test_resolve_bare(tmp_path):
    p = _write_manifest(tmp_path, '[[journey]]\nid = "treno"\nentry = 4501\nset_scenario = 7550\n')
    m = journey.load_journeys(p)
    rj = journey.resolve_journey(m.journeys[0], {}, m.journeys)
    assert rj.entry_id == 4501 and rj.flag_windows == {} and rj.links == []


# ---- lint: the global id-disjointness guarantee (the whole job) -------------------------
def _two_campaigns(tmp_path, base_a=6000, base_b=6100):
    _make_campaign(tmp_path, "ca", members=["A1", "A2"], id_base=base_a, mod_folder="FF9CustomMap-ca",
                   seams=[{"frm": "A2", "to_real": "WORLDMAP", "kind": "overworld", "note": "x"}])
    _make_campaign(tmp_path, "cb", members=["B1", "B2"], id_base=base_b, mod_folder="FF9CustomMap-cb")


def test_lint_clean(tmp_path):
    _two_campaigns(tmp_path)
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["ca", "cb"]
entry = { campaign = "ca", field = "A1" }
[[journey.link]]
from = { campaign = "ca", field = "A2" }
to = { campaign = "cb", field = "B1" }
""")
    errors, warnings = journey.lint_manifest(journey.load_journeys(p))
    assert errors == []


def test_lint_id_collision_across_campaigns(tmp_path):
    _two_campaigns(tmp_path, base_a=6000, base_b=6000)            # both bands start at 6000 -> collide
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["ca", "cb"]
entry = { campaign = "ca", field = "A1" }
[[journey.link]]
from = { campaign = "ca", field = "A2" }
to = { campaign = "cb", field = "B1" }
""")
    errors, _ = journey.lint_manifest(journey.load_journeys(p))
    assert any("claimed by BOTH" in e and "6000" in e for e in errors)


def test_lint_bare_entry_collides_with_campaign(tmp_path):
    _make_campaign(tmp_path, "ca", members=["A1", "A2"], id_base=6000)
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["ca"]
entry = { campaign = "ca", field = "A1" }

[[journey]]
id = "bare"
entry = 6001
""")
    errors, _ = journey.lint_manifest(journey.load_journeys(p))
    assert any("claimed by BOTH" in e and "6001" in e for e in errors)


# --- rooms' FILE names are one namespace across every campaign, exactly like the ids ------------------------------

_JOIN = """
[[journey]]
id = "arc"
campaigns = ["village", "cave"]
entry = { campaign = "village", field = "ROOM1" }
"""


def _rename_file(root, folder, room, name):
    """Give a room's own file another ``[field] name`` (the cure the lint names); the campaign keeps its own."""
    f = root / folder / room / f"{room}.field.toml"
    f.write_text(f.read_text(encoding="utf-8").replace(f'name = "{room}"', f'name = "{name}"'), encoding="utf-8")


def test_two_campaigns_with_a_same_named_room_are_refused(tmp_path):
    # EVT_ROOM1.eb exists once per mod folder and the highest folder wins, so cave's ROOM1 ran village's script --
    # and lint-journey, which compares ids, said nothing.
    _make_campaign(tmp_path, "village", members=["ROOM1", "SQUARE"], id_base=6000)
    _make_campaign(tmp_path, "cave", members=["Room1", "PIT"], id_base=6100)       # Windows: the same file
    man = journey.load_journeys(_write_manifest(tmp_path, _JOIN))
    errors, _ = journey.lint_manifest(man)
    assert len(errors) == 1 and "'village' and 'cave' each have a room built as ROOM1" in errors[0], errors
    assert "cave/Room1/Room1.field.toml" in errors[0] and 'name = "CAVE_ROOM1"' in errors[0], errors
    assert "SQUARE" not in errors[0] and "PIT" not in errors[0], errors

    _rename_file(tmp_path, "cave", "Room1", "CAVE_ROOM1")                          # ... and the cure it names works
    assert journey.lint_manifest(journey.load_journeys(tmp_path / "journeys.toml"))[0] == []
    _ids, eb, _scene = journey._journey_registrations(journey.build_deploy_plan(man))
    assert set(eb) == {"EVT_ROOM1", "EVT_SQUARE", "EVT_CAVE_ROOM1", "EVT_PIT"}, "the install's own name sweep agrees"


def test_a_room_named_like_the_hub_is_refused(tmp_path):
    _make_campaign(tmp_path, "village", members=["ROOM1", "WORLD_HUB"], id_base=6000)
    p = _write_manifest(tmp_path, _JOIN.replace(', "cave"', ""))                   # _hub_table's name: WORLD_HUB
    errors, _ = journey.lint_manifest(journey.load_journeys(p))
    assert len(errors) == 1 and "the hub and a room of campaign 'village' are both built as WORLD_HUB" in errors[0]


def test_links_of_two_campaigns_same_named_rooms_stay_apart(tmp_path):
    # both campaigns call their last room EXIT (their files do not share a name): the plan merged the two rooms'
    # warps into one patch of village's script, and left cave's exit pointing at the real game.
    _make_campaign(tmp_path, "village", members=["V1", "EXIT"], id_base=6000, sources={"V1": 100, "EXIT": 101},
                   seams=[{"frm": "EXIT", "to_real": 200, "kind": "portal", "note": ""}], mod_folder="M-village")
    _make_campaign(tmp_path, "cave", members=["C1", "EXIT"], id_base=6100, sources={"C1": 200, "EXIT": 201},
                   seams=[{"frm": "EXIT", "to_real": 300, "kind": "portal", "note": ""}], mod_folder="M-cave")
    _make_campaign(tmp_path, "tower", members=["T1"], id_base=6200, sources={"T1": 300}, mod_folder="M-tower")
    _rename_file(tmp_path, "cave", "EXIT", "CAVE_EXIT")
    man = journey.load_journeys(_write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["village", "cave", "tower"]
entry = { campaign = "village", field = "V1" }
"""))
    assert journey.lint_manifest(man)[0] == []
    links = {lk.eb_name: (lk.src_mod_folder, lk.remap) for lk in journey.build_deploy_plan(man).links}
    assert links == {"EVT_EXIT": ("M-village", {200: 6100}), "EVT_CAVE_EXIT": ("M-cave", {300: 6200})}, links


def _new_hub(root, *rows):
    """A new hub in ``root``, with these rows added to its journeys.toml. Returns that file."""
    p = journey.new_hub(hub_name="Hub").write(root)
    p.write_text(p.read_text(encoding="utf-8") + "".join("\n" + r for r in rows), encoding="utf-8")
    return p


def test_a_new_hub_and_the_rows_in_it(tmp_path):
    p = journey.new_hub(hub_name="World Hub", hub_id=4600).write(tmp_path)
    m = journey.load_journeys(p)
    assert m.hub_room == tmp_path / "World_Hub" / "world_hub.field.toml" and m.journeys == []
    assert (m.hub["id"], m.hub["name"]) == (4600, "World_Hub"), "a spaced hub name is coerced to an EVT/FBG token"
    assert all(f.read_text(encoding="utf-8").isascii() for f in (p, m.hub_room)), "hand-edited files must be ASCII"
    # an empty hub (no rows) is a WARNING, not a hard error (a valid fill-me-in scaffold)
    eerr, ewarn = journey.lint_manifest(m)
    assert eerr == [] and len(ewarn) == 1 and "add a journey" in ewarn[0], (eerr, ewarn)
    # add two bare rows -> they parse, resolve, and lint clean
    p.write_text(p.read_text(encoding="utf-8") + "\n" + journey.render_journey_row("dali", "Dali", 4100, scenario=2600)
                 + "\n" + journey.render_journey_row("treno", "Treno", 4501), encoding="utf-8")
    for fid in (4100, 4501):                                     # the two fields they start in, beside the file
        (tmp_path / f"F{fid}.field.toml").write_text(f"[field]\nid = {fid}\n", encoding="utf-8")
    m2 = journey.load_journeys(p)
    assert [(j.id, j.entry.field, j.hub_scenario) for j in m2.journeys] == [("dali", 4100, 2600), ("treno", 4501, None)]
    assert journey.lint_manifest(m2) == ([], [])


def test_render_journey_row_validates():
    with pytest.raises(journey.JourneyError):
        journey.render_journey_row("bad slug!", "X", 4100)      # slug must be A-Z/0-9/_
    with pytest.raises(journey.JourneyError):
        journey.render_journey_row("ok", "X", "not-an-int")     # entry must be a field id


def test_remove_journey_row(tmp_path):
    p = _new_hub(tmp_path, *(journey.render_journey_row(i, i.upper(), f) for i, f in (("a", 4100), ("b", 4200), ("c", 4300))))
    t2 = journey.remove_journey_row(p.read_text(encoding="utf-8"), "b")          # remove the MIDDLE row
    p.write_text(t2, encoding="utf-8")
    assert [j.id for j in journey.load_journeys(p).journeys] == ["a", "c"], "middle gone, rest intact"
    assert all(ord(ch) < 128 for ch in t2)
    with pytest.raises(journey.JourneyError):
        journey.remove_journey_row(t2, "nope")


def test_remove_journey_row_keeps_other_subtables(tmp_path):
    # removing journey 'b' must NOT eat journey 'a's [journey.seed] subtable (block boundary = next [[journey]])
    t = ('[hub]\nname = "H"\nid = 4600\n\n'
         '[[journey]]\nid = "a"\ncampaigns = ["ca"]\nentry = { campaign = "ca", field = "A1" }\n'
         '[journey.seed]\nscenario = 2600\n\n'
         '[[journey]]\nid = "b"\nname = "B"\nentry = 4200\n')
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=6000)
    p = tmp_path / "journeys.toml"
    p.write_text(journey.remove_journey_row(t, "b"), encoding="utf-8")
    m = journey.load_journeys(p)
    assert [j.id for j in m.journeys] == ["a"] and m.journeys[0].seed.scenario == 2600, "a's seed survived"


#: Two rows with a comment above each, and the file's shared flags below them.
_KEPT = """# my stories
[hub]
name = "H"
id = 4600

# the first one: a cliff
[[journey]]
id = "a"
entry = 4100
# [[journey.link]]
# from = { }

# notes about the cliff

# the second one: a village
[[journey]]
campaigns = ["cave/village", "mine"]   # a story with a card
[[journey.link]]
from = 1
to = 2

# shared by them all
[[flag]]
name = "bell"
index = 14000
"""


def _says(text):
    """The lines of a file without the empty ones, which an edit may leave behind singly."""
    assert "\n\n\n" not in text
    return [ln for ln in text.splitlines() if ln.strip()]


def test_removing_a_row_leaves_what_is_not_about_it():
    """A row used to run to the next [[journey]] or to the end of the file, so the last one took the shared flags along,
    and every other one the comment above the next."""
    t = journey.remove_journey_row(_KEPT, "village")                             # a story is called after its folder
    assert t == _KEPT[:_KEPT.index("# the second one")] + _KEPT[_KEPT.index("# shared by them all"):]
    t = journey.remove_journey_row(_KEPT, "a")
    assert t == _KEPT[:_KEPT.index("# the first one")] + _KEPT[_KEPT.index("# the second one"):]
    t = journey.remove_journey_row(t, "village")
    assert tomllib.loads(t) == {"hub": {"name": "H", "id": 4600}, "flag": [{"name": "bell", "index": 14000}]}
    crlf = _KEPT.replace("\n", "\r\n")
    assert journey.remove_journey_row(crlf, "village").replace("\r\n", "\n") == journey.remove_journey_row(_KEPT, "village")


def test_tuning_a_row_puts_the_tables_under_it():
    tuning = {"character": [{"character": "Vivi", "magic": 50}], "unknown": [{"x": 1}]}
    rows = {jid: journey.set_journey_tuning(_KEPT, jid, tuning) for jid in ("a", "village")}
    for k, t in enumerate(rows.values()):
        assert tomllib.loads(t)["journey"][k]["tuning"] == {"character": [{"character": "Vivi", "magic": 50}]}
        assert t.index("[[journey.tuning.character]]") < t.index("# shared by them all")
        assert [ln for ln in _says(_KEPT) if ln not in _says(t)] == []
        assert journey.set_journey_tuning(t, "a" if k == 0 else "village", tuning) == t
        assert _says(journey.set_journey_tuning(t, "a" if k == 0 else "village", {})) == _says(_KEPT)
    said = rows["a"].replace("[[journey.tuning.character]]", "# faster spells\n[[journey.tuning.character]]")
    more = journey.set_journey_tuning(said, "a", {**tuning, "leveling": [{"level": 1, "exp": 10}]})
    assert "# faster spells\n[[journey.tuning.character]]" in more and "exp = 10\n\n# [[journey.link]]" in more
    assert _says(journey.set_journey_tuning(said, "a", {})) == _says(_KEPT), "with nothing to be about, the comment goes too"
    with pytest.raises(journey.JourneyError, match="no journey 'b' to tune"):
        journey.set_journey_tuning(_KEPT, "b", {})


def test_a_row_for_a_story_of_your_own(tmp_path):
    t = journey.render_story_row(["towns/dali", "mine"])
    assert tomllib.loads(t) == {"journey": [{"campaigns": ["towns/dali", "mine"]}]} and "towns/dali/campaign.toml" in t
    assert journey.row_id(tomllib.loads(t)["journey"][0]) == "dali"
    t = journey.render_story_row(["dali"], jid="DALI_2")
    assert journey.row_id(tomllib.loads(t)["journey"][0]) == "DALI_2"
    with pytest.raises(journey.JourneyError, match="at least one campaign"):
        journey.render_story_row([])


def test_render_journey_seed():
    assert journey.render_journey_seed() == ""                                   # nothing set -> empty
    t = journey.render_journey_seed(scenario=2600, party=["Zidane", "Vivi", ""])  # blanks dropped
    assert t.startswith("[journey.seed]") and "scenario = 2600" in t and 'party = ["Zidane", "Vivi"]' in t
    assert all(ord(c) < 128 for c in t)


def test_set_journey_seed_upserts_and_removes(tmp_path):
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=6000)
    base = ('[hub]\nname = "H"\nid = 4600\n\n'
            '[[journey]]\nid = "a"\ncampaigns = ["ca"]\nentry = { campaign = "ca", field = "A1" }\n\n'
            '[[journey]]\nid = "z"\nname = "Z"\nentry = 4200\n')
    p = tmp_path / "journeys.toml"
    # ADD a seed to the multi-campaign journey 'a', preserving the bare journey 'z'
    t = journey.set_journey_seed(base, "a", scenario=2600, party=["Zidane", "Vivi"])
    p.write_text(t, encoding="utf-8")
    m = journey.load_journeys(p)
    ja = next(j for j in m.journeys if j.id == "a")
    assert ja.seed.scenario == 2600 and ja.seed.party == ["Zidane", "Vivi"]
    assert [j.id for j in m.journeys] == ["a", "z"], "the other journey survived"
    # REPLACE (a single seed table, new values)
    t2 = journey.set_journey_seed(t, "a", scenario=2700, party=["Zidane", "Vivi", "Dagger"])
    assert t2.count("[journey.seed]") == 1
    p.write_text(t2, encoding="utf-8")
    ja2 = next(j for j in journey.load_journeys(p).journeys if j.id == "a")
    assert ja2.seed.scenario == 2700 and ja2.seed.party == ["Zidane", "Vivi", "Dagger"]
    # REMOVE (both empty)
    t3 = journey.set_journey_seed(t2, "a", scenario=None, party=[])
    assert "[journey.seed]" not in t3
    p.write_text(t3, encoding="utf-8")
    assert next(j for j in journey.load_journeys(p).journeys if j.id == "a").seed.is_empty
    with pytest.raises(journey.JourneyError):
        journey.set_journey_seed(t3, "nope", scenario=1)


def test_set_journey_seed_preserves_links(tmp_path):
    # a multi-campaign journey with a [[journey.link]] keeps it when the seed is upserted (seed inserts BEFORE it)
    _make_campaign(tmp_path, "ca", members=["A1", "A2"], id_base=6000)
    _make_campaign(tmp_path, "cb", members=["B1"], id_base=6100)
    base = ('[hub]\nname = "H"\nid = 4600\n\n'
            '[[journey]]\nid = "a"\ncampaigns = ["ca", "cb"]\n'
            'entry = { campaign = "ca", field = "A1" }\n'
            '[[journey.link]]\nfrom = { campaign = "ca", field = "A2" }\nto = { campaign = "cb", field = "B1" }\n')
    t = journey.set_journey_seed(base, "a", party=["Vivi"])
    assert "[[journey.link]]" in t and t.index("[journey.seed]") < t.index("[[journey.link]]")
    p = tmp_path / "journeys.toml"
    p.write_text(t, encoding="utf-8")
    ja = next(j for j in journey.load_journeys(p).journeys if j.id == "a")
    assert ja.seed.party == ["Vivi"] and len(ja.links) == 1


def test_set_journey_seed_keeps_what_the_dialog_does_not_show(tmp_path):
    """The Workspace's dialog writes a beat and a party. Saving it replaced the whole [journey.seed] table, so the
    flags, items and equipment written there were gone."""
    base = ('[hub]\nname = "H"\nid = 4600\n\n'
            '[[journey]]\nid = "a"\nentry = 4100\n'
            '[journey.seed]\n# why this beat\nscenario = 2600   # the old beat\n'
            'party = [\n  "Zidane",\n  "Vivi",   # scared\n]\n'
            'flags = [{ flag = 8720, value = 1 }]\ninventory = [["Potion", 5]]\n'
            '[[journey.seed.equipment]]\ncharacter = "Vivi"\nweapon = "Mage Masher"\n\n'
            '[[journey]]\nid = "z"\nentry = 4200\nset_scenario = 9\n')
    p = tmp_path / "journeys.toml"

    def seed(text, jid="a"):
        p.write_text(text, encoding="utf-8")
        return next(j for j in journey.load_journeys(p).journeys if j.id == jid).seed

    kept = {"flags": [{"flag": 8720, "value": 1}], "inventory": [["Potion", 5]],
            "equipment": [{"character": "Vivi", "weapon": "Mage Masher"}]}
    t = journey.set_journey_seed(base, "a", scenario=2700, party=["Steiner"])
    assert seed(t).raw == {"scenario": 2700, "party": ["Steiner"], **kept}
    assert "# why this beat" in t and t.count("[journey.seed]") == 1
    t = journey.set_journey_seed(t, "a")                             # both cleared: the rest still stands
    assert seed(t).raw == kept
    t = journey.set_journey_seed(t, "a", scenario=5, party=["Vivi", 12])   # a custom character is an id
    assert seed(t).raw == {"scenario": 5, "party": ["Vivi", 12], **kept}
    assert seed(t, "z").is_empty and next(j for j in journey.load_journeys(p).journeys if j.id == "z").set_scenario == 9


@pytest.mark.parametrize("jid", ["a", "village"])
def test_a_starting_state_that_is_set_and_cleared_leaves_no_trace(jid):
    t = journey.set_journey_seed(_KEPT, jid, scenario=5, party=["Vivi"])
    k = ("a", "village").index(jid)
    assert tomllib.loads(t)["journey"][k]["seed"] == {"scenario": 5, "party": ["Vivi"]}
    assert "# [[journey.link]]" in t and "# notes about the cliff" in t
    assert _says(journey.set_journey_seed(t, jid)) == _says(_KEPT)


def test_set_journey_seed_on_one_line():
    """An inline `seed = {...}` is edited where it stands; adding a table beside it broke the file."""
    base = '[[journey]]\nid = "a"\nentry = 4100\nseed = { scenario = 1, flags = [{ flag = 8720 }] }   # dawn\n'
    t = journey.set_journey_seed(base, "a", scenario=2)
    assert tomllib.loads(t)["journey"][0]["seed"] == {"scenario": 2, "flags": [{"flag": 8720}]} and "# dawn" in t
    assert journey.set_journey_seed(base, "a", scenario=1) == base, "nothing to change, so nothing changes"
    t = journey.set_journey_seed('[[journey]]\nid = "a"\nentry = 4100\nseed = { scenario = 1 }\n', "a")
    assert tomllib.loads(t) == {"journey": [{"id": "a", "entry": 4100}]}


def test_set_journey_seed_refuses_a_layout_it_cannot_edit():
    base = '[[journey]]\nid = "a"\nentry = 4100\nseed.scenario = 1\n'
    with pytest.raises(journey.JourneyError, match="'a'.* by hand"):
        journey.set_journey_seed(base, "a", scenario=1, party=["Vivi"])
    with pytest.raises(journey.JourneyError, match="by hand"):
        journey.remove_journey_row('journey = [{ id = "a", entry = 4100 }, { id = "b", entry = 4200 }]\n', "a")


def test_a_bare_rows_party_is_stamped_by_the_pick(tmp_path):
    """A row that warps straight into an installed room starts with its party like any other: the pick stamps it. It
    used to be dropped, with a warning that sent the author to the room's own [party]."""
    p = _new_hub(tmp_path, journey.render_journey_row("a", "A", 4100))
    p.write_text(journey.set_journey_seed(p.read_text(encoding="utf-8"), "a", party=["Vivi"]), encoding="utf-8")
    (tmp_path / "A.field.toml").write_text("[field]\nid = 4100\n", encoding="utf-8")
    m = journey.load_journeys(p)
    assert journey.lint_manifest(m) == ([], [])
    assert [(j.entry, j.party_add) for j in journey.manifest_to_hub_spec(m).journeys] == [(4100, ["Vivi"])]


def test_lint_warns_on_duplicate_bare_entry(tmp_path):
    p = _new_hub(tmp_path, journey.render_journey_row("a", "A", 4100),
                 journey.render_journey_row("b", "B", 4100))         # two rows -> the SAME field (a copy-paste)
    errs, warns = journey.lint_manifest(journey.load_journeys(p))
    assert errs == [] and any("both warp to field 4100" in w for w in warns), (errs, warns)


def test_lint_hub_id_collides_with_campaign_member(tmp_path):
    # the [hub] field registers in the SAME global EventDB as the campaigns -> a hub/member id collision is a
    # black screen; the disjointness lint must claim the hub id too (else it passes silently).
    _make_campaign(tmp_path, "ca", members=["A1", "A2"], id_base=6000)
    p = _write_manifest(tmp_path, """
[hub]
name = "H"
id = 6000

[[journey]]
id = "arc"
campaigns = ["ca"]
entry = { campaign = "ca", field = "A1" }
""", with_hub=False)
    errors, _ = journey.lint_manifest(journey.load_journeys(p))
    assert any("claimed by BOTH" in e and "6000" in e and "hub" in e for e in errors)


def test_lint_missing_campaign_folder(tmp_path):
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["nope"]
entry = { campaign = "nope", field = "A1" }
""")
    errors, _ = journey.lint_manifest(journey.load_journeys(p))
    assert any("no campaign.toml" in e for e in errors)


def test_lint_out_of_band_id(tmp_path):
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=3000)   # below the custom floor (real-field band)
    p = _write_manifest(tmp_path, '[[journey]]\nid = "x"\ncampaigns = ["ca"]\n'
                                  'entry = { campaign = "ca", field = "A1" }\n')
    errors, _ = journey.lint_manifest(journey.load_journeys(p))
    assert any("out of band" in e and "3000" in e for e in errors)


def test_lint_entry_not_a_member(tmp_path):
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=6000)
    p = _write_manifest(tmp_path, '[[journey]]\nid = "x"\ncampaigns = ["ca"]\n'
                                  'entry = { campaign = "ca", field = "GHOST" }\n')
    errors, _ = journey.lint_manifest(journey.load_journeys(p))
    assert any("entry field 'GHOST' is not a member" in e for e in errors)


def test_lint_entry_int_not_a_member_is_an_error(tmp_path):
    # a RAW INT entry that resolves to no member is a hard error (not just a warning): it would flow into
    # plan.entry_field_id and `deploy_journey --newgame entry` would wire an unreachable New-Game target.
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=6000)
    p = _write_manifest(tmp_path, '[[journey]]\nid = "x"\ncampaigns = ["ca"]\n'
                                  'entry = { campaign = "ca", field = 99999 }\n')
    errors, _ = journey.lint_manifest(journey.load_journeys(p))
    assert any("entry id 99999 is not a member" in e for e in errors)


def test_lint_entry_campaign_typo_is_a_clean_error(tmp_path):
    # a typo'd entry.campaign (not one of the journey's own `campaigns`) must lint as a normal error, not
    # crash lint_manifest with a raw KeyError.
    _make_campaign(tmp_path, "evil_forest", members=["EVF_START"], id_base=6000)
    _make_campaign(tmp_path, "ice_cavern", members=["IC_ENT"], id_base=6100)
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["evil_forest", "ice_cavern"]
entry = { campaign = "evli_forest", field = "EVF_START" }
""")
    errors, _ = journey.lint_manifest(journey.load_journeys(p))
    assert any("entry campaign 'evli_forest' is not in this journey's campaigns" in e for e in errors)


def test_resolve_journey_entry_campaign_typo_raises_journey_error(tmp_path):
    _make_campaign(tmp_path, "evil_forest", members=["EVF_START"], id_base=6000)
    _make_campaign(tmp_path, "ice_cavern", members=["IC_ENT"], id_base=6100)
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["evil_forest", "ice_cavern"]
entry = { campaign = "evli_forest", field = "EVF_START" }
""")
    m = journey.load_journeys(p)
    plans = journey.load_campaign_plans(m)
    with pytest.raises(journey.JourneyError, match="entry campaign 'evli_forest'"):
        journey.resolve_journey(m.journeys[0], plans, m.journeys)


def test_render_journey_plan_tolerates_entry_campaign_typo(tmp_path):
    # render_journey_plan documents itself as "tolerant of an un-resolvable manifest (prints what it can)" --
    # a typo'd entry.campaign must not crash it either.
    _make_campaign(tmp_path, "evil_forest", members=["EVF_START"], id_base=6000)
    _make_campaign(tmp_path, "ice_cavern", members=["IC_ENT"], id_base=6100)
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["evil_forest", "ice_cavern"]
entry = { campaign = "evli_forest", field = "EVF_START" }
""")
    text = journey.render_journey_plan(journey.load_journeys(p))
    assert "cannot resolve" in text and "evli_forest" in text


def test_lint_link_to_nonmember(tmp_path):
    _two_campaigns(tmp_path)
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["ca", "cb"]
entry = { campaign = "ca", field = "A1" }
[[journey.link]]
from = { campaign = "ca", field = "A2" }
to = { campaign = "cb", field = "GHOST" }
""")
    errors, _ = journey.lint_manifest(journey.load_journeys(p))
    assert any("link target 'GHOST'" in e for e in errors)


def test_lint_link_source_not_boundary_warns(tmp_path):
    # A1 has NO seam (only A2 does) -> using A1 as a link source warns (not a boundary)
    _two_campaigns(tmp_path)
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["ca", "cb"]
entry = { campaign = "ca", field = "A1" }
[[journey.link]]
from = { campaign = "ca", field = "A1" }
to = { campaign = "cb", field = "B1" }
""")
    errors, warnings = journey.lint_manifest(journey.load_journeys(p))
    assert errors == []
    assert any("has no out-of-chain seam" in w for w in warnings)


def test_lint_unreachable_campaign_warns(tmp_path):
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=6000)
    _make_campaign(tmp_path, "cb", members=["B1"], id_base=6100)
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["ca", "cb"]
entry = { campaign = "ca", field = "A1" }
""")                                                              # no link -> cb unreachable
    errors, warnings = journey.lint_manifest(journey.load_journeys(p))
    assert any("unreachable from the entry campaign" in w for w in warnings)


def test_lint_seed_scenario_range(tmp_path):
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=6000)
    p = _write_manifest(tmp_path, '[[journey]]\nid = "x"\ncampaigns = ["ca"]\n'
                                  'entry = { campaign = "ca", field = "A1" }\n'
                                  '[journey.seed]\nscenario = 99999\n')
    errors, _ = journey.lint_manifest(journey.load_journeys(p))
    assert any("scenario 99999 out of range" in e for e in errors)


def test_lint_flag_window_overflow(tmp_path):
    """The ceiling is the KIT-STANDING floor -- the one campaign.lint_campaign (a3) actually enforces per
    member. This gated at the choice-scratch floor, 1656 bits higher."""
    from ff9mapkit.flags import KIT_STANDING_FLOOR
    big = (KIT_STANDING_FLOOR - FIRST_SAFE_FLAG) // 64 + 5       # members * 64 > the ENFORCED band
    _make_campaign(tmp_path, "ca", members=[f"R{i}" for i in range(big)], id_base=6000)
    p = _write_manifest(tmp_path, '[[journey]]\nid = "x"\ncampaigns = ["ca"]\n'
                                  'entry = { campaign = "ca", field = "R0" }\n')
    errors, _ = journey.lint_manifest(journey.load_journeys(p))
    assert any("past the kit-standing floor" in e for e in errors), errors


def test_a_journey_between_the_two_ceilings_is_caught(tmp_path):
    """★ THE GAP ITSELF: sized to fit under the choice-scratch floor but NOT under the kit-standing floor.
    A journey in that 1656-bit window passed lint-journey and then hard-errored at build-all -- the lint
    disagreeing with the build it exists to predict."""
    from ff9mapkit.flags import CHOICE_SCRATCH_FLOOR as HI
    from ff9mapkit.flags import KIT_STANDING_FLOOR as LO
    n = (LO - FIRST_SAFE_FLAG) // 64 + 2                          # past LO, still under HI
    assert LO < FIRST_SAFE_FLAG + n * 64 <= HI, "fixture no longer straddles the two ceilings"
    _make_campaign(tmp_path, "cb", members=[f"R{i}" for i in range(n)], id_base=6000)
    p = _write_manifest(tmp_path, '[[journey]]\nid = "y"\ncampaigns = ["cb"]\n'
                                  'entry = { campaign = "cb", field = "R0" }\n')
    errors, _ = journey.lint_manifest(journey.load_journeys(p))
    assert any("kit-standing floor" in e for e in errors), errors


def test_lint_duplicate_journey_id(tmp_path):
    p = _write_manifest(tmp_path, '[[journey]]\nid = "x"\nentry = 4501\n'
                                  '[[journey]]\nid = "x"\nentry = 4502\n')
    errors, _ = journey.lint_manifest(journey.load_journeys(p))
    assert any("is duplicated" in e for e in errors)


def test_lint_no_hub_warns(tmp_path):
    p = _write_manifest(tmp_path, '[[journey]]\nid = "x"\nentry = 4501\n', with_hub=False)
    errors, warnings = journey.lint_manifest(journey.load_journeys(p))
    assert errors == [] and any("no [hub] table" in w and '[hub] room = "HOME/home.field.toml"' in w for w in warnings)


# ---- hub fold-in (reuse hub.render) -----------------------------------------------------
def test_hub_spec_and_generate(tmp_path):
    _make_campaign(tmp_path, "evil_forest", members=["EVF_START", "EVF_EXIT"], id_base=6000,
                   seams=[{"frm": "EVF_EXIT", "to_real": "WORLDMAP", "kind": "overworld", "note": "x"}])
    _make_campaign(tmp_path, "ice_cavern", members=["IC_ENT"], id_base=6100)
    p = _write_manifest(tmp_path, """
[[journey]]
id = "treno"
name = "Treno, City of Nobles"
entry = 4501
set_scenario = 7550

[[journey]]
id = "escape_ice"
name = "Escape to the Ice Cavern"
campaigns = ["evil_forest", "ice_cavern"]
entry = { campaign = "evil_forest", field = "EVF_START" }
[journey.seed]
scenario = 1600
[[journey.link]]
from = { campaign = "evil_forest", field = "EVF_EXIT" }
to = { campaign = "ice_cavern", field = "IC_ENT" }
""")
    m = journey.load_journeys(p)
    spec = journey.manifest_to_hub_spec(m)
    assert spec.id == 4500 and len(spec.journeys) == 2
    treno, ice = spec.journeys
    assert treno.entry == 4501 and treno.set_scenario == 7550           # bare row, hub-side seed
    assert ice.entry == 6000 and ice.set_scenario == 1600              # resolved entry id + seed scenario
    assert ice.name == "Escape to the Ice Cavern"

    out = journey.generate_hub(p, out_path=tmp_path / "hub.field.toml")
    toml = (tmp_path / "hub.field.toml").read_text(encoding="utf-8")
    parsed = tomllib.loads(toml)                                       # the emitted hub is valid TOML
    assert parsed["field"]["id"] == 4500
    warps = [o.get("warp") for o in parsed["choice"][0]["options"]]
    assert 4501 in warps and 6000 in warps                            # both journeys warp to their entry id
    assert out["errors"] == []


def test_generate_hub_lint_aborts(tmp_path):
    # a manifest that fails lint (missing campaign) must abort generate_hub, not emit a broken hub
    p = _write_manifest(tmp_path, '[[journey]]\nid = "x"\ncampaigns = ["gone"]\n'
                                  'entry = { campaign = "gone", field = "A" }\n')
    with pytest.raises(journey.JourneyError, match="lint failed"):
        journey.generate_hub(p, out_path=tmp_path / "hub.field.toml")


def test_render_plan_smoke(tmp_path):
    _two_campaigns(tmp_path)
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
name = "The Arc"
campaigns = ["ca", "cb"]
entry = { campaign = "ca", field = "A1" }
[[journey.link]]
from = { campaign = "ca", field = "A2" }
to = { campaign = "cb", field = "B1" }
""")
    text = journey.render_journey_plan(journey.load_journeys(p))
    assert "The Arc" in text and "ca" in text and "link" in text and "6100" in text


# ---- the in-game deploy plan (offline brain) --------------------------------------------
def _escape_ice(tmp_path, *, forest_seam_real=652, forest_mod="FF9CustomMap-evf",
                cavern_mod="FF9CustomMap-ic"):
    """A 2-campaign journey whose forest boundary (EVF_EXIT) has a SCRIPTED seam to a real id (retargetable)."""
    _make_campaign(tmp_path, "evil_forest", members=["EVF_START", "EVF_EXIT"], id_base=6000,
                   mod_folder=forest_mod,
                   seams=[{"frm": "EVF_EXIT", "to_real": forest_seam_real, "kind": "scripted",
                           "note": "trigger:escape"}])
    _make_campaign(tmp_path, "ice_cavern", members=["IC_ENT", "IC_DEEP"], id_base=6100, mod_folder=cavern_mod)
    return _write_manifest(tmp_path, """
[[journey]]
id = "treno"
name = "Treno"
entry = 4501

[[journey]]
id = "escape_ice"
name = "Escape to the Ice Cavern"
campaigns = ["evil_forest", "ice_cavern"]
entry = { campaign = "evil_forest", field = "EVF_START" }
[[journey.link]]
from = { campaign = "evil_forest", field = "EVF_EXIT" }
to = { campaign = "ice_cavern", field = "IC_ENT" }
""")


def test_build_deploy_plan(tmp_path):
    p = _escape_ice(tmp_path)
    plan = journey.build_deploy_plan(journey.load_journeys(p))
    assert plan.hub_field_id == 4500
    assert plan.bare_entries == [("treno", "Treno", 4501)]
    assert plan.folder_conflicts == []
    assert plan.entry_field_id is None                      # 2 journeys (bare treno + escape_ice) -> no single opening
    # two campaign steps, distinct folders, disjoint flag windows
    by = {s.folder: s for s in plan.campaign_steps}
    assert by["evil_forest"].mod_folder == "FF9CustomMap-evf" and by["evil_forest"].flag_base == FIRST_SAFE_FLAG
    assert by["ice_cavern"].mod_folder == "FF9CustomMap-ic" and by["ice_cavern"].flag_base == FIRST_SAFE_FLAG + 128
    assert (by["evil_forest"].id_lo, by["evil_forest"].id_hi) == (6000, 6001)
    # the link is retargetable: remap the scripted seam target (652) -> the cavern entry (6100)
    assert len(plan.links) == 1
    lk = plan.links[0]
    assert lk.mode == "field_remap" and lk.retargetable and lk.remap == {652: 6100}
    assert lk.eb_name == "EVT_EVF_EXIT"
    assert lk.src_mod_folder == "FF9CustomMap-evf" and lk.dst_id == 6100


def test_lint_world_band_id_collision(tmp_path):
    # a campaign forked at --id-base 9000 puts members on the engine-reserved world-map ids 9000-9012, whose
    # FieldScene lines clobber the EVT_WORLD_WORLD0X scripts in the GLOBAL EventDB -> field->overworld crashes.
    # The lint must HARD-ERROR this (the bug that black-screened FF9Playthrough's s_gate at 9000-9012).
    _make_campaign(tmp_path, "sg", members=["A1", "A2"], id_base=9000, mod_folder="mf-sg")
    body = ('[[journey]]\nid = "j"\nname = "J"\ncampaigns = ["sg"]\n'
            'entry = { campaign = "sg", field = "A1" }\n')
    errs, _w = journey.lint_manifest(journey.load_journeys(_write_manifest(tmp_path, body)))
    assert any("9000" in e and "world-map id band" in e for e in errs), errs
    # a campaign clear of the band lints clean on the id-band axis
    _make_campaign(tmp_path, "ok", members=["B1"], id_base=8820, mod_folder="mf-ok")
    body2 = ('[[journey]]\nid = "j2"\nname = "J2"\ncampaigns = ["ok"]\n'
             'entry = { campaign = "ok", field = "B1" }\n')
    errs2, _w2 = journey.lint_manifest(journey.load_journeys(_write_manifest(tmp_path, body2)))
    assert not any("world-map id band" in e for e in errs2), errs2


def test_lint_refuses_the_id_the_engine_plays_its_ending_for(tmp_path):
    """A row that starts at 16000 (or a campaign with a room there) is not a story: the warp plays the ending."""
    _make_campaign(tmp_path, "late", members=["A1", "A2"], id_base=15999, mod_folder="mf-late")
    body = ('[[journey]]\nid = "j"\nname = "J"\ncampaigns = ["late"]\n'
            'entry = { campaign = "late", field = "A1" }\n'
            '[[journey]]\nid = "k"\nname = "K"\nentry = 16000\n')
    errs, _w = journey.lint_manifest(journey.load_journeys(_write_manifest(tmp_path, body)))
    said = [e for e in errs if "the game's ending" in e]
    assert any("campaign 'late'" in e for e in said) and any("a bare entry" in e for e in said), errs


def test_deploy_plan_overworld_seam_worldmap_inject(tmp_path):
    # EVF_EXIT's only seam is overworld (no Field() op) -> the link is auto-wired by worldmap_inject
    # (body-replace the walk-out region with a Field(dst) warp -- the elided world-map leg)
    _make_campaign(tmp_path, "evil_forest", members=["EVF_START", "EVF_EXIT"], id_base=6000, mod_folder="mf-a",
                   seams=[{"frm": "EVF_EXIT", "to_real": "WORLDMAP", "kind": "overworld", "note": "wm"}])
    _make_campaign(tmp_path, "ice_cavern", members=["IC_ENT"], id_base=6100, mod_folder="mf-b")
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["evil_forest", "ice_cavern"]
entry = { campaign = "evil_forest", field = "EVF_START" }
[[journey.link]]
from = { campaign = "evil_forest", field = "EVF_EXIT" }
to = { campaign = "ice_cavern", field = "IC_ENT", entrance = 3 }
""")
    plan = journey.build_deploy_plan(journey.load_journeys(p))
    lk = plan.links[0]
    assert lk.mode == "worldmap_inject" and lk.retargetable and lk.remap == {}
    assert lk.dst_id == 6100 and lk.dst_entrance == 3 and "overworld" in lk.seam_kinds


def test_deploy_plan_no_seam_not_retargetable(tmp_path):
    # a boundary member with NO onward seam at all -> not auto-wirable
    _make_campaign(tmp_path, "ca", members=["A1", "A2"], id_base=6000, mod_folder="mf-a")  # A2 has no seam
    _make_campaign(tmp_path, "cb", members=["B1"], id_base=6100, mod_folder="mf-b")
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["ca", "cb"]
entry = { campaign = "ca", field = "A1" }
[[journey.link]]
from = { campaign = "ca", field = "A2" }
to = { campaign = "cb", field = "B1" }
""")
    plan = journey.build_deploy_plan(journey.load_journeys(p))
    lk = plan.links[0]
    assert lk.mode == "none" and not lk.retargetable and "no onward seam" in lk.note


def test_deploy_plan_folder_conflict(tmp_path):
    # two campaigns sharing a mod_folder -> deploy_campaign would wholesale-clobber one
    _make_campaign(tmp_path, "evil_forest", members=["EVF_START"], id_base=6000, mod_folder="shared")
    _make_campaign(tmp_path, "ice_cavern", members=["IC_ENT"], id_base=6100, mod_folder="shared")
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["evil_forest", "ice_cavern"]
entry = { campaign = "evil_forest", field = "EVF_START" }
""")
    m = journey.load_journeys(p)
    plan = journey.build_deploy_plan(m)
    assert plan.folder_conflicts == [("shared", "evil_forest", "ice_cavern")]
    # the check says it before a deploy has to, and that one folder for everything is a way out
    said = [w for w in journey.lint_manifest(m)[1] if "mod_folder" in w]
    assert len(said) == 1 and "'evil_forest', 'ice_cavern' have the same mod_folder, 'shared'" in said[0]
    assert "--single-folder" in said[0] and not [w for w in journey.lint_manifest(m, one_folder=True)[1] if "mod_folder" in w]
    # the dry run, too: and it prints no step by hand, each of which would replace the folder that the others are in
    book = journey.render_deploy_playbook(m)
    assert "--apply REFUSES this" in book and "'evil_forest' and 'ice_cavern' both -> 'shared'" in book
    assert "--single-folder" in book and "deploy-campaign" not in book
    book = journey.render_deploy_playbook(m, one_folder="FF9CustomMap-h", newgame="hub")
    assert "REFUSES" not in book and "deploy-campaign" not in book and "shared" not in book
    assert f"ff9mapkit deploy-journey {p.name} --apply --newgame hub --single-folder FF9CustomMap-h\n" in book


def test_render_deploy_playbook(tmp_path):
    p = _escape_ice(tmp_path)
    plan = journey.build_deploy_plan(journey.load_journeys(p))
    book = journey.render_deploy_playbook(journey.load_journeys(p), hub_toml="hub.field.toml")
    assert "ff9mapkit deploy-campaign " in book and "--flag-base 8712" in book and "--flag-base 8840" in book
    assert "--no-warp" in book and "--mod-folder FF9CustomMap-evf" in book
    assert "ff9mapkit deploy-journey " in book and "--apply-links" in book      # the link step
    assert "Field(652) -> Field(6100)" in book
    # the hub + New-Game override go into a DEDICATED journey folder (not the ambient highest)
    assert f"--id 4500 --mod-folder {plan.hub_folder}" in book          # hub field -> the hub folder
    assert f"ff9mapkit newgame 4500 --mod-folder {plan.hub_folder}" in book   # New Game -> hub
    assert "retarget_newgame_warp.py" not in book                       # the no-op-prone retarget is gone
    assert "puts the folders into the game's mod list" in book and "FolderNames = " not in book  # nothing by hand
    assert "'Treno' [treno] -> field 4501" in book                      # bare journey noted


def test_deploy_plan_hub_folder_is_dedicated(tmp_path):
    p = _escape_ice(tmp_path)
    plan = journey.build_deploy_plan(journey.load_journeys(p))
    assert plan.hub_folder and plan.hub_folder.startswith("FF9CustomMap-")
    assert plan.hub_folder not in {s.mod_folder for s in plan.campaign_steps}   # distinct -> no re-deploy clobber


def test_deploy_plan_hub_folder_avoids_a_campaign_folder_collision(tmp_path):
    # a hub named after a campaign would derive the SAME folder -> the loop must pick a distinct fallback so the
    # hub deploy can't wholesale-clobber that campaign's folder.
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=6000, mod_folder="FF9CustomMap-arc")
    hub = ('[hub]\nname = "arc"\nid = 4500\narea = 21\nborrow_bg = "GRGR_MAP420_GR_CEN_0"\n'
           'camera = "camera_hub.bgx"\ntext_block = 8\n\n')                  # hub name "arc" -> base FF9CustomMap-arc
    p = _write_manifest(tmp_path, hub + '[[journey]]\nid = "x"\ncampaigns = ["ca"]\n'
                                  'entry = { campaign = "ca", field = "A1" }\n', with_hub=False)
    plan = journey.build_deploy_plan(journey.load_journeys(p))
    assert plan.hub_folder == "FF9CustomMap-arc-hub"                            # base collided -> distinct fallback
    assert plan.hub_folder not in {s.mod_folder for s in plan.campaign_steps}


def test_apply_link_rewrites(tmp_path, monkeypatch):
    from ff9mapkit.content import verbatim
    p = _escape_ice(tmp_path)
    plan = journey.build_deploy_plan(journey.load_journeys(p))
    # fake the deployed boundary .eb (2 langs) under <game>/<mod_folder>
    game = tmp_path / "game"
    ebdir = game / "FF9CustomMap-evf" / "US" / "field"
    ebdir.mkdir(parents=True)
    (ebdir / "EVT_EVF_EXIT.eb.bytes").write_bytes(b"ORIG-US")
    (game / "FF9CustomMap-evf" / "JP" / "field").mkdir(parents=True)
    (game / "FF9CustomMap-evf" / "JP" / "field" / "EVT_EVF_EXIT.eb.bytes").write_bytes(b"ORIG-JP")
    monkeypatch.setattr(verbatim, "remap_fields",
                        lambda data, remap: b"PATCHED" if remap == {652: 6100} else data)
    res = journey.apply_link_rewrites(plan, game, backup_dir=tmp_path / "bk")
    r = res[0]
    assert r["found"] and r["mode"] == "field_remap" and r["langs"] == 2 and r["remap"] == {652: 6100}
    assert (ebdir / "EVT_EVF_EXIT.eb.bytes").read_bytes() == b"PATCHED"
    assert len(r["backups"]) == 2 and all(Path(bk).read_bytes().startswith(b"ORIG") for _, bk in r["backups"])


def test_apply_link_rewrites_mod_folder_override(tmp_path, monkeypatch):
    # single-folder deploy: every campaign's .eb lives in ONE merged folder, so mod_folder_override points the
    # link rewrites THERE (not the link's per-campaign src_mod_folder, which doesn't exist in single-folder mode).
    from ff9mapkit.content import verbatim
    p = _escape_ice(tmp_path)
    plan = journey.build_deploy_plan(journey.load_journeys(p))
    game = tmp_path / "game"
    merged = "FF9CustomMap-merged"
    ebdir = game / merged / "US" / "field"                     # the boundary .eb is in the MERGED folder...
    ebdir.mkdir(parents=True)
    (ebdir / "EVT_EVF_EXIT.eb.bytes").write_bytes(b"ORIG-US")
    # ...and the link's own per-campaign folder (FF9CustomMap-evf) does NOT exist -> only the override can find it
    monkeypatch.setattr(verbatim, "remap_fields",
                        lambda data, remap: b"PATCHED" if remap == {652: 6100} else data)
    res = journey.apply_link_rewrites(plan, game, backup_dir=tmp_path / "bk", mod_folder_override=merged)
    r = res[0]
    assert r["found"] and r["langs"] == 1
    assert (ebdir / "EVT_EVF_EXIT.eb.bytes").read_bytes() == b"PATCHED"


def test_build_campaign_flag_base_override(tmp_path):
    # the override reaches lint BEFORE build: an unsafe base fails the safe-band check (proves it applied)
    _make_campaign(tmp_path, "ca", members=["A1", "A2"], id_base=6000)
    cpath = tmp_path / "ca" / "campaign.toml"
    with pytest.raises(campaign.CampaignError, match="safe floor|treasure-chest"):
        campaign.build_campaign(cpath, flag_base=8300)        # below FIRST_SAFE_FLAG -> lint error


# ---- world-map leg: the worldmap_inject body-replace (the elided overworld seam) --------
def test_worldmap_warp_body_carries_field_and_entrance():
    # the replacement body (lifted from the proven gateway template's tag-2 warp) embeds Field(dst)+entrance
    body = journey._worldmap_warp_body(6300, entrance=4)
    assert isinstance(body, bytes) and len(body) > 0
    # the gateway template's Field literal (REL_FIELD) + entrance (REL_ENTRANCE) sit inside the tag-2 body
    assert b"\x9c\x18" in body                                # 6300 == 0x189C little-endian (the Field dst)
    assert b"\x04\x00" in body                                # entrance 4 (D8:2 i16)


# ---- [journey.seed] inventory/equipment -> the mod-wide New Game CSVs (the story state: test_journeystart.py) ----
def test_seed_to_field_blocks():
    seed = journey.JourneySeed(scenario=2600, party=["Zidane", "Vivi", "Steiner"],
                               raw={"scenario": 2600, "party": ["Zidane", "Vivi", "Steiner"],
                                    "flags": [{"flag": 8712, "value": 1}],
                                    "inventory": [["Potion", 5]],
                                    "equipment": [{"character": "Vivi", "weapon": "Mage Masher"}]})
    assert journey.seed_to_field_blocks(seed) == {                    # and no [startup] / [party]: a room runs those
        "start_inventory": {"items": [["Potion", 5]]},                # at EVERY entry
        "equipment": [{"character": "Vivi", "weapon": "Mage Masher"}]}


def test_seed_to_field_blocks_empty():
    assert journey.seed_to_field_blocks(journey.JourneySeed()) == {}
    assert journey.seed_to_field_blocks(None) == {}


def test_apply_seed_blocks_merges():
    raw = {"field": {"id": 6000}, "party": {"add": ["Vivi"]}}
    campaign.apply_seed_blocks(raw, {"start_inventory": {"items": [["Potion", 5]]},
                                     "equipment": [{"character": "Vivi", "weapon": "Mage Masher"}]})
    assert raw == {"field": {"id": 6000}, "party": {"add": ["Vivi"]}, "start_inventory": {"items": [["Potion", 5]]},
                   "equipment": [{"character": "Vivi", "weapon": "Mage Masher"}]}


@pytest.mark.parametrize("nothing", [{}, None])
def test_apply_seed_blocks_empty_noop(nothing):
    raw = {"field": {"id": 1}}
    campaign.apply_seed_blocks(raw, nothing)
    assert raw == {"field": {"id": 1}}


def test_build_deploy_plan_seeds_only_entry(tmp_path):
    _two_campaigns(tmp_path)                                          # ca (entry), cb
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["ca", "cb"]
entry = { campaign = "ca", field = "A1" }
[journey.seed]
scenario = 1600
party = ["Zidane", "Vivi"]
inventory = [["Potion", 5]]
[[journey.link]]
from = { campaign = "ca", field = "A2" }
to = { campaign = "cb", field = "B1" }
""")
    plan = journey.build_deploy_plan(journey.load_journeys(p))
    by = {s.folder: s for s in plan.campaign_steps}
    assert by["ca"].seed_blocks == {"start_inventory": {"items": [["Potion", 5]]}} and by["ca"].is_entry
    assert by["cb"].seed_blocks is None and not by["cb"].is_entry    # non-entry campaign: no seed
    # single-journey manifest -> the opening entry id is exposed (the --newgame entry target = ca/A1)
    assert plan.entry_field_id is not None and by["ca"].id_lo <= plan.entry_field_id <= by["ca"].id_hi


def test_lint_seed_inventory_warns(tmp_path):
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=6000)
    p = _write_manifest(tmp_path, '[[journey]]\nid = "x"\ncampaigns = ["ca"]\n'
                                  'entry = { campaign = "ca", field = "A1" }\n'
                                  '[journey.seed]\ninventory = [["Potion", 5]]\n')
    errors, warnings = journey.lint_manifest(journey.load_journeys(p))
    assert errors == [] and any("MOD-GLOBAL New-Game CSVs" in w for w in warnings)


# ---- [journey.tuning]: mod-global player/ability CSV deltas at the journey level -------------------------
def test_tuning_to_field_blocks():
    tuning = {"character": [{"character": "Vivi", "magic": 50}],
              "battle_action": [{"action": "Fire", "power": 40}],
              "bogus": [{"x": 1}]}                                    # unknown block -> dropped (lint warns)
    assert journey.tuning_to_field_blocks(tuning) == {
        "player_csv": {"character": [{"character": "Vivi", "magic": 50}],
                       "battle_action": [{"action": "Fire", "power": 40}]}}
    assert journey.tuning_to_field_blocks({}) == {}
    assert journey.tuning_to_field_blocks({"bogus": [{}]}) == {}      # only-unknown -> empty (no player_csv)


def test_apply_seed_blocks_merges_player_csv():
    raw = {"field": {"id": 6000}, "character": [{"character": "Zidane", "strength": 30}]}
    campaign.apply_seed_blocks(raw, {"player_csv": {"character": [{"character": "Vivi", "magic": 50}],
                                                    "leveling": [{"level": 1, "exp": 10}]}})
    assert raw["character"] == [{"character": "Zidane", "strength": 30},     # EXTENDS the member's own block
                                {"character": "Vivi", "magic": 50}]
    assert raw["leveling"] == [{"level": 1, "exp": 10}]                      # a fresh block is just set


def test_build_deploy_plan_tuning_to_entry(tmp_path):
    _two_campaigns(tmp_path)                                          # ca (entry), cb
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["ca", "cb"]
entry = { campaign = "ca", field = "A1" }
[[journey.tuning.character]]
character = "Vivi"
magic = 55
[[journey.link]]
from = { campaign = "ca", field = "A2" }
to = { campaign = "cb", field = "B1" }
""")
    m = journey.load_journeys(p)
    assert m.journeys[0].tuning["character"] == [{"character": "Vivi", "magic": 55}]   # parsed onto the journey
    by = {s.folder: s for s in journey.build_deploy_plan(m).campaign_steps}
    assert by["ca"].seed_blocks["player_csv"]["character"] == [{"character": "Vivi", "magic": 55}]
    assert by["cb"].seed_blocks is None                              # the non-entry campaign gets no tuning


def test_lint_journey_tuning(tmp_path):
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=6000)
    # a valid tuning block lints clean of ERRORS + warns it's mod-global
    p = _write_manifest(tmp_path, '[[journey]]\nid = "x"\ncampaigns = ["ca"]\n'
                                  'entry = { campaign = "ca", field = "A1" }\n'
                                  '[[journey.tuning.character]]\ncharacter = "Vivi"\nmagic = 50\n')
    errors, warnings = journey.lint_manifest(journey.load_journeys(p))
    assert errors == [] and any("[journey.tuning] writes MOD-GLOBAL" in w for w in warnings), (errors, warnings)
    # an UNKNOWN tuning block (a typo) -> an error
    p2 = _write_manifest(tmp_path, '[[journey]]\nid = "y"\ncampaigns = ["ca"]\n'
                                   'entry = { campaign = "ca", field = "A1" }\n'
                                   '[[journey.tuning.charcter]]\ncharacter = "Vivi"\n')
    e2, _w2 = journey.lint_manifest(journey.load_journeys(p2))
    assert any("unknown block" in e for e in e2), e2


def test_lint_bare_journey_tuning_warns(tmp_path):
    p = _new_hub(tmp_path, journey.render_journey_row("a", "A", 4100)
                 + '\n[[journey.tuning.character]]\ncharacter = "Vivi"\nmagic = 50\n')
    _e, warn = journey.lint_manifest(journey.load_journeys(p))
    assert any("BARE single-field journey" in w and "[journey.tuning]" in w for w in warn), warn


def test_render_journey_tuning():
    t = journey.render_journey_tuning({"character": [{"character": "Vivi", "magic": 50}],
                                       "battle_action": [{"action": "Fire", "power": 40}]})
    assert "[[journey.tuning.character]]" in t and 'character = "Vivi"' in t and "magic = 50" in t
    assert "[[journey.tuning.battle_action]]" in t
    assert journey.render_journey_tuning({}) == "" and all(ord(c) < 128 for c in t)


def test_set_journey_tuning_upserts_preserving_seed(tmp_path):
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=6000)
    base = ('[hub]\nname = "H"\nid = 4600\n\n'
            '[[journey]]\nid = "a"\ncampaigns = ["ca"]\nentry = { campaign = "ca", field = "A1" }\n'
            '[journey.seed]\nparty = ["Zidane", "Vivi"]\n\n'
            '[[journey]]\nid = "z"\nname = "Z"\nentry = 4200\n')
    p = tmp_path / "journeys.toml"
    # ADD tuning to journey 'a' — its seed AND journey 'z' survive
    t = journey.set_journey_tuning(base, "a", {"character": [{"character": "Vivi", "magic": 50}]})
    p.write_text(t, encoding="utf-8")
    ja = next(j for j in journey.load_journeys(p).journeys if j.id == "a")
    assert ja.tuning["character"] == [{"character": "Vivi", "magic": 50}]
    assert ja.seed.party == ["Zidane", "Vivi"] and [j.id for j in journey.load_journeys(p).journeys] == ["a", "z"]
    # REPLACE: multiple blocks + multiple rows; the seed STILL survives
    t2 = journey.set_journey_tuning(t, "a", {"character": [{"character": "Vivi", "magic": 60},
                                                           {"character": "Dagger", "magic": 30}],
                                             "leveling": [{"level": 1, "exp": 10}]})
    assert t2.count("[[journey.tuning.character]]") == 2 and t2.count("[[journey.tuning.leveling]]") == 1
    p.write_text(t2, encoding="utf-8")
    ja2 = next(j for j in journey.load_journeys(p).journeys if j.id == "a")
    assert len(ja2.tuning["character"]) == 2 and ja2.tuning["leveling"] == [{"level": 1, "exp": 10}]
    assert ja2.seed.party == ["Zidane", "Vivi"]
    # REMOVE: empty tuning strips every [[journey.tuning.*]]
    t3 = journey.set_journey_tuning(t2, "a", {})
    assert "[[journey.tuning" not in t3
    p.write_text(t3, encoding="utf-8")
    assert next(j for j in journey.load_journeys(p).journeys if j.id == "a").tuning == {}
    with pytest.raises(journey.JourneyError):
        journey.set_journey_tuning(t3, "nope", {"character": [{"character": "Vivi"}]})


def test_set_journey_tuning_preserves_seed_and_link(tmp_path):
    # the real multi-campaign case: a [journey.seed] + a [[journey.link]] both survive a tuning upsert, and the
    # inserted [[journey.tuning.*]] stays parented to this journey (after the link, not re-parented to the next one)
    _make_campaign(tmp_path, "ca", members=["A1", "A2"], id_base=6000)
    _make_campaign(tmp_path, "cb", members=["B1"], id_base=6100)
    base = ('[hub]\nname = "H"\nid = 4600\n\n'
            '[[journey]]\nid = "a"\ncampaigns = ["ca", "cb"]\nentry = { campaign = "ca", field = "A1" }\n'
            '[journey.seed]\nparty = ["Zidane", "Vivi"]\n'
            '[[journey.link]]\nfrom = { campaign = "ca", field = "A2" }\nto = { campaign = "cb", field = "B1" }\n')
    t = journey.set_journey_tuning(base, "a", {"character": [{"character": "Vivi", "magic": 50}]})
    p = tmp_path / "journeys.toml"
    p.write_text(t, encoding="utf-8")
    ja = journey.load_journeys(p).journeys[0]
    assert ja.seed.party == ["Zidane", "Vivi"] and len(ja.links) == 1 and ja.links[0].src_field == "A2"
    assert ja.tuning["character"] == [{"character": "Vivi", "magic": 50}]


def test_set_journey_tuning_strips_multiline_array_no_orphan(tmp_path):
    # a hand-authored tuning table with a MULTI-LINE value array must be stripped WHOLE (the strip stops at the
    # next real table header, not at the array's '[' line) -> no orphaned ']' lines -> the result still parses
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=6000)
    base = ('[hub]\nname = "H"\nid = 4600\n\n'
            '[[journey]]\nid = "a"\ncampaigns = ["ca"]\nentry = { campaign = "ca", field = "A1" }\n'
            '[[journey.tuning.battle_action]]\naction = "Fire"\nelement = [\n  "Fire",\n  "Ice",\n]\n'
            '[journey.seed]\nparty = ["Zidane"]\n')
    t = journey.set_journey_tuning(base, "a", {"leveling": [{"level": 1, "exp": 10}]})
    import tomllib
    tomllib.loads(t)                                                 # MUST NOT raise (the old strip orphaned the array)
    p = tmp_path / "journeys.toml"
    p.write_text(t, encoding="utf-8")
    ja = journey.load_journeys(p).journeys[0]
    assert "battle_action" not in ja.tuning and ja.tuning["leveling"] == [{"level": 1, "exp": 10}]
    assert ja.seed.party == ["Zidane"]                              # the seed (after the multi-line table) survived


def test_render_journey_tuning_handles_nested_block():
    # a nested block (learn) is in _PLAYER_CSV_KEYS, so render emits it (the dialog carries it through verbatim)
    t = journey.render_journey_tuning({"learn": [{"character": "Vivi", "abilities": ["Fire", "Blizzard"]}]})
    assert "[[journey.tuning.learn]]" in t and 'abilities = ["Fire", "Blizzard"]' in t


def test_render_playbook_shows_seed_and_oneshot(tmp_path):
    _two_campaigns(tmp_path)
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["ca", "cb"]
entry = { campaign = "ca", field = "A1" }
[journey.seed]
scenario = 1600
party = ["Zidane", "Vivi"]
[[journey.link]]
from = { campaign = "ca", field = "A2" }
to = { campaign = "cb", field = "B1" }
""")
    book = journey.render_deploy_playbook(journey.load_journeys(p))
    assert "--apply`" in book                                        # the one-shot is advertised
    assert "starting state (story, flags, party) is set by the hub's menu" in book
    assert "--apply --newgame entry   # New Game -> STRAIGHT into the opening" in book
    assert "ff9mapkit newgame 6000" not in book                      # a hand-made override would skip the start
    assert "with --apply also" not in book                           # no New Game files in this one

    p.write_text(p.read_text(encoding="utf-8").replace("scenario = 1600", 'inventory = [["Potion", 5]]')
                 .replace('party = ["Zidane", "Vivi"]\n', ""), encoding="utf-8", newline="\n")
    book = journey.render_deploy_playbook(journey.load_journeys(p))
    assert "# with --apply also: start_inventory" in book and "leave out the journey's New Game items" in book
    assert "ff9mapkit newgame 6000" in book and "set by the hub's menu" not in book


def _game_ready():
    try:
        import UnityPy  # noqa: F401
        from ff9mapkit import config
        return (config.find_game_path(None) / "StreamingAssets").is_dir()
    except Exception:
        return False


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_worldmap_inject_real_field_300(tmp_path):
    # full worldmap_inject on the REAL Ice Cavern entrance (field 300, a pure overworld exit): its walk-out
    # WorldMap region body is replaced with a Field(dst) warp, all langs, and the .eb stays well-formed.
    from ff9mapkit import extract
    from ff9mapkit.eb import EbScript
    eb = extract.EventBundle().eb_for_id(300)
    regions = journey._worldmap_region_funcs(eb)
    assert regions, "field 300 should have a tag-2 WorldMap walk-out region"

    # stage a fake 2-lang deploy of field 300 as the boundary member's EVT, behind an overworld-seam link
    _make_campaign(tmp_path, "forest", members=["EVF_EXIT"], id_base=6000, mod_folder="mf-ow",
                   seams=[{"frm": "EVF_EXIT", "to_real": "WORLDMAP", "kind": "overworld", "note": "wm"}])
    _make_campaign(tmp_path, "cavern", members=["IC_ENT"], id_base=6300, mod_folder="mf-ic")
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["forest", "cavern"]
entry = { campaign = "forest", field = "EVF_EXIT" }
[[journey.link]]
from = { campaign = "forest", field = "EVF_EXIT" }
to = { campaign = "cavern", field = "IC_ENT" }
""")
    plan = journey.build_deploy_plan(journey.load_journeys(p))
    game = tmp_path / "game"
    for lang in ("us", "jp"):
        d = game / "mf-ow" / lang / "field"
        d.mkdir(parents=True)
        (d / "EVT_EVF_EXIT.eb.bytes").write_bytes(eb)
    res = journey.apply_link_rewrites(plan, game, backup_dir=tmp_path / "bk")
    r = res[0]
    assert r["mode"] == "worldmap_inject" and r["found"] and r["langs"] == 2 and r["regions"] >= 1
    # the patched .eb: the walk-out region now warps Field(6300) with NO WorldMap op left in it
    out = (game / "mf-ow" / "us" / "field" / "EVT_EVF_EXIT.eb.bytes").read_bytes()
    s = EbScript.from_bytes(out)
    ei, tag = regions[0]
    f = s.entry(ei).func_by_tag(tag)
    ops = [(i.op, i.imm(0) if i.op in (0x2B, 0xB6) else None) for i in s.instrs(f)]
    assert (0x2B, 6300) in ops and not any(op == 0xB6 for op, _ in ops)
    # every entry still re-parses (entry table fixed up by replace_function_body)
    for e in s.entries:
        if not e.empty:
            for fn in e.funcs:
                list(s.instrs(fn))


def test_deploy_plan_overworld_preferred_over_ambiguous_field_seams(tmp_path):
    # A boundary member with an overworld exit AND SEVERAL ambiguous in-zone Field() doors (a shop, a sub-room):
    # the >1 Field() targets are ambiguous (previously -> 'none' -> BOUNDARY_MEMBER in reconcile), so the
    # world-map exit wins -> worldmap_inject. This is the dali/south_gate fix (their overworld exit was shadowed).
    _make_campaign(tmp_path, "za", members=["A1", "A2"], id_base=6000, mod_folder="mf-a",
                   seams=[{"frm": "A2", "to_real": "WORLDMAP", "kind": "overworld", "note": "wm"},
                          {"frm": "A2", "to_real": 998, "kind": "scripted", "note": "a shop door"},
                          {"frm": "A2", "to_real": 999, "kind": "scripted", "note": "a sub-room door"}])
    _make_campaign(tmp_path, "zb", members=["B1"], id_base=6100, mod_folder="mf-b")
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["za", "zb"]
entry = { campaign = "za", field = "A1" }
[[journey.link]]
from = { campaign = "za", field = "A2" }
to = { campaign = "zb", field = "B1" }
""")
    lk = journey.build_deploy_plan(journey.load_journeys(p)).links[0]
    assert lk.mode == "worldmap_inject" and lk.retargetable and lk.remap == {}    # overworld wins over ambiguity
    assert "overworld" in lk.seam_kinds


def test_deploy_plan_overworld_wins_over_a_lone_in_zone_door(tmp_path):
    # south_gate's case: the boundary has an overworld exit AND a SINGLE in-zone Field() door that does NOT lead
    # into the next campaign (B1's real id is 0, the door is 555). The world-map exit is the real cross-zone
    # boundary -> worldmap_inject; the in-zone door must NOT shadow it (the bug a naive len==1-first ordering hit).
    _make_campaign(tmp_path, "za", members=["A1", "A2"], id_base=6000, mod_folder="mf-a",
                   seams=[{"frm": "A2", "to_real": "WORLDMAP", "kind": "overworld", "note": "wm"},
                          {"frm": "A2", "to_real": 555, "kind": "scripted", "note": "an in-zone sub-room"}])
    _make_campaign(tmp_path, "zb", members=["B1"], id_base=6100, mod_folder="mf-b")
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["za", "zb"]
entry = { campaign = "za", field = "A1" }
[[journey.link]]
from = { campaign = "za", field = "A2" }
to = { campaign = "zb", field = "B1" }
""")
    lk = journey.build_deploy_plan(journey.load_journeys(p)).links[0]
    assert lk.mode == "worldmap_inject" and lk.remap == {}        # the in-zone door doesn't shadow the overworld


def test_deploy_plan_field_door_into_next_campaign_is_precise(tmp_path):
    # A boundary with a Field() door whose target IS the next campaign's arrival donor id (700) AND an overworld
    # exit: the door straight into the next campaign is the PRECISE boundary -> field_remap {700: dst}, beating
    # the world-map leg (review finding: a real door to the next arc must not be coarsened to worldmap_inject).
    _make_campaign(tmp_path, "za", members=["A1", "A2"], id_base=6000, mod_folder="mf-a",
                   seams=[{"frm": "A2", "to_real": "WORLDMAP", "kind": "overworld", "note": "wm"},
                          {"frm": "A2", "to_real": 700, "kind": "scripted", "note": "door into the next zone"}])
    _make_campaign(tmp_path, "zb", members=["B1"], id_base=6100, mod_folder="mf-b", sources={"B1": 700})
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["za", "zb"]
entry = { campaign = "za", field = "A1" }
[[journey.link]]
from = { campaign = "za", field = "A2" }
to = { campaign = "zb", field = "B1" }
""")
    lk = journey.build_deploy_plan(journey.load_journeys(p)).links[0]
    assert lk.mode == "field_remap" and lk.remap == {700: 6100}    # precise door into the next campaign


# ---- vehicle/airship overworld boundary: no tag-2 walk-out region -> NOT a worldmap_inject ----------
def test_confirmed_no_walkout_undeterminable_is_false(tmp_path):
    # No src_dir, or no verbatim .eb (a non-verbatim member) -> undeterminable -> False, so _seam_remap keeps
    # its legacy worldmap_inject behavior and never NEWLY suppresses a wiring it can't disprove.
    assert journey._confirmed_no_walkout(None, "X") is False
    (tmp_path / "M").mkdir()
    assert journey._confirmed_no_walkout(tmp_path, "M") is False        # no M/M.verbatim_eb.bin to read


def test_deploy_plan_vehicle_overworld_not_auto_wired(tmp_path, monkeypatch):
    # A boundary whose only onward seam is a VEHICLE/airship overworld nav-menu: its WorldMap op lives in a
    # menu/cutscene func, so there is NO tag-2 walk-out region for apply_link_rewrites to body-replace. It must
    # resolve to mode 'none' (not auto-wirable) -- NOT a worldmap_inject that hard-aborts the whole deploy when
    # _worldmap_region_funcs finds nothing (the Hilda Garde / Blue Narciss bug).
    monkeypatch.setattr(journey, "_confirmed_no_walkout", lambda *a, **k: True)
    _make_campaign(tmp_path, "za", members=["A1", "A2"], id_base=6000, mod_folder="mf-a",
                   seams=[{"frm": "A2", "to_real": "WORLDMAP", "kind": "overworld", "note": "airship menu"}])
    _make_campaign(tmp_path, "zb", members=["B1"], id_base=6100, mod_folder="mf-b")
    p = _write_manifest(tmp_path, """
[[journey]]
id = "arc"
campaigns = ["za", "zb"]
entry = { campaign = "za", field = "A1" }
[[journey.link]]
from = { campaign = "za", field = "A2" }
to = { campaign = "zb", field = "B1" }
""")
    lk = journey.build_deploy_plan(journey.load_journeys(p)).links[0]
    assert lk.mode == "none" and not lk.retargetable            # not wired -> deploy skips it (no !! abort)
    assert "vehicle" in lk.note and "World Hub" in lk.note       # the actionable playbook note


@pytest.mark.skipif(not _game_ready(), reason="needs the FF9 install + UnityPy")
def test_confirmed_no_walkout_real_vehicle_vs_walkout(tmp_path):
    # Real data: Hilda Garde 1 (2261) + Blue Narciss (2855) are VEHICLES -- their WorldMap op is a nav-menu, so
    # NO tag-2 walk-out region -> _confirmed_no_walkout True. Ice Cavern entrance (300) is a real walk-out -> False.
    from ff9mapkit import extract
    bundle = extract.EventBundle()
    for fid, name in [(2261, "HLG1"), (2855, "BLNR")]:
        (tmp_path / name).mkdir()
        (tmp_path / name / f"{name}.verbatim_eb.bin").write_bytes(bundle.eb_for_id(fid))
        assert journey._confirmed_no_walkout(tmp_path, name) is True, f"field {fid} (vehicle) has no walk-out region"
    (tmp_path / "ICENT").mkdir()
    (tmp_path / "ICENT" / "ICENT.verbatim_eb.bin").write_bytes(bundle.eb_for_id(300))
    assert journey._confirmed_no_walkout(tmp_path, "ICENT") is False     # a genuine tag-2 walk-out zone


# ---- pre-flight collision sweep (the "remove the superseded folder" report) --------------
def _fake_game(tmp, foldernames, dicts):
    """A throwaway game dir: Memoria.ini with a FolderNames line + a DictionaryPatch.txt per folder. ``dicts``
    maps folder -> [(id, name), ...] (each becomes a FieldScene line)."""
    g = tmp / "game"
    g.mkdir(exist_ok=True)
    fn = ", ".join(f'"{f}"' for f in foldernames)
    (g / "Memoria.ini").write_text(f"[Mod]\nFolderNames = {fn}\n", encoding="utf-8", newline="\n")
    for folder, rows in dicts.items():
        d = g / folder
        d.mkdir(parents=True, exist_ok=True)
        body = "\n".join(f"FieldScene {i} 11 {nm} {nm} 33" for (i, nm) in rows)
        (d / "DictionaryPatch.txt").write_text(body + "\n", encoding="utf-8", newline="\n")
    return g


def _intro_plan(tmp):
    """A 2-campaign journey: ca -> FF9CustomMap-ca (6000..6001), cb -> FF9CustomMap-cb (6100..6101),
    hub 4500 -> FF9CustomMap-world_hub."""
    _make_campaign(tmp, "ca", members=["A1", "A2"], id_base=6000, mod_folder="FF9CustomMap-ca",
                   sources={"A1": 100})
    _make_campaign(tmp, "cb", members=["B1", "B2"], id_base=6100, mod_folder="FF9CustomMap-cb")
    p = _write_manifest(tmp, """
[[journey]]
id = "intro"
name = "Intro"
campaigns = ["ca", "cb"]
entry = { campaign = "ca", field = "A1" }
""")
    return journey.build_deploy_plan(journey.load_journeys(p))


def test_preflight_clean_when_no_foreign_folder(tmp_path):
    plan = _intro_plan(tmp_path)
    g = _fake_game(tmp_path, ["FF9CustomMap-ca", "FF9CustomMap-cb", "FF9CustomMap-world_hub", "MoguriMain"], {})
    col = journey.preflight_collisions(plan, g)
    assert not col.has_blockers
    assert journey.render_collision_report(col) == ""


def test_preflight_flags_foreign_id_collision(tmp_path):
    # a SUPERSEDED foreign folder still in FolderNames registers id 6000 (== ca's entry id) -> a blocker.
    plan = _intro_plan(tmp_path)
    g = _fake_game(tmp_path, ["FF9CustomMap-OLD", "FF9CustomMap-ca", "FF9CustomMap-cb"],
                   {"FF9CustomMap-OLD": [(6000, "OLD_FIELD")]})
    col = journey.preflight_collisions(plan, g)
    assert col.has_blockers
    assert "FF9CustomMap-OLD" in col.external_folders
    assert any(i == 6000 and f == "FF9CustomMap-OLD" for (i, _mf, _nm, f, _ok, _on) in col.external_ids)
    rep = journey.render_collision_report(col)
    assert "FF9CustomMap-OLD" in rep and "remove" in rep.lower()


def test_preflight_flags_foreign_hub_id_collision(tmp_path):
    # the hub's own id (4500) clashing with a foreign folder is a blocker too (the -disc1 vs hub 4600 case).
    plan = _intro_plan(tmp_path)
    g = _fake_game(tmp_path, ["FF9CustomMap-OLDHUB", "FF9CustomMap-ca", "FF9CustomMap-cb"],
                   {"FF9CustomMap-OLDHUB": [(4500, "OLD_HUB")]})
    col = journey.preflight_collisions(plan, g)
    assert col.has_blockers
    assert any(i == 4500 for (i, *_rest) in col.external_ids)


def test_a_shared_text_block_is_a_blocker(tmp_path):
    """★ A mesID is served by exactly ONE folder's field/<block>.mes across the stacked FolderNames, so two
    of this journey's campaigns shipping the same block means the loser's dialogue is silently replaced by
    the winner's. shared_blocks was computed and RENDERED in the report, but left out of has_blockers -- the
    predicate that decides whether to stop -- so the report said "collision" and the deploy went ahead."""
    col = journey.JourneyCollisions(shared_blocks=((1073, ("FF9CustomMap-ca", "FF9CustomMap-cb")),))
    assert col.has_blockers, "a shared text block must stop the deploy, not merely be printed"
    assert not journey.JourneyCollisions().has_blockers


def test_the_id_collision_error_names_the_verb_that_fixes_it(tmp_path):
    """The message told the author to re-fork with a different --id-base, which DISCARDS hand-authored
    members. `reid` moves a campaign in place and keeps them, so the remedy names it first."""
    _make_campaign(tmp_path, "ca", members=["A"], id_base=6000)
    _make_campaign(tmp_path, "cb", members=["B"], id_base=6000)          # same band -> collision
    p = _write_manifest(tmp_path, '[[journey]]\nid = "x"\ncampaigns = ["ca", "cb"]\n'
                                  'entry = { campaign = "ca", field = "A" }\n')
    errors, _ = journey.lint_manifest(journey.load_journeys(p))
    clash = [e for e in errors if "claimed by BOTH" in e]
    assert clash, errors
    assert "reid" in clash[0] and "--fresh-ids" in clash[0], clash[0]


def test_preflight_excludes_this_journeys_own_folders(tmp_path):
    # ca's OWN folder still holds 6100 (cb's sibling band, a prior re-banded deploy): NOT a blocker (it's
    # wholesale-replaced) -- it surfaces only in stale_own, the informational "will be replaced" note.
    plan = _intro_plan(tmp_path)
    g = _fake_game(tmp_path, ["FF9CustomMap-ca", "FF9CustomMap-cb"],
                   {"FF9CustomMap-ca": [(6100, "STALE")]})
    col = journey.preflight_collisions(plan, g)
    assert not col.has_blockers
    assert any(f == "FF9CustomMap-ca" and 6100 in ids for (f, ids) in col.stale_own)
    rep = journey.render_collision_report(col)
    assert "FF9CustomMap-ca" in rep and "replaced" in rep.lower()


def test_preflight_includes_hub_evt_name(tmp_path):
    # the hub ships its own EVT_<token>.eb, so the name axis must sweep it vs foreign folders (review LOW #1).
    plan = _intro_plan(tmp_path)
    ids, eb, _scene = journey._journey_registrations(plan, hub_name="WORLD_HUB")
    assert 4500 in ids                                       # hub id still covered (the ID axis)
    assert eb.get("EVT_WORLD_HUB") == plan.hub_folder        # hub EVT name now on the NAME axis
    # ...and without a hub_name the hub EVT name is simply absent (no crash, no false entry)
    _ids2, eb2, _s2 = journey._journey_registrations(plan)
    assert not any(k.startswith("EVT_WORLD_HUB") for k in eb2)


def test_preflight_degrades_without_memoria_ini(tmp_path):
    # no Memoria.ini -> empty stack -> nothing to collide with (graceful, like the deploystack helpers).
    plan = _intro_plan(tmp_path)
    g = tmp_path / "empty_game"
    g.mkdir()
    col = journey.preflight_collisions(plan, g)
    assert not col.has_blockers and not col.stale_own


def test_journey_global_flags_round_trip_and_lint(tmp_path):
    # the JOURNEY-GLOBAL [[flag]] tier: set_manifest_flags writes (idempotent), load parses, manifest_flag_names
    # maps name->index (the build propagation), and lint enforces safe-band + above-all-campaign-windows + unique.
    _make_campaign(tmp_path, "ca", members=["A1", "A2"], id_base=6000, sources={"A1": 100, "A2": 101})
    body = ('[[journey]]\nid = "j"\nname = "J"\ncampaigns = ["ca"]\n'
            'entry = { campaign = "ca", field = "A1" }\n')
    jp = _write_manifest(tmp_path, body)
    journey.set_manifest_flags(jp, [{"name": "met_quina", "index": 12000}])
    journey.set_manifest_flags(jp, [{"name": "met_quina", "index": "12000"}])   # idempotent + str coerced
    txt = jp.read_text(encoding="utf-8")
    assert txt.count("[[flag]]") == 1 and 'id = "j"' in txt and "[hub]" in txt   # no accumulation; manifest intact
    m = journey.load_journeys(jp)
    assert m.flags == [{"name": "met_quina", "index": 12000}]
    assert journey.manifest_flag_names(m) == {"met_quina": 12000}                # the cross-campaign propagation map
    assert not any("journey-global" in e for e in journey.lint_manifest(m, deep=False)[0])   # 12000 is above the window
    # below the campaign's flag window (its members occupy from FIRST_SAFE_FLAG) -> rejected
    m.flags = [{"name": "x", "index": FIRST_SAFE_FLAG + 1}]
    assert any("journey-global" in e and "campaign's flag window" in e for e in journey.lint_manifest(m, deep=False)[0])
    m.flags = [{"name": "a", "index": 100}]                                      # out of the safe band
    assert any("journey-global" in e and "safe band" in e for e in journey.lint_manifest(m, deep=False)[0])
    m.flags = [{"name": "a", "index": 12000}, {"name": "b", "index": 12000}]     # duplicate index
    assert any("journey-global" in e and "used by two" in e for e in journey.lint_manifest(m, deep=False)[0])


def test_lint_manifest_deep_resolves_journey_global_gate(tmp_path):
    # THE deploy gate: deploy_journey lints BEFORE it builds, so lint_manifest(deep=True) must hand each campaign
    # the journey-global flag names -- else a member's `requires_flag = "<journey-global>"` fails campaign-lint as
    # "unknown flag name", a manifest ERROR that aborts the deploy (even though the build WOULD resolve it). The
    # journey-global tier was unit-tested only at deep=False, so this end-to-end member-resolution gap shipped.
    _make_campaign(tmp_path, "cb", members=["A", "B"], id_base=6000)
    (tmp_path / "cb" / "B" / "B.field.toml").write_text(
        '[field]\nid = 6001\nname = "B"\narea = 11\ntext_block = 1073\n'
        '[[gateway]]\nto = 6000\nentrance = 0\nzone = [[0,0]]\nrequires_flag = "gate_b"\n',
        encoding="utf-8", newline="\n")
    body = '[[journey]]\nid = "j"\ncampaigns = ["cb"]\nentry = { campaign = "cb", field = "A" }\n'
    jp = _write_manifest(tmp_path, body)
    journey.set_manifest_flags(jp, [{"name": "gate_b", "index": 12000}])
    errors, _ = journey.lint_manifest(journey.load_journeys(jp), deep=True)
    assert not any("gate_b" in e and "unknown flag name" in e for e in errors), errors
    # control: WITHOUT the journey-global [[flag]], the member can't resolve gate_b -> the deploy-blocking error
    _write_manifest(tmp_path, body)                               # rewrite manifest with NO [[flag]] table
    errors2, _ = journey.lint_manifest(journey.load_journeys(jp), deep=True)
    assert any("gate_b" in e and "unknown flag name" in e for e in errors2), errors2


def test_journey_cross_tier_flag_collision(tmp_path):
    # a campaign-shared flag and a journey-global flag at the SAME index alias the same global bit -> (g2) catches it
    _make_campaign(tmp_path, "ca", members=["A1"], id_base=6000, sources={"A1": 100})
    cplan = campaign.load_campaign(tmp_path / "ca" / "campaign.toml")
    campaign.set_shared_flags(cplan, tmp_path / "ca", [{"name": "camp_1", "index": 12000}])
    body = '[[journey]]\nid = "j"\ncampaigns = ["ca"]\nentry = { campaign = "ca", field = "A1" }\n'
    jp = _write_manifest(tmp_path, body)
    journey.set_manifest_flags(jp, [{"name": "camp_2", "index": 12000}])      # SAME index as the campaign flag
    errs = journey.lint_manifest(journey.load_journeys(jp), deep=False)[0]
    assert any("shared-flag index 12000" in e and "BOTH" in e for e in errs), errs
    journey.set_manifest_flags(jp, [{"name": "camp_2", "index": 12001}])      # distinct -> clean
    assert not any("shared-flag index" in e for e in journey.lint_manifest(journey.load_journeys(jp), deep=False)[0])
    # shared_flag_reservation: floor is above the campaign window; the campaign's 12000 is reserved (auto-avoid)
    floor, reserved = journey.shared_flag_reservation(journey.load_journeys(jp))
    assert floor > FIRST_SAFE_FLAG and 12000 in reserved


def test_text_block_windows_refuse_to_pass_the_int16_ceiling():
    """A mesID is CONSUMED as Int16 (`fldLocNo = (Int16)eventIDToMESID[fldMapNo]`), so a window laid past
    32767 wraps NEGATIVE and the field renders no dialogue at all -- silently, with no error anywhere. Refuse
    at lay-out time rather than ship a journey whose later campaigns are mute."""
    from ff9mapkit import journey as J

    class _P:                                    # a stand-in plan: only `members` is read
        def __init__(self, n):
            self.members = [None] * n

    def windows(sizes):
        jr = J.Journey.__new__(J.Journey)
        jr.campaigns = [f"c{i}" for i in range(len(sizes))]
        return J._text_block_windows([jr], {f"c{i}": (_P(n), None) for i, n in enumerate(sizes)})

    w = windows([3, 4])                          # ordinary journey: end-to-end, disjoint, no overlap
    assert w["c0"] == J.TEXT_BLOCK_BASE and w["c1"] == J.TEXT_BLOCK_BASE + 3

    # a journey whose members would run the window past the ceiling is a clean JourneyError, not silence
    over = J.TEXT_BLOCK_CEILING - J.TEXT_BLOCK_BASE + 1
    with pytest.raises(J.JourneyError, match="Int16"):
        windows([over])


def _append_persist(root, folder, member, name, values, tid=6004242):
    f = root / folder / member / f"{member}.field.toml"
    f.write_text(f.read_text(encoding="utf-8")
                 + '\n[[npc]]\nname = "u"\npos = [0, 0]\n\n[behavior]\n'
                 + f'\n[[behavior.table]]\nname = "{name}"\nid = {tid}\npersist = true\nvalues = {values}\n'
                 + '\n[[behavior.unit]]\nnpc = "u"\n[[behavior.unit.branch]]\ndo = { hold = [0, 0] }\n',
                 encoding="utf-8", newline="\n")


_ARC = """
[[journey]]
id = "arc"
campaigns = ["ca", "cb"]
entry = { campaign = "ca", field = "A1" }
[[journey.link]]
from = { campaign = "ca", field = "A2" }
to = { campaign = "cb", field = "B1" }
"""


def test_lint_persistent_tables_across_campaigns(tmp_path):
    """(g3) Every campaign of a journey plays into ONE save, so a persistent table id is one saved vector
    for the whole journey. Two campaigns that each take the docs' example id with DIFFERENT tables pass
    their own (e4) lint -- each sees one declaration -- and re-seed each other forever in play."""
    _two_campaigns(tmp_path)
    _append_persist(tmp_path, "ca", "A1", "memo", "[1, 2, 3]")
    _append_persist(tmp_path, "cb", "B1", "ledger", "[0, 0, 0, 0]")
    errors, _ = journey.lint_manifest(journey.load_journeys(_write_manifest(tmp_path, _ARC)))
    assert any("declare persistent table id 6004242 differently" in e and "campaign 'ca' member 'A1'" in e
               and "campaign 'cb' member 'B1'" in e for e in errors), errors


def test_lint_persistent_tables_across_campaigns_identical_is_clean(tmp_path):
    _two_campaigns(tmp_path)
    _append_persist(tmp_path, "ca", "A1", "memo", "[1, 2, 3]")
    _append_persist(tmp_path, "cb", "B1", "memo", "[1, 2, 3]")
    errors, warnings = journey.lint_manifest(journey.load_journeys(_write_manifest(tmp_path, _ARC)))
    assert not any("persistent" in x for x in errors + warnings), (errors, warnings)


def test_lint_persistent_conflict_inside_one_campaign_is_not_reported_twice(tmp_path):
    _two_campaigns(tmp_path)
    _append_persist(tmp_path, "ca", "A1", "memo", "[1, 2, 3]")
    _append_persist(tmp_path, "ca", "A2", "memo", "[1, 2, 3, 4]")
    errors, _ = journey.lint_manifest(journey.load_journeys(_write_manifest(tmp_path, _ARC)))
    hits = [e for e in errors if "declare persistent table id 6004242 differently" in e]
    assert len(hits) == 1 and hits[0].startswith("campaign 'ca':"), hits      # (e4)'s, not (g3)'s


def test_the_playbook_uses_commands_an_installed_kit_has():
    """The playbook printed `py tools/...` lines (a repo checkout only) and skipped --extract-camera on the hub,
    whose build then failed on a missing camera_hub.bgx (tutorial 05 walk)."""
    import inspect
    src = inspect.getsource(journey.render_deploy_playbook)
    assert "py tools/" not in src
    assert "assemble-journey {jref} --out {hub_toml} --extract-camera" in src
