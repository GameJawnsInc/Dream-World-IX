"""[[on_entry]] -- gated, once field-load beats (FORK_FIDELITY.md #10).

A real field's entry cutscene runs from its own .eb (so a verbatim fork carries it; NOT a C# NarrowMapList
table -- that's the camera-width table). [[on_entry]] re-authors an entry beat for a SYNTHESIZE fork (or
adds a new one): fire a narration message and/or story-state writes the moment the player ENTERS, once, but
ONLY when requires_flag / requires_scenario match -- the gating neither [startup] (unconditional) nor
[cutscene] (ungated) can express. These tests pin the
injected bytes (gates, once-block, the message lock), name/area resolution, validation, the reserved-band
lint, the flag-setter accounting, and byte-identity when the block is absent.
"""
from __future__ import annotations

import pytest

from ._playthrough import Game
from ff9mapkit.build import (BuildError, FieldProject, build_mod, validate, lint_flag_bands, lint_logic,
                             build_script, collect_text)
from ff9mapkit.config import ModLayout
from ff9mapkit.content import region, onentry, startup
from ff9mapkit.eb import EbScript

BASE = """
[field]
id = 4003
name = "ENTRYROOM"
area = 11
text_block = 1073

[camera]
pitch = 45

[walkmesh]
quad = [[-1000, -100], [1000, -100], [1000, -1000], [-1000, -1000]]

[player]
spawn = [0, -300]
"""


def _build_eb(tmp_path, toml: str) -> EbScript:
    p = tmp_path / "f.field.toml"
    p.write_text(toml, encoding="utf-8")
    assert validate(FieldProject.load(p)) == []
    out = tmp_path / "mod"
    build_mod([FieldProject.load(p)], out, mod_name="FF9CustomMap")
    return EbScript.from_bytes(ModLayout(out).eb_path("us", "EVT_ENTRYROOM.eb.bytes").read_bytes())


def _eb_parses(eb: EbScript) -> bool:
    for e in eb.entries:
        if e.empty:
            continue
        for f in e.funcs:
            list(eb.instrs(f))          # raises on a corrupt func boundary
    return True


# --------------------------------------------------------------- body builder (pure) ---

def test_on_entry_body_state_only_has_no_movement_gate():
    # a state-only beat: set scenario + a flag, gated once. NO MOVEMENT_GATE (it runs before usercontrol).
    body = onentry.on_entry_body(scenario=2700, set_flag_pairs=[(8720, 1)], once_flag=8300)
    assert region.MOVEMENT_GATE not in body
    assert region.set_var(region.GLOB_UINT16, 0, 2700) in body
    assert region.set_var(region.GLOB_BOOL, 8720, 1) in body
    assert region.set_var(region.GLOB_BOOL, 8300, 1) in body          # the once-flag is set
    # once-gate: if (!8300) { 8300 = 1; ... }
    assert region.cond_not(region.GLOB_BOOL, 8300) in body


def test_on_entry_body_message_uses_control_lock():
    from ff9mapkit.eb import opcodes
    from ff9mapkit.content import cutscene
    body = onentry.on_entry_body(message_txid=540, once_flag=8300)
    assert opcodes.DISABLE_MOVE in body and opcodes.ENABLE_MOVE in body
    assert opcodes.window_sync(1, 128, 540) in body
    # the lock-stick reorder Wait precedes DisableMove (so the lock outlives Main_Init's EnableMove)
    assert body.index(opcodes.wait(cutscene.REORDER_WAIT)) < body.index(opcodes.DISABLE_MOVE)


def test_on_entry_body_gate_precedes_once_block():
    body = onentry.on_entry_body(set_flag_pairs=[(8720, 1)], once_flag=8300, requires_scenario=2700)
    gate = onentry.scenario_gate(2700)
    assert gate in body
    assert body.index(gate) < body.index(region.cond_not(region.GLOB_BOOL, 8300))   # gate OUTSIDE once
    # a requires_flag gate is a flag_gate prologue
    body2 = onentry.on_entry_body(set_flag_pairs=[(8720, 1)], once_flag=8300, requires_flag=8513)
    assert region.flag_gate(region.GLOB_BOOL, 8513, require_set=True) in body2


def test_on_entry_no_once_flag_omits_once_block():
    body = onentry.on_entry_body(set_flag_pairs=[(8720, 1)], once_flag=None)
    assert region.cond_not(region.GLOB_BOOL, 8720) not in body        # no if(!once) wrapper
    assert region.set_var(region.GLOB_BOOL, 8720, 1) in body


