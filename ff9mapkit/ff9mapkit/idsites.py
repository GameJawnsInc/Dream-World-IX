"""THE list of member ``field.toml`` keys that hold a field id THIS campaign owns (and, below it, of those that hold the
number of a battle: :data:`BATTLE_SITES`).

Two things need this list and they were maintained separately, which is exactly how they drifted:
:mod:`ff9mapkit.reid` REWRITES these keys when a campaign moves band (those of the battles too), and
:func:`ff9mapkit.campaign.lint_campaign`'s ``(e3)`` CHECKS that each one names a member or a declared
``[[seam]]``. A key present in one table and missing from the other is the worst possible split --
``reid --apply`` strands a door at a retired id and the lint then certifies the result clean. That is
not hypothetical: ``[[platform]] warp_to`` is validated as "a field id (int)" at ``build.py:1695`` and
was in neither table.

So the table lives here, both import it, and a new id-bearing key is added in ONE place.

WHAT IS DELIBERATELY ABSENT is as load-bearing as what is present -- every one of these is a DONOR id
(the real FF9 field a member was forked from) and moving it un-forks the member:
  ``[[field]] source`` / ``[field] source_field``   the donor, the right column of ForkDonorPatch
  ``[[seam]] to_real``                              what the REAL game pointed at (donor-by-default;
                                                    it CAN name a sibling campaign's fork id inside a
                                                    journey, which is why reid reports it rather than
                                                    rewriting it in either direction)
  a ``retarget`` table's KEYS                       donor destinations standing in the donor .eb
  ``[[logic_edit]] old``                            the donor literal the edit searches for
  ``[[sps]] copy_from.field`` / ``template``        donor art/effect sources
  ``[[save_moogle]] from``                          a donor id, emitted QUOTED
"""

from __future__ import annotations

from typing import NamedTuple

SCALAR = "scalar"            # the whole value is one of OUR field ids
TABLE_VALUES = "table"       # an INLINE table {<donor real id> = <our fork id>} -- VALUES only
SECTION_VALUES = "section"   # the same table written long-form as [a.b] -- every row's VALUE is ours
NUMBERS = "numbers"          # a battle's number, or a list of them; a NAME is one of the game's own battles, not ours

# (section path, key) -> what the value MEANS. `None` as the key means "every row in this section".
OUR_ID_SITES = {
    (("field",), "id"): SCALAR,                  # the member's own identity (not a door)
    (("gateway",), "to"): SCALAR,                # declarative door           build.py:1385-1395
    (("gateway", "later"), "to"): SCALAR,        # where that door leads once a flag is set (rows inside the row)
    (("ladder",), "top_field"): SCALAR,          # navigable ladder exit      build.py:1611-1614
    (("choice", "options"), "warp"): SCALAR,     # a menu row that leads to another room (rows inside the menu)
    (("ate", "options"), "warp"): SCALAR,        # the same, in the Active Time Event menu
    (("cutscene",), "then_warp"): SCALAR,        # auto-return destination    build.py:2654
    (("platform",), "warp_to"): SCALAR,          # elevator/platform exit     build.py:1693-1695
    (("deathrules", "on_defeat"), "warp_to"): SCALAR,   # where a lost fight sends the party (battle/deathrules.py)
    # `new` is OURS but ONLY on a kind="field" row; `old` is the donor literal (logic_edit.py:115).
    # The gate is not optional: on kind="gil"/"flag_index" the same key holds an amount or a flag index,
    # and the custom id band overlaps both, so an unconditional rewrite corrupts an unrelated number.
    (("logic_edit",), "new"): SCALAR,
    (("verbatim_eb",), "retarget"): TABLE_VALUES,
    (("verbatim_eb", "retarget"), None): SECTION_VALUES,
    (("gateway_carry",), "retarget"): TABLE_VALUES,
    (("gateway_carry", "retarget"), None): SECTION_VALUES,
}

# Listed above, so reid moves them and lint checks them, but not a way from one room to another: nobody walks there. What
# asks where a room LEADS (the Map, "reachable", a door's other exits) leaves these out (:func:`ways`).
NOT_A_WAY = frozenset({(("deathrules", "on_defeat"), "warp_to")})

_LATER = (("gateway", "later"), "to")

# What each of those sites is to the player, and the key beside it that names the entrance the party arrives by (None: the
# row names none, and the party arrives by whatever entrance the last door wrote).
WAY_NAMES = {
    (("gateway",), "to"): ("door", "entrance"),
    _LATER: ("door", "entrance"),                # a row that names none keeps its door's
    (("ladder",), "top_field"): ("ladder", "top_entrance"),
    (("choice", "options"), "warp"): ("menu", "entrance"),
    (("ate", "options"), "warp"): ("menu", "entrance"),
    (("cutscene",), "then_warp"): ("scene", "then_entrance"),
    (("platform",), "warp_to"): ("lift", "warp_entrance"),
    (("gateway_carry",), "retarget"): ("door", None),
}
_GATES = ("requires_flag", "requires_flag_clear", "requires_scenario")

