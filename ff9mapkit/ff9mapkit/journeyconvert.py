"""Make the hub a home: turn a ``journeys.toml`` whose rows say how each story starts into one whose campaigns say it.

::

    journeys.toml, before                             after
      [hub]                                             [hub]
      name, id, borrow_bg, narrator, prompt ...         room = "HOME/home.field.toml"
      [[journey]]                                       [[journey]]
      id, name, campaigns, entry,                       id, campaigns
      set_scenario, party_add, [journey.seed]
                                                      highgale/campaign.toml   + [journey] name, party, scenario ...
                                                      HOME/home.field.toml     the hub, a room of yours from now on

A row with an ``entry`` starts anew at every pick. A story with a card (:class:`ff9mapkit.journeystart.Card`) is
remembered: the player comes home, goes on where they left it, or starts it over (:mod:`ff9mapkit.home`). The start itself
stays the same, down to who is in the party once the first room has loaded.

A row that a card can't stand in for stays as it is, and the report says why. Rows of both kinds work side by side.

The files are edited as TEXT, so what this does not touch keeps its order and its comments. Each edit is then read back:
the result has to say exactly what the same change to the parsed file says, or nothing is written at all. :func:`plan` only
reads, and checks the result in a copy. :func:`apply` writes everything or nothing, and keeps the old files beside the new.
"""
from __future__ import annotations

import difflib
import os
import re
import shutil
import tempfile
import time
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import fsutil
from . import hub as _hub
from . import journey as _journey
from . import journeystart as _start
from .content import party as _party
from .journey import JourneyError

#: What moves out of a row, and the key of the card that says it there. "" = the campaign's own entry says it.
ROW = {"name": "name", "entry": "", "entrance": "", **{key: _start.CARD[k] for k, key in _start.ROW.items()}}
#: ... and out of its ``[journey.seed]``. The New Game items and equipment in there stay.
SEED = {"scenario": "scenario", "flags": "flags", "party": "party"}
#: What ``[hub]`` keeps when it is a room: the rest is about how a generated one looks.
HUB_KEYS = ("words", "savepoints")


@dataclass
class Edit:
    """One file. ``before`` is None for a new one."""
    path: Path
    before: "str | None"
    after: str


@dataclass
class Conversion:
    """What :func:`plan` found to do. Nothing is written yet."""
    path: Path
    stories: list = field(default_factory=list)      # [(name, [a sentence, ...])]
    left: list = field(default_factory=list)         # [(id, why)]: rows that stay as they are
    hub: list = field(default_factory=list)          # sentences about the hub
    edits: list = field(default_factory=list)
    copies: list = field(default_factory=list)       # [(from, to)]: files that are not text
    errors: list = field(default_factory=list)       # what `lint-journey` would refuse in the result: settle it first
    warnings: list = field(default_factory=list)     # ... and what it would say that it does not say now


# ---------------------------------------------------------------- a TOML file as lines
_NAME = r"""(?:[A-Za-z0-9_-]+|"[^"\n]*"|'[^'\n]*')"""
_PATH = rf"({_NAME}(?:[ \t]*\.[ \t]*{_NAME})*)"
_KEY = re.compile(rf"\s*{_PATH}\s*=")
_HEAD = re.compile(rf"\s*\[\[?\s*{_PATH}\s*\]\]?\s*(?:#.*)?$")


@dataclass
class _Item:
    """One statement: the header of a table, or a key with its whole value. ``path`` = what it is about, ``("journey",
    "seed", "party")``; ``nth`` = the how-manieth ``[[row]]`` of its topmost table. It stands in the lines ``start`` to
    ``code``, and a comment behind it that goes on below runs to ``end``."""
    head: bool
    path: tuple
    nth: int
    start: int
    code: int
    end: int


