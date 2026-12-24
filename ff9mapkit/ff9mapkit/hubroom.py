"""What a room that borrows one of the game's pictures gets out of the game: the camera, the floor, and places to stand.

Such a room is written without a look at the game, and these files never go into a repository, so whoever builds it has to
get them. A hub that is a room (``[hub] room``) gets them at every ``deploy-journey``, any one room at its own deploy, and
``ff9mapkit fetch-assets`` does it without one: :func:`provide`."""
from __future__ import annotations

import tempfile
import tomllib
from pathlib import Path

from . import crowding, fsutil
from .campaign import load_room
from .hub import BESIDE, FLOOR_FILE, SPAWN, beside, picture_field
from .tomltext import Doc, edited, read


def provide(room_toml, *, game=None, force: bool = False, again: bool = False, people: bool = True) -> list:
    """Get the files that the room :func:`lacks`, then see to it that the people of a new hub stand on its floor. Returns
    what was done, in sentences for a person. ``force`` = read the game even when the kit's store has the files; ``again``
    = also write over what lies in the room's folder; ``people = False`` = leave the room's own file as it is, for a deploy
    of a room that somebody may be working on."""
    got = fetch(room_toml, game=game, force=force, again=again)
    said = [f"{Path(room_toml).name}: got {' and '.join(p.name for p in got['written'])} of field {got['field']}, whose "
            f"picture it borrows"] if got else []
    return said + (place_people(room_toml, game=game, start=((got or {}).get("meta") or {}).get("player_start"))
                   if people else [])


# ---------------------------------------------------------------- the files
def lacks(room_toml, *, again: bool = False) -> "tuple[int, dict] | None":
    """``(field id, {"camera": file, "walkmesh": file})``: what is missing beside a room that borrows one of the game's
    pictures. The build needs the camera; it only checks the room's people and doors against the floor. None = there is
    nothing to get, or nothing says from where. ``again`` = also the files that are there."""
    room_toml = Path(room_toml)
    raw = load_room(room_toml)
    field = raw.get("field") or {}
    fid = picture_field(field.get("area"), field["borrow_bg"]) if field.get("borrow_bg") else None
    files = {k: p for k, p in _files(room_toml, raw).items() if again or not p.is_file()}
    return (fid, files) if fid is not None and files else None


def fetch(room_toml, *, game=None, force: bool = False, again: bool = False) -> "dict | None":
    """Copy what the room :func:`lacks` into its folder, by way of the kit's store. Returns
    :func:`ff9mapkit.extract.cache_field`'s result with ``field`` and the files ``written``, or None when there was nothing
    to do. What lies in the folder already may be the author's, so it stays unless they ask for it ``again``."""
    wanted = lacks(room_toml, again=again)
    if wanted is None:
        return None
    from . import extract as _extract
    fid, files = wanted
    try:
        got = _extract.cache_field(fid, game=game, force=force or again)
    except Exception as e:                           # noqa: BLE001 -- the build does without a floor, not without a camera
        if "camera" in files:
            raise RuntimeError(f"{Path(room_toml).name} borrows the picture of field {fid}, and its camera could not be "
                               f"read from your game: {e}") from e
        return None
    files = {what: path for what, path in files.items() if got[what] is not None}
    for what, path in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        fsutil.atomic_write_bytes(path, Path(got[what]).read_bytes())
    return {**got, "field": fid, "written": list(files.values())} if files else None


def _files(room_toml: Path, raw: dict) -> dict:
    """Where the room looks for the camera and the floor of its picture, if that is in its own folder. A floor that the room
    does not name has one name for all rooms, so it is this room's only where no other room lies."""
    folder, camera, floor = room_toml.parent.resolve(), raw.get("camera"), raw.get("walkmesh")
    alone = all(p.name == room_toml.name for p in folder.glob("*.field.toml"))
    said = {"camera": camera.get("borrow") if isinstance(camera, dict) else None,
            "walkmesh": (floor.get("reference") if isinstance(floor, dict) else None) or (FLOOR_FILE if alone else None)}
    at = {what: (folder / ref).resolve() for what, ref in said.items() if isinstance(ref, str) and ref}
    return {what: path for what, path in at.items() if path.is_relative_to(folder)}


