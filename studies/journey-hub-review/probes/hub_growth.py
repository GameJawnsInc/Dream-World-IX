"""What becomes of a player's save when a hub grows, or meets another one, for ../ARCHITECTURE.md.

    python studies/journey-hub-review/probes/hub_growth.py             # everything, about a minute
    python studies/journey-hub-review/probes/hub_growth.py update      # one part

The numbers that a save depends on: room, grows, fills, update, event, clone, chests. The player: wipe, foreign, authors,
cards, apart. What the hub can say and check: finished, town, original,
unsaid. What a story brings along: battle, songs.

Two kinds of project are measured where it matters. "Older files": no row says a number, and the kit works them out from the
places of the rows. "Numbers in the rows": `flags = N` in a [[field]] and `save = N` in a [[journey]], which the kit writes
for new projects and `ff9mapkit write-numbers` into older ones.

Every part builds small hubs in a temporary folder with the kit's own code and prints what it measured. No FF9 install is
needed, only pytest: tests/_playthrough.py stands in for the pieces of the game that a build takes from it, and plays the
built scripts. Nothing here judges; it counts.
"""
from __future__ import annotations

import atexit
import copy
import functools
import io
import os
import random
import shutil
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

KIT = Path(__file__).resolve().parents[3] / "ff9mapkit"
sys.path.insert(0, str(KIT))
if "HUB_GROWTH_HOME" not in os.environ:                                             # (the parts run in processes of their own)
    os.environ["HUB_GROWTH_HOME"] = tempfile.mkdtemp(prefix="hub-growth-home-")
    atexit.register(shutil.rmtree, os.environ["HUB_GROWTH_HOME"], ignore_errors=True)
os.environ["HOME"] = os.environ["LOCALAPPDATA"] = os.environ["HUB_GROWTH_HOME"]                     # never the user's own

import pytest                                                                                       # noqa: E402

from ff9mapkit import build, campaign, deploy, flags, home, journey, journeyconvert, pack, savenumbers     # noqa: E402
from ff9mapkit import sound, stamp                                                                  # noqa: E402
from ff9mapkit import hub as _hub                                                                   # noqa: E402
from ff9mapkit.battle.build import BattleProject, build_battle_mod                                  # noqa: E402
from ff9mapkit.deploystack import blocks_at, dictionary_ids_at, parse_folder_names                  # noqa: E402
from ff9mapkit.eb import EbScript, disasm                                                           # noqa: E402
from ff9mapkit.scene import placeholder                                                             # noqa: E402
from tests import _playthrough                                                                      # noqa: E402
from tests.test_campaign_battles import _battle                                                     # noqa: E402
from tests.test_home_hub import HUB_ID, _camera, _own_hub                                           # noqa: E402
from tests.test_startcard import BODY                                                               # noqa: E402

PARTY = ("vivi", "freya", "steiner", "garnet", "eiko")
OLDER, WRITTEN = "Older files", "Numbers in the rows"


# ---------------------------------------------------------------- hubs to measure
def put(path: Path, text: str) -> None:
    """Write a file if it says something else, so that the kit's cache can keep the ones that stay."""
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")


def hub(root: Path, stories, *, per=64, start=4600, step=100, extra=None, rows="", menu=None, cards=None, card=True,
        hub_id=HUB_ID, told=None) -> Path:
    """A journeys.toml with ``stories`` = [(folder, how many rooms)], each of one campaign with ``per`` flags a room.
    ``extra`` = {room: more of its field.toml}, ``cards`` = {folder: more of its start card}, ``card`` = whether they have
    one, ``told`` = {room or story: the number that its row says}."""
    root.mkdir(parents=True, exist_ok=True)
    journeys, format2 = "", "format = 2\n\n" if told else ""

    def number(key, who):
        return f"{key} = {told[who]}\n" if told and who in told else ""
    for k, (name, rooms) in enumerate(stories):
        text = (f'{format2}[campaign]\nname = "{name}"\nmod_folder = "FF9CustomMap-{name}"\nid_base = {start + step * k}\n'
                f'flags_per_field = {per}\nentry_field = "{name.upper()}_0"\n')
        if card:
            text += (f'\n[journey]\nname = "{name.title()}"\nparty = ["{PARTY[k % 5]}"]\nscenario = {1000 + k}\n'
                     f'{(cards or {}).get(name, "")}')
        for r in range(rooms):
            room, fid = f"{name.upper()}_{r}", start + step * k + r
            text += (f'\n[[field]]\nname = "{room}"\nid = {fid}\nsource = 0\nmode = "editable"\n{number("flags", room)}'
                     f'toml = "{room}/{room}.field.toml"\n')
            (root / name / room).mkdir(parents=True, exist_ok=True)
            put(root / name / room / f"{room}.field.toml",
                f'[field]\nid = {fid}\nname = "{room}"\narea = 11\n\n{BODY}{(extra or {}).get(room, "")}')
        (root / name / "campaign.toml").write_text(text, encoding="utf-8")
        journeys += f'[[journey]]\ncampaigns = ["{name}"]\n{number("save", name)}\n'
    path, own = _own_hub(root, rows or journeys, **({"extra": menu} if menu else {})), root / "HOME" / "HOME.field.toml"
    own.write_text(own.read_text(encoding="utf-8").replace(f"id = {HUB_ID}", f"id = {hub_id}"), encoding="utf-8")
    if format2:
        path.write_text(format2 + path.read_text(encoding="utf-8"), encoding="utf-8")
    return path


