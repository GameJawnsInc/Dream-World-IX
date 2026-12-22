# The guest's main menu, rung 2: equipment changes (s180)

**What s180 is.** In a co-op session the guest's main menu runs the stock screens over a seated copy of the host's
party and bag (rung 0, s168). Rung 1 (s179) lets the guest change support abilities: the guest's press is forwarded to
the host, which checks it, applies it with stock primitives and answers. Rung 2 does the same for the Equip screen:
**Equip a piece, Off (remove a piece), Optimize, and the Shift "Ability" optimize.**

**Status: DEPLOYED and one-PC BENCHED (2026-12-20): every reachable row green, no engine bug (`s180/BENCH.md`); the owner's two-PC look (TWO-PC-CHECKS-S173.md Part D) is owed. Built 2026-12-19:** The engine is built in the shared clone (`build_memoria.py --no-deploy`,
frozen as `memoria-patches/s180-netsync-guest-menu-eq.patch`) and the kit side (twins, stand-in, bench lane, runners) is green
offline. Nothing is deployed and no game has been launched for s180. See "As built (s180)" at the end.

**Base:** the s179 engine as deployed (Memoria v2026.11.09 plus the patch stack s22-s179; the shared clone
`C:\gd\FFIX\Memoria\Assembly-CSharp`, s179 one-PC bench green, `studies/field-coop/s179/BENCH.md`).

