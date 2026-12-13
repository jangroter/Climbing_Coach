from datetime import timedelta

import pandas as pd
import streamlit as st

from app import charts, ui
from coach import grades, history, toplogger
from coach.rules import nice
from coach.store import new_id


def render(ctx: ui.Ctx) -> None:
    *by_hand, tl = st.tabs([ui.DISC_NAMES[d] for d in grades.DISCIPLINES] + ["Import from TopLogger"])
    for disc, tab in zip(grades.DISCIPLINES, by_hand):
        with tab:
            _by_hand(ctx, disc)
    with tl:
        _toplogger(ctx)
    _undo(ctx)


def _by_hand(ctx, disc) -> None:
    c, now = ctx.climber, ctx.today
    first = not any(r["discipline"] == disc for k in ("climbs", "pyramid_entries") for r in c[k])
    st.caption(ui.DISC_HINTS[disc])
    st.write("Change the numbers to what you really climbed. Only the difference is stored, with its date. "
             "Climbs you logged stay as they are, and you can undo this at any time.")
    last = history.last_record(c["sessions"], c["climbs"], c["pyramid_entries"], disc, now)
    idle = not first and last and (now - last).days >= 14
    a, b = st.columns(2)
    key = f"{ctx.c}-{disc}-{last}"
    start = a.date_input("From", last + timedelta(days=1) if idle else now - timedelta(days=365), max_value=now, format="DD/MM/YYYY", key=f"pyr-from-{key}")
    end = b.date_input("Until", now, max_value=now, format="DD/MM/YYYY", key=f"pyr-until-{key}")
    if idle:
        st.caption(f"Starts the day after your last {'route' if disc == 'route' else 'boulder'} log ({ui.nice_date(last)}). Enter only what you climbed since then.")
    if start > end:
        st.error("The first date must be before the last date.")
        return
    totals = history.totals(c["climbs"], c["pyramid_entries"], disc, start, end)
    lad = grades.ladder(disc)
    n = st.session_state.get("pyr-n", 0)
    with st.form(f"pyr-{ctx.c}-{disc}-{start}-{end}-{n}"):
        df = pd.DataFrame({"Grade": lad, "Recorded": [totals.get(g, 0) for g in lad], "Real total": [totals.get(g, 0) for g in lad]})
        edited = st.data_editor(df, hide_index=True, disabled=["Grade", "Recorded"], width="stretch", height=420, key=f"pyr-ed-{ctx.c}-{disc}-{start}-{end}-{n}",
                                column_config={"Real total": st.column_config.NumberColumn("Real total", min_value=0, max_value=9999, step=1, required=True,
                                                                                         help="New sends only, no repeats")})
        with st.expander("How did you train in this period? (optional, helps the coach)"):
            st.caption("All your training together, not only these climbs. Enter it once per period.")
            for g in c["gaps"]:
                if g["start"] <= end and g["end"] >= start:
                    st.info(f"You already described {nice(g['start'])} to {nice(g['end'])}: {_training_note(g)}. Leave this empty if that covers it.")
            x, y, z = st.columns(3)
            per_week = x.number_input("Sessions per week", 0.0, 14.0, None, 0.5)
            minutes = y.number_input("Typical minutes", 0, 600, None, 5)
            effort = z.number_input("Typical effort (1-10)", 1, 10, None)
            note = st.text_input("Anything else?", placeholder="Holiday, illness, injury, new gym")
        go = st.form_submit_button("Save", type="primary", icon=":material/save:")
    if go:
        wanted = {r["Grade"]: 0 if ui.blank(r["Real total"]) else int(r["Real total"]) for r in edited.to_dict("records")}
        batch = new_id("b")
        rows = history.catch_up(c["climbs"], c["pyramid_entries"], disc, start, end, wanted, "starting" if first else "catch_up", note, batch)
        told = not all(ui.blank(v) for v in (per_week, minutes, effort, note))
        if not rows and not told:
            st.info("Nothing to save: the numbers are the same.")
            return
        changes = [("pyramid_entries", lambda old: old + rows)]
        if told:
            changes.append(("gaps", lambda old: old + [dict(gap_id=new_id("p"), batch_id=batch, start=start, end=end, sessions_per_week=per_week,
                                                            typical_minutes=minutes, typical_effort=effort, note=note)]))
        if ui.saving(lambda: ctx.store.update_many(changes, ctx.c), "Pyramid updated"):
            st.session_state["pyr-n"] = n + 1
            st.rerun()

    if totals:
        st.subheader("Recorded in this period")
        charts.show(charts.pyramid(totals, disc, []), f"pyr-preview-{disc}")


def _training_note(g: dict) -> str:
    bits = [f"{g['sessions_per_week']:g} sessions a week" if g["sessions_per_week"] is not None else "",
            f"{g['typical_minutes']} minutes" if g["typical_minutes"] is not None else "",
            f"effort {g['typical_effort']:g}" if g["typical_effort"] is not None else "", ui.safe_md(g["note"])]
    return ", ".join(b for b in bits if b)


