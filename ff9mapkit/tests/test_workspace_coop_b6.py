"""Co-op fences, batch 6 (GUI audit): Disconnect ends the paired session, and closing the Workspace over a live
bridge asks first and then ends it.

* H1 -- Disconnect closed only the bridge's LISTENING socket. Every accepted game connection pumps on its own
  thread, so a paired session kept relaying while the tab said "not connected", and the run's log file was closed
  under it. ``netsync_bridge.Sessions`` registers each connection; ``CoopDoc.shutdown()`` ends every session, then
  closes the listener, then the log.
* H2 -- the embedded Co-op tab's own closeEvent never runs, so closing the Workspace dropped the friend with no
  warning. The shell's closeEvent asks (the ``_ask_coop_close`` instance seam) while the bridge is up, and calls
  ``coop_doc.shutdown()`` when the close goes ahead.

Hermetic and loopback-only: the bridge, the stand-in relay and the stand-in game all bind 127.0.0.1 on port 0 (never
the any-address, which pops the Windows firewall; never a fixed port); no real relay is dialled. The game install's
every fall-through is closed (as test_coop_tab's fixture does), the prefs store is pinned, and the bridge's session log
goes under tmp_path. Offscreen: behaviour and text only -- no width claim.
"""
from __future__ import annotations

import base64
import os
import socket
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


# ---------------------------------------------------------------- the stand-ins: a loopback relay and a loopback game
class _Relay:
    """A one-connection loopback WS relay: completes the server handshake with the bridge module's own primitives,
    then exposes the raw socket (``conn``) so the test can push a frame and see the hop close."""

    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.settimeout(TIMEOUT)
        self.sock.listen(1)
        self.url = "ws://127.0.0.1:%d" % self.sock.getsockname()[1]
        self.conn = None
        self.ready = threading.Event()
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        try:
            conn, _addr = self.sock.accept()
            conn.settimeout(TIMEOUT)
            req = nb.read_http_headers(conn)
            key = next(ln.split(":", 1)[1].strip() for ln in req.split("\r\n")
                       if ln.lower().startswith("sec-websocket-key:"))
            conn.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                          "Sec-WebSocket-Accept: %s\r\n\r\n" % nb.ws_accept(key)).encode("ascii"))
            self.conn = conn
        except Exception:                               # noqa: BLE001 -- the test sees conn is None
            pass
        finally:
            self.ready.set()

    def close(self):
        for s in (self.conn, self.sock):
            if s is not None:
                try:
                    s.close()
                except OSError:
                    pass


def _frame(payload: bytes) -> bytes:
    return bytes([0x82, len(payload)]) + payload        # FIN + binary, unmasked (relay -> game), < 126 bytes


def _pair_game(port: int) -> socket.socket:
    """The game's side: connect to the bridge and complete its WebSocket upgrade."""
    game = socket.create_connection(("127.0.0.1", port), timeout=TIMEOUT)
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    game.sendall(("GET %s HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                  "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (_PATH, port, key)).encode("ascii"))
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


@pytest.fixture
def paired(win, app, tmp_path, monkeypatch):
    """The Co-op tab's REAL in-process bridge (start_bridge -> run_server) on 127.0.0.1:0, its relay a loopback
    stand-in, and one game paired through it with a relay frame already delivered -- a live, pumping session."""
    coop = win.coop_doc
    monkeypatch.setattr(nb, "log", nb.log)                                   # start_bridge rebinds it process-wide
    monkeypatch.setattr(nb, "default_relay", lambda: relay.url)
    monkeypatch.setattr(nb.hangdump, "default_log_dir", lambda environ=None: str(tmp_path / "bridge-logs"))
    monkeypatch.delenv("FF9_HANG_DUMP", raising=False)
    monkeypatch.setattr(coop, "_config_port", lambda: 0)                    # port 0: the OS picks a free one
    coop.shutdown()
    nb.close_session_log()
    relay = _Relay()
    game = None
    try:
        coop.start_bridge()
        assert coop.bridge_live(), coop.log.toPlainText()
        log_path = nb.session_log_path()
        assert log_path and log_path.startswith(str(tmp_path)), log_path    # never the developer's LOCALAPPDATA
        game = _pair_game(coop._server.getsockname()[1])
        assert relay.ready.wait(TIMEOUT) and relay.conn is not None, "the bridge never reached the relay"
        relay.conn.sendall(_frame(b"hello"))
        assert _recv_exact(game, 7) == _frame(b"hello"), "the session is not pumping"
        yield coop, game, relay, log_path
    finally:
        coop.shutdown()
        nb.close_session_log()
        if game is not None:
            game.close()
        relay.close()
        _settle(app)


# ---------------------------------------------------------------- H1: Disconnect ends the paired session
def _drained(sessions, seconds) -> bool:
    """Every registered connection's handler has really left (it discards itself on the way out). On Windows a
    shutdown does not wake a pump's recv, so this takes up to one poll (5 s)."""
    deadline = time.monotonic() + seconds
    while len(sessions) and time.monotonic() < deadline:
        time.sleep(0.05)
    return len(sessions) == 0


def test_disconnect_ends_the_paired_session_then_the_listener_then_the_log(paired, app):
    coop, game, relay, log_path = paired
    sessions = coop._sessions
    assert len(sessions) == 1
    coop.btn_stop.click()                                                   # the button the user presses
    assert _closed_within(game, 3.0), "Disconnect left the game's hop open: the session is still relaying"
    assert _closed_within(relay.conn, 3.0), "Disconnect left the relay hop open"
    assert not coop.bridge_live() and coop._server is None
    _settle(app)
    assert coop.lbl_bridge.text() == "not connected"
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


# ---------------------------------------------------------------- H2: closing the Workspace over a live bridge
def test_closing_over_a_live_session_asks_and_cancel_keeps_it(paired, win, monkeypatch):
    coop, game, relay, _log = paired
    asked = []
    monkeypatch.setattr(win, "_ask_coop_close", lambda: asked.append(1) or False)
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert asked, "closing over a live co-op bridge must ask"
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
