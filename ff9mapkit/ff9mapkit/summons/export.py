"""The user-facing OFFLINE export surface for the summon-transplant study (TRANSPLANT.md section 3.3 /
milestone ladder rung 2): turn a caller-supplied stock ``ef###.bytes`` creature into a Blender-openable
glTF ``.glb``.

Two exporters, both driving the kit's own proven glTF writer (``models.gltf.emit_model_gltf``) so a summon
reuses every bit of the model edit loop's emission machinery without touching its p0data reads:

  * :func:`export_summon_glb` -- the FULL creature: skeleton (``bone000..bone09N``) + rigid one-bone-per-
    vertex skinned mesh + every decoded motion clip, so a modder can open, scrub and study the real dragon.
  * :func:`export_rig_ref`   -- the 93-bone RIG REFERENCE only (skeleton + rest pose + ``bone{NNN:D3}``
    names, NO stock mesh, NO clips) -- the armature the user skins their OWN mesh onto for the hybrid /
    baked-clip transplant (TRANSPLANT.md section 2.2). Same rig as the full export, geometry stripped.

PROVENANCE (TRANSPLANT.md section 5, STRICT): this module is committable CODE -- it reads a caller-supplied
LOCAL blob (a stock ``ef###.bytes`` read from the user's OWN install, kept only in the local summon
folder) and embeds zero game bytes. But its OUTPUT is stock-derived Square-Enix content (the
dragon's mesh / rig / baked clips), so both exporters DEFAULT their output under
:data:`DEFAULT_OUT_DIR` (per-user: ``%LOCALAPPDATA%\\ff9mapkit\\summons`` on Windows) and REFUSE
(:class:`SummonExportError`) any output path inside a committable/distributable location -- the git repo
tree, a Memoria mod folder (a ``StreamingAssets`` tree), or the FF9 install. There is deliberately NO ``--force`` override: a
stock-creature export must never land somewhere it could be committed or shipped.
"""
from __future__ import annotations

import os
import re
import struct
from pathlib import Path
from typing import List, Optional, Tuple

from .. import config
from ..models import gltf as _gltf
from ..models._gltf_io import GltfBuffer
from . import build, container, motion, texture

__all__ = [
    "SummonExportError", "DEFAULT_OUT_DIR", "SUMMON_DIR_ENV", "LEGACY_OUT_DIR", "resolve_out_dir",
    "DEFAULT_SCALE", "DEFAULT_FPS",
    "assert_local_only", "default_out", "resolve_textures",
    "export_summon_glb", "export_rig_ref",
]

#: The environment variable that names the summon working folder outright (any machine, any OS).
SUMMON_DIR_ENV = "FF9MAPKIT_SUMMON_DIR"

#: The folder the summon tools used before they had a per-user home: the developer's SCRATCH tree. Still
#: honoured when it EXISTS (its staged reskin/rescore revert chains and extracted ``ef###.bytes`` live
#: there), never created: a fresh machine falls through to the per-user folder.
LEGACY_OUT_DIR = (Path(r"C:/gd/SCRATCH/summon-transplant") if os.name == "nt"
                  else Path.home() / "SCRATCH" / "summon-transplant")


def resolve_out_dir(environ=None, *, legacy: Path = LEGACY_OUT_DIR, user_dir=None) -> Path:
    """The local-only summon working folder: ``$FF9MAPKIT_SUMMON_DIR`` when set; else :data:`LEGACY_OUT_DIR`
    when that folder already exists; else the per-user ``summons`` folder (``%LOCALAPPDATA%\\ff9mapkit\\
    summons`` on Windows). Pure lookup -- creates nothing. ``environ``/``legacy``/``user_dir`` are seams."""
    env = os.environ if environ is None else environ
    named = (env.get(SUMMON_DIR_ENV) or "").strip()
    if named:
        return Path(named).expanduser()
    if legacy.is_dir():
        return legacy
    if user_dir is None:
        from ..provision import _user_dir as user_dir
    return Path(user_dir("summons"))


# The local home for every stock-derived summon export (TRANSPLANT.md section 5): every exporter, staging
# mirror and the overlay lane's donor read land under it. Not inside any repo, mod folder, or the FF9
# install -- so the guard below never refuses the default. Resolved once at import (the staging bases of
# repaint/rescore/reskin/retime derive from it); tests pin it through :data:`SUMMON_DIR_ENV`.
DEFAULT_OUT_DIR = resolve_out_dir()
DEFAULT_SCALE = _gltf.DEFAULT_SCALE           # 0.01 -- FF9's hundreds-of-units models -> a few Blender metres
DEFAULT_FPS = build.DEFAULT_FPS               # 15.0 -- a preview playback default, not a measured tick rate


