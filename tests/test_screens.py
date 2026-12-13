from datetime import timedelta
from types import SimpleNamespace

import pytest
from streamlit.testing.v1 import AppTest

from app import ui
from conftest import TODAY, day

SCREENS = ["today", "calendar", "log", "plan", "progress", "goals", "projects", "pyramid", "library", "settings"]


@pytest.fixture
def run(kit, monkeypatch):
    monkeypatch.setenv("CLIMBING_COACH_DATA", str(kit.store.root))
    monkeypatch.setenv("CLIMBING_COACH_TODAY", str(TODAY))
    ui._store.clear()

    def _run(screen, **state):
        at = AppTest.from_string(f"from app import ui\nfrom app.screens import {screen} as s\nctx = ui.context()\nui.show_issues(ctx)\ns.render(ctx)", default_timeout=20)
        for k, v in state.items():
            at.session_state[k] = v
        at.run()
        assert not at.exception, at.exception
        return at

    return _run


def click(at, label):
    next(b for b in at.button if b.label == label).click()
    at.run()
    assert not at.exception, at.exception
    return at


def text(at):
    return "\n".join(str(x.value) for k in ("markdown", "caption", "warning", "info", "error", "subheader") for x in at.get(k))


def busy(kit, name="Ann"):
    c = kit.climber(name)
    kit.plan(c, [dict(planned_session_id=f"{c}1", date=day(-2), title="Easy day"), dict(planned_session_id=f"{c}2", date=day(1), title="Hangs", finger_load="high")],
             [dict(planned_exercise_id=f"{c}x", planned_session_id=f"{c}2", exercise_id="hang-repeaters")], pid=f"{c}-block")
    for w in range(1, 9):
        kit.log(c, day(-7 * w), comment="fine")
        kit.send(c, day(-7 * w), "6A" if w > 4 else "6B", 2)
    s = kit.log(c, day(-1))
    kit.store.upsert("sessions", dict(s, pain={"finger": 5}), c)
    kit.store.append("benchmarks", [dict(benchmark_id=f"m{i}", date=day(-60 + 20 * i), test_id="pullups-max", value=5 + i) for i in range(3)], c)
    g = dict(title="Goal", created=day(-60), deadline=day(60), status="active")
    kit.store.append("personal_goals", [dict(g, goal_id="g1", metric="highest_grade", discipline="boulder", target="6C"),
                                        dict(g, goal_id="g2", metric="sends_at_grade", discipline="boulder", grade="6B", target="10"),
                                        dict(g, goal_id="g3", metric="benchmark", test_id="pullups-max", target="10"),
                                        dict(g, goal_id="g4", metric="sessions_per_week", target="3"), dict(g, goal_id="g5", metric="adherence", target="80"),
                                        dict(g, goal_id="g6", metric="other", target="", deadline=None)], c)
    return c


@pytest.mark.parametrize("screen", SCREENS)
def test_empty_profile(kit, run, screen):
    kit.climber()
    run(screen)


@pytest.mark.parametrize("screen", SCREENS)
def test_with_data(kit, run, screen):
    busy(kit)
    run(screen)


def test_main_starts_without_any_climber(kit, run, monkeypatch):
    at = AppTest.from_file("../app/main.py", default_timeout=20).run()
    assert not at.exception and "first climber" in text(at)
    at.text_input[0].set_value("Ann")
    click(at, "Create profile")
    assert list(kit.load().climbers) == ["ann"]
    assert "Nothing logged yet" in text(at)


def test_malformed_plan_is_reported_not_fatal(kit, run):
    c = busy(kit)
    (kit.store.root / f"climbers/{c}/plans/{c}-block/sessions.csv").write_text("rubbish")
    at = run("plan")
    assert "missing columns" in text(at)


def test_today_shows_pain_warning_and_next_session(kit, run):
    busy(kit)
    at = run("today")
    assert "Finger pain" in text(at) and "Hangs" in text(at)


