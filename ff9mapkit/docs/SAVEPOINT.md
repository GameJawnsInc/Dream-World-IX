# Save-point synthesis (`[[savepoint]]`)

> **Status: SHIPPED + IN-GAME PROVEN** (2026-07-18: the faithful menu flow, the Moogle's ACT, the
> Mognet identity, the stock dialogue/window shape, and the party-row clamp all playtested). Two paths exist. (1) **Synthesis** — a press-to-interact
> `[[savepoint]]` region around the functional core (`content/savepoint.py`, `eb/opcodes.py`). (2) The
> faithful **verbatim carry** of a real field's whole save-Moogle cluster — the Import tab's **Save point —
> hidden Moogle + flourish** box, or `import <field> --save-moogle` (`cli.py`), emitting a `[[save_moogle]]` block whose cluster + director are validated in `build.py` and
> grafted via `savepoint.py:graft_director`. Save → Continue **into** a custom field (id ≥ 4000) round-trips
> in-game (see "In-game proof" below).

A functional FF9 **save point** — the save Moogle's *save* — synthesized as a press-to-interact region.
The synthesis path takes the lean route after the object / player / text carry arc: instead of grafting the
real save moogle's un-graftable 7-entry-ish cluster (5 hidden objects + STARTSEQ helpers + player-pose
surgery + a `gEventGlobal` contract), the kit **synthesizes** the save from its functional core. The
faithful carry (below) does reconstitute that whole cluster.

## The recipe (the one load-bearing fact)

The functional save is a **single opcode**: `Menu(4, 0)` (`0x75`).

```
EventEngine.DoEventCode  ->  EventService.StartMenu(4, 0)  ->  FF9Menu_Command
  case 4u: if (subId == 0u) OpenSaveMenu()  ->  SaveLoadScene.Type = SaveLoadUI.SerializeType.Save
```

The menu enum (`EventService.cs`): `1` = name, `2` = shop, **`4` + subId `0` = SAVE**, `5` = chocograph.
Verified byte-exact (`75 00 04 00`) against the real **Dali save moogle** (field **407**,
`UDFT_MAP122_UF_STO_0` — 122 is the map number, not the field id — **entry 5, tag 3**). Everything else in that moogle — jump out of the
barrel (`SetupJump`/`Jump`), the player-pose `RunScriptAsync(4,250,13)` — is **cosmetic**; none of it is
needed to save the game. (The dialogue choice is NOT cosmetic and is now synthesized — see the census
below: every real save point asks before it saves.) (`Menu(2, <shopId>)` later in tag-3 is the Dali
moogle *also* running a shop — irrelevant to a save point.)

## The census — what a save point actually looks like (2026-07-18)

Scanning every FF9 field for an **instruction-aligned** `Menu(4, 0)` (a raw byte scan false-positives —
`75 00 04 00` also occurs inside jump-table operands, e.g. Madain Sari/Path) finds **55 save points in two
structurally unrelated families**:

| | fields | entry | size | model |
|---|---|---|---|---|
| **Save Moogle** | 48 | type 2, 3 funcs, tag 3, spawned hidden (`SetObjectFlags(14)`) | 7.1–8.4 KB | 220 `GEO_NPC_F0_MOG` (41) or 129 `GEO_NPC_F1_MOG` (7) |
| **Moogle-less save point** | 7 (Memoria / Crystal World) | type 0, 2 funcs, tag 1, Init is one `return` | **686 B** | none — a tent prop stands nearby |

**The moogle family is one stamped template.** Opcode-sequence similarity between the most distant
instances is **90–94%**. Field 407 (Dali/Storage Area — the barrel moogle) is a *typical* member, not an
advanced one: its tag 3 is the shared template; only its tag-1 loop is enlarged (374 B vs 295) to hop out
of the cask. **The staging varies between save points; the save act does not.**

**Both families ask before they save.** Neither jumps straight to the menu:

```
lock control ; DisableMenu
  option window   ->  row 0 "Save"
    confirm window ->  row 0 "Yes"
      Global.Bit[184] = 1 ; Wait(3) ; Menu(4, 0) ; Wait(3) ; Global.Bit[184] = 0
EnableMenu ; restore control
```

