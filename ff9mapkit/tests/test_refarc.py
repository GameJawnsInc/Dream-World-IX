"""The FF9 reference-arc scaffold (:mod:`ff9mapkit.refarc`): the curated arc->seed table loader + the
fork playbook, the hub with one story through the arcs, and what still reads the older form of that file. Pure + tk-free --
no game install, no Qt."""

from __future__ import annotations

import tomllib

import pytest

from ff9mapkit import campaign as _campaign
from ff9mapkit import cli, home, journey, refarc
from ff9mapkit.editor.jobs import fork_command_argv


# --------------------------------------------------------------------------- the packaged disc-1 table
def test_packaged_table_loads_in_story_order():
    aset = refarc.load_reference_arcs()
    assert aset.title and len(aset.arcs) >= 10
    keys = [a.key for a in aset.arcs]
    assert keys[0] == "alexandria" and "ice_cavern" in keys and "dali" in keys
    # every arc has a real-field seed + a name; keys are unique
    assert all(a.seed > 0 and a.name for a in aset.arcs)
    assert len(set(keys)) == len(keys), "arc keys must be unique (each = a distinct campaign folder)"


def test_id_bases_are_disjoint_and_prefixes_unique():
    aset = refarc.load_reference_arcs()
    bases = [refarc.arc_id_base(i) for i in range(len(aset.arcs))]
    assert bases == sorted(bases) and len(set(bases)) == len(bases), "id bands must not overlap"
    assert all(b2 - b1 >= 25 for b1, b2 in zip(bases, bases[1:])), "each band must clear import-chain's 25 members"
    prefixes = refarc.arc_name_prefixes(aset)
    assert len(set(prefixes.values())) == len(prefixes), "FBG/EVT name prefixes must be unique (by-name resolution)"


def test_arc_id_base_skips_reserved_world_band():
    # ids 9000-9012 are engine-reserved world-map slots (EVT_WORLD_WORLD00..12); no arc band may touch them, or a
    # fork there clobbers the world script in the GLOBAL EventDB and every field->overworld transition crashes.
    bases = [refarc.arc_id_base(i) for i in range(73)]            # a big region-catalog-sized set marches past 9000
    for b in bases:
        assert not (b <= 9012 and b + refarc.ARC_ID_SPAN > 9000), f"band {b}..{b + refarc.ARC_ID_SPAN - 1} hits 9000-9012"
        assert not b <= 16000 < b + refarc.ARC_ID_SPAN, f"band {b}.. holds 16000, which the engine plays its ending for"
    assert bases == sorted(set(bases))                            # still disjoint + monotonic
    assert refarc.arc_id_base(14) == 8800                         # last band below the reserved one is unchanged
    assert refarc.arc_id_base(15) == 9200                         # the naive-9000 band is bumped past 9000-9199


def test_arc_id_base_skips_reserved_band_on_a_non_span_aligned_base():
    # a non-default/non-span-aligned --id-base can straddle 9000-9012 from EITHER direction without `nb` itself
    # ever landing >= 9000 -- the band, not just its start, must clear the reserved range.
    b = refarc.arc_id_base(0, base=8950, span=200)         # [8950, 9150) straddles from BELOW
    assert not (b <= 9012 and b + 200 > 9000), f"band {b}..{b + 199} hits 9000-9012"
    b = refarc.arc_id_base(0, base=9005, span=200)         # starts INSIDE the reserved range
    assert not (b <= 9012 and b + 200 > 9000), f"band {b}..{b + 199} hits 9000-9012"
    b = refarc.arc_id_base(0, base=8990, span=1000)        # a wide band that fully ENGULFS the reserved range
    assert not (b <= 9012 and b + 1000 > 9000), f"band {b}..{b + 999} hits 9000-9012"


def test_compose_region_fork_single_and_composed():
    # the GUI "Fork FF9 regions" catalog: one region -> its seed + its tag; several -> composed seeds, no prefix
    aset = refarc.load_reference_arcs()
    a0, a1 = aset.arcs[0], aset.arcs[1]
    seeds1, pfx1, n1 = refarc.compose_region_fork(aset, [a0.key])
    assert seeds1 == str(a0.seed) and "," not in seeds1 and n1 == 1
    assert pfx1 == refarc.arc_name_prefixes(aset)[a0.key]          # single -> the region's unique tag
    seeds2, pfx2, n2 = refarc.compose_region_fork(aset, [a0.key, a1.key])
    assert seeds2 == f"{a0.seed},{a1.seed}" and n2 == 2 and pfx2 == ""   # composed in CATALOG order, author names it
    # order follows the CATALOG, not the selection order -- even for a 3-pick out-of-order selection
    if len(aset.arcs) >= 5:
        ks = [aset.arcs[4].key, aset.arcs[0].key, aset.arcs[2].key]
        assert refarc.compose_region_fork(aset, ks)[0] == ",".join(str(aset.arcs[i].seed) for i in (0, 2, 4))
    # unknown keys are silently dropped -> a lone real pick stays a SINGLE pick (still gets its tag)
    assert refarc.compose_region_fork(aset, [a0.key, "__nope__"]) == (str(a0.seed), pfx1, 1)
    assert refarc.compose_region_fork(aset, [a0.key, a0.key])[2] == 1     # duplicate keys collapse (set-dedup)
    with pytest.raises(refarc.RefArcError):
        refarc.compose_region_fork(aset, [])                      # nothing selected
    with pytest.raises(refarc.RefArcError):
        refarc.compose_region_fork(aset, ["__only_unknown__"])    # all unknown -> nothing to fork


