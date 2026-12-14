# Examples

Worked `field.toml` projects. **In the Workspace**, open one with **Field ▸ Open Field…** (a campaign with
**Campaign ▸ Open Campaign…**, a hub with **Journey ▸ Open Journey…**). A bundled example opens
**read-only**: copy it to a folder of your own first (the banner says so; the Cutscene tab's **Copy to a
folder of mine…** button makes the copy and opens it), then **Deploy (F9)**. From the command line, build any
with `ff9mapkit build <path>`. New here? Start with [`docs/tutorials/`](../docs/tutorials/README.md).

| Example | Shows |
|---|---|
| [`SHOWCASE/`](SHOWCASE) | **Start here** — one field exercising most of the content stack: NPC + dialogue, a flag-gated NPC, a chest event, an encounter + BGM, and a narration cutscene. Builds offline with placeholder art. |
| [`siege/`](siege) | A whole **tower-defense minigame from one `[siege]` block** — timed waves, a priced hire menu that deploys troops at your feet, mutual combat, win/loss payouts and the presentation (heralds, hit cues, death animations). A novel field on stock Memoria; builds offline with placeholder art. |
| [`vivi-hut/`](vivi-hut) | The original worked example and the kit's **retired build oracle** — its build reproduces an in-game-verified script byte-for-byte. Read and build it; **don't deploy it** (its text block is Black Mage Village's). |
| [`scroll-demo/`](scroll-demo) | A larger-than-screen **scrolling** field with painted layers + foreground occlusion. |
| [`blender-scroll-room/`](blender-scroll-room) | A scrolling room authored via the **Blender add-on** (camera + walkmesh exported, then `build`). |
| [`capstone/`](capstone) | A **New Game that boots straight into a custom field** with its starting **beat, party, bag, and gear** all seeded from one entry `field.toml`. |
| [`items-equipment/`](items-equipment) | Exercises **every item/equipment lever** the kit ships — each a pure data patch on stock Memoria (no engine DLL). |
| [`world_hub/`](world_hub) | A playable **journey selector** field: pick a journey, optionally seed it, and warp in (World-Hub MVP scaffold). |
| [`boletta/`](boletta) | A **creature from scratch** — original mesh + rig + texture + animset (zero FF9 bytes) on a minted model id, placed as a talking NPC. In-game proven. |
| [`household/`](household) | A **living sim from one `[household]` block** — Bilba's five needs drift, she looks after herself or takes your orders, plus an optional workday and a toy shop. A novel field on stock Memoria; builds offline with placeholder art. |
| [`thirteenth-character/`](thirteenth-character) | **New playable characters** from `[[playable]]` blocks — Iviv (character id 12) and Steiniv (id 13), each with a custom battle command and custom abilities; one ability is scripted, so the build compiles a Scripts DLL. |
| [`continent-v1/`](continent-v1) | The **first custom continent** — a four-island archipelago of verbatim real donor landmasses fused into open ocean with one `world-fuse` layout (not a `field.toml`; needs the custom engine). In-game proven. |

Two more folders:

- [`toolkit-test/`](toolkit-test) is an **internal schema-harvest fixture, not runnable** — it is missing its
  camera and art (a maintainer script stages them).
- The repo root's [`examples/stolen-ember/`](../../examples/stolen-ember) is a **three-field story campaign**
  (forked rooms, beat-gated cutscenes, a rotating cast, a sealed door): **Campaign ▸ Open Campaign…**, or
  `lint-campaign` → `fetch-assets` → `build-all` → `deploy-campaign`.

For the complete capability list see [`docs/FEATURES.md`](../docs/FEATURES.md); for how the hard parts
work, [`docs/TECHNICAL.md`](../docs/TECHNICAL.md).
