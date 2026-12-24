"""What the rows of ONE field say about each other, and where they stand on its floor.

Two read-only views the Workspace's Inspector draws from. Both take the parsed field dict (and, when
there is one, the Blender scene's positions) and touch no Qt and no game install:

* :func:`connections` -- the rows a row is tied to: an NPC and the choice it opens, a prop and the NPC
  that holds it, a story flag and everything that sets or reads it, a cutscene and its cast and marks.
  :func:`rename_refs` and :func:`dependents` walk the same list of reference sites, so a rename
  updates exactly the references the card shows, and a delete warns about exactly those.
* :func:`sketch` -- every row with a floor position or a zone, in WORLD ``(x, z)``.

Neither one JUDGES anything. A name that matches no row of this field is simply not a link (a campaign
may declare the flag in another file), so nothing here can contradict Check.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .. import flags as _flags
from . import forms, screenframe

__all__ = ["Ref", "Mark", "RENAMABLE", "row_label", "split_key", "row_named", "flag_row", "connections",
           "dependents", "rename_refs", "stray_mentions", "sketch", "bounds", "facing_vector", "facing_word",
           "floor_triangles"]


# ------------------------------------------------------------------------------------- names
def row_label(section, i, e) -> str:
    """What a list row is CALLED -- in the tree, as its form's title, and in a link to it. ONE owner,
    because there were two: the tree said "Sage" (and the breadcrumb, the tab and the Inspector after
    it) while the form titled itself with the row's storage key, "npc:0"."""
    if section == "surface":                        # no name (the build reads none): what it does
        return forms.surface_summary(e)
    if not isinstance(e, dict):                     # a malformed inline row (npc = ["x"]) still lists
        return f"#{i}"
    if section == "choice":
        return forms.choice_summary(e)
    if section == "sps":                           # effects have no name: label by template/base + id
        base = e.get("template") or (e.get("copy_from") or {}).get("sps") or "custom"
        return f"{base} ({e.get('id', '?')})"
    if section == "chest":                          # no name key: what is inside it
        return forms.chest_summary(e) or f"#{i}"
    if section == "prop":                           # the name is optional: then what it is
        return e.get("name") or e.get("prop") or f"#{i}"
    return e.get("name") or f"#{i}"


def split_key(key) -> tuple:
    """A tree key -> ``(section, index)``; a single section (``"cutscene"``) has index None."""
    section, sep, idx = str(key or "").partition(":")
    if sep and idx.lstrip("-").isdigit():
        return section, int(idx)
    return section, None


def _rows(data, section):
    """``(index, row)`` for every table row of a list section (a malformed inline row is skipped)."""
    lst = data.get(section) if isinstance(data, dict) else None
    if not isinstance(lst, list):
        return []
    return [(i, e) for i, e in enumerate(lst) if isinstance(e, dict)]


def row_named(data, section, name):
    """The index of the FIRST ``section`` row called ``name``, or None."""
    if not (isinstance(name, str) and name.strip()):
        return None
    for i, e in _rows(data, section):
        if e.get("name") == name:
            return i
    return None


def _is_index(ref) -> bool:
    if isinstance(ref, bool):
        return False
    return isinstance(ref, int) or (isinstance(ref, str) and ref.strip().lstrip("-").isdigit())


def flag_row(data, ref):
    """The index of the ``[[flag]]`` row a flag reference names -- by NAME (matched the way the build
    matches it: case and spacing do not count), or by its save bit -- or None. None is not an error: a
    raw bit nobody named in this file, or a name another file declares."""
    if ref is None or isinstance(ref, bool):
        return None
    if _is_index(ref):
        n = int(ref)
        for k, r in _rows(data, "flag"):
            if _is_index(r.get("index")) and int(r["index"]) == n:
                return k
        return None
    if isinstance(ref, str) and _flags._norm(ref):
        want = _flags._norm(ref)
        for k, r in _rows(data, "flag"):
            if isinstance(r.get("name"), str) and _flags._norm(r["name"]) == want:
                return k
    return None


