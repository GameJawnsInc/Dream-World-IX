"""Field-ID allocation + mod packaging + project scaffolding.

Custom field IDs and FBG names form a shared namespace across all installed mods, so two
independently-authored mods must not collide. There is no central registry, so the convention
is: custom fields use ids >= :data:`CUSTOM_ID_MIN`, and a mod claims a contiguous *block*.
:func:`suggest_base` derives a deterministic per-mod block from the mod name (reducing the odds
of an accidental clash); for a public release, coordinate the block with the community.

:func:`pack_mod` zips a built mod for distribution; :func:`new_project` scaffolds a fresh
``field.toml`` project directory.
"""

from __future__ import annotations

import hashlib
import re
import zipfile
from pathlib import Path

from . import fileformat as _fileformat

CUSTOM_ID_MIN = 4000          # shipped-content custom field ids start here (below this is base-game territory)
CUSTOM_ID_MAX = 9899          #   ...content blocks live in [CUSTOM_ID_MIN..CUSTOM_ID_MAX]
BLOCK_SIZE = 100              # ids per mod block
# HARD engine cap: the live current-field id (engine `FF9StateSystem.Common.FF9.fldMapNo`) is Int16, so a
# field id above FIELD_ID_MAX overflows and is unreachable -- the DictionaryPatch *key* is Int32, but the
# runtime current-field variable is 16-bit (FF9Snd.cs:2651), so you can register a higher id yet never
# navigate to it. Ephemeral dev/test "scratch" slots (per-worktree, gitignored .ff9deploy.toml) sit in
# [SCRATCH_ID_MIN..SCRATCH_ID_MAX] -- the top of the valid range, clearly ABOVE shipped content.
FIELD_ID_MAX = 32767
SCRATCH_ID_MIN = 30000
SCRATCH_ID_MAX = FIELD_ID_MAX
# The engine-RESERVED world-map hole INSIDE the custom band: EventDB[9000..9012] are the 13 world-state
# dispatchers (EVT_WORLD_WORLD00..12, the WorldMap()/wldMapNo values), registered by the ENGINE itself --
# so no DictionaryPatch line exists for a collision check to trip on. A custom FieldScene there silently
# REPLACES the world script: every field->overworld transition in that world state then loads a field .eb
# name from the World/ folder -> not found -> black screen. journey/reid/campaign/floorplan each grew a
# private guard for this; pack owns the constants now (journey.WORLD_ID_LO/HI re-exports them) and
# :func:`check_custom_id` refuses the hole, so a caller of the shared validator gets the law for free.
WORLD_ID_LO, WORLD_ID_HI = 9000, 9012
# The engine's ENDING number, also inside the custom band. HonoluluFieldMain compares every field jump with
# FF9Define.FLDSCRPT_EVTNO_ENDING before it looks for a room, and on a match loads the "Ending" scene. So a room
# given this id built, installed and looked like any other, and walking into it ended the game.
ENDING_ID = 16000
ENDING_TEXT = "the game's ending: a warp to it plays the ending instead of loading the room"
ENGINE_IDS = frozenset({*range(WORLD_ID_LO, WORLD_ID_HI + 1), ENDING_ID})   # what an id allocator steps over


def name_problem(name: str, what: str = "field") -> str:
    """Why the game could not find a field (or a battle: ``what``) called ``name``, or ``""``. It reads the name from a line
    that spaces divide (``FieldScene <id> <area> <name> <name> <text block>``), and passes over a line it cannot read: a
    field called ``My Room`` would build and install, and never open."""
    return (f"the game can't find a {what} that has a space in its name. Use letters, digits and underscores"
            if re.search(r"\s", str(name)) else "")


def suggest_base(mod_name: str) -> int:
    """A deterministic custom-field-id block base for a mod name (e.g. 4300).

    Hashes the name into one of the 100-id blocks in [CUSTOM_ID_MIN, CUSTOM_ID_MAX]. Two
    different names usually land in different blocks; collisions should be resolved by hand for
    a public release.
    """
    n_blocks = (CUSTOM_ID_MAX - CUSTOM_ID_MIN) // BLOCK_SIZE
    h = int.from_bytes(hashlib.sha1(mod_name.encode("utf-8")).digest()[:4], "big")
    base = CUSTOM_ID_MIN + (h % n_blocks) * BLOCK_SIZE
    if base <= WORLD_ID_HI and base + BLOCK_SIZE - 1 >= WORLD_ID_LO:
        base += BLOCK_SIZE          # the 9000 block holds the engine world-map hole -- never suggest it
    return base


