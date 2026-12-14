"""worksheets.py -- per-section AUTHORING MAPS for the journal's walkthrough strings.

The journal's strings are three kinds, all OUR prose (SCHEMA.md, LAW 6 budgets them at 26 units):
a section's ``objective``, a ``[[section.beat]] objective`` per story step worth a NOW-banner line,
and an entry's ``detail`` (its title is the item name, resolved at runtime). This script lays out,
for every walkthrough section, everything the game's own data can say about it, so the writer sees
WHAT happens and WHERE before choosing the words:

* **Story steps** -- every value the real field scripts set the ScenarioCounter to inside the
  section's window, the room that sets it, the condition it is set under (the flow analyser's
  proven guards: usually the previous step), and the dialogue just before and just after the write
  in the same script function. Beat enters are MEASURED values, so this list is also the complete
  menu a ``[[section.beat]]`` may choose from.
* **Rewards** -- the treasure_join atlas events placed in this section (catalog rows where they
  already exist; otherwise the earliest section whose rooms match), with item, gil, Treasure
  Hunter points, and every other section that reaches the same room (the missable guess).
* **Rooms** -- each room's dialogue-window count and its scripted battles.
* **Paste-ready TOML** -- commented beat slots and seeded entry rows, prose left blank.

To write the strings rather than read them, use ``journal_editor.py`` beside this file: the same
data as a browser page that saves into the catalog.

The worksheets QUOTE Square Enix's dialogue and battle names. They are written to a gitignored
folder and must never be committed or pasted into the catalog: they are a map to write from, the
words in the catalog are ours (PROVENANCE.md; PLAN.md section 5). Gate G5 checks the folder is
ignored before anything is written.

Usage (from anywhere; the script finds its own repo):
    py studies/completion-journal/research/worksheets.py              # all sections
    py studies/completion-journal/research/worksheets.py --section d1.evil-forest
    py studies/completion-journal/research/worksheets.py --prove-gates  # break each gate once

Needs ``treasure_join.json`` beside this file (gitignored; regenerate it by running
``py ../studies/completion-journal/research/treasure_join.py`` from ``ff9mapkit/``, about a minute)
and the game install (field scripts, text and battle data are read live; nothing is cached to the
repo). A full run takes about 30 seconds.

Placement of a reward, in order: its catalog section if a row exists; else every section whose
story advances in one of its rooms, or in a same-place room within NEAR_IDS field ids; the
earliest is primary. A catalog ``[[deferred]]`` bit skips the authored section that deferred it.
Side content claims a reward by place name only when no main section reaches it. Anything left
is listed in INDEX.md as unplaced -- never dropped (gate G2).
"""
from __future__ import annotations