def write_down(path: Path) -> dict:
    """`ff9mapkit write-numbers`: every row says its number, those that are new too -> {room or story: its number}."""
    plans = [campaign.load_campaign(p) for p in path.parent.glob("*/campaign.toml")]
    if any(p.numbered for p in plans):
        for plan in (p for p in plans if not p.numbered):         # one that came later, whose rows say none
            savenumbers.new_flags(plan.root / "campaign.toml").apply()
    savenumbers.write(path).apply()
    return numbers(path)


def numbers(path: Path) -> dict:
    man = journey.load_journeys(path)
    return {j.id: j.save for j in man.rows} | {m.name: m.flags[0] for plan, _dir in journey.load_campaign_plans(man).values()
                                               for m in plan.rows}


def story(path: Path, name: str, rooms: int, start: int) -> None:
    """One more story, made by what `new-campaign`, `add-field` and *Add journey…* in the Workspace call."""
    folder = path.parent / name
    campaign.new_campaign(name, f"FF9CustomMap-{name}", folder, id_base=start)
    for _ in range(rooms):
        one_more_room(folder)
    path.write_text(journey.with_row(path.read_text(encoding="utf-8"),
                                     journey.story_row(journey.load_journeys(path), [name])), encoding="utf-8")


def one_more_room(folder: Path) -> None:
    plan = campaign.load_campaign(folder / "campaign.toml")
    campaign.add_field(plan, folder, name=f"{plan.name.upper()}_{len(plan.rows)}")


def once(words: str, x=0) -> str:
    """A spot that shows ``words`` the first time the player walks over it."""
    return (f'\n[[event]]\nzone = [[{x}, -200], [{x + 150}, -200], [{x + 150}, -350], [{x}, -350]]\n'
            f'message = "{words}"\n')


def ranges(root: Path, stories, bases=None, **kw):
    """Older files: which story flags each story gets, and what the check says about flags. ``bases`` = {folder: a flag_base
    that its campaign names}."""
    path = hub(root, stories, **kw)
    for name, lo in (bases or {}).items():
        own = root / name / "campaign.toml"
        own.write_text(own.read_text(encoding="utf-8").replace("flags_per_field", f"flag_base = {lo}\nflags_per_field", 1),
                       encoding="utf-8")
    man = journey.load_journeys(path)
    errors, _warnings = journey.lint_manifest(man, deep=False)
    return journey.home_of(man).windows, [e for e in errors if "flag" in e.lower()]


def built(path: Path, said=None):
    """Build a hub and its stories, as a deploy does -> (the built folders, the hub's last; {room: its story flags}).
    ``said`` collects what the check against the last build says about each campaign."""
    root, out = path.parent, []
    _camera(root)
    for step in journey.build_deploy_plan(journey.load_journeys(path)).campaign_steps:
        out.append(root / "dists" / step.folder)
        info = campaign.build_campaign(step.campaign_path, out=out[-1], flag_base=step.flag_base,
                                       own_text_blocks=True, joined=step.joined)
        if said is not None:
            said.append(f'{step.folder}: {info["stamp_diff"].render().splitlines()[0]}')
    flags_of = {m["name"]: range(m["flag_lo"], m["flag_hi"] + 1) for d in out for m in stamp.members(d)}
    if not journey.load_journeys(path).hub_campaign:                # a hub that is one room is in none of them
        info = journey.generate_hub(path)
        out.append(root / "dists" / "the hub")
        build.build_mod([build.FieldProject.load(info["path"], home=info["home"], flag_names=info["flag_names"])], out[-1],
                        mod_name="hub")
    return out, flags_of


