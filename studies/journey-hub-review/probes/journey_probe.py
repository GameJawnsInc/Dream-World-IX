"""Re-run the findings of ../REVIEW.md that can be checked without the game.

    python studies/journey-hub-review/probes/journey_probe.py              # every check
    python studies/journey-hub-review/probes/journey_probe.py seed-drop    # one of them

Each check builds small projects in a temporary folder with the kit's own code, runs the kit's own code on
them, and prints PRESENT (the defect is still there) or GONE. The exit code is the number still PRESENT.

No FF9 install is needed, only pytest. Where a build would need files from the game, a STAND-IN build writes text
files that only say whose script or dialogue they are. Everything the checks judge is the kit's real code: ids,
names, flag and text windows, lint, the deploy plan, the collision checks, the merge and the install.
"""
from __future__ import annotations

import contextlib
import io
import os
import shutil
import sys
import tempfile
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[3]
KIT = ROOT / "ff9mapkit"
sys.path[:0] = [str(KIT), str(KIT / "tests")]
WORK = Path(tempfile.mkdtemp(prefix="journey-probe-"))
os.environ["HOME"] = os.environ["LOCALAPPDATA"] = str(WORK / "home")      # never the user's own prefs or caches

from _ebengine import Engine                                                                       # noqa: E402
from ff9mapkit import build as B, campaign as C, cli, deploy as D, hub as H, journey as J, newgame as N, pack  # noqa: E402
from ff9mapkit.config import LANGS, ModLayout                                                     # noqa: E402
from ff9mapkit.content import choice                                                              # noqa: E402
from ff9mapkit.eb import EbScript                                                                 # noqa: E402

HUB = '''[hub]
name = "PROBE_HUB"
id = 5900
borrow_bg = "GRGR_MAP420_GR_CEN_0"
area = 21
borrow_field = 950
camera = "camera_hub.bgx"
player_spawn = [200, 127]
narrator_pos = [600, 127]
'''
DOOR = "\n[[gateway]]\nto = {to}\nentrance = 0\nzone = [[-1100, 250], [1100, 250], [1100, 100], [-1100, 100]]\n"


def quiet(fn, *a, **k):
    """Run ``fn`` with its prints captured -> (result, the text it printed)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        r = fn(*a, **k)
    return r, buf.getvalue()


def campaign(root: Path, folder: str, id_base: int, rooms, *, mod_folder=None, doors=None) -> Path:
    """A hand-made campaign: the kit's own ``new-campaign`` + ``add-field`` per room."""
    d = root / folder
    plan = C.new_campaign(folder, mod_folder or f"FF9CustomMap-{folder}", d, id_base=id_base)
    for r in rooms:
        m = C.add_field(plan, d, name=r)
        if doors and r in doors:
            p = d / m.toml_rel
            p.write_text(p.read_text(encoding="utf-8") + DOOR.format(to=doors[r]), encoding="utf-8")
    return d


def journeys(root: Path, rows: str) -> J.JourneyManifest:
    p = root / "journeys.toml"
    p.write_text(HUB + rows, encoding="utf-8")
    return J.load_journeys(p)


def fake_game(where: Path) -> Path:
    game = where / "game"
    (game / "StreamingAssets").mkdir(parents=True)
    (game / "FF9_Launcher.exe").write_bytes(b"")
    (game / "Memoria.ini").write_text('[Mod]\nFolderNames = "MoguriMain"\nPriorities = "MoguriMain"\n')
    return game