def test_members_roundtrip_and_fork_command_emits_ids(tmp_path):
    # an arc WITH members forks just that cluster (--ids); WITHOUT, the whole zone (--whole-zone). Both round-trip.
    aset = refarc.ReferenceArcSet(title="T", arcs=[
        refarc.ReferenceArc(key="opening", name="Opening", seed=100, zone="alxt",
                            members=[*range(100, 118), 150, 151]),     # non-contiguous cluster
        refarc.ReferenceArc(key="whole", name="Whole", seed=300, zone="iccv")])     # no members
    cmd_ids = refarc.fork_command(aset.arcs[0], id_base=6000, tag="OP", flags_per_field=32)
    assert "--ids 100-117,150-151" in cmd_ids and "--whole-zone" not in cmd_ids
    cmd_whole = refarc.fork_command(aset.arcs[1], id_base=6200, tag="WH", flags_per_field=32)
    assert "--whole-zone" in cmd_whole and "--ids" not in cmd_whole
    # render -> reload preserves members exactly (compact range string), and None stays None
    p = tmp_path / "rc.toml"
    p.write_text(refarc.render_arc_table_toml(aset), encoding="utf-8")
    back = refarc.load_reference_arcs(p)
    assert back.arcs[0].members == [*range(100, 118), 150, 151]
    assert back.arcs[1].members is None
    # a malformed members string is rejected loudly
    p.write_text('title="x"\n[[arc]]\nkey="k"\nname="K"\nseed=1\nmembers="9-1"\n', encoding="utf-8")
    with pytest.raises(refarc.RefArcError):
        refarc.load_reference_arcs(p)


def test_compose_region_ids_unions_and_falls_back():
    aset = refarc.ReferenceArcSet(title="T", arcs=[
        refarc.ReferenceArc(key="a", name="A", seed=100, zone="z", members=[100, 101, 102]),
        refarc.ReferenceArc(key="b", name="B", seed=200, zone="z", members=[200, 201]),
        refarc.ReferenceArc(key="whole", name="W", seed=300, zone="z")])   # no members
    assert refarc.compose_region_ids(aset, ["a"]) == "100-102"
    assert refarc.compose_region_ids(aset, ["a", "b"]) == "100-102,200-201"   # union of both clusters
    assert refarc.compose_region_ids(aset, ["a", "whole"]) is None            # any whole-zone region -> fall back
    assert refarc.compose_region_ids(aset, []) is None
    assert refarc.compose_region_ids(aset, ["__nope__"]) is None


def test_fork_playbook_lines_are_runnable_import_chain_commands():
    aset = refarc.load_reference_arcs()
    pb = refarc.fork_playbook(aset)
    assert len(pb) == len(aset.arcs)
    folders = []
    for arc, cmd in pb:
        assert cmd.startswith("py -m ff9mapkit import-chain ")
        assert f"import-chain {arc.seed}" in cmd and f"--out {arc.key}" in cmd
        assert "--verbatim" in cmd and "--id-base" in cmd and "--name-prefix" in cmd
        assert "--mod-folder FF9CustomMap-" in cmd       # each arc deploys into its OWN stacked folder
        assert "--flags-per-field" in cmd                # ...and a chain-sized flag block
        folders.append(cmd.split("--mod-folder ", 1)[1].split()[0])
    # the assembler ABORTS on a shared mod_folder -> the playbook must give every arc a distinct one
    assert len(set(folders)) == len(folders), f"mod folders must be disjoint: {folders}"


def test_playbook_flag_windows_fit_the_safe_band():
    # the assembler lays every campaign's flag window end-to-end inside the safe band; at the default 64
    # flags/field a 12-arc chain OVERFLOWS, so the playbook must emit a smaller --flags-per-field that fits.
    aset = refarc.load_reference_arcs()
    fpf = refarc.arc_flags_per_field(len(aset.arcs))
    assert len(aset.arcs) * refarc.MAX_FIELDS_PER_ARC * fpf <= refarc.SAFE_FLAG_BUDGET, "flag windows overflow"
    assert all(f"--flags-per-field {fpf}" in cmd for _a, cmd in refarc.fork_playbook(aset))
    # the per-arc-count sizing actually shrinks as the chain grows
    assert refarc.arc_flags_per_field(2) >= refarc.arc_flags_per_field(12) >= refarc.arc_flags_per_field(40)


def test_the_flag_budget_leaves_room_for_the_hubs_memory():
    """The hub keeps the place of the story behind the campaigns' flags. With the whole lane, nine arcs would have been given
    16 flags for a room, and the last window would have lain on that record."""
    assert refarc.SAFE_FLAG_BUDGET == home.floor(1) - _campaign.FIRST_SAFE_FLAG
    assert refarc.arc_flags_per_field(9) == 8 and 9 * refarc.MAX_FIELDS_PER_ARC * 16 > refarc.SAFE_FLAG_BUDGET


def test_default_hub_is_mognet_central():
    # the hub's room looks like Mognet Central (FF9's journey nexus), or like the picture that is named
    room = tomllib.loads(refarc.arc_hub(refarc.load_reference_arcs()).room_text)["field"]
    assert room["borrow_bg"] == refarc.HUB_BORROW_BG
    other = refarc.arc_hub(refarc.load_reference_arcs(), borrow_bg="GRGR_MAP420_GR_CEN_0")
    assert tomllib.loads(other.room_text)["field"]["borrow_bg"] == "GRGR_MAP420_GR_CEN_0"
    with pytest.raises(ValueError, match="NOPE_MAP1"):
        refarc.arc_hub(refarc.load_reference_arcs(), borrow_bg="NOPE_MAP1")


def test_parse_fork_commands_roundtrips_the_emitted_playbook():
    # the GUI 'Fork the arcs' panel recovers the per-arc import-chain commands from the journeys.toml header.
    aset = refarc.load_reference_arcs()
    text = refarc.arc_hub(aset, story_name='The "Tantalus" play').journeys
    parsed = refarc.parse_fork_commands(text)
    assert [p.key for p in parsed] == [a.key for a in aset.arcs]      # every arc, in file order
    assert [p.seed for p in parsed] == [a.seed for a in aset.arcs]
    ic = next(p for p in parsed if p.key == "ice_cavern")
    assert ic.command.startswith("import-chain 300 --out ice_cavern") and "--flags-per-field 8" in ic.command
    # the first one names the story, and the name reaches import-chain as one word
    argv = fork_command_argv(parsed[0].command)
    assert argv[argv.index("--story-name") + 1] == "The 'Tantalus' play"
    assert not any("--story-name" in p.command for p in parsed[1:])
    assert refarc.parse_fork_commands('[hub]\nid = 4600\n') == []     # a hand-written file has no playbook