# ------------------------------------------------------------------------------------- links
@dataclass(frozen=True)
class Ref:
    """One tie from a row to ANOTHER row of the same field, read from the first row's side."""
    verb: str            # the tie in the reader's words -- it leads the link: "held by", "sets"
    key: str             # the other row's tree key: "npc:2", "flag:0", or a single section ("cutscene")
    label: str           # the other row's name as the tree shows it ("" for a single section: the
    #                      shell owns those words)
    note: str = ""       # which part, when the row has several: "scene #1", "option 2"


@dataclass
class _Site:
    """One place in the file that NAMES another row: who holds it, what is written there, and how to
    write it back. The links, the rename and the delete warning all walk this ONE list, so a reference
    the Inspector shows is a reference a rename updates."""
    src: str             # the tree key of the row that holds the reference
    kind: str            # "flag" | "npc" | "target" (a movement target: a marker, else an NPC)
    value: object        # what is written there
    put: object          # put(new_value): write it back in place
    src_verb: str
    dst_verb: str
    note: str = ""
    show: bool = True    # False = a rename must follow it, but another tie already says it on the card


_GATE = {"npc": ("appears", "shows", "hides"), "prop": ("appears", "shows", "hides"),
         "chest": ("appears", "shows", "hides"), "gateway": ("opens", "opens", "closes"),
         "event": ("fires", "arms", "disarms"), "cutscene": ("plays", "plays", "stops"),
         "choice": ("is offered", "offers", "withdraws"), "journey_menu": ("is offered", "offers", "withdraws"),
         "encounter": ("random battles run", "starts random battles", "stops random battles")}
_ONCE = {"chest": ("remembers it was opened in", "remembers the opening of"),
         "cutscene": ("plays once, remembered in", "remembers the playing of"),
         "event": ("fires once, remembered in", "remembers the firing of")}
_SETS = {"gateway": ("sets on the way out", "set on the way out through"),
         "cutscene": ("sets when it ends", "set at the end of")}
_OPTION = {"requires_flag": ("an option shows when set", "when set, shows an option of"),
           "requires_flag_clear": ("an option shows when clear", "when set, hides an option of"),
           "set_flag": ("an option sets", "set by an option of")}


def _flag_verbs(section, key, part) -> tuple:
    """The two ends of a flag reference in words: ``key`` on a ``section`` row (``part`` = "" for the
    row itself, "options" / "steps" for one of its nested rows)."""
    if part == "options":
        return _OPTION.get(key, ("an option uses", "used by an option of"))
    if part == "steps":
        return ("a step sets", "set by a step of") if key == "set_flag" else ("a step uses", "used by a step of")
    when, on, off = _GATE.get(section, ("is active", "turns on", "turns off"))
    if key == "requires_flag":
        return (f"{when} when set", f"when set, {on}")
    if key == "requires_flag_clear":
        return (f"{when} when clear", f"when set, {off}")
    if key == "flag":
        return _ONCE.get(section, ("keeps its state in", "keeps the state of"))
    if key == "set_flags":
        return _SETS.get(section, ("sets", "set by"))
    return ("sets", "set by")                           # set_flag


def _coord_like(s) -> bool:
    """``"x, z"`` coordinates rather than a row's NAME (the cutscene builder takes either)."""
    parts = [p.strip() for p in str(s).split(",")]
    if len(parts) != 2:
        return False
    try:
        float(parts[0]), float(parts[1])
        return True
    except ValueError:
        return False


def _target_name(tgt):
    """A cutscene movement target that names a ROW (a marker or an NPC), or None for coordinates."""
    if not (isinstance(tgt, str) and tgt.strip()) or _coord_like(tgt):
        return None
    nm = tgt.strip()
    return nm[1:] if nm.startswith("@") else nm


def _key_put(d, k):
    return lambda v: d.__setitem__(k, v)


