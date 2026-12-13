from datetime import timedelta

import pandas as pd
import streamlit as st

from app import ui
from coach import grades, metrics, schema
from coach.store import new_id

EX_COLS = ["log_id", "planned_exercise_id", "exercise_id", "sets", "reps", "load_kg", "status", "comment"]
CLIMB_COLS = ["climb_id", "source", "source_id", "grade", "colour", "gym", "result", "count", "attempts"]


def _choices(ctx):
    c = ctx.climber
    done = {s["planned_session_id"] for s in c["sessions"]}
    lo, hi = ctx.today - timedelta(days=21), ctx.today + timedelta(days=7)
    planned = [p for p in c.planned_sessions() if lo <= p["date"] <= hi and p["planned_session_id"] not in done]
    planned.sort(key=lambda p: (abs((p["date"] - ctx.today).days), p["date"]))
    recent = sorted(c["sessions"], key=lambda s: s["date"], reverse=True)[:30]
    out = {f"plan:{p['planned_session_id']}": (f"{ui.when(p['date'], ctx.today)}: {p['title']}", p, None) for p in planned}
    out["new"] = ("A session that was not in the plan", None, None)
    for s in recent:
        out[f"edit:{s['session_id']}"] = (f"Change: {ui.nice_date(s['date'])}, {ui.TYPE_NAMES[s['session_type']]}", None, s)
    return out


def _start(ctx, planned, old) -> dict:
    """What the form shows at first. Kept while typing, even if files change meanwhile."""
    c = ctx.climber
    if old:
        ex = [r for r in c["exercise_log"] if r["session_id"] == old["session_id"]]
        cl = [r for r in c["climbs"] if r["session_id"] == old["session_id"]]
        return dict(old=old, planned=None, ex=ex, climbs=cl)
    ex = []
    if planned:
        for e in c.planned_exercises(planned["plan_id"], planned["planned_session_id"]):
            ex.append(dict(planned_exercise_id=e["planned_exercise_id"], exercise_id=e["exercise_id"], sets=e["sets"],
                           reps=e["reps"], load_kg=e["load_kg"], status="done", comment=""))
    return dict(old=None, planned=planned, ex=ex, climbs=[])


def _frame(rows, cols) -> pd.DataFrame:
    df = pd.DataFrame([{k: r.get(k) for k in cols} for r in rows], columns=cols)
    for k in cols:
        df[k] = pd.to_numeric(df[k]).astype("float64") if k in ("sets", "load_kg", "count", "attempts") else df[k].astype("object")
    return df


def _climb_editor(ctx, disc, rows, token):
    gyms = sorted({g["gym"] for g in ctx.data.shared["gyms"]} | {r["gym"] for r in ctx.climber["climbs"] if r["gym"]})
    colours = sorted({g["colour"] for g in ctx.data.shared["gyms"] if g["discipline"] == disc} | {r["colour"] for r in rows if r["colour"]})
    return st.data_editor(
        _frame(rows, CLIMB_COLS), num_rows="dynamic", hide_index=True, key=f"climbs-{disc}-{token}", width="stretch",
        column_order=["grade", "colour", "gym", "result", "count", "attempts"],
        column_config={
            "grade": st.column_config.SelectboxColumn("Grade", options=grades.ladder(disc), help="Or leave empty and pick a colour"),
            "colour": st.column_config.SelectboxColumn("Gym colour", options=colours),
            "gym": st.column_config.SelectboxColumn("Gym", options=gyms, default=gyms[0] if len(gyms) == 1 else None),
            "result": st.column_config.SelectboxColumn("Result", options=list(ui.RESULT_NAMES), format_func=ui.RESULT_NAMES.get, default="send", required=True),
            "count": st.column_config.NumberColumn("How many", min_value=1, max_value=200, step=1, default=1, required=True),
            "attempts": st.column_config.NumberColumn("Attempts", min_value=1, max_value=500, step=1, help="Optional, total for this row")})


