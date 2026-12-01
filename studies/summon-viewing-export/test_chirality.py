"""The blind handedness check's stills mode: the camera-cut timing fit, the sheet and its seal, the reveal.

Synthetic images only (a bright disc whose place encodes the effect frame, over a background that changes at
each camera cut) and a synthetic probe log -- no game bytes.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import pytest

PIL = pytest.importorskip("PIL")
np = pytest.importorskip("numpy")
from PIL import Image, ImageChops, ImageDraw, ImageOps  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chirality as C  # noqa: E402

T0 = 2.0
STEP = 0.3
FRAMES = (30, 60, 90)
#: the synthetic camera cuts INTO these frames (none lands exactly on a shot time)
CUTS = (25, 52, 81, 118)
LAST = 150


def _segment(fe):
    """Which camera shot effect frame ``fe`` is in: -1 before the effect and after it."""
    if not 0 <= fe <= LAST:
        return -1
    return sum(1 for c in CUTS if fe >= c)


def _background(w, h, seg):
    """A different gradient per camera shot, so a cut is a large scene change and a smooth step a small one."""
    if seg < 0:
        return Image.new("RGB", (w, h), (10, 10, 12))
    x = np.linspace(0, 1, w)[None, :]
    y = np.linspace(0, 1, h)[:, None]
    g = [x + 0 * y, y + 0 * x, 1 - x + 0 * y, (x + y) / 2, 1 - y + 0 * x][seg % 5]
    a = (40 + 120 * g).astype(np.uint8)
    return Image.fromarray(np.stack([a, a, a], axis=-1))


def _disc(w, h, fe, x_off=0, background=False):
    """A frame with a bright disc whose place encodes effect frame ``fe`` (nothing outside 0..LAST)."""
    img = _background(w, h, _segment(fe)) if background else Image.new("RGB", (w, h), (10, 10, 12))
    if 0 <= fe <= LAST:
        cw = h * 4 // 3
        x = x_off + int(cw * (0.12 + 0.30 * fe / LAST))  # always left of centre: the mirror is a different place
        y = int(h * (0.2 + 0.6 * fe / LAST))
        ImageDraw.Draw(img).ellipse((x - 70, y - 70, x + 70, y + 70), fill=(250, 240, 200))
    return img


def _dsum(a, b):
    """Summed grey difference of two same-size images."""
    return int(np.asarray(ImageChops.difference(a, b).convert("L"), dtype=np.int64).sum())


def _render(f):
    return _disc(960, 720, f)


def _shot(t):
    return _disc(1280, 720, (t - T0) * C.FPS, x_off=160, background=True)


def _shots(n=41, mirror=False):
    out = []
    for i in range(n):
        im = C.crop43(_shot(i * STEP))
        out.append((i * STEP, "s%03d.png" % i, ImageOps.mirror(im) if mirror else im))
    return out


def _camera(cuts=CUTS, fast=()):
    """A smooth camera that jumps 20000 units at each cut, and 2000 at each ``fast`` frame."""
    cam, tx = {}, 0
    for f in range(0, LAST + 1):
        tx += 10
        if f in cuts:
            tx += 20000
        if f in fast:
            tx += 2000
        cam[f] = [4096, 0, 0, 0, 4096, 0, 0, 0, 4096, tx, 0, 0]
    return cam


def _probe_log(cam, ef=227):
    lines = ["# synthetic probe log"]
    for f, v in sorted(cam.items()):
        row = "PSXCAM,%d,%d,%s,160,120,300,01C25ED0" % (ef, f, ",".join(str(x) for x in v))
        lines += [row, "MESH,%d,%d,0,8000,4,2,0,0,0,0,0,0" % (ef, f), row]
    return "\n".join(lines) + "\n"


def test_crop43_takes_the_centred_four_by_three_and_leaves_a_narrow_image_whole():
    wide = Image.new("RGB", (1280, 720))
    assert C.crop43(wide).size == (960, 720)
    ImageDraw.Draw(wide).rectangle((160, 0, 160, 719), fill=(255, 0, 0))
    assert C.crop43(wide).getpixel((0, 0)) == (255, 0, 0)
    square = Image.new("RGB", (960, 720))
    assert C.crop43(square) is square


def test_load_camera_keeps_one_row_per_frame_of_the_named_effect(tmp_path):
    cam = _camera()
    log = _probe_log(cam) + "PSXCAM,186,5,1,2,3,4,5,6,7,8,9,10,11,12,160,120,300,0\n"
    (tmp_path / "sfxmeshprobe.log").write_text(log, encoding="utf-8")
    got = C.load_camera(tmp_path, 227)
    assert got == cam
    assert C.load_camera(tmp_path, 186) == {5: list(range(1, 13))}
    with pytest.raises(SystemExit):
        C.load_camera(tmp_path, 381)
    with pytest.raises(SystemExit):
        C.load_camera(tmp_path / "nowhere", 227)


def test_camera_cuts_finds_the_cuts_and_drops_one_with_fast_motion_beside_it():
    clean, every = C.camera_cuts(_camera())
    assert clean == list(CUTS) and every == list(CUTS)
    clean, every = C.camera_cuts(_camera(fast=(83,)))
    assert every == list(CUTS) and clean == [25, 52, 118]


def test_camera_cuts_measures_no_step_across_a_gap_in_the_log():
    cam = _camera(cuts=())
    for f in range(40, 50):
        del cam[f]
    for f in range(50, LAST + 1):                       # a jump, but across ten unrecorded frames
        cam[f][9] += 50000
    assert C.camera_cuts(cam) == ([], [])


def test_the_cut_fit_finds_a_planted_start():
    fit = C.fit_cuts(list(CUTS), _shots())
    assert abs(fit["t0"] - T0) <= STEP / 2 + 1e-9
    assert fit["plateau"][0] <= T0 <= fit["plateau"][1]
    for d in fit["cuts"]:
        a, b = (int(n[1:4]) * STEP for n in d["between"])
        assert a < T0 + d["cut"] / C.FPS <= b


def test_the_cut_fit_is_the_same_on_mirrored_shots():
    """Nothing about handedness enters the timing: a mirrored run fits the same start."""
    a, b = C.fit_cuts(list(CUTS), _shots()), C.fit_cuts(list(CUTS), _shots(mirror=True))
    assert a["plateau"] == b["plateau"]


def test_nearest_shots_are_the_k_closest_in_time_order():
    shots = _shots()
    got = C.nearest_shots(shots, 3.05, k=3)
    assert [s[1] for s in got] == ["s009.png", "s010.png", "s011.png"]


def test_a_moment_stays_inside_its_camera_shot():
    shots = _shots()
    # frame 26 is just after the cut at 25 (t=3.667): the nearest shot overall, 3.6, is before the cut
    got = [s[0] for s in C.moment_shots(shots, 26, T0, list(CUTS))]
    assert all(t > T0 + 25 / C.FPS for t in got) and len(got) == 3
    # frame 80 is just before the cut at 81 (t=7.4): no still from after it
    got = [s[0] for s in C.moment_shots(shots, 80, T0, list(CUTS))]
    assert all(t < T0 + 81 / C.FPS for t in got)


def test_a_camera_shot_with_no_still_gives_no_moment():
    shots = _shots()
    assert C.moment_shots(shots, 30, T0, [30, 31]) == []   # a one-frame camera shot: no still inside it


def test_a_uniform_shot_is_no_evidence_of_a_change():
    flat = C._vec(Image.new("RGB", (960, 720), (0, 0, 0)))
    busy = C._vec(_shot(4.0).crop((160, 0, 1120, 720)))
    assert not np.any(flat)
    assert C.scene_change(flat, flat) == 0.0 and C.scene_change(flat, busy) == 0.0
    assert C.scene_change(busy, busy) == pytest.approx(0.0, abs=1e-9)


def _alternating(n, every):
    """Shots whose background swaps every ``every`` shots: identical changes at every swap."""
    out = []
    for i in range(n):
        seg = (i // every) % 2
        out.append((i * STEP, "s%03d.png" % i, _background(960, 720, seg)))
    return out


def test_the_fit_refuses_a_second_peak_as_high_as_the_first():
    # swaps every 2 shots (0.6 s) and cuts 9 frames (0.6 s) apart: shifting the start by 0.6 s scores the same
    fit = C.fit_cuts([9, 18, 27], _alternating(41, 2))
    assert fit["ambiguous"] and fit["ambiguous"].startswith("another start")


def test_the_fit_refuses_a_plateau_wider_than_a_shot_interval():
    # a swap at every shot: every interval is the same change, so the cuts pin nothing
    fit = C.fit_cuts([9, 18, 27], _alternating(41, 1))
    assert fit["ambiguous"] and "spans" in fit["ambiguous"]


def test_the_fit_refuses_when_no_cut_lands_on_a_change():
    flat = [(i * STEP, "s%03d.png" % i, Image.new("RGB", (960, 720), (90, 90, 90))) for i in range(20)]
    fit = C.fit_cuts([9, 18, 27], flat)
    assert fit["ambiguous"] == "no clean cut lands on a scene change"


def test_the_real_fit_is_not_ambiguous():
    assert C.fit_cuts(list(CUTS), _shots())["ambiguous"] is None


def _rot_y(deg):
    import math
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [round(4096 * c), 0, round(4096 * s), 0, 4096, 0, round(-4096 * s), 0, round(4096 * c)]


def test_camera_cuts_sees_a_rotation_only_cut_and_a_rotation_only_fast_step():
    cam, ang = {}, 0.0
    for f in range(0, LAST + 1):
        ang += 0.1
        if f in (40, 90):
            ang += 90                                   # a cut: |sin 90| = 1.0 > CUT_ROT
        if f == 93:
            ang += 18                                   # fast, not a cut: ~0.31 > JUMP_ROT, < CUT_ROT
        cam[f] = _rot_y(ang) + [0, 0, 0]
    clean, every = C.camera_cuts(cam)
    assert every == [40, 90] and clean == [40]


def _seal(sides, controls, frames=None):
    frames = frames or [100 + i for i in range(len(sides))]
    return {"rows": [{"row": i + 1, "frame": f, "control": c, "unmirrored_side": s}
                     for i, (s, c, f) in enumerate(zip(sides, controls, frames))]}


def test_odds_count_distinct_frames_not_rows():
    twins = _seal("XXYY", [False, True, False, True], frames=[5, 5, 6, 6])
    j = C.judge_rows(twins, ["X", "Y", "Y", "X"])
    assert j["verdict"] == "CONFIRMED" and j["chance"] == 4


def test_a_fixed_letter_or_original_favouring_viewer_fails_tied_twins():
    # twins keep their real row's side, so an honest viewer's letter flips within a pair
    twins = _seal("XXYY", [False, True, False, True], frames=[5, 5, 6, 6])
    for picks in (["X"] * 4, ["Y"] * 4, ["X", "X", "Y", "Y"]):      # always X, always Y, always the original
        assert C.judge_rows(twins, picks)["verdict"] != "CONFIRMED"


def test_judge_confirms_only_when_every_real_row_and_every_control_agree():
    seal = _seal("XYXY", [False, False, True, True])
    # real rows: pick the unmirrored side; controls: pick the OTHER side
    assert C.judge_rows(seal, ["X", "Y", "Y", "X"])["verdict"] == "CONFIRMED"


def test_judge_stops_on_any_real_row_on_the_mirror():
    seal = _seal("XYXY", [False, False, True, True])
    assert C.judge_rows(seal, ["Y", "Y", "Y", "X"])["verdict"] == "STOP"


def test_judge_marks_a_consistent_viewer_of_a_mirrored_export():
    seal = _seal("XYXY", [False, False, True, True])
    j = C.judge_rows(seal, ["Y", "X", "X", "Y"])
    assert j["verdict"] == "STOP" and j["all_inverted"]


def test_a_failed_control_voids_a_confirmation():
    seal = _seal("XYXY", [False, False, True, True])
    assert C.judge_rows(seal, ["X", "Y", "X", "X"])["verdict"] == "UNCALIBRATED"


def test_a_cannot_tell_is_inconclusive_never_confirmed():
    seal = _seal("XYXY", [False, False, True, True])
    assert C.judge_rows(seal, ["X", "?", "Y", "X"])["verdict"] == "INCONCLUSIVE"


def test_a_constant_picker_never_confirms_when_the_sides_are_mixed():
    seal = _seal("XYXY", [False, False, True, True])
    for p in "XY":
        assert C.judge_rows(seal, [p] * 4)["verdict"] != "CONFIRMED"


def test_judge_refuses_a_wrong_count_or_symbol():
    seal = _seal("XY", [False, False])
    with pytest.raises(ValueError):
        C.judge_rows(seal, ["X"])
    with pytest.raises(ValueError):
        C.judge_rows(seal, ["X", "Z"])


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "OUT", tmp_path / "out")
    renders = tmp_path / "renders"
    renders.mkdir()
    for f in FRAMES:
        _render(f).save(renders / ("frame_%04d.png" % f))
    run = tmp_path / "run"
    (run / "shots").mkdir(parents=True)
    (run / "sfxmeshprobe.log").write_text(_probe_log(_camera()), encoding="utf-8")
    rows = []
    for i in range(41):
        name = "s%03d.png" % i
        _shot(i * STEP).save(run / "shots" / name)
        rows.append({"name": name, "t": i * STEP, "frame": i})
    (run / "x.shots.json").write_text(json.dumps({"shots": rows}), encoding="utf-8")
    return tmp_path, renders, run


def _picks_that_agree(seal):
    return [r["unmirrored_side"] if not r["control"] else ("Y" if r["unmirrored_side"] == "X" else "X")
            for r in seal["rows"]]


def test_stills_writes_a_sheet_one_file_per_row_and_a_seal_the_reveal_reads(world, capsys):
    tmp, renders, run = world
    assert C.stills(227, run, list(FRAMES), name="s", renders=renders, rng=random.Random(7)) == 0
    work = tmp / "out" / "s"
    seal = json.loads((work / "answer.json").read_text(encoding="utf-8"))
    assert [r["frame"] for r in seal["rows"]] == list(FRAMES) and not any(r["control"] for r in seal["rows"])
    assert sorted(p.name for p in (work / "rows").iterdir()) == ["row_1.png", "row_2.png", "row_3.png"]
    assert (work / "ef227_stills_sheet.png").exists()
    assert abs(seal["t0"] - T0) <= STEP / 2 + 1e-9
    out = capsys.readouterr().out
    assert "unmirrored" not in out and '"X"' not in out
    assert C.reveal(227, _picks_that_agree(seal), set_name="s") == 0


def test_a_row_shows_the_render_on_its_sealed_side_and_the_mirror_on_the_other(world):
    tmp, renders, run = world
    seen = set()
    for seed in range(12):
        C.stills(227, run, list(FRAMES), name="s%d" % seed, renders=renders, rng=random.Random(seed))
        work = tmp / "out" / ("s%d" % seed)
        seal = json.loads((work / "answer.json").read_text(encoding="utf-8"))
        for r in seal["rows"]:
            row = Image.open(work / "rows" / ("row_%d.png" % r["row"])).convert("RGB")
            y0 = 30 + 240 + 40
            want = _render(r["frame"]).resize((480, 360))
            on_x = _dsum(row.crop((0, y0, 480, y0 + 360)), want)
            on_y = _dsum(row.crop((500, y0, 980, y0 + 360)), want)
            assert on_x != on_y
            assert (on_x < on_y) == (r["unmirrored_side"] == "X")
            seen.add(r["unmirrored_side"])
        if seen == {"X", "Y"}:
            break
    assert seen == {"X", "Y"}, "the sealed side never varied"


def test_row_labels_name_the_frame_only_when_the_rows_are_in_order():
    title, sub = C.row_labels(2, 260, [20.6, 20.9, 21.2], 3.6, shuffle=False)
    assert "260" in title and "17.00" in sub
    title, sub = C.row_labels(2, 260, [20.6, 20.9, 21.2], 3.6, shuffle=True)
    assert title == "row 2" and not any(ch.isdigit() for ch in sub)


def test_stills_spends_row_labels_with_its_shuffle(world, monkeypatch):
    tmp, renders, run = world
    calls = []
    real = C.row_labels

    def spy(i, f, times, t0, shuffle):
        calls.append(shuffle)
        return real(i, f, times, t0, shuffle)

    monkeypatch.setattr(C, "row_labels", spy)
    C.stills(227, run, list(FRAMES), name="a", renders=renders, rng=random.Random(1))
    C.stills(227, run, list(FRAMES), name="b", renders=renders, shuffle=True, rng=random.Random(1))
    assert calls == [False] * 3 + [True] * 3


def test_a_control_rows_stills_are_mirrored_and_a_real_rows_are_not(world):
    tmp, renders, run = world
    C.stills(227, run, [60], name="s", renders=renders, controls=True, rng=random.Random(5))
    work = tmp / "out" / "s"
    seal = json.loads((work / "answer.json").read_text(encoding="utf-8"))
    keep = int(round(240 * (1 - C.HUD_BAND)))           # above the masked band (controls force the mask)
    for r in seal["rows"]:
        row = Image.open(work / "rows" / ("row_%d.png" % r["row"])).convert("RGB")
        still = row.crop((340, 30, 660, 30 + keep))      # the middle of the three stills
        shot = C.crop43(Image.open(run / "shots" / r["shots"][1]).convert("RGB")).resize((320, 240))
        plain = _dsum(still, shot.crop((0, 0, 320, keep)))
        flipped = _dsum(still, ImageOps.mirror(shot).crop((0, 0, 320, keep)))
        assert (flipped < plain) == r["control"]


def test_controls_seal_elsewhere_and_no_fixed_letter_passes(world):
    tmp, renders, run = world
    seal_path = tmp / "hidden" / "panel.json"
    C.stills(227, run, list(FRAMES), name="p", renders=renders, controls=True, seal=seal_path,
             rng=random.Random(11))
    work = tmp / "out" / "p"
    assert not (work / "answer.json").exists() and (work / "seal.txt").exists()
    seal = json.loads(seal_path.read_text(encoding="utf-8"))
    assert len(seal["rows"]) == 6 and sum(r["control"] for r in seal["rows"]) == 3
    assert [r["row"] for r in seal["rows"]] == [1, 2, 3, 4, 5, 6]
    assert C.reveal(227, _picks_that_agree(seal), seal_path=seal_path) == 0
    for p in "XY":
        assert C.reveal(227, [p] * 6, seal_path=seal_path) != 0


def test_a_twin_control_keeps_its_real_rows_sides(world):
    tmp, renders, run = world
    for seed in range(4):
        C.stills(227, run, list(FRAMES), name="t%d" % seed, renders=renders, controls=True,
                 rng=random.Random(seed))
        seal = json.loads((tmp / "out" / ("t%d" % seed) / "answer.json").read_text(encoding="utf-8"))
        real = {r["frame"]: r["unmirrored_side"] for r in seal["rows"] if not r["control"]}
        for r in seal["rows"]:
            if r["control"]:
                assert r["twin"] and r["unmirrored_side"] == real[r["frame"]]


def test_controls_force_the_shuffle_and_the_mask(world, monkeypatch):
    tmp, renders, run = world
    calls = []
    real = C.row_labels

    def spy(i, f, times, t0, shuffle):
        calls.append(shuffle)
        return real(i, f, times, t0, shuffle)

    monkeypatch.setattr(C, "row_labels", spy)
    C.stills(227, run, [60], name="k", renders=renders, controls=True, rng=random.Random(2))
    assert calls == [True, True]
    band_top = 30 + int(round(240 * (1 - C.HUD_BAND)))
    for i in (1, 2):
        row = Image.open(tmp / "out" / "k" / "rows" / ("row_%d.png" % i)).convert("RGB")
        assert row.crop((0, band_top + 1, 320, 30 + 240)).getextrema() == ((0, 0), (0, 0), (0, 0))


def test_control_frames_apart_from_the_real_rows_are_independent(world):
    tmp, renders, run = world
    C.stills(227, run, [30], name="i", renders=renders, control_frames=[60, 90], rng=random.Random(3))
    seal = json.loads((tmp / "out" / "i" / "answer.json").read_text(encoding="utf-8"))
    assert sorted((r["frame"], r["control"], r["twin"]) for r in seal["rows"]) == [
        (30, False, False), (60, True, False), (90, True, False)]
    assert C.judge_rows(seal, _picks_that_agree(seal))["chance"] == 8


def test_a_set_is_rewritten_whole_and_a_seal_elsewhere_is_not_revealed_by_name(world, capsys):
    tmp, renders, run = world
    C.stills(227, run, list(FRAMES), name="w", renders=renders, controls=True, rng=random.Random(1))
    work = tmp / "out" / "w"
    assert (work / "answer.json").exists() and len(list((work / "rows").iterdir())) == 6
    C.stills(227, run, [30], name="w", renders=renders, seal=tmp / "elsewhere.json", rng=random.Random(1))
    assert not (work / "answer.json").exists() and len(list((work / "rows").iterdir())) == 1
    assert C.reveal(227, ["X"], set_name="w") == 2
    assert "sealed elsewhere" in capsys.readouterr().out


def test_stills_refuses_a_frame_whose_camera_shot_holds_no_still(world, capsys):
    tmp, renders, run = world
    # two extra camera cuts two frames apart (61, 63: neither clean) leave frame 62 a 0.13 s camera shot
    # between the shots at 6.0 and 6.3 s
    cam = _camera()
    for f in range(61, LAST + 1):
        cam[f][9] += 20000
    for f in range(63, LAST + 1):
        cam[f][9] += 20000
    (run / "sfxmeshprobe.log").write_text(_probe_log(cam), encoding="utf-8")
    _render(62).save(renders / "frame_0062.png")
    assert C.stills(227, run, [30, 62], name="n", renders=renders, rng=random.Random(1)) == 2
    assert "no still lies inside the camera shot of frame 62" in capsys.readouterr().out


def test_shuffle_mixes_the_rows(world):
    tmp, renders, run = world
    plain = [(f, False) for f in FRAMES] + [(f, True) for f in FRAMES]
    for seed in range(8):
        C.stills(227, run, list(FRAMES), name="h%d" % seed, renders=renders, controls=True, shuffle=True,
                 rng=random.Random(seed))
        seal = json.loads((tmp / "out" / ("h%d" % seed) / "answer.json").read_text(encoding="utf-8"))
        if [(r["frame"], r["control"]) for r in seal["rows"]] != plain:
            return
    pytest.fail("eight shuffled sets all kept the plain order")


def test_mask_hud_blacks_the_bottom_band_of_every_still(world):
    tmp, renders, run = world
    C.stills(227, run, [60], name="m", renders=renders, mask_hud=True, rng=random.Random(2))
    row = Image.open(tmp / "out" / "m" / "rows" / "row_1.png").convert("RGB")
    band_top = 30 + int(round(240 * (1 - C.HUD_BAND)))
    for x0 in (0, 340, 680):
        band = row.crop((x0, band_top + 1, x0 + 320, 30 + 240))
        assert band.getextrema() == ((0, 0), (0, 0), (0, 0))


def test_stills_shows_each_frame_only_stills_from_its_own_camera_shot(world):
    tmp, renders, run = world
    for f in (26, 80):                                  # one frame past a cut, one frame short of one
        _render(f).save(renders / ("frame_%04d.png" % f))
    assert C.stills(227, run, [26, 80], name="c", renders=renders, rng=random.Random(4)) == 0
    seal = json.loads((tmp / "out" / "c" / "answer.json").read_text(encoding="utf-8"))
    lo = {26: T0 + 25 / C.FPS, 80: T0 + 52 / C.FPS}
    hi = {26: T0 + 52 / C.FPS, 80: T0 + 81 / C.FPS}
    for r in seal["rows"]:
        ts = [int(n[1:4]) * STEP for n in r["shots"]]
        assert ts and all(lo[r["frame"]] < t < hi[r["frame"]] for t in ts), (r["frame"], ts)
    assert seal["clean_cuts"] == list(CUTS) and seal["plateau"][0] <= T0 <= seal["plateau"][1]


def test_stills_refuses_a_camera_with_too_few_clean_cuts(world, capsys):
    tmp, renders, run = world
    (run / "sfxmeshprobe.log").write_text(_probe_log(_camera(cuts=(25, 81))), encoding="utf-8")
    assert C.stills(227, run, [30], name="f", renders=renders, rng=random.Random(1)) == 2
    assert "refused: the camera has 2 clean cuts" in capsys.readouterr().out


def test_stills_refuses_an_ambiguous_fit(world, capsys):
    tmp, renders, run = world
    for p in (run / "shots").iterdir():                 # every shot the same: no cut shows anywhere
        Image.new("RGB", (1280, 720), (90, 90, 90)).save(p)
    assert C.stills(227, run, [30], name="g", renders=renders, rng=random.Random(1)) == 2
    assert "ambiguous" in capsys.readouterr().out


def test_stills_refuses_a_frame_with_no_render(world, capsys):
    tmp, renders, run = world
    assert C.stills(227, run, [45], name="r", renders=renders, rng=random.Random(1)) == 2
    assert "no render of frame 45" in capsys.readouterr().out
