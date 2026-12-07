"""Co-op fences, batch 6 (GUI audit): Disconnect ends the paired session, and closing the Workspace over a live
session asks first and then ends it.

* H1 -- Disconnect closed only the bridge's LISTENING socket. Every accepted game connection pumps on its own
  thread, so a paired session kept relaying while the tab said "not connected", and the run's log file was closed
  under it. ``netsync_bridge.Sessions`` registers each connection; ``CoopDoc.shutdown()`` ends every session, then
  closes the listener, then the log, and Disconnect's log line says how many sessions it ended. A game still in its
  relay handshake at Disconnect is never paired after it, and a session that was mid-redial never logs that its
  link "came back" (nor that it is "retrying") after the bridge stopped.
* H2 -- the embedded Co-op tab's own closeEvent never runs, so closing the Workspace dropped the friend with no
  warning. The shell's closeEvent asks (the ``_ask_coop_close`` instance seam) while a game is connected through the
  bridge, and calls ``coop_doc.shutdown()`` only once the close really goes ahead. A yes carries into the deferred
  "Close when it finishes" close (asked once, not twice) and any Cancel forgets it; a close requested during the
  Co-op setup job never starts the bridge when that job ends.

Which tests fence the CALL SITES (they fail with the row's change reverted) and which only guard the seam:

* H1 call sites: ``test_disconnect_ends_the_paired_session_and_logs_it_before_the_log_closes``,
  ``test_disconnect_during_the_relay_handshake_never_pairs_the_game``,
  ``test_disconnect_between_the_relay_answer_and_the_pump_ends_the_session_there``,
  ``test_a_redial_that_lands_after_disconnect_says_nothing_came_back``,
  ``test_a_game_that_dials_in_after_shutdown_is_refused``.
* H2 call sites: ``test_closing_over_a_live_session_asks_and_cancel_keeps_it``,
  ``test_closing_over_a_live_session_ends_it_for_the_friend``,
  ``test_closing_with_the_bridge_up_and_no_game_connected_does_not_ask``,
  ``test_cancelling_the_unsaved_question_keeps_the_friend``,
  ``test_end_coop_then_close_when_the_job_finishes_asks_once_and_closes``,
  ``test_a_cancel_after_the_coop_yes_forgets_it``,
  ``test_wait_then_stop_then_cancel_queues_no_second_close``,
  ``test_closing_during_coop_setup_never_starts_the_bridge``.
* Seam and negative-case guards (they pass with the call site reverted; they pin the prompt's own wording, default
  button and headless early-out): ``test_closing_with_no_bridge_does_not_ask``,
  ``test_the_coop_close_seam_answers_close_offscreen``, ``test_the_question_names_the_friend_and_defaults_to_cancel``.

Hermetic and loopback-only: the bridge, the stand-in relay and the stand-in game all bind 127.0.0.1 on port 0 (never
the any-address, which pops the Windows firewall; never a fixed port); no real relay is dialled. The game install's
every fall-through is closed (as test_coop_tab's fixture does), the prefs store is pinned, and the bridge's session log
goes under tmp_path. Offscreen: behaviour and text only -- no width claim.
"""
from __future__ import annotations

import base64
import os
import socket
import sys
import threading
import time

import pytest

pytest.importorskip("PySide6", reason="GUI extra not installed")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from PySide6.QtGui import QCloseEvent                                        # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox                      # noqa: E402

from ff9mapkit import netsync_bridge as nb                                   # noqa: E402
from ff9mapkit.workspace import shell                                        # noqa: E402

TIMEOUT = 5.0
_PATH = "/s/ff9-B6FENCE?role=host"
_NOWHERE = "ws://127.0.0.1:1"            # a relay URL no test dials (only a connecting game makes the bridge dial)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _settle(app, n=4):
    for _ in range(n):
        app.processEvents()


