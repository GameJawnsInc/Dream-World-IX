"""The offline layout probe (``tools/field_layout_probe.py``) reports the SAME colliding pairs Check does
(``crowding.crowded``: each row's own collision reach, the never-together exemptions) and draws each row's
ring at its own reach. It used to call any two solid things under 192 COLLIDING -- the player's reach twice.

The probe is a repo tool: an installed kit has none, and the test skips."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from ff9mapkit import build, crowding

_PROBE = Path(__file__).resolve().parents[2] / "tools" / "field_layout_probe.py"

FIELD = '''
[field]
name = "P"
id = 30100
area = 11

[camera]
pitch = 48.0
distance = 4500
fov = 42.2

[walkmesh]
quad = [[-1200, 400], [1200, 400], [1200, -1800], [-1200, -1800]]

[player]
spawn = [0, -1400]

[[flag]]
name = "met"
index = 8720

[[npc]]
name = "ann"
preset = "vivi"
pos = [-600, -300]

[[npc]]
name = "cal"
preset = "vivi"
pos = [-450, -300]

[[npc]]
name = "bob"
preset = "vivi"
pos = [500, -300]

[[npc]]
name = "dee"
preset = "vivi"
pos = [580, -300]

[[npc]]
name = "old_eve"
preset = "vivi"
pos = [0, 200]
requires_flag_clear = "met"

[[npc]]
name = "new_eve"
preset = "vivi"
pos = [10, 200]
requires_flag = "met"

[[chest]]
item = "Potion"
pos = [0, -1250]
'''


@pytest.fixture(scope="module")
def probe():
    if not _PROBE.is_file():
        pytest.skip("the layout probe is a repo tool; an installed kit has none")
    spec = importlib.util.spec_from_file_location("field_layout_probe_reach", _PROBE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def field(tmp_path):
    p = tmp_path / "P.field.toml"
    p.write_text(FIELD, encoding="utf-8")
    return p


def _warns(probe, field):
    project = build.FieldProject.load(field)
    cam = build.resolve_cameras(project)[0]
    items = probe.paint.normalize_content(project.raw, None)
    _recs, warns = probe.analyze(items, cam, None, 384, 448, raw=project.raw)
    return project, warns


def test_the_colliding_pairs_are_checks_pairs(probe, field):
    project, warns = _warns(probe, field)
    colliding = sorted(w for w in warns if "COLLIDING" in w)
    want = sorted(f"{c.a.label} <-> {c.b.label}" for c in crowding.crowded(project.raw))
    assert [w.split(":")[0] for w in colliding] == want, colliding
    assert want == ["NPC 'bob' <-> NPC 'dee'", "chest #0 <-> the player's spawn"], "calibration"
    assert any("80u apart" in w and "56 + 56 = 112u" in w for w in colliding)


def test_150_apart_is_tight_not_colliding(probe, field):
    """ann and cal stand 150 apart: clear of each other's reach (112), cramped for a room (under 300)."""
    _project, warns = _warns(probe, field)
    pair = [w for w in warns if "ann" in w and "cal" in w]
    assert len(pair) == 1 and "tight" in pair[0] and "COLLIDING" not in pair[0], pair


def test_a_before_and_after_pair_is_never_reported(probe, field):
    _project, warns = _warns(probe, field)
    assert not [w for w in warns if "old_eve" in w and "new_eve" in w], "they are never on the floor together"


def test_each_ring_is_the_rows_own_reach(probe, field):
    project = build.FieldProject.load(field)
    reach = probe.reaches(project.raw)
    items = {it["label"]: it for it in probe.paint.normalize_content(project.raw, None)}
    assert reach[probe.item_spot(items["ann"])] == 56 and reach[probe.item_spot(items["spawn"])] == 96
    assert reach[("chest", 0, -1250)] == crowding.CHEST_REACH


def test_raw_is_required(probe):
    """A caller that forgets the field cannot silently get a probe with no collision check."""
    with pytest.raises(TypeError):
        probe.analyze([], None, None, 384, 448)


def test_the_probe_runs_end_to_end(field, tmp_path):
    if not _PROBE.is_file():
        pytest.skip("the layout probe is a repo tool")
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(_PROBE), str(field), "--out", str(out)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stderr[-2000:]
    report = (out / "report.txt").read_text(encoding="utf-8")
    assert "NPC 'bob' <-> NPC 'dee': 80u apart -- COLLIDING" in report
    assert "~192u" not in report and "jam under ~192" not in report
    assert (out / "topdown.png").is_file()