def _sites(data) -> list:
    """Every place in the field that names another row, as :class:`_Site`.

    The FLAG half is the build's own table, read through the build's own constants
    (``flags.resolve_project_flags``): the same sections, the same keys, the same nesting -- so the
    references a rename rewrites are exactly the ones the build would have resolved."""
    out = []

    def item_flags(section, key, item, note, part=""):
        for k in _flags._FLAG_INDEX_KEYS:
            if k in item:
                out.append(_Site(key, "flag", item[k], _key_put(item, k), *_flag_verbs(section, k, part), note))
        for k in _flags._FLAG_PAIR_KEYS:
            if isinstance(item.get(k), list) and item[k]:
                out.append(_Site(key, "flag", item[k][0], _key_put(item[k], 0),
                                 *_flag_verbs(section, k, part), note))
        sets = item.get("set_flags")
        for p in (sets if isinstance(sets, list) else []):
            if isinstance(p, dict) and "flag" in p:
                out.append(_Site(key, "flag", p["flag"], _key_put(p, "flag"),
                                 *_flag_verbs(section, "set_flags", part), note))
        for sub in ("options", "steps"):
            rows = item.get(sub)
            for j, it in enumerate(rows if isinstance(rows, list) else []):
                if isinstance(it, dict):
                    sub_note = ", ".join(x for x in (note, f"option {j + 1}" if sub == "options" else "") if x)
                    item_flags(section, key, it, sub_note, sub)

    for section in _flags._FLAG_SECTIONS:
        val = data.get(section)
        if isinstance(val, dict):                       # a single table ([cutscene], [on_entry])
            item_flags(section, section, val, "")
        elif isinstance(val, list):
            single = section == "cutscene"              # the dispatch is ONE tree row with several scenes
            for i, it in enumerate(val):
                if isinstance(it, dict):
                    item_flags(section, section if single else f"{section}:{i}", it,
                               f"scene #{i}" if single and len(val) > 1 else "")
    for gi, i, row in _flags.gateway_later_rows(data):  # a door's later destinations
        for k in _flags._LATER_FLAG_KEYS:
            if k in row:
                out.append(_Site(f"gateway:{gi}", "flag", row[k], _key_put(row, k),
                                 "leads elsewhere when set", "when set, turns", f"later #{i}"))
    startup = data.get("startup")
    sflags = startup.get("flags") if isinstance(startup, dict) else None
    for d in (sflags if isinstance(sflags, list) else []):
        if isinstance(d, dict) and "flag" in d:
            out.append(_Site("startup", "flag", d["flag"], _key_put(d, "flag"),
                             "sets on arrival", "set on arrival by"))
    playable = data.get("playable")
    if isinstance(playable, dict):
        playable = [playable]
    for i, it in enumerate(playable if isinstance(playable, list) else []):
        if isinstance(it, dict) and _flags._PLAYABLE_FLAG_KEY in it:
            out.append(_Site(f"playable:{i}", "flag", it[_flags._PLAYABLE_FLAG_KEY],
                             _key_put(it, _flags._PLAYABLE_FLAG_KEY),
                             "joins the bench when set", "when set, benches"))
    enc = data.get("encounter")                         # the random battles' story-flag switch
    for k in (_flags._ENCOUNTER_FLAG_KEYS if isinstance(enc, dict) else ()):
        if k in enc:
            out.append(_Site("encounter", "flag", enc[k], _key_put(enc, k), *_flag_verbs("encounter", k, ""), ""))

    for i, e in _rows(data, "prop"):
        if "attach_to" in e:
            out.append(_Site(f"prop:{i}", "npc", e["attach_to"], _key_put(e, "attach_to"), "held by", "holds"))
    for i, ch in _rows(data, "choice"):
        if "npc" in ch:
            out.append(_Site(f"choice:{i}", "npc", ch["npc"], _key_put(ch, "npc"),
                             "asked by talking to", "opens the choice"))
    menus = forms.all_blocks(data.get("journey_menu"))  # a hub's menu, which the build makes a [[choice]] of
    for k, m in enumerate(menus):
        n = f"menu #{k}" if len(menus) > 1 else ""
        item_flags("journey_menu", "journey_menu", m, n)
        if "npc" in m:
            out.append(_Site("journey_menu", "npc", m["npc"], _key_put(m, "npc"),
                             "asked by talking to", "opens", n))
    blocks = forms.all_blocks(data.get("cutscene"))
    for k, b in enumerate(blocks):
        n = f"scene #{k}" if len(blocks) > 1 else ""        # 0-based, like the build's own messages
        cast = b.get("actors")
        for j, a in enumerate(cast if isinstance(cast, list) else []):
            out.append(_Site("cutscene", "npc", a, _key_put(cast, j), "cast", "in the cast of", n))
        steps = b.get("steps")
        for st in (steps if isinstance(steps, list) else []):
            if not isinstance(st, dict):
                continue
            if "actor" in st:                           # the cast tie already says it; a rename still follows
                out.append(_Site("cutscene", "npc", st["actor"], _key_put(st, "actor"),
                                 "a step directs", "directed by a step of", n, show=False))
            if "follow" in st:
                out.append(_Site("cutscene", "npc", st["follow"], _key_put(st, "follow"),
                                 "a step follows", "followed in a step of", n))
            for sk in ("walk", "teleport"):
                if sk in st:
                    out.append(_Site("cutscene", "target", st[sk], _key_put(st, sk),
                                     "moves someone to", "a step moves someone here in", n))
            path = st.get("path")
            for j, tgt in enumerate(path if isinstance(path, list) else []):
                out.append(_Site("cutscene", "target", tgt, _key_put(path, j),
                                 "moves someone to", "a step moves someone here in", n))
    behavior = data.get("behavior")
    units = behavior.get("unit") if isinstance(behavior, dict) else None
    for i, u in enumerate(units if isinstance(units, list) else []):
        if not isinstance(u, dict):
            continue
        if isinstance(u.get("npcs"), list):             # a class row: the build reads `npcs` and not `npc`
            for j, nm in enumerate(u["npcs"]):
                out.append(_Site("behavior", "npc", nm, _key_put(u["npcs"], j),
                                 "drives", "driven by a unit of", f"unit {i + 1}"))
        elif "npc" in u:
            out.append(_Site("behavior", "npc", u["npc"], _key_put(u, "npc"),
                             "drives", "driven by a unit of", f"unit {i + 1}"))
    return out


