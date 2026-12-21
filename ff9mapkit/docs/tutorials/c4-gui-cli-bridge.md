# C4 — The GUI ↔ CLI bridge

```toml
[tutorial]
track = "C"
step = 4
builds_on = ["c1-cli-fork-edit-deploy"]
goal = "Find the command behind each main Workspace action, using the Output console."
requires = ["game", "gui", "assets"]

[[tutorial.ui]]
label = "Import field"
widget = "import_field.import_btn"

[[tutorial.ui]]
label = "Point New Game here"
widget = "build_deploy.set_ng"
```

The Workspace and the command line run the same code on the same files. The Workspace is easier for
browsing and placing things. The terminal is easier for repeated work and scripts. This page shows
which command matches each Workspace action.

**Starting from:** C1's fork, open in the Workspace. Any field project works.

## 1. The console is the reference

When the Workspace forks, builds or deploys, it runs a command and shows it in the **Output** console.
Each job starts with a line giving the time and the job's name. The next line, starting with `$`, is
the command. **Check** is different: it runs inside the app and writes to the **Problems** panel.

Press **Ctrl+F** to search the log. The **Jobs** menu lists past jobs, newest first. Picking one
selects its output, so the Copy button copies only that job.

Try it once. On **Play ▸ Build & Deploy**, pick **Test slot** and press **Build / Deploy**. Read the
`$` line in the Output console. On a repo checkout it runs `tools\deploy_field.py`, which is the same
deploy as `ff9mapkit deploy`. Then ask for the same deploy in the terminal as a dry run:

```powershell
ff9mapkit deploy myroom\MYROOM.field.toml --id 4003
```

**What you should see:** a plan for the same deploy, with slot 4003, the name `TESTROOM` and the same
mod folder. Nothing is written.

## 2. The mapping

The main actions. "Deploy page" means **Play ▸ Build & Deploy**:

| Workspace action | CLI |
|---|---|
| Fields ▸ Import → **Import field** | `ff9mapkit import <donor> --out <dir> --verbatim` |
| Editor forms + **Ctrl-S** | editing the `field.toml` directly ([C2](c2-field-toml-by-hand.md)) |
| **Check logic** (Deploy page), or **Check** on the toolbar with a single field open | `ff9mapkit lint <field.toml>`. The toolbar's **Lint** button runs this command and shows it in Output |
| Deploy page → **Test slot** + **Build / Deploy** | `ff9mapkit deploy <field.toml> --id <N> --apply` |
| Deploy page → **Deploy at its own id** | `ff9mapkit deploy <field.toml> --id <its id> --name <its name> --apply` |
| Deploy page → **In-place on the real field** | `ff9mapkit deploy <fork.field.toml> --id <donor id> --name <its name> --text-block <donor's block> --apply` |
| Deploy page → **Install to game** | `ff9mapkit build <field.toml> --out <game>\FF9CustomMap --mod-name FF9CustomMap --preserve-existing`. The Workspace backs up the folder first; the command does not |
| Deploy page → **Point New Game here** | `ff9mapkit newgame <id>` |
| Campaign deploy | `ff9mapkit deploy-campaign <campaign.toml> --apply`. Add `--no-warp` to match an unticked **Wire New Game entry (experimental)** |
| Journey deploy | `ff9mapkit deploy-journey <journeys.toml> --apply`. Add `--newgame hub` or `--newgame entry` to change New Game |
| Form editor outside the Workspace | `ff9mapkit edit <field.toml>` |

Try these on C1's fork:

```powershell
ff9mapkit lint myroom\MYROOM.field.toml
ff9mapkit deploy myroom\MYROOM.field.toml --id 30001
ff9mapkit deploy myroom\MYROOM.field.toml --id 30001 --apply
```

The first `deploy` only prints the plan. The second one, with `--apply`, writes it. For all the
options of a command, run `ff9mapkit <command> -h`.

## 3. Round-tripping is safe

Both edit the same files, so you can switch between them. For example, fork in the terminal, drag the
NPC into place on the room drawn beside its form in the Workspace, then deploy from a script. If you
change a file outside the Workspace, reopen it there to see the change.

This is the last page of Track C.

## Where to next

- More features: [the tutorials index](README.md) lists the how-tos and what each one needs.
- Every command: the CLI reference ([CLI.md](../CLI.md#command-reference) in the repo,
  `reference/cli/` on the site).
- Slots, reverts and when to relaunch: [C3](c3-deploy-automation.md).