def release(root: Path, stories, *, told=None, **kw):
    """One release of a mod, :func:`built`. ``told`` = a dict of the numbers of the last release, for rows that say theirs: it
    gets those of what is new. None: older files."""
    path = hub(root, stories, start=6000, step=40, told=told, **kw)
    if told is not None:
        told.update(write_down(path))
    return built(path)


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


def done(game, rooms, name: str) -> dict:
    """{which room of the story (from 1): how many of its flags are set}."""
    of = [bits for room, bits in rooms.items() if room.startswith(f"{name.upper()}_")]
    return {k: n for k, bits in enumerate(of, 1) if (n := sum(game.flags(*bits)))}


# ---------------------------------------------------------------- the parts
def room(root: Path) -> None:
    print(f"{OLDER}: how many stories of one campaign fit in a hub, and how many of the flags were still free when the next was "
          "refused:")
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


def grows(root: Path, hubs=12) -> None:
    """A hub starts with two stories of five rooms. Four times in five a story gets a room, else a new story comes to the
    end. Which addition is the first that does not fit, or gives a released story other flags?"""
    def life(seed, per, named):
        dice, stories, bases, was = random.Random(seed), {"s0": 5, "s1": 5}, None, None
        for n in range(80):
            got, wrong = ranges(root, list(stories.items()), per=per, bases=bases)
            if wrong or was and any(got[s][0] != was[s][0] for s in was):
                return n, sum(stories.values()), len(stories), "does not fit" if wrong else "moves a released story"
            was = got
            bases = {s: w[0] for s, w in got.items()} if named else None
            if dice.random() < .2:
                stories[f"s{len(stories)}"] = dice.randint(1, 5)
            else:
                stories[dice.choice(list(stories))] += 1
        return 80, sum(stories.values()), len(stories), "is still fine"

    for per in (64, 16):
        for what, named in (("", False), (", each campaign names its flag_base", True)):
            lives = sorted(life(s, per, named) for s in range(hubs))
            n, rooms, stories, end = lives[len(lives) // 2]
            print(f"{OLDER}{what}, {per} flags a room: goes wrong at addition {lives[0][0]} to {lives[-1][0]}, the middle one at "
                  f"{n} ({rooms} rooms in {stories} stories: it {end})")


def fills(root: Path, hubs=3) -> None:
    """The same hub with numbers in the rows, grown by the kit's own commands until there is no room for more."""
    print(f"{WRITTEN}: the same growth with the kit's own commands, until one is refused:")
    for seed in range(hubs):
        dice, names, n, was = random.Random(seed), ["s0", "s1"], 0, {}
        path = _made(root / str(seed), [("s0", 5), ("s1", 5)])
        try:
            while True:
                if dice.random() < .2:
                    names.append(f"s{len(names)}")
                    story(path, names[-1], dice.randint(1, 5), 4000 + 100 * len(names))
                else:
                    one_more_room(root / str(seed) / dice.choice(names))
                n += 1
                if n % 25 == 0:
                    now = numbers(path)
                    assert all(now[k] == v for k, v in was.items()), "a number changed"
                    was = now
        except ValueError as e:
            end = str(e)
        man = journey.load_journeys(path)
        now, plans = numbers(path), journey.load_campaign_plans(man)
        assert all(now[k] == v for k, v in was.items()), "a number changed"
        taken = [i for plan, _dir in plans.values() for lo, hi in plan.flag_spans for i in range(lo, hi + 1)]
        wrong = [e for e in journey.lint_manifest(man, deep=False)[0] if "flag" in e]
        print(f"   {n} additions: {sum(len(plan.rows) for plan, _dir in plans.values())} rooms in {len(man.rows)} stories. No "
              f"number ever changed, {len(taken) - len(set(taken))} flags given twice, the check says "
              f"{wrong or 'nothing about flags'}. The end: {end}")


def _made(root: Path, stories, **kw) -> Path:
    """A hub without stories, and then these by :func:`story`."""
    path = hub(root, [], **kw)
    for k, (name, rooms) in enumerate(stories):
        story(path, name, rooms, 6000 + 100 * k)
    return path


def chests(root: Path) -> None:
    """Two people make a story each, with one chest in the first room. The Workspace gives the chest its number. Then both
    stories go into one hub."""
    for what in (OLDER, WRITTEN):
        given = {}
        for name in ("lamp", "rain"):
            own = root / what / name
            if what == OLDER:
                hub(own, [(name, 3)], start=6000 if name == "lamp" else 6100)
            else:
                story(hub(own, []), name, 3, 6000 if name == "lamp" else 6100)
            plan = campaign.load_campaign(own / name / "campaign.toml")
            file = own / name / plan.rows[0].toml_rel
            given[name] = campaign.pick_member_flag(plan, plan.rows[0].name, campaign.load_room(file))
            file.write_text(file.read_text(encoding="utf-8") + f'\n[[chest]]\npos = [0, -300]\nitem = "Potion"\n'
                            f'flag = {given[name]}\n', encoding="utf-8")
        path = root / what / "lamp" / "journeys.toml"
        shutil.copytree(root / what / "rain" / "rain", path.parent / "rain")
        path.write_text(journey.with_row(path.read_text(encoding="utf-8"),
                                         journey.story_row(journey.load_journeys(path), ["rain"])), encoding="utf-8")
        wrong = [e for e in journey.lint_manifest(journey.load_journeys(path))[0] if "flag" in e]
        print(f"{what}: two stories made apart, with one chest each, get {given}. In one hub: "
              f"{wrong[0][:62] + '…' if wrong else 'nothing to put right'}")


def update(root: Path) -> None:
    """A player has done forty things in the first room of a story. Then the next release of the mod comes."""
    five = [("ash", 5), ("birch", 1), ("cedar", 12), ("dune", 1), ("elm", 18)]
    for what, who, before, after in (
            ("a sixth story comes to the end of the list. The fifth story", "elm", five, [*five, ("fern", 1)]),
            ("the first story gets a 17th room. The second story", "birch", [("ash", 16), ("birch", 3)],
             [("ash", 17), ("birch", 3)]),
            ("a sixth story comes to the FRONT of the list. The fifth story", "elm", five, [("fern", 1), *five])):
        for form, told in ((OLDER, None), (WRITTEN, {})):
            if form == OLDER and after[0] == ("fern", 1):
                continue                                          # (there the guide said never to do that)
            files = root / f"{len(after)}{after[0][0]}{form}"
            one, rooms = release(files / "1", before, told=told)
            game = _playthrough.Built(*one).enter(HUB_ID, 0).talk(who.title())
            for b in rooms[f"{who.upper()}_0"][:40]:
                game[f"Global.Bit[{b}]"] = 1
            was = done(game.enter(HUB_ID, 0), rooms, who)
            two, rooms = release(files / "2", after, told=told)
            now = done(loaded(two, game).talk(who.title(), "Continue"), rooms, who)
            mod, old, new = f"FF9CustomMap-{who}", *(next(d for d in out if d.name == who) for out in (one, two))
            pack.pack_mod(old, files / "1.0.zip", name=mod)
            said = pack.numbers_moved(new, files / "1.1.zip", name=mod)
            print(f"{form}: {what}, things done by room: {was} becomes {now}. `ff9mapkit pack`: "
                  f"{'refuses, ' + said.splitlines()[0][:96] + '…' if said else 'makes the zip'}")


def event(root: Path) -> None:
    """A room has two one-time scenes, typed by hand. The player has seen the first; the author takes that one out."""
    scenes = {"LAMP_0": once("The first scene.") + once("The second scene.", 300)}
    for form, told in ((OLDER, None), (WRITTEN, {})):
        files = root / form
        one, _rooms = release(files, [("lamp", 2), ("rain", 1)], extra=scenes, told=told)
        game = _playthrough.Built(*one).enter(HUB_ID, 0).talk("Lamp")
        game.run(game.menus[6000][0])
        seen = game.shown[-1][0]
        game.enter(HUB_ID, 0)
        room = files / "lamp" / "LAMP_0" / "LAMP_0.field.toml"
        top, _first, second = room.read_text(encoding="utf-8").split("\n[[event]]")
        room.write_text(top + "\n[[event]]" + second, encoding="utf-8")
        said: list = []
        two, _rooms = built(files / "journeys.toml", said)                                   # over the last build
        new = loaded(two, game).talk("Lamp", "Continue")
        new.shown.clear()
        new.run(new.menus[6000][0])
        print(f"{form}: a player saw {seen!r} and saved. Then the author takes that scene out of the room's file. The check of "
              f"the save's numbers: {said[0]}. The player walks to the second scene, which they never saw: "
              f"{[words for words, _rows in new.shown] or 'nothing plays'}")


def clone(root: Path) -> None:
    """The first story of a released hub gets a 17th room. In older files that moves the second one's numbers, which a deploy
    refuses. It used to know the old ones only from the last build on this computer, which git leaves out."""
    for form, told in ((OLDER, None), (WRITTEN, {})):
        game, own = made_up_game(root / form / "game"), root / form / "project"
        for what, rooms, fresh in (("first deploy", 16, False), ("a 17th room in the first story", 17, False),
                                   ("the same from a fresh copy of the project", 17, True)):
            if fresh:
                for dist in own.glob("*/dist"):
                    shutil.rmtree(dist)
            path = hub(own, [("ash", rooms), ("birch", 3)], start=6000, step=40, told=told)
            if told is not None:
                told.update(write_down(path))
            _camera(own)
            through, there = install(path, game)
            print(f"{form}: {what}: {'installed' if through else 'refused'}; in the game the second story's flags start at "
                  f"{there['BIRCH_0']}")


def battle(root: Path) -> None:
    """A room of a story starts a battle that the author made (its number is 31720). Who knows about it when the campaign
    doesn't list it, and when it does?"""
    for form, row in (("The campaign doesn't list it", ""), ("A [[battle]] row", '\n[[battle]]\ntoml = "MOTH/battle.toml"\n')):
        path = hub(root / form / "project", [("lamp", 2), ("rain", 1)],
                   extra={"LAMP_1": "\n[encounter]\nscene = 31720\nfreq = 60\n"})
        game, lamp = made_up_game(root / form / "game"), path.parent / "lamp"
        own, toml = game / "FF9CustomMap-lamp", _battle(lamp / "MOTH")
        with (lamp / "campaign.toml").open("a", encoding="utf-8") as f:
            f.write(row)
        _camera(path.parent)

        def about(said) -> str:
            return "; ".join(f"{s.strip()[:150]}…" for s in said if "31720" in s) or "not a word"
        errors, warnings = journey.lint_manifest(journey.load_journeys(path), rooms=True)
        print(f"{form}. lint-journey: {about(errors + warnings)}")
        for what in ("first deploy", "a second one, after `battle-deploy` put the battle into the story's folder"):
            said: list = []
            done, _numbers = install(path, game, said)
            there = 31720 in dictionary_ids_at(own)
            print(f"   {what}: {'installed' if done else 'refused'}, the battle is {'there' if there else 'NOT there'}")
            build_battle_mod([BattleProject.load(toml)], own)
        print(f"   `ff9mapkit pack` of what was built: {about(pack.unfinished_mod_warnings(lamp / 'dist'))}")


def songs(root: Path) -> None:
    """Two campaigns, each with a song of its own in both rooms and a model of its own in the first, whose author typed the same
    number for it. What do the rooms play and show once both are in the game, in one mod folder and in two?"""
    music, boat = '\n[music]\nfile = "theme.ogg"\n', '\n[[mint]]\nid = {}\nname = "GEO_ACC_F0_{}"\nfbx = "boat.fbx"\n'
    names = ("lamp", "rain")

    def make(at: Path, second: int) -> Path:
        path = hub(at, [(n, 2) for n in names], start=6000, step=40,
                   extra={f"{n.upper()}_{k}": music + ("" if k else boat.format(m, n.upper()))
                          for n, m in zip(names, (6200, second)) for k in (0, 1)})
        _camera(at)
        for n in names:
            for k in (0, 1):
                room = f"{n.upper()}_{k}"
                (at / n / room / "theme.ogg").write_text(f"the song of {room}", encoding="utf-8")
                (at / n / room / "boat.fbx").write_text(f"the boat of {room}", encoding="utf-8")
        return path

    def copy_song(src, dest, **_kw):
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)

    def has(mod: Path, mods=()) -> str:
        """The songs of the list in ``mod``, with what the first of ``mods`` that has the file plays, and its models."""
        rows = [(e["id"], next((f.read_text(encoding="utf-8") for m in (mods or [mod])
                                if (f := m / sound.override_rel_path(e["resource_id"])).is_file()), "silence"))
                for e in sound.songs_at(mod)]
        return ", ".join(f"{n}: {said}" for n, said in rows + [(f.stem, f.read_text(encoding="utf-8"))
                                                                for f in sorted(mod.rglob("6*.fbx"))])
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(sound, "read_manifest", lambda *a, **k: [{"id": 9, "resource_id": "Sounds01/BGM_/music009",
                                                                 "type": "Music"}])
        patch.setattr(sound, "encode_ogg", copy_song)
        patch.setattr(sound, "ini_volume", lambda *a, **k: 100)
        errors, warnings = journey.lint_manifest(journey.load_journeys(make(root / "same", 6200)), rooms=True)
        print("Both models have the number 6200. lint-journey:",
              [w[:110] + "…" for w in errors + warnings if "song" in w or "6200" in w] or "not a word")
        path = make(root / "apart", 6300)
        for n in names:
            campaign.build_campaign(path.parent / n / "campaign.toml")
            print(f"{n} alone has {has(path.parent / n / 'dist')}")
        journey.merge_dists([path.parent / n / "dist" for n in names], out=root / "both", folder_name="FF9CustomMap-both")
        print(f"both in one folder have {has(root / 'both')}")
        game, held = made_up_game(root / "game"), []
        install(path, game)
        order = [game / f for f in parse_folder_names((game / "Memoria.ini").read_text(encoding="utf-8"))]
        top = next(m for m in order if sound.manifest_override_path(m).is_file())
        print(f"in folders of their own the game reads the list of {top.name}: {has(top, order)}")
        for _again in range(3):
            held.append(len(list((path.parent / "lamp" / "dist").rglob("*.ogg"))))
            campaign.build_campaign(path.parent / "lamp" / "campaign.toml")
        print(f"lamp built once, twice, three times holds {held} songs")


