"""One save bit, one owner: a chest's opened-flag is checked like every other authored flag.

A chest is the one row that MUST carry its own saved flag (an automatic once-flag is counted off the row
order, so it moves when a row is added -- and in a saved game the wrong chest would read as looted). The
rule was right and the chest was then forgotten by everything that enforces it:

* ``build.validate`` tested the plain band, so a RAW chest flag inside a region the kit keeps for itself
  (compiled behavior state, the ferry word, the co-op cells) built clean -- the same number through a
  ``[[flag]]`` row was refused.
* ``build.lint_logic`` had the chest in neither of its sets: the documented pair (a chest sets the flag, an
  NPC appears on it) warned "nothing here sets it", and a chest sitting on an automatic once-flag raised no
  clash. A cutscene's automatic flag was filed as an authored one, so nothing landing on it clashed either.
* ``campaign.lint_campaign`` held the campaign's own table clear of the members' blocks and never looked
  at a member's file -- and read ``set_flag = [index, value]`` (the documented shape) as no setter at all.
* Two chests on one flag, in one field or two, said nothing.

The pick for a NEW flag (``flags.pick_free_flag`` / ``campaign.pick_member_flag``) is fenced here too: it
is what lets a chest's flag be automatic -- chosen once and written down, never recounted.
"""
from __future__ import annotations

import pytest

from ff9mapkit import build, campaign, eventscan, flags

BASE = '''[field]
id = 4003
name = "Z"
area = 11
text_block = 1073

[camera]
pitch = 45
fov = 42.2

[walkmesh]
quad = [[-100,-100],[100,-100],[100,100],[-100,100]]

'''
EVENT = '''[[event]]
zone = [[-50,-50],[50,-50],[50,50],[-50,50]]
message = "hi"
once = true

'''
CUTSCENE = '''[[cutscene]]
once = true
steps = [{ say = "hello" }]

'''
WALK_CHOICE = '''[[choice]]
zone = [[-90,-90],[-60,-90],[-60,-60],[-90,-60]]
trigger = "walk"
prompt = "Go?"
[[choice.options]]
text = "Yes"
[[choice.options]]
text = "No"

'''


NO_FLAG_CHEST = '''[[chest]]
pos = [0, 60]
item = ["Potion", 1]

'''
EXIT_SETS_8776 = '''[[gateway]]
to = 6001
entrance = 0
zone = [[0,0]]
set_flags = [{ flag = 8776, value = 1 }]

'''


def chest(flag, pos="[0, 60]"):
    return f'[[chest]]\npos = {pos}\nitem = ["Potion", 1]\nflag = {flag}\n\n'


def event_with(flag):
    return ('[[event]]\nzone = [[-50,-50],[50,-50],[50,50],[-50,50]]\nmessage = "x"\nonce = true\n'
            f'flag = {flag}\n\n')


def load(tmp_path, body, *, base=None, k=64, tag="z"):
    p = tmp_path / f"{tag}.field.toml"
    p.write_text(BASE + body, encoding="utf-8")
    proj = build.FieldProject.load(p)
    if base is not None:
        proj.flag_base, proj.flags_per_field = base, k
    return proj


def chest_problems(tmp_path, body, **kw):
    return [s for s in build.validate(load(tmp_path, body, **kw)) if "[[chest]]" in s]


def flag_warnings(tmp_path, body, **kw):
    return [s for s in build.lint_logic(load(tmp_path, body, **kw)) if "flag" in s.lower()]


# =========================================================================== the pick for a new flag
def test_the_lowest_free_index_when_there_is_no_block():
    assert flags.pick_free_flag() == flags.FIRST_SAFE_FLAG
    assert flags.pick_free_flag({8712, 8713, 8715}) == 8714
    assert flags.pick_free_flag({8712, True, "8713", None}) == 8713, "only real indices count as taken"


def test_a_block_is_searched_from_the_top_down():
    """The build hands a member's automatic once-flags out from the BOTTOM of its block, so a picked flag
    starts at the top: the two meet last."""
    assert flags.pick_free_flag(window=(8712, 8775)) == 8775
    assert flags.pick_free_flag({8775, 8774}, window=(8712, 8775)) == 8773
    assert flags.pick_free_flag({8712}, window=(8712, 8775)) == 8775, "a taken bottom bit does not move the pick"


