"""What becomes of a player's save when a hub grows, or meets another one, for ../ARCHITECTURE.md.

    python studies/journey-hub-review/probes/hub_growth.py             # everything, less than a minute
    python studies/journey-hub-review/probes/hub_growth.py update      # one part

The numbers that a save depends on: room, chests, moves, grows, update, event, clone. The player: wipe, foreign, authors,
cards, apart. What the hub can say and check: finished, unsaid. What a story brings along: battle.

Every part builds small hubs in a temporary folder with the kit's own code and prints what it measured. No FF9 install is
needed, only pytest: tests/_playthrough.py stands in for the pieces of the game that a build takes from it, and plays the
built scripts. Nothing here judges; it counts.
"""
from __future__ import annotations

import copy
import functools
import io
import os
import random
import shutil
import sys
import tempfile
import time
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

KIT = Path(__file__).resolve().parents[3] / "ff9mapkit"
sys.path.insert(0, str(KIT))
os.environ["HOME"] = os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="hub-growth-home-")     # never the user's own

import pytest                                                                                       # noqa: E402

from ff9mapkit import build, campaign, deploy, flags, home, journey, pack, stamp                    # noqa: E402
from ff9mapkit import hub as _hub                                                                   # noqa: E402
from ff9mapkit.deploystack import blocks_at, parse_folder_names                                     # noqa: E402
from ff9mapkit.eb import EbScript, disasm                                                           # noqa: E402
from tests import _playthrough                                                                      # noqa: E402
from tests.test_home_hub import HUB_ID, _camera, _own_hub                                           # noqa: E402
from tests.test_startcard import BODY                                                               # noqa: E402

PARTY = ("vivi", "freya", "steiner", "garnet", "eiko")


# ---------------------------------------------------------------- hubs to measure
def put(path: Path, text: str) -> None:
    """Write a file if it says something else, so that the kit's cache can keep the ones that stay."""
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")


def hub(root: Path, stories, *, per=64, start=4600, step=100, extra=None, rows="", menu=None, cards=None,
        hub_id=HUB_ID) -> Path:
    """A journeys.toml with ``stories`` = [(folder, how many rooms)], each of one campaign with ``per`` flags a room.
    ``extra`` = {room: more of its field.toml}, ``cards`` = {folder: more of its start card}."""
    root.mkdir(parents=True, exist_ok=True)
    journeys = ""
    for k, (name, rooms) in enumerate(stories):
        text = (f'[campaign]\nname = "{name}"\nmod_folder = "FF9CustomMap-{name}"\nid_base = {start + step * k}\n'
                f'flags_per_field = {per}\nentry_field = "{name.upper()}0"\n\n'
                f'[journey]\nname = "{name.title()}"\nparty = ["{PARTY[k % 5]}"]\nscenario = {1000 + k}\n'
                f'{(cards or {}).get(name, "")}')
        for r in range(rooms):
            room, fid = f"{name.upper()}{r}", start + step * k + r
            text += (f'\n[[field]]\nname = "{room}"\nid = {fid}\nsource = 0\nmode = "editable"\n'
                     f'toml = "{room}/{room}.field.toml"\n')
            (root / name / room).mkdir(parents=True, exist_ok=True)
            put(root / name / room / f"{room}.field.toml",
                f'[field]\nid = {fid}\nname = "{room}"\narea = 11\n\n{BODY}{(extra or {}).get(room, "")}')
        (root / name / "campaign.toml").write_text(text, encoding="utf-8")
        journeys += f'[[journey]]\ncampaigns = ["{name}"]\n\n'
    path, own = _own_hub(root, rows or journeys, **({"extra": menu} if menu else {})), root / "HOME" / "HOME.field.toml"
    own.write_text(own.read_text(encoding="utf-8").replace(f"id = {HUB_ID}", f"id = {hub_id}"), encoding="utf-8")
    return path


def once(words: str, x=0) -> str:
    """A spot that shows ``words`` the first time the player walks over it."""
    return (f'\n[[event]]\nzone = [[{x}, -200], [{x + 150}, -200], [{x + 150}, -350], [{x}, -350]]\n'
            f'message = "{words}"\n')


