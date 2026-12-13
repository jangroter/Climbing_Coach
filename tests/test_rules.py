from datetime import timedelta

from coach import rules
from conftest import TODAY, day

MON = TODAY - timedelta(days=2)


def found(kit, c, level=None):
    return [i.message for i in rules.check_plan(kit.load(), kit.load().climbers[c], TODAY) if level in (None, i.level)]


def history(kit, c, per_week=300, weeks=4, skip=()):
    for w in range(1, weeks + 1):
        if w not in skip:
            kit.log(c, MON - timedelta(weeks=w), minutes=per_week // 5, effort=5)


def plan_load(kit, c, minutes):
    kit.plan(c, [dict(planned_session_id="p1", date=day(1), minutes=minutes, effort=5)])


def test_load_limit_is_exactly_20_percent(kit):
    c = kit.climber()
    history(kit, c)
    plan_load(kit, c, 72)  # 360 = +20%
    assert found(kit, c) == []
    plan_load(kit, c, 73)
    assert "above the recent average of 300" in found(kit, c, "warning")[0]


def test_unlogged_week_is_unknown_not_zero(kit):
    c = kit.climber()
    history(kit, c, skip=(2,))
    plan_load(kit, c, 200)
    assert found(kit, c) == []


def test_session_without_effort_makes_the_week_unknown(kit):
    c = kit.climber()
    history(kit, c)
    kit.log(c, MON - timedelta(weeks=1), minutes=None, effort=None)
    plan_load(kit, c, 200)
    assert found(kit, c) == []


def test_fingers_need_48_hours(kit):
    c = kit.climber()
    p = lambda a, b: kit.plan(c, [dict(planned_session_id="p1", date=day(a), finger_load="high"),
                                  dict(planned_session_id="p2", date=day(b), finger_load="high")])
    p(1, 3)
    assert found(kit, c) == []
    p(1, 2)
    assert "48 hours" in found(kit, c, "error")[0]


def test_fingers_count_what_was_really_done(kit):
    c = kit.climber()
    kit.log(c, day(0), finger_load="high")
    kit.plan(c, [dict(planned_session_id="p1", date=day(1), finger_load="high")])
    assert "48 hours" in found(kit, c, "error")[0]


def weeks_plan(n, light=(), light_minutes=40):
    return [dict(planned_session_id=f"w{i}", date=day(1) + timedelta(weeks=i),
                 week_type="lighter" if i in light else "normal", minutes=light_minutes if i in light else 60) for i in range(n)]


def test_lighter_week_after_four(kit):
    c = kit.climber()
    kit.plan(c, weeks_plan(4))
    assert found(kit, c, "error") == []
    kit.plan(c, weeks_plan(5))
    assert "without a lighter week" in found(kit, c, "error")[0]
    kit.plan(c, weeks_plan(8, light=(4,)))
    assert found(kit, c, "error") == []


def test_lighter_week_must_be_lighter(kit):
    c = kit.climber()
    kit.plan(c, weeks_plan(5, light=(4,), light_minutes=48))  # exactly 80%
    assert found(kit, c, "error") == []
    kit.plan(c, weeks_plan(5, light=(4,), light_minutes=49))
    assert "marked lighter" in found(kit, c, "error")[0]


def test_profile_limits(kit):
    c = kit.climber(max_climbing_per_week=1, available_days=["thu"], blocked_exercises=["plank"])
    kit.plan(c, [dict(planned_session_id="p1", date=day(1)), dict(planned_session_id="p2", date=day(2))],
             [dict(planned_session_id="p1", exercise_id="plank"), dict(planned_session_id="p1", exercise_id="deadlift")])
    text = "\n".join(found(kit, c, "error"))
    assert "profile allows 1" in text and "is a fri" in text and "is blocked" in text and "needs weights" in text


def test_past_plans_are_not_flagged(kit):
    c = kit.climber()
    kit.plan(c, [dict(planned_session_id="p1", date=day(-9), finger_load="high"),
                 dict(planned_session_id="p2", date=day(-8), finger_load="high")])
    assert found(kit, c) == []


def test_pain_rules(kit):
    c = kit.climber()
    s = kit.log(c, day(-3))
    flags = lambda: rules.pain_flags(kit.load().climbers[c], TODAY)
    kit.store.upsert("sessions", dict(s, pain={"finger": 3}), c)
    assert flags() == {}
    kit.store.upsert("sessions", dict(s, pain={"finger": 4}), c)
    assert "4/10" in flags()["finger"]
    kit.store.upsert("sessions", dict(s, pain={"finger": 1, "elbow": 2}), c)
    s2 = kit.log(c, day(-1))
    kit.store.upsert("sessions", dict(s2, pain={"finger": 1}), c)
    assert list(flags()) == ["finger"] and "in a row" in flags()["finger"]
    kit.plan(c, [dict(planned_session_id="p1", date=day(1), finger_load="high")], [dict(planned_session_id="p1", exercise_id="hang-max")])
    assert any("Max hang" in m for m in found(kit, c, "warning"))


def test_old_pain_expires(kit):
    c = kit.climber()
    s = kit.log(c, day(-22))
    kit.store.upsert("sessions", dict(s, pain={"finger": 8}), c)
    assert rules.pain_flags(kit.load().climbers[c], TODAY) == {}


# ---------- separate weekly maximums ----------

def week(kit, c, *types, start=5, **kw):
    """Sessions on consecutive days from next Monday (day 5)."""
    kit.plan(c, [dict(dict(planned_session_id=f"p{i}", date=day(start + i), session_type=t, effort=3), **kw) for i, t in enumerate(types)])


def test_climbing_and_strength_have_their_own_limit(kit):
    c = kit.climber(max_climbing_per_week=2, max_strength_per_week=1)
    week(kit, c, "boulder", "route", "fingers")
    assert found(kit, c) == []
    week(kit, c, "boulder", "route", "mixed", "fingers")
    assert "3 climbing sessions; the profile allows 2" in "\n".join(found(kit, c, "error")) and len(found(kit, c)) == 1
    week(kit, c, "boulder", "strength", "fingers")
    assert "2 strength sessions; the profile allows 1" in "\n".join(found(kit, c, "error")) and len(found(kit, c)) == 1


def test_empty_strength_limit_means_no_limit(kit):
    c = kit.climber()
    week(kit, c, *["strength"] * 7)
    assert found(kit, c) == []


def test_recovery_is_free(kit):
    c = kit.climber(max_climbing_per_week=1, max_strength_per_week=0, available_days=["mon"])
    week(kit, c, "boulder", "mobility", "recovery", "mobility", "recovery")
    assert found(kit, c) == []


def test_recovery_must_be_easy(kit):
    c = kit.climber()
    week(kit, c, "recovery", effort=4)
    assert found(kit, c) == []
    week(kit, c, "recovery", effort=5)
    assert "too hard" in found(kit, c, "error")[0]
    week(kit, c, "mobility", finger_load="medium")
    assert "too hard" in found(kit, c, "error")[0]


def test_recovery_changes_neither_load_nor_lighter_weeks(kit):
    c = kit.climber()
    history(kit, c)
    base = weeks_plan(5, light=(4,))
    yoga = [dict(planned_session_id=f"y{i}", date=day(2) + timedelta(weeks=i), session_type="mobility", minutes=300, effort=4, week_type="normal") for i in range(5)]
    kit.plan(c, base)
    before = rules.expected_load(kit.load().climbers[c], TODAY), found(kit, c)
    kit.plan(c, base + yoga)
    assert (rules.expected_load(kit.load().climbers[c], TODAY), found(kit, c)) == before


def test_only_recovery_planned(kit):
    c = kit.climber()
    week(kit, c, "recovery")
    assert found(kit, c) == []


def test_extra_climbing_done_this_week_counts(kit):
    c = kit.climber(max_climbing_per_week=2)
    kit.plan(c, [dict(planned_session_id="p1", date=day(1)), dict(planned_session_id="p2", date=day(3))])
    assert found(kit, c) == []
    kit.log(c, day(-1))
    assert "3 climbing sessions" in found(kit, c, "error")[0]


def test_old_profile_still_works_and_is_upgraded(kit):
    c = kit.climber()
    f = kit.store.root / f"climbers/{c}/profile.csv"
    f.write_text("name,years_climbing,max_sessions_per_week,available_days,equipment,blocked_exercises\nAnn,3,1,,gym,\n")
    d = kit.load()
    p = d.climbers[c].profile
    assert not d.issues and p["max_climbing_per_week"] == 1 and p["max_strength_per_week"] is None and p["_old_format"]
    week(kit, c, "boulder", "boulder")
    assert "allows 1" in found(kit, c, "error")[0]
    kit.store.update("profile", lambda rows: rows, c)
    p = kit.load().climbers[c].profile
    assert "max_strength_per_week" in f.read_text() and p["max_climbing_per_week"] == 1 and not p["_old_format"]


def test_session_goal_ignores_recovery(kit):
    from coach import metrics
    c = kit.climber()
    s = kit.log(c, day(-7))
    kit.store.upsert("sessions", dict(s, session_id="yoga", session_type="mobility"), c)
    assert list(metrics.sessions_per_week(kit.load().climbers[c]).values()) == [1]


# ---------- sessions copied from week to week ----------

def same(kit, c, n=3, change=None, **kw):
    """The same session in n weeks; `change(i, session, exercise)` may alter one of them."""
    rows, exs = [], []
    for i in range(n):
        s = dict(dict(planned_session_id=f"p{i}", date=day(5 + 7 * i), title="Power"), **kw)
        e = dict(planned_session_id=f"p{i}", exercise_id="limit-boulder", sets=5, reps="4 goes")
        if change:
            change(i, s, e)
        rows.append(s)
        exs += [e, dict(planned_session_id=f"p{i}", exercise_id="warmup-general", sets=1, reps="8 min")]
        s.setdefault("finger_load", "high")
    kit.plan(c, rows, exs)
    return [m for m in found(kit, c) if "exactly the same" in m]


def test_third_identical_week_is_flagged_once(kit):
    c = kit.climber()
    assert same(kit, c, 2) == []
    assert len(same(kit, c, 3)) == 1 and "in 3 weeks" in same(kit, c, 3)[0]
    assert len(same(kit, c, 4)) == 1
    assert found(kit, c, "error") == []  # advice only


def test_real_variation_is_not_flagged(kit):
    c = kit.climber()
    assert same(kit, c, change=lambda i, s, e: e.update(sets=5 + (i == 1))) == []
    assert same(kit, c, change=lambda i, s, e: e.update(load_kg=i)) == []
    assert same(kit, c, change=lambda i, s, e: e.update(exercise_id="strength-triples" if i else "limit-boulder")) == []
    assert same(kit, c, change=lambda i, s, e: s.update(title=f"Power: style {i}")) == []


def test_changed_notes_alone_are_still_the_same_session(kit):
    c = kit.climber()
    assert len(same(kit, c, change=lambda i, s, e: s.update(notes=f"week {i}"))) == 1


def test_lighter_weeks_and_recovery_do_not_count_as_copies(kit):
    c = kit.climber()
    assert same(kit, c, change=lambda i, s, e: s.update(week_type="lighter" if i == 2 else "normal")) == []
    assert same(kit, c, change=lambda i, s, e: (s.update(session_type="mobility", effort=2, finger_load="none"), e.update(exercise_id="plank"))) == []


def test_pickups_need_the_right_equipment(kit):
    c = kit.climber()
    plan = lambda who, ex: kit.plan(who, [dict(planned_session_id=who, date=day(1), session_type="fingers", finger_load="medium")],
                                    [dict(planned_exercise_id=who, planned_session_id=who, exercise_id=ex)], pid=who)
    plan(c, "tindeq-repeaters")
    assert "pickup_edge, tindeq" in found(kit, c, "error")[0]
    d = kit.climber("Bo", equipment=["pickup_edge", "weights"])
    plan(d, "pickup-repeaters")
    assert found(kit, d) == []
