# Faithful Object Carry via Real-Engine `.eb` Entry Grafting

> **Status: SHIPPED + in-game proven.** This began as a design doc; the implementation lives in
> `content/object.py` (`carry_bytes` / `remap_entry_refs(..., player_tag_remap=)` /
> `graft_objects(..., player_tag_remap=, out_slot_map=)`) + `eventscan.scan_objects_verbatim`, wired in
> `build.py::compose_verbatim_eb`. **A plain `import` already carries the field's objects so they render**
> (verbatim `[[object]]` blocks + `.objectN.bin` sidecars — a plain import of 2803 writes 6, and one of field 407
> (map122), which auto-switches to `--native`, carries 4; an object whose interactions call a donor player
> function comes over init-only). The `import` flags add the rest: `--graft-player-funcs` (player-tag ≥ 2
> interactions fire — docs/PLAYER_GRAFT.md), `--carry-text` (verbatim real-words dialogue — docs/TEXT_CARRY.md),
> and `--save-moogle` (verbatim save point — docs/SAVEPOINT.md). §4–§6 below preserve the
> original design rationale (algorithm, file surface, phasing) — read them as the as-built design narrative,
> not as pending work; where a §5 symbol name differs from the shipped one it is corrected inline.
>
> **In the Workspace:** Fields ▸ Import ▸ **Re-authorable**, under "Carry from the real field" — **NPCs & props
> faithfully** (`--graft-player-funcs`), **Real dialogue, verbatim (per language)** (`--carry-text`), **Save point —
> hidden Moogle + flourish** (`--save-moogle`), **Dialogue as editable [[npc]] stubs** (`--dialogue`). The first two
> are ticked by default in the Workspace; on the command line every one is opt-in.

> Adversarially verified against real FF9 bytes and the Memoria engine source. This is the design that replaces the
> lossy player-clone object emit for IMPORTED fields. The authored `[[npc]]`/`[[prop]]` path is untouched.

## 1. SUMMARY