def test_idle_prompt(kit, run):
    c = kit.climber()
    kit.log(c, day(-14))
    assert "14 days" in text(run("today"))


def test_log_planned_session(kit, run):
    c = busy(kit)
    at = run("log", **{"log-pick": f"plan:{c}2"})
    next(n for n in at.number_input if n.label.startswith("Effort")).set_value(7)
    at.text_area[0].set_value("Finger felt stiff, \"careful\"")
    next(n for n in at.number_input if n.label == "Finger").set_value(3)
    click(at, "Save session")
    d = kit.load()
    assert not [i for i in d.issues if i.level == "error"]
    s = next(s for s in d.climbers[c]["sessions"] if s["planned_session_id"] == f"{c}2")
    assert (s["effort"], s["pain"], s["comment"]) == (7, {"finger": 3}, 'Finger felt stiff, "careful"')
    assert [e["exercise_id"] for e in d.climbers[c]["exercise_log"]] == ["hang-repeaters"]


def test_log_needs_effort(kit, run):
    c = kit.climber()
    at = click(run("log"), "Save session")
    assert "minutes and effort" in text(at) and kit.load().climbers[c]["sessions"] == []


def test_goal_lines_on_every_matching_chart(kit, run):
    from app import charts
    from coach import history, metrics
    c = busy(kit)
    coach = dict(goal_id="k1", linked_goal_id="g1", title="Step", metric="highest_grade", discipline="boulder", target="6B+", created=day(-30), deadline=day(30), status="active")
    from coach import schema
    (kit.store.root / f"climbers/{c}/coach_goals.csv").write_text(schema.to_csv(schema.SPECS["coach_goals"], [coach]))
    d = kit.load()
    assert not [i for i in d.issues if i.level == "error"], d.issues
    cl = d.climbers[c]
    views = metrics.goal_views(cl, d.tests, TODAY)
    high = [v for v in views if v.goal["metric"] == "highest_grade"]
    from coach.grades import index
    want = {index("boulder", "6C"): "solid", index("boulder", "6B+"): "6px,4px"}
    f1 = charts.highest_grade(metrics.month_best(cl, "boulder"), [], "boulder", high, day(-200), TODAY)
    f2 = charts.pyramid(history.totals(cl["climbs"], [], "boulder", day(-200), TODAY), "boulder", views)
    for f in (f1, f2):
        assert {t.y[0]: t.line.dash for t in f.data if t.name == "goal-line"} == want
    assert {a.text for a in f1.layout.annotations} == {"Personal goal: 6C", "Coach goal: 6B+"}
    assert next(t for t in f1.data if t.name == "deadline").x
    # The 6B bar holds 8 sends in this window; all 8 are since the goal was set, so the mark is at 10.
    assert next(t for t in f2.data if t.name == "count-goal").x[0] == 10
    for metric, target in (("benchmark", 10), ("sessions_per_week", 3), ("adherence", 80)):
        v = [v for v in views if v.goal["metric"] == metric]
        f = charts.over_time(v[0].points, v, "u", day(-200), TODAY)
        assert [t.y[0] for t in f.data if t.name == "goal-line"] == [target]


def test_goals_belong_to_the_right_climber(kit, run):
    a, b = busy(kit, "Ann"), kit.climber("Bo")
    assert "6C" in text(run("goals", climber=a))
    assert "No goals yet" in text(run("goals", climber=b))


def test_joint_session_shown_for_both(kit, run):
    a, b = kit.climber("Ann"), kit.climber("Bo")
    kit.plan(a, [dict(planned_session_id="a1", date=day(1), joint_id="j", title="Ann climbs")])
    kit.plan(b, [dict(planned_session_id="b1", date=day(1), joint_id="j", title="Bo climbs")])
    assert "Together with **Bo**" in text(run("today", climber=a)) and "Together with **Ann**" in text(run("today", climber=b))