class _Doc:
    """A TOML file that can lose statements and gain lines, while everything else keeps its bytes."""

    def __init__(self, text: str):
        self.text, self.eol = text, "\r\n" if "\r\n" in text else "\n"
        self.lines = re.findall(r"[^\n]*\n|[^\n]+", text)
        self.items: list = []
        self.gone: set = set()                       # line numbers
        self.put: dict = {}                          # line number -> lines to write in front of it
        table, rows, i = (), Counter(), 0
        while i < len(self.lines):
            line = self.lines[i].rstrip("\r\n")
            head = _HEAD.match(line)
            key = None if head else _KEY.match(line)
            if not head and not key:
                i += 1
                continue
            parts, code = tuple(p.strip("\"'") for p in re.findall(_NAME, (head or key)[1])), i + 1
            if head:
                table = parts
                rows[table] += 1
            else:
                code = self._value_end(i)
            self.items.append(_Item(bool(head), table if head else table + parts,
                                    rows[table[:1]] - 1 if table else 0, i, code, self._hanging(i, code)))
            i = self.items[-1].end

    def _value_end(self, i: int) -> int:
        for k in range(i + 1, len(self.lines) + 1):
            try:
                tomllib.loads("".join(self.lines[i:k]))
                return k
            except tomllib.TOMLDecodeError:
                continue
        return i + 1

    def _comment_at(self, i: int, code: int) -> int:
        """The column where the comment behind the statement in these lines begins, or 0."""
        text = "".join(self.lines[i:code])
        for m in re.finditer("#", text):
            try:
                if tomllib.loads(text[:m.start()]) == tomllib.loads(text):
                    return m.start() - (text.rfind("\n", 0, m.start()) + 1)
            except tomllib.TOMLDecodeError:
                continue
        return 0

    def _hanging(self, i: int, code: int) -> int:
        """Where the comment behind a statement ends: lines below go on with it when they begin in the same column."""
        at, end = self._comment_at(i, code), code
        while at and end < len(self.lines) and re.match(rf"\s{{{at}}}#", self.lines[end]):
            end += 1
        return end

    def about(self, *path, nth: int = 0) -> list:
        """Every statement about ``path``: its header, its keys, the tables in it."""
        return [t for t in self.items if t.path[:len(path)] == path and t.nth == nth]

    def above(self, item: _Item) -> int:
        """The line where the comment right above a statement begins, or the statement itself."""
        k = item.start
        while k > 0 and k - 1 not in self.gone and self.lines[k - 1].lstrip().startswith("#"):
            k -= 1
        return k

    def drop(self, item: _Item) -> list:
        """Take a statement out, and return what was said about it: the comments above, behind and below it."""
        first, at = self.above(item), self._comment_at(item.start, item.code)
        behind = [self.lines[item.code - 1][at:]] if at else []
        self.gone |= set(range(first, item.end))
        return [ln.strip() for ln in (*self.lines[first:item.start], *behind, *self.lines[item.code:item.end])]

    def replace(self, item: _Item, value) -> None:
        """Give a key another value. Its spacing and the comment behind it stay."""
        at = self._comment_at(item.start, item.code)
        self.gone |= set(range(item.start, item.code))
        self.insert(item.start, [re.match(rf"\s*{_PATH}\s*=[ \t]*", self.lines[item.start])[0] + _fmt(value)
                                 + (f"   {self.lines[item.code - 1][at:].rstrip()}" if at else "")])

    def insert(self, at: int, lines: list) -> None:
        self.put.setdefault(at, []).extend(ln + self.eol for ln in lines)

    def result(self) -> str:
        out: list = []
        for i in range(len(self.lines) + 1):
            if i in self.put:
                if out and not out[-1].endswith("\n"):
                    out[-1] += self.eol
                out += self.put[i]
            if i < len(self.lines) and i not in self.gone:
                if not self.lines[i].strip() and i - 1 in self.gone and not (out and out[-1].strip()):
                    continue                         # what was taken out stood between two blank lines: one is enough
                out.append(self.lines[i])
        text = "".join(out)
        return text if len(self.lines) - 1 not in self.gone else text.rstrip("\r\n") + self.eol


def _fmt(value) -> str:
    from .editor.model import _fmt_value
    return _fmt_value(value)