def wipe(root: Path) -> None:
    """Somebody in the middle of the original game walks into the hub, visits a story of the author's own rooms that starts
    afresh at every visit, and goes home."""
    kw = dict(cards={"arcade": "resume = false\n"})
    dists, _rooms = release(root, [("arcade", 2), ("rain", 1)], **kw)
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


def foreign(root: Path) -> None:
    one, _rooms = release(root / "m1", [("lamp", 3), ("rain", 2)])
    two, rooms = release(root / "m2", [("salt", 3), ("bell", 2)])
    game = _playthrough.Built(*one).enter(HUB_ID, 0).talk("Lamp")
    for b in rooms["SALT_0"][:25]:
        game[f"Global.Bit[{b}]"] = 1
    game.enter(6002, 3).enter(HUB_ID, home.END_ENTRANCE).talk("Rain").enter(HUB_ID, 0)
    new = loaded(two, game).talk()
    menu = new.shown[-1][1]
    new.talk("Bell")
    asked = "starts" if new.at != HUB_ID else f"asks {new.shown[-1][1]}"
    new.enter(HUB_ID, 0).talk("Salt" if "Salt" in menu else "Salt (finished)")
    print(f"A save of one hub, opened with another hub whose room has the same id. Its menu: {menu}\n"
          f"   Bell, which nobody ever began, {asked}\n"
          f"   things already done in Salt once it is picked, by room: {done(new, rooms, 'salt') or 'none'}")