def test_toplogger_import_saves_once(kit, run, monkeypatch):
    from coach import toplogger
    from test_history import tl
    c = kit.climber()
    kit.log(c, day(-3))
    data = tl((day(-3), [(600, 1, False)]), (day(-2), [(700, 2, False)]))
    at = run("pyramid", **{f"tl-preview-{c}": toplogger.convert(data)})
    click(at, "Save to my history")
    d = kit.load()
    assert not d.issues and len(d.climbers[c]["climbs"]) == 2 and len(d.climbers[c]["sessions"]) == 2
    at = run("pyramid", **{f"tl-preview-{c}": toplogger.convert(data)})
    assert "Nothing new" in text(at)


def test_old_profile_gets_a_notice_until_saved(kit, run):
    c = kit.climber()
    (kit.store.root / f"climbers/{c}/profile.csv").write_text("name,years_climbing,max_sessions_per_week,available_days,equipment,blocked_exercises\nAnn,3,4,,gym,\n")
    assert "separate weekly maximums" in text(run("today"))
    at = run("settings")
    next(n for n in at.number_input if "strength" in n.label).set_value(2)
    click(at, "Save profile")
    p = kit.load().climbers[c].profile
    assert (p["max_climbing_per_week"], p["max_strength_per_week"]) == (4, 2)
    assert "separate weekly maximums" not in text(run("today"))


def test_move_without_dragging_then_undo(kit, run):
    c = kit.climber()
    kit.plan(c, [dict(planned_session_id="p1", date=day(1), title="Hangs", session_type="fingers")])
    at = run("calendar")
    at.date_input[0].set_value(day(3))
    click(at, "Move")
    stands = lambda: kit.load().climbers[c].planned_sessions()[0]["date"]
    assert stands() == day(3) and "Hangs from Thu 5 Mar 2026 to Sat 7 Mar 2026" in at.code[0].value
    assert "You moved this from Thu 5 Mar" in text(run("today")) and "You moved this" in text(run("plan"))
    click(at, "Undo last move")
    assert stands() == day(1) and not at.code


def test_dropping_a_card_moves_it(kit, run, monkeypatch):
    from app import calendar_view
    c = kit.climber()
    kit.plan(c, [dict(planned_session_id="p1", date=day(1))])
    sent = [dict(id="p1", to=str(day(2)))]
    monkeypatch.setattr(calendar_view, "show", lambda *a, **k: SimpleNamespace(dropped=sent.pop() if sent else None, opened=None))
    run("calendar")
    assert kit.load().climbers[c].planned_sessions()[0]["date"] == day(2)
    sent.append(dict(id="p1", to=str(day(-1))))
    assert "later day" in text(run("calendar"))
    sent.append(dict(id="p1", to="nonsense"))
    assert "not understood" in text(run("calendar"))
    assert kit.load().climbers[c].planned_sessions()[0]["date"] == day(2)


def test_finished_move_is_cleaned_up(kit, run):
    c = kit.climber()
    kit.plan(c, [dict(planned_session_id="p1", date=day(1))])
    kit.store.append("moves", [dict(planned_session_id="p1", from_date=day(1), to_date=day(2), moved_on=TODAY)], c)
    kit.plan(c, [dict(planned_session_id="p1", date=day(5))])
    run("today")
    kit.plan(c, [dict(planned_session_id="p1", date=day(1))])
    assert kit.load().climbers[c].planned_sessions()[0]["date"] == day(1)


def test_week_summary_text(kit, run):
    c = kit.climber(max_climbing_per_week=1, max_strength_per_week=2)
    kit.plan(c, [dict(planned_session_id=f"p{i}", date=day(i + 1), session_type=t, effort=3) for i, t in enumerate(("boulder", "route", "fingers", "mobility"))])
    assert "Climbing 2, over your maximum of 1 · Strength 1 of 2 · Recovery 1" in text(run("today"))