def ranges(root: Path, stories, bases=None, **kw):
    """Which story flags each story gets, and what the check says about flags. ``bases`` = {folder: a flag_base that its
    campaign names}."""
    path = hub(root, stories, **kw)
    for name, lo in (bases or {}).items():
        own = root / name / "campaign.toml"
        own.write_text(own.read_text(encoding="utf-8").replace("flags_per_field", f"flag_base = {lo}\nflags_per_field", 1),
                       encoding="utf-8")
    man = journey.load_journeys(path)
    errors, _warnings = journey.lint_manifest(man, deep=False)
    return journey.home_of(man).windows, [e for e in errors if "flag" in e.lower()]


def release(root: Path, stories, said=None, **kw):
    """Build the hub and its stories, as a deploy does: what one release of the mod gives to a player. ``said`` collects
    what the check of the last build's numbers says about each campaign."""
    path = hub(root, stories, start=6000, step=40, **kw)
    _camera(root)
    out = []
    for k, step in enumerate(journey.build_deploy_plan(journey.load_journeys(path)).campaign_steps):
        out.append(root / f"dist{k}")
        info = campaign.build_campaign(step.campaign_path, out=out[-1], flag_base=step.flag_base,
                                       own_text_blocks=True, joined=step.joined)
        if said is not None:
            said.append(f'{step.folder}: {info["stamp_diff"].render().splitlines()[0]}')
    info = journey.generate_hub(path)
    out.append(root / "dist_hub")
    build.build_mod([build.FieldProject.load(info["path"], home=info["home"], flag_names=info["flag_names"])], out[-1],
                    mod_name="hub")
    return out, journey.home_of(journey.load_journeys(path)).windows


def loaded(rooms, game):
    """The save of ``game``, made in the hub, loaded with other rooms installed."""
    new = _playthrough.Built(*rooms, party=game.party)
    new.save[:] = game.save
    return new.enter(HUB_ID, 0)


def made_up_game(folder: Path) -> Path:
    (folder / "StreamingAssets").mkdir(parents=True)
    (folder / "FF9_Launcher.exe").write_bytes(b"")
    (folder / "Memoria.ini").write_text('[Mod]\nFolderNames = "MoguriMain"\nPriorities = "MoguriMain"\n', encoding="utf-8")
    return folder


def install(path: Path, game: Path, said=None):
    """``deploy-journey --apply`` into a made-up game -> (did it go through, {room: its first story flag}). ``said`` collects
    what the deploy prints."""
    out = io.StringIO()
    with pytest.MonkeyPatch.context() as patch, redirect_stdout(out), redirect_stderr(out):
        patch.setattr(_hub, "extract_camera_into_spec", lambda *a, **k: None)
        done = deploy.deploy_journey(path, game=game, apply=True, backups_dir=game.parent / f"backups{time.time_ns()}",
                                     reverts_dir=game.parent / "reverts")["rc"] == 0
    if said is not None:
        said += out.getvalue().splitlines()
    return done, {m["name"]: m["flag_lo"] for d in game.glob("FF9CustomMap-*") if d.is_dir() for m in stamp.members(d)}


