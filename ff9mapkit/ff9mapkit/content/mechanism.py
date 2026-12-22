"""``[[mechanism]]`` -- switch-driven world state: a lever, lamp or bell that changes the room VISIBLY (tile layers shown /
hidden, a tile animation played) and PHYSICALLY (walkmesh triangles opened / closed), sets a flag, and keeps the
end state on every later entry. The pure emitters; ``build.py`` resolves the toml (layer names -> overlay indices, zones
-> triangle ids, the donor scene's frame counts and load state) and wires them in. Study: ``studies/mechanism/PLAN.md``.

THE STOCK SHAPES this carries (studies/mechanism census of the 817 field scripts -- 81 closed loops in 44 fields):

* EVERYTHING RESETS ON EVERY FIELD LOAD, the return from a battle included: the scene's overlays and animations and the
  walkmesh's triangle bits are rebuilt from the files (FieldMap.LoadFieldMap -> new BGSCENE_DEF / BGI_DEF / WalkMesh;
  BG_init). Only the save flag survives, so the END STATE is REPLAYED in Main_Init AND in the after-battle Main_Reinit
  -- stock does both (704 test2_188.txt:133-140 + :207-214; 302 test2_82.txt:55-68 + :155-165; 57 of the 61 closed
  loops whose field has a Reinit replay there too).
* The replay draws each state against the scene's LOAD state, which is per scene kind: a novel .bgx loads every
  overlay visible (BGSCENE_DEF forces Active); a .bgs loads each overlay's own Active bit plus every animation's frame 0
  (704 ships frames 1..n hidden). So a state HIDES what loads visible and SHOWS what loads hidden (stock 2214's solved
  branch shows its shipped-hidden overlays 20-22; 1418's replay sets both ways). Unknown load state (a BG-borrow field)
  -> both ways, explicitly. Triangles likewise: most walkmeshes load every triangle walkable, so a state only CLOSES
  (stock Init closes 267 times, opens 4); a donor that ships one closed (404, 2930) has it OPENED where wanted.
* The end state is replayed DIRECTLY, never by playing the animation again: ``SetTileAnimationFrame(a, last)`` or, for a
  last frame that should vanish, ``ResetTileAnimation(a, 0)`` (704's door). OFF on frame 0 is the load state: nothing.
* THE FIRE (the lever's press): lock, sound, close what closes, play the animation and wait it out, settle it, swap the
  tiles, open what opens, set the flag (704: RunTileAnimationEx(0,0,4) + SetTileAnimationSpeed(0,256) ...
  EnablePathTriangle(212,1) last; 302: ... Wait(6); ResetTileAnimation(0,0)). A TOGGLE (Fossil Roo's track switches,
  1418-1420) flips the flag and plays the animation backwards to go back (``(4,0)`` at -80).

A ROOM'S OWN DOOR (``anim = [{ name = "gate" }]``, a ``[[tile_animation]]`` the room ships) plays through the same ops.
One thing differs: a ``.bgx`` loads EVERY picture visible, where a donor's ``.bgs`` loads only the first. So the shut state
is not the load state and is drawn (``SetTileAnimationFrame``), and on the way back a toggle's tiles are swapped before the
pictures play, as the mirror of the way there: the open door may be ordinary layers (``show``), and they would stand over
the closing one.

Engine traps the build guards (no op bounds-checks its index -- a bad overlay / animation / frame / triangle THROWS):
``ShowTile`` 0x5B (overlay, on); ``RunTileAnimationEx`` 0x65 (anim, start, end -- plays once and holds ``end``; it
writes a stop marker on frame ``end``, which ``frameList[end]`` must hold); ``SetTileAnimationSpeed`` 0x61 (anim, rate:
256 = a frame an advance, its SIGN is the direction -- it overwrites the direction RunTileAnimationEx chose, so the sign
must follow end - start; above 256 an advance can step OVER the stop marker and the animation never stops);
``SetTileAnimationFrame`` 0xE7 (anim, frame -- shows only that frame and stops it); ``ResetTileAnimation`` 0xCA (anim, 0
= hide every frame); ``EnablePathTriangle`` 0x9A (triangle u16, on); ``Wait`` 0x22 takes ONE byte and ``EBin.wait``
clamps 255 to 254 (chunked here at 254).

THE STALE STOP MARKER: RunTileAnimationEx writes ``-1`` into its END frame's hold; the service consumes it only when the
animation LANDS on that frame. Anything that ends the pull's Wait first -- the booster stepping some frame counts at
2/3 speed (FieldMap.cs:1559), an animation on another camera (the service skips it), a settle op stopping it early --
leaves the -1 behind, and the next play through that frame (a toggle's way back) stops on it at once. So every play
first rewrites BOTH endpoints' holds with the donor's own values (``SetTileAnimationPause``): a stale marker can
never outlive the next pull."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..eb import opcodes
from . import event as _event
from . import region as _region

SHOW_TILE = 0x5B
RUN_TILE_ANIMATION_EX = 0x65
SET_TILE_ANIMATION_SPEED = 0x61
SET_TILE_ANIMATION_PAUSE = 0x63               # (anim, frame, hold): writes frameList[frame].value -- the stop marker's slot
SET_TILE_ANIMATION_FRAME = 0xE7
RESET_TILE_ANIMATION = 0xCA
ENABLE_PATH_TRIANGLE = 0x9A
DEFAULT_SPEED = 256
MAX_SPEED = 256                               # above it an advance can skip the stop marker (FieldMap.cs:1552)
MIN_SPEED = 16                                # below it the booster's step (rate*2/SpeedFactor) can floor to 0
WAIT_CHUNK = 254                              # Wait(n >= 255) waits 254 (EBin.wait clamps): the largest exact chunk
FLAG_CLASS = _event.EVENT_FLAG_CLASS          # save-persistent bool: the state must survive the field reload
MODES = ("once", "toggle")
SETTLES = ("last", "hidden")
KEYS = ("name", "flag", "mode", "zone", "bubble", "show", "hide", "anim", "open", "close", "sfx")
ANIM_KEYS = ("name", "index", "range", "speed", "settle")


@dataclass
class Anim:
    """A tile animation the mechanism plays: ``index`` in the scene, frames ``first``..``last`` (either order), ``speed``
    (1-256; 256 = one frame an advance), its ON resting state ``settle`` -- "last" (the end frame shows), "hidden" (every
    frame hides: stock 704's door, whose last frame is the open doorway) or a frame number -- and ``hold``, the longest
    per-frame hold (ticks) the donor scene gives the frames it passes (stock ships 1)."""
    index: int
    first: int
    last: int
    speed: int = DEFAULT_SPEED
    settle: object = "last"
    hold: int = 1
    first_hold: int = 1                       # the donor's own hold of frame ``first`` / ``last`` (rewritten each play)
    last_hold: int = 1
    own: bool = False                         # a [[tile_animation]] of the room's: every picture loads visible

    def play(self, forward: bool = True) -> bytes:
        """Both endpoints' holds restored (clears a stale stop marker -- see the module doc), then ``RunTileAnimationEx``
        + its rate. The rate's sign is the DIRECTION (stock pairs (4,0) with -80): the speed op runs after the range op
        and overwrites the flip the range op makes, so it must agree with end - start."""
        a, b = (self.first, self.last) if forward else (self.last, self.first)
        rate = abs(self.speed) if b >= a else -abs(self.speed)
        reset = (opcodes.encode(SET_TILE_ANIMATION_PAUSE, self.index, self.first, int(self.first_hold) & 0xFF)
                 + (opcodes.encode(SET_TILE_ANIMATION_PAUSE, self.index, self.last, int(self.last_hold) & 0xFF)
                    if self.last != self.first else b""))
        return (reset + opcodes.encode(RUN_TILE_ANIMATION_EX, self.index, a, b)
                + opcodes.encode(SET_TILE_ANIMATION_SPEED, self.index, rate))

    def ticks(self) -> int:
        """How long a play takes: |last - first| frames, each ``ceil(256 / speed)`` advances of ``hold`` ticks, plus the
        tick that reads the stop marker (BgAnimationService)."""
        frames = abs(self.last - self.first)
        return int(math.ceil(frames * 256 / max(1, abs(self.speed)))) * max(1, int(self.hold)) + 1

    def rest(self, on: bool) -> bytes:
        """The resting frame of state ``on``, set directly. OFF with ``first == 0`` is the LOAD state and emits nothing,
        as stock 704's shut branch does: which frames show at load is the donor .bgs's own Active bits (704 ships frames
        1..n hidden; 2214 ships all four visible), and ``SetTileAnimationFrame(a, 0)`` would hide the rest. A room's OWN
        pictures all load visible, so there the first one is always set."""
        if not on:
            return b"" if self.first == 0 and not self.own else opcodes.encode(SET_TILE_ANIMATION_FRAME, self.index, self.first)
        if self.settle == "hidden":
            return opcodes.encode(RESET_TILE_ANIMATION, self.index, 0)
        frame = self.last if self.settle == "last" else int(self.settle)
        return opcodes.encode(SET_TILE_ANIMATION_FRAME, self.index, frame)


@dataclass
class Mechanism:
    """A resolved ``[[mechanism]]``: overlay indices, triangle ids and the flag, ready to emit. ``load_hidden`` is the
    set of overlays the scene loads HIDDEN (empty for a novel .bgx, which loads every overlay visible; the donor .bgs's
    own set on a --native fork) or None when unknown (a BG-borrow field: every tile op is then emitted both ways).
    ``load_closed`` likewise for triangles: the ones the shipped walkmesh marks inactive (a kit-built mesh: none)."""
    name: str
    flag: int
    mode: str = "once"
    show: list = field(default_factory=list)          # overlays visible in the ON state (hidden while OFF)
    hide: list = field(default_factory=list)          # overlays visible in the OFF state (hidden while ON)
    anims: list = field(default_factory=list)         # [Anim]
    open_tris: list = field(default_factory=list)     # walkable when ON, closed while OFF
    close_tris: list = field(default_factory=list)    # walkable when OFF, closed while ON
    sfx: int | None = None
    zone: list | None = None                          # its own press zone (4 corners), or None
    bubble: bool = False
    load_hidden: frozenset | None = frozenset()
    load_closed: frozenset = frozenset()              # triangles the walkmesh ships CLOSED (a donor's; 404 ships 30)


def _tiles(overlays, on: bool) -> bytes:
    return b"".join(opcodes.encode(SHOW_TILE, int(o), 1 if on else 0) for o in overlays)


def _tris(tris, on: bool) -> bytes:
    return b"".join(opcodes.encode(ENABLE_PATH_TRIANGLE, int(t), 1 if on else 0) for t in tris)


def wait(ticks: int) -> bytes:
    """``Wait`` for ``ticks``, chunked at 254: the operand is one byte, and ``EBin.wait`` clamps 255 to 254."""
    out, n = b"", int(ticks)
    while n > 0:
        out += opcodes.wait(min(n, WAIT_CHUNK))
        n -= WAIT_CHUNK
    return out


def state_tiles(m: Mechanism, on: bool) -> bytes:
    """The tile ops that draw state ``on`` from the scene's LOAD state: hide what should be hidden unless it loads
    hidden, show what should be visible only if it loads hidden (both ways when the load state is unknown)."""
    vis, hid = (m.show, m.hide) if on else (m.hide, m.show)
    lh = m.load_hidden
    return (_tiles([o for o in hid if lh is None or o not in lh], False)
            + _tiles([o for o in vis if lh is None or o in lh], True))


def state_tris(m: Mechanism, on: bool) -> bytes:
    """The triangle ops that make state ``on`` from the walkmesh's LOAD state: close what should be closed unless it
    loads closed, open what should be walkable only if it loads closed (a kit mesh loads every triangle open)."""
    shut, walk = (m.close_tris, m.open_tris) if on else (m.open_tris, m.close_tris)
    return (_tris([t for t in shut if t not in m.load_closed], False)
            + _tris([t for t in walk if t in m.load_closed], True))


def settle(m: Mechanism, on: bool) -> bytes:
    """State ``on`` drawn from the scene's LOAD state: each animation's resting frame, THEN its tiles
    (:func:`state_tiles` -- the same order the pull ends in, so a show / hide overlay that is also one of the animation's
    frames ends the same way both times), then its triangles (:func:`state_tris`)."""
    return b"".join(a.rest(on) for a in m.anims) + state_tiles(m, on) + state_tris(m, on)


def replay_block(m: Mechanism) -> bytes:
    """The re-entry replay -- ``if (flag) <ON state> else <OFF state>`` -- for Main_Init AND the after-battle handler.
    Instant ops only (the after-battle handler must return; a replay never plays the animation)."""
    return _region.if_else(_region.cond_truthy(FLAG_CLASS, m.flag), settle(m, True), settle(m, False))


def transition(m: Mechanism, on: bool) -> bytes:
    """The visible change from the other state to ``on``: sound, close what closes FIRST, play the animation and wait it
    out (one extra tick per animation: an animation that reads its stop marker ends that tick's service early, so the
    ones after it lose the tick), settle each animation as the replay would (302's Wait + ResetTileAnimation), swap the
    tiles both ways, open what opens LAST (stock's order -- 704 opens triangle 212 after the door has moved). Back OFF
    with the room's own pictures, the tiles are swapped FIRST: the mirror of the way there."""
    out = _event_sfx(m.sfx)
    out += _tris(m.close_tris if on else m.open_tris, False)
    swap = _tiles(m.show, on) + _tiles(m.hide, not on)
    first = not on and any(a.own for a in m.anims)
    if first:
        out += swap
    if m.anims:
        out += b"".join(a.play(forward=on) for a in m.anims)
        out += wait(max(a.ticks() for a in m.anims) + len(m.anims) - 1)
        if on:
            out += b"".join(a.rest(True) for a in m.anims if a.settle != "last")
    if not first:
        out += swap
    out += _tris(m.open_tris if on else m.close_tris, True)
    return out


def fire_body(m: Mechanism) -> bytes:
    """What pulling the lever runs (inside the trigger's lock). ``once``: to ON, then the flag set (a body that runs while
    the flag is already set does nothing -- the trigger's once-gate keeps it from running at all). ``toggle``: flip --
    ON when the flag is clear, back OFF when it is set (the animation played backwards)."""
    on = transition(m, True) + _event.set_flag(m.flag, 1, flag_class=FLAG_CLASS)
    if m.mode == "once":
        return _region.if_block(_region.cond_not(FLAG_CLASS, m.flag), on)
    off = transition(m, False) + _event.set_flag(m.flag, 0, flag_class=FLAG_CLASS)
    return _region.if_else(_region.cond_not(FLAG_CLASS, m.flag), on, off)


def _event_sfx(sound_id) -> bytes:
    if sound_id is None:
        return b""
    from .savepoint import act_sfx                   # RunSoundCode3(53248, id, 0, 128, 125): stock's one-shot SE
    return act_sfx(int(sound_id))


def trigger_spec(m: Mechanism) -> dict | None:
    """The ``content.event.inject_events`` spec for the mechanism's own press zone (None without one): a PRESS region
    (tag 3) that locks control for the body -- stock's talk-handler law. A ``once`` lever RETIRES with its flag, as stock
    stops creating a solved puzzle's trigger (302's region, 2351's lever): the quad is defined only while the flag is
    clear, its "!" drops the moment the flag is set, and the body is gated on it within the visit."""
    if not m.zone:
        return None
    once = m.mode == "once"
    return {"zone": [tuple(p) for p in m.zone[:4]], "body": fire_body(m),
            "once_flag": None, "requires_flag": (m.flag if once else None), "requires_set": False,
            "retire_flag": (m.flag if once else None),
            "action": True, "lock": True, "bubble": bool(m.bubble)}


def closed_in(m: Mechanism, on: bool) -> set:
    """The triangles this mechanism holds CLOSED in state ``on`` -- for the placement lints and routing."""
    return set(m.close_tris if on else m.open_tris)
