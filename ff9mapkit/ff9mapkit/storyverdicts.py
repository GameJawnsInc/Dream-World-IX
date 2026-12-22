"""A story's review: keep / rework / cut and a note on each scene, in ``story.review.toml`` beside ``story.toml``
(studies/story-editor/PLAN.md, rung 6).

The file is the review's, not the script's: the script never reads it, and editing the story leaves it alone.
Each entry names what it is about by the same key the review page uses -- a scene's, an ATE's or a path talk's
``id``, or the page's own keys for the rest ("Room HG_LIFT", "Lines that change") -- so a note made in either
place means the same thing in the other::

    [[verdict]]
    id = "S13"
    verdict = "rework"
    note = "Freya's hard line lands; Hilde's answer needs one more beat."

An entry has a verdict, a note, or both; one with neither is not written. A key a verdict does not have is said once,
as a problem, and dropped on the next write, which keeps the file as it was beside it as a ``.bak``.

The tab is not the file's only writer: whoever works on the script leaves remarks in it while the tab is open. So
the tab saves with :func:`update`, which reads the file again, keeps what changed there since the tab last saw it
(:func:`merge3`) and writes the two as one. A file that cannot be read is never written over, by any writer here. An
emptied review is an empty file; one that is gone is written whole again, as the tab's copy may be the only one left.

The review page copies its notes out as text (``- S13: rework -- the note``, under a title line); this module
writes that text (:func:`notes_text`, the Screenplay tab's Copy notes) and reads it back (:func:`parse_notes`,
its Paste notes), so notes left in a browser come into the file. Pure: no Qt; I/O only in :func:`load`,
:func:`save` and :func:`update`.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import NamedTuple

FILE_NAME = "story.review.toml"
VERDICTS = ("keep", "rework", "cut")
_KEYS = ("id", "verdict", "note")


class Problem(tuple):
    """``(level, text)`` -- the review file's own problems (the story lint's Problem has a beat ref; these
    point at the file)."""

    __slots__ = ()

    def __new__(cls, level, text):
        return super().__new__(cls, (level, text))

    @property
    def level(self):
        return self[0]

    @property
    def text(self):
        return self[1]


class Dropped(Problem):
    """Something in the file that a review cannot hold: the next write leaves it out (and keeps a copy first)."""

    __slots__ = ()


class Unread(Problem):
    """The file as a whole could not be read, so nobody knows what it holds: it is never written over."""

    __slots__ = ()

    def __new__(cls, text):
        return super().__new__(cls, "error", text)


def unread(problems) -> str:
    """Why the file as a whole could not be read, or ``""`` when it was (its problems are single entries')."""
    return next((p.text for p in problems if isinstance(p, Unread)), "")


def review_path(story_path) -> Path:
    return Path(story_path).with_name(FILE_NAME)


def entry(verdict=None, note="") -> dict:
    return {"verdict": verdict if verdict in VERDICTS else None, "note": note if isinstance(note, str) else ""}


def empty(e) -> bool:
    return not e or (not e.get("verdict") and not (e.get("note") or "").strip())


def _tidy(verdicts: dict) -> dict:
    """The entries as the file holds them: none that says nothing, and a note of blanks is no note."""
    out = {}
    for bid, e in verdicts.items():
        if not empty(e):
            note = e.get("note") or ""
            out[bid] = entry(e.get("verdict"), note if note.strip() else "")
    return out


# --------------------------------------------------------------------------- the file
def parse(text: str) -> tuple:
    """``(verdicts, problems)``: ``verdicts`` is ``{id: {"verdict", "note"}}`` in file order. Text that is no review
    at all is ``{}`` and one :class:`Unread`, which tells it from an empty review."""
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        return {}, [Unread(f"{FILE_NAME} is not valid TOML: {e}")]
    rows = raw.get("verdict", [])
    if (raw and "verdict" not in raw) or not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        return {}, [Unread(f"{FILE_NAME} is not a review: each verdict starts with [[verdict]]")]
    probs: list = [Dropped("warning", f"{FILE_NAME}: [{key}] is not part of a review (it was dropped)")
                   for key in raw if key != "verdict"]
    out: dict = {}
    for i, row in enumerate(rows, 1):
        bid = row.get("id")
        if not isinstance(bid, str) or not bid.strip():
            probs.append(Dropped("error", f"{FILE_NAME}: verdict {i} names nothing (it needs an id)"))
            continue
        for k in row:
            if k not in _KEYS:
                probs.append(Dropped("warning", f"{FILE_NAME}: {bid}: {k} is not part of a verdict (dropped)"))
        v = row.get("verdict")
        if v is not None and v not in VERDICTS:
            probs.append(Dropped("error", f"{FILE_NAME}: {bid}: verdict is one of {', '.join(VERDICTS)}"))
            v = None
        note = row.get("note", "")
        if not isinstance(note, str):
            probs.append(Dropped("error", f"{FILE_NAME}: {bid}: note must be text"))
            note = ""
        if bid in out:                            # a remark added as an entry of its own: read as one with the first
            first = out[bid]
            if v and first["verdict"] and v != first["verdict"]:
                probs.append(Dropped("warning", f"{FILE_NAME}: {bid} has two verdicts; the later one, {v}, stands"))
            else:
                probs.append(Problem("warning", f"{FILE_NAME}: {bid} has two verdicts; they were read as one"))
            v, note = v or first["verdict"], _join_notes("", first["note"], note)
        out[bid] = entry(v, note)
    return out, probs


def _read(path) -> tuple:
    """``(there, verdicts, problems)``: :func:`load`, and whether there is a file at all."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")     # -sig: a Notepad BOM is no reason to refuse a file
    except FileNotFoundError:
        return False, {}, []
    except (OSError, UnicodeDecodeError) as e:
        return True, {}, [Unread(f"{FILE_NAME} could not be read: {e}")]
    return (True, *parse(text))


def load(path) -> tuple:
    """``(verdicts, problems)`` from ``path``; no file is an empty review."""
    return _read(path)[1:]


def dumps(verdicts: dict) -> str:
    from .editor.model import _fmt_value
    from .storyfile import _multiline
    out = []
    for bid, e in verdicts.items():
        if empty(e):
            continue
        out.append("[[verdict]]")
        out.append(f"id = {_fmt_value(bid)}")
        if e.get("verdict"):
            out.append(f"verdict = {_fmt_value(e['verdict'])}")
        note = e.get("note") or ""
        if note.strip():
            out.append(f"note = {_multiline(note) if chr(10) in note else _fmt_value(note)}")
        out.append("")
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out) + "\n" if out else ""


def save(path, verdicts: dict) -> "str | None":
    """Write the review whole (the tab writes through :func:`update`, which joins it with the file's first). Refused
    (``editor.model.SaveRefused``, the file untouched) if the text would not read back as the review, or if the file
    there cannot be read. What a rewrite loses -- comments, anything a review cannot hold -- is kept first in a
    ``.bak`` (the sentence saying so is returned)."""
    from . import fsutil
    from .editor import model
    p, want = Path(path), _tidy(verdicts)
    text = dumps(want)
    if parse(text)[0] != want:
        raise model.SaveRefused(f"written out, {FILE_NAME} would not read back the same")
    problems = load(p)[1]
    if unread(problems):
        raise model.SaveRefused(unread(problems))
    kept = model.keep_commented_original(p)
    note = model.comments_kept_note(p, kept) if kept else None
    if kept is None and any(isinstance(x, Dropped) for x in problems):
        kept = fsutil.backup_copy(p, p.parent, p.name + ".bak")
        note = f"{p.name} held something a review cannot; the file as it was is kept beside it as {kept.name}."
    try:
        fsutil.atomic_write_text(p, text, encoding="utf-8", newline="\n")
    except OSError:
        model.drop_unneeded_copy(kept, p)
        raise
    return note


# --------------------------------------------------------------------------- two writers, one file
def _join_notes(seen: str, ours: str, theirs: str) -> str:
    """One note from two that were both changed since ``seen``: the tab's, less the lines the file's side took out,
    and below it the lines the file's side added. By lines, because a scene's remarks are a list with one on each: an
    answer typed behind one of them and a remark added under them both stand, and no remark is there twice."""
    was = seen.split("\n") if seen else []
    mine, file = ours.split("\n"), theirs.split("\n")
    kept = [ln for ln in mine if not ln.strip() or ln in file or ln not in was]
    added = [ln for ln in file if ln not in was and (not ln.strip() or ln not in mine)]
    return "\n".join(kept + added).strip("\n")


def merge3(seen: dict, ours: dict, theirs: dict) -> tuple:
    """The tab's review (``ours``) and the file's (``theirs``), each changed since ``seen``, as one: ``(merged,
    taken, both)``. What one side alone changed stands, a mark taken away too. A scene both changed keeps the tab's
    verdict if it was changed there, else the file's, and both notes (:func:`_join_notes`). ``taken`` lists the ids
    only the file's side changed; ``both`` maps the ids both did to the file's verdict that gave way (None: none
    did). In the file's order, then what only the tab has."""
    seen, ours, theirs = _tidy(seen), _tidy(ours), _tidy(theirs)
    merged, taken, both = {}, [], {}
    for bid in dict.fromkeys([*theirs, *seen, *ours]):
        was, mine, file = (d.get(bid) or entry() for d in (seen, ours, theirs))
        one = mine
        if mine != file and mine == was:
            one = file
            taken.append(bid)
        elif mine != file and file != was:
            v = file["verdict"] if mine["verdict"] == was["verdict"] else mine["verdict"]
            if mine["note"] == was["note"]:
                note = file["note"]
            elif file["note"] in (was["note"], mine["note"]):
                note = mine["note"]
            else:
                note = _join_notes(was["note"], mine["note"], file["note"])
            one = entry(v, note)
            both[bid] = file["verdict"] if file["verdict"] not in (None, was["verdict"], v) else None
        if not empty(one):
            merged[bid] = one
    return merged, taken, both


class Updated(NamedTuple):
    """What :func:`update` did, or :func:`taken_over` found."""
    review: dict        # the two sides as one: what the tab shows from now on
    seen: dict          # what the file holds, as read or written just now: the next update's ``seen``
    taken: list         # the ids only the file's side had changed
    both: dict          # the ids both sides had -> the file's verdict that gave way, or None
    gone: bool          # the file was no longer there: the tab's whole review was written again
    kept: str           # the sentence about a copy kept beside the file, or ""
    refused: str        # why the file was not written, or ""
    problems: list      # what is wrong with the file as it is now


def taken_over(seen: dict, theirs: dict) -> Updated:
    """The file read again by somebody with nothing of their own to save: it stands as it is, and ``taken`` lists
    what is not as it was when last ``seen``."""
    return Updated(_tidy(theirs), _tidy(theirs), merge3(seen, seen, theirs)[1], {}, False, "", "", [])


def update(path, seen: dict, ours: dict) -> Updated:
    """Save the tab's review (``ours``) into a file others write too: read it again, join the two (:func:`merge3`;
    ``seen`` is what the tab last read or wrote there) and write the result, if the file does not hold it already.
    Never raises: a file that cannot be read is left alone and a write can fail; ``refused`` says why, ``review``
    still has every mark, and it differs from ``seen`` by the ones that are not in the file yet."""
    from .editor import model
    there, theirs, problems = _read(path)
    if unread(problems):
        return Updated(_tidy(ours), _tidy(seen), [], {}, False, "", unread(problems), problems)
    merged, taken, both = merge3(seen, ours, theirs if there else seen)
    held = _tidy(theirs)
    if merged == held:
        return Updated(merged, held, taken, both, False, "", "", problems)
    try:
        kept = save(path, merged)
    except (model.SaveRefused, OSError) as e:
        return Updated(merged, held, taken, both, False, "", str(e), problems)
    return Updated(merged, dict(merged), taken, both, not there and bool(_tidy(seen)), kept or "", "", [])


# --------------------------------------------------------------------------- edits
def set_entry(verdicts: dict, bid: str, *, verdict=..., note=...) -> dict:
    """Change ``bid``'s verdict and/or note in place (``None`` / ``""`` takes it away); an entry left with
    neither is removed. Returns ``verdicts``."""
    e = dict(verdicts.get(bid) or entry())
    if verdict is not ...:
        if verdict is not None and verdict not in VERDICTS:
            raise ValueError(f"a verdict is one of {', '.join(VERDICTS)}")
        e["verdict"] = verdict
    if note is not ...:
        e["note"] = note or ""
    if empty(e):
        verdicts.pop(bid, None)
    else:
        verdicts[bid] = entry(e["verdict"], e["note"])
    return verdicts


def tally(verdicts: dict, ids) -> dict:
    """``{"keep": n, "rework": n, "cut": n, None: n}`` over ``ids`` (None: not marked yet)."""
    n = {"keep": 0, "rework": 0, "cut": 0, None: 0}
    for i in ids:
        n[(verdicts.get(i) or {}).get("verdict")] += 1
    return n


# --------------------------------------------------------------------------- the review page's text
_ROW_RE = re.compile(r"^- (?P<id>.+?): (?P<v>keep|rework|cut|note)(?: -- (?P<n>.*))?$")
_EARLIER = " (from an earlier page)"


def notes_text(title: str, verdicts: dict, order=()) -> str:
    """The notes as the review page's Copy notes writes them: ``<title> script review notes``, then one
    ``- <id>: <verdict or "note"> -- <note on one line>`` row per marked entry, ``order`` first."""
    ids = [i for i in order if i in verdicts] + [i for i in verdicts if i not in order]
    rows = []
    for i in ids:
        e = verdicts[i]
        if empty(e):
            continue
        note = " ".join((e.get("note") or "").split())
        rows.append(f"- {i}: {e.get('verdict') or 'note'}" + (f" -- {note}" if note else ""))
    return f"{title} script review notes\n" + "\n".join(rows) if rows else "No notes yet."


def parse_notes(text: str) -> dict:
    """The rows of a Copy notes text (the page's or the tab's) as verdicts; other lines are ignored."""
    out: dict = {}
    for raw in (text or "").splitlines():
        line = raw.strip()
        if line.endswith(_EARLIER):
            line = line[: -len(_EARLIER)]
        m = _ROW_RE.match(line)
        if not m:
            continue
        v = m.group("v")
        out[m.group("id").strip()] = entry(None if v == "note" else v, (m.group("n") or "").strip())
    return out


def merge(verdicts: dict, incoming: dict) -> tuple:
    """Take ``incoming`` into ``verdicts`` (in place) where it has nothing yet; where both hold something
    different, keep the file's. Returns ``(taken, kept)``: the ids taken, and the ids whose own entry stood."""
    taken, kept = [], []
    for bid, e in incoming.items():
        if empty(e):
            continue
        ours = verdicts.get(bid)
        if empty(ours):
            verdicts[bid] = entry(e.get("verdict"), e.get("note") or "")
            taken.append(bid)
        elif entry(ours.get("verdict"), ours.get("note") or "") != entry(e.get("verdict"), e.get("note") or ""):
            kept.append(bid)
    return taken, kept
