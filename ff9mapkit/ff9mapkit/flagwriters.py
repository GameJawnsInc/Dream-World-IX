"""Who sets a story flag: a static read of the event scripts the game loads from its mod folders (editor rung C30).

A story change on the world map (the World tab's story card, engine patch s92) waits on a condition, most often a
story flag. The card can spell any flag in the safe band, but a flag nothing sets never becomes true: the change is
authored and never happens in play. This module answers the question the card needs answered before Accept -- which
loaded script sets the flag, and is there one at all.

WHAT IS READ. Every ``.eb`` the game loads from a mod folder: field, world and battle scripts, under
``StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/<kind>/<lang>/``, the folders in
``Memoria.ini``'s ``FolderNames`` order (the first folder holding a script wins, as the engine's file search does).
One copy of each script is read (the ``us`` one when there, else the first language holding it): the kit deploys the
same script logic to every language. The base game is not read: by the census that drew the safe band (``flags.py``), no stock script writes a
bit at or above ``FIRST_SAFE_FLAG``.

WHAT COUNTS AS A WRITE. A ``SET`` statement whose assignment target is a Global bit variable
(``eb.cfg.parse_set``: source 0, var type Bit/SBit) -- the census of the narrative-state work
(``research/dominance_census.py``) reads story writes the same way. A literal 1 sets the flag, a literal 0 clears it,
anything else is computed (it may set it). A byte or word write (var types Byte, Int16, Int24) covers the bits of
the bytes it writes: a literal sets or clears each of them, anything else may. A write through a computed index
(``0xD3``) is not seen, nor is the ``~`` menu, which sets a flag by hand.

THE CACHE. Reading 184 scripts takes about 5 s, so each script's writes are kept in a JSON file keyed by its path,
size and modification time; a script that has not changed is not read again.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

SCRIPT_DIR = ("StreamingAssets", "assets", "resources", "commonasset", "eventengine", "eventbinary")
KINDS = {"field": "field", "world": "world script", "battle": "battle script"}
LANG = "us"
CACHE_VERSION = 1


WORD_WIDTH = {2: 3, 3: 3, 4: 1, 5: 1, 6: 2, 7: 2}      # eb var types Int24/UInt24, SByte/Byte, Int16/UInt16 -> bytes


def script_writes(data: bytes) -> list:
    """Every Global write in one ``.eb`` that can touch a flag: ``[{"bit", "value", "entry", "tag"}]`` for a bit
    (``value`` 1, 0 or None = computed), ``[{"byte", "width", "value", "entry", "tag"}]`` for a byte or word
    (``value`` the literal, or None). Raises when the script cannot be read."""
    from .eb import EbScript
    from .eb.cfg import FieldFlow
    eb = EbScript.from_bytes(data)
    flow = FieldFlow.build(eb)
    out = []
    for (ei, fi), fl in sorted(flow.flows.items()):
        tag = eb.entries[ei].funcs[fi].tag
        for st, _blk in fl.iter_sets(eb.data):
            if st.kind != "assign" or st.source != 0 or st.index is None:
                continue
            if st.vtype in (0, 1):
                value = st.value if st.pure and st.value in (0, 1) else None
                out.append({"bit": int(st.index), "value": value, "entry": ei, "tag": tag})
            elif st.vtype in WORD_WIDTH:
                value = st.value if st.pure and st.value is not None else None
                out.append({"byte": int(st.index), "width": WORD_WIDTH[st.vtype], "value": value, "entry": ei,
                            "tag": tag})
    return out


def _value_at(w: dict, bit: int):
    """What write ``w`` leaves in ``bit``: 1, 0, None (computed), or ``...`` when it does not touch the bit."""
    if "bit" in w:
        return w["value"] if w["bit"] == bit else ...
    lo = 8 * w["byte"]
    if not lo <= bit < lo + 8 * w["width"]:
        return ...
    return None if w["value"] is None else (int(w["value"]) >> (bit - lo)) & 1


def _child(d: Path, name: str):
    """``d``'s child called ``name``, its case ignored (``Battle`` beside ``field``), or None."""
    try:
        for c in d.iterdir():
            if c.name.lower() == name.lower():
                return c
    except OSError:
        pass
    return None


