"""Load and injury safeguards. Standard library only (Python 3.9+).

These are cautious rules of thumb, not medical thresholds. Change them here;
the dashboard and validate.py both use this file.
"""
from __future__ import annotations

from datetime import date, timedelta

from .schema import CLIMBING, FINGER_LOADS, GROUP_OF, RECOVERY, STRENGTH, Climber, Data, Issue

MAX_LOAD_INCREASE = 0.20        # planned week versus the average of the 4 weeks before
HISTORY_WEEKS = 4
HIGH_FINGER_DAYS_APART = 2      # 48 hours, judged by date
MAX_WEEKS_WITHOUT_LIGHTER = 4
LIGHTER_WEEK_MAX = 0.80         # a lighter week must be at most this share of the week before
RECOVERY_MAX_EFFORT = 4         # anything harder is training, whatever it is called
SAME_SESSION_WEEKS = 2          # the same session may appear in this many normal weeks of a plan
PAIN_LIMIT = 4
PAIN_LOOKBACK_DAYS = 21


def nice(d: date) -> str:
    return "{} {:%b %Y}".format(d.day, d)


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def session_load(row: dict):
    """Minutes x effort, or None when either was not recorded."""
    if row.get("status") == "skipped":
        return 0.0
    if row["minutes"] is None or row["effort"] is None:
        return None
    return float(row["minutes"] * row["effort"])


def is_recovery(row: dict) -> bool:
    return GROUP_OF[row["session_type"]] == RECOVERY


def limits(profile: dict) -> dict:
    """Group -> weekly maximum. None means no limit; recovery never has one."""
    return {CLIMBING: profile["max_climbing_per_week"], STRENGTH: profile["max_strength_per_week"]}


def week_counts(c: Climber, today: date) -> dict:
    """Monday -> {group: sessions}. Counts what was done plus what is still ahead. Skipped and missed sessions do not count."""
    out = {}
    logged = {s["planned_session_id"] for s in c["sessions"] if s["planned_session_id"]}
    rows = [s for s in c["sessions"] if s["status"] != "skipped"]
    rows += [p for p in c.planned_sessions() if p["date"] >= today and p["planned_session_id"] not in logged]
    for r in rows:
        week = out.setdefault(monday(r["date"]), {CLIMBING: 0, STRENGTH: 0, RECOVERY: 0})
        week[GROUP_OF[r["session_type"]]] += 1
    return out


def weekly_load(sessions: list) -> dict:
    """Monday -> load. A week is None (unknown) if any session in it lacks minutes or effort.
    Weeks with no sessions are absent: unknown, not zero. Recovery is left out entirely."""
    out = {}
    for s in sessions:
        if is_recovery(s):
            continue
        wk, load = monday(s["date"]), session_load(s)
        if wk in out and out[wk] is None:
            continue
        out[wk] = None if load is None else out.get(wk, 0.0) + load
    return out


def expected_load(c: Climber, today: date) -> dict:
    """Actual load for past weeks; logged plus still-planned load from this week on."""
    out = {w: v for w, v in weekly_load(c["sessions"]).items()}
    logged = {s["planned_session_id"] for s in c["sessions"] if s["planned_session_id"]}
    ahead = [p for p in c.planned_sessions() if p["date"] >= today and p["planned_session_id"] not in logged]
    for wk, load in weekly_load(ahead).items():
        if wk not in out:
            out[wk] = load
        elif out[wk] is not None:
            out[wk] += load
    return out