@pytest.fixture(scope="module")
def win(app, tmp_path_factory):
    """One Workspace for the module, its prefs and its game pinned for the WHOLE life of the fixture (a module
    fixture is built before, and torn down after, every per-test pin -- see test_coop_tab's ``coop`` fixture, whose
    pins these are: close every fall-through of the REAL find_game_path, never replace the function)."""
    from _pytest.monkeypatch import MonkeyPatch

    from ff9mapkit import config as cfg, prefs
    mp = MonkeyPatch()
    store = tmp_path_factory.mktemp("coop_b6_prefs")
    mp.setattr(prefs, "_path", lambda: store / "prefs.json")
    mp.delenv("FF9_GAME_PATH", raising=False)
    mp.setattr(cfg, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        mp.setattr(cfg, name, lambda: [])
    w = shell.Workspace(shell.pick_palette("dark"))
    yield w
    w.coop_doc.shutdown()
    w.close()
    w.deleteLater()
    _settle(app)
    mp.undo()


@pytest.fixture(autouse=True)
def _close_state(win, monkeypatch):
    """Every test starts with no deferred close and no carried co-op answer, and leaves none behind (the window is
    shared by the module)."""
    monkeypatch.setattr(win, "_close_after_job", False)
    monkeypatch.setattr(win, "_coop_close_ok", False)


# ---------------------------------------------------------------- the stand-ins: a loopback relay and a loopback game
def _answer(conn, key):
    conn.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                  "Sec-WebSocket-Accept: %s\r\n\r\n" % nb.ws_accept(key)).encode("ascii"))


class _Relay:
    """A loopback WS relay that serves the bridge's upstream legs in order, each scripted:

    * ``"open"``   -- answer the upgrade at once;
    * ``"held"``   -- read the upgrade, set ``seen[i]``, wait for ``release``, then answer (and send ``after``, if set);
    * ``"refuse"`` -- read the upgrade, set ``seen[i]``, wait for ``release``, then close without answering.

    ``conns`` holds every leg's socket; ``conn``/``ready`` are the first ANSWERED leg's (the paired session's)."""

    def __init__(self, legs=("open",)):
        self.legs = tuple(legs)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.settimeout(TIMEOUT)
        self.sock.listen(len(self.legs))
        self.url = "ws://127.0.0.1:%d" % self.sock.getsockname()[1]
        self.conns = []
        self.conn = None
        self.ready = threading.Event()
        self.seen = [threading.Event() for _ in self.legs]
        self.release = threading.Event()
        self.after = None
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        try:
            for i, how in enumerate(self.legs):
                conn, _addr = self.sock.accept()
                conn.settimeout(TIMEOUT)
                self.conns.append(conn)
                req = nb.read_http_headers(conn)
                key = next(ln.split(":", 1)[1].strip() for ln in req.split("\r\n")
                           if ln.lower().startswith("sec-websocket-key:"))
                self.seen[i].set()
                if how != "open":
                    self.release.wait(TIMEOUT)
                if how == "refuse":
                    conn.close()
                    continue
                _answer(conn, key)
                if how == "held" and self.after is not None:
                    try:
                        conn.sendall(self.after)
                    except OSError:
                        pass
                if self.conn is None:
                    self.conn = conn
                    self.ready.set()
        except Exception:                               # noqa: BLE001 -- the test sees conn is None / seen unset
            pass
        finally:
            self.ready.set()

    def close(self):
        self.release.set()
        for s in [*self.conns, self.sock]:
            try:
                s.close()
            except OSError:
                pass


def _frame(payload: bytes) -> bytes:
    return bytes([0x82, len(payload)]) + payload        # FIN + binary, unmasked (relay -> game), < 126 bytes


def _dial_game(port: int) -> socket.socket:
    """The game's side: connect to the bridge and send its WebSocket upgrade (the answer is not read here)."""
    game = socket.create_connection(("127.0.0.1", port), timeout=TIMEOUT)
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    game.sendall(("GET %s HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                  "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (_PATH, port, key)).encode("ascii"))
    return game


def _pair_game(port: int) -> socket.socket:
    """The game's side: connect to the bridge and complete its WebSocket upgrade."""
    game = _dial_game(port)
    resp = nb.read_http_headers(game)
    assert " 101" in resp.split("\r\n", 1)[0], resp
    return game


def _recv_exact(sock, n):
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        assert chunk, "the hop closed mid-read"
        data += chunk
    return data


def _closed_within(sock, seconds) -> bool:
    """True once the peer has closed the hop (EOF or a reset); False if it is still open after ``seconds``."""
    sock.settimeout(seconds)
    try:
        while True:
            if not sock.recv(4096):
                return True
    except socket.timeout:
        return False
    except OSError:
        return True