def test_on_entry_body_gives_items_and_gil_once():
    # per-entry starting bag: give_item + gil, INSIDE the once-block (the per-journey scripted seed, not
    # the mod-global New-Game CSV that a whole hub shares).
    from ff9mapkit.content import event
    body = onentry.on_entry_body(item_pairs=[("Potion", 5), ("Phoenix Down", 2)], gil=150, once_flag=8300)
    assert event.give_item("Potion", 5) in body and event.give_item("Phoenix Down", 2) in body
    assert event.give_gil(150) in body
    # the gives sit INSIDE the once-gate (after the once-flag write), so they fire exactly once per save
    assert body.index(region.set_var(region.GLOB_BOOL, 8300, 1)) < body.index(event.give_item("Potion", 5))
    assert region.cond_not(region.GLOB_BOOL, 8300) in body
    # items-only (no message) -> no control-lock dance
    from ff9mapkit.eb import opcodes
    assert opcodes.DISABLE_MOVE not in body


def test_build_on_entry_items(tmp_path):
    from ff9mapkit.content import event
    toml = BASE + '\n[[on_entry]]\nitems = [["Potion", 5], ["Tent", 1]]\ngil = 200\nflag = 8720\n'
    eb = _build_eb(tmp_path, toml)
    assert event.give_item("Potion", 5) in eb.data and event.give_item("Tent", 1) in eb.data
    assert event.give_gil(200) in eb.data and _eb_parses(eb)


def test_on_entry_items_only_is_valid(tmp_path):
    # an items-only hook is a real action -> NOT "does nothing"
    p = tmp_path / "f.field.toml"
    p.write_text(BASE + '\n[[on_entry]]\nitems = [["Elixir", 1]]\nflag = 8720\n', encoding="utf-8")
    assert validate(FieldProject.load(p)) == []


def test_on_entry_items_bad_name_caught(tmp_path):
    p = tmp_path / "f.field.toml"
    p.write_text(BASE + '\n[[on_entry]]\nitems = [["Notarealitem", 1]]\nflag = 8720\n', encoding="utf-8")
    probs = validate(FieldProject.load(p))
    assert any("items" in x for x in probs)


# --------------------------------------------------------------- starting levels ---

def test_set_level_is_the_engines_level_command_then_a_full_heal():
    # SetCharacterLevel = FF 13 <argflag 0> <character: 3 bytes> <level: 3 bytes> (the engine reads both with
    # getv3), then SetHP 9999 / SetMP 999, the engine's "to maximum" values. Freya is old index 4.
    assert onentry.set_level(4, 22) == bytes.fromhex("ff 13 00 04 00 00 16 00 00" "f1 00 04 0f 27" "f2 00 04 e7 03")


def test_set_level_heals_only_the_eight_main_characters():
    # SetHP/SetMP also write a "sub character" three ids up, which need not exist past Amarant (old index 7):
    # Beatrix (8) and a custom character (12+) get the level alone.
    assert onentry.set_level(7, 30).endswith(bytes.fromhex("f2 00 07 e7 03"))
    assert onentry.set_level(8, 30) == bytes.fromhex("ff 13 00 08 00 00 1e 00 00")
    assert onentry.set_level(12, 30) == bytes.fromhex("ff 13 00 0c 00 00 1e 00 00")


def test_on_entry_body_sets_levels_inside_the_once_block():
    body = onentry.on_entry_body(level_pairs=[(4, 22), (3, 22)], once_flag=8300)
    once_write = region.set_var(region.GLOB_BOOL, 8300, 1)
    assert region.cond_not(region.GLOB_BOOL, 8300) in body
    assert body.index(once_write) < body.index(onentry.set_level(4, 22)) < body.index(onentry.set_level(3, 22))
    # nothing else changes: no levels -> the same bytes as before the key existed
    plain = onentry.on_entry_body(set_flag_pairs=[(8720, 1)], once_flag=8300)
    assert plain == onentry.on_entry_body(set_flag_pairs=[(8720, 1)], once_flag=8300, level_pairs=())
    assert bytes([0xFF, 0x13]) not in plain


LEVELS = """
[[on_entry]]
levels = { freya = 22, steiner = 24 }
flag = 8720
"""


def test_build_on_entry_levels(tmp_path):
    from ff9mapkit.eb import disasm
    eb = _build_eb(tmp_path, BASE + LEVELS)
    assert onentry.set_level(4, 22) in eb.data and onentry.set_level(3, 24) in eb.data and _eb_parses(eb)
    # and the bytes decode back as the named command with the two operands the engine will read
    found = [(i.args[0], i.args[1]) for e in eb.entries if not e.empty for f in e.funcs
             for i in eb.instrs(f) if i.op == onentry.SET_CHARACTER_LEVEL]
    assert found == [(4, 22), (3, 24)]
    assert disasm.OP_NAMES[onentry.SET_CHARACTER_LEVEL] == "SetCharacterLevel"


def _level_problems(tmp_path, block: str) -> list:
    return _problems(tmp_path, BASE + chr(10) + block)      # the file's own helper, defined below


