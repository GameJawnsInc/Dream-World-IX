"""The flag-band numbers a person reads are the numbers the kit uses.

The safe band was partitioned once (the automatic once-flag bands moved from 9100 to 14664) and gained
three kit regions at its top (the nameplate words, the QTE scratch, the co-op cells). ``flags.py`` moved.
The docs, the Flag form's help, a dozen error messages and one ``[siege]`` check kept the old numbers:

* "pick an index in [8712, 16320)" -- everything from 16048 up is a kit region, so an index picked from
  the printed band was refused by the very next check;
* "auto from 9100" -- nine doc sites, beside the symbol whose value is 14664;
* ``[siege] flag_base`` was checked against 9100..9599: a base inside the real bands passed.

So the numbers are held here, to ``flags.py``, wherever they are WRITTEN DOWN: every ``[8712, N)``, every
automatic-band number, in the docs, the skills and the package source. The checker is run on the old
sentences first -- a gate that cannot fail on the text it was written for is not a gate.
"""
from __future__ import annotations

import copy
import re
from pathlib import Path

import pytest

from ff9mapkit import campaign, flags
from ff9mapkit.content import siege

KIT = Path(__file__).resolve().parents[1]              # ff9mapkit/
REPO = KIT.parent

LANES = {"event": flags.AUTO_EVENT_BASE, "cutscene": flags.AUTO_CUTSCENE_BASE,
         "choice": flags.AUTO_CHOICE_BASE, "on_entry": flags.AUTO_ONENTRY_BASE, "ate": flags.AUTO_ATE_BASE}
SYMBOLS = {"EVENT": flags.AUTO_EVENT_BASE, "CUTSCENE": flags.AUTO_CUTSCENE_BASE,
           "CHOICE": flags.AUTO_CHOICE_BASE, "ONENTRY": flags.AUTO_ONENTRY_BASE, "ATE": flags.AUTO_ATE_BASE}
# the two half-open bands that start at the first safe flag: the whole custom band, and the campaign lane
TOPS = {flags.SAFE_CUSTOM_END, flags.KIT_STANDING_FLOOR}

_INTERVAL = re.compile(r"\[\s*%d\s*,\s*(\d+)\s*\)" % flags.FIRST_SAFE_FLAG)
_LANE = re.compile(r"(?i)(?<![A-Za-z_])(event|cutscene|choice|on_entry|ate)\b[^0-9\n]{0,24}?(\d{4,5})\+")
_AUTO_PLUS = re.compile(r"(?i)\bauto\s+[`*]*(\d{4,5})\+")
_AUTO_FROM = re.compile(r"(?is)\bauto\b.{0,160}?\bfrom\s+[`*]*(\d{4,5})\b")
_SYMBOL_ROW = re.compile(r"AUTO_(EVENT|CUTSCENE|CHOICE|ONENTRY|ATE)_BASE")
_PLUS = re.compile(r"(?<!\d)(\d{4,5})\+")


def stale_claims(text: str) -> list:
    """Every band number in ``text`` that is not ``flags.py``'s. A number below the first safe flag is
    history (the pre-partition 8000/8300 bands a doc may recount), not a claim about today."""
    out = []
    for m in _INTERVAL.finditer(text):
        if int(m.group(1)) not in TOPS:
            out.append(f"{m.group(0)} -- the band ends at {flags.SAFE_CUSTOM_END}")
    for m in _LANE.finditer(text):
        lane, n = m.group(1).lower(), int(m.group(2))
        if n >= flags.FIRST_SAFE_FLAG and n != LANES[lane]:
            out.append(f"{m.group(0)!r} -- the {lane} band starts at {LANES[lane]}")
    for rx in (_AUTO_PLUS, _AUTO_FROM):
        for m in rx.finditer(text):
            n = int(m.group(1))
            if n >= flags.FIRST_SAFE_FLAG and n not in LANES.values():
                out.append(f"{m.group(0)[-40:]!r} -- no automatic band starts at {n}")
    for line in text.splitlines():
        sym = _SYMBOL_ROW.search(line)
        if sym:
            for n in (int(x) for x in _PLUS.findall(line)):
                if n >= flags.FIRST_SAFE_FLAG and n != SYMBOLS[sym.group(1)]:
                    out.append(f"{n}+ beside AUTO_{sym.group(1)}_BASE, which is {SYMBOLS[sym.group(1)]}")
    return out


