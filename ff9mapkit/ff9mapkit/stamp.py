"""``.ff9build.json`` -- what a built mod folder says about itself, and what changed since last time.

Nothing in the kit recorded the link between a deployed mod and the source that produced it. ``ModDescription.xml``
is the only descriptive file a build writes and it carries no id at all, so a live folder could not answer
"what am I, and from what?" -- which is why "what did this change invalidate?" had no mechanism behind it.

The stamp is a per-member resolution table: ``{name, id, text_block, flag_lo, flag_hi, story, story_id}``. The two
flag numbers are the point. Where a member's row does not say its story flags (``flags = N``), its window is
``flag_base + i * flags_per_field``, computed from its POSITION in
the manifest, so it moves silently whenever the position or the width changes -- deleting a
member, reordering the ``[[field]]`` rows, a recompose resetting ``flags_per_field``, or appending one field to
an earlier campaign of a journey (which slides every later campaign's window). A number in a row can be changed by hand.
The bits are save-persistent, so
a moved window means a live save reads the wrong ones: doors already open, cutscenes replaying, a gated NPC
permanently mute. Every one of those was invisible because no artifact recorded where the window used to be.
``more_flags`` = where the further blocks of such a row start, each as wide as the first (:func:`blocks`).

``story`` is the same kind of number: the one of a room's story in ``journeys.toml``, under which a hub keeps the player's
place in it (:mod:`ff9mapkit.home`). Without a number in their row, rows that change places swap those places in every save.
``story_id`` is what the hub knows the place by: with another ``id`` it takes it for another hub's.

So the stamp is written to be DIFFED, not merely to exist: a build with the last one of its folder (:func:`diff`), a deploy
with what the game has of the same rooms (:func:`rooms_in`), and ``pack`` with the last zip (:func:`zipped`). The last two are
what saves were made with, whatever this computer has built since. A moved flag window or a moved
story is BLOCKING -- the build refuses rather than silently relocating a player's story state --
while an id change is reported only, because that one is already loud (``lint_campaign``'s manifest/artifact
reconciliation, and ``reid``'s own report). A moved text block is reported too: no save goes by it. The game looks up
the block of a room whenever it loads the room, in the list that it reads when it starts.

It ships with the dist through ``deploy``'s existing ``copytree``, so an installed folder self-identifies.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import zipfile
from dataclasses import dataclass, field as _dcfield
from itertools import zip_longest
from pathlib import Path
from typing import NamedTuple

from . import fsutil

STAMP_NAME = ".ff9build.json"
# The first line of StampDiff.refusal(): the Build tab reads it in a job's output, to offer the other way forward.
MOVES = "this build MOVES state that an existing save already depends on:"
# ...and what it says there of the game's copy: the app can write the numbers of that one into the files.
GAMES = "what the game has now"
STAMP_VERSION = 1

# The journey link receipt (:mod:`ff9mapkit.linkreceipt`) -- named HERE, and imported from here by that
# module, because both files are KIT METADATA about a folder rather than build output and the digest must
# skip both. Defining it there and importing it here would be a cycle; leaving it out of the exclusion set
# made a correct journey deploy report the receipt as an "extra" file, so verify-build could never go clean
# after one. Two features that describe the same folder have to agree on what is IN the folder.
RECEIPT_NAME = ".ff9links.json"
# the world deploy ledger (world/mesh.LEDGER_NAME -- a drift test pins the two literals):
# per the receipt lesson above, a meta file missing from this set makes a correct deploy
# report itself as carrying an "extra" file.
WORLD_LEDGER_NAME = ".ff9world.jsonl"
# which journey was merged into the folder (deploy._journey_signature)
JOURNEY_NAME = ".ff9journey"
_META_NAMES = frozenset({STAMP_NAME, RECEIPT_NAME, WORLD_LEDGER_NAME, JOURNEY_NAME})


def stamp_path(out_root) -> Path:
    return Path(out_root) / STAMP_NAME


def compute(projects, *, mod_name: str, source=None, context: str = "standalone") -> dict:
    """The stamp for a set of built projects. Pure -- derivable BEFORE anything is written, which is what
    lets the diff refuse a bad build instead of reporting one that already happened. Rooms that are not built yet will do
    (:func:`ff9mapkit.campaign.numbers`): nobody knows their dialogue blocks then."""
    from . import __version__
    members = []
    for p in projects:
        base = getattr(p, "flag_base", None)
        width = getattr(p, "flags_per_field", None)
        lo = int(base) if base is not None else None
        hi = (lo + int(width) - 1) if (lo is not None and width) else None
        place = getattr(p, "home", None)                   # home.Place, or None; with no hub there is no record
        story = place.story if place is not None and place.hub is not None else None
        was = list(getattr(p, "was", ()))                  # what the room was called before (campaign.Member.was)
        more, block = [int(n) for n in getattr(p, "more_flags", ())], getattr(p, "text_block", None)
        members.append({"name": str(p.name), "id": int(p.id), "text_block": None if block is None else int(block),
                        "flag_lo": lo, "flag_hi": hi, **({"more_flags": more} if more else {}),
                        **({"story": story.number, "story_id": story.id} if story is not None else {}),
                        **({"was": was} if was else {})})
    return {
        "stamp_version": STAMP_VERSION,
        "kit_version": __version__,
        "built_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mod_name": str(mod_name),
        # A campaign built INSIDE a journey gets its flag window assigned by the journey
        # (campaign.build_campaign's flag_base override), and both journey and standalone
        # builds land in the SAME <campaign>/dist. Those two are legitimately different numbers for the same
        # source, so the diff must not treat one following the other as a corrupting move -- it records the
        # context and reports that case instead of blocking it. (It IS a real divergence: the same
        # campaign.toml built two ways yields saves that are not interchangeable. Reporting keeps it visible
        # without training the author to pass --reflow-flags on every build, which would kill the gate.)
        "context": str(context),
        "source": str(source) if source else None,
        "members": sorted(members, key=lambda m: m["id"]),
    }


# A 64-bit prefix of the sha256, not the whole digest. This detects DRIFT -- a file that changed since the
# build wrote it -- not an adversary, so collision resistance is not the property being bought; 1900 files at
# 64 hex chars is 120KB of JSON shipped into every mod folder for no gain.
_DIGEST_CHARS = 16


def _rel(root: Path, p: Path) -> str:
    """POSIX-style relative path -- the stamp travels between a dist and an install, and a backslash key
    written on Windows would never match a lookup made anywhere else."""
    return p.relative_to(root).as_posix()


_GAMES_COPY = ".akb.bytes"


def made_by_game(path: Path) -> bool:
    """Whether a file of an installed mod is the copy that the game makes of an added song when it first plays it
    (SoundLoaderResources.TryOpeningOgg): in its own format, beside the ``.ogg``. It makes it anew when it is gone."""
    return path.name.endswith(_GAMES_COPY) and path.with_name(path.name.removesuffix(_GAMES_COPY) + ".ogg").is_file()


def content_digest(root) -> dict:
    """``{relative path: digest}`` for every file under ``root`` except the kit's own metadata and what the game made itself.

    This is the half the first version left out. The resolution table answers "did a member's window move";
    it cannot answer "is what is installed still what the build produced". Nothing else can either --
    ModDescription.xml carries no id, and the deploy ledger records that an id was deployed, not what bytes
    landed. So a hand-edited ``.eb`` in the live folder, a half-finished copy, or an install left behind by
    another worktree all read as healthy."""
    root = Path(root)
    out = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.name in _META_NAMES or made_by_game(p):
            continue
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        out[_rel(root, p)] = h.hexdigest()[:_DIGEST_CHARS]
    return out


def finalize(stamp: dict, root) -> dict:
    """Add the content digest to a stamp, AFTER the build wrote its files.

    Deliberately separate from :func:`compute`, which must stay pure over the projects so the diff can
    REFUSE a bad build before anything is written. Hashes can only exist once the bytes do."""
    return {**stamp, "files": content_digest(root)}


def merged(stamps, *, mod_name: str, root) -> "dict | None":
    """The stamp of a folder that was put together from several builds (``stamps``, None for one without): the members
    of all of them. None when no build left one."""
    stamps = [s for s in stamps if s]
    if not stamps:
        return None
    battles = [b for s in stamps for b in battles_of(s)]
    return finalize({**{k: v for k, v in stamps[-1].items() if k != "battles"}, **({"battles": battles} if battles else {}),
                     "mod_name": str(mod_name), "built_utc": max(str(s.get("built_utc", "")) for s in stamps),
                     "source": ", ".join(dict.fromkeys(s["source"] for s in stamps if s.get("source"))) or None,
                     "members": sorted((m for s in stamps for m in s["members"]), key=lambda m: m["id"])}, root)


@dataclass
class VerifyReport:
    """What a folder's own stamp says about it now."""
    root: Path
    stamp: "dict | None" = None
    missing: list = _dcfield(default_factory=list)     # the build wrote it; it is not there now
    changed: list = _dcfield(default_factory=list)     # there, with different bytes
    extra: list = _dcfield(default_factory=list)       # there, and no build put it there

    @property
    def has_stamp(self) -> bool:
        return bool(self.stamp)

    @property
    def has_digest(self) -> bool:
        return bool(self.stamp and self.stamp.get("files"))

    @property
    def clean(self) -> bool:
        return self.has_digest and not (self.missing or self.changed or self.extra)

    def render(self) -> str:
        if not self.has_stamp:
            return (f"{self.root}: NO {STAMP_NAME} -- nothing here records what built this folder, so drift "
                    f"cannot be judged. Rebuild it with a current kit to give it one.")
        s = self.stamp
        head = (f"{self.root}\n  built {s.get('built_utc', '?')} by kit {s.get('kit_version', '?')} "
                f"({s.get('context', '?')}) from {s.get('source') or 'an unrecorded source'}\n"
                f"  mod {s.get('mod_name', '?')}, {len(s.get('members', []))} member(s)"
                + (f" and {len(battles_of(s))} battle(s)" if battles_of(s) else ""))
        if not self.has_digest:
            return head + "\n  (this stamp predates content hashing -- identity only, no drift check)"
        if self.clean:
            return head + f"\n  {len(s['files'])} file(s) match the build EXACTLY"
        L = [head, f"  DRIFT vs the build that wrote this folder:"]
        for f in self.changed[:20]:
            L.append(f"    ~ {f} (different bytes)")
        for f in self.missing[:20]:
            L.append(f"    - {f} (gone)")
        for f in self.extra[:20]:
            L.append(f"    + {f} (not from this build)")
        n = len(self.changed) + len(self.missing) + len(self.extra)
        if n > 60:
            L.append(f"    ... and {n - 60} more")
        return "\n".join(L)


