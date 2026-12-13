from datetime import timedelta

import streamlit as st

from app import ui
from app.screens.progress import goal_chart
from coach import grades, metrics
from coach.rules import nice
from coach.store import new_id


def render(ctx: ui.Ctx) -> None:
    c = ctx.climber
    tests, now = ctx.data.tests, ctx.today
    views = metrics.goal_views(c, tests, now, status=None)
    mine = [v for v in views if v.owner == "personal"]
    theirs = [v for v in views if v.owner == "coach"]
    active = [v for v in mine if v.goal["status"] == "active"]
    ids = {v.goal["goal_id"] for v in active}
    for v in active:
        with st.container(border=True):
            _goal(ctx, v)
            linked = [x for x in theirs if x.goal["linked_goal_id"] == v.goal["goal_id"] and x.goal["status"] != "dropped"]
            if linked:
                st.markdown("**Steps set by the coach**")
                for x in linked:
                    _goal(ctx, x)
    loose = [v for v in theirs if v.goal["linked_goal_id"] not in ids and v.goal["status"] == "active"]
    if loose:
        st.subheader("Other goals from the coach")
        for v in loose:
            with st.container(border=True):
                _goal(ctx, v)
    if not views:
        st.write("No goals yet. Add one below, then ask the coach to set steps towards it.")

    with st.expander("Add a goal", expanded=not mine, icon=":material/add:"):
        _form(ctx)
    closed = [v for v in mine if v.goal["status"] != "active"]
    if closed:
        with st.expander(f"Finished and dropped goals ({len(closed)})"):
            for v in closed:
                a, b = st.columns([4, 1])
                a.markdown(f"**{ui.safe_md(v.goal['title'])}**: {v.goal['status']}")
                if b.button("Reopen", key=f"re-{v.goal['goal_id']}"):
                    _status(ctx, v.goal, "active")


def _status(ctx, goal, status):
    if ui.saving(lambda: ctx.store.upsert("personal_goals", dict(goal, status=status), ctx.c), "Goal updated"):
        st.rerun()


def _goal(ctx, v) -> None:
    g, now = v.goal, ctx.today
    a, b = st.columns([4, 1])
    mark = ":material/check_circle: " if g["status"] == "achieved" or v.reached else ":material/flag: "
    a.markdown(f"{mark}**{ui.safe_md(g['title'])}**")
    bits = []
    if v.target_label:
        bits += [f"Target {v.target_label}", f"now {v.current_label}"]
    if g["deadline"]:
        left = (g["deadline"] - now).days
        bits.append(f"by {nice(g['deadline'])}" + (f" ({left} days left)" if left >= 0 else " (deadline passed)"))
    if g["status"] == "achieved":
        bits.append("achieved")
    a.caption(" · ".join(bits))
    if g["notes"]:
        a.write(g["notes"])
    if v.owner == "personal":
        with b.popover("Update"):
            if st.button("Achieved", key=f"ok-{g['goal_id']}", icon=":material/check:"):
                _status(ctx, g, "achieved")
            if st.button("Drop this goal", key=f"no-{g['goal_id']}", icon=":material/close:"):
                _status(ctx, g, "dropped")
    if g["metric"] != "other":
        with st.expander("Show progress"):
            goal_chart(ctx, v, [v], min([now - timedelta(days=182), g["created"]] + [d for d, _ in v.points[-12:]]), "g-")


def _form(ctx) -> None:
    tests = ctx.data.tests
    kinds = [m for m in ui.METRIC_NAMES if m != "benchmark" or tests]
    metric = st.selectbox("What do you want to measure?", kinds, format_func=ui.METRIC_NAMES.get)
    disc = grade = tid = None
    if metric in ("highest_grade", "sends_at_grade"):
        disc = st.segmented_control("Climbing", grades.DISCIPLINES, default="boulder", format_func=ui.DISC_NAMES.get) or "boulder"
    if metric == "benchmark":
        tid = st.selectbox("Test", list(tests), format_func=lambda t: tests[t]["name"])
    with st.form("new-goal", clear_on_submit=True):
        title = st.text_input("Goal", placeholder="For example: climb my first 6C boulder")
        a, b = st.columns(2)
        target = None
        if metric == "highest_grade":
            target = a.selectbox("Target grade", grades.ladder(disc), index=10)
        elif metric == "sends_at_grade":
            grade = a.selectbox("Grade", grades.ladder(disc), index=10)
            target = a.number_input("How many sends, starting today", 1, 1000, 10)
        elif metric != "other":
            unit = tests[tid]["unit"] if tid else "%" if metric == "adherence" else "sessions"
            target = a.number_input(f"Target ({unit})", value=None, step=1.0, min_value=None if tid else 0.0)
        deadline = b.date_input("Deadline (optional)", None, min_value=ctx.today, format="DD/MM/YYYY")
        notes = st.text_input("Why this goal? (optional, the coach reads this)")
        if st.form_submit_button("Add goal", type="primary"):
            if not title.strip() or (target is None and metric != "other"):
                st.error("Give the goal a name and a target.")
                return
            row = dict(goal_id=new_id("g"), title=title, metric=metric, discipline=disc, grade=grade, test_id=tid,
                       target="" if target is None else target if isinstance(target, str) else f"{target:g}",
                       created=ctx.today, deadline=deadline, status="active", notes=notes)
            if ui.saving(lambda: ctx.store.append("personal_goals", [row], ctx.c), "Goal added"):
                st.rerun()
