"""A balance scenario written down: a small TOML file that says who fights what, with which bag.

    label = "The Flag Stair"

    [bag]
    Potion = 10
    "Hi-Potion" = 5
    "Phoenix Down" = 3

    [[party]]
    who = "freya"
    level = 22
    equipment = { weapon = "Mythril Spear", head = "Iron Helm", wrist = "Mythril Gloves", body = "Chain Mail" }
    abilities = ["High Tide"]                       # support abilities switched on
    moves = ["Attack", "Jump", "Lancer", "Reis's Wind"]

    [[fight]]
    scene = "FR_R005"                               # a stock battle scene (see `ff9mapkit battle-scene`)
    formation = 0                                   # leave out to draw one by the scene's own odds each try
    [fight.retune.Griffin]                          # proposed numbers, fought before anything is built
    max_hp = 1800
    attacks = { 0 = { power = 33 } }

    [timing]                                        # all optional
    mode = "queue"                                  # "together" = Memoria [Battle] Speed 3-5
    battle_speed = "normal"                         # the game's own setting: slow / normal / fast

Several ``[[fight]]`` tables are also played in a row with one party and one bag.
"""
from __future__ import annotations

import tomllib
from pathlib import Path

from . import data
from .fight import Timing
from .report import Scenario

BATTLE_SPEED = {"slow": 8, "normal": 10, "fast": 14}          # btl_para.GetATBCoef


class ScenarioError(ValueError):
    """The scenario file asks for something that does not exist (named in the message)."""


def _timing(table) -> Timing:
    table = dict(table or {})
    timing = Timing()
    speed = table.pop("battle_speed", "normal")
    if speed not in BATTLE_SPEED:
        raise ScenarioError(f"[timing] battle_speed = {speed!r}: use slow, normal or fast")
    timing.at_coef = BATTLE_SPEED[speed]
    mode = table.pop("mode", "queue")
    if mode not in ("queue", "together"):
        raise ScenarioError(f"[timing] mode = {mode!r}: use \"queue\" or \"together\"")
    timing.mode = mode
    for key, value in table.items():
        if not hasattr(timing, key):
            raise ScenarioError(f"[timing] has no setting {key!r}")
        setattr(timing, key, value)
    return timing


def _retune(table) -> dict:
    out = {}
    for who, changes in (table or {}).items():
        changes = dict(changes)
        attacks = {int(k): dict(v) for k, v in dict(changes.pop("attacks", {})).items()}
        key = int(who) if str(who).isdigit() else who
        out[key] = {**changes, "attacks": attacks}
    return out


def load(path, *, game=None) -> tuple:
    """Read a scenario file. Returns ``(label, [Scenario, ...], settings)``; ``settings`` holds ``tries``,
    ``seed`` and ``policies`` when the file names them."""
    path = Path(path)
    try:
        doc = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as ex:
        raise ScenarioError(f"{path.name}: {ex}") from None
    members = doc.get("party") or []
    fights = doc.get("fight") or []
    if not members:
        raise ScenarioError(f"{path.name}: no [[party]] member")
    if not fights:
        raise ScenarioError(f"{path.name}: no [[fight]]")
    try:
        party = [data.member(m["who"], int(m["level"]), equipment=m.get("equipment"),
                             abilities=tuple(m.get("abilities", ())), moves=tuple(m.get("moves", ("Attack",))),
                             row=m.get("row", "front"), game=game) for m in members]
    except KeyError as ex:
        raise ScenarioError(f"{path.name}: a [[party]] member needs {ex.args[0]!r}") from None
    table, items, timing = data.status_table(game), data.item_moves(game), _timing(doc.get("timing"))
    bag = {str(k): int(v) for k, v in (doc.get("bag") or {}).items()}
    unknown = set(bag) - set(items)
    if unknown:
        raise ScenarioError(f"[bag] {sorted(unknown)}: the simulator knows {', '.join(sorted(items))}")
    scenarios = []
    for n, f in enumerate(fights, 1):
        if "scene" not in f:
            raise ScenarioError(f"{path.name}: [[fight]] {n} needs scene = \"<battle scene name>\"")
        scene, retune = str(f["scene"]).upper(), _retune(f.get("retune"))
        forms = data.formations(scene, game)
        if "formation" in f:
            enemies = data.formation(scene, int(f["formation"]), retune=retune, game=game)
            label = f.get("label") or f"{scene} formation {f['formation']}"
        else:
            built = [data.formation(scene, i, retune=retune, game=game) for i in range(len(forms))]
            weights = [max(1, w) for w, _types in forms]

            def enemies(rng, built=built, weights=weights):
                return rng.choices(built, weights=weights)[0]
            label = f.get("label") or f"{scene} (any formation)"
        scenarios.append(Scenario(party=party, enemies=enemies, statuses=table, item_moves=items, bag=bag,
                                  timing=timing, label=label, back_attack=bool(f.get("back_attack", False)),
                                  preemptive=bool(f.get("preemptive", False))))
    settings = {k: doc[k] for k in ("tries", "seed", "policies") if k in doc}
    return doc.get("label") or path.stem, scenarios, settings