def test_a_full_block_falls_back_above_the_floor_it_is_given():
    full = set(range(8712, 8776))
    assert flags.pick_free_flag(full, window=(8712, 8775), floor=8840) == 8840
    assert flags.pick_free_flag(full | {8840}, window=(8712, 8775), floor=8840) == 8841
    # no floor = the lowest free bit of the lane, which for a campaign is some OTHER member's block: that is
    # why a campaign always passes one
    assert flags.pick_free_flag(full, window=(8712, 8775)) == 8776


def test_nothing_free_is_none_never_a_guess():
    lane = set(range(flags.FIRST_SAFE_FLAG, flags.KIT_STANDING_FLOOR))
    assert flags.pick_free_flag(lane) is None
    assert flags.pick_free_flag(lane, window=(8712, 8775), floor=9000) is None


def test_the_pick_never_lands_in_a_region_the_kit_keeps():
    lo, hi = flags.BEHAVIOR_FLAG_BASE, flags.BEHAVIOR_FLAG_END          # a "block" that is all reserved
    got = flags.pick_free_flag(window=(lo, hi))
    assert got == flags.FIRST_SAFE_FLAG and not flags.is_reserved(got)


def test_every_row_that_writes_a_number_down_is_taken():
    raw = {"flag": [{"name": "a", "index": 8720}, {"name": "half-typed"}, "junk"],
           "chest": [{"flag": 8730}, {"flag": "a"}],                     # a raw index, and a NAME (skipped)
           "event": [{"set_flag": [9000, 1], "flag": 9001, "requires_flag": "9002"},
                     {"options": [{"set_flag": [9003, 1]}], "set_flags": [{"flag": 9004, "value": 1}]}],
           "cutscene": {"flag": 9005, "steps": [{"set_flag": [9006, 1]}]},
           "startup": {"flags": [{"flag": 3712, "value": 1}]},
           "coop": [{"set_flag": 9100}, {"set_flag": [9101, 1]}], "ate": {"flag": 9200}, "qte": [{"flag": 9300}],
           "logic_add": [{"guard": 9400, "flag": 9401}], "playable": [{"available_when": 9500}],
           "npc": [{"requires_flag": True}]}                             # a bool is not an index
    assert flags.authored_flag_indices(raw) == {8720, 8730, 9000, 9001, 9002, 9003, 9004, 9005, 9006, 3712,
                                                9100, 9101, 9200, 9300, 9400, 9401, 9500}


def test_a_broken_file_still_yields_what_it_can():
    assert flags.authored_flag_indices({"flag": "nope", "chest": [None, {"flag": 8730}], "event": 7}) == {8730}
    assert flags.authored_flag_indices(None) == set()


def test_the_allocators_net_is_unchanged_by_the_shared_walk():
    """collect_safe_flag_indices is WHAT THE BUILD SKIPS: it must stay safe-band, resolved ints only."""
    raw = {"flag": [{"name": "a", "index": 8720}], "chest": [{"flag": 8730}, {"flag": "a"}],
           "event": [{"set_flag": [9000, 1], "requires_flag": 3712, "options": [{"set_flag": [9003, 0]}]}],
           "startup": {"flags": [{"flag": 9010, "value": 1}, {"flag": 100}]},
           "playable": {"available_when": 9500}, "coop": [{"set_flag": 9100}]}
    assert flags.collect_safe_flag_indices(raw) == {8720, 8730, 9000, 9003, 9010, 9500}


# =========================================================================== the automatic slots, as data
def _built(proj) -> bytes:
    (_mes, txids, ev, cs, ch, oe, ate, chests, gw, coop, sp, bh, ni) = build.collect_text(proj)
    return build.build_script(proj, "us", txids, event_txids=ev, cutscene_txids=cs, choice_txids=ch,
                              on_entry_txids=oe, ate_txids=ate, chest_txids=chests, gateway_txids=gw,
                              coop_txids=coop, savepoint_txids=sp, behavior_txids=bh, numinput_txids=ni)


@pytest.mark.parametrize("base, lo, hi", [(None, flags.AUTO_EVENT_BASE, flags.AUTO_ATE_BASE + flags.AUTO_BAND_WIDTH),
                                          (8712, 8712, 8776)])