def test_packaged_seeds_are_real_forkable_fields():
    # every disc-1 seed must resolve to a real FF9 field (a dead id only fails at STEP-1 fork time -- catch it
    # here so a future edit to the table is caught offline). The id->FBG table is provenance-clean + baked.
    from ff9mapkit import extract
    if not getattr(extract, "ID_TO_FBG", None):
        pytest.skip("ID_TO_FBG table unavailable in this install")
    aset = refarc.load_reference_arcs()
    dead = [(a.key, a.seed) for a in aset.arcs if a.seed not in extract.ID_TO_FBG]
    assert not dead, f"these arc seeds are not real forkable fields: {dead}"


# --------------------------------------------------------------------------- the journeys.toml output
def test_the_emitted_hub_loads_as_one_story_that_its_first_campaign_starts(tmp_path):
    aset = refarc.load_reference_arcs()
    new = refarc.arc_hub(aset, hub_name="My Disc 1", hub_id=4711)
    m = journey.load_journeys(new.write(tmp_path))          # the structural schema is valid
    assert m.hub_room == tmp_path / "My_Disc_1" / "my_disc_1.field.toml"
    assert tomllib.loads(m.hub_room.read_text(encoding="utf-8"))["field"]["id"] == 4711
    (row,) = tomllib.loads(new.journeys)["journey"]
    assert row == {"id": "ff9_disc1", "campaigns": [a.key for a in aset.arcs], "save": 1}
    j = m.journeys[0]
    assert not j.is_bare and j.entry.campaign == aset.arcs[0].key
    # the fork playbook + each arc's seed/command live in the header comments
    assert "STEP 1" in new.journeys and f"import-chain {aset.arcs[2].seed}" in new.journeys
    # nothing is left to fill in, and no command to fill it
    assert not any(w in new.journeys for w in ("_MEMBER", "[[journey.link]]", "[journey.seed]", "--reconcile"))
    # ascii-only (a generated, hand-edited file -- no cp1252 surprises)
    assert all(ord(c) < 128 for c in new.journeys + new.room_text)


def test_rendered_journey_lints_with_fork_first_guidance(tmp_path):
    # the campaigns aren't forked yet -> lint flags exactly that, pointing at the import-chain command. This
    # is the intended ONBOARDING signal, not a structural defect.
    path = refarc.arc_hub(refarc.load_reference_arcs()).write(tmp_path)
    errs, _warns = journey.lint_manifest(journey.load_journeys(path))
    assert errs and any("make it first" in e and "import-chain" in e for e in errs), errs


def test_custom_table_and_validation(tmp_path):
    good = tmp_path / "arcs.toml"
    good.write_text('title = "Mini"\n[[arc]]\nkey = "a"\nname = "A"\nseed = 300\n'
                    '[[arc]]\nkey = "b"\nname = "B"\nseed = 350\nbeat = 2600\n', encoding="utf-8")
    aset = refarc.load_reference_arcs(good)
    assert [a.key for a in aset.arcs] == ["a", "b"] and aset.arcs[1].beat == 2600
    # a beat on the FIRST arc -> the story point on the card that its fork command writes
    a0 = tmp_path / "seeded.toml"
    a0.write_text('[[arc]]\nkey = "z"\nname = "Z"\nseed = 300\nbeat = 1950\n', encoding="utf-8")
    (fork,) = refarc.parse_fork_commands(refarc.arc_hub(refarc.load_reference_arcs(a0)).journeys)
    assert fork.command.endswith("--scenario 1950")
    assert not any("--scenario" in cmd for _a, cmd in refarc.fork_playbook(aset)), "b's beat is no start of the story"

    dup = tmp_path / "dup.toml"
    dup.write_text('[[arc]]\nkey = "x"\nname = "X"\nseed = 1\n[[arc]]\nkey = "x"\nname = "Y"\nseed = 2\n',
                   encoding="utf-8")
    with pytest.raises(refarc.RefArcError):
        refarc.load_reference_arcs(dup)
    missing = tmp_path / "missing.toml"
    missing.write_text('[[arc]]\nname = "no key"\nseed = 1\n', encoding="utf-8")
    with pytest.raises(refarc.RefArcError):
        refarc.load_reference_arcs(missing)
    empty = tmp_path / "empty.toml"
    empty.write_text('title = "nothing"\n', encoding="utf-8")
    with pytest.raises(refarc.RefArcError):
        refarc.load_reference_arcs(empty)


# --------------------------------------------------------------------------- an older file: reconcile (after Fork-All)
def _older(*arcs, title="Test Arc") -> str:
    """The journeys.toml that kit 1.0.0b24 wrote for ``arcs`` = ``(key, name, seed, note)``: an ``entry`` to fill in, a
    generated hub, and the starting state on the row."""
    n = len(arcs)
    steps, links = [], []
    for i, (key, name, seed, note) in enumerate(arcs):
        tag = key.replace("_", "").upper()[:4]
        steps += [f"#   {i + 1:>2}. py -m ff9mapkit import-chain {seed} --out {key} --whole-zone --verbatim --id-base "
                  f"{6000 + 200 * i} --name-prefix {tag} --mod-folder FF9CustomMap-{tag.lower()} --flags-per-field 32"]
        steps += [f"#       -- {name}: {note}"] if note else []
    for (a, an, aseed, _n), (b, bn, bseed, _m) in zip(arcs, arcs[1:]):
        links += ["# [[journey.link]]", f'# from = {{ campaign = "{a}", field = "BOUNDARY_MEMBER" }}   # {an} (real {aseed})',
                  f'# to = {{ campaign = "{b}", field = "ARRIVAL_MEMBER", entrance = 0 }}   # {bn} (real {bseed})']
    s = lambda k: "" if k == 1 else "s"                        # noqa: E731
    return "\n".join([
        f"# {title} -- an FF9 reference arc (the north-star fork-and-test harness).", "#",
        "# STEP 1 -- fork every arc (run these FROM this folder, so each --out <key> lands beside this file).", *steps, "#",
        "# STEP 2 -- fill `entry` below with the first arc's start member. This does it for you:",
        "#          ff9mapkit reference-arcs --reconcile journeys.toml   (Workspace: Fill entry from forks)", "",
        "[hub]", 'name = "FF9_Disc_1"          # an EVT_/FBG_ token (no spaces -- the field name)',
        "id = 5286                  # the hub field id (custom band, >= 4000; NOT in an arc band)",
        "area = 56                  # the borrowed room's FBG area (FBG_N<area>_...)",
        'borrow_bg = "MGNT_MAP810_MN_MOG_0"   # a real field whose art the hub reuses (`list-fields`)',
        "borrow_field = 3100              # the real field -> `deploy_journey --apply` auto-extracts its camera", "",
        "[[journey]]", 'id = "ff9_disc1"        # the stable story slug', f'name = "{title}"   # shown on the hub menu',
        "campaigns = [" + ", ".join(f'"{a[0]}"' for a in arcs) + "]",
        f"#   ^ the {n} arc folder{s(n)} (fork them in STEP 1 above; order = story order).",
        f'entry = {{ campaign = "{arcs[0][0]}", field = "ENTRY_MEMBER" }}   # CHANGE: the start member of {arcs[0][1]} '
        f"(real field {arcs[0][2]})", "",
        f"# One link per arc boundary ({n} arc{s(n)} -> {n - 1} link{s(n - 1)}). OPTIONAL: the game's own",
        "# warps connect the arcs at deploy. Uncomment + fill a row only to send a boundary somewhere else",
        "# (the member that walks OUT of arc i, and the arrival member of arc i+1):", *links, "",
        "# The New-Game starting state for this story (the story_flags capstone). Uncomment + edit:",
        "[journey.seed]", f"scenario = 0        # {arcs[0][1]}'s opening beat", ""])