def authors(root: Path) -> None:
    """Two people publish a hub each, with room ids of their own. A player installs both."""
    game = made_up_game(root / "game")
    for who, start, hub_id in (("anna", 6000, HUB_ID), ("ben", 7000, HUB_ID + 1)):
        path = hub(root / who, [(who, 1), (f"{who}2", 1)], start=start, step=40, hub_id=hub_id,
                   extra={f"{who.upper()}_0": once(f"{who.title()} wrote this.")})
        _camera(root / who)
        install(path, game)
    order = parse_folder_names((game / "Memoria.ini").read_text(encoding="utf-8"))
    room = next(ln.split() for ln in (game / "FF9CustomMap-anna" / "DictionaryPatch.txt").read_text().splitlines()
                if ln.startswith("FieldScene 6000 "))
    block = int(room[-1])
    shown = next(game / f for f in order if block in blocks_at(game / f))
    text = next(shown.rglob(f"us/field/{block}.mes")).read_text(encoding="utf-8")
    print(f"Both hubs are installed. Anna's first room, field 6000, has its dialogue under {block} and shows: "
          f"{next(who for who in ('Anna', 'Ben') if f'{who} wrote this.' in text)} wrote this. "
          f"New hubs get their field from their name: The Lamp Hub {_hub.own_id('The Lamp Hub')}, The Rain Hub "
          f"{_hub.own_id('The Rain Hub')}")