def test_on_entry_levels_only_is_valid_and_bad_ones_are_caught(tmp_path):
    assert _level_problems(tmp_path, "[[on_entry]]\nlevels = { freya = 22 }\nflag = 8720\n") == []
    assert any("unknown party member" in x
               for x in _level_problems(tmp_path, "[[on_entry]]\nlevels = { freyja = 22 }\nflag = 8720\n"))
    assert any("whole number 1..99" in x
               for x in _level_problems(tmp_path, "[[on_entry]]\nlevels = { freya = 120 }\nflag = 8720\n"))
    assert any("whole number 1..99" in x
               for x in _level_problems(tmp_path, '[[on_entry]]\nlevels = { freya = "high" }\nflag = 8720\n'))
    assert any("must be a table" in x for x in _level_problems(tmp_path, "[[on_entry]]\nlevels = 22\nflag = 8720\n"))


def test_on_entry_levels_must_fire_once(tmp_path):
    # every entry would put a character who has levelled up back to the start
    probs = _level_problems(tmp_path, "[[on_entry]]\nlevels = { freya = 22 }\nonce = false\n")
    assert any("EVERY" in x and "levels" in x for x in probs)


# --------------------------------------------------------------- starting gear ---

def test_set_equipment_is_the_engines_equip_command():
    # SetCharacterEquipment = FF 12 <argflag 0> <character> <slot> <item>, three 3-byte operands (the engine
    # reads each with getv3). Freya is old index 4; slot 0 is the weapon; the Mythril Spear is item 32.
    assert onentry.set_equipment(4, 0, 32) == bytes.fromhex("ff 12 00 04 00 00 00 00 00 20 00 00")
    assert onentry.EQUIP_SLOTS == {"weapon": 0, "head": 1, "wrist": 2, "body": 3, "accessory": 4}


def test_on_entry_body_equips_inside_the_once_block_after_the_bag():
    from ff9mapkit.content import event
    body = onentry.on_entry_body(item_pairs=[(32, 1)], equip_triples=[(4, 0, 32), (3, 1, 136)], once_flag=8300)
    once_write = region.set_var(region.GLOB_BOOL, 8300, 1)
    # the piece is given before it is worn, so it is in the bag for the engine to take
    assert (body.index(once_write) < body.index(event.give_item(32, 1))
            < body.index(onentry.set_equipment(4, 0, 32)) < body.index(onentry.set_equipment(3, 1, 136)))
    # nothing else changes: no gear -> the same bytes as before the key existed
    plain = onentry.on_entry_body(set_flag_pairs=[(8720, 1)], once_flag=8300)
    assert plain == onentry.on_entry_body(set_flag_pairs=[(8720, 1)], once_flag=8300, equip_triples=())
    assert bytes([0xFF, 0x12]) not in plain


EQUIP = """
[[on_entry]]
equip = { freya = { weapon = "Mythril Spear", head = "Gold Helm" }, steiner = { weapon = "Mythril Sword" } }
flag = 8720
"""


def test_build_on_entry_equip(tmp_path):
    from ff9mapkit.eb import disasm
    eb = _build_eb(tmp_path, BASE + EQUIP)
    assert _eb_parses(eb)
    found = [tuple(i.args[:3]) for e in eb.entries if not e.empty for f in e.funcs
             for i in eb.instrs(f) if i.op == onentry.SET_CHARACTER_EQUIPMENT]
    assert found == [(4, 0, 32), (4, 1, 141), (3, 0, 18)]         # who, slot, item: as the engine reads them
    assert disasm.OP_NAMES[onentry.SET_CHARACTER_EQUIPMENT] == "SetCharacterEquipment"


def test_on_entry_equip_only_is_valid_and_bad_ones_are_caught(tmp_path):
    ok = '[[on_entry]]\nequip = { freya = { weapon = "Mythril Spear" } }\nflag = 8720\n'
    assert _level_problems(tmp_path, ok) == []
    bad = {
        "unknown party member": '[[on_entry]]\nequip = { freyja = { weapon = "Mythril Spear" } }\nflag = 8720\n',
        "has no slot 'hat'": '[[on_entry]]\nequip = { freya = { hat = "Gold Helm" } }\nflag = 8720\n',
        "must be a table of character": '[[on_entry]]\nequip = "Mythril Spear"\nflag = 8720\n',
        "must be a table of slot": '[[on_entry]]\nequip = { freya = "Mythril Spear" }\nflag = 8720\n',
    }
    for words, block in bad.items():
        assert any(words in x for x in _level_problems(tmp_path, block)), words
    assert any("equip" in x for x in _level_problems(
        tmp_path, '[[on_entry]]\nequip = { freya = { weapon = "No Such Spear" } }\nflag = 8720\n'))


def test_on_entry_equip_must_fire_once(tmp_path):
    # every entry would put the gear back, undoing whatever the player has changed
    probs = _level_problems(tmp_path, '[[on_entry]]\nequip = { freya = { weapon = "Mythril Spear" } }\nonce = false\n')
    assert any("EVERY" in x and "equip" in x for x in probs)


