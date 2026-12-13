from datetime import timedelta

import pandas as pd
import streamlit as st

from app import charts, ui
from coach import grades, history, metrics, rules
from coach.store import new_id

PERIODS = {"3 months": 91, "6 months": 182, "12 months": 365, "All": None}


def _first_date(c, today):
    dates = [r["date"] for k in ("sessions", "climbs", "benchmarks") for r in c[k]] + [e["period_start"] for e in c["pyramid_entries"]]
    return min(dates, default=today - timedelta(days=91))


def render(ctx: ui.Ctx) -> None:
    c, now = ctx.climber, ctx.today
    period = st.segmented_control("Period", list(PERIODS), default="12 months") or "12 months"
    has = {r["discipline"] for k in ("climbs", "pyramid_entries") for r in c[k]}
    opening = "route" if has == {"route"} else "boulder"
    days = PERIODS[period]
    start = now - timedelta(days=days) if days else _first_date(c, now)
    views = metrics.goal_views(c, ctx.data.tests, now)

    def goals_for(metric, **match):
        return [v for v in views if v.goal["metric"] == metric and all(v.goal[k] == x for k, x in match.items())]

    *climbing, training, tests = st.tabs([ui.DISC_NAMES[d] for d in grades.DISCIPLINES] + ["Training", "Benchmarks"], default=ui.DISC_NAMES[opening])
    for disc, tab in zip(grades.DISCIPLINES, climbing):
        with tab:
            _climbing(ctx, disc, start, views, goals_for)
    with training:
        _training(ctx, start, goals_for)
    with tests:
        _benchmarks(ctx, start, goals_for)


def _climbing(ctx, disc, start, views, goals_for):
    c, now, lad = ctx.climber, ctx.today, grades.ladder(disc)
    totals = history.totals(c["climbs"], c["pyramid_entries"], disc, start, now)
    st.subheader("Grade pyramid")
    st.caption(ui.DISC_HINTS[disc])
    if not any(r["discipline"] == disc for k in ("climbs", "pyramid_entries") for r in c[k]):
        st.write(f"No {ui.DISC_NAMES[disc].lower()} yet. Log a session, or enter what you climbed before.")
        ui.go("pyramid", "Update pyramid", "stacked_bar_chart")
    by_hand = any(e["discipline"] == disc and start <= e["period_end"] <= now for e in c["pyramid_entries"])
    st.caption("New sends per grade, without repeats." + (" Includes totals entered by hand." if by_hand else ""))
    if totals or goals_for("highest_grade", discipline=disc) or goals_for("sends_at_grade", discipline=disc):
        charts.show(charts.pyramid(totals, disc, views), f"pyr-{disc}",
                    pd.DataFrame([{"Grade": g, "Sends": totals[g]} for g in reversed(lad) if g in totals]))
    st.subheader("Highest grade")
    pts, per = metrics.month_best(c, disc), metrics.period_best(c, disc)
    if pts or per:
        rows = [{"When": f"{d:%d %b %Y}", "Grade": lad[i]} for d, i in pts] + \
               [{"When": f"{a:%d %b %Y} to {b:%d %b %Y}", "Grade": lad[i]} for a, b, i in per]
        charts.show(charts.highest_grade(pts, per, disc, goals_for("highest_grade", discipline=disc), start, now), f"high-{disc}", pd.DataFrame(rows))
    else:
        st.write("Appears after your first logged send.")
    for v in goals_for("sends_at_grade", discipline=disc):
        st.subheader(f"{v.goal['grade']} sends")
        st.caption(f"Counted since the goal was set: {v.current_label}")
        goal_chart(ctx, v, [v], start)


def goal_chart(ctx, v, same, start, key=""):
    """The chart that belongs to one goal's metric, with all goals in `same` drawn as lines."""
    g, now, c = v.goal, ctx.today, ctx.climber
    m, key = g["metric"], f"{key}goal-{g['goal_id']}"
    if m == "highest_grade":
        charts.show(charts.highest_grade(v.points, metrics.period_best(c, g["discipline"]), g["discipline"], same, start, now), key)
        return
    unit = {"sends_at_grade": "sends", "sessions_per_week": "sessions", "adherence": "%",
            "benchmark": ctx.data.tests.get(g["test_id"], {}).get("unit", "")}[m]
    pts = v.points + ([(now, v.points[-1][1])] if m == "sends_at_grade" and v.points[-1][0] < now else [])
    if m == "sends_at_grade":
        start = max(start, g["created"])
    charts.show(charts.over_time(pts, same, unit, start, now, weekly=m in ("sessions_per_week", "adherence"), step=m == "sends_at_grade"),
                key, pd.DataFrame([{"Date": f"{d:%d %b %Y}", unit or "Value": round(y, 1)} for d, y in v.points]))