def test_the_automatic_slots_are_the_flags_the_built_script_writes(tmp_path, base, lo, hi):
    """THE ORACLE. auto_flag_slots is a second count of what build_script counts; it is worth having only
    while the two agree, so it is held to the bytes, in a loose field and in a campaign member."""
    body = EVENT + event_with(9900) + EVENT + CUTSCENE + WALK_CHOICE
    proj = load(tmp_path, body, base=base)
    slots = build.auto_flag_slots(proj.raw, build._FlagAlloc.for_project(proj), flags_per_field=64)
    written = {idx for idx, _op in eventscan.scan_flags_set(_built(proj)) if lo <= idx < hi}
    assert set(slots) == written, (sorted(slots), sorted(written))
    assert len(slots) == 4, "two unflagged events, the cutscene and the walk choice"
    if base is not None:
        # the explicit event still takes a place in the count: events sit at +1 and +3, not +1 and +2
        assert set(slots) == {8712, 8713, 8715, 8744}
        assert slots[8712] == "[[cutscene]] #0" and slots[8715] == "[[event]] #2"


def test_a_member_row_the_build_refuses_gets_no_slot():
    """A member's caps are the build's: a row past them is a BuildError there, so it has no flag to land on."""
    raw = {"event": [{"once": True} for _ in range(12)], "on_entry": [{"once": True}], "ate": {}}
    slots = build.auto_flag_slots(raw, build._FlagAlloc(8712), flags_per_field=8)
    assert sorted(slots) == list(range(8713, 8720)), "K=8 holds 7 automatic events; on_entry / ate need a flag"
    loose = build.auto_flag_slots(raw, build._FlagAlloc(None))
    assert flags.AUTO_ONENTRY_BASE in loose and flags.AUTO_ATE_BASE in loose


# =========================================================================== build.validate
@pytest.mark.parametrize("idx", [flags.BEHAVIOR_FLAG_BASE + 10, flags.SIEGE_REQUEST_BASE + 2,
                                 flags.KIT_WORLD_FLAG_BASE + 5, flags.BEHAVIOR_BYTE_BASE * 8 + 40,
                                 flags.NAMEPLATE_EXPLORED_FLOOR + 3, flags.QTE_SCRATCH_FLOOR + 3,
                                 flags.COOP_CELLS_FLOOR + 4, flags.BOAT_PARK_BYTE * 8 + 12])
def test_a_raw_chest_flag_inside_a_region_the_kit_keeps_is_refused(tmp_path, idx):
    got = chest_problems(tmp_path, chest(idx))
    assert got and flags.bit_region(idx).name in got[0], got


@pytest.mark.parametrize("idx", [8720, flags.KIT_STANDING_FLOOR - 1, flags.AUTO_EVENT_BASE + 3,
                                 flags.BOAT_PARK_END * 8 + 8])
def test_a_free_chest_flag_still_builds(tmp_path, idx):
    assert chest_problems(tmp_path, chest(idx)) == []


def test_a_chest_with_no_flag_is_told_a_free_one(tmp_path):
    """The message used to suggest 8712 for every chest: every field's first flag, and in a campaign the first
    member's automatic cutscene flag."""
    body = '[[chest]]\npos = [0, 60]\nitem = ["Potion", 1]\n\n' + chest(8712, "[50, 60]") + event_with(8713)
    got = chest_problems(tmp_path, body)
    assert len(got) == 1 and "needs a flag" in got[0] and "flag = 8714" in got[0], got
    member = chest_problems(tmp_path, '[[chest]]\npos = [0, 60]\nitem = ["Potion", 1]\n\n' + chest(8775, "[50, 60]"),
                            base=8712)
    assert "flag = 8774" in member[0], "a campaign member is offered the top free bit of its own block"
    # a 4-bit block whose two free bits are taken and whose other two are AUTOMATIC flags is full: no number
    # is offered (the build cannot see the other members), and never one of the automatic ones
    full = chest_problems(tmp_path, NO_FLAG_CHEST + CUTSCENE + EVENT
                          + chest(8715, "[50, 60]") + chest(8714, "[90, 60]"), base=8712, k=4, tag="full")
    assert any("needs a flag" in s for s in full) and not any("e.g. flag =" in s for s in full), full


# =========================================================================== build.lint_logic
NPC_ON = '[[npc]]\nname = "Guard"\npos = [600, 40]\npreset = "vivi"\ndialogue = "Nice."\nrequires_flag = {}\n\n'


