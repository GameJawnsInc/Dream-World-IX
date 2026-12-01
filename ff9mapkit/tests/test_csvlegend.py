"""The kit reads Memoria's stock data tables the same way whichever release wrote them (``csvlegend``).

Memoria v2026.11.09 renamed legend columns, grouped some under a label, listed one column that has no cell, and
turned element / status cells from bitmasks into index lists. The legend lines below are the engine's own column
headers in both shapes; every data row is invented for the test. Each test reads the SAME facts through a kit
reader from both shapes and requires the same answer, and each emitter test requires the cell form the file asks for.
"""
from __future__ import annotations

import pytest

from ff9mapkit import csvlegend, itemstats
from ff9mapkit.battle import actiondelta, battlecsv, characterdelta
from ff9mapkit.content import itemdata

OLD, NEW = "old", "new"

ITEMS = {
    OLD: "#! IncludeId\n#! IncludeAuxiliaryIds\n#! IncludeSellingPrice\n"
         "# Id;WeaponId;ArmorId;EffectId;Price;SellingPrice;GraphicsId;ColorId;Quality;BonusId;AbilityIds;Weapon;Armlet;"
         "Helmet;Armor;Accessory;Item;Gem;Usable;Order;Zidane;Vivi;Garnet;Steiner;Freya;Quina;Eiko;Amarant;Cinna;Marcus;"
         "Blank;Beatrix\n",
    NEW: "#! IncludeId\n#! IncludeAuxiliaryIds\n#! IncludeSellingPrice\n"
         "# Id;WeaponId;ArmorId;EffectId;Price;SellingPrice;GraphicsId;ColorId;Quality;BonusId;AbilityIds;"
         "TypeMask(Weapon; Armlet; Helmet; Armor; Accessory; Item; Gem; Usable);Order;UseCondition;"
         "CharacterMask(Zidane; Vivi; Garnet; Steiner; Freya; Quina; Eiko; Amarant; Cinna; Marcus; Blank; Beatrix)\n",
}
# one invented item: a weapon (type bit 0) that is also usable (bit 7); Zidane, Freya and Beatrix equip it
ITEM_ROW = "7;3;4;5;640;320;1;0;1;6;AA:9;1;0;0;0;0;0;0;1;22;1;0;0;0;1;0;0;0;0;0;0;1;# invented\n"

WEAPONS = {
    OLD: "#! IncludeHitSfx\n# Comment;Id;Category;StatusIndex;Model;ScriptId;Power;Elements;Rate;Offset1;Offset2;HitSfx\n"
         "Probe;3;1;0;GEO_PROBE;1;44;5;0;0;0;0\n",
    NEW: "#! IncludeHitSfx\n#! UseElementList\n"
         "# Comment;Id;Category;StatusIndex;ModelName;ScriptId;Power;Elements;Rate;Offset1;Offset2;HitSfx\n"
         "Probe;3;1;0;GEO_PROBE;1;44;Fire(0), Thunder(2);0;0;0;0\n",
}
ARMORS = {
    OLD: "# Comment;Id;P.Def;P.Eva;M.Def;M.Eva\nProbe;4;11;12;13;14\n",
    NEW: "# Comment;Id;PhysicalDefence;PhysicalEvade;MagicalDefence;MagicalEvade\nProbe;4;11;12;13;14\n",
}
STATS = {
    OLD: "# Comment;Id;Dexterity;Strength;Magic;Will;AttackElement;GuardElement;AbsorbElement;HalfElement;WeakElement\n"
         "Probe # x;6;1;2;3;4;2;0;128;0;9\n",
    NEW: "#! UseElementList\n"
         "# Comment;Id;Speed;Strength;Magic;Spirit;BonusElement;GuardElement;AbsorbElement;HalfElement;WeakElement\n"
         "Probe # x;6;1;2;3;4;Ice(1);;Shadow(7);;Fire(0), Earth(3)\n",
}
EFFECTS = {
    OLD: "#! IncludeId\n# Id;Targets;DefaultAlly;Display;AnimationId;Dead;DefaultDead;ScriptId;Power;Rate;Element;Status\n"
         "5;0;1;1;17;1;1;72;30;0;16;264\n",
    NEW: "#! IncludeId\n#! UseStatusList\n#! UseElementList\n"
         "# Id;Targets;DefaultAlly;Display;AnimationId;ForDead;DefaultDead;ScriptId;Power;Rate;Elements;Status\n"
         "5;0;1;1;17;1;1;72;30;0;Water(4);Silence(3), Death(8)\n",
}
ACTIONS = {
    OLD: "#! IncludeCastingTitleType\n"
         "# Comment;id;menuWindow;targets;defaultAlly;forDead;defaultOnDead;defaultCamera;animationId1;animationId2;"
         "scriptId;power;elements;rate;category;statusIndex;mp;type;commandTitle\n"
         "Probe;19;None(0);ManyAny(3);0;0;1;0;157;158;11;40;6;75;71;14;6;0;255;# Probe\n",
    NEW: "#! IncludeCastingTitleType\n#! UseElementList\n"
         "# Comment;Id;Display;Targets;DefaultAlly;ForDead;DefaultDead;DefaultCamera;AnimationId;AnimationId2;"
         "ScriptId;Power;Elements;Rate;Category;AddStatus;MP;Type;CastingTitleType\n"
         "Probe;19;None(0);ManyAny(3);0;0;1;0;157;158;11;40;Ice(1), Thunder(2);75;71;14;6;0;255;# Probe\n",
}
BASESTATS = {
    OLD: "# Comment;Id;Dexterity;Strength;Magic;Will;Gems\nProbe;0;21;22;23;24;18\n",
    NEW: "# Comment;Id;Speed;Strength;Magic;Spirit;Gems\nProbe;0;21;22;23;24;18\n",
}