def _write_forked_campaign(base, key, *, entry, members, seams):
    """Materialize a forked ``<key>/campaign.toml`` (the STEP-1 artifact reconcile reads). ``members`` =
    ``[(name, source_real_id, new_id)]``; ``seams`` = ``[(frm, to_real, kind)]``."""
    plan = _campaign.CampaignPlan(
        name=key, mod_folder=f"FF9CustomMap-{key}", id_base=members[0][2],
        flag_base=_campaign.FIRST_SAFE_FLAG, flags_per_field=16, entry_name=entry, entry_entrance=0,
        members=[_campaign.Member(src, nid, nm, "native", 11, "", f"{nm}/{nm}.field.toml", False)
                 for (nm, src, nid) in members],
        seams=[{"frm": f, "to_real": tr, "kind": k, "note": "", "to_member": None} for (f, tr, k) in seams],
        verbatim=True)
    d = base / key
    d.mkdir(parents=True, exist_ok=True)
    (d / "campaign.toml").write_text(_campaign.render_campaign_toml(plan), encoding="utf-8", newline="\n")


def _three_arc_scaffold():
    return _older(("arc_a", "Arc A", 100, ""), ("arc_b", "Arc B", 200, ""), ("arc_c", "Arc C", 300, ""))


def test_reconcile_fills_entry_no_link_rows(tmp_path):
    # (i): reconcile fills the ENTRY + strips link templates; it writes NO link rows -- cross-campaign warps
    # AUTO-WIRE at DEPLOY from the real .eb seams. resolve_journey is where the connectivity materializes.
    _write_forked_campaign(tmp_path, "arc_a", entry="A1",
                           members=[("A1", 100, 6000), ("A2", 101, 6001)], seams=[("A2", 200, "scripted")])
    _write_forked_campaign(tmp_path, "arc_b", entry="B1",
                           members=[("B1", 200, 6100), ("B2", 201, 6101)], seams=[("B2", "WORLDMAP", "overworld")])
    _write_forked_campaign(tmp_path, "arc_c", entry="C1",
                           members=[("C1", 300, 6200), ("C2", 301, 6201)], seams=[])
    out, notes = refarc.reconcile_arc_journey(_three_arc_scaffold(), tmp_path)
    assert "ENTRY_MEMBER" not in out and out.count("\n[[journey.link]]") == 0   # entry filled, NO active link rows
    assert any(n.level == "filled" and "entry" in n.text for n in notes)
    assert any("auto-wire at DEPLOY" in n.text for n in notes)
    p = tmp_path / "journeys.toml"
    p.write_text(out, encoding="utf-8")
    m = journey.load_journeys(p)
    j = m.journeys[0]
    assert j.entry.campaign == "arc_a" and j.entry.field == "A1" and j.links == []   # zero explicit links
    rj = journey.resolve_journey(j, journey.load_campaign_plans(m), m)     # connectivity AUTO-DERIVED here
    edges = {(l["src_campaign"], l["src_field"], l["dst_campaign"], l["dst_field"]) for l in rj.links}
    assert ("arc_a", "A2", "arc_b", "B1") in edges                     # precise Field 200 -> B1
    assert ("arc_b", "B2", "arc_c", "C1") in edges                     # overworld -> arc_c entry (listed order)


def test_reconcile_flags_a_stranded_campaign(tmp_path):
    # arc_a's seams reach arc_c (Field 300), NOT the next arc_b, and nothing warps INTO arc_b -> reconcile reports
    # arc_b STRANDED (the game doesn't connect it in this set), the lint warns unreachable. No BOUNDARY_MEMBER.
    _write_forked_campaign(tmp_path, "arc_a", entry="A1", members=[("A1", 100, 6000), ("A2", 101, 6001)],
                           seams=[("A2", 300, "scripted")])
    _write_forked_campaign(tmp_path, "arc_b", entry="B1", members=[("B1", 200, 6100), ("B2", 201, 6101)], seams=[])
    _write_forked_campaign(tmp_path, "arc_c", entry="C1",
                           members=[("C1", 300, 6200), ("C2", 301, 6201)], seams=[])
    out, notes = refarc.reconcile_arc_journey(_three_arc_scaffold(), tmp_path)
    assert "BOUNDARY_MEMBER" not in out
    assert any("arc_b" in n.text and "no real warp connects" in n.text for n in notes)
    p = tmp_path / "journeys.toml"
    p.write_text(out, encoding="utf-8")
    _e, warns = journey.lint_manifest(journey.load_journeys(p))
    assert any("unreachable" in w and "arc_b" in w for w in warns)


def test_reconcile_skips_when_not_forked(tmp_path):
    # no campaign folders on disk yet -> a 'skip' note pointing at STEP 1, and the text is unchanged.
    text = _three_arc_scaffold()
    out, notes = refarc.reconcile_arc_journey(text, tmp_path)
    assert out == text
    assert any(n.level == "skip" and "fork the campaigns first" in n.text for n in notes)


