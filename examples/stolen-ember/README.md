# The Stolen Ember — a three-field story campaign

A hand-authored campaign of three forked real rooms that tells one short story through the kit's narrative
vocabulary: an entry seed and narration, beat-gated cutscenes that advance the story, a cast that rotates
with the beat, a door that stays sealed until a flag opens it, and a save point.

| Member | Id | Forked from | Its part in the story |
|---|---|---|---|
| `HEARTH` | 30100 | the Lindblum inn (field 553) | The entry. The innkeeper tells you the Ember was stolen (beat 100 → 200); later a pilgrim stands in his place for the epilogue (300 → 400). |
| `TRAIL` | 30101 | the Evil Forest path (field 254) | The chapel door is sealed, with a message, until beat 200. |
| `CHAPEL` | 30102 | the Lindblum church (field 557) | The guardian hands over the Ember (200 → 300); a save point by the altar. |

The opening takes **two visits** to the inn: a cutscene's beat gate is checked when the field loads, and the
entry seed sets beat 100 only after the narration. Walk out to the trail, try the sealed chapel door, come
back, and the innkeeper approaches. The full arc is in the header comment of
[`campaign.toml`](campaign.toml).

## Open it in the Workspace

**Campaign ▸ Open Campaign…** and pick `campaign.toml`. Run `fetch-assets` (below) first so the members
have their cameras and walkmeshes. A bundled example is read-only, so to edit it, copy the folder to one of
your own first. To install it: **Play ▸ Build & Deploy**, pick **Deploy to game (reversible)**, and press
**Build / Deploy campaign** (F9).

## From the command line

From the repo root, in this order:

```sh
ff9mapkit lint-campaign   examples/stolen-ember/campaign.toml   # check the campaign: members, doors, flags
ff9mapkit fetch-assets    examples/stolen-ember/campaign.toml   # pull each member's room data from YOUR install
ff9mapkit build-all       examples/stolen-ember/campaign.toml   # compile every member to examples/stolen-ember/dist/
ff9mapkit deploy-campaign examples/stolen-ember/campaign.toml   # dry run: prints the plan, touches nothing
ff9mapkit deploy-campaign examples/stolen-ember/campaign.toml --apply
```

- **`fetch-assets`** writes the game-derived files each fork needs (`camera.bgx`, `walkmesh.bgi`,
  `background.png`/`atlas.png`, `mapconfig.bytes`, object `.bin` files) beside each member's toml. The repo
  ships none of them; they are gitignored, and the authored tomls are not touched.
- **`deploy-campaign`** installs the campaign into its own mod folder, **`FF9CustomMap-story`** (the
  campaign's `mod_folder`), replacing that folder wholesale. It also **points New Game at `HEARTH`**
  (pass `--no-warp` to skip that; the New Game override is single-owner, so this replaces whatever New Game
  pointed at before), and it **promotes the entry field's start-state CSVs** to your highest-priority mod
  folder (`--no-promote-csv` to skip). It writes a revert script and prints its path.

`FF9CustomMap-story` must be in `Memoria.ini [Mod] FolderNames`, or the game never reads its
registrations. Deploy does not edit `Memoria.ini`; Memoria normally picks a new folder up on launch. If it
does not, add it to `FolderNames` **and** `[Mod] Priorities` in the same order, with the game and launcher
closed (the launcher rewrites `FolderNames` from `Priorities`).

## Play it

Relaunch once (a new folder and new ids register only on a fresh launch), then start a **New Game**, or
use the debug menu: **~ → Warp to field → 30100**. The members are forked fields, so they need the Dream
World IX engine bundle.

For the whole workflow — fork a region into a campaign, edit it, deploy it — see
[tutorial 04](../../ff9mapkit/docs/tutorials/04-campaign.md).