def test_on_entry_equip_must_fit_the_slot_and_the_character(tmp_path):
    # read from the install's item tables: the engine itself checks neither
    from ff9mapkit import itemstats
    if itemstats.for_id(32) is None:
        import pytest
        pytest.skip("needs the game install's item tables")
    wrong_slot = _level_problems(tmp_path, '[[on_entry]]\nequip = { freya = { head = "Mythril Spear" } }\nflag = 8720\n')
    assert any("is not a head piece" in x for x in wrong_slot)
    wrong_person = _level_problems(tmp_path, '[[on_entry]]\nequip = { freya = { weapon = "Mythril Sword" } }\nflag = 8720\n')
    assert any("freya cannot wear" in x for x in wrong_person)


# --------------------------------------------------------------- abilities known from the start ---

LANCER, REIS_WIND, MINUS_STRIKE, COVER = 117, 118, 142, 192 + 37      # AA:117, AA:118, AA:142, SA:37


def test_learn_ability_is_the_engines_command():
    # LearnAbility = F4 <argflag 0> <character: 1 byte> <ability: 1 byte>. A support ability is 192 + its number.
    assert onentry.learn_ability(4, LANCER) == bytes.fromhex("f4 00 04 75")
    assert onentry.learn_ability(3, COVER) == bytes.fromhex("f4 00 03 e5")
    from ff9mapkit.eb import disasm
    assert disasm.OP_NAMES[onentry.LEARN_ABILITY] == "LearnAbility"


@pytest.fixture
def ability_lists(tmp_path, monkeypatch):
    """An install with nothing in it but Freya's and Steiner's ability lists (a few rows of each)."""
    from ff9mapkit import abilities, config
    lists = tmp_path / "game" / "StreamingAssets" / "Data" / "Characters" / "Abilities"
    lists.mkdir(parents=True)
    (lists / "Freya.csv").write_text("# Id;AP\nAA:117;20;# Lancer\nAA:118;40;# Reis\u2019s Wind\nSA:37;30;# Cover\n",
                                     encoding="utf-8")
    (lists / "Steiner.csv").write_text("AA:142;35;# Minus Strike\nSA:37;20;# Cover\n", encoding="utf-8")
    monkeypatch.setattr(config, "find_game_path", lambda *a, **k: tmp_path / "game")
    abilities._reset_cache()
    monkeypatch.setattr(abilities, "available", lambda *a, **k: True)
    yield
    abilities._reset_cache()


LEARN = """
[[on_entry]]
learn = { freya = ["Lancer", "Reis's Wind"], steiner = ["minus strike", "Cover"] }
flag = 8720
"""


def _hook_bytes(tmp_path, monkeypatch, block: str) -> bytes:
    """The one entry beat of a room that carries ``block``, as the build writes it (no template needed)."""
    from ff9mapkit import build
    got = []
    monkeypatch.setattr(onentry, "inject_on_entries", lambda eb, hooks, **k: got.extend(hooks) or eb)
    p = tmp_path / "f.field.toml"
    p.write_text(BASE + block, encoding="utf-8")
    build._apply_on_entry(FieldProject.load(p), b"", {}, None)
    return onentry.on_entry_body(**got[0])


def test_abilities_are_named_as_the_game_names_them(tmp_path, monkeypatch, ability_lists):
    assert _problems(tmp_path, BASE + LEARN) == []
    body = _hook_bytes(tmp_path, monkeypatch, LEARN)
    want = b"".join(onentry.learn_ability(*pair)
                    for pair in ((4, LANCER), (4, REIS_WIND), (3, MINUS_STRIKE), (3, COVER)))
    assert want in body


def test_a_wrong_ability_is_caught(tmp_path, ability_lists):
    def said(value):
        return "\n".join(_level_problems(tmp_path, f"[[on_entry]]\nlearn = {value}\nflag = 8720\n"))
    assert "unknown ability 'Lancet'" in said('{ freya = ["Lancet"] }')
    assert "unknown party member" in said('{ freyja = ["Lancer"] }')
    assert "must be a list of abilities" in said('{ freya = "Lancer" }')
    assert "must be a table of character" in said('["Lancer"]')
    # a made ability has a number the command cannot hold
    assert "with [[learn]]" in said('{ freya = ["AA:192"] }')


def test_an_ability_that_somebody_cannot_have_is_noted(tmp_path, ability_lists):
    # the engine skips it without a word. A note and no error: a [[learn]] in another room may put it on the list.
    def noted(block):
        assert _level_problems(tmp_path, block) == []
        return [n for n in lint_logic(FieldProject.load(tmp_path / "f.field.toml")) if "own list" in n]
    assert noted(LEARN) == []
    (note,) = noted('[[on_entry]]\nlearn = { steiner = ["Lancer", "Cover"], freya = ["AA:117"] }\nflag = 8720\n')
    assert "'Lancer' is not on steiner's own list" in note
    assert "'AA:142' is not on freya's own list" in noted('[[on_entry]]\nlearn = { freya = ["AA:142"] }\nflag = 8720\n')[0]
    own = '\n[[learn]]\npreset = "steiner"\nability = [{ ability = "AA:117", ap = 30 }]\n'
    assert noted('[[on_entry]]\nlearn = { steiner = ["AA:117"] }\nflag = 8720\n' + own) == []