def _training(ctx, start, goals_for):
    c, now = ctx.climber, ctx.today
    this = rules.monday(now)
    actual = metrics.load_per_week(c)
    # Still to do, stacked on what was already done this week
    planned = {w: v - (actual.get(w) or 0) for w, v in rules.expected_load(c, now).items() if w >= this and v}
    planned = {w: v for w, v in planned.items() if v > 0}
    st.subheader("Training load per week")
    st.caption("Minutes x effort, for climbing and strength. A steady rise is fine; big jumps raise the risk of injury. A ? marks a week that was not fully logged.")
    if actual or planned:
        table = [{"Week of": f"{w:%d %b %Y}", "Load": None if actual.get(w) is None else round(actual[w])} for w in sorted(actual, reverse=True)]
        charts.show(charts.weekly_load(actual, planned, start, now), "load", pd.DataFrame(table))
    else:
        st.write("Appears after your first logged session.")
    st.subheader("Sessions per week")
    st.caption("Climbing and strength. Yoga and recovery are not included.")
    done = sorted((w, n) for w, n in metrics.sessions_per_week(c).items() if w < this)
    if done or goals_for("sessions_per_week"):
        charts.show(charts.over_time(done, goals_for("sessions_per_week"), "sessions", start, now, weekly=True), "spw",
                    pd.DataFrame([{"Week of": f"{w:%d %b %Y}", "Sessions": n} for w, n in reversed(done)]))
    else:
        st.write("Appears after your first full week.")
    rows = metrics.adherence(c, now)
    if rows or goals_for("adherence"):
        st.subheader("Following the plan")
        if rows:
            charts.show(charts.plan_followed(rows, start, now), "plan-followed", pd.DataFrame([
                {"Week of": f"{w:%d %b %Y}", **{k.replace("_", " ").capitalize(): n for k, n in r.items()}} for w, r in sorted(rows.items(), reverse=True)]))
        if goals_for("adherence"):
            st.caption("Share of logged sessions completed. Partly done counts half; sessions you did not log are left out.")
            goal_chart(ctx, goals_for("adherence")[0], goals_for("adherence"), start, "t-")
    st.subheader("Pain")
    fig = charts.pain(c["sessions"], start, now)
    if fig:
        charts.show(fig, "pain", pd.DataFrame([{"Date": f"{s['date']:%d %b %Y}", "Area": a, "Score": v} for s in c["sessions"] for a, v in s["pain"].items() if v]))
    else:
        st.write("No pain logged in this period.")


def _benchmarks(ctx, start, goals_for):
    c, now, tests = ctx.climber, ctx.today, ctx.data.tests
    st.write("Repeat each test every 6 to 8 weeks, rested and warmed up.")
    if not tests:
        return
    with st.expander("Add a test result", expanded=not c["benchmarks"]):
        tid = st.selectbox("Test", list(tests), format_func=lambda t: tests[t]["name"])
        st.caption(tests[tid]["protocol"])
        with st.form("bench", clear_on_submit=True):
            a, b, d = st.columns([1, 1, 2])
            when = a.date_input("Date", now, max_value=now, format="DD/MM/YYYY")
            value = b.number_input(f"Result ({tests[tid]['unit']})", value=None, step=0.5)
            note = d.text_input("Comment")
            if st.form_submit_button("Save result", type="primary"):
                if value is None:
                    st.error("Enter a result.")
                elif ui.saving(lambda: ctx.store.append("benchmarks", [dict(benchmark_id=new_id("m"), date=when, test_id=tid, value=value, comment=note)], ctx.c), "Result saved"):
                    st.rerun()
    wanted = {b["test_id"] for b in c["benchmarks"]} | {v.goal["test_id"] for v in goals_for("benchmark")}
    for tid in [t for t in tests if t in wanted]:
        pts = metrics.benchmark_series(c, tid)
        st.subheader(tests[tid]["name"])
        if pts and (now - pts[-1][0]).days > 56:
            st.caption(f"Last tested {(now - pts[-1][0]).days // 7} weeks ago. Time for a retest.")
        charts.show(charts.over_time(pts, goals_for("benchmark", test_id=tid), tests[tid]["unit"], start, now), f"bench-{tid}",
                    pd.DataFrame([{"Date": f"{b['date']:%d %b %Y}", "Result": b["value"], "Comment": b["comment"]} for b in c["benchmarks"] if b["test_id"] == tid]))
    if c["benchmarks"]:
        with st.popover("Remove a result", icon=":material/delete:"):
            rows = {b["benchmark_id"]: f"{ui.nice_date(b['date'])}: {tests[b['test_id']]['name'] if b['test_id'] in tests else b['test_id']}, {b['value']:g}" for b in reversed(c["benchmarks"])}
            rid = st.selectbox("Result", list(rows), format_func=rows.get)
            if st.button("Remove") and ui.saving(lambda: ctx.store.remove("benchmarks", lambda b: b["benchmark_id"] == rid, ctx.c), "Result removed"):
                st.rerun()
