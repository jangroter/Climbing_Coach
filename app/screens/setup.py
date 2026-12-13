import streamlit as st

from app import ui
from app.screens.settings import add_climber


def render(ctx: ui.Ctx) -> None:
    st.write("Create a profile for the first climber. You can change everything later, and add more climbers under Settings.")
    st.caption("Next steps after this: enter your starting pyramid, set a goal, then connect Claude. The README explains each step.")
    add_climber(ctx, "first")