def verify(root) -> VerifyReport:
    """Re-hash a folder and compare it to its own stamp. Works on a dist AND on a live mod folder -- the
    stamp ships with the dist through deploy's copytree, so an install can answer for itself."""
    root = Path(root)
    rep = VerifyReport(root=root, stamp=read(root))
    if not rep.has_digest:
        return rep
    recorded = rep.stamp["files"]
    actual = content_digest(root)
    rep.missing = sorted(set(recorded) - set(actual))
    rep.extra = sorted(set(actual) - set(recorded))
    rep.changed = sorted(k for k in set(recorded) & set(actual) if recorded[k] != actual[k])
    return rep


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:_DIGEST_CHARS]


def unchanged(root, rel: str) -> bool:
    """Whether the file ``rel`` of a mod folder is as the build that made the folder left it."""
    f = Path(root) / rel
    return f.is_file() and ((read(root) or {}).get("files") or {}).get(rel) == _digest(f)


def accept(root, rel: str) -> None:
    """Take a change that the kit itself made to one file of an installed mod into the folder's record, so that
    :func:`verify` goes on finding what somebody else changed."""
    stamp = read(root)
    if stamp and stamp.get("files"):
        stamp["files"][rel] = _digest(Path(root) / rel)
        write(root, stamp)


def _parsed(text) -> "dict | None":
    try:
        data = json.loads(text)
    except ValueError:
        return None
    return data if isinstance(data, dict) and isinstance(data.get("members"), list) else None


