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
    return out


# ------------------------------------------------------------------------------------------ the party
def ability_move(name, game=None) -> Move:
    """A player ability by its Actions.csv name (or id) as a move."""
    try:
        act = battlecsv.action(int(name), game=game) if str(name).isdigit() \
            else battlecsv.action_by_name(name, game=game)
    except ValueError as ex:
        raise SimDataError(str(ex)) from None
    if act is None:
        raise SimDataError(f"no ability named {name!r} in Actions.csv")
    kind = act.targets.split("(")[0].strip()
    target = "all_allies" if act.script_id in _PARTY_WIDE else _TARGETS.get(kind, "one_foe")
    statuses = tuple(s.replace(" ", "") for s in battlecsv.status_set_names(act.status_index, game=game)) \
        if act.status_index else ()
    return Move(act.name, act.script_id, power=act.power, elements=_mask(act.elements), rate=act.rate,
                mp=act.mp, statuses=statuses, target=target, physical=bool(act.category & 8))


def member(char, level, *, equipment=None, abilities=(), moves=("Attack",), row="front", game=None,
           check_stones=True) -> Fighter:
    """A party member at ``level`` wearing ``equipment`` (``{slot: item name}``), with the named support
    ``abilities`` switched on and the named ``moves`` available ("Attack", "Jump", or an ability's name).

    Stats follow the engine: the level formulas on the base stats (``ff9level``), plus what the gear adds
    (``ff9play.FF9Play_Update``). A character set straight to a level, as a kit campaign does, has none of the
    slow stat growth a long playthrough earns from gear, so none is added here.
    """
    equipment = dict(equipment or {})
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


def _read_ai(eb_bytes) -> tuple:
    """(bindings, decks) from a battle script.

    ``bindings`` = per formation, the AI entry each enemy slot runs (from Main_Init's ``InitObject`` runs), or
    None when the script is not laid out that way. ``decks`` = ``{entry: [attack index, ...]}`` for every entry
    that uses the stock "deck of attack slots" template (``Byte[19]`` = how many slots, ``Int24[0]`` and
    ``Int24[3]`` = the attack index of each slot, six bits apiece): an enemy draws its slots in a shuffled
    order, so an attack that fills three of six slots is used half the time.
    """
    from ...eb.model import EbScript
    from ..battleai import _decode_func_pretty
    try:
        eb = EbScript.from_bytes(eb_bytes)
    except (ValueError, IndexError):
        return None, {}
    bindings, decks = None, {}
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
    return bindings, decks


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
    """The parsed battle scene plus what its script says about attack choice: ``(scene, id, bindings, decks)``."""
    assets = _scene_assets(str(donor).upper(), game)
    bindings, decks = _read_ai(assets["eb"]["us"])
    return scene_codec.parse_scene(assets["raw16"]), assets["donor_id"], bindings, decks


def formations(donor, game=None) -> list:
    """Each formation of a scene: ``(chance weight, [enemy type index, ...])``."""
    sc, _sid, _b, _d = scene(donor, game)
    return [(p.rate, [put.type_no for put in p.puts[:p.monster_count]]) for p in sc.patterns]


def formation(donor, pattern=0, *, retune=None, game=None) -> list:
    """The enemies of one formation of a stock battle scene, as fighters.

    ``retune`` = ``{enemy name or type index: {stat: value, ..., "attacks": {attack index: {field: value}}}}``
    applies proposed numbers before anything is built, so a proposal can be fought first. Stats are the
    :class:`Fighter` names (``max_hp``, ``level``, ``strength``, ``phys_def``, ``exp``, ``gil`` ...).
    """
    from .. import locate
    sc, sid, bindings, decks = scene(donor, game)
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
    out, seen = [], {}
    for slot, put in enumerate(pat.puts[:pat.monster_count]):
        m = sc.monsters[put.type_no]
        label = names[put.type_no] if names and put.type_no < len(names) and names[put.type_no] \
            else f"enemy {put.type_no}"
        tune = dict(retune.get(label, retune.get(put.type_no, {})))
        attack_tune = tune.pop("attacks", {})
        entry = bound[slot] if bound else 1 + put.type_no
        deck = decks.get(entry)
        moves = []
        indexes = deck if deck is not None else list(range(len(sc.attacks)))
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
                         if deck is not None and i not in deck and a.script_id != 64))
        if tune:
            fighter = replace(fighter, **tune)
            fighter.hp, fighter.mp = fighter.max_hp, fighter.max_mp
        out.append(fighter)
    return out