def test_reconcile_is_idempotent(tmp_path):
    for k, e, mem, sm in [("arc_a", "A1", [("A1", 100, 6000), ("A2", 101, 6001)], [("A2", 200, "scripted")]),
                          ("arc_b", "B1", [("B1", 200, 6100), ("B2", 201, 6101)], [("B2", "WORLDMAP", "overworld")]),
                          ("arc_c", "C1", [("C1", 300, 6200), ("C2", 301, 6201)], [])]:
        _write_forked_campaign(tmp_path, k, entry=e, members=mem, seams=sm)
    once, _ = refarc.reconcile_arc_journey(_three_arc_scaffold(), tmp_path)
    twice, notes = refarc.reconcile_arc_journey(once, tmp_path)    # re-running must not duplicate links / re-touch
    assert twice == once
    assert any(n.level == "skip" for n in notes)


def test_auto_wire_precise_arrival_over_overworld(tmp_path):
    # A boundary member with a Field() door INTO the next arc AND an incidental overworld exit keeps its PRECISE
    # arrival (the door's real target member B2), not the generic entry -- the Field seam wins over the overworld.
    _write_forked_campaign(tmp_path, "arc_a", entry="A1", members=[("A1", 100, 6000), ("A2", 101, 6001)],
                           seams=[("A2", 201, "scripted"), ("A2", "WORLDMAP", "overworld")])
    # arc_b: B1 is the entry (source 200); B2 (source 201) is the NON-entry member the A2 door lands on.
    _write_forked_campaign(tmp_path, "arc_b", entry="B1", members=[("B1", 200, 6100), ("B2", 201, 6101)], seams=[])
    out, _ = refarc.reconcile_arc_journey(_older(("arc_a", "A", 100, ""), ("arc_b", "B", 200, "")), tmp_path)
    p = tmp_path / "journeys.toml"
    p.write_text(out, encoding="utf-8")
    m = journey.load_journeys(p)
    rj = journey.resolve_journey(m.journeys[0], journey.load_campaign_plans(m), m)
    edges = {(l["src_campaign"], l["src_field"], l["dst_campaign"], l["dst_field"]) for l in rj.links}
    assert ("arc_a", "A2", "arc_b", "B2") in edges                 # precise B2 (real 201), not the entry B1


def test_cli_reconcile_fills_in_place(tmp_path, capsys):
    # the `reference-arcs --reconcile <journeys.toml>` CLI path: a 2-arc file of an older kit, simulated forks, then
    # reconcile in place (return 0, ENTRY_MEMBER gone, NO link rows -- links auto-wire). In-process via cli.main.
    (tmp_path / "journeys.toml").write_text(_older(("ca", "A", 100, ""), ("cb", "B", 200, "")), encoding="utf-8")
    _write_forked_campaign(tmp_path, "ca", entry="A1",
                           members=[("A1", 100, 6000), ("A2", 101, 6001)], seams=[("A2", 200, "scripted")])
    _write_forked_campaign(tmp_path, "cb", entry="B1", members=[("B1", 200, 6100)], seams=[])
    jp = tmp_path / "journeys.toml"
    assert cli.main(["reference-arcs", "--reconcile", str(jp)]) == 0
    txt = jp.read_text(encoding="utf-8")
    assert "ENTRY_MEMBER" not in txt and 'field = "A1"' in txt and txt.count("\n[[journey.link]]") == 0   # no rows
    assert cli.main(["reference-arcs", "--reconcile", str(jp)]) == 0   # idempotent (second run a no-op)


def _mini(folder, beat=None):
    (folder / "arcs.toml").write_text(
        'title = "Mini"\n[[arc]]\nkey = "ca"\nname = "A"\nseed = 100\n' + ("" if beat is None else f"beat = {beat}\n")
        + '[[arc]]\nkey = "cb"\nname = "B"\nseed = 200\n', encoding="utf-8")
    return ["reference-arcs", "--table", str(folder / "arcs.toml"), "--emit", str(folder)]


def test_cli_emit_writes_a_hub_that_needs_no_filling_in(tmp_path, capsys):
    """Emit, fork (each command's own card), check, New Game: from the file as it is written, with nothing to fill in."""
    assert cli.main(_mini(tmp_path, beat=2600)) == 0
    jp, room = tmp_path / "journeys.toml", tmp_path / "FF9_Disc_1" / "ff9_disc_1.field.toml"
    assert room.is_file() and "reconcile" not in capsys.readouterr().out
    _write_forked_campaign(tmp_path, "ca", entry="A1", members=[("A1", 100, 6000), ("A2", 101, 6001)],
                           seams=[("A2", 200, "scripted")])
    _write_forked_campaign(tmp_path, "cb", entry="B1", members=[("B1", 200, 6100)], seams=[])
    assert _campaign.write_card(_campaign.load_campaign(tmp_path / "ca" / "campaign.toml"), tmp_path / "ca",
                                name="Mini", scenario=2600)
    m = journey.load_journeys(jp)
    j, plans = m.journeys[0], journey.load_campaign_plans(m)
    assert (j.name, j.entry.campaign, j.entry.field) == ("Mini", "ca", "A1")
    assert journey.starting_state(j, plans, journey.manifest_flag_names(m))[0].scenario == 2600
    rj = journey.resolve_journey(j, plans, m)
    assert rj.entry_id == 6000 and {(l["src_field"], l["dst_field"]) for l in rj.links} == {("A2", "B1")}
    was = jp.read_text(encoding="utf-8")
    assert cli.main(["reference-arcs", "--reconcile", str(jp)]) == 0
    assert jp.read_text(encoding="utf-8") == was and "nothing to fill in" in capsys.readouterr().out