def read(out_root) -> "dict | None":
    """The stamp already in ``out_root``, or ``None`` when absent / unreadable / malformed. A missing stamp
    is the FIRST-BUILD case and must stay silent -- but see :func:`write`, which is deliberately not
    best-effort, so a stamp can only be missing because none was ever written."""
    p = stamp_path(out_root)
    try:
        return _parsed(p.read_text(encoding="utf-8")) if p.is_file() else None
    except (OSError, ValueError):
        return None


def zipped(path) -> list:
    """``[(name of the mod folder, its stamp)]`` for the mod folders in a zip; ``[]`` where it can't be read."""
    out = []
    try:
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                folder, _, file = name.replace("\\", "/").rpartition("/")
                data = _parsed(z.read(name).decode("utf-8")) if file == STAMP_NAME else None
                if data is not None:
                    out.append((folder.rpartition("/")[2], data))
    except Exception:                                      # noqa: BLE001 -- anybody's file: cut off, with a password
        return []
    return out


def rows_of(stamp: "dict | None") -> list:
    """The member rows of a stamp; ``[]`` for None."""
    return [m for m in (stamp or {}).get("members", []) if isinstance(m, dict)]


def battles_of(stamp: "dict | None") -> list:
    """The battles that were built with the rooms: ``{"id", "name", "bbg", "files"}`` each, ``id`` None for one that only
    changes a battle of the game. ``[]`` for None, and for a record from before campaigns had battles."""
    return [b for b in (stamp or {}).get("battles") or [] if isinstance(b, dict)]