def _resolve(data, site):
    """The tree key of the row a site names, or None when it names no row of this field."""
    if site.kind == "flag":
        k = flag_row(data, site.value)
        return None if k is None else f"flag:{k}"
    if site.kind == "npc":
        j = row_named(data, "npc", site.value)
        return None if j is None else f"npc:{j}"
    nm = _target_name(site.value)                       # a movement target: the build's registry is a
    if nm is None:                                      # marker first, then an NPC
        return None
    m = row_named(data, "marker", nm)
    if m is not None:
        return f"marker:{m}"
    j = row_named(data, "npc", nm)
    return None if j is None else f"npc:{j}"


def _edges(data) -> list:
    """Every tie in the field as ``(src, src_verb, dst, dst_verb, note)`` -- each read from both ends."""
    out, seen = [], set()
    for s in _sites(data):
        dst = _resolve(data, s) if s.show else None
        k = (s.src, s.src_verb, dst, s.note)
        if dst is not None and dst != s.src and k not in seen:
            seen.add(k)
            dst_verb = s.dst_verb
            if s.kind == "target" and dst.startswith("npc:"):
                dst_verb = "a step moves someone to it in"
            out.append((s.src, s.src_verb, dst, dst_verb, s.note))
    return out


def _label(data, key) -> str:
    section, idx = split_key(key)
    if idx is None:
        return ""
    lst = data.get(section)
    if isinstance(lst, list) and 0 <= idx < len(lst):
        return row_label(section, idx, lst[idx])
    return f"#{idx}"


def connections(data, key) -> list:
    """The rows of this field that ``key`` is tied to, as :class:`Ref` -- what it points at first, then
    what points at it. Empty for a row nothing refers to. Never raises on a hand-edited file."""
    if not isinstance(data, dict):
        return []
    try:
        edges = _edges(data)
    except Exception:                                   # noqa: BLE001 -- a shape nobody planned for
        return []
    out = [Ref(sv, dst, _label(data, dst), note) for (src, sv, dst, _dv, note) in edges if src == key]
    out += [Ref(dv, src, _label(data, src), note) for (src, _sv, dst, dv, note) in edges if dst == key]
    return out