def cards(root: Path) -> None:
    """Two campaigns with a start card each, installed without a hub, visited in one save."""
    for what in ("cards typed by hand, without a start_flag", "cards that the kit wrote"):
        kit = what.endswith("wrote")
        path = hub(root / what, [("lamp", 1), ("rain", 1)], start=6000, step=40, card=not kit)
        if kit:
            write_down(path)
        path.unlink()                                                                        # no hub
        dists = []
        for k, name in enumerate(("lamp", "rain")):
            file = root / what / name / "campaign.toml"
            if kit:
                card = {"party": [PARTY[k]], "scenario": 1000 + k}
                file.write_text(campaign.set_start(file.read_text(encoding="utf-8"), room=f"{name.upper()}_0", entrance=0,
                                                   card=card, folder=file.parent), encoding="utf-8")
            dists.append(root / what / f"dist_{name}")
            campaign.build_campaign(file, out=dists[-1])
        game, seen = _playthrough.Built(*dists), []
        for room in (6000, 6040):
            game.enter(room, 0)
            seen.append((game.party, game["Global.UInt16[0]"]))
        print(f"{what}: party and story point in the first campaign: {seen[0]}; in the second, whose card says {PARTY[1]} (4) "
              f"and 1001: {seen[1]}")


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
    dists, rooms = release(root, stories)
    of = {n: [b for room, bits in rooms.items() if room.startswith(f"{n.upper()}_") for b in bits] for n, _r in stories}
    loads = 0
    game, first = _playthrough.Built(*dists), {n: 6000 + 40 * k for k, (n, _r) in enumerate(stories)}
    me, left, saves = dict(party=[0, 1], beat=4321), {}, []         # who the player is at home, and in each story they left
    game.places, game["Global.UInt16[0]"] = [0, 1, None, None], me["beat"]
    game.enter(HUB_ID, 0)

    def done(name):
        return {b for b in of[name] if game[f"Global.Bit[{b}]"]}

    def right(who, room):
        now = (game.at, sorted(game.party), game["Global.UInt16[0]"])
        assert now == (room, sorted(who["party"]), who["beat"]), (now, who, room)
        for n in of:
            assert done(n) == left.get(n, {"done": set()})["done"], f"flags of {n}"
    for _ in range(steps):
        right(me, HUB_ID)
        if saves and dice.random() < .1:                            # an older save, made at home
            game.save[:], places, me, left = (x() for x in dice.choice(saves))
            game.places, loads = places, loads + 1
            right(me, HUB_ID)
        name, rows = dice.choice(list(of)), ()
        if name in left:
            rows = ("Start over", "Yes, start over") if dice.random() < .2 else ("Continue",)
        game.talk(name.title() + (" (finished)" if name in left and left[name]["ended"] else ""), *rows)
        k = list(of).index(name)
        if "Continue" not in rows:
            left[name] = dict(party=[{"vivi": 1, "freya": 4, "steiner": 3, "garnet": 2}[PARTY[k]]], beat=1000 + k, done=set(),
                              room=first[name], ended=name in left and left[name]["ended"])
        here = left[name]
        right(here, here["room"])
        for _ in range(dice.randrange(6)):
            b = dice.choice(of[name])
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
    rooms, _flags = built(hub(root / "play", [("lamp", 2), ("rain", 1)], menu=tries['a story of the menu, requires_flag = '
                                                                                   '"lamp.finished"']))
    game = _playthrough.Built(*rooms).enter(HUB_ID, 0)
    print(f"The menu at first:            {game.talk('Stay').shown[-1][1]}")
    print(f"... home from the lamp:       {game.talk('Lamp').enter(HUB_ID, 0).talk('Stay').shown[-1][1]}")
    print(f"... and once it is finished:  {game.talk('Lamp', 'Continue').enter(HUB_ID, home.END_ENTRANCE).talk('Stay').shown[-1][1]}")


