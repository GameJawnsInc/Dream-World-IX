"""Cutscenes -- ordered, control-locked scripted sequences.

This is the one thing the declarative content (NPCs / events / flags) can't express: a SEQUENCE that
runs in order. A cutscene runs its actions in order with the player's control disabled for the
duration, optionally once (flag-gated), triggered on field entry.

There are two flavours, by whether the cutscene declares a cast (``actors = [...]``):

* **Narration (no cast)** -- a standalone code entry whose function steps through *controller-
  level* actions that need no per-actor targeting: ``say`` (a dialogue/narration window),
  ``wait`` (pause N frames), ``set_flag`` (set a story flag). Triggered on load via ``InitCode``.
  This module builds it (:func:`build_body` / :func:`inject_cutscene`).

* **Cast scene (``actors = ["name", ...]``)** -- the CONDUCTOR (:mod:`ff9mapkit.content.conductor`):
  one central director code entry drives every cast member by uid via the ``*Ex`` opcode family;
  walk / path / teleport / face_player run as per-actor tags executed in the actor's own context.
  (The old single-actor loop-splice flavor -- ``actor = "<name>"`` -- was REMOVED in the #13 v3
  redesign: a one-name cast expresses it through the conductor, which is strictly more capable.)
  This module still supplies the shared actor-op primitives (:func:`actor_walk` / :func:`actor_teleport`
  / :func:`actor_animation` / :func:`actor_turn` / :func:`actor_face`) its tag bodies are built from.

Both grounded in the standard FF9 pattern -- ``DisableMove`` (0x2D) ... actions ... ``EnableMove``
(0x2E), flag-gated so a one-time scene doesn't replay -- and in real walk cutscenes (e.g. Gargan
Roo's Kuja walk function: SetWalkSpeed -> RunAnimation -> WaitAnimation -> InitWalk -> Walk).
"""

from __future__ import annotations

import struct

from .. import flags as _flags
from ..eb import EbScript, edit, opcodes
from . import region as _region
from . import event as _event

# Default flag for a "play once" cutscene: the SAVE-PERSISTENT Global bool (survives reloads), in the
# provably-safe custom band and clear of the event auto-once band (flags.AUTO_EVENT_BASE -- the band
# map lives there).
CUTSCENE_FLAG_CLASS = _region.GLOB_BOOL
DEFAULT_CUTSCENE_FLAG = _flags.AUTO_CUTSCENE_BASE   # GLOB (save-persistent) once-flag: plays once EVER
DEFAULT_CUTSCENE_MAP_FLAG = 80      # MAP-bit (transient, byte 10 -- clear of the field's init bits 144-159
                                    # and the camera Map-byte 24): replays each visit, still once per visit

PLAYER_UID = 250        # GetObjUID(250) resolves to the player's control character (engine convention)

# A field's Main_Init enables control then runs a ~16-frame entry FadeFilter; for the first frames
# the field is still fading + the smooth-frame-updater is settling actor positions. Issuing an actor
# Walk during that window makes the actor circle and never converge (its synchronous Walk then hangs
# -> softlock). So an ACTOR cutscene waits a warm-up before commanding the actor -- exactly what real
# entry cutscenes do (Main_Loop `Wait(...)` before RunScript). Tunable via `[cutscene] warmup = N`.
DEFAULT_WARMUP = 30     # frames (~1s @ 30fps); generous margin over the 16-frame entry fade


# A compulsory / auto-advance ATE (FF9's FORCED "Active Time Event" cutscene -- no menu, plays at a story
# beat, e.g. field 956 Gargant / the Festival-of-the-Hunt cluster) is an ordinary cutscene with two cosmetic
# ATE flourishes, both grounded byte-for-byte in the real grey mode-6 fields (`docs/ATE_SYSTEM.md` Flavor A):
#   * its dialogue windows carry the winATE caption flag (64) -> the "Active Time Event" header. This flag
#     is ALSO what makes the engine tag the closed dialog `isCompulsory` (ETb.ProcessATEDialog) -- the
#     defining, engine-recognized marker of a compulsory ATE.
#   * the body is bracketed `ATE(6) ... ATE(0)` (0xD7) -- the grey-unskippable HUD-icon arm (Gray+force; the
#     mode arg is a 3-bit flag word, not an enum -- &3==2 Gray, &4 force; see EIcon.cs:416-454 / ATE_SYSTEM.md).
#     (NB field 1901's Eiko ATE is the OPTIONAL Blue mode-1 menu hub, NOT this forced flavor -- don't mirror it.)
# TWO real templates for an auto-playing ATE (676-field byte sweep + the grey-unskippable re-classification,
# docs/ATE_SYSTEM.md):
#   * ate_mode = 6 (GREY + force-show) = the AUTHENTIC UNSKIPPABLE ATE and the DEFAULT -- the real game's forced
#     ATEs (field 956, the Festival-of-the-Hunt cluster) use ATE(6): a grey, force-shown icon that renders even
#     under the control-lock. It drives the bottom-left "ACTIVE TIME EVENT" HUD banner (ActiveTimeEvent.cs), whose
#     grey "ATE" sprite blinks 1s on / 1s off (DisplayGrayATEText) and shows NO press glyph. ★ in-game proven @30008.
#   * ate_mode = 1 (Blue, no force) = the opt-in quiet no-icon variant: mode 1's render gate
#     (`mode>0 && ((mode&4) || GetUserControl())`) FAILS under the control-lock, so no HUD banner shows -- the
#     winATE CAPTION window is the only marker (also proven @30008, before the mode-6 switch).
# AVOID ate_mode = 5 (Blue + force): a force-shown Blue icon re-flashes the "Press SELECT" glyph (the Blue
# coroutine), wrongly inviting a press during an auto-play. mode 2 is unused in the real game; the only grey is 6.
# (NB the kit holds ATE(6) armed across the whole body so the grey banner blinks throughout -- more legible than
# real 956, which clears it behind a white fade-in; this matches what players remember seeing.)
# Seen-state + the ATE80 trophy register only on a REAL field id (MappingATEID keyed on fldMapNo/SC) -- the wall.
# Mirrors `ate.WIN_ATE`; kept local to avoid importing the ate module (which imports choice -> region).
ATE_CAPTION_FLAG = 64
ATE_DEFAULT_MODE = 6     # ATE(mode) HUD arm. 6 = the authentic GREY UNSKIPPABLE banner (default, in-game proven
                         # @30008); 1 = opt-in quiet no-icon variant. Avoid 5 (Blue force-show re-flashes press glyph)