# =========================================================================== the gate can fail
OLD_SENTENCES = [
    "**Pick your explicit\nflag indices in the provably-safe band [8712, 16320)** -- real FF9 uses",
    "index = 8720            # must be in [8712, 16320), clear of real-FF9 usage",
    "per-lane bands inside the safe band (event **9100+** /\ncutscene **9200+** / choice **9300+**",
    "choice **9300+** / on_entry **9400+** / ate **9500+**). **Pick your explicit",
    "| `flag` | explicit (save-persistent) flag index for the `once` guard (default auto from `9100`, the",
    "# flag = 8712     # explicit once-flag index (REQUIRED in a campaign member; auto 9400+ otherwise)",
    "| `flag` | explicit GlobBool index for the once-guard (default auto `9200+`). |",
    "| Event once-flags | 9100+ (single-field; `flags.AUTO_EVENT_BASE`) | `content/event.py` |",
    "| [ate] availability flag | 9500+ (single-field; `flags.AUTO_ATE_BASE`) | `content/ate.py` |",
    "The kit's auto\nonce-guards (events/cutscenes/choices/on_entry/ate) live there too, in per-lane bands from **9100**",
    "EVENT 9100+ / CUTSCENE 9200+ / CHOICE 9300+ / ON_ENTRY 9400+ / ATE 9500+, width 100 each",
    "an authored flag in the wrong lane: event **14704+** / cutscene **14664+**",
]


@pytest.mark.parametrize("old", OLD_SENTENCES)
def test_the_gate_fails_on_the_sentences_it_was_written_for(old):
    assert stale_claims(old), old


def test_the_gate_passes_the_same_sentences_with_the_kits_numbers():
    fixed = [
        "flag indices in the provably-safe band [8712, 16048)** -- in practice from 8712 up",
        "the campaign lane is [8712, 14664)",
        "(event **14664+** /\ncutscene **14704+** / choice **14744+** / on_entry **14784+** / ate **14824+**",
        "| Event once-flags | 14664+ (single-field; `flags.AUTO_EVENT_BASE`) | `content/event.py` |",
        "(default auto from `14744`, GLOB)", "auto 14784+ otherwise", "default auto `14704+`",
        "in per-lane bands from **14664**",
        # history is not a claim about today
        "the old on_entry/ate band (8300+) sat inside the stock Mognet MAILBOX slot bytes",
        "| Choice mask scratch | byte 2040 (bits 16320+) | `content/region.py:57` |",
        "| Campaign flags | **8712+** (`FIRST_SAFE_FLAG`), 64/field |",
    ]
    assert [(s, stale_claims(s)) for s in fixed if stale_claims(s)] == []


# =========================================================================== ...and it is held
def _written_down():
    files = sorted((KIT / "docs").rglob("*.md")) + sorted((REPO / ".claude" / "skills").rglob("*.md"))
    files += sorted((KIT / "ff9mapkit").rglob("*.py"))
    files += [p for p in (REPO / "README.md", REPO / "SETUP.md", KIT / "README.md") if p.is_file()]
    return [p for p in files if "__pycache__" not in p.parts]


def test_there_is_something_to_hold():
    """A scan that finds no file is a green scan."""
    files = _written_down()
    assert len([p for p in files if p.suffix == ".md"]) > 40 and len([p for p in files if p.suffix == ".py"]) > 150
    hits = sum(len(_INTERVAL.findall(p.read_text(encoding="utf-8", errors="replace"))) for p in files)
    assert hits >= 8, f"only {hits} `[8712, N)` statements found -- the scan is not reading the docs"


def test_every_band_number_written_down_is_the_kits():
    bad = []
    for p in _written_down():
        for claim in stale_claims(p.read_text(encoding="utf-8", errors="replace")):
            bad.append(f"{p.relative_to(REPO).as_posix()}: {claim}")
    assert bad == [], "\n".join(bad)


def test_no_message_prints_the_choice_scratch_as_the_bands_top():
    """`[{FIRST_SAFE_FLAG}, {CHOICE_SCRATCH_FLOOR})` in an f-string, on one line or split over two."""
    rx = re.compile(r"FIRST_SAFE_FLAG\}, ?\"?\s*f?\"?\{[\w.]*CHOICE_SCRATCH_FLOOR\}\)")
    assert rx.search('f"[{_flags.FIRST_SAFE_FLAG}, "\n    f"{_flags.CHOICE_SCRATCH_FLOOR}) -- pick"'), "calibration"
    assert rx.search('f"[{FIRST_SAFE_FLAG}, {CHOICE_SCRATCH_FLOOR})."'), "calibration"
    bad = [p.relative_to(REPO).as_posix() for p in sorted((KIT / "ff9mapkit").rglob("*.py"))
           if rx.search(p.read_text(encoding="utf-8", errors="replace"))]
    assert bad == []


