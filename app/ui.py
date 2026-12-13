"""Shared pieces for every screen."""
from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass
from datetime import date

import streamlit as st

from coach import moves, rules
from coach.schema import GROUP_OF, GROUPS, RECOVERY, Climber, Data
from coach.store import DataFileError, Store

EQUIPMENT_NAMES = {
    "gym": "Climbing gym", "hangboard": "Hangboard", "pullup_bar": "Pull-up bar", "weights": "Weights",
    "bands": "Resistance bands", "rings": "Rings", "campus_board": "Campus board",
    "system_board": "System board", "rope": "Rope and belay partner", "mat": "Exercise mat", "foam_roller": "Foam roller",
    "pickup_edge": "Pickup edge (lifting block)", "tindeq": "Tindeq force sensor"}
DAY_NAMES = dict(mon="Monday", tue="Tuesday", wed="Wednesday", thu="Thursday", fri="Friday", sat="Saturday", sun="Sunday")
TYPE_NAMES = dict(boulder="Bouldering", route="Routes", fingers="Finger strength", strength="Strength",
                  mobility="Yoga and mobility", recovery="Recovery", mixed="Mixed climbing")
STATUS_NAMES = dict(done="Done", partial="Partly done", skipped="Skipped")
RESULT_NAMES = dict(flash="Flash", send="Send", repeat="Repeat", attempt="Not sent")
DISC_NAMES = dict(boulder="Boulders", route="Routes")
DISC_HINTS = dict(boulder="Boulders, in Font grades such as 6A+.", route="Toprope and lead together, in French grades such as 6a+.")
METRIC_NAMES = dict(highest_grade="Highest grade", sends_at_grade="Number of sends at a grade",
                    benchmark="Benchmark test", sessions_per_week="Climbing and strength sessions per week",
                    adherence="Plan completed (%)", other="Something else (checklist)")


@dataclass
class Ctx:
    store: Store
    data: Data
    today: date
    climber: Climber | None = None

    @property
    def c(self) -> str:
        return self.climber.id


@st.cache_resource
def _store(path: str | None) -> Store:
    s = Store(path)
    s.ensure()
    return s


def today() -> date:
    fixed = os.environ.get("CLIMBING_COACH_TODAY")  # used by tests and for documentation screenshots
    return date.fromisoformat(fixed) if fixed else date.today()


def context() -> Ctx:
    """Load data for this run and remember which version of the files is on screen."""
    store = _store(os.environ.get("CLIMBING_COACH_DATA"))
    signature = store.signature()
    data = store.load()
    done = {c.id: gone for c in data.climbers.values() if (gone := moves.finished(c))}
    if done:  # the coach has set new dates for these, so the moves are settled
        try:
            store.update_many([("moves", lambda old, gone=gone: [m for m in old if m["planned_session_id"] not in gone], cid) for cid, gone in done.items()])
            signature, data = store.signature(), store.load()
        except (DataFileError, OSError):
            pass  # harmless: finished moves are ignored anyway
    st.session_state["_signature"] = signature
    cid = st.session_state.get("climber")
    if cid not in data.climbers:
        cid = next(iter(data.climbers), None)
    return Ctx(store, data, today(), data.climbers.get(cid))


def climber_switcher(ctx: Ctx) -> None:
    ids = list(ctx.data.climbers)
    if len(ids) > 1:
        if st.session_state.get("climber") not in ids:
            st.session_state["climber"] = ids[0]
        st.segmented_control("Climber", ids, key="_climber_pick", default=st.session_state["climber"],
                             format_func=lambda i: ctx.data.climbers[i].name, label_visibility="collapsed", required=True,
                             on_change=_pick_climber)


def _pick_climber():
    picked = st.session_state.get("_climber_pick")
    if picked:
        st.session_state["climber"] = picked


@st.fragment(run_every=3)
def watch_files(store: Store, hold: bool) -> None:
    """Refresh when files change. On screens with forms, ask first."""
    if store.signature() == st.session_state.get("_signature"):
        return
    if not hold:
        st.rerun()
    st.info("New data is available. Finish what you are typing first, then load it.")
    if st.button("Load new data"):
        st.rerun()


def show_issues(ctx: Ctx) -> None:
    errors = [i for i in ctx.data.issues if i.level == "error"]
    other = [i for i in ctx.data.issues if i.level != "error"]
    if errors:
        with st.expander(f":material/error: {len(errors)} problem(s) in the data files", expanded=True):
            st.write("Ask the coach to run `validate.py` and fix these. Rows with problems are left out.")
            for i in (errors + other)[:20]:
                st.markdown(f"- **{i.file}**{f', line {i.row}' if i.row else ''}: {i.message}")


def saving(action, message: str) -> bool:
    """Run a save, report problems in plain words. Returns True when it worked."""
    try:
        action()
    except (DataFileError, ValueError) as e:
        st.error(str(e))
        return False
    except OSError as e:
        st.error(f"Could not save the file: {e.strerror}. Is the disk full or the folder read-only?")
        return False
    st.session_state["_toast"] = message
    return True