def town(root: Path) -> None:
    """Can a hub have several rooms, and what becomes of a story when the player gets into the second one?"""
    path = hub(root, [("lamp", 2), ("rain", 1)])
    journeyconvert.apply(journeyconvert.more_rooms(path))
    folder = path.parent / journey.load_journeys(path).hub_campaign
    inn = campaign.add_field(campaign.load_campaign(folder / "campaign.toml"), folder, name="INN")
    put(folder / inn.toml_rel, f'[field]\nid = {inn.new_id}\nname = "INN"\narea = 11\n\n{BODY}')
    errors, _warnings = journey.lint_manifest(journey.load_journeys(path), rooms=True)
    print(f"The hub's room and an inn, after `convert-journey --more-rooms` and `add-field`: {errors or 'accepted'}")
    rooms, _flags = built(path)
    game = _playthrough.Built(*rooms).enter(HUB_ID, 0).talk("Lamp")
    print(f"In the lamp:            field {game.at}, party {game.party} (0 is Zidane)")
    game.enter(inn.new_id, 0)
    print(f"Straight into the inn:  field {game.at}, party {game.party}")
    game.enter(HUB_ID, 0).talk("Lamp", "Continue")
    print(f"Continue in the hub:    field {game.at}, party {game.party}")


def original(root: Path) -> None:
    """Can the hub offer the original game, and what does it find in the save?"""
    path = hub(root, [("lamp", 2), ("rain", 1)], menu='\n[[npc]]\nname = "keeper"\nmodel = 220\npos = [0, -400]\n'
                                                      '\n[journey_menu]\nnpc = "keeper"\noriginal_game = true\n')
    rooms, _flags = built(path)
    game = _playthrough.Built(*rooms).enter(HUB_ID, 0)
    game.rooms[home.ORIGINAL_ROOM] = b"\x04"                                  # the room itself is the game's: not here
    lo, hi = home.GAME_FLAGS
    for i in range(lo, hi + 1, 7):                                            # what a slice, or an earlier game, may have left
        game[f"Global.Bit[{i}]"] = 1
    game.talk("Lamp").enter(HUB_ID, 0).talk(home.WORDS["original_game"], home.WORDS["begin"])
    print(f"The row asks: {game.shown[-1]}")
    print(f"The player is in field {game.at} by entrance {game['Global.Int16[2]']}, at story {game['Global.UInt16[0]']}, with "
          f"{game.party} (0 is Zidane). Of the game's {hi + 1 - lo} story flags {sum(game.flags(*range(lo, hi + 1)))} are set.")
    print(f"Back in the hub the lamp can go on: {'Continue' in game.enter(HUB_ID, 0).talk('Lamp', 'Not now').shown[-1][1]}")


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
        walked = [w for w in warnings if "walks as him" in w]
        said = errors + [w for w in warnings if "leads back to the hub" not in w and w not in walked]      # (true of all of these)
        print(f"{what}: {said or 'not a word'}")
    print(f"a party without the one who is walked: {walked[:1] or 'not a word'}")
    dists, _rooms = release(root / "walk", [("lamp", 1), ("rain", 1)])
    script = EbScript.from_bytes(next(dists[0].rglob("us/EVT_LAMP_0.eb.bytes")).read_bytes())
    entries = [[ins for f in e.funcs for ins in disasm.iter_code(script.data[f.abs_start:f.abs_end], 0, f.abs_end - f.abs_start)]
               for e in script.entries if not e.empty]
    player = next(ops for ops in entries if any(ins.op == 0x2C for ins in ops))
    print(f"The party of the first story is {PARTY[0]}. In its rooms the player walks as model "
          f"{next(ins.args[0] for ins in player if ins.op == 0x2F)} (98 is Zidane, 8 is Vivi)")


PARTS = {f.__name__: f for f in (room, grows, fills, update, event, clone, chests, wipe, foreign, authors, cards, apart,
                                  finished, town, original, unsaid, battle, songs)}


def run(name: str) -> str:
    """One part -> what it printed."""
    out = io.StringIO()
    with redirect_stdout(out), pytest.MonkeyPatch.context() as patch, tempfile.TemporaryDirectory(prefix="hub-growth-") as d:
        _playthrough.stand_in(patch)
        patch.setattr(placeholder, "write_placeholders", lambda *a, **k: None)     # the picture of a new room: slow, not needed
        PARTS[name](Path(d))
    return out.getvalue()


def main() -> int:
    names = sys.argv[1:] or [*PARTS]
    with ProcessPoolExecutor(max_workers=min(len(names), os.cpu_count() or 1, 4)) as pool:
        for name, text in zip(names, pool.map(run, names)):
            print(f"[{name}]\n{text}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