# Where a room names a battle, and whether that STARTS the battle: the game looks the number up when the fight loads, and
# one that no mod registers breaks off there. The other places only say something about a battle, and a number that the game
# does not have does nothing there. A value is a number, the name of one of the game's own scenes ("BSC_CA_E013"), or a list
# of these. A forked room's script names the real game's, which are all there.
BATTLE_SITES = {
    (("encounter",), "scene"): True,
    (("encounter",), "scenes"): True,
    (("cutscene", "steps"), "battle"): True,
    (("behavior", "unit", "branch", "do"), "battle"): True,
    (("siege",), "loss_battle"): True,
    (("battle_bgm",), "scene"): False,
    (("battle_patch",), "scene"): False,
}

# `[field] id` is the member's IDENTITY, not a destination: (e3) compares it to the manifest directly,
# and a door check would read it as a self-loop.
_IDENTITY = (("field",), "id")


def _rows(raw, key):
    """An array-of-tables block, defensively. A member that writes ``[gateway]`` where ``[[gateway]]``
    was meant parses as a bare dict; that shape is build.validate's to reject, and a reader that raises
    on it reports nothing at all."""
    v = raw.get(key)
    return [r for r in v if isinstance(r, dict)] if isinstance(v, list) else []


def _tables(raw, path):
    """``(label, row, the row it stands in)`` for every table a site's ``path`` names: the rows of ``[[a]]`` (or the one
    ``[a]``), and for a two-part path the rows nested in each of them (``[[gateway]] later = [{...}]``, or the same rows
    written long-form as ``[[gateway.later]]`` -- both parse to a list inside the row) or the one table nested there
    (``[deathrules] on_defeat = {...}``, or ``[deathrules.on_defeat]``)."""
    head, *rest = path
    single = raw.get(head)
    out = [(f"[[{head}]]", r, {}) for r in _rows(raw, head)]
    if isinstance(single, dict):                   # the same block written as a single [table]
        out.append((f"[{head}]", single, {}))
    for key in rest:
        out = [(f"{label} {key}", r, row) for label, row, _above in out
               for r in ([row[key]] if isinstance(row.get(key), dict) else _rows(row, key))]
    return out


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v > 0


def _destinations(raw):
    """``(label, site, destination id, row, the row it stands in)`` for every id in a member that leads somewhere.

    Excludes the member's own ``[field] id``. Excludes every donor-side key listed in the module docstring. The reid
    rewrite, the (e3) door check and the Map's connections are all driven from this table, so none can grow a blind spot
    the others do not have."""
    for site, kind in OUR_ID_SITES.items():
        if site == _IDENTITY:
            continue
        path, key = site
        if kind == SCALAR:
            for label, row, above in _tables(raw, path):
                if path[0] == "logic_edit" and row.get("kind") != "field":
                    continue                       # `new` is only a field id on a kind="field" row
                if _int(row.get(key)):
                    yield f"{label} {key}", site, int(row[key]), row, above
        elif kind == TABLE_VALUES:
            for _label, row, _above in _tables(raw, path):
                rt = row.get(key)
                for dk, dv in rt.items() if isinstance(rt, dict) else ():
                    if _int(dv):
                        yield f"{path[0]} retarget {dk} ->", site, int(dv), row, {}


def dest_ids(raw) -> list:
    """Every INTRA-CAMPAIGN destination id a member ``field.toml`` names, as ``(label, id, is it a way out)``: False for the
    :data:`NOT_A_WAY` sites, which must name a real room like any other but lead nobody through a door."""
    return [(label, dest, site not in NOT_A_WAY) for label, site, dest, _row, _above in _destinations(raw)]


class Named(NamedTuple):
    """A battle that a room names."""
    where: str                   # "[encounter] scene"
    scene: int
    starts: bool                 # the room can start it there


def battles(raw) -> list:
    """Every :class:`Named` battle in a room's tables. A value that is no number and no name is the room's own check's to
    report."""
    from . import catalog
    out = []
    for (path, key), starts in BATTLE_SITES.items():
        for label, row, _above in _tables(raw, path):
            said = row.get(key)
            for v in said if isinstance(said, list) else [] if said is None else [said]:
                try:
                    out.append(Named(f"{label} {key}", catalog.resolve_scene(v), starts))
                except ValueError:
                    continue
    return out


class Way(NamedTuple):
    """A way out of a room, as the room's own files say it."""
    what: str                    # "door", "ladder", "menu", "scene", "lift", or "script" (a forked room's own warp)
    dest: int                    # the field id it leads to
    entrance: "int | None"       # the entrance the party arrives by; None = it names none
    gated: bool                  # it needs a story flag


def ways(raw) -> list:
    """Every :class:`Way` out of a member that names the field it leads to."""
    out = []
    for _label, site, dest, row, above in _destinations(raw):
        if site in NOT_A_WAY:
            continue
        what, key = WAY_NAMES.get(site, ("script", None))
        ent = row.get(key, above.get(key) if site == _LATER else None) if key else None
        if not isinstance(ent, int) or isinstance(ent, bool):
            # a [[gateway]] always writes one; a `later` row does not say while its door has no `to` (its scene.toml
            # half is not written yet)
            ent = 0 if what == "door" and key and (site != _LATER or "to" in above) else None
        out.append(Way(what, dest, ent, site == _LATER or any(k in r for r in (row, above) for k in _GATES)))
    return out