def members(out_root) -> list:
    """The member rows of the stamp in ``out_root``; ``[]`` without one."""
    return rows_of(read(out_root))


class Copies(NamedTuple):
    """Other copies of a mod, which saves were made with."""
    rows: dict                       # {what a copy is called: its member rows}, in the order in which the game looks
    own: tuple = ()                  # the copies in which a name is enough to know a room again (rooms_in)
    where: str = "there"             # where they are, in words


def copies(path) -> Copies:
    """The mod folder ``path``, or the ones in the zip ``path``. No ``rows`` = nothing there says any."""
    path = Path(path)
    found = {folder: rows_of(stamp) for folder, stamp in (zipped(path) if path.is_file() else [(path.name, read(path))])}
    return Copies({folder: rows for folder, rows in found.items() if rows}, tuple(found), f"in {path.name}")


def rooms_in(there: Copies, rooms) -> "tuple[list, list]":
    """The member rows ``rooms`` as other copies of the mod have them: ``([its row there], [which copy that is])``, None for
    a room that no copy has. Of two copies of a room the game shows the first. It is the same room where its id is, and one of
    its names. In the copies ``there.own``, whose place the new one takes, a name is enough: the room may have had another id
    there."""
    places, found, where = there.rows, [None] * len(rooms), [None] * len(rooms)

    def look(place, same):
        for i, m in enumerate(rooms):
            row = next((r for r in places[place] if found[i] is None and same(r, m) and all(r is not f for f in found)), None)
            if row is not None:
                found[i], where[i] = row, place
    for place in places:
        look(place, lambda r, m: r.get("id") == m["id"] and r.get("name") in (m["name"], *(m.get("was") or ())))
    for place in (p for p in there.own if p in places):
        look(place, lambda r, m: r.get("name") == m["name"])
        look(place, lambda r, m: r.get("name") in (m.get("was") or ()))
    return found, where


def blocks(row: dict) -> list:
    """``[(first, last)]``: the story flags of a member row, block by block. ``[]`` for a room of no campaign."""
    lo, hi = row.get("flag_lo"), row.get("flag_hi")
    return [] if lo is None or hi is None else [(n, n + hi - lo) for n in (lo, *row.get("more_flags", ()))]


def write(out_root, stamp: dict) -> Path:
    """Write the stamp. NOT best-effort, unlike the advisory engine stamp: a swallowed failure here would
    leave the NEXT build with no baseline, and a gate that silently stops gating is worse than no gate."""
    p = stamp_path(out_root)
    p.parent.mkdir(parents=True, exist_ok=True)
    fsutil.atomic_write_text(p, json.dumps(stamp, indent=2) + "\n", newline="\n")
    return p