# =========================================================================== the name the numbers come from
def test_the_custom_band_ends_where_the_last_free_bit_does():
    end = flags.SAFE_CUSTOM_END
    assert flags.is_safe_custom(end - 1), "the bit below the end is free -- else the end is too high"
    assert not any(flags.is_safe_custom(b) for b in range(end, 2048 * 8)), "nothing at or above it is"
    assert all(flags.is_reserved(b) for b in range(end, flags.CHOICE_SCRATCH_FLOOR)), \
        "everything between it and the choice scratch is a region the kit keeps"
    assert flags.FIRST_SAFE_FLAG < flags.KIT_STANDING_FLOOR < end < flags.CHOICE_SCRATCH_FLOOR


def test_the_automatic_bands_are_where_the_docs_now_say():
    """Five lanes of AUTO_BAND_WIDTH, back to back, from the kit-standing floor."""
    bases = sorted(LANES.values())
    assert bases[0] == flags.KIT_STANDING_FLOOR
    assert [b - a for a, b in zip(bases, bases[1:])] == [flags.AUTO_BAND_WIDTH] * 4
    assert flags.AUTO_BAND_WIDTH == 40


def test_the_flag_table_names_the_real_band():
    with pytest.raises(ValueError, match=r"outside the safe custom band \[8712, 16048\)"):
        flags.collect_flag_defs({"flag": [{"name": "a", "index": 16330}]})
    with pytest.raises(ValueError) as ei:
        flags.collect_flag_defs({"flag": [{"name": "a", "index": 16100}]})
    assert "nameplate_explored_words" in str(ei.value) and "[8712, 16048)" in str(ei.value)
    assert flags.collect_flag_defs({"flag": [{"name": "a", "index": 16047}]}) == {"a": 16047}


def test_the_registry_lists_the_real_band():
    band = [r for r in flags.registry_rows() if r[0] == "band"]
    assert [r[2] for r in band] == ["bits 8712-16047"]


def test_a_shared_flag_is_refused_where_the_band_ends():
    assert campaign.validate_shared_flags([{"name": "x", "index": 16047}]) == [{"name": "x", "index": 16047}]
    with pytest.raises(campaign.CampaignError, match=r"\[8712, 16048\)"):
        campaign.validate_shared_flags([{"name": "x", "index": 16048}])


def test_a_journey_flag_is_refused_where_the_band_ends(tmp_path):
    from ff9mapkit import journey
    p = tmp_path / "journeys.toml"
    p.write_text('[[journey]]\nid = "x"\nentry = 4501\n', encoding="utf-8", newline="\n")
    m = journey.load_journeys(p)

    def band_errors(index):
        m.flags = [{"name": "met_quina", "index": index}]
        return [e for e in journey.lint_manifest(m, deep=False)[0] if "journey-global" in e]

    assert band_errors(flags.SAFE_CUSTOM_END - 1) == []
    got = band_errors(flags.SAFE_CUSTOM_END)
    assert len(got) == 1 and "outside the safe band [8712, 16048)" in got[0], got


def test_a_journey_flag_among_the_kits_own_numbers_is_said(tmp_path):
    # the hub's own room gets its automatic flags from there, and so does a room's behavior
    from ff9mapkit import journey
    p = tmp_path / "journeys.toml"

    def said(index):
        p.write_text(f'[[journey]]\nid = "x"\nentry = 4501\n\n[[flag]]\nname = "met_quina"\nindex = {index}\n',
                     encoding="utf-8", newline="\n")
        return [w for w in journey.lint_manifest(journey.load_journeys(p), deep=False)[1] if "journey-global" in w]

    assert said(flags.KIT_STANDING_FLOOR - 1) == []
    for index in (flags.KIT_STANDING_FLOOR, flags.SAFE_CUSTOM_END - 1):
        (got,) = said(index)
        assert f"'met_quina' index {index} is one of the numbers that the kit gives out itself (14664-16047)" in got
        assert "Give it another number, for example 13199." in got


def test_a_guard_clash_names_the_real_band():
    from ff9mapkit import logic_add
    alloc = logic_add._GuardAlloc(None, None, [], set())
    assert alloc.take({"guard": 9000}) == 9000
    with pytest.raises(logic_add.LogicAddError, match=r"pick a free index in \[8712, 16048\)"):
        alloc.take({"guard": 9000})