def test_a_name_needs_the_game_and_a_number_does_not(tmp_path, monkeypatch):
    from ff9mapkit import abilities
    monkeypatch.setattr(abilities, "pool_for_preset", lambda *a, **k: [])          # no install to read
    monkeypatch.setattr(abilities, "_GLOBAL_NAMES", None)
    by_number = '\n[[on_entry]]\nlearn = { freya = ["AA:117"], steiner = ["SA:37"] }\nflag = 8720\n'
    assert _problems(tmp_path, BASE + by_number) == [] == _problems(tmp_path, BASE + LEARN)   # a name: not checked
    assert onentry.learn_ability(4, LANCER) in _hook_bytes(tmp_path, monkeypatch, by_number)
    with pytest.raises(BuildError, match="learn: freya: unknown ability 'Lancer'"):
        _hook_bytes(tmp_path, monkeypatch, LEARN)
    abilities._reset_cache()


# --------------------------------------------------------------- the bag: at least this, and not that ---

POTION, HI_POTION, ETHER, JAVELIN, PARTISAN = 236, 237, 238, 31, 33


def test_top_up_gives_what_is_missing():
    body = onentry.on_entry_body(item_pairs=[("Potion", 10), ("Hi-Potion", 4)], gil=2500, top_up=True, once_flag=8300)
    new_game = Game()
    new_game.bag, new_game.gil = {POTION: 7}, 500
    new_game.run(body)
    assert (new_game.bag, new_game.gil) == ({POTION: 10, HI_POTION: 4}, 2500)
    rich = Game()                                              # somebody who comes with more keeps it
    rich.bag, rich.gil = {POTION: 40, HI_POTION: 4}, 9000
    rich.run(body)
    assert (rich.bag, rich.gil) == ({POTION: 40, HI_POTION: 4}, 9000)
    new_game.bag, new_game.gil = {}, 0                         # and once is once
    assert (new_game.run(body).bag, new_game.gil) == ({}, 0)


def test_without_top_up_the_amounts_come_on_top():
    body = onentry.on_entry_body(item_pairs=[("Potion", 10)], gil=2500, once_flag=8300)
    g = Game()
    g.bag, g.gil = {POTION: 7}, 500
    assert (g.run(body).bag, g.gil) == ({POTION: 17}, 3000)
    assert body == onentry.on_entry_body(item_pairs=[("Potion", 10)], gil=2500, once_flag=8300, top_up=False,
                                         learn_pairs=(), take_pairs=())


def test_a_purse_can_be_larger_than_a_short_number():
    for want in (32767, 32768, 65536, onentry.GIL_MAX):
        g = Game()
        g.gil = 500
        assert g.run(onentry.on_entry_body(gil=want, top_up=True)).gil == want


def test_what_the_new_gear_replaced_can_leave_the_bag():
    # Freya comes with the game's own Javelin: the Partisan sends it into the bag, and remove_items takes it out
    g = Game()
    g.gear[4], g.bag = [JAVELIN, 255, 255, 255, 255], {ETHER: 2}
    g.run(onentry.on_entry_body(equip_triples=[(4, 0, PARTISAN)], take_pairs=[("Javelin", 1), ("Ether", 5)], once_flag=8300))
    assert g.gear[4][0] == PARTISAN and g.bag == {}            # as many as there are: 5 Ethers asked for, 2 taken


BAG = """
[[on_entry]]
items = [["Potion", 10], "Tent"]
gil = 2500
top_up = true
remove_items = [["Ether", 2], "Javelin"]
flag = 8720
"""


def test_the_bag_is_built_as_it_is_written(tmp_path, monkeypatch):
    assert _problems(tmp_path, BASE + BAG) == []
    g = Game()
    g.bag, g.gil = {POTION: 7, ETHER: 3, JAVELIN: 1}, 500
    g.run(_hook_bytes(tmp_path, monkeypatch, BAG))
    assert g.bag == {POTION: 10, 253: 1, ETHER: 1} and g.gil == 2500 and g.flags(8720) == [1]


