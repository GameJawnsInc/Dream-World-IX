#!/usr/bin/env python3
"""Derive TWO-PC-CHECKS-S173.md from TWO-PC-CHECKS-S168.md (run once; the result is committed and edited by hand after).

The s168 sheet's Part A and Part B steps stand as they were (the engine's co-op behaviour did not change in s169-s173); what
changes is the install (the whole Memoria, not six DLLs), the world (reset on 2026-11-08: no Southern Ring, no ferry), the
fallback engine (none on this Memoria, so no version check), and a Part 0 re-run of what passed on the old Memoria.
Every replacement must match exactly once, so a drifted source stops the run instead of half-applying.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "TWO-PC-CHECKS-S168.md"
DST = HERE.parent / "TWO-PC-CHECKS-S173.md"


def cut(text, start, end, new, keep_end=True):
    """Replace from the start marker up to the end marker (kept when keep_end) with new."""
    assert text.count(start) == 1, f"start marker x{text.count(start)}: {start[:70]!r}"
    i = text.index(start)
    j = text.index(end, i + len(start))
    if not keep_end:
        j += len(end)
    return text[:i] + new + text[j:]


def sub(text, old, new):
    assert text.count(old) == 1, f"x{text.count(old)}: {old[:70]!r}"
    return text.replace(old, new)


INTRO = r"""# FF9 Co-op: laptop update package (<DATE>, s173 on Memoria v2026.11.09)

<!-- Packaging (delete this comment when done). build_package_s173.py fills every placeholder and removes this comment:
<DATE>, <YYYYMMDD>, <ENGINE_SHA16>, <ENGINE_SHA256>, <BENCH_SUMMARY>, <MEMORIA_FILES>, <WORLD_FILES>, <MOD_FILES>. -->

This package moves the laptop onto the engine the desktop runs now. It is bigger than every package before it, because the
desktop changed more than the engine:

- **The Memoria base moved.** On 2026-12-02 the desktop moved from the July 2025 Memoria to **Memoria v2026.11.09**, and every
  co-op patch was re-cut onto it. That move replaced Memoria's own files too (its data tables, scripts, shaders and plugins),
  not only the engine DLLs. So this time the laptop gets all of Memoria's files (<MEMORIA_FILES> of them), and a script does
  the backup and the copying. **Never mix the two:** an engine DLL from an older package on this Memoria, or this engine on the
  older Memoria, is the mismatch the desktop's own tools refuse.
- **The world map was reset** on 2026-11-08. The Southern Ring, the ferry and every earlier land edit are gone from the
  desktop's `FF9CustomMap-world`, which the World tab has rebuilt since (<WORLD_FILES> files now). The guest walks only when the
  two machines' world maps are the same, byte for byte, so the laptop takes the desktop's folder whole.

This session tests three things, on the new Memoria:

- **Part 0: what was already proven, again.** Pairing, doors, a conversation and a scene in Dali. All of it passed on two PCs
  on the old Memoria (s157-s164); nobody has played the new one on two machines.
- **Part A, s167: the guest walks the world map.** Benched on one PC, never yet run on two PCs.
- **Part B, s168: the guest's main menu, view only.** Benched on one PC, never yet run on two PCs.

The desktop hosts and the laptop is the guest. The order: step 0 (install on the laptop and check both machines, about 25
minutes), Part 0 (about 15 minutes), Part A with the guest's main menu never opened (about 20 minutes), then Part B (about an
hour). About two hours in all; the optional steps add more. A video of the guest's screen helps most.

**Engine in this package:** `Assembly-CSharp.dll` `<ENGINE_SHA16>...` (both arches; sha256 `<ENGINE_SHA256>`). It holds every
co-op patch through s168, unchanged in what it does, plus s169 (the re-cut onto the new Memoria), s170 (a bench tool), s171
and s172 (custom playable characters; they do nothing without one) and s173 (the engine names itself). The desktop already
runs this build.

**No older engine in this package.** The s168 package carried s167's engine for a version check and for telling an s167 fault
from an s168 one. There is no s167 build on this Memoria (the old DLL belongs to the old Memoria), so this package has no
version check and no fallback engine. The way back is the whole laptop as it was: the install script's `-Restore`.