def _read_climbs(ctx, disc, df, sid, when) -> list:
    out = []
    for raw in df.to_dict("records"):
        r = ui.clean(raw)
        if not (r["grade"] or r["colour"] or r["gym"]):
            continue
        grade = r["grade"]
        if not grade and r["colour"]:
            grade = grades.colour_to_grade(ctx.data.shared["gyms"], r["gym"] or "", disc, r["colour"])
            if not grade:
                raise ValueError(f"'{r['colour']}' has no grade for that gym. Pick a grade, or add the colour under Settings.")
        if not grade:
            raise ValueError(f"A row under {ui.DISC_NAMES[disc]} has no grade.")
        out.append(dict(r, climb_id=r["climb_id"] or new_id("c"), session_id=sid, date=when, discipline=disc,
                        grade=grade, result=r["result"] or "send", count=r["count"] or 1))
    return out


def _test_fields(ctx, base, token) -> dict:
    """A result field for every benchmark test in this session."""
    tests = ctx.data.tests
    saved = metrics.session_results(ctx.climber, base["old"]["session_id"]) if base["old"] else {}
    wanted = list(dict.fromkeys([t for e in base["ex"] for t in metrics.tests_in(e["exercise_id"], tests)] + [t for t in saved if t in tests]))
    if not wanted:
        return {t: b["value"] for t, b in saved.items()}
    st.markdown("**Test results**")
    st.caption("Leave a field empty if you skipped that test. Results appear under Progress > Benchmarks.")
    out, cols = {t: b["value"] for t, b in saved.items() if t not in tests}, st.columns(2)
    for i, t in enumerate(wanted):
        key = f"test-{t}-{token}"
        # Filled in through the state: with value=..., clearing the field would bring the old result back.
        if t in saved:
            st.session_state.setdefault(key, float(saved[t]["value"]))
        out[t] = cols[i % 2].number_input(f"{tests[t]['name']} ({tests[t]['unit']})", value=None, step=0.5, format="%g",
                                          help=tests[t]["protocol"], key=key, placeholder="Result")
    return out


def render(ctx: ui.Ctx) -> None:
    options = _choices(ctx)
    if st.session_state.get("log-pick") not in options:
        st.session_state.pop("log-pick", None)
    pick = st.selectbox("Which session?", list(options), format_func=lambda k: options[k][0], key="log-pick")
    _, planned, old = options[pick]

    token = f"{ctx.c}-{pick}-{st.session_state.get('log-n', 0)}"
    if st.session_state.get("log-token") != token:
        st.session_state["log-token"], st.session_state["log-base"] = token, _start(ctx, planned, old)
    base = st.session_state["log-base"]
    src = base["old"] or base["planned"] or {}
    if planned and planned["notes"]:
        st.info(planned["notes"], icon=":material/sports:")

    with st.form(f"log-{token}", border=False):
        a, b, d = st.columns(3)
        when = a.date_input("Date", min(src.get("date", ctx.today), ctx.today), max_value=ctx.today, format="DD/MM/YYYY")
        status = b.segmented_control("Did you do it?", list(schema.STATUSES), format_func=ui.STATUS_NAMES.get,
                                     default=(base["old"] or {}).get("status", "done"))
        types = list(schema.SESSION_TYPES)
        kind = d.selectbox("Type", types, index=types.index(src.get("session_type", "boulder")), format_func=ui.TYPE_NAMES.get)
        a, b, d = st.columns(3)
        minutes = a.number_input("Minutes", 0, 600, value=src.get("minutes") if src else 90, step=5)
        effort = b.number_input("Effort, 1 (very easy) to 10 (everything I had)", 1, 10,
                                value=None if not base["old"] else (int(base["old"]["effort"]) if base["old"]["effort"] else None),
                                placeholder="How hard did it feel?")
        loads = list(schema.FINGER_LOADS)
        finger = d.selectbox("How hard on the fingers?", loads, index=loads.index(src.get("finger_load") or "medium"), format_func=str.capitalize,
                             help="High: max hangs, limit bouldering, small holds")
        comment = st.text_area("How did it go?", (base["old"] or {}).get("comment", ""), height=110,
                               placeholder="What went well, what did not, how you felt. The coach reads this.")
        before = (base["old"] or {}).get("pain", {})
        with st.expander("Any pain? (0 = none, 10 = worst)", expanded=bool(before)):
            cols, pain = st.columns(5), {}
            for i, part in enumerate(schema.BODY_PARTS):
                pain[part] = cols[i % 5].number_input(part.capitalize(), 0, 10, before.get(part, 0), key=f"pain-{part}-{token}")

        results = _test_fields(ctx, base, token)
        tabs = st.tabs(["Boulders", "Routes", "Exercises"], default="Routes" if src.get("session_type") == "route" else "Boulders", key=f"tabs-{token}")
        tabs[0].caption(ui.DISC_HINTS["boulder"])
        tabs[1].caption(ui.DISC_HINTS["route"])
        with tabs[0]:
            boulders = _climb_editor(ctx, "boulder", [r for r in base["climbs"] if r["discipline"] == "boulder"], token)
        with tabs[1]:
            routes = _climb_editor(ctx, "route", [r for r in base["climbs"] if r["discipline"] == "route"], token)
        with tabs[2]:
            names = {k: e["name"] for k, e in ctx.data.exercises.items()}
            ex = st.data_editor(
                _frame(base["ex"], EX_COLS), num_rows="dynamic", hide_index=True, key=f"ex-{token}", width="stretch",
                column_order=["exercise_id", "sets", "reps", "load_kg", "status", "comment"],
                column_config={
                    "exercise_id": st.column_config.SelectboxColumn("Exercise", options=list(names), format_func=lambda k: names.get(k, k), required=True, width="medium"),
                    "sets": st.column_config.NumberColumn("Sets", min_value=0, max_value=50, step=1),
                    "reps": st.column_config.TextColumn("Reps or time"),
                    "load_kg": st.column_config.NumberColumn("Weight (kg)", step=0.5),
                    "status": st.column_config.SelectboxColumn("Done?", options=list(schema.STATUSES), format_func=ui.STATUS_NAMES.get, default="done", required=True),
                    "comment": st.column_config.TextColumn("Comment", width="medium")})
        submitted = st.form_submit_button("Save session", type="primary", icon=":material/save:")

    if submitted:
        _save(ctx, base, when, status, kind, minutes, effort, finger, comment, pain, boulders, routes, ex, results)
    if old:
        with st.popover("Delete this session", icon=":material/delete:"):
            st.write("This also deletes its climbs, exercises and test results. It cannot be undone.")
            if st.button("Delete", type="primary"):
                if ui.saving(lambda: ctx.store.delete_session(ctx.c, old["session_id"]), "Session deleted"):
                    _finish()