# How long the grey ATE banner shows as a pre-warp WARNING (real field 956 Gargan Roo: ATE(6) -> Wait(45) ->
# fade -> ATE(0) -> Field(scene)). ~1.5s @ 30fps.
ATE_WARN_FRAMES = 45
FORCED_ATE_TAG = 38      # player-entry func tag for the forced-ATE warp sequence (clear of the conductor's
                         # 19/20, the ladder's 17, the jump's 40)


def forced_ate_warp_body(target: int, *, mode: int = ATE_DEFAULT_MODE, frames: int = ATE_WARN_FRAMES,
                         title_txid: int | None = None, pre_warp: bytes = b"") -> bytes:
    """The forced-ATE player func body -- ``RunScript``'d from the trigger region (NOT run inline in the
    region). It MUST run in the player's delegated context because a region's own tag-2 body is stepped only
    while ``usercontrol == 1`` (``region.py``), so a ``DisableMove`` + ``Wait`` *inline in the region* FREEZES
    -- the Wait never counts down and the warp never fires (the in-game bug). A ``RunScript``'d func's Waits
    tick regardless of the lock (same reason the ladder/jump arcs are RunScript'd, not inlined).

    Real grey ATEs 956 (Gargan Roo) + 2211 (Palace/Dock) verified byte-for-byte:
    ``ATE(6) -> Wait(45) -> FadeFilter -> ATE(0) -> WindowAsync(0, winATE, title) -> Field``. The title there is a
    NON-BLOCKING async window (``WindowAsync``, not a press-to-continue ``WindowSync``) shown CENTERED (its
    centering is the .mes geometry ``[STRT=W,1][IMME][CENT=W]``, set in :func:`ff9mapkit.build.collect_text`).

    ONE faithful deviation: the real game opens that WindowAsync AFTER the fade because it's a MULTI-screen ATE,
    so the title rides the NEXT screen's fade-in. A single warp has no such screen -- a window opened on the
    already-black screen is cleared by ``Field()`` before it draws (in-game: "no title window"). So the kit shows
    the centered async title DURING the banner WARNING (before the fade), where it's actually on-screen -- same
    visible result (centered title + grey banner as the ATE triggers), still async + centered. The banner clears
    before the warp, so the destination scene has NO banner. Pair the trigger with a plain ``[cutscene]`` +
    ``exit_warp`` on ``target`` (it warps the player back).

    ``pre_warp`` (raw op bytes, e.g. ``behavior.TIMER_DISARM``) runs on the already-black screen just
    before the warp -- the build's countdown-HUD disarm slot on a ``[behavior] timer`` field."""
    title = (opcodes.window_async(0, ATE_CAPTION_FLAG, int(title_txid)) if title_txid is not None else b"")
    return (opcodes.ate(int(mode)) + title + opcodes.wait(int(frames))          # grey banner + centered title, the WARNING
            + opcodes.fade_filter(*_event.WARP_FADE) + opcodes.wait(25)         # fade to black (the proven warp fade)
            + pre_warp                                                          # e.g. the countdown disarm, under black
            + opcodes.ate(0) + opcodes.field(int(target)) + opcodes.RETURN)     # clear banner, warp to the scene


def forced_ate_region(zone, ate_tag: int = FORCED_ATE_TAG, *, player_uid: int = PLAYER_UID) -> bytes:
    """A type-1 TREAD region that fires the forced-ATE warp the moment the player walks in -- the ladder/jump
    dispatch shape: Init ``SetRegion`` / tread ``MOVEMENT_GATE; DisableMove; RunScriptSync(2, player, ate_tag)``.
    The lock is set HERE (the region), but the timed sequence runs in the RunScript'd player func (so its Waits
    tick). The func warps away, so control never returns to this region (the destination restores it). The
    trailing RETURN is runtime-unreachable (the sync callee ``Field()``s away, so the call never returns) but
    keeps the body structurally terminated for eblint's reachability check."""
    init = _region.set_region(zone) + opcodes.RETURN
    tread = (_region.MOVEMENT_GATE + opcodes.DISABLE_MOVE
             + opcodes.run_script_sync(2, int(player_uid), int(ate_tag)) + opcodes.RETURN)
    return _region.pack_entry_funcs([(0, init), (_region.RANGE_TAG, tread)])


def inject_forced_ate(data, zone, target: int, *, mode: int = ATE_DEFAULT_MODE,
                      title_txid: int | None = None, ate_tag: int = FORCED_ATE_TAG,
                      reserve_party_band: bool = False, pre_warp: bytes = b"") -> bytes:
    """Inject a forced-ATE warp-in (the faithful grey-ATE TRIGGER): graft the warp func onto the player entry
    as ``ate_tag``, append a tread region that fires it, and arm it. The banner WARNS, then warps to ``target``
    -- pair ``target`` with a plain ``[cutscene]`` + ``exit_warp`` to play the scene and return the player.
    Returns new .eb bytes. (Native/synth: the player entry + a normal slot. ``reserve_party_band`` seats the
    region below a verbatim fork's party band.)"""
    from .ladder import find_player_entry
    from . import object as _object
    z = [tuple(p) for p in zone]
    if len(z) == 4:                                            # IsInQuad-safe: double the last vertex
        z = z + [z[-1]]
    pe = find_player_entry(EbScript.from_bytes(data))
    data = edit.add_function(data, pe, ate_tag,
                             forced_ate_warp_body(int(target), mode=mode, title_txid=title_txid,
                                                  pre_warp=pre_warp))
    data, slot = _object.seat_entry(data, forced_ate_region(z, ate_tag),
                                    reserve_party_band=reserve_party_band)
    return edit.activate(data, opcodes.init_region(slot, 0))


def say(text_id: int, *, window: int = 1, flags: int = 128) -> bytes:
    """Step: open a dialogue/narration window showing ``text_id`` (blocks until the player dismisses).
    ``flags = 64`` (winATE) renders it with the "Active Time Event" caption (a compulsory-ATE window)."""
    return opcodes.window_sync(window, flags, text_id)


