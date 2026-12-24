"""THE list of member ``field.toml`` keys that hold a field id THIS campaign owns.

Two things need this list and they were maintained separately, which is exactly how they drifted:
:mod:`ff9mapkit.reid` REWRITES these keys when a campaign moves band, and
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

SCALAR = "scalar"            # the whole value is one of OUR field ids
TABLE_VALUES = "table"       # an INLINE table {<donor real id> = <our fork id>} -- VALUES only
SECTION_VALUES = "section"   # the same table written long-form as [a.b] -- every row's VALUE is ours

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
# asks where a room LEADS (the Map, "reachable", a door's other exits) must leave these out.
NOT_A_WAY = frozenset({(("deathrules", "on_defeat"), "warp_to")})

# The ways out that are no [[gateway]]: (section path, destination key) -> (the key that names the arrival, what to call it).
ARRIVAL_KEYS = {
    (("cutscene",), "then_warp"): ("then_entrance", "scene"),
    (("choice", "options"), "warp"): ("entrance", "menu"),
    (("ate", "options"), "warp"): ("entrance", "menu"),
    (("ladder",), "top_field"): ("top_entrance", "ladder"),
    (("platform",), "warp_to"): ("warp_entrance", "lift"),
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
    """``(label, row)`` for every table a site's ``path`` names: the rows of ``[[a]]`` (or the one ``[a]``), and
    for a two-part path the rows nested in each of them (``[[gateway]] later = [{...}]``, or the same rows
    written long-form as ``[[gateway.later]]`` -- both parse to a list inside the row) or the one table nested there
    (``[deathrules] on_defeat = {...}``, or ``[deathrules.on_defeat]``)."""
    head, *rest = path
    single = raw.get(head)
    out = [(f"[[{head}]]", r) for r in _rows(raw, head)]
    if isinstance(single, dict):                   # the same block written as a single [table]
        out.append((f"[{head}]", single))
    for key in rest:
        out = [(f"{label} {key}", r) for label, row in out
               for r in ([row[key]] if isinstance(row.get(key), dict) else _rows(row, key))]
    return out


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v > 0


def dest_ids(raw) -> list:
    """Every INTRA-CAMPAIGN destination id a member ``field.toml`` names, as ``(label, id, is it a way out)``: False
    for the :data:`NOT_A_WAY` sites, which must name a real room like any other but lead nobody through a door.

    Excludes the member's own ``[field] id``. Excludes every donor-side key listed in the module
    docstring. Both the reid rewrite and the (e3) door check are driven from this, so neither can
    grow a blind spot the other does not have.
    """
    out = []
    for (path, key), kind in OUR_ID_SITES.items():
        if (path, key) == _IDENTITY:
            continue
        block = path[0]
        if kind == SCALAR:
            for label, row in _tables(raw, path):
                if block == "logic_edit" and row.get("kind") != "field":
                    continue                       # `new` is only a field id on a kind="field" row
                if _int(row.get(key)):
                    out.append((f"{label} {key}", int(row[key]), (path, key) not in NOT_A_WAY))
        elif kind == TABLE_VALUES:
            holders = _rows(raw, block)
            single = raw.get(block)
            if isinstance(single, dict):
                holders = holders + [single]
            for h in holders:
                rt = h.get(key)
                if isinstance(rt, dict):
                    for dk, dv in rt.items():
                        if _int(dv):
                            out.append((f"{block} retarget {dk} ->", int(dv), True))
    return out


def arrivals(raw) -> list:
    """``(what, destination id, entrance)`` of every scene, menu row, ladder and lift of a member that names where the party
    comes in. One that names nothing is left out: a scene or a menu row then arrives by whatever entrance the last door wrote."""
    out = []
    for (path, key), (ent_key, what) in ARRIVAL_KEYS.items():
        for _label, row in _tables(raw, path):
            ent = row.get(ent_key)
            if _int(row.get(key)) and isinstance(ent, int) and not isinstance(ent, bool):
                out.append((what, int(row[key]), ent))
    return out
