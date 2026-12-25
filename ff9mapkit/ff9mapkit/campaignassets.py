"""The songs and the models that rooms bring: ``[music] file`` and ``[[mint]]``. Both are built into the mod of their campaign.
What can go wrong is their numbers, and a song or model that is in the author's own game only.

A song of a room has the number of the room (:func:`ff9mapkit.sound.room_song`), so two can't meet. The number of a model is
typed by hand, and the game knows one model by a number, in all of its mods, and finds the files of a model by its name.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import NamedTuple

from .content.music import has_own_song
from .models import mint as _mint


class Model(NamedTuple):
    """One model that somebody added to the game."""
    id: int
    name: str
    made: str = ""                   # a digest of what it is made of; "" = that can't be told
    where: str = ""                  # who has it, in words


def _made_of(fbx: Path) -> str:
    """A digest of a model's file and of the pictures that it names. The pictures beside it that it does not name go into
    the game with it too (:func:`ff9mapkit.models.mint.stage_mint`), and change nothing."""
    try:
        data = fbx.read_bytes()
        said, h = data.lower(), hashlib.sha256(data)
        for png in sorted(fbx.parent.glob("*.png"), key=lambda p: p.name.lower()):
            if png.name.lower().encode("utf-8") in said:
                h.update(png.name.lower().encode("utf-8") + png.read_bytes())
        return h.hexdigest()
    except OSError:                                        # not there: its own check says so
        return ""


def same_model(a: Model, b: Model) -> bool:
    """Whether two rows with one number are one model. True too where that can't be told."""
    return a.name == b.name and (a.made == b.made or not (a.made and b.made))


def models_of(rooms: dict) -> list:
    """The models that rooms add. ``rooms`` = ``{what to call a room: (its tables, the folder of its file)}``. A block that
    is wrong in itself is left to the room's own check."""
    out = []
    for room, (raw, folder) in rooms.items():
        blocks = raw.get("mint")
        for block in blocks if isinstance(blocks, list) else ():
            try:
                man = _mint.resolve_mint(block)
                made = f"from {man['source']}" if man["source"] is not None else _made_of(Path(folder) / man["fbx"])
            except Exception:                              # noqa: BLE001 -- a typed table: anything can be in it
                continue
            out.append(Model(man["id"], man["name"], made, room))
    return out


def built_models(root) -> dict:
    """``{number: Model}`` of the models that the mod at ``root`` registers."""
    from .config import ModLayout
    from .deploystack import model_ids_at
    layout, out = ModLayout(Path(root)), {}
    for n, name in model_ids_at(root).items():
        try:
            fbx = layout.model_dir(_mint.type_int_of_name(name), n) / f"{n}.fbx"
        except ValueError:                                 # a name of no kind that the kit knows
            out[n] = Model(n, name, "", Path(root).name)
            continue
        out[n] = Model(n, name, _made_of(fbx), Path(root).name)
    return out


def clashes(models, *, between=lambda _a, _b: True) -> list:
    """What is wrong between models that are in one game: one number, or one name, for two of them. ``between`` = which pairs
    to speak of."""
    out, by_id, by_name = [], {}, {}
    highest = max((m.id for m in models), default=0)
    free = f", for example {highest + 1}" if highest < _mint.MINT_BAND_END else ""
    for m in models:
        first = by_id.setdefault(m.id, m)
        if not same_model(first, m) and between(first, m):
            out.append(f"{first.where} and {m.where} each have a model with the number {m.id}, and the two are not the same. The "
                       f"game keeps one model for a number, so one of the two would look like the other. Give one of them "
                       f"another id{free}, in its [[mint]] and wherever a row says model = {m.id}.")
        first = by_name.setdefault(m.name.upper(), m)
        if first.id != m.id and between(first, m):
            out.append(f"{first.where} and {m.where} each have a model called {m.name}, with the numbers {first.id} and "
                       f"{m.id}. The game finds the files of a model by its name, so both would look alike. Give one of them "
                       f"another name.")
    return list(dict.fromkeys(out))


def shared_models(campaigns: dict, hub=None) -> list:
    """:func:`clashes` between campaigns that go into one game (``{folder: {room: (tables, its folder)}}``) and with the hub's
    room (as one of those). What is wrong inside of one campaign is left to its own check."""
    named = [(f, models_of({f"{f}/{room}": said for room, said in rooms.items()})) for f, rooms in campaigns.items()]
    whose = {id(m): f for f, models in named for m in models}
    every = [m for _f, models in named for m in models] + (models_of(hub) if hub else [])
    return clashes(every, between=lambda a, b: whose.get(id(a)) != whose.get(id(b)))


# ---------------------------------------------------------------- songs that nobody brings
def own_songs(rooms) -> set:
    """The numbers of the songs that rooms bring. ``rooms`` = ``[(field id, its tables)]``."""
    from .sound import room_song
    return {room_song(fid)["id"] for fid, raw in rooms if isinstance(fid, int) and has_own_song(raw.get("music"))}


def songs_not_brought(rooms: dict, have) -> list:
    """What is said of the songs that rooms (``{name: tables}``) ask for by a number that is none of the original game's, and
    that no room brings (``have``, their numbers)."""
    from .sound import MINT_ID_BASE
    out: dict = {}
    for room, raw in rooms.items():
        fight, bgm = raw.get("encounter"), raw.get("battle_bgm")
        for where, table, key in (("[music] song", raw.get("music"), "song"), ("[encounter] battle_music", fight, "battle_music"),
                                  *(("[[battle_bgm]] song", row, "song") for row in (bgm if isinstance(bgm, list) else ()))):
            n = table.get(key) if isinstance(table, dict) else None
            n = int(n) if isinstance(n, str) and n.strip().isdigit() else n
            if isinstance(n, int) and not isinstance(n, bool) and n >= MINT_ID_BASE["music"] and n not in have:
                out.setdefault(n, []).append(f"{room} ({where})")
    return [f"song {n} is asked for by {', '.join(who[:3])}{f' and {len(who) - 3} more' if len(who) > 3 else ''}, but neither "
            f"the original game nor a room here has it. `audio-import --new-song` puts a song into one mod folder only: the "
            f"next deploy that replaces the folder takes it out, and nobody else gets it. For a song that belongs to a room, "
            f"say [music] file = \"...\" there instead."
            for n, who in sorted(out.items())]
