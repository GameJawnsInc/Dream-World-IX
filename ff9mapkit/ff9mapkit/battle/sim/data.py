"""Build the fighters of a simulated battle from the player's own install -- nothing here is committed data.

Every figure (a character's base stats, the level table, a weapon's attack, an enemy's HP, an attack's power) is
read live from the install's own tables and scene files through the kit's existing readers, the same way
``characters``, ``items`` and ``battle-scene`` read them. A build with no reachable install cannot make fighters;
the formula and fight layers (``rules``, ``fight``) need no install and are what the offline tests exercise.
"""
from __future__ import annotations

import functools
import re
from dataclasses import replace

from .. import battlecsv, scene_codec
from ... import itemstats
from .fight import Fighter, StatusTable, SA_IMMUNE
from .rules import Move

SLOTS = ("weapon", "head", "wrist", "body", "accessory")
ELEMENT_BITS = {name: bit for bit, name in itemstats.ELEMENTS}
CHAR_IDS = {"zidane": 0, "vivi": 1, "garnet": 2, "steiner": 3, "freya": 4, "quina": 5, "eiko": 6, "amarant": 7}
AUTO_SA = {"Auto-Regen": "Regen", "Auto-Haste": "Haste", "Auto-Float": "Float"}
# the two spellings of one ability (the ability lists say "Defense", AbilityFeatures.txt "Defence")
_SA_SPELLING = {"Gamble Defense": "Gamble Defence"}
# abilities whose table row names one target while the script acts on the whole party
_PARTY_WIDE = {41}
SCRIPTED = 64          # an attack row that is a scripted event (Escape, Death, Talk): never picked on a turn

_TARGETS = {"SingleAny": "one_foe", "SingleEnemy": "one_foe", "Random": "one_foe", "RandomEnemy": "one_foe",
            "ManyAny": "one_foe", "ManyEnemy": "one_foe", "SingleAlly": "one_ally", "RandomAlly": "one_ally",
            "ManyAlly": "all_allies", "AllAlly": "all_allies", "AllEnemy": "all_foes", "All": "all_foes",
            "Everyone": "all_foes", "Self": "self", "Automatic": "one_foe", "Special": "one_foe"}
_TARGET_BY_ID = ("SingleAny", "SingleAlly", "SingleEnemy", "ManyAny", "ManyAlly", "ManyEnemy", "All", "AllAlly",
                 "AllEnemy", "Random", "RandomAlly", "RandomEnemy", "Everyone", "Self", "Automatic", "Special")


class SimDataError(ValueError):
    """The install's tables could not supply what a fighter needs (named in the message)."""


def _mask(names) -> int:
    return sum(ELEMENT_BITS.get(n, 0) for n in names)


# ------------------------------------------------------------------------------------------ shared tables
def status_table(game=None) -> StatusTable:
    rows = {s.name.replace(" ", ""): (s.tick, s.duration) for s in battlecsv.statuses(game=game)}
    if not rows:
        raise SimDataError("StatusData.csv is not readable: is the FF9 install reachable?")
    return StatusTable(rows)


def _leveling(game=None) -> list:
    from ..characterdelta import _csv_path
    rows = []
    for line in _csv_path("Leveling.csv", game).read_text(encoding="cp1252").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        cells = line.split(";")
        rows.append((int(cells[0]), int(cells[1]), int(cells[2])))
    if len(rows) < 99:
        raise SimDataError("Leveling.csv has fewer than 99 levels")
    return rows


def _base_stats(char, game=None) -> dict:
    from ..characterdelta import basestats_catalog
    cid = CHAR_IDS.get(str(char).lower())
    for _name, rid, stats in basestats_catalog(game) or ():
        if rid == cid:
            return {k: int(v) for k, v in stats}
    raise SimDataError(f"no base stats for {char!r} (BaseStats.csv unreadable, or not a playable character)")


def _gem_costs(game=None) -> dict:
    from ..characterdelta import ability_gems_catalog
    return {name: int(gems) for name, _sid, gems in (ability_gems_catalog(game) or ())}


def _item(name, game=None):
    from ... import items as _items
    iid = _items.resolve(name)
    st = itemstats.for_id(iid, game=game)
    if st is None:
        raise SimDataError(f"item {name!r}: the install's item tables are not readable")
    return st


