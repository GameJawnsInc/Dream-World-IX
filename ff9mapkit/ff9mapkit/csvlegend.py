"""Read Memoria's stock data tables whichever engine release wrote them.

Memoria v2026.11.09 reshaped ten of the tables it ships under ``StreamingAssets/Data``. Nothing moved on disk and
no column changed position, but three things a kit reader leaned on did:

  * **legend names.** ``Dexterity`` became ``Speed``, ``P.Def`` became ``PhysicalDefence``, ``statusIndex`` became
    ``AddStatus``, and so on. Every kit reader finds a column by its legend name.
  * **grouped legends.** ``Weapon;Armlet;...;Usable`` became ``TypeMask(Weapon; Armlet; ...; Usable)``: the group's
    label rides on its first member and a ``)`` on its last. One name (``UseCondition``) is listed with NO cell
    behind it unless its ``#! IncludeUseCondition`` option is on, which would shift every later name by one.
  * **element and status cells.** Under ``#! UseElementList`` an element column is a ``Fire(0), Ice(1)`` list of
    element INDICES, where it used to be a bitmask byte; ``#! UseStatusList`` does the same to item statuses. A
    bitmask written into a list column is read as an index: mask ``3`` (Fire+Ice) silently becomes Earth.

This module is the one place that knows both shapes. :func:`fields` turns a legend line into the names the kit has
always used (the older release's), one per data cell, and the cell codecs read and write an element or status
cell in whichever form the file's own options ask for. The file describes itself, so no engine probe is needed
and a table from either release reads the same.
"""
from __future__ import annotations

import re

# new legend name -> the name the kit keys on. A grouped member is keyed "Group.Member"; an ungrouped name by
# itself (or by the text before a balanced "(...)" suffix). Names that differ only in case need no entry: the
# battle readers lower-case, and the item tables never changed case.
ALIASES = {
    "Actions.csv": {"Display": "menuWindow", "DefaultDead": "defaultOnDead", "AnimationId": "animationId1",
                    "AddStatus": "statusIndex", "CastingTitleType": "commandTitle"},
    "BaseStats.csv": {"Speed": "Dexterity", "Spirit": "Will"},
    "Stats.csv": {"Speed": "Dexterity", "Spirit": "Will", "BonusElement": "AttackElement"},
    "Weapons.csv": {"ModelName": "Model"},
    "Armors.csv": {"PhysicalDefence": "P.Def", "PhysicalEvade": "P.Eva",
                   "MagicalDefence": "M.Def", "MagicalEvade": "M.Eva"},
    "ItemEffects.csv": {"ForDead": "Dead", "Elements": "Element"},
    "StatusData.csv": {"SPSEffect.Effect": "SPSEffect", "SPSEffect.Attach": "SPSAttach",
                       "SPSEffect.ExtraPos": "SPSExtraPos", "SHPEffect.Effect": "SHPEffect",
                       "SHPEffect.Attach": "SHPAttach", "SHPEffect.ExtraPos": "SHPExtraPos"},
    "CommandSets.csv": {"First": "Regular 1", "Second": "Regular 2", "TranceAttack": "Attack(Trance)",
                        "TranceDefend": "Defend(Trance)", "TranceFirst": "Trance 1", "TranceSecond": "Trance 2",
                        "TranceItem": "Item(Trance)", "TranceChange": "Change(Trance)"},
    "BattleParameters.csv": {"StatusBone": "StatusBones", "StatusOffsetY": "StatusOffsetsY",
                             "StatusOffsetZ": "StatusOffsetsZ", "WeaponSound": "WeaponSounds",
                             "WeaponOffsets": "WeaponOffset"},
}
# a legend name that has a cell behind it ONLY when the named ``#!`` option is on
OPTION_GATED = {"Items.csv": {"UseCondition": "IncludeUseCondition"}}

ELEMENT_LIST, STATUS_LIST = "UseElementList", "UseStatusList"
# the labels the stock tables print in an element list; the engine reads the index, the label is for people
ELEMENT_LABELS = ("Fire", "Ice", "Thunder", "Earth", "Water", "Wind", "Holy", "Shadow")