def test_a_chest_sets_its_flag_so_the_documented_pair_is_clean(tmp_path):
    named = (chest('"chest_potion"') + '[[flag]]\nname = "chest_potion"\nindex = 8720\n\n'
             + NPC_ON.format('"chest_potion"'))
    assert flag_warnings(tmp_path, named) == []
    # ...and the check it silences can still fire: with no chest, nothing sets the flag
    alone = flag_warnings(tmp_path, NPC_ON.format(8720), tag="alone")
    assert any("nothing here sets it" in s for s in alone), alone


def test_two_chests_on_one_flag_are_named(tmp_path):
    got = flag_warnings(tmp_path, chest(8720) + chest(8720, "[700, 60]"))      # apart: a crowded pair is its own lint
    assert len(got) == 1 and "[[chest]] #0 and [[chest]] #1 share opened-flag 8720" in got[0], got
    assert flag_warnings(tmp_path, chest(8720) + chest(8721, "[700, 60]"), tag="apart") == []


def test_a_chest_sharing_another_rows_once_flag_is_named(tmp_path):
    got = flag_warnings(tmp_path, chest(8720) + event_with(8720))
    assert len(got) == 1 and "also the once-flag of event" in got[0], got
    assert flag_warnings(tmp_path, chest(8720) + event_with(8721), tag="apart") == []


def test_a_member_chest_on_an_automatic_event_flag_clashes(tmp_path):
    """A campaign member's allocator does not step around authored flags, so the lint must see them."""
    got = flag_warnings(tmp_path, chest(8713) + EVENT, base=8712)
    assert any("[8713]" in s and "auto-allocated" in s for s in got), got
    assert any("flag block starts at 8712" in s for s in got), "a member is told its block, not the loose bands"
    assert flag_warnings(tmp_path, chest(8775) + EVENT, base=8712, tag="apart") == []


def test_an_automatic_cutscene_flag_is_an_automatic_flag(tmp_path):
    """It was filed under the authored set, so an authored flag on a member's FIRST bit raised nothing."""
    got = flag_warnings(tmp_path, CUTSCENE + chest(8712), base=8712)
    assert any("[8712]" in s and "auto-allocated" in s for s in got), got
    explicit = '[[cutscene]]\nonce = true\nflag = 8770\nsteps = [{ say = "hello" }]\n\n'
    assert flag_warnings(tmp_path, explicit + chest(8712), base=8712, tag="explicit") == []


def test_in_a_loose_field_the_allocator_steps_aside_and_nothing_clashes(tmp_path):
    body = chest(flags.AUTO_EVENT_BASE) + EVENT
    assert flag_warnings(tmp_path, body) == []
    proj = load(tmp_path, body, tag="alloc")
    assert set(build.auto_flag_slots(proj.raw, build._FlagAlloc.for_project(proj))) == {flags.AUTO_EVENT_BASE + 1}


# =========================================================================== campaign.lint_campaign
def plan_of(tmp_path, content, *, k=64, shared=()):
    members = [campaign.Member(300, 6000, "A", "borrow", 11, "", "A/A.field.toml", False),
               campaign.Member(301, 6001, "B", "borrow", 11, "", "B/B.field.toml", False)]
    plan = campaign.CampaignPlan(name="C", mod_folder="M", id_base=6000, flag_base=campaign.FIRST_SAFE_FLAG,
                                 flags_per_field=k, entry_name="A", entry_entrance=0, members=members,
                                 edges=[], seams=[])
    plan.flags = [dict(f) for f in shared]
    for m in members:
        d = tmp_path / m.name
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{m.name}.field.toml").write_text(
            f'[field]\nid = {m.new_id}\nname = "{m.name}"\narea = 11\n\n' + content.get(m.name, ""),
            encoding="utf-8")
    return plan


def lint(tmp_path, content, **kw):
    errors, warnings = campaign.lint_campaign(plan_of(tmp_path, content, **kw), tmp_path)
    keep = lambda rows: [r for r in rows if "flag" in r.lower()]            # noqa: E731
    return keep(errors), keep(warnings)


GATE = '[[gateway]]\nto = 6000\nentrance = 0\nzone = [[0,0]]\nrequires_flag = {}\n\n'
SETTER = '[[event]]\nzone = [[-50,-50],[50,-50],[50,50],[-50,50]]\nmessage = "x"\nset_flag = [{}, {}]\n\n'
# member A's block is 8712-8775, B's is 8776-8839 (64 wide from 8712)