@contextlib.contextmanager
def stand_in_builds(*, rooms=True):
    """Swap only the byte-producing builds: a room's script and dialogue say whose they are. ``rooms=False``: the
    campaigns build for real, only the hub (whose camera comes from the game) is a stand-in."""
    def build_campaign(campaign_path, out=None, *, own_text_blocks=False, **_):
        campaign_path, out = Path(campaign_path), Path(out)
        plan = C.load_campaign(campaign_path)
        shutil.rmtree(out, ignore_errors=True)
        projs = [real_load(campaign_path.parent / m.toml_rel) for m in plan.members]
        if own_text_blocks:
            C._own_text_blocks(projs)                                      # the kit's own rule
        lay, lines = ModLayout(out), []
        for m, p in zip(plan.members, projs):
            f = p.raw["field"]
            who = f"{campaign_path.parent.name}/{m.name}"
            for lang in LANGS:
                e = lay.eventbinary_field_dir / lang / f"EVT_{f['name']}.eb.bytes"
                t = lay.text_field_dir(lang) / f"{p.text_block}.mes"
                for path in (e, t):
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(who)
            lines.append(f"FieldScene {m.new_id} {f['area']} {f['name']} {f['name']} {p.text_block}")
        (out / "DictionaryPatch.txt").write_text("\n".join(lines) + "\n")
        (out / "ModDescription.xml").write_text("<Mod/>")
        return {"warnings": []}

    def build_mod(projs, out, **k):                                        # the hub: one registration, no assets
        if projs[0] is not hub:
            return saved[1][2](projs, out, **k)
        Path(out).mkdir(parents=True, exist_ok=True)
        (Path(out) / "DictionaryPatch.txt").write_text("FieldScene 5900 21 PROBE_HUB GRGR 5900\n")
        return {"warnings": []}

    hub, real_load = SimpleNamespace(), B.FieldProject.load
    saved = [(C, "build_campaign", C.build_campaign), (B, "build_mod", B.build_mod),
             (J, "generate_hub", J.generate_hub), (D, "_install_hub", D._install_hub),
             (N, "wire_from_stock", N.wire_from_stock)]
    C.build_campaign, B.build_mod = build_campaign if rooms else C.build_campaign, build_mod
    N.wire_from_stock = lambda *a, **k: {"ok": True, "revert": None}
    J.generate_hub = lambda *a, **k: {"spec": SimpleNamespace(camera="camera_hub.bgx"), "path": Path("hub.field.toml"),
                                      "home": None, "flag_names": {}, "sets": frozenset(), "said": []}
    D._install_hub = lambda *a, **k: None
    B.FieldProject.load = staticmethod(lambda p, *a, **k: hub if Path(p).name == "hub.field.toml" else real_load(p, *a, **k))
    try:
        yield
    finally:
        for obj, name, fn in saved:
            setattr(obj, name, fn)
        B.FieldProject.load = staticmethod(real_load)


def install(man, root: Path, *, single: bool):
    """The kit's real journey install into a stand-in game -> (exit code, printed text, game folder, plan)."""
    game, plan = fake_game(root), J.build_deploy_plan(man)
    said: list = []
    kw = dict(game=game, newgame="none", hub_out=root / "hub.field.toml", backups_dir=root / "backups",
              reverts_dir=root / "reverts", out=lambda m="": said.append(str(m)),
              err=lambda m="": said.append(str(m)))
    with stand_in_builds():
        if single:
            (rc, _), _p = quiet(D._apply_journey_single, man, plan, single_folder=None, allow_collision=False, **kw)
        else:
            (rc, _), _p = quiet(D._apply_journey, man, plan, **kw)
    return rc, "\n".join(said), game, plan


def fork(d: Path, room: str) -> None:
    """Make a room of a campaign made here a fork of a room whose script does nothing, so it builds without the game."""
    from test_eblint import _eb
    p = next(d.rglob(f"{room.lower()}.field.toml"))
    (p.parent / "donor.bin").write_bytes(_eb(b"\x04"))
    p.write_text(p.read_text(encoding="utf-8") + '\n[verbatim_eb]\nbin = "donor.bin"\ndonor = 300\n', encoding="utf-8")


def walk_in(root: Path, room: str, newgame: str):
    """Install the journeys of ``root`` for real, New Game wired to ``newgame``. Returns what walking into ``room`` runs."""
    game = fake_game(root / f"via-{newgame}")
    with stand_in_builds(rooms=False):
        report, said = quiet(D.deploy_journey, root / "journeys.toml", game=game, apply=True, newgame=newgame,
                             hub_out=root / "hub.field.toml", backups_dir=game.parent / "backups",
                             reverts_dir=game.parent / "reverts")
    assert report["ok"], said
    eb = EbScript.from_bytes(next(game.rglob(f"EVT_{room}.eb.bytes")).read_bytes())
    f = eb.entry(0).func_by_tag(0)
    return lambda save: save.run(eb.data[f.abs_start:f.abs_end])