# ---------------------------------------------------------------- who stands where
def place_people(room_toml, *, game=None, start=None) -> list:
    """Put the player and the narrator of a new hub where they can stand, when they can't stand where a new hub has them
    (:data:`ff9mapkit.hub.SPAWN`, :func:`~ff9mapkit.hub.beside`): on the floor of its picture, and in the picture. A place
    that is good stays, and so does one that the author chose. ``start`` = where the real room lets the player in, when that
    is known. Returns what was done, in sentences for a person."""
    room_toml = Path(room_toml)
    text = read(room_toml)
    raw = tomllib.loads(text)
    who, k = _narrator(raw)
    spawn = raw.get("player", {}).get("spawn")
    if k is None or spawn is None or not raw.get("field", {}).get("borrow_bg"):
        return []
    pos = raw["npc"][k].get("pos")
    new_player, new_narrator = spawn == SPAWN, pos in (beside(spawn), beside(SPAWN))
    room = _room(room_toml) if new_player or new_narrator else None
    if room is None:
        return []
    player, narrator = spawn, pos
    if new_player and not room.good(*spawn):
        player = room.nearest(*(start or _way_in(raw["field"], game) or _middle(room.floor)))
    if player is None:
        narrator = None if new_narrator else pos
    elif new_narrator and room.on_floor(*player) and not (player == spawn and room.together(spawn, pos)):
        narrator = room.beside(*player, BESIDE, least=crowding.PLAYER_REACH + crowding.reach("npc", raw["npc"][k]))
    doc, says = Doc(text), []
    if player not in (None, spawn):
        doc.set(("player",), "spawn", player)
        raw["player"]["spawn"] = player
        says.append(f"the player starts at ({player[0]}, {player[1]})")
    if narrator not in (None, pos):
        doc.set(("npc",), "pos", narrator, nth=k)
        raw["npc"][k]["pos"] = narrator
        says.append(f"{who} stands at ({narrator[0]}, {narrator[1]})")
    if says:
        fsutil.atomic_write_text(room_toml, edited(doc, raw), newline="")
        says = [f"{room_toml.name}: {' and '.join(says)} now. Where a new hub has them was no good place in this picture"]
    lost = " and ".join(name for name, at in (("the player", player), (who, narrator)) if at is None)
    return says + ([f"{room_toml.name}: there is no good place for {lost} in its picture. Say yourself where they stand"]
                   if lost else [])


def _narrator(raw: dict) -> tuple:
    """``(name, its place among the [[npc]] rows)`` of whoever opens the menu of journeys, or ``(None, None)``."""
    menus = raw.get("journey_menu") or []
    who = next((m["npc"] for m in (menus if isinstance(menus, list) else [menus]) if m.get("npc")), None)
    k = next((k for k, n in enumerate(raw.get("npc", [])) if who is not None and n.get("name") == who), None)
    return (who, k) if k is not None else (None, None)


def _room(room_toml: Path):
    """The floor and the camera of the picture (:class:`ff9mapkit.scene.standing.Room`), when both are there."""
    from .scene.bgi import BgiWalkmesh
    from .scene.cam import parse_bgx_cameras
    from .scene.standing import Room
    files = _files(room_toml, load_room(room_toml))
    try:
        return Room(BgiWalkmesh.from_file(files["walkmesh"]), parse_bgx_cameras(files["camera"])[0])
    except Exception:                                # noqa: BLE001 -- one is missing, or no such file: the build says so
        return None


def _way_in(field: dict, game) -> "list | None":
    """Where the real room lets the player in: a spot that the game itself uses."""
    from . import extract as _extract
    fid = picture_field(field.get("area"), field["borrow_bg"])
    if fid is None:
        return None
    with tempfile.TemporaryDirectory(prefix="ff9hub-") as tmp:
        try:
            return _extract.extract_field(str(fid), tmp, game=game)["player_start"]
        except Exception:                            # noqa: BLE001 -- no game here: the middle of the floor will do
            return None


def _middle(floor) -> tuple:
    at = floor.world_verts()
    return sum(p[0] for p in at) / len(at), sum(p[2] for p in at) / len(at)
