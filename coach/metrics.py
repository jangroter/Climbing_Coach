"""Progress numbers for charts and goals."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from . import grades
from .rules import is_recovery, monday, nice, weekly_load
from .schema import SENDS, Climber

TREND_MIN_POINTS, TREND_MIN_DAYS = 4, 28


def weeks(start: date, end: date) -> list:
    out, w = [], monday(start)
    while w <= end:
        out.append(w)
        w += timedelta(weeks=1)
    return out


def sessions_per_week(c: Climber) -> dict:
    """Climbing and strength sessions done per week. Recovery is left out."""
    out = {}
    for s in c["sessions"]:
        if is_recovery(s):
            continue
        wk = monday(s["date"])
        out[wk] = out.get(wk, 0) + (s["status"] != "skipped")
    return out


def load_per_week(c: Climber) -> dict:
    return weekly_load(c["sessions"])


def adherence(c: Climber, today: date) -> dict:
    """Week -> counts of done/partial/skipped/not_logged planned sessions, up to yesterday (or logged)."""
    logs = {s["planned_session_id"]: s["status"] for s in c["sessions"] if s["planned_session_id"]}
    out = {}
    for p in c.planned_sessions():
        st = logs.get(p["planned_session_id"])
        if not st and p["date"] >= today:
            continue
        row = out.setdefault(monday(p["date"]), dict(done=0, partial=0, skipped=0, not_logged=0))
        row[st or "not_logged"] += 1
    return out


def adherence_pct(row: dict):
    """Share completed of what was logged; partial counts half. None if nothing was logged."""
    known = row["done"] + row["partial"] + row["skipped"]
    return 100 * (row["done"] + row["partial"] / 2) / known if known else None


def month_best(c: Climber, discipline: str) -> list:
    """[(date of the send, ladder index)], the hardest new send per calendar month."""
    best = {}
    for r in c["climbs"]:
        if r["discipline"] == discipline and r["result"] in SENDS:
            k, i = (r["date"].year, r["date"].month), grades.index(discipline, r["grade"])
            if k not in best or i > best[k][1]:
                best[k] = (r["date"], i)
    return sorted(best.values())


def period_best(c: Climber, discipline: str) -> list:
    """[(start, end, ladder index)] for hand-entered totals; exact dates are unknown."""
    best = {}
    for e in c["pyramid_entries"]:
        if e["discipline"] == discipline and e["count"] > 0:
            k = (e["period_start"], e["period_end"])
            best[k] = max(best.get(k, -1), grades.index(discipline, e["grade"]))
    return sorted((a, b, i) for (a, b), i in best.items())


def sends_since(c: Climber, discipline: str, grade: str, start: date) -> list:
    """Running count of new sends at exactly this grade: [(date, total)]."""
    add = {}
    for r in c["climbs"]:
        if (r["discipline"], r["grade"]) == (discipline, grade) and r["result"] in SENDS and r["date"] >= start:
            add[r["date"]] = add.get(r["date"], 0) + r["count"]
    for e in c["pyramid_entries"]:
        if (e["discipline"], e["grade"]) == (discipline, grade) and e["period_start"] >= start:
            add[e["period_end"]] = add.get(e["period_end"], 0) + e["count"]
    out, n = [(start, 0)], 0
    for d in sorted(add):
        n += add[d]
        out.append((d, max(n, 0)))
    return out


TEST_PREFIX = "test-"


def tests_in(exercise_id: str, tests: dict) -> list:
    """Benchmark tests that a library exercise stands for: test-pickup-7s covers pickup-7s-left and -right."""
    if not exercise_id.startswith(TEST_PREFIX):
        return []
    name = exercise_id[len(TEST_PREFIX):]
    return [t for t in (name, name + "-left", name + "-right") if t in tests]


def result_id(session_id: str, test_id: str) -> str:
    """Results entered with a session carry its id, so they change and disappear together."""
    return "{}-{}".format(session_id, test_id)


def session_results(c: Climber, session_id: str) -> dict:
    return {b["test_id"]: b for b in c["benchmarks"] if b["benchmark_id"] == result_id(session_id, b["test_id"])}


def benchmark_series(c: Climber, test_id: str) -> list:
    return sorted(((b["date"], b["value"]) for b in c["benchmarks"] if b["test_id"] == test_id), key=lambda x: x[0])


def linear_trend(points: list):
    """(slope per day, intercept at points[0]), or None when there is too little data."""
    if len(points) < TREND_MIN_POINTS or (points[-1][0] - points[0][0]).days < TREND_MIN_DAYS:
        return None
    xs = [(d - points[0][0]).days for d, _ in points]
    ys = [float(v) for _, v in points]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    var = sum((x - mx) ** 2 for x in xs)
    if not var:
        return None
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / var
    return slope, my - slope * mx


@dataclass
class GoalView:
    """One goal, ready to draw. `target` is numeric (ladder index for grades)."""
    goal: dict
    owner: str  # personal | coach
    target: float | None = None
    target_label: str = ""
    current: float | None = None
    current_label: str = "No data yet"
    reached: bool = False
    points: list = field(default_factory=list)

    @property
    def label(self) -> str:
        return f"{self.owner.capitalize()} goal: {self.target_label}"


def _num(x) -> str:
    return f"{x:g}"


def goal_view(c: Climber, goal: dict, owner: str, tests: dict, today: date) -> GoalView:
    v, m, disc = GoalView(goal, owner), goal["metric"], goal["discipline"]
    if m == "other":
        v.current_label = ""
        return v
    if m == "highest_grade":
        v.target, v.target_label = grades.index(disc, goal["target"]), goal["target"]
        v.points = month_best(c, disc)
        everything = [i for _, i in v.points] + [i for _, _, i in period_best(c, disc)]
        if everything:
            v.current = max(everything)
            v.current_label = grades.ladder(disc)[v.current]
    else:
        v.target = float(goal["target"])
        if m == "sends_at_grade":
            v.target_label = f"{_num(v.target)} x {goal['grade']}"
            v.points = sends_since(c, disc, goal["grade"], goal["created"])
            v.current = v.points[-1][1]
            v.current_label = f"{_num(v.current)} since {nice(goal['created'])}"
        elif m == "benchmark":
            test = tests.get(goal["test_id"], {"unit": "", "name": goal["test_id"]})
            v.target_label = f"{_num(v.target)} {test['unit']}"
            v.points = benchmark_series(c, goal["test_id"])
            if v.points:
                v.current = v.points[-1][1]
                v.current_label = f"{_num(v.current)} {test['unit']} on {nice(v.points[-1][0])}"
        else:
            this_week = monday(today)
            if m == "sessions_per_week":
                series = {w: n for w, n in sessions_per_week(c).items() if w < this_week}
                unit = " sessions a week"
            else:
                series = {w: adherence_pct(r) for w, r in adherence(c, today).items() if w < this_week}
                series = {w: p for w, p in series.items() if p is not None}
                unit = "%"
            v.target_label = _num(v.target) + unit
            v.points = sorted(series.items())
            recent = [y for w, y in v.points if w >= this_week - timedelta(weeks=4)]
            if recent:
                v.current = sum(recent) / len(recent)
                v.current_label = f"{v.current:.1f}".rstrip("0").rstrip(".") + unit + ", average of the last 4 weeks"
    v.reached = v.current is not None and v.current >= v.target
    return v


def goal_views(c: Climber, tests: dict, today: date, status: str | None = "active") -> list:
    return [goal_view(c, g, owner, tests, today)
            for key, owner in (("personal_goals", "personal"), ("coach_goals", "coach"))
            for g in c[key] if status in (None, g["status"])]
