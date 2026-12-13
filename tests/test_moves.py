import pytest

from coach import metrics, moves, rules
from coach.store import DataFileError
from conftest import TODAY, day


def go(kit, c, sid, to, **kw):
    d = kit.load()
    changes, others = moves.move(d, d.climbers[c], sid, to, TODAY, **kw)
    kit.store.update_many(changes)
    return others


def dates(kit, c):
    return {p["planned_session_id"]: p["date"] for p in kit.load().climbers[c].planned_sessions()}


def errors(kit):
    return [i.message for i in kit.load().issues if i.level == "error"]


@pytest.fixture
def ann(kit):
    c = kit.climber()
    kit.plan(c, [dict(planned_session_id="p1", date=day(1)), dict(planned_session_id="p2", date=day(4))])
    return c


def test_move_again_and_back(kit, ann):
    plan = kit.store.root / f"climbers/{ann}/plans/block-1/sessions.csv"
    before = plan.read_text()
    go(kit, ann, "p1", day(2))
    go(kit, ann, "p1", day(3))
    assert dates(kit, ann) == {"p1": day(3), "p2": day(4)}
    assert len(kit.load().climbers[ann]["moves"]) == 1 and plan.read_text() == before
    go(kit, ann, "p1", day(1))
    assert kit.load().climbers[ann]["moves"] == [] and errors(kit) == []


def test_refused_moves(kit, ann):
    with pytest.raises(moves.MoveError, match="later day"):
        go(kit, ann, "p1", day(-1))
    with pytest.raises(moves.MoveError, match="no longer"):
        go(kit, ann, "zz", day(2))
    kit.log(ann, TODAY, planned_session_id="p1", plan_id="block-1", planned_date=day(1), planned_minutes=60, planned_effort=5)
    with pytest.raises(moves.MoveError, match="already logged"):
        go(kit, ann, "p1", day(2))


def test_missed_session_can_be_moved_and_undone(kit):
    c = kit.climber()
    kit.plan(c, [dict(planned_session_id="p1", date=day(-2))])
    go(kit, c, "p1", day(1))
    assert dates(kit, c)["p1"] == day(1)
    go(kit, c, "p1", day(-2), undoing=True)
    assert dates(kit, c)["p1"] == day(-2)


def test_coach_date_wins_and_old_move_does_not_return(kit, ann):
    go(kit, ann, "p1", day(2))
    kit.plan(ann, [dict(planned_session_id="p1", date=day(5))])
    assert dates(kit, ann)["p1"] == day(5) and moves.finished(kit.load().climbers[ann]) == {"p1"}


def test_coach_adopts_the_move(kit, ann):
    go(kit, ann, "p1", day(2))
    assert "Session from Thu 5 Mar 2026 to Fri 6 Mar 2026" in moves.message_for_coach(kit.load().climbers[ann])
    kit.plan(ann, [dict(planned_session_id="p1", date=day(2)), dict(planned_session_id="p2", date=day(4))])
    cl = kit.load().climbers[ann]
    assert moves.open_moves(cl) == [] and moves.message_for_coach(cl) == "" and errors(kit) == []


def test_logging_a_moved_session_is_valid_before_and_after_adoption(kit, ann):
    go(kit, ann, "p1", day(2))
    kit.log(ann, TODAY, planned_session_id="p1", plan_id="block-1", planned_date=day(2), planned_minutes=60, planned_effort=5)
    assert errors(kit) == []
    kit.plan(ann, [dict(planned_session_id="p1", date=day(2)), dict(planned_session_id="p2", date=day(4))])
    assert errors(kit) == []
    kit.plan(ann, [dict(planned_session_id="p1", date=day(3)), dict(planned_session_id="p2", date=day(4))])
    assert "changed after it was logged" in errors(kit)[0]


def test_joint_sessions_move_for_everyone_or_no_one(kit):
    a, b, other = kit.climber("Ann"), kit.climber("Bo"), kit.climber("Cy")
    for c in (a, b):
        kit.plan(c, [dict(planned_session_id=f"{c}1", date=day(1), joint_id="j")])
    kit.plan(other, [dict(planned_session_id="cy1", date=day(1))])
    assert go(kit, a, "ann1", day(2)) == ["Bo"]
    assert dates(kit, a)["ann1"] == dates(kit, b)["bo1"] == day(2) and dates(kit, other)["cy1"] == day(1)
    assert errors(kit) == []
    f = kit.store.root / f"climbers/{b}/moves.csv"
    good = f.read_text()
    f.write_text(good + "broken\n")
    with pytest.raises(DataFileError):
        go(kit, a, "ann1", day(3))
    f.write_text(good)
    assert dates(kit, a)["ann1"] == day(2)
    kit.log(b, TODAY, planned_session_id="bo1", plan_id="block-1", planned_date=day(2), planned_minutes=60, planned_effort=5)
    with pytest.raises(moves.MoveError, match="Bo already logged"):
        go(kit, a, "ann1", day(3))


def test_safeguards_and_adherence_follow_the_move(kit):
    c = kit.climber(max_climbing_per_week=1)
    kit.plan(c, [dict(planned_session_id="p1", date=day(1), finger_load="high"), dict(planned_session_id="p2", date=day(6), finger_load="high")])
    check = lambda: [i.message for i in rules.check_plan(kit.load(), kit.load().climbers[c], TODAY)]
    assert check() == []
    go(kit, c, "p2", day(2))
    text = "\n".join(check())
    assert "48 hours" in text and "2 climbing sessions" in text
    kit.plan(c, [dict(planned_session_id="p1", date=day(-3))])
    go(kit, c, "p1", day(3))
    assert metrics.adherence(kit.load().climbers[c], TODAY) == {}  # no longer a missed session