def test_a_latch_on_another_members_automatic_flag_is_an_error(tmp_path):
    errors, _ = lint(tmp_path, {"A": chest(8776), "B": CUTSCENE})
    assert len(errors) == 1 and "member A: flag 8776" in errors[0] and "member B's automatic" in errors[0], errors
    assert "[[cutscene]] #0" in errors[0]


def test_a_latch_on_the_members_own_automatic_flag_is_an_error(tmp_path):
    errors, _ = lint(tmp_path, {"A": chest(8713) + EVENT})
    assert len(errors) == 1 and "its own automatic once-flag ([[event]] #0)" in errors[0], errors


def test_a_free_bit_of_the_members_own_block_is_the_convention(tmp_path):
    """The bundled example hand-allocates exactly this way; it must stay clean."""
    errors, warnings = lint(tmp_path, {"A": chest(8775) + EVENT + CUTSCENE, "B": chest(8839) + EVENT})
    assert errors == [] and warnings == []


def test_setting_an_automatic_flag_on_the_side_warns_and_reading_one_is_fine(tmp_path):
    errors, warnings = lint(tmp_path, {"A": SETTER.format(8776, 1), "B": CUTSCENE})
    assert errors == [] and len(warnings) == 1 and "set_flag writes 8776" in warnings[0], (errors, warnings)
    errors, warnings = lint(tmp_path / "exit", {"A": EXIT_SETS_8776, "B": CUTSCENE})
    assert errors == [] and any("set_flag writes 8776" in w for w in warnings), (errors, warnings)
    errors, warnings = lint(tmp_path / "read", {"A": GATE.format(8776), "B": CUTSCENE})
    assert errors == [] and not any("8776" in w and "automatic" in w for w in warnings), warnings


def test_a_chest_in_a_siblings_block_is_told_before_it_bites(tmp_path):
    errors, warnings = lint(tmp_path, {"A": chest(8800)})
    assert errors == []
    assert len(warnings) == 1 and "sits in member B's flag block (8776-8839)" in warnings[0], warnings
    assert "A's own block (8712-8775)" in warnings[0]
    _e, above = lint(tmp_path / "above", {"A": chest(9000)})
    assert above == [], "above every block is nobody's"


def test_two_names_on_one_bit_across_members_is_an_error(tmp_path):
    flag = '[[flag]]\nname = "{}"\nindex = 9000\n\n'
    errors, _ = lint(tmp_path, {"A": flag.format("lever_pulled"), "B": flag.format("door_open")})
    assert len(errors) == 1 and "flag index 9000 carries 2 different names" in errors[0], errors
    assert "'door_open' in member B" in errors[0] and "'lever_pulled' in member A" in errors[0]
    errors, _ = lint(tmp_path / "same", {"A": flag.format("lever_pulled"), "B": flag.format("Lever_Pulled")})
    assert errors == [], "one name declared in two fields is one flag (names match as the build matches them)"


def test_a_members_name_on_a_campaign_flags_bit_is_an_error(tmp_path):
    errors, _ = lint(tmp_path, {"A": '[[flag]]\nname = "mine"\nindex = 9000\n\n'},
                     shared=[{"name": "boss_dead", "index": 9000}])
    assert len(errors) == 1 and "'boss_dead' in the campaign" in errors[0] and "'mine' in member A" in errors[0]


def test_two_members_chests_on_one_flag_get_one_warning(tmp_path):
    errors, warnings = lint(tmp_path, {"A": chest(9000), "B": chest(9000)})
    assert errors == []
    assert len(warnings) == 1 and "A [[chest]] #0 and B [[chest]] #0 share opened-flag 9000" in warnings[0], warnings


def test_the_documented_set_flag_pair_is_a_setter(tmp_path):
    """`set_flag = [index, value]` is a list, and the producer check only knew ints: field A setting a flag
    field B's door needs warned "permanently locked"."""
    _e, warnings = lint(tmp_path, {"A": SETTER.format(9000, 1), "B": GATE.format(9000)})
    assert warnings == [], warnings
    # ...and it can still fire: a pair that CLEARS the flag sets nothing, and neither does no setter at all
    _e, cleared = lint(tmp_path / "clear", {"A": SETTER.format(9000, 0), "B": GATE.format(9000)})
    assert any("no member sets it" in w for w in cleared), cleared
    _e, nobody = lint(tmp_path / "nobody", {"B": GATE.format(9000)})
    assert any("no member sets it" in w for w in nobody), nobody


