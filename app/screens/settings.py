import pandas as pd
import streamlit as st

from app import ui
from coach import grades, schema


def profile_fields(ctx, p: dict, text: str, key: str) -> tuple:
    """Form fields shared by setup and settings. Returns (name, profile row, story)."""
    a, b = st.columns([2, 1])
    name = a.text_input("Name", p.get("name", ""), key=f"{key}-name")
    years = b.number_input("Years of climbing", 0.0, 90.0, p.get("years_climbing"), 0.5, key=f"{key}-years")
    a, b = st.columns(2)
    climbing = a.number_input("Most climbing sessions per week", 1, 14, p.get("max_climbing_per_week", 3), key=f"{key}-max",
                              help="Boulders, routes and mixed sessions. Easy climbing counts too")
    strength = b.number_input("Most finger and strength sessions per week", 0, 14, p.get("max_strength_per_week"), key=f"{key}-max-strength",
                              placeholder="No limit", help="Hangboard, edge pickups, weights, pull-ups. Leave empty for no limit")
    st.caption("Yoga, mobility and easy recovery are unlimited. They do not count towards either maximum or your training load.")
    days = st.pills("Days you can train", schema.DAYS, selection_mode="multi", default=p.get("available_days", []),
                    format_func=ui.DAY_NAMES.get, key=f"{key}-days", help="Leave empty if any day is fine. Recovery can be planned on any day")
    gear = st.multiselect("What you can use", schema.EQUIPMENT, default=p.get("equipment", ["gym"]), format_func=ui.EQUIPMENT_NAMES.get, key=f"{key}-gear")
    names = {k: e["name"] for k, e in ctx.data.exercises.items()}
    blocked = st.multiselect("Exercises the coach must never plan", list(names), default=[b for b in p.get("blocked_exercises", []) if b in names],
                             format_func=names.get, key=f"{key}-blocked")
    story = st.text_area("About you (the coach reads this)", text, height=160, key=f"{key}-story",
                         placeholder="Injuries past and present, what you enjoy, strengths and weaknesses, other sports, sleep and work.")
    return name, dict(years_climbing=years, max_climbing_per_week=climbing, max_strength_per_week=strength, available_days=list(days), equipment=gear, blocked_exercises=blocked), story


def render(ctx: ui.Ctx) -> None:
    t1, t2, t3 = st.tabs(["Profile", "Gyms and colours", "Add a climber"])
    with t1, st.form(f"profile-{ctx.c}"):
        name, row, story = profile_fields(ctx, ctx.climber.profile or {}, ctx.store.profile_text(ctx.c), f"p-{ctx.c}")
        if st.form_submit_button("Save profile", type="primary"):
            def action():
                if not name.strip():
                    raise ValueError("Enter a name.")
                ctx.store.update("profile", lambda _: [dict(row, name=name)], ctx.c)
                ctx.store.save_profile_text(ctx.c, story)
            if ui.saving(action, "Profile saved"):
                st.rerun()
    with t2:
        _gyms(ctx)
    with t3:
        add_climber(ctx, "extra")


def add_climber(ctx, key: str) -> None:
    with st.form(f"add-{key}"):
        name, row, story = profile_fields(ctx, {}, "", f"new-{key}")
        if st.form_submit_button("Create profile", type="primary"):
            made = []

            def action():
                if not name.strip():
                    raise ValueError("Enter a name.")
                made.append(ctx.store.create_climber(name.strip(), row))
                ctx.store.save_profile_text(made[0], story)

            if ui.saving(action, f"Welcome, {name.strip()}"):
                st.session_state["climber"] = made[0]
                st.session_state.pop("_climber_pick", None)
                st.rerun()


def _gyms(ctx) -> None:
    st.write("Tell the app what your gym's colours mean, so you can log by colour. A climb logged by colour gets the middle grade of its range.")
    for disc in grades.DISCIPLINES:
        rows = [g for g in ctx.data.shared["gyms"] if g["discipline"] == disc]
        cols = ["gym", "colour", "grade_low", "grade_high"]
        st.markdown(f"**{ui.DISC_NAMES[disc]}**")
        pick = lambda label: st.column_config.SelectboxColumn(label, options=grades.ladder(disc), required=True)
        df = st.data_editor(pd.DataFrame([{k: r[k] for k in cols} for r in rows], columns=cols).astype("object"), num_rows="dynamic", hide_index=True,
                            key=f"gyms-{disc}-{st.session_state.get('gyms-n', 0)}", width="stretch",
                            column_config={"gym": st.column_config.TextColumn("Gym", required=True), "colour": st.column_config.TextColumn("Colour", required=True),
                                           "grade_low": pick("From grade"), "grade_high": pick("To grade")})
        if st.button(f"Save {ui.DISC_NAMES[disc].lower()}", key=f"save-gyms-{disc}"):
            new = [dict(ui.clean(r), discipline=disc) for r in df.to_dict("records") if not all(ui.blank(v) for v in r.values())]
            if ui.saving(lambda: ctx.store.update("gyms", lambda old: [g for g in old if g["discipline"] != disc] + new), "Colours saved"):
                st.session_state["gyms-n"] = st.session_state.get("gyms-n", 0) + 1
                st.rerun()