def test_a_bag_that_cannot_be_meant_is_caught(tmp_path):
    def said(*lines):
        return "\n".join(_level_problems(tmp_path, "[[on_entry]]\nflag = 8720\n" + "\n".join(lines) + "\n"))
    assert said('remove_items = ["Ether"]') == ""                                  # an action of its own
    assert "remove_items must be a non-empty list" in said('remove_items = "Ether"')
    assert "remove_items:" in said('remove_items = ["No Such Thing"]')
    assert "a count is 1 to 99" in said('remove_items = [["Ether", 0]]')
    assert "gives 'Ether' in items and takes it out again" in said('items = ["Ether"]', 'remove_items = ["ether"]')
    assert "top_up has nothing to fill up" in said('top_up = true', 'levels = { freya = 22 }')
    assert "top_up must be true or false" in said('top_up = "yes"', 'gil = 100')
    assert "the amount the party has afterwards" in said('top_up = true', 'gil = -100')
    assert "a count is 1 to 99" in said('top_up = true', 'items = [["Potion", 120]]')
    assert "does nothing" in said('requires_scenario = 100')


# --------------------------------------------------------------- end-to-end build ---

ONE = BASE + '\n[[on_entry]]\nmessage = "The town lies in ruins."\nset_scenario = 2700\n'


def test_build_injects_armed_on_entry(tmp_path):
    eb = _build_eb(tmp_path, ONE)
    # the scenario write + the message landed in the eb, and it still fully parses
    assert region.set_var(region.GLOB_UINT16, 0, 2700) in eb.data
    assert _eb_parses(eb)
    # Main_Init runs an InitCode that schedules the hook entry (armed on load)
    main_init = eb.entry(0).func_by_tag(0)
    assert any(ins.name == "InitCode" for ins in eb.instrs(main_init))


@pytest.mark.parametrize("others", [0, 1, 2, 3])
@pytest.mark.parametrize("hooks", [1, 2, 3, 4])
def test_the_hooks_start_in_the_order_of_the_file(tmp_path, hooks, others):
    """The engine runs them in the order in which Main_Init starts them, and the second may need what the first did. A room
    with much in it has no Wait left to put them in the place of, so they are inserted: that once turned them round."""
    toml = BASE + "".join(f'\n[[npc]]\nname = "N{n}"\npreset = "vivi"\npos = [{300 * n - 400}, -700]\n' for n in range(others))
    toml += "".join(f"\n[[on_entry]]\nset_scenario = {2700 + n}\nflag = {8720 + n}\n" for n in range(hooks))
    eb = _build_eb(tmp_path, toml)
    assert _eb_parses(eb)
    started = [ins.imm(0) for ins in eb.instrs(eb.entry(0).func_by_tag(0)) if ins.name == "InitCode"]
    writes = [region.set_var(region.GLOB_UINT16, 0, 2700 + n) for n in range(hooks)]
    bodies = [eb.data[f.abs_start:f.abs_end] for e in started for f in [eb.entry(e).func_by_tag(0)]]
    assert [n for body in bodies for n, write in enumerate(writes) if write in body] == list(range(hooks))


def test_absent_on_entry_adds_exactly_one_entry(tmp_path):
    """The injection is strictly guarded by the block's presence (no [[on_entry]] -> no change), and one
    hook adds exactly one code entry. (Whole-field byte-identity for non-on_entry fields is covered by the
    existing goldens; here we pin the per-hook delta on the same build_script path.)"""
    p1 = tmp_path / "a.field.toml"; p1.write_text(BASE, encoding="utf-8")
    eb_plain = EbScript.from_bytes(build_script(FieldProject.load(p1), "us", {}))
    p2 = tmp_path / "b.field.toml"; p2.write_text(ONE, encoding="utf-8")
    proj2 = FieldProject.load(p2)
    _b, _n, _e, _c, _ch, oe, _, _, _gw9, _co10, _sp11, _bh12, _ni13 = collect_text(proj2)
    eb_hooked = EbScript.from_bytes(build_script(proj2, "us", {}, on_entry_txids=oe))
    n_plain = sum(1 for e in eb_plain.entries if not e.empty)
    n_hooked = sum(1 for e in eb_hooked.entries if not e.empty)
    assert n_hooked == n_plain + 1          # exactly one new code entry for the single hook
    assert _eb_parses(eb_hooked)


def test_on_entry_message_text_shares_the_mes_block(tmp_path):
    p = tmp_path / "f.field.toml"; p.write_text(ONE, encoding="utf-8")
    body, _n, _e, _c, _ch, oe, _, _, _gw9, _co10, _sp11, _bh12, _ni13 = collect_text(FieldProject.load(p))
    assert "The town lies in ruins." in body
    assert oe == {0: 500}                                  # first (only) line -> base txid


def test_on_entry_scenario_and_flags_by_name(tmp_path):
    toml = (BASE + '\n[[flag]]\nname = "saw_intro"\nindex = 8720\n'
            + '\n[[on_entry]]\nset_scenario = "Dali (underground)"\n'
            + 'set_flags = [{flag = "saw_intro", value = 1}]\nrequires_scenario = "Dali (underground)"\n')
    eb = _build_eb(tmp_path, toml)
    assert region.set_var(region.GLOB_UINT16, 0, 2700) in eb.data      # area name -> scenario
    assert region.set_var(region.GLOB_BOOL, 8720, 1) in eb.data        # flag name -> index