def pick(man, row: int) -> Engine:
    """New Game, then row ``row`` of the hub's menu: the save as the first room finds it."""
    opt = tomllib.loads(H.render_hub_field_toml(J.manifest_to_hub_spec(man)))["choice"][0]["options"][row]
    return Engine().run(choice.option_body({k: v for k, v in opt.items() if k not in ("text", "warp", "entrance")}))


def wrong_rooms(game: Path, order, owner) -> "tuple[list, list, int]":
    """What the engine would load for every installed room: files resolve BY NAME, the first folder wins.
    ``owner``: field id -> "campaign/room". Returns (rooms with a wrong script, with wrong dialogue, rooms)."""
    def first(rel):
        return next((game / f / rel for f in order if (game / f / rel).is_file()), None)
    lay, bad_script, bad_text, n = ModLayout(Path(".")), [], [], 0
    for folder in order:
        dp = game / folder / "DictionaryPatch.txt"
        for line in dp.read_text().splitlines() if dp.is_file() else []:
            if not line.startswith("FieldScene") or "PROBE_HUB" in line:
                continue
            _, fid, _area, _bg, evt, mes = line.split()
            n += 1
            who = owner[int(fid)]
            if first(lay.eventbinary_field_dir / "us" / f"EVT_{evt}.eb.bytes").read_text() != who:
                bad_script.append(who)
            if first(lay.text_field_dir("us") / f"{mes}.mes").read_text() != who:
                bad_text.append(who)
    return bad_script, bad_text, n


def owners(root: Path, folders) -> dict:
    return {m.new_id: f"{f}/{m.name}" for f in folders for m in C.load_campaign(root / f / "campaign.toml").members}


# ---- the checks: each returns (still present?, one plain line of evidence) ----
def two_stories(root):
    """A4. Two journeys of two campaigns each in one hub, installed as one folder."""
    names = ("alpha_one", "alpha_two", "beta_one", "beta_two")
    for i, f in enumerate(names):
        campaign(root, f, 6000 + 100 * i, [f"{f.upper()}_A", f"{f.upper()}_B"])
    man = journeys(root, "".join(f'\n[[journey]]\nid = "{s}"\nname = "{s}"\ncampaigns = ["{s}_one", "{s}_two"]\n'
                                 f'entry = {{ campaign = "{s}_one", field = "{s.upper()}_ONE_A" }}\n'
                                 for s in ("alpha", "beta")))
    errors, _w = J.lint_manifest(man)
    rc, _said, game, _plan = install(man, root, single=True)
    folder = next(p.name for p in game.iterdir() if p.is_dir() and p.name.startswith("FF9CustomMap"))
    _s, text, n = wrong_rooms(game, [folder], owners(root, names))
    return bool(text) and rc == 0, (f"lint errors {len(errors)}, install exit code {rc}, but {len(text)} of {n} "
                                    f"rooms show the other story's dialogue")


def same_names(root):
    """A3. One journey whose two campaigns each have a ROOM1 and a ROOM2."""
    for i, f in enumerate(("village", "cave")):
        campaign(root, f, 6000 + 100 * i, ["ROOM1", "ROOM2"])
    man = journeys(root, '\n[[journey]]\nid = "story"\nname = "Story"\ncampaigns = ["village", "cave"]\n'
                         'entry = { campaign = "village", field = "ROOM1" }\n')
    errors, _w = J.lint_manifest(man)
    if errors:                                                             # deploy-journey stops on a lint error
        return False, f"refused by lint-journey: {errors[0].partition(' -- ')[0]}"
    rc, _said, game, plan = install(man, root, single=False)
    order = [plan.hub_folder] + [s.mod_folder for s in plan.campaign_steps]
    script, _t, n = wrong_rooms(game, order, owners(root, ("village", "cave")))
    return bool(script) and rc == 0, (f"lint errors 0, first install exit code {rc}, but {len(script)} "
                                      f"of {n} rooms run another room's script ({', '.join(script)})")


