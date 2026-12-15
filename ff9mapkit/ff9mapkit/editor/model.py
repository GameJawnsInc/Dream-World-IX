"""The editor's data model: load / edit / serialize a ``field.toml`` (bpy/tk-FREE, fully testable).

The kit reads TOML with the stdlib ``tomllib`` (read-only). For writing we ship a small, schema-aware
serializer (:func:`dumps`) so the editor regenerates a clean ``field.toml`` with **zero new
dependencies** -- no ``tomli_w``/``tomlkit``. The contract that makes it safe is round-trip equality:

    tomllib.loads(dumps(d)) == d          # for every value type the field.toml schema uses

(see ``tests/test_editor_model.py``: proven on a representative doc AND every bundled example).

:class:`FieldDoc` wraps a loaded field.toml. It edits + saves the **logic** file only; a sibling
``<stem>.scene.toml`` (Blender-owned, spatial) is loaded read-only for the merged display view and is
never written, so the editor can't clobber a Blender scene. The merged view reuses the kit's own
``build._merge_scene`` so what the editor shows is exactly what ``ff9mapkit build`` will compile.

NOTE: regenerating the file drops hand-written comments (the intended audience edits via the UI, not
the text). The data always round-trips. So a save that is about to drop comments first keeps the file as
it was beside itself as ``<name>.bak`` (:func:`keep_commented_original`, shared with the Battle tab's
battle.toml save), and the writers say so; and every save checks its own text parses back to the data
before it writes (:func:`verified_dumps`), refusing with the reason when it does not.
"""

from __future__ import annotations

import datetime as _dt
import re
import tomllib
from pathlib import Path

from .. import fileformat, fsutil

# Dict values emitted INLINE as ``key = {..}`` (small value-tables, not their own [section]). ``motion`` is the
# [[prop]] computed-motion table (content/motion.py) -- one line per mover, its nested ``bob`` inline too.
_INLINE_TABLE_KEYS = frozenset({"anims", "scene", "scroll", "frame", "motion"})
# List-of-table values emitted as a multiline inline-table array ``key = [ {..}, {..} ]``.
_INLINE_AOT_KEYS = frozenset({"steps"})

# Canonical section order for readable output (unknown keys keep their insertion order, appended).
# ``surface`` sits beside the walkmesh it marks (docs/FORMAT.md documents it there).
_ROOT_ORDER = ("field", "camera", "walkmesh", "surface", "layers", "player", "npc", "gateway", "event",
               "choice", "camera_zone", "encounter", "music", "cutscene", "scene")


