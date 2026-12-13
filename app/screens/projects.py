import pandas as pd
import streamlit as st

from app import ui
from coach import grades
from coach.store import new_id

STATUS = dict(active="Working on it", sent="Sent", paused="Paused", gone="Removed by the gym")


def render(ctx: ui.Ctx) -> None:
    c = ctx.climber
    rows = sorted(c["projects"], key=lambda p: (list(STATUS).index(p["status"]), -p["created"].toordinal()))
    if not rows:
        st.write("Add a climb you keep coming back to. Track your attempts and write down what works.")
    with st.expander("Add a project", expanded=not rows, icon=":material/add:"):
        disc = st.segmented_control("Climbing", grades.DISCIPLINES, default="boulder", format_func=ui.DISC_NAMES.get) or "boulder"
        with st.form("new-project", clear_on_submit=True):
            a, b, d = st.columns([2, 1, 2])
            name = a.text_input("Name or description", placeholder="Blue slopers in the cave")
            grade = b.selectbox("Grade", grades.ladder(disc), index=10)
            gym = d.text_input("Gym")
            beta = st.text_area("Beta", placeholder="Moves, foot placements, what to try next")
            if st.form_submit_button("Add project", type="primary"):
                row = dict(project_id=new_id("j"), name=name, discipline=disc, grade=grade, gym=gym, status="active", created=ctx.today, beta=beta, photos=[])
                if not name.strip():
                    st.error("Give the project a name.")
                elif ui.saving(lambda: ctx.store.append("projects", [row], ctx.c), "Project added"):
                    st.rerun()
    for p in rows:
        _project(ctx, p)


def _project(ctx, p) -> None:
    c, pid = ctx.climber, p["project_id"]
    tries = sorted((a for a in c["project_attempts"] if a["project_id"] == pid), key=lambda a: a["date"], reverse=True)
    with st.container(border=True):
        st.markdown(f"#### {ui.safe_md(p['name'])} · {p['grade']}")
        total = sum(a["attempts"] for a in tries)
        st.caption(" · ".join(x for x in (STATUS[p["status"]], ui.safe_md(p["gym"]), f"{total} attempts in {len({a['date'] for a in tries})} sessions" if tries else "no attempts yet") if x))
        if p["beta"]:
            st.text(p["beta"])
        photos = [f for f in (ctx.store.photo_dir(ctx.c) / n for n in p["photos"]) if f.is_file()]
        if photos:
            for col, f in zip(st.columns(max(len(photos), 4)), photos):
                col.image(str(f))
        with st.expander("Log attempts"):
            with st.form(f"try-{pid}", clear_on_submit=True):
                a, b, d = st.columns([1, 1, 2])
                when = a.date_input("Date", ctx.today, max_value=ctx.today, format="DD/MM/YYYY")
                n = b.number_input("Attempts", 1, 500, 1)
                best = d.text_input("Best result", placeholder="Fell at move 7")
                note = st.text_input("Comment")
                sent = st.checkbox("I sent it!", disabled=p["status"] == "sent", help="Also marks the project as sent. Add the send itself when you log the session.")
                if st.form_submit_button("Save attempts", type="primary"):
                    row = dict(attempt_id=new_id("t"), project_id=pid, date=when, attempts=n, best_result="Sent" if sent and not best else best, comment=note)
                    changes = [("project_attempts", lambda old: old + [row])]
                    if sent:
                        changes.append(("projects", lambda old: [dict(x, status="sent") if x["project_id"] == pid else x for x in old]))
                    if ui.saving(lambda: ctx.store.update_many(changes, ctx.c), "Attempts saved"):
                        st.rerun()
        with st.expander("Beta and photos"):
            with st.form(f"edit-{pid}", clear_on_submit=False):
                beta = st.text_area("Beta", p["beta"])
                status = st.selectbox("Status", list(STATUS), index=list(STATUS).index(p["status"]), format_func=STATUS.get)
                up = st.file_uploader("Add photos", ["jpg", "jpeg", "png", "webp"], accept_multiple_files=True, key=f"up-{pid}-{len(p['photos'])}")
                if st.form_submit_button("Save"):
                    def action():
                        new = [ctx.store.save_photo(ctx.c, pid, f.name, f.getvalue()) for f in up or []]
                        ctx.store.upsert("projects", dict(p, beta=beta, status=status, photos=p["photos"] + new), ctx.c)
                    if ui.saving(action, "Project saved"):
                        st.rerun()
        if tries:
            with st.expander("History"):
                st.dataframe(pd.DataFrame([{"Date": f"{a['date']:%d %b %Y}", "Attempts": a["attempts"], "Best result": a["best_result"], "Comment": a["comment"]} for a in tries]),
                             hide_index=True, width="stretch")
