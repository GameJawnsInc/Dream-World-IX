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

An entry has a verdict, a note, or both; one with neither is not written. The file is the tab's to write: a key
it does not know is said once, as a problem, and dropped on the next write.

The review page copies its notes out as text (``- S13: rework -- the note``, under a title line); this module
writes that text (:func:`notes_text`, the Screenplay tab's Copy notes) and reads it back (:func:`parse_notes`,
its Paste notes), so notes left in a browser come into the file. Pure: no Qt; I/O only in :func:`load` /
:func:`save`.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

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


def review_path(story_path) -> Path:
    return Path(story_path).with_name(FILE_NAME)


def entry(verdict=None, note="") -> dict:
    return {"verdict": verdict if verdict in VERDICTS else None, "note": note if isinstance(note, str) else ""}


def empty(e) -> bool:
    return not e or (not e.get("verdict") and not (e.get("note") or "").strip())


# --------------------------------------------------------------------------- the file
def parse(text: str) -> tuple:
    """``(verdicts, problems)``: ``verdicts`` is ``{id: {"verdict", "note"}}`` in file order."""
    probs: list = []
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        return {}, [Problem("error", f"{FILE_NAME} is not valid TOML: {e}")]
    out: dict = {}
    for key in raw:
        if key != "verdict":
            probs.append(Problem("warning", f"{FILE_NAME}: [{key}] is not part of a review (it was dropped)"))
    rows = raw.get("verdict", [])
    if not isinstance(rows, list):
        return {}, probs + [Problem("error", f"{FILE_NAME}: each verdict starts with [[verdict]]")]
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            continue
        bid = row.get("id")
        if not isinstance(bid, str) or not bid.strip():
            probs.append(Problem("error", f"{FILE_NAME}: verdict {i} names nothing (it needs an id)"))
            continue
        for k in row:
            if k not in _KEYS:
                probs.append(Problem("warning", f"{FILE_NAME}: {bid}: {k} is not part of a verdict (dropped)"))
        v = row.get("verdict")
        if v is not None and v not in VERDICTS:
            probs.append(Problem("error", f"{FILE_NAME}: {bid}: verdict is one of {', '.join(VERDICTS)}"))
            v = None
        note = row.get("note", "")
        if not isinstance(note, str):
            probs.append(Problem("error", f"{FILE_NAME}: {bid}: note must be text"))
            note = ""
        if bid in out:
            probs.append(Problem("warning", f"{FILE_NAME}: {bid} has two verdicts; the later one stands"))
        out[bid] = entry(v, note)
    return out, probs


def load(path) -> tuple:
    """``(verdicts, problems)`` from ``path``; no file is an empty review."""
    p = Path(path)
    if not p.is_file():
        return {}, []
    try:
        text = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return {}, [Problem("error", f"{FILE_NAME} could not be read: {e}")]
    return parse(text)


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
    """Write the review. Refused (``editor.model.SaveRefused``, the file untouched) if the text would not read back
    as the review; a file holding comments is kept first as ``.bak`` (the sentence saying so is returned)."""
    from . import fsutil
    from .editor import model
    text = dumps(verdicts)
    back, _ = parse(text)
    want = {k: entry(e.get("verdict"), e.get("note") or "") for k, e in verdicts.items() if not empty(e)}
    if back != want:
        raise model.SaveRefused(f"{FILE_NAME} was not saved: written out, it would not read back the same")
    kept = model.keep_commented_original(path)
    try:
        fsutil.atomic_write_text(path, text, encoding="utf-8", newline="\n")
    except OSError:
        model.drop_unneeded_copy(kept, path)
        raise
    return model.comments_kept_note(path, kept) if kept else None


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