def _read_until_closed(sock, seconds):
    """Every byte the peer sends until it closes the hop; None if the hop is still open after ``seconds``."""
    sock.settimeout(seconds)
    data = b""
    try:
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                return data
            data += chunk
    except socket.timeout:
        return None
    except OSError:
        return data


def _drained(sessions, seconds) -> bool:
    """Every registered connection's handler has really left (it discards itself on the way out). On Windows a
    shutdown does not wake a pump's recv, so this takes up to one poll (5 s)."""
    deadline = time.monotonic() + seconds
    while len(sessions) and time.monotonic() < deadline:
        time.sleep(0.05)
    return len(sessions) == 0


def _log_has(app, coop, needle, seconds=5.0) -> bool:
    """The tab's Connection log shows ``needle`` (bridge lines from worker threads arrive through a queued signal)."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        _settle(app)
        if needle in coop.log.toPlainText():
            return True
        time.sleep(0.05)
    return False


@pytest.fixture
def bridge(win, app, tmp_path, monkeypatch):
    """The Co-op tab's REAL in-process bridge, armed but not started: 127.0.0.1 port 0, its relay a URL nothing dials
    until ``start(relay)`` names a stand-in, its session log under tmp_path. ``start(relay)`` runs start_bridge and
    returns the session log's path."""
    coop = win.coop_doc
    relay_url = {"url": _NOWHERE}
    monkeypatch.setattr(nb, "log", nb.log)                                   # start_bridge rebinds it process-wide
    monkeypatch.setattr(nb, "default_relay", lambda: relay_url["url"])
    monkeypatch.setattr(nb.hangdump, "default_log_dir", lambda environ=None: str(tmp_path / "bridge-logs"))
    monkeypatch.delenv("FF9_HANG_DUMP", raising=False)
    monkeypatch.setattr(coop, "_config_port", lambda: 0)                    # port 0: the OS picks a free one
    coop.shutdown()
    nb.close_session_log()
    coop.log.clear()                       # the window is shared by the module: no earlier test's line may answer
    relays = []

    def start(relay):
        relays.append(relay)
        relay_url["url"] = relay.url
        coop.start_bridge()
        assert coop.bridge_live(), coop.log.toPlainText()
        log_path = nb.session_log_path()
        assert log_path and log_path.startswith(str(tmp_path)), log_path    # never the developer's LOCALAPPDATA
        return log_path

    try:
        yield start
    finally:
        coop.shutdown()
        nb.close_session_log()
        for relay in relays:
            relay.close()
        _settle(app)


@pytest.fixture
def paired(win, bridge):
    """One game paired through the real bridge with a relay frame already delivered -- a live, pumping session."""
    coop = win.coop_doc
    relay = _Relay()
    log_path = bridge(relay)
    game = _pair_game(coop._server.getsockname()[1])
    try:
        assert relay.ready.wait(TIMEOUT) and relay.conn is not None, "the bridge never reached the relay"
        relay.conn.sendall(_frame(b"hello"))
        assert _recv_exact(game, 7) == _frame(b"hello"), "the session is not pumping"
        yield coop, game, relay, log_path
    finally:
        game.close()


# ---------------------------------------------------------------- H1: Disconnect ends the paired session
def test_disconnect_ends_the_paired_session_and_logs_it_before_the_log_closes(paired, app):
    coop, game, relay, log_path = paired
    sessions = coop._sessions
    assert len(sessions) == 1 and coop.live_sessions() == 1
    coop.btn_stop.click()                                                   # the button the user presses
    assert _closed_within(game, 3.0), "Disconnect left the game's hop open: the session is still relaying"
    assert _closed_within(relay.conn, 3.0), "Disconnect left the relay hop open"
    assert not coop.bridge_live() and coop._server is None and coop.live_sessions() == 0
    _settle(app)
    assert coop.lbl_bridge.text() == "not connected"
    stopped = [ln for ln in coop.log.toPlainText().splitlines() if ln.startswith("bridge stopped")]
    assert stopped[-1] == "bridge stopped -- 1 live co-op session ended", stopped   # the friend's cut is named
    assert nb.session_log_path() is None, "the run's log outlived the bridge"
    # the session's closing line reached the file BEFORE it was closed
    text = open(log_path, encoding="utf-8").read()
    assert f"session {_PATH} closing: the bridge was shut down" in text, text
    assert _drained(sessions, 8.0), "the session's thread never left"