def _save(ctx, base, when, status, kind, minutes, effort, finger, comment, pain, boulders, routes, ex, results):
    if not status:
        st.error("Choose whether you did the session.")
        return
    skipped = status == "skipped"
    if schema.GROUP_OF[kind] == schema.RECOVERY:
        finger = "none"
    if not skipped and not (minutes and effort) and not (base["old"] or {}).get("source"):
        st.error("Fill in minutes and effort. The safeguards and the coach depend on them.")
        return
    old, planned = base["old"], base["planned"]
    sid = old["session_id"] if old else new_id("s")
    row = dict(old or {}, session_id=sid, date=when, status=status, session_type=kind, comment=comment, pain=pain,
               minutes=None if skipped else minutes, effort=None if skipped else effort, finger_load="none" if skipped else finger)
    if planned:
        row.update(plan_id=planned["plan_id"], planned_session_id=planned["planned_session_id"], planned_date=planned["date"],
                   planned_minutes=planned["minutes"], planned_effort=planned["effort"])

    def action():
        climbs = [] if skipped else _read_climbs(ctx, "boulder", boulders, sid, when) + _read_climbs(ctx, "route", routes, sid, when)
        exercises = []
        for raw in [] if skipped else ex.to_dict("records"):
            r = ui.clean(raw)
            if r["exercise_id"]:
                exercises.append(dict(r, log_id=r["log_id"] or new_id("l"), session_id=sid, status=r["status"] or "done"))
        ctx.store.save_session(ctx.c, row, exercises, climbs, {} if skipped else {t: v for t, v in results.items() if v is not None})

    if ui.saving(action, "Session saved"):
        _finish()


def _finish():
    st.session_state["log-n"] = st.session_state.get("log-n", 0) + 1
    st.session_state.pop("log-pick", None)
    st.rerun()