**The four mod folders.** `FF9CustomMap-world`, `FF9CustomMap-schema`, `FF9CustomMap-msgs` and `FF9Coop` (<MOD_FILES> files in
all, listed with their SHA256s in `FOLDERS-MANIFEST.txt`). The install replaces all four whole: the world folder changed, and
the other three are probably the laptop's already, so replacing them costs nothing. As before, they are the desktop's folders
minus its tool backups (`*.bak-*`) and empty `.lock` files, which the game never reads.

**The version rule.** The co-op wire is still version 15, so this engine would still pair with an older one. Do not rely on
it: an older engine on the laptop now means an older Memoria under it. Both machines run this package.

**In the package:** `install-s173.ps1` (backs up, installs, checks; `-Restore` takes it all back), `check-s173.ps1` (the
read-only compare, as before), `memoria\` (Memoria's files as the desktop runs them, listed in `MEMORIA-MANIFEST.txt`) and
`mods\` (the four mod folders).

## What's new since the s168 package

- **Memoria v2026.11.09.** Upstream's own changes since the old base, among them sound, pacing, menus, summons and movies. No
  bench looked at those, and nobody has played this Memoria yet: note anything that looks or sounds different from before,
  co-op or not.
- **s169** re-cuts every patch onto the new Memoria (the compile fixes it needed). Nothing in co-op is meant to change.
- **s170** lets Claude's bench reload the world map in place. Nothing you will see.
- **s171 and s172:** a custom playable character stays on the bench through the story's party resets, and a story flag can
  put one on the bench or take it off. Nothing changes without such a character.
- **s173:** the engine carries a version stamp, and the Memoria launcher (its new copy is in this package) shows which Dream
  World IX engine is installed. Nothing in the game changes.
- **The world map reset** (above). The ferry went with it, so s167's ferry step (A10) and s168's (B29) are gone.

"""

PROVEN = r"""## What was proven, and where

- **On the old Memoria, s167**, on the desktop, on 2026-11-06, never on two PCs: one game against a simulated host (the walk on
  9011 and 9002, a short simulated stall, the entrance line and buzz, the minimap close and the quiet hint, the full map for a
  walker on 9010 and 9011, the words for the reasons the walk stops); two games on one PC (a 25-check run: the guest walked
  26 u on 9011 and the host's figure of it matched its steps, the host pulled the guest in from 538 u away, a host world battle
  returned the guest at its own spot, the entrance buzz answered at four kinds of entrance); 38 more launches with the walk
  switched off reproduced s166. Never run: two machines' fingerprints compared, a real network cut while the guest walks, the ~
  menu Release with the walk, the "Close the map" line, the hint on screen, the vehicle worlds and the quicksand.
- **On the old Memoria, s168**, on the desktop, on 2026-11-07/08: the engine's own offline checks of the menu, its seat and
  the walk; in game, 20 of 38 bench legs green, and the red ones traced to the bench's own driving and judging, its setup and
  one design point, none to the engine; a regression run of 62 legs, 58 green (of the 4 red, three need recordings only you can make and one is not reached by design).
- **On this build (the new Memoria), on the desktop:** <BENCH_SUMMARY>.
- **Never on two PCs:** all of s167 and s168, and anything at all on the new Memoria. The steps below are the first.

Two bench checks stay red by design. Each needs a recording only you can make on this build: s167's of you walking the world
map as the host, and one more for s168's menu. Claude will ask for them separately.

"""

INSTALL = r"""## Install on the laptop (close FF9 and the Memoria launcher on both machines first)

Unzip the package anywhere outside the FF9 folder (for example the Desktop). It holds one folder,
`FF9Coop-laptop-update-<YYYYMMDD>-s173`. The desktop has the same folder on its own Desktop. **Do not run the install on the
desktop:** it already runs this package; only the check runs there.

### Step 0: install on the laptop, then check both machines (before any test)

1. **Install on the laptop.** With FF9 and the Memoria launcher closed, open PowerShell in the folder that holds
   `install-s173.ps1` (Windows' Extract All can nest it one folder deeper; in Explorer, right-click an empty spot in that
   folder and choose Open in Terminal) and run:

   ```
   powershell -NoProfile -ExecutionPolicy Bypass -File .\install-s173.ps1
   ```

   If FF9 is not in the default Steam folder, name it:

   ```
   powershell -NoProfile -ExecutionPolicy Bypass -File .\install-s173.ps1 -Game "D:\SteamLibrary\steamapps\common\FINAL FANTASY IX"
   ```

   It takes a few minutes and prints four numbered stages:
   1. it checks the package itself, and stops with nothing changed if a file is damaged (unzip it again);
   2. it makes a backup folder on your Desktop, `FF9-backup-before-s173-<time>`, holding every Memoria file it will replace,
      the four mod folders as they were, `Memoria.ini` and a copy of your save folder;
   3. it replaces the four mod folders and copies Memoria's files over the FF9 folder;
   4. it checks every file it wrote.

   It ends with `INSTALLED and checked.` and prints the line that undoes it: keep that line (copy the window's text, or add
   ` > install-laptop.txt` at the end of the command). If a copy fails, it puts everything back by itself and ends with
   `NOT INSTALLED: the machine is as it was.`; if it says Windows refused a write, open PowerShell as administrator and run it
   again. It never changes `Memoria.ini`, `Settings.ini` or a save.

   **On the desktop**, copy its save folder,
   `%USERPROFILE%\AppData\LocalLow\SquareEnix\FINAL FANTASY IX\Steam\EncryptedSavedData` (paste that into Explorer's address
   bar), to its Desktop: it holds save 351.
2. **Run the check, on BOTH machines.** With FF9 closed, in the same folder:

   ```
   powershell -NoProfile -ExecutionPolicy Bypass -File .\check-s173.ps1
   ```

   (with `-Game "..."` as above if needed). It changes nothing. It prints `OK` or `DIFFERS` on each line, in four parts (0 the
   package itself, 1 Memoria's files and the engine, 2 the mod folders, 3 the mod folder list and world-map files in other mod
   folders), and ends with either `ALL OK: this machine matches the s173 package.` or
   `N check(s) DIFFER: fix those lines before playing (see the README, step 0).` In part 1 a line names the engine; on both
   machines it must read `engine in this install now: s173 on Memoria v2026.11.09 (the package)`.
   **Both machines must end with ALL OK.** Keep both outputs: run the command again with ` > check-laptop.txt` (or
   ` > check-desktop.txt`) at the end. What to do for each kind of `DIFFERS` line:
   - **0. the package itself:** the unzip or the copy damaged the package. Unzip it again; do not play until part 0 says OK.
     If the same line still says DIFFERS after a fresh unzip, send the output to Claude.
   - **1. Memoria's files or the engine:** on the laptop, run the install again. An engine line naming
     `s168 on the OLD Memoria` means the install did not run or did not land. On the desktop, stop and ask Claude: its install
     is shared with Claude's benches, so a difference there means something changed it after the package was made.
   - **2. a mod folder** (for example `DIFFERS  FF9CustomMap-world: N files, 0 missing, 3 differ, 0 extra`, with up to three
     `e.g.` lines naming files): on the laptop, run the install again. On the desktop, stop and ask Claude for a new package:
     its world changed after this one was made.
   - **3. world-map files in another mod folder** (for example `DIFFERS  FF9CustomMap: 2 world-map file(s)`, with up to three
     `e.g.` lines naming them): that folder makes this machine's world map differ from the other's. On the laptop, move those
     files into your backup folder, keeping their paths, and run the check again until the line says OK (the `e.g.` lines name
     at most three files, so the next run can name more); or send the output to Claude first. On the desktop, stop and ask
     Claude: a Claude session put them there. The first line of part 3 shows that machine's `[Mod] FolderNames`; the two
     machines may list their folders in a different order while part 3 says OK. If a line
     `FF9CustomMap-world is listed in [Mod] FolderNames` (or `-schema`, `-msgs`, `FF9Coop`) says DIFFERS, that folder is missing
     from the list: put it back in `[Mod] FolderNames` in `Memoria.ini` (compare with the desktop's line) and run the check
     again.
3. **No overworld edits on the desktop until the session.** The World tab's promotes, and any Claude session working on the
   overworld, write `FF9CustomMap-world`, and a single changed byte keeps the guest frozen. If you do edit, run the check on the
   desktop again before playing. Do not open the Memoria launcher between the check and the session either: it rewrites the
   `[Mod]` lines.
4. **The rest of `Memoria.ini`, unchanged from s168** (the new Memoria reads the same file, and the install kept the laptop's;
   check these on the laptop):
   - the guest keeps `[Netsync] FollowHost = 1`;
   - both machines use the same `[Cheats] SpeedFactor`, `[Graphics] FieldTPS` and `[Graphics] WorldTPS`. The desktop runs
     `SpeedFactor = 3`, `FieldTPS = 30` and `WorldTPS = 28`; WorldTPS's default is 20, so check the laptop's;
   - both use the same language (the fingerprint compares it) and the same voice-acting setting;
   - both keep the same `[Interface] FadeDuration` (the desktop's is 40): the menu's forced closes take longer with a longer fade.
5. **Saves made on the old world map.** A save standing on world land from before the reset loads to a black screen. If you
   made the s168 package's world-map save (its step 0, item 7), it is one of those: do not load it. The laptop's main save
   (it paired on field 250 last time) is fine.
6. **The laptop's first start, alone.** Set `[Netsync] Enabled = 0` in the laptop's `Memoria.ini`, start the game, Load its
   main save, walk a few screens, open the main menu, and fight a battle if one is near. Nobody has played this Memoria yet:
   note anything that looks or sounds different from before. Quit (Alt+F4, Yes) without saving, copy its `Memoria.log` aside
   as `Memoria-laptop-first.log`, and set `Enabled = 1` again (unless item 7 follows now).
7. **Optional, for B20 only:** with co-op still off on the laptop (`[Netsync] Enabled = 0`), load the laptop's main save, walk
   out onto the world map and save there with Alt+F5 into an EMPTY slot, never over the main save. Note which world map it is
   (the ~ menu's Go tab, Vehicle section, shows the world state). 9011 is best, but any world map works for B20. If a battle
   happened on the way, write down that save's gil and the lead's level too. Set `Enabled = 1` again after.
   From now on Continue opens that world map, so for the rest of step 0, Part 0 and Part A the laptop always starts with Load
   and picks its main save, never Continue. (Continue is right again only after a pairing, as in B33.)

"""

PART0 = r"""## Part 0: what passed on the old Memoria, again (never open the guest's menu)

All of this passed on two PCs before the move (s157-s164), and none of it was meant to change, so a difference here is the new
Memoria's. Both games at 1x for all of Part 0: boosters off. The guest presses nothing unless a step says so.

**R1. Pair and join.** The host stands in the inn (351). The guest loads its own save and pairs (step 0 "in the game",
item 3).
- **Guest screen:** a fade, then the inn, with the host's figure; the guest walks on its own copy.
- **Host screen:** the guest's figure appears.
- **Guest log:** the pairing autosave line, then the join's summary, `[NetSync] swap #1 to field 351 (from F) closed by ...`.
- **Now do step 0 "in the game", items 4, 5, 8 and 9** (the save listing, the wire lines, WorldTPS, the mods line).
- **Red tells:** no pairing after 30 s; the guest stays on its own field; a `field swap fault` line or any `|E|` line in either
  log.