def test_a_game_that_dials_in_after_shutdown_is_refused(paired):
    """The registry closes with end_all: a connection the accept loop takes in the gap before the listener closes is
    turned away, not paired (left alone it would wait out the 20 s handshake timeout)."""
    coop, _game, _relay, _log = paired
    coop._sessions.end_all()
    late = socket.create_connection(("127.0.0.1", coop._server.getsockname()[1]), timeout=TIMEOUT)
    try:
        assert _closed_within(late, 3.0), "a connection after end_all() was kept"
    finally:
        late.close()


def test_disconnect_during_the_relay_handshake_never_pairs_the_game(win, bridge, app):
    """A game still in its relay handshake when Disconnect is pressed (the bridge is waiting on the relay's answer):
    the relay answers only AFTER Disconnect, and the game must get nothing -- no 101, no relay frame, just a close.
    Guarded by end_all's bare-socket shutdown (and, behind it, Sessions.attach's late check)."""
    coop = win.coop_doc
    relay = _Relay(legs=("held",))
    relay.after = _frame(b"after")
    bridge(relay)
    game = _dial_game(coop._server.getsockname()[1])
    try:
        assert relay.seen[0].wait(TIMEOUT), "the bridge never dialled the relay"
        assert coop.live_sessions() == 1                                    # a handshake in progress counts
        sessions = coop._sessions
        mark = len(coop.log.toPlainText())
        coop.btn_stop.click()
        relay.release.set()                                                 # the relay answers only now
        got = _read_until_closed(game, 3.0)
        assert got == b"", f"Disconnect let a game still in its handshake pair after it: it got {got!r}"
        assert _drained(sessions, 8.0), "the handshake's thread never left"
        _settle(app)
        tail = coop.log.toPlainText()[mark:]
        assert "relay connected, pumping" not in tail, tail
    finally:
        game.close()


def test_disconnect_between_the_relay_answer_and_the_pump_ends_the_session_there(win, bridge, app, monkeypatch):
    """Disconnect lands after the game got its 101 but before its session registered (the gap between the answer
    and Sessions.attach): attach must end the session itself, for the bridge's reason, and both hops close."""
    coop = win.coop_doc
    real_session = nb._Session

    class _DisconnectInTheGap(real_session):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            coop._sessions.end_all()                                        # what Disconnect does first

    monkeypatch.setattr(nb, "_Session", _DisconnectInTheGap)
    relay = _Relay()
    bridge(relay)
    game = _pair_game(coop._server.getsockname()[1])
    try:
        assert relay.ready.wait(TIMEOUT) and relay.conn is not None
        assert _closed_within(game, 3.0), "the game's hop stayed open"
        assert _closed_within(relay.conn, 3.0), "the relay hop stayed open: the session was never ended"
        assert _log_has(app, coop, f"session {_PATH} closing: the bridge was shut down"), coop.log.toPlainText()
    finally:
        game.close()


@pytest.mark.parametrize("leg, stale", [("held", "upstream restored"), ("refuse", "retrying in")])
def test_a_redial_that_lands_after_disconnect_says_nothing_came_back(win, bridge, app, leg, stale):
    """The relay drops the paired session's leg, the bridge redials, and Disconnect is pressed while that dial waits
    on the relay. When the dial then lands (answered, or refused), the Connection log must not say the link came
    back (or is being retried) below "bridge stopped", and an answered leg is closed, never kept."""
    coop = win.coop_doc
    relay = _Relay(legs=("open", leg))
    bridge(relay)
    game = _pair_game(coop._server.getsockname()[1])
    try:
        assert relay.ready.wait(TIMEOUT) and relay.conn is not None
        relay.conn.close()                                                  # leg 1 drops: the bridge redials
        assert relay.seen[1].wait(TIMEOUT), "the bridge never redialled"
        sessions = coop._sessions
        coop.btn_stop.click()
        text = coop.log.toPlainText()
        mark = text.rfind("bridge stopped")
        assert mark >= 0, text
        relay.release.set()                                                 # the redial lands only now
        assert _drained(sessions, 8.0), "the session's thread never left"
        _settle(app)
        tail = coop.log.toPlainText()[mark:]
        assert stale not in tail, tail
        if leg == "held":
            assert len(relay.conns) == 2 and _closed_within(relay.conns[1], 3.0), \
                "the bridge kept the relay leg it dialled after Disconnect"
    finally:
        game.close()