# ------------------------------------------------------------------------------------- renames
RENAMABLE = ("npc", "marker", "flag")          # the kinds other rows refer to BY NAME


def _same_name(section, a, b) -> bool:
    if not (isinstance(a, str) and isinstance(b, str)):
        return False
    if section == "flag":                       # the build's rule: case and spacing do not count
        return bool(_flags._norm(a)) and _flags._norm(a) == _flags._norm(b)
    return a == b


def _names_it(data, section, name, site) -> bool:
    """Does ``site`` refer -- BY NAME -- to the ``section`` row called ``name``?"""
    v = site.value
    if section == "flag":
        return site.kind == "flag" and isinstance(v, str) and not _is_index(v) and _same_name("flag", v, name)
    if site.kind == "npc":
        return section == "npc" and v == name and name != "player"
    if site.kind == "target" and _target_name(v) == name:
        if section == "marker":
            return True
        return section == "npc" and row_named(data, "marker", name) is None    # a marker would win it
    return False


def _answers_to(data, section, name, skip=None) -> bool:
    """Is there a ``section`` row (other than index ``skip``) that references to ``name`` would reach?"""
    return any(i != skip and _same_name(section, e.get("name"), name) for i, e in _rows(data, section))


def dependents(data, key) -> list:
    """The rows that would be left naming NOTHING if ``key`` were deleted, as :class:`Ref` -- every row
    that refers to it BY NAME. A flag used by its raw save bit keeps working without its ``[[flag]]``
    row and is not listed; nor is anything when a second row carries the same name (the references
    would simply reach that one). Never raises."""
    section, idx = split_key(key)
    try:
        if section not in RENAMABLE or idx is None or not isinstance(data, dict):
            return []
        rows = dict(_rows(data, section))
        name = rows[idx].get("name") if idx in rows else None
        if not (isinstance(name, str) and name) or _answers_to(data, section, name, skip=idx):
            return []
        out, seen = [], set()
        for s in _sites(data):
            if _names_it(data, section, name, s) and s.src != key and (s.src, s.note) not in seen:
                seen.add((s.src, s.note))
                out.append(Ref(s.dst_verb, s.src, _label(data, s.src), s.note))
        return out
    except Exception:                                   # noqa: BLE001
        return []


def rename_refs(data, section, old, new) -> list:
    """The ``section`` row called ``old`` is now called ``new``: point every reference at the new name,
    in place. Returns the tree keys of the rows it changed, each once, in file order.

    It changes NOTHING (and returns ``[]``) when a name is blank, when the two are the same name to the
    build, or when another row of the section still answers to the old name -- those references still
    reach a row, and moving them would be a guess. Call it AFTER the row itself carries its new name."""
    if section not in RENAMABLE or not isinstance(data, dict):
        return []
    if not (isinstance(old, str) and old and isinstance(new, str) and new) or _same_name(section, old, new):
        return []
    if _answers_to(data, section, old):
        return []
    changed = []
    for s in _sites(data):
        if not _names_it(data, section, old, s):
            continue
        value = new
        if s.kind == "target" and isinstance(s.value, str) and s.value.strip().startswith("@"):
            value = "@" + new                            # keep the author's optional @
        s.put(value)
        if s.src not in changed:
            changed.append(s.src)
    return changed


# the sections whose every name-reference is modelled above; anything ELSE in the file is a block this
# module does not read ([behavior] routes, [[mechanism]], [[platform]], ...)
_MODELLED = frozenset({"field", "camera", "walkmesh", "layers", "scene", "player", "dialogue", "encounter",
                       "music", "party", "startup", "npc", "prop", "gateway", "event", "surface", "chest",
                       "flag", "marker", "choice", "sps", "playable", "cutscene", "journey_menu"})


def stray_mentions(data, name) -> list:
    """The top-level blocks, outside the ones this module models, that still hold ``name`` as a whole
    string value -- so a rename can SAY what it did not follow instead of implying it followed
    everything. Sorted section names; ``[]`` for a clean file."""
    if not (isinstance(data, dict) and isinstance(name, str) and name):
        return []
    wanted = {name, "@" + name}

    def holds(v) -> bool:
        if isinstance(v, str):
            return v in wanted
        if isinstance(v, dict):
            return any(holds(x) for x in v.values())
        if isinstance(v, (list, tuple)):
            return any(holds(x) for x in v)
        return False
    return sorted(k for k, v in data.items() if k not in _MODELLED and holds(v))


