"""A game copy that runs ITS OWN engine build, beside the live install and without touching it.

    py engine_root.py ensure   [--root R] [--output O] [--mods]     # build it, or repair every drift
    py engine_root.py verify   [--root R] [--output O] [--mods]
    py engine_root.py boot     [--root R] [--output O] [--mods] [--field N]   # harness smoke test on that engine
    py engine_root.py play     [--root R] [--output O] [--mods] -- <play.py arguments>   # a scenario or --suite on it
    py engine_root.py duo      [--root R] [--output O] [--mods] -- <duo.py arguments>    # two paired games on it
    py engine_root.py teardown [--root R]

An ordinary instance root (tools/harness/instance.py) JUNCTIONS StreamingAssets, the root FF9_Data and x64's Managed and
Plugins to the install, on purpose: one engine rebuild reaches every root. That is the wrong shape for trying a
DIFFERENT engine. This root keeps the instance tool's laws (the claim, the armed launch, the teardown, the parked
[Netsync]) and owns everything an engine build installs, laid out from upstream's own list
(Memoria.MSBuild/DeploymentFileSet.cs), which is also what the patcher packs:

* ``StreamingAssets`` is a REAL folder. The folders the build ships (Assets, Data, Scripts, Shaders) are copied from the
  build ALONE, as a clean install would have them; the game's loose files (the p0data archives) are copied from the
  install; every other folder is a junction to the install's.
* ``FF9_Data`` and ``x64/FF9_Data/{Managed,Plugins}`` are real copies of the install's with the build's files on top.
* ``--mods`` junctions the install's mod folders and keeps its ``[Mod] FolderNames``; without it the root boots the
  bare game on the new engine, which is the first question to ask.

NEVER point play.py's ``--instance`` at this root: a plain Instance sees a real StreamingAssets where it wants a
junction and refuses. Drive it through ``boot`` here (or ``Session(instance=EngineRoot(...))``).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "ff9mapkit"))

from harness.instance import INSTANCES_HOME, Instance, InstanceError, _is_reparse  # noqa: E402

OUTPUT = Path("C:/gd/FFIX/Memoria-spike/Output")
ROOT = INSTANCES_HOME / "rebased"
MANAGED = ("Assembly-CSharp.dll", "Memoria.Prime.dll", "UnityEngine.UI.dll", "XInputDotNetPure.dll",
           "Newtonsoft.Json.dll", "System.Runtime.Serialization.dll")
PLUGINS = {"JoyShockLibrary.dll": "JoyShockLibrary/x64/JoyShockLibrary.dll",
           "soloud.dll": "Global/Sound/SoLoud/x64/soloud.dll",
           "SaXAudio.dll": "Global/Sound/SaXAudio/x64/SaXAudio.dll"}
XAUDIO = "Global/Sound/SaXAudio/x64/XAudio2_9.dll"
OWN_LINKS = ("StreamingAssets", "FF9_Data", "x64/FF9_Data/Managed", "x64/FF9_Data/Plugins")


def _files(top: Path):
    """Every real file under ``top``, never through a reparse point."""
    for p in sorted(top.iterdir()):
        if _is_reparse(p):
            continue
        if p.is_dir():
            yield from _files(p)
        elif p.is_file():
            yield p


class EngineRoot(Instance):
    def __init__(self, root, output=OUTPUT, *, mods: bool = False, **kw):
        super().__init__(root, **kw)
        self.output = Path(output)
        self.mods = mods
        if not mods:
            self.extra_overlay = {"Mod": {"FolderNames": "", "Priorities": ""}}

    def folder_names(self) -> list[str]:
        return super().folder_names() if self.mods else []

    def plan(self):
        out, inst, root = self.output, self.install, self.root
        missing = [f for f in (*MANAGED, *PLUGINS.values(), XAUDIO, "StreamingAssets", "FF9_Data") if not (out / f).exists()]
        if missing:
            raise InstanceError(f"{out} is not a full engine build: missing {missing}")
        pl = super().plan()
        for rel in OWN_LINKS:
            pl.links.pop(root / rel, None)

        sa_own = sorted(p.name for p in (out / "StreamingAssets").iterdir() if p.is_dir())
        for p in sorted((inst / "StreamingAssets").iterdir()):
            if p.is_dir():
                if p.name not in sa_own:
                    pl.links[root / "StreamingAssets" / p.name] = p            # stock / shared content: a junction
            elif p.is_file():
                pl.copies[root / "StreamingAssets" / p.name] = p               # the p0data archives: real copies
        for src in _files(out / "StreamingAssets"):                            # the build's own, and nothing else
            pl.copies[root / "StreamingAssets" / src.relative_to(out / "StreamingAssets")] = src

        for top, over in ((inst / "FF9_Data", out / "FF9_Data"),):
            for src in (*_files(top), *_files(over)):                          # the build's files win (later)
                base = top if top in src.parents else over
                pl.copies[root / "FF9_Data" / src.relative_to(base)] = src

        managed, plugins = inst / "x64/FF9_Data/Managed", inst / "x64/FF9_Data/Plugins"
        stale = {m + ".mdb" for m in MANAGED}                                  # symbols of the DLLs being replaced
        for src in _files(managed):
            if src.name not in stale:
                pl.copies[root / "x64/FF9_Data/Managed" / src.relative_to(managed)] = src
        for name in MANAGED:
            pl.copies[root / "x64/FF9_Data/Managed" / name] = out / name
        for src in _files(plugins):
            pl.copies[root / "x64/FF9_Data/Plugins" / src.relative_to(plugins)] = src
        for name, rel in PLUGINS.items():
            pl.copies[root / "x64/FF9_Data/Plugins" / name] = out / rel
        pl.copies[root / "x64" / "XAudio2_9.dll"] = out / XAUDIO
        return pl


class InstallRoot(EngineRoot):
    """The same layout (real, owned engine folders; junctions only for the big shared ones) filled from the INSTALL
    itself: a game copy on the install's OWN base. It is what tools/deploy_memoria_full.py is rehearsed on: a real
    old-base install's files, none of them shared with the install. ``--from-install`` on the command line."""

    def plan(self):
        out, inst, root = self.output, self.install, self.root
        pl = Instance.plan(self)
        for rel in OWN_LINKS:
            pl.links.pop(root / rel, None)
        own = {p.name for p in (out / "StreamingAssets").iterdir() if p.is_dir()}
        for p in sorted((inst / "StreamingAssets").iterdir()):
            if p.is_dir() and p.name not in own:
                pl.links[root / "StreamingAssets" / p.name] = p
            elif p.is_dir():
                for src in _files(p):
                    pl.copies[root / "StreamingAssets" / src.relative_to(inst / "StreamingAssets")] = src
            elif p.is_file():
                pl.copies[root / "StreamingAssets" / p.name] = p
        for sub in ("FF9_Data", "x64/FF9_Data/Managed", "x64/FF9_Data/Plugins"):
            for src in _files(inst / sub):
                pl.copies[root / sub / src.relative_to(inst / sub)] = src
        return pl


