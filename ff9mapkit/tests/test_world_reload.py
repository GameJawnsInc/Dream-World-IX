"""The World tab's "Show in game": the running game re-reads the world map where it stands (rung C27).

`Session.world_reload` sends the harness verb `worldreload` (memoria-patch s170: the ~ menu's "Reload overworld on state"
onto the dispatcher the game is on now) and proves the reload by `world.ticks` restarting at 0, then the same world back on
the live map with its blocks loaded and its ticks running. `tools/world_reload.py` is that, then a teleport, then a settle;
before C27 it was a round trip through bench field 6603, which the 2026-11-08 world reset took away.

All against the protocol stand-in (tools/harness/fakegame.py): nothing is launched, nothing real is read.
"""
from __future__ import annotations

import pathlib
import sys
import time

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
from harness import HarnessError, Session                          # noqa: E402
from harness.fakegame import FakeGame                              # noqa: E402

import world_reload as WR                                          # noqa: E402


@pytest.fixture
def game(tmp_path):
    """A fake install root with a fake FF9 in it (the test_harness.py fixture's shape)."""
    (tmp_path / "x64").mkdir()
    (tmp_path / "x64" / "FF9.exe").write_bytes(b"MZ")
    (tmp_path / "x64" / "Memoria.log").write_text("fake log\n", encoding="utf-8")
    mod = tmp_path / "FF9CustomMap"
    mod.mkdir()
    (mod / "DictionaryPatch.txt").write_text("FieldScene 30810 11 CHEST_ROOM CHEST_ROOM 30810\n", encoding="utf-8")
    return tmp_path


def session(game_path, fake):
    """A Session wired to the stand-in: nothing is launched, nothing real is probed (save_dir pinned through the seam)."""
    return Session(game_path=game_path, run_dir=game_path / "run", save_dir=game_path / "player-saves",
                   pid_probe=lambda: [], launcher=lambda exe: fake.start(), boot_timeout=15.0, verbose=False)


