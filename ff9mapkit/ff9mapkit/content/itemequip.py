"""``ItemEquipPatch.txt`` -- what a custom ``[[playable]]`` character may EQUIP (DLL-free).

Stock ``Items.csv`` stores "who can equip this" as 12 fixed per-character columns, so no item ever carries the
bit of a custom ``CharacterId`` (12+). The Equip and shop screens list an item only when
``(itemData.equip & characterMask) != 0`` (``ff9feqp.cs:81-89``; a custom id's mask is ``1ul << id``,
``ff9feqp.cs:11``), so without this file a custom character keeps its starting gear and can equip nothing else.

Memoria's own channel fixes that: ``Data/Items/ItemEquipPatch.txt`` ("define equipability per character instead
of per item", ``DataResources.cs:45``). The engine applies it AFTER ``Items.csv``, from EVERY mod folder low to
high (``ff9item.2.cs:95-108``, cumulative -- a stacked folder never shadows it), one line per character:
``<id> Add <item ids...> Remove <item ids...>`` with a numeric id accepted (``ff9item.2.cs:598-631``). Lines
starting ``//`` are skipped. It is read once at launch -> a RELAUNCH applies a change.

The kit's rule: a custom character equips what its ``equip_like`` character can (default: its ``borrow``),
as the MOD leaves that character -- an ``[[item]] equippable_by`` rewrite of the donor's bit is followed --
plus ``equip_add`` minus ``equip_remove``. ``equip_like = false`` opts out (starting gear only).
"""
from __future__ import annotations

from .. import items as _items
from .. import itemstats as _itemstats


class ItemEquipError(ValueError):
    pass


def donor_items(base_equip, donor_name, item_rewrites=None) -> set:
    """The item ids ``donor_name`` (a canon ``itemstats.CHARS`` name) can equip, as the mod leaves it.

    ``base_equip`` is ``{item_id: [canon names that can equip it]}`` from the install's Items.csv;
    ``item_rewrites`` is ``{item_id: [canon names]}`` from ``[[item]] equippable_by`` (a full rewrite of that
    item's 12 bits, so it REPLACES the base set for that item)."""
    eff = dict(base_equip)
    eff.update(item_rewrites or {})
    return {iid for iid, who in eff.items() if donor_name in who}


def _resolve_items(tokens, ctx) -> list:
    out = []
    for t in tokens or []:
        try:
            out.append(_items.resolve(t))
        except ValueError as ex:
            raise ItemEquipError(f"{ctx}: {ex}")
    return out


def build_patch(specs, base_equip, item_rewrites=None) -> str:
    """``[[playable]]`` specs -> the ``ItemEquipPatch.txt`` body ("" when no character needs a line).

    Each spec carries ``id``/``name`` plus ``equip_like`` (a canon CharacterId 0-11, or ``None`` to opt out),
    ``equip_add`` and ``equip_remove`` (item names/ids). Pure: the caller supplies the base table, so this runs
    without an install in tests."""
    lines = []
    for s in specs:
        like = s.get("equip_like")
        adds = _resolve_items(s.get("equip_add"), f"[[playable]] {s['name']} equip_add")
        removes = _resolve_items(s.get("equip_remove"), f"[[playable]] {s['name']} equip_remove")
        allowed = set()
        if like is not None:
            allowed = donor_items(base_equip, _itemstats.CHARS[like], item_rewrites)
        allowed |= set(adds)
        allowed -= set(removes)
        if not allowed:
            continue
        what = f"equips like {_itemstats.CHARS[like]}" if like is not None else "explicit equip_add only"
        extra = []
        if adds:
            extra.append(f"+{len(adds)} added")
        if removes:
            extra.append(f"-{len(removes)} removed")
        lines.append(f"// ff9mapkit [[playable]] {s['name']} (CharacterId {s['id']}): {what}"
                     + (f" ({', '.join(extra)})" if extra else ""))
        lines.append(f"{s['id']} Add " + " ".join(str(i) for i in sorted(allowed)))
    if not lines:
        return ""
    head = ("// ff9mapkit -- equipment permission for custom [[playable]] characters. Read at LAUNCH, applied after\n"
            "// Items.csv from every mod folder (cumulative). Format: <CharacterId> Add <item ids> (ff9item.2.cs).\n")
    return head + "\n".join(lines) + "\n"


def base_equip_table(game=None) -> dict:
    """``{item_id: [canon names]}`` from the install's Items.csv (via :mod:`itemstats`). Raises
    :class:`ItemEquipError` when the install can't be read."""
    table = _itemstats._load(game)
    if not table:
        raise ItemEquipError("custom-character equipment needs your FF9 install to read the base Items.csv")
    return {iid: list(st.equip) for iid, st in table.items()}