def _checked(path: Path, doc: _Doc, want: dict) -> "Edit | None":
    """The edit, once its text says ``want``. None when that is what the file says already."""
    if want == tomllib.loads(doc.text):
        return None
    after = doc.result()
    try:
        ok, why = tomllib.loads(after) == want, "the result would say something else"
    except tomllib.TOMLDecodeError as e:
        ok, why = False, str(e)
    if not ok:
        raise JourneyError(f"{path}: this file is written in a way that can't be edited safely here ({why}). Nothing was "
                           f"written. docs/JOURNEYS.md says what to change by hand.")
    return Edit(path, doc.text, after)


# ---------------------------------------------------------------- a story's card
class _Rows:
    """The rows of the file with everything one has to know to turn them into stories."""

    def __init__(self, manifest):
        self.manifest = manifest
        self.plans, self.names = _journey.load_campaign_plans(manifest), _journey.manifest_flag_names(manifest)

    def party(self, j) -> list:
        """Who walks along once the first room has loaded, by name: Zidane, as a New Game has it, then what the pick
        changes, then what that room's own ``[party]`` changes. Four at most, as the game's own command has it."""
        custom = _journey._custom_characters(j, self.plans)
        called = {i: n.lower() for i, n in _party.CHAR_OLD_INDEX.items()} | {i: n for n, i in custom.items()}
        who = [_party.resolve_member("zidane")]
        for part in (_journey.starting_state(j, self.plans, self.names)[0], self.room(j)):
            out = {_party.resolve_member(n) for n in part.party_remove}
            who = [i for i in who if i not in out]
            for i in (_party.resolve_member(n) for n in part.party_add):
                if i not in who and len(who) < 4:
                    who.append(i)
        return [called.get(i, i) for i in who]

    def room(self, j) -> "_start.Start":
        """What the first room sets by itself, each time somebody walks in."""
        return _journey._room_stamp(_journey._first_room(j, self.plans)[1],
                                    _journey._start_flag_names(j, self.plans, self.names),
                                    lambda: _journey._custom_characters(j, self.plans))

    def card(self, j) -> dict:
        """The ``[journey]`` table that says what the row says. What a card means without a key is left out."""
        party, st = self.party(j), j.start
        says = {"name": j.name, "party": party if party != ["zidane"] else None, "scenario": st.scenario,
                "flags": st.flags, "words": st.words}
        return {k: v for k, v in says.items() if v}

    def says(self, j, table: dict):
        """A card's table as the first room and the hub compile it (:class:`ff9mapkit.home.Card`)."""
        return _start.resolve_card(_start.read_card(table, "", JourneyError),
                                   flag_names=_journey._start_flag_names(j, self.plans, self.names),
                                   custom=lambda: _journey._custom_characters(j, self.plans))[0]

    def why_not(self, j) -> str:
        """Why this row has to stay as it is; ``""`` when it can become a story with a card."""
        if j.is_bare:
            return (f"it leads into field {j.entry.field}, a room that is installed by itself. Only the rooms of a campaign "
                    f"can keep the player's place.")
        for folder in j.campaigns:
            for other in self.manifest.journeys:
                if other is not j and folder in other.campaigns:
                    return (f"the campaign {folder!r} is in the row {other.id!r} too, and a save has room for one place in "
                            f"a campaign's rooms. Make one row of the two, or keep them: they start anew at every pick.")
        if not self.party(j):
            return "nobody is in the party when it starts, and a card can't say that."
        have = self.plans[j.entry.campaign][0].journey
        if have is not None and not j.start.is_empty and self.says(j, have) != self.says(j, self.card(j)):
            return (f"{j.entry.campaign}/campaign.toml has a [journey] card already, and it starts the story in another way "
                    f"than this row. Make the two agree, or take the start out of the row.")
        return ""