def seed_drop(root):
    """A1. A row's starting state, through the two commands that make a hub."""
    row = ('\n[[journey]]\nid = "dali"\nname = "Dali"\nentry = 4100\nset_scenario = 2600\n'
           'set_flags = [{ flag = 1204, value = 1 }]\nset_words = [{ byte = 210, value = 7 }]\n'
           'party_add = ["Vivi"]\nparty_remove = ["Steiner"]\n')
    man = journeys(root, row)
    errors, _w = J.lint_manifest(man)
    keys = ("set_flags", "set_words", "party_add", "party_remove")
    kept = {}
    for how, spec in (("gen-hub", H.load_journeys(root / "journeys.toml")),
                      ("assemble-journey", J.manifest_to_hub_spec(man))):
        opt = tomllib.loads(H.render_hub_field_toml(spec))["choice"][0]["options"][0]
        kept[how] = [k for k in keys if k in opt]
    lost = [k for k in kept["gen-hub"] if k not in kept["assemble-journey"]]
    return bool(lost), f"lint errors {len(errors)}; gen-hub writes {kept['gen-hub']}, assemble-journey loses {lost}"


STORY, FLAG = "Global.UInt16[0]", "Global.Bit[8720]"


def rewind(root):
    """A2. A journey's starting state when the player walks back into the first room."""
    fork(campaign(root, "alpha", 6000, ["A1"]), "A1")
    man = journeys(root, '\n[[journey]]\nid = "a"\nname = "A"\ncampaigns = ["alpha"]\nentry = { campaign = "alpha", '
                         'field = "A1" }\n  [journey.seed]\n  scenario = 100\n  flags = [{ flag = 8720, value = 0 }]\n')
    said, bad = [], False
    for newgame, how in (("hub", "through the hub"), ("entry", "straight into the room")):
        enter, save = walk_in(root, "A1", newgame), pick(man, 0) if newgame == "hub" else Engine()
        enter(save)
        first = save.scalars.get(STORY)
        save.scalars.update({STORY: 900, FLAG: 1})                                # the player plays on
        enter(save)                                                               # ... and comes back
        now = (save.scalars[STORY], save.scalars[FLAG])
        bad = bad or first != 100 or now != (900, 1)
        said.append(f"{how}: the story starts at {first}; coming back at 900 with a flag set gives {now[0]} and {now[1]}")
    return bad, "; ".join(said)


def shared_campaign(root):
    """A5. One campaign offered twice, with two different starts."""
    fork(campaign(root, "alpha_one", 6000, ["A1"]), "A1")
    fork(campaign(root, "alpha_two", 6100, ["A2"]), "A2")
    row = ('\n[[journey]]\nid = "{i}"\nname = "{i}"\ncampaigns = [{c}]\n'
           'entry = {{ campaign = "alpha_one", field = "A1" }}\n  [journey.seed]\n  scenario = {s}\n  party = [{p}]\n')
    man = journeys(root, row.format(i="normal", c='"alpha_one", "alpha_two"', s=100, p='"Zidane", "Vivi"')
                   + row.format(i="plus", c='"alpha_one"', s=5000, p='"Freya", "Steiner"'))
    errors, _w = J.lint_manifest(man)
    enter, beats = walk_in(root, "A1", "hub"), []
    for i in range(2):
        save = pick(man, i)
        enter(save)
        beats.append((save.scalars.get(STORY), sorted(save.party)))
    return beats != [(100, [0, 1]), (5000, [3, 4])], (f"lint errors {len(errors)}; starts asked for: 100 with Zidane and "
                                                      f"Vivi, 5000 with Freya and Steiner; got (story, party): {beats}")