def test_on_entry_shared_flag_name_resolves_at_load(tmp_path):
    """A campaign-shared flag name (not in the member's own [[flag]] table) must resolve in set_flags AND
    requires_flag -- read/write parity, same as gateway/startup."""
    p = tmp_path / "f.field.toml"
    p.write_text(BASE + '\n[[on_entry]]\nrequires_flag = "rescued"\nset_flags = [{flag = "rescued", value = 1}]\n',
                 encoding="utf-8")
    proj = FieldProject.load(p, flag_names={"rescued": 8900})
    assert validate(proj) == []
    assert proj.raw["on_entry"][0]["requires_flag"] == 8900
    assert proj.raw["on_entry"][0]["set_flags"][0]["flag"] == 8900


# --------------------------------------------------------------- validation ---

def _problems(tmp_path, toml: str):
    p = tmp_path / "f.field.toml"; p.write_text(toml, encoding="utf-8")
    return validate(FieldProject.load(p))


def test_on_entry_validate_catches_bad_shapes(tmp_path):
    assert any("[[on_entry]] #0 does nothing" in m for m in
               _problems(tmp_path, BASE + "\n[[on_entry]]\nonce = true\n"))
    assert any("[[on_entry]] #0 set_scenario must be" in m for m in
               _problems(tmp_path, BASE + "\n[[on_entry]]\nset_scenario = 40000\n"))
    assert any("[[on_entry]] #0 requires_scenario must be" in m for m in
               _problems(tmp_path, BASE + "\n[[on_entry]]\nmessage = \"x\"\nrequires_scenario = 99999\n"))
    assert any("value must be 0 or 1" in m for m in
               _problems(tmp_path, BASE + "\n[[on_entry]]\nset_flags = [{flag = 8720, value = 2}]\n"))


def test_on_entry_unknown_flag_name_raises_at_load(tmp_path):
    # an unknown requires_flag / set_flags name is rejected at load (resolve_project_flags), like every
    # other section -- read/write parity with the rest of the kit.
    import pytest
    p = tmp_path / "f.field.toml"
    p.write_text(BASE + "\n[[on_entry]]\nmessage = \"x\"\nrequires_flag = \"nope\"\n", encoding="utf-8")
    with pytest.raises(ValueError):
        FieldProject.load(p)


# --------------------------------------------------------------- lint ---

def test_on_entry_set_flags_in_reserved_band_warns(tmp_path):
    p = tmp_path / "f.field.toml"
    p.write_text(BASE + "\n[[on_entry]]\nset_flags = [{flag = 8400, value = 1}]\n", encoding="utf-8")
    w = lint_flag_bands(FieldProject.load(p))
    assert any("8400" in m and "on_entry" in m for m in w)
    # a real story bit (non-reserved) is the point -> no warning
    p.write_text(BASE + "\n[[on_entry]]\nset_flags = [{flag = 2600, value = 1}]\n", encoding="utf-8")
    assert lint_flag_bands(FieldProject.load(p)) == []


def test_on_entry_set_flags_counts_as_a_setter(tmp_path):
    """An on_entry beat that sets a flag a later NPC gates on must NOT lint-warn 'nothing here sets it'."""
    toml = (BASE + "\n[[on_entry]]\nset_flags = [{flag = 8800, value = 1}]\n"
            + '\n[[npc]]\nname = "Revealed"\narchetype = "moogle"\npos = [0, -300]\n'
            + 'requires_flag = 8800\ndialogue = "The way is open."\n')
    p = tmp_path / "f.field.toml"; p.write_text(toml, encoding="utf-8")
    warns = lint_logic(FieldProject.load(p))
    assert not any("8800" in w and "nothing here sets it" in w for w in warns)


def test_campaign_member_on_entry_needs_explicit_flag(tmp_path):
    """A campaign member's flag block is fully reserved -> an auto once-flag would alias a sibling, so a
    once on_entry hook there must carry an explicit flag = N (build raises a clear error otherwise)."""
    import pytest
    from ff9mapkit.build import BuildError
    p = tmp_path / "f.field.toml"
    p.write_text(BASE + '\n[[on_entry]]\nmessage = "hi"\n', encoding="utf-8")
    proj = FieldProject.load(p)
    proj.flag_base = 9000                              # mimic a campaign member with a per-member block
    with pytest.raises(BuildError):
        build_script(proj, "us", {}, on_entry_txids={0: 500})