def test_calendar_starts_this_week_unless_training_was_missed(kit, run):
    from app.screens import calendar
    from coach.rules import monday
    c = kit.climber()
    plan = lambda kind: kit.plan(c, [dict(planned_session_id="p0", date=day(-6), session_type=kind, effort=3), dict(planned_session_id="p1", date=day(1))])

    def first():
        d = kit.load()
        return calendar._weeks(ui.Ctx(kit.store, d, TODAY, d.climbers[c]))[0]["days"][0]["date"]

    plan("mobility")
    assert first() == str(monday(TODAY))
    plan("boulder")
    assert first() == str(monday(day(-7)))


# ---------- benchmark tests inside a session ----------

def baseline_plan(kit):
    c = kit.climber()
    kit.plan(c, [dict(planned_session_id="b1", date=TODAY, title="Baseline", session_type="strength", finger_load="high")],
             [dict(planned_session_id="b1", exercise_id="test-pullups-max", sets=1, reps="max"), dict(planned_session_id="b1", exercise_id="test-pickup-7s", sets=6, reps="7 s")])
    return c


def field(at, start):
    return next(n for n in at.number_input if n.label.startswith(start))


def results(kit, c):
    return {b["test_id"]: (b["value"], b["date"]) for b in kit.load().climbers[c]["benchmarks"]}


def test_results_are_saved_changed_and_deleted_with_the_session(kit, run):
    c = baseline_plan(kit)
    kit.store.append("benchmarks", [dict(benchmark_id="m1", date=day(-60), test_id="bent-arm-hang", value=30)], c)
    at = run("log", **{"log-pick": "plan:b1"})
    field(at, "Effort").set_value(6)
    field(at, "Pull-ups in one set").set_value(9.0)
    field(at, "Edge pickup, weights, 7 seconds, left").set_value(31.5)
    click(at, "Save session")
    old = {"bent-arm-hang": (30, day(-60))}
    assert results(kit, c) == old | {"pullups-max": (9, TODAY), "pickup-7s-left": (31.5, TODAY)}  # the right hand was left empty
    d = kit.load()
    assert not [i for i in d.issues if i.level == "error"], d.issues

    sid = d.climbers[c]["sessions"][0]["session_id"]
    at = run("log", **{"log-pick": f"edit:{sid}"})
    assert field(at, "Pull-ups in one set").value == 9
    field(at, "Pull-ups in one set").set_value(10.0)
    field(at, "Edge pickup, weights, 7 seconds, left").set_value(None)
    click(at, "Save session")
    assert results(kit, c) == old | {"pullups-max": (10, TODAY)}
    click(run("log", **{"log-pick": f"edit:{sid}"}), "Delete")
    assert results(kit, c) == old


def test_sessions_without_tests_have_no_result_fields(kit, run):
    c = busy(kit)
    before = results(kit, c)
    at = run("log", **{"log-pick": f"plan:{c}2"})
    assert "Test results" not in text(at)
    field(at, "Effort").set_value(7)
    click(at, "Save session")
    assert results(kit, c) == before


# ---------- details in the calendar ----------

def details(run, key):
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_string(f"from app import ui\nfrom app.screens import calendar as s\ns.show_details(ui.context(), {key!r})", default_timeout=20).run()
    assert not at.exception, at.exception
    return at


def test_calendar_details(kit, run):
    c = busy(kit)
    at = details(run, f"plan:{c}2")
    assert any("Repeaters 7:3: 3 x 5" in e.label for e in at.expander)
    s = kit.load().climbers[c]["sessions"][0]
    assert "What you did" in text(details(run, f"log:{s['session_id']}"))
    assert text(details(run, "plan:gone")) == ""


def test_calendar_details_of_a_logged_test_session(kit, run):
    c = baseline_plan(kit)
    s = kit.log(c, TODAY)
    s.update(plan_id="block-1", planned_session_id="b1", planned_date=TODAY, planned_minutes=60, planned_effort=5)
    ex = [dict(log_id="l1", session_id=s["session_id"], exercise_id="pullup", sets=3, reps="5", status="done", comment="easy *today*")]
    kit.store.save_session(c, s, ex, [], {"pullups-max": 9})
    shown = text(details(run, "plan:b1"))
    assert "**9** reps" in shown and "Pull-up: 3 x 5" in shown.replace("\\", "") and "The plan" in shown