def suggest_ids(base: int, count: int) -> list[int]:
    """``count`` consecutive ids from ``base`` (validated to stay in the custom range AND clear of the
    engine-reserved world-map hole -- see :data:`WORLD_ID_LO`)."""
    if base < CUSTOM_ID_MIN or base + count - 1 > CUSTOM_ID_MAX:
        raise ValueError(f"id block [{base}..{base + count - 1}] outside custom range "
                         f"[{CUSTOM_ID_MIN}..{CUSTOM_ID_MAX}]")
    if base <= WORLD_ID_HI and base + count - 1 >= WORLD_ID_LO:
        raise ValueError(f"id block [{base}..{base + count - 1}] overlaps the world-map hole: "
                         f"{WORLD_ID_LO}–{WORLD_ID_HI} are used by the world map; pick another first id")
    return [base + i for i in range(count)]


def check_custom_id(value, what: str = "field id") -> int:
    """Parse + band-check a user-entered custom field id; return it as an int.

    A custom field id lives in ``[CUSTOM_ID_MIN..FIELD_ID_MAX]`` (real ids are locked; the scratch band
    is the top of it) and must miss the ids the engine keeps (:data:`ENGINE_IDS`): the world-map hole
    ``WORLD_ID_LO..WORLD_ID_HI`` (a FieldScene there clobbers a world dispatcher) and :data:`ENDING_ID` (a warp
    there plays the ending) -- see the constants' comments. Raises ``ValueError``
    on a non-number or an out-of-band value, in the exact voice the Workspace New pickers hand-copied at
    four sites -- ``"{what} {id} out of the custom band 4000-32767 (real ids are locked)"`` -- so this
    one validator can replace them without changing a character of what the user reads. ``what`` names
    the input for that message ('field id', 'entry field id', 'hub field id'); callers int() the value
    separately today.
    """
    try:
        n = int(str(value).strip())
    except (TypeError, ValueError):
        raise ValueError(f"{what} {value!r} is not a whole number") from None
    if not (CUSTOM_ID_MIN <= n <= FIELD_ID_MAX):
        raise ValueError(f"{what} {n} out of the custom band {CUSTOM_ID_MIN}–{FIELD_ID_MAX} "
                         "(real ids are locked)")
    if WORLD_ID_LO <= n <= WORLD_ID_HI:
        # (the engine's world-state dispatchers EVT_WORLD_WORLD00..12 live at EventDB[9000..9012]: a field there
        # clobbers them. "world-map hole" stays in the words -- editor/feedback.py keys its plain help on it)
        raise ValueError(f"{what} {n} is in the world-map hole: {WORLD_ID_LO}–{WORLD_ID_HI} are used by "
                         "the world map; pick another id")
    if n == ENDING_ID:
        raise ValueError(f"{what} {n} is {ENDING_TEXT}; pick another id")
    return n


TEST_SLOT_ID = 4003           # the Workspace Build tab's shared "Test slot" id (and the CLI import's default)
FREE_ID_START = 4100          # where a suggested free field id starts looking: clear of the 4000s starters


def suggest_free_field_id(taken=(), *, start: int = FREE_ID_START, avoid=(TEST_SLOT_ID,)) -> int:
    """The lowest custom field id at or above ``start`` that is not in ``taken`` or ``avoid`` and misses the
    world-map hole -- the id a new fork gets when the author leaves the box blank. ``taken`` is every id the
    install already registers (:func:`ff9mapkit.deploystack.registered_field_ids`) plus any the caller has
    handed out this session; ``avoid`` keeps the shared test slot out, because a field that DECLARES 4003
    collides with whatever the Test slot holds the moment it is deployed at its own id. Raises
    ``ValueError`` when the content band is full (it never reaches into the scratch band on its own)."""
    skip = {int(i) for i in taken} | {int(i) for i in avoid}
    for n in range(max(int(start), CUSTOM_ID_MIN), CUSTOM_ID_MAX + 1):
        if n in ENGINE_IDS or n in skip:
            continue
        return n
    raise ValueError(f"no free custom field id in {start}–{CUSTOM_ID_MAX}; type one in the scratch band "
                     f"{SCRATCH_ID_MIN}–{SCRATCH_ID_MAX}")