@dataclass
class StampDiff:
    """What moved between two builds of the same mod folder."""
    added: list = _dcfield(default_factory=list)          # names
    removed: list = _dcfield(default_factory=list)        # names
    renamed: list = _dcfield(default_factory=list)        # (old name, new name)      -- reported
    moved_ids: list = _dcfield(default_factory=list)      # (name, old, new)          -- reported
    moved_flags: list = _dcfield(default_factory=list)    # (name, (lo,hi), (lo,hi) | None = taken away)  -- BLOCKING
    moved_blocks: list = _dcfield(default_factory=list)   # (name, old, new)          -- reported
    moved_story: list = _dcfield(default_factory=list)    # (name, old, new)          -- BLOCKING
    other_story: list = _dcfield(default_factory=list)    # (name, old id, new id)    -- BLOCKING
    total: int = 0
    prior_kit: str = ""
    context_changed: "tuple | None" = None                # (old, new) when the build CONTEXT differs
    first: bool = False                                    # no prior stamp: this folder's first build

    @property
    def blocking(self) -> bool:
        """A moved flag window relocates state a SAVE already depends on. An id change does
        not qualify: it is already caught by lint's manifest/artifact reconciliation and reported by reid.

        A CONTEXT change (standalone <-> journey) is exempt ONLY for the moves it can actually explain.
        The first version exempted the lot, which disarmed the gate for exactly the workflow it was written
        for: a journey and a standalone build share one <campaign>/dist/.ff9build.json, so DELETING a member
        and then pressing the Workspace's Build-campaign button flips the context, and the real drift shipped
        under a banner calling it the journey's assignment.

        What a rebase actually looks like is a UNIFORM shift: the journey hands the campaign a new
        flag_base, so EVERY member moves by the same delta and keeps its width. A member that
        moved by a different delta, changed width, or appeared/vanished did not move because of the rebase --
        that is real drift, and it still blocks."""
        if self.moved_story or self.other_story:
            return True
        if not self.moved_flags:
            return False
        if not self.context_changed:
            return True
        if self.added or self.removed:
            return True                      # a changed member set is not something a rebase explains
        widths_kept = all(b is not None and (a[1] - a[0]) == (b[1] - b[0]) for _, a, b in self.moved_flags)
        flag_deltas = {b[0] - a[0] for _, a, b in self.moved_flags if b is not None}
        # ...and a rebase moves EVERY member, not a subset. If only some moved, the campaign was not
        # rebased -- something inside it shifted, and a matching context flip is coincidence, not cause.
        return not (len(self.moved_flags) == self.total and widths_kept and len(flag_deltas) <= 1)

    @property
    def changed(self) -> bool:
        """Anything at all moved. Deliberately NOT derived from `blocking`: a context change makes the
        moves non-blocking, and reporting them as "unchanged" would hide the very divergence that makes
        two builds' saves incompatible."""
        return bool(self.added or self.removed or self.renamed or self.moved_ids
                    or self.moved_flags or self.moved_blocks or self.moved_story or self.other_story)

    def _stories(self) -> list:
        """The stories that a save would not find again: ``(what changed, what comes of it)``, one per story and not one per
        room of it."""
        def each(moves):
            return dict.fromkeys((a, b) for _nm, a, b in moves)
        return [*((f"its story has the number {b} in a save now, and had {a}",
                   "the hub would look for the player's place in it where another story's is") for a, b in each(self.moved_story)),
                *((f"its story has the id {b!r} in the journeys file now, and had {a!r}",
                   f'the hub knows the player\'s place by it. Write id = "{a}" into its row') for a, b in each(self.other_story))]

    def render(self) -> str:
        # DISTINCT members, not change-count: one member can move its id and its window at once, and
        # "2 of 1 members changed" is not a sentence anyone should have to read.
        n = len(set(self.added) | set(self.removed) | {b for _a, b in self.renamed} | {x[0] for x in self.moved_ids}
                | {x[0] for x in self.moved_flags} | {x[0] for x in self.moved_blocks}
                | {x[0] for x in (*self.moved_story, *self.other_story)})
        if self.first:
            return f"first build of this folder ({self.total} members)"
        if not self.changed:
            return f"unchanged since the last build of this folder ({self.total} members)"
        L = [f"{n} of {self.total} members changed since the last build:"]
        if self.context_changed:
            L.append(f"    (build context {self.context_changed[0]} -> {self.context_changed[1]}: the "
                     f"journey assigns its own flag windows and text blocks, so the moves below are that "
                     f"assignment, not drift. Saves are NOT interchangeable between the two.)")
        for nm in self.added:
            L.append(f"    + {nm} (new)")
        for nm in self.removed:
            L.append(f"    - {nm} (gone)")
        for a, b in self.renamed:
            L.append(f"      {b}: was called {a}")
        for nm, a, b in self.moved_ids:
            L.append(f"      {nm}: id {a} -> {b}")
        if self.moved_blocks:
            L.append("      the game finds the dialogue of these rooms after a restart (text block): "
                     + ", ".join(f"{nm} {a} -> {b}" for nm, a, b in self.moved_blocks))
        for nm, a, b in self.moved_flags:
            L.append(f"    ! {nm}: flag window {_span(a)} -> {_span(b)}")
        L += [f"    ! {what}" for what, _so in self._stories()]
        return "\n".join(L)

    def refusal(self, against: str = "the last build of this folder", there="") -> str:
        """Why the build stopped, and the two honest ways forward. ``against`` = what it was compared with, and ``there`` =
        what `write-numbers --from` is told so that it takes the numbers from there."""
        where = f'"{there}"' if " " in str(there) else there or "<that folder>"
        L = [MOVES, f"  (compared with {against})"]
        for nm, a, b in self.moved_flags:
            L.append(f"  - {nm}: story-flag window {_span(a)} -> {_span(b)}")
        L += [f"  - {what}: {so}" for what, so in self._stories()]
        L += [
            "",
            "A save made before would read the wrong ones: doors are open already, scenes play again, somebody never speaks. "
            "Where the rows of a campaign.toml say no story flags (flags = N), a room's follow from the place of its row and "
            "from flags_per_field, so taking a row out or moving one gives other rooms new ones. In a journeys.toml, so does "
            "a change to a campaign that is listed above.",
            "",
            "If no save matters (a fresh playtest, a campaign never released), re-run with --reflow-flags to accept the new "
            "numbers. Otherwise write the old ones into the files: `ff9mapkit write-numbers <campaign.toml or journeys.toml> "
            f"--from {where}`. After that rows can be moved, added and taken out, and every number stays.",
        ]
        return "\n".join(L)


