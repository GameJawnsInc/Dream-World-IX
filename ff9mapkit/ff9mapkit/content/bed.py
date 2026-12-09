"""``[[bed]]`` -- a spot where the party rests and gets everything back: FF9's inn, without the innkeeper's story.

**What a stock inn sends (read from the shipping scripts, not invented).** Every repeatable inn stay in the
game runs the same rest sequence, byte for byte: Dali's inn (field 351, both of its stay branches), the inn
of field 1860 and the free stay at the Black Mage Village inn (field 3053, entry 4 tag 3). Between the "stay?"
question and the closing line::

    [paid stays only: if (GetGil >= price) { RunSoundCode3(53248, 1045, 0, 128, 125) ; Wait(30) ; RemoveGil(price)]
    RunSoundCode2(34305, 0, 64, 0)            -- every song's volume to 0 over 64 ticks (FF9SOUND_SONG_VOL_INTPLALL)
    FadeFilter(6, 24, 128, 255, 255, 128)     -- the screen dims
    Wait(16)
    RunSoundCode3(53248, 1230, 0, 128, 125)   -- the rest chime (the tent's own sleep chime too)
    Wait(8)
    FadeFilter(6, 8, 128, 255, 255, 255)      -- to black
    Wait(8)
    SetHP(k, 9999)    for k in 0, 1, 3, 2, 4, 5, 7, 6, 8
    SetMP(k, 999)     for k in the same order
    CureStatus(k, 123) for k in the same order
    Wait(136)
    RunSoundCode2(34305, 0, 96, <the field's music volume>)   -- the music comes back
    CalculateScreenPosition(250)
    FadeFilter(7, 32, <ignored>, 0, 0, 0)    -- the screen comes back
    Wait(32)
    [paid stays only: } else { the "not enough gil" line }]

What the engine does with it (Memoria ``EventEngine.DoEventCode``):

* ``SetHP(k, 9999)`` / ``SetMP(k, 999)``: ``k`` is a CHARACTER (``chr2slot`` -> ``CharacterOldIndexToID``:
  0 Zidane .. 7 Amarant, 8 Beatrix), not a party slot, and 9999 / 999 are the engine's "to maximum" values
  (it swaps them for ``Int32.MaxValue`` and clamps to ``max``). So every character the game knows is filled,
  in the party or not. **Slot 8 must stay last:** when the target is Beatrix, Memoria extends a field heal to
  every character past Amarant (a ``[[playable]]`` 13th character included), so the stock list heals the
  kit's custom characters too. (Memoria skips that extension when Beatrix herself already holds 9999 HP or
  999 MP -- its own corner, the same for a stock inn.)
* **A fallen member is revived.** Out of battle a KO is ``cur.hp == 0`` (``FieldCalculator.CanBeRevived``;
  the default status table keeps no Death bit outside battle),
  and ``SetHP`` writes ``cur.hp`` straight to maximum with no KO test. The stock inn has no guard -- unlike the
  save moogle's Tent row (:func:`content.savepoint.tent_rest_body`), whose donor tests ``CURHP(slot) != 0``
  before each half heal so a tent never revives. The bed does what the inn does.
* ``CureStatus(k, 123)``: the mask is the engine's seven out-of-battle statuses (bit 0 Petrify, 1 Venom,
  2 Virus, 3 Silence, 4 Darkness, 5 Trouble, 6 Zombie); **123 clears all of them but Virus**. Every
  repeatable inn passes 123. Only the story's one-off rests (the scripted night at the Black Mage Village,
  Dali's morning) pass 127, which Memoria widens to every status. The bed follows the inn: Virus stays.
* ``FadeFilter``'s third operand is read and discarded; ``RunSoundCode2(34305, ...)`` is the all-songs
  volume interpolation (``FF9Snd`` case 34305), ticks then target volume.

**What the bed changes, and why.** Two operands only:

* the music comes back to **127**, not to the stock's saved byte ``gEventGlobal[8]``. A stock field writes
  that byte when it starts its own song (``RunSoundCode1(16897, song, 125)`` after ``Byte[8] = 125``); a kit
  field plays its song with ``RunSoundCode(0, song)`` at the engine's default 127 and never writes the byte,
  which can hold 0 from a stock inn visited earlier -- the music would stay silent after the rest.
* the fade-in's discarded third operand is the literal 255 (stock reads a map scratch there), the same
  simplification :func:`content.savepoint.tent_rest_body` already makes.

Stock also evaluates ``(sysvar12 - 160, sysvar13 - 112)`` through ``B_ANGLE2`` before the fade-in, without
storing the result: a statement with no effect, left out.

The question, the price and the gate are the kit's own: a ``WindowSync(1, 128)`` Yes/No question whose row 0
rests (the stock inn's ``if (GetDialogChoice() == 0)`` shape, row 1 bodiless), the gil test the paid inns
use (``if (GetGil >= price) ... else <line>``), and the kit's ``requires_flag`` / ``requires_flag_clear``
gate. Nothing here has been played in the game yet.
"""
from __future__ import annotations