Faithful object carry replaces the lossy player-clone synthesis (`content/npc.py::inject_npc` /
`content/prop.py::inject_prop`) that today renders an imported FF9 prop as "Zidane in a barrel skin" with a
**verbatim graft of the real object's `.eb` entry**: append the donor entry's bytes at a free slot via
`eb/edit.append_entry` (auto-grows the table past 10), arm it from `Main_Init` with `InitObject(slot, arg)`, and
remap only the entry's explicit slot/uid references — a same-length 1-byte in-place patch. This is the direct
generalization of `content/ladder.py::inject_ladder`'s proven `sequences` graft (append a helper entry at a free
slot + remap its `STARTSEQ` arg) from one helper function to a whole object entry plus its instancing. It renders
exactly like the source field because the engine selects an entry's bytecode by slot (the `Obj` constructor,
`ebData = allObjsEBData[sid]`) and `GetIP` is entry-local, so a verbatim entry survives a slot move untouched
except for explicit references (independently re-derived: a 7212-byte moogle entry grafted to a blank field
round-trips byte-identical with all 313 internal jumps intact). **The headline census number that scopes v1: of
1351 genuine carried objects, ~74.8% are self-contained (corrected down from the finding's 82.2% by the
adversarial verdict) — and critically, only objects whose references resolve to self/player-by-uid-250/party graft
cleanly, because the fork's blank player has only function tags [0, 1] (verified), so any carried object that
`RunScript`s a player tag ≥ 2 dangles.** v1 therefore ships verbatim graft for objects that are reference-clean OR
reference the player only by uid 250 with a tag the fork's player has — which is dominated by truly-static
`GEO_ACC` set-dressing (tents, the cask's Init, signs).

> **As shipped, the player-tag ≥ 2 dangle is no longer a hard wall.** The player-function graft
> (`--graft-player-funcs`, `remap_entry_refs(..., player_tag_remap=)`; docs/PLAYER_GRAFT.md) carries the
> missing player tags so those interactions fire; init-only carry (§4) is the fallback for the non-graftable
> remainder (exotic/text-only/non-Zidane).

## 2. CARRY SCOPE (as shipped)

> The original v1/deferred split below is kept as the scoping rationale. As shipped, the carry surface is
> wider than the v1 row: player-tag ≥ 2 interactions carry via `--graft-player-funcs`, real-words dialogue via
> `--carry-text`, and the save point verbatim via `--save-moogle` (see the per-item notes).

**The numbers (corrected by adversarial verification — the corrected values below are authoritative):**

| Bucket | Share of 1351 genuine carried objects | v1? |
|---|---|---|
| **Self-contained** (no ref ops, or only self/player-uid-250) | **~74.8%** (verdict, down from finding's 82.2%) | **v1** |
| sibling-closure (refs only within the carried set) | ~3.7–6.9% | deferred (v1.5) |
| uncarried-ref (refs a sibling/region NOT carried) | ~14–18% | refuse/stub |
| expr-uid (computed, un-remappable) | 1 object total (Desert Palace scale, field 2204) | refuse/stub |

**The decisive cut is the model family.** ACC set-dressing — the actual "missing barrel/moogle" target — is
**93.5% self-contained at the Init level** (the finding), but the verdict sharpens this: the *truly
graftable-with-zero-dangling-player-tag* ACC fraction is **~55–60%**, because ~40.1% of ACC objects `RunScript`
into a **field-specific player function tag** the fork's player lacks. So:

**V1 SHIPS:**
- **Reference-clean objects** (no ref ops at all — 42.2% of all carried; the field-300 save tent is the canonical
  clean ACC graft, single tag-0 entry, zero refs).
- **Objects whose only references are self (255) or player-by-uid-250 targeting a tag the fork player has (0/1)** —
  kept verbatim, no remap.
- **Arg-instanced rows** grafted once + N `InitObject` calls (the box-row pattern).

**Player-tag ≥ 2 interactions — CARRIED (shipped via `--graft-player-funcs`):**
- An object that `RunScript`s a **player tag ≥ 2** (e.g. field 407 (map122) cask tag-2 → player tag 24; boxes → player
  tags 11/12) is NO LONGER a hard refuse. The player-function graft splices the donor's missing player tags into
  the fork's player and remaps the calls (`remap_entry_refs(..., player_tag_remap=)` + `build.py`'s
  `remap_player_func_siblings`), so the interaction fires. See docs/PLAYER_GRAFT.md. **Init-only carry (§4) is the
  fallback** when a tag can't be grafted (exotic/non-Zidane) — carries the cask's placement faithfully and drops
  only the non-portable interactive tag.
- An object referencing the **player by entry index** (56 objects game-wide dispatch this way) is normalized to
  250 first (the slot-independent `controlUID` alias).
- An **uncarried sibling/region** reference still refuses the standalone graft.

**v1.5 — STARTSEQ-helper closure — DONE (✓ shipped; in-game gate pending).** Carry the benign concurrent Seq a
carried object launches via `STARTSEQ` (RunSharedScript, an entry index), appended at a free slot + the launcher
arg remapped — the exact `inject_ladder` `sequences` graft generalized to objects. A 676-field census +
adversarial verification refined the original "sibling +
STARTSEQ" scope to **STARTSEQ-helper only**: the sibling-OBJECT axis is EMPTY (every uncarried object-to-object
ref is the party / player / a controller / save machinery / out-of-range — nothing safe to carry), so v1.5 ships
the STARTSEQ closure alone. It **un-refuses 53 objects + un-stubs 23** (faithful object coverage ~65% → ~70%; 109
helpers, all type-1). Three things the naive ladder reuse lacks, all shipped: a **helper-body vet** (9 objects
whose render-path helper runs a cutscene op — `MoveCamera`/`Battle`/`Field`/menu/window — stay refused, via
`eventscan.UNSAFE_SEQ_OPS` + `_seq_helper_safe`), **append-without-arm** (a Seq is runtime-launched, never
`InitObject`'d), and **field-scoped dedup** (a shared helper appended once). Closure depth is 1 (0 nested
STARTSEQ game-wide), so no recursive walker. Landed with two orthogonal v1 fixes the census surfaced: the
**op78 expression-uid remap** (`disasm.expr_obj_uid_offsets`; ~31 already-shipped objects mis-read a sibling)
and the **multi-`DefinePlayerCharacter` classification** (182 fields; a secondary-PC ref → `player`, normalized
to 250). Gated on `[[object]]` + `graft_seq_helpers=False` default → authored builds byte-identical. Scanner
`eventscan.scan_objects_verbatim(graft_seq_helpers=)` + `_seq_helper_safe`; grafter `content/object.py`
(append-no-arm + dedup + op78); extract `[[object]] seqs` + `.object{i}.seq{ei}.bin` sidecars; build lint guards.
In-game gates: **567** (a `GEO_ACC_F0_V02` prop, refuse→renders), **1212/2053** (a shared helper → all render
once), **705** (the Gizamaluke moogle's `MoveCamera` helper → stays refused, no sweep fires).

**Save-point transitive closure — SHIPPED VERBATIM (`--save-moogle`):**
- The save point is **5 hidden objects + 2 STARTSEQ helpers = 7 entries PLUS player-object surgery** (moogle tag3
  → player tags 13/14/15; player tags 13/14/15 → moogle = a cycle through the player) PLUS a shared
  `gEventGlobal`/MAP state contract. This is NOT deferred: `eventscan.scan_objects_verbatim(graft_savepoint=True)`
  walks the hidden cluster's transitive closure (seeded on `SAVE_MOOGLE_MODEL`), and `build.py`'s player-function
  graft carries the Moogle's player-tag 13/14/15 turn siblings so the cycle resolves — the whole save flourish
  runs as the original. The earlier "re-scope as synthesis / the graft cannot rewrite the fork's player" plan was
  superseded: the player-function graft is exactly the surgery that was thought impossible. The save point is
  carried whenever the donor field actually has one. See docs/SAVEPOINT.md.

## 3. THE CROSS-REFERENCE REMAP TABLE

The complete, verified set of reference-bearing opcodes and expression tokens the remap pass must inspect.
**Every listed ref arg is a 1-byte immediate, so every patch is same-length** (length-preserving, like the ladder
STARTSEQ patch). Arg widths confirmed against `eb/_optables.py`; uid resolution confirmed against
`EventEngine.DoEventCode.cs`'s `GetObj1()` (= `GetObjByUID(getv1(), GetObjectModIndex(gExec))`, with
`GetObjByUID` in `EventEngine.cs`) and the per-opcode handlers.