def _span(block: "tuple | None") -> str:
    return "none" if block is None else f"{block[0]}-{block[1]}"


def diff(old: "dict | None", new: dict) -> "StampDiff":
    """Compare two stamps BY MEMBER NAME. The name is the stable identity across a move: an id can change
    (that is what reid is for) while the member stays the same room, so keying on id would report every
    reid as a wholesale replacement and hide the flag drift underneath it. A room that has another name since then
    says which one it had (``was``)."""
    d = StampDiff(total=len(new.get("members", [])))
    if not old:
        d.first = True                                     # not "unchanged": there was nothing to compare
        return d
    d.prior_kit = str(old.get("kit_version", ""))
    oc, nc = str(old.get("context", "standalone")), str(new.get("context", "standalone"))
    if oc != nc:
        d.context_changed = (oc, nc)
    a = {m.get("name"): m for m in old.get("members", []) if isinstance(m, dict)}
    b = {m.get("name"): m for m in new.get("members", []) if isinstance(m, dict)}
    then, at = {}, {m.get("id"): nm for nm, m in a.items()}      # its name now -> its row in the old stamp

    def pair(nm, had):
        if nm not in then and had in a:
            then[nm] = a.pop(had)

    # On its old number first: by now another room may have the name that this one had.
    for nm, m in b.items():
        pair(nm, next((w for w in m.get("was") or () if w == at.get(m.get("id"))), None))
    for nm in b:
        pair(nm, nm)
    for nm, m in b.items():
        for had in reversed(m.get("was") or ()):
            pair(nm, had)
    d.added = sorted(set(b) - set(then))
    d.removed = sorted(a)
    return _moves(d, [(then[nm], b[nm]) for nm in sorted(then)])


def moved(rooms, there) -> "StampDiff":
    """What moves for the saves that were made with other copies of the member rows ``rooms``. ``there`` = their rows in
    those (:func:`rooms_in`). What no copy has is not in it."""
    return _moves(StampDiff(total=len(rooms)), [(old, new) for old, new in zip(there, rooms) if old is not None])


def _moves(d: "StampDiff", pairs) -> "StampDiff":
    """``d`` with what is another one in ``pairs``, ``[(a room's row, its new row)]``."""
    d.renamed = sorted((old["name"], new["name"]) for old, new in pairs if old["name"] != new["name"])
    for oldm, newm in pairs:
        nm = newm["name"]
        if oldm.get("id") != newm.get("id"):
            d.moved_ids.append((nm, oldm.get("id"), newm.get("id")))
        # A text block that TRACKS the id is the member's OWN block (build.default_text_block is identity),
        # so a reid moves both together by design, and the id says it all. Only a block moving
        # INDEPENDENTLY of the id is news: a donor block being abandoned, or the journey's own blocks.
        otb, ntb = oldm.get("text_block"), newm.get("text_block")
        tracks_id = otb == oldm.get("id") and ntb == newm.get("id")
        if otb != ntb and not tracks_id and None not in (otb, ntb):
            d.moved_blocks.append((nm, otb, ntb))
        ow, nw = blocks(oldm), blocks(newm)                # one block more is no move: the others stay where they are
        if ow and nw:
            d.moved_flags += [(nm, was, now) for was, now in zip_longest(ow, nw) if was is not None and was != now]
        if None not in (oldm.get("story"), newm.get("story")) and oldm["story"] != newm["story"]:
            d.moved_story.append((nm, oldm["story"], newm["story"]))
        elif None not in (oldm.get("story_id"), newm.get("story_id")) and oldm["story_id"] != newm["story_id"]:
            d.other_story.append((nm, oldm["story_id"], newm["story_id"]))
    return d