def test_a_new_campaign_file_states_the_lane_its_lint_enforces():
    """The comment over the shared [[flag]] table said [8712, 16320); lint_campaign refuses 14664 up."""
    m = campaign.Member(300, 30100, "A", "borrow", 11, "", "A/A.field.toml", False)
    plan = campaign.CampaignPlan(name="C", mod_folder="M", id_base=30100, flag_base=flags.FIRST_SAFE_FLAG,
                                 flags_per_field=64, entry_name="A", entry_entrance=0, members=[m],
                                 edges=[], seams=[])
    plan.flags = [{"name": "boss_dead", "index": 9000}]
    text = campaign.render_campaign_toml(plan)
    assert "indices must be in [8712, 14664)" in text


# =========================================================================== [siege] flag_base
_SIEGE = {
    "timer": 60, "waves": [55, 40, 20],
    "base": {"model": "GEO_NPC_F4_CSO", "pos": [0, 400], "hp": 24, "face": 64},
    "ally": [{"name": "soldier", "label": "Soldier", "model": "GEO_NPC_F0_CSO", "count": 1, "price": 300,
              "stance": "chase", "radius": 2000, "speed": 65}],
    "raider": [{"name": "mu", "model": "GEO_MON_F0_MUU", "count": 1, "wave": 1,
                "entrance": [[-800, -600]], "route": [[-400, 0], [0, 300]], "speeds": [50], "autoroute": False}],
}


def _siege(allies=2, **over):
    raw = copy.deepcopy(_SIEGE)
    raw["ally"] = [dict(raw["ally"][0], name=f"a{i}", label=f"A{i}") for i in range(allies)]
    return siege.from_raw({**raw, **over})


def test_siege_default_band_is_clean():
    assert _siege().flag_base == flags.SIEGE_REQUEST_BASE
    assert _siege(allies=8).flag_base == flags.SIEGE_REQUEST_BASE, "8 hire classes fill the band exactly"


def test_siege_refuses_the_real_automatic_bands():
    """It refused 9100..9599, where the bands were. A base at 14700 -- a cutscene's once-flag -- passed."""
    for base in (flags.AUTO_EVENT_BASE, flags.AUTO_CUTSCENE_BASE + 3, flags.AUTO_ATE_BASE + 39,
                 flags.AUTO_EVENT_BASE - 3):                      # ...and a band that only reaches into them
        with pytest.raises(siege.SiegeError, match="automatic once-flag bands"):
            _siege(flag_base=base)
    assert _siege(flag_base=flags.AUTO_EVENT_BASE - 4).flag_base == flags.AUTO_EVENT_BASE - 4, "just below is free"


def test_siege_accepts_a_free_base_in_the_old_bands():
    for base in (9100, 9300, 9599):
        assert _siege(flag_base=base).flag_base == base


def test_siege_refuses_a_band_that_runs_into_another_kit_region():
    with pytest.raises(siege.SiegeError, match="behavior_blackboard_flags"):
        _siege(flag_base=flags.BEHAVIOR_FLAG_BASE + 10)
    with pytest.raises(siege.SiegeError) as ei:                   # nine hire classes at the default base
        _siege(allies=9)
    assert "kit_world_flags" in str(ei.value) and "holds 8 hire classes" in str(ei.value)
    with pytest.raises(siege.SiegeError, match=r"safe band \[8712, 16048\)"):
        _siege(flag_base=flags.SAFE_CUSTOM_END)


# =========================================================================== the letter-lock count
def _blob(*bits):
    b = bytearray(2048)
    for bit in bits:
        b[bit >> 3] |= 1 << (bit & 7)
    return bytes(b)


def test_the_lock_count_stops_at_the_last_lock():
    """Byte 1063 follows the lock tables: 8508 is the kit's defeat marker, 8510/8511 the stock
    first-meeting latches. Meeting one moogle is not a letter."""
    assert flags.MOGNET_LOCK_TABLE_HI == 8503 and flags.MOGNET_LOCK_HI == 8511
    assert flags.bit_region(flags.MOGNET_LOCK_TABLE_HI).name == "mognet_read_locks"
    assert flags.bit_region(flags.MOGNET_LOCK_TABLE_HI + 1).name == "mognet_lock_margin"
    rep = flags.decode_gEventGlobal(_blob(8376, 8439, 8440, 8503, 8508, 8510, 8511))
    assert rep.mognet_locks == 4
    assert "bits 8376-8503" in flags.render_report(rep)
    assert flags.decode_gEventGlobal(_blob(8504, 8508, 8510, 8511)).mognet_locks == 0


def test_the_save_list_counts_the_same_bits():
    src = (KIT / "ff9mapkit" / "save.py").read_text(encoding="utf-8")
    assert "MOGNET_LOCK_TABLE_HI >> 3" in src and "MOGNET_LOCK_HI >> 3" not in src
