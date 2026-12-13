import streamlit as st

from app import ui


def render(ctx: ui.Ctx) -> None:
    st.write("The coach picks from this list, and can add exercises if you ask.")
    names = {"fingers": "Finger strength", "power_endurance": "Power endurance", "prehab": "Injury prevention", "warmup": "Warm-up", "test": "Benchmark tests"}
    lib = ctx.data.shared["exercises"]
    cats = list(dict.fromkeys(e["category"] for e in lib))
    a, b = st.columns(2)
    cat = a.selectbox("Category", ["all"] + cats, format_func=lambda k: "All" if k == "all" else names.get(k, k.capitalize()))
    mine = b.toggle("Only what I can do with my equipment", value=True)
    owned = set((ctx.climber.profile or {}).get("equipment", []))
    shown = [e for e in lib if cat in ("all", e["category"]) and (not mine or set(e["equipment"]) <= owned)]
    st.caption(f"{len(shown)} of {len(lib)} exercises")
    for e in shown:
        with st.expander(e["name"]):
            bits = [names.get(e["category"], e["category"].capitalize())]
            if e["equipment"]:
                bits.append("needs " + ", ".join(ui.EQUIPMENT_NAMES[q].lower() for q in e["equipment"]))
            if e["finger_load"] != "none":
                bits.append(f"finger load {e['finger_load']}")
            st.caption(" · ".join(bits))
            ui.exercise_text(ctx, e)