def done_by_room(game, window, per=64) -> dict:
    """{which room of the story (from 1): how many of its flags are set}."""
    return {r + 1: n for r in range((window[1] - window[0] + 1) // per)
            if (n := sum(game.flags(*range(window[0] + per * r, window[0] + per * (r + 1)))))}


# ---------------------------------------------------------------- the parts
def room(root: Path) -> None:
    print("How many stories of one campaign fit in a hub, and how many of the flags were still free when the next was refused:")
    for per in (64, 16, 8):
        line = []
        for rooms in (1, 3, 5, 10, 16, 20):
            for n in range(1, 13):
                stories = [(f"s{k}", rooms) for k in range(n)]
                got, wrong = ranges(root / f"{per}-{rooms}-{n}", stories, per=per, step=50)
                if wrong:
                    there = home.floor(n) - flags.FIRST_SAFE_FLAG
                    line.append(f"{rooms} rooms: {n - 1} ({1 - n * rooms * per / there:.0%} free)")
                    break
            else:
                line.append(f"{rooms} rooms: 12 and more")
        print(f"   {per:2} flags a room   " + "   ".join(line))


def chests(root: Path) -> None:
    """One chest in the first room of each of two stories, with the number that the Workspace gives it."""
    stories = [("lamp", 3), ("rain", 2)]
    path, given = hub(root, stories), {}
    for name, _rooms in stories:
        plan = campaign.load_campaign(root / name / "campaign.toml")
        given[name] = flags.pick_free_flag(window=(plan.flag_base, plan.flag_base + plan.flags_per_field - 1))
        room = root / name / f"{name.upper()}0" / f"{name.upper()}0.field.toml"
        room.write_text(room.read_text(encoding="utf-8")
                        + f'\n[[chest]]\npos = [0, -300]\nitem = "Potion"\nflag = {given[name]}\n', encoding="utf-8")
    errors, _warnings = journey.lint_manifest(journey.load_journeys(path))
    print(f"Two stories with one chest each. The Workspace gives the chests the flags {given}.\n   lint-journey: "
          f"{errors[0] if errors else 'fine'}")


def moves(root: Path) -> None:
    before, _ = ranges(root / "a", [("one", 16), ("two", 3)])
    after, _ = ranges(root / "b", [("one", 17), ("two", 3)])
    print(f"The first story gets a 17th room: the second one's flags go from {before['two'][0]} to {after['two'][0]}")


def grows(root: Path, hubs=12) -> None:
    """A hub starts with two stories of five rooms. Four times in five a story gets a room, else a new story comes to the
    end. Which addition is the first that does not fit, or gives a released story other flags?"""
    def add(dice, stories):
        if dice.random() < .2:
            stories[f"s{len(stories)}"] = dice.randint(1, 5)
        else:
            stories[dice.choice(list(stories))] += 1

    def life(seed, per, written):
        dice, stories, bases, was = random.Random(seed), {"s0": 5, "s1": 5}, None, None
        for n in range(80):
            got, wrong = ranges(root, list(stories.items()), per=per, bases=bases)
            if wrong or was and any(got[s][0] != was[s][0] for s in was):
                return n, sum(stories.values()), len(stories), "does not fit" if wrong else "moves a released story"
            was = got
            bases = {s: w[0] for s, w in got.items()} if written else None
            add(dice, stories)
        return 80, sum(stories.values()), len(stories), "is still fine"

    def counted(seed, per):                       # blocks that each room keeps: nothing moves, so only the space ends it
        dice, stories, n = random.Random(seed), {"s0": 5, "s1": 5}, 0
        while sum(stories.values()) * per <= home.floor(len(stories)) - flags.FIRST_SAFE_FLAG:
            add(dice, stories)
            n += 1
        return n, sum(stories.values()), len(stories), "does not fit"
    for per in (64, 16):
        for what, lives in (("as today", [life(s, per, False) for s in range(hubs)]),
                            ("each campaign names its flag_base", [life(s, per, True) for s in range(hubs)]),
                            ("each room keeps a block (counted)", [counted(s, per) for s in range(hubs)])):
            lives.sort()
            n, rooms, stories, end = lives[len(lives) // 2]
            print(f"{per} flags a room, {what}: goes wrong at addition {lives[0][0]} to {lives[-1][0]}, the middle one at {n} "
                  f"({rooms} rooms in {stories} stories: it {end})")


def update(root: Path) -> None:
    five = [("ash", 5), ("birch", 1), ("cedar", 12), ("dune", 1), ("elm", 18)]
    one, w1 = release(root / "v1", five)
    two, w2 = release(root / "v2", [*five, ("fern", 1)])
    game = _playthrough.Built(*one).enter(HUB_ID, 0).talk("Elm")
    for b in range(w1["elm"][0], w1["elm"][0] + 40):
        game[f"Global.Bit[{b}]"] = 1                            # forty things done in its first room
    game.enter(HUB_ID, 0)
    was = done_by_room(game, w1["elm"])
    new = loaded(two, game).talk("Elm", "Continue")
    print(f"Release 2 adds a sixth story at the end. A save of release 1 says of the fifth story, things done by room: {was}.\n"
          f"   In release 2 the same save says: {done_by_room(new, w2['elm'])}")
    one, w1 = release(root / "w1", [("ash", 16), ("birch", 3)])
    two, w2 = release(root / "w2", [("ash", 17), ("birch", 3)])
    game = _playthrough.Built(*one).enter(HUB_ID, 0).talk("Birch")
    for b in range(w1["birch"][0], w1["birch"][0] + 40):
        game[f"Global.Bit[{b}]"] = 1
    game.enter(HUB_ID, 0)
    was, new = done_by_room(game, w1["birch"]), loaded(two, game).talk("Birch", "Continue")
    print(f"Release 2 adds a 17th room to the first story. The second story: {was} becomes {done_by_room(new, w2['birch'])}")
    print("What `ff9mapkit pack` warns about when it packs that release 2:",
          [w for dist in two for w in pack.unfinished_mod_warnings(dist)] or "nothing")


def event(root: Path) -> None:
    """A room has two one-time scenes. The player has seen the first; the author takes that one out."""
    stories, said = [("lamp", 2), ("rain", 1)], []
    one, _w = release(root, stories, extra={"LAMP0": once("The first scene.") + once("The second scene.", 300)})
    game = _playthrough.Built(*one).enter(HUB_ID, 0).talk("Lamp")
    game.run(game.menus[6000][0])
    seen = game.shown[-1][0]
    game.enter(HUB_ID, 0)
    two, _w = release(root, stories, said, extra={"LAMP0": once("The second scene.", 300)})      # over the last build
    new = loaded(two, game).talk("Lamp", "Continue")
    new.shown.clear()
    new.run(new.menus[6000][0])
    print(f"A player saw {seen!r} and saved. Then the author takes that scene out of the room's file. The check of the save's "
          f"numbers: {said[0]}.\n   The player walks to the second scene, which they never saw: "
          f"{[words for words, _rows in new.shown] or 'nothing plays'}")


def clone(root: Path) -> None:
    """A deploy refuses to move numbers. It knows the old ones from the last build on this computer, which git leaves out."""
    game, own = made_up_game(root / "game"), root / "project"

    def with_rooms(n):
        path = hub(own, [("ash", n), ("birch", 3)], start=6000, step=40)
        _camera(own)
        return install(path, game)
    for what, rooms, fresh in (("first deploy", 16, False), ("a 17th room in the first story", 17, False),
                               ("the same from a fresh copy of the project", 17, True)):
        if fresh:
            for dist in own.glob("*/dist"):
                shutil.rmtree(dist)
        done, numbers = with_rooms(rooms)
        print(f"{what}: {'installed' if done else 'refused'}; in the game the second story's flags start at "
              f"{numbers['BIRCH0']}")


def battle(root: Path) -> None:
    """A room of a story starts a fight that the author made (its number is 31720). Who knows about it?"""
    path, game = hub(root / "project", [("lamp", 2), ("rain", 1)],
                     extra={"LAMP1": "\n[encounter]\nscene = 31720\nfreq = 60\n"}), made_up_game(root / "game")
    _camera(root / "project")
    own, line = game / "FF9CustomMap-lamp", "BattleScene 31720 STORMROC BBG_B001"
    errors, warnings = journey.lint_manifest(journey.load_journeys(path), rooms=True)
    print("lint-journey about the fight:", [w for w in errors + warnings if "31720" in w] or "not a word")
    for what in ("first deploy", "a second one, after `battle-deploy` put the fight into the story's folder"):
        said: list = []
        done, _numbers = install(path, game, said)
        there = line in (own / "DictionaryPatch.txt").read_text(encoding="utf-8")
        print(f"{what}: {'installed' if done else 'refused'}; the fight is {'there' if there else 'not there'}; it says: "
              f"{next((s.strip()[:75] for s in said if 'DROPS' in s), 'not a word')}")
        with (own / "DictionaryPatch.txt").open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    print("`ff9mapkit pack` of what the first deploy built:",
          pack.unfinished_mod_warnings(root / "project/lamp/dist") or "not a word")


def wipe(root: Path) -> None:
    """Somebody in the middle of the original game walks into the hub, visits a story of the author's own rooms that starts
    afresh at every visit, and goes home."""
    kw = dict(cards={"arcade": "resume = false\n"})
    dists, _w = release(root, [("arcade", 2), ("rain", 1)], **kw)
    errors, warnings = journey.lint_manifest(journey.load_journeys(root / "journeys.toml"), rooms=True)
    game = _playthrough.Built(*dists)
    theirs = random.Random(3).sample(range(*home.GAME_FLAGS), 900)
    for b in theirs:
        game[f"Global.Bit[{b}]"] = 1
    game["Global.UInt16[0]"] = 6500
    game.enter(HUB_ID, 0).talk("Arcade")
    asked = [rows for _words, rows in game.shown if rows]
    game.enter(6001, 0).enter(HUB_ID, 0)
    print(f"Story point 6500 and 900 of the game's own story flags. One visit later: story point {game['Global.UInt16[0]']} and "
          f"{sum(game.flags(*theirs))} of the 900.\n   Asked before it: {asked}\n   lint-journey: "
          f"{errors + [w for w in warnings if 'leads back to the hub' not in w] or 'not a word'}")


def authors(root: Path) -> None:
    """Two people publish a hub each, with room ids of their own. A player installs both."""
    game = made_up_game(root / "game")
    for who, start, hub_id in (("anna", 6000, HUB_ID), ("ben", 7000, HUB_ID + 1)):
        path = hub(root / who, [(who, 1), (f"{who}2", 1)], start=start, step=40, hub_id=hub_id,
                   extra={f"{who.upper()}0": once(f"{who.title()} wrote this.")})
        _camera(root / who)
        install(path, game)
    order = parse_folder_names((game / "Memoria.ini").read_text(encoding="utf-8"))
    room = next(ln.split() for ln in (game / "FF9CustomMap-anna" / "DictionaryPatch.txt").read_text().splitlines()
                if ln.startswith("FieldScene 6000 "))
    block = int(room[-1])
    shown = next(game / f for f in order if block in blocks_at(game / f))
    text = next(shown.rglob(f"us/field/{block}.mes")).read_text(encoding="utf-8")
    print(f"Both hubs number their dialogue from {block}. Anna's first room takes its text from {shown.name}: "
          f"{next(who for who in ('Anna', 'Ben') if f'{who} wrote this.' in text)} wrote this.")


def cards(root: Path) -> None:
    """Two campaigns with a start card each, installed without a hub, visited in one save."""
    hub(root, [("lamp", 1), ("rain", 1)], start=6000, step=40)
    dists = []
    for name in ("lamp", "rain"):
        dists.append(root / f"dist_{name}")
        campaign.build_campaign(root / name / "campaign.toml", out=dists[-1])
    game, seen = _playthrough.Built(*dists), []
    for room in (6000, 6040):
        game.enter(room, 0)
        seen.append((game.party, game["Global.UInt16[0]"]))
    print(f"Party and story point in the first campaign: {seen[0]}; in the second, whose card says {PARTY[1]} (4) and 1001: "
          f"{seen[1]}")


def foreign(root: Path) -> None:
    one, _w = release(root / "m1", [("lamp", 3), ("rain", 2)])
    two, w2 = release(root / "m2", [("salt", 3), ("bell", 2)])
    game = _playthrough.Built(*one).enter(HUB_ID, 0).talk("Lamp")
    for b in range(w2["salt"][0], w2["salt"][0] + 25):
        game[f"Global.Bit[{b}]"] = 1
    game.enter(6002, 3).enter(HUB_ID, home.END_ENTRANCE).talk("Rain").enter(HUB_ID, 0)
    new = loaded(two, game).talk()
    menu = new.shown[-1][1]
    new.talk("Bell")
    asked = "starts" if new.at != HUB_ID else f"asks {new.shown[-1][1]}"
    new.enter(HUB_ID, 0).talk("Salt" if "Salt" in menu else "Salt (finished)")
    print(f"A save of one hub, opened with another hub whose room has the same id. Its menu: {menu}\n"
          f"   Bell, which nobody ever began, {asked}\n"
          f"   things already done in Salt once it is picked, by room: {done_by_room(new, w2['salt'])}")


def apart(root: Path, steps=700) -> None:
    """A player who does anything: begins, goes on, starts over, ends, comes home, loads an older save. Beside them a plain
    list of what each story should be like. Then the same with a hub that is broken on purpose, two ways."""
    loads = visits(root / "whole", steps)
    print(f"{steps} random visits to 4 stories, {loads} older saves loaded in between: every party, story point, room and flag "
          "was the one its story was left with")
    for what, name, new in (
            ("the way home keeps the story point only", "keep_body",
             lambda rec: home._set(f"Global.UInt16[{rec.beat}]", "Global.UInt16[0]")),
            ("a new start clears nothing", "clear_body", lambda clears: b"")):
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(home, name, new)
            try:
                visits(root / name, steps)
                print(f"broken on purpose, {what}: NOT noticed")
            except AssertionError as e:
                print(f"broken on purpose, {what}: noticed ({str(e)[:90]})")


def visits(root: Path, steps: int) -> int:
    dice, stories = random.Random(11), [("lamp", 3), ("rain", 4), ("salt", 2), ("bell", 5)]
    rooms, windows = release(root, stories)
    loads = 0
    game, first = _playthrough.Built(*rooms), {n: 6000 + 40 * k for k, (n, _r) in enumerate(stories)}
    me, left, saves = dict(party=[0, 1], beat=4321), {}, []         # who the player is at home, and in each story they left
    game.places, game["Global.UInt16[0]"] = [0, 1, None, None], me["beat"]
    game.enter(HUB_ID, 0)

    def done(name):
        return {b for b in range(windows[name][0], windows[name][1] + 1) if game[f"Global.Bit[{b}]"]}

    def right(who, room):
        now = (game.at, sorted(game.party), game["Global.UInt16[0]"])
        assert now == (room, sorted(who["party"]), who["beat"]), (now, who, room)
        for n in windows:
            assert done(n) == left.get(n, {"done": set()})["done"], f"flags of {n}"
    for _ in range(steps):
        right(me, HUB_ID)
        if saves and dice.random() < .1:                            # an older save, made at home
            game.save[:], places, me, left = (x() for x in dice.choice(saves))
            game.places, loads = places, loads + 1
            right(me, HUB_ID)
        name, rows = dice.choice(list(windows)), ()
        if name in left:
            rows = ("Start over", "Yes, start over") if dice.random() < .2 else ("Continue",)
        game.talk(name.title() + (" (finished)" if name in left and left[name]["ended"] else ""), *rows)
        k = list(windows).index(name)
        if "Continue" not in rows:
            left[name] = dict(party=[{"vivi": 1, "freya": 4, "steiner": 3, "garnet": 2}[PARTY[k]]], beat=1000 + k, done=set(),
                              room=first[name], ended=name in left and left[name]["ended"])
        here = left[name]
        right(here, here["room"])
        for _ in range(dice.randrange(6)):
            b = dice.randrange(windows[name][0], windows[name][1] + 1)
            game[f"Global.Bit[{b}]"] = 1
            here["done"].add(b)
            here.update(party=dice.sample(range(9), dice.randint(1, 4)), beat=dice.randrange(12000),
                        room=first[name] + dice.randrange(dict(stories)[name]))
            game.places, game["Global.UInt16[0]"] = (here["party"] + [None] * 3)[:4], here["beat"]
            game.enter(here["room"], dice.randrange(9))
        ends = dice.random() < .15
        here["ended"] |= ends
        game.enter(HUB_ID, home.END_ENTRANCE if ends else 0)
        if dice.random() < .1:
            kept = bytes(game.save), list(game.places), copy.deepcopy(me), copy.deepcopy(left)
            saves.append([functools.partial(copy.deepcopy, x) for x in kept])
    return loads


def finished(root: Path) -> None:
    """Can a story of the hub wait for another one to be finished, or somebody in the hub?"""
    menu = ('\n[[npc]]\nname = "keeper"\nmodel = 220\npos = [0, -400]\n{0}\n[[choice]]\nnpc = "keeper"\nprompt = "Which?"\n'
            'options = [{{ journey = "lamp" }}, {{ journey = "rain"{1} }}, {{ text = "Stay" }}]\n')
    tries = {
        "nothing asked": menu.format("", ""),
        'a person in the hub, requires_flag = "lamp.finished"': menu.format('requires_flag = "lamp.finished"', ""),
        'a story of the menu, requires_flag = "lamp.finished"': menu.format("", ', requires_flag = "lamp.finished"'),
        'a story of the menu, requires_finished = "lamp"': menu.format("", ', requires_finished = "lamp"'),
    }
    for k, (what, text) in enumerate(tries.items()):
        path = hub(root / str(k), [("lamp", 2), ("rain", 1)], menu=text)
        errors, _warnings = journey.lint_manifest(journey.load_journeys(path), rooms=True)
        print(f"{what}: {errors[0].splitlines()[-1].strip()[-120:] if errors else 'accepted'}")


def unsaid(root: Path) -> None:
    """Mistakes that build and install, and what the check says about them."""
    keeper = '\n[[npc]]\nname = "keeper"\nmodel = 220\npos = [0, -400]\n'
    rows = '\n[[choice]]\nnpc = "keeper"\nprompt = "Which?"\noptions = [{ journey = "lamp" }, '
    door = "\n[[gateway]]\nzone = [[-300, -300], [300, -300], [300, 300], [-300, 300]]\nto = 4501\n"
    shared = '\n[[flag]]\nname = "lamp_done"\nindex = {}\n'
    tries = {
        "a story that no menu offers": (rows + '{ text = "Stay" }]\n', ""),
        "a story behind a flag that nothing sets":
            (rows + '{ journey = "rain", requires_flag = "lamp_done" }, { text = "Stay" }]\n', shared.format(12000)),
        "a door out of the hub to a second room of the hub, which no deploy installs":
            (rows + '{ journey = "rain" }, { text = "Stay" }]\n' + door, ""),
        "a shared flag with one of the kit's own numbers":
            (rows + '{ journey = "rain" }, { text = "Stay" }]\n', shared.format(14664)),
    }
    for k, (what, (menu, more)) in enumerate(tries.items()):
        path = hub(root / str(k), [("lamp", 2), ("rain", 1)], menu=keeper + menu)
        path.write_text(path.read_text(encoding="utf-8") + more, encoding="utf-8")
        errors, warnings = journey.lint_manifest(journey.load_journeys(path), rooms=True)
        said = errors + [w for w in warnings if "leads back to the hub" not in w]             # true of every hub made here
        print(f"{what}: {said or 'not a word'}")
    dists, _windows = release(root / "walk", [("lamp", 1), ("rain", 1)])
    script = EbScript.from_bytes(next(dists[0].rglob("us/EVT_LAMP0.eb.bytes")).read_bytes())
    entries = [[ins for f in e.funcs for ins in disasm.iter_code(script.data[f.abs_start:f.abs_end], 0, f.abs_end - f.abs_start)]
               for e in script.entries if not e.empty]
    player = next(ops for ops in entries if any(ins.op == 0x2C for ins in ops))
    print(f"The party of the first story is {PARTY[0]}. In its rooms the player walks as model "
          f"{next(ins.args[0] for ins in player if ins.op == 0x2F)} (98 is Zidane, 8 is Vivi)")


PARTS = {f.__name__: f for f in (room, chests, moves, grows, update, event, clone, wipe, foreign, authors, cards, apart,
                                  finished, unsaid, battle)}


def main() -> int:
    patch = pytest.MonkeyPatch()
    _playthrough.stand_in(patch)
    try:
        for name in sys.argv[1:] or PARTS:
            with tempfile.TemporaryDirectory(prefix="hub-growth-") as d:
                PARTS[name](Path(d))
            print()
    finally:
        patch.undo()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
