from datetime import date, timedelta

import streamlit as st

from app import calendar_view, charts, ui
from coach import metrics, moves, rules, schema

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
            id=p["planned_session_id"], open=f"plan:{p['planned_session_id']}", title=p["title"], group=group, movable=not log, state=state,
            meta=group.capitalize(),
            extra=", ".join(x for x in (f"{p['minutes']}\u00a0min", f"effort\u00a0{p['effort']:g}", f"fingers {p['finger_load']}" if p["finger_load"] != "none" else "", f"with {', '.join(others)}" if others else "") if x)))
    for s in c["sessions"]:
        if not s["planned_session_id"]:
            group = schema.GROUP_OF[s["session_type"]]
            cards.setdefault(s["date"], []).append(dict(
                id="", open=f"log:{s['session_id']}", title=ui.TYPE_NAMES[s["session_type"]], group=group, movable=False, extra="",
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


def _logged(ctx: ui.Ctx, s: dict) -> None:
    """What was really done."""
    c = ctx.climber
    bits = [ui.STATUS_NAMES[s["status"]]] + [x for x in (f"{s['minutes']} min" if s["minutes"] else "", f"effort {s['effort']:g}/10" if s["effort"] else "") if x]
    st.markdown(f"**What you did:** {' · '.join(bits)}")
    if s["comment"]:
        st.text(f"Your comment: {s['comment']}")
    if s["pain"]:
        st.write("Pain: " + ", ".join(f"{a} {v}/10" for a, v in s["pain"].items()))
    for b in metrics.session_results(c, s["session_id"]).values():
        t = ctx.data.tests.get(b["test_id"])
        st.markdown(f"- {t['name'] if t else b['test_id']}: **{b['value']:g}** {t['unit'] if t else ''}")
    climbs = [r for r in c["climbs"] if r["session_id"] == s["session_id"]]
    if climbs:
        st.write("Climbs: " + ", ".join(f"{r['count']} x {r['grade']} ({ui.RESULT_NAMES[r['result']].lower()})" for r in climbs))
    for r in c["exercise_log"]:
        if r["session_id"] == s["session_id"]:
            ex = ctx.data.exercises.get(r["exercise_id"])
            dose = f"{r['sets']} x {r['reps']}" if r["sets"] and r["reps"] else r["reps"] or ""
            load = f"{r['load_kg']:+g} kg" if r["load_kg"] else ""
            parts = [x for x in (dose, load, ui.STATUS_NAMES[r["status"]].lower() if r["status"] != "done" else "", r["comment"]) if x]
            st.markdown(f"- {ui.safe_md((ex['name'] if ex else r['exercise_id']) + (': ' if parts else '') + ', '.join(parts))}")


def show_details(ctx: ui.Ctx, key: str) -> None:
    """Opens a window for 'plan:<planned session>' or 'log:<session>'."""
    kind, _, sid = key.partition(":")
    c = ctx.climber
    if kind == "plan":
        p = next((x for x in c.planned_sessions() if x["planned_session_id"] == sid), None)
        log = next((s for s in c["sessions"] if s["planned_session_id"] == sid), None)
    else:
        p, log = None, next((s for s in c["sessions"] if s["session_id"] == sid), None)
    if not p and not log:
        return
    title = p["title"] if p else ui.TYPE_NAMES[log["session_type"]]

    @st.dialog(f"{ui.nice_date((p or log)['date'])}: {ui.safe_md(title)}", width="medium")
    def window():
        if log:
            _logged(ctx, log)
        if p:
            if log:
                st.markdown("**The plan**")
            ui.session_details(ctx, p)
            page = st.session_state.get("_pages", {}).get("log")
            if not log and ctx.today - timedelta(days=21) <= p["date"] <= ctx.today and page and st.button("Log this session", type="primary", icon=":material/edit_note:"):
                st.session_state["log-pick"] = f"plan:{sid}"
                st.switch_page(page)

    window()


def render(ctx: ui.Ctx) -> None:
    c, now = ctx.climber, ctx.today
    planned = c.planned_sessions()
    if not planned:
        st.write("There is no plan yet. Open Claude, connected to this folder, and ask: *“Make me a new training block.”*")
        return
    st.write("Click a session to see its exercises. Drag it to move it to another day; the coach's original date is kept.")
    t = charts.theme()
    colours = {k: t[k] for k in ("surface", "ink", "ink2", "grid", "axis", "s1", "s2", "s3")} | {"soft": t["wash"]}
    result = calendar_view.show(_weeks(ctx), colours, key=f"calendar-{ctx.c}")
    dropped, opened = result.dropped, result.opened
    if opened:
        show_details(ctx, str(opened))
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