# --------------------------------------------------------------------------- serializer
# every other C0 control byte + DEL -- TOML basic strings forbid these unescaped.
_OTHER_CONTROL_RE = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _fmt_str(s) -> str:
    """A TOML basic-string literal with the special characters escaped."""
    s = (str(s).replace("\\", "\\\\").replace('"', '\\"')
         .replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r"))
    s = _OTHER_CONTROL_RE.sub(lambda m: f"\\u{ord(m.group()):04x}", s)
    return f'"{s}"'


_BARE_KEY_RE = re.compile(r"[A-Za-z0-9_-]+")


def _fmt_key(k) -> str:
    """One TOML key segment: bare when TOML allows it (``[A-Za-z0-9_-]+``), else a quoted basic string.
    Written bare, ``"my note"`` was invalid TOML and ``"a.b"`` came back as a nested table ``a = {b}``."""
    k = str(k)
    return k if _BARE_KEY_RE.fullmatch(k) else _fmt_str(k)


def _fmt_date(d) -> str:
    """A TOML local date, ``YYYY-MM-DD`` (the year always four digits, as TOML reads it)."""
    return f"{d.year:04d}-{d.month:02d}-{d.day:02d}"


def _fmt_time(t) -> str:
    """A TOML local time, ``HH:MM:SS`` plus the fraction when there is one, every digit of it (microseconds,
    trailing zeros dropped: ``.5`` reads back as the 500000 it was). An offset the value carries is not
    written -- TOML has no offset time -- and the write check refuses what that drops."""
    out = f"{t.hour:02d}:{t.minute:02d}:{t.second:02d}"
    return out + ("." + f"{t.microsecond:06d}".rstrip("0") if t.microsecond else "")


def _fmt_datetime(d) -> str:
    """A TOML date-time: an offset date-time with its offset (``Z`` for UTC, which ``+00:00`` reads back as
    too), or a local date-time when the value carries none. An offset TOML cannot write (seconds in it) is
    written to the minute, and the write check refuses the difference."""
    out = f"{_fmt_date(d)}T{_fmt_time(d)}"
    off = d.utcoffset()
    if off is None:
        return out
    secs = int(off.total_seconds())
    if not secs:
        return out + "Z"
    hh, mm = divmod(abs(secs) // 60, 60)
    return out + f"{'-' if secs < 0 else '+'}{hh:02d}:{mm:02d}"


def _fmt_value(v) -> str:
    """Any TOML value as an inline literal: scalar, array, or inline table (recursive). A date or time
    (``tomllib`` reads them as ``datetime`` / ``date`` / ``time``) is written as its own TOML literal."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)                       # shortest round-trip repr (Python >= 3.1)
    if isinstance(v, str):
        return _fmt_str(v)
    if isinstance(v, _dt.datetime):          # before date: a datetime IS a date in Python
        return _fmt_datetime(v)
    if isinstance(v, _dt.date):
        return _fmt_date(v)
    if isinstance(v, _dt.time):
        return _fmt_time(v)
    if isinstance(v, dict):
        return "{" + ", ".join(f"{_fmt_key(k)} = {_fmt_value(x)}" for k, x in v.items()) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_fmt_value(x) for x in v) + "]"
    raise TypeError(f"cannot serialize {type(v).__name__} to TOML: {v!r}")


def _is_aot(v) -> bool:
    """True if v is a non-empty array of tables (list of dicts)."""
    return isinstance(v, (list, tuple)) and len(v) > 0 and all(isinstance(x, dict) for x in v)


def _fmt_inline_aot(key, items) -> str:
    """A readable multiline inline-table array, e.g. cutscene ``steps``."""
    lines = [f"{_fmt_key(key)} = ["]
    for it in items:
        lines.append("  " + _fmt_value(it) + ",")
    lines.append("]")
    return "\n".join(lines)


def _ordered_items(table, root_order=_ROOT_ORDER):
    """(key, value) pairs in canonical root order first (for the top level), else insertion order."""
    keys = list(table.keys())
    if any(k in root_order for k in keys):
        rank = {k: i for i, k in enumerate(root_order)}
        keys.sort(key=lambda k: (rank.get(k, len(root_order)), ))   # stable: unknown keep order
    return [(k, table[k]) for k in keys]


def _emit_table(path, table, out, *, ordered=False, inline_keys=_INLINE_TABLE_KEYS, root_order=_ROOT_ORDER):
    """Emit one table's scalars/inline values, then its sub-tables / arrays-of-tables as sections."""
    items = _ordered_items(table, root_order) if ordered else list(table.items())
    deferred = []
    for k, v in items:
        if isinstance(v, dict) and k not in inline_keys:
            deferred.append((k, v, "table"))
        elif _is_aot(v) and k not in _INLINE_AOT_KEYS:
            deferred.append((k, v, "aot"))
        elif _is_aot(v) and k in _INLINE_AOT_KEYS:
            out.append(_fmt_inline_aot(k, v))
        else:
            out.append(f"{_fmt_key(k)} = {_fmt_value(v)}")
    for k, v, kind in deferred:
        sub = f"{path}.{_fmt_key(k)}" if path else _fmt_key(k)   # each segment quoted on its own
        if kind == "table":
            out.append("")
            out.append(f"[{sub}]")
            _emit_table(sub, v, out, inline_keys=inline_keys, root_order=root_order)
        else:
            for elem in v:
                out.append("")
                out.append(f"[[{sub}]]")
                _emit_table(sub, elem, out, inline_keys=inline_keys, root_order=root_order)


def dumps(data: dict, *, inline_table_keys=_INLINE_TABLE_KEYS, root_order=_ROOT_ORDER) -> str:
    """Serialize a TOML dict to text (round-trip-safe; canonical section order).

    ``inline_table_keys`` / ``root_order`` default to the field.toml schema. A document with a DIFFERENT schema
    overrides them -- e.g. a **battle.toml** passes ``inline_table_keys=frozenset()`` so its big ``[scene]``
    FORMATION table (+ ``[[scene.enemy]]`` etc.) emit as real sections, not one ``scene = {...}`` line (the
    field.toml ``scene`` is a small inline Blender-ref, a name collision), and ``root_order=("battlemap","scene")``
    to lead with the map identity."""
    out: list[str] = []
    _emit_table("", data, out, ordered=True, inline_keys=inline_table_keys, root_order=root_order)
    return "\n".join(out).strip("\n") + "\n"


def loads(text: str) -> dict:
    """Parse TOML text into a dict (thin wrapper over tomllib)."""
    return tomllib.loads(text)


# --------------------------------------------------------------------------- the write check
class SaveRefused(ValueError):
    """A save's text would not read back as the data it was made from, so nothing was written."""


def _temporal_kind(v):
    """``"datetime"``, ``"date"`` or ``"time"`` for a date/time value (a datetime first: it IS a date in
    Python), else None."""
    if isinstance(v, _dt.datetime):
        return "datetime"
    if isinstance(v, _dt.date):
        return "date"
    if isinstance(v, _dt.time):
        return "time"
    return None


def _same_temporal(want, got) -> bool:
    """The same date or time AS TOML WRITES IT: the same form (a date is never the datetime at its
    midnight), the same fields to the microsecond, and the same offset -- or none on both. Python's own
    ``==`` calls two offset date-times equal when they are the same instant, so it took ``10:00+02:00`` for
    ``08:00Z``, and a time's offset for none."""
    kind = _temporal_kind(want)
    if kind is None or kind != _temporal_kind(got):
        return False
    if kind == "date":
        return want == got
    return (want.replace(tzinfo=None) == got.replace(tzinfo=None)
            and want.utcoffset() == got.utcoffset())


def _say(v) -> str:
    """A value as a sentence names it: a date or time in its ISO form, anything else as Python writes it."""
    return v.isoformat() if _temporal_kind(v) else repr(v)


def _first_difference(want, got, path=""):
    """Where ``got`` (the text parsed back) first differs from ``want`` (the data), in words, or None when
    they are the same as the build reads them: a tuple equals the list TOML gives back, NaN equals NaN, a
    bool never equals the int it compares equal to in Python, and a date or time equals only the same form,
    fields and offset (:func:`_same_temporal`)."""
    where = path or "the file"
    if isinstance(want, dict) and isinstance(got, dict):
        for k in list(want) + [k for k in got if k not in want]:
            sub = f"{path}.{k}" if path else str(k)
            if k not in got:
                return f"'{sub}' would be missing"
            if k not in want:
                return f"'{sub}' would appear, though nothing here sets it"
            d = _first_difference(want[k], got[k], sub)
            if d:
                return d
        return None
    if isinstance(want, (list, tuple)) and isinstance(got, list):
        if len(want) != len(got):
            return f"'{where}' would hold {len(got)} entries instead of {len(want)}"
        for i, (x, y) in enumerate(zip(want, got)):
            d = _first_difference(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if isinstance(want, float) and isinstance(got, float) and want != want and got != got:
        return None                                    # NaN reads back as NaN
    if _temporal_kind(want) or _temporal_kind(got):
        if _same_temporal(want, got):
            return None
    elif isinstance(want, bool) == isinstance(got, bool) and want == got:
        return None                                    # (a container here is already unequal to a scalar)
    return f"'{where}' would read back as {_say(got)} instead of {_say(want)}"


def verified_dumps(data: dict, *, name="the file", **kw) -> str:
    """:func:`dumps`, checked before anything is written: the text, parsed back with ``tomllib``, must be
    exactly ``data``. Raises :class:`SaveRefused` naming ``name`` and the first key that would not read
    back (or the parse error). A writer calls this BEFORE it touches the file, so a refusal leaves the
    file on disk as it was."""
    text = dumps(data, **kw)
    try:
        back = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        why = f"the text it would write is not valid TOML ({e})"
    else:
        why = _first_difference(data, back)
        if why is None:
            return text
    raise SaveRefused(f"{name} was not saved, and the file on disk is unchanged: written out, it would not "
                      f"read back as what is entered here -- {why}.")


# --------------------------------------------------------------------------- comments a rewrite drops
def has_toml_comment(text: str) -> bool:
    """True when TOML ``text`` holds a comment: a ``#`` outside every string form (basic and literal, one-
    and multi-line). Pure. A writer asks it before a rewrite, because the rewrite is emitted from parsed
    data and so carries no comments at all."""
    return bool(toml_comments(text))


# Comments a REGENERATING writer puts back into a field.toml on every run -- Trace's Generate
# (imagefield.build_image_field writes each of these). A copy of them keeps nothing the author wrote: the next
# Generate writes them again. Counted as comments to keep, every Generate -> edit -> Save cycle minted one
# more copy (.bak, .bak.2, .bak.3 ...) holding only these lines, and turned the save's report into a warning.
# tests/test_toml_files_b8.py proves every comment the generator writes is matched here.
_REGENERATED_COMMENTS = (
    re.compile(r"# EXPERIMENTAL image->field \(auto-generated from .*\)"),
    re.compile(r"# computed hold: the camera settles behind the entry fade"),
    re.compile(r"# occluder anchored at floor contact \([^()]*\) -> actor-depth z"),
    re.compile(r"# ---- hand-authored content preserved by the regenerate ----"),
)


def has_hand_comment(text: str) -> bool:
    """True when TOML ``text`` holds a comment a rewrite would LOSE: any comment but the ones a regenerating
    writer puts back on its next run (:data:`_REGENERATED_COMMENTS`). What decides whether a rewrite keeps a
    copy first (:func:`keep_commented_original`)."""
    return any(not any(r.fullmatch(c) for r in _REGENERATED_COMMENTS) for c in toml_comments(text))


def toml_comments(text: str) -> list:
    """Every comment in TOML ``text``, each from its ``#`` to the end of its line (trailing blanks dropped): a
    ``#`` outside every string form (basic and literal, one- and multi-line). Pure."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "#":
            end = text.find("\n", i)
            end = n if end == -1 else end
            out.append(text[i:end].rstrip())
            i = end
            continue
        if c not in "\"'":
            i += 1
            continue
        delim = c * 3 if text.startswith(c * 3, i) else c
        i += len(delim)
        while i < n:
            if c == '"' and text[i] == "\\":               # a basic string's escape: skip the escaped char
                i += 2
                continue
            if text.startswith(delim, i):
                i += len(delim)
                if len(delim) == 3:                         # a multi-line string may close on 4 or 5 quotes
                    for _ in range(2):
                        if i < n and text[i] == c:
                            i += 1
                break
            if len(delim) == 1 and text[i] == "\n":         # a one-line string never crosses a line
                break
            i += 1
    return out


def keep_commented_original(path) -> "Path | None":
    """Copy the file at ``path`` to ``<name>.bak`` when a rewrite is about to drop its comments; the copy's
    path, or None when it holds none (or is gone / unreadable: nothing on disk to keep).

    Every writer here emits TOML from parsed data, so the first save took every comment with it -- the
    ``ff9mapkit new`` scaffold's teaching notes, battle-import's guidance. Splicing edits into the original
    text is the full fix and a large one; asking first would still lose the comments on Yes, and would put
    a question inside Save All and F9. A .bak keeps every comment and asks nothing, and a .bak is never
    overwritten (``fsutil.backup_copy``: a second commented version gets ``.bak.2``). After the rewrite
    the file holds no comments, so this copies once per commented version that is WRITTEN -- a writer whose
    write then fails hands the copy to :func:`drop_unneeded_copy`, so retrying a refused save does not pile
    up .bak, .bak.2, .bak.3 of the same bytes. Comments a regenerating writer puts back on its next run are
    not the author's and call for no copy (:func:`has_hand_comment`). Raises OSError: no copy, no write.
    Shared by the field.toml save (:meth:`FieldDoc.save`), the Battle tab's battle.toml save, Trace's
    regenerate (imagefield.build_image_field) and the Floorplan's recompose (floorplan.emit)."""
    p = Path(path)
    try:
        old = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    if not has_hand_comment(old):
        return None
    return fsutil.backup_copy(p, p.parent, p.name + ".bak")


def drop_unneeded_copy(kept, path) -> None:
    """After a FAILED write: remove the .bak :func:`keep_commented_original` just made -- but only while the
    file at ``path`` still holds those very bytes, so the comments are never left with no copy at all. The
    next save makes the copy again."""
    if kept is None:
        return
    try:
        if Path(kept).read_bytes() == Path(path).read_bytes():
            Path(kept).unlink()
    except OSError:
        pass                                           # can't tell, or can't remove: keeping a copy is safe


def comments_kept_note(path, kept, *, by="Save") -> str:
    """What a writer says after :func:`keep_commented_original` made a copy (the one wording, every writer).
    ``by`` names the action that rewrote the file: Save, or Trace's Generate, or the Floorplan's Compose."""
    return (f"{by} does not keep comments, so {Path(path).name} as it was, with its comments, "
            f"is kept beside it as {Path(kept).name}.")


# --------------------------------------------------------------------------- save guard
def _within(p: Path, base: Path) -> bool:
    """True if ``p`` is ``base`` or sits underneath it (lexical; no filesystem access)."""
    try:
        return p == base or p.is_relative_to(base)
    except ValueError:
        return False


def protected_reason(path) -> "str | None":
    """A reason string if ``path`` is a location the editor must NOT overwrite, else None.

    Guards the footgun where Save clobbers a shipped asset (e.g. the golden
    ``examples/vivi-hut/hut_int.field.toml``) or an installed package file -- both have bitten us.
    Pure + unit-testable (no Tk). Author on a copy, or scaffold a fresh project with
    ``ff9mapkit new``.
    """
    try:
        p = Path(path).resolve()
    except (OSError, ValueError):
        return None
    if any(part.lower() in ("site-packages", "dist-packages") for part in p.parts):
        return "that path is inside Python's site-packages (an installed copy of the kit)"
    pkg = Path(__file__).resolve().parents[1]          # the importable `ff9mapkit` package dir
    if _within(p, pkg):
        return "that path is inside the installed ff9mapkit package"
    if _within(p, pkg.parent / "examples"):            # bundled examples in a source checkout
        return "that is a bundled example -- edit a copy, or scaffold one with `ff9mapkit new`"
    # the repo root's own examples/ (the stolen-ember campaign) -- only in a source checkout, which the kit's
    # pyproject.toml beside the package marks; an installed kit has no repo root above it to guard
    if (pkg.parent / "pyproject.toml").is_file() and _within(p, pkg.parent.parent / "examples"):
        return "that is a bundled example -- edit a copy, or scaffold one with `ff9mapkit new`"
    return None


# --------------------------------------------------------------------------- the document
def _find_scene_path(field_path: Path, data: dict):
    """The sibling scene file for a field.toml: explicit ``[scene] file`` wins, else ``<stem>.scene.toml``
    (``<x>.field.toml`` -> ``<x>.scene.toml``). Returns a Path (may not exist) or None."""
    ref = data.get("scene", {}).get("file")
    if ref:
        return (field_path.parent / ref)
    stem = field_path.name
    stem = stem[:-len(".field.toml")] if stem.endswith(".field.toml") else field_path.stem
    return field_path.parent / f"{stem}.scene.toml"


def _disk_sig(path: Path):
    """``(mtime_ns, size)`` of the file at ``path``, or None if it cannot be stat'ed (absent/unreadable)."""
    try:
        st = Path(path).stat()
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size)


class FieldDoc:
    """An open field.toml: its raw logic ``data`` (edited + saved) + a read-only Blender ``scene``.

    Edit ``data`` (or via the section helpers), then :meth:`save`. The scene file is never written.
    :meth:`merged` is the build-accurate view (logic + scene spatial), for display/validation.

    The doc remembers the file's ``(mtime, size)`` as it was last READ or WRITTEN here, so a writer can ask
    :meth:`changed_on_disk` before it saves: a doc held open in a long session must not silently
    overwrite a hand edit made in another editor since (the app's own "Open the .toml" button invites one).
    """

    def __init__(self, path: Path, data: dict, scene_path=None, scene_data=None, scene_error=None):
        self.path = Path(path)
        self.data = data
        self.scene_path = Path(scene_path) if scene_path else None
        self.scene_data = scene_data
        # why the scene file at ``scene_path`` could not be read (its parse error), else None. The logic file
        # opens without it (``scene_data`` None) -- a broken Blender file used to stop the field opening at
        # all, under an error that did not say which file was broken (:meth:`scene_notice` says it)
        self.scene_error = scene_error
        self.last_backup = None            # the <name>.bak the last save() kept the commented original in
        self._disk_sig = None              # (mtime_ns, size) at the last load/save; None = never on disk here
        self._scene_sig = None             # (scene file, its (mtime_ns, size)) at the last scene read; None = never

    # ---- io ----
    @classmethod
    def load(cls, path) -> "FieldDoc":
        path = Path(path)
        sig = _disk_sig(path)              # stat BEFORE the read: a write landing between the two then reads
        with path.open("rb") as fh:        # as a change later (a needless reload), never as a missed one
            data = tomllib.load(fh)
        fileformat.upgrade(data, "field", where=path.name)   # a newer file is refused, not opened and resaved
        doc = cls(path, data)
        doc.reload_scene()
        doc._disk_sig = sig
        return doc

    def _scene_key(self):
        """Which scene file the build would overlay now, and its ``(mtime_ns, size)`` (None when absent)."""
        sp = _find_scene_path(self.path, self.data)
        return (str(sp) if sp else None, _disk_sig(sp) if sp else None)

    def reload_scene(self, *, only_if_moved=False) -> bool:
        """(Re-)read the scene file into ``scene_path`` / ``scene_data`` / ``scene_error``: one that does not read
        leaves ``scene_data`` None and its error in ``scene_error`` (the logic file opens anyway), and a read
        that works clears the error -- so the Workspace's Refresh (F5) stops reporting a scene file that has
        been fixed, and starts reporting one broken since the field opened. ``only_if_moved``: read only when
        the file (or which file) changed since the last read. True when it read. Never writes."""
        key = self._scene_key()            # stat BEFORE the read, as load() does for the logic file
        if only_if_moved and key == self._scene_sig:
            return False
        self._scene_sig = key
        sp = Path(key[0]) if key[0] else None
        self.scene_data = self.scene_error = None
        if sp is not None and sp.is_file():
            self.scene_path = sp
            try:
                with sp.open("rb") as fh:
                    self.scene_data = fileformat.upgrade(tomllib.load(fh), "scene", where=sp.name)
            except (OSError, ValueError) as e:     # TOMLDecodeError / a non-UTF-8 file are ValueErrors
                self.scene_error = str(e) or type(e).__name__
        else:
            self.scene_path = None
        return True

    def scene_notice(self) -> str:
        """The plain-words notice for a scene file that could not be read ('' when it read, or there is none):
        names the file and its parse error, says what is missing from the view, and that Save leaves it be."""
        if not self.scene_error or self.scene_path is None:
            return ""
        name = self.scene_path.name
        return (f"{name} could not be read, so {self.path.name} opened without it: {self.scene_error}. "
                f"What Blender placed there (positions, zones, the walkmesh) is not shown here, and the build "
                f"cannot read it either -- fix it by hand or export it from Blender again, then open the field "
                f"again (the Workspace's Refresh, F5, re-reads it). Save writes only {self.path.name} and "
                f"leaves {name} as it is.")

    @classmethod
    def new(cls, path, field_id=4003, name="MY_ROOM", area=11, text_block=None) -> "FieldDoc":
        """A fresh in-memory doc (not yet written) with a minimal [field] + a borrow camera stub.
        ``text_block=None`` (the default) writes NO key, so the build derives it from the field id and
        auto-registers it -- pinning a literal here is how a new field ends up squatting a real location."""
        data = {fileformat.KEY: fileformat.CURRENT["field"],
                "field": {"id": int(field_id), "name": str(name), "area": int(area)},
                "camera": {"borrow": "camera.bgx"}}
        if text_block is not None:
            data["field"]["text_block"] = int(text_block)
        return cls(Path(path), data)

    def save(self) -> "Path | None":
        """Write the logic file (``data``) as TOML. The scene file is never written -- an unreadable one
        (``scene_error``) included, so a save cannot replace it with a version that lost its rows.

        Refused (:class:`SaveRefused`, nothing written) when the text would not read back as ``data``. When
        the file on disk holds comments, which the rewrite drops, it is first kept beside itself as
        ``<name>.bak`` (:func:`keep_commented_original`): returns that path (also ``last_backup``), else
        None. A write that then fails takes its fresh copy back, so a retried save does not pile up copies.
        The caller says where the comments went (:func:`comments_kept_note`)."""
        self.last_backup = None
        text = verified_dumps(self.data, name=self.path.name)     # BEFORE the .bak and the write
        kept = keep_commented_original(self.path)
        try:
            fsutil.atomic_write_text(self.path, text, encoding="utf-8", newline="\n")
        except BaseException:
            drop_unneeded_copy(kept, self.path)
            raise
        self._disk_sig = _disk_sig(self.path)
        self.last_backup = kept
        return kept

    def adopt_disk(self):
        """Take the file as it is now as this doc's last-seen state, without reading it -- for a caller that
        has just established the disk holds what the doc holds (or has been told to overwrite it)."""
        self._disk_sig = _disk_sig(self.path)

    def changed_on_disk(self) -> bool:
        """True if the file is no longer what this doc last read or wrote (another editor saved it since).
        False for a doc never read from disk (``new``) and for a file that has vanished -- a save then only
        (re)creates it, so there is nothing of someone else's to overwrite."""
        if self._disk_sig is None:
            return False
        now = _disk_sig(self.path)
        return now is not None and now != self._disk_sig

    def to_text(self) -> str:
        """The TOML text that :meth:`save` would write (for previews/diffs)."""
        return dumps(self.data)

    # ---- merged (build-accurate) view ----
    def merged(self) -> dict:
        """The field overlaid with its Blender scene (spatial), exactly as ``ff9mapkit build`` sees it.
        Reuses the kit's own merge so the editor's display matches the compiler."""
        if self.scene_data is None:
            return self.data
        from .. import build                     # lazy: avoid importing the builder unless needed
        return build._merge_scene(self.data, self.scene_data)

    # ---- section helpers (operate on the editable logic ``data``) ----
    @property
    def field(self) -> dict:
        return self.data.setdefault("field", {})

    def section(self, name: str) -> dict:
        """Get-or-create a single-table section ([camera]/[encounter]/[music]/[cutscene]/...)."""
        return self.data.setdefault(name, {})

    def list_section(self, name: str) -> list:
        """Get-or-create an array-of-tables section ([[npc]]/[[gateway]]/[[event]]/...)."""
        return self.data.setdefault(name, [])

    def remove_section(self, name: str) -> None:
        self.data.pop(name, None)

    def scene_entities(self, name: str) -> dict:
        """Scene-side spatial entities of a kind, keyed by ``name`` (for showing pos/zone), {} if none."""
        if not self.scene_data:
            return {}
        return {e["name"]: e for e in self.scene_data.get(name, []) if "name" in e}
