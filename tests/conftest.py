import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from coach import schema
from coach.store import Store

TODAY = date(2026, 3, 4)  # a Wednesday

PROFILE = dict(years_climbing=3, max_climbing_per_week=4, max_strength_per_week=None, available_days=[],
               equipment=["gym", "hangboard", "pullup_bar"], blocked_exercises=[])


def day(n):
    return TODAY + timedelta(days=n)


class Kit:
    """Builds a data folder the way the dashboard and the coach would."""

    def __init__(self, root):
        self.store = Store(root)
        self.store.ensure()
        self.n = 0

    def climber(self, name="Ann", **kw):
        return self.store.create_climber(name, dict(PROFILE, **kw))

    def plan(self, c, rows, exercises=(), pid="block-1"):
        """rows: dicts with at least planned_session_id and date."""
        base = dict(title="Session", session_type="boulder", minutes=60, effort=5,
                    finger_load="low", week_type="normal")
        folder = self.store.root / "climbers" / c / "plans" / pid
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "plan.md").write_text("# Block\n\nWhy we do this.\n")
        (folder / "sessions.csv").write_text(schema.to_csv(schema.SPECS["plan_sessions"], [dict(base, **r) for r in rows]))
        ex = [dict(dict(planned_exercise_id=f"{pid}-x{i}", order=1, sets=3, reps="5"), **e) for i, e in enumerate(exercises)]
        (folder / "exercises.csv").write_text(schema.to_csv(schema.SPECS["plan_exercises"], ex))

    def log(self, c, d, minutes=60, effort=5, **kw):
        self.n += 1
        row = dict(session_id=f"s{self.n}", date=d, status="done", session_type="boulder",
                   minutes=minutes, effort=effort, pain={}, **kw)
        self.store.append("sessions", [row], c)
        return row

    def send(self, c, d, grade, count=1, result="send", discipline="boulder", **kw):
        self.n += 1
        self.store.append("climbs", [dict(climb_id=f"c{self.n}", date=d, discipline=discipline,
                                          grade=grade, result=result, count=count, **kw)], c)

    def load(self):
        return self.store.load()


@pytest.fixture
def kit(tmp_path):
    return Kit(tmp_path / "data")