# ---------------------------------------------------------------- H2: closing the Workspace over a live session
def test_closing_over_a_live_session_asks_and_cancel_keeps_it(paired, win, monkeypatch):
    coop, game, relay, _log = paired
    asked = []
    monkeypatch.setattr(win, "_ask_coop_close", lambda: asked.append(1) or False)
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert asked, "closing over a live co-op session must ask"
    assert not ev.isAccepted(), "Cancel keeps the window"
    assert coop.bridge_live()
    relay.conn.sendall(_frame(b"still"))
    assert _recv_exact(game, 7) == _frame(b"still"), "Cancel must leave the friend's session pumping"


def test_closing_over_a_live_session_ends_it_for_the_friend(paired, win, monkeypatch):
    coop, game, relay, log_path = paired
    monkeypatch.setattr(win, "_ask_coop_close", lambda: True)
    monkeypatch.setattr(win.world_doc, "shutdown", lambda: None)
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert ev.isAccepted()
    assert _closed_within(game, 3.0), "the close went ahead but the friend's session is still relaying"
    assert _closed_within(relay.conn, 3.0)
    assert not coop.bridge_live() and nb.session_log_path() is None
    assert "closing: the bridge was shut down" in open(log_path, encoding="utf-8").read()


def test_closing_with_the_bridge_up_and_no_game_connected_does_not_ask(win, bridge, monkeypatch):
    """The bridge listens but no game has connected: closing drops nobody, so "A co-op session is live" would be
    false -- no question, and the close still takes the bridge down."""
    bridge(_Relay())
    coop = win.coop_doc
    assert coop.bridge_live() and coop.live_sessions() == 0
    monkeypatch.setattr(win, "_ask_coop_close",
                        lambda: pytest.fail("no game is connected through the bridge: no friend to drop, no question"))
    monkeypatch.setattr(win.world_doc, "shutdown", lambda: None)
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert ev.isAccepted()
    assert not coop.bridge_live() and coop._server is None


def test_cancelling_the_unsaved_question_keeps_the_friend(paired, win, monkeypatch):
    """'End co-op and close', then Cancel on the unsaved-changes question: the app stays open, so the friend's
    session must too -- the bridge is shut down only once the close really goes ahead."""
    coop, game, relay, _log = paired
    monkeypatch.setattr(win, "_ask_coop_close", lambda: True)
    monkeypatch.setattr(win, "_maybe_prompt_unsaved", lambda **_k: False)
    monkeypatch.setattr(win.world_doc, "shutdown", lambda: pytest.fail("the close did not go ahead"))
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert not ev.isAccepted()
    assert coop.bridge_live() and coop.live_sessions() == 1
    relay.conn.sendall(_frame(b"still"))
    assert _recv_exact(game, 7) == _frame(b"still"), "a cancelled close cut the friend's session"


def _deferred_close(win, monkeypatch):
    """Stand in for QWidget.close as _proc_done's singleShot reaches it: deliver a real QCloseEvent to closeEvent
    and record whether it was accepted (the module's window must stay usable)."""
    closes = []

    def close():
        ev = QCloseEvent()
        win.closeEvent(ev)
        closes.append(ev.isAccepted())
        return ev.isAccepted()

    monkeypatch.setattr(win, "close", close)
    return closes


def _finish_job(win, on_finished=None, subject="Lint (CLI)"):
    """End the running job the way the shell does (_proc_done: its finish hook, then the deferred close's
    singleShot). The caller pins ``win._job`` with monkeypatch first, so it is restored."""
    win._job = (subject, None, "", "See the Output panel.", on_finished, None)
    win._proc_done(0, None)