from ..eb import opcodes
from . import choice as _choice
from . import event as _event
from . import region as _region

# --- the restore, verbatim from the stock inns ---------------------------------------------------------
REST_CHARACTERS = (0, 1, 3, 2, 4, 5, 7, 6, 8)   # the stock order; 8 (Beatrix) LAST -- see the module docstring
FULL_HP = 9999                                   # SetHP's "to maximum" value
FULL_MP = 999                                    # SetMP's "to maximum" value
INN_STATUS_MASK = 123                            # every out-of-battle status but Virus (bit 2) -- the inn's mask

# --- the presentation, verbatim from the stock inns ----------------------------------------------------
SFX_BANK = 53248                 # RunSoundCode3 bank of every inn sound
SFX_REST = 1230                  # the rest chime under the fade (the tent's sleep chime too)
SFX_PAY = 1045                   # the coin sound before a paid stay
PAY_WAIT = 30                    # Wait(30) between the coin sound and RemoveGil
MUSIC_VOL_ALL = 34305            # FF9SOUND_SONG_VOL_INTPLALL: (ticks, target volume) for every song
MUSIC_OUT_TICKS = 64
MUSIC_BACK_TICKS = 96
MUSIC_BACK_VOLUME = 127          # the kit's song volume (RunSoundCode(0, song) plays at 127) -- see the docstring
REST_HOLD = 136                  # the frames the screen stays black, after the restore
PLAYER_UID = 250
SYSVAR_GIL = 6                   # GetSysvar(6) = party.gil
MAX_PRICE = 32767                # the gil test's constant is a signed 16-bit immediate

# --- the window and the default wording (kit-written, never a quote of the game's text) ---------------
WINDOW = 1                       # the kit's dialogue window, as [[choice]] uses
WINDOW_FLAGS = 128
DEFAULT_PROMPT = "Rest here?"
DEFAULT_PROMPT_PRICED = "Rest here for {price} gil?"
DEFAULT_YES_ROW = "Yes"
DEFAULT_NO_ROW = "No"
DEFAULT_NO_GIL = "You don't have enough gil."

# The [[bed]] keys, all of them. validate() refuses any other key.
KEYS = ("name", "zone", "npc", "bubble", "prompt", "yes_row", "no_row", "no_gil", "price", "speaker",
        "requires_flag", "requires_flag_clear")
TEXT_KEYS = ("name", "prompt", "yes_row", "no_row", "no_gil", "speaker")


def restore_body() -> bytes:
    """The 27 restore commands, in the stock order: ``SetHP(k, 9999)`` x9, ``SetMP(k, 999)`` x9,
    ``CureStatus(k, 123)`` x9 for ``k`` in :data:`REST_CHARACTERS`."""
    return (b"".join(opcodes.encode(0xF1, k, FULL_HP) for k in REST_CHARACTERS)
            + b"".join(opcodes.encode(0xF2, k, FULL_MP) for k in REST_CHARACTERS)
            + b"".join(opcodes.encode(0xD9, k, INN_STATUS_MASK) for k in REST_CHARACTERS))


def rest_body() -> bytes:
    """The whole rest: the music and screen go out, the chime, the restore, the hold, and back in."""
    return (opcodes.encode(0xC7, MUSIC_VOL_ALL, 0, MUSIC_OUT_TICKS, 0)
            + opcodes.fade_filter(6, 24, 128, 255, 255, 128)
            + opcodes.wait(16)
            + opcodes.encode(0xC8, SFX_BANK, SFX_REST, 0, 128, 125)
            + opcodes.wait(8)
            + opcodes.fade_filter(6, 8, 128, 255, 255, 255)
            + opcodes.wait(8)
            + restore_body()
            + opcodes.wait(REST_HOLD)
            + opcodes.encode(0xC7, MUSIC_VOL_ALL, 0, MUSIC_BACK_TICKS, MUSIC_BACK_VOLUME)
            + opcodes.encode(0xA9, PLAYER_UID)
            + opcodes.fade_filter(7, 32, 255, 0, 0, 0)
            + opcodes.wait(32))


def pay_body(price: int) -> bytes:
    """A paid stay's payment, before the rest: the coin sound, ``Wait(30)``, ``RemoveGil(price)``."""
    return (opcodes.encode(0xC8, SFX_BANK, SFX_PAY, 0, 128, 125)
            + opcodes.wait(PAY_WAIT)
            + opcodes.remove_gil(int(price)))