@functools.lru_cache(maxsize=None)
def _weapon_scripts(game=None) -> dict:
    """{weapon id: ScriptId} from Weapons.csv (the formula a plain Attack with that weapon runs)."""
    from ...config import find_game_path
    path = find_game_path(game) / "StreamingAssets" / "Data" / "Items" / "Weapons.csv"
    out, cols = {}, None
    for line in path.read_text(encoding="cp1252").splitlines():
        if line.startswith("# Comment;"):
            cols = [c.strip() for c in line[2:].split(";")]
        elif cols and line and not line.startswith("#"):
            cells = line.split(";")
            try:
                out[int(cells[cols.index("Id")])] = (int(cells[cols.index("ScriptId")]),
                                                    int(cells[cols.index("Power")]))
            except (ValueError, IndexError):
                continue
    return out


def item_moves(game=None) -> dict:
    """The battle items the simulator can use, as moves: ``{bag name: Move}``."""
    out = {}
    for bag_name, item_name, script, target in (("Potion", "Potion", 69, "one_ally"),
                                                ("Hi-Potion", "HiPotion", 69, "one_ally"),
                                                ("Ether", "Ether", 70, "one_ally"),
                                                ("Phoenix Down", "PhoenixDown", 72, "one_ally")):
        st = _item(item_name, game)
        out[bag_name] = Move(bag_name, script, power=st.effect_power or 0, target=target, item=bag_name)
    for bag_name, item_name in (("Eye Drops", "EyeDrops"), ("Antidote", "Antidote"), ("Echo Screen", "EchoScreen"),
                                ("Remedy", "Remedy")):
        st = _item(item_name, game)                          # script 73: takes the item's statuses off its target
        out[bag_name] = Move(bag_name, 73, target="one_ally", item=bag_name,
                             statuses=tuple(s.replace(" ", "") for s in st.effect_statuses))
    return out


# ------------------------------------------------------------------------------------------ the party
def ability_move(name, game=None) -> Move:
    """A player ability by its Actions.csv name (or id) as a move."""
    try:
        act = battlecsv.action(int(name), game=game) if str(name).isdigit() \
            else battlecsv.action_by_name(name, game=game)
    except ValueError as ex:
        raise SimDataError(str(ex)) from None
    if act is None and "Armor" in str(name):              # the menu says Armor Break; the table says Armour
        return ability_move(str(name).replace("Armor", "Armour"), game)
    if act is None:
        raise SimDataError(f"no ability named {name!r} in Actions.csv")
    kind = act.targets.split("(")[0].strip()
    target = "all_allies" if act.script_id in _PARTY_WIDE else _TARGETS.get(kind, "one_foe")
    statuses = tuple(s.replace(" ", "") for s in battlecsv.status_set_names(act.status_index, game=game)) \
        if act.status_index else ()
    return Move(act.name, act.script_id, power=act.power, elements=_mask(act.elements), rate=act.rate,
                mp=act.mp, statuses=statuses, target=target, physical=bool(act.category & 8))


def default_row(char, game=None) -> str:
    """The row the game itself puts this character in ("front" or "back"): CharacterParameters.csv's
    DefaultRow. Freya, Vivi and Garnet start in the BACK row, which halves their short-weapon blows and the
    physical blows aimed at them (measured in the game: Freya's Javelin did exactly half)."""
    from ..characterdelta import _csv_path
    cid = CHAR_IDS.get(str(char).lower())
    try:
        lines = _csv_path("CharacterParameters.csv", game).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, RuntimeError):
        return "front"
    for line in lines:
        cells = line.split(";")
        if not line.startswith("#") and len(cells) > 1 and cells[0].strip().isdigit() and int(cells[0]) == cid:
            return "front" if cells[1].strip() == "1" else "back"
    return "front"


