import pytest

from coach import history, metrics, toplogger
from conftest import TODAY, day

YEAR = (day(-365), TODAY)


def add(kit, c, wanted, start, end, disc="boulder", kind="catch_up"):
    d = kit.load().climbers[c]
    rows = history.catch_up(d["climbs"], d["pyramid_entries"], disc, start, end, wanted, kind)
    kit.store.append("pyramid_entries", rows, c)
    return rows


def total(kit, c, start=YEAR[0], end=YEAR[1], disc="boulder"):
    d = kit.load().climbers[c]
    return dict(history.totals(d["climbs"], d["pyramid_entries"], disc, start, end))


def test_catch_up_stores_only_the_difference(kit):
    c = kit.climber()
    kit.send(c, day(-10), "6A", 3)
    kit.send(c, day(-10), "6B", 2)
    rows = add(kit, c, {"6A": 5, "6B": 1, "6C": 1}, *YEAR)
    assert {(r["grade"], r["count"], r["kind"]) for r in rows} == {("6A", 2, "catch_up"), ("6B", -1, "correction"), ("6C", 1, "catch_up")}
    assert total(kit, c) == {"6A": 5, "6B": 1, "6C": 1}
    assert sum(r["count"] for r in kit.load().climbers[c]["climbs"]) == 5  # logs untouched
    assert add(kit, c, {"6A": 5, "6B": 1, "6C": 1}, *YEAR) == []


def test_undo_restores_totals(kit):
    c = kit.climber()
    kit.send(c, day(-10), "6A", 3)
    rows = add(kit, c, {"6A": 9}, *YEAR)
    kit.store.remove("pyramid_entries", lambda r: r["batch_id"] == rows[0]["batch_id"], c)
    assert total(kit, c) == {"6A": 3}


def test_repeats_and_attempts_do_not_count(kit):
    c = kit.climber()
    for result in ("flash", "send", "repeat", "attempt"):
        kit.send(c, TODAY, "6A", result=result)
    assert total(kit, c) == {"6A": 2}


def test_disciplines_and_periods_are_separate(kit):
    c = kit.climber()
    add(kit, c, {"6A": 4}, day(-40), day(-10))
    kit.send(c, TODAY, "6a", discipline="route")
    assert total(kit, c) == {"6A": 4} and total(kit, c, disc="route") == {"6a": 1}
    assert total(kit, c, day(-5), TODAY) == {}


def test_starting_pyramid_then_logging_adds_up(kit):
    c = kit.climber()
    add(kit, c, {"6A": 10}, day(-365), day(-1), kind="starting")
    kit.send(c, TODAY, "6A")
    assert total(kit, c) == {"6A": 11}


def test_negative_totals_rejected(kit):
    with pytest.raises(ValueError):
        history.catch_up([], [], "boulder", *YEAR, {"6A": -1})


def test_days_since_log():
    assert history.days_since_log([], [], [], TODAY) is None
    assert history.days_since_log([dict(date=day(-20))], [], [dict(period_end=day(-14))], TODAY) == 14


# ---------- TopLogger ----------

def tl(*days):
    return {"climbDays": [dict(id=f"d{i}", statsAtDate=str(d) + "T00:00:00Z", gym={"name": "Hall"},
                               boulders=[dict(id=f"t{i}-{j}", tickType=t, wasRepeat=rep,
                                              climb=dict(id="x", grade=g, holdColor={"nameLoc": "red"}))
                                         for j, (g, t, rep) in enumerate(ticks)], routes=[])
                          for i, (d, ticks) in enumerate(days)]}


def test_grade_numbers():
    f = toplogger.to_grade
    assert [f("boulder", n) for n in (600, 617, 633, 650, 667, 683, 700)] == ["6A", "6A+", "6B", "6B+", "6C", "6C+", "7A"]
    assert [f("route", n) for n in (500, 533, 617, 800)] == ["5a", "5b", "6a+", "8a"]
    assert f("boulder", 0) is None and f("boulder", None) is None


def test_convert_results():
    p = toplogger.convert(tl((day(-3), [(600, 1, False), (600, 2, False), (617, 3, False), (633, 0, False), (600, 1, True), (0, 1, False), (600, 9, False)])))
    assert [r["result"] for r in p.climbs] == ["send", "flash", "flash", "attempt", "repeat"]
    assert sum(p.unmatched.values()) == 2 and len(p.sessions) == 1


def test_changed_interface_is_reported_not_guessed():
    for bad in ({}, {"climbDays": None}, {"climbDays": [{"id": 1}]}):
        with pytest.raises(toplogger.TopLoggerError):
            toplogger.convert(bad)


def test_token_is_never_in_errors():
    secret = "aaa.bbb.ccc"
    assert toplogger.extract_token('{"access":{"token":"aaa.bbb.ccc"},"refresh":{"token":"x.y.z"}}') == secret
    for bad in ("{oops " + secret, "not-a-token-" + secret + ".d"):
        with pytest.raises(toplogger.TopLoggerError) as e:
            toplogger.extract_token(bad)
        assert secret not in str(e.value)


def test_import_twice_adds_nothing():
    first = toplogger.convert(tl((day(-3), [(600, 1, False)]))).climbs
    again = toplogger.convert(tl((day(-3), [(600, 1, False)]), (day(-1), [(700, 1, False)]))).climbs
    assert [r["grade"] for r in history.new_only(first, again)] == ["7A"]


