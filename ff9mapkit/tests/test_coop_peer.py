"""``tools/harness/coop_peer.py`` -- the solo two-role bench peer (battle co-op R3, sitting-A fix round, tool T2).

What these pin, and what they cannot: the tool's WIRE (NetSyncWire frames built and accepted exactly as the engine
builds and accepts them -- a byte fixture laid out from NetSyncSocket.cs at the LIVE STACK's version, and the constants read
off the live patch stack; [ff9mapkit netsync s166] v14 and v15 read, the send version taken from the game, the v15 world
trailer, the restamp, the freeze, the walking guest record), its WebSocket framing (round-trips, and interop with tools/netsync-bridge/test_relay_roundtrip.py's own
helpers), the TAPE (write/read, a torn tail, the battle anchors), the REPLAY's timing and blackhole under a fake clock,
the fake guest's decisions, and the local RELAY's pairing -- end to end over loopback sockets, the production bridge
in the loop once. They say nothing about the ENGINE's reaction to any of it: that is the calibration replay's job
(R3-SITTING-A-FIXES.md T2: the five guest lines before the instrument judges anything).

Every socket is loopback on an ephemeral port, every wait has a timeout, every thread is a daemon (the suite runs
under ``-n 6``).
"""
from __future__ import annotations

import argparse
import importlib.util
import io
import pathlib
import re
import socket
import struct
import sys
import threading
import time

import pytest

from ff9mapkit import netsync_bridge as NB

from ._patchstack import net_lines, stack_file

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
from harness import battlewire as BW                               # noqa: E402
from harness import coop_peer as CP                                # noqa: E402

TIMEOUT = 5.0


def _engine_wire() -> int:
    """[ff9mapkit netsync s166] THE ENGINE STAGE THESE VECTORS READ: the live patch stack's NetSyncWire.Version (memoria-patches/, no
    clone) -- 14 until the s166 patch lands with decision 2's bump, 15 after. The byte vectors below are framed at it, so they move
    to 15 with the patch, never by a bare constant flip."""
    lines = net_lines("NetSyncSocket.cs", r"public const Byte Version = ")
    assert len(lines) == 1, lines
    return int(re.search(r"=\s*(\d+)", lines[0]).group(1))


ENGINE_WIRE = _engine_wire()


