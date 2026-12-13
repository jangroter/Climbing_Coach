"""Moving planned sessions to another day.

The coach owns the plan files, so a move is stored next to them in moves.csv and applied by
Climber.planned_sessions(). Functions here return changes for Store.update_many.
"""
from __future__ import annotations

from datetime import date

from .rules import nice
from .schema import Climber, Data


class MoveError(ValueError):
    """Message is meant for the user."""


def _together(data: Data, c: Climber, sid: str) -> list:
    """[(climber, planned session)]: this session, and the same joint session of others."""
    mine = next((p for p in c.planned_sessions() if p["planned_session_id"] == sid), None)
    if not mine:
        raise MoveError("That session is no longer in the plan.")
    out = [(c, mine)]
    if mine["joint_id"]:
        out += [(o, p) for o in data.climbers.values() if o.id != c.id
                for p in o.planned_sessions() if p["joint_id"] == mine["joint_id"]]
    return out


def move(data: Data, c: Climber, sid: str, to: date, today: date, undoing: bool = False) -> tuple:
    """Returns (changes to save, names of others whose joint session moves along)."""
    if to < today and not undoing:
        raise MoveError("Choose today or a later day.")
    rows = {}
    group = _together(data, c, sid)
    for who, p in group:
        if any(s["planned_session_id"] == p["planned_session_id"] for s in who["sessions"]):
            raise MoveError("This session is already logged, so it stays where it is." if who is c else
                            f"{who.name} already logged this joint session, so it cannot be moved.")
        rows.setdefault(who.id, {})[p["planned_session_id"]] = None if to == p["original_date"] else dict(
            planned_session_id=p["planned_session_id"], from_date=p["original_date"], to_date=to, moved_on=today)

    def change(new):
        return lambda old: [r for r in old if r["planned_session_id"] not in new] + [r for r in new.values() if r]

    return [("moves", change(new), cid) for cid, new in rows.items()], [w.name for w, _ in group if w is not c]


def open_moves(c: Climber) -> list:
    """Sessions standing on another day than the coach planned, and not logged yet."""
    logged = {s["planned_session_id"] for s in c["sessions"]}
    return [p for p in c.planned_sessions() if p["date"] != p["original_date"] and p["planned_session_id"] not in logged]


def finished(c: Climber) -> set:
    """IDs of moves that no longer apply because the coach has since set another date.
    Removing them keeps an old move from coming back to life if that date is ever used again."""
    coach = {s["planned_session_id"]: s["date"] for b in c.plans.values() for s in b["sessions"]}
    return {m["planned_session_id"] for m in c["moves"]
            if m["planned_session_id"] in coach and coach[m["planned_session_id"]] != m["from_date"]}


def message_for_coach(c: Climber) -> str:
    parts = [f"{p['title']} from {p['original_date']:%a} {nice(p['original_date'])} to {p['date']:%a} {nice(p['date'])}" for p in open_moves(c)]
    return f"This is {c.name}. I moved: " + "; ".join(parts) + ". Please check my plan and tell me if anything should change." if parts else ""