**R2. Doors (s164's check 1).** The host walks through a few ordinary doors and screen edges in Dali. Stay inside the village:
do not go out to the Dali field (450) until A1.
- **Guest screen:** a short fade to black, and the guest's game arrives about half a second after the host's.
- **Host screen:** the guest's figure shows up about half a second after you arrive.
- **Guest log, per door:** `follow fade: to field N -- fast: the screen reads visible (sub); fading to black in 12 ticks; ...`,
  then `follow fade: field N due after ~400 ms / 12 ticks -- the screen reads black, one dialogue pass later`, and later the
  summary `swap #K to field N (from M) closed by ...: via the follow; ... commit +3xx-4xx, landed +6xx-8xx ...`.
- **Red tells:** the guest left behind on the old field; a `fast:` start whose due line reads
  `the 0.9 s fallback: the fade never read black (...)` at an ordinary door; most doors landing far later than s164's
  (`landed +` well above 1000).

**R3. A conversation and a scene: the inn rest (s164's check 2).** Back in the inn (351), the host warps to 359: **~**, the
**Go** tab, **Warp to field** 359 with Entrance and Scenario left blank (blank keeps this save's story; do not type 0 and do not
use **Reset all flags + reload**), then **Go**. On 359 a box reading `Error Env Play() Slot=0` opens first on both screens: it
is the stock script's own line, not a fault, so page it like any line. 359's scene then runs into the innkeeper's desk scene on
351, and the desk scene ends in the rest: one fade from 351 into 352's night scene. The host only pages the lines.
- **Guest screen:** every line opens on the guest too and closes as the host pages it; none closes by itself first. At the
  rest the scene's own fade runs straight on to black, then one load into 352.
- **Guest log:** `follow fade: to field 352 -- fast: the screen reads heading (sub) (N ticks left); joining its own fade (no
  re-init); ...` (or `reads black`), then `own Field(352) passes on field 351 -- the host's announced field (...); my follow's
  fade becomes this commit (one load)`.
- **Known, not red:** 359 loading again on the guest before it follows into the desk scene (`bounced to a reload of 359`); the
  guest's character standing in Zidane's place for a moment after it lands on 352.
- **Red tells:** a line closed on the guest before the host closed it (`auto-closed` in the guest log); the guest stuck on a
  line the host has closed; 352 loaded twice; a 351 bounce whose `swap #K to field 352 (from 351)` line ends `(seen); follows
  N, bounces 1, ...`.
- **Then:** once the night scene is over and the host has control again, Part A starts from there.

"""


def main() -> int:
    t = SRC.read_text(encoding="utf-8")
    t = cut(t, "# FF9 Co-op: laptop update package", "## What's new (s167: the guest walks)", INTRO)
    t = sub(t, "(the Disc 1 world maps with no vehicle; 9011 is the kit's world, with the Southern Ring)",
            "(the Disc 1 world maps with no vehicle; 9011 is the one Dali opens onto)")
    t = cut(t, "## What was proven, and where", "## Install on the laptop", PROVEN)
    t = cut(t, "## Install on the laptop (close FF9", "### Step 0, in the game: your own values", INSTALL)
    t = sub(t, """   (with Load, its main save, if you made item 7's world-map save). With no host online""",
            """   (with Load, its main save, if you made item 7's world-map save; do item 1 after step 0's item 6, or with it). With no
   host online""")
    t = sub(t, """2. **The host.** Start the desktop's game, load save 351 (Dali, the morning after the inn rest), walk out onto world map 9011
   and stand still. (The host writes its own values down later, just before Part B.)""",
            """2. **The host.** Start the desktop's game, load save 351 (Dali, the morning after the inn rest) and stand still in the inn
   (351): Part 0 starts there. (The host writes its own values down later, just before Part B.)""")
    t = sub(t, """   save): it pairs on its own field as usual (last time field 250)
   and follows the host out. That is A1: go on there, and come back here for items 4 to 9 as you go.""",
            """   save): it pairs on its own field as usual (last time field 250) and joins the host on 351. That is R1: go on there, and
   come back here for items 4 to 9 as you go (items 6 and 7, the fingerprint, wait for A1).""")
    t = sub(t, "   `the partner's co-op build lacks my` (until the version check, where one is expected).",
            "   `the partner's co-op build lacks my`.")
    t = sub(t, """**The same route as in s166 and s167:** the desktop loads its save (351, Dali, the morning after the inn rest) and walks out onto
the world map (9011); the laptop loads its own save and pairs on its own field.""",
            """**The route:** the desktop loads its save (351, Dali, the morning after the inn rest) and stays in Dali for Part 0; the laptop
loads its own save, pairs and joins it there. Then the host walks out onto the world map (9011) for Part A.""")
    t = sub(t, """1. **Part A, on the world map:** A1 to A9 (A10 optional). **Never press the guest's Menu button in Part A.**""",
            """1. **Part 0, in Dali:** R1 to R3.
2. **Part A, on the world map:** A1 to A9. **Never press the guest's Menu button in Part 0 or Part A.**""")
    t = sub(t, "2. **The host walks into Dali** and writes down", "3. **The host walks into Dali** and writes down")
    t = sub(t, "3. **Part B on a field:**", "4. **Part B on a field:**")
    t = sub(t, "4. **Part B on the world map:** B26 with B30, B27, B22, B28, B29 (optional), B12, then B11 back into a location.",
            "5. **Part B on the world map:** B26 with B30, B27, B22, B28, B12, then B11 back into a location.")
    t = sub(t, "5. **Late steps, each one disturbs the session:**", "6. **Late steps, each one disturbs the session:**")
    t = sub(t, """6. **Optional, if there is time:** B32 and B33, then the extras that need other saves (A11 to A13, B31).
7. **The version check, last:** A14 with B19 (B25 optional).

Each step keeps its name: A for an s167 step (A1 is s167's step 1), B for an s168 step.""",
            """7. **Optional, if there is time:** B32 and B33, then the extras that need other saves (A11 to A13, B31).

Each step keeps its name: R for a Part 0 step, A for an s167 step (A1 is s167's step 1), B for an s168 step. There is no
version check (A14, B19, B25): no older engine exists on this Memoria.""")
    t = sub(t, "## Part A: the s167 steps (the guest walks; never open the guest's menu)",
            PART0 + "## Part A: the s167 steps (the guest walks; never open the guest's menu)")
    t = sub(t, """**A1. Pair and follow out (s167 step 1, as in s166).** The host loads its save, walks out onto the world map (9011) and stands
still. Then the guest loads its own save and pairs as usual, on its own field.""",
            """**A1. Follow out (s167 step 1, as in s165).** From the end of Part 0, the host walks out of Dali onto the world map (9011) and
stands still. The guest, paired since R1, follows it out.""")
    t = sub(t, """- **Guest log:** s166's step-1 lines (the pairing autosave, the follow-out's start, commit and landing, ARMED, the ghost's
  two lines), then""",
            """- **Guest log:** s166's step-1 lines (the follow-out's start, commit and landing, ARMED, the ghost's two lines), then""")
    t = sub(t, "- **Now do step 0 \"in the game\", items 4 to 9:** the save listing, the wire lines, and compare the fingerprint lines.",
            "- **Now do step 0 \"in the game\", items 6 and 7:** compare the fingerprint lines.")
    t = sub(t, """Confirm there, then once more. If a Southern Ring entrance, the boat or the ferryman is within reach, try one of those too
(optional).""", "Confirm there, then once more.")
    t = sub(t, """  (`kit_cell: reader entry 0`, `boat: reader entry 15, place 169` or `ferryman: reader entry 16, place 100` at the Southern
  Ring's; at the boat plate it may instead read `location: reader entry 1, place 69`, the same press read by another
  entry). The older line""", "  The older line")
    t = sub(t, "  exposed to s168. If it fails, it is the first to bisect (see \"If a step fails\").",
            "  exposed to s168. If it fails, note it carefully (see \"If a step fails\").")
    t = cut(t, "**A10 (optional). The ferry, kit 9011 (s167 step 10).**", "A11 to A13 need other saves", "")
    t = sub(t, """A11 to A13 need other saves: they are near the end, under "Optional extras with other saves". A14 is the version check, last.""",
            """A11 to A13 need other saves: they are near the end, under "Optional extras with other saves".""")
    t = sub(t, """- **Then:** the host gets off Choco and stands on foot before the next step (B29's ferry and B12's random battle need it on
  foot).""", """- **Then:** the host gets off Choco and stands on foot before the next step (B12's random battle needs it on foot).""")
    t = cut(t, "**B29 (optional). The ferry.**", "**B12. A host battle.**", "")
    t = sub(t, "On these the guest may press Menu (Part A's rule was for A1 to A10).",
            "On these the guest may press Menu (Part A's rule was for A1 to A9).")
    t = sub(t, "- **The kit HUD-strip field.** It is not on this route.",
            """- **The kit HUD-strip field.** It is not on this route.
- **The version check (A14, B19, B25).** It needs an older engine on this Memoria, and there is none.
- **The ferry (A10, B29).** It went with the world map reset.""")
    t = cut(t, "## The version check (last): the laptop on s167", "## If a step fails: s167 or s168?", "")
    t = cut(t, "## If a step fails: s167 or s168?", "7. **What to note for each failure:**", r"""## If a step fails

s167 is the walk, the entrance refusal, the full map, the minimap close, the rejoin, the world battle, the link cut, the
fingerprint and the Release. s168 adds only the guest's main menu (the Menu press, the copy, the refusals, the forced closes,
the chip), plus the menu data riding every host frame. The wire is 15 for both. There is no older engine to swap in on this
Memoria, so a failure is told apart by what was on screen and in the logs.

1. **Name the step and note the clock time.** Was the guest's menu ever opened since that game started?
2. **A Part 0 failure** is the new Memoria's, or the move's: all of it passed on the old one. Redo the step once, and send both
   logs. Claude compares the old and the new Memoria on its own bench; nothing more is needed from you.
3. **A walk, fingerprint, entrance, full map, minimap, rejoin, link cut or Release fault with the menu never opened** is s167's,
   or the extra traffic's. Check both logs: are the `world fingerprint` digests equal, and what does the last
   `world walk FROZEN (WHY)` line say? Redo the step once.
4. **If the menu was opened or closed just before the failure,** or the failing line contains `guest menu`, `menu closed` or
   `main menu (`, treat it as s168's.
5. **To separate them, redo the step with no menu on either machine.** If it still fails, it is s167's (or an install or
   line-up problem: run the check again). If it passes, it is s168's.
6. **Run the check again on both machines** (it only reads) and confirm both wire lines show `caps 0x000B`. `0x0003` means that
   machine runs s167 and the guest's menu is off; `0x0001` means s166 and the walk is off too. On this package either means the
   install did not land.
""")
    t = sub(t, "7. **What to note for each failure:**", "7. **What to note for each failure:**")
    t = sub(t, "8. **The ferry.** Should a host world-map scene close the menu? It does not today.",
            "8. **A world-map scene.** Should a host world-map scene close the menu? It does not today (none is on this route now).")
    t = sub(t, "- **A world-map scene does not close the menu** (B29): only a host scene on your own field does.",
            "- **A world-map scene does not close the menu:** only a host scene on your own field does.")
    t = re.sub(r"- \*\*The ferry:\*\* after the host's ferry voyage on 9011.*?(?=\n- |\n\n|\n#)", "", t, count=1, flags=re.S)
    assert "ferry voyage on 9011" not in t
    t = sub(t, """- **DLL changes.** On the laptop, change DLLs only from the package or the step-0 backup. On the desktop, only from the package
  folder or through `restore_memoria_dll.py`, always with FF9 closed, and run the check after each change.""",
            """- **Engine and Memoria changes.** On the laptop, change the FF9 folder only with the install script (or its `-Restore`). On
  the desktop, only through Claude's tools. Always with FF9 closed, and run the check after each change.""")
    t = sub(t, """  `Memoria-laptop.log`. Copy each one before starting that game again; add `-skew`, `-s168`, `-s167bisect`, `-b25`,
  `-before-B20`,""", """  `Memoria-laptop.log`. Copy each one before starting that game again; add `-first`, `-before-B20`,""")
    t = sub(t, """- Both machines' `check-s168.ps1` output (`check-desktop.txt`, `check-laptop.txt`), `check-laptop-s167.txt` from the version
  check, `check-desktop-s167.txt` if B25 ran, and `check-laptop-before.txt` if step 0 took it.""",
            """- Both machines' `check-s173.ps1` output (`check-desktop.txt`, `check-laptop.txt`) and the laptop's install output
  (`install-laptop.txt`, or the window's text).
- What the laptop's first start (step 0, item 6) looked and sounded like, and anything different from before.""")
    t = sub(t, "- A result for each step, A and B.", "- A result for each step, R, A and B.")
    t = cut(t, "## Going back to s167 or s166", "Still open from s166, no test needed:", r"""## Going back

- **The laptop:** with FF9 closed, run the line the install printed, from the package folder:

  ```
  powershell -NoProfile -ExecutionPolicy Bypass -File .\install-s173.ps1 -Restore "<the backup folder on your Desktop>"
  ```

  It puts back every file the install replaced, removes the ones it added, and puts the four mod folders back as they were.
  `Memoria.ini` and the saves were never changed. That returns the laptop to the s168 package on the old Memoria (the check
  then names `s168 on the OLD Memoria`).
- **The desktop** is not changed by this package. Moving it back to the old Memoria is Claude's job
  (`tools/deploy_memoria_full.py restore`), and only together with the laptop.

""")
    assert t.count("Southern Ring") == 1, "the Southern Ring may be named once: in the intro, as gone"
    left = [w for w in ("dlls-s167", "s167 (the fallback)", "check-s168", "S168_BENCH", "S167_SNAPSHOT",
                        "B29", "A10", "A14", "B19", "B25")
            if w in t and not (w in ("A14", "B19", "B25", "A10", "B29") and "(A14, B19, B25)" in t)]
    # the five step names may appear only in the two "gone, and why" lines
    for w in ("A14", "B19", "B25"):
        assert t.count(w) == 2, (w, t.count(w))
    for w in ("A10", "B29"):
        assert t.count(w) == 2, (w, t.count(w))
    if left:
        raise SystemExit(f"left in the sheet: {left}")
    DST.write_text(t, encoding="utf-8", newline="\n")
    print(f"wrote {DST} ({len(t.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