def test_on_entry_auto_flag_band_overflow_is_blocked(tmp_path):
    """The single-field auto once-flag band is AUTO_ONENTRY_BASE + k, capped at AUTO_BAND_WIDTH; past the
    cap the build must REFUSE rather than silently spill into the next lane's band (the pre-b18 band,
    8300+, could walk into FF9's Mognet lock band -- the new band sits in the safe band, but the guard
    stays so exhaustion is loud). WIDTH+1 once-hooks with no explicit flag -> BuildError."""
    import pytest
    from ff9mapkit.build import BuildError
    from ff9mapkit.content import onentry
    from ff9mapkit import flags
    assert onentry.ONENTRY_FLAG_BASE == flags.AUTO_ONENTRY_BASE >= flags.FIRST_SAFE_FLAG
    n = flags.AUTO_BAND_WIDTH
    hooks = "".join('\n[[on_entry]]\nset_flags = [{flag = 2600, value = 1}]\n' for _ in range(n + 1))
    p = tmp_path / "f.field.toml"; p.write_text(BASE + hooks, encoding="utf-8")
    proj = FieldProject.load(p)
    assert validate(proj) == []                                          # individually all valid
    with pytest.raises(BuildError):
        build_script(proj, "us", {})
    # exactly WIDTH hooks (k max = WIDTH-1, the band's last index) builds fine
    p.write_text(BASE + "".join('\n[[on_entry]]\nset_flags = [{flag = 2600, value = 1}]\n' for _ in range(n)),
                 encoding="utf-8")
    build_script(FieldProject.load(p), "us", {})                         # no raise


def test_on_entry_in_verbatim_fork_has_no_lint_warning(tmp_path):
    """message-in-verbatim landed: a --verbatim fork now fires BOTH the gated state-advance AND the narration
    message (the message is appended to the donor .mes above its txids), so lint_logic no longer warns about
    [[on_entry]] in a verbatim fork -- neither a message hook nor a state-only one."""
    for hook in ('\n[[on_entry]]\nmessage = "hi"\n',
                 '\n[[on_entry]]\nset_scenario = 2700\nset_flags = [{flag = 8800, value = 1}]\n'):
        p = tmp_path / "f.field.toml"
        p.write_text(BASE + '\n[verbatim_eb]\nbin = "donor.eb.bin"\n' + hook, encoding="utf-8")
        assert not any("verbatim" in w.lower() for w in lint_logic(FieldProject.load(p)))


def _verbatim_fork(tmp_path, donor_us_mes: str, hooks: str):
    """A minimal verbatim-fork project: a [verbatim_eb] block with a donor .mes text sidecar + on_entry
    hooks. The .eb bin isn't read by _verbatim_on_entry_messages (only the text sidecar is)."""
    import json
    (tmp_path / "donor_text.json").write_text(json.dumps({"us": donor_us_mes}), encoding="utf-8")
    (tmp_path / "donor.eb.bin").write_bytes(b"\x00")
    p = tmp_path / "f.field.toml"
    p.write_text(BASE + '\n[verbatim_eb]\nbin = "donor.eb.bin"\ntext = "donor_text.json"\n' + hooks,
                 encoding="utf-8")
    return FieldProject.load(p)


def test_verbatim_on_entry_message_appends_above_donor_txids(tmp_path):
    """A verbatim fork's [[on_entry]] narration message is APPENDED to the donor .mes above its txids (so it
    can't collide) and the hook gets that txid -> the message SHOWS, not dropped. A state-only hook gets no
    message txid. Floor is CARRY_BASE_TXID (1000); a donor reaching it pushes the base higher."""
    from ff9mapkit.build import _verbatim_on_entry_messages
    proj = _verbatim_fork(
        tmp_path, "_[TXID=12][STRT=10,1][TAIL=UPR]donor line[ENDN]\n",
        '\n[[on_entry]]\nmessage = "A real entry line."\nset_flags = [{flag = 8800, value = 1}]\n'
        '\n[[on_entry]]\nset_scenario = 2700\n')            # 2nd hook is state-only -> no message
    txids, suffix = _verbatim_on_entry_messages(proj, ["us"])
    assert txids == {0: 1000}                                # only the message hook; floored at 1000 (> donor 12)
    assert 1 not in txids                                    # the state-only hook gets no message txid
    assert "[TXID=1000]" in suffix["us"] and "A real entry line." in suffix["us"]
    assert "donor line" not in suffix["us"]                  # the donor's verbatim text is untouched (appended-to)

    # no message hooks at all -> nothing to append (state-only verbatim fork stays unchanged)
    proj2 = _verbatim_fork(tmp_path, "_[TXID=12][STRT=10,1][TAIL=UPR]x[ENDN]\n",
                           '\n[[on_entry]]\nset_scenario = 2700\n')
    assert _verbatim_on_entry_messages(proj2, ["us"]) == ({}, {})

    # a donor whose text reaches the safe floor pushes the base up (no collision with donor txids)
    proj3 = _verbatim_fork(tmp_path, "_[TXID=1500][STRT=10,1][TAIL=UPR]x[ENDN]\n",
                           '\n[[on_entry]]\nmessage = "hi"\n')
    txids3, _ = _verbatim_on_entry_messages(proj3, ["us"])
    assert txids3 == {0: 1501}