def folders_of(game) -> list:
    """The mod folders the game loads, highest priority first (``Memoria.ini`` ``FolderNames``); ``[]`` without one."""
    from .deploystack import parse_folder_names
    ini = Path(game) / "Memoria.ini"
    if not ini.is_file():
        return []
    return parse_folder_names(ini.read_text(encoding="utf-8", errors="ignore"))


def loaded_scripts(game, folders=None) -> list:
    """``[{"folder", "kind", "name", "path"}]``: every script the game loads from a mod folder, the first folder holding
    a ``(kind, name)`` winning. ``name`` is the file's script name without ``EVT_`` and ``.eb.bytes``."""
    game = Path(game)
    seen, out = set(), []
    for folder in (folders_of(game) if folders is None else folders):
        base = game / folder
        for part in SCRIPT_DIR:
            base = _child(base, part) if base is not None else None
        if base is None:
            continue
        for kind in KINDS:
            kd = _child(base, kind)
            if kd is None:
                continue
            langs = sorted((c for c in kd.iterdir() if c.is_dir()), key=lambda c: (c.name.lower() != LANG, c.name))
            here = {}                                    # name -> path: the English copy first, else the first one
            for ld in langs:
                for p in sorted(ld.glob("*.eb.bytes")):
                    name = p.name[:-len(".eb.bytes")]
                    here.setdefault((name[4:] if name.upper().startswith("EVT_") else name), p)
            for name, p in sorted(here.items()):
                key = (kind, name.upper())
                if key in seen:
                    continue
                seen.add(key)
                out.append({"folder": folder, "kind": kind, "name": name, "path": str(p)})
    return out


def field_ids(game, folders=None) -> dict:
    """``{SCRIPT NAME: field id}``: the mod folders' ``FieldScene`` registrations, then stock's own names (a mod's
    override of a stock field's script keeps the stock id)."""
    from .deploystack import dictionary_ids_at
    from .extract import ID_TO_EVT
    out = {}
    for folder in (folders_of(game) if folders is None else folders):
        for fid, (kind, name) in dictionary_ids_at(Path(game) / folder).items():
            if kind == "FieldScene" and name:
                out.setdefault(name.upper(), fid)
    for fid, evt in ID_TO_EVT.items():
        out.setdefault(evt[4:].upper() if evt.upper().startswith("EVT_") else evt.upper(), fid)
    return out


def default_cache(game) -> Path:
    from .provision import cache_dir
    key = hashlib.sha1(str(Path(game).resolve()).lower().encode("utf-8")).hexdigest()[:12]
    return Path(cache_dir()) / "flag-writers" / f"{key}.json"


def scan(game, *, folders=None, cache=None) -> list:
    """Every loaded mod script with its writes: ``[{"folder", "kind", "name", "field", "path", "writes",
    "error"}]`` (``field``: the field id for a field script, else None; ``error``: why a script could not be read).
    ``cache``: a JSON path to keep the writes in between calls, or None."""
    scripts = loaded_scripts(game, folders)
    if not scripts:
        return []
    ids = field_ids(game, folders)
    old = {}
    if cache is not None and Path(cache).is_file():
        try:
            doc = json.loads(Path(cache).read_text(encoding="utf-8"))
            if doc.get("version") == CACHE_VERSION:
                old = doc.get("scripts") or {}
        except (OSError, ValueError):
            old = {}
    keep, rows, changed = {}, [], False
    for s in scripts:
        st = os.stat(s["path"])
        stamp = [st.st_size, st.st_mtime_ns]
        hit = old.get(s["path"])
        if hit is not None and hit.get("stamp") == stamp:
            writes, error = hit.get("writes") or [], hit.get("error")
        else:
            changed = True
            try:
                writes, error = script_writes(Path(s["path"]).read_bytes()), None
            except Exception as e:                       # noqa: BLE001 -- the reason is the row's
                writes, error = [], f"{type(e).__name__}: {e}"
        keep[s["path"]] = {"stamp": stamp, "writes": writes, "error": error}
        rows.append({**s, "field": ids.get(s["name"].upper()) if s["kind"] == "field" else None,
                     "writes": writes, "error": error})
    if cache is not None and (changed or set(keep) != set(old)):
        try:
            Path(cache).parent.mkdir(parents=True, exist_ok=True)
            Path(cache).write_text(json.dumps({"version": CACHE_VERSION, "scripts": keep}), encoding="utf-8")
        except OSError:
            pass                                         # a cache that cannot be written is only slower
    return rows