def _campaign_edit(rows: _Rows, j, notes: dict, says: list) -> "Edit | None":
    """The card, and the campaign's own entry where the row begins somewhere else. ``notes`` = ``{key of the card:
    comments}`` that stood in the row."""
    plan, cdir = rows.plans[j.entry.campaign]
    path = Path(cdir) / "campaign.toml"
    doc = _Doc(_read(path))
    want = tomllib.loads(doc.text)
    table = [t for t in doc.about("campaign") if not t.head]
    room = next(m.name for m in plan.members if j.entry.field in (m.name, m.new_id))
    entrance = j.entrance if j.entrance is not None else plan.entry_entrance if room == plan.entry_name else 0
    for key, new, old in (("entry_field", room, plan.entry_name), ("entry_entrance", entrance, plan.entry_entrance)):
        if new == old:
            continue
        want["campaign"][key] = new
        at = next((t for t in table if t.path == ("campaign", key)), None)
        if at is not None:
            doc.replace(at, new)
        else:
            doc.insert(table[-1].end, [f"{key} = {_fmt(new)}"])
    if room != plan.entry_name:
        says.append(f"it begins in {room}, so that becomes the entry_field of this campaign (it was {plan.entry_name}): a "
                    f"New Game straight into the campaign begins there too")
    if j.entrance is None and entrance:
        says.append(f"the player arrives by entrance {entrance}, as [campaign] says. The row named none, which meant 0")
    if plan.journey is None:
        card = want["journey"] = rows.card(j)
        L = ["", "# The story that starts here, in entry_field: how it begins, and what a hub shows for it (docs/JOURNEYS.md).",
             "[journey]", *(ln for key, said in notes.items() if key not in card for ln in said)]
        for key, value in card.items():
            L += [*notes.get(key, ()), f"{key} = {_fmt(value)}"]
        behind = doc.lines[table[-1].end:table[-1].end + 1]
        doc.insert(table[-1].end, L + [""] * bool(behind and behind[0].strip()))
    elif plan.journey.get("name") is None and j.name != plan.name:
        want["journey"] = {**want["journey"], "name": j.name}
        doc.insert(doc.about("journey")[0].end, [f"name = {_fmt(j.name)}"])
    elif plan.journey.get("name", j.name) != j.name:
        says.append(f"the menu shows the name on the card, {plan.journey['name']!r}")
    return _checked(path, doc, want)


def _row_edit(doc: _Doc, want: dict, j) -> dict:
    """Leave in the row what is about the story as a whole: its id, its campaigns, links, exits, tuning, New Game items.
    Returns the comments of what went, by the key of the card that says it now."""
    k = j.number - 1
    row, notes = want["journey"][k], {}
    for path, on_card in ([(("journey", key), at) for key, at in ROW.items()]
                          + [(("journey", "seed", key), at) for key, at in SEED.items()]):
        for t in doc.about(*path, nth=k):
            notes.setdefault(on_card, []).extend(doc.drop(t))
    for key in ROW:
        row.pop(key, None)
    seed = row.get("seed")
    if isinstance(seed, dict):
        rest = {key: v for key, v in seed.items() if key not in SEED}
        there = [t for t in doc.about("journey", "seed", nth=k) if t.start not in doc.gone]
        if rest and rest != seed and not there[0].head and there[0].path == ("journey", "seed"):
            doc.replace(there[0], rest)              # seed = { ... } on one line
        elif not rest:
            for t in there:
                notes.setdefault("", []).extend(doc.drop(t))
        row.update(seed=rest)
        if not rest:
            del row["seed"]
    if j.campaigns[0] != j.entry.campaign:           # a story begins in the first one
        row["campaigns"] = [j.entry.campaign, *(c for c in j.campaigns if c != j.entry.campaign)]
        for t in doc.about("journey", "campaigns", nth=k):
            doc.replace(t, row["campaigns"])
    return notes


# ---------------------------------------------------------------- the hub's room
def _camera(conv: Conversion, manifest, spec, folder: Path) -> None:
    """Where the room finds the camera of the picture it borrows. A room reads files of its own folder and the kit's store
    of what came out of the game, and no others, so a camera beside the journeys.toml is copied."""
    from . import provision
    store, mine = (provision.cache_dir() / "fields").resolve(), (manifest.root / spec.camera).resolve()
    stored = mine if mine.is_relative_to(store) else None
    if stored is None and mine.is_file():
        conv.copies.append((mine, folder / mine.name))
        spec.camera = mine.name
        return
    if stored is None and spec.borrow_field:
        stored = provision.field_cache_dir(spec.borrow_field) / "camera.bgx"
    spec.camera = _hub._relpath(stored, folder) if stored else mine.name
    if stored is None or not stored.is_file():
        conv.hub.append("it still needs the camera of the room whose picture it borrows: "
                        + (f"`ff9mapkit extract-field {spec.borrow_field}` gets it from your game" if spec.borrow_field else
                           f"put it into {folder.name} as {spec.camera}"))