class SummonExportError(RuntimeError):
    """Raised for a bad blob (no creature package / parser drift) or a refused output path."""


# --------------------------------------------------------------------------- the local-only WRITE guard
_REFUSE_MSG = (
    "refusing to write a stock-creature export to {out}\n"
    "  ({why}).\n"
    "  A summon export is Square-Enix content -- it must stay LOCAL (the default is {default}).\n"
    "  Point --out somewhere outside the repo / a mod folder / the FF9 install, or drop the flag to use "
    "the default. (There is no --force: this is a provenance rule, not a safety prompt.)"
)


def _within(child: Path, parent: Path) -> bool:
    """True if ``child`` is ``parent`` or lives under it (pure path test, no I/O)."""
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def assert_local_only(out_path, *, game=None, default=None) -> Path:
    """Refuse a stock-creature export bound for a committable / distributable location; else return the
    resolved output path. A location is refused when it is:

      1. inside a git repo (any ancestor holds a ``.git`` file OR dir -- catches the kit itself, this
         worktree, and any other checkout, without hardcoding the repo root);
      2. inside a Memoria mod folder -- any ``StreamingAssets`` segment on the path; or
      3. inside the FF9 install: the one ``game`` names (the install a command was pointed at), and the
         auto-resolved one (when resolvable; absent an install, checks 1+2 stand).

    ``default`` is the location the refusal names as the safe default (``DEFAULT_OUT_DIR`` when None --
    another exporter passes its own). The default :data:`DEFAULT_OUT_DIR` passes all three by construction.
    """
    p = Path(out_path).resolve()
    default = default if default is not None else DEFAULT_OUT_DIR
    for anc in (p, *p.parents):                          # 1) a git checkout == committable source tree
        if (anc / ".git").exists():
            raise SummonExportError(_REFUSE_MSG.format(
                out=p, why=f"inside the git repo at {anc}", default=default))
    if any(seg.lower() == "streamingassets" for seg in p.parts):   # 2) a mod folder
        raise SummonExportError(_REFUSE_MSG.format(
            out=p, why="inside a Memoria mod folder (a StreamingAssets tree)", default=default))
    installs = [Path(game).resolve()] if game is not None else []
    try:                                                  # 3) the FF9 install (best-effort -- may be absent)
        installs.append(config.find_game_path().resolve())
    except config.ConfigError:
        pass
    for inst in installs:
        if _within(p, inst):
            raise SummonExportError(_REFUSE_MSG.format(
                out=p, why=f"inside the FF9 install at {inst}", default=default))
    return p


def resolve_ef(token, *, game=None, reader=None) -> Path:
    """The ``ef`` argument of ``summon-export`` / ``summon-rig-ref`` as a file: a path to an ``ef###.bytes``
    as given, or an effect NUMBER (``227`` / ``ef227``) read out of the install's ``resources.assets`` and
    saved as ``<DEFAULT_OUT_DIR>/ef227.bytes`` -- the local-only folder the exports default to, and where the
    overlay lane looks for its donor. Tutorial 11 used to say "copy ef227.bytes out of your install
    yourself", but it is a TextAsset inside resources.assets: there was no file to copy."""
    p = Path(str(token))
    if p.is_file():
        return p
    m = re.fullmatch(r"(?:ef)?(\d{1,3})(?:\.bytes)?", p.name, flags=re.IGNORECASE)
    if m is None or (len(p.parts) > 1):
        raise FileNotFoundError(f"{token} not found -- give an ef###.bytes file, or an effect number such as "
                                "227 to read it from your install")
    ef = int(m.group(1))
    dest = DEFAULT_OUT_DIR / f"ef{ef:03d}.bytes"
    if dest.is_file():
        return dest
    if reader is None:
        from .rescore import read_stock_effect as reader
    blob, _src = reader(ef, game=game)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(blob)
    return dest


def default_out(ef_bytes_path, *, rig: bool = False) -> Path:
    """The default local output path for an ``ef###.bytes`` input: ``<DEFAULT_OUT_DIR>/<stem>[_rig].glb``."""
    stem = Path(ef_bytes_path).stem
    return DEFAULT_OUT_DIR / f"{stem}{'_rig' if rig else ''}.glb"