def label(row) -> str:
    """How a writer is named to a person: ``field 30911 (BGI1)``, ``world script WORLD11``."""
    if row["kind"] == "field" and row.get("field") is not None:
        return f"field {row['field']} ({row['name']})"
    return f"{KINDS[row['kind']]} {row['name']}"


def writers(rows, bit: int) -> list:
    """The scripts that write ``bit``: ``[{"kind", "name", "field", "folder", "label", "sets", "clears",
    "computed"}]`` (counts of write sites), setters first."""
    out = []
    for r in rows:
        vals = [(v, "byte" in w) for w in r["writes"] for v in (_value_at(w, bit),) if v is not ...]
        if not vals:
            continue
        out.append({"kind": r["kind"], "name": r["name"], "field": r.get("field"), "folder": r["folder"],
                    "label": label(r), "sets": sum(v == 1 for v, _ in vals), "clears": sum(v == 0 for v, _ in vals),
                    "computed": sum(v is None for v, _ in vals), "whole_byte": any(b for _, b in vals)})
    out.sort(key=lambda w: (not (w["sets"] or w["computed"]), w["label"]))
    return out


def set_flags(rows, lo: int, hi: int) -> dict:
    """``{bit: [writer, ...]}`` for every bit in ``[lo, hi]`` some loaded script sets (or may set: computed) AS A
    FLAG. A bit only a whole-byte write reaches is not listed: that byte is a counter or a code, not a flag."""
    bits = sorted({w["bit"] for r in rows for w in r["writes"]
                   if "bit" in w and lo <= w["bit"] <= hi and w["value"] != 0})
    return {b: [w for w in writers(rows, b) if w["sets"] or w["computed"]] for b in bits}


def describe(bit: int, ws) -> tuple:
    """``(text, state)`` for a story flag's writers: who sets it ("ok"), or that nothing does ("warn")."""
    setters = [w for w in ws if w["sets"] or w["computed"]]
    if setters:
        names = [w["label"] for w in setters]
        more = f" and {len(names) - 1} more" if len(names) > 1 else ""
        maybe = "" if setters[0]["sets"] else " (a computed write: it may)"
        byte = next((w["label"] for w in ws if w["whole_byte"]), None)
        whole = (f" It sits in a byte {byte} writes whole: that byte is not a flag of its own, so pick a flag a "
                 "field sets on its own." if byte else "")
        return f"Story flag {bit} is set by {names[0]}{maybe}{more}.{whole}", "warn" if whole else "ok"
    if ws:
        return (f"Nothing the game loads sets story flag {bit}: {ws[0]['label']} only clears it, so this never "
                "happens in play.", "warn")
    return (f"Nothing the game loads sets story flag {bit}, so this never happens in play: a field has to set it "
            "([[on_entry]], a cutscene's flag step). Show after sets it by hand to try it.", "warn")


def describe_short(bit: int, ws) -> str:
    """The same verdict in one short sentence, after one that already names the flag (the story card's verdict has
    three lines at the 150% text size): "Set by field 30911 (BGI1) and 2 more." / "Nothing the game loads sets it,
    so this never happens in play." """
    setters = [w for w in ws if w["sets"] or w["computed"]]
    if setters:
        more = f" and {len(setters) - 1} more" if len(setters) > 1 else ""
        byte = any(w["whole_byte"] for w in ws)
        return (f"Set by {setters[0]['label']}{'' if setters[0]['sets'] else ' (maybe: computed)'}{more}"
                + (", but inside a byte written whole: not a flag of its own." if byte else "."))
    if ws:
        return f"Only {ws[0]['label']} writes it, to clear it, so this never happens in play."
    return "Nothing the game loads sets it, so this never happens in play."


def report(game, bit: int, *, cache=None) -> dict:
    """The verbs' ``set_by`` record for a flag condition: ``{"flag", "writers", "text", "short", "state",
    "scripts"}``."""
    rows = scan(game, cache=cache)
    ws = writers(rows, bit)
    text, state = describe(bit, ws)
    return {"flag": bit, "writers": ws, "text": text, "short": describe_short(bit, ws), "state": state,
            "scripts": len(rows)}