def test_a_declared_shared_flag_may_be_set_by_several_members(tmp_path):
    both = {"A": SETTER.format(9000, 1), "B": SETTER.format(9000, 1)}
    _e, undeclared = lint(tmp_path, both)
    assert any("written by multiple members" in w for w in undeclared), undeclared
    _e, declared = lint(tmp_path / "declared", both, shared=[{"name": "boss_dead", "index": 9000}])
    assert declared == [], declared


def test_the_bundled_example_campaign_is_clean():
    """Calibration: the new rules pass the conventions the kit ships."""
    from pathlib import Path
    ember = Path(__file__).resolve().parents[2] / "examples" / "stolen-ember"
    if not (ember / "campaign.toml").is_file():
        pytest.skip("stolen-ember example not present")
    errors, _warnings = campaign.lint_campaign(campaign.load_campaign(ember / "campaign.toml"), ember)
    assert [e for e in errors if "flag" in e.lower()] == []


# =========================================================================== campaign.pick_member_flag
def test_a_member_is_given_the_top_free_bit_of_its_own_block(tmp_path):
    plan = plan_of(tmp_path, {})
    assert campaign.pick_member_flag(plan, "A", {}) == 8775
    assert campaign.pick_member_flag(plan, "B", {}) == 8839, "two members never get the same first flag"
    assert campaign.pick_member_flag(plan, "A", {"chest": [{"flag": 8775}], "flag": [{"name": "x", "index": 8774}]}) == 8773


def test_the_member_pick_steps_around_automatic_flags_shared_flags_and_a_journey(tmp_path):
    plan = plan_of(tmp_path, {}, k=4, shared=[{"name": "s", "index": 8720}])    # A: 8712-8715, B: 8716-8719
    raw = {"cutscene": {"once": True, "steps": []}, "event": [{"once": True}]}  # automatic: 8712, 8713
    assert campaign.pick_member_flag(plan, "A", raw) == 8715
    raw["chest"] = [{"flag": 8715}, {"flag": 8714}]                              # the block is now full
    assert campaign.pick_member_flag(plan, "A", raw) == 8721, "above every block, past the shared flag at 8720"
    assert campaign.pick_member_flag(plan, "A", raw, also_taken={8721}) == 8722, "and past a journey's flags"
    assert campaign.pick_member_flag(plan, "nobody", raw) is None


# =========================================================================== a new row's once-flag, written down
# An event, a scene or a walk-on choice with no `flag` is numbered at every build from its place in the
# file. Delete or insert an earlier row and it takes another number -- and a saved game then remembers the
# wrong row as done. build.stored_once_flag picks the number the Workspace WRITES INTO a new row instead.
_AUTO_LO, _AUTO_HI = flags.AUTO_EVENT_BASE, flags.AUTO_ATE_BASE + flags.AUTO_BAND_WIDTH


def _once_flags(tmp_path, body, tag):
    """The once-flags the BUILT script writes (the kit's automatic bands; a stored number sits there too)."""
    return {idx for idx, _op in eventscan.scan_flags_set(_built(load(tmp_path, body, tag=tag)))
            if _AUTO_LO <= idx < _AUTO_HI}


def test_a_fields_first_stored_once_flag_is_the_number_the_build_would_give(tmp_path):
    raw = load(tmp_path, "").raw
    assert build.stored_once_flag(raw, "event") == flags.AUTO_EVENT_BASE
    assert build.stored_once_flag(raw, "cutscene") == flags.AUTO_CUTSCENE_BASE
    assert build.stored_once_flag(raw, "choice") == flags.AUTO_CHOICE_BASE
    assert _once_flags(tmp_path, EVENT, "a") == {build.stored_once_flag(raw, "event")}, "the same bit, written down"
    assert build.stored_once_flag(raw, "chest") is None, "a chest has no band of its own"
    assert build.stored_once_flag(None, "event") is None, "a broken file is no pick, never an error"