def test_the_fork_command_writes_the_card(tmp_path, monkeypatch, capsys):
    """The first command of the playbook, run as it stands in the file. What copies the rooms is replaced: it needs the game."""
    from ff9mapkit import extract
    plan = _campaign.CampaignPlan(name="ALXT_CAMPAIGN", mod_folder="FF9CustomMap-ca", id_base=6000,
                                  flag_base=_campaign.FIRST_SAFE_FLAG, flags_per_field=16, entry_name="A1", entry_entrance=0,
                                  members=[_campaign.Member(100, 6000, "A1", "native", 11, "", "A1/A1.field.toml", False)],
                                  seams=[], verbatim=True)
    for k in ("reused_ids", "appended_ids", "carried", "carried_missing", "returned"):      # what a second fork reports
        setattr(plan, k, [])

    def write_campaign(result, out, **kw):
        out.mkdir(parents=True, exist_ok=True)
        plan.journey = kw["prior_plan"].journey if kw["prior_plan"] else None
        (out / "campaign.toml").write_text(_campaign.render_campaign_toml(plan), encoding="utf-8", newline="\n")
        return plan
    monkeypatch.setattr(_campaign, "write_campaign", write_campaign)
    monkeypatch.setattr(cli, "_resolve_chain_seeds", lambda seed, game=None: [100])
    monkeypatch.setattr(cli, "_deploy_cfg", dict)
    monkeypatch.setattr(extract, "EventBundle", lambda game=None: type("B", (), {"eb_for_id": staticmethod(lambda i: None)}))
    monkeypatch.setattr(extract, "build_field_index", lambda *a, **k: {})
    assert cli.main(_mini(tmp_path, beat=2600)) == 0
    first = refarc.parse_fork_commands((tmp_path / "journeys.toml").read_text(encoding="utf-8"))[0]
    argv = fork_command_argv(first.command, out_abs=tmp_path / "ca")[3:]
    capsys.readouterr()
    assert cli.main(argv) == 0 and "wrote the [journey] card" in capsys.readouterr().out
    card = _campaign.load_campaign(tmp_path / "ca" / "campaign.toml").journey
    assert (card["name"], card["scenario"]) == ("Mini", 2600)
    argv[argv.index("--story-name") + 1] = "Another"           # forked again: the card is its author's now
    assert cli.main(argv) == 0 and "kept the [journey] card" in capsys.readouterr().out
    assert _campaign.load_campaign(tmp_path / "ca" / "campaign.toml").journey == card


@pytest.mark.parametrize("more, says", [([], "need --out"), (["--out", "x", "--scenario", "40000"], "from 0 to")])
def test_a_card_that_cannot_be_written_stops_the_fork_before_it_starts(capsys, more, says):
    assert cli.main(["import-chain", "100", "--story-name", "Mine", *more]) == 2
    assert says in capsys.readouterr().err


def test_cli_emit_anew_keeps_the_hubs_room(tmp_path, capsys):
    """--force is for the journeys.toml. The room is where the author places things, and it is only written once."""
    assert cli.main(_mini(tmp_path)) == 0
    jp, room = tmp_path / "journeys.toml", tmp_path / "FF9_Disc_1" / "ff9_disc_1.field.toml"
    room.write_text(room.read_text(encoding="utf-8") + "\n# mine\n", encoding="utf-8")
    jp.write_text("# mine\n", encoding="utf-8")
    capsys.readouterr()
    assert cli.main(_mini(tmp_path)) == 2 and "--force" in capsys.readouterr().err
    assert jp.read_text(encoding="utf-8") == "# mine\n"
    assert cli.main([*_mini(tmp_path), "--force"]) == 0 and "kept the hub's room" in capsys.readouterr().out
    assert "[[journey]]" in jp.read_text(encoding="utf-8") and "# mine" in room.read_text(encoding="utf-8")


@pytest.mark.parametrize("more, says", [(["--borrow-bg", "NOPE_MAP1"], "NOPE_MAP1"), (["--hub-id", "300"], "300")])
def test_cli_emit_refuses_a_hub_that_cannot_be_built(tmp_path, capsys, more, says):
    assert cli.main([*_mini(tmp_path), *more]) == 2
    assert says in capsys.readouterr().err and not (tmp_path / "journeys.toml").exists()


def test_a_card_that_is_there_is_never_written_over(tmp_path):
    """A campaign that is forked anew brings its card along, which its author may have changed since."""
    _write_forked_campaign(tmp_path, "ca", entry="A1", members=[("A1", 100, 6000)], seams=[])
    path = tmp_path / "ca" / "campaign.toml"
    assert _campaign.write_card(_campaign.load_campaign(path), path.parent, name="First")
    was, plan = path.read_text(encoding="utf-8"), _campaign.load_campaign(path)
    assert not _campaign.write_card(plan, path.parent, name="Second", scenario=5)
    assert path.read_text(encoding="utf-8") == was and plan.journey["name"] == "First"


def test_reconcile_is_resumable_under_incremental_forks(tmp_path):
    # Fork arc_a + arc_b but NOT arc_c -> reconcile fills the entry (only needs arc_a), writes NO links, and notes
    # "fork arc_c first" (the connectivity graph needs every fork). Then fork arc_c + re-run -> the WHOLE chain
    # auto-wires at deploy (resolve_journey shows it). No silently-missing handoff.
    _write_forked_campaign(tmp_path, "arc_a", entry="A1",
                           members=[("A1", 100, 6000), ("A2", 101, 6001)], seams=[("A2", 200, "scripted")])
    _write_forked_campaign(tmp_path, "arc_b", entry="B1",
                           members=[("B1", 200, 6100), ("B2", 201, 6101)], seams=[("B2", "WORLDMAP", "overworld")])
    out1, notes1 = refarc.reconcile_arc_journey(_three_arc_scaffold(), tmp_path)
    assert 'field = "A1"' in out1 and "ENTRY_MEMBER" not in out1            # entry fills early
    assert out1.count("\n[[journey.link]]") == 0                            # NO real link rows
    assert any(n.level == "verify" and "arc_c" in n.text for n in notes1)   # fork arc_c first to preview
    _write_forked_campaign(tmp_path, "arc_c", entry="C1",
                           members=[("C1", 300, 6200), ("C2", 301, 6201)], seams=[])
    out2, _ = refarc.reconcile_arc_journey(out1, tmp_path)                  # now every campaign forked
    p = tmp_path / "journeys.toml"
    p.write_text(out2, encoding="utf-8")
    m = journey.load_journeys(p)
    rj = journey.resolve_journey(m.journeys[0], journey.load_campaign_plans(m), m)
    edges = {(l["src_campaign"], l["dst_campaign"]) for l in rj.links}      # whole chain auto-wires
    assert ("arc_a", "arc_b") in edges and ("arc_b", "arc_c") in edges


