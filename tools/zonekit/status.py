"""How far each room of a zone is, worked out from its files.

Nobody has to keep this up to date, and it cannot disagree with the rooms. (Highgale's README, SCRIPT.md and stronger-pass
notes each kept a status of their own, and by the end of its art passes all three were behind.)

    plan        blockout/plans/<key>.py
    blockout    blockout/scenes/<key>.py, and a plate in the room's folder
    art         artpass/<key>.py: the room has an art scene
    leader      the [player] model of its logic file
    people, look-ats, scenes
                how many [[npc]], [[event]] and [[cutscene]] rows the logic file has. A scene of story.toml counts as wired when
                a comment at its [[cutscene]] names it with its title (``# S05 "The first gust"``), Highgale's habit
    in game     whether the id is registered in an installed mod folder

Under the table: how the rooms hang together, counted like the game's own places in the skill's stock-zones.md; what is
left; and the commits for this zone that stand on some branch and not in this checkout. (Two answers to the owner's notes
on the village's boss were built on 2026-12-08 and never merged; the village's own documents still call them open.)
Of the script it follows the scenes only: how many optional scenes, talks and changed lines there are is said, not how many
of them are wired.
"""
from __future__ import annotations

import re
import subprocess

from . import checks as C
from . import registry as R


def _story(zone):
    """(the story.toml, why it cannot be read)."""
    try:
        return C.story_of(zone) or {}, None
    except R.ZoneError as e:
        return {}, str(e)


def story_scenes(zone):
    """room name -> the ids of the story.toml scenes that play there, in order."""
    out = {}
    for scene in _story(zone)[0].get("scene", []):
        for part in scene.get("part", []):
            if part.get("room") and scene.get("id") not in out.setdefault(part["room"], []):
                out[part["room"]].append(scene["id"])
    return out


def _wired(text, ids):
    """The scene ids that the comments right above a [[cutscene]] table, or inside it, name with their titles. A bare id there is
    only spoken of ("her part of S15 is not staged yet")."""
    said, block, inside = [], [], False
    for line in text.splitlines():
        bare = line.strip()
        if bare.startswith("["):
            inside = bare.startswith("[[cutscene]]")
            said += block if inside else []
            block = []
        elif not bare:
            block = []
        elif bare.startswith("#"):
            block.append(bare)
        elif inside:
            said, block = said + block, []                      # comments between two lines of the table belong to it
    got = set(re.findall(r'\b(S\d\d[a-z]?)\s+"', " ".join(said)))
    return [i for i in ids if i in got]


def rows(zone, live=None):
    """One dict a room."""
    scenes = story_scenes(zone)
    for key, r in zone.rooms.items():
        name, fid = r["name"], r["id"]
        folder, toml = zone.dir / name, zone.file(key, "toml")
        raw = C._toml(toml)
        want = scenes.get(name, [])
        wired = _wired(toml.read_text(encoding="utf-8", errors="replace"), want) if toml.is_file() else []
        yield dict(key=key, id=fid, name=name, camera=r.get("camera", ""), later=bool(r.get("state_of")), plan=zone.file(key, "plan").is_file(),
                   blockout=zone.file(key, "scene").is_file() and (folder / "art" / "plate.png").is_file(),
                   art=zone.file(key, "art_scene").is_file(), toml=toml.is_file(),
                   leader=(raw.get("player") or {}).get("model"), people=len(raw.get("npc", [])), looks=len(raw.get("event", [])),
                   save=bool(raw.get("savepoint")), scenes=want, wired=wired, cutscenes=len(raw.get("cutscene", [])),
                   live=None if live is None else any(theirs.upper() == name.upper() for _folder, theirs in live.get(fid, ())))