def boot(er: EngineRoot, field) -> int:
    from harness import Session
    from play import smoke
    label = "rebased-" + ("mods" if er.mods else "bare")
    with Session(label=label, instance=er) as g:
        smoke(g, field)
        st = g.state
        print(f"[boot] engine protocol {getattr(st, 'protocol', '?')}  field {getattr(st, 'field', '?')}  "
              f"ui {st.ui_state}  frame {st.frame}")
        run_dir = Path(g.run_dir)
    import json
    rep = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    print(f"[boot] verdict {rep.get('verdict', rep.get('passed'))}  artifacts: {run_dir}")
    return 0 if rep.get("verdict", "pass" if rep.get("passed") else "fail") == "pass" else 1


def play(root, output, mods: bool, rest) -> int:
    """tools/play.py with every argument passed through, driving THIS root. play.py and Session build their Instance from
    a path, so for this process (which drives nothing else) the class they construct is swapped for one bound to the
    build: the refresh before the launch then repairs the root as an engine root, not as a plain one."""
    import harness.instance as hi

    class Bound(EngineRoot):
        def __init__(self, r, **kw):
            super().__init__(r, output, mods=mods, **kw)

    hi.Instance = Bound
    import play as play_py
    return play_py.main([*rest, "--instance", str(root)])


def duo(root, output, mods: bool, rest) -> int:
    """tools/harness/duo.py (two paired games) with BOTH roles on this engine: the host from ``root``, the guest from
    ``<root>-guest`` (built the same way on first use). Every other argument is passed through."""
    import harness.duo as duo_py
    import harness.instance as hi

    class Bound(EngineRoot):
        def __init__(self, r, **kw):
            super().__init__(r, output, mods=mods, **kw)

    hi.Instance = duo_py.Instance = Bound
    guest = Path(str(root) + "-guest")
    for r in (root, guest):
        Bound(r).ensure()
    return duo_py.main([*rest, "--host", str(root), "--guest", str(guest)])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("verb", choices=("ensure", "verify", "boot", "play", "duo", "teardown", "plan"))
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--output", default=str(OUTPUT))
    ap.add_argument("--mods", action="store_true")
    ap.add_argument("--from-install", action="store_true", help="fill the owned folders from the INSTALL (its own base)")
    ap.add_argument("--field", type=int, default=None)
    a, rest = ap.parse_known_args(argv)
    if a.verb == "play":
        return play(a.root, a.output, a.mods, [x for x in rest if x != "--"])
    if a.verb == "duo":
        return duo(a.root, a.output, a.mods, [x for x in rest if x != "--"])
    if rest:
        ap.error(f"unrecognised arguments: {rest}")
    er = (InstallRoot if a.from_install else EngineRoot)(a.root, a.output, mods=a.mods)
    if a.verb == "plan":
        pl = er.plan()
        size = sum(s.stat().st_size for s in pl.copies.values())
        print(f"{len(pl.links)} junctions, {len(pl.copies)} copies, {size / 2**30:.2f} GB")
        for link, tgt in sorted(pl.links.items()):
            print(f"  J {link.relative_to(er.root)} -> {tgt}")
        from_build = sum(1 for s in pl.copies.values() if er.output in s.parents)
        print(f"  {from_build} files come from the build, {len(pl.copies) - from_build} from the install")
        return 0
    if a.verb == "ensure":
        for line in er.ensure():
            print(" ", line)
    if a.verb in ("ensure", "verify"):
        bad = er.verify()
        print("verify:", "clean" if not bad else "; ".join(bad))
        return 1 if bad else 0
    if a.verb == "teardown":
        print(er.teardown())
        return 0
    return boot(er, a.field)


if __name__ == "__main__":
    sys.exit(main())
