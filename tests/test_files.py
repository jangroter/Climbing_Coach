import subprocess
import sys

import pytest

from coach import grades, schema
from coach.store import ROOT, DataFileError
from conftest import TODAY, day


def errors(data):
    return [str(i) for i in data.issues if i.level == "error"]


def test_templates_are_valid(kit):
    data = kit.load()
    assert errors(data) == []
    assert len(data.exercises) >= 40
    rows, issues = schema.parse_csv(schema.SPECS["gyms"], (ROOT / "templates/gyms.example.csv").read_text(), "x")
    assert rows and not issues


def test_grade_order_and_colours():
    for d in grades.DISCIPLINES:
        assert len(set(grades.ladder(d))) == len(grades.ladder(d))
    assert grades.index("boulder", "6A+") < grades.index("boulder", "6B") < grades.index("boulder", "7A")
    assert grades.index("route", "5c+") < grades.index("route", "6a")
    assert grades.normalise("boulder", "6a+") == "6A+"
    with pytest.raises(ValueError):
        grades.index("boulder", "6a")
    gyms = [dict(gym="G", discipline="boulder", colour="Red", grade_low="6A", grade_high="6B")]
    assert grades.colour_to_grade(gyms, "g", "boulder", "red") == "6A+"
    assert grades.colour_to_grade(gyms, "g", "route", "red") is None


def test_round_trip_keeps_awkward_text(kit):
    c = kit.climber("Zoë, \"Z\"")
    kit.log(c, TODAY, comment='Felt good, "really"\nsecond line; ok')
    s = kit.load().climbers[c]["sessions"][0]
    assert s["comment"] == 'Felt good, "really"\nsecond line; ok'
    assert kit.load().climbers[c].name == 'Zoë, "Z"'


def test_pain_round_trip_and_limits():
    assert schema.parse_pain("finger:3;elbow:10") == {"finger": 3, "elbow": 10}
    for bad in ("toe:3", "finger", "finger:11", "finger:x"):
        with pytest.raises(ValueError):
            schema.parse_pain(bad)


def test_errors_name_file_and_line(kit):
    c = kit.climber()
    kit.plan(c, [dict(planned_session_id="p1", date=day(1))])
    f = kit.store.root / f"climbers/{c}/plans/block-1/sessions.csv"
    f.write_text(f.read_text() + "p2,03-05-2026,T,boulder,60,5,low,normal,,\np3,2026-03-06,Easy, short,boulder,60,5,low,normal,,\n")
    msgs = errors(kit.load())
    assert any("sessions.csv line 3" in m and "not a date" in m for m in msgs)
    assert any("sessions.csv line 4" in m and "double quotes" in m for m in msgs)


def test_invalid_file_keeps_last_valid_version(kit):
    c = kit.climber()
    kit.plan(c, [dict(planned_session_id="p1", date=day(1))])
    assert len(kit.load().climbers[c].planned_sessions()) == 1
    f = kit.store.root / f"climbers/{c}/plans/block-1/sessions.csv"
    good = f.read_text()
    f.write_text("nonsense\n1\n")
    data = kit.load()
    assert len(data.climbers[c].planned_sessions()) == 1
    assert any("last valid version" in i.message for i in data.issues)
    f.write_text(good)
    assert not kit.load().issues


def test_signature_changes_with_files(kit):
    c = kit.climber()
    before = kit.store.signature()
    kit.plan(c, [dict(planned_session_id="p1", date=day(1))])
    assert kit.store.signature() != before


def test_dashboard_cannot_write_coach_files(kit):
    with pytest.raises(DataFileError):
        kit.store.update("plan_changes", lambda r: r, kit.climber())


def test_refuses_to_save_over_a_broken_file(kit):
    c = kit.climber()
    kit.log(c, TODAY)
    f = kit.store.root / f"climbers/{c}/sessions.csv"
    broken = f.read_text() + "half a row\n"
    f.write_text(broken)
    with pytest.raises(DataFileError):
        kit.log(c, TODAY)
    assert f.read_text() == broken


def test_changing_or_removing_a_logged_plan_session_is_an_error(kit):
    c = kit.climber()
    kit.plan(c, [dict(planned_session_id="p1", date=day(0))])
    kit.log(c, TODAY, planned_session_id="p1", plan_id="block-1", planned_date=day(0), planned_minutes=60, planned_effort=5)
    assert errors(kit.load()) == []
    kit.plan(c, [dict(planned_session_id="p1", date=day(0), minutes=90)])
    assert "changed after it was logged" in errors(kit.load())[0]
    kit.plan(c, [dict(planned_session_id="p9", date=day(0))])
    assert "no longer exists" in errors(kit.load())[0]