**Remap value rules** (computed per object: `uid_old = arg2==0 ? S_old : arg2`; `uid_new = arg2==0 ? S_new : arg2`):
- **250 (player) / 255 (self) / 251–254 (party)** → **KEEP verbatim** (slot-independent engine specials).
- **donor player ENTRY INDEX** (e.g. 23 in field 407 (map122)) → **rewrite to 250** (the slot-independent `controlUID`
  alias — 250 dynamically resolves to whoever holds control).
- **a CARRIED sibling** → rewrite to that sibling's `uid_new`/`S_new`.
- **an UNcarried sibling** → **REFUSE** the standalone graft (or carry the closure in v1.5).
- **a computed (expression) uid** → **cannot statically remap → REFUSE**.

**Immediate-arg opcodes (uid resolved via `GetObj1()` = `GetObjByUID(getv1(), …)`):**

| Hex | Name | Ref arg(s) | Space |
|----|------|-----------|-------|
| **0x09** | InitObject (NEW3) | arg0 = slot; arg1 = uid (0⇒slot) | SLOT + UID |
| **0x07** | InitCode (NEW) | arg0 = slot; arg1 = uid | SLOT + UID |
| **0x08** | InitRegion (NEW2) | arg0 = slot; arg1 = uid | SLOT + UID |
| **0x10** | RunScriptAsync (REQ) | arg1 = uid | UID |
| **0x12** | RunScript (REQSW) | arg1 = uid | UID |
| **0x14** | RunScriptSync (REQEW) | arg1 = uid | UID |
| **0x24** | WalkTowardObject (MOVA) | arg0 = uid | UID |
| **0x39** | ShowObject (MESHSHOW) | arg0 = uid | UID |
| **0x3A** | HideObject (MESHHIDE) | arg0 = uid | UID |
| **0x4C** | AttachObject (ATTACH) | arg0 attachedUid, arg1 carryingUid (arg2 bone = NOT a uid) | UID×2 |
| **0x4D** | DetachObject (DETACH) | arg0 = uid | UID |
| **0x51** | TurnTowardObject (TURNA) | arg0 = uid | UID |
| **0x87** | TurnInstantEx (DDIR) | arg0 = uid | UID |
| **0x8A** | SetSoundObjectPosition (SEPVA) | arg0 = uid | UID |
| **0x8F** | SetModelColor (CHRCOLOR) | arg0 = uid | UID |
| **0x95** | WindowSyncEx (MESA) | arg0 = uid | UID |
| **0x96** | WindowAsyncEx (MESAN) | arg0 = uid | UID |
| **0x97** | ReturnEntryFunctions (DRET) | arg0 = uid | UID |
| **0x9F** | SetObjectSize (CHRSCALE) | arg0 = uid | UID |
| **0xA9** | CalculateScreenPosition (GETSCREEN) | arg0 = uid | UID |
| **0xAD** | MoveInstantXZYEx (DPOS3) | arg0 = uid | UID |
| **0xBB–0xBE** | TimedTurn/WaitTurn/RunAnim/WaitAnim Ex | arg0 = uid | UID |
| **0xBF** | MoveInstantEx (DPOS) | arg0 = uid | UID |
| **0xB5** | PretendToBe (PRETEND) | arg0 = uid | UID |
| **0xC2** | StopTextureAnimation (TEXSTOP) | arg0 = uid | UID |
| **0x43** | RunSharedScript (STARTSEQ) | arg0 = entry index | SLOT (the ladder remap model) |
| **0x44 / 0x45** | WaitSharedScript / StopSharedScript | arg0 = entry index | SLOT |

