"""Grade pyramid totals, catching up after unlogged periods, and imports."""
from __future__ import annotations

from collections import Counter
from datetime import date

from . import grades
from .schema import SENDS
from .store import new_id


def totals(climbs: list, entries: list, discipline: str, start: date, end: date) -> Counter:
    """New sends per grade. Hand-entered totals count in full when their period ends inside the window."""
    out = Counter()
    for r in climbs:
        if r["discipline"] == discipline and r["result"] in SENDS and start <= r["date"] <= end:
            out[r["grade"]] += r["count"]
    for e in entries:
        if e["discipline"] == discipline and start <= e["period_end"] <= end:
            out[e["grade"]] += e["count"]
    return Counter({g: n for g, n in out.items() if n > 0})


def catch_up(climbs: list, entries: list, discipline: str, start: date, end: date, wanted: dict,
             kind: str = "catch_up", note: str = "", batch: str | None = None) -> list:
    """Entries that make the period's totals equal `wanted`. Only differences are returned."""
    raw = Counter()
    for r in climbs:
        if r["discipline"] == discipline and r["result"] in SENDS and start <= r["date"] <= end:
            raw[r["grade"]] += r["count"]
    for e in entries:
        if e["discipline"] == discipline and start <= e["period_end"] <= end:
            raw[e["grade"]] += e["count"]
    batch = batch or new_id("b")
    out = []
    for g in grades.ladder(discipline):
        want = int(wanted.get(g) or 0)
        if want < 0:
            raise ValueError("Totals cannot be negative.")
        # A grade not shown and not asked for may still hold a hidden negative sum: leave it alone.
        if want == max(raw[g], 0):
            continue
        out.append({
            "entry_id": new_id("e"), "batch_id": batch, "created": date.today(),
            "kind": "correction" if want < raw[g] and kind != "starting" else kind,
            "period_start": start, "period_end": end, "discipline": discipline,
            "grade": g, "count": want - raw[g], "note": note})
    return out


def days_since_log(sessions: list, climbs: list, entries: list, today: date):
    """Days since anything was recorded, or None if nothing ever was."""
    dates = [r["date"] for r in sessions + climbs] + [e["period_end"] for e in entries]
    dates = [d for d in dates if d <= today]
    return (today - max(dates)).days if dates else None


def last_record(sessions: list, climbs: list, entries: list, discipline: str, today: date):
    """Last day something was recorded for boulders or for routes, or None. Mixed sessions count for both."""
    dates = [r["date"] for r in climbs if r["discipline"] == discipline]
    dates += [e["period_end"] for e in entries if e["discipline"] == discipline]
    dates += [s["date"] for s in sessions if s["status"] != "skipped" and s["session_type"] in (discipline, "mixed")]
    return max((d for d in dates if d <= today), default=None)


# ---------- importing detailed climbs ----------

def new_only(existing: list, incoming: list) -> list:
    """Drop climbs that were imported before."""
    seen = {(r["source"], r["source_id"]) for r in existing if r["source_id"]}
    return [r for r in incoming if (r["source"], r["source_id"]) not in seen]


def overlaps(climbs: list, entries: list, incoming: list):
    """What already covers the incoming period: (hand-entered totals, hand-logged climbs)."""
    if not incoming:
        return [], []
    lo, hi = min(r["date"] for r in incoming), max(r["date"] for r in incoming)
    discs, days = {r["discipline"] for r in incoming}, {(r["date"], r["discipline"]) for r in incoming}
    return ([e for e in entries if e["discipline"] in discs and e["period_start"] <= hi and e["period_end"] >= lo],
            [r for r in climbs if not r["source_id"] and (r["date"], r["discipline"]) in days])


def resolve_import(climbs: list, entries: list, incoming: list, keep: str):
    """Returns (climbs to add, entry ids to remove, climb ids to remove).

    keep='existing': skip incoming climbs where totals or logs already exist.
    keep='import':   the import replaces overlapping totals and same-day logs.
    """
    ent, logged = overlaps(climbs, entries, incoming)
    if keep == "import":
        return incoming, {e["entry_id"] for e in ent}, {r["climb_id"] for r in logged}
    if keep != "existing":
        raise ValueError(keep)
    days = {(r["date"], r["discipline"]) for r in logged}
    add = [r for r in incoming if (r["date"], r["discipline"]) not in days and not any(
        e["discipline"] == r["discipline"] and e["period_start"] <= r["date"] <= e["period_end"] for e in ent)]
    return add, set(), set()