def _undo(ctx) -> None:
    c, batches = ctx.climber, {}
    for e in c["pyramid_entries"]:
        batches.setdefault(e["batch_id"], []).append(e)
    for g in c["gaps"]:
        batches.setdefault(g["batch_id"] or g["gap_id"], [])
    if not batches:
        return
    with st.expander("Earlier changes"):
        gaps = {g["batch_id"] or g["gap_id"]: g for g in c["gaps"]}
        for bid, rows in reversed(list(batches.items())):
            ref = rows[0] if rows else None
            lo, hi = (ref["period_start"], ref["period_end"]) if ref else (gaps[bid]["start"], gaps[bid]["end"])
            a, b = st.columns([5, 1])
            what = ", ".join(f"{e['grade']} {e['count']:+d}" for e in rows) or "Training notes only"
            a.markdown(f"**{nice(lo)} to {nice(hi)}**" + (f" · {ui.DISC_NAMES[ref['discipline']]}" if ref else "") + f"  \n{what}")
            if b.button("Undo", key=f"undo-{bid}"):
                drop = [("pyramid_entries", lambda old, bid=bid: [e for e in old if e["batch_id"] != bid]),
                        ("gaps", lambda old, bid=bid: [g for g in old if (g["batch_id"] or g["gap_id"]) != bid])]
                if ui.saving(lambda: ctx.store.update_many(drop, ctx.c), "Change undone"):
                    st.rerun()


def _toplogger(ctx) -> None:
    c = ctx.climber
    st.write(f"This reads **{ui.safe_md(c.name)}**'s own history from TopLogger. Use that person's own account.")
    st.warning("TopLogger has no official export. This uses the connection its website uses, so it can stop working at any time. "
               "Your login text is used once and is never saved. Do not share it or paste it into a chat with Claude.", icon=":material/info:")
    with st.expander("How to copy your login text", expanded=True):
        st.markdown("""
1. Open [app.toplogger.nu](https://app.toplogger.nu) in Chrome on this computer and log in.
2. Open the developer tools: **View > Developer > Developer Tools** (F12 on Windows).
3. Choose the **Application** tab, then **Local Storage** and `https://app.toplogger.nu`.
4. Find the row whose value starts with `{"access":` and copy the complete value.
5. Paste it below.
""")
    key = f"tl-preview-{ctx.c}"
    with st.form("tl", clear_on_submit=True):
        pasted = st.text_input("Login text", type="password", autocomplete="off")
        if st.form_submit_button("Read my history") and pasted:
            try:
                with st.spinner("Reading your history. This can take a minute."):
                    st.session_state[key] = toplogger.fetch(pasted)
            except toplogger.TopLoggerError as e:
                st.session_state.pop(key, None)
                st.error(str(e))
    preview = st.session_state.get(key)
    if preview:
        _confirm(ctx, preview, key)


def _confirm(ctx, preview, key) -> None:
    c = ctx.climber
    fresh = history.new_only(c["climbs"], preview.climbs)
    st.subheader("Check before saving")
    if preview.unmatched:
        st.caption("Left out: " + "; ".join(f"{n} where the {why}" if why.startswith("climb") else f"{n} with {why}" for why, n in preview.unmatched.items()))
    if not fresh:
        st.info("Nothing new to import.")
        return
    dates = [r["date"] for r in fresh]
    st.write(f"{len(fresh)} new climbs from {nice(min(dates))} to {nice(max(dates))}. Compare a few numbers with TopLogger.")
    for disc in grades.DISCIPLINES:
        rows = [r for r in fresh if r["discipline"] == disc]
        if rows:
            t = pd.DataFrame(rows).groupby(["grade", "result"]).size().unstack(fill_value=0)
            t = t.reindex([g for g in reversed(grades.ladder(disc)) if g in t.index]).rename(columns=ui.RESULT_NAMES)
            st.markdown(f"**{ui.DISC_NAMES[disc]}**")
            st.dataframe(t, width="stretch")
    ent, logged = history.overlaps(c["climbs"], c["pyramid_entries"], fresh)
    keep = "existing"
    if ent or logged:
        st.warning("You already entered totals or logged climbs for part of this period. Choose one, so nothing counts twice.")
        keep = st.radio("Which should count?", ["import", "existing"], format_func={
            "import": f"TopLogger. Removes {len(ent)} hand-entered total(s) and {len(logged)} logged climb row(s) it overlaps with",
            "existing": "What I entered. Skips TopLogger climbs in those periods"}.get)
    add, drop_e, drop_c = history.resolve_import(c["climbs"], c["pyramid_entries"], fresh, keep)
    st.caption(f"{len(add)} climbs will be added. Imported sessions have no effort or duration, so they do not count towards training load.")
    if st.button("Save to my history", type="primary", disabled=not add):
        def action():
            # Reuse the session already on that day (logged by hand or imported earlier) instead of adding a second one.
            by_day = {s["date"]: s["session_id"] for s in c["sessions"] if s["status"] != "skipped"}
            new_day = {s["session_id"]: s for s in preview.sessions}
            needed, rows = {}, []
            for r in add:
                sid = by_day.get(r["date"])
                if not sid:
                    sid = by_day[r["date"]] = r["session_id"]
                    needed[sid] = new_day[sid]
                rows.append(dict(r, session_id=sid))
            ctx.store.update_many([
                ("sessions", lambda old: old + list(needed.values())),
                ("climbs", lambda old: [r for r in old if r["climb_id"] not in drop_c] + rows),
                ("pyramid_entries", lambda old: [e for e in old if e["entry_id"] not in drop_e])], ctx.c)

        if ui.saving(action, f"{len(add)} climbs imported"):
            st.session_state.pop(key, None)
            st.rerun()