# --------------------------------------------------------------------------- shared read + rest-pose helper
def _read_creature(ef_bytes_path) -> Tuple[bytes, "container.ModelPackage", "container.Geom"]:
    """Read the local blob and reach its creature package + GEOM, or raise :class:`SummonExportError`."""
    try:
        blob = Path(ef_bytes_path).read_bytes()
    except OSError as e:
        raise SummonExportError(f"cannot read {ef_bytes_path}: {e}") from e
    try:
        mp = container.creature_package(blob)
        if mp is None:
            raise SummonExportError(
                f"{ef_bytes_path} carries no creature (no id-4 + id-5 model package) -- it is not a "
                f"summon-creature effect. Try a creature effect like ef227 (Bahamut) / ef261 (Odin).")
        g = container.creature_geom(blob, mp)
    except (container.ContainerError, struct.error) as e:
        raise SummonExportError(f"{ef_bytes_path}: not a well-formed ef###.bytes container ({e})") from e
    return blob, mp, g


def _rest_angles(blob: bytes, g: "container.Geom", mp: "container.ModelPackage",
                 rest: str) -> Optional[List[Tuple[int, int, int]]]:
    """Resolve the ``rest`` knob to a per-node angle list (or None = identity). TRANSPLANT.md 3.1's
    "clip[0]f0" option gives a recognizable posed dragon instead of the straight-identity default."""
    if rest in (None, "", "identity"):
        return None
    if rest == "clip0":
        if mp.motion_count == 0:
            raise SummonExportError("rest='clip0' needs at least one motion clip, but this creature has none")
        clip0 = motion.read_clip_header(blob, 0, mp.motion_file_offsets[0])
        return build.rest_angles_from_clip(blob, g.bone_count, clip0, frame=0)
    raise SummonExportError(f"rest must be 'identity' or 'clip0' (got {rest!r})")


def resolve_textures(blob: bytes, mp: "container.ModelPackage", textures: bool):
    """The ``textures`` knob -> ``(part_images | None, notes)``. ON BY DEFAULT, but only when the package's
    texture block actually satisfies the decode laws (:func:`ff9mapkit.summons.texture.texture_check`) --
    an undecodable creature falls back to the untextured export and SAYS WHY in ``notes`` (which the
    manifest carries as warnings). A wrongly-coloured dragon is worse than an untextured one, so this never
    guesses: the only two outcomes are "the documented 8bpp page layout" or "no textures"."""
    if not textures:
        return None, []
    chk = texture.texture_check(blob, mp)
    if not chk["decodable"]:
        return None, ["exported UNTEXTURED -- this creature's texture block is not the decoded 8bpp page "
                      "layout: " + "; ".join(chk["reasons"])]
    try:
        return texture.decode_pages(blob, mp), []
    except texture.TextureError as e:                            # e.g. Pillow missing
        return None, [f"exported UNTEXTURED -- {e}"]


def _select_clips(blob: bytes, mp: "container.ModelPackage", bone_count: int, geo_id: int, anims,
                  fps: float) -> list:
    """Which motion clips to embed -> the ``[(label, key, folder, clip)]`` tuple list
    ``models.gltf.emit_model_gltf`` consumes. ``folder == geo_id`` (a summon clip is never a donor-folder
    redirect, so it is never marked as one in the manifest). ``anims`` is 'all'/'auto' (every clip, file
    order), 'none'/'off' (no clips), or a comma/space list of clip INDICES."""
    if anims in (None, "none", "off"):
        return []
    decoded = build.adapt_all_clips(blob, mp, bone_count, fps=fps)     # every clip, in file order
    if anims in ("all", "auto", "", "default"):
        sel = list(range(len(decoded)))
    else:
        sel = []
        for tok in str(anims).replace(",", " ").split():
            if not tok.isdigit():
                raise SummonExportError(
                    f"--anims for a summon takes clip INDICES (0..{len(decoded) - 1}), 'all', or 'none' -- "
                    f"got {tok!r}")
            i = int(tok)
            if not (0 <= i < len(decoded)):
                raise SummonExportError(f"clip index {i} out of range (this creature has {len(decoded)} clips)")
            sel.append(i)
    return [(decoded[i]["name"], i, geo_id, decoded[i]) for i in sel]