def member(char, level, *, equipment=None, abilities=(), moves=("Attack",), row=None, game=None,
           check_stones=True) -> Fighter:
    """A party member at ``level`` wearing ``equipment`` (``{slot: item name}``), with the named support
    ``abilities`` switched on and the named ``moves`` available ("Attack", "Jump", or an ability's name).

    Stats follow the engine: the level formulas on the base stats (``ff9level``), plus what the gear adds
    (``ff9play.FF9Play_Update``). A character set straight to a level, as a kit campaign does, has none of the
    slow stat growth a long playthrough earns from gear, so none is added here.
    """
    equipment = dict(equipment or {})
    row = row or default_row(char, game)
    if row not in ("front", "back"):
        raise SimDataError(f"row = {row!r}: use \"front\" or \"back\"")
    unknown = set(equipment) - set(SLOTS)
    if unknown:
        raise SimDataError(f"unknown equipment slot(s) {sorted(unknown)}; the slots are {', '.join(SLOTS)}")
    base, curve = _base_stats(char, game), _leveling(game)
    _exp, bonus_hp, bonus_mp = curve[level - 1]
    basis_str = min(99, base["strength"] + level * 3 // 10)
    basis_mag = min(99, base["magic"] + level * 3 // 10)
    speed = min(50, base["dexterity"] + level // 10)
    spirit = min(50, base["will"] + level * 3 // 20)
    strength, magic = basis_str, basis_mag
    pdef = peva = mdef = meva = 0
    affinity = dict.fromkeys(("boosts", "nullify", "absorb", "halve", "weak to"), 0)
    weapon = None
    for slot, item_name in equipment.items():
        if not item_name:
            continue
        st = _item(item_name, game)
        who = str(char).capitalize()
        if st.equip and who not in st.equip:
            raise SimDataError(f"{who} cannot equip {item_name}")
        if slot == "weapon":
            if not st.is_weapon:
                raise SimDataError(f"{item_name} is not a weapon")
            weapon = st
        elif st.is_armor:
            pdef, peva, mdef, meva = pdef + st.pdef, peva + st.peva, mdef + st.mdef, meva + st.meva
        strength += st.bonus.get("Strength", 0)
        magic += st.bonus.get("Magic", 0)
        speed += st.bonus.get("Speed", 0)
        spirit += st.bonus.get("Spirit", 0)
        for key in affinity:
            affinity[key] |= _mask(st.affinity.get(key, ()))
    sa = frozenset(_SA_SPELLING.get(a, a) for a in abilities)
    max_hp = bonus_hp * basis_str // 50
    if "HP+10%" in sa:
        max_hp += max_hp // 10
    if "HP+20%" in sa:
        max_hp += max_hp // 5
    max_mp = bonus_mp * basis_mag // 100
    if "MP+10%" in sa:
        max_mp += max_mp // 10
    if check_stones and sa:
        costs = _gem_costs(game)
        stones = base["gems"] + level * 4 // 10
        missing = [a for a in abilities if a not in costs]
        if missing and costs:
            raise SimDataError(f"unknown support abilit(y/ies) {missing}; see `ff9mapkit ability-gems`")
        spent = sum(costs.get(a, 0) for a in abilities)
        if costs and spent > stones:
            raise SimDataError(f"{char} at level {level} has {stones} magic stones; {', '.join(abilities)} "
                               f"cost {spent}")
    immune = frozenset(s for a in sa for s in SA_IMMUNE.get(a, ()))
    auto = tuple(AUTO_SA[a] for a in sa if a in AUTO_SA)
    wscript = 1
    if weapon is not None:
        script, power = _weapon_scripts(game).get(weapon.id, (1, weapon.power))
        wscript = script if power == weapon.power else 1
    built = []
    for name in moves:
        if name == "Attack":
            built.append(Move("Attack", wscript, target="one_foe", physical=True))
        elif name == "Jump":
            built.append(Move("Jump", 0, target="self", physical=True))
        else:
            built.append(ability_move(name, game))
    return Fighter(
        name=str(char).capitalize(), is_player=True, char=str(char).lower(), level=level,
        max_hp=min(9999, max_hp), max_mp=min(999, max_mp),
        speed=min(50, speed), strength=min(99, strength), magic=min(99, magic), spirit=min(50, spirit),
        phys_def=pdef, phys_evade=peva, mag_def=mdef, mag_evade=meva, row=1 if row == "front" else 0,
        weapon_power=weapon.power if weapon else 0, weapon_elements=_mask(weapon.elements) if weapon else 0,
        weapon_long_range="long-range" in (weapon.category if weapon else ()),
        bonus_elements=affinity["boosts"], guard_elements=affinity["nullify"],
        absorb_elements=affinity["absorb"], half_elements=affinity["halve"], weak_elements=affinity["weak to"],
        sa=sa, immune=immune, auto=auto, moves=built)


# ------------------------------------------------------------------------------------------ the enemies
@functools.lru_cache(maxsize=64)
def _scene_assets(donor, game=None):
    from .. import extract
    return extract.read_scene_assets(donor, game=game)


_SEED = re.compile(r"Instance\.(Byte|Int24)\[(\d+)\] const4?\((\d+)\) B_LET")
_INIT = re.compile(r"^(\d+), (\d+)$")
# "when my HP is under a share of what I started with, and I have the MP, answer a blow with attack K" -- the
# stock low-HP reaction (a Griffin's White Wind): the threshold is set at the start of the fight ...
_HP_SHARE = re.compile(r"Instance\.UInt16\[(\d+)\] B_SYSLIST\[1\] B_MEMBER\(36\) B_PICK const\((\d+)\) B_DIV B_LET")
# ... and the Counter function tests it, then the MP, then calls a literal attack
_HP_UNDER = re.compile(r"B_SYSLIST\[1\] B_MEMBER\(36\) Instance\.UInt16\[(\d+)\] B_LT_E")
_MP_ATLEAST = re.compile(r"B_SYSLIST\[1\] B_MEMBER\(38\) const\((\d+)\) B_GE_E")
# the other stock gate: a roll, "a random number AND mask is zero" (mask 3 = one time in four)
_ROLL = re.compile(r"^\{B_SYSVAR\[0\] const\((\d+)\) B_AND B_NOT B_EXPR_END\}$")
_ONCE = re.compile(r"^\{Instance\.\w+\[\d+\] B_POST_PLUS B_EXPR_END\}$")       # a "done it" flag: once a fight
_AT_SELF = re.compile(r"B_SYSLIST\[0\] B_SYSLIST\[1\] B_LET")
_AT_ATTACKER = re.compile(r"B_SYSLIST\[0\] B_SYSVAR\[36\] B_LET")              # whoever just hit it
# "return if at most one of the party is still standing" (not stopped, dead, or turned to stone)
_SPARE_LAST = re.compile(r"B_SYSLIST\[2\] B_MEMBER\(47\) const\(\d+\) B_NAND_E B_COUNT const\(1\) B_LE")
COUNTER_TAG = 6


def _read_reactions(eb, entry, init_code, decode) -> list:
    """What one enemy's Counter function (run when it is hit) does, where it follows the two stock shapes:

    - "under a share of my HP, with the MP: attack K" (a Griffin's White Wind, once, under an eighth);
    - "on a roll of 1 in N, with the MP: attack K, on myself or on whoever hit me" (a Zuu's White Wind 1 in 8,
      and its Swallow 1 in 4, which takes the attacker out of the fight but never the last one standing).

    Each is ``{"attack", "hp_share" or "chance", "mp", "once", "at", "spare_last", "unread"}``; ``unread`` counts
    the "return early" conditions inside it that this reader did not understand (the report says so). Anything
    in another shape is left alone, and that attack stays listed as held back."""
    shares, setup = {}, list(init_code)
    loop = next((f for f in entry.funcs if f.tag == 1), None)      # the threshold is set in Init or in the loop
    if loop is not None:
        try:
            setup += list(decode(eb.data, loop.abs_start, min(loop.abs_end, len(eb.data))))
        except IndexError:
            pass
    for _off, name, operands in setup:
        m = _HP_SHARE.search(" ".join(operands)) if name == "SET" else None
        if m and int(m.group(2)):
            shares[int(m.group(1))] = int(m.group(2))
    counter = next((f for f in entry.funcs if f.tag == COUNTER_TAG), None)
    if counter is None:
        return []
    try:
        code = list(decode(eb.data, counter.abs_start, min(counter.abs_end, len(eb.data))))
    except IndexError:
        return []
    # One pass. A gate (the HP test, or a roll) opens a reaction; its ``JMP_IFNOT n`` says where its block ends,
    # so nothing past that is taken for part of it. Inside: the MP test, the once-flag, the target, any
    # "return early" guard, and the literal ``Attack K`` that closes it.
    found, pending, block_end = [], None, None
    for i, (off, name, operands) in enumerate(code):
        text = " ".join(operands)
        if pending is not None and block_end is not None and off >= block_end:
            pending = block_end = None
        after = code[i + 1] if i + 1 < len(code) else None
        if name == "SET":
            gate = None
            m = _HP_UNDER.search(text)
            if m and int(m.group(1)) in shares:
                gate = {"hp_share": 1.0 / shares[int(m.group(1))]}
            m = _ROLL.search(text)
            if m and (int(m.group(1)) + 1) & int(m.group(1)) == 0:           # "random AND 7 is zero": 1 in 8
                gate = {"chance": 1.0 / (int(m.group(1)) + 1)}
            if gate is not None:
                if pending is None:
                    pending = {"mp": 0, "once": False, "at": None, "spare_last": False, "unread": 0}
                    if after is not None and after[1] == "JMP_IFNOT" and i + 2 < len(code):
                        block_end = code[i + 2][0] + int(after[2][0])
                pending.update(gate)
                continue
            if pending is None:
                continue
            guard = (after is not None and after[1] == "JMP_IFNOT" and after[2] == ["1"]
                     and i + 2 < len(code) and code[i + 2][1] == "RET")
            m = _MP_ATLEAST.search(text)
            if m:
                pending["mp"] = int(m.group(1))
            elif _ONCE.search(text):
                pending["once"] = True
            elif _AT_ATTACKER.search(text):
                pending["at"] = "attacker"
            elif _AT_SELF.search(text):
                pending["at"] = "self"
            elif guard and _SPARE_LAST.search(text):
                pending["spare_last"] = True
            elif guard:
                pending["unread"] += 1                   # a condition this reader does not understand
        elif name == "Attack" and pending is not None:
            if len(operands) == 1 and operands[0].strip().isdigit():
                found.append({"attack": int(operands[0]), **pending})
            pending = block_end = None
    return found


def _read_ai(eb_bytes) -> tuple:
    """(bindings, decks, reactions) from a battle script.

    ``bindings`` = per formation, the AI entry each enemy slot runs (from Main_Init's ``InitObject`` runs), or
    None when the script is not laid out that way. ``decks`` = ``{entry: [attack index, ...]}`` for every entry
    that uses the stock "deck of attack slots" template (``Byte[19]`` = how many slots, ``Int24[0]`` and
    ``Int24[3]`` = the attack index of each slot, six bits apiece): an enemy draws its slots in a shuffled
    order, so an attack that fills three of six slots is used half the time. ``reactions`` = ``{entry: [...]}``,
    the low-HP reactions :func:`_read_reactions` recognises.
    """
    from ...eb.model import EbScript
    from ..battleai import _decode_func_pretty
    try:
        eb = EbScript.from_bytes(eb_bytes)
    except (ValueError, IndexError):
        return None, {}, {}
    bindings, decks, reactions = None, {}, {}
    for e in eb.entries:
        if e.empty:
            continue
        init = next((f for f in e.funcs if f.tag == 0), None)
        if init is None:
            continue
        try:
            code = list(_decode_func_pretty(eb.data, init.abs_start, min(init.abs_end, len(eb.data))))
        except IndexError:
            continue
        if e.index:
            found = _read_reactions(eb, e, code, _decode_func_pretty)
            if found:
                reactions[e.index] = found
        if e.index == 0:
            runs, run = [], []
            for _off, name, operands in code:
                m = _INIT.match(", ".join(operands)) if name == "InitObject" else None
                if m:
                    run.append(int(m.group(1)))
                elif run:
                    runs.append(run)
                    run = []
            if run:
                runs.append(run)
            bindings = runs or None
            continue
        seeds = {}
        for _off, name, operands in code:
            if name != "SET":
                continue
            m = _SEED.search(" ".join(operands))
            if m:
                seeds.setdefault((m.group(1), int(m.group(2))), int(m.group(3)))
        count = seeds.get(("Byte", 19))
        if count and ("Int24", 0) in seeds and 1 <= count <= 8:
            low, high = seeds[("Int24", 0)], seeds.get(("Int24", 3), 0)
            decks[e.index] = [((low >> 6 * i) if i < 4 else (high >> 6 * (i - 4))) & 63 for i in range(count)]
    return bindings, decks, reactions


def _enemy_target(info) -> str:
    """Who an enemy's attack lands on. The scene file writes the target from the PLAYER's side of the screen:
    a blast on the whole party is ``AllAlly``, a heal for the enemy's own side is ``AllEnemy`` -- so the type
    only says one-or-all here, and the "default on its own side" bit (0x10) says which side."""
    own_side = bool(info & 0x10)
    if _TARGET_BY_ID[info & 0xF] in ("All", "AllAlly", "AllEnemy", "Everyone"):
        return "all_allies" if own_side else "all_foes"
    return "one_ally" if own_side else "one_foe"


def _enemy_move(attack, index, names) -> Move:
    statuses = tuple(s.replace(" ", "") for s in battlecsv.status_set_names(attack.add_status)) \
        if attack.add_status else ()
    name = names[index] if names and index < len(names) and names[index] else f"attack {index}"
    return Move(name, attack.script_id, power=attack.power, elements=attack.elements, rate=attack.rate,
                mp=attack.mp, statuses=statuses, target=_enemy_target(attack.info),
                physical=bool(attack.category & 8))


def scene(donor, game=None):
    """The parsed battle scene plus what its script says about attack choice:
    ``(scene, id, bindings, decks, reactions)``."""
    assets = _scene_assets(str(donor).upper(), game)
    bindings, decks, reactions = _read_ai(assets["eb"]["us"])
    return scene_codec.parse_scene(assets["raw16"]), assets["donor_id"], bindings, decks, reactions


def formations(donor, game=None) -> list:
    """Each formation of a scene: ``(chance weight, [enemy type index, ...])``."""
    sc = scene(donor, game)[0]
    return [(p.rate, [put.type_no for put in p.puts[:p.monster_count]]) for p in sc.patterns]


def formation(donor, pattern=0, *, retune=None, game=None) -> list:
    """The enemies of one formation of a stock battle scene, as fighters.

    ``retune`` = ``{enemy name or type index: {stat: value, ..., "attacks": {attack index: {field: value}}}}``
    applies proposed numbers before anything is built, so a proposal can be fought first. Stats are the
    :class:`Fighter` names (``max_hp``, ``level``, ``strength``, ``phys_def``, ``exp``, ``gil`` ...).
    ``"phases": [{"hp_share": 0.5, "attacks": {index: odds}}]`` gives it other attacks to draw from while its HP
    is under that share (what a hand-written branch in its script does in the game).
    ``"reactions": [{"attack": index, "hp_share": 0.5, "mp": 0, "once": True}]`` REPLACES the enemy's low-HP
    reactions (the ones read from its script): "the first time it is hit while under this share of its HP, it
    answers with that attack". ``[]`` takes them away.
    """
    from .. import locate
    sc, sid, bindings, decks, script_reactions = scene(donor, game)
    try:
        names = locate.monster_names(sid, game=game)
        attack_names = locate.attack_names(sid, game=game)
    except Exception:                                    # noqa: BLE001 -- names are a courtesy, never fatal
        names = attack_names = None
    if not 0 <= pattern < len(sc.patterns):
        raise SimDataError(f"scene {donor} has {len(sc.patterns)} formation(s); there is no formation {pattern}")
    pat = sc.patterns[pattern]
    bound = bindings[pattern] if bindings and len(bindings) == len(sc.patterns) and \
        len(bindings[pattern]) == pat.monster_count else None
    retune = retune or {}
    every_deck = {i for d in decks.values() for i in d}      # an attack another enemy of the scene uses is not "held back"
    out, seen = [], {}
    for slot, put in enumerate(pat.puts[:pat.monster_count]):
        m = sc.monsters[put.type_no]
        label = names[put.type_no] if names and put.type_no < len(names) and names[put.type_no] \
            else f"enemy {put.type_no}"
        tune = dict(retune.get(label, retune.get(put.type_no, {})))
        attack_tune = tune.pop("attacks", {})
        entry = bound[slot] if bound else 1 + put.type_no
        wanted = tune.pop("reactions", None)
        phases = tune.pop("phases", ())
        if wanted is None:
            wanted = script_reactions.get(entry, [])
        deck = decks.get(entry)
        moves = []
        indexes = deck if deck is not None else [i for i, a in enumerate(sc.attacks) if a.script_id != SCRIPTED]
        for index in sorted(set(indexes)):
            if index >= len(sc.attacks):
                continue
            move = _enemy_move(sc.attacks[index], index, attack_names)
            move.weight = float(indexes.count(index))
            for key, value in attack_tune.get(index, {}).items():
                setattr(move, key, value)
            moves.append(move)
        resist = set(itemstats.decode_status(m.resist_status))
        start = set(itemstats.decode_status(m.auto_status)) | set(itemstats.decode_status(m.initial_status))
        seen[label] = seen.get(label, 0) + 1
        fighter = Fighter(
            name=label if pat.monster_count == 1 else f"{label} {chr(64 + seen[label])}",
            is_player=False, level=m.level, max_hp=m.hp, max_mp=m.mp,
            speed=m.speed, strength=m.strength, magic=m.magic, spirit=m.spirit,
            phys_def=m.phys_def, phys_evade=m.phys_evade, mag_def=m.mag_def, mag_evade=m.mag_evade, row=2,
            guard_elements=m.guard_element, absorb_elements=m.absorb_element, half_elements=m.half_element,
            weak_elements=m.weak_element, category=m.category, easy_kill="EasyKill" in start,
            immune=frozenset(resist), auto=tuple(s for s in start if s in ("Regen", "Haste", "Protect", "Shell",
                                                                          "Float")),
            moves=moves, deck_known=deck is not None, exp=m.exp, gil=m.gil,
            unused=tuple(_enemy_move(a, i, attack_names).name for i, a in enumerate(sc.attacks)
                         if deck is not None and i not in every_deck and a.script_id != SCRIPTED))
        if tune:
            from dataclasses import fields as _fields
            _known = {f.name for f in _fields(fighter)}
            _bad = sorted(k for k in tune if k not in _known)
            if _bad:                                     # a misspelled stat was a raw dataclass TypeError
                raise SimDataError(f"{label}: unknown stat {', '.join(map(repr, _bad))} in its retune; the stats "
                                   f"are: {', '.join(sorted(k for k in _known if not k.startswith('_')))}")
            fighter = replace(fighter, **tune)
            fighter.hp, fighter.mp = fighter.max_hp, fighter.max_mp
        for ph in phases:                                # under this share of its HP it draws from these instead
            share = float(ph.get("hp_share", 0))
            if not 0 < share < 1 or not ph.get("attacks"):
                raise SimDataError(f"{label}: a phase needs `hp_share` (0 to 1) and `attacks` = {{index: odds}}")
            deck_now = []
            for index, odds in ph["attacks"].items():
                index = int(index)
                if not 0 <= index < len(sc.attacks):
                    raise SimDataError(f"{label}: a phase names attack {index}; the scene has {len(sc.attacks)}")
                move = _enemy_move(sc.attacks[index], index, attack_names)
                for key, value in attack_tune.get(index, {}).items():
                    setattr(move, key, value)
                move.weight = float(odds)
                deck_now.append(move)
            fighter.phases.append({"hp_below": int(fighter.max_hp * share), "moves": deck_now})
        for r in wanted:                                 # after the retune: the share is of the HP it fights with
            index = int(r["attack"])
            if not 0 <= index < len(sc.attacks):
                raise SimDataError(f"{label}: a reaction names attack {index}; the scene has {len(sc.attacks)}")
            move = _enemy_move(sc.attacks[index], index, attack_names)
            for key, value in attack_tune.get(index, {}).items():
                setattr(move, key, value)
            share, chance = r.get("hp_share"), float(r.get("chance", 1.0))
            if share is None and chance >= 1.0:
                raise SimDataError(f"{label}: a reaction needs `hp_share` (under this share of its HP) or "
                                   f"`chance` (this often when hit), or both")
            if r.get("at") not in (None, "self", "attacker"):
                raise SimDataError(f"{label}: a reaction's `at` is \"self\" or \"attacker\", not {r.get('at')!r}")
            fighter.reactions.append({
                "move": move, "hp_below": None if share is None else int(fighter.max_hp * float(share)),
                "chance": chance, "mp": int(r.get("mp", 0)),
                "once": bool(r.get("once", share is not None and chance >= 1.0)), "used": False,
                "at": r.get("at"), "spare_last": bool(r.get("spare_last", False))})
            if r.get("unread"):
                fighter.simplified += (f"{move.name} (its script has {r['unread']} more condition"
                                       f"{'s' if r['unread'] > 1 else ''} than the simulator reads)",)
        reacting = {r["move"].name for r in fighter.reactions}
        fighter.unused = tuple(n for n in fighter.unused if n not in reacting)
        out.append(fighter)
    return out
