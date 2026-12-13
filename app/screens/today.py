from datetime import timedelta

import streamlit as st

from app import ui
from coach import history, rules


def go(url: str, label: str, icon: str) -> None:
    page = st.session_state.get("_pages", {}).get(url)
    if page:
        st.page_link(page, label=label, icon=f":material/{icon}:")


def render(ctx: ui.Ctx) -> None:
    c, now = ctx.climber, ctx.today
    idle = history.days_since_log(c["sessions"], c["climbs"], c["pyramid_entries"], now)
    if idle is None:
        st.info("Nothing logged yet. Enter what you have climbed so far, so the coach knows your level.")
        go("pyramid", "Enter your starting pyramid", "stacked_bar_chart")
    elif idle >= 14:
        st.info(f"Nothing has been logged for {idle} days. If you did climb, update your pyramid so it matches reality.")
        go("pyramid", "Update pyramid", "stacked_bar_chart")

    if c.profile and c.profile["_old_format"]:
        st.info(f"Climbing and strength now have separate weekly maximums. Your earlier maximum of {c.profile['max_climbing_per_week']} now applies to climbing only, "
                "and strength has no maximum yet. Check both and save your profile.")
        go("settings", "Open Settings", "settings")

    ui.plan_warnings(ctx)

    logs = {s["planned_session_id"]: s for s in c["sessions"] if s["planned_session_id"]}
    planned = c.planned_sessions()
    ahead = [p for p in planned if p["date"] >= now and p["planned_session_id"] not in logs]
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("Next session")
        if ahead:
            p = ahead[0]
            with st.container(border=True):
                st.markdown(f"#### {ui.when(p['date'], now)}: {ui.safe_md(p['title'])}")
                ui.session_details(ctx, p)
                go("log", "Log this session", "edit_note")
                go("calendar", "Move it to another day", "calendar_month")
        else:
            st.write("No sessions planned. Open Claude and ask: *“Make me a new training block.”*")
    with right:
        st.subheader("This week")
        mon = rules.monday(now)
        st.caption(ui.week_summary(ctx, rules.week_counts(c, now).get(mon))[0])
        week = [p for p in planned if mon <= p["date"] < mon + timedelta(days=7)]
        for p in week:
            log = logs.get(p["planned_session_id"])
            mark = ui.STATUS_NAMES[log["status"]] if log else "Not logged" if p["date"] < now else "Planned"
            icon = {"Done": "check_circle", "Partly done": "timelapse", "Skipped": "cancel", "Not logged": "help"}.get(mark, "radio_button_unchecked")
            together = " :material/group:" if ui.joint_partners(ctx, p) else ""
            st.markdown(f":material/{icon}: **{ui.nice_date(p['date'])}** {ui.safe_md(p['title'])}{together}  \n{mark}")
        for s in c["sessions"]:
            if not s["planned_session_id"] and mon <= s["date"] <= now:
                st.markdown(f":material/add_circle: **{ui.nice_date(s['date'])}** {ui.TYPE_NAMES[s['session_type']]}  \n{ui.STATUS_NAMES[s['status']]}, not in the plan")
        if not week:
            st.write("Nothing planned this week.")

    reviews = ctx.store.reviews(ctx.c)
    if reviews:
        st.subheader("Latest coach review")
        with st.container(border=True):
            st.markdown(reviews[0][1])
        if len(reviews) > 1:
            with st.expander("Earlier reviews"):
                pick = st.selectbox("Week", [n for n, _ in reviews[1:]])
                st.markdown(dict(reviews)[pick])