def own_campaigns(root):
    """B1. Joining two hand-made campaigns: a door, a door and a seam, a link row."""
    row = '\n[[journey]]\nid = "s"\nname = "S"\ncampaigns = ["village", "cave"]\n' \
          'entry = {{ campaign = "village", field = "GATE" }}\n{link}'
    link = ('  [[journey.link]]\n  from = { campaign = "village", field = "GATE" }\n'
            '  to = { campaign = "cave", field = "MOUTH" }\n')
    from test_eblint import _eb
    said, bad, real = [], False, B.build_script
    for how in ("a door", "a door and a seam", "a link row"):
        r = root / how.split()[-1]
        campaign(r, "village", 6000, ["GATE"], doors=None if "link" in how else {"GATE": 6100})
        campaign(r, "cave", 6100, ["MOUTH"])
        if "seam" in how:
            p = r / "village" / "campaign.toml"
            p.write_text(p.read_text(encoding="utf-8") + '\n[[seam]]\nfrom = "GATE"\nto_real = 6100\nkind = "portal"\n',
                         encoding="utf-8")
        errors, warnings = J.lint_manifest(journeys(r, row.format(link=link if "link" in how else "")))
        if "link" in how:                                                 # no warp is made: the lint has to say so
            promise = any("inject a fresh warp" in w for w in warnings)
            said.append(f"{how}: the lint {'promises a warp that nothing makes' if promise else 'says that it does nothing'}")
            bad = bad or promise
            continue
        B.build_script = lambda *a, **k: _eb(b"\x04")                     # a blank room is one of the game's files
        try:
            with stand_in_builds(rooms=False):
                report, _text = quiet(D.deploy_journey, r / "journeys.toml", game=fake_game(r), apply=True,
                                      backups_dir=r / "backups", reverts_dir=r / "reverts")
        finally:
            B.build_script = real
        lost = any("unreachable" in w for w in warnings)
        said.append(f"{how}: lint errors {len(errors)}, the cave is {'un' * lost}reachable, "
                    f"the deploy {'installs both' if report['ok'] else 'refuses it'}")
        bad = bad or bool(errors) or lost or not report["ok"]
    return bad, "; ".join(said)


def defaults(root):
    """C2. Two campaigns made with the command's own defaults, each with the room it suggests next."""
    for f in ("village", "cave"):
        _rc, said = quiet(cli.main, ["new-campaign", str(root / f), "--name", f])
        quiet(cli.main, ["add-field", str(root / f / "campaign.toml"), "--name", said.split()[-1]])
    p = [C.load_campaign(root / f / "campaign.toml") for f in ("village", "cave")]
    same = [what for what, a in (("field id", [x.members[0].new_id for x in p]), ("mod folder", [x.mod_folder for x in p]),
                                 ("room name", [x.members[0].name for x in p])) if a[0] == a[1]]
    got = " and ".join(f"{x.members[0].name} ({x.members[0].new_id}, {x.mod_folder})" for x in p)
    return bool(same), f"{'the same ' + ', '.join(same) if same else 'nothing in common'}: {got}"


def map_doors(root):
    """C1. Doors the author drew, as the campaign's Map and lint see them."""
    def drawn(folder, plan):
        """(room, room) for every [[gateway]] in the rooms' own files, read here and not by the code under test."""
        rooms, flags = {m.new_id: m.name for m in plan.members}, {f["name"]: f["index"] for f in plan.flags}
        ways = [(m.name, rooms.get(row.get("to"))) for m in plan.members
                for g in B.FieldProject.load(folder / m.toml_rel, flag_names=flags).raw.get("gateway", [])
                for row in (g, *g.get("later", []))]
        return {(a, b) for a, b in ways if b and a != b}

    d = campaign(root, "two", 6300, ["PORCH", "HALL"], doors={"PORCH": 6301, "HALL": 6300})
    g = C.campaign_graph(C.load_campaign(d / "campaign.toml"))
    said = [f"new campaign with a door each way: {len(g.unreachable)} of 2 rooms 'unreachable'"]
    bad = bool(g.unreachable)
    for name, rel in (("Highgale", "studies/aerie-campaign"), ("Stolen Ember", "examples/stolen-ember"),
                      ("Black Lantern Village", "studies/village-cave-campaign")):
        path = ROOT / rel / "campaign.toml"
        if path.is_file():
            plan = C.load_campaign(path)
            g, doors = C.campaign_graph(plan), drawn(path.parent, plan)
            missing = doors - {(n.name, e["to"]) for n in g.nodes for e in n.out_edges}
            said.append(f"{name}: {len(plan.members)} rooms, {len(doors)} connected pairs in their files, "
                        f"{len(missing)} not shown, {len(g.unreachable)} 'unreachable'")
            bad = bad or bool(missing)
    return bad, "; ".join(said)


def lint_scope(root):
    """C3. lint-campaign on a campaign with a door that cannot build."""
    d = campaign(root, "two", 6300, ["PORCH", "HALL"], doors={"PORCH": '"HALL"'})
    rc, said = quiet(cli.main, ["lint-campaign", str(d / "campaign.toml")])
    problems = [p for p in B.validate(B.FieldProject.load(d / C.load_campaign(d / "campaign.toml").members[0].toml_rel))
                if "gateway" in p]
    return rc == 0 and bool(problems), f"lint-campaign exit code {rc} ({said.strip().splitlines()[-1]}); the build's own " \
                                       f"check of that room: {problems[0][:70] if problems else 'no problem'}..."