def suggest_free_base(start: int, taken=(), *, avoid=(TEST_SLOT_ID,)) -> int:
    """The first :data:`BLOCK_SIZE` ids in a row, from ``start`` on, that hold nothing in ``taken`` or ``avoid``
    and miss the engine's own ids -- the first field id a new campaign gets when its author names none. Tries one
    block after another inside ``start``'s own band (content or scratch), then the band's blocks below ``start``.
    Raises ``ValueError`` when the band has no free block."""
    start = int(start)
    busy = {int(i) for i in taken} | {int(i) for i in avoid} | ENGINE_IDS
    bands = ((CUSTOM_ID_MIN, CUSTOM_ID_MAX), (SCRATCH_ID_MIN, SCRATCH_ID_MAX))
    lo, hi = next((b for b in bands if b[0] <= start <= b[1]), (start, FIELD_ID_MAX))
    for base in (*range(start, hi + 1, BLOCK_SIZE), *range(lo, start, BLOCK_SIZE)):
        block = range(base, base + BLOCK_SIZE)
        if block[-1] <= hi and busy.isdisjoint(block):
            return base
    raise ValueError(f"no {BLOCK_SIZE} free field ids in a row in {lo}–{hi}; type a first field id yourself")


def renamed_mod_description(xml: str, name: str) -> str:
    """``ModDescription.xml`` text with its ``<Name>`` and ``<InstallationPath>`` set to ``name``. A mod built
    under one folder name and installed or zipped under another kept the old name, so the Memoria launcher's
    list called a renamed mod "FF9CustomMap". Leaves the rest of the file as it was."""
    import re
    for tag in ("Name", "InstallationPath"):
        xml = re.sub(rf"<{tag}>[^<]*</{tag}>", lambda _m, t=tag: f"<{t}>{name}</{t}>", xml, count=1)
    return xml


def require_mod_folder(mod_root) -> None:
    """Raise ``ValueError`` when a folder holds nothing the game reads as a mod, or is the game's own folder.

    A mod's content is ``StreamingAssets/``, ``FF9_Data/`` or a root ``*Patch.txt``: a model- or world-only
    folder has no DictionaryPatch.txt and is still a mod."""
    root = Path(mod_root)
    if (root / "FF9_Launcher.exe").is_file():
        raise ValueError(f"{root} is the game's own folder, not a mod. Pick one mod folder inside it.")
    if not (any((root / d).is_dir() for d in ("StreamingAssets", "FF9_Data"))
            or any(p.is_file() for p in root.glob("*Patch.txt"))):
        raise ValueError(f"{root} is not a built mod folder: it has no StreamingAssets, FF9_Data or "
                         "DictionaryPatch.txt. Build first, then pack the folder the build wrote.")


def unfinished_mod_warnings(mod_root) -> "list[str]":
    """What makes a mod folder look like a build that did not finish; ``[]`` for a complete one.

    A build writes ModDescription.xml near its end, so a folder without one is a build that stopped part-way,
    or loose files the launcher will not list. A folder that was built before keeps that file, so there the
    build's own content record (:func:`ff9mapkit.stamp.verify`) is what tells."""
    from . import stamp
    from .journey import MERGED_DESCRIPTIONS
    root = Path(mod_root)
    warns = [*_battles_missing(root), *_songs_missing(root)]
    md = root / "ModDescription.xml"
    said = md.read_text(encoding="utf-8-sig", errors="replace") if md.is_file() else ""
    if any(d in said for d in MERGED_DESCRIPTIONS):
        return warns                     # merged by an older kit, it carries one campaign's record, which cannot match it
    if not md.is_file():
        warns.append("no ModDescription.xml, so the Memoria launcher will not list this mod. If a build stopped "
                     "part-way, build again before you share it.")
    rep = stamp.verify(root)
    # an install renames ModDescription.xml for its folder, so that file differing means nothing
    # (and a .bak never reaches the zip)
    drift = [f for f in (*rep.missing, *rep.changed, *rep.extra)
             if f != "ModDescription.xml" and not f.endswith(".bak")]
    if drift:
        warns.append(f"{len(drift)} file(s) are not as the last finished build left them "
                     f"({', '.join(drift[:3])}{', ...' if len(drift) > 3 else ''}). If a build "
                     "stopped part-way, build again before you share it.")
    return warns


def _battles_missing(root) -> "list[str]":
    """The battles that rooms of a mod start and that somebody who installs it would not have."""
    from .deploystack import battles_missing
    return [f"{', '.join(rooms[:3])}{f' and {len(rooms) - 3} more' if len(rooms) > 3 else ''} "
            f"{'starts' if len(rooms) == 1 else 'start'} battle {n}, which neither this mod nor the original game has. It would "
            f"break off with an error while it loads. Give it a [[battle]] row in the campaign.toml of that room, or deploy it "
            f"into this folder, and pack again."
            for n, rooms in sorted(battles_missing(root).items())]


