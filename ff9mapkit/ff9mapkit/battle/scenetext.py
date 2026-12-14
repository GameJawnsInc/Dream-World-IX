"""``[[scene.text]]``: rename what a forked battle scene SAYS -- its enemies, its attacks, its battle messages.

A battle scene's text is one ``<id>.mes`` per language: its entries in order, each
``[STRT=<width>,<lines>]<text>[ENDN]`` -- the enemy types' names first, then the attacks' names in the attack
table's order, then the scene's own messages (``ff9mapkit battle-scene`` and the forked ``scene/mes/us.mes`` show
them). A fork carries the donor's text verbatim, so a boss built on the Griffin's scene is called "Griffin" until
this renames entry 0.

An edit names the entry by ``index`` and gives its new ``text``: one string for every language, or a table by
language (``{ us = "...", fr = "..." }``; a language it leaves out keeps the donor's). The entry's window width is
the donor's, scaled by the two texts' measured widths (``content.text.measure``: approximate by design), and its
line count is kept. Pure bytes: no install needed."""
from __future__ import annotations

import re

from ..content import text as _text

LANGS = ("us", "uk", "fr", "gr", "es", "it", "jp")
_ENTRY = re.compile(rb"\[STRT=(\d+),(\d+)\](.*?)\[ENDN\]", re.S)


class SceneTextError(ValueError):
    pass


def entries(mes: bytes) -> list:
    """``[(width, lines, text)]`` of a battle ``.mes``, in order."""
    return [(int(m.group(1)), int(m.group(2)), m.group(3).decode("utf-8")) for m in _ENTRY.finditer(mes)]


def validate(edits, count: int | None = None) -> list:
    """Problems with a ``[[scene.text]]`` list (empty = fine). ``count`` = the donor's entry count, when known."""
    out = []
    if not isinstance(edits, list):
        return ["[[scene.text]] must be an array of tables ([[scene.text]] index = 0, text = \"...\")"]
    seen = set()
    for k, e in enumerate(edits):
        where = f"[[scene.text]] #{k}"
        if not isinstance(e, dict):
            out.append(f"{where}: not a table")
            continue
        i = e.get("index")
        if not isinstance(i, int) or isinstance(i, bool) or i < 0 or (count is not None and i >= count):
            out.append(f"{where}: index {i!r} is not an entry of this scene's text"
                       + (f" (it has {count}: 0..{count - 1})" if count is not None else ""))
        elif i in seen:
            out.append(f"{where}: entry {i} is renamed twice")
        else:
            seen.add(i)
        t = e.get("text")
        texts = list(t.values()) if isinstance(t, dict) else [t]
        if isinstance(t, dict) and (not t or any(l not in LANGS for l in t)):
            out.append(f"{where}: text by language takes the keys {', '.join(LANGS)}")
        if not texts or any(not isinstance(x, str) or not x.strip() for x in texts):
            out.append(f"{where}: text is a non-empty string, or a table of them by language")
        elif any("[" in x or "]" in x or "\n" in x for x in texts):
            out.append(f"{where}: text is one plain line (no [tags], no line breaks)")
    return out


def apply(mes: bytes, edits, lang: str) -> bytes:
    """``mes`` with each edit's entry rewritten for ``lang``. Raises :class:`SceneTextError` on a bad edit."""
    found = list(_ENTRY.finditer(mes))
    problems = validate(edits, len(found))
    if problems:
        raise SceneTextError("; ".join(problems))
    new = {}
    for e in edits:
        t = e["text"]
        t = t.get(lang) if isinstance(t, dict) else t
        if t is not None:
            new[int(e["index"])] = t
    out, last = [], 0
    for i, m in enumerate(found):
        out.append(mes[last:m.start()])
        if i in new:
            old = m.group(3).decode("utf-8")
            ow, nw = _text.measure(old), _text.measure(new[i])
            width = max(8, int(round(int(m.group(1)) * nw / ow))) if ow > 0 else int(m.group(1))
            out.append(b"[STRT=%d,%s]" % (width, m.group(2)) + new[i].encode("utf-8") + b"[ENDN]")
        else:
            out.append(m.group(0))
        last = m.end()
    out.append(mes[last:])
    return b"".join(out)