**Expression-token references (must walk `disasm.read_expr` streams — NOT raw-byte search; ~49% of carried
objects contain one):**

| Token | Layout | Ref | Remap |
|-------|--------|-----|-------|
| **0x78** B_OBJSPECA (obj-var read) | `78 <uid> <field>` (uid first; `region.obj_var` order) | UID | 250/255 keep; sibling→new uid; else refuse |
| **B_PTR** (obj-uid→value) | 1 immediate uid byte | UID | static, remappable (rare) |
| **B_ANGLEA / B_DISTANCEA** | uid = computed sub-expression | UID (dynamic) | **un-remappable** unless bare const → flag |

**KEEP (no remappable operand — do NOT touch):**
- **0x16 / 0x18 / 0x1A** RunScriptObject* (REPLY*) — target = `getSender(gExec)`, the dynamic caller, no operand.
- **0x1D** CreateObject, **0xA2** WalkXZY, **0xD4** AttachObjectOffset, **0x44/0x45** seq-self — act on `gCur`/self,
  no uid operand. (Note: AttachObjectOffset 0xD4 has **2-byte args** `[2,2,2]` — not a uid, but don't mis-decode
  it as 1-byte.)

## 4. THE GRAFT ALGORITHM

**Critical policy decision (per all four adversarial verdicts): graft the Init-defining behavior, not blindly the
whole multi-func entry.** The field 407 (map122) cask is a **384-byte, 5-function entry** (tags 0,1,2,30,29) whose
tag-2/30 interactive funcs `RunScript` the player and self by field-specific tags. v1's faithful render needs
**tag 0 (model/pose/placement/flags) + tag 1 (loop)** carried verbatim; the interactive tags must be **dropped or
stubbed** if they reference a player tag the fork lacks. So the carry policy is per-object:

- **Whole-entry verbatim** when every function's refs are clean (self/player-tag-0-or-1/carried-sibling).
  Maximizes fidelity.