def test_fork_playbook_uses_whole_zone_and_fixed_seeds():
    # reference-arc forks must capture the WHOLE zone (cutscene zones don't door-connect from the seed), and
    # the previously-ISOLATED entry seeds were corrected to connected entrances (so the chain arrives walkable).
    aset = refarc.load_reference_arcs()
    for _arc, cmd in refarc.fork_playbook(aset):
        assert "--whole-zone" in cmd, cmd
    by_key = {a.key: a.seed for a in aset.arcs}
    assert by_key["evil_forest"] == 250    # ef_ent (entrance), not 152/ef_fr6 (an isolated cutscene screen)
    assert by_key["cargo_ship"] == 507     # ca_dck_0 (walkable deck), not 500/ca_dck_1 (a cutscene variant)
    assert by_key["treno"] == 1908         # tr_gat (city gate), not 916/tr_whf (isolated)


# --------------------------------------------------------------------------- generated zone catalog (the picker)
def test_generate_zone_catalog_real_seeds():
    # derived from the game's real field->zone data -> accurate by construction (no hand-drafted seeds).
    cat = refarc.generate_zone_catalog()
    primary = {}                                # the FIRST (lowest-id) cluster per zone = the disc-1 visit
    for a in cat.arcs:
        primary.setdefault(a.zone, a)
    assert primary["tshp"].seed == 50           # Prima Vista opening (lowest id = cargo room = the New-Game entry)
    assert primary["evft"].seed == 250          # Evil Forest ENTRANCE via the _ENT heuristic, NOT the 152 cutscene
    assert primary["iccv"].seed == 300          # Ice Cavern entrance
    assert primary["alxt"].seed == 100          # Alexandria town (its own region, separate from Prima Vista)
    assert "invalidfieldmapid" not in primary   # field 70 (the FMV opening script, no real BG) is filtered out
    assert len(cat.arcs) > 30 and all(a.zone and a.seed > 0 for a in cat.arcs)


def test_generate_zone_catalog_splits_visits():
    # FF9 stores a place's revisits as separate id clusters -> one [[arc]] per visit, each scoped to its ids.
    cat = refarc.generate_zone_catalog()
    alxt = [a for a in cat.arcs if a.zone == "alxt"]
    assert len(alxt) >= 4                                       # opening + the returns + the ending
    opening = alxt[0]
    assert opening.key == "alexandria" and opening.seed == 100  # the primary keeps the clean key/name + lowest id
    assert opening.members == list(range(100, 118))             # the disc-1 cluster ONLY (18 fields, not all 48)
    assert all(100 <= m <= 117 for a0 in [opening] for m in a0.members)
    later = alxt[1]                                             # a later visit -> suffixed key/name, higher ids
    assert later.key.startswith("alexandria_") and min(later.members) >= 1850
    # one zone, every cluster member is disjoint from the others (no field forked twice within a zone)
    seen = set()
    for a in alxt:
        assert not (set(a.members) & seen), f"{a.key} overlaps a sibling visit"
        seen.update(a.members)
    # and --no-split-visits restores one whole-zone arc (members=None -> --whole-zone dynamic re-gather) per zone
    whole = refarc.generate_zone_catalog(split_visits=False)
    walxt = [a for a in whole.arcs if a.zone == "alxt"]
    assert len(walxt) == 1 and walxt[0].members is None
    assert "--whole-zone" in refarc.fork_command(walxt[0], id_base=6000, tag="AL", flags_per_field=32)


def test_generate_zone_catalog_disambiguates_cross_zone_names():
    # distinct zones sharing one manifest area label (Dali = vgdl/udft/airp) get a [zone] suffix so the picker
    # rows are distinguishable; a name unique to one zone is left clean.
    cat = refarc.generate_zone_catalog()
    names = [a.name for a in cat.arcs]
    assert len(names) == len(set(names)), "every display name must be unique in the picker"
    dali = [a for a in cat.arcs if a.zone in ("vgdl", "udft", "airp") and a.seed in (359, 404, 450)]
    assert all(a.name.endswith(f"[{a.zone}]") for a in dali) and len(dali) == 3
    alex = next(a for a in cat.arcs if a.key == "alexandria")
    assert alex.name == "Alexandria"                            # unique to alxt -> no suffix


def test_region_catalog_round_trips_and_ships_current():
    cat = refarc.generate_zone_catalog()
    tomllib.loads(refarc.render_arc_table_toml(cat))                  # the rendered table is valid TOML
    # the PICKER reads the shipped data/region_catalog.toml; it must be the accurate all-zones catalog...
    picker = refarc.load_region_catalog()
    assert any(a.zone == "tshp" and a.seed == 50 for a in picker.arcs)
    # ...and current (not a stale committed file) -- same (zone, seed) set as a fresh generation.
    assert {(a.zone, a.seed) for a in picker.arcs} == {(a.zone, a.seed) for a in cat.arcs}


def test_regenerate_region_catalog_writes(tmp_path):
    p, n = refarc.regenerate_region_catalog(out=tmp_path / "rc.toml")
    assert p.is_file() and n > 30
    reloaded = refarc.load_reference_arcs(p)
    assert any(a.zone == "evft" and a.seed == 250 for a in reloaded.arcs)


# --------------------------------------------------------------------------- append_region_to_arc (grow a chain)
def _two_arc_scaffold():
    return _older(("arc_a", "Arc A", 100, "first"), ("arc_b", "Arc B", 200, "second"))


def _two_arc_hub():
    return refarc.arc_hub(refarc.ReferenceArcSet(title="Test Arc", arcs=[
        refarc.ReferenceArc(key="arc_a", name="Arc A", seed=100, note="first"),
        refarc.ReferenceArc(key="arc_b", name="Arc B", seed=200, note="second")])).journeys


def _arc_c():
    return refarc.ReferenceArc(key="arc_c", name="Arc C", seed=300, note="third")


def test_append_region_with_members_emits_ids():
    # a catalog region carries members -> its appended fork line scopes to that visit (--ids), not --whole-zone
    arc = refarc.ReferenceArc(key="arc_c", name="Arc C", seed=300, zone="iccv",
                              members=[*range(300, 312)], note="third")
    out, _ = refarc.append_region_to_arc(_two_arc_scaffold(), arc)
    cline = next(ln for ln in out.splitlines() if "--out arc_c" in ln)   # the NEW arc's fork line only
    assert "--ids 300-311" in cline and "--whole-zone" not in cline
    refarc.parse_fork_commands(out)                            # the playbook still round-trips