def test_overlap_never_counts_twice(kit):
    c = kit.climber()
    add(kit, c, {"6A": 10}, day(-30), day(-10))
    kit.send(c, day(-5), "6B")
    d = kit.load().climbers[c]
    inc = toplogger.convert(tl((day(-20), [(600, 1, False)]), (day(-5), [(633, 1, False)]), (day(-1), [(700, 1, False)]))).climbs
    keep_add, e, l = history.resolve_import(d["climbs"], d["pyramid_entries"], inc, "existing")
    assert [r["grade"] for r in keep_add] == ["7A"] and not e and not l
    imp_add, e, l = history.resolve_import(d["climbs"], d["pyramid_entries"], inc, "import")
    assert len(imp_add) == 3 and len(e) == 1 and len(l) == 1


# ---------- progress and goals ----------

def goal(**kw):
    return dict(dict(goal_id="g", title="T", discipline="", grade="", test_id="", target="", created=day(-60),
                     deadline=day(60), status="active"), **kw)


def view(kit, c, **kw):
    d = kit.load()
    return metrics.goal_view(d.climbers[c], goal(**kw), "personal", d.tests, TODAY)


def test_highest_grade_goal(kit):
    c = kit.climber()
    kit.send(c, day(-40), "6B")
    kit.send(c, day(-39), "7C", result="attempt")
    v = view(kit, c, metric="highest_grade", discipline="boulder", target="6C")
    assert v.current_label == "6B" and not v.reached and v.label == "Personal goal: 6C"
    add(kit, c, {"6C": 1}, day(-30), day(-5))
    assert view(kit, c, metric="highest_grade", discipline="boulder", target="6C").reached


def test_sends_goal_counts_from_creation(kit):
    c = kit.climber()
    kit.send(c, day(-90), "6C", 5)
    kit.send(c, day(-10), "6C", 2)
    v = view(kit, c, metric="sends_at_grade", discipline="boulder", grade="6C", target="3")
    assert v.current == 2 and not v.reached


def test_weekly_goals_ignore_unlogged_weeks(kit):
    c = kit.climber()
    for d in (-7, -8, -9, -21):
        kit.log(c, day(d))
    v = view(kit, c, metric="sessions_per_week", target="2")
    assert [y for _, y in v.points] == [1, 3]  # the empty week in between is absent, not 0


def test_adherence_keeps_unlogged_separate(kit):
    c = kit.climber()
    kit.plan(c, [dict(planned_session_id=f"p{i}", date=day(-9 + i)) for i in range(3)])
    kit.log(c, day(-9), planned_session_id="p0", plan_id="block-1", planned_date=day(-9), planned_minutes=60, planned_effort=5)
    row = list(metrics.adherence(kit.load().climbers[c], TODAY).values())[0]
    assert row["done"] == 1 and row["not_logged"] == 2
    assert metrics.adherence_pct(row) == 100


def test_trend_needs_enough_data():
    pts = [(day(i * 10), i) for i in range(4)]
    assert metrics.linear_trend(pts[:3]) is None
    assert metrics.linear_trend([(day(i), i) for i in range(6)]) is None
    slope, start = metrics.linear_trend(pts)
    assert round(slope, 3) == 0.1 and abs(start) < 1e-9


def test_boulders_and_routes_never_touch_each_other(kit):
    c = kit.climber()
    total = lambda disc: dict(history.totals(kit.load().climbers[c]["climbs"], kit.load().climbers[c]["pyramid_entries"], disc, day(-365), TODAY))

    def enter(disc, wanted):
        d = kit.load().climbers[c]
        rows = history.catch_up(d["climbs"], d["pyramid_entries"], disc, day(-365), TODAY, wanted)
        kit.store.append("pyramid_entries", rows, c)
        return rows[0]["batch_id"]

    kit.send(c, day(-3), "6A", 2)
    kit.send(c, day(-3), "6a", 3, discipline="route")
    enter("boulder", {"6A": 10, "6B": 4})
    assert total("route") == {"6a": 3}
    batch = enter("route", {"6a": 7, "6b+": 1})
    assert total("route") == {"6a": 7, "6b+": 1} and total("boulder") == {"6A": 10, "6B": 4}
    kit.store.remove("pyramid_entries", lambda e: e["batch_id"] == batch, c)
    assert total("route") == {"6a": 3} and total("boulder") == {"6A": 10, "6B": 4}


def test_last_record_per_discipline(kit):
    c = kit.climber()

    def last(disc):
        d = kit.load().climbers[c]
        return history.last_record(d["sessions"], d["climbs"], d["pyramid_entries"], disc, TODAY)

    assert last("route") is None
    kit.send(c, day(-30), "6a", discipline="route")
    kit.send(c, day(-2), "6A")
    assert (last("route"), last("boulder")) == (day(-30), day(-2))
    s = kit.log(c, day(-1))
    kit.store.upsert("sessions", dict(s, session_type="mixed"), c)
    assert (last("route"), last("boulder")) == (day(-1), day(-1))
    kit.store.upsert("sessions", dict(s, session_type="mixed", status="skipped"), c)
    assert last("route") == day(-30)