def ending_id(root):
    """A7. Field id 16000, which the engine treats as the game's ending."""
    try:
        pack.check_custom_id(16000)
    except ValueError as e:
        return False, f"refused: {e}"
    return True, "id 16000 is accepted like any other room id"


SCENE = '\n[[cutscene]]\nsteps = [{ say = "What a place." }]\n'


def room_alone(root):
    """N1. The rooms of a campaign, each checked and built by itself as `ff9mapkit deploy <room> --id N` does."""
    from tests._playthrough import Built, stand_in
    from tests.test_journey_doors import BODY, DOOR
    from tests.test_journeystart import _campaign
    d = _campaign(root, "ember", 6000, ["ONE", "TWO", "GATE"], flags=[{"name": "bridge_down", "index": 11000}],
                  extra={"ONE": BODY + SCENE, "TWO": BODY + SCENE,
                         "GATE": BODY + DOOR.format(6000, 0) + 'requires_flag = "bridge_down"\n'})
    said, seen = [], {}
    try:
        B.FieldProject.load(d / "GATE" / "GATE.field.toml")
    except ValueError as e:
        said.append(f"a room that names a flag of its campaign does not load: {str(e).split('.')[0]}")
    with pytest.MonkeyPatch.context() as mp:
        stand_in(mp)
        C.build_campaign(d / "campaign.toml", out=root / "whole")
        for room in ("ONE", "TWO"):
            B.build_mod([B.FieldProject.load(d / room / f"{room}.field.toml")], root / room, mod_name="M")
    for how, dists in (("in the campaign", ["whole"]), ("each by itself", ["ONE", "TWO"])):
        g = Built(*(root / x for x in dists))
        g.enter(6000, 0).watch().enter(6001, 0).watch()
        seen[how] = len(g.shown)
    said.append("two rooms with one opening scene each, played in one save: "
                + ", ".join(f"{n} of 2 scenes play {how}" for how, n in seen.items()))
    return len(said) > 1 or seen["each by itself"] < 2, "; ".join(said)


def one_bag(root):
    """N2. The levels and the gil of the save that a hub is in, after a visit to one of its stories."""
    from tests import test_home_hub as T
    from tests._playthrough import stand_in
    T._aerie(root, extra={"LIFT": "\n[[on_entry]]\nflag = 11010\nlevels = { freya = 22 }\ngil = 2500\ntop_up = true\n"})
    freya, path = T.FREYA, T._write(root, T.ROWS.split("\n\n")[0])
    with pytest.MonkeyPatch.context() as mp:
        stand_in(mp)
        g = T._play(path, party=(T.ZIDANE, freya))
    g.levels = {freya: 40}
    g.talk(T.AERIE, "Begin").enter(T.HUB_ID, 0)
    home, paid = g.levels[freya], 0
    for _ in range(3):
        g.gil = 0                                                          # all of it spent
        g.talk(T.AERIE, "Start over", "Yes, start over").enter(T.HUB_ID, 0)
        paid += g.gil
    return home != 40 or paid > 0, (f"Freya leaves home at level 40 and is at {home} when she is back; three times "
                                    f"'Start over' pay {paid} gil")


CHECKS = {f.__name__.replace("_", "-"): f for f in (seed_drop, rewind, same_names, two_stories, shared_campaign,
                                                    ending_id, own_campaigns, map_doors, defaults, lint_scope,
                                                    room_alone, one_bag)}


def main(argv) -> int:
    left = 0
    for name in argv or CHECKS:
        fn, root = CHECKS[name], WORK / name
        root.mkdir(parents=True)
        present, line = fn(root)
        left += present
        print(f"{'PRESENT' if present else 'GONE   '}  {name:16} {fn.__doc__.splitlines()[0]}\n{'':27}{line}")
    print(f"\n{left} still present")
    return left


if __name__ == "__main__":
    try:
        code = main(sys.argv[1:])
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
    sys.exit(code)