def test_append_region_grows_campaigns_playbook_and_link():
    out, notes = refarc.append_region_to_arc(_two_arc_scaffold(), _arc_c())
    data = tomllib.loads(out)                                  # still valid TOML
    j = next(x for x in data["journey"] if x.get("campaigns"))
    assert j["campaigns"] == ["arc_a", "arc_b", "arc_c"], j["campaigns"]
    # a fork command for arc_c in the header playbook, with a DISJOINT id band (max 6200 + 200 = 6400)
    assert "--out arc_c" in out and "--id-base 6400" in out and "--name-prefix ARC" in out
    assert "--mod-folder FF9CustomMap-" in out and "--verbatim" in out and "--whole-zone" in out
    # a commented [[journey.link]] template for the new boundary (arc_b -> arc_c), which reconcile later fills
    assert '# from = { campaign = "arc_b"' in out and '# to = { campaign = "arc_c"' in out
    # the cosmetic count comments stay honest, and the new region's note rides along in the playbook
    assert "the 3 arc folders" in out and "(3 arcs -> 2 links)" in out and "Arc C: third" in out
    assert any(n.level == "filled" and "arc_c" in n.text for n in notes)
    # parsed by the real journey loader (3 campaigns, structurally sound)
    refarc.parse_fork_commands(out)                            # the playbook round-trips


def test_append_region_to_a_file_with_nothing_to_fill_in():
    """It gets the campaign and its fork command, and no template for a row that the deploy writes by itself."""
    was = _two_arc_hub()
    out, notes = refarc.append_region_to_arc(was, _arc_c())
    new = [ln for ln in out.splitlines() if ln not in was.splitlines()]
    assert [ln.split()[0] for ln in new] == ["#", "#", "campaigns"] and "--out arc_c" in new[0] and "third" in new[1]
    assert tomllib.loads(out)["journey"][0]["campaigns"] == ["arc_a", "arc_b", "arc_c"]
    assert [p.key for p in refarc.parse_fork_commands(out)] == ["arc_a", "arc_b", "arc_c"]
    assert any(n.level == "filled" and "arc_c" in n.text for n in notes)


@pytest.mark.parametrize("text", [_two_arc_scaffold(), _two_arc_hub()], ids=["older", "now"])
def test_append_region_is_idempotent(text):
    once, _ = refarc.append_region_to_arc(text, _arc_c())
    twice, notes = refarc.append_region_to_arc(once, _arc_c())
    assert twice == once and any(n.level == "skip" and "already in this arc" in n.text for n in notes)


def test_append_region_disjoint_band_is_above_the_max():
    # grow twice: arc_c lands at 6400, arc_d at 6600 (each = the running max band + ARC_ID_SPAN, never reused).
    out1, _ = refarc.append_region_to_arc(_two_arc_scaffold(), _arc_c())
    out2, _ = refarc.append_region_to_arc(out1, refarc.ReferenceArc(key="arc_d", name="Arc D", seed=400))
    assert "--out arc_c --whole-zone --verbatim --id-base 6400" in out2
    assert "--out arc_d --whole-zone --verbatim --id-base 6600" in out2


def test_append_region_skips_a_bare_journey():
    bare = '[hub]\nname = "H"\nid = 4600\n\n[[journey]]\nid = "x"\nname = "X"\nentry = 4100\n'
    out, notes = refarc.append_region_to_arc(bare, _arc_c())
    assert out == bare and any(n.level == "skip" and "no multi-campaign" in n.text for n in notes)


def test_count_comments_are_grammatical_across_arc_counts():
    # an older 1-arc file (the intended fork-a-region-at-a-time START) reads in the SINGULAR; growing it re-pluralizes
    # the count comments (and a 2-arc chain has exactly "1 link", not "1 links").
    one = _older(("arc_a", "Arc A", 100, ""), title="Solo")
    grown, _ = refarc.append_region_to_arc(one, refarc.ReferenceArc(key="arc_b", name="Arc B", seed=200))
    assert "the 2 arc folders" in grown and "(2 arcs -> 1 link)" in grown, grown
    assert "(2 arcs -> 1 links)" not in grown, "1 link is singular after the bump"


def test_append_region_then_reconcile_wires_the_new_boundary(tmp_path):
    # the full loop: grow the chain with arc_c, fork all three, reconcile (entry only) -> the new arc_b->arc_c
    # boundary AUTO-WIRES at deploy from arc_b's Field(300) seam (resolve_journey shows it; no link rows).
    grown, _ = refarc.append_region_to_arc(_two_arc_scaffold(), _arc_c())
    _write_forked_campaign(tmp_path, "arc_a", entry="A1",
                           members=[("A1", 100, 6000), ("A2", 101, 6001)], seams=[("A2", 200, "scripted")])
    _write_forked_campaign(tmp_path, "arc_b", entry="B1",
                           members=[("B1", 200, 6200), ("B2", 201, 6201)], seams=[("B2", 300, "scripted")])
    _write_forked_campaign(tmp_path, "arc_c", entry="C1",
                           members=[("C1", 300, 6400), ("C2", 301, 6401)], seams=[])
    out, _ = refarc.reconcile_arc_journey(grown, tmp_path)
    p = tmp_path / "journeys.toml"
    p.write_text(out, encoding="utf-8")
    m = journey.load_journeys(p)
    assert m.journeys[0].links == []                                       # no link rows -- auto-wired at deploy
    rj = journey.resolve_journey(m.journeys[0], journey.load_campaign_plans(m), m)
    edges = {(l["src_campaign"], l["dst_campaign"]) for l in rj.links}
    assert ("arc_a", "arc_b") in edges and ("arc_b", "arc_c") in edges


def test_reconcile_clears_the_whole_template_of_an_older_file():
    """Its optional [[journey.link]] rows, the comment above them included: warps connect themselves at the deploy."""
    text = _three_arc_scaffold()
    block = text[text.index("# One link per arc boundary"):text.index("# The New-Game starting state")]
    left = [ln for ln in block.splitlines() if ln.strip() and not refarc._is_link_template(ln.strip())]
    assert left == []
