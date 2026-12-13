from datetime import date, timedelta

import streamlit as st

from app import calendar_view, charts, ui
from coach import moves, rules, schema

UNDO = "calendar-undo"
MAX_WEEKS = 16


def _weeks(ctx: ui.Ctx) -> list:
    c, now = ctx.climber, ctx.today
    logs = {s["planned_session_id"]: s for s in c["sessions"] if s["planned_session_id"]}
    planned = c.planned_sessions()
    # Start one week earlier when a recent training session was missed, so it can still be dragged to a new day
    missed = [p["date"] for p in planned if now - timedelta(days=7) <= p["date"] < now and p["planned_session_id"] not in logs and not rules.is_recovery(p)]
    first = rules.monday(min(missed, default=now))
    last = max([p["date"] for p in planned] + [now])
    n = min(max((rules.monday(last) - first).days // 7 + 1, 4), MAX_WEEKS)
    free = (c.profile or {}).get("available_days", [])
    counts = rules.week_counts(c, now)

    cards: dict = {}
    for p in planned:
        log = logs.get(p["planned_session_id"])
        state = ui.STATUS_NAMES[log["status"]] if log else "Not logged" if p["date"] < now else ""
        if p["date"] != p["original_date"]:
            state = " · ".join(x for x in (state, f"moved from {ui.nice_date(p['original_date'])}") if x)
        others = ui.joint_partners(ctx, p)
        group = schema.GROUP_OF[p["session_type"]]
        cards.setdefault(p["date"], []).append(dict(
            id=p["planned_session_id"], title=p["title"], group=group, movable=not log, state=state,
            meta=group.capitalize(),
            extra=", ".join(x for x in (f"{p['minutes']}\u00a0min", f"effort\u00a0{p['effort']:g}", f"fingers\u00a0{p['finger_load']}" if p["finger_load"] != "none" else "", f"with {', '.join(others)}" if others else "") if x)))
    for s in c["sessions"]:
        if not s["planned_session_id"]:
            group = schema.GROUP_OF[s["session_type"]]
            cards.setdefault(s["date"], []).append(dict(
                id="", title=ui.TYPE_NAMES[s["session_type"]], group=group, movable=False, extra="",
                meta=group.capitalize() + (f" · {s['minutes']} min" if s["minutes"] else ""), state=f"{ui.STATUS_NAMES[s['status']]}, not in the plan"))

    out = []
    for i in range(n):
        mon = first + timedelta(weeks=i)
        training = [p for p in planned if rules.monday(p["date"]) == mon and not rules.is_recovery(p)]
        lighter = bool(training) and all(p["week_type"] == "lighter" for p in training)
        text, over = ui.week_summary(ctx, counts.get(mon))
        label = f"{mon.day} {mon:%b} to {(mon + timedelta(days=6)).day} {mon + timedelta(days=6):%b}"
        out.append(dict(label=label + (", this week" if mon == rules.monday(now) else "") + (", lighter week" if lighter else ""), counts=text, over=over, days=[
            dict(date=d.isoformat(), name=f"{ui.nice_date(d)}", num=f"{d.day} {d:%b}" if d.day == 1 else str(d.day), today=d == now, past=d < now,
                 off=bool(free) and schema.DAYS[d.weekday()] not in free, cards=cards.get(d, []))
            for d in (mon + timedelta(days=k) for k in range(7))]))
    return out


def _apply(ctx: ui.Ctx, sid: str, to: date, undoing: bool = False) -> None:
    before = next((p["date"] for p in ctx.climber.planned_sessions() if p["planned_session_id"] == sid), None)
    others: list = []

    def action():
        changes, names = moves.move(ctx.data, ctx.climber, sid, to, ctx.today, undoing)
        others.extend(names)
        ctx.store.update_many(changes)

    if before != to and ui.saving(action, ""):
        st.session_state["_toast"] = f"Moved to {ui.nice_date(to)}" + (f". Also moved for {', '.join(others)}" if others else "")
        if not undoing:
            st.session_state.setdefault(UNDO, []).append((ctx.c, sid, before))
        st.rerun()


def render(ctx: ui.Ctx) -> None:
    c, now = ctx.climber, ctx.today
    planned = c.planned_sessions()
    if not planned:
        st.write("There is no plan yet. Open Claude, connected to this folder, and ask: *“Make me a new training block.”*")
        return
    st.write("Drag a session to another day. Your whole dashboard follows; the coach's original date is kept.")
    t = charts.theme()
    colours = {k: t[k] for k in ("surface", "ink", "ink2", "grid", "axis", "s1", "s2", "s3")} | {"soft": t["wash"]}
    dropped = calendar_view.show(_weeks(ctx), colours, key=f"calendar-{ctx.c}")
    if dropped:
        try:
            sid, to = str(dropped["id"]), date.fromisoformat(dropped["to"])
        except (KeyError, TypeError, ValueError):
            st.error("That move was not understood. Please try again.")
        else:
            _apply(ctx, sid, to)

    logged = {s["planned_session_id"] for s in c["sessions"]}
    steps = [u for u in st.session_state.get(UNDO, []) if u[0] == ctx.c and u[1] not in logged]
    open_ = moves.open_moves(c)
    a, b, d = st.columns(3)
    if a.button("Undo last move", icon=":material/undo:", disabled=not steps):
        _, sid, back = steps[-1]
        st.session_state[UNDO].remove(steps[-1])
        _apply(ctx, sid, back, undoing=True)
    with b.popover("Move without dragging", icon=":material/edit_calendar:"):
        movable = {p["planned_session_id"]: p for p in planned if p["planned_session_id"] not in logged and p["date"] >= now - timedelta(days=14)}
        if movable:
            sid = st.selectbox("Session", list(movable), format_func=lambda k: f"{ui.nice_date(movable[k]['date'])}: {movable[k]['title']}")
            to = st.date_input("New day", max(movable[sid]["date"], now), min_value=now, format="DD/MM/YYYY", key=f"cal-to-{sid}-{movable[sid]['date']}")
            if st.button("Move", type="primary"):
                _apply(ctx, sid, to)
        else:
            st.write("There is nothing to move.")
    if open_:
        with d.popover("Back to the coach's date", icon=":material/restart_alt:"):
            names = {p["planned_session_id"]: p for p in open_}
            sid = st.selectbox("Session", list(names), key="cal-reset", format_func=lambda k: f"{names[k]['title']}: back to {ui.nice_date(names[k]['original_date'])}")
            if st.button("Put back"):
                _apply(ctx, sid, names[sid]["original_date"], undoing=True)

    ui.plan_warnings(ctx)
    if open_:
        st.subheader("Tell the coach")
        st.write("Paste this into Claude if you want the rest of the plan checked against your changes.")
        st.code(moves.message_for_coach(c), language=None, wrap_lines=True)