def _write(tmp_path, shape, name, text):
    d = tmp_path / shape
    d.mkdir(exist_ok=True)
    p = d / name
    p.write_text(text, encoding="utf-8")
    return p


# ---- the legend ------------------------------------------------------------------------------------------------------
def test_a_grouped_legend_names_one_column_per_cell():
    old = csvlegend.fields("Items.csv", ITEMS[OLD].splitlines()[3], ITEMS[OLD].splitlines()[:3])
    new = csvlegend.fields("Items.csv", ITEMS[NEW].splitlines()[3], ITEMS[NEW].splitlines()[:3])
    assert new == old
    assert len(new) == len(ITEM_ROW.split(";")) - 1          # one name per cell; the last cell is the `# comment`


def test_the_column_with_no_cell_counts_only_when_its_option_is_on():
    legend = ITEMS[NEW].splitlines()[3]
    off = csvlegend.fields("Items.csv", legend, [])
    on = csvlegend.fields("Items.csv", legend, ["#! IncludeUseCondition"])
    assert "UseCondition" not in off and "UseCondition" in on
    assert on.index("Zidane") == off.index("Zidane") + 1     # the shift the kit used to suffer on every item


def test_a_status_group_keeps_its_prefix():
    new = csvlegend.fields("StatusData.csv", "# Comment;Id;SPSEffect(Effect; Attach; ExtraPos);"
                                             "SHPEffect(Effect; Attach; ExtraPos);GlowEffect(ColorKind; ColorPriority; ColorBase)")
    assert new == ["Comment", "Id", "SPSEffect", "SPSAttach", "SPSExtraPos", "SHPEffect", "SHPAttach", "SHPExtraPos",
                   "ColorKind", "ColorPriority", "ColorBase"]


def test_an_unknown_table_and_an_older_legend_pass_through():
    assert csvlegend.fields("Mystery.csv", "# Comment;Id;Speed;Priority(unused)") == ["Comment", "Id", "Speed", "Priority(unused)"]
    assert csvlegend.fields("Stats.csv", STATS[OLD].splitlines()[0]) == \
        ["Comment", "Id", "Dexterity", "Strength", "Magic", "Will", "AttackElement", "GuardElement", "AbsorbElement",
         "HalfElement", "WeakElement"]


def test_the_same_name_is_not_aliased_across_tables():
    # `Elements` is ItemEffects.csv's renamed `Element`, but it is Weapons.csv's own, unchanged column name
    assert "Element" in csvlegend.fields("ItemEffects.csv", EFFECTS[NEW].splitlines()[3])
    assert "Elements" in csvlegend.fields("Weapons.csv", WEAPONS[NEW].splitlines()[2])


# ---- the cells -------------------------------------------------------------------------------------------------------
def test_element_cells_round_trip_in_both_forms():
    for mask in (0, 1, 5, 0x81, 0xFF):
        assert csvlegend.decode_elements(csvlegend.encode_elements(mask, True), True) == mask
        assert csvlegend.decode_elements(csvlegend.encode_elements(mask, False), False) == mask
    assert csvlegend.encode_elements(5, True) == "Fire(0), Thunder(2)"
    assert csvlegend.encode_elements(0, True) == ""
    assert csvlegend.encode_elements(5, False) == 5


def test_a_list_cell_is_read_by_index_not_by_label():
    # the engine parses the number in the parentheses; the label is for people (the stock tables print "Shadow")
    assert csvlegend.decode_elements("Whatever(7), 0", True) == 0x81
    assert csvlegend.decode_statuses("Silence(3), Death(8)", True) == (1 << 3) | (1 << 8)


def test_the_bug_this_prevents():
    # a bitmask written into a list column is an INDEX to the engine: mask 3 (Fire+Ice) would read as Earth
    assert csvlegend.decode_elements("3", True) == 1 << 3
    assert csvlegend.decode_elements(csvlegend.encode_elements(3, True), True) == 3