def _roundtrip_helpers():
    """tools/netsync-bridge/test_relay_roundtrip.py (a hyphenated dir, not a package): its ws_client_connect /
    send_binary / recv_frame -- the framing the existing bridge test speaks -- as an independent oracle."""
    path = REPO / "tools" / "netsync-bridge" / "test_relay_roundtrip.py"
    spec = importlib.util.spec_from_file_location("_coop_peer_relay_roundtrip", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _log():
    buf = io.StringIO()
    return CP.Log(stream=buf), buf


def _wait_for(pred, timeout=TIMEOUT, every=0.02):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if pred():
            return True
        time.sleep(every)
    return pred()


# ======================================================================================== the wire (the live stack's version)
# NetSyncWire.BuildFrame(TypePos, BuildPosPayload(250, 0x0102, 0x0304, 0x0506, 3, (1.5, -2, 3), (0, 0, 0.5, 1))),
# laid out by hand from NetSyncSocket.cs: [F9][version][type][len lo][len hi], then BinaryWriter's LE writes in order --
# (UInt16)field, anim, model, meshVis, loco (byte), pos.x/y/z, rot.x/y/z/w (Single). [ff9mapkit netsync s166] The version byte is
# the live stack's (ENGINE_WIRE: 0x0E v14 today, 0x0F v15 once the s166 patch lands) -- every vector moves BY STAGE.
POS_FIXTURE = bytes([0xF9, ENGINE_WIRE]) + bytes.fromhex(
    "00 25 00"                # magic 0xF9, the version, type 0 (pos), len 37 LE
    "FA 00"                   # field 250
    "02 01"                   # anim 0x0102
    "04 03"                   # model 0x0304
    "06 05"                   # meshVis 0x0506
    "03"                      # loco 3 (run)
    "00 00 C0 3F"             # pos.x  1.5
    "00 00 00 C0"             # pos.y -2.0
    "00 00 40 40"             # pos.z  3.0
    "00 00 00 00"             # rot.x  0
    "00 00 00 00"             # rot.y  0
    "00 00 00 3F"             # rot.z  0.5
    "00 00 80 3F"             # rot.w  1.0
)
# [ff9mapkit netsync s157] the same record + the trailing [animFrame 7][frameN 12]: len 39 (0x27) -- an s157 engine's frame.
POS_FRAME_FIXTURE = bytes([0xF9, ENGINE_WIRE]) + bytes.fromhex("00 27 00") + POS_FIXTURE[5:] + bytes([7, 12])
# A type-1 head as SampleOwnBattle writes it: seq u16, mapNo u16, guestSlots, patNum, startType, flags, nonce,
# songId u16 (v10), unitCount -- then (none here) the unit records.
BATTLE_FIXTURE = bytes([0xF9, ENGINE_WIRE]) + bytes.fromhex("01 0C 00" "02 01" "9C 01" "02" "01" "00" "0B" "07" "FF FF" "00")
# The s114 control frame [0][menu 2 root][fmt 1][nonce 7][boot 2 LIVE].
CONTROL_FIXTURE = bytes([0xF9, ENGINE_WIRE]) + bytes.fromhex("03 05 00" "00 02 01 07 02")


def test_pos_frame_matches_the_engine_byte_layout():
    built = CP.build_pos_frame(250, anim=0x0102, model=0x0304, mesh_vis=0x0506, loco=3, pos=(1.5, -2.0, 3.0),
                               rot=(0.0, 0.0, 0.5, 1.0), wire=ENGINE_WIRE)
    assert built == POS_FIXTURE
    assert len(built) == CP.HEADER_SIZE + CP.POS_LEN == 42
    wtype, payload = CP.parse_frame(built)
    assert wtype == CP.TYPE_POS
    p = CP.parse_pos_payload(payload)
    assert (p["field"], p["anim"], p["model"], p["mesh_vis"], p["loco"]) == (250, 0x0102, 0x0304, 0x0506, 3)
    assert p["pos"] == (1.5, -2.0, 3.0) and p["rot"] == (0.0, 0.0, 0.5, 1.0)


def test_pos_field_truncates_like_the_csharp_cast():
    # (UInt16)field: the int is truncated, never range-checked
    assert CP.parse_pos_payload(CP.build_pos_payload(0x1_00FA))["field"] == 250
    assert CP.parse_pos_payload(CP.build_pos_payload(CP.FIELD_SENTINEL))["field"] == 65535


def test_pos_frame_s157_trailer_round_trips_and_a_v14_frame_still_parses():
    """[ff9mapkit netsync s157] The ghost frame's trailer: 39 bytes built and read as NetSyncWire does, a 37-byte pre-s157 frame
    still parsed with no frame, bytes past the 39th ignored (the forward rule), 36 refused (the v14 rule)."""
    built = CP.build_pos_frame(250, anim=0x0102, model=0x0304, mesh_vis=0x0506, loco=3, pos=(1.5, -2.0, 3.0),
                               rot=(0.0, 0.0, 0.5, 1.0), anim_frame=7, frame_n=12, wire=ENGINE_WIRE)
    assert built == POS_FRAME_FIXTURE and len(built) == CP.HEADER_SIZE + CP.POS_FRAME_LEN == 44
    p = CP.parse_pos_payload(CP.parse_frame(built)[1])
    assert (p["has_frame"], p["anim_frame"], p["frame_n"], p["field"], p["anim"], p["loco"]) == (True, 7, 12, 250, 0x0102, 3)
    old = CP.parse_pos_payload(CP.parse_frame(POS_FIXTURE)[1])
    assert (old["has_frame"], old["anim_frame"], old["frame_n"], old["field"]) == (False, None, None, 250)
    assert CP.parse_pos_payload(POS_FRAME_FIXTURE[5:] + b"\xAA\x55")["anim_frame"] == 7
    assert CP.parse_pos_payload(POS_FIXTURE[5:-1]) is None
    assert len(CP.build_pos_payload(0, frame_n=0)) == CP.POS_FRAME_LEN and CP.build_pos_payload(0, frame_n=0)[-2:] == b"\x00\x00"
    assert "frame 7/12" in CP.describe_frame(CP.TYPE_POS, CP.parse_frame(built)[1])
    assert "frame" not in CP.describe_frame(CP.TYPE_POS, CP.parse_frame(POS_FIXTURE)[1])


def test_battle_head_and_control_frame_fixtures():
    wtype, payload = CP.parse_frame(BATTLE_FIXTURE)
    assert wtype == CP.TYPE_BATTLE
    assert CP.parse_battle_head(payload) == {"seq": 0x0102, "map": 412, "guest_slots": 2, "pattern": 1,
                                             "start_type": 0, "flags": 0x0B, "nonce": 7, "song": 0xFFFF, "units": 0}
    assert CP.parse_battle_head(payload[:-1]) is None
    # the control frame is battlewire's codec (pinned to NetSyncBattle by test_harness_netsync), framed at the live stack's wire
    assert CP.build_frame(CP.TYPE_CONTROL, BW.encode_control(BW.CTL_ROOT, 7, BW.BOOT_LIVE), wire=ENGINE_WIRE) == CONTROL_FIXTURE
    c = CP.decode_control_raw(CP.parse_frame(CONTROL_FIXTURE)[1])
    assert c == {"menu": 2, "fmt": 1, "trailer": True, "nonce": 7, "boot": BW.BOOT_LIVE}
    assert CP.control_text(c) == "menu 2 (root) | fmt-1 report: nonce 7 boot LIVE"
    legacy = CP.decode_control_raw(BW.encode_control(True))
    assert legacy["trailer"] is False and CP.control_text(legacy).endswith("no trailer (a pre-R3 guest's 2-byte frame)")
    assert CP.decode_control_raw(b"\x01\x02") is None and CP.decode_control_raw(b"\x00") is None


@pytest.mark.parametrize("message", [
    bytes([0xF9, 13, 0, 0, 0]),                        # a v13 peer: the version byte rejects it
    bytes([0xF9, 16, 0, 0, 0]),                        # [ff9mapkit netsync s166] a v16 peer: neither 14 nor 15
    bytes([0xF8, 14, 0, 0, 0]),                        # not our magic
    CP.build_frame(0, b"\x00" * 4)[:-1],               # header length != the message's rest
    CP.build_frame(0, b"\x00" * 4) + b"\x00",          # ...either way
    bytes([0xF9, 14, 0, 0x01, 0x20]) + bytes(8193),    # len 8193 > MaxPayload
    b"\xF9\x0E\x00",                                   # shorter than the header
], ids=["v13", "v16", "magic", "short-body", "long-body", "over-max-payload", "short-header"])
def test_parse_frame_refuses_what_the_engine_drops(message):
    assert CP.parse_frame(message) is None


def test_build_frame_holds_an_empty_and_a_maximal_payload():
    # [ff9mapkit netsync s166] the PURE codec's default is the v14 tape wire (CP.WIRE_DEFAULT: every pre-s166 tape); no send path reads it
    assert CP.build_frame(CP.TYPE_STATE) == bytes([0xF9, 14, 5, 0, 0]) and CP.WIRE_DEFAULT == 14
    assert CP.build_frame(CP.TYPE_STATE, wire=15) == bytes([0xF9, 15, 5, 0, 0])
    big = bytes(range(256)) * 32                        # 8192 = MaxPayload
    assert CP.parse_frame(CP.build_frame(CP.TYPE_STATE, big)) == (CP.TYPE_STATE, big)
    with pytest.raises(ValueError):
        CP.build_frame(CP.TYPE_STATE, bytes(0x10000))


def test_wire_constants_match_the_live_patch_stack():
    """NetSyncWire's constants, read off memoria-patches/ (no clone needed): a wire bump turns this red."""
    def const(pattern):
        lines = net_lines("NetSyncSocket.cs", pattern)
        assert len(lines) == 1, (pattern, lines)
        return int(re.search(r"=\s*(0x[0-9A-Fa-f]+|\d+)", lines[0]).group(1), 0)
    assert const(r"public const Byte Magic = ") == CP.WIRE_MAGIC
    # [ff9mapkit netsync s166] BY STAGE: the live stack's version is one this peer speaks, and it is 15 exactly when the s166 patch
    # (decision 2's bump) is on the stack -- keyed on the patch's presence, never a bare constant
    from ._patchstack import msr
    s166 = any(n.startswith("s166-") and n not in msr.DEAD for n in msr.stack())
    assert const(r"public const Byte Version = ") == ENGINE_WIRE == (15 if s166 else 14)
    assert ENGINE_WIRE in CP.WIRE_VERSIONS and CP.WIRE_VERSIONS == (14, 15)
    assert const(r"public const Int32 HeaderSize = ") == CP.HEADER_SIZE
    assert const(r"public const Int32 MaxPayload = ") == CP.MAX_PAYLOAD
    types = {}
    for line in net_lines("NetSyncSocket.cs", r"public const Byte Type\w+ = "):
        m = re.search(r"Type(\w+) = (\d+);", line)
        types[m.group(1).lower()] = int(m.group(2))
    # [ff9mapkit netsync s179] BY STAGE: TypeMenuRing (8) exists from the s179 patch on; an older stack names the other eight exactly
    s179 = any(n.startswith("s179-") and n not in msr.DEAD for n in msr.stack())
    assert types == {name: t for t, name in CP.TYPE_NAMES.items() if s179 or t != CP.TYPE_RING}
    assert CP.TYPE_NAMES[CP.TYPE_RING] == "menuring" and CP.TYPE_RING == 8 and CP.FREEZE_SLOT_ORDER[-1] == CP.TYPE_RING
    stale = net_lines("NetSyncSocket.cs", r"private const Int32 StaleMs = ")
    assert stale and all(re.search(r"= 2000;", s) for s in stale)
    assert CP.STALE_S == 2.0


def _method_body(text, signature):
    i = text.index(signature)
    j = text.index("\n        }\n", i)
    return text[i:j]


def _stack_source(file_name, patches=None):
    """[ff9mapkit netsync s157] ``file_name`` as THIS branch's memoria-patches/ build it (tests/_patchstack.stack_file: no clone, so
    CI pins it too). Never the shared clone: its working tree holds whatever round another session is building (the s157 review's
    K1 -- the clone's s157 BuildPosPayload turned master's 37-B pin red with no merge behind it)."""
    return "\n".join(stack_file(file_name, patches)) + "\n"


def test_pos_payload_write_order_matches_the_stack_source():
    """BuildPosPayload's BinaryWriter order, TryParsePosPayload's trailer read and BuildFrame's header, off the live stack."""
    text = _stack_source("NetSyncSocket.cs")
    body = _method_body(text, "public static Byte[] BuildPosPayload(")
    assert "Int32 field, UInt16 anim, UInt16 model, UInt16 meshVis, Byte loco, Vector3 pos, Quaternion rot" in body
    assert "Byte animFrame, Byte frameN" in body                                   # [ff9mapkit netsync s157]
    assert "new Byte[PosLenFrame]" in body
    assert re.findall(r"bw\.Write\(([^;]+?)\);", body) == [
        "(UInt16)field", "anim", "model", "meshVis", "loco", "pos.x", "pos.y", "pos.z", "rot.x", "rot.y", "rot.z",
        "rot.w", "animFrame", "frameN"]
    lens = dict(re.findall(r"public const Int32 (PosLen\w+) = (\d+);", text))
    assert lens == {"PosLenBase": str(CP.POS_LEN), "PosLenFrame": str(CP.POS_FRAME_LEN)} and (CP.POS_LEN, CP.POS_FRAME_LEN) == (37, 39)
    parse = _method_body(text, "public static Boolean TryParsePosPayload(")
    assert "payload.Length < PosLenBase" in parse and "payload.Length >= PosLenFrame" in parse
    assert re.findall(r"rs\.(AnimFrame|FrameN) = br\.ReadByte\(\);", parse) == ["AnimFrame", "FrameN"]
    frame = _method_body(text, "public static Byte[] BuildFrame(")
    assert re.findall(r"frame\[(\d)\] = ([^;]+);", frame) == [
        ("0", "Magic"), ("1", "Version"), ("2", "type"), ("3", "(Byte)(len & 0xFF)"), ("4", "(Byte)((len >> 8) & 0xFF)")]


def test_the_stack_source_is_this_branchs_stack():
    """The read can fail: the stack WITHOUT the s157 patch builds s156's 37-B writer (no trailer), so the pin above reads the
    branch's own memoria-patches/, and a hunk that applies nowhere raises."""
    from ._patchstack import msr
    names = [n for n in msr.stack() if n not in msr.DEAD]
    s157 = [n for n in names if n.startswith("s157-")]
    assert len(s157) == 1, s157
    older = [(msr.PATCHES / n).read_bytes() for n in names[:names.index(s157[0])]]
    body = _method_body(_stack_source("NetSyncSocket.cs", older), "public static Byte[] BuildPosPayload(")
    assert "new Byte[37]" in body and "animFrame" not in body
    sec = next(s for p, s in msr.sections((msr.PATCHES / s157[0]).read_bytes()) if p and p.endswith("/NetSyncSocket.cs"))
    assert "new Byte[PosLenFrame]" in _method_body(_stack_source("NetSyncSocket.cs", older + [sec]),
                                                   "public static Byte[] BuildPosPayload(")
    with pytest.raises(AssertionError, match="matches nowhere"):
        stack_file("NetSyncSocket.cs", older + [sec, sec])          # s157's hunks a second time: their old lines are gone


def test_battle_head_read_order_matches_the_stack_source():
    text = _stack_source("NetSyncBattle.cs")
    body = _method_body(text, "private static BattleView ParseView(Byte[] payload)")
    head = body[:body.index("for (Int32 i = 0; i < count")]
    reads = re.findall(r"(?:view\.(\w+)|Byte (openFlags)|Int32 (count)) = br\.Read(\w+)\(\)", head)
    assert [(a or b or c, m) for a, b, c, m in reads] == [
        ("Seq", "UInt16"), ("MapNo", "UInt16"), ("GuestSlots", "Byte"), ("PatNum", "Byte"), ("StartType", "Byte"),
        ("openFlags", "Byte"), ("Nonce", "Byte"), ("SongId", "UInt16"), ("count", "Byte")]
    assert CP._BATTLE_HEAD.format == "<HHBBBBBHB"


# ======================================================================================== WebSocket framing
@pytest.mark.parametrize("n", [0, 1, 125, 126, 1000, 65535, 65536])
@pytest.mark.parametrize("masked", [False, True])
def test_ws_encode_decode_round_trip(n, masked):
    payload = bytes((i * 7 + 3) & 0xFF for i in range(n))
    frame = CP.ws_encode(payload, CP.OP_BINARY, b"\x11\x22\x33\x44" if masked else None)
    fin, op, got, used = CP.ws_decode(bytearray(frame))
    assert (fin, op, got, used) == (True, CP.OP_BINARY, payload, len(frame))
    for cut in (1, len(frame) // 2, len(frame) - 1):  # any prefix is "incomplete", never a misparse
        if 0 < cut < len(frame):
            assert CP.ws_decode(bytearray(frame[:cut])) is None


def test_ws_decode_caps_an_implausible_length():
    with pytest.raises(CP.WsProtocolError):
        CP.ws_decode(bytearray([0x82, 127]) + (1 << 40).to_bytes(8, "big"))


def test_ws_framing_interoperates_with_the_roundtrip_helpers():
    """The existing bridge test's client helpers are an independent oracle: what they send, WsConn reads; what WsConn
    (server side, unmasked) sends, they read -- and a WsConn client's masked frames read back through a server WsConn."""
    TR = _roundtrip_helpers()
    a, b = socket.socketpair()
    try:
        server = CP.WsConn(b, client=False)
        pkt = CP.build_pos_frame(250)
        TR.send_binary(a, pkt)                             # masked, as NetSyncRelay emits
        assert server.recv(poll=TIMEOUT) == (CP.OP_BINARY, pkt)
        state = CP.build_frame(CP.TYPE_STATE, bytes(range(200)) * 10)   # 2 KB: a 16-bit length
        server.send(state)
        assert TR.recv_frame(a, time.time() + TIMEOUT) == (0x2, state)
        client = CP.WsConn(a, client=True)
        client.send(state)
        assert server.recv(poll=TIMEOUT) == (CP.OP_BINARY, state)
    finally:
        a.close()
        b.close()


def test_wsconn_answers_pings_reassembles_fragments_and_reports_a_clean_close():
    a, b = socket.socketpair()
    try:
        a.settimeout(TIMEOUT)
        server = CP.WsConn(b, client=False)
        a.sendall(CP.ws_encode(b"hi", CP.OP_PING, b"\x01\x02\x03\x04")
                  + CP.ws_encode(b"ab", CP.OP_BINARY, b"\x05\x06\x07\x08", fin=False)
                  + CP.ws_encode(b"cd", CP.OP_CONT, b"\x09\x0A\x0B\x0C"))
        assert server.recv(poll=TIMEOUT) == (CP.OP_BINARY, b"abcd")
        pong = CP.ws_decode(bytearray(a.recv(64)))
        assert pong[1] == CP.OP_PONG and pong[2] == b"hi"
        assert server.recv(poll=0.05) is None             # nothing pending: a poll, not an error
        a.sendall(CP.ws_encode((1000).to_bytes(2, "big") + b"bye", CP.OP_CLOSE, b"\x00\x00\x00\x01"))
        with pytest.raises(CP.WsClosed) as err:
            server.recv(poll=TIMEOUT)
        assert err.value.code == 1000 and err.value.clean
        a.close()                                          # then the peer just goes: EOF (or a reset) is no clean close
        with pytest.raises(CP.WsClosed) as err:
            server.recv(poll=TIMEOUT)
        assert err.value.code is None and not err.value.clean
    finally:
        a.close()
        b.close()


def test_log_file_failure_never_raises_into_the_caller(tmp_path):
    """The log runs inside the reader/pump threads: a tee file that stops taking writes (a full disk) must drop to
    stdout-only, never raise -- a raise there ends the bench session it was only describing."""
    buf = io.StringIO()
    log = CP.Log(tmp_path / "peer.log", stream=buf)

    class _Full:
        def write(self, _text):
            raise OSError(28, "No space left on device")

        def close(self):
            pass

    log("before")
    log._file.close()
    log._file = _Full()
    log("during")                                          # must not raise
    log("after")
    log.close()
    text = buf.getvalue()
    assert "during" in text and "after" in text and "log file disabled" in text
    assert "before" in (tmp_path / "peer.log").read_text(encoding="utf-8")


def test_session_path_round_trip():
    assert CP.session_path("ff9-abcd1234", "guest") == "/sess/ff9-abcd1234?role=guest"
    assert CP.parse_session_path("/sess/ff9-abcd1234?role=host") == ("ff9-abcd1234", "host")
    assert CP.parse_session_path(CP.session_path("a b/c", "guest")) == ("a b/c", "guest")
    assert CP.parse_session_path("/other?role=host") == ("", "host")


# ======================================================================================== the tape
def _write_tape(path, spec, mode="test"):
    """``spec`` = [(t, dir, payload)] -> a tape on disk, through the real writer (its clock reads each t)."""
    clock = {"now": 0.0}
    tap = CP.TapeWriter(path, mode=mode, clock=lambda: clock["now"])
    for t, d, payload in spec:
        clock["now"] = t
        tap.write(d, payload)
    tap.close()
    return tap


def test_tape_write_read_round_trip(tmp_path):
    path = tmp_path / "host.f9tape"
    spec = [(0.0, CP.DIR_NOTE, b"host game connected, session ff9-x"),
            (0.010, CP.DIR_HOST, CP.build_pos_frame(250)),
            (0.012, CP.DIR_GUEST, CP.build_pos_frame(250)),
            (0.043, CP.DIR_HOST, CP.build_frame(CP.TYPE_STATE, bytes(2048)))]
    tap = _write_tape(path, spec)
    assert tap.records == 4
    header, records, torn = CP.read_tape(path)
    assert header["tool"] == "coop_peer" and header["wire"] == 14 and header["mode"] == "test"
    assert header["wires"] == {"host": 14, "guest": 14}       # [ff9mapkit netsync s166] written FROM THE FRAMES
    assert torn == 0
    assert [(r.t, r.dir, r.payload) for r in records] == spec
    assert [r.payload for r, _, _ in CP.host_frames(records)] == [spec[1][2], spec[3][2]]


def test_tape_torn_tail_keeps_the_whole_records(tmp_path):
    path = tmp_path / "torn.f9tape"
    _write_tape(path, [(0.0, CP.DIR_HOST, CP.build_pos_frame(1)), (0.5, CP.DIR_HOST, CP.build_pos_frame(2))])
    data = path.read_bytes()
    path.write_bytes(data[:-10])                           # a run killed mid-write
    _, records, torn = CP.read_tape(path)
    assert len(records) == 1 and torn == CP._REC.size + 42 - 10


def test_read_tape_refuses_a_foreign_file(tmp_path):
    path = tmp_path / "x.bin"
    path.write_bytes(b"not a tape at all")
    with pytest.raises(CP.TapeError):
        CP.read_tape(path)


def _battle_frame(seq, nonce, map_no=412, flags=0x0B):
    return CP.build_frame(CP.TYPE_BATTLE, struct.pack("<HHBBBBBHB", seq, map_no, 0, 0, 0, flags, nonce, 0xFFFF, 0))


def _synthetic_host(duration=10.0, battles=((3.0, 6.0, 7),), field=250, dt=1 / 30):
    """A host tape's records: a pos frame every tick (field 0 inside a battle), a type-1 frame with an advancing seq
    inside each ``(start, end, nonce)`` battle."""
    recs = []
    n = int(duration / dt)
    seq = 0
    for i in range(n + 1):
        t = round(i * dt, 6)
        inside = [b for b in battles if b[0] <= t <= b[1]]
        recs.append(CP.Record(t, CP.DIR_HOST, CP.build_pos_frame(0 if inside else field)))
        if inside:
            seq += 1
            recs.append(CP.Record(t, CP.DIR_HOST, _battle_frame(seq, inside[0][2])))
    return recs


def test_tape_battles_and_fields_segment_by_nonce_and_gap():
    recs = _synthetic_host(duration=20.0, battles=((2.0, 5.0, 7), (5.5, 8.0, 8), (12.0, 14.0, 8)))
    battles = CP.tape_battles(recs)
    assert [(b["n"], b["nonce"]) for b in battles] == [(1, 7), (2, 8), (3, 8)]   # nonce 8 twice: split by the gap
    assert battles[0]["start"] == pytest.approx(2.0, abs=0.04) and battles[0]["end"] == pytest.approx(5.0, abs=0.04)
    fields = CP.tape_fields(recs)
    assert [f for _, f in fields] == [250, 0, 250, 0, 250, 0, 250]
    assert fields[1][0] == pytest.approx(2.0, abs=0.04) and fields[2][0] == pytest.approx(5.0, abs=0.04)
    assert CP.resolve_time("battle+10", battles) == pytest.approx(battles[0]["start"] + 10)
    assert CP.resolve_time("battle2-1.5", battles) == pytest.approx(battles[1]["start"] - 1.5)
    assert CP.resolve_time("battle3.end+0.5", battles) == pytest.approx(battles[2]["end"] + 0.5)
    assert CP.resolve_time("battle.end", battles) == pytest.approx(battles[0]["end"])
    assert CP.resolve_time("45.25", battles) == 45.25
    for bad in ("battle4+1", "soon", "battle+", "-3"):
        with pytest.raises(ValueError):
            CP.resolve_time(bad, battles)


# ======================================================================================== the replay (fake clock)
class FakeClock:
    def __init__(self, start=1000.0):
        self.now = start
        self.slept = 0.0

    def __call__(self):
        return self.now

    def sleep(self, dt):
        assert dt >= 0
        self.now += dt
        self.slept += dt


def _replay(recs, *, start=None, stop_at=None, blackholes=(), accept=True):
    """Run a Replayer over ``recs`` on a fake clock: ``sent`` = [(wall, tape t)] of every frame a guest took."""
    clock = FakeClock()
    sent = []
    lines = []
    frames = CP.host_frames(recs)
    rep = CP.Replayer(frames, start=frames[0][0].t if start is None else start, stop_at=stop_at,
                      blackholes=blackholes, send=lambda payload: accept,
                      on_sent=lambda rec, wtype, payload: sent.append((clock.now, rec.t)),
                      log=lambda m: lines.append((clock.now, m)), clock=clock, sleep=clock.sleep, progress_every=1e9)
    wall0 = clock.now
    summary = rep.run()
    return rep, summary, sent, lines, wall0


def test_replay_keeps_the_original_timing():
    recs = _synthetic_host(duration=4.0, battles=((1.0, 3.0, 5),))
    rep, summary, sent, _, wall0 = _replay(recs)
    assert summary["why"] == "tape end" and summary["dropped"] == 0 and summary["unsent"] == 0
    assert summary["sent"] == len(CP.host_frames(recs)) == len(sent)
    for wall, t in sent:
        assert wall - wall0 == pytest.approx(t, abs=1e-6)  # due at wall0 + (t - start), start = 0
    assert summary["max_lag"] == pytest.approx(0.0, abs=1e-6)


def test_blackhole_sends_nothing_in_the_window_and_resumes_on_the_original_timeline():
    recs = _synthetic_host(duration=10.0, battles=((2.0, 8.0, 9),))
    rep, summary, sent, lines, wall0 = _replay(recs, blackholes=[(4.0, 2.0)])
    times = sent
    assert times and all(not (4.0 <= t < 6.0) for _, t in times)
    inside = [r for r, _, _ in CP.host_frames(recs) if 4.0 <= r.t < 6.0]
    assert summary["dropped"] == len(inside) > 100       # ~2 s of 30 Hz pos + battle frames
    assert summary["sent"] + summary["dropped"] == len(CP.host_frames(recs))
    for wall, t in times:                                 # resumes at the frames' OWN times -- nothing shifted
        assert wall - wall0 == pytest.approx(t, abs=1e-6)
    before = max(t for _, t in times if t < 4.0)
    after = min(t for _, t in times if t >= 6.0)
    assert before == pytest.approx(4.0, abs=0.04) and after == pytest.approx(6.0, abs=0.04)
    begin = [(w, m) for w, m in lines if m.startswith("BLACKHOLE at tape")]
    end = [(w, m) for w, m in lines if m.startswith("BLACKHOLE over at tape")]
    assert len(begin) == 1 and len(end) == 1
    assert begin[0][0] - wall0 == pytest.approx(4.0) and "for 2.00 s" in begin[0][1]
    assert end[0][0] - wall0 == pytest.approx(6.0)


def test_blackhole_from_a_battle_anchor_and_several_windows():
    recs = _synthetic_host(duration=12.0, battles=((2.0, 10.0, 3),))
    battles = CP.tape_battles(recs)
    at = CP.resolve_time("battle+3", battles)              # the sitting-A row's shape: battle+N for M s
    rep, summary, sent, lines, _ = _replay(recs, blackholes=[(at, 1.0), (8.0, 0.5)])
    times = [t for _, t in sent]
    assert not any(at <= t < at + 1.0 or 8.0 <= t < 8.5 for t in times)
    assert sum(1 for _, m in lines if m.startswith("BLACKHOLE at")) == 2


def test_stop_at_and_from_bound_the_replay():
    recs = _synthetic_host(duration=6.0, battles=())
    rep, summary, sent, lines, wall0 = _replay(recs, start=1.0, stop_at=3.0)
    times = sent
    assert summary["why"] == "stop-at"
    assert min(t for _, t in times) == pytest.approx(1.0, abs=0.04)
    assert max(t for _, t in times) < 3.0
    assert any(m.startswith("STOP-AT tape 3.00") for _, m in lines)
    for wall, t in times:
        assert wall - wall0 == pytest.approx(t - 1.0, abs=1e-6)


def test_replay_with_no_guest_attached_counts_the_frames_unsent():
    recs = _synthetic_host(duration=1.0, battles=())
    _, summary, _, _, _ = _replay(recs, accept=False)
    assert summary["sent"] == 0 and summary["unsent"] == len(CP.host_frames(recs))


def test_replay_stop_event_ends_it_early():
    recs = _synthetic_host(duration=5.0, battles=())
    clock = FakeClock()
    stop = threading.Event()
    frames = CP.host_frames(recs)
    n = {"sent": 0}

    def send(payload):
        n["sent"] += 1
        if n["sent"] == 10:
            stop.set()
        return True
    rep = CP.Replayer(frames, start=0.0, send=send, log=lambda m: None, clock=clock, sleep=clock.sleep)
    assert rep.run(stop)["why"] == "stopped" and n["sent"] == 10


# ======================================================================================== the fake guest (pure)
def test_guest_model_mirrors_the_host_field_and_starts_on_the_sentinel():
    m = CP.GuestModel(offset=(10.0, 0.0, -5.0))
    first = CP.parse_pos_payload(CP.parse_frame(m.outgoing(0.0)[0])[1])
    assert first["field"] == CP.FIELD_SENTINEL            # NetSyncRelay's constructor sentinel until the host speaks
    ev = m.on_host_frame(CP.TYPE_POS, CP.build_pos_payload(250, anim=7, model=98, mesh_vis=3, loco=2,
                                                           pos=(100.0, 0.0, 200.0)), 0.1)
    assert ev == ["host pos: field 250 (was none)"]
    p = CP.parse_pos_payload(CP.parse_frame(m.outgoing(0.1)[0])[1])
    assert (p["field"], p["model"], p["anim"], p["loco"], p["pos"]) == (250, 98, 7, 2, (110.0, 0.0, 195.0))
    m.on_host_frame(CP.TYPE_POS, CP.build_pos_payload(0), 0.2)    # the host in battle: field 0, mirrored
    assert CP.parse_pos_payload(CP.parse_frame(m.outgoing(0.2)[0])[1])["field"] == 0
    pinned = CP.GuestModel(field=30003)
    pinned.on_host_frame(CP.TYPE_POS, CP.build_pos_payload(250), 0.0)
    assert CP.parse_pos_payload(CP.parse_frame(pinned.outgoing(0.0)[0])[1])["field"] == 30003


def test_the_host_frame_trailer_edge_is_logged_once_each_way():
    """[ff9mapkit netsync s157] serve-guest logs the host's type-0 trailer as an EDGE -- the ghost frame's wire-half witness the
    peer bench greps: the first 39-byte frame (an s157 host), then a 37-byte one (an s156 host), never per frame; a host that
    only ever sends 37 bytes logs none (the unframed starting state)."""
    m = CP.GuestModel()
    ev = m.on_host_frame(CP.TYPE_POS, CP.build_pos_payload(207, anim_frame=5, frame_n=12), 0.0)
    assert [e for e in ev if "type-0" in e] == ["host type-0: 39 B -- the s157 frame bytes (frame 5 of 12)"]
    assert [e for e in ev if "type-0" in e] == [CP.HOST_TRAILER_LINE.format(n=CP.POS_FRAME_LEN, f=5, fn=12)]
    assert not [e for e in m.on_host_frame(CP.TYPE_POS, CP.build_pos_payload(207, anim_frame=6, frame_n=12), 0.1)
                if "type-0" in e]                                                   # the next frame: no line
    assert [e for e in m.on_host_frame(CP.TYPE_POS, CP.build_pos_payload(207), 0.2) if "type-0" in e] == \
        ["host type-0: 37 B -- no frame bytes"]
    assert [e for e in m.on_host_frame(CP.TYPE_POS, CP.build_pos_payload(0, anim_frame=0, frame_n=0), 0.3)
            if "type-0" in e] == [CP.HOST_TRAILER_LINE.format(n=39, f=0, fn=0)]     # a sentinel frame still carries it
    s156 = CP.GuestModel()
    assert not [e for t in (0.0, 0.1) for e in s156.on_host_frame(CP.TYPE_POS, CP.build_pos_payload(207), t)
                if "type-0" in e]


def test_guest_model_echoes_pins_steps_or_drops_the_ghost_frame():
    """[ff9mapkit netsync s157] The fake guest's trailing frame: echoed from an s157 host (37 bytes from an older one), always
    dropped under ``frame="none"``, pinned and stepped across the seam both ways, with ``anim`` / ``loco`` pinned."""
    hostf = CP.build_pos_payload(250, anim=10539, model=98, loco=0, anim_frame=11, frame_n=12)
    echo = CP.GuestModel()
    echo.on_host_frame(CP.TYPE_POS, hostf, 0.0)
    p = CP.parse_pos_payload(CP.parse_frame(echo.outgoing(0.0)[0])[1])
    assert (p["anim"], p["loco"], p["has_frame"], p["anim_frame"], p["frame_n"]) == (10539, 0, True, 11, 12)
    old = CP.GuestModel()
    old.on_host_frame(CP.TYPE_POS, CP.build_pos_payload(250, anim=7, model=98), 0.0)     # a pre-s157 host
    assert len(CP.parse_frame(old.outgoing(0.0)[0])[1]) == CP.POS_LEN
    none = CP.GuestModel(frame="none")
    none.on_host_frame(CP.TYPE_POS, hostf, 0.0)
    assert len(CP.parse_frame(none.outgoing(0.0)[0])[1]) == CP.POS_LEN
    pin = CP.GuestModel(anim=10539, loco=0, frame=(10, 12), frame_step=1)
    pin.on_host_frame(CP.TYPE_POS, CP.build_pos_payload(250, anim=200, model=98, loco=1), 0.0)
    seen = [CP.parse_pos_payload(CP.parse_frame(pin.outgoing(t)[0])[1]) for t in (0.0, 0.033, 0.066)]
    assert [(q["anim"], q["loco"], q["anim_frame"], q["frame_n"]) for q in seen] == [
        (10539, 0, 10, 12), (10539, 0, 11, 12), (10539, 0, 0, 12)]                       # 11 -> 0: the seam
    back = CP.GuestModel(frame=(0, 12), frame_step=-1)
    back.on_host_frame(CP.TYPE_POS, hostf, 0.0)
    assert [CP.parse_pos_payload(CP.parse_frame(back.outgoing(0.0)[0])[1])["anim_frame"] for _ in range(2)] == [0, 11]


def test_frame_option_parses_echo_none_and_a_pin():
    assert (CP._parse_frame("echo"), CP._parse_frame(" NONE "), CP._parse_frame("3/12"), CP._parse_frame("0/255")) == (
        "echo", "none", (3, 12), (0, 255))
    for bad in ("12", "3/256", "-1/12", "x/y"):
        with pytest.raises(argparse.ArgumentTypeError):
            CP._parse_frame(bad)


def _battle_payload(seq, nonce):
    return CP.parse_frame(_battle_frame(seq, nonce))[1]


def test_guest_model_reports_live_only_while_the_host_battle_lane_is_live():
    m = CP.GuestModel(report=BW.BOOT_LIVE, menu=BW.CTL_SHUT)
    assert len(m.outgoing(0.0)) == 1                       # no battle lane: no control frame (Pump's live gate)
    ev = m.on_host_frame(CP.TYPE_BATTLE, _battle_payload(1, 7), 1.0)
    assert len(ev) == 1 and ev[0].startswith("host battle lane UP: nonce 7 map 412")
    frames = m.outgoing(1.0)
    assert [f[2] for f in frames] == [CP.TYPE_POS, CP.TYPE_CONTROL]   # CollectOutgoing's order
    assert frames[1][CP.HEADER_SIZE:] == bytes([0, BW.CTL_SHUT, BW.CTL_FMT1, 7, BW.BOOT_LIVE])
    # the SAME seq re-served is no freshness (the transport's repeats): stale 2 s after the seq last advanced
    m.on_host_frame(CP.TYPE_BATTLE, _battle_payload(1, 7), 2.9)
    assert len(m.outgoing(2.9)) == 2
    assert len(m.outgoing(3.0)) == 1
    assert m.tick(3.0)[0].startswith("host battle lane STALE: nonce 7 seq 1")
    assert m.tick(3.1) == []                                # one edge, not a stream
    m.on_host_frame(CP.TYPE_BATTLE, _battle_payload(2, 8), 4.0)
    assert m.outgoing(4.0)[1][CP.HEADER_SIZE:] == bytes([0, 0, 1, 8, BW.BOOT_LIVE])   # names the CURRENT nonce


def test_guest_model_live_after_reports_booting_first_and_legacy_has_no_trailer():
    m = CP.GuestModel(report=BW.BOOT_LIVE, menu=BW.CTL_ROOT, live_after=1.5)
    m.on_host_frame(CP.TYPE_BATTLE, _battle_payload(1, 3), 10.0)
    assert m.control_payload(10.5) == bytes([0, 2, 1, 3, BW.BOOT_BOOTING])
    m.on_host_frame(CP.TYPE_BATTLE, _battle_payload(2, 3), 11.6)
    assert m.control_payload(11.6) == bytes([0, 2, 1, 3, BW.BOOT_LIVE])
    legacy = CP.GuestModel(report="legacy", menu=1)
    legacy.on_host_frame(CP.TYPE_BATTLE, _battle_payload(1, 3), 0.0)
    assert legacy.control_payload(0.0) == b"\x00\x01"
    off = CP.GuestModel()
    off.on_host_frame(CP.TYPE_BATTLE, _battle_payload(1, 3), 0.0)
    assert off.control_payload(0.0) is None


def test_guest_watch_decodes_the_guest_control_frames_against_the_host_nonce():
    w = CP.GuestWatch()
    pos = CP.build_pos_frame(250)
    assert w.on_guest_message(pos, 0.0) == ["guest pos: field 250 (was none)"]
    assert w.on_guest_message(pos, 0.03) == []              # edges only
    ctl = CP.build_frame(CP.TYPE_CONTROL, BW.encode_control(BW.CTL_ROOT, 3, BW.BOOT_LIVE))
    assert w.on_guest_message(ctl, 0.1) == ["guest control: menu 2 (root) | fmt-1 report: nonce 3 boot LIVE -- "
                                            "no host battle on the wire yet"]
    w.note_host(CP.TYPE_BATTLE, _battle_payload(1, 3))
    declined = CP.build_frame(CP.TYPE_CONTROL, BW.encode_control(BW.CTL_SHUT, 3, BW.BOOT_DECLINED))
    assert w.on_guest_message(declined, 0.2) == ["guest control: menu 0 (shut) | fmt-1 report: nonce 3 boot DECLINED "
                                                 "-- names THIS battle (host nonce 3)"]
    w.note_host(CP.TYPE_BATTLE, _battle_payload(2, 4))
    other = CP.build_frame(CP.TYPE_CONTROL, BW.encode_control(BW.CTL_SHUT, 3, BW.BOOT_LIVE))
    assert w.on_guest_message(other, 0.3)[0].endswith("names ANOTHER battle (host nonce 4)")
    cmd = CP.build_frame(CP.TYPE_COMMAND, BW.encode_command(1, 1, mask=0x10))
    assert w.on_guest_message(cmd, 0.4) == ["guest COMMAND: slot 1 action 1 menu 0 id 0 mask 0x0010 cursor 0"]
    state = CP.build_frame(CP.TYPE_STATE, b"\x00")
    assert len(w.on_guest_message(state, 0.5)) == 1 and w.on_guest_message(state, 0.6) == []
    assert w.on_guest_message(bytes([0xF9, 13, 0, 0, 0]), 0.7)[0].startswith("guest sent a frame the engine would DROP")
    stale = w.tick(2.7)
    assert any(s.startswith("guest pos lane STALE") for s in stale)
    assert any(s.startswith("guest control lane SHUT") for s in stale)
    assert w.tick(2.8) == []


# ======================================================================================== end to end (loopback)
def _ws_url(port):
    return f"ws://127.0.0.1:{port}"


def _recv_frames(conn, seconds):
    """Every NetSyncWire frame a WsConn receives for ``seconds``: [(monotonic, type, payload)]."""
    out = []
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        msg = conn.recv(poll=max(0.01, deadline - time.monotonic()))
        if msg is not None:
            got = CP.parse_frame(msg[1])
            assert got is not None, msg
            out.append((time.monotonic(), got[0], got[1]))
    return out


def test_serve_guest_plays_the_guest_of_a_host_game_and_tapes_it(tmp_path):
    log, buf = _log()
    tap = CP.TapeWriter(tmp_path / "host.f9tape", mode="serve-guest")
    served = CP.ServeGuest(lambda: CP.GuestModel(report=BW.BOOT_LIVE), log=log, tap=tap, status_every=60)
    listener = CP.Listener(0, served.on_conn, log=log)
    try:
        host = CP.dial_ws(_ws_url(listener.port), CP.session_path("ff9-bench", "host"))   # the HOST game's dial
        host.send(CP.build_pos_frame(250, model=98))
        host.send(_battle_frame(1, 6))
        frames = _recv_frames(host, 0.6)
        pos = [CP.parse_pos_payload(p) for _, t, p in frames if t == CP.TYPE_POS]
        ctl = [p for _, t, p in frames if t == CP.TYPE_CONTROL]
        assert len(pos) >= 9                                # ~30 Hz for 0.6 s
        assert pos[-1]["field"] == 250 and pos[-1]["model"] == 98
        assert ctl and ctl[-1] == bytes([0, 0, 1, 6, BW.BOOT_LIVE])
        host.close(1000)
        assert _wait_for(lambda: served.ended)
        # the host's close frame, or -- when Windows answers a close over unread bytes with a reset -- the reset
        assert served.ended[0].startswith(("the host game hop closed", "send failed")), served.ended
    finally:
        listener.close()
        served.stop("test over")
        tap.close()
    text = buf.getvalue()
    assert "HOST game connected (session ff9-bench)" in text and "host battle lane UP: nonce 6" in text
    assert all(line.startswith("[coop-peer ") for line in text.splitlines())   # never "[bridge]"
    _, records, torn = CP.read_tape(tmp_path / "host.f9tape")
    assert torn == 0
    host_sent = [CP.parse_frame(r.payload)[0] for r in records if r.dir == CP.DIR_HOST]
    assert host_sent == [CP.TYPE_POS, CP.TYPE_BATTLE]
    assert sum(1 for r in records if r.dir == CP.DIR_GUEST) >= 9
    assert any(r.dir == CP.DIR_NOTE for r in records)


def test_each_mode_refuses_the_wrong_role_with_a_400():
    log, buf = _log()
    served = CP.ServeGuest(CP.GuestModel, log=log)
    rh = CP.ReplayHost(CP.host_frames(_synthetic_host(duration=0.1, battles=())), start=0.0, log=log)
    listeners = [CP.Listener(0, served.on_conn, log=log), CP.Listener(0, rh.on_conn, log=log)]
    try:
        with pytest.raises(ConnectionError, match="400"):    # the game logs "relay refused upgrade: ... 400"
            CP.dial_ws(_ws_url(listeners[0].port), CP.session_path("ff9-x", "guest"))
        with pytest.raises(ConnectionError, match="400"):
            CP.dial_ws(_ws_url(listeners[1].port), CP.session_path("ff9-x", "host"))
        assert _wait_for(lambda: "a role=guest game wants `replay-host`" in buf.getvalue()
                         and "a role=host game wants `serve-guest`" in buf.getvalue())
    finally:
        rh.close()
        for listener in listeners:
            listener.close()


def test_listener_refuses_a_busy_port_instead_of_co_binding():
    log, _ = _log()
    first = CP.Listener(0, lambda s, a: None, log=log)
    try:
        with pytest.raises(CP.PortBusy, match="REPLACES the bridge"):
            CP.Listener(first.port, lambda s, a: None, log=log)
    finally:
        first.close()


def test_replay_host_replays_into_a_guest_game_with_a_blackhole_and_logs_its_reports(tmp_path):
    recs = _synthetic_host(duration=2.0, battles=((0.2, 2.0, 7),))
    frames = CP.host_frames(recs)
    log, buf = _log()
    tap = CP.TapeWriter(tmp_path / "replay.f9tape", mode="replay-host")
    rh = CP.ReplayHost(frames, start=0.0, blackholes=[(0.8, 0.6)], log=log, tap=tap)
    listener = CP.Listener(0, rh.on_conn, log=log)
    runner = threading.Thread(target=rh.run, daemon=True)
    runner.start()
    try:
        guest = CP.dial_ws(_ws_url(listener.port), CP.session_path("ff9-bench", "guest"))   # the GUEST game's dial
        t0 = time.monotonic()
        guest.send(CP.build_pos_frame(250))               # its keepalive starts the replay clock
        got = []
        reported = False
        deadline = t0 + 3.0
        while time.monotonic() < deadline and runner.is_alive():
            msg = guest.recv(poll=0.05)
            if msg is not None:
                got.append((time.monotonic() - t0, CP.parse_frame(msg[1])))
                if not reported and got[-1][1][0] == CP.TYPE_BATTLE:
                    reported = True                       # answer like an s114 guest, on the nonce it was sent
                    guest.send(CP.build_frame(CP.TYPE_CONTROL, BW.encode_control(BW.CTL_ROOT, 7, BW.BOOT_LIVE)))
        runner.join(TIMEOUT)
        assert not runner.is_alive()
        # the blackhole is a SILENCE on an open link: a gap of ~0.6 s, then frames again on the same connection
        gaps = [(b[0] - a[0], a[0]) for a, b in zip(got, got[1:])]
        biggest, at = max(gaps)
        assert 0.45 < biggest < 0.95 and 0.6 < at < 1.1
        assert got[-1][0] > 1.6                            # frames resumed after the cut (no reconnect)
        assert rh.result["why"] == "tape end" and rh.result["dropped"] > 0 and rh.result["unsent"] == 0
        assert rh.port.conn is not None                    # the TCP is still open after the tape ('hold')
    finally:
        rh.close()
        listener.close()
        tap.close()
    text = buf.getvalue()
    assert "guest pos: field 250 (was none)" in text
    assert ("guest control: menu 2 (root) | fmt-1 report: nonce 7 boot LIVE -- names THIS battle (host nonce 7)"
            in text)
    assert "BLACKHOLE at tape 0.80 s" in text and "BLACKHOLE over at tape 1.40 s" in text
    _, records, _ = CP.read_tape(tmp_path / "replay.f9tape")
    notes = [r.payload.decode() for r in records if r.dir == CP.DIR_NOTE]
    assert any(n.startswith("BLACKHOLE at tape 0.80") for n in notes)
    assert any(r.dir == CP.DIR_GUEST and CP.parse_frame(r.payload)[0] == CP.TYPE_CONTROL for r in records)


# ======================================================================================== the local relay
@pytest.fixture
def relay():
    log, buf = _log()
    r = CP.LocalRelay(log=log, pair_wait=3.0, rejoin_grace=60.0, idle=30.0)
    listener = CP.Listener(0, r.handle, log=log)
    r.port = listener.port
    r.buf = buf
    yield r
    r.close_all()
    listener.close()


def _dial(relay, code, role):
    return CP.dial_ws(_ws_url(relay.port), CP.session_path(code, role))


def _recv_data(conn, timeout=TIMEOUT):
    msg = conn.recv(poll=timeout)
    assert msg is not None, "nothing arrived"
    return msg[1]


def _expect_closed(conn, timeout=TIMEOUT):
    """The far side ends this connection within ``timeout`` (any data still in flight is skipped)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            conn.recv(poll=0.1)
        except CP.WsClosed:
            return
    pytest.fail("the connection stayed open")


def test_relay_pairs_by_code_and_forwards_both_ways(relay):
    host = _dial(relay, "ff9-pair1", "host")
    early = CP.build_pos_frame(250)
    host.send(early)                                       # before the guest: the relay does not read it yet...
    guest = _dial(relay, "FF9-PAIR1", "guest")             # ...codes compare upper-cased (main.go)
    assert _recv_data(guest) == early                      # ...and forwards it once paired
    g = CP.build_frame(CP.TYPE_CONTROL, BW.encode_control(BW.CTL_ROOT, 1, BW.BOOT_LIVE))
    guest.send(g)
    assert _recv_data(host) == g
    big = CP.build_frame(CP.TYPE_STATE, bytes(range(256)) * 8)
    host.send(big)
    assert _recv_data(guest) == big
    assert _wait_for(lambda: "relay session FF9-PAIR1: guest paired -- forwarding" in relay.buf.getvalue())


def test_relay_never_cross_wires_two_sessions(relay):
    h1, h2 = _dial(relay, "ff9-a", "host"), _dial(relay, "ff9-b", "host")
    g1, g2 = _dial(relay, "ff9-a", "guest"), _dial(relay, "ff9-b", "guest")
    h1.send(b"for-a")
    h2.send(b"for-b")
    assert _recv_data(g1) == b"for-a" and _recv_data(g2) == b"for-b"
    assert g1.recv(poll=0.2) is None and g2.recv(poll=0.2) is None


def test_relay_holds_a_dropped_leg_for_rejoin_and_resumes(relay):
    host = _dial(relay, "ff9-rejoin", "host")
    guest = _dial(relay, "ff9-rejoin", "guest")
    host.send(b"one")
    assert _recv_data(guest) == b"one"
    guest.close()                                          # an ABNORMAL drop (no close frame)
    assert _wait_for(lambda: "guest parked -- holding the session for rejoin" in relay.buf.getvalue())
    host.send(b"lost")                                     # dropped while parked; the host leg survives
    assert host.recv(poll=0.3) is None
    guest2 = _dial(relay, "ff9-rejoin", "guest")
    assert _wait_for(lambda: "guest rejoined" in relay.buf.getvalue())
    host.send(b"two")
    assert _recv_data(guest2) == b"two"
    guest2.send(b"back")
    assert _recv_data(host) == b"back"


def test_relay_clean_close_tears_the_session_down(relay):
    host = _dial(relay, "ff9-quit", "host")
    guest = _dial(relay, "ff9-quit", "guest")
    host.send(b"x")
    assert _recv_data(guest) == b"x"
    host.close(1000)                                       # a deliberate quit ends the whole session
    _expect_closed(guest)
    assert "host quit cleanly -- closing the session" in relay.buf.getvalue()
    assert "FF9-QUIT" not in relay.sessions


def test_relay_unpaired_leg_times_out(relay):
    relay.pair_wait = 0.3
    lone = _dial(relay, "ff9-lonely", "host")
    _expect_closed(lone)
    assert "host timed out waiting for its partner" in relay.buf.getvalue()


def test_relay_gc_ends_a_session_past_the_rejoin_grace(relay):
    host = _dial(relay, "ff9-gc", "host")
    guest = _dial(relay, "ff9-gc", "guest")
    host.send(b"x")
    assert _recv_data(guest) == b"x"
    guest.close()
    assert _wait_for(lambda: "guest parked" in relay.buf.getvalue())
    assert relay.gc(time.monotonic() + 1.0) == []          # inside the grace: kept
    assert relay.gc(time.monotonic() + 61.0) == ["FF9-GC"]
    assert "guest rejoin grace expired" in relay.buf.getvalue()
    _expect_closed(host)


def test_relay_tap_records_each_message_by_its_senders_role(tmp_path):
    log, _ = _log()
    tap = CP.TapeWriter(tmp_path / "relay.f9tape", mode="relay")
    r = CP.LocalRelay(log=log, tap=tap, pair_wait=3.0)
    listener = CP.Listener(0, r.handle, log=log)
    try:
        host = CP.dial_ws(_ws_url(listener.port), CP.session_path("ff9-tap", "host"))
        guest = CP.dial_ws(_ws_url(listener.port), CP.session_path("ff9-tap", "guest"))
        host.send(CP.build_pos_frame(250))
        assert _recv_data(guest) == CP.build_pos_frame(250)
        guest.send(CP.build_pos_frame(251))
        assert _recv_data(host) == CP.build_pos_frame(251)
    finally:
        r.close_all()
        listener.close()
        tap.close()
    _, records, _ = CP.read_tape(tmp_path / "relay.f9tape")
    data = [(r.dir, CP.parse_pos_payload(CP.parse_frame(r.payload)[1])["field"]) for r in records
            if r.dir != CP.DIR_NOTE]
    assert data == [(CP.DIR_HOST, 250), (CP.DIR_GUEST, 251)]


def test_the_production_bridge_in_the_loop_reaches_a_fake_guest_client(relay, capsys):
    """game(host) -> the REAL bridge -> this relay <- fake-guest-client: the T1 bench's wiring, end to end."""
    bridge, _ = NB.run_server("127.0.0.1", 0, _ws_url(relay.port), False)
    bport = bridge.getsockname()[1]
    rc = {}
    client = threading.Thread(target=lambda: rc.update(rc=CP.main([
        "fake-guest-client", "--relay", _ws_url(relay.port), "--code", "ff9-loop", "--once", "--report", "live",
        "--status", "60"])), daemon=True)
    client.start()
    try:
        TR = _roundtrip_helpers()
        game = TR.ws_client_connect(bport, CP.session_path("ff9-loop", "host"))   # the host game, as NetSyncRelay
        TR.send_binary(game, CP.build_pos_frame(250))
        TR.send_binary(game, _battle_frame(1, 4))
        fields, ctl = [], None
        deadline = time.time() + TIMEOUT
        while time.time() < deadline and not (len(fields) >= 5 and fields[-1] == 250 and ctl is not None):
            op, payload = TR.recv_frame(game, deadline)
            wtype, body = CP.parse_frame(payload)
            if wtype == CP.TYPE_POS:
                fields.append(CP.parse_pos_payload(body)["field"])
            elif wtype == CP.TYPE_CONTROL:
                ctl = body
            if len(fields) % 10 == 0:
                TR.send_binary(game, _battle_frame(len(fields) + 2, 4))     # keep the host's battle lane advancing
        assert len(fields) >= 5 and fields[-1] == 250
        assert ctl == bytes([0, 0, 1, 4, BW.BOOT_LIVE])
        game.close()                                        # the game quits; the bridge closes its upstream
        for s in list(relay.sessions.values()):             # end the fake guest's leg (as a relay teardown would)
            relay._teardown(s)
        client.join(TIMEOUT)
        assert rc.get("rc") == 0
    finally:
        bridge.close()
    out = capsys.readouterr().out
    assert "coop_peer fake-guest-client -- SOLO BENCH PEER. THIS IS NOT THE PRODUCTION NETSYNC BRIDGE." in out


# ======================================================================================== the CLI's read-only modes
def test_info_and_dump_read_a_tape(tmp_path, capsys):
    path = tmp_path / "t.f9tape"
    recs = _synthetic_host(duration=3.0, battles=((1.0, 2.0, 2),))
    clock = {"now": 0.0}
    tap = CP.TapeWriter(path, mode="test", clock=lambda: clock["now"])
    tap.note("host game connected, session ff9-x")
    for r in recs:
        clock["now"] = r.t
        tap.write(r.dir, r.payload)
    tap.close()
    lines = CP.tape_info(path)
    assert any(line.startswith("  battle1: nonce 2 map 412 tape 1.0") for line in lines)
    assert any("field 0 (not on a field" in line for line in lines)
    assert any(line.strip().startswith("host  battle") for line in lines)
    assert CP.main(["info", str(path)]) == 0
    assert CP.main(["dump", str(path), "--type", "1", "--limit", "2", "--hex"]) == 0
    out = capsys.readouterr().out
    dumped = [ln for ln in out.splitlines() if " host  battle seq " in ln]
    assert len(dumped) == 2 and "F9 0E 01 0C 00" in dumped[0]


def test_dump_and_info_decode_an_s133_hosts_action_records(tmp_path, capsys):
    """[ff9mapkit netsync s133] audit D5: `dump` / `info` decode type 6 through battlewire -- an s133 host's START (its
    actor, its vfx kind), the impact's action id, the END; a pre-s133 host's 46-byte impact named as such; `info` counts
    the host's action records (the tape fact s134's act leg reads: STARTs on this tape)."""
    start = BW.encode_action_start(7, 10, 3, 0, BW.ACTOR_IS_PLAYER, 1, 176, 0x10, 0, 0, 0, BW.VFX_KIND_SPECIAL, 100, -1, 5)
    impact = BW.encode_action_impact(7, 10, 0, 4, fig_t=(0, 33, 0), flags=65, cmd_no=1, sub_no=176, act_id=3)
    end = BW.encode_action_end(7, 10, 3, 1, 176)
    old = BW.encode_action_impact(7, 10, 0, 4, fig_t=(0, 33, 0), flags=65, cmd_no=1, sub_no=176)
    texts = [CP.describe_frame(CP.TYPE_ACTION, p) for p in (start, impact, end, old)]
    assert texts[0].startswith("action START id 3 actor 0 flags 0x01 cmd 1 sub 176 tar 0x10") and "kind special 100" \
        in texts[0]
    assert texts[1] == "action impact 0->4 cmd 1/176 hp 33 id 3" and texts[2] == "action END id 3 (cmd 1/176)"
    assert texts[3].endswith("(46 B: no id -- a pre-s133 host)")
    path = tmp_path / "act.f9tape"
    tap = CP.TapeWriter(path, mode="test", clock=lambda: 0.0)
    for p in (start, impact, end, old):
        tap.write(CP.DIR_HOST, CP.build_frame(CP.TYPE_ACTION, p))
    tap.close()
    lines = CP.tape_info(path)
    assert "host action records: 1 START(s), 1 END(s), 2 impact(s) (1 with an action id), 0 stat tick(s), 0 bad" in lines
    assert CP.main(["dump", str(path), "--type", str(CP.TYPE_ACTION)]) == 0
    out = capsys.readouterr().out
    assert "action START id 3" in out and "action END id 3" in out and "a pre-s133 host" in out
    pre = tmp_path / "pre.f9tape"
    tap = CP.TapeWriter(pre, mode="test", clock=lambda: 0.0)
    tap.write(CP.DIR_HOST, CP.build_frame(CP.TYPE_ACTION, old))
    tap.close()
    assert any(ln.endswith("-- no START: a pre-s133 host (or its `actbench hoststarts off`)") for ln in CP.tape_info(pre))


def test_tape_action_frames_carries_the_hosts_type6_payloads_in_order(tmp_path):
    """[ff9mapkit netsync s134] tape_action_frames: the HOST's type-6 payloads off a tape, in order, with their tape times --
    what the s134 tape leg judges the guest's replay against; a guest frame (dir 1) and other wire types never count, and
    tape_actions' counts are the same frames'."""
    start = BW.encode_action_start(7, 10, 3, 0, BW.ACTOR_IS_PLAYER, 1, 176, 0x10, 0, 0, 0, BW.VFX_KIND_SPECIAL, 100, -1, 5)
    impact = BW.encode_action_impact(7, 10, 0, 4, fig_t=(0, 33, 0), flags=65, cmd_no=1, sub_no=176, act_id=3)
    end = BW.encode_action_end(7, 10, 3, 1, 176)
    path = tmp_path / "act.f9tape"
    tap = CP.TapeWriter(path, mode="test", clock=lambda: 0.0)
    tap.write(CP.DIR_HOST, CP.build_frame(CP.TYPE_ACTION, start), t=0.5)
    tap.write(CP.DIR_GUEST, CP.build_frame(CP.TYPE_ACTION, impact), t=1.0)
    tap.write(CP.DIR_HOST, CP.build_pos_frame(250), t=1.5)
    tap.write(CP.DIR_HOST, CP.build_frame(CP.TYPE_ACTION, impact), t=2.0)
    tap.write(CP.DIR_HOST, CP.build_frame(CP.TYPE_ACTION, end), t=2.5)
    tap.close()
    _header, records, _torn = CP.read_tape(path)
    got = CP.tape_action_frames(records)
    assert [p for _t, p in got] == [start, impact, end]
    assert [round(t, 3) for t, _p in got] == [0.5, 2.0, 2.5]
    acts = CP.tape_actions(records)
    assert (acts["frames"], acts["starts"], acts["ends"], acts["impacts"], acts["ext"]) == (3, 1, 1, 1, 1)


def test_replay_host_cli_refuses_a_bad_plan_before_listening(tmp_path, capsys):
    path = tmp_path / "t.f9tape"
    _write_tape(path, [(0.0, CP.DIR_HOST, CP.build_pos_frame(250))])
    assert CP.main(["replay-host", str(path), "--blackhole-at", "battle+3", "--blackhole-for", "2"]) == 2
    assert "the tape has 0 battle(s)" in capsys.readouterr().out
    assert CP.main(["replay-host", str(path), "--dial", "ws://127.0.0.1:1"]) == 2
    assert "--dial needs --code" in capsys.readouterr().out
    assert CP.main(["replay-host", str(path), "--blackhole-at", "1", "--blackhole-at", "2", "--blackhole-for", "1",
                    "--blackhole-for", "0"]) == 2


# ======================================================================================== [ff9mapkit netsync s139] section 8
def _party_body(chars=(0, 1, 2, 3), *, names=None, sas=None) -> bytes:
    """A section-1 body as NetSyncParty.SerializeSections writes it: per seat [present u8], then CharId / Serial / Level /
    Row, CurHp / MaxHp / CurMp / MaxMp (u32), Equip x5 (u16), [name len][name], the v9 block (basis HP / MP u32, 4 stat
    bytes, basis capa u32, status u64, trance u8) and [SA count][SA ids u32]. -1 = an empty seat."""
    out = bytearray()
    for i, c in enumerate(chars):
        if c is None or c < 0:
            out.append(0)
            continue
        name = (names[i] if names else f"P{c}").encode("utf-8")
        sa = (sas[i] if sas else (1, 2))
        out += bytes((1, c, i, 10, 0)) + struct.pack("<4I", 100, 100, 20, 20) + struct.pack("<5H", 1, 2, 3, 4, 5)
        out += bytes((len(name),)) + name + struct.pack("<2I", 90, 18) + bytes((10, 11, 12, 13)) + struct.pack("<I", 30)
        out += struct.pack("<Q", 0) + bytes((0, len(sa))) + b"".join(struct.pack("<I", s) for s in sa)
    return bytes(out)


def _host_state_frame(dress=None, *, before7: bool = False, cut: int = 0, drop7: bool = False, party=(0, 1, 2, 3),
                      past: bool = False) -> bytes:
    """A host type-5 frame as BuildStateFrame composes it: the story (2048 B), the party sections (section 1 a real seat
    layout for ``party``), section 5, section 7 -- then section 8 (``dress``; None = an s138-or-older host), or section 8
    BEFORE section 7 (a misplaced producer), the payload cut ``cut`` bytes short (a frame truncated inside its last
    section), no section 7 at all (``drop7``), or a sentinel section AFTER section 8 (``past``: the DressSelfTest row that
    proves an old walker steps over section 8 by its length)."""
    parts = [(BW.SECTION_STORY, bytes((i * 5) & 0xFF for i in range(BW.STORY_LEN))), (BW.SECTION_PARTY, _party_body(party)),
             (BW.SECTION_BAG, bytes(range(20))), (BW.SECTION_EVENT, bytes((1, 7)))]
    tail = [] if drop7 else [(BW.SECTION_DIALOG, bytes(range(90, 150)))]
    if dress is not None:
        tail = [(BW.SECTION_DRESS, dress)] + tail if before7 else tail + [(BW.SECTION_DRESS, dress)]
    if past:
        tail = tail + [(CP.SENTINEL_SECTION, CP.SENTINEL_BODY)]
    payload = b""
    for sid, body in parts + tail:
        payload = BW.append_section(payload, sid, body)
    return CP.build_frame(CP.TYPE_STATE, payload[:len(payload) - cut] if cut else payload)


def _dress_tape(path, frames) -> None:
    tap = CP.TapeWriter(path, mode="test", clock=lambda: 0.0)
    tap.write(CP.DIR_HOST, CP.build_pos_frame(250), t=0.1)
    for i, f in enumerate(frames):
        tap.write(CP.DIR_HOST, f, t=0.2 + i * 0.14)
    tap.write(CP.DIR_GUEST, _host_state_frame(None), t=9.0)          # a guest's frame never counts
    tap.close()


def test_dress_reads_section_8_off_a_hosts_tape(tmp_path, capsys):
    """[ff9mapkit netsync s139] `coop_peer.py dress` -- G9's cheap half, section 8 ON A REAL WIRE: on an s139 host's tape
    every type-5 frame carries section 8 right after section 7 and last, its body the twin's for the host's config (Vivi
    08 00 01 under GhostAs auto, GuestSlots 2, the COOPPARTY party), and the old readers' twins land the same story, party
    sections and sections 4-7 with it stripped -- exit 0. RED (exit 1) on an s138 host (no section 8), the wrong body, a
    section 8 BEFORE section 7, a 2-byte body, a frame cut inside it, and an old-reader twin that would consume id 8."""
    vivi = bytes((0x08, 0x00, 0x01))
    assert BW.host_dress_section("auto", 2, "host", False, [0, 1, 2, 3]) == vivi
    good = tmp_path / "s139.f9tape"
    _dress_tape(good, [_host_state_frame(vivi) for _ in range(5)])
    _h, records, _t = CP.read_tape(good)
    d = CP.tape_dress(records, vivi)
    assert (d["frames"], d["with8"], d["after7"], d["last"], d["malformed"], d["old_diff"], d["ok"]) == (5, 5, 5, 5, 0, 0,
                                                                                                         True), d
    assert d["bodies"] == {"08 00 01": 5}
    assert CP.main(["dress", str(good), "--ghost-as", "auto", "--guest-slots", "2", "--party", "0,1,2,3"]) == 0
    out = capsys.readouterr().out
    assert "08 00 01 x5 (08 00 01 (model 8, charId 1))" in out and "VERDICT: OK" in out
    assert CP.main(["dress", str(good), "--expect", "08 00 01"]) == 0 and CP.main(["dress", str(good)]) == 0
    assert CP.main(["dress", str(good), "--expect", "DC 00 FF"]) == 1                    # the wrong body
    assert CP.main(["dress", str(good), "--ghost-as", "auto", "--guest-slots", "0"]) == 1   # (a spectator: DC 00 FF)
    # [ff9mapkit netsync s139] --ghost-as needs --guest-slots (a silent default 0 would mean a spectator): exit 2
    assert CP.main(["dress", str(good), "--ghost-as", "auto"]) == 2
    capsys.readouterr()
    for name, frames in (("s138", [_host_state_frame(None)] * 3),
                         ("before7", [_host_state_frame(vivi, before7=True)] * 3),
                         ("no7", [_host_state_frame(vivi, drop7=True)] * 3),          # last, but not after section 7
                         ("short", [_host_state_frame(bytes((0x08, 0x00)))] * 3),
                         ("cut", [_host_state_frame(vivi), _host_state_frame(vivi, cut=1)]),
                         ("mixed", [_host_state_frame(vivi), _host_state_frame(bytes((0xDC, 0x00, 0xFF)))]),
                         ("past", [_host_state_frame(vivi, past=True)] * 3)):          # section 8 not LAST
        path = tmp_path / f"{name}.f9tape"
        _dress_tape(path, frames)
        assert CP.main(["dress", str(path)] + (["--expect", "08 00 01"] if name == "mixed" else [])) == 1, name
        out = capsys.readouterr().out
        assert "VERDICT: FAIL" in out, name
        if name == "s138":
            assert "none -- an s138-or-older host" in out
    assert CP.main(["dress", str(tmp_path / "missing.f9tape")]) == 2
    # the old-reader check can fail: a walker twin that would consume section 8 reads the frame differently
    real = BW.old_party_sections
    try:
        BW.old_party_sections = lambda p: [(s, b) for s, b in BW.walk_sections(p)[0] if s in (1, 2, 3, 8)]
        bad = CP.tape_dress(records, vivi)
    finally:
        BW.old_party_sections = real
    assert bad["old_diff"] == 5 and not bad["ok"] and bad["first_bad"].startswith("an old reader differs")
    # ...and a walker twin that STOPS at id 8 (it answers every EARLIER read alike, so the strip comparison alone is blind
    # to it -- section 8 is last on a real frame): the sentinel appended after section 8 catches it (the review's wire-2)
    real = BW.old_try_read_section

    def stop_at_8(payload, sid):
        off, data = 0, bytes(payload or b"")
        while off + 3 <= len(data):
            s, ln = data[off], data[off + 1] | (data[off + 2] << 8)
            if off + 3 + ln > len(data):
                return None
            if s == sid:
                return data[off + 3:off + 3 + ln]
            if s == BW.SECTION_DRESS:
                return None
            off += 3 + ln
        return None
    try:
        BW.old_try_read_section = stop_at_8
        stopped = CP.tape_dress(records, vivi)
    finally:
        BW.old_try_read_section = real
    assert stopped["old_diff"] == 5 and not stopped["ok"], stopped
    payload = CP.parse_frame(_host_state_frame(vivi))[1]
    assert CP.strip_section(payload, BW.SECTION_DRESS) == CP.parse_frame(_host_state_frame(None))[1]


def _speed_host_frame(speed=None, *, where: str = "before7", dress=None, twice: bool = False, cut: int = 0) -> bytes:
    """[ff9mapkit netsync s163] A host type-5 frame as an s163 BuildStateFrame composes it: the story, the party sections,
    section 5, section 10 (``speed``; None = an s162-or-older host) -- ``where`` it rides: "before7" (s163's order), "after7",
    "last" (after section 8) or "first" (before section 5) -- section 7, then section 8 (``dress``) last; ``twice`` rides
    section 10 a second time, ``cut`` truncates the payload."""
    head = [(BW.SECTION_STORY, bytes((i * 3) & 0xFF for i in range(BW.STORY_LEN))), (BW.SECTION_PARTY, _party_body()),
            (BW.SECTION_BAG, bytes(range(20)))]
    five, seven = [(BW.SECTION_EVENT, bytes((1, 7)))], [(BW.SECTION_DIALOG, bytes(range(90, 150)))]
    eight = [] if dress is None else [(BW.SECTION_DRESS, dress)]
    ten = [] if speed is None else [(BW.SECTION_SPEED, speed)] * (2 if twice else 1)
    order = {"before7": head + five + ten + seven + eight, "after7": head + five + seven + ten + eight,
             "last": head + five + seven + eight + ten, "first": head + ten + five + seven + eight}[where]
    payload = b""
    for sid, body in order:
        payload = BW.append_section(payload, sid, body)
    return CP.build_frame(CP.TYPE_STATE, payload[:len(payload) - cut] if cut else payload)


def test_speed_reads_section_10_off_a_hosts_tape(tmp_path, capsys):
    """[ff9mapkit netsync s163] `coop_peer.py speed` -- section 10 (the host's booster SETTING and FieldTPS) ON A REAL WIRE, modelled
    on `dress`: on an s163 host's tape every type-5 frame carries ONE section 10 after section 5, BEFORE section 7, with section 8
    still right after 7 and last; its body parses (setting, TPS), the settings are counted and the boosted frames named; the old
    readers' twins land the same story, party sections and sections 4-9 with it stripped, and step past it -- exit 0. RED (exit
    1) on an s162 host (none), section 10 after section 7, after section 8, before section 5, twice, a short or zero body, a cut
    frame, the wrong body, and an old-reader twin that would consume id 10."""
    boost, plain, dress = BW.speed_section_body(3, 30), BW.speed_section_body(1, 30), bytes((0x08, 0x00, 0x01))
    good = tmp_path / "s163.f9tape"
    _dress_tape(good, [_speed_host_frame(boost, dress=dress) for _ in range(3)] + [_speed_host_frame(plain) for _ in range(2)])
    _h, records, _t = CP.read_tape(good)
    d = CP.tape_speed(records)
    assert (d["frames"], d["with10"], d["ordered"], d["malformed"], d["old_diff"], d["boosted"], d["ok"]) == \
        (5, 5, 5, 0, 0, 3, True), d
    assert d["bodies"] == {"03 1E": 3, "01 1E": 2} and d["settings"] == {3: 3, 1: 2}
    assert CP.main(["speed", str(good)]) == 0
    out = capsys.readouterr().out
    assert "with section 10: 5 (in s163's order: 5, malformed: 0)" in out and "1 x2, 3 x3 (3 frame(s) boosted)" in out
    assert "VERDICT: OK" in out
    assert CP.main(["speed", str(good), "--expect", "03 1e"]) == 1                    # two frames carry 01 1e
    same = tmp_path / "same.f9tape"
    _dress_tape(same, [_speed_host_frame(boost) for _ in range(3)])
    assert CP.main(["speed", str(same), "--expect", "03 1e"]) == 0 and CP.main(["speed", str(same), "--expect", "03 3c"]) == 1
    _h, recs, _t = CP.read_tape(same)
    assert CP.tape_speed(recs, lambda p: boost)["ok"] and not CP.tape_speed(recs, lambda p: plain)["ok"]
    capsys.readouterr()
    for name, frames in (("s162", [_speed_host_frame(None)] * 3),
                         ("after7", [_speed_host_frame(boost, where="after7")] * 3),
                         ("last", [_speed_host_frame(boost, where="last", dress=dress)] * 3),   # section 8 no longer last
                         ("first", [_speed_host_frame(boost, where="first")] * 3),            # before section 5
                         ("twice", [_speed_host_frame(boost, twice=True)] * 3),
                         ("short", [_speed_host_frame(bytes((3,)))] * 3),
                         ("zero", [_speed_host_frame(bytes((0, 30)))] * 3),
                         ("cut", [_speed_host_frame(boost), _speed_host_frame(boost, cut=1)])):
        path = tmp_path / f"{name}.f9tape"
        _dress_tape(path, frames)
        assert CP.main(["speed", str(path)]) == 1, name
        out = capsys.readouterr().out
        assert "VERDICT: FAIL" in out, name
        if name == "s162":
            assert "none -- an s162-or-older host" in out
    assert CP.main(["speed", str(tmp_path / "missing.f9tape")]) == 2
    # the old-reader check can fail: a walker twin that would consume section 10 reads the frame differently
    real = BW.old_party_sections
    try:
        BW.old_party_sections = lambda p: [(s, b) for s, b in BW.walk_sections(p)[0] if s in (1, 2, 3, 10)]
        bad = CP.tape_speed(records)
    finally:
        BW.old_party_sections = real
    assert bad["old_diff"] == 5 and not bad["ok"] and bad["first_bad"].startswith("an old reader differs")
    payload = CP.parse_frame(_speed_host_frame(boost, dress=dress))[1]
    assert CP.strip_section(payload, BW.SECTION_SPEED) == CP.parse_frame(_speed_host_frame(None, dress=dress))[1]
    assert BW.read_host_speed(payload) == (True, 3, 30)
    # the order law on its own: one 10, after 5 / 6 / 9, before 7, with 8 (when it rides) right after 7 and last
    S5, S6, S7, S8, S9, S10 = (BW.SECTION_EVENT, BW.SECTION_TALK, BW.SECTION_DIALOG, BW.SECTION_DRESS, BW.SECTION_CHEST,
                               BW.SECTION_SPEED)
    for ids, want in (([0, 1, 5, 10, 7, 8], True), ([0, 5, 6, 10, 7], True), ([5, 9, 10, 7, 8], True), ([10, 7], True),
                      ([5, 7, 10, 8], False), ([5, 10, 7], True), ([10, 5, 7], False), ([5, 10, 9, 7], False),
                      ([5, 10, 10, 7], False), ([5, 10, 8, 7], False), ([5, 10, 7, 8, 10], False), ([5, 10], False),
                      ([5, 10, 7, 0, 8], False)):
        ids = [{5: S5, 6: S6, 7: S7, 8: S8, 9: S9, 10: S10}.get(i, i) for i in ids]
        assert CP.speed_order_ok(ids) is want, ids


def test_dress_finds_a_relative_tape_in_the_tape_home(tmp_path, monkeypatch, capsys):
    """[ff9mapkit netsync s139] The review's rwire-1: the s139 acceptance's step 3 names the s117 tape RELATIVELY
    (``.harness-runs/coop-tapes/<name>``) while the bench says to run from a WORKTREE, which has no tapes -- `dress` read
    "No such file" (exit 2) instead of its calibration red. Now a relative path missing from the cwd is looked up under the
    main repo, then by name in the tape home (COOP_TAPE_DIR here; else <main repo>/.harness-runs/coop-tapes), so from a cwd
    where ONLY the tape home holds the file both the relative form and the bare name read it (an s138 host's tape: exit 1,
    "none -- an s138-or-older host"); a name found nowhere is exit 2 naming every place tried, and an absolute path is
    never redirected."""
    home = tmp_path / "home" / ".harness-runs" / "coop-tapes"
    home.mkdir(parents=True)
    name = "20261014-224827-host250-s117.f9tape"
    _dress_tape(home / name, [_host_state_frame(None)] * 3)
    cwd = tmp_path / "worktree"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    monkeypatch.setenv("COOP_TAPE_DIR", str(home))
    assert CP.tape_home() == home.resolve()
    rel = f".harness-runs/coop-tapes/{name}"
    assert not (cwd / rel).exists()
    found, tried = CP.resolve_tape(rel)
    assert found is not None and found.resolve() == (home / name).resolve() and tried[0] == pathlib.Path(rel), tried
    for form in (rel, name):
        assert CP.main(["dress", form]) == 1, form
        out = capsys.readouterr().out
        assert "none -- an s138-or-older host" in out and "VERDICT: FAIL" in out, (form, out)
    assert CP.main(["dress", ".harness-runs/coop-tapes/missing.f9tape"]) == 2
    err = capsys.readouterr().err
    assert "no tape" in err and str(home / "missing.f9tape") in err, err
    absolute = tmp_path / "elsewhere" / name                      # an absolute path is read as given, never redirected
    found, tried = CP.resolve_tape(absolute)
    assert found is None and tried == [absolute]
    assert CP.main(["dress", str(absolute)]) == 2
    capsys.readouterr()
    monkeypatch.delenv("COOP_TAPE_DIR")                           # unset: the MAIN repo's .harness-runs/coop-tapes
    assert CP.tape_home().parts[-2:] == (".harness-runs", "coop-tapes")


def test_dress_judges_each_frame_against_its_own_party(tmp_path, capsys):
    """[ff9mapkit netsync s139] `coop_peer.py dress --ghost-as X --guest-slots N` with no --party reads EACH frame's own party
    off its section 1 (BW.party_slot_chars: the CharId byte is PLAYER.info.slot_no -- the host's PLAYER.Index, what its
    LiveSlotChars reads) and requires that frame's section 8 to be the twin's body for it: a tape whose party changes
    mid-run (Vivi seated, then gone) holds when the body follows the party, and reads FAIL -- naming the first frame that
    disagrees -- when it does not. The section-1 walker refuses a short body (ParseParty's own refusals)."""
    vivi, moogle = bytes((0x08, 0x00, 0x01)), bytes((0xDC, 0x00, 0xFF))
    assert BW.party_slot_chars(_party_body((0, 1, 2, 3))) == [0, 1, 2, 3]
    assert BW.party_slot_chars(_party_body((0, -1, 5, -1), names=["Zidane", "", "Quina!", ""], sas=[(), (), (7,) * 9,
                                                                                                    ()])) == [0, -1, 5, -1]
    assert BW.party_slot_chars(_party_body((0, 1, 2, 3))[:-1]) is None and BW.party_slot_chars(b"") is None
    assert BW.party_slot_chars(bytes(range(40))) is None
    follows = tmp_path / "follows.f9tape"
    _dress_tape(follows, [_host_state_frame(vivi, party=(0, 1, 2, 3))] * 3
                + [_host_state_frame(moogle, party=(0, -1, -1, -1))] * 2)
    assert CP.main(["dress", str(follows), "--ghost-as", "auto", "--guest-slots", "2"]) == 0
    out = capsys.readouterr().out
    assert "5 agree, 0 disagree" in out and "VERDICT: OK" in out
    stale = tmp_path / "stale.f9tape"
    _dress_tape(stale, [_host_state_frame(vivi, party=(0, 1, 2, 3))] * 3
                + [_host_state_frame(vivi, party=(0, -1, -1, -1))] * 2)
    assert CP.main(["dress", str(stale), "--ghost-as", "auto", "--guest-slots", "2"]) == 1
    out = capsys.readouterr().out
    assert "3 agree, 2 disagree" in out and "own party [0, -1, -1, -1] gives DC 00 FF" in out and "VERDICT: FAIL" in out
    # a fixed --party still checks one body for the whole tape (the stale tape's last frames then read as Vivi's)
    assert CP.main(["dress", str(stale), "--ghost-as", "auto", "--guest-slots", "2", "--party", "0,1,2,3"]) == 0
    _h, records, _t = CP.read_tape(stale)
    d = CP.tape_dress(records, CP.frame_expect("auto", 2))
    assert (d["disagree"], d["ok"]) == (2, False) and d["first_disagree"].startswith("section 8 08 00 01 on a frame")
    # [ff9mapkit netsync s140] --stage: the RECORDING engine's rules -- an s139 host shipped 00 00 FF for a Cinna-led
    # puppet slot (Cinna..Beatrix undressed there), an s140 host 6B 00 08 (her own model, rig 9); the default is s140
    cinna = tmp_path / "cinna.f9tape"
    undressed, worn = bytes((0x00, 0x00, 0xFF)), bytes((0x6B, 0x00, 0x08))
    _dress_tape(cinna, [_host_state_frame(undressed, party=(0, 8, -1, -1))] * 3)
    assert CP.main(["dress", str(cinna), "--ghost-as", "auto", "--guest-slots", "2", "--stage", "s139"]) == 0
    assert "VERDICT: OK" in capsys.readouterr().out
    assert CP.main(["dress", str(cinna), "--ghost-as", "auto", "--guest-slots", "2"]) == 1           # judged as s140
    assert "VERDICT: FAIL" in capsys.readouterr().out
    _dress_tape(cinna, [_host_state_frame(worn, party=(0, 8, -1, -1))] * 3)
    assert CP.main(["dress", str(cinna), "--ghost-as", "auto", "--guest-slots", "2", "--stage", "s140"]) == 0
    assert CP.main(["dress", str(cinna), "--ghost-as", "auto", "--guest-slots", "2", "--party", "0,8,-1,-1",
                    "--stage", "s139"]) == 1
    capsys.readouterr()


# ======================================================================================== [ff9mapkit netsync s165] where --pose
#: WORLD11's default on-foot anchor as its dispatcher writes it (studies/world-coop/S165-DESIGN.md K1; lane H F4): Int24 x * 256,
#: the u16 the Int16 -y * 256 is stored as, Int24 z * 256, the facing byte -- decoded (1145.7, 26.8, -825.5), Path D's recorded stamp
#: (1146, -27, -826) with the stored Y sign
WORLD11_RECORD = (293294, 58663, -211336, 199)


def _record_story(x24: int, y16: int, z24: int, yaw8: int, *, idx: int = 11, mode: int = 0, entrance: int = 35, choco: int = 0,
                  story: int = 2000, n: int = BW.STORY_LEN) -> bytes:
    """A section 0 laid out BY HAND from the raw record (an oracle independent of CP.story_with_pose): little-endian Int24 at 64 /
    69, the u16 at 67, the byte at 72, and [0..1] / [2..3] / [102] / [181] / [190]."""
    b = bytearray(n)
    for off, val, k in ((64, x24 & 0xFFFFFF, 3), (67, y16 & 0xFFFF, 2), (69, z24 & 0xFFFFFF, 3), (0, story, 2),
                        (2, entrance & 0xFFFF, 2)):
        for i in range(k):
            b[off + i] = (val >> (8 * i)) & 0xFF
    b[72], b[102], b[181], b[190] = yaw8, idx, choco, mode
    return bytes(b)


def _world_state_frame(story, *, flags: int = BW.HF_WORLD | BW.HF_CONTROL, hb: int = 7, intent=None) -> bytes:
    """A host type-5 frame as an s144+ BuildStateFrame composes it on the world map: section 0 (``story``; None = absent), section 4
    (``intent`` = its body; None = none), section 7 (battlewire's codec twin: ``flags`` at body[5], the heartbeat ``hb`` at
    body[3..4])."""
    payload = b""
    if story is not None:
        payload = BW.append_section(payload, BW.SECTION_STORY, story)
    if intent is not None:
        payload = BW.append_section(payload, BW.SECTION_INTENT, intent)
    payload = BW.append_section(payload, BW.SECTION_DIALOG, BW.dialog_section(0x0165, hb, flags))
    return CP.build_frame(CP.TYPE_STATE, payload)


def test_pose_integers_sign_extend_like_the_dispatchers_reads():
    """[ff9mapkit netsync s165] s24 / s16: little-endian, the top bit the sign (z is always negative on the world map)."""
    assert CP.s24(bytes((0xFF, 0xFF, 0xFF)), 0) == -1 and CP.s24(bytes((0x00, 0x00, 0x80)), 0) == -0x800000
    assert CP.s24(bytes((0xFF, 0xFF, 0x7F)), 0) == 0x7FFFFF and CP.s24(bytes((9, 0x01, 0x02, 0x03)), 1) == 0x030201
    assert CP.s16(bytes((0xFF, 0xFF)), 0) == -1 and CP.s16(bytes((0x00, 0x80)), 0) == -0x8000 and CP.s16(b"\x01\x02", 0) == 0x201
    assert CP.s24((-211336 & 0xFFFFFF).to_bytes(3, "little"), 0) == -211336
    assert CP.s16((58663).to_bytes(2, "little"), 0) == 58663 - 65536


def test_the_world11_default_record_decodes_to_its_stamp():
    """[ff9mapkit netsync s165] WORLD11's default (293294, 58663, -211336, 199) -> (x 1145.7, y 26.8, z -825.5), yaw 279.8 degrees,
    inside the torus; the raw record reads back as stored, and the neighbours at their bytes."""
    p = CP.story_pose(_record_story(*WORLD11_RECORD, idx=11, mode=0, entrance=35, choco=0, story=2000))
    assert (round(p["x"], 1), round(p["y"], 1), round(p["z"], 1)) == (1145.7, 26.8, -825.5)
    assert p["raw"] == WORLD11_RECORD and round(p["yaw"], 2) == 279.84 and p["torus"] and p["whole"]
    assert (p["idx"], p["mode"], p["entrance"], p["choco"], p["story"], p["navi"]) == (11, 0, 35, 0, 2000, 0)
    # the encoder is the decoder's inverse on the record (the bench's fabricated host)
    back = CP.story_with_pose(p["x"], p["z"], y=p["y"], yaw=p["yaw"], idx=11, entrance=35, story=2000)
    assert CP.story_pose(back)["raw"] == WORLD11_RECORD and back == _record_story(*WORLD11_RECORD)
    # a short section 0 (no travel mode) reads None; one that holds 190 but is not whole reads, not whole
    assert CP.story_pose(bytes(CP.POSE_NEED - 1)) is None and CP.story_pose(None) is None
    assert CP.story_pose(_record_story(*WORLD11_RECORD, n=CP.POSE_NEED))["whole"] is False


@pytest.mark.parametrize("b72,deg", [(0, 0.0), (64, 90.0), (128, 180.0), (192, 270.0), (255, 358.59375), (199, 279.84375)])
def test_the_facing_byte_is_256_steps_a_turn(b72, deg):
    """[ff9mapkit netsync s165] yaw = b72 * 360 / 256 (1.41 degrees a step); the encoder rounds a degree back into its step."""
    assert CP.story_pose(_record_story(0, 0, -256, b72))["yaw"] == deg
    assert CP.story_with_pose(0.0, -1.0, yaw=deg)[CP.POSE_YAW] == b72


def test_the_torus_guard_refuses_a_pose_outside_the_world():
    """[ff9mapkit netsync s165] 0 <= x < 1536 and -1280 < z <= 0, or ``torus`` is False (field flags in 64-72 while b6 lies)."""
    for x, z, ok in ((0.0, 0.0, True), (1535.99, -1279.99, True), (1536.0, -10.0, False), (-0.5, -10.0, False),
                     (10.0, 0.5, False), (10.0, -1280.0, False)):
        assert CP.story_pose(CP.story_with_pose(x, z))["torus"] is ok, (x, z)


@pytest.mark.parametrize("a,b,want", [
    ((1530.0, -10.0), (5.0, -10.0), (11.0, 0.0)),            # across the x seam: the short way round
    ((10.0, -5.0), (10.0, -1275.0), (0.0, 10.0)),            # across the z seam
    ((68.0, -444.0), (1197.37, -796.7), (1536 - 1129.37, 352.7)),   # FS_LANDING -> ICE_TILE: shorter west, across the seam
    ((100.0, -100.0), (100.0 + 1536 * 2, -100.0 - 1280), (0.0, 0.0)),  # whole turns are no distance
    ((700.0, -640.0), (700.0, -640.0), (0.0, 0.0)),
])
def test_the_torus_distance_takes_the_short_way_round(a, b, want):
    """[ff9mapkit netsync s165] dx = min(|dx|, 1536 - |dx|), dz = min(|dz|, 1280 - |dz|) -- symmetric, and the distance its length."""
    dx, dz = CP.torus_delta(a, b)
    assert (round(dx, 6), round(dz, 6)) == (round(want[0], 6), round(want[1], 6)) and CP.torus_delta(b, a) == (dx, dz)
    assert CP.torus_distance(a, b) == pytest.approx((want[0] ** 2 + want[1] ** 2) ** 0.5)
    # the check can fail: the naive distance across the x seam is 1525, not 11
    assert CP.torus_distance((1530.0, -10.0), (5.0, -10.0)) < 12.0 < abs(1530.0 - 5.0)


def test_frame_pose_reads_section_0_section_7_and_section_4():
    """[ff9mapkit netsync s165] One payload: the pose off the FIRST id-0 section, section 7's heartbeat (body[3..4]) and b6 / b1
    (body[5]), section 4's landed bit (a 3-byte body reads landed: an s163 host's)."""
    story = _record_story(*WORLD11_RECORD)
    row = CP.frame_pose(CP.parse_frame(_world_state_frame(story, hb=0x1234))[1])
    assert row["pose"]["raw"] == WORLD11_RECORD and row["whole"] and row["hb"] == 0x1234 and row["b6"] and row["b1"]
    assert row["flags"] == BW.HF_WORLD | BW.HF_CONTROL and row["intent"] is None and not row["intent_unlanded"]
    unlanded = CP.frame_pose(CP.parse_frame(_world_state_frame(story, intent=BW.intent_section_body(300, 5, False)))[1])
    assert unlanded["intent"] == {"field": 300, "landed": False} and unlanded["intent_unlanded"]
    landed = CP.frame_pose(CP.parse_frame(_world_state_frame(story, intent=BW.intent_section_body(300, 5, True)))[1])
    old = CP.frame_pose(CP.parse_frame(_world_state_frame(story, intent=BW.intent_section_body(300, 5, False)[:3]))[1])
    assert not landed["intent_unlanded"] and old["intent"]["landed"] and not old["intent_unlanded"]
    on_field = CP.frame_pose(CP.parse_frame(_world_state_frame(story, flags=BW.HF_ON_FIELD | BW.HF_CONTROL))[1])
    assert not on_field["b6"] and on_field["b1"]
    bare = CP.frame_pose(CP.parse_frame(_world_state_frame(None, flags=BW.HF_WORLD))[1])
    assert bare["pose"] is None and not bare["whole"] and bare["b6"] and not bare["b1"]
    # no section 7: no heartbeat, no bits
    nos7 = CP.frame_pose(BW.append_section(b"", BW.SECTION_STORY, story))
    assert nos7["hb"] is None and nos7["flags"] is None and not nos7["b6"] and nos7["pose"] is not None


def test_where_pose_prints_the_hosts_pose_per_frame(tmp_path, capsys):
    """[ff9mapkit netsync s165] `coop_peer.py where <tape> --pose`: the where report and its verdict, then one row a second per host
    state frame -- the field, b6 / b1, the heartbeat, x y z yaw, [102] [190] [2..3] [181] [0..1] -- every edge kept (the walk out,
    the teleport to the Ice Cavern tile), and with --near the torus distance. The exit code stays --want's."""
    tap = CP.TapeWriter(tmp_path / "walk.f9tape", mode="test", clock=lambda: 0.0)
    tap.write(CP.DIR_HOST, CP.build_pos_frame(6603), t=0.0)
    fs, ice = CP.story_with_pose(68.0, -444.0, yaw=90.0, idx=11), CP.story_with_pose(1197.37, -796.7, yaw=180.0, idx=11)
    t = 0.1
    for i in range(10):                                            # on 6603 (b3 on field), the exit's arrival constant in 64-72
        tap.write(CP.DIR_HOST, _world_state_frame(fs, flags=BW.HF_ON_FIELD | BW.HF_CONTROL, hb=i), t=t)
        t += 0.15
    tap.write(CP.DIR_HOST, CP.build_pos_frame(0), t=t)
    for i in range(20):                                            # on the world map at the landing (b6 + b1)
        tap.write(CP.DIR_HOST, _world_state_frame(fs, hb=10 + i), t=t)
        t += 0.15
    for i in range(20):                                            # teleported to the tile
        tap.write(CP.DIR_HOST, _world_state_frame(ice, hb=30 + i), t=t)
        t += 0.15
    tap.close()
    path = str(tmp_path / "walk.f9tape")
    rows = CP.tape_poses(CP.read_tape(path)[1])
    assert len(rows) == 50 and rows[0]["field"] == 6603 and rows[-1]["field"] == 0
    assert [r["b6"] for r in rows].index(True) == 10 and round(rows[-1]["pose"]["x"], 2) == 1197.37
    thin = CP.pose_rows_thinned(rows, 1.0)
    assert thin[0] is rows[0] and thin[-1] is rows[-1] and rows[10] in thin and len(thin) < len(rows)
    assert CP.pose_rows_thinned(rows, 0) == rows
    assert CP.main(["where", path, "--want", "world", "--pose", "--near", "1197.37,-796.7"]) == 0
    out = capsys.readouterr().out
    assert "VERDICT (--want world): OK" in out and "50 host state frame(s), 50 with a pose, 40 of them with b6" in out
    assert "field 6603  b6 0 b1 1" in out and "field 0  b6 1 b1 1" in out and "x  1197.37" in out
    assert "idx 11 mode 0 entrance 35 choco 0 story 0" in out and out.rstrip().endswith("| d 0.0")
    assert out.index("VERDICT") < out.index("POSE (")                # the pose table is a report after the verdict
    assert CP.main(["where", path, "--want", "none", "--pose"]) == 1    # the verdict still judges
    capsys.readouterr()
    assert CP.main(["where", path]) == 0 and "POSE (" not in capsys.readouterr().out   # no --pose, no table
    with pytest.raises(SystemExit):
        CP.main(["where", path, "--pose", "--near", "nowhere"])
    capsys.readouterr()


# ======================================================================================== [ff9mapkit netsync s166] the v15 wire lane
# S166-DESIGN.md decision 2 (the v15 law), decision 4 (the world trailer) and "Tapes": this peer reads v14 and v15, SENDS the version
# the game speaks (never a constant), restamps a v14 tape up to a v15 guest, freezes a host the way its writer re-sends, and plays a
# walking v15 guest. A synthetic trailer here is laid out BY HAND from decision 4's table (an oracle independent of the codec).
def _trailer_by_hand(*, caps=1, seq=0x0102, ms=0x0A0B0C0D, place=4, state=0x86, why=0x21, world=9011, pos=(68.0, -2.5, -444.0),
                     rot=(0.0, 0.5, 0.0, 0.75), mode=0, model=310, anim=0x1234, af=3, fn=12, digest=0xCAFEF00D, tps=28,
                     flags=1, tfmt=1) -> bytes:
    """Decision 4's 55 bytes at their documented offsets (39..93 of the payload), little-endian, written field by field."""
    b = bytearray(55)

    def put(off, fmt, *v):
        struct.pack_into(fmt, b, off - 39, *v)
    put(39, "<B", tfmt)
    put(40, "<H", caps)
    put(42, "<H", seq)
    put(44, "<I", ms)
    put(48, "<B", place)
    put(49, "<B", state)
    put(50, "<B", why)
    put(51, "<H", world)
    put(53, "<3f", *pos)
    put(65, "<4f", *rot)
    put(81, "<B", mode)
    put(82, "<H", model)
    put(84, "<H", anim)
    put(86, "<B", af)
    put(87, "<B", fn)
    put(88, "<I", digest)
    put(92, "<B", tps)
    put(93, "<B", flags)
    return bytes(b)


def _v15_world_frame(**kw) -> bytes:
    """A v15 host's world-map type-0 frame: the 39-byte world sentinel (field 0, a zero pose, identity, frame 0/0) + the trailer."""
    return CP.build_pos_frame(0, wire=15, rot=(0.0, 0.0, 0.0, 1.0), anim_frame=0, frame_n=0, trailer=_trailer_by_hand(**kw))


@pytest.mark.parametrize("wire", [14, 15])
def test_the_codec_reads_and_builds_both_wires_and_restamps_only_byte_1(wire):
    built = CP.build_pos_frame(250, anim=0x0102, model=0x0304, mesh_vis=0x0506, loco=3, pos=(1.5, -2.0, 3.0),
                               rot=(0.0, 0.0, 0.5, 1.0), wire=wire)
    assert built[:2] == bytes([0xF9, wire]) and built[2:] == POS_FIXTURE[2:]          # the rest is byte-identical across wires
    assert CP.frame_wire(built) == wire and CP.parse_frame(built) == (CP.TYPE_POS, built[5:])
    assert CP.parse_frame(built, versions=(29 - wire,)) is None                        # an engine reads ITS OWN version only
    other = CP.restamp(built, 29 - wire)
    assert other[1] == 29 - wire and other[:1] + other[2:] == built[:1] + built[2:]
    assert CP.restamp(b"not a frame", 15) == b"not a frame" and CP.frame_wire(b"\xF8\x0F\x00\x00\x00") is None
    assert "this side reads 15: mixed engine builds never sync" in CP.frame_header_text(bytes([0xF9, 14, 0, 0, 0]), (15,))
    assert "different wire version" not in CP.frame_header_text(built)


def test_the_world_trailer_is_decision_4s_table_byte_for_byte():
    by_hand = _trailer_by_hand()
    built = CP.build_world_trailer(caps=1, seq=0x0102, ms=0x0A0B0C0D, place=4, state=0x86, why=0x21, world=9011,
                                   pos=(68.0, -2.5, -444.0), rot=(0.0, 0.5, 0.0, 0.75), mode=0, model=310, anim=0x1234,
                                   anim_frame=3, frame_n=12, digest=0xCAFEF00D, world_tps=28, flags=1)
    assert built == by_hand and CP.TRAILER_LEN == 55 and CP.TRAILER_AT == 39 and CP.POS_V15_LEN == 94
    payload = CP.parse_frame(_v15_world_frame())[1]
    assert len(payload) == 94
    p = CP.parse_pos_payload(payload)
    assert (p["field"], p["has_frame"], p["anim_frame"], p["frame_n"], p["length"]) == (0, True, 0, 0, 94)   # s157 bytes unmoved
    tr = p["trailer"]
    assert (tr["tfmt"], tr["caps"], tr["seq"], tr["ms"], tr["place"], tr["state"], tr["why"], tr["world"]) == (
        1, 1, 0x0102, 0x0A0B0C0D, 4, 0x86, 0x21, 9011)
    assert tr["pos"] == (68.0, -2.5, -444.0) and tr["rot"] == (0.0, 0.5, 0.0, 0.75)
    assert (tr["mode"], tr["model"], tr["anim"], tr["anim_frame"], tr["frame_n"], tr["digest"], tr["world_tps"], tr["flags"]) == (
        0, 310, 0x1234, 3, 12, 0xCAFEF00D, 28, 1)
    assert tr["block_valid"] and tr["follows"] and (tr["why_rule"], tr["why_code"]) == (2, 1)
    assert CP.parse_world_trailer(payload + b"\xEE" * 9) == tr                          # a later fmt's bytes: read forward
    released = CP.parse_world_trailer(CP.parse_frame(_v15_world_frame(state=0x84, flags=1))[1])
    assert released["state"] & CP.ST_FROZEN == 0 and released["follows"]               # "follows" rides flags b0, not state b0
    assert not CP.parse_world_trailer(CP.parse_frame(_v15_world_frame(caps=0))[1])["block_valid"]
    assert not CP.parse_world_trailer(CP.parse_frame(_v15_world_frame(place=6))[1])["block_valid"]   # a diorama
    assert not CP.parse_world_trailer(CP.parse_frame(_v15_world_frame(world=0))[1])["block_valid"]   # [ff9mapkit netsync s166] a zeroed block


def test_a_capless_peer_is_absent_tfmt0_or_short_and_the_trailer_needs_the_s157_bytes():
    rec39 = CP.build_pos_payload(0, anim_frame=0, frame_n=0)
    assert [CP.trailer_kind(x) for x in (rec39[:37], rec39, rec39 + b"\x00" * 55, rec39 + b"\x01" * 10,
                                         rec39 + _trailer_by_hand())] == ["absent", "absent", "tfmt0", "short", "fmt1"]
    for capless in (rec39, rec39 + b"\x00" * 55, rec39 + b"\x01" * 10):
        assert CP.parse_world_trailer(capless) is None and CP.parse_pos_payload(capless)["trailer"] is None
        assert CP.trailer_text(None, capless).startswith("capless (")
    with pytest.raises(ValueError, match="39-byte s157 record"):
        CP.build_pos_frame(0, trailer=_trailer_by_hand())                              # 37 bytes cannot carry one
    zeroed = CP.world_block_zeroed({"place": CP.PLACE_FIELD, "world": 9011, "pos": (1.0, 2.0, 3.0), "mode": 1, "model": 310})
    assert (zeroed["world"], zeroed["pos"], zeroed["mode"], zeroed["model"], zeroed["rot"]) == (0, (0.0, 0.0, 0.0), 0, 0,
                                                                                               (0.0, 0.0, 0.0, 0.0))
    kept = CP.world_block_zeroed({"place": CP.PLACE_WORLD, "world": 9011, "pos": (1.0, 2.0, 3.0)})
    assert kept["world"] == 9011 and kept["pos"] == (1.0, 2.0, 3.0)
    assert "trailer place 4 (world live) world 9011 at (68.0, -444.0)" in CP.describe_frame(
        CP.TYPE_POS, CP.parse_frame(_v15_world_frame())[1])


def test_the_relay_keepalive_is_the_engines_byte_for_byte():
    """[ff9mapkit netsync s166] NetSyncWire.KeepaliveTrailer on the relay constructor's 65535 sentinel (every v15 frame carries a trailer,
    the sentinel included): the s157 record of BuildPosPayload(65535, 0, 0, 0, 0, zero, identity, 0, 0), then tfmt 1, caps b0, place 0,
    seq / ms / state / why / flags 0, the world block and digest zero, worldTps clamped -- the writer re-sends it unchanged, so the fake
    guest's sentinel is the same bytes every tick, in every trailer mode but "off" (a capless 39 B peer)."""
    rec = CP.build_pos_payload(CP.FIELD_SENTINEL, rot=(0.0, 0.0, 0.0, 1.0), anim_frame=0, frame_n=0)
    by_hand = rec + _trailer_by_hand(caps=1, seq=0, ms=0, place=0, state=0, why=0, world=0, pos=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0, 0.0),
                                     mode=0, model=0, anim=0, af=0, fn=0, digest=0, tps=28, flags=0)
    assert CP.keepalive_payload(28) == by_hand and len(by_hand) == CP.POS_V15_LEN == 94
    tr = CP.parse_pos_payload(by_hand)["trailer"]
    assert (tr["place"], tr["caps"], tr["seq"], tr["world_tps"]) == (CP.PLACE_NONE, CP.CAP_WORLD_POSE, 0, 28)
    assert not tr["block_valid"] and not tr["follows"]
    assert CP.keepalive_trailer(300)[92 - 39] == 255 and CP.keepalive_trailer(-5)[92 - 39] == 0    # OwnWorldTps clamps to 0..255
    for mode in ("auto", "tfmt0"):
        m = CP.GuestModel(trailer=mode)
        sent = [CP.parse_frame(m.outgoing(t, 15)[0])[1] for t in (0.0, 0.5, 1.0)]
        assert sent == [CP.keepalive_payload(CP.WALK_TPS)] * 3, mode                                 # no seq: the constructor's slot
    assert CP.parse_frame(CP.GuestModel(trailer="off").outgoing(0.0, 15)[0])[1] == rec                # capless: 39 B
    assert CP.parse_frame(CP.GuestModel().outgoing(0.0, 14)[0])[1] == CP.build_pos_payload(CP.FIELD_SENTINEL)   # v14: unchanged


def test_block_valid_is_the_engines_and_tfmt0_is_pose_off():
    """[ff9mapkit netsync s166] BlockValid needs place 4, caps b0 AND a nonzero world (a sender with no real walker -- the dummy, the bee
    scene -- zeroes the block on place 4); `--trailer tfmt0` is WriteTrailer's Fmt 0 (`worldwalk pose off`): 55 zero bytes, 94 B, capless."""
    assert CP.parse_world_trailer(CP.parse_frame(_v15_world_frame())[1])["block_valid"]
    zeroed = CP.parse_world_trailer(CP.parse_frame(_v15_world_frame(world=0, pos=(0.0, 0.0, 0.0)))[1])
    assert zeroed["place"] == CP.PLACE_WORLD and zeroed["caps"] & CP.CAP_WORLD_POSE and not zeroed["block_valid"]
    assert CP.TFMT0_TRAILER == bytes(55) and CP.TRAILER_MODES == ("auto", "tfmt0", "off")
    m = CP.GuestModel(trailer="tfmt0")
    m.on_host_frame(CP.TYPE_POS, CP.build_pos_payload(250, anim_frame=0, frame_n=4), 0.0)
    pay = CP.parse_frame(m.outgoing(0.0, 15)[0])[1]
    assert len(pay) == 94 and pay[39:] == bytes(55) and CP.trailer_kind(pay) == "tfmt0" and CP.parse_world_trailer(pay) is None
    walk = CP.GuestModel(walk=CP.WorldWalkPlan(out_s=0.0, load_s=0.0), trailer="tfmt0")
    pay = CP.parse_frame(walk.outgoing(0.0, 15)[0])[1]
    assert len(pay) == 94 and CP.trailer_kind(pay) == "tfmt0"
    assert CP.build_parser().parse_args(["serve-guest", "--trailer", "tfmt0"]).trailer == "tfmt0"


#: decision 4's table: each trailer field's ABSOLUTE payload offset (the engine's Tf* names, + 39)
_DECISION4_OFFSETS = {"Fmt": 39, "Caps": 40, "Seq": 42, "Ms": 44, "Place": 48, "State": 49, "Why": 50, "World": 51, "X": 53, "Y": 57,
                      "Z": 61, "RotX": 65, "RotY": 69, "RotZ": 73, "RotW": 77, "Mode": 81, "Model": 82, "Anim": 84, "AnimFrame": 86,
                      "FrameN": 87, "Digest": 88, "Tps": 92, "Flags": 93}


def _kit_offsets() -> dict:
    """The kit codec's own offsets, read off its struct (one format code per field, in decision 4's order; ``3f`` / ``4f`` expanded)."""
    codes = []
    for n, c in re.findall(r"(\d*)([BHIf])", CP._TRAILER.format.lstrip("<")):
        codes += [c] * int(n or 1)
    out, at = {}, CP.TRAILER_AT
    for name, c in zip(_DECISION4_OFFSETS, codes):
        out[name] = at
        at += struct.calcsize("<" + c)
    assert at == CP.POS_V15_LEN and len(codes) == len(_DECISION4_OFFSETS)
    return out


def _consts(text: str, names: str) -> dict:
    """``Name = value`` pairs (ints, hex too) of the C# names matching ``names`` (a regex) in ``text``."""
    return {m.group(1): int(m.group(2), 0) for m in re.finditer(r"\b(" + names + r")\s*=\s*(0x[0-9A-Fa-f]+|\d+)\b", text)}


def test_s166_the_codec_is_the_engines_trailer_and_wire_lines():
    """[ff9mapkit netsync s166] BY STAGE, read off this branch's stack (never the clone). Once the s166 patch is live: the kit's trailer
    codec IS the engine's -- every offset, the fmt and its length, the caps / place / state / flag bits, the kind names, BlockValid's terms,
    the tfmt-0 build, the relay keepalive -- and the wire lines the benches grep are the engine's own text. Before it (the deployed A0b
    stage): the stack speaks 14 and carries no trailer at all."""
    from ._patchstack import msr
    s166 = any(n.startswith("s166-") and n not in msr.DEAD for n in msr.stack())
    sock = "\n".join(stack_file("NetSyncSocket.cs"))
    version = int(re.search(r"public const Byte Version = (\d+);", sock).group(1))
    if not s166:
        assert version == CP.WIRE_V14 and "KeepaliveTrailer" not in sock and "TrailerKindAt" not in sock
        return
    assert version == CP.WIRE_V15
    ww = "\n".join(stack_file("NetSyncWorldWalk.cs"))
    assert re.search(r"public const Int32 PosLenFrame = 39;", sock) and CP.TRAILER_AT == CP.POS_FRAME_LEN == 39
    assert re.search(r"TrailerAt = NetSyncWire\.PosLenFrame;", ww)
    assert _consts(ww, r"TrailerFmt|TrailerLen") == {"TrailerFmt": CP.TRAILER_FMT, "TrailerLen": CP.TRAILER_LEN}
    tf = {k[2:]: v + 39 for k, v in _consts(re.search(r"private const Int32 TfFmt = 0,.*?;", ww, re.S).group(0), r"Tf\w+").items()}
    assert tf == _DECISION4_OFFSETS == _kit_offsets()
    caps = _consts(ww, r"Cap(?:WorldPose|WorldFp|Comms|GuestMenu|CmdV2)")
    assert caps == {"CapWorldPose": CP.CAP_WORLD_POSE, "CapWorldFp": CP.CAP_WORLD_FP, "CapComms": CP.CAP_COMMS,
                    "CapGuestMenu": CP.CAP_GUEST_MENU, "CapCmdV2": CP.CAP_CMD_V2}
    assert re.search(r"OwnCaps = CapWorldPose;", ww)
    places = _consts(ww, r"Place(?:None|Field|Transition|WorldLoading|World|Battle|Diorama)")
    assert places == {"PlaceNone": CP.PLACE_NONE, "PlaceField": CP.PLACE_FIELD, "PlaceTransition": CP.PLACE_TRANSITION,
                      "PlaceWorldLoading": CP.PLACE_WORLD_LOADING, "PlaceWorld": CP.PLACE_WORLD, "PlaceBattle": CP.PLACE_BATTLE,
                      "PlaceDiorama": CP.PLACE_DIORAMA}
    bits = _consts(ww, r"St(?:Frozen|Walking|Control|FullMap|Mismatch|WorldOut|Scene|Visible)|FlagFollow")
    assert bits == {"StFrozen": CP.ST_FROZEN, "StWalking": CP.ST_WALKING, "StControl": CP.ST_CONTROL, "StFullMap": CP.ST_FULLMAP,
                    "StMismatch": CP.ST_MISMATCH, "StWorldOut": CP.ST_WORLDOUT, "StScene": CP.ST_SCENE, "StVisible": CP.ST_VISIBLE,
                    "FlagFollow": CP.FLAG_FOLLOW}
    kinds = re.search(r"KindNames = \{([^}]*)\}", ww).group(1)
    assert tuple(re.findall(r'"(\w+)"', kinds)) == BW.WIRE_PEER_KINDS == ("absent", "tfmt0", "short", "fmt1")
    rec = CP.build_pos_payload(0, anim_frame=0, frame_n=0)
    assert [CP.trailer_kind(x) for x in (rec, rec + bytes(55), rec + b"\x01" * 10, rec + _trailer_by_hand())] == list(BW.WIRE_PEER_KINDS)
    valid = re.search(r"Boolean BlockValid \{ get \{ return ([^;]*);", ww).group(1)
    assert re.sub(r"\s+", " ", valid) == "Has && Place == PlaceWorld && (Caps & CapWorldPose) != 0 && World != 0", valid
    write = re.search(r"internal static Int32 WriteTrailer\(.*?\n        \}", ww, re.S).group(0)
    assert re.search(r"Array\.Clear\(dst, off, TrailerLen\);\s*if \(t\.Fmt <= 0\)\s*return TrailerLen;", write)   # tfmt 0: all zero
    keep = re.search(r"internal static Byte\[\] KeepaliveTrailer\(Int32 worldTps\)\s*\{(.*?)\n        \}", sock, re.S).group(1)
    body = ["NetSyncWorldWalk.WorldTrailer t = new NetSyncWorldWalk.WorldTrailer();", "t.Fmt = NetSyncWorldWalk.TrailerFmt;",
            "t.Caps = NetSyncWorldWalk.OwnCaps;", "t.Place = NetSyncWorldWalk.PlaceNone;", "t.WorldTps = worldTps;",
            "Byte[] b = new Byte[NetSyncWorldWalk.TrailerLen];", "NetSyncWorldWalk.WriteTrailer(b, 0, t, false);", "return b;"]
    two = re.search(r"internal static Byte\[\] KeepaliveTrailer\(Int32 worldTps, Int32 caps\)\s*\{(.*?)\n        \}", sock, re.S)
    if two is None:                                     # s166: the one form, OwnCaps (0x0001)
        assert [ln.strip() for ln in keep.strip().splitlines()] == body
    else:                                               # [ff9mapkit netsync s167] BY STAGE: the one form delegates with s166's word, the two-
        # argument form (the relay's LIVE word: coop_peer.keepalive_trailer's ``caps``) is that body with the caller's caps
        assert [ln.split("//", 1)[0].strip() for ln in keep.strip().splitlines()] == ["return KeepaliveTrailer(worldTps, NetSyncWorldWalk.OwnCaps);"]
        assert [ln.strip() for ln in two.group(1).strip().splitlines()] == [ln.replace("NetSyncWorldWalk.OwnCaps", "caps") for ln in body]
    relay = "\n".join(stack_file("NetSyncRelay.cs"))
    assert re.search(r"BuildPosPayload\(65535, 0, 0, 0, 0, Vector3\.zero, Quaternion\.identity, 0, 0,[^\n]*\n\s*NetSyncWire\.KeepaliveTrailer\(",
                     relay)
    # the lines: the peer-version line, the own-wire line (its three transports at its one call site), the owner words
    peer = re.search(r"internal static String WirePeerLine\(Int32 peer, Int32 own\)\s*\{\s*return ([^;]*);", ww).group(1)
    assert re.sub(r"\s+", " ", peer) == ('"the partner\'s engine speaks wire " + peer + ", this one speaks " + own + " -- update both '
                                         'machines"')
    assert re.search(r'Log\.Message\("\[NetSync\] " \+ NetSyncWorldWalk\.WirePeerLine\(hdr\[1\], NetSyncWire\.Version\)\);', sock)
    assert BW.log_peer_wire(14, 15) == "[NetSync] the partner's engine speaks wire 14, this one speaks 15 -- update both machines"
    own = re.search(r"internal static String OwnWireLine\(String transport, Int32 own, Int32 caps\)\s*\{\s*return ([^;]*);", ww).group(1)
    assert re.sub(r"\s+", " ", own) == ('"own wire: this engine speaks wire " + own + " (caps 0x" + (caps & 0xFFFF).ToString("X4") + ") on " '
                                        '+ transport + " -- the partner\'s engine must speak the same"')
    client = "\n".join(stack_file("NetSyncClient.cs"))
    site = re.search(r'Log\.Message\("\[NetSync\] " \+ NetSyncWorldWalk\.OwnWireLine\(_relayUrl\.Length > 0 \? "([^"]+)" : '
                     r'\(_role == "host" \? "([^"]+)" : "([^"]+)"\)', client)
    assert site and site.groups() == ("the relay", "tcp (host)", "tcp (client)") == BW.OWN_WIRE_TRANSPORTS
    for transport in BW.OWN_WIRE_TRANSPORTS:
        m = re.fullmatch(BW.OWN_WIRE_RE, BW.log_own_wire(transport, CP.WIRE_V15, CP.CAP_WORLD_POSE))
        assert m and m.groups() == ("15", "0001", transport)
    assert re.fullmatch(BW.PEER_WIRE_RE, BW.log_peer_wire(14, 15)).groups() == ("14", "15")
    assert re.search(r'LineWireMismatch = "' + re.escape(BW.WORDS_WIRE_MISMATCH) + '";', ww)
    assert re.search(r'Log\.Message\("' + re.escape(BW.LOG_TCP_REDIAL_QUIET) + r'" \+ _redialQuiet', sock)


@pytest.mark.parametrize("deg", [0.0, 45.0, 90.0, 179.0, 270.0, 359.0])
def test_the_rotations_heading_round_trips(deg):
    assert CP.quat_yaw(CP.yaw_quat(deg)) == pytest.approx(deg, abs=1e-6)
    assert CP.quat_yaw((0.0, 0.0, 0.0, 0.0)) == 0.0


@pytest.mark.parametrize("mode, guest, tape, send, how", [
    ("auto", 15, 14, 15, "restamped from the tape's 14 to the guest's own"),      # THE RESTAMP: a capless v15 host
    ("auto", 14, 14, 14, "as recorded"),
    ("auto", 15, 15, 15, "as recorded"),
    ("auto", 14, 15, 15, "cannot be restamped to the guest's 14"),                  # never DOWN: it never pairs
    ("auto", 16, 14, 14, "cannot be restamped to the guest's 16"),
    ("auto", None, 14, 14, "carried no NetSyncWire header"),
    ("tape", 15, 14, 14, "it DROPS every frame and never pairs"),                   # A-WIRE's unrestamped calibration
    ("15", 15, 14, 15, "pinned --wire, restamped from the tape's 14"),
    ("15", 14, 14, 15, "the guest speaks 14: it DROPS every frame"),
])
def test_replay_send_wire_follows_the_guests_header_and_never_restamps_down(mode, guest, tape, send, how):
    got_send, got_how = CP.replay_send_wire(mode, guest, tape)
    assert got_send == send and how in got_how
    assert ("DROPS" in got_how) == (guest is not None and guest != send)


def test_the_replay_restamps_every_frame_to_the_send_wire_byte_identical_otherwise():
    recs = _synthetic_host(duration=1.0, battles=((0.2, 0.8, 7),))
    frames = CP.host_frames(recs)
    clock, out = FakeClock(), []
    rep = CP.Replayer(frames, start=0.0, send=lambda b: out.append(b) or True, log=lambda m: None, clock=clock,
                      sleep=clock.sleep, wire=15)
    assert rep.run()["sent"] == len(frames) == len(out)
    assert all(b[1] == 15 and b[:1] + b[2:] == r.payload[:1] + r.payload[2:] for b, (r, _w, _p) in zip(out, frames))
    out.clear()
    CP.Replayer(frames, start=0.0, send=lambda b: out.append(b) or True, log=lambda m: None, clock=clock,
                sleep=clock.sleep, wire=None).run()
    assert out == [r.payload for r, _w, _p in frames]                                  # None: as recorded


def _state_frame(i):
    return CP.build_frame(CP.TYPE_STATE, bytes([i & 0xFF]) * 8)


def test_the_freeze_resends_the_live_slots_byte_identical_and_resumes_on_the_timeline():
    """`--freeze-at 1.0 --freeze-for 0.5`: the tape's own frames inside the window are held back; every tick the LAST pos and state
    frames go out again byte-identical (CollectOutgoing's slot order: pos before state); a slot that went quiet before the freeze (the
    battle lane, over at 0.4 s) is never re-sent; after the window the timeline resumes at the frames' own times."""
    recs, t, i = [], 0.0, 0
    while t <= 2.0:
        recs.append(CP.Record(round(t, 6), CP.DIR_HOST, CP.build_pos_frame(250, anim=i)))
        recs.append(CP.Record(round(t, 6), CP.DIR_HOST, _state_frame(i)))
        if t <= 0.4:
            recs.append(CP.Record(round(t, 6), CP.DIR_HOST, _battle_frame(i + 1, 5)))
        t += 1 / 30
        i += 1
    frames = CP.host_frames(recs)
    clock, sent, notes = FakeClock(), [], []
    rep = CP.Replayer(frames, start=0.0, send=lambda b: True, log=notes.append, clock=clock, sleep=clock.sleep,
                      on_sent=lambda rec, wtype, payload: sent.append((clock.now - 1000.0, rec.t, rec.payload)),
                      freezes=[(1.0, 0.5)])
    summary = rep.run()
    inside = [x for x in sent if 1.0 <= x[0] < 1.5]
    last_pos = max((r for r, w, _p in frames if w == CP.TYPE_POS and r.t < 1.0), key=lambda r: r.t)
    last_state = max((r for r, w, _p in frames if w == CP.TYPE_STATE and r.t < 1.0), key=lambda r: r.t)
    assert inside and {x[2] for x in inside} == {last_pos.payload, last_state.payload}   # only those two, byte-identical
    assert [x[2] for x in inside[:2]] == [last_pos.payload, last_state.payload]           # pos, then state
    assert len(inside) == 2 * len([k for k in range(100) if 1.0 + k * CP.TICK_S < 1.5])  # one pair per writer tick
    assert summary["resent"] == len(inside) and summary["frozen"] == len([r for r, _w, _p in frames if 1.0 <= r.t < 1.5])
    after = [x for x in sent if x[0] >= 1.5]
    assert after and all(x[1] >= 1.5 and x[0] == pytest.approx(x[1], abs=1e-6) for x in after)   # the original timeline
    assert any(n.startswith("FREEZE at tape 1.00 s") and "slots: pos, state" in n for n in notes)
    assert any(n.startswith("FREEZE over at tape 1.50 s") for n in notes)


def test_replay_host_cli_refuses_a_restamp_down_and_a_bad_freeze(tmp_path, capsys):
    v15 = tmp_path / "v15.f9tape"
    _write_tape(v15, [(0.0, CP.DIR_HOST, _v15_world_frame())])
    assert CP.main(["replay-host", str(v15), "--wire", "14"]) == 2
    assert "would restamp a wire-15 tape DOWN" in capsys.readouterr().out
    v14 = tmp_path / "v14.f9tape"
    _write_tape(v14, [(0.0, CP.DIR_HOST, CP.build_pos_frame(250))])
    assert CP.main(["replay-host", str(v14), "--freeze-at", "1", "--freeze-at", "2", "--freeze-for", "1",
                    "--freeze-for", "0"]) == 2
    assert "--freeze-for (> 0 s)" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        CP.main(["replay-host", str(v14), "--wire", "13"])
    capsys.readouterr()


def test_replay_host_restamps_a_v14_tape_for_a_v15_guest_and_says_so_before_the_replay(tmp_path):
    recs = _synthetic_host(duration=1.0, battles=())
    frames = CP.host_frames(recs)
    log, buf = _log()
    tap = CP.TapeWriter(tmp_path / "replay.f9tape", mode="replay-host", extra={"source_wire": 14})
    rh = CP.ReplayHost(frames, start=0.0, log=log, tap=tap)
    listener = CP.Listener(0, rh.on_conn, log=log)
    runner = threading.Thread(target=rh.run, daemon=True)
    runner.start()
    try:
        guest = CP.dial_ws(_ws_url(listener.port), CP.session_path("ff9-v15", "guest"))
        guest.send(_v15_world_frame())                    # a v15 guest's keepalive: its header names 15
        got = _recv_frames_any(guest, 1.3)
        runner.join(TIMEOUT)
    finally:
        rh.close()
        listener.close()
        tap.close()
    assert got and all(b[1] == 15 for b in got)                                    # every replayed frame restamped
    assert [b[:1] + b[2:] for b in got] == [r.payload[:1] + r.payload[2:] for r, _w, _p in frames][:len(got)]
    text = buf.getvalue()
    line = CP.GUEST_WIRE_LINE.format(guest=15, send=15, how="restamped from the tape's 14 to the guest's own")
    assert line in text and text.index(line) < text.index("REPLAY start")
    assert "guest world trailer: place 4 (world live) world 9011" in text
    header, records, _ = CP.read_tape(tmp_path / "replay.f9tape")
    assert header["wire"] == 15 and header["wires"] == {"host": 15, "guest": 15} and header["source_wire"] == 14
    assert any(r.dir == CP.DIR_NOTE and r.payload.decode().startswith("guest header: wire 15") for r in records)


def test_replay_host_wire_tape_sends_as_recorded_and_names_the_drop(tmp_path):
    frames = CP.host_frames(_synthetic_host(duration=0.3, battles=()))
    log, buf = _log()
    rh = CP.ReplayHost(frames, start=0.0, log=log, wire="tape")
    listener = CP.Listener(0, rh.on_conn, log=log)
    runner = threading.Thread(target=rh.run, daemon=True)
    runner.start()
    try:
        guest = CP.dial_ws(_ws_url(listener.port), CP.session_path("ff9-v15", "guest"))
        guest.send(_v15_world_frame())
        got = _recv_frames_any(guest, 0.6)
        runner.join(TIMEOUT)
    finally:
        rh.close()
        listener.close()
    assert got and all(b[1] == 14 for b in got)
    assert ("guest header: wire 15 -- the replay sends wire 14 (as recorded, --wire tape -- the guest speaks 15: it DROPS every "
            "frame and never pairs)") in buf.getvalue()


def _recv_frames_any(conn, seconds):
    """Every WS message for ``seconds`` (raw bytes: whatever version they carry)."""
    out = []
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        msg = conn.recv(poll=max(0.01, deadline - time.monotonic()))
        if msg is not None:
            out.append(msg[1])
    return out


@pytest.mark.parametrize("host_wire", [14, 15])
def test_serve_guest_sends_at_the_hosts_header_and_a_v15_trailer_only_at_v15(tmp_path, host_wire):
    log, buf = _log()
    tap = CP.TapeWriter(tmp_path / "host.f9tape", mode="serve-guest")
    served = CP.ServeGuest(CP.GuestModel, log=log, tap=tap, status_every=60)
    listener = CP.Listener(0, served.on_conn, log=log)
    try:
        host = CP.dial_ws(_ws_url(listener.port), CP.session_path("ff9-wire", "host"))
        early = _recv_frames_any(host, 0.25)              # nothing before the host's first header (auto)
        host.send(CP.build_pos_frame(250, model=98, anim_frame=1, frame_n=12, wire=host_wire))
        got = _recv_frames_any(host, 0.5)
        host.close(1000)
        assert _wait_for(lambda: served.ended)
    finally:
        listener.close()
        served.stop("test over")
        tap.close()
    assert early == []
    assert len(got) >= 6 and all(b[1] == host_wire for b in got)
    pos = [CP.parse_pos_payload(CP.parse_frame(b)[1]) for b in got if b[2] == CP.TYPE_POS]
    assert all(p["field"] == 250 and p["anim_frame"] == 1 for p in pos)
    if host_wire == 15:
        trs = [p["trailer"] for p in pos]
        assert all(t is not None and t["place"] == CP.PLACE_FIELD and t["follows"] and t["world"] == 0 for t in trs)
        assert [t["seq"] for t in trs] == sorted({t["seq"] for t in trs})          # +1 per built frame
        assert all(p["length"] == 94 for p in pos)
    else:
        assert all(p["trailer"] is None and p["length"] == 39 for p in pos)
    text = buf.getvalue()
    assert CP.HOST_WIRE_LINE.format(host=host_wire, send=host_wire, how="the host's own") in text
    assert "waiting for the host's first header to pick the send wire" in text
    header, _records, _torn = CP.read_tape(tmp_path / "host.f9tape")
    assert header["wire"] == host_wire and header["wires"] == {"host": host_wire, "guest": host_wire}


def test_a_pinned_fake_guest_drops_a_host_of_another_wire_as_the_engine_does(tmp_path):
    log, buf = _log()
    served = CP.ServeGuest(CP.GuestModel, log=log, status_every=60, wire=15)
    listener = CP.Listener(0, served.on_conn, log=log)
    try:
        host = CP.dial_ws(_ws_url(listener.port), CP.session_path("ff9-pin", "host"))
        got = _recv_frames_any(host, 0.3)                 # pinned: it sends at once (the 65535 sentinel, v15: 39 B + place 0)
        host.send(CP.build_pos_frame(250, model=98))      # a v14 host
        more = _recv_frames_any(host, 0.3)
        host.close(1000)
        assert _wait_for(lambda: served.ended)
    finally:
        listener.close()
        served.stop("test over")
    assert got and all(b[1] == 15 for b in got + more)
    sentinel = CP.parse_pos_payload(CP.parse_frame(got[0])[1])
    assert sentinel["field"] == CP.FIELD_SENTINEL and sentinel["trailer"]["place"] == CP.PLACE_NONE
    assert all(CP.parse_pos_payload(CP.parse_frame(b)[1])["field"] == CP.FIELD_SENTINEL for b in more)   # the v14 frame: dropped
    text = buf.getvalue()
    assert "host header: wire 14 -- this fake guest sends wire 15 (pinned by --wire -- the host DROPS every frame" in text
    assert "host frame at wire 14 DROPPED: this fake guest speaks 15" in text


def test_the_walking_guest_follows_out_loads_frozen_then_walks_the_roam_route():
    plan = CP.WorldWalkPlan(out_s=1.0, load_s=2.0)
    m = CP.GuestModel(walk=plan)

    def tr_at(now):
        return CP.parse_pos_payload(CP.parse_frame(m.outgoing(now, 15)[0])[1])
    out = tr_at(10.0)                                     # the session's zero: 10.0
    assert (out["field"], out["anim_frame"], out["frame_n"], out["rot"]) == (0, 0, 0, (0.0, 0.0, 0.0, 1.0))  # the world sentinel
    assert out["trailer"]["place"] == CP.PLACE_TRANSITION and out["trailer"]["state"] == CP.ST_WORLDOUT
    assert out["trailer"]["world"] == 0 and out["trailer"]["follows"]
    loads = [m.outgoing(now, 15)[0] for now in (11.2, 11.5, 12.9)]
    assert loads[0] == loads[1] == loads[2]               # ONE fresh frame, then the writer's re-send: seq and ms frozen
    lt = CP.parse_pos_payload(CP.parse_frame(loads[0])[1])["trailer"]
    assert lt["place"] == CP.PLACE_WORLD_LOADING and lt["seq"] == out["trailer"]["seq"] + 1
    w = tr_at(13.5)["trailer"]                            # walking: FS_LANDING's 3 s stand
    assert (w["place"], w["world"], w["model"], w["mode"], w["state"]) == (4, 9011, 310, 0, CP.WALK_STATE)
    assert (w["pos"][0], w["pos"][2]) == CP.FS_LANDING and w["block_valid"] and w["seq"] == lt["seq"] + 1
    end = tr_at(10.0 + 3.0 + 600.0)["trailer"]
    assert (end["pos"][0], end["pos"][2]) == pytest.approx(CP.ICE_TILE, abs=1e-3)
    assert CP.WorldWalkPlan(world=9002).model == 309 and CP.WorldWalkPlan(world=9010).model == 310   # decision 11


def test_the_roam_walk_crosses_the_x_seam_the_short_way():
    route = ((14.0, -512.0, 0.0), (1512.0, -548.0, 5.0))
    xs = [CP.walk_pose(route, 24.0, s)[0] for s in (0.0, 0.25, 0.5, 1.0, 1.5)]
    assert xs[0] == 14.0 and xs[1] < 14.0 and any(x > 1500.0 for x in xs[2:])       # west through x 0, never east across 1498 u
    x, z, yaw, moving = CP.walk_pose(route, 24.0, 10.0)
    assert (x, z, moving) == (1512.0, -548.0, False) and 180.0 < yaw < 360.0         # standing at the end, facing west
    assert CP.torus_wrap(-1.0, -1281.0) == (1535.0, -1.0) and CP.torus_wrap(5.0, 0.0) == (5.0, 0.0)


def test_the_walking_record_takes_no_follow_a_scene_a_gap_and_a_capless_trailer():
    nf = CP.GuestModel(walk=CP.WorldWalkPlan(out_s=0.0, load_s=0.0, follow=False))
    assert not CP.parse_pos_payload(CP.parse_frame(nf.outgoing(0.0, 15)[0])[1])["trailer"]["follows"]
    sc = CP.GuestModel(walk=CP.WorldWalkPlan(out_s=0.0, load_s=0.0, scenes=[(1.0, 2.0)]))
    st = [CP.parse_pos_payload(CP.parse_frame(sc.outgoing(t, 15)[0])[1])["trailer"]["state"] for t in (0.0, 1.5, 3.5)]
    assert st[0] == CP.WALK_STATE and st[1] & CP.ST_SCENE and not st[1] & CP.ST_CONTROL and st[2] == CP.WALK_STATE
    gap = CP.GuestModel(walk=CP.WorldWalkPlan(out_s=0.0, load_s=0.0), gaps=[(1.0, 0.5)])
    seqs = []
    for t in (0.0, 1.1, 1.4, 1.6):
        fr = gap.outgoing(t, 15)
        seqs.append(None if not fr else CP.parse_pos_payload(CP.parse_frame(fr[0])[1])["trailer"]["seq"])
    assert seqs[1] is None and seqs[2] is None and seqs[3] == seqs[0] + 3    # nothing sent in the gap; the sender's seq ran on
    off = CP.GuestModel(walk=CP.WorldWalkPlan(out_s=0.0, load_s=0.0), trailer="off")
    assert len(CP.parse_frame(off.outgoing(0.0, 15)[0])[1]) == CP.POS_FRAME_LEN    # a capless v15 peer: 39 B
    mirror = CP.GuestModel(follow=False)
    mirror.on_host_frame(CP.TYPE_POS, CP.build_pos_payload(250, anim_frame=0, frame_n=4), 0.0)
    assert CP.parse_pos_payload(CP.parse_frame(mirror.outgoing(0.0, 15)[0])[1])["trailer"]["flags"] == 0
    assert CP.parse_pos_payload(CP.parse_frame(mirror.outgoing(0.0, 14)[0])[1])["trailer"] is None   # never at v14


def test_the_guest_cli_parses_the_walk_and_refuses_a_bad_window(tmp_path, capsys):
    assert CP._parse_route("roam") == "roam"
    assert CP._parse_route("1,2,0;3,4,1.5") == ((1.0, 2.0, 0.0), (3.0, 4.0, 1.5))
    for bad in ("1,2,0", "1,2;3,4", "a,b,c;1,2,3", "1,2,-1;3,4,0"):
        with pytest.raises(argparse.ArgumentTypeError):
            CP._parse_route(bad)
    assert CP.main(["serve-guest", "--port", "0", "--walk", "roam", "--gap-at", "1", "--gap-at", "2", "--gap-for", "1",
                    "--gap-for", "1", "--gap-for", "1"]) == 2
    assert "--gap-for (> 0 s) per --gap-at" in capsys.readouterr().out
    args = CP.build_parser().parse_args(["serve-guest", "--walk", "roam", "--no-follow", "--world", "9002", "--state", "0x85",
                                         "--scene-at", "4", "--scene-for", "1", "--wire", "15"])
    model = CP._model_from(args)
    assert model.walk.world == 9002 and model.walk.model == 309 and model.walk.state == 0x85 and not model.walk.follow
    assert model.walk.scenes == ((4.0, 1.0),) and CP._send_wire_arg(args) == 15


def test_a_tapes_header_records_the_wire_from_its_frames(tmp_path):
    path = tmp_path / "v15.f9tape"
    CP.TapeWriter(path, mode="relay").close()
    assert CP.read_tape(path)[0]["wire"] is None                                       # no frame yet: null, still readable
    tap = CP.TapeWriter(path, mode="relay", flush_every=0.0)
    tap.write(CP.DIR_NOTE, b"relay paired session X")
    tap.write(CP.DIR_GUEST, CP.build_pos_frame(250, wire=14))
    tap.write(CP.DIR_HOST, _v15_world_frame())
    tap._f.flush()                                        # a killed run: the header was rewritten in place before any close
    header, records, torn = CP.read_tape(path)
    assert header["wire"] == 15 and header["wires"] == {"host": 15, "guest": 14} and len(records) == 3 and torn == 0
    tap.close()
    assert CP.tape_wire(records) == 15 and CP.tape_wire(records, CP.DIR_GUEST) == 14
    assert CP.tape_wire([CP.Record(0.0, CP.DIR_NOTE, b"x")]) is None
    assert any(line == "wire (from the frames): host 15, guest 14" for line in CP.tape_info(path))


def test_where_pose_reads_the_type0_trailer_beside_the_s157_record(tmp_path, capsys):
    """`where --pose` on a v15 tape: each state row carries the LAST host type-0 frame's trailer (decision 4's world block: place,
    world, x / y / z, the heading, the mode, caps, seq, state, flags) beside section 0's pose -- the live pose while section 0's
    anchor is parked (a ride); an s165 tape's rows are unchanged (no `tr` column)."""
    tap = CP.TapeWriter(tmp_path / "v15.f9tape", mode="test", clock=lambda: 0.0)
    parked = CP.story_with_pose(68.0, -444.0, yaw=90.0, idx=11, mode=1)
    t = 0.0
    for i in range(12):                                   # the host rides: section 0 parked, the trailer's pose moves
        tap.write(CP.DIR_HOST, _v15_world_frame(seq=i, pos=(100.0 + 10 * i, -1.0, -500.0), mode=1, rot=CP.yaw_quat(90.0)),
                  t=t)
        tap.write(CP.DIR_HOST, _world_state_frame(parked, hb=i), t=t + 0.01)
        t += 0.2
    tap.close()
    path = str(tmp_path / "v15.f9tape")
    rows = CP.tape_poses(CP.read_tape(path)[1])
    assert len(rows) == 12 and all(r["trailer"]["world"] == 9011 and r["frame"] == (0, 0) for r in rows)
    assert rows[-1]["trailer"]["pos"][0] == 210.0 and rows[-1]["pose"]["x"] == 68.0
    assert CP.main(["where", path, "--pose", "--every", "0", "--near", "210,-500"]) == 0
    out = capsys.readouterr().out
    assert "12 beside a v15 type-0 trailer (`tr`: decision 4's world block), 12 with a valid block" in out
    assert "| tr place 4 world 9011 x   210.00 y   -1.00 z  -500.00 yaw   90.0 mode 1 d 0.0 caps 0x0001 seq 11" in out
    assert "x    68.00" in out                                                    # section 0 still printed beside it
    old = CP.TapeWriter(tmp_path / "s165.f9tape", mode="test", clock=lambda: 0.0)
    old.write(CP.DIR_HOST, CP.build_pos_frame(0, anim_frame=0, frame_n=0), t=0.0)
    old.write(CP.DIR_HOST, _world_state_frame(parked, hb=1), t=0.1)
    old.close()
    rows = CP.tape_poses(CP.read_tape(tmp_path / "s165.f9tape")[1])
    assert rows[0]["trailer"] is None and "| tr " not in CP.pose_row_text(rows[0])


def test_the_watch_and_the_model_log_each_sides_trailer_as_an_edge():
    w = CP.GuestWatch()
    ev = w.on_guest_message(_v15_world_frame(seq=1), 0.0) + w.on_guest_message(_v15_world_frame(seq=2), 0.1)
    assert [e for e in ev if "world trailer" in e] == [
        "guest world trailer: place 4 (world live) world 9011 at (68.0, -444.0) yaw 56 mode 0 caps 0x0001 seq 1 state 0x86 "
        "flags 0x01"]                                     # a new seq is no edge
    ev = w.on_guest_message(_v15_world_frame(place=3, world=0), 0.2)
    assert [e for e in ev if "world trailer" in e] == ["guest world trailer: place 3 (world loading) caps 0x0001 seq 258 "
                                                       "state 0x86 flags 0x01"]
    assert w.guest_wire == 15
    v14 = CP.GuestWatch()
    assert not [e for e in v14.on_guest_message(CP.build_pos_frame(250, anim_frame=0, frame_n=0), 0.0) if "trailer" in e]
    m = CP.GuestModel()
    ev = m.on_host_frame(CP.TYPE_POS, CP.parse_frame(_v15_world_frame())[1], 0.0)
    assert [e for e in ev if e.startswith("host world trailer:")] and \
        CP.HOST_TRAILER_LINE.format(n=94, f=0, fn=0) in ev                     # the s157 edge reads 94 B now
    ev = m.on_host_frame(CP.TYPE_POS, CP.build_pos_payload(0, anim_frame=0, frame_n=0), 0.1)
    assert "host world trailer: capless (absent, 39 B)" in ev


def _bench():
    """studies/test-harness/scenarios/_coop_peer_bench (stdlib only): the T2 legs' wire gate."""
    scen = str(REPO / "studies" / "test-harness" / "scenarios")
    if scen not in sys.path:
        sys.path.insert(0, scen)
    import _coop_peer_bench as pb                                  # noqa: E402
    return pb


class _PeerLog:
    """A PeerProc stand-in: ``first(pattern)`` over fixed lines, as PeerProc.first reads its --log tee."""

    def __init__(self, *lines):
        self._lines = list(lines)

    def first(self, pattern, *, after=None):
        for msg in self._lines:
            m = pattern.search(msg)
            if m:
                return (None, msg, m)
        return None


@pytest.mark.parametrize("mode, guest, tape, probe, ok", [
    ("auto", 15, 14, 15, True),                  # a v14 tape restamped for a v15 guest: the leg may judge
    ("auto", 14, 14, 14, True),                  # the deployed A0b (v14) and a v14 tape: as before
    ("auto", 15, 14, None, True),                # no probe published: the two headers alone
    ("tape", 15, 14, 15, False),                 # A-WIRE's unrestamped calibration: the guest drops every frame
    ("auto", 14, 15, 14, False),                 # a v15 tape never restamped down
    ("auto", 15, 14, 14, False),                 # the probe disagrees with the header: something else is on the port
    ("auto", None, 14, None, False),             # the guest's first message carried no header
])
def test_every_t2_leg_asserts_the_live_header_before_judging(mode, guest, tape, probe, ok):
    """[ff9mapkit netsync s166] _coop_peer_bench.wire_gate over coop_peer's OWN GUEST_WIRE_LINE (the regex pinned to the format):
    green only when the game's header, the version coop_peer sends and (when published) the probe's netsync.wire agree; a red names
    a WIRE MISMATCH, never a regression; a log with no wire line is a red."""
    pb = _bench()
    send, how = CP.replay_send_wire(mode, guest, tape)
    line = CP.GUEST_WIRE_LINE.format(guest=guest if guest is not None else "none", send=send, how=how)
    assert pb.PEER["guest_wire"].match(line)
    got_ok, why = pb.wire_gate(_PeerLog("GUEST game connected (session ff9-x)", line), probe)
    assert got_ok is ok and (why.startswith("WIRE MISMATCH, NOT A REGRESSION") is not ok)
    assert not pb.wire_gate(_PeerLog("GUEST game connected (session ff9-x)"), probe)[0]
    host = CP.HOST_WIRE_LINE.format(host=15, send=15, how="the host's own")
    assert pb.PEER["host_wire"].match(host) and pb.wire_gate(_PeerLog(host), 15, side="host")[0]
    assert pb.probe_wire(type("G", (), {"state": None})()) is None


def test_the_probe_wire_reads_the_states_dialogue_wire_and_never_raises():
    pb = _bench()

    class St:
        dialogue_wire = 15

    class Boom:
        @property
        def state(self):
            raise RuntimeError("the channel is dead")
    assert pb.probe_wire(type("G", (), {"state": St()})()) == 15 and pb.probe_wire(Boom()) is None


def test_s166_the_walking_record_faces_the_walkers_heading_never_the_travel_direction():
    """[ff9mapkit netsync s166] A3's contract: the trailer's rot is the sender walker's transform.rotation -- its HEADING, travel + 180
    (WalkerYaw) -- so serve-guest's synthetic walker sends WalkerRotation(WalkerYaw(dx, dz)); the old yaw_quat(travel) faced every ghost of
    it backwards (W2's open issue)."""
    plan = CP.WorldWalkPlan(route=((100.0, -500.0, 0.0), (300.0, -500.0, 50.0)), out_s=0.0, load_s=0.0)
    tr = CP.parse_pos_payload(CP.parse_frame(CP.GuestModel(walk=plan).outgoing(0.0, 15)[0])[1])
    m = CP.GuestModel(walk=plan)
    m.outgoing(0.0, 15)
    t = CP.parse_pos_payload(CP.parse_frame(m.outgoing(2.0, 15)[0])[1])["trailer"]
    want = BW.ww_walker_rotation(BW.ww_walker_yaw(200.0, 0.0))            # travel +x: heading 270
    assert t["rot"] == pytest.approx(want, abs=1e-6) and t["yaw"] == pytest.approx(270.0, abs=1e-4)
    assert CP.walker_heading(90.0) == 270.0 and CP.walker_heading(270.0) == 90.0 and CP.walker_heading(0.0) == 180.0
    assert tr["trailer"]["place"] == CP.PLACE_WORLD