def _songs_missing(root) -> "list[str]":
    """The songs that rooms and battles of a mod ask for and that somebody who installs it would not have."""
    from .deploy import songs_missing_warning
    from .deploystack import songs_missing
    return songs_missing_warning(songs_missing(root), "neither this mod nor the original game has").splitlines()


def numbers_moved(mod_root, out_path, *, name=None) -> str:
    """Why the saves of players would not fit the zip that is about to be made of ``mod_root``, or ``""``: some of its rooms
    or stories had other numbers in the last one (:mod:`ff9mapkit.stamp`). That is the newest zip of this mod in the folder
    where ``out_path`` goes, which may be the very file that is about to be replaced."""
    from . import stamp
    rooms, last = stamp.members(mod_root), ("", None, [])
    top = (name or "").strip() or Path(mod_root).resolve().name
    for z in sorted(Path(out_path).resolve().parent.glob("*.zip")) if rooms else ():
        for folder, record in stamp.zipped(z):
            there, where = stamp.rooms_in(stamp.Copies({folder: stamp.rows_of(record)}, (top,)), rooms)
            if any(where) and str(record.get("built_utc", "")) >= last[0]:
                last = str(record.get("built_utc", "")), z, there
    moved = stamp.moved(rooms, last[2])
    return moved.refusal(f"the last zip, {last[1].name}", last[1]) if moved.blocking else ""


def _converted_atlases(mod_root: Path, tile_size: int) -> dict:
    """``{file: bytes to ship instead}`` for a zip whose rooms are packed at ``tile_size``: each forked room's
    atlas that is not already, and the build record brought into step. A room that cannot be converted raises --
    a zip that claims to be for these players must not hold a scrambled room."""
    import hashlib
    import json

    from . import stamp
    from .scene.tilesize import repack_room
    out: dict = {}
    for atlas in sorted(mod_root.glob("StreamingAssets/assets/resources/FieldMaps/FBG_*/atlas.png")):
        scene = next(atlas.parent.glob("*.bgs.bytes"), None)
        if scene is None:
            continue
        old = atlas.read_bytes()
        try:
            new = repack_room(old, scene.read_bytes(), tile_size)
        except Exception as e:                             # noqa: BLE001 -- PIL / struct errors, named by room
            raise ValueError(f"{atlas.parent.name}: its background could not be converted ({e})") from e
        if new is not old:
            out[atlas] = new
    record = stamp.stamp_path(mod_root)
    if out and record.is_file():
        try:
            doc = json.loads(record.read_text(encoding="utf-8"))
            files = doc["files"]
        except (OSError, ValueError, KeyError, TypeError):
            return out                                     # no usable record: nothing to keep in step
        for p, data in out.items():
            rel = p.relative_to(mod_root).as_posix()
            if rel in files:
                files[rel] = hashlib.sha256(data).hexdigest()[:stamp._DIGEST_CHARS]
        out[record] = (json.dumps(doc, indent=2) + "\n").encode("utf-8")
    return out


#: ``pack --moguri``: which players a zip is for -> (tile size, what the file name gains)
AUDIENCES = {"with": (64, "-with-moguri"), "without": (32, "-without-moguri")}


def pack_for(mod_root, out_path, audience: str, *, name=None) -> "list[tuple[Path, str]]":
    """Zip a mod for players ``"with"`` Moguri Mod, ``"without"`` it, or ``"both"`` (two zips, named
    ``<out>-with-moguri.zip`` and ``<out>-without-moguri.zip``; the mod folder inside has one name). Returns
    ``[(zip, audience)]``. A mod with no forked backgrounds of its own suits everyone: one plain zip, audience
    ``"everyone"``."""
    from .deploystack import native_tile_sizes
    out_path = Path(out_path)
    if Path(mod_root).is_dir() and not native_tile_sizes(mod_root):
        return [(pack_mod(mod_root, out_path, name=name), "everyone")]
    if audience != "both":
        return [(pack_mod(mod_root, out_path, name=name, tile_size=AUDIENCES[audience][0]), audience)]
    return [(pack_mod(mod_root, out_path.with_name(out_path.stem + tail + (out_path.suffix or ".zip")),
                      name=name, tile_size=size), who) for who, (size, tail) in AUDIENCES.items()]