def test_missing_equipment_is_explained_once(kit, run):
    c = kit.climber()
    kit.plan(c, [dict(planned_session_id="p1", date=day(1), session_type="fingers", finger_load="medium")],
             [dict(planned_session_id="p1", exercise_id="tindeq-pickup"), dict(planned_session_id="p1", exercise_id="tindeq-pickup")])
    shown = text(run("calendar"))
    assert shown.count("needs pickup edge (lifting block), Tindeq force sensor") == 1 and "tick it under Settings" in shown


# ---------- separate pyramids for boulders and routes ----------

def tab(at, label):
    return next(x for x in at.tabs if x.label == label)


def shown(block):
    return "\n".join(str(x.value) for k in ("markdown", "caption", "info", "subheader") for x in block.get(k))


def boulder_start(kit, c, end):
    kit.store.append("pyramid_entries", [dict(entry_id="e1", batch_id="b1", created=end, kind="starting", period_start=day(-400), period_end=end, discipline="boulder", grade="6A", count=40)], c)


def test_first_routes_are_a_starting_pyramid_even_long_after_boulders(kit, run, monkeypatch):
    c = kit.climber()
    boulder_start(kit, c, day(-30))
    at = run("pyramid")
    assert tab(at, "Boulders").date_input[0].value == day(-29)  # catching up since the last record
    assert tab(at, "Routes").date_input[0].value == day(-365)
    import streamlit as st

    def typed(df, **kw):  # stands in for typing 5 next to 6b
        df.loc[df["Grade"] == "6b", "Real total"] = 5
        return df

    monkeypatch.setattr(st, "data_editor", typed)
    next(b for b in tab(at, "Routes").button if b.label == "Save").click()
    at.run()
    assert not at.exception, at.exception
    new = [e for e in kit.load().climbers[c]["pyramid_entries"] if e["entry_id"] != "e1"]
    assert [(e["discipline"], e["grade"], e["count"], e["kind"], e["period_start"]) for e in new] == [("route", "6b", 5, "starting", day(-365))]


def test_training_notes_are_not_asked_twice(kit, run):
    c = kit.climber()
    boulder_start(kit, c, TODAY)
    kit.store.append("gaps", [dict(gap_id="p1", batch_id="b1", start=day(-365), end=TODAY, sessions_per_week=3, typical_minutes=120, typical_effort=7)], c)
    said = shown(tab(run("pyramid"), "Routes"))
    assert "already described" in said and "3 sessions a week, 120 minutes, effort 7" in said


def test_progress_always_shows_both(kit, run):
    c = kit.climber()
    boulder_start(kit, c, TODAY)
    at = run("progress")
    assert [t.label for t in at.tabs][:4] == ["Boulders", "Routes", "Training", "Benchmarks"]
    assert "No routes yet" in shown(tab(at, "Routes")) and "yet. Log a session, or" not in shown(tab(at, "Boulders"))
    kit.send(c, day(-3), "6a", 3, discipline="route")
    assert "No routes yet" not in shown(tab(run("progress"), "Routes"))


def test_route_session_opens_on_routes(kit, run):
    c = kit.climber()
    kit.plan(c, [dict(planned_session_id="r", date=TODAY, session_type="route"), dict(planned_session_id="b", date=day(-1)), dict(planned_session_id="m", date=day(-2), session_type="mixed")])
    opens = lambda sid: next(t for t in run("log", **{"log-pick": f"plan:{sid}"}).get("tab_container") if t.proto.tab_container.default_tab_index is not None).proto.tab_container.default_tab_index
    assert (opens("r"), opens("b"), opens("m")) == (1, 0, 0)