def check_plan(data: Data, c: Climber, today: date) -> list:
    """Check everything still ahead. Finished training is history and is not flagged."""
    out = []
    planned = c.planned_sessions()
    logged = {s["planned_session_id"] for s in c["sessions"] if s["planned_session_id"]}
    ahead = [p for p in planned if p["date"] >= today and p["planned_session_id"] not in logged]
    if not ahead:
        return out

    def where(p):
        return "climbers/{}/plans/{}/sessions.csv".format(c.id, p["plan_id"])

    def add(level, p, msg):
        out.append(Issue(level, where(p), msg, p["_line"]))

    # 1. Weekly load increase
    loads = expected_load(c, today)
    first = {}  # first training session still ahead in each week
    for p in ahead:
        if is_recovery(p):
            continue
        first.setdefault(monday(p["date"]), p)
    for wk, p in sorted(first.items()):
        history = [loads.get(wk - timedelta(weeks=i)) for i in range(1, HISTORY_WEEKS + 1)]
        if any(h is None for h in history) or loads.get(wk) is None:
            continue
        avg = sum(history) / len(history)
        if avg > 0 and loads[wk] > avg * (1 + MAX_LOAD_INCREASE):
            add("warning", p, "week of {}: training load {:.0f} is {:.0f}% above the recent average of {:.0f}".format(
                nice(wk), loads[wk], 100 * (loads[wk] / avg - 1), avg))

    # 2. Rest between hard finger sessions, including what was actually done
    hard = [(p["date"], p) for p in ahead if p["finger_load"] == "high"]
    done = [(s["date"], None) for s in c["sessions"] if s["finger_load"] == "high" and s["status"] != "skipped"]
    timeline = sorted(hard + done, key=lambda x: (x[0], x[1] is not None))
    for (d1, _), (d2, p2) in zip(timeline, timeline[1:]):
        if p2 and (d2 - d1).days < HIGH_FINGER_DAYS_APART:
            add("error", p2, "hard finger sessions on {} and {} are less than 48 hours apart".format(nice(d1), nice(d2)))

    # 3. A lighter week at least every few weeks
    by_week = {}
    for p in planned:
        if not is_recovery(p):
            by_week.setdefault(monday(p["date"]), []).append(p)
    run, prev_load = 0, None
    for i in range((max(by_week) - min(by_week)).days // 7 + 1 if by_week else 0):
        wk = min(by_week) + timedelta(weeks=i)
        rows = by_week.get(wk, [])
        load = sum(session_load(p) for p in rows)
        light = not rows or all(p["week_type"] == "lighter" for p in rows)
        if rows and light and prev_load and load > prev_load * LIGHTER_WEEK_MAX and wk in first:
            add("error", first[wk], "week of {} is marked lighter but has {:.0f}% of the load of the week before "
                "(limit {:.0f}%)".format(nice(wk), 100 * load / prev_load, 100 * LIGHTER_WEEK_MAX))
        run = 0 if light else run + 1
        if run > MAX_WEEKS_WITHOUT_LIGHTER and wk in first:
            add("error", first[wk], "week of {} is week {} in a row without a lighter week (limit {})".format(
                nice(wk), run, MAX_WEEKS_WITHOUT_LIGHTER))
        prev_load = load or prev_load

    # 4. Availability, equipment and blocked exercises
    prof = c.profile
    if not prof:
        out.append(Issue("error", "climbers/{}/profile.csv".format(c.id), "has no valid profile, so the plan cannot be checked"))
    else:
        days = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
        counts = week_counts(c, today)
        for group, most in limits(prof).items():
            in_group = {}
            for p in ahead:
                if GROUP_OF[p["session_type"]] == group:
                    in_group.setdefault(monday(p["date"]), p)
            for wk, p in sorted(in_group.items()):
                if most is not None and counts[wk][group] > most:
                    add("error", p, "week of {} has {} {} sessions; the profile allows {}".format(
                        nice(wk), counts[wk][group], group, most))
        for p in ahead:
            day = days[p["date"].weekday()]
            if not is_recovery(p) and prof["available_days"] and day not in prof["available_days"]:
                add("error", p, "{} is a {}, which is not an available day".format(nice(p["date"]), day))
            for e in c.planned_exercises(p["plan_id"], p["planned_session_id"]):
                ex = data.exercises.get(e["exercise_id"])
                f = where(p).replace("sessions.csv", "exercises.csv")
                if not ex:
                    continue
                lacking = [q for q in ex["equipment"] if q not in prof["equipment"]]
                if lacking:
                    out.append(Issue("error", f, "'{}' needs {}, which is not in the profile".format(
                        ex["name"], ", ".join(lacking)), e["_line"]))
                if e["exercise_id"] in prof["blocked_exercises"]:
                    out.append(Issue("error", f, "'{}' is blocked in the profile".format(ex["name"]), e["_line"]))

    for p in ahead:
        if is_recovery(p) and (p["effort"] > RECOVERY_MAX_EFFORT or p["finger_load"] in ("medium", "high")):
            add("error", p, "'{}' is planned as recovery but is too hard for that (at most effort {}/10 and low finger load). "
                "Give it another session_type".format(p["title"], RECOVERY_MAX_EFFORT))

    # 5. Sessions copied from week to week
    weeks = {}  # what the session contains -> {week: first session}
    for p in planned:
        if is_recovery(p) or p["week_type"] == "lighter":
            continue
        work = tuple((e["exercise_id"], e["sets"], e["reps"], e["load_kg"])
                     for e in c.planned_exercises(p["plan_id"], p["planned_session_id"])
                     if data.exercises.get(e["exercise_id"], {}).get("category") not in ("warmup", "mobility"))
        if work:
            weeks.setdefault((p["plan_id"], p["title"].strip().lower(), work), {}).setdefault(monday(p["date"]), p)
    ids = {p["planned_session_id"] for p in ahead}
    for same in weeks.values():
        late = [p for _, p in sorted(same.items())[SAME_SESSION_WEEKS:] if p["planned_session_id"] in ids]
        if late:
            add("warning", late[0], "'{}' is exactly the same in {} weeks of this plan. Ask the coach to vary or progress it".format(
                late[0]["title"], len(same)))

    # 6. Pain: which planned exercises load a sore area
    for area, why in pain_flags(c, today).items():
        hits = sorted({data.exercises[e["exercise_id"]]["name"] for p in ahead
                       for e in c.planned_exercises(p["plan_id"], p["planned_session_id"])
                       if area in data.exercises.get(e["exercise_id"], {}).get("stresses", [])})
        if hits:
            add("warning", ahead[0], "{} pain ({}). Planned exercises that load it: {}".format(area, why, ", ".join(hits)))
    return out


def pain_flags(c: Climber, today: date) -> dict:
    """Body part -> reason, from recent logs."""
    recent = sorted((s for s in c["sessions"] if s["status"] != "skipped" or s["pain"]),
                    key=lambda s: (s["date"], s["_line"] if "_line" in s else 0))
    recent = [s for s in recent if today - timedelta(days=PAIN_LOOKBACK_DAYS) <= s["date"] <= today]
    flags = {}
    for prev, cur in zip([None] + recent, recent):
        for area, score in cur["pain"].items():
            if score <= 0:
                continue
            if score >= PAIN_LIMIT:
                flags[area] = "{}/10 on {}".format(score, nice(cur["date"]))
            elif prev and prev["pain"].get(area, 0) > 0:
                flags.setdefault(area, "two sessions in a row, latest {}/10 on {}".format(score, nice(cur["date"])))
    return flags


def check_all(data: Data, today: date) -> list:
    return [i for c in data.climbers.values() for i in check_plan(data, c, today)]
