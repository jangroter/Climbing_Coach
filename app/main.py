"""Start with:  uv run streamlit run app/main.py"""
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import ui  # noqa: E402
from app.screens import calendar, goals, library, log, plan, progress, projects, pyramid, settings, setup, today  # noqa: E402

st.set_page_config(page_title="Climbing Coach", page_icon=":material/landscape:", layout="wide")

# (screen, title, icon, url, has a form the user may be typing in)
SCREENS = [
    (today, "Today", "today", "today", False),
    (calendar, "Calendar", "calendar_month", "calendar", False),
    (log, "Log session", "edit_note", "log", True),
    (plan, "Plan", "list_alt", "plan", False),
    (progress, "Progress", "trending_up", "progress", False),
    (goals, "Goals", "flag", "goals", True),
    (projects, "Projects", "hiking", "projects", True),
    (pyramid, "Update pyramid", "stacked_bar_chart", "pyramid", True),
    (library, "Exercises", "fitness_center", "exercises", False),
    (settings, "Settings", "settings", "settings", True),
]

ctx = ui.context()
pages, hold = {}, {}
for module, title, icon, url, has_form in SCREENS if ctx.climber else [(setup, "Welcome", "waving_hand", "welcome", True)]:
    page = st.Page(lambda m=module: m.render(ctx), title=title, icon=f":material/{icon}:", url_path=url, default=not pages)
    pages[url], hold[page.title] = page, has_form
st.session_state["_pages"] = pages

current = st.navigation(list(pages.values()))
ui.show_toast()
ui.climber_switcher(ctx)
st.title(current.title)
ui.watch_files(ctx.store, hold[current.title])
ui.show_issues(ctx)
current.run()