def test_a_stored_once_flag_stays_when_an_earlier_row_is_deleted(tmp_path):
    """WHAT IT IS FOR. Two events; the first is deleted. Left to the build, the survivor takes the deleted
    row's number, so a saved game that fired the first now reads the second as fired."""
    pick = build.stored_once_flag(load(tmp_path, EVENT, tag="a").raw, "event")
    assert _once_flags(tmp_path, EVENT + event_with(pick), "b") == {flags.AUTO_EVENT_BASE, pick}
    assert _once_flags(tmp_path, event_with(pick), "c") == {pick}, "the survivor kept its number"
    # calibration: the same two rows, both left to the build
    assert _once_flags(tmp_path, EVENT + EVENT, "d") == {flags.AUTO_EVENT_BASE, flags.AUTO_EVENT_BASE + 1}
    assert _once_flags(tmp_path, EVENT, "e") == {flags.AUTO_EVENT_BASE}, "the survivor took the first row's number"


def test_writing_the_number_down_moves_no_other_row(tmp_path):
    """THE ORACLE. Build the field, add a row carrying the picked number, build again: every other row
    writes the flag it wrote before. The pick sits ABOVE every automatic number of its band for this."""
    body = EVENT + event_with(9900) + EVENT + CUTSCENE + WALK_CHOICE     # automatic, explicit, automatic
    before = _once_flags(tmp_path, body, "a")
    pick = build.stored_once_flag(load(tmp_path, body, tag="a").raw, "event")
    assert pick == max(b for b in before if b < flags.AUTO_CUTSCENE_BASE) + 1
    assert _once_flags(tmp_path, body + event_with(pick), "b") == before | {pick}
    # calibration: a free number BELOW an automatic one. The allocator gives the i-th automatic row the
    # i-th index the file does not write down, so writing this one down pushes that row up.
    gap = flags.AUTO_EVENT_BASE + 1
    assert gap not in before and gap < pick
    assert _once_flags(tmp_path, body + event_with(gap), "c") != before | {gap}


def test_a_stored_walk_choice_flag_moves_no_other_row(tmp_path):
    second = WALK_CHOICE.replace("-90", "-290").replace("-60", "-260")
    before = _once_flags(tmp_path, WALK_CHOICE + EVENT, "a")
    pick = build.stored_once_flag(load(tmp_path, WALK_CHOICE + EVENT, tag="a").raw, "choice")
    assert pick == flags.AUTO_CHOICE_BASE + 1
    stored = second.replace('trigger = "walk"', f'trigger = "walk"\nflag = {pick}')
    assert _once_flags(tmp_path, WALK_CHOICE + stored + EVENT, "b") == before | {pick}


def test_skip_names_the_new_row_when_it_is_already_in_the_file(tmp_path):
    """A duplicated scene and a choice that has just become a walk trigger are in the list before they are
    numbered. Their own automatic number is not another row's."""
    second = WALK_CHOICE.replace("-90", "-290").replace("-60", "-260")
    raw = load(tmp_path, WALK_CHOICE + second).raw
    base = flags.AUTO_CHOICE_BASE
    assert build.stored_once_flag(raw, "choice") == base + 2, "two rows the build numbers: base and base+1"
    assert build.stored_once_flag(raw, "choice", skip=("choice", 1)) == base + 1
    assert build.stored_once_flag(raw, "choice", skip=("choice", 0)) == base + 1, "above the OTHER row's number"
    one = {"cutscene": {"once": True, "steps": []}}                      # a singleton table, not a list
    assert build.stored_once_flag(one, "cutscene") == flags.AUTO_CUTSCENE_BASE + 1
    assert build.stored_once_flag(one, "cutscene", skip=("cutscene", 0)) == flags.AUTO_CUTSCENE_BASE
    assert "flag" not in one["cutscene"], "the file is only read"


def test_the_stored_pick_steps_around_written_numbers_a_journey_and_a_full_band():
    base, width = flags.AUTO_EVENT_BASE, flags.AUTO_BAND_WIDTH
    assert build.stored_once_flag({"chest": [{"flag": base}], "flag": [{"name": "x", "index": base + 1}]},
                                  "event") == base + 2, "any row's written-down number, not only an event's"
    assert build.stored_once_flag({}, "event", also_taken={base, True}) == base + 1, "a journey's flag (not a bool)"
    full = {"event": [{"once": True, "flag": base + i} for i in range(width)]}
    assert build.stored_once_flag(full, "event") is None, "a full band is no pick; the caller falls back"
    auto = {"event": [{"once": True} for _ in range(width)]}
    assert build.stored_once_flag(auto, "event") is None, "...and so is one the build's own rows fill"