# ---- the readers: the same facts out of both shapes ----------------------------------------------------------------
def _item(tmp_path, shape):
    ic, ir = itemstats._read_csv(_write(tmp_path, shape, "Items.csv", ITEMS[shape] + ITEM_ROW))
    wc, wr = itemstats._read_csv(_write(tmp_path, shape, "Weapons.csv", WEAPONS[shape]))
    ac, ar = itemstats._read_csv(_write(tmp_path, shape, "Armors.csv", ARMORS[shape]))
    sc, sr = itemstats._read_csv(_write(tmp_path, shape, "Stats.csv", STATS[shape]))
    ec, er = itemstats._read_csv(_write(tmp_path, shape, "ItemEffects.csv", EFFECTS[shape]))
    by = lambda rows, cols: {itemstats._i(r, cols, "Id"): r for r in rows}        # noqa: E731
    return itemstats._build(7, ir[0], ic, by(wr, wc), wc, by(ar, ac), ac, by(sr, sc), sc, by(er, ec), ec)


def test_the_item_catalog_reads_both_shapes_alike(tmp_path):
    old, new = _item(tmp_path, OLD), _item(tmp_path, NEW)
    assert new == old
    assert old.types == ["weapon", "usable"] and old.equip == ["Zidane", "Freya", "Beatrix"]
    assert old.elements == ["Fire", "Thunder"] and old.power == 44
    assert (old.pdef, old.peva, old.mdef, old.meva) == (11, 12, 13, 14)
    assert old.bonus == {"Speed": 1, "Strength": 2, "Magic": 3, "Spirit": 4}
    assert old.affinity == {"boosts": ["Ice"], "absorb": ["Dark"], "weak to": ["Fire", "Earth"]}
    assert old.effect_elements == ["Water"] and old.effect_statuses == ["Silence", "Death"]


def test_the_action_catalog_reads_both_shapes_alike(tmp_path):
    seen = {}
    for shape in (OLD, NEW):
        cols, rows = battlecsv._read_csv(_write(tmp_path, shape, "Actions.csv", ACTIONS[shape]))
        row = rows[0]
        seen[shape] = {k: battlecsv._cell(row, cols, k) for k in ("id", "menuwindow", "defaultondead", "animationid1",
                                                                  "animationid2", "scriptid", "statusindex", "commandtitle")}
        seen[shape]["elements"] = csvlegend.decode_elements(battlecsv._cell(row, cols, "elements"), cols)
    assert seen[NEW] == seen[OLD]
    assert seen[OLD]["statusindex"] == "14" and seen[OLD]["animationid1"] == "157" and seen[OLD]["elements"] == 6


def test_base_stats_read_both_shapes_alike(tmp_path):
    cols = {s: characterdelta._read_csv(_write(tmp_path, s, "BaseStats.csv", BASESTATS[s]))[1] for s in (OLD, NEW)}
    assert cols[NEW] == cols[OLD] and {"dexterity", "will"} <= set(cols[OLD])


# ---- the emitters: each file gets the cell form it asks for --------------------------------------------------------
@pytest.mark.parametrize("shape, weapon_cell, weak_cell, effect_cell, status_cell", [
    (OLD, 3, 0x81, 16, (1 << 3) | (1 << 8)),
    (NEW, "Fire(0), Ice(1)", "Fire(0), Shadow(7)", "Water(4)", "Silence(3), Death(8)"),
])
def test_item_emitters_write_the_form_the_base_file_uses(shape, weapon_cell, weak_cell, effect_cell, status_cell):
    _h, wcols, _i, _r = itemdata.read_base_csv(WEAPONS[shape], "Weapons.csv")
    assert itemdata._edits_for({"elements": ["Fire", "Ice"]}, {"elements": "Elements"}, wcols) == {wcols["Elements"]: weapon_cell}
    _h, scols, _i, _r = itemdata.read_base_csv(STATS[shape], "Stats.csv")
    assert csvlegend.encode_elements(itemdata.encode_elements(["Fire", "Dark"]), scols) == weak_cell
    assert "AttackElement" in scols and "Dexterity" in scols
    _h, ecols, _i, _r = itemdata.read_base_csv(EFFECTS[shape], "ItemEffects.csv")
    assert csvlegend.encode_elements(itemdata.encode_elements(["Water"]), ecols) == effect_cell
    assert csvlegend.encode_statuses(itemdata.encode_statuses(["Silence", "Death"]), ecols, itemdata._STATUS_LABELS) == status_cell
    assert "Dead" in ecols and "Element" in ecols


@pytest.mark.parametrize("shape, cell", [(OLD, "3"), (NEW, "Fire(0), Ice(1)")])
def test_the_action_emitter_writes_the_form_the_base_file_uses(tmp_path, shape, cell):
    _o, _l, cols, _rows = actiondelta._read_raw(_write(tmp_path, shape, "Actions.csv", ACTIONS[shape]))
    spec = actiondelta.ACTION_FIELDS["element"]
    assert actiondelta._cell_text(actiondelta._encode_value("element", ["Fire", "Ice"], spec), spec, cols) == cell
    assert {"statusindex", "menuwindow", "animationid1", "defaultondead", "scriptid"} <= set(cols)
    # a non-element column is untouched by the form
    assert actiondelta._cell_text("40", actiondelta.ACTION_FIELDS["power"], cols) == "40"
