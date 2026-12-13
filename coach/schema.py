"""What every data file looks like, and how to check one.

Standard library only (Python 3.9+), so the coach can run validate.py without
installing anything.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Optional

from . import grades

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
BODY_PARTS = ("finger", "wrist", "elbow", "shoulder", "neck", "back", "hip", "knee", "ankle", "other")
FINGER_LOADS = ("none", "low", "medium", "high")
EQUIPMENT = ("gym", "hangboard", "pullup_bar", "weights", "bands", "rings", "campus_board",
             "system_board", "rope", "mat", "foam_roller", "pickup_edge", "tindeq")
CATEGORIES = ("warmup", "fingers", "power", "power_endurance", "endurance", "technique",
              "pull", "push", "core", "legs", "mobility", "prehab", "test")
SESSION_TYPES = ("boulder", "route", "mixed", "fingers", "strength", "mobility", "recovery")
# Climbing and strength each have their own weekly maximum. Recovery is free, but must be easy (see rules.py).
CLIMBING, STRENGTH, RECOVERY = "climbing", "strength", "recovery"
GROUPS = {CLIMBING: ("boulder", "route", "mixed"), STRENGTH: ("fingers", "strength"), RECOVERY: ("mobility", "recovery")}
GROUP_OF = {t: g for g, types in GROUPS.items() for t in types}
STATUSES = ("done", "partial", "skipped")
RESULTS = ("flash", "send", "repeat", "attempt")
SENDS = ("flash", "send")  # a repeat is not a new send
METRICS = ("highest_grade", "sends_at_grade", "benchmark", "sessions_per_week", "adherence", "other")
GOAL_STATUS = ("active", "achieved", "dropped")
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")

COACH, DASHBOARD = "coach", "dashboard"


@dataclass(frozen=True)
class Col:
    name: str
    type: str = "str"  # str | id | int | float | date | choice | list | pain | grade
    required: bool = False
    choices: tuple = ()
    lo: Optional[float] = None
    hi: Optional[float] = None
    old_name: str = ""  # header used by earlier versions of the app
    may_lack: bool = False  # files from earlier versions do not have this column


@dataclass(frozen=True)
class Spec:
    key: str
    path: str  # relative to data/; {c} = climber, {p} = plan block
    owner: str
    cols: tuple
    id_col: Optional[str] = None
    single_row: bool = False

    @property
    def names(self) -> list:
        return [c.name for c in self.cols]


@dataclass(frozen=True)
class Issue:
    level: str  # error | warning
    file: str
    message: str
    row: Optional[int] = None  # line number as shown in an editor

    def __str__(self) -> str:
        where = self.file + (" line {}".format(self.row) if self.row else "")
        return "{}: {}: {}".format(self.level.upper(), where, self.message)


def _id(name, required=True):
    return Col(name, "id", required)


def _choice(name, choices, required=True):
    return Col(name, "choice", required, tuple(choices))


def _num(name, lo=None, hi=None, required=False, type="float"):
    return Col(name, type, required, (), lo, hi)


_GOAL = (
    _id("goal_id"), Col("title", required=True), _choice("metric", METRICS),
    _choice("discipline", grades.DISCIPLINES, False), Col("grade", "grade"),
    Col("test_id", "id"), Col("target"), Col("created", "date", True),
    Col("deadline", "date"), _choice("status", GOAL_STATUS), Col("notes"),
)

SPECS = {s.key: s for s in (
    Spec("exercises", "shared/exercises.csv", COACH, (
        _id("exercise_id"), Col("name", required=True), _choice("category", CATEGORIES),
        _choice("finger_load", FINGER_LOADS), Col("equipment", "list", choices=EQUIPMENT),
        Col("stresses", "list", choices=BODY_PARTS), Col("instructions", required=True),
        Col("easier_id", "id"), Col("harder_id", "id")), "exercise_id"),
    Spec("benchmark_tests", "shared/benchmark_tests.csv", COACH, (
        _id("test_id"), Col("name", required=True), Col("unit", required=True),
        Col("protocol", required=True)), "test_id"),
    Spec("gyms", "shared/gyms.csv", DASHBOARD, (
        Col("gym", required=True), _choice("discipline", grades.DISCIPLINES),
        Col("colour", required=True), Col("grade_low", "grade", True),
        Col("grade_high", "grade", True))),
    Spec("profile", "climbers/{c}/profile.csv", DASHBOARD, (
        Col("name", required=True), _num("years_climbing", 0, 90),
        Col("max_climbing_per_week", "int", True, lo=1, hi=14, old_name="max_sessions_per_week"),
        Col("max_strength_per_week", "int", lo=0, hi=14, may_lack=True),  # empty = no limit
        Col("available_days", "list", choices=DAYS),
        Col("equipment", "list", choices=EQUIPMENT),
        Col("blocked_exercises", "list")), single_row=True),
    Spec("personal_goals", "climbers/{c}/personal_goals.csv", DASHBOARD, _GOAL, "goal_id"),
    Spec("coach_goals", "climbers/{c}/coach_goals.csv", COACH,
         _GOAL + (Col("linked_goal_id", "id"),), "goal_id"),
    Spec("sessions", "climbers/{c}/sessions.csv", DASHBOARD, (
        _id("session_id"), Col("date", "date", True), Col("plan_id", "id"),
        Col("planned_session_id", "id"),
        # Copied from the plan when logging, so later changes to the plan are detectable.
        Col("planned_date", "date"), _num("planned_minutes", 0, 600, type="int"),
        _num("planned_effort", 1, 10),
        _choice("status", STATUSES), _choice("session_type", SESSION_TYPES),
        _num("minutes", 0, 600, type="int"), _num("effort", 1, 10),
        _choice("finger_load", FINGER_LOADS, False), Col("pain", "pain"), Col("comment"),
        Col("source"), Col("source_id")), "session_id"),
    Spec("moves", "climbers/{c}/moves.csv", DASHBOARD, (
        _id("planned_session_id"), Col("from_date", "date", True), Col("to_date", "date", True),
        Col("moved_on", "date", True)), "planned_session_id"),
    Spec("exercise_log", "climbers/{c}/exercise_log.csv", DASHBOARD, (
        _id("log_id"), _id("session_id"), Col("planned_exercise_id", "id"), _id("exercise_id"),
        _num("sets", 0, 50, type="int"), Col("reps"), _num("load_kg", -200, 400),
        _choice("status", STATUSES), Col("comment")), "log_id"),
    Spec("climbs", "climbers/{c}/climbs.csv", DASHBOARD, (
        _id("climb_id"), Col("session_id", "id"), Col("date", "date", True),
        _choice("discipline", grades.DISCIPLINES), Col("grade", "grade", True), Col("gym"),
        Col("colour"), _choice("result", RESULTS), _num("count", 1, 200, True, "int"),
        _num("attempts", 1, 500, type="int"), Col("source"), Col("source_id")), "climb_id"),
    Spec("pyramid_entries", "climbers/{c}/pyramid_entries.csv", DASHBOARD, (
        _id("entry_id"), _id("batch_id"), Col("created", "date", True),
        _choice("kind", ("starting", "catch_up", "correction")),
        Col("period_start", "date", True), Col("period_end", "date", True),
        _choice("discipline", grades.DISCIPLINES), Col("grade", "grade", True),
        _num("count", -9999, 9999, True, "int"), Col("note")), "entry_id"),
    Spec("gaps", "climbers/{c}/gaps.csv", DASHBOARD, (
        _id("gap_id"), Col("batch_id", "id"), Col("start", "date", True), Col("end", "date", True),
        _num("sessions_per_week", 0, 14), _num("typical_minutes", 0, 600, type="int"),
        _num("typical_effort", 1, 10), Col("note")), "gap_id"),
    Spec("benchmarks", "climbers/{c}/benchmarks.csv", DASHBOARD, (
        _id("benchmark_id"), Col("date", "date", True), _id("test_id"),
        _num("value", required=True), Col("comment")), "benchmark_id"),
    Spec("projects", "climbers/{c}/projects.csv", DASHBOARD, (
        _id("project_id"), Col("name", required=True), _choice("discipline", grades.DISCIPLINES),
        Col("grade", "grade", True), Col("gym"), _choice("status", ("active", "sent", "paused", "gone")),
        Col("created", "date", True), Col("beta"), Col("photos", "list")), "project_id"),
    Spec("project_attempts", "climbers/{c}/project_attempts.csv", DASHBOARD, (
        _id("attempt_id"), _id("project_id"), Col("date", "date", True),
        _num("attempts", 1, 500, True, "int"), Col("best_result"), Col("comment")), "attempt_id"),
    Spec("plan_changes", "climbers/{c}/plan_changes.csv", COACH, (
        _id("change_id"), Col("date", "date", True), _id("plan_id"),
        Col("change", required=True), Col("reason", required=True)), "change_id"),
    Spec("plan_sessions", "climbers/{c}/plans/{p}/sessions.csv", COACH, (
        _id("planned_session_id"), Col("date", "date", True), Col("title", required=True),
        _choice("session_type", SESSION_TYPES), _num("minutes", 1, 600, True, "int"),
        _num("effort", 1, 10, True), _choice("finger_load", FINGER_LOADS),
        _choice("week_type", ("normal", "lighter")), Col("joint_id", "id"), Col("notes")),
        "planned_session_id"),
    Spec("plan_exercises", "climbers/{c}/plans/{p}/exercises.csv", COACH, (
        _id("planned_exercise_id"), _id("planned_session_id"), _num("order", 1, 99, True, "int"),
        _id("exercise_id"), _num("sets", 1, 50, True, "int"), Col("reps", required=True),
        _num("load_kg", -200, 400), _num("rest_seconds", 0, 1800, type="int"), Col("notes")),
        "planned_exercise_id"),
)}


def split_list(text: str) -> list:
    return [x.strip() for x in (text or "").split(";") if x.strip()]


def parse_pain(text: str) -> dict:
    out = {}
    for part in split_list(text):
        area, sep, score = part.partition(":")
        area = area.strip()
        if not sep or area not in BODY_PARTS:
            raise ValueError("'{}' should look like finger:3 (areas: {})".format(part, ", ".join(BODY_PARTS)))
        score = int(score)
        if not 0 <= score <= 10:
            raise ValueError("pain score {} is outside 0-10".format(score))
        out[area] = score
    return out


def format_pain(pain: dict) -> str:
    return ";".join("{}:{}".format(k, int(v)) for k, v in pain.items() if v)


def parse_value(col: Col, text: str, row: dict):
    """Turn CSV text into a value. Raises ValueError with a readable message."""
    text = (text or "").strip()
    if not text:
        if col.required:
            raise ValueError("'{}' is required".format(col.name))
        return {"list": [], "pain": {}, "str": ""}.get(col.type)
    if col.type == "id" and not ID_RE.match(text):
        raise ValueError("'{}' in '{}' is not a valid ID (letters, digits, - _ .)".format(text, col.name))
    if col.type == "date":
        try:
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", text):
                raise ValueError
            return date.fromisoformat(text)
        except ValueError:
            raise ValueError("'{}' in '{}' is not a date like 2026-01-31".format(text, col.name))
    if col.type in ("int", "float"):
        try:
            n = int(text) if col.type == "int" else float(text)
            if n != n or n in (float("inf"), float("-inf")):
                raise ValueError
        except ValueError:
            raise ValueError("'{}' in '{}' is not a {}".format(
                text, col.name, "whole number" if col.type == "int" else "number"))
        if (col.lo is not None and n < col.lo) or (col.hi is not None and n > col.hi):
            raise ValueError("{} in '{}' is outside {}-{}".format(text, col.name, col.lo, col.hi))
        return n
    if col.type == "choice" and text not in col.choices:
        raise ValueError("'{}' in '{}' must be one of: {}".format(text, col.name, ", ".join(col.choices)))
    if col.type == "list":
        items = split_list(text)
        bad = [i for i in items if col.choices and i not in col.choices]
        if bad:
            raise ValueError("'{}' in '{}' must be from: {}".format(bad[0], col.name, ", ".join(col.choices)))
        return items
    if col.type == "pain":
        return parse_pain(text)
    if col.type == "grade":
        disc = (row.get("discipline") or "").strip()
        if not grades.is_grade(disc, text):
            raise ValueError("'{}' in '{}' is not a {} grade".format(text, col.name, disc or "known"))
    return text


def _check_goal(row: dict) -> list:
    m, out = row["metric"], []
    if m in ("highest_grade", "sends_at_grade") and not row["discipline"]:
        out.append("metric '{}' needs a discipline".format(m))
    if m == "highest_grade" and not (row["discipline"] and grades.is_grade(row["discipline"], row["target"])):
        out.append("target must be a grade, e.g. 6C for a boulder or 6c for a route")
    if m == "sends_at_grade" and not row["grade"]:
        out.append("metric 'sends_at_grade' needs a grade")
    if m == "benchmark" and not row["test_id"]:
        out.append("metric 'benchmark' needs a test_id")
    if m in ("sends_at_grade", "benchmark", "sessions_per_week", "adherence"):
        try:
            float(row["target"])
        except ValueError:
            out.append("target must be a number for metric '{}'".format(m))
    if row["deadline"] and row["deadline"] < row["created"]:
        out.append("deadline is before the created date")
    return out


def _check_row(key: str, row: dict) -> list:
    if key in ("personal_goals", "coach_goals"):
        return _check_goal(row)
    if key == "pyramid_entries" and row["period_end"] < row["period_start"]:
        return ["period_end is before period_start"]
    if key == "gaps" and row["end"] < row["start"]:
        return ["end is before start"]
    if key == "gyms" and grades.index(row["discipline"], row["grade_high"]) < grades.index(
            row["discipline"], row["grade_low"]):
        return ["grade_high is below grade_low"]
    return []


def parse_csv(spec: Spec, text: str, label: str):
    """Return (valid rows, issues). Rows keep their editor line number in '_line'."""
    rows, issues, seen = [], [], set()
    reader = csv.reader(io.StringIO(text.lstrip("﻿")), strict=True)
    try:
        header = [h.strip() for h in next(reader, [])]
        renamed = {c.old_name: c.name for c in spec.cols if c.old_name}
        old_format = any(h in renamed for h in header) or any(c.may_lack and c.name not in header for c in spec.cols)
        header = [renamed.get(h, h) for h in header]
        missing = [c.name for c in spec.cols if c.name not in header and not c.may_lack]
        unknown = [h for h in header if h not in spec.names]
        if missing or unknown or len(set(header)) != len(header):
            parts = []
            if missing:
                parts.append("missing columns: " + ", ".join(missing))
            if unknown:
                parts.append("unknown columns: " + ", ".join(repr(u) for u in unknown))
            return [], [Issue("error", label, "; ".join(parts) or "a column appears twice", 1)]
        prev_line = reader.line_num
        for raw in reader:
            line, prev_line = prev_line + 1, reader.line_num
            if not any(x.strip() for x in raw):
                continue
            if len(raw) != len(header):
                issues.append(Issue("error", label, "has {} values but there are {} columns "
                                    "(put text containing commas in double quotes)".format(len(raw), len(header)), line))
                continue
            text_row, row, ok = dict(zip(header, raw)), {"_line": line, "_old_format": old_format}, True
            for col in spec.cols:
                try:
                    row[col.name] = parse_value(col, text_row.get(col.name, ""), text_row)
                except ValueError as e:
                    issues.append(Issue("error", label, str(e), line))
                    ok = False
            if not ok:
                continue
            problems = _check_row(spec.key, row)
            if spec.id_col:
                if row[spec.id_col] in seen:
                    problems.append("{} '{}' is used more than once".format(spec.id_col, row[spec.id_col]))
                seen.add(row[spec.id_col])
            issues.extend(Issue("error", label, p, line) for p in problems)
            if not problems:
                rows.append(row)
    except csv.Error as e:
        issues.append(Issue("error", label, "cannot be read as CSV: {}".format(e), reader.line_num))
    if spec.single_row and len(rows) > 1:
        issues.append(Issue("error", label, "should have exactly one row"))
    return rows, issues


def format_value(col: Col, value) -> str:
    if value is None:
        return ""
    if col.type == "list":
        return ";".join(value)
    if col.type == "pain":
        return value if isinstance(value, str) else format_pain(value)
    if col.type == "date" and isinstance(value, date):
        return value.isoformat()[:10]
    if col.type in ("int", "float"):
        return "{:g}".format(value) if col.type == "float" else str(int(value))
    return str(value).strip()


def to_csv(spec: Spec, rows: list) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(spec.names)
    for r in rows:
        w.writerow([format_value(c, r.get(c.name)) for c in spec.cols])
    return buf.getvalue()


@dataclass
class Climber:
    """Everything known about one person. Missing files are simply empty."""
    id: str
    tables: dict = field(default_factory=dict)
    plans: dict = field(default_factory=dict)  # block id -> {"sessions": [], "exercises": [], "text": str}

    def __getitem__(self, key: str) -> list:
        return self.tables.get(key, [])

    @property
    def profile(self) -> Optional[dict]:
        rows = self["profile"]
        return rows[0] if rows else None

    @property
    def name(self) -> str:
        return self.profile["name"] if self.profile else self.id

    def planned_sessions(self) -> list:
        """All planned sessions on the day they now stand: the coach's date, or where the climber moved them.

        A move only applies while the coach's date is still the one it was moved from, so a later
        date set by the coach always wins. The coach's date stays available as 'original_date'.
        """
        moved = {(m["planned_session_id"], m["from_date"]): m["to_date"] for m in self["moves"]}
        out = [dict(s, plan_id=p, original_date=s["date"], date=moved.get((s["planned_session_id"], s["date"]), s["date"]))
               for p, b in self.plans.items() for s in b["sessions"]]
        return sorted(out, key=lambda s: (s["date"], s["planned_session_id"]))

    def planned_exercises(self, plan_id: str, session_id: str) -> list:
        rows = self.plans.get(plan_id, {}).get("exercises", [])
        return sorted((e for e in rows if e["planned_session_id"] == session_id), key=lambda e: e["order"])


@dataclass
class Data:
    shared: dict
    climbers: dict
    issues: list

    @property
    def exercises(self) -> dict:
        return {e["exercise_id"]: e for e in self.shared.get("exercises", [])}

    @property
    def tests(self) -> dict:
        return {t["test_id"]: t for t in self.shared.get("benchmark_tests", [])}


def load(root: Path, read=None) -> Data:
    """Read the whole data folder. `read(spec, path, label)` may be replaced to add caching."""
    root = Path(root)

    def default_read(spec, path, label):
        try:
            return parse_csv(spec, path.read_text(encoding="utf-8"), label)
        except UnicodeDecodeError:
            return [], [Issue("error", label, "is not saved as UTF-8 text")]

    read, issues = read or default_read, []

    def table(key, **names):
        spec = SPECS[key]
        rel = spec.path.format(**names)
        if not (root / rel).is_file():
            return []
        rows, found = read(spec, root / rel, rel)
        issues.extend(found)
        return rows

    shared = {k: table(k) for k, s in SPECS.items() if s.path.startswith("shared/")}
    climbers = {}
    base = root / "climbers"
    for folder in sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith(".")) if base.is_dir() else []:
        c = Climber(folder.name)
        known = set()
        for key, spec in SPECS.items():
            if spec.path.startswith("climbers/{c}/") and "{p}" not in spec.path:
                known.add(spec.path.rsplit("/", 1)[1])
                c.tables[key] = table(key, c=c.id)
        for stray in sorted(folder.glob("*.csv")):
            if stray.name not in known:
                issues.append(Issue("warning", "climbers/{}/{}".format(c.id, stray.name), "is not a file the app knows"))
        plans = folder / "plans"
        for block in sorted(p for p in plans.iterdir() if p.is_dir() and not p.name.startswith(".")) if plans.is_dir() else []:
            rel = "climbers/{}/plans/{}".format(c.id, block.name)
            md = block / "plan.md"
            for name in ("plan.md", "sessions.csv", "exercises.csv"):
                if not (block / name).is_file():
                    issues.append(Issue("error", rel + "/" + name, "is missing"))
            c.plans[block.name] = {
                "sessions": table("plan_sessions", c=c.id, p=block.name),
                "exercises": table("plan_exercises", c=c.id, p=block.name),
                "text": md.read_text(encoding="utf-8", errors="replace") if md.is_file() else "",
            }
        climbers[c.id] = c
    data = Data(shared, climbers, issues)
    data.issues.extend(check_links(data))
    return data


def check_links(data: Data) -> list:
    """Problems that only show up when files are compared."""
    out = []

    def err(file, msg, row=None):
        out.append(Issue("error", file, msg, row))

    for e in data.shared.get("exercises", []):
        for col in ("easier_id", "harder_id"):
            if e[col] and e[col] not in data.exercises:
                err("shared/exercises.csv", "{} '{}' is not in the library".format(col, e[col]), e["_line"])

    for c in data.climbers.values():
        base = "climbers/{}/".format(c.id)
        planned, planned_ex = {}, {}
        spans = []
        for pid, block in c.plans.items():
            rel = base + "plans/" + pid
            here = {s["planned_session_id"] for s in block["sessions"]}
            levels = {}
            for e in block["exercises"]:
                line = e["_line"]
                if e["planned_session_id"] not in here:
                    err(rel + "/exercises.csv", "planned_session_id '{}' is not in sessions.csv".format(e["planned_session_id"]), line)
                ex = data.exercises.get(e["exercise_id"])
                if not ex:
                    err(rel + "/exercises.csv", "exercise_id '{}' is not in shared/exercises.csv".format(e["exercise_id"]), line)
                else:
                    sid = e["planned_session_id"]
                    levels[sid] = max(levels.get(sid, 0), FINGER_LOADS.index(ex["finger_load"]))
                if e["planned_exercise_id"] in planned_ex:
                    err(rel + "/exercises.csv", "planned_exercise_id '{}' is also used in another plan".format(e["planned_exercise_id"]), line)
                planned_ex[e["planned_exercise_id"]] = e
            for s in block["sessions"]:
                sid = s["planned_session_id"]
                if sid in planned:
                    err(rel + "/sessions.csv", "planned_session_id '{}' is also used in another plan".format(sid), s["_line"])
                planned[sid] = s
                if FINGER_LOADS.index(s["finger_load"]) < levels.get(sid, 0):
                    err(rel + "/sessions.csv", "finger_load is '{}' but its exercises reach '{}'".format(
                        s["finger_load"], FINGER_LOADS[levels[sid]]), s["_line"])
            if block["sessions"]:
                dates = [s["date"] for s in block["sessions"]]
                spans.append((min(dates), max(dates), pid))
        spans.sort()
        for a, b in zip(spans, spans[1:]):
            if b[0] <= a[1]:
                err(base + "plans/" + b[2], "overlaps in time with plan '{}'".format(a[2]))

        sessions = {s["session_id"] for s in c["sessions"]}
        standing = {p["planned_session_id"]: p["date"] for p in c.planned_sessions()}  # includes moves
        for s in c["sessions"]:
            sid = s["planned_session_id"]
            if not sid:
                continue
            p = planned.get(sid)
            if not p:
                err(base + "sessions.csv", "logged session refers to planned session '{}', which no longer exists. "
                    "Restore it in the plan".format(sid), s["_line"])
            elif (s["planned_date"], s["planned_minutes"], s["planned_effort"]) != (standing[sid], p["minutes"], p["effort"]):
                err(base + "sessions.csv", "planned session '{}' was changed after it was logged. Restore its date, "
                    "minutes and effort in the plan".format(sid), s["_line"])
        for key in ("exercise_log", "climbs"):
            for r in c[key]:
                if r["session_id"] and r["session_id"] not in sessions:
                    err(base + key + ".csv", "session_id '{}' is not in sessions.csv".format(r["session_id"]), r["_line"])
        for r in c["exercise_log"]:
            if r["exercise_id"] not in data.exercises:
                err(base + "exercise_log.csv", "exercise_id '{}' is not in shared/exercises.csv".format(r["exercise_id"]), r["_line"])
            if r["planned_exercise_id"] and r["planned_exercise_id"] not in planned_ex:
                err(base + "exercise_log.csv", "logged exercise refers to planned exercise '{}', which no longer exists. "
                    "Restore it in the plan".format(r["planned_exercise_id"]), r["_line"])
        personal = {g["goal_id"] for g in c["personal_goals"]}
        for key in ("personal_goals", "coach_goals"):
            for g in c[key]:
                if g["test_id"] and g["test_id"] not in data.tests:
                    err(base + key + ".csv", "test_id '{}' is not in shared/benchmark_tests.csv".format(g["test_id"]), g["_line"])
                if g.get("linked_goal_id") and g["linked_goal_id"] not in personal:
                    err(base + key + ".csv", "linked_goal_id '{}' is not in personal_goals.csv".format(g["linked_goal_id"]), g["_line"])
                if key == "coach_goals" and g["goal_id"] in personal:
                    err(base + key + ".csv", "goal_id '{}' is also used in personal_goals.csv".format(g["goal_id"]), g["_line"])
        for b in c["benchmarks"]:
            if b["test_id"] not in data.tests:
                err(base + "benchmarks.csv", "test_id '{}' is not in shared/benchmark_tests.csv".format(b["test_id"]), b["_line"])
        for ch in c["plan_changes"]:
            if ch["plan_id"] not in c.plans:
                err(base + "plan_changes.csv", "plan_id '{}' does not exist".format(ch["plan_id"]), ch["_line"])
        projects = {p["project_id"] for p in c["projects"]}
        for a in c["project_attempts"]:
            if a["project_id"] not in projects:
                err(base + "project_attempts.csv", "project_id '{}' is not in projects.csv".format(a["project_id"]), a["_line"])

    joint = {}
    for c in data.climbers.values():
        for s in c.planned_sessions():
            if s["joint_id"]:
                joint.setdefault(s["joint_id"], []).append((c, s))
    for jid, items in joint.items():
        files = "climbers/{}/plans/{}/sessions.csv".format(items[0][0].id, items[0][1]["plan_id"])
        if len({c.id for c, _ in items}) < 2:
            out.append(Issue("warning", files, "joint session '{}' is only in one climber's plan".format(jid), items[0][1]["_line"]))
        elif len({s["date"] for _, s in items}) > 1:
            err(files, "joint session '{}' has different dates for each climber".format(jid), items[0][1]["_line"])
        if len({c.id for c, _ in items}) != len(items):
            err(files, "joint_id '{}' is used twice by the same climber".format(jid), items[0][1]["_line"])
    return out