import argparse
import collections
import datetime
import json
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_STUDY = _HERE.parent
_REPO = _STUDY.parent.parent
_PKG_ROOT = _REPO / "ff9mapkit"
for _p in (str(_PKG_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ff9mapkit  # noqa: E402
# Study scripts that pin a path can silently measure ANOTHER checkout's package; refuse to.
if not Path(ff9mapkit.__file__).resolve().is_relative_to(_PKG_ROOT.resolve()):
    raise SystemExit(f"worksheets.py: imported ff9mapkit from {ff9mapkit.__file__}, "
                     f"not this checkout's {_PKG_ROOT}")

from ff9mapkit import dialogue as DLG                      # noqa: E402
from ff9mapkit import items as ITEMS                        # noqa: E402
from ff9mapkit import journalcatalog as JC                  # noqa: E402
from ff9mapkit import keyitems as KEYITEMS                  # noqa: E402
from ff9mapkit._fieldtext import EVENT_ID_TO_MES            # noqa: E402
from ff9mapkit.eb import EbScript                           # noqa: E402
from ff9mapkit.eb.cfg import FieldFlow                      # noqa: E402
from ff9mapkit.extract import EventBundle, ID_TO_EVT        # noqa: E402

import seed_section                                         # noqa: E402  (the entry-row emitter)

ATLAS = _HERE / "treasure_join.json"
MANIFEST = _REPO / "reference" / "field-manifest.tsv"
CATALOG = _PKG_ROOT / "ff9mapkit" / "data" / "journal_catalog.toml"
DEFAULT_OUT = _STUDY / "worksheets"

NEAR_IDS = 25          # a room with no story write joins a section through a same-place room this close
LINES_BEFORE = 3       # dialogue windows shown before a story write ...
LINES_AFTER = 2        # ... and after it, from the same script function
GATED_LINES = 6        # lines shown per step that play only while the counter equals it
LINE_CHARS = 220       # one quoted window, collapsed to one line, is cut here
MAX_GUARDS = 5

# Side sections own rewards only when no main section reaches the room (a main-path visit wins).
SIDE_PLACES = (
    ("Chocobo", "side.chocobo-hot-cold"),
    ("Quan", "side.quans-dwelling"),
    ("Daguerreo", "side.daguerreo"),
    ("Mognet Central", "side.mognet"),
)


# =============================================================== data =====
@dataclass
class Site:
    """One place a field script sets the ScenarioCounter to ``value``."""
    value: int
    field: int
    room: str
    entry: int
    func: int
    tag: int
    off: int
    guards: list = field(default_factory=list)      # readable conditions proven at the write
    from_sc: list = field(default_factory=list)     # the SC == values among them (the previous step)
    armed: bool = False                             # the conditions held when the handler was ARMED
    before: list = field(default_factory=list)      # quoted dialogue lines (local only)
    after: list = field(default_factory=list)


@dataclass
class Room:
    field: int
    name: str
    windows: int = 0               # real dialogue windows (the 0x80 text-box flag)
    scripted: list = field(default_factory=list)
    random: int = 0


@dataclass
class Placement:
    """Where one atlas event lands: its primary section and every other section that reaches it."""
    bit: int
    primary: str | None
    others: list
    how: str                        # catalog | story-room | same-place | side | unplaced
    deferred_from: str | None = None  # the earlier visit the catalog deferred this reward out of


# ============================================================ reading =====
def load_manifest() -> dict:
    room = {}
    for ln in MANIFEST.read_text(encoding="utf-8").splitlines():
        p = ln.split("\t")
        if len(p) >= 3 and p[1].strip().isdigit():
            room.setdefault(int(p[1]), p[2].strip())
    return room


def place_of(name: str) -> str:
    return name.split("/")[0].strip()


def _fmt_cond(c) -> str | None:
    if c.is_scenario:
        v = c.value if not isinstance(c.value, tuple) else "{" + ", ".join(map(str, c.value)) + "}"
        return f"SC {c.cmp} {v}"
    if c.is_glob_bit:
        if c.cmp == "!=" and c.value == 0:
            return f"flag {c.index} set"
        if c.cmp == "==" and c.value == 0:
            return f"flag {c.index} clear"
        return f"flag {c.index} {c.cmp} {c.value}"
    if c.source == 0:
        return f"global[{c.index}] {c.cmp} {c.value}"
    return None                     # map/instance-local state says nothing to a writer


_WS = re.compile(r"\s+")
# the renameable party-name tags, shown as the default names (the text holds only the tag)
_NAMES = {"ZDNE": "Zidane", "VIVI": "Vivi", "DGGR": "Dagger", "STNR": "Steiner", "FRYA": "Freya",
          "QUIN": "Quina", "EIKO": "Eiko", "AMRT": "Amarant",
          "PTY1": "(party 1)", "PTY2": "(party 2)", "PTY3": "(party 3)", "PTY4": "(party 4)"}
_NAME_TAG = re.compile(r"\[(" + "|".join(_NAMES) + r")\]")
_QUOTES = "\"“”'‘’"


def _quote(text: str | None) -> str:
    """One window as one readable line: tags stripped, pages joined, a speaker's name-line lifted
    (only when the next line opens a quotation -- a choice prompt keeps its options as ' / ')."""
    if text is None:
        return "(text not resolved)"
    t = _NAME_TAG.sub(lambda m: _NAMES[m.group(1)], text)
    t = DLG.strip_tags(t).replace("\n---\n", " / ")
    lines = [s.strip() for s in t.split("\n") if s.strip()]
    if len(lines) >= 2 and len(lines[0]) <= 20 and lines[1][:1] in _QUOTES \
            and not any(q in lines[0] for q in _QUOTES):
        out = f"{lines[0]}: " + " ".join(lines[1:])
    else:
        out = " / ".join(lines)
    out = _WS.sub(" ", out)
    return out if len(out) <= LINE_CHARS else out[:LINE_CHARS - 1] + "…"


class Text:
    """A field's text block, parsed once per block id (fields of one area share a block)."""

    def __init__(self):
        self._by_zone: dict = {}

    def for_field(self, fid: int, txids) -> dict:
        zone = EVENT_ID_TO_MES.get(fid)
        key = zone if zone is not None else ("field", fid)
        if key not in self._by_zone:
            self._by_zone[key] = DLG._load_field_text(list(txids), "us", zone_id=zone)
        return self._by_zone[key]


CALL_DEPTH = 2          # a conductor script's calls are followed this deep for their dialogue


def sc_range(conds) -> tuple | None:
    """``(lo, hi)`` inclusive when the conditions bound ScenarioCounter on BOTH sides, else None."""
    lo, hi = None, None
    for c in conds:
        if not c.is_scenario or not isinstance(c.value, int):
            continue
        v = c.value
        if c.cmp == "==":
            lo = v if lo is None else max(lo, v)
            hi = v if hi is None else min(hi, v)
        elif c.cmp in (">", ">="):
            b = v + 1 if c.cmp == ">" else v
            lo = b if lo is None else max(lo, b)
        elif c.cmp in ("<", "<="):
            b = v - 1 if c.cmp == "<" else v
            hi = b if hi is None else min(hi, b)
    if lo is None or hi is None or lo > hi:
        return None
    return lo, hi


def anchor_gated(gated: list, values: list) -> dict:
    """``{step value: [(field, room, lo, hi, line)]}`` -- each bounded line shown ONCE, under the
    first measured step its range covers (a range covering no step is dropped)."""
    out: dict = collections.defaultdict(list)
    for fid, name, lo, hi, q in gated:
        v = next((x for x in values if lo <= x <= hi), None)
        if v is not None:
            out[v].append((fid, name, lo, hi, q))
    return out


class ScriptWindows:
    """A field's dialogue windows as a script EXECUTES them: its own windows in code order, and each
    ``RunScript*`` call contributing the called script's windows at the call's position. A cutscene
    usually sets the story counter in a conductor script while the lines live in the actors' own
    scripts, so a write's same-function windows alone miss most of its scene. The uid resolution
    mirrors :meth:`FieldFlow.build` (explicit Init uids replace the slot default; ambiguous or
    remapped uids are not followed) -- a reading aid, best effort, never a claim about order
    between asynchronous scripts."""

    def __init__(self, eb):
        from ff9mapkit import eventscan as ES
        from ff9mapkit.eb.cfg import RUNSCRIPT_OPS
        self.eb, self._ES, self._RUN = eb, ES, RUNSCRIPT_OPS
        self.pents = ES.resolve_player_entries(eb)
        self.uid_to_slot, self.ambiguous, self.explicit = {}, set(), set()
        self.by_tag = {}
        for e in eb.entries:
            if e.empty:
                continue
            for f in e.funcs:
                self.by_tag.setdefault((e.index, f.tag), f)
                for ins in eb.instrs(f):
                    slot = ES.armed_slot(ins)
                    if slot is None:
                        continue
                    u = ins.imm(1)
                    eff = slot if not u else int(u)
                    if eff != slot:
                        self.explicit.add(slot)
                    if eff in self.uid_to_slot and self.uid_to_slot[eff] != slot:
                        self.ambiguous.add(eff)
                    self.uid_to_slot[eff] = slot
        self._cache: dict = {}

    def _targets(self, ins, ei) -> list:
        uid, tag = ins.imm(1), ins.imm(2)
        if uid is None or tag is None or uid in self.ambiguous:
            return []
        if uid in self.uid_to_slot:
            slots = [self.uid_to_slot[uid]]
        elif uid in self.explicit:
            return []
        else:
            _kind, slots = self._ES.resolve_uid(uid, ei, player_entries=self.pents,
                                                 entry_count=len(self.eb.entries))
        return [(t, self.by_tag[(t, tag)]) for t in slots if (t, tag) in self.by_tag]

    def own(self, func) -> list:
        """``[(offset, txid)]`` -- the function's own real dialogue windows (0x80 text-box flag)."""
        out = []
        for ins in self.eb.instrs(func):
            opnd = DLG.WINDOW_OPS.get(ins.op)
            if opnd is None:
                continue
            flags = ins.imm(1)
            if flags is not None and not (flags & 0x80):
                continue                                    # a system/notification window
            out.append((ins.off, ins.imm(opnd)))
        return out

    def executed(self, ei, func, depth=CALL_DEPTH, stack=frozenset()) -> list:
        """``[(offset in THIS function, txid)]`` -- own windows plus called scripts' windows."""
        key = (ei, func.tag, depth)
        if key in self._cache:
            return self._cache[key]
        out = []
        for ins in self.eb.instrs(func):
            opnd = DLG.WINDOW_OPS.get(ins.op)
            if opnd is not None:
                flags = ins.imm(1)
                if flags is None or flags & 0x80:
                    out.append((ins.off, ins.imm(opnd)))
            elif ins.op in self._RUN and depth > 0:
                for t, f in self._targets(ins, ei):
                    if (t, f.tag) in stack:
                        continue
                    out += [(ins.off, tx) for _o, tx in
                            self.executed(t, f, depth - 1, stack | {(ei, func.tag)})]
        self._cache[key] = out
        return out


def scan_fields(room_names: dict):
    """``(sites, rooms, gated)`` over the real fields: every story write as a :class:`Site`, every
    room's dialogue count, and ``[(field, room, lo, hi, quoted line)]`` -- the lines that play only
    while the counter is inside ``[lo, hi]`` (see :func:`anchor_gated`)."""
    bundle = EventBundle()
    text = Text()
    gated: list = []
    sites: list[Site] = []
    rooms: dict[int, Room] = {}
    for fid in sorted(ID_TO_EVT):
        data = bundle.eb_for_id(fid)
        if not data:
            continue
        try:
            eb = EbScript.from_bytes(data)
            ff = FieldFlow.build(eb)
        except Exception:                                   # noqa: BLE001 -- a field the CFG cannot read
            continue
        name = room_names.get(fid, "?")
        sw = ScriptWindows(eb)
        n_windows = sum(len(sw.own(f)) for e in eb.entries if not e.empty for f in e.funcs)
        rooms[fid] = Room(fid, name, windows=n_windows)
        # lines that play only inside a BOUNDED counter range: a window whose proven guards (direct
        # or armed) pin ScenarioCounter both below and above (== v, or e.g. >= 2020 and < 2100).
        # Open ranges ("< 2100": everything earlier) say nothing about one step and are skipped.
        gated_tx: list = []                                 # (txid, lo, hi)
        for (ei, fi), _fl in ff.flows.items():
            for off, tx in sw.own(eb.entries[ei].funcs[fi]):
                g = ff.guards_at(ei, fi, off)
                if not g or tx is None:
                    continue
                rng = sc_range(list(g[0]) + list(g[1]))
                if rng and (tx, *rng) not in gated_tx:
                    gated_tx.append((tx, *rng))
        field_sites = []
        for (ei, fi), fl in ff.flows.items():
            for st, _blk in fl.iter_sets(eb.data):
                if not (st.kind == "assign" and st.source == 0 and st.vtype in (6, 7)
                        and st.index == 0 and st.value is not None and st.pure):
                    continue
                g = ff.guards_at(ei, fi, st.off)
                direct, armed = g if g else ((), ())
                # FF9's counter write is a macro that first compares the counter with the very
                # value it writes (both arms are compiled, one dead): that compare is the write's
                # own mechanism, not its precondition -- drop it so the previous step shows.
                conds = [c for c in list(direct) + list(armed)
                         if not (c.is_scenario and c.value == st.value)]
                readable = list(dict.fromkeys(s for s in (_fmt_cond(c) for c in conds) if s))
                from_sc = sorted({c.value for c in conds
                                  if c.is_scenario and c.cmp == "==" and isinstance(c.value, int)})
                field_sites.append(Site(
                    value=int(st.value), field=fid, room=name, entry=ei, func=fi,
                    tag=eb.entries[ei].funcs[fi].tag, off=st.off,
                    guards=readable[:MAX_GUARDS] + (["…"] if len(readable) > MAX_GUARDS else []),
                    from_sc=from_sc, armed=bool(armed) and not direct))
        runs = {(s.entry, s.func): sw.executed(s.entry, eb.entries[s.entry].funcs[s.func])
                for s in field_sites}
        txids = [t for ws in runs.values() for _o, t in ws if t is not None]
        txids += [t for t, _lo, _hi in gated_tx]
        mes = text.for_field(fid, txids) if txids else {}
        for t, lo, hi in gated_tx:
            gated.append((fid, name, lo, hi, _quote(mes[t].text if t in mes else None)))
        if field_sites:
            for s in field_sites:
                ws = runs[(s.entry, s.func)]
                pre = [t for o, t in ws if o < s.off][-LINES_BEFORE:]
                post = [t for o, t in ws if o > s.off][:LINES_AFTER]
                s.before = [_quote(mes[t].text if t in mes else None) for t in pre]
                s.after = [_quote(mes[t].text if t in mes else None) for t in post]
            sites.extend(field_sites)
    return sites, rooms, gated


def add_battles(rooms: dict) -> str | None:
    """Scripted (story/boss) and random battles per room; None on success, else why not."""
    try:
        from ff9mapkit.battle import locate as LOC
        bm = LOC.build_map()
    except Exception as exc:                                # noqa: BLE001 -- battle data is optional
        return f"battle data unavailable ({exc})"
    for fid, r in rooms.items():
        rec = bm.census.get(fid) or {}
        r.random = len(rec.get("random", ()))
        for sid in rec.get("scripted", ()):
            try:
                label = LOC.scene_label(sid).split(" -- ")[0].strip()   # the enemies, not the place
                if label not in r.scripted:
                    r.scripted.append(label)
            except Exception:                               # noqa: BLE001
                r.scripted.append(f"scene {sid}")
    return None


def reward_label(r: dict) -> str:
    if r["kind"] == "gil":
        return f"{r['amount']} gil"
    iid, pool = int(r["id"]), r.get("pool")
    if pool == "key":
        name = KEYITEMS.name_of(iid - 256)
        return f"key item: {name}" if name else r.get("label", f"key item #{iid - 256}")
    if pool == "card":
        return f"card #{iid - 512}"
    name = ITEMS.name_of(iid)
    return name or r.get("label", f"item {iid}")


# ============================================================ placing =====
def main_sections(sections):
    return sorted((s for s in sections if not s.side), key=lambda s: s.sc_enter)


def section_of_value(value: int, mains) -> list:
    return [s.id for s in mains
            if s.sc_enter <= value < (s.sc_leave if s.sc_leave else 1 << 30)]


def _field_sections(f: int, sec_fields: dict, room_names: dict) -> tuple:
    """(sections, how) one ROOM belongs to: every section whose story advances in it; failing that,
    every section with a same-place story room within NEAR_IDS field ids (a side room of the visit)."""
    strong = [sid for sid, fs in sec_fields.items() if f in fs]
    if strong:
        return strong, "story-room"
    place = place_of(room_names.get(f, ""))
    weak = [sid for sid, fs in sec_fields.items()
            if any(place_of(room_names.get(sf, "")) == place and abs(sf - f) <= NEAR_IDS for sf in fs)]
    return weak, ("same-place" if weak else "")


def story_rooms(sites, mains) -> dict:
    """section id -> the fields whose scripts set a story value inside its window."""
    out: dict = collections.defaultdict(set)
    for s in sites:
        for sid in section_of_value(s.value, mains):
            out[sid].add(s.field)
    return out


def visit_rooms(rooms: dict, sites, mains, room_names) -> dict:
    """section id -> every room of the visit: its story rooms plus same-place rooms near them."""
    sec_fields = story_rooms(sites, mains)
    out: dict = collections.defaultdict(set)
    for f in rooms:
        for sid in _field_sections(f, sec_fields, room_names)[0]:
            out[sid].add(f)
    return out


def place_rewards(events, sections, entries, sites, room_names, deferred=()) -> dict:
    """bit -> :class:`Placement`. Catalog rows keep their authored section. Otherwise EACH of the
    reward's rooms names its visits (:func:`_field_sections`), the union is every section that
    reaches the reward, and the earliest is primary (first availability) -- a disc-1 room and its
    disc-3 twin both count, so the twin's story room can never hide the first visit. A bit the
    catalog DEFERS (``[[deferred]]``: it belongs to a later visit) moves to the next visit found."""
    mains = main_sections(sections)
    order = {s.id: i for i, s in enumerate(mains)}
    sec_fields = story_rooms(sites, mains)
    authored = {e.latch: e.section for e in entries if e.latch is not None}
    deferred_bits = {d.bit for d in deferred}
    authored_secs = set(authored.values())
    out = {}
    for ev in events:
        found, hows = set(), set()
        for f in set(ev["fields"]):
            secs, how = _field_sections(f, sec_fields, room_names)
            found.update(secs)
            if how:
                hows.add(how)
        cands = sorted(found, key=lambda sid: order.get(sid, 1 << 30))
        bit = ev["bit"]
        if bit in authored:
            prim = authored[bit]
            out[bit] = Placement(bit, prim, [c for c in cands if c != prim], "catalog")
        elif cands:
            how = "story-room" if "story-room" in hows else "same-place"
            # a deferral is written during an authored section's pass: skip only THAT section
            if bit in deferred_bits and len(cands) > 1 and cands[0] in authored_secs:
                out[bit] = Placement(bit, cands[1], cands[2:], how, deferred_from=cands[0])
            else:
                out[bit] = Placement(bit, cands[0], cands[1:], how)
        else:
            side = next((sid for key, sid in SIDE_PLACES
                         if any(n.startswith(key) for n in ev["names"])), None)
            out[bit] = Placement(bit, side, [], "side" if side else "unplaced")
    return out


# ============================================================== gates =====
# Each gate returns problem strings ([] = pass). --prove-gates feeds each a poisoned input and
# requires it to FAIL, so none of them is a check that cannot fail.
def gate_partition(values, sections) -> list:
    """G1: every measured story value lands in exactly one main section."""
    mains = main_sections(sections)
    probs = []
    for v in sorted(set(values)):
        hit = section_of_value(v, mains)
        if len(hit) != 1:
            probs.append(f"G1: SC {v} lands in {len(hit)} sections {hit}")
    return probs


def gate_rewards(events, placements, rendered_bits, unplaced_bits) -> list:
    """G2: every atlas event is shown exactly once -- one section's table, or the unplaced list."""
    seen = collections.Counter(rendered_bits) + collections.Counter(unplaced_bits)
    probs = [f"G2: atlas bit {ev['bit']} shown {seen[ev['bit']]} times"
             for ev in events if seen[ev["bit"]] != 1]
    probs += [f"G2: bit {b} shown but not in the atlas" for b in seen
              if b not in {ev['bit'] for ev in events}]
    return probs


def gate_authored(entries, placements) -> list:
    """G3: every authored catalog row is shown in its own catalog section."""
    return [f"G3: {e.id} is in {e.section} but the worksheets put it in "
            f"{placements[e.latch].primary if e.latch in placements else 'nowhere'}"
            for e in entries if e.latch is not None
            and (e.latch not in placements or placements[e.latch].primary != e.section)]


def gate_beats(sections, values) -> list:
    """G4: every authored beat enter is a measured story value inside its own section."""
    mains = main_sections(sections)
    vs = set(values)
    probs = []
    for s in sections:
        for enter, _obj in s.beats:
            if enter not in vs:
                probs.append(f"G4: {s.id} beat {enter} is not a value any script writes")
            elif s.id not in section_of_value(enter, mains):
                probs.append(f"G4: {s.id} beat {enter} lies outside the section's window")
    return probs


def gate_ignored(path: Path) -> list:
    """G5: the output folder is gitignored -- the worksheets quote game text and must never land."""
    probe = path / "INDEX.md"
    r = subprocess.run(["git", "-C", str(_REPO), "check-ignore", "-q", str(probe)],
                       capture_output=True)
    return [] if r.returncode == 0 else [f"G5: {probe} is NOT gitignored -- refusing to write game text there"]


def prove_gates(sections, entries, events, placements, values) -> list:
    """Break each gate once on purpose; return the gates that FAILED to fail."""
    import dataclasses
    bad = []
    if not gate_partition(values + [999], sections):
        bad.append("G1 accepted a value (999) no section covers")
    bits = [ev["bit"] for ev in events]
    if not gate_rewards(events, placements, bits[1:], []):
        bad.append("G2 accepted a dropped atlas event")
    if not gate_rewards(events, placements, bits + bits[:1], []):
        bad.append("G2 accepted an event shown twice")
    moved = dict(placements)
    if entries:
        e0 = next(e for e in entries if e.latch is not None)
        moved[e0.latch] = dataclasses.replace(placements[e0.latch], primary="d4.memoria")
        if not gate_authored(entries, moved):
            bad.append("G3 accepted an authored row shown in the wrong section")
    s0 = next(s for s in sections if not s.side)
    vs = set(values)
    fake = next(v for v in range(s0.sc_enter + 1, s0.sc_enter + 1000) if v not in vs)
    poisoned = [dataclasses.replace(s0, beats=s0.beats + ((fake, "x"),))
                if s is s0 else s for s in sections]
    if not gate_beats(poisoned, values):
        bad.append(f"G4 accepted an unmeasured beat enter ({fake})")
    if not gate_ignored(_STUDY / "research_not_ignored_probe"):
        bad.append("G5 accepted a folder that is not gitignored")
    return bad


# ============================================================ writing =====
def _md_cell(s: str) -> str:
    return str(s).replace("|", "\\|")


def render_section(sec, mains, sites_by_value, gated, rooms, visit, events_by_bit, placements,
                   entries_by_sec, deferred, stamp) -> tuple:
    """(markdown, rendered reward bits) for one section."""
    side = sec.side
    leave = "open" if not sec.sc_leave else str(sec.sc_leave)
    out = [f"# {sec.id} -- {sec.title}", "",
           f"disc {sec.disc or 'side'} · story counter {sec.sc_enter} to {leave} · generated {stamp}", "",
           "> LOCAL AUTHORING MAP. It quotes the game's dialogue and battle names so you can see what",
           "> happens here. It is gitignored: never commit it, never paste its dialogue into the catalog.",
           "> Write your own words. Every string (objective, beat objective, entry detail) has a 26-unit",
           "> budget; `py -m ff9mapkit journal lint` (run from `ff9mapkit/`) measures them.", ""]

    # ---- what the catalog already says
    authored = entries_by_sec.get(sec.id, [])
    out += ["## In the catalog now", ""]
    out.append(f"- objective: {json.dumps(sec.objective) if sec.objective else '(none -- the banner shows the title)'}")
    if sec.beats:
        out.append("- beats: " + "; ".join(f"{e} {json.dumps(o)}" for e, o in sec.beats))
    else:
        out.append("- beats: none")
    with_detail = sum(1 for e in authored if e.detail)
    out.append(f"- entries: {len(authored)} ({with_detail} with a detail line)")
    out.append("")

    # ---- story steps
    values = [] if side else sorted(v for v in sites_by_value
                                    if sec.id in section_of_value(v, mains))
    beat_enters = {e for e, _ in sec.beats}
    sec_fields = set(visit)
    if values:
        out += [f"## Story steps ({len(values)})", "",
                "Each step is a value the game's scripts set the story counter to, in counter order.",
                "A `[[section.beat]]` may only use one of these values. \"Set when\" is the condition",
                "the script checks before writing it (usually the previous step). \"Before\" is the",
                "scene that just played; \"after\" is what the same script says next (calls into other",
                "actors' scripts are followed). \"While\" lines play only while the counter is in the",
                "range shown (\"while here\" = exactly this step) -- often NPCs saying what to do next;",
                "each is listed once, under the first step its range covers.", ""]
        for v in values:
            vsites = sites_by_value[v]
            rooms_here = sorted({(s.field, s.room) for s in vsites})
            sec_fields.update(f for f, _ in rooms_here)
            mark = ("authored beat: " + json.dumps(dict(sec.beats)[v]) if v in beat_enters
                    else "section start (the section objective covers it)" if v == sec.sc_enter
                    else "no beat yet")
            out.append(f"### {v} · " + "; ".join(f"{n} ({f})" for f, n in rooms_here) + f" -- {mark}")
            # one bullet per script + scene; the same write reached under several conditions merges
            groups: dict = {}
            for s in sorted(vsites, key=lambda s: (s.field, s.entry, s.func, s.off)):
                g = groups.setdefault((s.field, s.entry, s.func, tuple(s.before), tuple(s.after)),
                                      {"site": s, "conds": []})
                cond = (", ".join(s.guards) if s.guards else "no condition proven") + \
                       (" (when the handler was set up)" if s.armed else "")
                if cond not in g["conds"]:
                    g["conds"].append(cond)
            for g in groups.values():
                s = g["site"]
                where = f"field {s.field}, entry {s.entry}, func tag {s.tag}"
                out.append(f"- {where} -- set when: " + " | or: ".join(g["conds"]))
                for q in s.before:
                    out.append(f"  - before: {q}")
                for q in s.after:
                    out.append(f"  - after: {q}")
                if not s.before and not s.after:
                    out.append(f"  - no dialogue in this script -- read the room: "
                               f"`py -m ff9mapkit dialogue-import {s.field} --clean --all`")
            here = sorted(gated.get(v, ()), key=lambda t: (t[3] - t[2], t[0]))   # narrowest first
            for fid, rname, lo, hi, q in here[:GATED_LINES]:
                sec_fields.add(fid)
                span = "while here" if lo == hi else f"while {lo}-{hi}"
                out.append(f"- {span}, {rname} ({fid}): {q}")
            if len(here) > GATED_LINES:
                more = collections.Counter(f"{r} ({f})" for f, r, *_ in here[GATED_LINES:])
                out.append("- +" + ", ".join(f"{n} more in {k}" for k, n in more.items()))
            out.append("")
    elif not side:
        out += ["## Story steps", "", "No script sets the story counter inside this window.", ""]

    # ---- rewards
    mine = [placements[b] for b in sorted(placements) if placements[b].primary == sec.id]
    auth_by_bit = {e.latch: e for e in authored if e.latch is not None}
    order = {e.latch: i for i, e in enumerate(authored)}
    mine.sort(key=lambda p: (order.get(p.bit, 1 << 20), events_by_bit[p.bit]["fields"][0], p.bit))
    rendered = [p.bit for p in mine]
    if mine:
        out += [f"## Rewards ({len(mine)})", "",
                "Chests and other once-only rewards the atlas found for this section. \"Other visits\"",
                "lists every other section whose rooms reach the same reward: empty means this section",
                "is the only visit found (a missable guess, never a verdict).", "",
                "| bit | reward | room(s) | TH | other visits | catalog detail |",
                "|---|---|---|---|---|---|"]
        for p in mine:
            ev = events_by_bit[p.bit]
            reward = "; ".join(reward_label(r) for r in ev["rewards"])
            rooms_s = "; ".join(f"{rooms[f].name if f in rooms else '?'} ({f})"
                                for f in sorted(set(ev["fields"])))
            sec_fields.update(ev["fields"])
            notes = []
            if ev.get("story_gate_suspect"):
                notes.append("may be a story gate")
            if p.bit in JC.CATCHUP_BITS:
                notes.append("catch-up bit: LAW 3 refuses it as a latch")
            if p.deferred_from:
                why = next((d.why for d in deferred if d.bit == p.bit), "")
                notes.append(f"deferred here from {p.deferred_from}: {why}")
            e = auth_by_bit.get(p.bit)
            det = json.dumps(e.detail) if e and e.detail else ("(blank)" if e else "not in catalog")
            if notes:
                det += " · " + ", ".join(notes)
            out.append(f"| {p.bit} | {_md_cell(reward)} | {_md_cell(rooms_s)} | {ev.get('th', 0) or ''} | "
                       f"{', '.join(p.others) or '--'} | {_md_cell(det)} |")
        out.append("")
    defer_here = [d for d in deferred if d.bit in placements
                  and placements[d.bit].deferred_from == sec.id]
    if defer_here:
        out += ["Deferred out of this section by the catalog (shown in their later visit):", ""]
        out += [f"- bit {d.bit} -> {placements[d.bit].primary}: {d.why}" for d in defer_here]
        out.append("")

    # ---- rooms
    if sec_fields:
        out += ["## Rooms", "",
                "| field | room | dialogue windows | scripted battles | random battles |",
                "|---|---|---|---|---|"]
        for f in sorted(sec_fields):
            r = rooms.get(f)
            if r is None:
                continue
            out.append(f"| {f} | {_md_cell(r.name)} | {r.windows} | "
                       f"{_md_cell('; '.join(r.scripted)) or '--'} | {r.random or '--'} |")
        out += ["", "Read any room in full: `py -m ff9mapkit dialogue-import <field> --clean --all` "
                "(run from `ff9mapkit/`).", ""]

    # ---- paste-ready TOML
    toml = []
    if not side:
        toml.append(f"# objective for [[section]] id = \"{sec.id}\"")
        toml.append(f"objective = {json.dumps(sec.objective)}" if sec.objective else 'objective = ""')
        toml.append("")
        for v in values:
            if v == sec.sc_enter:
                continue
            rooms_here = "; ".join(sorted({s.room for s in sites_by_value[v]}))
            if v in beat_enters:
                toml += ["[[section.beat]]", f"enter = {v}",
                         f"objective = {json.dumps(dict(sec.beats)[v])}   # {rooms_here}", ""]
            else:
                toml += ["# [[section.beat]]", f"# enter = {v}",
                         f'# objective = ""   # {rooms_here}', ""]
    new_rows = [p for p in mine if p.bit not in auth_by_bit]
    for p in new_rows:
        ev = events_by_bit[p.bit]
        row = seed_section.emit(ev, sec.id).rstrip("\n")
        if not p.others:
            row += f"\n# missable guess: no other visit found -- if it holds, add\n" \
                   f"# missable = {{ close_sc = {sec.sc_leave}, confidence = \"derived\" }}"
        toml += [row, ""]
    if toml:
        out += ["## Paste-ready TOML", "",
                "Where each block goes in `ff9mapkit/ff9mapkit/data/journal_catalog.toml`: the",
                "`objective` line and the beats go directly under this section's `[[section]]` block",
                "(uncomment only the steps worth a NOW-banner line); the `[[entry]]` rows go with the",
                "other entries at the end of the file. Entry rows are seeded by `seed_section.py` with",
                "the prose left blank. Run `py -m ff9mapkit journal lint` from `ff9mapkit/` after pasting.", "",
                "```toml", *toml, "```", ""]
    return "\n".join(out), rendered


def render_index(sections, mains, sites_by_value, placements, entries_by_sec, events_by_bit,
                 unplaced, gate_report, calibration, battles_note, stamp) -> str:
    out = ["# Journal authoring worksheets -- index", "",
           f"Generated {stamp} by `studies/completion-journal/research/worksheets.py` from the game",
           "install. LOCAL ONLY: these files quote game text and are gitignored. Write the catalog in",
           "your own words; `py -m ff9mapkit journal lint` (from `ff9mapkit/`) checks it.", "",
           "| section | title | counter window | steps | beats | rewards | entries (with detail) | objective |",
           "|---|---|---|---|---|---|---|---|"]
    for s in sections:
        steps = 0 if s.side else sum(1 for v in sites_by_value if s.id in section_of_value(v, mains))
        rew = sum(1 for p in placements.values() if p.primary == s.id)
        ents = entries_by_sec.get(s.id, [])
        win = f"{s.sc_enter}-{s.sc_leave or 'open'}"
        out.append(f"| [{s.id}]({s.id}.md) | {_md_cell(s.title)} | {win} | {steps or '--'} | "
                   f"{len(s.beats) or '--'} | {rew or '--'} | "
                   f"{len(ents)} ({sum(1 for e in ents if e.detail)}) | {'yes' if s.objective else '--'} |")
    out.append("")
    hows = collections.Counter(p.how for p in placements.values())
    out += ["## How rewards were placed", "",
            f"- kept in their catalog section: {hows['catalog']}",
            f"- a room where this section's story advances: {hows['story-room']}",
            f"- a same-place room within {NEAR_IDS} field ids of one: {hows['same-place']}",
            f"- side content by place name: {hows['side']}",
            f"- not placed (listed below): {hows['unplaced']}", "",
            f"Calibration against the authored section: {calibration}", ""]
    if unplaced:
        out += ["## Rewards not placed in any section", "",
                "| bit | reward | room(s) |", "|---|---|---|"]
        for b in unplaced:
            ev = events_by_bit[b]
            out.append(f"| {b} | {_md_cell('; '.join(reward_label(r) for r in ev['rewards']))} | "
                       f"{_md_cell('; '.join(sorted(set(ev['names']))))} {sorted(set(ev['fields']))} |")
        out.append("")
    out += ["## Gates", ""] + [f"- {g}" for g in gate_report] + [""]
    if battles_note:
        out += [f"Note: {battles_note}.", ""]
    return "\n".join(out)


# =============================================================== main =====
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--section", action="append", default=[],
                    help="write only this section's worksheet (repeatable); gates still run over all")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output folder (must be gitignored)")
    ap.add_argument("--prove-gates", action="store_true",
                    help="break each gate once on purpose and fail unless every gate catches it")
    a = ap.parse_args(argv)
    out_dir = Path(a.out).resolve()

    probs = gate_ignored(out_dir)
    if probs:
        print("\n".join(probs), file=sys.stderr)
        return 2
    if not ATLAS.exists():
        print(f"missing {ATLAS.name}: run `py ../studies/completion-journal/research/treasure_join.py` "
              f"from ff9mapkit/ first (it reads the install, ~1 minute)", file=sys.stderr)
        return 2

    sections, entries, deferred = JC.load_catalog(CATALOG)
    known = {s.id for s in sections}
    for sid in a.section:
        if sid not in known:
            print(f"no section {sid!r}; the catalog has: {', '.join(s.id for s in sections)}",
                  file=sys.stderr)
            return 2
    events = json.loads(ATLAS.read_text(encoding="utf-8"))["events"]
    events_by_bit = {ev["bit"]: ev for ev in events}
    room_names = load_manifest()

    print("reading field scripts and text from the install ...", file=sys.stderr)
    sites, rooms, gated = scan_fields(room_names)
    battles_note = add_battles(rooms)
    sites_by_value = collections.defaultdict(list)
    for s in sites:
        sites_by_value[s.value].append(s)
    values = sorted(sites_by_value)
    gated = anchor_gated(gated, values)
    mains = main_sections(sections)
    placements = place_rewards(events, sections, entries, sites, room_names, deferred)
    visits = visit_rooms(rooms, sites, mains, room_names)
    entries_by_sec = collections.defaultdict(list)
    for e in entries:
        entries_by_sec[e.section].append(e)

    # calibration: would the placement rule alone have put the authored rows where the human did?
    uncat = place_rewards(events, sections, (), sites, room_names, deferred)
    auth = [e for e in entries if e.latch is not None and e.latch in uncat]
    agree = sum(1 for e in auth if uncat[e.latch].primary == e.section)
    calibration = (f"without the catalog, the placement rule puts {agree} of {len(auth)} authored rows "
                   f"in the section the author chose")

    if a.prove_gates:
        bad = prove_gates(sections, entries, events, placements, values)
        for b in bad:
            print("NOT PROVEN:", b, file=sys.stderr)
        print(f"prove-gates: {5 - len(bad)}/5 gates caught their poisoned input", file=sys.stderr)
        return 1 if bad else 0

    stamp = datetime.date.today().isoformat()
    out_dir.mkdir(parents=True, exist_ok=True)
    rendered_bits = []
    for sec in sections:
        md, bits = render_section(sec, mains, sites_by_value, gated, rooms, visits.get(sec.id, ()),
                                  events_by_bit, placements, entries_by_sec, deferred, stamp)
        rendered_bits += bits
        if not a.section or sec.id in a.section:
            (out_dir / f"{sec.id}.md").write_text(md, encoding="utf-8")
    unplaced = sorted(b for b, p in placements.items() if p.primary is None)

    gates = [("G1 every story value in exactly one section", gate_partition(values, sections)),
             ("G2 every atlas reward shown exactly once", gate_rewards(events, placements, rendered_bits, unplaced)),
             ("G3 authored rows shown in their own section", gate_authored(entries, placements)),
             ("G4 authored beats are measured values", gate_beats(sections, values)),
             ("G5 output folder gitignored", gate_ignored(out_dir))]
    report = []
    for name, p in gates:
        report.append(f"{'PASS' if not p else 'FAIL'} {name}" + ("" if not p else ": " + "; ".join(p[:5])))
    (out_dir / "INDEX.md").write_text(
        render_index(sections, mains, sites_by_value, placements, entries_by_sec, events_by_bit,
                     unplaced, report, calibration, battles_note, stamp), encoding="utf-8")

    n_written = len(a.section) if a.section else len(sections)
    print(f"wrote {n_written} worksheet(s) + INDEX.md to {out_dir}", file=sys.stderr)
    print(f"story values {len(values)} over {len(sites)} write sites; rewards {len(events)} "
          f"({len(unplaced)} unplaced); {calibration}", file=sys.stderr)
    for line in report:
        print(line, file=sys.stderr)
    if battles_note:
        print("note:", battles_note, file=sys.stderr)
    return 0 if all(not p for _n, p in gates) else 1


if __name__ == "__main__":
    raise SystemExit(main())