def _hub_lines(doc: _Doc) -> list:
    """The lines where the file speaks of its hub. A block of comments below belongs to it as well, unless it stands right
    above the next table; what stands above the ``[hub]`` itself is about the whole file."""
    out: list = []
    for a, b in zip(doc.items, [*doc.items[1:], None]):
        if a.path[:1] == ("hub",):
            stop = len(doc.lines) if b is None else b.start if b.path[:1] == ("hub",) else doc.above(b)
            end = max([k + 1 for k in range(a.end, stop) if doc.lines[k].strip()], default=a.end)
            out += range(a.start if a.path == ("hub",) or a.start in out else doc.above(a), end)
    return sorted(set(out))


def _hub_edit(conv: Conversion, doc: _Doc, want: dict, rows: _Rows, room) -> None:
    """Write the generated hub down once more, as a room that belongs to the author, and leave its path in ``[hub]``."""
    manifest = rows.manifest
    if not manifest.hub or manifest.hub_room is not None:
        return
    spec = _journey.manifest_to_hub_spec(manifest)
    errors = _hub.validate_hub(spec)[0]
    if errors:
        conv.hub.append("it stays as it is, because it can't be built yet: " + "; ".join(errors))
        return
    rel = Path(room) if room else Path(spec.name)
    if not rel.name.endswith(".field.toml"):
        rel = rel / f"{rel.name.lower()}.field.toml"
    path = manifest.root / rel
    if manifest.root.resolve() not in _journey._near(path.resolve().parent):
        raise JourneyError(f"--room {rel}: the hub's room has to lie in the folder of the journeys.toml, or one or two "
                           f"folders below it. Its menu is read from there.")
    if path.exists() or path.parent.resolve() in {Path(d).resolve() for _plan, d in rows.plans.values()}:
        raise JourneyError(f"{path.parent} is taken. Say where the hub's room goes: --room NAME.")
    _camera(conv, manifest, spec, path.parent)
    text, stay = _hub.render_hub_field_toml(spec, room=True), set()
    for t in doc.about("hub"):
        if t.path == ("hub",) or t.path[1] in HUB_KEYS:
            stay |= set(range(t.start if t.path == ("hub",) else doc.above(t), t.end))
    gone = [n for n in _hub_lines(doc) if n not in stay]
    doc.gone |= set(gone)
    old = [doc.lines[n].rstrip() for n in gone]
    if any("#" in ln for ln in old):                 # the author's notes are about the room, so they go there
        text += "\n# ---- what [hub] in journeys.toml said before it became this room ----\n" + \
            "".join(f"# {ln}".rstrip() + "\n" for ln in old)
    doc.insert(next(t for t in doc.about("hub") if t.head).end,
               [f"room = {_fmt(rel.as_posix())}   # the hub is a room of yours: edit it like any other"])
    want["hub"] = {"room": rel.as_posix(), **{k: v for k, v in want["hub"].items() if k in HUB_KEYS}}
    conv.edits.append(Edit(path, None, text))
    conv.hub.insert(0, f"it becomes a room of yours, {rel.as_posix()}: field {spec.id} and the same look, until you change "
                       f"it")
    if (manifest.root / "hub.field.toml").is_file():
        conv.hub.append("the hub.field.toml beside the journeys.toml was the generated one. Nothing reads it any more, so "
                        "you can delete it")
    if re.search(r"^\s*#.*(gen-hub|hub\.field\.toml)", doc.result(), re.M):
        conv.hub.append(f"a comment in {manifest.path.name} still speaks of gen-hub or hub.field.toml. This hub needs "
                        f"neither now")


# ---------------------------------------------------------------- the whole
def _read(path: Path) -> str:
    with open(path, encoding="utf-8", newline="") as fh:         # as it is: the line ends too
        return fh.read()