def wait(frames: int) -> bytes:
    """Step: pause for ``frames`` frames."""
    return opcodes.wait(frames)


def set_flag(idx: int, value: int = 1, *, flag_class=CUTSCENE_FLAG_CLASS) -> bytes:
    """Step: set a GlobBool story flag (advance/record state from within the scene)."""
    return _region.set_var(flag_class, idx, value)


# --- the screen shake, the sound effect and the flash (conductor-level, like wait: both flavors take them) ---
# THE SHAKE is stock's own: field scripts shake the screen by bouncing the camera a couple of pixels up and down with
# MoveCamera over a few frames each and a matching Wait (field 11's loop alternates the view centre's Y by 4 px, each
# move 2-4 frames). A kit room has no fixed view centre, so each bounce READS it -- CalculateScreenOrigin (0xEA) puts
# the view centre in B_SYSVAR[12]/[13], MoveCamera's own space -- and moves from there in the SAME tick (nothing else
# runs between two ops of one entry, so no other script's 0xA9 can clobber the registers; and no variable is needed,
# so it seats on any entry). The first bounce goes up by strength, then each goes 2 x strength the other way. A
# finished MoveCamera HOLDS the camera (studies/photo-mode), so the shake ends with ReleaseCamera, which glides back
# to the player's follow point -- the view before the shake, since the scene holds the player -- and cancels any
# drift; then follow resumes. Only Y moves: the engine clamps a MoveCamera's X under widescreen, never its Y.
EFFECT_STEP_KINDS = ("shake", "sound", "flash", "camera", "battle", "mechanism")
#: Ticks a scene waits after its ``battle`` step's fight returns, before its next step: the after-battle handler
#: (entry-0 tag 10) has resumed the room's objects and begun its fade-in by then.
BATTLE_RETURN_WAIT = 20
SHAKE_MAX_FRAMES = 240
SHAKE_PERIOD = 3                 # frames per bounce (stock: 2-4)
SHAKE_DEFAULT_STRENGTH = 2       # px each side of the view centre (stock field 11: +-2)
SHAKE_MAX_STRENGTH = 16
SHAKE_RELEASE = 4                # the ReleaseCamera glide home (cosine), then its Wait