def pack_mod(mod_root, out_path, *, name=None, tile_size=None) -> Path:
    """Zip a built mod folder for distribution. Returns the zip path.

    The archive contains the mod folder itself (so unzipping next to FF9_Launcher.exe installs
    it). ``name`` overrides the folder name INSIDE the zip — Memoria identifies a mod by that
    folder name (``Memoria.ini FolderNames``), so a campaign staged at the default ``dist/``
    should be packed with the real mod name, not shipped as a folder called ``dist``. Skips
    ``*.bak``, editor leftovers and the game's own copies of songs. Refuses a folder that is not a mod (:func:`require_mod_folder`).

    ``tile_size`` (32 or 64) ships every forked room's background packed for a game set to that size
    (:mod:`scene.tilesize`), and the build record with it, so ``verify-build`` still knows the player's copy.
    The folder on disk is not changed.
    """
    from . import stamp
    mod_root = Path(mod_root).resolve()
    if not mod_root.is_dir():
        raise FileNotFoundError(mod_root)
    top = (str(name).strip() if name else "") or mod_root.name    # whitespace-only -> the folder's own name
    if "/" in top or "\\" in top:
        raise ValueError(f"--name must be a bare folder name, not a path: {top!r}")
    require_mod_folder(mod_root)                 # before the zip is opened: a refusal leaves no file behind
    out_path = Path(out_path)
    swapped = _converted_atlases(mod_root, tile_size) if tile_size else {}      # before the zip is opened, too
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(mod_root.rglob("*")):
            if p.is_dir() or p.suffix in (".bak",) or p.name.endswith(".prefix.bak") or stamp.made_by_game(p):
                continue
            arc = str(Path(top) / p.relative_to(mod_root))
            if p in swapped:
                zf.writestr(arc, swapped[p])
                continue
            if p.parent == mod_root and p.name == "ModDescription.xml":      # named for the folder it ships as
                zf.writestr(arc, renamed_mod_description(p.read_text(encoding="utf-8-sig"), top))
                continue
            zf.write(p, arcname=arc)
    return out_path


_FIELD_TOML_TEMPLATE = '''\
# {title} — a custom FF9 field. Compile with:  ff9mapkit build {fname}
#
# Human-supplied (Hard Constraint): paint the background layer PNGs and (optionally) model the
# walkmesh in Blender. `ff9mapkit guide --pitch {pitch} ...` prints where the floor lands on
# the painted canvas so you can paint to match.

{format_line}               # the field.toml format: a newer kit upgrades it, an older one refuses it

[field]
id = {field_id}          # custom field id (>= 4000; claim a block for your mod, see docs)
name = "{name}"          # -> FBG_N{area}_{name} (background) + EVT_{name}.eb (script)
area = {area}            # must be >= 10
# text_block (the field's dialogue mesID) defaults to the field's own id and is auto-registered.
# Only set it to share dialogue with another field, or to carry a donor's block on a fork.
title = "{title}"

[camera]
entry_settle = "auto"   # computed hold: the camera settles behind the entry fade
pitch = {pitch}          # downward tilt (degrees); below 0 looks up. Lint notes one outside 0 to 50, as a third of the game's are
distance = 4500
fov = 42.2
[camera.frame]
back = 205               # painted-canvas rows the floor's back/front edges sit on
front = 432

[walkmesh]
# The walkmesh is in TRUE world coords = where the painted floor is (frame = "world"): the player
# renders exactly on it, no fudge (measured in-game, Session 18). `quad` = the floor's 4 corners,
# matching the placeholder floor below. Swap for an exported Blender mesh with `obj = "walkmesh.obj"`.
quad = {quad}
frame = "world"

[[layers]]               # background layers, back-to-front (z = depth; smaller = nearer)
image = "art/back.png"   # PLACEHOLDER (solid) -- repaint to match your camera
z = 4000
[[layers]]
image = "art/floor.png"  # PLACEHOLDER (checkerboard floor) -- repaint to match your camera
z = 3000

[player]
spawn = [0, {spawn_z}]

# [[npc]]
# name = "Someone"
# preset = "vivi"
# pos = [0, -700]
# dialogue = "Hello there."

# [[gateway]]
# to = 100               # warp to this field id
# entrance = 0
# zone = [[-1100, -2400], [1100, -2400], [1100, -1750], [-1100, -1750]]
'''


_DISTANCE, _FOV, _BACK, _FRONT = 4500.0, 42.2, 205, 432   # template camera defaults (match the toml)