class Cols(dict):
    """A ``name -> column index`` map that also carries the ``#!`` options of the file it came from."""

    def __init__(self, mapping=(), options=()):
        super().__init__(mapping)
        self.options = frozenset(options)


def options_of(lines) -> frozenset:
    """The option NAMES out of ``#! Name`` lines (or bare names): ``#! UseElementList`` -> ``UseElementList``."""
    out = set()
    for ln in lines or ():
        s = str(ln).strip()
        if s.startswith("#!"):
            s = s[2:]
        s = s.strip()
        if s:
            out.add(s.split()[0].split(":")[0])
    return frozenset(out)


def fields(table, legend_line, options=()) -> list:
    """The kit's column names for one legend line, exactly one per data cell.

    ``table`` is the file's own name (``"Stats.csv"``); ``options`` its ``#!`` options, as lines or names. An
    unknown table, or a legend from the older release, comes back as the plain ``;``-split names."""
    aliases = ALIASES.get(table, {})
    gated = OPTION_GATED.get(table, {})
    opts = options if isinstance(options, frozenset) else options_of(options)
    out, group = [], None
    for raw in str(legend_line).strip().lstrip("#").strip().split(";"):
        f = raw.strip()
        closes = False
        if "(" in f and ")" not in f:                      # "TypeMask(Weapon": a group opens on its first member
            group, name = (p.strip() for p in f.split("(", 1))
        elif group is not None:
            closes = f.endswith(")") and "(" not in f      # "Usable)": ...and closes on its last
            name = f[:-1].strip() if closes else f
        else:
            name = f
        key = f"{group}.{name}" if group is not None else name
        if closes:
            group = None
        if gated.get(name) and gated[name] not in opts:
            continue                                       # listed in the legend, but no cell in the rows
        out.append(aliases.get(key) or aliases.get(name) or aliases.get(name.split("(")[0].strip()) or name)
    return out


def _as_list(where, option) -> bool:
    if isinstance(where, bool):
        return where
    opts = getattr(where, "options", where)
    return option in (opts if isinstance(opts, frozenset) else options_of(opts))


def _decode(cell, as_list) -> int:
    s = "" if cell is None else str(cell).strip()
    if not as_list:
        try:
            return int(s)
        except ValueError:
            return 0
    mask = 0
    for tok in s.split(","):
        tok = tok.strip()
        if not tok:
            continue
        m = re.search(r"\((\d+)\)", tok)                   # "Ice(1)": the engine reads the number, not the label
        if m:
            mask |= 1 << int(m.group(1))
        elif tok.isdigit():
            mask |= 1 << int(tok)
    return mask


def _encode(mask, as_list, labels):
    mask = int(mask)
    if not as_list:
        return mask
    return ", ".join(f"{labels[i] if i < len(labels) and labels[i] else 'Bit' + str(i)}({i})"
                     for i in range(mask.bit_length()) if mask >> i & 1)


def decode_elements(cell, where) -> int:
    """An element cell -> the 8-bit element MASK. ``where`` is the file's :class:`Cols`, its options, or a bool
    saying whether the column is a list."""
    return _decode(cell, _as_list(where, ELEMENT_LIST))


def encode_elements(mask, where):
    """An element MASK -> the cell this file expects: the mask itself, or a ``Fire(0), Ice(1)`` list (``""`` for
    none) when the file is ``#! UseElementList``."""
    return _encode(mask, _as_list(where, ELEMENT_LIST), ELEMENT_LABELS)


def decode_statuses(cell, where) -> int:
    """An item-effect status cell -> the BattleStatus MASK (a ``Name(bit)`` list under ``#! UseStatusList``)."""
    return _decode(cell, _as_list(where, STATUS_LIST))


def encode_statuses(mask, where, labels=()):
    """A BattleStatus MASK -> the cell this file expects. ``labels`` names each bit for a list cell (index = bit)."""
    return _encode(mask, _as_list(where, STATUS_LIST), labels)