**Links.** The study: [GUEST-MENU.md](GUEST-MENU.md) (the ladder in §13, the owner's decisions in §15). Rungs 0 and
1: [S168-DESIGN.md](S168-DESIGN.md) (decisions 22-30 for rung 1; "Grounding on the new base (s179)" and "As built
(s179 W1 + review)"). The wire registry: [`memoria-patches/README.md`](../../memoria-patches/README.md). The s179
bench: [s179/BENCH.md](s179/BENCH.md).

**Paths.** Every engine path is relative to `C:/gd/FFIX/Memoria/Assembly-CSharp/`. Short names:

| Short | File |
|---|---|
| EQ | `Global/EquipUI.cs` |
| GM | `Memoria/Netsync/NetSyncGuestMenu.cs` |
| NC | `Memoria/Netsync/NetSyncClient.cs` |
| NP | `Memoria/Netsync/NetSyncParty.cs` |
| ND | `Memoria/Netsync/NetSyncDiorama.cs` |
| ITEM | `Memoria/Data/ff9item.2.cs` |
| CE | `Memoria/Data/Characters/CharacterEquipment.cs` |
| FEQP | `Global/ff9feqp.cs` |
| PLAY | `Global/ff9play.cs` |
| HA | `Memoria/Harness/HarnessAgent.cs` |

Line numbers are from the live clone (base v2026.11.09 plus s22-s179). They replace the old-base numbers in GUEST-MENU.md
§13 and in the S168-DESIGN census table.

---

## 1. Scope

**In scope (forwarded to the host):**

- **Equip** a piece from the candidate list (the s168 census site E1, EQ:183).
- **Off**: take a piece off slots 1-4 (site E2, EQ:232).
- **Optimize** (`EquipStrongest`, EQ:1238-1277; site E3, EQ:329).
- **The Shift "Ability" optimize** (`EquipForAbilityLearning`, EQ:968-1078). It uses the same confirm and the same
  site as Optimize (EQ:335-338). Which one runs depends on Shift when Confirm is pressed: `Update` latches
  `_equipForAbilityLearning` from `UIKeyTrigger.IsShiftKeyPressed` every frame (EQ:23-24, :45-52).
  **Included.** It needs no extra wire shape, since both optimizers send their whole result as one batch (decision 2).
  Refusing it alone would need a separate guest check for a path that is just as safe once the host checks the batch.
- **The whole party**, keyed by CharacterId (owner decision 1, GUEST-MENU.md §15). This includes temporary members
  such as Marcus, Blank, Beatrix and Cinna while they are in the host's party. Stock gives non-default gear back to the
  bag when they swap out (PLAY:498-525), so no item is lost.

**Unchanged and still refused or view-only:**

- Party order and row: host only (owner decision 6). Order stays greyed.
- Item sort: the guest's view only (owner decision 7).
- Using items, and field abilities (applyMask b2, reserved). The ItemUI and AbilityUI A3 census sites stay refusals.
- Card, Config and Party stay greyed (s168).
- Equipping in battle: the battle menu is not the guest menu. `ff9feqp.FF9FEqp_Equip` is used only by `BattleUI`
  (`Global/battle/BattleUI.cs:630`, :636), and the BATTLE gate covers it anyway.

---

## 2. Decisions

Each decision is grounded in the engine. When a decision departs from a lane's suggestion, it says so.

1. **The guest runs the stock body on the seated copy, then forwards the result** (the rung-1 local-apply pattern).
   Each of E1, E2 and E3 gets a HEAD before the stock body and a TAIL after it, as AbilityUI does
   (`Global/AbilityUI.cs:419`, :496). The stock code computes the result, including both optimizers, so neither
   machine re-implements Optimize. The host never runs an optimizer: `EquipStrongest` and `EquipForAbilityLearning`
   are instance methods bound to `party.member[currentPartyIndex]` and the screen (EQ:968, :1238). The host checks and
   applies the guest's absolute result.

2. **One new ring kind: kind 2 = EQ_SET, the absolute five-slot vector.** Body:
   `[charId u8][flags u8][before u16 x5][after u16 x5]`, 22 B. This one shape covers Equip (one slot differs), Off (one
   slot goes to NoItem), and both optimizers (any slots differ). Optimize is **one entry**, never one entry per slot:
   five per-slot entries would exceed the ring cap of 4 (GM `RingCap`, S168 decision 23). It mirrors SA_SET's absolute
   target sets (GM:1950-1964), so `after == current` gives ALREADY for free. The flags byte exists only for the host's
   line (b0 Optimize, b1 the Ability optimize); without it the host cannot tell a one-slot Optimize from an Equip. This
   picks the critic's choice among the three lane shapes.

3. **`before` is section 1's equipment as received**, never read back from the seated copy. Section 1 carries
   `equip[0..4]` as u16 every frame (NP:138-139). The stock stat preview writes the seated copy's slot and runs
   `FF9Play_Update` (EQ:577-589), which clamps `cur.hp`/`cur.mp` (PLAY:419-422). So the seated copy can drift from the
   wire in ways the CAS must not see. This carries rung 1's "before = as received" law (S168 decision 23).

4. **The weapon slot can be changed but never emptied.** Every stock path keeps slot 0 filled: E2 refuses part 0
   (EQ:230, :258-261), Off mode greys the weapon row (EQ:640-645), the preview's `checkUnequip` excludes part 0
   (EQ:562), the Ability optimize skips slot 0 when it strips (EQ:1065), and `EquipStrongest` never writes NoItem. The
   host refuses `before[0] != NoItem && after[0] == NoItem` as NOT_ALLOWED. NoItem to NoItem is allowed: a character
   whose weapon slot is already empty is not made worse.

5. **The host checks legality against its own tables on its own live PLAYER.** `CanEquip` (EQ:868-885) is a private
   instance method, and `partMask` is a private instance array (EQ:1396), so s180 adds a static twin in GM with the same
   three tests:
   - the character mask: `itemData.equip & GetCharacterEquipMask(p)` (FEQP:9-17);
   - the slot type: `itemData.type & partMask[slot]`;
   - `use_condition`, evaluated with NCalc on the host's pre-change PLAYER (EQ:873-883).
   The guest's candidate list can legitimately disagree: the kit's `[[item]] equippable_by`, `ItemEquipPatch.txt`
   (applied cumulatively from every mod folder, ITEM:96-108, :598-631), and `use_condition` reading global, non-PLAYER
   state such as gil, counts, FieldId and GameTime (`NCalc/NCalcUtility.cs:277-298`) can all differ between installs.
   So a NOT_EQUIPPABLE answer in modded content is expected, not a bug. The host is authoritative.

6. **The apply is inlined, never bare `Change`.** `CharacterEquipment.Change` ignores a failed `FF9Item_Remove`
   ("Ignore missing item", CE:118-119) and writes the slot anyway (CE:121). So bare `Change` mints an item the bag no
   longer holds. `PLAYER_EQUIP` (`Global/Event/Engine/EventEngine.DoEventCode.cs:3204-3216`) and
   `EquipForAbilityLearning` (EQ:1059, :1066, :1073) inherit this. The s180 helper keeps PLAYER_EQUIP's shape (headless,
   keyed by CharacterId, primitives and then ONE `FF9FEqp_UpdatePlayer`), but inlines `Change`'s steps and checks every
   return. `FF9Item_Add` returns the count it actually added, 0 at the 99 cap (ITEM:250-256). `FF9Item_Remove` returns
   the count it actually removed, 0 with no live row (ITEM:271-282). The helper requires exactly 1 from each.

7. **A dry run decides availability before any write, and the order is per id.**
   - **The net check.** For every id the batch touches: `final = bag(id) + released(id) - taken(id)` must be in
     [0, 99] (`FF9ITEM_COUNT_MAX`, ITEM:40). Below 0 answers GONE; above 99 answers BAG_FULL.
   - **The order rule.** For each id, remove first if `bag(id) >= taken(id)`, else add first. Since one batch moves at
     most 5 pieces, adding first never passes 99 once the net check holds. This is the critic's rule. Neither the
     two-phase order (all Offs first: loses a copy when bag = 99 and X moves between two slots) nor stock's per-slot
     order (fails when X moves slots with bag = 0) is always safe.
   - **How live this is.** The order only matters for an id both taken off and put on in one batch, which needs an item
     with more than one slot-type bit (`FF9Item_GetEquipPart` returns the first bit, ITEM:284-298). A read of this
     install's `StreamingAssets/Data/Items/Items.csv` found **0 of 256** items with more than one of the five slot bits,
     and no mod folder in the live stack overrides Items.csv. So the rule is defensive today, kept because mods can add
     such items. One offline row covers it.

8. **The conservation tripwire sums over the whole roster, and the roster is an argument.** For every item id i:
   `M(i) = Σ bag rows with id i (count > 0) + Σ over every PLAYER in w.Roster, slots 0-4, of [equip[s] == i]`.
   M before equals M after for every id, NoItem excluded, Moonstone included. Do not reuse
   `FF9Item_GetEquipCount`: it counts only `info.party != 0` (ITEM:301-310), and benched characters still wear gear.
   `w` is the helper's world seam, `GmEqWorld { List<FF9ITEM> Bag; IList<PLAYER> Roster; UInt32 Gil; rare_item_obtained;
   rare_item_used; PLAYER[] PartyMember }`. Production fills it from `FF9StateSystem.Common.FF9` (`item`, `player`,
   `party.gil`, the two rare sets, `party.member`); the bench fills it with its own roster, which includes the bench
   PLAYER `p`. TWE1 and TWE3 read only `w`, never `FF9StateSystem` (review code-truth-1: s179's apply reads only `p`,
   GM:2543-2547, :2576-2594, and a bench PLAYER outside `FF9.player` would otherwise trip TWE1 on every bench row).

9. **Equip is allowed under every `LockEquippedAbilities` value.** Under lock 1/3, `FF9FEqp_UpdateSA` sets every
   passive on the preset to exactly "taught by the current gear" (FEQP:39-44). That is stock's own re-derive path,
   not a hazard. Gate 4 (LOCKED) stays SA-only. s179's pre-check ("the load-wipe equation must already hold, else
   ENGINE", GM:2587-2593) is **not copied**. Under lock 1/3, `FF9Play_Update` sets `cur.capa = basis.capa` (PLAY:357)
   and `CalculateGemsPlayer` returns at once (`Memoria/Data/ff9abil.cs:261`), so the equation is not a stock invariant
   there and the pre-check would refuse every equip. TW2 becomes "if it held before, it holds after", under lock 0/2
   only.

10. **Equip uses the stock update, unlike rung 1.** Rung 1 deliberately avoided `FF9FEqp_UpdatePlayer` (S168 decision
    27). Rung 2 must call it once, because the stock Equip screen does (`UpdateCharacterData`, EQ:958-961). Its SA sweep
    is the legal consequence of the change: under lock 0/2 it turns off any enabled SA that is no longer taught and not
    mastered (FEQP:45-61). `CalculateGemsPlayer` can also drop an SA that no longer fits `max.capa`
    (`Memoria/Data/ff9abil.cs:268-280`).

11. **More BUSY states for the equip kind.** s179's `SaUiBusyRule` (GM:2432-2436) lets every menu state pass. For
    kind 2 the host also answers BUSY when:
    - the host's UI state is `Shop` (`Global/UI/UIManager.cs:780`; this covers synthesis). Selling credits gil for the
      full count after a partial remove (`Global/ShopUI.cs:445-451`), and synthesis removes ingredients without a check
      (`Global/ShopUI.cs:418-423`). A guest equip that consumed a piece under an open shop list could mint gil or give a
      free synthesis on the host's real save.
    - the host's UI state is `PartySetting`: that screen reshapes `party.member` while it caches it.
    - the host is in a scene (`_hostScene.Active`, NC:12832-12857) or in its own announced field transition
      (`_intentActive`, NC:4457-4458). A guest change landing between two opcodes of a story scene that swaps gear
      (PLAYER_EQUIP, ITEMADD/ITEMDELETE, the party-change path, `Global/Event/Engine/EventEngine.DoEventCode.cs:1482-1505`,
      :2775-2791, :3204-3216) changes what the scene does.
    - **the host has no control on its own HUD**: `!ee.GetUserControl()` while the UI state is FieldHUD or WorldHUD
      (K3's predicate, section 4.9). This is computed in the drain itself, this frame, for every kind-2 entry.
    **What the scene fact does not cover** (review save-safety-5b / code-truth-11). The drain runs BEFORE
    `UpdateHostScene` in the same Update (NC:4461-4464), so `_hostScene.Active` is last frame's value. And the scene
    rises only when a text line is open with control off, or on a talk start (NC:12836-12838). A control-off script span
    before its first line, a span with no line at all, and the first frame of every line pass the `_hostScene` term.
    The no-control term above closes those for kind 2 once K3 has calibrated it. Until K3 passes, the claim is only
    "scenes with a line or a talk, from their second frame". Correctness never rests on this BUSY: the CAS and the live
    dry run still decide every write (section 4.9).
    Serialize (saving) passes: the save is synchronous, so it captures either the before or the after state. The SA
    kind keeps its gates byte for byte.

12. **One character at a time for equipment, and no cross-kind chains.** The bag is shared by every member, so
    optimistic bag edits from two members' pending chains cannot be rolled back separately. And after an equip, the
    guest cannot predict the host's SA result (FEQP:39-61, `Memoria/Data/ff9abil.cs:268-280`; the lock value is per
    machine, `Memoria/Configuration/Structure/BattleSection.cs:76`), so the rung-1 chain check (`SaChainBeforeRule`,
    GM:3246-3253, used at GM:3772) cannot be extended across kinds. The guest refuses locally, with a buzz and the
    "wait" line:
    - an equip press for member D while member C has a pending EQ entry;
    - an SA press for C while C has a pending EQ entry;
    - an equip press for C while C has a pending SA entry.
    Several equip presses for the same member still chain (each entry's `before` is the previous entry's `after`, as
    rung 1). This is owner question 4.
    An SA press for another member D while C's EQ entry is pending (and an equip press for C while D's SA entry is
    pending) stays allowed. The bag is then protected by the bag hold in decision 13, not by a refusal.

13. **The guest re-seat becomes "C plus the bag".** s179's `ReseatMemberImpl` (GM:4438-4521) rebuilds C alone, and its
    witness skips the bag (GM:1677-1679, :1735). After rung 2 every answer and every snap-back also re-seats section 3
    into the seated bag, from the same frame as C, **except while any EQ entry is pending** (review code-truth-6).
    - **The bag hold is whole.** While any member has an unanswered EQ entry, no answer reconciles the bag. An SA answer
      for another member D (SaResolve acts on members no longer pending, GM:4180-4218) re-seats D alone, never the bag
      and never the coherent members. Otherwise D's answer, from a frame without C's equip, would put the piece back in
      the bag while C's held copy still wears it. The bag is reconciled by the answer, expiry or snap-back that leaves
      no EQ entry pending.
    - **Reconcile in place**, never replace. Set each seated row's count from the host (0 if absent), and put host ids
      the list lacks into the first count-0 row or append them (`FF9Item_Add`'s own policy, ITEM:258-266). This keeps
      the stock screens' cached `FF9ITEM` references valid (EquipUI's candidate list, EQ:815-830) and keeps the guest's
      own sort (owner decision 7). Replacing the list, as the seat does (GM:1083-1100), would orphan those references.
    - **The guard:** the reconcile runs only while seated and only if `!ReferenceEquals(ff9.item, rec.Item)`. `rec.Item`
      is the guest's own bag (GM:1133, restored at GM:1228). This is the one route by which a rung-2 guest bug could
      reach the guest's own save.
    - **The witness first:** the bag rows are witnessed (every id known to this install) before the reconcile. An
      unknown id keeps the current bag and turns the equip lane view-only, with its line. The host can gain an id
      mid-menu (ITEMADD), and `DisplayInventory` indexes a throwing dictionary for every row (EQ:821).
    - **Coherence:** a bag re-seat also re-seats every present member that holds no pending entry and whose section-1
      slot differs from its seated copy. Otherwise, for example, a hat the host took off Vivi could show both worn and in
      the bag. A member with a pending SA entry keeps its view (the rung-1 hold). If the frame's party set no longer
      matches the seated set, the equip lane turns view-only.
    - **An order-free bag word** is added to the fingerprints for rung-2 comparisons. The in-order bag word (GM:6341)
      legitimately differs after a reconcile, because section 3 skips the host's count-0 rows (NP:190-201), so the
      host's hole reuse fills a row the guest never saw.

14. **Two host-side guards protect the host's real save from its own open Equip screen.** The host's candidate list
    holds references to live bag rows (EQ:815-830), and the host's confirm reads `.id` through them at press time
    (EQ:193). A guest equip can drive a row to 0. A later unequip can then reuse that row with a different id
    (ITEM:258-264). The host's next confirm would then either duplicate the old piece (stock E1 adds the old piece before
    it removes the new one, EQ:194-205) or equip a different item than the one shown, possibly in the wrong slot.
    - **The redraw hook:** `EquipUI.CoopRedrawEquip(CharacterId c, Boolean bagChanged)` sets a dirty flag. The flag is
      consumed in `EquipUI.Update` once the screen is active and not Loading. s179's AbilityUI hook simply returns while
      Loading (`Global/AbilityUI.cs:1639`), and Equip's own confirm starts a Loading tween (EQ:213), so a returning hook
      would lose the redraw. It is called after every applied guest equip, on the host, and after every re-seat or
      snap-back, on the guest (section 5.5).
    - **The list-generation guard** (inert for vanilla): a static `HostEqGen` in GM counts applied guest equip changes.
      It stays 0 outside co-op. `DisplayInventory` stamps the list with it. At the host's E1, if the stamp differs from
      `HostEqGen`, the confirm plays 102, rebuilds the list and returns before `ImpactfulActionCount++` (EQ:189). With
      no guest apply the stamp is always 0 = 0, so the stock body runs byte for byte. Checking the count alone is not
      enough, because hole reuse rewrites `.id`.

15. **The snapshot is s179's plus the bag, the equipment, the serial number and the Moonstone counter.** The rollback
    restores the bag in place, on the same `FF9ITEM` objects (section 4.6).

16. **The host helper is bench-pure through a bag seam, not a global swap.** The stock primitives hard-code
    `FF9StateSystem.Common.FF9.item` (ITEM:233, :257, :266), and `CharacterParameter.GetSerialNumber` evaluates against
    `FF9StateSystem.Common.FF9.GetPlayer(Id)`, not the PLAYER it is given (`Memoria/Data/Characters/CharacterParameter.cs:58-69`).
    The helper therefore takes the bag as a `List<FF9ITEM>` argument and uses byte-faithful twins of
    `FF9Item_GetPtr`/`Add`/`Remove` over it. It also has a serial-number twin that evaluates
    `CharacterParameterList[p.info.slot_no].SerialNumberFormula` (PLAY:144-148) with `InitializeExpressionPlayer(p)`.
    That twin is identical to stock whenever `p` is `GetPlayer(Id)`. Production passes `FF9.item` and runs the two
    production-only side effects: the Moonstone counter and the achievement report. A bracketed swap of `FF9.item` would
    be a process-wide global patch (the memory's module-global law). The read seam `NetSyncParty.BagSource` (NP:89-91)
    is the precedent.

17. **Every refusal gets its own result code, and the section-13 format does not change.** New codes 16-18 (section 3.2).
    Codes 16-31 are wire-safe: the strict reader requires only fmt 1 and `6 + 5n` bytes (GM:2104-2111) and keeps any
    result byte. An s179 guest shows an unknown code with the generic refusal words and the buzz (`SaRefusedRule`,
    GM:3994-3997). Codes 32-35 and 0xFF are not free: they share `SaLineRule`'s switch as guest-local codes (GM:3594-3598)
    and as `SaPass` (GM:2244).

18. **The 99 cap is refused.** Stock silently destroys a piece taken off onto a stack of 99: every stock caller ignores
    `FF9Item_Add`'s return (CE:114; EQ:198, :248, :1267). The host answers BAG_FULL instead. This departs from stock, to
    protect the host's save. It is owner question 1.

19. **The host never bumps `ImpactfulActionCount`.** Stock bumps it at EQ:189, :240 and :334. Its only reader is the
    in-battle menu path (`Global/battle/BattleHUD/BattleHUD.cs:2805`). s179's apply already holds to this (GM:2547).
    The guest's local stock body still bumps the guest's own counter. That is harmless: `MainMenuUI` resets it on Show
    (`Global/MainMenuUI.cs:79`).

20. **One host line per applied entry**, one line per Optimize batch (owner question 3). An equip apply also redraws
    the host's Ability screen, because the equip may have turned SAs off.

21. **The host's Ability screen gets the same two guards as its Equip screen** (review save-safety-1). s179's
    `AbilityUI.CoopRedrawSupport(c)` (`Global/AbilityUI.cs:1635-1658`) is not enough for an equip: it returns unless
    the screen is the live state, not Loading, on the support list and showing `c` (:1639-1645). The equip-taught cache
    `equipmentPartInAbilityDict` is rebuilt only by `InitialData`, whose only callers are the character switch (:1369)
    and that hook (:1646); entering the support list or the Use list runs only `SetAbilityInfo` (:316-330). Both
    `CheckSAType` (:1305-1322) and `CheckAAType` (:1270) read the cache, and the Enable branch of the SA confirm pays
    stones on its verdict (:423-430). So, under lock 0/2: the host sits on the sub-menu for Zidane, the guest takes off
    the Wrist that teaches an enabled, unlearned Flee-Gil, the host apply's `FF9FEqp_UpdateSA` turns it off and refunds
    its stones (FEQP:45-61), the hook returns early, the host opens the support list, the stale cache draws Flee-Gil as
    Enable, the host enables it and saves an SA that is neither learned nor taught. No tripwire sees it, since the write
    is the host's own stock confirm.
    - **The dirty flag:** a new `AbilityUI.CoopRedrawEquipTaught(CharacterId c)` sets a dirty flag (with `c`). It is
      consumed in `AbilityUI.Update` once the screen is active and not Loading, whatever the sub-menu: if the screen
      shows `c`, it re-runs `InitialData`, then `DisplaySA` when the support list is up (and `SetAbilityInfo` when the Use
      list is up), then `DisplayCharacter(false)`. The flag survives Loading and a hidden screen; a character switch
      consumes it for free, since that runs `InitialData` anyway.
    - **The generation guard** (inert for vanilla): `InitialData` stamps the screen with `HostEqGen` (decision 14). At the
      SA confirm (A1, before the `Enable`/`Selected` branches, beside the s179 HEAD at :419) and the AA confirm (the Use
      list), if the stamp differs from `HostEqGen`, the confirm plays 102, re-runs `InitialData` and the list's draw, and
      returns before any write. With no guest apply the stamp is always 0 = 0, so the stock body runs byte for byte.
    The guest calls the same hook after every re-seat that changed C's equipment (section 5.5); on the guest the stamp
    uses the guest's own re-seat counter (section 5.1).

---

## 3. The wire

### 3.1 The request: type-8 ring, kind 2 EQ_SET (guest to host)

The ring framing is unchanged (GM:1810-1816; README "type 8"): `[fmt u8=1][epoch u16 LE][n u8 <= 4]`, then n entries of
`[seq u16][kind u8][len u16 LE][body]`, oldest first. The codec already carries any kind's raw body
(`WriteRingCapped` GM:1934, `ReadRingImpl` GM:2006-2008). s180 adds a kind-2 decoder beside `TryReadSaSet` (GM:2034-2049).

**Kind 2 body (len = 22):**

| Offset | Size | Field | Rule |
|---|---|---|---|
| 0 | u8 | charId | a CharacterId (0-255). Matched by `.Index`, never by slot |
| 1 | u8 | flags | b0 = Optimize, b1 = the Ability optimize (b1 only with b0). Bits 2-7 must be 0 |
| 2 | u16 x5 LE | before[0..4] | C's equipment as received in section 1. 255 = NoItem (`RegularItem.NoItem`, `Memoria/Data/Battle/RegularItem.cs:5`) |
| 12 | u16 x5 LE | after[0..4] | the absolute target vector |

- **Entry size** 5 + 22 = 27 B. A full ring is 4 + 4 x 27 = **112 B**, far under `MaxPayload` 8192
  (`Memoria/Netsync/NetSyncSocket.cs:223`). A ring that mixes kinds is still capped by `WriteRingCapped` (GM:1942).
- **MALFORMED** (code 14): len != 22, a flags bit 2-7 set, or b1 without b0. `CharId` is taken from `Body[0]` for every
  guest-menu kind, so the answer and the host log name the member even for a malformed body (today a non-kind-1 entry
  keeps `CharId` 0, GM:2010-2013).
- **A no-op is never sent.** `after == before` is never enqueued (the TAIL's equal rule). A crafted one is answered
  ALREADY when the host's current vector equals it, otherwise STALE.
- **Width.** u16 matches sections 1 and 3 (NP:138-139, :190-201). Memoria item ids can exceed 255, and NoItem = 255 sits
  inside the range, so u8 is not enough. Sections 1 and 3 truncate with a `(UInt16)` cast on the host (NP:139, :193),
  so the guest receives an aliased id that fits u16 and may name a real item; **the guest cannot detect a host id above
  65535** (review save-safety-4). Only the host can, and it does: gate 7 compares the host's full-width `RegularItem`
  `p.equip[s]` against the wire value widened to `RegularItem`, never `(UInt16)p.equip[s]`, so any host id above 65535
  always answers STALE; and the apply takes every `old` from `p.equip`, never from `before[]` (section 4.3).

### 3.2 The answer: section 13, unchanged layout

`[fmt=1][guestEpoch u16][through u16][n u8 <= 8]`, then n answers of `[seq u16][kind u8][charId u8][result u8]`
(GM:1817-1820, codec GM:2074-2134). The answer echoes kind 2. The send rule (`Sec13SendRule`, GM:3158-3163), the fit
check (GM:3169-3172) and `TrailReserve` 479 (GM:1776-1789) are unchanged, since the format is unchanged.

**Result codes used by kind 2.** Existing codes keep their meaning. New codes go in the README registry first.

| Code | Name | Kind 2 meaning |
|---|---|---|
| 0 | applied | written; C's post-apply vector rides the same frame |
| 1 | already | the host's current vector == after; no write |
| 2 | stale | the host's current vector != before (and != after) |
| 3 | battle | host gMode 2/4, or BattleHUD/BattleResult |
| 4 | busy | s179's busy states, plus decision 11's (Shop, PartySetting, scene, transition) |
| 6 | not_in_party | C is not exactly one live `party.member` |
| 7 | unknown | an id in before/after (other than 255) is not in the host's `_FF9Item_Data` |
| 8 | not_allowed | the weapon slot would be emptied (decision 4) |
| 12 | engine | a tripwire fired (the whole snapshot was rolled back), or a fault |
| 13 | older | a host without kind 2 (the s179 intake, GM:2940-2941) |
| 14 | malformed | section 3.1's rules |
| 15 | lever | this host's `apply off eq` (or caps off) |
| **16** | **gone** | NEW: a piece in after is not in the host's bag (net < 0) |
| **17** | **bag_full** | NEW: a piece taken off would pass 99 in the host's bag (net > 99) |
| **18** | **not_equippable** | NEW: the character mask, the slot type or `use_condition` refuses a changed slot (decision 5) |

Codes 5 (locked), 9 (not_learned), 10 (stones) and 11 (shape) never answer kind 2.

### 3.3 Section 12: the policy bit and applyMask bit

The section-12 layout is unchanged (GM:1374-1385): `[fmt=1][policy][applyMask][gil u32]...`.

- **applyMask b1 (0x02) = this host applies EQ_SET.** Reserved in README for equip. Cleared by `apply off eq` or `apply
  off`.
- **policy b2 (0x04) = this host implements rung 2.** It is free (README lists b2-b7 as zero) and follows the G-16
  pattern. It lets the guest tell an s179 host (b2 clear: OLDER) from an s180 host under `apply off eq` (b2 set,
  applyMask b1 clear: LEVER).
- An s180 host stamps **policy 0x06, applyMask 0x03**, minus any lever. `HostApplyMaskRule` (GM:2223-2236) becomes
  per-kind.

### 3.4 The handshake, both directions

No new caps bit is needed: b3 already covers the whole guest menu (`NetSyncWorldWalk.cs:225-230`). Both kinds stop when
FeatureOn(b3) fails on either side.

| Guest | Host | Result |
|---|---|---|
| s180 | s180 | both kinds live |
| s180 | s179 (policy 0x02, applyMask 0x01) | the equip HEAD reads policy b2 clear as **OLDER locally**: buzz, line, nothing sent. SA unchanged. If a kind-2 entry still arrived (a crafted one), the s179 intake answers OLDER without deciding and advances `through` (GM:2940-2941); the guest matches by seq and snaps back C plus the bag |
| s180 | s168 (policy 0) | everything OLDER, as today |
| s179 | s180 | `SaHeadRule` tests bits with `&` (GM:3688-3691), so SA works under policy 0x06 / applyMask 0x03. Its `CensusRule` still refuses E1-E3 (GM:6012-6023): rung 0's refusal and line. It never sends kind 2 |
| either | either, caps off | both kinds off |

The s180 host must keep kind 1 byte for byte: the same section-13 format, the same ledger semantics, the same kind-1
answers.

### 3.5 Free ids, confirmed in this pass

- **Type-8 kind 2:** unclaimed. The README row "2+" is shared between comms (b2) and "later guest-menu kinds under
  applyMask" (README:112). s180 claims **kind 2 = EQ_SET** explicitly in the registry first. Comms takes 3+.
- **applyMask b1:** reserved for equip (README:113). **policy b2:** free (README:116).
- **Section-13 results 16-18:** free (decision 17).
- **Sections:** none new. 14 stays earmarked for the quit word (README:106).
- **Overlay states:** none new. Overlays 29 and 30 are reused, so the `OverlayNamesDistinct` bound of 30 holds.
- **Guest-local refusal codes:** 36 (`EqLocalWait`, the one-at-a-time hold) and 37 (`EqLocalStaleRow`, a candidate row
  the seated bag no longer holds). 32-35 are taken (GM:3594-3597).
- **The bench seeder field id 30817:** free in every live `FF9CustomMap*` DictionaryPatch when this was read (30801,
  30816 and 30820+ are registered). Re-read before deploying it.

---

## 4. The host

### 4.1 The decide path

`HostGuestMenuDrain` (NC:11725-11742) stays where it is: inside the host block after `HostIntentLifeStep` and before
`UpdateHostScene` and the publish (NC:4461-4464). That placement is THE ANSWER-ECHO LAW. The intake's hard-coded dispatch
`if (e.Kind != KindSaSet) res = SaOlder; ...` (GM:2940-2955) becomes per kind: 1 goes to the SA decide unchanged, 2 to
`HostEqDecide`, anything else answers OLDER. The kind check inside `HostSaDecideImpl` (GM:3033) moves to the dispatch.
`GmSaFacts` (GM:2283-2294, filled by `HostSaFactsNow`, NC:11746-11761) gains `uiShop`, `uiPartySetting`, `hostScene`
(`_hostScene.Active`) and `transition` (`_intentActive`). They are read on the host thread right beside the drain.

### 4.2 The gates, cheapest first, one verdict each

`HostEqGates(facts, PLAYER p, GmEqWorld w, EqSet e)`. The first refusal wins.

| # | Test | Refusal |
|---|---|---|
| 1 | caps on and applyMask **b1** set | LEVER |
| 2 | a live party and gMode 1 or 3 (shared with s179, GM:2322-2328) | BATTLE (gMode 2/4) / BUSY |
| 3 | the UI state: s179's rule (GM:2330-2336, :2432-2436), **plus** Shop, PartySetting, `hostScene`, `transition` | BATTLE / BUSY |
| 4 | exactly one `party.member` with `Index == C` (shared gate 5, GM:2341-2344, :2440-2453) | NOT_IN_PARTY |
| 5 | every id in before and after is 255 or a key of the host's `_FF9Item_Data` | UNKNOWN |
| 6 | the one-answer law: the intake, ahead of these gates, unchanged (S168 decision 26 gate 7) | (repeat) |
| 7 | CAS on the five slots, full width: the host's `RegularItem p.equip[s]` against `(RegularItem)wire[s]` (never a `(UInt16)` cast of the host value, section 3.1). current == after gives ALREADY (tested first, D-10); current != before gives STALE | ALREADY / STALE |
| 8 | the weapon rule: `before[0] != 255 && after[0] == 255` | NOT_ALLOWED |
| 9 | each changed slot s with `after[s] != 255`: the static CanEquip twin for slot s on the host's pre-change PLAYER (decision 5). A throw in `use_condition` answers ENGINE | NOT_EQUIPPABLE |
| 10 | the dry run (decision 7): net < 0 for any id | GONE |
| 11 | the dry run: net > 99 for any id, or any bag row already above 99 | BAG_FULL |

The bag is never part of the CAS: availability is checked live, which is the owner's rule "the host rechecks; stale
gets a buzz and a line" (GUEST-MENU.md §15, decision 2). The CAS covers C's five slots only.

**Levers:** `guestmenu check off owned|wearable|weapon|room|conserve` (section 8). `owned` skips gate 10, `wearable`
gate 9, `weapon` gate 8, `room` gate 11, and `conserve` turns off the conservation tripwire (bench only).

### 4.3 The apply

`HostApplyEq(PLAYER p, GmEqWorld w, EqSet e, IEqSideFx fx, out Byte result)`. It runs inside its own try, takes
the target PLAYER and the world seam (`w.Bag`, `w.Roster`, the global scalars; decision 8) as arguments, and never
reads `FF9StateSystem.Common.FF9` for any of them (decision 16). The gates take the same `w`.

1. **The snapshot** (section 4.4).
2. **The ordered moves** (decision 7). For each changed slot, record (old, new) with `old = p.equip[s]` (the host's
   full-width value, never `before[s]`) and `new = after[s]`. Then for each touched id, in the order the rule picks:
   - an Off of a Moonstone first calls `fx.MoonDecrease()` (stock `DecreaseMoonStoneCount`, ITEM:408-411), and then the
     add twin must return 1;
   - the remove twin for a piece being put on must return 1;
   - the slot writes `p.equip[s] = after[s]` happen after their id's moves.
   Any short return aborts to the rollback with ENGINE. The dry run makes this a bug signal, never a routine path.
3. **ONE `FF9FEqp_UpdateSA` + `FF9Play_Update`**, then the serial-number twin. This is `FF9FEqp_UpdatePlayer`
   (FEQP:19-24) with its third step swapped for the twin. In production the twin gives the same value as stock.
4. **The tripwires** (section 4.5).
5. **The bookkeeping:** on success, `HostEqGen++`, the host line, and the redraw hooks (section 4.7). The answer is
   APPLIED.

The helper never calls `Change`, `PLAYER_EQUIP`, `EquipStrongest`, `EquipForAbilityLearning`, `FF9Play_Build`,
`ValidateSupportAbility` or `ValidateBasisStatus`. It never touches `ImpactfulActionCount`, gil, the party order or any
other member.

**Achievements.** `ff9item.FF9Item_Achievement` is `private static` (ITEM:349), so GM cannot call it as it stands
(review code-truth-2). W1c therefore adds a tagged public wrapper in `ff9item.2.cs`,
`internal static void CoopItemAchievement(RegularItem id, Int32 count) => FF9Item_Achievement(id, count);`
(`[ff9mapkit netsync s180]`, one line, the stock method untouched). The production `fx.Add` calls it exactly where stock's
Add does (ITEM:255, :263, :267), with the same arguments. For a
Moonstone, `IncreaseMoonStoneCount` runs as an argument, even when the add clamps (ITEM:389-390, :403-406). So every
Moonstone Off nets the counter to 0, exactly as stock. On the host, Off of a piece such as Excalibur or Genji reports
its achievement as stock does in solo play (ITEM:349-401). A rollback cannot un-report it. That is minor and listed
under Known limits.

### 4.4 The snapshot

`GmEqSnap` = s179's `GmSaSnap` (GM:2715-2759) plus four things:

- **From s179:** `saExtended`, `saForced`, `saBanish`, `saHidden`, `sa[0..1]`; cur hp/mp/capa; max hp/mp/capa;
  `category`; `elem` dex/str/mgc/wpr; the four `defence` values; `mpCostFactor` and the four limits; `status` and
  `permanent_status`. Equipment can move any of these: the NCalc player context exposes `WeaponId`...`AccessoryId`
  (`NCalc/NCalcUtility.cs:411-416`), so SA feature conditions read equipment, and `TriggerOnEnable` writes these fields
  (`Memoria/Data/Characters/CharacterAbilityGems.cs:237-280`).
- **Added:** `equip[0..4]`.
- **Added:** `info.serial_no` (written by the serial update, PLAY:144-148).
- **Added:** the bag: its length, and for each index the `FF9ITEM` reference, its id and its count.
- **Added:** the Moonstone counter `FF9StateSystem.Achievement.EvtReservedArray[0]` (ITEM:403-411; saved with the game,
  `Global/JsonParser.cs:1653`), through `fx`.

Not needed: `basis.*`, `pa[]`, level, exp, bonus, trance, `wep_bone`, row. None of the steps writes them.

### 4.5 The tripwires, after the apply

- **TWE1, conservation** (decision 8): M before == M after for every id, summed over `w.Bag` and `w.Roster` only.
- **TWE2:** `p.equip[0..4] == after` exactly.
- **TWE3, the one-character write.** These are unchanged, read through `w` only: every other PLAYER in `w.Roster`
  (its `equip`, `saExtended`, cur/max hp/mp and capa); `w.Gil`; `w`'s `rare_item_obtained` and `rare_item_used`; the
  `w.PartyMember` references and rows.
- **TWE4, the bag shape, over LIVE rows** (review save-safety-3): every count is in [0, 99]. Every row that was live
  before (count > 0) and whose id the batch does not touch keeps its reference, id and count. A row that was count 0
  before may change only by hole reuse: it then carries a released id that had no live row before, and each such
  released id takes at most one such row (`FF9Item_Add`'s first-`count <= 0` policy, ITEM:258-264, rewrites `.id` of a
  hole whose old id the batch never touched; that is routine, since every used-up consumable leaves a hole). The list
  grew by at most the number of released ids that had no live row and found no hole. No id has a second live row.
- **TWE5:** the Moonstone counter is unchanged.
- **TWE6, SA legality.**
  - Under lock 0/2: no non-forced SA is on now that was off before (an equip never adds a non-forced SA). Every
    non-forced SA still on is learned (`pa >= Ap`, or the preset has no AP) or taught by the new gear.
  - Under lock 1/3: the non-forced, non-banished passives on the preset are exactly the set the new gear teaches.
- **TWE7, the load-wipe equation** (`PLAYER.ValidateSupportAbility`, `Global/PLAYER.cs:48-59`; `SaLoadWipeHolds`,
  GM:2569-2572): under lock 0/2, if it held before, it holds after.

TWE6 under lock 1/3 and TWE7 are the parts least proven against real saves. K2 (section 10.4) reads a real lock-1 save
before they are adopted. If K2 shows stock itself breaks them, TWE6's lock-1/3 half is dropped (not loosened) and
noted here.

### 4.6 The rollback

The order keeps s179's SAVE-2 and SAVE-3 lessons (`SaRollBack`, GM:2646-2711):

1. Put the bag back **in place**: reset id and count on the existing `FF9ITEM` objects. For an appended row, set its
   count to 0 and then remove it. The host's open EquipUI holds these references (EQ:815-830), so swapping objects
   would strand them.
2. Restore the Moonstone counter and `equip[0..4]`.
3. Restore the forced, banished and hidden sets, `category`, the SA set and `sa[]`.
4. Run ONE `FF9Play_Update`.
5. **Put back every snapshotted derived field unconditionally**, as `SaSnapPut` does (GM:2762-2788): cur/max capa,
   max hp/mp, `elem`, the four `defence` values, `mpCostFactor` and the four limits (review save-safety-2).
   `FF9Play_Update` rewrites `cur.capa = basis.capa` (PLAY:357), and under lock 1/3 `CalculateGemsPlayer` returns at
   once (`Memoria/Data/ff9abil.cs:261`), so a pre-state with a non-derived value (decision 9: a loaded save whose
   stone count is not the derived one) would otherwise come back changed. This departs from s179's order, where the
   unconditional put happens only on a failed check: s180 drops s179's load-wipe pre-check (decision 9), so it cannot
   rely on the pre-state being derived.
6. Restore `serial_no` directly.
7. Restore cur hp and mp (clamped to the restored max), `status` and `permanent_status`.
8. **Verify every snapshotted field:** conservation equals the snapshot's M, the bag rows equal the snapshot (reference,
   id, count), and every field of section 4.4 equals the snapshot. On a mismatch, log `ROLLBACK FAILED` and put every
   field back directly again.

The answer is ENGINE. The error is logged once per process.

### 4.7 The ledger, the line and the redraws

- **The ledger** (`HostLedger`, GM:2826-2855) is shared by both kinds: epoch, `through`, the last 8 answers, the gap skip
  (G-35) and fresh adoption (G-36) all stay as they are for kind 1. The counters gain additive per-kind fields
  (`EqApplied`, `EqRefused`, `EqApplyCount`, `LastKind`). The existing totals still count both kinds.
- **Exactly-once across a host transport start** (review save-safety-5a). Within one host transport, the ledger answers
  a repeated seq from its book without deciding (GM:2917-2932), so kind 2 is exactly-once there. Across a host
  transport start it is not, on the CAS alone: `HostLedgerReset` (GM:3097-3110, called at NC:4416) empties the ledger,
  a guest redial keeps its epoch and its ring (GM:3346-3350), and the fresh ledger adopts the ring from its oldest entry
  and decides those entries again (GM:2898-2903). If C's vector is back at `before` (an ABA: the host undid the change
  on its own Equip screen, or loaded a save, inside the 3 s hold), the entry would apply a second time over the host's
  deliberate undo. **Rule for kind 2:** a fresh ledger (after `Reset`) answers every kind-2 entry of the ring it
  adopts as STALE without deciding, and records them as answered; only kind-2 entries with a seq after the adopted
  ring's newest are decided. Such an entry was enqueued after the new transport was already reading the ring, so the
  old transport never saw it. Kind 1 keeps s179's adoption byte for byte. The cost is one "try again" for a change in
  flight across a host restart; the guest's own host-epoch void (GM:4063-4096) already snaps it back.
- **The host line** goes on overlay 30, armed by `ArmHostMenuLine` (NC:1781-1793) through a per-kind `HostLineRule`
  (GM:4833-4859). The words are in section 7.
- **The log line:** `[NetSync] guest menu: applied equipment for <name> (slot <s>: <old> -> <new>, ...) seq N`. A refusal
  logs `... equipment for <name> refused (<code>) seq N`.
- **The redraws on the host:** `EquipUI.CoopRedrawEquip(C, bagChanged: true)` (decision 14), plus
  `AbilityUI.CoopRedrawEquipTaught(C)` (decision 21), never s179's `CoopRedrawSupport` alone, which gives up off the
  support list and while Loading (`Global/AbilityUI.cs:1639-1645`). The Ability screen caches the equip-taught
  dictionary (`InitialData`), so it must redraw too, and its confirms carry the generation guard. ItemUI caches ids by value (`Global/ItemUI.cs:51`, :660-679), so it
  can only show stale counts until its next Show. That is listed under Known limits.

### 4.8 The host's own open Equip screen and its stat preview

- **The preview** (`DisplayParameter`, EQ:558-635) writes the candidate into the live `player.equip[part]` and runs
  `FF9Play_Update` twice, but only when the candidate differs from the equipped piece (EQ:581). It runs synchronously in
  a UI callback on the main thread. The drain runs in the host's NetSync Update (NC:4461-4464), so the two can never
  interleave. **Law: the equip apply never runs inside a UI callback or coroutine.**
- **The preview's own stock side effect:** previewing a lower-max piece clamps `cur.hp`/`cur.mp` and never raises them
  back (PLAY:419-422, EQ:588-589). This is stock and not co-op specific. A guest apply's CAS reads only `equip`, so the
  preview cannot make it STALE.
- **The candidate list** is the real hazard. It is covered by decision 14's redraw hook and list-generation guard.
- **The redraw recipe after a guest change**, by group, when the screen is active and not Loading:
  - **SubMenu:** `DisplayPlayer(true)`, `DisplayParameter()`, `DisplayEquipment()`. This is the Optimize path's own
    trio (EQ:339-341).
  - **Equipment:** the same trio plus `DisplayEquiptmentInfo()`. In Off mode, also `ButtonGroupState.RefreshHelpDialog()`
    (EQ:268).
  - **Inventory:** rebuild with `DisplayInventory()`. Re-find the previously highlighted item id. If it is no longer
    listed, return to the Equipment group through the stock cancel path without its SFX (EQ:370-380). If it is listed
    at index k, **move the list cursor to k as well, then set `currentItemIndex = k`** (review code-truth-3):
    `DisplayInventory` always ends with `JumpToIndex(0, false)` (or `InitTableView(..., 0)` on its first build,
    EQ:855-865), which puts the list's active row on 0 and reassigns the pool items' `ItemDataIndex`
    (`Global/Recycle/RecycleListPopulator.cs:85-97`, :146-160, :252, :304, :319-326). The confirm reads the pressed row's
    `RecycleListItem.ItemDataIndex` (EQ:177), not `currentItemIndex`, and `OnItemSelect` resyncs only when they differ
    (EQ:405-410). So the recipe calls `equipSelectScrollList.JumpToIndex(k, true)` and sets
    `ButtonGroupState.ActiveButton` to the pool item whose `ItemDataIndex == k`; setting the index alone would preview
    one item while the next Confirm equips row 0. Then `DisplayParameter()` and `DisplayEquiptmentInfo()`. Bench check
    (GM2-REDRAW-HOST): after the redraw the active row's `ItemDataIndex` equals `currentItemIndex`. The index must be clamped
    before any reader runs: `Update` reads `itemIdList[part][currentItemIndex]` on the ability-page timer while
    `currentAbilityPage >= 0` (EQ:25-35), and `DisplayParameter` reads it too (EQ:561, :578). `DisplayInventory` itself
    never resets the index; only the TweenIn callback does (EQ:305).
  - Owner question 2 asks whether this refresh under the host's cursor is acceptable, or whether the host's inventory
    pick should answer BUSY instead.

### 4.9 Story scripts, the battle cut and a field change

- **Story scripts** run on the main thread, as the drain does. The CAS on all five slots, plus the live dry run at drain
  time, is enough for correctness against PLAYER_EQUIP, ITEMADD/ITEMDELETE and the party-change opcode
  (`Global/Event/Engine/EventEngine.DoEventCode.cs:1482-1505`, :2775-2791, :3204-3216; `FF9Play_SetDefEquips`,
  PLAY:498-525). Decision 11's scene BUSY covers the meaning **only for scenes with a line or a talk, from their second
  frame** (the `_hostScene` term lags one frame and rises only on a line with control off, NC:4461-4464, :12836-12838).
  A script that swaps gear before its first line, or with no line at all, is covered only by decision 11's no-control
  term, and only once K3 has calibrated it. Until then a guest change can land inside such a span; the CAS and the dry
  run keep the result conserving and legal, but the script may see the changed gear.
- **The battle cut:** the guest's menu closes at the cut (owner decision 4; s168's forced close). The close carries the
  queue (S168 decision 28): pending entries are still sent and answered, BATTLE once the host is in battle. The answer
  after a close is a line only.
- **The encounter swirl:** gMode is still 1 during the swirl, so gates 2-3 pass. `_hostScene` rises only with a line
  (NC:12838), so it does not cover the swirl. An apply there changes `serial_no` (the weapon-variant model the battle
  co-op guest model is seated from, ND:3209-3210) after the guest diorama's boot frame. **Proposed predicate:** BUSY when
  `!ee.GetUserControl()` while the UI state is FieldHUD or WorldHUD (the menu states are excluded, because the open
  menu itself removes control). It needs calibration probe K3 before it is trusted. Until K3 passes, the residual risk
  is listed under Known limits.
- **A field change:** `_intentActive` (decision 11) answers BUSY during the host's own announced transition. The
  guest's menu closes at once (owner decision 3).

---

## 5. The guest

### 5.1 The catch sites: HEAD and TAIL

The census hooks E1/E2/E3 (EQ:183, :232, :329) become HEADs:
`if (Seated && EqPressHead(site, player, State)) { 102 ...; return/break; }`. Each keeps its own stock refusal shape:
E1 returns, E2 redraws and returns (EQ:233-239), E3 breaks. `CensusRule` (GM:6012-6023) returns CvForward for E1-E3
only through the HEAD; the fail-closed conversion `CensusRefuses` (GM:6050-6060) stays for anything else.

**The HEAD's local refusals, in order** (`EqHeadRule`, modelled on `SaHeadRule`, GM:3684-3697):

1. link down (code 32);
2. pair off, or **policy b2 clear**: OLDER;
3. applyMask b1 clear: LEVER;
4. C's equip lane view-only (section 6.1): 34;
5. the one-at-a-time rule (decision 12): `EqLocalWait` 36;
6. the ring is full (`RingCap` 4) or over the byte cap: 33;
7. **E1 only:** the guest's list-generation check (review code-truth-10). A guest-side counter `GuestEqGen` is bumped
   on every bag reconcile (decision 13); `DisplayInventory` stamps the list with it (the same `_coopListGen` stamp as
   the host's, decision 14, reading the guest counter while seated). If the stamp differs, answer `EqLocalStaleRow` 37
   and redraw the list. Checking `.count > 0` and CanEquip alone is not enough: the reconcile reuses the first count-0
   row for a host id the list lacks (ITEM:258-264's policy), so a row the guest drove to 0 can come back with a
   different, equally wearable id, and the stock E1 (EQ:193) would equip an item other than the one drawn. This is
   the guest's twin of the host guard: it also stops the stock duplication on the copy (EQ:194-205).

If none refuses, the HEAD arms: it snapshots `before` (section 1 as received, or the chain head, as rung 1 does), C's
seated `equip[0..4]`, and an order-free word of the seated bag. Then it counts CvForward.

**The TAILs** (one call per site, after the stock body's writes and before its redraw):

- E1: after the `if (FF9Item_Remove...)` block (after EQ:208, before :210), so that the failed-Remove path is covered.
- E2: after the `itemId != NoItem` if/else closes (after EQ:256), still inside the `currentEquipPart != 0` block that
  the HEAD arms (that block's `}` is EQ:257, its `else` EQ:258). Not after :257, which would split the if/else and not
  compile (review code-truth-12).
- E3: after the optimizer call (after EQ:338), before `DisplayPlayer` at :339. The TAIL reads `_equipForAbilityLearning`
  for the flags byte.

**The TAIL's verdict:**

| Slots | Bag | Verdict |
|---|---|---|
| equal | equal | send nothing (the stock buzz paths, an Off on an empty slot, an Optimize with nothing better) |
| equal | changed | send nothing, and **snap back C plus the bag**. This catches the stale-row duplication (EQ:194-205) and the equip-over-same at 99 (gap G1: Add clamps to 0, Remove succeeds, EQ:194-203) |
| changed | (any) | enqueue one EQ_SET entry `{C, flags, before, after = C.equip[0..4]}` and start the hold |

E2's hook sits above the empty-slot check (EQ:243), so the HEAD arms on an empty slot. The TAIL's equal rule absorbs it.
The guest's `ImpactfulActionCount` is still bumped (EQ:240). That is harmless.

### 5.2 The send

`GmSaRing` (GM:3182-3219) generalises its enqueue by kind. `SaRingEnqueueImpl` hard-codes kind 1 (GM:3281-3292); it gains
a kind-2 sibling that writes the 22-byte body. The epoch, seq, `SentTick`, Republish and transport-start void
(GM:3317-3383) are shared. `SaRingPublishLive` (GM:3395-3400) is unchanged.

### 5.3 The hold

This is rung 1's hold, per member (S168 decision 25; GM:4119-4152). While C has an unanswered entry, C keeps the
guest's changed view, **and so does the seated bag**. `HoldMs` 3000, the late window (`AnsLiveMs`, G-37), the deferred
re-seat (G-38) and the host-epoch void (GM:4063-4096) all apply unchanged. A refusal drops C's later entries
(`SaDropMember` drops every kind, GM:4017-4030).

### 5.4 The re-seat

`ReseatMemberImpl` (GM:4438-4521) becomes `ReseatEqImpl(C, frame)`. From one frame:

1. Witness C (by CharacterId) and the section-3 bag rows.
2. Take a rollback snapshot: C's scratch reference and slot (as s179), plus every seated bag row's (reference, id,
   count) and the list length.
3. Build C through `GuestMenuBuildMember` (NC:2245-2264).
4. Reconcile the bag in place (decision 13), guarded by `!ReferenceEquals(ff9.item, rec.Item)` and `rec.Held`.
5. Re-seat the coherent non-pending members (decision 13).
6. Re-run the member data checks: SA (s179) and equipment (section 6.1).
7. Stamp `seat_fp`, then redraw.

On a witness or build failure, the rollback snapshot goes back, and C and the bag keep their current copy. The equip
lane then turns view-only, with its line.

The re-seat never writes the open's restore record (first write wins, `RememberOriginalPlayer`,
`NetSyncSeatBracket.cs:57`, :126). So the close still restores the guest's own objects by reference (GM:1202-1250).

It runs on: the answer (from the answering frame; deferred until a frame carries section 12, G-38), the hold's expiry,
the session's end, a host epoch change, and the TAIL's snap-back.

### 5.5 The EquipUI redraw on the guest

The guest uses the same `CoopRedrawEquip(C, bagChanged)` and the same recipe (section 4.8). A bag change redraws the
candidate list even when the member on screen is not C, because the bag is shared. `AbilityUI.CoopRedrawEquipTaught`
(decision 21) is called too, since an equip answer can change C's SA set and the equip-taught cache. ItemUI and StatusUI rebuild at their Show.

The redraw-hook comment that says "Equip and Status refresh at their next draw" (GM:4865) is wrong for EquipUI: it
redraws only on navigation, a character switch or a confirm. s180 corrects the comment along with the hook.

### 5.6 The snap-back

Every snap-back is "C plus the bag, plus the coherent members". It happens on a refusal answer, the hold's expiry, a
TAIL local refusal (ring full, link down) and a TAIL fault (GM:3896-3920). It plays 102 (only while seated, G-40) and
arms the line (section 7). After a forced close an answer is a line only: the bag was already restored by reference
at the close.

### 5.7 Local safety of the preview and the stock body

- Every write of stock Equip on the guest lands on the seated scratch PLAYERs and the seated bag list (GM:1083-1100),
  never on the guest's own objects, with one exception below.
- **The Moonstone counter is real guest state.** A Moonstone Off on the guest calls `DecreaseMoonStoneCount` on the
  guest's real `EvtReservedArray[0]` (ITEM:408-411; EQ:196-197, :246-247, :1264-1265; CE:111-112). The `FF9Item_Add`
  that follows increments it again (ITEM:389-390, :403-406), even at the 99 cap. Every path nets to 0. GM0-OUTSIDE's
  achievement component proves it on bench row GM2-MOON.
- Platform achievement reports are held while seated (`Assets/SiliconSocial/AchievementManager.cs:80-82`, :120-121).
- The preview's cur-hp clamp (PLAY:419-422) lands on the scratch, and the re-seat replaces it. The CAS never reads it
  (decision 3).
- **A stock bug the guest can now reach:** `EquipForAbilityLearning` narrows ability ids to Byte (EQ:1175), so on a
  modded kit with an ability id above 255 the lookup at EQ:1177 throws inside the guest's local stock body. The TAIL
  never runs, so nothing is sent. The guest's seated copy may be half-written, so the HEAD's arm installs a
  `finally`-style fault catch: if the TAIL did not run by the next frame, C and the bag snap back. Bench row: offline
  only (mutant `ability_opt_throw`).

### 5.8 The close-time fingerprint

The fingerprints are unchanged in shape (GM:6324-6347, :6662-6716). `fp_before == fp_after` at close stays THE guest
safety judge for every rung-2 row. An order-free bag word is added for the `seat_fp` / `host_fp` comparisons after a
rung-2 re-seat (decision 13).

---

## 6. Views and the interplay with rung 1

### 6.1 The equipment data check (the rung-2 member check)

A member's equip lane is editable only if both hold:

- every id in its section-1 equipment is known to this install (the seat already refuses an unknown one, GM:1639,
  :1709-1717). The guest cannot test "fits u16": the host truncates before the wire (NP:139), so a host id above 65535
  arrives aliased. That case is the host's: gate 7's full-width CAS answers it STALE (section 3.1);
- the seated copy's `equip[0..4]` equals section 1 exactly after the seat. The diorama builder maps an unknown id to
  NoItem silently (ND:3216-3220), so equality catches that.

Otherwise that member's equip lane is view-only, with one line naming them. The SA lane is judged separately (s179's
member data check, GM:3434-3564).

### 6.2 Equip-taught SAs

- **On the host:** an applied Off can remove the item that taught an enabled, unmastered SA. `FF9FEqp_UpdateSA` then
  turns it off and refunds its stones (FEQP:45-61). This is the stock result and is exactly what TWE6 allows. Rung 1's
  gate 11 reads `p.equip` live (`TaughtByEquipOf`, GM:2498-2520), so a later SA_SET adding that SA answers NOT_LEARNED.
  That is correct.
- **On the guest:** the local stock body predicts the sweep under the guest's own lock value. The answer's re-seat
  replaces it with the host's real result (section 1 carries the SA set, NP:147-161).
- **CR-2:** rung 1's known limit that pa is 0 on a New-Game bench, so every reachable SA is equipment-taught
  (BENCH.md "Not reachable"). It now becomes a reachable cascade: enable Flee-Gil, taught by Zidane's Wrist
  (`COOP_SA_H_ADD=+46`), then take off the Wrist. That is bench row GM2-CASCADE.
- **Cross-kind presses** are refused locally (decision 12). This avoids a guaranteed STALE: an SA_SET whose `before` was
  taken before the equip apply always mismatches after the sweep (gate 8's CAS, GM:2353-2359).

### 6.3 `LockEquippedAbilities`

- Host lock 0/2: the sweep removes untaught, unmastered SAs, and TWE7 is kept.
- Host lock 1/3: the whole passive set is rewritten to "taught by the gear" (FEQP:39-44). Equip is allowed (decision 9).
  Rung 1's SA presses stay LOCKED there, which is unchanged.
- Mixed values between the two machines: the guest's predicted SA set can differ. The re-seat corrects it. The guest
  never sends a predicted SA set: the EQ_SET body carries no SA data.

---

## 7. Owner-visible words (proposed seeds; the owner tunes them)

Every line is prefixed "FF9 co-op: ". `<name>` is the character's name; `<item>` is `FF9TextTool.ItemName`.

**Guest, refused by the host (overlay 29, 4 s, parked under the close line as s179 does):**

| Code | Words |
|---|---|
| stale | "Your partner changed <name>'s equipment first. Try again." |
| gone | "Your partner's game no longer has that item." |
| bag_full | "Your partner already carries 99 of those." |
| not_equippable | "<name> can't equip that in your partner's game." |
| not_allowed | "<name> must keep a weapon." |
| not_in_party | "<name> isn't in your partner's party now." (s179's words) |
| battle | "Your partner is in a battle." (s179) |
| busy | "Your partner's game is busy. Try again in a moment." (s179) |
| unknown | "Your partner's game doesn't have that item." |
| older | "Your partner's co-op build can't change equipment yet." |
| engine, malformed, lever, any unnamed code | "Your partner's game refused that change." (s179's generic words) |
| the hold's cap | "Your change didn't reach your partner's game." (s179) |

APPLIED and ALREADY are silent.

**Guest, local refusals:**

| Code | Words |
|---|---|
| 36 `EqLocalWait` | "Your change to <name> is still on its way. Try again in a moment." |
| 37 `EqLocalStaleRow` | "That item is gone. The list has been refreshed." |
| 33 full ring | s179's "Your earlier change is still on its way. Try again in a moment." |
| a view-only equip lane | "<name>'s equipment differs from your partner's: view only." |
| link down | the s168 `link` line |

**Host (overlay 30, 4 s):**

| Change | Words |
|---|---|
| Equip | "FF9 co-op: Your partner put <item> on <name>." |
| Off | "FF9 co-op: Your partner took <item> off <name>." |
| Optimize | "FF9 co-op: Your partner optimized <name>'s equipment." |
| the Ability optimize | "FF9 co-op: Your partner set <name>'s equipment for learning abilities." |
| anything else, such as a swap with an Off in a crafted batch | "FF9 co-op: Your partner changed <name>'s equipment." |

The SA lines already use "equipped" for support abilities ("Your partner equipped Bird Killer on Steiner", BENCH.md),
so the item lines say "put on" and "took off". `GmSaAct` (GM:3946-3955) gains `Kind`, so the reader picks per-kind
words.

---

## 8. Harness switches and selftest verbs

All are additive. The harness protocol is not bumped (the memory rule). Everything is released with the harness through
`ResetGuestMenuLevers` (GM:5734-5833).

**Levers (`netsync guestmenu ...`):**

- `apply off [sa|eq|all]` / `apply on [sa|eq|all]`. A bare `apply off` clears every bit, which keeps the s179 meaning
  ("refuse everything").
- `check off owned|wearable|weapon|room|conserve` / `check on`. These are new words, codes 7-11 after s179's 1-6
  (GM:2248-2280). `CheckSkipsRule` maps each word to its gate.
- `shift on|off`: the Ability-optimize lever. It ORs into `IsShiftKeyPressed = ShiftKey` at
  `Global/UI/UIKey/UIKeyTrigger.cs:651`. A flag set on EquipUI itself would be overwritten, because `Update` re-latches
  from `IsShiftKeyPressed` every frame (EQ:23-24). The harness `press`/`hold` only know the `Control` enum (HA:1213-1231,
  :3291-3304), so the raw Shift key is otherwise unreachable. While the lever is on, every screen that reads
  `IsShiftKeyPressed` sees Shift. It is harness-only and released with the harness.
- `frame policy <hex>` (bench host only, additive): the bench host's section 12 stamps this policy byte (and, with it,
  the applyMask an s179 host would stamp for that policy) instead of its own. `guestmenu frame` today takes only a
  marker, `witness` or `intent` (GM:5468-5492), so without this word GM2-HEAD-OLDER is unreachable in game. Gated by
  `BenchLeverGate` as the other frame words, released by `ResetGuestMenuLevers` (review code-truth-8).
- `intent <hex>|duplicate|drop` (GM:5683-5701) is unchanged. It already accepts kind-2 bytes. The bench host's decide
  routes kind 2 once W1b lands.

**Keys (HA, beside `guestmenu.lever.*` at HA:6078-6079 and the `host{}` / `sa{}` blocks at HA:6238-6263):**

- `guestmenu.lever.apply` keeps its s179 strings `on|off` (HA:6078): `off` when any bit is cleared, `on` otherwise,
  so the s179 judges that read it by stage (`coop_guest_menu.py:581-586`, :1075, :2681) stay valid under GM2-REGRESS
  (review code-truth-9). A new key `guestmenu.lever.apply_mask` carries the mask (0-3). `.check` gains the new words;
  `.shift`; `.frame_policy` (the bench policy override below, `-` when unset).
- `host.last_kind`; `host.eq{intents_rx, applied, refused, last_why, last_char, apply_count, gen}`.
- `host.conserve{id: [bag_before, worn_before, bag_after, worn_after], ...}` for the ids the last apply touched, plus
  `ok`. Without it, conservation could only be judged in game through an autosave decode.
- `eq{pending, sent, last_answer{seq, kind, result}, reseats, bag_reseats, snapbacks, local_refusals, view_only}` on the
  guest.
- `fp.bag_unordered` beside the in-order bag word.

**Selftest (proof) verbs:** `proof.exe gm2` runs the host-half bench on PLAYERs built from the live tables: apply +E1,
swap, Off, a multi-slot batch, BAG_FULL, GONE, the mint mutant tripping TWE1, the rollback in place, and the
bag-twin-matches-stock row.

---

## 9. The engine pieces and the build order

Every hunk is tagged `[ff9mapkit netsync s180]`. Every file keeps its BOM and line endings (CRLF throughout, G-14). New
`.cs` files go in the csproj. Builds go only through `py tools/build_memoria.py --no-deploy` until the owner's look. Each
step compiles and runs its proof rows on its own.

- **W1a, the registry and the codec (inert).** Files: `memoria-patches/README.md` (kind 2 EQ_SET, applyMask b1, policy
  b2, results 16-18, guest-local codes 36-37); GM (constants `KindEqSet = 2`, `ApplyMaskEqSet = 0x02`,
  `PolicyRung2 = 0x04`, the result codes; `WriteEqSet`/`TryReadEqSet` beside GM:2034-2049; `Body[0]` = charId for every
  kind in the lenient walk, GM:2010-2013).
  - Rows: `codec.eq_roundtrip`, `codec.eq_refusals` (len, flags, b1 without b0), `codec.eq_ring_cap` (4 x 27),
    `codec.s179_reader_keeps_kind2_raw`, `codec.result_16_18_s179_reader`.
  - Mutants: no flags check; u8 slots.
- **W1b, the intake dispatch (kind 1 byte for byte).** GM:2940-2955 and :3033, the `HostDrainRing` lambda
  (GM:3117-3121), and per-kind ledger counters.
  - Rows: the s179 kind-1 ledger transcripts unchanged; kind 3 answers OLDER; kind 2 is routed.
  - Mutant: kind 2 falls through to the SA decide.
- **W1c, the bag and serial seam (pure).** GM: `EqBagOps` (`GetPtr`/`Add`/`Remove` over a given list), `GmEqWorld`
  (decision 8), `IEqSideFx` (production: the Moonstone counter and the achievement wrapper; bench: counters), and the
  serial twin. ITEM (`Memoria/Data/ff9item.2.cs`): the one-line tagged `CoopItemAchievement` wrapper beside the private
  `FF9Item_Achievement` (ITEM:349), section 4.3.
  - Rows: `eq.bag_twin_matches_stock` (both run on scratch lists, including hole reuse and the 99 clamp),
    `eq.serial_twin_matches_stock`.
  - Mutant: a twin that skips hole reuse.
- **W1d, the host gates (pure).** GM: `HostEqGates`, the static `EqCanEquip` twin (EQ:868-885 with `partMask`,
  EQ:1396), and the dry run.
  - Rows: one per gate, including the weapon rule, NoItem to NoItem, the order rule's two counterexamples, and BAG_FULL
    at 99.
  - Mutants: each gate deleted; a party-only equip count.
- **W1e, the apply, tripwires and rollback.** GM: `HostApplyEq`, `GmEqSnap`, TWE1-TWE7, `EqRollBack`.
  - Rows (`proof.exe gm2`, the GM2-LOOP host half, GM2-TRIP, GM2-ROLLBACK-BAG, GM2-ROLLBACK-CAPA, GM2-HOLE,
    GM2-WIDE): listed in sections 8 and 10.2. Every bench row passes its own `GmEqWorld` whose roster holds the bench
    PLAYER.
  - Mutants: tripwire off; bare `Change`; object-swap rollback; Moonstone counter not restored; a helper that reads
    `FF9StateSystem`; `ImpactfulActionCount` touched.
- **W1f, the host's live wiring.** NC: `HostSaFactsNow` gains decision 11's facts (NC:11746-11761);
  `HostMenuBlockNow`/`HostApplyMaskRule` become per kind (GM:2223-2236); `HostEqGen`; the host line through a per-kind
  `HostLineRule` (GM:4833-4859) and `ArmHostMenuLine` (NC:1781-1793).
  - Rows: `block.apply_mask_live` re-keyed (0x03 / 0x06); the BUSY rows.
  - Mutant: Shop not BUSY.
- **W1g, the host's EquipUI guards.** EQ: `CoopRedrawEquip` and its dirty flag consumed in `Update` (EQ:21); the
  `_coopListGen` stamp in `DisplayInventory` (EQ:788-866); the E1 guard before EQ:189. GM:4865's comment is corrected.
  - Rows: the vanilla row (no co-op: `HostEqGen` 0, so the E1 body runs byte for byte); GM2-HOSTLIST offline.
  - Mutants: guard off; redraw that returns while Loading.
  - **AbilityUI** (`Global/AbilityUI.cs`, decision 21): `CoopRedrawEquipTaught` and its dirty flag consumed in
    `Update`; the `HostEqGen` stamp in `InitialData` (:1440); the guard at the SA confirm (beside :419) and the AA
    confirm. Rows: the vanilla Ability row (stamp 0 = 0); GM2-ABIL-STALE. Mutants: the stamp check removed; the dirty
    flag dropped off the support list.
  - **The Inventory cursor** (section 4.8): the redraw recipe's `JumpToIndex(k)` + active-button move. Mutant: the
    index set without moving the cursor.
- **W1h, the guest ring and the hold.** GM: the kind-2 enqueue, `EqLocalWait`, and the cross-kind refusals (decision
  12).
  - Rows: the chain `before` on one member; a press on member D waits; SA-after-EQ waits; EQ-after-SA waits; D's SA
    answer arriving while C's EQ entry is pending leaves the seated bag as it was (decision 13's whole bag hold).
  - Mutants: a cross-kind chain allowed; an SA answer that reconciles the bag while an EQ entry is pending.
  - The host half of the kind-2 fresh-ledger rule (section 4.7): a ledger reset followed by a ring holding an
    already-applied kind-2 entry whose `before` matches again (ABA) answers STALE, write count +0; a later seq is
    decided. Mutant: `ledger_fresh_decides_kind2`.
- **W1i, the EquipUI press bracket.** EQ: E1/E2/E3 become `EqPressHead` calls, plus three `EqPressTail` calls (section
  5.1); `CensusRule` re-keyed.
  - Rows: census.e1/e2/e3 re-keyed; the seat-only vanilla row; GM2-PATHS; GM2-OFF-EMPTY; GM2-SAMEROW-99.
  - Mutants: `capture_one_optimizer`, `off_empty_forwards`, the TAIL placed before the failed-Remove path.
- **W1j, the re-seat with the bag.** GM: `ReseatEqImpl`, the bag reconcile with its witness and the `rec.Item` guard,
  the coherent members, the equipment data check, and `fp.bag_unordered`. NC: the redraws.
  - Rows: GM2-RESEAT-BAG; a reconcile that never touches `rec.Item`.
  - Mutants: replace the list; write `rec.Item`; no bag witness.
- **W1k, the words.** GM: `GmSaAct.Kind`, per-kind `SaLineRule`/`SaAnswerLineRule`; NC: the item names.
- **W1l, the harness.** GM and HA: the levers and keys in section 8 (`apply` keeps on|off, new `apply_mask`, `frame
  policy`); `UIKeyTrigger.cs:651` (`shift`).
- **W1m, the review and the gate check**, as s179's: every hunk tagged, no non-ASCII, BOM and line endings unchanged.

**Kit side** (the bench lane of the design round): the battlewire twins (the kind-2 codec, codes 16-18, `_S180` sentinels, the
conservation rule twin); the fakegame `guestmenu_eq` rung with one fault per mutant; `coop_peer serve-guest --intent-eq
C:flags:b0,b1,b2,b3,b4>a0,a1,a2,a3,a4` (before taken from section 1 when omitted); `cb.fingerprint` gains each player's
`equip` and `item_totals` (`_coop_battle.py:931-949`); the GMEQUIP seeder; the s180 runners.

---

## 10. The bench

**THE CAL RULE holds** (S168 "The bench"): every launch carries a CAL row with exactly the predicted reds, each one
measured. **OLD** is the live s179 engine (its sha16 is read at run time). **NEW** is s180. Legs: **S** = the one-PC
selftest role (a bench host copy, `guestmenu frame`), **H** = this machine as host with `coop_peer serve-guest`,
**D** = the duo (`harness/duo.py`). Each row also names its mutant: the fault, offline or engine, that must turn it red.

### 10.1 How the bench gets equipment into the bag

- **A New Game holds no spare equipment.** The bag (`InitialItems.csv`) is consumables only, and no harness verb gives
  items, equipment or AP (HA:1209-2653; `_coop_battle.py:52-56`). COOPPARTY (30604) dresses Zidane, Vivi, Garnet and
  Steiner in `DefaultEquipment.csv`. GMBAG (30816) adds Desert Boots x1 and Gysahl Greens x1.
- **What that already reaches:** Equip into an empty slot (the boots, the s168 E1 plan), Off of any worn non-weapon
  piece, and an Optimize that moves at most the boots.
- **A new seeder, GMEQUIP, id 30817** (re-read DictionaryPatch first; its first deploy needs a relaunch). It is **not**
  a GMBAG edit: s168's E1 plan relies on the boots being the only accessory candidate (`coop_guest_menu.py:1477-1479`).
  Route: newgame -> COOPPARTY -> GMBAG -> GMEQUIP -> the bench field. On D the host runs the same route in `host_setup`.
  Contents use the kit's `[[on_entry]] items` and `equip` (Memoria 0x112 = PLAYER_EQUIP;
  `ff9mapkit/ff9mapkit/content/onentry.py:73`, :98-102). PLAYER_EQUIP's `Change` gives the old piece back to the bag, so
  equipping a better piece is how the seeder makes swap stock. The exact ids and `eq_lv` values come from a triage
  read of this install's CSVs, the way s179's knobs were read; judges never hard-code them. It holds:
  - a spare piece for one member's head and wrist (swap stock);
  - a spare weapon for Steiner (Equip on slot 0; Off of slot 0 stays refused);
  - stronger pieces in at least two slots for one member (a real multi-slot Optimize);
  - one piece that teaches an SA the member has not learned (work for the Ability optimize);
  - **x99 of a piece someone wears** (e.g. Leather Shirt x99, worn by Zidane): the BAG_FULL row and G1;
  - **exactly one** piece two members can both wear (the stale-bag race);
  - one **Moonstone** (GM2-MOON);
  - optionally, SA-heavy gear on one member. That could make s179's GM1-INV-STONES and GM1-TRIP reachable for the
    first time. It is a hypothesis until the triage sums the gem costs.
  - **a `[[shop]]` NPC** (any stock shop list) for GM2-BUSY-SHOP (review code-truth-13). For that row the H-leg host is
    **parked** on GMEQUIP, not passed through: its route stops at GMEQUIP and the harness walks it to the shop NPC.
  It is once-gated by the kit's `[[on_entry]]` once flag, as GMBAG is. It has no Excalibur or Genji (no stray
  achievement reports).

### 10.2 Rows

| Id | Legs | What it proves | OLD (live s179) | Mutant that turns it red |
|---|---|---|---|---|
| GM2-PROOF | S | the s180 proof line; world walk 534/198 and seat bracket 19/7 unchanged; the guest-menu tally rises from 520/319 | 520/319 | an offline fail fault |
| GM2-CODEC | S | kind 2 round-trips; bad len, bad flags and truncation are refused; an s179 reader keeps the body raw | not reached | no flags check |
| GM2-OLDHOST | H | every crafted kind 2 against the live s179 host answers `older`, and the host fp is unchanged | older (OLD's own calibration) | dispatch falls through to the SA decide |
| GM2-HEAD-OLDER | S | an s180 guest under an s179-shaped section 12 (the bench host's `frame policy 02`, section 8) refuses locally as OLDER; sent +0. Also judged offline over `EqHeadRule` with `pp.F.Policy = 0x02`, as s179 did (GM:10576-10579) | E-site census refusal | HEAD tests applyMask only |
| GM2-LOOP-E1 | S, D | Desert Boots onto an empty accessory: one entry; bench host bag -1 boots; the member wears them; `host.conserve.ok`; the guest re-seats C plus the bag; host `impactful` +0; guest fp equal at close | census refused +1, sent +0 | `apply off eq` (LEVER) |
| GM2-LOOP-SWAP | S, D | a swap (GMEQUIP): old piece +1, new piece -1, totals equal | as above | the swap's slot write placed before its id's moves (old piece written over, never returned: totals -1) |
| GM2-LOOP-OFF | S, D | Zidane's hat Off: bag +1, slot NoItem | as above | Off writes the slot without adding the piece to the bag |
| GM2-OFF-EMPTY | S | Off on an empty slot: stock buzz, sent +0 | census refused +1 (buzz), sent +0: the s179 E2 census hook sits above the empty-slot check (EQ:232 vs :243) and `CensusChangesRule` is true for every non-A site (GM:6001-6006) | `off_empty_forwards` |
| GM2-OFF-WEAPON | S, H | slot 0 Off: stock buzz, sent +0; a crafted weapon Off answers `not_allowed` | buzz; crafted: older | `weapon` gate deleted |
| GM2-OPT | S, D | Optimize changing at least 2 slots: ONE entry; applied atomically; totals equal | census refused | `batch_partial` (per-slot entries) |
| GM2-OPT-NOOP | S | an Optimize that changes nothing: sent +0, no buzz beyond stock | census refused | an equal TAIL that still enqueues |
| GM2-OPT-ABILITY | S | the `shift on` lever: the Ability optimize sends one entry with flags 0x03; an emptied slot 1-4 is accepted | census refused | `capture_one_optimizer` |
| GM2-PATHS | S | each of E1, E2, E3-strongest and E3-ability forwards exactly one entry | census refused x4 | a TAIL missing on one site |
| GM2-SAMEROW-99 | S | equip the worn piece from its own x99 stack: slot equal, bag -1 on the copy; sent +0; C and the bag snap back | census refused | the TAIL ignores a bag-only change |
| GM2-STALEROW | S | the guest's E1 on a row its seated bag no longer holds (bag re-seated under an open list): `EqLocalStaleRow`, list redrawn, no duplicate on the copy | census refused | the HEAD's row check deleted |
| GM2-ONCE | S | a second `intent duplicate`: 0 extra write passes | not reached | `ledger_reevaluates_repeats` (as s179's GM1-ONCE, S168-DESIGN.md:1640); the CAS alone is not this row's falsifier, since the intake answers a repeated seq from the ledger without deciding (GM:2917-2932) |
| GM2-HOLD / GM2-LATE | S | the hold keeps the changed view and bag; the 3 s cap snaps back with the line; a late APPLIED re-seats | not reached | `nodrop` |
| GM2-LINKDOWN | S | `netsync stale 1`: refused locally, sent +0 | census refused | `nostale` |
| GM2-WAIT | S | an equip press on member D while C's entry is pending: `EqLocalWait`; SA-after-EQ and EQ-after-SA on C: the same | not reached | a cross-kind chain allowed |
| GM2-CASCADE | S, D | **Precondition, asserted first: no other piece Zidane wears teaches SA 46.** Desert Boots also teach SA:46 (Items.csv row 192, "SA:46, AA:12, AA:7"; Wrist is row 088, "SA:46"), and GM2-LOOP-E1 puts the boots on Zidane's accessory slot (`coop_guest_menu.py` SITE_PLANS E1). So this row runs **before** GM2-LOOP-E1, or after an Off of the boots (review code-truth-7). Then Flee-Gil on (s179), then Off of the Wrist: the host's set drops it and the stones refund; the guest's Equip and Ability screens both redraw consistently | SA half only | the Ability redraw not called after an equip |
| GM2-ABIL-STALE | D | under lock 0/2, the host sits on its Ability sub-menu (or the Use list) for Zidane with Flee-Gil enabled and unlearned; the guest takes off the Wrist; the host enters the support list: Flee-Gil does not read Enable, and a host confirm on it writes nothing (no stones paid); the host save holds no SA that is neither learned nor taught (decision 21) | n/a (no kind 2 on OLD) | the generation stamp check removed (with the dirty flag also dropped off the support list) |
| GM2-INV (11 cases) | H, S | one crafted case per frame, each answered by its own code, host fp unchanged: unknown id -> `unknown`; not in party -> `not_in_party`; bad flags -> `malformed`; wrong slot type, unwearable (Steiner + Mage Staff), and a Potion -> `not_equippable`; not owned -> `gone`; CAS mismatch -> `stale`; equip what is worn -> `already`; weapon Off -> `not_allowed`; Off onto x99 -> `bag_full` | `older` for all | the matching gate deleted, one per case |
| GM2-TRIP | S | `check off owned`, then a crafted not-owned equip: the remove twin returns 0 and aborts to ENGINE; the whole snapshot rolls back; a probe entry answers `already`. Falsifier: with `check off owned` + `check off conserve` + the bare-`Change` mutant, the mint lands and the item total is +1 | not reached | `short_return_ignored` + `tripwire off` together (the apply goes on past the remove twin's 0 and nothing catches the mint: the row reads applied, red). `short_return_ignored` alone must stay ENGINE through TWE1, which proves TWE1 on its own path. The bare `tripwire off` cannot turn this row red, since the abort precedes the tripwires |
| GM2-ROLLBACK-CAPA | S | the rollback restores non-derived fields: a bench PLAYER whose `cur.capa != basis.capa` (and a non-derived `max.capa`; under lock 1/3 a loaded save can hold this, decision 9), a crafted apply forced to ENGINE (`check off owned` + a not-owned piece); after the rollback every section-4.4 field equals the snapshot, `cur.capa` included (section 4.6 step 5) | not reached | step 5 removed (s179's verify-then-repair order, which passes on equip+SA set alone) |
| GM2-HOLE | S | an Off of a piece with no live row while an earlier count-0 hole of an untouched id exists: the hole is reused, the answer is `applied`, not `engine` (TWE4 over live rows, section 4.5) | not reached | TWE4 over every row (the literal old wording) |
| GM2-WIDE | S (offline) | a host PLAYER wearing `65536 + k` with a guest `before` of k answers `stale`; the bag is untouched (gate 7 full width, section 3.1) | not reached | a `(UInt16)` CAS |
| GM2-ROLLBACK-BAG | S | after GM2-TRIP the bench bag's row references are the same objects, with the same ids and counts | not reached | object-swap rollback |
| GM2-MOON | S | a Moonstone Off and re-equip on the guest: `fp.outside_equal`; the host's counter nets to 0 over the applied Off and re-equip. Second case, with a rollback in its path: a Moonstone Off onto a crafted x99 Moonstone stack with `check off room`, so the add twin returns 0 and the apply aborts to ENGINE after `fx.MoonDecrease()`: the host's counter equals its snapshot after the rollback | census refused | the Moonstone counter not restored on rollback (red on the second case) |
| GM2-RESEAT-BAG | S | after an APPLIED answer: the seated bag equals the host's bag order-free; EquipUI's cached rows are still in the list; a guest sort survives; `rec.Item` untouched (fp equal) | not reached | `replace_list` |
| GM2-BUSY-SHOP | H | the host stands in a shop (a GMEQUIP shop NPC): a crafted equip answers `busy`; after it closes, the same entry is `applied` | `older` | Shop not BUSY |
| GM2-BUSY-SCENE | H | the host in a talk scene: `busy` | `older` | the scene fact ignored |
| GM2-STALE-SLOT | D | the host changes C's slot first; the guest's confirm reads `stale` (buzz and line); the host's edit survives | census refused | the CAS deleted |
| GM2-STALE-BAG | D | the host equips the last copy on another member; the guest's equip of it reads `gone`; no duplicate on either save | census refused | `owned` gate deleted |
| GM2-SLOT | D | after a host party reorder, the entry lands on its CharacterId | census refused | a slot-index decoder |
| GM2-REDRAW-HOST | D | the host's own Equip screen on C redraws the equipment, the parameters and the inventory list (shots, READ); on the Inventory group the active row's `ItemDataIndex` equals `currentItemIndex` after the redraw, and both name the previously highlighted item (section 4.8) | n/a | `redraw_off_equip`; and the index set without moving the cursor |
| GM2-HOSTLIST | D | **run with `redraw_off_equip` on the host** (the redraw suppressed, so the stale list stays drawn and this row isolates the guard; the redraw is judged by GM2-REDRAW-HOST): the host sits on its Equip list showing the last copy while the guest's apply takes it; the host's confirm on that row buzzes and the list refreshes; `item_totals` unchanged. Without the lever the decision-14 redraw rebuilds the list in the apply's own frame (EQ:21-44), before any harness confirm can land (review code-truth-5) | n/a (red by design on OLD: no kind 2) | the list-generation guard off |
| GM2-CUT | D | the guest's menu closes at the host's battle cut; a pending entry is answered `battle`; a line only | s179's cut row | the close drops the queue |
| GM2-SAVE | D | after the legs, a host field re-entry autosave: the decoded equipment and `item_totals` match exactly the applied changes; nothing else moved | n/a | `helper_writes_global_bag` |
| GM2-LEVER | S, D | `apply off eq`: the guest refuses equip as LEVER locally while SA still applies; `apply off sa` the reverse; bare `apply off` refuses both | s179 `apply off` (SA only) | the per-kind mask ignored |
| GM2-VIEWONLY-EQ | S (offline) | a member whose section-1 equipment holds an id this install lacks (or whose seated copy differs from section 1) has a view-only equip lane, with its line. Ids above 65535 are GM2-WIDE's, on the host | not reached | no equipment data check |
| GM2-REGRESS | S, H, D | every s168 leg and every s179 GM1 leg re-run on s180. GM0-REFUSE-E1/E2/E3 are re-keyed by stage, as CR-1 did for A1/A2: they forward on s180 and keep the refusal shape on an `apply off eq` leg; they are never dropped | green | any |

**40 rows** (GM2-INV counts as one row with 11 cases; GM2-HOLD / GM2-LATE as one). The review added GM2-ABIL-STALE,
GM2-ROLLBACK-CAPA, GM2-HOLE and GM2-WIDE, and W1h's offline rows (the whole bag hold, the kind-2 fresh-ledger rule)
fold into GM2-WAIT and GM2-ONCE's offline halves.

**Not reachable on this bench, named now:**
- true version skew (an s179 guest against an s180 host) is proven on two PCs only, since the duo uses `caps off`;
- the PartySetting BUSY needs a field that opens that screen, so it is offline only;
- the encounter-swirl BUSY waits on K3;
- the mixed-lock cascade (host lock 1, guest lock 0) is an untested duo idea: a per-root ini.

### 10.3 Runner hygiene

- `round_sa_lib.sh:72` defaults `FF9_S179_CLONE` to the shared clone. Once the clone carries s180, every s179 judge
  would derive s180 tallies. The s180 runners never default `FF9_S179_CLONE` and refuse a source carrying the s180 tag,
  as s179 treated `FF9_S168_CLONE` (`round_sa_regress.sh:5-21`).
- OLD pins the live s179 sha16, read at run time.
- The H legs keep `--instance` and a bench port clear of 49201/49231/49257/49263.
- No bench while the owner plays, never under a running test suite, and the game is closed after the lab.

### 10.4 Reads before the build (K)

- **K1:** the triage read of this install's CSVs for GMEQUIP's ids, `eq_lv` values and gem costs.
- **K2:** a real save under lock 1. Does stock keep TWE6's lock-1/3 equality and its load-time state? Decide TWE6's
  lock-1/3 half from that.
- **K3:** the swirl predicate. A host field encounter with the harness sampling `GetUserControl`, the UI state and gMode
  each frame. Calibrate against a menu open, which must not read as a swirl.

---

## 11. Known limits

- **The 99 cap differs from stock** (decision 18; owner question 1). A guest cannot take a piece off onto a stack of 99,
  where a solo player would silently lose it.
- **Achievements are not revertible.** An applied Off of Excalibur, Genji and the like on the host reports as stock does
  (ITEM:349-401). A later rollback cannot un-report it. Stock does the same in solo play.
- **The host's other screens show stale numbers until their next draw.** An applied equip can lower max HP/MP and clamp
  current HP/MP (PLAY:415-422). The host's main-menu party panel and an open Status screen show the old values until
  redrawn. ItemUI shows stale counts until its next Show. The host line announces the change.
- **The host's Equip list can refresh under the host's cursor** (section 4.8; owner question 2).
- **One character at a time** for equipment changes in flight (decision 12; owner question 4).
- **The encounter swirl** passes gates 2-3 until K3's predicate lands. An apply in the swirl changes `serial_no` after
  the guest diorama's boot frame.
- **Modded item tables that differ between the two installs** make NOT_EQUIPPABLE answers routine, not exceptional
  (decision 5). A section-12 item-table digest, so a mismatched guest's equip lane turns view-only up front, is deferred.
- **Item ids above 65535** cannot be edited: the host answers any entry touching such a slot STALE through gate 7's
  full-width CAS (section 3.1). The guest cannot see them coming, since the wire is truncated on the host.
- **A change in flight across a host restart is refused**, not applied: a fresh host ledger answers the adopted ring's
  kind-2 entries STALE (section 4.7). The guest presses again.
- **Scripted gear changes without a text line** are only covered by the no-control BUSY once K3 calibrates it
  (decision 11, section 4.9). Until then the guarantee is "scenes with a line or a talk, from their second frame".
- **A stock bug** in the Ability optimize (the Byte narrowing at EQ:1175) throws on a modded kit with ability ids above
  255. The guest snaps back and sends nothing (section 5.7). The bug itself is not fixed.
- **The stock preview** permanently clamps cur HP/MP when it previews a lower-max piece (EQ:577-589, PLAY:419-422). That
  is stock and not co-op specific.
- **The old save format** writes only 256 bag entries (`Global/JsonParser.cs:960-987`). An Off that appends rather than
  reusing a hole could in theory push a live row past 256. This is very unlikely with hole reuse, and not proven.
- **The rung-0 and rung-1 limits carry over** (S168 "Known limits").

---

## 12. Owner questions (product calls only)

**Answered by the owner on 2026-12-19: all four recommendations taken.** Refuse onto a stack of 99; the host's
Equip list refreshes under the cursor; one host line per Optimize, with its own words for the Ability optimize; one
character at a time, with a "wait" line. The decisions and sections that cite these questions stand as written.

1. **A full stack of 99.** When your partner takes a piece off (or swaps it out) and you already carry 99 of that piece,
   the stock game silently destroys the extra copy. Should co-op **refuse the change** (a buzz and "Your partner already
   carries 99 of those"), or match stock and lose the piece?
   **Recommendation: refuse.** Your save is real, the case is rare, and a refusal costs your partner one press, while a
   silent loss can't be undone.

2. **Your own Equip list while your partner changes equipment.** If your partner's change takes an item out of the bag
   while you are picking from your own Equip list, may your list **refresh under your cursor** (the highlight and the
   preview stay on the same item when that item is still there, so Confirm equips what you see; otherwise it steps back
   to the slot list), or should your partner's change
   **wait** ("try again") until you leave that list?
   **Recommendation: refresh.** Waiting would block your partner for as long as you browse, and a guard stops any stale
   pick from duplicating an item either way.

3. **Your line for an Optimize.** One line per Optimize ("Your partner optimized Vivi's equipment"), or one line per
   changed slot? And should the Shift "Ability" optimize get its own words ("...set Vivi's equipment for learning
   abilities")?
   **Recommendation: one line per Optimize, with its own words for the Ability optimize.** Several lines in 4 s would
   overwrite each other, and the screen shows the details.

4. **One character at a time.** While one of your partner's equipment changes is on its way to your game (normally well
   under a second, at most 3 s), may their press on a different character, or an ability change on the same character,
   be refused with a "wait" line?
   **Recommendation: yes.** The wait is short and rare, and it keeps both games' item counts in step without a much more
   complex design.

---

## Review (design round)

The adversarial review's 20 findings, each checked against the clone and this spec. 20 fixed, 0 rejected.

- **save-safety-1** -- fixed: decision 21 gives AbilityUI a dirty flag consumed in Update and an `HostEqGen` stamp guarding the SA/AA confirms; row GM2-ABIL-STALE.
- **save-safety-2** -- fixed: the rollback (4.6) puts every snapshotted derived field back after its FF9Play_Update and verifies all of 4.4; row GM2-ROLLBACK-CAPA.
- **save-safety-3** -- fixed: TWE4 is defined over live rows and allows one hole reuse per released id without a live row; row GM2-HOLE.
- **save-safety-4** -- fixed: gate 7 compares full width, `old` comes from `p.equip`, the guest-side "above 65535" claim is dropped (3.1, 6.1); row GM2-WIDE.
- **save-safety-5** -- fixed: (a) a fresh ledger answers the adopted ring's kind-2 entries STALE (4.7); (b) the no-control BUSY is computed in the drain and the mid-scene claim reworded (decision 11, 4.9).
- **code-truth-1** -- fixed: the apply and gates take a `GmEqWorld` seam (bag, roster, gil, rare sets, party.member); TWE1/TWE3 read only it.
- **code-truth-2** -- fixed: W1c adds a tagged one-line `CoopItemAchievement` wrapper in ff9item.2.cs, since `FF9Item_Achievement` is private (ITEM:349).
- **code-truth-3** -- fixed: the Inventory redraw moves the list cursor (JumpToIndex + ActiveButton) to the re-found index; GM2-REDRAW-HOST checks it.
- **code-truth-4** -- fixed: SWAP, OFF, TRIP, ONCE and MOON now name mutants on their own paths (MOON gained a rollback case).
- **code-truth-5** -- fixed: GM2-HOSTLIST runs with `redraw_off_equip` so it isolates the generation guard.
- **code-truth-6** -- fixed: decision 13's bag hold is whole while any EQ entry is pending; an SA answer re-seats only its member; a W1h row.
- **code-truth-7** -- fixed: GM2-CASCADE asserts no other worn piece teaches SA 46 and runs before GM2-LOOP-E1 (Desert Boots teach 46).
- **code-truth-8** -- fixed: a bench-only `frame policy <hex>` lever, plus an offline EqHeadRule judgment, make GM2-HEAD-OLDER reachable.
- **code-truth-9** -- fixed: `guestmenu.lever.apply` keeps on|off; the mask moves to a new `apply_mask` key.
- **code-truth-10** -- fixed: the guest's E1 check is a list-generation stamp (`GuestEqGen`), not count + CanEquip.
- **code-truth-11** -- fixed together with save-safety-5b (the one-frame lag and the line-only rise are stated; 4.9 reworded).
- **code-truth-12** -- fixed: the E2 TAIL goes after EQ:256, inside the `currentEquipPart != 0` block.
- **code-truth-13** -- fixed: GMEQUIP gains a `[[shop]]` NPC and the H-leg host is parked there for GM2-BUSY-SHOP.
- **code-truth-14** -- fixed: GM2-OFF-EMPTY's OLD reads "census refused +1 (buzz), sent +0".
- **code-truth-15** -- fixed: the citation is `Global/battle/BattleUI.cs:630`, :636.

No finding raised a new product call. Owner question 2's wording now promises what the cursor fix delivers (Confirm
equips the item you see).

---

## As built (s180)

**Engine** (W1a-W1l + a 6-finding build review, all fixed): compile clean via `build_memoria.py --no-deploy`; frozen as
`memoria-patches/s180-netsync-guest-menu-eq.patch` (AbilityUI, EquipUI, UIKeyTrigger, ff9item.2, HarnessAgent, NetSyncClient,
NetSyncGuestMenu). Offline proof (`s180/proof/README.md`): guest menu 613/395, seat bracket 19/7, world walk 534/198, gm1 3/3,
gm2 9/9. Stack replay through s180: 71/72 byte-exact, HarnessAgent.cs EOL-only (pre-existing); ff9item.2.cs byte-exact.

**Deviations from this text** (engine, from `s180/proof/README.md`):
- Decision 21's generation guard also covers A2 (AbilityUI `OnKeySpecial`, the second support write path, same stale CheckSAType).
- The taught redraw keeps no `c`: it rebuilds whichever member is shown and a character switch does not clear the flag
  (the stamp is one generation for every member; filtering on `c` would bring back a spurious buzz).
- Build review: the save-1 arm survives two transport starts; save-2 adds first for a moved id; a bag-only re-seat restamps
  the taught set; `check off conserve` is bench-only; the snap-back defers over its own pending entry.
- `release.every_lever` sets 23 levers (20 + `apply off eq`, `shift`, `frame policy`); `redraw_off_equip` is a proof mutant
  only, not a harness lever.

**Deviations** (kit side):
- **GMEQUIP is field 30817** with an explicit once flag 14823 (the auto flag would be GMBAG's 14784, so it would never fire).
  It also equips the Moonstone on Garnet and the Battle Boots on Steiner (bag rows 14-15 at count 0, real holes for GM2-HOLE),
  uses Straw Hat (113) as the two-wearer race piece, and opens stock shop 0 from a Merchant NPC for GM2-BUSY-SHOP.
- **GM2-OPT-ABILITY / GM2-PATHS press the Ability optimize on Steiner** (slot 3, `COOP_EQ_ABIL_SLOT`), not on M: Vivi would strip
  her Leather Shirt onto the x99 stack (BAG_FULL) and slot 0 on the solo bench is the impostor.
- **The Ability-optimize piece (10.1's "one piece that teaches an SA the member has not learned") is Bronze Gloves 102**, given
  last by GMEQUIP (bag row 16), for Steiner's empty wrist: SA 49 Antibody, on his list, unlearned. The Feather Hat / Leather Wrist
  first named are not his to wear (CharacterMask Z/V/G), so the first bench's Ability optimize changed no slot (K1.md).
- **GM2-WAIT runs as three windows, walked in place** (L1/R1 on the Equip screen, Special between Equip and Ability): C's hat Off
  pending, D's (Garnet's) body Off waits; C's body Off pending, C's A1 waits; C's A1 pending, C's Optimize waits. Walking back to
  the root between presses took about 10 s, past the 3 s HoldMs. Decision 12 and the GM2-WAIT row fix neither the order nor one
  shared window; each wait still needs refused +1, sent +0 and the wait words. No engine lever is needed (each hop is predicted
  at 1.0-1.9 s); the hops' tween length and the support list's opening row are the first run's to confirm (BENCH.md).
- **GM2-OFF-EMPTY:** an Off on an empty slot 1-4 counts a capture (+1) and sends nothing; a weapon Off is stock's buzz with no
  capture (engine row `eqpress.off_empty`).
- **GM2-MOON's rollback case** uses the engine's bench Throw fault (`gm_eq_ach_throws`): stock's fx raises the counter even on a
  clamped add, so an abort at 99 nets to 0 by itself.
- **GM2-RESEAT-BAG** accepts `eq.bag_reseats` +0 or +1 (only a reconcile that changed the bag counts); the order-free bag and fp
  equality still decide it.
- **GM2-HOSTLIST** is "not run (configuration)" on every bench (no `redraw_off_equip` lever); two-PC D5 carries it.
  **GM2-CASCADE** is D-only.
- `sa.sent` still counts both kinds (the shared ring's counter is s179's); `eq.sent` counts kind 2 only.
- **`eq.reseats` counts a re-seat that CHANGED a member's slots** (`(CEquipChanged ? 1 : 0) + Coherent.Count`, GM:7392), not
  every re-seat. On an applied answer the guest's stock body already wears the host's set, so it is +0. The "re-seats C" rows
  (GM2-LOOP-E1, -OFF, -SWAP, -OPT, -ABILITY, -MOON, -LATE, GM2-LOOP-E1-D) judge `sa.reseats` +1 (every successful re-seat, GM:6980),
  as s179's GM1-LATE did.
- **GM2-RESEAT-BAG on S** has no `host_fp` to compare (StampHostFp's one caller is the real host's section-12 build,
  NetSyncClient.cs:11751; the bench host applies to its retained copy). Its S form requires exactly one re-seat line between
  the press and the answer carrying the bag clause (`; the bag already matched` / `; the bag reconciled in place`, printed only
  when the reconcile ran over section 3, GM:6989). D keeps the `host_fp` comparison. Owed: an engine stamp of `host_fp` from the
  bench host's retained world, which GM2-ROLLBACK-BAG's S judge also needs (it reads `host_fp` too).
- **The S route reads `before` vectors at S0, before the selftest role is forced** (a forced role with FollowHost=1 suppresses
  every field-entry autosave: NetSyncClient.cs:15583, :4386, EventEngine.cs:677).

**K1 (done, `s180/K1.md`, `s180/k1_triage.py`):** every item the spec names checks out on this install (no mod overrides the
tables). Desert Boots (192) and Wrist (88) teach SA 46; Gold Choker (213) is the only other SA 46 piece. With the Battle Boots on,
Steiner's taught learnable SAs total 22 stones against a level-1 capacity of 17, so GM1-INV-STONES and GM1-TRIP are reachable;
Zidane tops out at 18 = his capacity.

**Kit side, offline:** Python twins (`battlewire.py`, with structural pins read from the engine's own method bodies), the
fakegame `guestmenu_eq` stand-in (33 faults), `coop_peer --intent-eq`, the S/H/K bench (`coop_guest_menu_eq.py`), the D lane
(`coop_guest_menu_eq_duo.py`), the runners (`s180/round_eq_*.sh`, `round_eq_guard.py`, 10.3 hygiene) and two-PC sheet Part D.

**Owed:** K2 (a real save under lock 1: TWE6's lock-1/3 half) and K3 (the swirl predicate) at the bench, on live s179 before
the deploy; the GMEQUIP deploy (its first needs a relaunch) and the one-PC bench (OLD, NEW, LEVER, REGRESS); the s180 deploy
itself; then the two-PC look (`TWO-PC-CHECKS-S173.md` Part D). The EquipUI labels in the S leg plans and the duo's host-side
menu walks are unproven in game.