Moogle family (field 300 entry 3 tag 3): `EnableDialogChoices` + `WindowAsync(2, 8, 3)`, then
`WindowAsync(2, 8, 4)`, then the save at 4601 — note window slot **2**, flags **8** (the small selection
window, not the dialogue window 1/128). Moogle-less family (field 2919 entry 7 tag 1): txid 454, then 457,
then the save. `gEventGlobal` **bit** 184 (`Global.Bit[184]`, `General_LoadedGame`) is set to 1
immediately before the menu and cleared immediately after, with `Wait(3)` on each side, in **both**.

**What happens after the save differs between the two families**, and the kit follows each:

- **The moogle's menu comes back.** In field 300's talk handler every row (the save itself, a declined
  "Save, kupo?", the tent, Mognet, the shop, the party screen) ends in a jump to the tail's
  `Instance.Byte[9] < 128` test and from there back to the menu window; only the switch's default arm
  (Cancel) sets bit 128 and ends the talk. So after you leave the save screen the moogle hops back and
  his menu is up again, and you close it with Cancel. A `[[savepoint]]` with a moogle (the default) does
  the same on both of its interact points, the moogle's talk and the press zone: the menu window is a loop
  on `MAP.Bit[336+k]`, set after each row and cleared at the top (`save_dispatch_menu(reopen_rows=)`).
  Until 2026-12-08 only the Mognet row and the barrel moogle looped; a plain moogle's talk ended with the
  save screen.
- **The moogle-less point closes.** Field 2919's Yes arm sets its exit byte, so the menu is gone after a
  save. `moogle = false` keeps that. (Stock re-shows that menu after a *declined* confirm; the kit's
  moogle-less point closes there too.)

## What ships

`[[savepoint]]` authors that spine. It is the navigable cousin of
[`content/jump.py`](../ff9mapkit/content/jump.py)'s `action` region — same `Init SetRegion` / tread
`Bubble("!")` / action shape — and **no player-function graft is required** (the save is a self-contained
engine call). `build.py` also places a visible save Moogle at the zone by default, whose TALK runs the
same dispatch.

```toml
[[savepoint]]
zone = [[-275, -1100], [25, -1100], [25, -1400], [-275, -1400]]   # 4- or 5-pt press quad
# dialogue = false   # skip the menu+confirm and open the save menu on touch (no real save point does this)
# bubble = false     # hide the "!" prompt (e.g. when a visible model already signals the save)
```

The coordinates on this page fit the `ff9mapkit new` scaffold's floor (x -1220..1220, z -1931..257).
They are per-room: use spots on your own walkmesh. `lint` does not check that a zone or a hop spot
(`act_hop_to`) lands on the floor.

### The nesting hazard (a correctness constraint, not a style choice)

`choice.branch` emits one **independent** if-block per option — `if(GetChoose()==0){b0}
if(GetChoose()==1){b1}` — and each block **re-reads sysvar 9**. That is fine for a flat menu, but the save
flow nests a second window inside row 0, and that window **overwrites sysvar 9**. So a bodied row 1 at the
outer level would test the *inner* answer: pick "Save" then "No" → `GetChoose()==1` → the outer Cancel arm
also fires.

`savepoint._row0_only` therefore gives a body to **row 0 only** at each level; `branch` skips empty bodies,
so exactly one if-block is emitted per window and no stale read is possible. **Adding a Tent or
Select-party row means switching to the real fields' pattern** — copy `GetChoose()` into a scratch var and
switch on *that* (`op_05{op7A(9)}` + `op_0B`, as field 2919 does) — **not** adding a second body here.

### The network moogle — `[savepoint.mognet]` (rungs 3-5)

The save Moogle can **join FF9's real Mognet network as a brand-new 42nd identity** (id 41). Verified
across two adversarial multi-agent passes + a live-save probe (2026-07-18): Mognet is driven entirely by
field bytecode + text — no C# letter logic, no roster in the engine, and **no bound anywhere on the
identity byte** (every routing comparison in all 818 fields is equality; `EBin` reads variable indices
from the instruction pointer, so moogle-indexed storage cannot even exist). The mailbox is
`gEventGlobal`: guard `Byte[1024]`, delivered-counter `Byte[1032]`, three 4-byte slots at `1034+4k`
(occupied/variant/FROM/TO), and two 64-bit variant one-shot lock tables (bits 8376-8503,
`bit(v) = anchor + 8*(v//8) - (v%8)`, anchors 8383/8447 — live-pinned). **The real ceiling is the letter
VARIANT id (< 64; shipped content reaches 48 → custom letters use 49-63), not the moogle id.**