def scaffold_frame(pitch: float):
    """The scaffold's template camera at ``pitch`` and the floor it frames: ``(camera, frame)``.

    Raises ValueError when that camera cannot frame the template rows (a near-level or upturned pitch:
    the floor's back row is then above the horizon, and no quad exists). :func:`new_project` solves
    through here; the Workspace's New Field dialog asks the same question BEFORE it closes, so an
    unframeable pitch is refused while the author's other values are still on screen.
    """
    from .scene import guide
    camera = guide.make_camera(pitch, _DISTANCE, fov_x_deg=_FOV)
    try:
        frame = guide.frame_floor(camera, back_canvas_y=_BACK, front_canvas_y=_FRONT)
    except ValueError as e:
        raise ValueError(f"camera pitch {pitch:g} deg cannot frame the scaffold's template floor "
                         f"(canvas rows {_BACK}/{_FRONT} at distance {_DISTANCE:g}, fov "
                         f"{_FOV}): {e}") from e
    return camera, frame


def new_project(name: str, dest, *, field_id: int | None = None, area: int = 11,
                pitch: float = 48.0, title: str | None = None, placeholder_art: bool = True) -> Path:
    """Scaffold a new field project under ``dest/<name>/``. Returns the project dir.

    The walkmesh quad is ALWAYS derived from the template camera frame, so the scaffold's mesh
    matches the camera its own toml declares. With ``placeholder_art`` (default) it also writes
    PLACEHOLDER ``art/back.png`` + ``art/floor.png`` (pure stdlib, no PIL) so the project BUILDS and
    is walkable straight away -- the human then replaces the art with painted layers.

    Raises ValueError if that camera cannot frame the template rows (a near-level ``pitch``: the
    floor's back row is then above the horizon, and no quad exists). This used to be swallowed, and
    the scaffold silently fell back to a HARD-CODED quad -- so `ff9mapkit new --pitch 15` shipped a
    plausible-looking room whose mesh did not match its camera, and (because the old solver was
    broken below ~30 deg pitch, not because 15 deg is unframeable) that was the common case, not the
    extreme one. A scaffold that cannot be framed must say so, not guess a floor.
    """
    title = title or name
    if why := name_problem(name):
        raise ValueError(f"{name!r}: {why}")
    if not 10 <= int(area) <= 99:
        raise ValueError(f"area must be 10-99 (got {area}): the game reads exactly two digits of the area, so "
                         "a single-digit area black-screens and a three-digit one loads another area's art")
    if field_id is None:
        field_id = suggest_base(name)
    proj_dir = Path(dest) / name
    fname = f"{name.lower()}.field.toml"

    from .scene import guide, placeholder
    camera, frame = scaffold_frame(pitch)   # solved BEFORE any mkdir, so a refusal leaves nothing behind
    (proj_dir / "art").mkdir(parents=True, exist_ok=True)
    quad = [[int(x), int(z)] for (x, z) in guide.walkmesh_corners(frame)]
    spawn_z = int(round((frame.zb + frame.zf) / 2))
    wrote_art = False
    if placeholder_art:
        placeholder.write_placeholders(camera, frame, proj_dir / "art" / "back.png",
                                       proj_dir / "art" / "floor.png")
        wrote_art = True

    quad_toml = "[" + ", ".join(f"[{x}, {z}]" for x, z in quad) + "]"
    (proj_dir / fname).write_text(
        _FIELD_TOML_TEMPLATE.format(name=name, area=area, field_id=field_id, pitch=pitch,
                                    title=title, fname=fname, quad=quad_toml, spawn_z=spawn_z,
                                    format_line=_fileformat.stamp("field")),
        encoding="utf-8", newline="\n")
    if wrote_art:
        readme = (
            "PLACEHOLDER background art (back.png = solid slate, floor.png = perspective checkerboard)\n"
            "was generated by `ff9mapkit new` so the project builds + is walkable right away.\n"
            "REPLACE back.png and floor.png with your painted layers (same size/aspect).\n\n"
            "Run  ff9mapkit guide --pitch <p> --png guide.png  for a paint guide showing exactly\n"
            "where the floor + its edges land on the canvas for your camera.\n")
    else:
        readme = (
            "Place your painted background layer PNGs here (back.png, floor.png, ...).\n"
            "Run  ff9mapkit guide --pitch <p> --png guide.png  to get a paint guide that shows\n"
            "exactly where the floor and its edges land on the canvas for your camera.\n")
    (proj_dir / "art" / "README.txt").write_text(readme, encoding="utf-8", newline="\n")
    return proj_dir