# ------------------------------------------------------------------------------------- the floor
@dataclass(frozen=True)
class Mark:
    """One thing with a place on the floor: a point (``xz``) or a zone outline (``poly``)."""
    key: str             # the tree row that owns it ("npc:0"; "player" for the spawn and the arrivals)
    kind: str            # npc | prop | chest | marker | sps | spawn | arrival | gateway | event | choice | surface
    label: str
    xz: tuple = None
    poly: tuple = ()
    face: int = None     # the facing byte, where the row has one
    stock: bool = False  # the donor's own (a carried [[object]]): drawn, never moved here


_POINTS = ("npc", "prop", "chest", "marker", "sps")
_SCENE_POS = ("npc", "marker")                # the sections whose `pos` a Blender scene can own
_SCENE_ZONE = ("gateway", "event")


def _pt(v):
    if isinstance(v, (list, tuple)) and len(v) >= 2:
        try:
            return (float(v[0]), float(v[1]))
        except (TypeError, ValueError):
            return None
    return None


def _poly(v, least=3):
    if not isinstance(v, (list, tuple)):
        return ()
    pts = [_pt(p) for p in v]
    if any(p is None for p in pts):
        return ()
    if len(pts) >= 2 and pts[-1] == pts[-2]:           # the doubled last corner a stored quad carries
        pts = pts[:-1]
    return tuple(pts) if len(pts) >= least else ()


def _face(v):
    return int(v) % 256 if _is_index(v) else None


def sketch(data, scene_pos=None) -> list:
    """Every row with a place on the floor, as :class:`Mark`, in WORLD ``(x, z)`` -- zones first, so a
    caller that draws in order puts the things that stand ON them on top.

    ``scene_pos`` is ``{(section, name): spatial}`` from the Blender scene beside the field (plus
    ``("player", None): {...}``); it wins per key, as it does at build time.

    A fork's carried ``[[object]]`` NPCs and props -- the donor's own, run from their own script -- are
    marked too (``stock=True``, key ``object:<i>``), where the import recorded them: no tree row edits
    them, and nothing here moves them, but an author placing beside them has to see them."""
    if not isinstance(data, dict):
        return []
    scene_pos = scene_pos or {}
    out = []
    for i, e in _rows(data, "surface"):
        poly = _poly(e.get("zone"))
        if poly:
            out.append(Mark(f"surface:{i}", "surface", row_label("surface", i, e), poly=poly))
    for section in ("gateway", "event", "choice"):
        for i, e in _rows(data, section):
            zone = e.get("zone")
            if section in _SCENE_ZONE and e.get("name") and (section, e["name"]) in scene_pos:
                zone = scene_pos[(section, e["name"])]
            poly = _poly(zone, least=4)
            if poly:
                out.append(Mark(f"{section}:{i}", section, row_label(section, i, e), poly=poly))
    for m in forms.all_blocks(data.get("journey_menu")):    # a hub's menu that opens where the player walks
        poly = _poly(m.get("zone"), least=4)
        if poly:
            out.append(Mark("journey_menu", "choice", "journey menu", poly=poly))
    player = data.get("player") if isinstance(data.get("player"), dict) else {}
    scene_player = scene_pos.get(("player", None))
    if isinstance(scene_player, dict):
        player = {**player, **scene_player}
    arrivals = player.get("arrival")
    for r in (arrivals if isinstance(arrivals, list) else []):
        p = _pt(r.get("pos")) if isinstance(r, dict) else None
        if p is not None:
            out.append(Mark("player", "arrival", f"arrival {r.get('entrance', 0)}", xz=p,
                            face=_face(r.get("face"))))
    sp = _pt(player.get("spawn"))
    if sp is not None:
        out.append(Mark("player", "spawn", "spawn", xz=sp, face=_face(player.get("face"))))
    for section in _POINTS:
        for i, e in _rows(data, section):
            pos = e.get("pos")
            if section in _SCENE_POS and e.get("name") and (section, e["name"]) in scene_pos:
                pos = scene_pos[(section, e["name"])]
            p = _pt(pos)
            if p is not None:
                out.append(Mark(f"{section}:{i}", section, row_label(section, i, e), xz=p,
                                face=_face(e.get("face"))))
    from .. import crowding                         # lazy: the one owner of where a carried object stands
    for i, row, _inst, p in crowding.carried_rows(data):
        word = "NPC" if row.get("kind") == "npc" else "prop"
        idx = row.get("donor_idx")
        out.append(Mark(f"object:{i}", row.get("kind"), f"stock {word}" + (f" {idx}" if idx is not None else ""),
                        xz=p, stock=True))
    return out