def show_toast() -> None:
    if msg := st.session_state.pop("_toast", None):
        st.toast(msg, icon=":material/check:")


def blank(x) -> bool:
    return x is None or x == "" or (isinstance(x, float) and math.isnan(x)) or str(x) in ("NaT", "<NA>", "nan")


def clean(row: dict) -> dict:
    return {k: (None if blank(v) else v) for k, v in row.items()}


def nice_date(d: date) -> str:
    return f"{d:%a} {d.day} {d:%b}"


def when(d: date, now: date) -> str:
    n = (d - now).days
    return {0: "Today", 1: "Tomorrow", -1: "Yesterday"}.get(n, nice_date(d))


def go(url: str, label: str, icon: str) -> None:
    """A link to another screen."""
    page = st.session_state.get("_pages", {}).get(url)
    if page:
        st.page_link(page, label=label, icon=f":material/{icon}:")


def safe_md(text) -> str:
    """Text typed by people, shown inside Markdown: keep it literal."""
    out = str(text or "")
    for ch in "\\`*_[]$<>#~|:":
        out = out.replace(ch, "\\" + ch)
    return out


def week_summary(ctx: Ctx, counts: dict | None) -> tuple:
    """('Climbing 2 of 3 · Strength 1 of 2 · Recovery 1', is any maximum exceeded)"""
    counts = counts or dict.fromkeys(GROUPS, 0)
    most = rules.limits(ctx.climber.profile) if ctx.climber.profile else {}
    parts, over = [], False
    for group in GROUPS:
        n, top = counts[group], most.get(group)
        if top is not None and n > top:
            parts.append(f"{group.capitalize()} {n}, over your maximum of {top}")
            over = True
        elif top is not None:
            parts.append(f"{group.capitalize()} {n} of {top}")
        elif n or group != RECOVERY:
            parts.append(f"{group.capitalize()} {n}")
    return " · ".join(parts), over


def _plain(message: str) -> str:
    """A check result in words for the climber."""
    start, needs, rest = message.partition("' needs ")
    if needs:
        for code, name in EQUIPMENT_NAMES.items():
            rest = re.sub(rf"\b{code}\b", name.lower().replace("tindeq", "Tindeq"), rest)
        message = f"{start}{needs}{rest}. If you have it, tick it under Settings."
    return message[0].upper() + message[1:]


def plan_warnings(ctx: Ctx) -> None:
    flags = rules.pain_flags(ctx.climber, ctx.today)
    for area, why in flags.items():
        st.warning(f"**{area.capitalize()} pain:** {why}. Tell the coach before you load it again. "
                   "See a physiotherapist if it is sharp or does not settle.", icon=":material/healing:")
    issues = [i for i in rules.check_plan(ctx.data, ctx.climber, ctx.today) if not (flags and " pain (" in i.message)]
    issues = list({i.message: i for i in issues}.values())  # the same point about several exercises is shown once
    if issues:
        with st.expander(f":material/shield: Plan check: {len(issues)} point(s) to discuss with the coach", expanded=True):
            for i in issues:
                st.markdown(f"- {'**Fix:** ' if i.level == 'error' else ''}{_plain(i.message)}")


def session_details(ctx: Ctx, p: dict) -> None:
    """One planned session with its exercises."""
    joint = joint_partners(ctx, p)
    bits = [GROUP_OF[p["session_type"]].capitalize(), TYPE_NAMES[p["session_type"]], f"{p['minutes']} min", f"effort {p['effort']:g}/10"]
    if p["finger_load"] != "none":
        bits.append(f"finger load {p['finger_load']}")
    st.caption(" · ".join(bits))
    if p["date"] != p["original_date"]:
        st.caption(f"You moved this from {nice_date(p['original_date'])}.")
    if joint:
        st.markdown(f":material/group: Together with **{safe_md(', '.join(joint))}**")
    if p["notes"]:
        st.write(p["notes"])
    for e in ctx.climber.planned_exercises(p["plan_id"], p["planned_session_id"]):
        ex = ctx.data.exercises.get(e["exercise_id"])
        load = f", {e['load_kg']:+g} kg" if e["load_kg"] else ""
        rest = f", rest {e['rest_seconds']} s" if e["rest_seconds"] else ""
        with st.expander(f"{ex['name'] if ex else e['exercise_id']}: {e['sets']} x {e['reps']}{load}{rest}"):
            if e["notes"]:
                st.markdown(f"**Coach:** {e['notes']}")
            if ex:
                exercise_text(ctx, ex)


def exercise_text(ctx: Ctx, ex: dict) -> None:
    st.write(ex["instructions"])
    for key, label in (("easier_id", "Easier"), ("harder_id", "Harder")):
        other = ctx.data.exercises.get(ex[key])
        if other:
            st.caption(f"{label}: {other['name']}. {other['instructions']}")


def joint_partners(ctx: Ctx, p: dict) -> list:
    if not p["joint_id"]:
        return []
    return [o.name for o in ctx.data.climbers.values() if o.id != ctx.c
            and any(s["joint_id"] == p["joint_id"] for s in o.planned_sessions())]