def plan(journeys_path, *, room=None, keep_hub: bool = False, keep_rows: bool = False) -> Conversion:
    """What there is to do for this file, as text edits that were read back. ``room`` = where the hub's room goes (a folder
    or a field.toml, from the journeys.toml). Raises :class:`JourneyError` when the file does not pass its check as it is,
    or can't be edited safely."""
    manifest = _journey.load_journeys(journeys_path)
    errors = _journey.lint_manifest(manifest)[0]
    if errors:
        raise JourneyError(f"{manifest.path.name} does not pass its check yet. Fix this first:\n  - " + "\n  - ".join(errors))
    rows, conv, doc = _Rows(manifest), Conversion(manifest.path), _Doc(_read(manifest.path))
    want = tomllib.loads(doc.text)
    for j in manifest.journeys if not keep_rows else ():
        if j.card is not None:
            continue
        why = rows.why_not(j)
        if why:
            conv.left.append((j.id, why))
            continue
        says: list = []
        edit = _campaign_edit(rows, j, _row_edit(doc, want, j), says)
        conv.edits += [edit] if edit else []
        conv.stories.append((j.name, [*_story_says(rows, j), *says]))
    if not keep_hub:
        _hub_edit(conv, doc, want, rows, room)
    edit = _checked(manifest.path, doc, want)
    if edit:
        conv.edits.insert(0, edit)
        conv.errors, conv.warnings = _check_result(conv, rows)
    return conv


def _story_says(rows: _Rows, j) -> list:
    """What becomes of one row, in sentences."""
    first, have = j.entry.campaign, rows.plans[j.entry.campaign][0].journey
    table = have if have is not None else rows.card(j)
    card = _start.read_card(table, "", JourneyError)
    out = [f"how it starts is on a card in {first}/campaign.toml: " + (_start.describe_card(card) or "Zidane alone, at story 0")]
    if card.resume or (card.resume is None and not _journey._is_slice(j, rows.plans)):
        out.append("the hub remembers where the player left it")
    else:
        out.append("it still starts anew at every pick" + ("" if card.resume is False else ", because it copies rooms of the "
                   "real game whole (`resume = true` on its card changes that)")
                   + ". The pick now clears the real game's own story flags as well, so that nothing of another slice is left")
    own, party = rows.room(j), set(rows.says(j, table).party)
    adds, outs = ({_party.resolve_member(n) for n in who} for who in (own.party_add, own.party_remove))
    if (adds or outs) and adds <= party and not outs & party:
        out.append(f"{_journey._first_room(j, rows.plans)[0].name} sets the party itself each time somebody walks in. The "
                   f"card does that once, so the [party] table of that room can go")
    return out


def _check_result(conv: Conversion, rows: _Rows) -> "tuple[list, list]":
    """``(errors, warnings)`` that the result has and the files do not have now. One save holds every story of a home, so
    two of them that share a flag did no harm before and can't stay as they are.

    Both are checked in a copy of the TOML files that lie as the real ones do. What only the copy lacks, pictures and what
    came out of the game, is missing before and after, so it is no difference."""
    root, folders = conv.path.parent.resolve(), [Path(d).resolve() for _plan, d in rows.plans.values()]
    try:
        base = Path(os.path.commonpath([root, *folders]))
    except ValueError:                               # on another drive: `apply` checks the real files
        return [], []
    with tempfile.TemporaryDirectory(prefix="ff9home-") as tmp:
        def there(folder: Path, name) -> Path:
            p = Path(tmp) / folder.relative_to(base) / name
            p.parent.mkdir(parents=True, exist_ok=True)
            return p
        for folder in folders:
            for src in folder.rglob("*.toml"):
                shutil.copyfile(src, there(folder, src.relative_to(folder)))
        path = there(root, conv.path.name)
        shutil.copyfile(conv.path, path)
        now = _journey.lint_manifest(_journey.load_journeys(path))[:2]
        for e in conv.edits:
            fsutil.atomic_write_text(there(e.path.parent.resolve(), e.path.name), e.after, newline="")
        _forget_cached()
        then = _journey.lint_manifest(_journey.load_journeys(path))[:2]
    return tuple([x for x in after if x not in before] for before, after in zip(now, then))