def bounds(marks, floor=()):
    """``(min_x, min_z, max_x, max_z)`` over every mark and floor triangle, or None when there is
    nothing to place."""
    xs, zs = [], []
    for m in marks:
        for p in (([m.xz] if m.xz is not None else []) + list(m.poly)):
            xs.append(p[0])
            zs.append(p[1])
    for tri in floor:
        for p in tri:
            xs.append(p[0])
            zs.append(p[1])
    if not xs:
        return None
    return (min(xs), min(zs), max(xs), max(zs))


# 0 = south, 64 = west, 128 = north, 192 = east: the game's own compass, clockwise seen from above.
# ONE vocabulary: the words and the vector live in editor.screenframe, beside the function that says
# where the same facing points ON SCREEN -- so the card, the room map and the form's compass cannot
# name one number two ways. (The old table here rounded with round(), which sends 16 to "south" and
# 48 to "west": halves went to the even neighbour. A half now always goes clockwise.)


def facing_vector(face) -> tuple:
    """A facing byte -> the unit ``(dx, dz)`` it looks along (south is -z)."""
    return screenframe.facing_vector(face)


def facing_word(face) -> str:
    """A facing byte in words, to the nearest of eight directions. WORLD directions: only on a camera
    that is not turned does south also mean "toward the viewer" -- ``screenframe.ScreenFrame`` says
    where it points on screen."""
    return screenframe.world_word(screenframe.facing_bearing(face))


def floor_triangles(walkmesh, base_dir, extra_root=None) -> list:
    """The field's floor as world ``(x, z)`` triangles, read from its ``[walkmesh]`` table: an inline
    ``quad``, or the ``obj`` / ``bgi`` file beside the field. ``[]`` when the floor is framed from the
    camera (nothing to read without solving it) or the file cannot be read -- a sketch, never an error.

    A file is read only from under ``base_dir`` (or ``extra_root``, the extract cache), the build's own
    rule for a field file's asset paths."""
    wm = walkmesh if isinstance(walkmesh, dict) else {}
    try:
        if wm.get("bgi") or wm.get("obj"):
            from ..scene import bgi                     # lazy: only a field that ships a mesh pays
            ref = wm.get("bgi") or wm.get("obj")
            base = Path(base_dir).resolve()
            p = (base / str(ref)).resolve()
            roots = [base] + ([Path(extra_root).resolve()] if extra_root else [])
            if not any(p.is_relative_to(r) for r in roots):
                return []
            if wm.get("bgi"):
                mesh = bgi.BgiWalkmesh.from_bytes(p.read_bytes())
                wv = mesh.world_verts()
                return [tuple((float(wv[v][0]), float(wv[v][2])) for v in t.vtx) for t in mesh.tris]
            verts, faces, _floors = bgi.load_obj_floors(str(p))
            return [tuple((float(verts[v][0]), float(verts[v][2])) for v in f) for f in faces]
        quad = wm.get("quad")
        if isinstance(quad, (list, tuple)) and len(quad) == 4:
            c = [(float(q[0]), float(q[-1])) for q in quad]      # [x, z], or [x, y, z]
            return [(c[0], c[1], c[2]), (c[0], c[2], c[3])]
    except Exception:                                   # noqa: BLE001
        return []
    return []