- **Init-only (+ loop) verbatim** when later tags `RunScript` an absent player tag → carry tags {0,1} + any
  purely-visual tags, drop interactive tags. Still renders the object identically (model/pose/facing/flags/size
  all live in Init); only loses the field-specific puzzle interaction (which can't port anyway).

**Position-source classes** (`scan_objects` already classifies these): (a) self-positioning via the object's OWN
Init D9 consts — **the common case, field 407 (map122) cask is this**, no Main_Init D9 needed; (b) self-positioning via
literal `MoveInstantXZY` immediate; (c) Main_Init-D9-positioned (the classic "moogle" pattern — rare, NOT present
in field 407 (map122)). For (a)/(b) the position rides along inside the verbatim entry; only (c) needs a Main_Init D9
splice immediately before the `InitObject`.

```
graft_objects(data, specs, load):
    # PASS 1 — reserve all slots first (so sibling cross-refs can resolve)
    donor2new = {}
    for spec in specs:
        slot = EbScript.from_bytes(data).first_free_slot()
        raw  = carry_bytes(load(spec.bin), spec.carry_tags)   # whole-entry, or Init+loop subset
        data = edit.append_entry(data, slot, raw)             # verbatim; auto-grows past 10
        donor2new[spec.donor_idx] = slot

    # PASS 2 — remap refs in place + arm from Main_Init
    for spec in specs:
        slot = donor2new[spec.donor_idx]
        remap_uid, remap_slot = build_value_map(spec.donor_player_entry, donor2new)
        data = remap_refs_in_place(data, slot, remap_uid, remap_slot,
                                   self_old=spec.donor_idx, self_new=slot)
        for arg in spec.instances:          # arg-instanced row -> N InitObjects, one entry
            if spec.needs_d9:               # class (c): D9 sets immediately before InitObject
                block = b"".join(region.set_var(0xD9, i, v) for i,v in spec.needs_d9.items())
                block += opcodes.init_object(slot, arg)
                data = edit.insert_in_function(data, 0, 0, 0, block)   # a Main_Init prepend (fpos-fixing)
            else:                           # class (a)/(b): plain arm into a Wait filler / insert
                data = edit.activate(data, opcodes.init_object(slot, arg))
    return data

remap_refs_in_place(data, slot, remap_uid, remap_slot, self_old, self_new):
    region_bytes = entry_slice(data, slot)
    for ins in iter_code(region_bytes, 0, len(region_bytes)):
        spec = REF_OPS.get(ins.op)
        if spec:
            for kind, idxs in (("uid", spec.get("uid",[])), ("slot", spec.get("slot",[]))):
                fn = remap_uid if kind=="uid" else remap_slot
                for ai in idxs:
                    if not ins.arg_is_expr[ai]:                 # immediate only
                        bpos = _arg_byte_offset(ins, ai)        # DECODER-derived, never fixed +N
                        old = region_bytes[bpos]
                        region_bytes[bpos] = (self_new if old==self_old else fn(old)) & 0xFF
        _remap_expr_obj_uids(region_bytes, ins, remap_uid)      # walk 0x78 tokens in expr args
    write_entry_slice(data, slot, region_bytes)                 # same length -> no relayout
```

**Three correctness invariants (each a verdict-validated gotcha):**
1. **`_arg_byte_offset(ins, ai)` must be decoder-derived** = `head(1 or 2 if 0xFF-paged) + argflag(1 if op≥0x10
   and argc≠0) + Σ widths of args 0..ai-1`. The ladder's hardcoded `body[ins.off+2]` is correct only for
   STARTSEQ's single no-argflag arg; multi-arg ops with an argflag byte need the computed offset.
2. **Expression-uid remap walks `read_expr` token streams** for the `0x78 <uid>` token (49% of objects have one)
   — a raw-byte 0x78 scan produces false positives (verified). Skip B_ANGLEA/B_DISTANCEA computed uids → refuse.
3. **Same-length patches only** — assert each patched arg width == 1 before writing, so internal `0x0B`/`0x06`
   switch jumps (function-relative) survive untouched.

## 5. THE API / FILE SURFACE (as built)

> Relabeled from the original "NEW API" proposal to the as-shipped surface; the symbol names below are the real
> ones in the tree (the draft's `remap_refs_in_place` / `build_value_map` / `_remap_expr_obj_uids` were
> consolidated into the shipped signatures).

**`ff9mapkit/ff9mapkit/content/object.py`** — the graft module (the generalization of `inject_ladder`):
- `graft_objects(data, specs, *, load=None, player_tag_remap=None, out_slot_map=None, out_skipped=None) -> bytes`
  — the two-pass driver above.
- `remap_entry_refs(data, slot, donor_idx, donor_player_entry, donor2new, player_tag_remap=None) -> bytes` — the
  per-entry ref remap (also rewrites the called PLAYER tag at the `RUNSCRIPT_OPS` sites when `player_tag_remap` is
  given, the player-function graft).
- `_remap_value(kind, val, donor_idx, new_slot, donor_player_entry, donor2new)`, `carry_bytes(entry_bytes,
  carry_tags=None)`.
- `REF_OPS` (the §3 table) and `RUNSCRIPT_OPS` live in **`eventscan.py`** (imported by `object.py`), NOT in
  `object.py`.
- Imports `eb/edit.py` + `eb/disasm.py` + `eb/opcodes.py` + `content/region.py` (for `set_var`/`obj_var`) +
  `eventscan`. **Never imports `inject_npc`/`inject_prop`.**

**`ff9mapkit/ff9mapkit/eventscan.py`** — `scan_objects_verbatim(eb_bytes, *, fork_player_tags=…, graft_player_funcs=False, carry_text=False, graft_seq_helpers=False, graft_savepoint=False) -> list`:
- Reuses the existing `scan_objects` Main_Init walk + skip rules (player/`GEO_MAIN`/hidden) and `_entry_bytes`.
- **Add the player-entry-index guard** (`if e.index == _player_entry_index(eb): continue`) — `scan_jumps` already
  does exactly this with `eventscan._player_entry_index`; closes the 15-field player-false-positive bug
  (`scan_objects` only skips `DefinePlayerCharacter`-in-own-Init). As built, `scan_objects_verbatim` goes further and
  skips every `DefinePlayerCharacter` entry via `resolve_player_entries` (182 fields define more than one).
- Returns per object: `donor_idx`, **verbatim entry bytes**, `instances` (InitObject args), `needs_d9` `{idx:val}`
  (empty for class a/b), `donor_player_entry`, a **classified ref map** (each ref's op/arg/old-value/class ∈
  {self,player,party,sibling,uncarried,expr}), and a **graft_safety flag** (`clean` | `init_only` | `refuse`).
- `scan_objects` stays unchanged (feeds the human-readable `[[npc]]`/`[[prop]]` TODO stubs); add
  `scan_objects_verbatim` to `scan_content`.

**`ff9mapkit/ff9mapkit/extract.py`** — `_imported_content_toml`:
- Emit an **`[[object]]`** block + `<name>.objectI.bin` sidecar (verbatim entry slice, **gitignored as
  SE-derived** like `.jump.bin`/`.climb.bin`), gated on `out_dir is not None` (mirrors the ladder/jump sidecar
  emit — the `.ladderN.climb.bin` / `.jumpN.bin` writes in the same function). TOML carries `bin`, `instances`, `needs_d9` (only if class c),
  `donor_player_entry`, `carry_tags`, `kind`. Keep the CLI summary key **`"objects"`** stable.

**`ff9mapkit/ff9mapkit/build.py`** — in `compose_verbatim_eb` (the consume; no-op without `[[object]]`):
```python
objects = project.raw.get("object", [])
object_slot_map = {}
if objects:
    eb = _object.graft_objects(eb, [dict(o) for o in objects],
                               load=lambda ref: project.path(ref).read_bytes(),
                               player_tag_remap=player_tag_remap, out_slot_map=object_slot_map)
    if player_tag_remap:                 # remap a grafted player func's TurnTowardObject onto carried siblings
        eb = _player.remap_player_func_siblings(eb, player_tag_remap, object_slot_map)
```
Plus a **lint hook** near the `[[jump]]` checks: assert each `bin` exists + decodes; resolve refs through the
value-map; **error on any dangling slot/uid** (uncarried sibling, or a player-tag the fork player lacks); warn on
instance-uid collision and on talkable-carry (missing `.mes` text). Gated entirely on `project.raw.get("object")`.

**`eb/edit.py`** — **no new primitive needed** (`append_entry`, `activate`, `insert_in_function`, `grow_entry_table` all
suffice; optionally factor `_arg_byte_offset` here). **`.gitignore`** — add `*.object*.bin`.

**UNTOUCHED (the additive guarantee):** `content/npc.py`, `content/prop.py`, `prop_archetypes.py`,
`archetypes.py`, `_held_poses.py`, the `build.py` `[[npc]]`/`[[prop]]` loops. Authored single-field
builds stay byte-identical (the new branch is a no-op when `[[object]]` is absent; `first_free_slot` returns the
same value).

## 6. BUILD ORDER & REGRESSION CHECKPOINTS (the original phasing)

> Kept as the build narrative that landed this feature. The headline tripwire is
> **`test_build.py::test_build_reproduces_hut_int_eb_byte_exact`** (SHA-256 pin on the whole authored pipeline —
> flips if slot allocation or any shared primitive changes); the suite is otherwise the live regression baseline
> (see the test suite, not a pinned count).
>
> The "Add:" test names below are the ORIGINAL PLAN. Where a planned test landed under another name, the real
> name follows it in brackets; the tests live in `tests/test_eventscan.py` (`test_scan_objects_verbatim_*`),
> `tests/test_object_graft.py` and `tests/test_player_graft.py`.

**Phase 1 — `scan_objects_verbatim` + the player-entry guard.**
- Gate (must stay green): `test_eventscan.py` (incl. `test_scan_objects_skips_script_hidden_save_machinery`),
  `test_eb.py` round-trips.
- Add: a test that `scan_objects_verbatim` returns verbatim entry bytes + a correct classified ref map for the
  field 407 (map122) cask (install-gated) and a kit-injected prop (pure); a test that the player-entry-index guard drops
  the 15-field false-positive (pick one, e.g. field 1663). [Landed: `test_scan_objects_verbatim_field122_cask_is_render_faithful`,
  `test_scan_objects_verbatim_roundtrips_injected_prop_verbatim`; `test_object_graft.py::test_multi_pc_secondary_entry_normalized_to_250`.]
- In-game playtest: none yet (offline scan only).

**Phase 2 — `content/object.py` graft + remap, no build wiring.**
- Gate: `test_ladder.py`, `test_jump.py` (the graft precedents — `graft_objects` reuses their primitives),
  `test_eb.py` append/grow identity (`test_grow_entry_table_preserves_entries`, which also asserts the no-op,
  and `test_append_entry_autogrows_past_template_ceiling`).
- Add (`tests/test_object_graft.py`, pure): verbatim-bytes equality except the documented remap patch; grafted-eb
  round-trips + every entry disassembles; `scan_objects_verbatim` reads back the grafted object identically;
  sibling-uid remap lands on the new slot while 250/255 stay; arg-instanced row grafted once + N InitObjects;
  table grows past 10. [Landed: `test_carry_bytes_whole_entry_is_identity`, `test_graft_clean_prop_roundtrips_verbatim`,
  `test_remap_value_rules`, `test_remap_entry_refs_rewrites_self_and_player_by_index`,
  `test_graft_grows_entry_table_past_the_template_ceiling`, among others in that file.]
- In-game playtest: none yet.

**Phase 3 — build wiring (`[[object]]` consume) + lint.**
- Gate: **`test_build_reproduces_hut_int_eb_byte_exact`** (the authored golden — proves additivity),
  the `test_build.py` flag-band tests (`test_flag_alloc_*`), `test_content.py` NPC/prop byte oracles.
- Add: `test_authored_path_unchanged_by_graft_module_import` (importing `object.py` + the new branch leaves
  `inject_npc`/`inject_prop` output identical); the dangling-ref lint error fires on a cask that RunScripts player
  tag 24. [The first did not land as a separate test (the hut golden carries the additivity proof); the second
  landed as `test_player_graft.py::test_lint_flags_dangling_carried_player_tag`.]
- In-game playtest: none yet (build is offline).

**Phase 4 — extract emit (`[[object]]` + sidecar) — THE ONE EMIT-SHAPE CHANGE.**
- **Update:** `test_eventscan.py::test_imported_content_toml_is_valid_and_complete`. Keep the
  summary key `"objects"` (stable CLI contract; the planned count was 1, the test now pins 2). Change the call to pass **`out_dir=tmp_path`** (objects need a
  sidecar dir, gated like ladders/jumps), then assert `(tmp_path/"field.object0.bin").exists()` and the parsed
  TOML has a length-1 `[[object]]` list with the carried `slot`/`instances`. (No committed import-text golden
  exists — verified by grep — so nothing else regenerates.)
- Add: `test_imported_content_emits_object_sidecar` (the inverse of the emit change). [Not a separate test: the
  sidecar assert lives in `test_imported_content_toml_is_valid_and_complete`.]
- In-game playtest: none yet.

**Phase 5 — THE CLOSING IN-GAME PLAYTEST (the only thing offline tests can't prove).**
- Add (install-gated): `test_field122_cask_grafts_upright_at_expected_pos` [landed as
  `test_object_graft.py::test_graft_field122_cask_renders_faithfully_not_a_player_clone`] — graft the field 407 (map122) cask, assert
  `scan_objects_verbatim` of the result reports `model == "GEO_ACC_F0_CSK"`, `pose == 1904`, **`(x,z) == (-250,
  -571)`** (measured), and the grafted Init bytes (`SetModel`/`SetStandAnimation(1904)`/
  `MoveInstantXZY(-250,-2,-571)`/`SetObjectLogicalSize(1,50,50)`/`SetObjectFlags(37)`) match the source verbatim
  with **zero Zidane-only ops** (the anti-"barrel skin" assertion).
- **Manual in-game playtest (the shipping gate):** `ff9mapkit import fbg_n08_udft_map122_uf_sto_0 --out F` → `build` →
  `ff9mapkit deploy <field.toml> --id N --apply` (or Build & Deploy) → ~ → Warp → confirm the cask renders **upright at the right spot** (not the
  upside-down player-clone) and the two box rows carry. Also confirm the box-instancing switch actually yields 3
  distinct positions (the one mechanism the verdict flagged as asserted-but-unverified). This in-game gate was the
  shipping bar for the feature and is cleared (the cask renders upright, the box rows carry).

## 7. OPEN RISKS & UNKNOWNS

**Needs an in-game check (cannot self-verify):**
1. **The cask renders upright at (-250,-571).** Offline proves the bytes are verbatim + correctly placed; only a
   playtest proves the visual. This is the Phase-5 commit gate.
2. **Arg-instancing yields 3 distinct box positions.** The field 407 (map122) box switch reads a **Map/Instance-scoped
   var** (`opD1(45)`, src Map), NOT the uid as the cross-ref finding claimed (verdict correction). Grafting one
   entry + 3 `InitObject(slot, 128/129/130)` *should* reproduce 3 positions if the switch keys on the instance var
   the engine seeds per `InitObject` — but this is **asserted, not demonstrated**. If positions collapse, the row
   needs per-instance D9 seeding in Main_Init.
3. **Talkable carry — SHIPPED (`--carry-text`).** ~33% of carried objects are talkable; their tag-3
   `WindowSync(textid)` references a TXID absent from the fork's `.mes`. This is no longer stubbed: `--carry-text`
   carries the donor's referenced dialogue and `build.py` remaps the grafted windows to a carried TXID band, so
   the real words show. See docs/TEXT_CARRY.md. (Without `--carry-text`, tag-3 stays stubbed/lint-warned as below.)

**Worst-case failure modes:**
- **Dangling player-tag → softlock.** A carried object that `RunScriptSync`s an absent player tag would *wait
  forever* on a callee that never completes → frozen field. As shipped this is resolved two ways: the
  player-function graft (`--graft-player-funcs`) carries the missing tag so the callee completes, and the
  Init-only carry policy (§4) + the lint refuse-rule catch any player-tag-≥2 reference that can't be grafted. **It
  fires on the driving field 407 (map122) cask+boxes**, so this logic is load-bearing on the very first import.
- **Mis-patched arg offset** → corrupts the wrong byte → garbage object or crash. Mitigation: decoder-derived
  `_arg_byte_offset` + assert width==1; covered by the remap round-trip test.
- **Un-remapped expression-uid** (the 0x78 token or B_ANGLEA) → object placed at (0,0) or follows the wrong
  sibling. Mitigation: expression-aware remap pass; refuse computed uids.
- **Slot-allocation drift breaking the hut golden** → the SHA-256 pin flips. Mitigation: the entire path is gated
  on `project.raw.get("object")` (empty for authored fields); Phase-3 `test_authored_path_unchanged` is the guard.
- **The save point.** Originally judged structurally un-graftable (7 entries + player surgery + state contract).
  As shipped it IS carried verbatim via `--save-moogle` (`graft_savepoint`) — the player-function graft supplies
  the player surgery that was the blocker. Without `--save-moogle` the cluster is excluded by the hidden-flag gate.

**Minor cleanup (RESOLVED 2026-07-17, logic-map-verified):** `content/prop.py`'s example label "the save-moogle
(field 300, entry 5)" mislabeled the entry — and this note's earlier prescription was itself wrong. Ground truth
(`logic-map 300` + disasm): entry 5 is a **type-2 object** (`GEO_ACC_F0_MGP`, a moogle accessory prop) whose Init
is exactly the cited prop recipe — the byte citation was right, only the noun was off. The field's type-1 regions
are entries 1–2; the shown talkable save moogle is **entry 3** (`GEO_NPC_F0_MOG`); entry 9 is the player
(`GEO_MAIN_F0_ZDN`). The hidden-in-cask cluster is field 407 (map122) entries 5–10. prop.py
now says so.

---

**Engine ground truth** (Memoria v2026.11.09, `Assembly-CSharp/`): `Global/Objects/Obj.cs` (the uid-band comment and the
constructor's `ebData = allObjsEBData[sid]`), `Global/Event/Engine/EventEngine.cs` `GetObjByUID`,
`.../EventEngine.DoEventCode.cs` `GetObj1()` + the per-opcode handlers, `Global/EBin.cs` (the expression evaluator's
`B_OBJSPECA` / `B_PTR` cases).
**Verified facts:** blank-fork player = entry 1, tags **[0,1]** only; field 407 (map122) cask = slot 10, 384B, tags
[0,1,2,30,29], (-250,-571), pose 1904.