def _pump_until(app, pred, seconds=3.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline and not pred():
        app.processEvents()
        time.sleep(0.01)
    return pred()


def test_end_coop_then_close_when_the_job_finishes_asks_once_and_closes(paired, win, app, monkeypatch):
    """'End co-op and close', then 'Close when it finishes': when the job ends the app closes -- it does not stop at
    a second co-op question (the status bar promised it would close), and the friend's session ends then."""
    coop, game, _relay, _log = paired
    asked = []
    monkeypatch.setattr(win, "_ask_coop_close", lambda: asked.append(1) or True)
    running = {"now": True}
    monkeypatch.setattr(win, "_job_running", lambda: running["now"])
    monkeypatch.setattr(win, "_ask_job_close", lambda: "wait")
    monkeypatch.setattr(win.world_doc, "shutdown", lambda: None)
    monkeypatch.setattr(win, "_job", None, raising=False)
    closes = _deferred_close(win, monkeypatch)
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert not ev.isAccepted() and asked == [1] and win._close_after_job
    assert coop.live_sessions() == 1, "waiting for the job must not cut the friend yet"
    running["now"] = False
    _finish_job(win)
    assert _pump_until(app, lambda: closes), "the deferred close never fired"
    assert asked == [1], "the deferred close asked the co-op question a second time"
    assert closes == [True], "the deferred close did not go ahead"
    assert _closed_within(game, 3.0) and not coop.bridge_live()


@pytest.mark.parametrize("where", ["job", "unsaved"])
def test_a_cancel_after_the_coop_yes_forgets_it(paired, win, app, monkeypatch, where):
    """A yes to the co-op question is carried only into the deferred close: Cancel on the job question, or on the
    unsaved question of that deferred close, forgets it, and the next close asks again."""
    asked = []
    monkeypatch.setattr(win, "_ask_coop_close", lambda: asked.append(1) or True)
    monkeypatch.setattr(win, "_job", None, raising=False)
    if where == "job":
        monkeypatch.setattr(win, "_job_running", lambda: True)
        monkeypatch.setattr(win, "_ask_job_close", lambda: "cancel")
        win.closeEvent(QCloseEvent())
    else:
        running = {"now": True}
        monkeypatch.setattr(win, "_job_running", lambda: running["now"])
        monkeypatch.setattr(win, "_ask_job_close", lambda: "wait")
        monkeypatch.setattr(win, "_maybe_prompt_unsaved", lambda **_k: False)
        closes = _deferred_close(win, monkeypatch)
        win.closeEvent(QCloseEvent())                                       # yes, then "Close when it finishes"
        running["now"] = False
        _finish_job(win)
        assert _pump_until(app, lambda: closes) and closes == [False]       # ...then Cancel on unsaved work
        monkeypatch.setattr(win, "_job_running", lambda: True)
        monkeypatch.setattr(win, "_ask_job_close", lambda: "cancel")
    assert asked == [1]
    win.closeEvent(QCloseEvent())
    assert asked == [1, 1], "a cancelled close remembered the co-op answer"
    assert win.coop_doc.live_sessions() == 1


def test_wait_then_stop_then_cancel_queues_no_second_close(win, app, monkeypatch):
    """'Close when it finishes', then X again, 'Stop it and close', and Cancel at the unsaved question: the window
    stays open and NOTHING asks again. The kill ends the job inside waitForFinished (Qt emits finished() there, so
    _proc_done runs on the spot) while the first close's 'wait' was still set: it queued a second close, which
    re-asked the co-op question (the carried yes already spent) and the unsaved one right after the Cancel. A real
    QProcess, so the synchronous finish is Qt's own, not a stand-in's."""
    asked = []
    monkeypatch.setattr(win.coop_doc, "live_sessions", lambda: 1)          # a friend is connected (instance seam)
    monkeypatch.setattr(win, "_ask_coop_close", lambda: asked.append("coop") or True)
    answers = iter(["wait", "stop"])
    monkeypatch.setattr(win, "_ask_job_close", lambda: asked.append("job") or next(answers))
    monkeypatch.setattr(win, "_maybe_prompt_unsaved", lambda **_k: asked.append("unsaved") or False)
    monkeypatch.setattr(win, "_job", None, raising=False)
    closes = _deferred_close(win, monkeypatch)
    assert win.run_job([sys.executable, "-c", "import time; time.sleep(30)"], subject="Probe job")
    try:
        assert win.proc.waitForStarted(5000)
        ev = QCloseEvent()
        win.closeEvent(ev)                                                  # yes, then "Close when it finishes"
        assert not ev.isAccepted() and asked == ["coop", "job"] and win._close_after_job
        ev = QCloseEvent()
        win.closeEvent(ev)                                                  # "Stop it and close", then Cancel
        assert not ev.isAccepted() and asked == ["coop", "job", "job", "unsaved"]
        assert not win._job_running()
        deadline = time.monotonic() + 0.5
        while time.monotonic() < deadline:                                  # a queued close would fire here
            app.processEvents()
            time.sleep(0.01)
        assert closes == [], "a close the author cancelled was queued anyway and asked again"
        assert asked == ["coop", "job", "job", "unsaved"], asked
        assert not win._close_after_job
    finally:
        if win._job_running():
            win.proc.kill()
            win.proc.waitForFinished(3000)


def test_closing_during_coop_setup_never_starts_the_bridge(win, bridge, app, tmp_path, monkeypatch):
    """The user closes while the Co-op setup job runs and picks 'Close when it finishes'. The job's own finish
    (start_coop's hook) must not start the bridge then: the app is about to close, and a bridge started now is a
    session nobody joined that the close would have to tear down (or ask about)."""
    coop = win.coop_doc
    hooks = {}
    monkeypatch.setattr(coop, "_run", lambda argv, **kw: hooks.update(kw) or True)
    game_dir = tmp_path / "game"
    game_dir.mkdir()
    (game_dir / "Memoria.ini").write_text("", encoding="utf-8")
    monkeypatch.setattr(coop, "refresh_status", lambda: setattr(coop, "_game", game_dir))
    coop.rb_host.setChecked(True)
    coop.rb_relay.setChecked(True)
    coop.start_coop()                                                       # hands its finish hook to run_job
    assert hooks.get("subject") == "Co-op setup" and hooks.get("on_finished")
    asked = []
    monkeypatch.setattr(win, "_ask_coop_close", lambda: asked.append(1) or False)
    running = {"now": True}
    monkeypatch.setattr(win, "_job_running", lambda: running["now"])
    monkeypatch.setattr(win, "_ask_job_close", lambda: "wait")
    monkeypatch.setattr(win.world_doc, "shutdown", lambda: None)
    monkeypatch.setattr(win, "_job", None, raising=False)
    closes = _deferred_close(win, monkeypatch)
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert not ev.isAccepted() and win._close_after_job
    running["now"] = False
    _finish_job(win, on_finished=hooks["on_finished"], subject="Co-op setup")
    assert not coop.bridge_live(), "the setup's finish started a bridge while the app was closing"
    assert "the bridge was not started: the app is closing" in coop.log.toPlainText()
    assert _pump_until(app, lambda: closes) and closes == [True]
    assert asked == []


def test_closing_with_no_bridge_does_not_ask(win, monkeypatch):
    win.coop_doc.shutdown()
    monkeypatch.setattr(win, "_ask_coop_close", lambda: pytest.fail("no bridge is running -- no question"))
    monkeypatch.setattr(win.world_doc, "shutdown", lambda: None)
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert ev.isAccepted()


def test_the_coop_close_seam_answers_close_offscreen(win):
    assert os.environ.get("QT_QPA_PLATFORM") == "offscreen"
    assert shell.Workspace._ask_coop_close(win) is True                     # the old behaviour: never blocks


@pytest.mark.parametrize("press, answer", [("end", True), ("cancel", False)])
def test_the_question_names_the_friend_and_defaults_to_cancel(win, monkeypatch, press, answer):
    """Past the headless early-out, through a scripted box (shell's QMessageBox NAME is swapped, never the live Qt
    class): plain words that name the consequence, the safe button as the default, and only the destructive one
    answers 'close'."""
    seen = {}

    class _Scripted(QMessageBox):
        def exec(self):
            seen["text"] = self.text() + " " + self.informativeText()
            seen["default"] = self.standardButton(self.defaultButton())
            end = [b for b in self.buttons() if self.buttonRole(b) == QMessageBox.ButtonRole.DestructiveRole]
            assert len(end) == 1, [b.text() for b in self.buttons()]
            seen["end"] = end[0].text()
            (end[0] if press == "end" else self.button(QMessageBox.StandardButton.Cancel)).click()
            return 0

    monkeypatch.setattr(shell, "QMessageBox", _Scripted)
    monkeypatch.delenv("QT_QPA_PLATFORM", raising=False)                    # read by the guard only
    assert win._ask_coop_close() is answer
    assert "co-op session is live" in seen["text"] and "your friend" in seen["text"], seen["text"]
    assert seen["default"] == QMessageBox.StandardButton.Cancel
    assert seen["end"] == "End co-op and close"