def test_unknown_links_and_finger_load(kit):
    c = kit.climber()
    kit.plan(c, [dict(planned_session_id="p1", date=day(1))], [
        dict(planned_session_id="p1", exercise_id="nope"), dict(planned_session_id="p1", exercise_id="hang-max"),
        dict(planned_session_id="zz", exercise_id="plank")])
    text = "\n".join(errors(kit.load()))
    assert "'nope' is not in shared" in text and "'zz' is not in sessions.csv" in text and "reach 'high'" in text


def test_overlapping_plans(kit):
    c = kit.climber()
    kit.plan(c, [dict(planned_session_id="a", date=day(1)), dict(planned_session_id="b", date=day(9))])
    kit.plan(c, [dict(planned_session_id="c", date=day(5))], pid="block-2")
    assert any("overlaps" in e for e in errors(kit.load()))


def test_joint_sessions(kit):
    a, b = kit.climber("Ann"), kit.climber("Bo")
    kit.plan(a, [dict(planned_session_id="a1", date=day(1), joint_id="j1")])
    assert any(i.level == "warning" and "only in one" in i.message for i in kit.load().issues)
    kit.plan(b, [dict(planned_session_id="b1", date=day(1), joint_id="j1", minutes=45)])
    assert kit.load().issues == []
    kit.plan(b, [dict(planned_session_id="b1", date=day(2), joint_id="j1")])
    assert any("different dates" in e for e in errors(kit.load()))


def test_climbers_are_separate(kit):
    a, b = kit.climber("Ann"), kit.climber("Ann")
    assert (a, b) == ("ann", "ann-2")
    kit.log(a, TODAY)
    kit.send(a, TODAY, "6A")
    data = kit.load()
    assert data.climbers[b]["sessions"] == [] and data.climbers[b]["climbs"] == []


def test_edit_and_delete_session(kit):
    c = kit.climber()
    base = dict(session_id="s1", date=TODAY, status="done", session_type="boulder", minutes=60, effort=5, pain={})
    climb = dict(climb_id="x1", session_id="s1", date=TODAY, discipline="boulder", grade="6A", result="send", count=2)
    kit.send(c, TODAY, "5")
    kit.store.save_session(c, base, [], [climb])
    kit.store.save_session(c, dict(base, effort=7), [], [dict(climb, climb_id="x2", grade="6B")])
    d = kit.load().climbers[c]
    assert [s["effort"] for s in d["sessions"]] == [7]
    assert [r["grade"] for r in d["climbs"]] == ["5", "6B"]
    with pytest.raises(DataFileError):  # nothing is half saved
        kit.store.save_session(c, dict(base, session_id="s2"), [], [dict(climb, climb_id="x3", grade="banana")])
    assert len(kit.load().climbers[c]["sessions"]) == 1
    kit.store.delete_session(c, "s1")
    d = kit.load().climbers[c]
    assert d["sessions"] == [] and [r["grade"] for r in d["climbs"]] == ["5"]


def test_validator_command(kit):
    c = kit.climber()
    run = lambda: subprocess.run([sys.executable, str(ROOT / "validate.py"), "--data", str(kit.store.root), "--today", str(TODAY)],
                                 capture_output=True, text=True)
    assert run().returncode == 0
    kit.plan(c, [dict(planned_session_id="p1", date=day(1))], [dict(planned_session_id="p1", exercise_id="pullup-weighted")])
    r = run()
    assert r.returncode == 1 and "weights" in r.stdout


def test_no_personal_data_in_git():
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "data"], cwd=ROOT, capture_output=True, text=True)
    assert out.stdout == ""


def test_examples_in_coach_instructions_are_valid():
    import re
    blocks = re.findall(r"```csv\n(.*?)```", (ROOT / "CLAUDE.md").read_text(), re.S)
    by_header = {",".join(s.names): s for s in schema.SPECS.values()}
    assert len(blocks) == 4
    for b in blocks:
        rows, issues = schema.parse_csv(by_header[b.splitlines()[0]], b, "CLAUDE.md")
        assert rows and not issues, issues