def elsewhere(zone, most=8):
    """(commit, day, branch, subject) of the zone's commits that this checkout lacks, newest first. Another session may keep its work on
    no branch at all, only in its own worktree: that is said, for such commits go when the worktree does."""
    def git(*args):
        try:
            r = subprocess.run(["git", "-C", str(zone.dir), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return r.stdout.splitlines() if r.returncode == 0 else None
    loose = {}                                                  # head -> folder of each worktree that stands on no branch
    for block in "\n".join(git("worktree", "list", "--porcelain") or []).split("\n\n"):
        row = dict(line.partition(" ")[::2] for line in block.splitlines())
        if "detached" in row and row.get("HEAD"):
            loose[row["HEAD"]] = row["worktree"].replace("\\", "/").rsplit("/", 1)[-1]
    out, every = [], ("--branches", "--remotes")                # a cloud session's branch is a remote one
    for line in git("log", *every, *loose, "--not", "HEAD", "--no-merges", f"--max-count={3 * most}", "--format=%h%x09%ad%x09%s", "--date=short", "--", ".") or []:
        sha, day, subject = line.split("\t", 2)
        on = git("branch", "-a", "--contains", sha, "--format=%(refname:short)")
        if any(subject == s for _sha, _day, _where, s in out) or git("log", "HEAD", "--max-count=1", "--fixed-strings", f"--grep={subject}", "--format=%h") or (
                not on and git("log", *every, "--max-count=1", "--fixed-strings", f"--grep={subject}", "--format=%h")):
            continue                                            # the same work, carried over as a commit of its own
        where = on[0] if on else next((f"NO BRANCH, only the worktree {name}" for head, name in loose.items() if git("merge-base", "--is-ancestor", sha, head) is not None), "?")
        out.append((sha, day, where, subject))
    return out[:most]


def table(zone, live=None):
    """The status as text: the rooms, then what is left."""
    got = list(rows(zone, live))
    yn = {True: "yes", False: "-", None: "?"}
    head = ("room", "id", "camera", "plan", "blockout", "art", "leader", "people", "look-ats", "save", "scenes", "in game")
    body = [(r["key"] + (" (later)" if r["later"] else ""), str(r["id"]), r["camera"], yn[r["plan"]], yn[r["blockout"]], yn[r["art"]],
             str(r["leader"] or "-").replace("GEO_MAIN_", ""), str(r["people"]), str(r["looks"]), yn[r["save"]],
             f"{len(r['wired'])} of {len(r['scenes'])}" if r["scenes"] else "-", yn[r["live"]]) for r in got]
    wide = [max(len(str(row[i])) for row in [head, *body]) for i in range(len(head))]
    out = [f"{zone.title}: {len(zone.rooms) - len(zone.states)} rooms" + (f" and {len(zone.states)} later states" if zone.states else "") +
           f" ({zone.slug}, from {zone.source})"]
    out += ["  " + "  ".join(str(c).ljust(w) for c, w in zip(row, wide)).rstrip() for row in [head, *body]]
    left = [("no plan yet", [r["key"] for r in got if not r["plan"] and not r["later"]]),
            ("no blockout yet", [r["key"] for r in got if r["plan"] and not r["blockout"]]),
            ("no art pass yet", [r["key"] for r in got if r["blockout"] and not r["art"]]),
            ("later states not built", [r["key"] for r in got if r["later"] and not r["toml"]]),
            ("scenes not wired", [f"{s} ({r['key']})" for r in got for s in r["scenes"] if s not in r["wired"]]),
            ("not registered in the game", [r["key"] for r in got if r["live"] is False and r["toml"]])]
    s, (story, why) = R.shape(zone), _story(zone)
    out += ["", f"  as stock-zones.md counts: {s['rooms']} rooms; ways out {s['ways']:g}, {s['most']}; rings {s['rings']}; across {s['across']}", ""]
    out += [f"  {what}: {', '.join(who)}" for what, who in left if who]
    more = [f"{len(story.get(table, []))} {what}" for table, what in (("ate", "optional scenes"), ("talk", "talks"), ("line_change", "changed lines"),
                                                                    ("examine_change", "changed look-ats")) if story.get(table)]
    out += [f"  in story.toml besides, wired or not (look in the rooms' files): {', '.join(more)}"] if more else []
    out += [f"  story.toml cannot be read: {why}"] if why else []
    away = elsewhere(zone)
    if away:
        out += ["", "  on other branches only (look before you build it again, or deploy over it):"]
        out += [f"    {sha}  {day}  {branch}: {subject if len(subject) < 100 else subject[:97] + '...'}" for sha, day, branch, subject in away]
    return "\n".join(out)