def shake(frames: int, strength: int = SHAKE_DEFAULT_STRENGTH) -> bytes:
    """Step: shake the screen for about ``frames`` frames, ``strength`` px each way (see the note above)."""
    from ..eb import exprasm
    frames, strength = int(frames), int(strength)
    if not 1 <= frames <= SHAKE_MAX_FRAMES:
        raise ValueError(f"shake {frames} is outside 1..{SHAKE_MAX_FRAMES} frames")
    if not 1 <= strength <= SHAKE_MAX_STRENGTH:
        raise ValueError(f"shake strength {strength} is outside 1..{SHAKE_MAX_STRENGTH} px")
    x = exprasm.assemble("B_SYSVAR[12] B_EXPR_END")
    out = []
    for j in range(max(1, frames // SHAKE_PERIOD)):
        d = strength if j == 0 else 2 * strength
        y = exprasm.assemble(f"B_SYSVAR[13] const({d}) {'B_MINUS' if j % 2 == 0 else 'B_PLUS'} B_EXPR_END")
        out += [opcodes.calculate_screen_origin(), opcodes.move_camera(x, y, SHAKE_PERIOD, 0),
                opcodes.wait(SHAKE_PERIOD)]
    out += [opcodes.release_camera(SHAKE_RELEASE, 8), opcodes.wait(SHAKE_RELEASE)]
    return b"".join(out)


def sound(sound_id: int) -> bytes:
    """Step: play a sound effect -- RunSoundCode3 with the bank and pan/volume the kit's chests, inns and behaviors
    already play (content.chest: byte-faithful to stock fields 200/407). Fire and forget: the scene runs on at once,
    so a sound right before a line or a walk plays with it."""
    from .chest import RUN_SOUND_CODE3, SFX_BANK, SFX_PARAMS
    sid = int(sound_id)
    if not 0 <= sid <= 0xFFFF:
        raise ValueError(f"sound {sid} is outside 0..65535 (`ff9mapkit sfx-list`)")
    return opcodes.encode(RUN_SOUND_CODE3, SFX_BANK, sid, *SFX_PARAMS)


# THE FLASH is stock's own pulse: FadeFilter mode 4 (ADD: the screen lightens toward the colour) over N frames, a
# Wait(N + 1), then mode 5 back to (0, 0, 0) over M frames and a Wait(M + 1) -- the pairs (4, 24)/(5, 24) and
# (4, 8)/(5, 8) are the game's commonest (817 field scripts). The engine (SceneDirector.InitFade) keeps ONE active
# fade: bit 2 of the mode picks Sub (2) or Add (0), the colour lerps from the mode's last colour to the target over
# the frames, and ServiceFade lands it on the frame after the last -- hence the +1 Waits, as stock writes them. The
# third operand is read and discarded. A flash leaves the fade in Add mode at black, which draws exactly as the
# field's own Sub-at-black (both add or subtract nothing); stock leaves it so too, and the next field exit's fade
# (mode 6, Sub) switches back. The kit's `dim` brackets live inside one say step, so a flash can never land inside one.
FLASH_UP_MODE, FLASH_BACK_MODE = 4, 5
FLASH_MAX_FRAMES = 120
FLASH_WHITE = (255, 255, 255)


def flash(frames: int, back: int | None = None, color=FLASH_WHITE) -> bytes:
    """Step: lighten the screen toward ``color`` over ``frames`` frames, then back over ``back`` (default the same)."""
    frames = int(frames)
    back = frames if back is None else int(back)
    for what, v in (("flash", frames), ("back", back)):
        if not 1 <= v <= FLASH_MAX_FRAMES:
            raise ValueError(f"{what} {v} is outside 1..{FLASH_MAX_FRAMES} frames")
    r, g, b = (int(c) for c in color)
    if not all(0 <= c <= 255 for c in (r, g, b)):
        raise ValueError(f"flash color {color!r} needs three values 0..255")
    return (opcodes.fade_filter(FLASH_UP_MODE, frames, 0, r, g, b) + opcodes.wait(frames + 1)
            + opcodes.fade_filter(FLASH_BACK_MODE, back, 0, 0, 0, 0) + opcodes.wait(back + 1))


# THE CAMERA STEP (studies/photo-mode's laws, each proven in the game): MoveCamera (0x6F) scrolls the view centre to
# a canvas point over N ticks and then HOLDS it -- follow stays off -- until ReleaseCamera (0x70), which glides back to
# the player's follow point, computed once at issue. The build resolves the step's target (a marker, an NPC, [x, z],
# with an optional height) through the room's own camera (scene.cam.to_canvas: canvas px, MoveCamera's own space) and
# clamps it to the camera's viewport box, because the engine never clamps a scripted Y (and X only under widescreen).
# Cosine easing (type 8) both ways; a duration is 1..255 (0 divides by zero). ``camera = "player"`` is the release.
# A scene that ends with the camera still held releases it itself (CAMERA_HOME_FRAMES) BEFORE its unlock: the player
# is still held, so the one-shot release target cannot go stale (photo mode's tracking-release snap needs a player who
# walks during the glide).
CAMERA_DEFAULT_FRAMES = 30
CAMERA_MAX_FRAMES = 255
CAMERA_HOME_FRAMES = 16


def camera_op(s: dict) -> bytes:
    """The camera op of a resolved camera step (``_cam`` = (canvas x, canvas y), or None for the release), no wait."""
    n = int(s.get("frames", CAMERA_DEFAULT_FRAMES))
    if s.get("follow") and not s.get("_cam_chain"):
        raise ValueError(f"camera step {s!r}: follow = true works only in a cast scene, with_prev beside that "
                         f"actor's walk or path")
    if "_cam" not in s:
        raise ValueError(f"camera step {s!r} was not resolved (the build resolves its target through the room's camera)")
    if s["_cam"] is None:
        return opcodes.release_camera(min(n, 254), 8)
    cx, cy = s["_cam"]
    return opcodes.move_camera(int(cx), int(cy), n, 8)


def camera_holds(steps) -> bool:
    """True when the last camera step of ``steps`` leaves the camera held (a pan with no release after it)."""
    last = None
    for s in steps:
        if isinstance(s, dict) and "camera" in s:
            last = s
    return last is not None and last.get("_cam") is not None


def camera_home() -> bytes:
    """The scene-end release of a held camera: glide back to the player, then wait it out (the player is held)."""
    return opcodes.release_camera(CAMERA_HOME_FRAMES, 8) + opcodes.wait(CAMERA_HOME_FRAMES)


def effect_step(s: dict) -> bytes:
    """The bytes of a ``shake``, ``sound``, ``flash``, ``camera``, ``battle`` or ``mechanism`` step (both flavors call
    this one place). A mechanism's own bytes come from the build (``_code``: ``build._resolve_mechanism_steps``)."""
    if "mechanism" in s:
        if "_code" not in s:
            raise ValueError(f"cutscene step {s!r}: names no [[mechanism]] of this field")
        return bytes(s["_code"])
    if "camera" in s:
        return camera_op(s) + opcodes.wait(int(s.get("frames", CAMERA_DEFAULT_FRAMES)))
    if "battle" in s:
        # Battle(0, scene): the bare op stock's own scripted fights use (the engine owns the swirl). The engine
        # advances the script past the op before it leaves for the battle scene, so the scene RESUMES here when
        # the fight is over -- still holding control, its cast where they stood. A lost fight never returns.
        return opcodes.encode(0x2A, 0, int(s["battle"])) + opcodes.wait(BATTLE_RETURN_WAIT)
    if "shake" in s:
        return shake(s["shake"], s.get("strength", SHAKE_DEFAULT_STRENGTH))
    if "flash" in s:
        return flash(s["flash"], s.get("back"), s.get("color", FLASH_WHITE))
    return sound(s["sound"])


# The step kinds that CARRY AN AUTHORED LINE, and so consume one txid each. `compile_steps` reads
# ``txids`` positionally, so every site that counts, slices, or registers scene text must agree with it
# exactly -- a miscount doesn't fail the build, it silently shifts every later line onto the wrong entry.
# There were six independent ``"say" in s`` tests before ``open`` existed; they all route through here now.
TEXT_STEP_KINDS = ("say", "open")

# The multi-window + signal verbs. Like say/wait/set_flag these are CONDUCTOR-level (they act on the
# window system and the global signal, not on an actor), so both the narration and the cast flavors
# accept them and neither requires an `actor`.
# ``set_signal`` (not ``signal``) is the script-side verb ON PURPOSE: ``signal`` is already the
# TEXT-side key that puts an [INCS]/[SIGL] tag inside a say/open line, and a step carrying both an
# action key and a text key would trip the one-action-per-step rule. The naming also matches the
# engine (SetDialogProgression) and the kit's own ``set_flag``.
WINDOW_STEP_KINDS = ("open", "close", "wait_window", "raise", "set_signal", "wait_signal")


def step_text(s):
    """The authored line a step carries (``say`` or ``open``), or ``None`` for an action-only step."""
    if not isinstance(s, dict):
        return None
    for k in TEXT_STEP_KINDS:
        if k in s:
            return s[k]
    return None


def text_steps(steps):
    """Just the line-carrying steps, in author order -- the order ``txids`` is consumed in."""
    return [s for s in (steps or []) if step_text(s) is not None]


# --- multi-window scene verbs (messages survey Tier-2 item 8) ----------------------------------------
# `say` is ONE window opened and waited on in a single blocking op. Stock's richer presentations all
# come from splitting that: open a window and keep running, so several stand at once (two speakers in
# unison, a hint held under rolling dialogue, staged countdown captions, HUD panels). The engine verbs
# are WindowAsync/Ex + CloseWindow + WaitWindow + RaiseWindows; these are their step-level wrappers.
def open_window(text_id: int, *, window: int = 1, flags: int = 128, actor_uid: int | None = None,
                raise_after: bool = False) -> bytes:
    """Step: open ``text_id`` in window ``window`` WITHOUT blocking -- the script runs on with the
    window still up. ``actor_uid`` attributes it to an actor (``WindowAsyncEx``; attribution needs the
    bubble bit 128, else the engine nulls the target). ``raise_after`` appends ``RaiseWindows``, which
    is needed only when a fade filter is up (THE RAISE LAW) -- and see
    :func:`ff9mapkit.eb.opcodes.raise_windows` for why it must be one raise per open, never a bare
    re-raise.

    An async window is the script's responsibility: close it (:func:`close_window`), wait it
    (:func:`wait_window`), or re-issue the same id to replace it. Leaving one open past the end of a
    scene leaves it on screen."""
    b = (opcodes.window_async_ex(actor_uid, window, flags, text_id) if actor_uid is not None
         else opcodes.window_async(window, flags, text_id))
    return b + (opcodes.raise_windows() if raise_after else b"")


def close_window(window: int) -> bytes:
    """Step: dispose window ``window`` (see :func:`ff9mapkit.eb.opcodes.close_window` for the two
    engine surprises -- it turns the page on a ``[PAGE]`` entry, and it blocks on a voiced window)."""
    return opcodes.close_window(window)


def wait_window(window: int) -> bytes:
    """Step: block until window ``window`` is gone -- the player's dismissal, a ``duration`` expiry, or
    a script close from another object. Waiting a window nothing ever closes hangs the script."""
    return opcodes.wait_window(window)


def raise_windows() -> bytes:
    """Step: lift the active windows above the fade-filter panel."""
    return opcodes.raise_windows()


# --- text-synchronized signals (messages survey Tier-2 item 7) ---------------------------------------
# THE SIGNAL-TIMEOUT LAW. A signal wait spins until the TEXT reaches a tag, and text is not a
# guaranteed event: a shorter translation may omit the tag, a skip may race it, a window may be
# replaced before its tag renders. Stock never trusts it -- 117 of the 319 signal waits across the 81
# fields that use them carry a frame countdown beside the condition
# (`while ((GetDialogProgression < 2) && (VAR_GlobUInt8_29 > 0))`, field 41 Zorn & Thorn @734), and
# the guard is seeded to 250 frames (~8s) at every one of them. So the kit's wait is guarded by
# construction: there is no unguarded form to author. The counter is a MAP int16 (transient, wiped on
# field load) rather than stock's save-backed global byte, so it can never leak into a save.
SIGNAL_GUARD_IDX = 68          # MAP Int16 at BYTE offset 68 (bytes 68-69) -- the spin-wait countdown. Map var
                               # indices are byte offsets, so the old 3 straddled the ladder's 2-3 and the
                               # Init position scratch (y 2-3, z 4-5); see tests/test_mapvar_layout.py
SIGNAL_GUARD_FRAMES = 250      # stock's own seed at every guarded wait site


def signal(value: int = 0) -> bytes:
    """Step: write ``ETb.gMesSignal`` (read back as sysvar 8). Stock's use is always ZERO-then-wait --
    the counting is done by the ``[INCS]`` tags inside the text, not by the script."""
    return opcodes.set_dialog_progression(value)


def wait_signal(target: int = 1, *, timeout: int = SIGNAL_GUARD_FRAMES,
                guard_idx: int = SIGNAL_GUARD_IDX) -> bytes:
    """Step: block until the text-side signal reaches ``target`` -- or until ``timeout`` frames pass.
    Compiles stock's exact guarded shape (THE SIGNAL-TIMEOUT LAW above)::

        set guard = timeout
        while ( (sysvar8 < target) && (guard > 0) ) { Wait(1) ; guard-- }

    ``timeout`` is in frames (~30/s). It is a CEILING, not a schedule: when the signal arrives the
    loop exits that frame. Pair with :func:`signal` (0) before opening the windows, so a stale value
    from an earlier beat cannot satisfy the wait immediately."""
    if int(timeout) <= 0:
        raise ValueError("wait_signal timeout must be a positive frame count -- an unguarded signal "
                         "spin can hang the field if the text never reaches its tag")
    cond = (bytes([_region.EXPR_OP])
            + _region.push_sysvar(_region.SYSVAR_MES_SIGNAL)
            + bytes([_region.T_CONST]) + _region._i16(int(target)) + bytes([_region.T_LT])
            + _region._push_var(_region.MAP_INT16, guard_idx)
            + bytes([_region.T_CONST]) + _region._i16(0) + bytes([_region.T_GT])
            + bytes([_region.T_ANDAND, _region.T_END]))
    body = opcodes.wait(1) + _region.dec_var(_region.MAP_INT16, guard_idx)
    return _region.set_var(_region.MAP_INT16, guard_idx, int(timeout)) + _region.while_block(cond, body)


# --- actor-context steps (v2) -- only valid inside an `actor` cutscene (run in the NPC's entry) ---
# How fast the actor rotates toward its destination while walking (omega, 0..255). High = the
# turn-while-walk arc shrinks to ~nothing, so a walk to a point BEHIND the actor turns and goes
# straight instead of orbiting it forever. This replaces a separate animated pre-turn
# (TurnTowardPosition/TimedTurn + WaitTurn), which can HANG at ~180deg (the animated big-turn path
# never completing -> WaitTurn stuck -> softlock). Self-converging + deterministic at exactly 180.
WALK_TURN_SPEED = 255


def actor_walk(x: int, z: int, speed: int | None = None) -> bytes:
    """Step: the actor walks to world (x, z).

    Sets a high walk-turn-speed first so the Walk rotates tightly toward the destination and walks
    straight (no arc), converging even when the target is directly BEHIND the actor -- without the
    animated pre-turn that hangs at ~180deg. ``StopAnimation`` clears the anim flags first so the
    engine actually swaps idle->walk while moving (else a player-cloned NPC glides in its idle pose).
    ``Walk`` blocks until arrival. Optional ``speed`` sets the walk movement speed. Uses the NPC's
    walk animation (set in its Init)."""
    pre = opcodes.set_walk_speed(int(speed)) if speed is not None else b""
    return (pre + opcodes.set_walk_turn_speed(WALK_TURN_SPEED) + opcodes.stop_animation()
            + opcodes.init_walk() + opcodes.walk(int(x), int(z)))


def actor_teleport(x: int, z: int) -> bytes:
    """Step: instantly move the actor to world (x, z) -- no walk animation -- then re-enable its
    walkmesh pathing (MoveInstantXZY disables it). Use it as a cutscene's FIRST step to place the
    actor off-screen for a walk-in (the kit handles the engine's POS3 Z-negation; a leading teleport
    runs before the warm-up so the actor settles off-screen rather than flashing at its spawn)."""
    return opcodes.move_instant_xzy(int(x), int(z), 0) + opcodes.set_pathing(1)


# Cutscene steps are NON-BLOCKING on the animation system: we never use WaitAnimation/WaitTurn,
# because they HANG if the actor's anim playback doesn't drive them to completion (a player-cloned
# NPC's walk/turn anims don't always engage -> WaitTurn/WaitAnimation never return -> softlock).
# An animation/turn is fired, then given a fixed hold instead of a blocking wait.
ANIM_HOLD = 40          # frames to let a played animation run before the next step (~1.3s)
TURN_SPEED = 16         # the engine's default turn speed (StartTurn: tspeed 0 -> 16)
TURN_HOLD = 24          # frames to let an animated turn play out before the next step (engine worst
#                         case ~ the turn clip's frame count at speed 16 for a >=90deg turn --
#                         EventEngine.StartTurn: num2 = (clipFrames << 4) / tspeed; small turns snap)


def actor_animation(anim: int, hold: int = ANIM_HOLD) -> bytes:
    """Step: play animation ``anim`` on the actor, then hold ``hold`` frames (RunAnimation + a fixed
    Wait -- NOT WaitAnimation, which hangs if the anim doesn't complete)."""
    return opcodes.run_animation(int(anim)) + opcodes.wait(int(hold))


def actor_turn(angle: int) -> bytes:
    """Step: face ``angle`` (0=south, 64=west, 128=north, 192=east), ANIMATED -- ``TimedTurn`` at the
    stock default speed + a fixed ``Wait`` hold, never ``WaitTurn`` (which hangs if the turn anim
    doesn't drive it to completion). Every kit NPC ships left/right turn clips (``build_npc_init``'s
    five anim setters), so the turn plays like a real cutscene turn; the hold keeps the next beat
    from starting mid-turn. (TurnInstant was the pre-2026-07 shape -- a hang guard from the
    player-clone NPC era, kept only where stock itself is instant: Init facing.)"""
    return opcodes.timed_turn(int(angle), TURN_SPEED) + opcodes.wait(TURN_HOLD)


def actor_face(uid: int = PLAYER_UID, speed: int = 16) -> bytes:
    """Step: turn the actor to face an object by UID (default 250 = the player), animated, non-blocking
    (no WaitTurn). Visible only if the turn anim engages; for a guaranteed instant facing use ``turn``."""
    return opcodes.turn_toward_object(int(uid), int(speed))


def compile_steps(steps, txids, *, say_flags: int = 128) -> bytes:
    """Compile ordered cutscene step dicts to bytes. Handles global steps (``say`` / ``wait`` /
    ``set_flag``) and actor-context steps (``walk`` / ``path`` / ``teleport`` / ``animation`` /
    ``turn`` / ``face_player``). ``say`` steps consume ``txids`` (a list of resolved text ids) in order.

    Actor steps are only meaningful inside an ``actor`` cutscene (they act on the executing object);
    :func:`ff9mapkit.build.validate` enforces that. ``say_flags`` is the window flag for every ``say``
    step -- pass ``ATE_CAPTION_FLAG`` (64) to render a compulsory ATE's windows with the ATE caption.
    A step's own ``style`` / ``window`` keys override per line (an explicit step style wins over
    ``say_flags``). Same encoders the round-trip tests cover."""
    from . import text as _text
    out, ti = [], 0
    for s in steps:
        if "say" in s:
            # dim swaps the whole presentation for the letter bracket (async + RaiseWindows +
            # WaitWindow -- the raise is what puts the text ABOVE the fade); routed through
            # event.message so both forms have ONE owner
            b = _event.message(txids[ti], window=int(s.get("window", 1)),
                               flags=_text.resolve_style(s.get("style"), default=say_flags),
                               dim=s.get("dim", False), dim_tint=s.get("dim_tint"))
            out.append(b)
            ti += 1
        elif "open" in s:
            # an ASYNC window: it stays up and the scene runs on (the multi-window verbs). A raise is
            # its OWN step ({raise = true}) exactly as it is its own opcode in stock -- folding it in
            # as a sub-key would collide with the bare verb in the one-action-per-step rule.
            out.append(open_window(txids[ti], window=int(s.get("window", 1)),
                                   flags=_text.resolve_style(s.get("style"), default=say_flags)))
            ti += 1
        elif "close" in s:
            out.append(close_window(int(s["close"])))
        elif "wait_window" in s:
            out.append(wait_window(int(s["wait_window"])))
        elif "raise" in s:
            out.append(raise_windows())
        elif "set_signal" in s:
            out.append(signal(int(s["set_signal"])))
        elif "wait_signal" in s:
            out.append(wait_signal(int(s["wait_signal"]),
                                   timeout=int(s.get("timeout", SIGNAL_GUARD_FRAMES))))
        elif "wait" in s:
            out.append(wait(int(s["wait"])))
        elif any(k in s for k in EFFECT_STEP_KINDS):
            out.append(effect_step(s))
        elif "set_flag" in s:
            sf = s["set_flag"]
            out.append(set_flag(int(sf[0]), int(sf[1]) if len(sf) > 1 else 1))
        elif "walk" in s:
            out.append(actor_walk(s["walk"][0], s["walk"][1], s.get("speed")))
        elif "path" in s:                          # a multi-waypoint route = consecutive straight walks
            for pt in s["path"]:
                out.append(actor_walk(int(pt[0]), int(pt[1])))
        elif "teleport" in s:
            out.append(actor_teleport(s["teleport"][0], s["teleport"][1]))
        elif "animation" in s:
            out.append(actor_animation(s["animation"]))
        elif "turn" in s:
            out.append(actor_turn(s["turn"]))
        elif "face_player" in s:
            out.append(actor_face())
        else:
            raise ValueError(f"unknown cutscene step: {s!r}")
    if camera_holds(steps):                    # a pan left held: home before the scene unlocks
        out.append(camera_home())
    return b"".join(out)


def blocks(raw_cutscene) -> list:
    """Normalize the cutscene section to a LIST of blocks in author order: the legacy singleton
    ``[cutscene]`` (one table) and the plural ``[[cutscene]]`` (array of tables -- the story-event
    DISPATCH: several scenes on one field, each gated to its own beat) both come out the same way.
    ``None``/empty -> ``[]``. Every consumer goes through this, so a singleton project's behavior
    (indices, auto flags, txid order) is exactly the one-block case."""
    if raw_cutscene is None:
        return []
    if isinstance(raw_cutscene, dict):
        return [raw_cutscene]
    return [b for b in raw_cutscene if isinstance(b, dict)]


def once_flag_for(cs: dict, k: int = 0):
    """(flag_class, flag_idx) for a cutscene's gate. ``once=true`` -> a SAVE-PERSISTENT Global bool
    (plays once ever); ``once=false`` -> a TRANSIENT Map bool (replays each visit -- the Map var resets
    on field load -- but still runs once per visit). An explicit ``flag = N`` overrides the index.
    ``k`` = the block's index in the ``[[cutscene]]`` dispatch -- each block auto-allocates its own
    default (GLOB ``DEFAULT_CUTSCENE_FLAG+k`` / MAP ``80+k``), so two scenes never share a once-flag;
    ``k=0`` reproduces the singleton's defaults byte-for-byte. NB build._FlagAlloc is the authoritative
    single-field allocator (it also SKIPS the project's authored flags); this bare default is its
    reserved-free fallback for callers without a project."""
    if cs.get("once", True):
        return _region.GLOB_BOOL, int(cs.get("flag", DEFAULT_CUTSCENE_FLAG + k))
    return _region.MAP_BOOL, int(cs.get("flag", DEFAULT_CUTSCENE_MAP_FLAG + k))


def early_return_unless(cond: bytes) -> bytes:
    """A story-gate PROLOGUE for a standalone cutscene/conductor entry: ``if (cond) skip-the-return`` --
    i.e. the entry returns immediately unless ``cond`` holds. The exact byte shape of
    :func:`ff9mapkit.content.onentry.scenario_gate` / :func:`ff9mapkit.content.region.flag_gate`
    (re-emitted here -- onentry imports this module, so it can't be imported back). Stack several for AND.
    This is the DIRECTOR gate (fork-fidelity #13): "this scene belongs to beat N / story-state S" -- the
    scene (and its then_warp) simply doesn't exist outside its beat, so its once-flag isn't burned."""
    return cond + bytes([_region.JMP_TRUE]) + struct.pack("<h", 1) + opcodes.RETURN


# A narration cutscene runs in a SEPARATE code entry armed by `InitCode` in Main_Init -- but Main_Init
# itself calls `EnableMove` (and a fade) AFTER that InitCode. If the director's `DisableMove` ran first
# it would be immediately overridden by Main_Init's `EnableMove`, so the player keeps control during the
# text. Yielding a couple of frames first lets Main_Init reach its `EnableMove` (it does so in the first
# frame), so the director's `DisableMove` is the LAST control-setter and the lock sticks. (A CAST scene
# avoids this with the conductor's control-grant spin.) ~2 frames is imperceptible (<100ms) and the
# window only shows during the entry fade.
REORDER_WAIT = 2


def warp_or_stay(then_if: bytes, warp: bytes, restore: bytes) -> bytes:
    """The end of a scene that only leads out while ``then_if`` holds: its ``warp``, or else what gives control back."""
    return _region.if_else(then_if, warp, restore) if restore else _region.if_block(then_if, warp)


def build_body(steps, once_flag: int | None, flag_class=CUTSCENE_FLAG_CLASS,
               reorder: int = REORDER_WAIT, *, ate_mode: int | None = None,
               then_warp: int | None = None, gate: bytes = b"", end_writes: bytes = b"",
               owns_control: bool = True, lock_menu: bool = False, stay_locked: bool = False,
               grant_spin: bool = False, watchdog_flag: int | None = None,
               then_entrance: int | None = None, then_if: bytes = b"") -> bytes:
    """The cutscene function body: a brief reorder ``Wait`` (so the lock outlives Main_Init's EnableMove)
    then ``DisableMove`` + the ordered ``steps`` + ``EnableMove``, all gated ``if (!once_flag) { ...;
    once_flag = 1 }`` when ``once_flag`` is set (so it plays once).

    ``ate_mode`` (not None) brackets the steps ``ATE(mode) ... ATE(0)`` -- a compulsory ATE's HUD prompt
    (the winATE caption on its windows is set by the caller via ``compile_steps(say_flags=...)``).

    ``then_warp`` (a field id) makes the scene AUTO-RETURN: it ends with a FADE-TO-BLACK then
    ``Field(then_warp)`` instead of restoring control -- exactly how real grey ATEs end (field 956 ->
    ``Field(2054)``). The warp sits OUTSIDE the once-gate so it ALWAYS fires (even on a re-entry that skips
    a once'd cutscene, the player still warps back); it transitions away, so it's the last op (no
    ``EnableMove`` -- the destination's Main_Init restores control). It fades out first (``warp(fade=True)``)
    so the destination doesn't load in the clear (the static-screen bug). Field() transitions from this
    InitCode'd entry just like the World-Hub menu-row warp does (same code-entry context -- NOT the
    Main_Init no-op case).

    ``then_entrance`` names the arrival: it is written to the entrance variable just before that warp, as a
    door writes its own (:func:`ff9mapkit.content.event.warp`), and the destination's ``[[player.arrival]]``
    row for it places the player. ``None`` writes nothing, and the variable then still holds what the last
    door the player used wrote -- that is where they arrive.

    ``then_if`` (a condition expression) = the scene only warps while that holds, and otherwise gives control back like
    a scene without a warp. Such a warp sits INSIDE the once-gate: the room can be walked in again when it has played."""
    # owns_control=False (parity with the conductor's key, previously conductor-only -- the
    # narration lane silently ignored it): no reorder wait, no lock, no restore -- the scene plays
    # with the player free (a background narration). lock_menu adds the savepoint's DisableMenu
    # pair inside the bracket (the stock macro locks the menu alongside movement).
    #
    # grant_spin (the build's default for a synth load-narration): the REORDER_WAIT guess LOSES
    # whenever the player-init's entry grant lands late -- it is model-load-timed, so on a slow
    # load the grant fires AFTER the 2-frame lock and frees the player mid-scene (the WINSTYLE
    # walkable countdown, in-game 2026-08-03; the same race the conductor fought 2026-06-28).
    # The cure is the conductor's PROVEN machinery verbatim: raise the watchdog MAP flag, lock,
    # then SPIN until the engine/init grant actually lands and re-lock -- the lock that holds.
    if owns_control:
        if grant_spin:
            from . import conductor as _conductor    # local: conductor imports this module
            inner = b""
            if watchdog_flag is not None:
                inner += _region.set_var(_region.MAP_BOOL, int(watchdog_flag), 1)
            inner += opcodes.DISABLE_MOVE
            if lock_menu:
                inner += opcodes.DISABLE_MENU
            inner += _conductor.wait_for_control_then_lock()
        else:
            pre = opcodes.wait(int(reorder)) if reorder and reorder > 0 else b""
            inner = pre + opcodes.DISABLE_MOVE
            if lock_menu:
                inner += opcodes.DISABLE_MENU
    else:
        inner = b""
    if ate_mode is not None:
        inner += opcodes.ate(int(ate_mode))
    inner += b"".join(steps)
    if ate_mode is not None:
        inner += opcodes.ate(0)
    if owns_control and grant_spin and watchdog_flag is not None:
        inner += _region.set_var(_region.MAP_BOOL, int(watchdog_flag), 0)   # lower BEFORE the re-grant
    restore = b""
    if owns_control:
        if stay_locked:
            # the ONE-WAY latch (stock's 156, movement survey 3/ 10 item 7): the scene ends with the
            # player still locked and latches STAY_LOCKED so nothing re-grants -- not even a scripted
            # battle's Main_Reinit (its grant gate tests the same bit). Per-visit by construction
            # (the MAP array resets on field load). A timed-sequence / point-of-no-return ending.
            restore = _region.set_var(_region.MAP_BOOL, _region.STAY_LOCKED_IDX, 1)
        else:                                             # restore control (a normal cutscene stays put)
            restore = (opcodes.ENABLE_MENU if lock_menu else b"") + opcodes.ENABLE_MOVE
    if then_warp is None:
        inner += restore
    # the DIRECTOR advance (#13): set_scenario/set_flags bytes (built by the caller) INSIDE the once-gate
    # (before the once-flag set) -- the story advances exactly once, only when the scene actually played;
    # with then_warp the writes land before the warp fires. Empty -> byte-identical.
    inner += end_writes
    if once_flag is not None:
        inner += _region.set_var(flag_class, once_flag, 1)
    after = b""
    if then_warp is not None:
        # fade=True: fade to black BEFORE the warp, like every field transition (gateway/ladder/choice).
        # Without it the destination loads in the clear and you see its camera-init frames (the static-
        # screen bug). A real grey-ATE return may already be black behind the ATE banner, but the kit
        # doesn't reproduce that, so an explicit source-side fade is the safe default. See event.warp.
        warp = _event.warp(int(then_warp), then_entrance, fade=True)    # AUTO-RETURN: fade to black, then transition
        if then_if:
            inner += warp_or_stay(then_if, warp, restore)
        else:
            after = warp
    body = (_region.if_block(_region.cond_not(flag_class, once_flag), inner) if once_flag is not None else inner) + after
    # the DIRECTOR gate (#13): a story-gate PROLOGUE (early_return_unless, stacked for AND) placed FIRST --
    # outside its beat/state the scene (once-flag, warp and all) simply doesn't run. Empty -> byte-identical.
    return gate + body + opcodes.RETURN


def inject_cutscene(data, steps, *, once_flag: int | None = None, flag_class=CUTSCENE_FLAG_CLASS,
                    spawn_wait_n: int = 2, spawn_wait_occurrence: int = 0,
                    ate_mode: int | None = None, then_warp: int | None = None,
                    gate: bytes = b"", end_writes: bytes = b"",
                    owns_control: bool = True, lock_menu: bool = False, stay_locked: bool = False,
                    grant_spin: bool = False, watchdog_flag: int | None = None,
                    then_entrance: int | None = None, then_if: bytes = b"") -> bytes:
    """Append a cutscene code entry (the sequence in :func:`build_body`) and run it on field load via
    an ``InitCode`` (over a Wait filler, or inserted into Main_Init). Returns new .eb bytes.
    ``ate_mode`` (not None) styles it as a compulsory ATE (the ``ATE(mode)`` HUD bracket); ``then_warp``
    (a field id) makes it auto-return with ``Field(then_warp)`` at the end, arriving at ``then_entrance``
    when that is given, and only while ``then_if`` holds when that is. ``gate`` / ``end_writes`` =
    the director story-gate prologue + end-of-scene story advance; ``owns_control`` / ``lock_menu`` /
    ``grant_spin`` / ``watchdog_flag`` = the control-bracket levers (see :func:`build_body`).

    With ``grant_spin`` the activation PINS to the Main_Init INSERT path (never a Wait filler) --
    THE TICK-ORDER LAW: the scene's spin must tick BEFORE the shared watchdog's re-lock, so the
    watchdog is activated first and scenes after (insert is LIFO -> scenes sit above it)."""
    body = build_body(steps, once_flag, flag_class, ate_mode=ate_mode, then_warp=then_warp,
                      gate=gate, end_writes=end_writes,
                      owns_control=owns_control, lock_menu=lock_menu, stay_locked=stay_locked,
                      grant_spin=grant_spin, watchdog_flag=watchdog_flag, then_entrance=then_entrance, then_if=then_if)
    entry = bytes([0x00, 0x01]) + struct.pack("<HH", 0, 4) + body
    slot = EbScript.from_bytes(data).first_free_slot()
    out = edit.append_entry(data, slot, entry)
    if grant_spin:
        return edit.activate_block(out, opcodes.init_code(slot, 0))
    return edit.activate(out, opcodes.init_code(slot, 0), spawn_wait_n=spawn_wait_n,
                         spawn_wait_occurrence=spawn_wait_occurrence)