# --------------------------------------------------------------------------- the two exporters
def export_summon_glb(ef_bytes_path, out_path, *, geo: str = "SUMMON", geo_id: int = 0, anims="all",
                      scale: float = DEFAULT_SCALE, rest: str = "identity", fps: float = DEFAULT_FPS,
                      bone_labels: bool = False, textures: bool = True) -> dict:
    """Export a stock summon creature ``ef###.bytes`` -> a Blender-openable ``.glb`` (skeleton + skinned
    mesh + decoded textures + motion clips). ``out_path`` is guarded LOCAL-ONLY (:func:`assert_local_only`).
    Returns the :func:`~ff9mapkit.models.gltf.emit_model_gltf` manifest, extended with ``clip_frames`` /
    ``rest`` / ``creature`` (``clip_frames`` and ``creature['clips']`` count only the clips actually
    EMBEDDED in the ``.glb`` -- a 1-frame clip carries no animation channel and is dropped, so both agree
    with ``anims``). ``anims`` = 'all' / 'none' / a clip-index list; ``rest`` = 'identity' / 'clip0';
    ``bone_labels`` off by default (raw ``bone{NNN:D3}`` names the retarget binds by); ``textures`` ON by
    default -- the creature's id-4 pages + CLUTs are decoded and embedded as one PNG per material part,
    falling back to the untextured export (with a manifest warning) on any creature whose texture block is
    not the documented 8bpp layout (:func:`resolve_textures`)."""
    out = assert_local_only(out_path)
    blob, mp, g = _read_creature(ef_bytes_path)
    rest_angles = _rest_angles(blob, g, mp, rest)
    part_images, tex_notes = resolve_textures(blob, mp, textures)
    model = build.adapt_model(blob, g, geo=geo, geo_id=geo_id, rest_angles=rest_angles,
                              part_images=part_images, v_offsets=mp.v_offset)
    clips = _select_clips(blob, mp, g.bone_count, geo_id, anims, fps)
    man = _gltf.emit_model_gltf(model, clips, GltfBuffer(), out, scale=scale, bone_labels=bone_labels)
    # emit_model_gltf DROPS any clip that yields no animation channel -- a rotation channel needs >=2 keys, so
    # a 1-frame clip embeds nothing (3 of the 24 stock creatures carry such clips: ef381 has 4, ef184/ef447
    # are single 1-frame clips). Report clip_frames / creature.clips over ONLY the clips that actually reached
    # the .glb (``man["anims"]``, matched by the summon clip's unique "clip{i}" label), so clip_frames,
    # creature.clips, ``man["anims"]`` and the .glb's animation count all agree -- a caller can enumerate the
    # embedded clips from any of them without over-counting the dropped 1-frame clips.
    embedded = set(man["anims"])
    kept = [c for _l, _k, _f, c in clips if _l in embedded]
    man["clip_frames"] = [len(c["bones"]["bone000"]["rot"]) for c in kept]
    man["rest"] = "identity" if rest_angles is None else rest
    man["creature"] = {"bones": g.bone_count, "meshes": g.mesh_count,
                       "verts": sum(m.n_vert for m in g.meshes), "clips": len(kept),
                       "parts": mp.part_count, "textured": part_images is not None}
    man["warnings"] = list(man.get("warnings") or []) + tex_notes
    return man


def export_rig_ref(ef_bytes_path, out_path, *, geo: str = "SUMMON", geo_id: int = 0, rest: str = "identity",
                   scale: float = DEFAULT_SCALE, bone_labels: bool = False) -> dict:
    """Export ONLY the summon's rig reference -> a ``.glb`` with the N-bone skeleton (``bone{NNN:D3}``
    names, parent tree, rest pose) and NO stock mesh, NO clips -- the armature the user skins their own
    mesh onto (TRANSPLANT.md section 2.2). Pass ``rest="clip0"`` for that: the default rest puts every bone
    on one straight line, which no mesh can be modelled around. Same rig the full export carries, geometry stripped; still
    stock-derived, so ``out_path`` is guarded LOCAL-ONLY. Returns the emit manifest (``meshes`` == 0)."""
    out = assert_local_only(out_path)
    blob, mp, g = _read_creature(ef_bytes_path)
    rest_angles = _rest_angles(blob, g, mp, rest)
    model = build.adapt_model(blob, g, geo=geo, geo_id=geo_id, rest_angles=rest_angles)
    model = dict(model)
    model["meshes"] = []                                  # skeleton-only: strip the stock geometry + materials
    model["materials"] = []
    man = _gltf.emit_model_gltf(model, [], GltfBuffer(), out, scale=scale, bone_labels=bone_labels)
    man["rest"] = "identity" if rest_angles is None else rest
    man["creature"] = {"bones": g.bone_count, "meshes": 0, "verts": 0, "clips": 0}
    return man
