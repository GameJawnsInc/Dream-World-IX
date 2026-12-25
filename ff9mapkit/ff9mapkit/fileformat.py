"""File-format versions for the files people author: one ``format = N`` line at the top of the file.

1.0 is a promise that a file the kit wrote keeps building. This module is where that promise is kept:

- Every authored kind has a CURRENT format number. A file with no ``format`` line is format 1, which is
  every file written before the line existed, so nothing already on disk changes meaning.
- A file in a NEWER format than this kit knows is refused, in words that say to update the kit. Without
  that, an old kit would read a new file's renamed or reshaped keys as absent and build something else
  without a word -- the worst outcome, because it looks like success.
- A file in an OLDER format is upgraded in memory by :data:`MIGRATIONS`, one step per format, before
  anything reads it. Saving it then writes the current format, or an older one that knows every key it has.

Changing a format means: bump its number in :data:`CURRENT`, add the step that upgrades the previous
format to :data:`MIGRATIONS`, and note it in docs/FORMAT.md. ``tests/test_fileformat.py`` refuses a
CURRENT with a missing step, so the bump cannot ship without its migration.

Every loader of an authored file calls :func:`upgrade` on the parsed tree, passing its own error class,
so each caller's existing ``except`` already catches a refusal.
"""

from __future__ import annotations

KEY = "format"

# The newest format of each authored kind this kit reads (and writes).
CURRENT = {
    "field": 1,       # <x>.field.toml
    "scene": 1,       # <x>.scene.toml, written by the Blender add-on
    "campaign": 2,    # campaign.toml. 2: a row can say its room's story flags (flags = N), and [[battle]] rows
    "journeys": 2,    # journeys.toml. 2: a row can say its story's number in a save (save = N)
    "story": 1,       # story.toml
    "battle": 1,      # battle.toml
}

FILE_NAME = {
    "field": "field.toml",
    "scene": "scene.toml",
    "campaign": "campaign.toml",
    "journeys": "journeys.toml",
    "story": "story.toml",
    "battle": "battle.toml",
}


def _only_new_keys(doc: dict) -> None:
    """The next format only knows more keys, and a file without them means what it meant. The number went up because of
    the other direction: an older kit would pass over the new keys and build something else."""


# MIGRATIONS[(kind, n)] upgrades a parsed tree of that kind from format n to n + 1, in place.
MIGRATIONS: "dict[tuple[str, int], object]" = {
    ("campaign", 1): _only_new_keys,
    ("journeys", 1): _only_new_keys,
}


class FileFormatError(ValueError):
    """A file whose ``format`` line this kit cannot read: newer than it knows, or not a whole number."""


def _kit_version() -> str:
    from . import __version__
    return __version__


def version(doc, kind: str, *, where=None, error=FileFormatError) -> int:
    """The format of a parsed file: its ``format`` line, or 1 when it has none. Raises ``error`` when the line is
    not a whole number of 1 or more, or names a format newer than this kit reads."""
    cur = CURRENT[kind]
    name = str(where) if where is not None else FILE_NAME[kind]
    v = doc.get(KEY, 1) if isinstance(doc, dict) else 1
    if isinstance(v, bool) or not isinstance(v, int) or v < 1:
        raise error(f"{name}: format = {v!r} is not a format number. It should be a whole number, 1 or more "
                    f"(this kit writes format = {cur}).")
    if v > cur:
        raise error(f"{name} is in {FILE_NAME[kind]} format {v}, from a newer Dream World IX. This kit "
                    f"(version {_kit_version()}) reads up to format {cur}, so it will not guess at the file: "
                    f"update the kit to open it.")
    return v


def upgrade(doc: dict, kind: str, *, where=None, error=FileFormatError) -> dict:
    """``doc`` checked by :func:`version` and brought up to the current format in place; returns it. A file that
    needed no upgrade is left exactly as read, so a file with no ``format`` line still has none."""
    v = version(doc, kind, where=where, error=error)
    if v < CURRENT[kind]:
        while v < CURRENT[kind]:
            MIGRATIONS[(kind, v)](doc)
            v += 1
        doc[KEY] = v
    return doc


def raise_line(doc, want: dict, kind: str) -> None:
    """Let a file say the current format, for it gets a key that only this one knows: in its text (``doc``, a
    :class:`ff9mapkit.tomltext.Doc`) and in ``want``, the parsed file with the same change."""
    if want.get(KEY) != CURRENT[kind]:
        want[KEY] = CURRENT[kind]
        doc.set_top(KEY, CURRENT[kind])


def stamp(kind: str, at: "int | None" = None) -> str:
    """The line a writer puts at the top of a new file of this kind. ``at`` = an older format that knows every key of
    this one file: then a kit that knows no newer format can open it too."""
    return f"{KEY} = {CURRENT[kind] if at is None else at}"
