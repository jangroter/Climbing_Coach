from datetime import timedelta
from itertools import groupby

import streamlit as st

from app import ui
from coach import rules


def render(ctx: ui.Ctx) -> None:
    c, now = ctx.climber, ctx.today
    blocks = {p: b for p, b in c.plans.items() if b["sessions"]}
    if not blocks:
        st.write("There is no plan yet. Open Claude, connected to this folder, and ask: *“Make me a new training block.”* "
                 "The plan appears here as soon as you agree on it.")
        return
    dates = {p: [s["date"] for s in c.planned_sessions() if s["plan_id"] == p] for p in blocks}  # includes moves
    span = {p: (min(d), max(d)) for p, d in dates.items()}
    order = sorted(blocks, key=lambda p: span[p][0], reverse=True)
    current = next((p for p in order if rules.monday(span[p][0]) <= now <= span[p][1] + timedelta(days=6)), order[0])
    pid = current if len(order) == 1 else st.selectbox(
        "Training block", order, index=order.index(current),
        format_func=lambda p: f"{ui.nice_date(span[p][0])} to {ui.nice_date(span[p][1])} {span[p][1]:%Y}" + (" (current)" if p == current else ""))

    ui.plan_warnings(ctx)
    left, right = st.columns([3, 2], gap="large")
    with right, st.container(border=True):
        st.markdown(blocks[pid]["text"] or "The coach has not written an explanation for this block.")
    with left:
        logs = {s["planned_session_id"]: s for s in c["sessions"] if s["planned_session_id"]}
        rows = [p for p in c.planned_sessions() if p["plan_id"] == pid]
        weeks = [(mon, list(g)) for mon, g in groupby(rows, key=lambda p: rules.monday(p["date"]))]
        this = rules.monday(now)
        start = next((i for i, (mon, _) in enumerate(weeks) if mon >= this), len(weeks) - 1)
        n = st.segmented_control("Week", range(len(weeks)), default=start, key=f"week-{ctx.c}-{pid}-{len(weeks)}",
                                 format_func=lambda i: f"{i + 1}{', now' if weeks[i][0] == this else ''}")
        i = start if n is None else n
        mon, group = weeks[i]
        training = [p for p in group if not rules.is_recovery(p)]
        light = bool(training) and all(p["week_type"] == "lighter" for p in training)
        st.subheader(f"Week {i + 1}{', lighter' if light else ''}")
        st.caption(f"{ui.nice_date(mon)} to {ui.nice_date(mon + timedelta(days=6))}  \n{ui.week_summary(ctx, rules.week_counts(c, now).get(mon))[0]}")
        for p in group:
            log = logs.get(p["planned_session_id"])
            state = f" · {ui.STATUS_NAMES[log['status']]}" if log else " · Not logged" if p["date"] < now else ""
            with st.container(border=True):
                st.markdown(f"**{ui.nice_date(p['date'])}: {ui.safe_md(p['title'])}**{state}")
                ui.session_details(ctx, p)
                if log and log["status"] != "skipped" and log["minutes"] and log["effort"]:
                    st.caption(f"Actual: {log['minutes']} min, effort {log['effort']:g}/10")
                if log and log["comment"]:
                    st.text(f"Your comment: {log['comment']}")
    changes = sorted((x for x in c["plan_changes"] if x["plan_id"] == pid), key=lambda x: x["date"], reverse=True)
    if changes:
        st.subheader("What changed and why")
        for x in changes:
            st.markdown(f"**{ui.nice_date(x['date'])}:** {x['change']}  \n{x['reason']}")