def published(g, predicate, *, timeout=4.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        st = g.channel.state()
        if st is not None:
            try:
                if predicate(st):
                    return st
            except (TypeError, AttributeError, KeyError):
                pass
        time.sleep(0.01)
    raise AssertionError("the stand-in never published the change the test made")


def on_world(g, fake, *, x=1092.0, z=-788.0, world=9011, ticks=40):
    """New Game, then the stand-in on the live world map at (x, z), its world tick past ``ticks``."""
    g.newgame(settle=0)
    fake.world.update(id=world, x=x, z=z, vehicle=0)
    fake.ui_state = "WorldHUD"
    return published(g, lambda s: s.on_world and s.world_id == world and (s.world_ticks or 0) >= ticks, timeout=8.0)


def swallow_reload(fake, then=None):
    """The agent ACKS `worldreload` and does nothing else (or ``then()``): an engine that lies about the reload."""
    orig = fake._execute

    def execute(step):
        if step and step[0].lower() == "worldreload":
            fake._block(2)
            if then is not None:
                then()
            return None
        return orig(step)

    fake._execute = execute


def test_world_reload_is_proven_by_the_world_tick_restarting(game):
    fake = FakeGame(game)
    with session(game, fake) as g:
        before = on_world(g, fake).world_ticks
        st = g.world_reload()
        assert fake.world_reloads == 1
        assert st.on_world and st.world_id == 9011 and st.world_block_ready is not False
        assert 0 < st.world_ticks < before                   # it restarted, and it runs again
        assert (st.world_x, st.world_z) == (1092.0, -788.0)  # the stand-in keeps the place; the tool teleports after


def test_a_reload_the_engine_only_acks_is_a_failure_not_a_pass(game):
    """THE CHECK THAT CAN FAIL: an ack with no reload behind it must time out, never return a state."""
    fake = FakeGame(game)
    with session(game, fake) as g:
        on_world(g, fake)
        swallow_reload(fake)
        with pytest.raises(HarnessError, match="the reload never started"):
            g.world_reload(timeout=2.0)


def test_a_world_that_comes_back_as_another_state_is_an_error(game):
    """The verb promises no story change: a reload that lands on a different dispatcher is a finding, not a pass."""
    fake = FakeGame(game)
    with session(game, fake) as g:
        on_world(g, fake)

        def elsewhere():
            fake._wt["counter"] = 0
            fake.world["id"] = 9000

        swallow_reload(fake, then=elsewhere)
        with pytest.raises(HarnessError, match="came back as 9000, not 9011"):
            g.world_reload(timeout=4.0)


def test_an_engine_before_s170_is_told_how_to_get_the_verb(game):
    fake = FakeGame(game)
    fake.world_reload_engine = False
    with session(game, fake) as g:
        on_world(g, fake)
        with pytest.raises(HarnessError, match="s170.*build_memoria.py.*Reload overworld on state"):
            g.world_reload()
        assert fake.world_reloads == 0


def test_world_reload_off_the_world_map_is_refused_by_the_driver(game):
    fake = FakeGame(game)
    with session(game, fake) as g:
        g.newgame(settle=0)
        with pytest.raises(HarnessError, match="OVERWORLD verb"):
            g.world_reload()
        assert fake.world_reloads == 0


def test_aboard_a_vehicle_the_engines_reason_reaches_the_caller(game):
    fake = FakeGame(game)
    with session(game, fake) as g:
        on_world(g, fake)
        fake.world["vehicle"] = 7
        published(g, lambda s: s.vehicle == 7)
        with pytest.raises(HarnessError, match="aboard a vehicle"):
            g.world_reload()
        assert fake.world_reloads == 0


def test_the_tool_reloads_then_teleports_and_reports_both(game, capsys):
    fake = FakeGame(game)
    with session(game, fake) as g:
        on_world(g, fake)
        out = WR.reload_and_teleport(g, 1136.0, -380.0)
    assert fake.world_reloads == 1
    assert out["ok"] is True and out["world"] == 9011
    assert (out["world_x"], out["world_z"]) == (1136.0, -380.0)
    assert set(out["seconds"]) == {"reload", "teleport"}
    assert "reloaded the world and teleported to x 1136.00, z -380.00" in capsys.readouterr().out


def test_the_tool_no_longer_needs_a_bench_field(game):
    """The route that died with the 2026-11-08 reset: no field visit, so no field is warped to or registered for it."""
    fake = FakeGame(game)
    with session(game, fake) as g:
        on_world(g, fake)
        WR.reload_and_teleport(g, 1136.0, -380.0)
        assert fake.ui_state == "WorldHUD"
    src = (REPO / "tools" / "world_reload.py").read_text(encoding="utf-8")
    assert "world_warp" not in src and "BENCH_FIELD" not in src


def test_the_tool_refuses_off_the_world_map_before_sending_anything(game):
    fake = FakeGame(game)
    with session(game, fake) as g:
        g.newgame(settle=0)
        with pytest.raises(RuntimeError, match="not on the world map"):
            WR.reload_and_teleport(g, 1136.0, -380.0)
    assert fake.world_reloads == 0


def test_the_tool_sets_a_story_flag_before_it_reloads(game):
    """The story card's Show after (rung C28): the engine decides each story block's form once per world load, so the
    flag must be set BEFORE the reload or the reload shows nothing new."""
    fake = FakeGame(game)
    order = []
    with session(game, fake) as g:
        on_world(g, fake)
        orig = fake._execute

        def execute(step):
            order.append(step[0].lower())
            return orig(step)
        fake._execute = execute
        out = WR.reload_and_teleport(g, 1136.0, -380.0, flag=(8712, True))
    assert fake.flags.get(8712) is True and out["flag"] == [8712, 1]
    assert order.index("flag") < order.index("worldreload")


def test_the_tool_s_command_line_refuses_a_bad_flag(capsys):
    for argv in (["1", "2", "--flag", "8712"], ["1", "2", "--flag", "8712", "on"], ["1", "--flag", "8712", "1"]):
        assert WR.main(argv) == 2
    assert "--flag 8712 1" in capsys.readouterr().out          # the usage names the story card's form


def test_on_a_blank_world_the_tool_refuses_another_world_and_says_how_to_get_in(game):
    """A blank world's Show in game (rung C31): the reload stays on the world the game is on, so the card names its
    world and the tool refuses any other, before anything is sent."""
    fake = FakeGame(game)
    with session(game, fake) as g:
        on_world(g, fake, world=9011)
        with pytest.raises(RuntimeError, match="on world 9011, not the blank world 9013: go into it first"):
            WR.reload_and_teleport(g, 800.0, -672.0, world=9013)
        assert fake.world_reloads == 0
        fake.world.update(id=9013)
        published(g, lambda s: s.world_id == 9013)
        out = WR.reload_and_teleport(g, 800.0, -672.0, world=9013)
    assert fake.world_reloads == 1 and out["world"] == 9013


def test_the_tool_s_command_line_takes_the_world(monkeypatch, capsys):
    """``--world N`` reaches the reload (the card's ``world=``), with or without a story flag beside it."""
    import harness.session as HS
    seen = []

    class Attached:
        run_dir = "run"

        def __init__(self, **_kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

    def reload(s, x, z, shot, out, flag=None, world=None):
        seen.append((x, z, flag, world))
        out["ok"] = True
        return out
    monkeypatch.setattr(HS, "Session", Attached)
    monkeypatch.setattr(WR, "reload_and_teleport", reload)
    assert WR.main(["800", "-672", "--world", "9013"]) == 0
    assert WR.main(["1", "2", "--flag", "8712", "1", "--world", "9020"]) == 0
    assert WR.main(["1", "2"]) == 0
    assert seen == [(800.0, -672.0, None, 9013), (1.0, 2.0, (8712, True), 9020), (1.0, 2.0, None, None)]
    assert WR.main(["1", "2", "--world"]) == 2               # a --world with no id is the usage
    assert "--world N" in capsys.readouterr().out