def apply(conv: Conversion) -> "tuple[list, list]":
    """Write every file, or none. Returns ``(files written, copies of the old ones)``. The result is loaded and checked
    before this returns; if it does not pass, everything is put back as it was."""
    if conv.errors:
        raise JourneyError("nothing was changed. Settle this first:\n  - " + "\n  - ".join(conv.errors))
    stale = [str(e.path) for e in conv.edits if (_read(e.path) if e.path.is_file() else None) != e.before]
    if stale:
        raise JourneyError(f"nothing was changed: {', '.join(stale)} is not as it was when this was worked out. Run it again.")
    stamp, kept, undo = time.strftime("%Y%m%d-%H%M%S"), [], []

    def folder(path: Path) -> None:
        for d in reversed([d for d in (path, *path.parents) if not d.exists()]):
            d.mkdir()
            undo.append((d, d.rmdir))

    def new(path: Path) -> None:
        folder(path.parent)
        undo.append((path, lambda: path.unlink(missing_ok=True)))

    def put_back(e: Edit, old: Path) -> None:
        fsutil.atomic_write_text(e.path, e.before, newline="")
        old.unlink(missing_ok=True)

    try:
        for e in conv.edits:
            if e.before is None:
                new(e.path)
            else:
                old = e.path.with_name(f"{e.path.name}.bak-{stamp}")
                fsutil.atomic_write_text(old, e.before, newline="")
                kept.append(old)
                undo.append((e.path, lambda e=e, old=old: put_back(e, old)))
            fsutil.atomic_write_text(e.path, e.after, newline="")
        for src, dst in conv.copies:
            new(dst)
            shutil.copyfile(src, dst)
        _forget_cached()
        errors = _journey.lint_manifest(_journey.load_journeys(conv.path))[0]
        if errors:
            raise JourneyError("the result does not pass its check:\n  - " + "\n  - ".join(errors))
    except BaseException as e:
        stuck = []
        for path, back in reversed(undo):
            try:
                back()
            except OSError:
                stuck.append(str(path))
        _forget_cached()
        if not isinstance(e, (OSError, ValueError)):
            raise
        raise JourneyError(f"nothing was changed: {e}" if not stuck else
                           f"{e}\nThese could not be put back: {', '.join(stuck)}. What a file said before is beside it, in "
                           f"the one that ends in .bak-{stamp}.") from e
    return [e.path for e in conv.edits] + [dst for _src, dst in conv.copies], kept


def _forget_cached() -> None:
    """The kit remembers parsed files by their time and size, and an edit can keep both."""
    from . import tomlcache
    tomlcache.clear()


def report(conv: Conversion) -> str:
    """What the conversion does, for a person."""
    L = [] if conv.edits else ["There is nothing to change."]
    for name, says in conv.stories:
        L += [name, *(f"  - {s}." for s in says)]
    if conv.hub:
        L += ["The hub", *(f"  - {s}." for s in conv.hub)]
    if conv.left:
        L += ["Rows that stay as they are", *(f"  - {jid}: {why}" for jid, why in conv.left)]
    if conv.edits:
        root = conv.path.parent
        L += ["Files", *(f"  - {_hub._relpath(e.path, root)}" + (" (new)" if e.before is None else "") for e in conv.edits),
              *(f"  - {_hub._relpath(dst, root)} (a copy of {_hub._relpath(src, root)})" for src, dst in conv.copies)]
    if conv.warnings:
        L += ["What `ff9mapkit lint-journey` will say then", *(f"  - {w}" for w in conv.warnings)]
    if conv.errors:
        L += ["Settle this first", *(f"  - {e}" for e in conv.errors)]
    return "\n".join(L)


def diff(conv: Conversion) -> str:
    """Every line that changes, file by file."""
    L: list = []
    for e in conv.edits:
        name = _hub._relpath(e.path, conv.path.parent)
        L += ["", *difflib.unified_diff((e.before or "").splitlines(), e.after.splitlines(),
                                        name if e.before is not None else "(new)", name, lineterm="", n=2)]
    return "\n".join(L)