def gil_at_least(price: int) -> bytes:
    """``if (GetGil >= price)`` -> ``05 7A 06 7D <price:i16> 1B 7F`` (the paid inns' own test)."""
    p = int(price)
    if not 0 < p <= MAX_PRICE:
        raise ValueError(f"a bed's price must be 1..{MAX_PRICE} gil, got {price!r}")
    return (bytes([_region.EXPR_OP]) + _region.push_sysvar(SYSVAR_GIL) + bytes([_region.T_CONST])
            + p.to_bytes(2, "little") + bytes([_region.T_GE, _region.T_END]))


def accept_body(price: int = 0, no_gil_txid: int | None = None) -> bytes:
    """What a Yes does: rest, or -- with a price -- pay and rest when the party has the gil, else show
    the ``no_gil_txid`` line and leave everything as it was."""
    if not price:
        return rest_body()
    if no_gil_txid is None:
        raise ValueError("a bed with a price needs the not-enough-gil line (no_gil_txid)")
    return _region.if_else(gil_at_least(price), pay_body(price) + rest_body(),
                           opcodes.window_sync(WINDOW, WINDOW_FLAGS, int(no_gil_txid)))


def offer_body(prompt_txid: int, *, price: int = 0, no_gil_txid: int | None = None) -> bytes:
    """The question and its answer: ``WindowSync(1, 128, prompt)``, then ``if (GetDialogChoice() == 0)
    { accept }``. Row 1 (No, and the cancel button) has no body. No control lock and no RETURN: the
    callers add both."""
    return (opcodes.window_sync(WINDOW, WINDOW_FLAGS, int(prompt_txid))
            + _choice.branch([accept_body(price, no_gil_txid)]))


def gate_cond(flag: int, require_set: bool) -> bytes:
    """The gate as a condition: ``if (flag)`` for ``requires_flag``, ``if (!flag)`` for
    ``requires_flag_clear`` (a save-backed story flag, :data:`content.region.GLOB_BOOL`)."""
    return (_region.cond_truthy if require_set else _region.cond_not)(_region.GLOB_BOOL, int(flag))


def npc_talk_body(prompt_txid: int, *, price: int = 0, no_gil_txid: int | None = None,
                  gate: tuple | None = None, closed_line: bytes = b"") -> bytes:
    """An ``[[npc]]``'s talk when it offers a bed: the control lock (move + menu, as the stock inns
    lock), the offer, unlock, RETURN. With ``gate = (flag, require_set)`` the offer is made only while
    the gate holds; otherwise ``closed_line`` runs (the NPC's own ``dialogue`` window, or nothing)."""
    offer = offer_body(prompt_txid, price=price, no_gil_txid=no_gil_txid)
    if gate is not None:
        offer = _region.if_else(gate_cond(*gate), offer, bytes(closed_line))
    return _event.lock_bracket(offer, menu=True) + opcodes.RETURN


def zone_action_body(prompt_txid: int, *, price: int = 0, no_gil_txid: int | None = None,
                     gate: tuple | None = None) -> bytes:
    """A bed zone's press (tag 3): the movement gate every kit press region carries, the story gate if
    any (``ifnot (gate) return``), then the locked offer and RETURN."""
    head = _region.MOVEMENT_GATE
    if gate is not None:
        head += _region.flag_gate(_region.GLOB_BOOL, int(gate[0]), require_set=bool(gate[1]))
    return (head + _event.lock_bracket(offer_body(prompt_txid, price=price, no_gil_txid=no_gil_txid), menu=True)
            + opcodes.RETURN)


def inject_bed_zone(data, zone, prompt_txid: int, *, price: int = 0, no_gil_txid: int | None = None,
                    gate: tuple | None = None, bubble: bool = True):
    """Seat one bed zone and arm it: Init ``SetRegion(zone)``, tread (tag 2) the "!" ``Bubble`` when
    ``bubble`` (behind the same story gate, so a closed bed shows no "!"), press (tag 3)
    :func:`zone_action_body`. Returns ``(new_bytes, slot)``."""
    bubble_gate = (_region.flag_gate(_region.GLOB_BOOL, int(gate[0]), require_set=bool(gate[1]))
                   if gate is not None else b"")
    body = zone_action_body(prompt_txid, price=price, no_gil_txid=no_gil_txid, gate=gate)
    return _region.inject_region(data, [tuple(p) for p in zone], body, tag=_region.INTERACT_TAG,
                                 bubble=bool(bubble), bubble_gate=bubble_gate)


def price_of(bed: dict) -> int:
    """The bed's price in gil, 0 when free -- or when ``price`` is not a positive whole number (validate()
    reports that; the text and the build never act on a price they cannot use)."""
    p = bed.get("price", 0)
    return p if isinstance(p, int) and not isinstance(p, bool) and 0 < p <= MAX_PRICE else 0


def prompt_text(bed: dict) -> str:
    """The question as written, with ``{price}`` filled in (before any speaker or wrapping)."""
    price = price_of(bed)
    default = DEFAULT_PROMPT_PRICED if price else DEFAULT_PROMPT
    return str(bed.get("prompt", default)).replace("{price}", str(price))