What ships: `content/mognet.py` emits the protocol (give = first-EMPTY-slot with full-refusal +
structural `Byte[1024]=1`; accept = counter + thanks + read-lock + the donor's compaction);
`savepoint.save_dispatch_mognet` is the 3-row menu (Save / Mognet / Cancel, `op_0B` dispatch); the build
ships the roster (your install's 41 names + the new one) as text entry 0 of the field's **minted** text
block, and resolves `give.to` names against it. The tests **execute** every path of the built moogle in
a mini-VM over a simulated `gEventGlobal` — an occupied slot is never overwritten, a full mailbox
refuses with zero writes, delivery compacts without holes, Save never touches a mognet byte.

Two honest limits: **inbound** (a real moogle addressing OUR moogle) needs a verbatim donor fork — the
recipient is a per-field immediate constant — and is a deferred, opt-in rung; and on **stock fields**
the new name renders blank (their rosters have 41 rows; fails safe to an empty string). Outbound — our
moogle's letter delivered BY a real moogle — works on stock Memoria unchanged.

**READ-MAIL (decoded 2026-07-19; donors 115/300/418/1102 + a 58-field census — one invariant
template).** The moogle re-reads its OWN received letters, stock's third mechanic, now synthesized in
full. How stock does it, and therefore how we do: each field hardcodes up to 10 rows, row *k* gated on
`read_lock_bit(variant_k)` — the bit the ARRIVAL paths set; every Mognet open rebuilds the payload
(`Byte[1064+k]` = variant, mask `|= 1<<k`, `Byte[1079+k]` = sender — the write order is the donor's)
and masks a "which letter" window with it; a pick re-seeds text var 1 *from the payload byte* and
re-displays the letter through the same `letter_display` bracket. A read is **pure** — no lock write,
no mailbox write — so a known letter is re-readable forever. The whole 3-row submenu (**Give \<name\>
a letter / Read mail / Cancel**) appears only when a delivery is pending OR a letter is known, gated
on a computed availability word exactly like the donor's; masked rows vanish from navigation
(`Dialog.SetupChooseMask`). Arrivals come from **two sources**, both stock's: the player's own
delivery (the accept path — sets the lock since rung 4), and **story-gated auto-arrivals**
(`received = [...]` — announce + letter + lock when `requires_flag`/`requires_scenario` first holds;
the lock is the once-guard). One consequence worth naming: this decode found stock read-mail's payload
bytes sitting exactly on the kit's old `FIRST_SAFE_FLAG = 8512` — the safe flag band moved to
**8712** (see `flags.py`).

**Letter CONTENT, decoded (field 1865 @6191-6310):** a letter's body is ONE text entry in the
RECIPIENT's field block, shown frameless (window 3, flags 16) inside a fade bracket
(`FadeFilter(2,24,·,220,220,250)` in, `(7,16,·,0,0,0)` out), selected by an `op_06` switch on the
variant with HARDCODED arms — the default skips the window but the fade still runs, which is exactly
the observed "empty letter flash" when a stock moogle received our variant 56. The entry's shape
(1865 entry 49): a fixed header template — widths, the moogle portrait built from `[ICON=27/28/29]`,
the colored `From [TEXT=0,1] to [TEXT=0,0]` line through roster table 0 — then the body. So:
**letters delivered TO OUR moogle render fully** (`accept = [{ variant, letter = "..." }]` — the
build ships the entry + `mognet.letter_display` runs the faithful bracket in the accept arm);
letters delivered to STOCK moogles show the graceful empty flash until their `.eb` is patched (the
same donor-fork class as inbound; deferred together).

### The other real rows — Tent / Mogshop / Switch party members

The real moogle's menu is seven rows (Save · Tent · Mognet · Mogshop · Switch party members · Debug ·
Cancel) behind a runtime availability mask; a field shows a subset. `[[savepoint]]` emits the subset you
configure, in that order (`savepoint.menu_rows` — the `[CHOO]` list and the `op_0B` dispatch both derive
from it, so they cannot drift), and never emits stock's dev-only `Debug`.

**Tent** (`tent = true`), decoded at field 300 @5016-5608 — and the heal was never missing, just *before*
the `RemoveItem` rather than after it:

```
for slot 0..7:  if (CURHP(slot) != 0):            # not KO'd -- and an unheld slot reads 0 too
                    SetHP(slot, CURHP + (MAXHP+1)/2)
                    SetMP(slot, CURMP + (MAXMP+1)/2)
RemoveItem(253, 1)
```

So a tent restores **half of maximum, rounded up** (SetHP/SetMP clamp at the max), never revives the
dead, and the prompt carries the live remaining count via text var 7 + `[NUMB=7]`.

**Mogshop** (`shop = <id>`) is `Menu(2, shopId)` — the row just opens an ordinary `[[shop]]`.
**Switch party members** (`party = true`) is `Party(min_size, locked_mask)` + `UpdatePartyUID()`
(`EventEngine.DoEventCode` PARTYMENU 0xB2: arg1 = minimum party size, arg2 = a bitmask of locked
character slots); the donor calls `Party(4, 1)`.

**Go home** is the kit's own row, not one of stock's. It is only in rooms of a story that a hub starts
([JOURNEYS.md](JOURNEYS.md)), just before Cancel, and `home = false` leaves it out. A player who did not come from the
hub must not see it, so this menu has a mask like stock's: `savepoint.menu_config` writes `EnableDialogChoices` before
*every* opening of the window, because the engine keeps the last mask it was given.

> ⚠ **The min-size softlock** (in-game 2026-07-18). `PartySettingUI.FF9Party_Check` is the *only* exit
> from the party screen — `OnKeyCancel` runs it and, when it fails, just buzzes and stays — and it reads
> `selected >= party_ct`. So a literal `Party(4, …)` with fewer than four characters available is
> **unescapable**. Stock never hits it (its party row only appears on late-game moogles with a full
> roster), and the engine clamps this same value elsewhere (`UIKeyTrigger.cs`, ~line 1085:
> `party_ct = Math.Min(4, selectList.Count)`). So the kit's **default** is that clamp, computed at
> runtime: arg1 is an expression summing `partychk()` over every character, which equals the screen's
> own `selected` count on entry — always escapable, and exactly `4` once the party is full. Setting
> `party_min` explicitly emits that literal instead, softlock and all.

## The cask reveal — `reveal_style = "barrel_pop"`

**Synthesis (SHIPPED, opt-in — default `reveal_style = "instant"`, today's unchanged behaviour: the
moogle is visible from Init).** The barrel-pop moogle spends its Init hidden inside a cask/barrel prop
and pops out the first time the player presses it. Byte-decoded end to end from the **canonical
barrel_pop donor set — fields 253, 351, 407, 853** (the only 4 of the census's ~58 moogle instances whose
reveal uses the distinct AIRBORNE jump clip **2917**; two other fields, 1421 and 2655, use a different,
UNDECODED reveal shape built on the ACT's own hop clip 6503 and are explicitly out of scope here).

**Correcting the record.** No save moogle of any style is visible at Init — all of them spawn hidden
(`SetObjectFlags(14)`) and are shown by an EXTERNAL writer (a director, or — for barrel_pop — the cask's
own press handshake); this module's own default (`reveal_style = "instant"`) is a **kit
simplification**, not a replay of any real field's Init. And the real moogle's shown-state value is
**`SetObjectFlags(5)`** (show + exempt-vs-NPC), not `7` (that's `SCENERY_FLAGS`, the value a walk-through
*prop* uses elsewhere in this kit — a different object, a different bit combination).

```toml
[[savepoint]]
zone = [[-100,-100],[100,-100],[100,100],[-100,100]]
reveal_style = "barrel_pop"
act_hop_to = [-250, -900]          # REQUIRED with the act (the default): the floor spot the moogle
                                    # leaps to for the save flourish, clear of the cask
# reveal_from   = [-250, -571]     # the cask's own spot (default: the moogle's `pos`)
# reveal_height = 360              # how far ABOVE the cask the moogle stands once it pops.
                                    # There is NO landing coordinate to author: the hop is VERTICAL,
                                    # so the landing is the cask's own x/z raised by this.
                                    # 360 = field 407's own lift (cask y -2, moogle-on-top y -362).
# reveal_steps = 10                # SetupJump duration -- the donor MODAL value (407/853); 253 uses 15,
                                    # 351 uses 6 -- per-scene tuning, never a default the kit invents
# reveal_sfx = false                # a RunSoundCode3 id, or false/omitted (2 of 4 donors emit none)
# reveal_container = true          # false = no cask prop; wire your own scenery (see below)
```

`act_hop_to` is required whenever the save act is on (`act = true`, the default) — the donor performs the
save on the floor, then hops back onto the cask; without it `lint` and `build` refuse the block. Only
`act = false` drops it.

The protocol follows field 407's real cask — with two documented departures: its director indirection
(below) and the show-fold (above), so this is a faithful *reconstruction*, not a byte replay. The
cask's press handler is a **one-shot** guard — pressing it again after the pop is inert —
that locks control, raises a shared handshake, and requests the pop; the moogle's own idle loop, which
has been polling a shared transient byte since spawn, sees the request, shows itself
(`SetObjectFlags(5)`), runs the invariant airborne spine —

```
SetJumpAnimation(2917, blendA, blendB)
[RunSoundCode3(...) -- only 2/4 donors emit this; default none]
TurnTowardPosition(face) ; WaitTurn()
RunJumpAnimation() ; WaitAnimation()
SetupJump(jump_to, steps) ; Jump()
RunLandAnimation() ; WaitAnimation()
```

— then the post-land dressing (`TurnTowardObject(player, 48)`, `WaitTurn`, `FollowFocus(1)`, restoring
`SetObjectLogicalSize(40, 40, 55)`), and finally releases the handshake so the cask's own poll unblocks
and hands control back. `content/savepoint.py`'s "THE CASK REVEAL" section has the byte-cited constants
(`REVEAL_STATE_IDX` = `MAP.Byte[32]`, the donor's own reveal-state slot; `REVEAL_HANDSHAKE_BIT` =
`MAP.Bit[323]`, adjacent to the ACT's own `MAP.Bit[322]`) and the full per-donor variance table (SFX ids,
the emerge gesture only field 253 plays, the blend-argument split).

> ⚠ **KNOWN OPEN (2026-07-19, playtested at 30210).** Two items ship unresolved:
>
> 1. **After a SAVE the moogle lands *in* the barrel instead of *on* it.** Reported twice; two attempted
>    fixes did not resolve it. Ruled out by inspecting the built field: the act's return lerp is correct
>    (barrel-top → ground → barrel-top, `act_rest` = container y + `reveal_height`), and the reopen
>    jump now lands on an instruction boundary (that fix was real, but it fixed the *post-save cancel
>    softlock*, a different symptom). Remaining suspects, in order: **(a)** `act_save_body`'s
>    `SetPathing(1)`, which runs *after* the return lerp and may snap the actor onto the walkmesh, off
>    the perch — the donor calls it too, but its moogle may be re-placed afterwards by its director;
>    **(b)** the donor's post-save state walk — field 407's entry-0 tag-1 **director** drives state
>    `1 → 4 → 102` after the save, and case 102 *is* the stow-into-barrel, so the kit may simply be
>    missing the re-place step; **(c)** the act's `_self_angle_flip` / head-focus close-out.
>    **Next move:** decode field 407's entry-0 tag-1 director end to end — it is ~44 instructions and is
>    the one piece of this cycle never fully read. Do not synthesize around it again.
> 2. **The menu carries no speaker name.** Field 407 seeds `MAP.Byte[37] = 8` (Kumop's roster id) and
>    renders it through `[TEXT=0,0]`. The kit does exactly this, but only when `[savepoint.mognet]` is
>    configured (`build._speaks_as_roster` + the `prologue=` hook). Giving any save moogle a roster
>    identity is the fix.

**The rendezvous is per save point.** Each `barrel_pop` save point gets its own pair —
`MAP.Byte[32 + k]` / `MAP.Bit[323 + k]`, `k` counting the barrel_pop save points only. A single shared
pair let every cask on a field drive every moogle: pressing one popped them all and left the other casks
inert. The kit reserves **four** pairs per field (`REVEAL_MAX_PER_FIELD`); a fifth is a build error rather
than a silent wrap into the next reserved var.

**The press-zone is gated until the pop.** A `[[savepoint]]`'s zone opens the save menu on its own, so
without a gate the player could stand on it and save while the moogle was still inside the cask — the
reveal would be pure decoration. With `barrel_pop` the zone's dispatch is prefixed with
`if (state != DONE) return`. The moogle's own **talk** path needs no gate: it is unreachable while hidden
because `SetObjectFlags(14)` carries the disable-talk bit.

⚠ **Transient by design.** These are `MAP` vars, which the engine wipes on every field load — so leaving
and re-entering re-hides the moogle and re-closes the zone gate, and the player pops the cask again each
visit. That matches the donor (its state lives in the same wiped byte). It is per-visit theatre, not
persistence; if you want a save point that is permanently open after first use, use `reveal_style =
"instant"` (the default).

**Talkability while hidden — no extra gating needed.** `SetObjectFlags(14)` already carries the
disable-talk bit (bit 8; see `content.chest`'s own "OPEN = CLOSED + disable-talk(8): solid but NO '!' /
inert once looted" precedent for the same bitfield), so `IsActuallyTalkable`'s per-frame poll is already
suppressed from the moment the moogle spawns hidden — pressing where a hidden moogle stands does nothing,
with zero extra code. `SetObjectFlags(5)` on pop omits that bit, so talk goes live the instant the moogle
is shown.

**The show-fold simplification (documented, deliberate).** Field 407's own pop arm does *not* set
`SetObjectFlags(5)` itself — a separate state write does, driven by an external director this kit doesn't
synthesize for a from-scratch field. The reveal folds the show into the pop body itself (the first thing
it does): functionally identical for a fresh field, but not a byte-for-byte replay of field 407's own
two-state dance.

**`reveal_container = false`** ships no cask prop at all. The field author is then responsible for their
own trigger scenery (a `[[prop]]`, a carried object, whatever fits the room) and wires it to
`content.savepoint.cask_trigger_body()` — the exported one-shot-guard + handshake body — by hand; the
moogle's own reveal loop is style-agnostic about *what* sets `MAP.Byte[32] = 1` and `MAP.Bit[323] = 1`,
only that something does.

### Not synthesized

The two **one-off story cutscene** reveals (fields 115/306) are carry-only (below) — their choreography
is entangled with field-specific story state, not a reusable template. The **flying Treno shuttle**
reveal is explicitly **UNVERIFIED** here: its clip ids are known only from an earlier, unchecked research
note, never independently byte-decoded for this pass — treat it as a research lead, not ground truth.
Fields **1421 and 2655** use a third, undecoded reveal shape (built on the ACT's own 6503 hop clip rather
than the barrel-pop's 2917) and are out of scope. The verbatim carry below is the way to get any of these
faithfully; the interact-time ACT itself IS synthesized (next section) regardless of which reveal a field
uses.

- `ff9mapkit/eb/opcodes.py` — `menu(menu_id, sub_id=0)` (0x75; `menu(4,0)` = save).
- `ff9mapkit/content/savepoint.py` — `save_dispatch()`, `savepoint_region(zone, *, bubble)`,
  `inject_savepoint` / `inject_savepoints`, the ACT section (`act_save_body`, `inject_act_cluster`), and
  the CASK REVEAL section (`reveal_state_loop`, `build_cask_init`, `cask_trigger_body`,
  `inject_barrel_pop_reveal`).
- `build.py` — `[[savepoint]]` validated (zone 4–5 pts) + injected (a 4-pt zone is widened to the
  `quad_zone` doubled-last-vertex convex quad, the `IsInQuad` dead-zone fix).

## The moogle's ACT — two ways to get it

**Synthesis (SHIPPED, default ON).** `[[savepoint]]`'s moogle now performs the real save choreography.
The 4-agent byte census (2026-07-18, every one of the 65 `Menu(4,0)` field ids) proved the interact-time
act is ONE invariant template across all 57 moogle instances, so the kit emits that template: on the
confirmed Yes — and only then, the donor's decline law — the moogle hops (`SAVE_JUMP` 6503 + the
universal SFX 1362/2631), the **book** (model 133) and **feather** (model 134) snap to it and open
(4641 / **4652** — the 4651 the old table listed is wrong, byte-verified in fields 300 AND 810), the
moogle opens its book (4645) while its save line shows, `Menu(4,0)` runs latched, then everything
reverses (props vanish, hop back with the direction-asymmetric landing thud 682, the player-watch pose
releasing through the donor's own `MAP.Bit[322]` handshake). The build injects the whole cluster —
the two hidden props with appear/hide tags, two grafted player functions, the moogle's load-bearing
`SetJumpAnimation(6503, 26, 30)` preload — automatically.

```toml
[[savepoint]]
zone = [[-100,-100],[100,-100],[100,100],[-100,100]]
act = true                    # the default; false = the pre-act still moogle
act_text = "Here we go, kupo!"   # the WindowAsync(1,128,·) line during the act
act_hop_to = [-250, -900]     # OPTIONAL landing spot: hop there and back with the donor's
                              # 15-frame lerp (default: hop in place at the moogle's pos).
                              # Per-room: pick an on-floor spot -- lint does not check it
```

The act requires the moogle and dialogue (it plays inside the confirmed-Yes arm); the press REGION
stays actless by design — a type-1 region has no model, exactly the donor's moogle-less Memoria family.

The census's clip law, for reference (and for hand-authored choreography):

| clip | id | role |
|---|---|---|
| `ANH_NPC_F0_MOG_IDLE` | 2904 | rest pose |
| `ANH_NPC_F0_MOG_SAVE_JUMP` | 6503 | the hop — both directions, both moogle models (220 AND 129) |
| `ANH_NPC_F0_MOG_SAVE_OPEN` | 4645 | the Moogle opens the book |
| `ANH_ACC_F0_MGR_SAVE_OPEN` | 4641 | the book opens (book = model 133 in 57/57 fields) |
| `ANH_ACC_F0_MGP_SAVE_OPEN` | **4652** | the feather writes (feather = model 134 in 55/57) |

**Faithful verbatim carry (SHIPPED — the full cluster, automatic).** `ff9mapkit import <field>
--save-moogle` carries a real field's save point **verbatim** as a faithful FF9 save point: the hidden
save Moogle pops out of its barrel and runs the full save flourish, exactly as the original. The flag
**implies `--graft-player-funcs`** (the carried objects + pose funcs must exist) and **only fires on a
field that actually has a save point** — on **either** save-Moogle model (`eventscan.SAVE_MOOGLE_MODELS`
= {220, 129}; seeding on 220 alone silently dropped the save point on the 7 model-129 fields). It emits a
`[[save_moogle]]` block:

```toml
[[save_moogle]]
from = "407"                                          # the donor field
director = "UDFT_NATIVE.savemoogle_director.bin"      # the donor's main-loop puppeteer, grafted into entry-0 tag-1
carried = true                                        # the cluster lives in the [[object]]/[[player_func]] blocks the import emits
```

**Donor coverage is limited and now says so.** The director is only carried when the donor's entry-0
tag-1 is a clean shared-var driver — true for just **14 of the 55** save fields (field 407 is the
reference; the canonical Ice Cavern moogle, field 300, is *refused*). When it is refused the import now
prints the reason and leaves it as a comment in the emitted TOML, instead of silently shipping a Moogle
with no puppeteer. See `eventscan.savepoint_director_report`.

It reconstitutes the real cluster: the **hidden Moogle + book/feather/tent**, the **player-pose surgery**
(tags 13/14/15), and the **director** — the save Moogle's main-loop state machine, which `build.py` grafts
via [`savepoint.py:graft_director`](../ff9mapkit/content/savepoint.py) into the fork's empty entry-0 tag-1
(it drives the Moogle through shared transient MAP vars, so it grafts verbatim). `build.py` validates that a
`carried=true` block has its `[[object]]`/`[[player_func]]` cluster. The spawn pose is normalised to its
rest pose so a fork shows no load flash.

## In-game proof

The save menu **opens, writes a slot, and reloads** correctly **in a custom field (id ≥ 4000)** — the
save → Continue-into-a-custom-field path round-trips in-game (CAMPAIGN_IMPORT.md §7, load-bearing test #2;
the `fldMapNo` round-trip is detailed in [GLOBAL_RESOURCES.md](GLOBAL_RESOURCES.md)). The verbatim
save-moogle carry is complete and proven (see [FORK_FIDELITY.md](FORK_FIDELITY.md)). The only piece the kit
can't self-check is that this **synthesized** region opens the Menu where you stand — that placement is
verified manually in-game per build (every region trigger has this step).
