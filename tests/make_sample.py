"""Builds an invented data folder for trying the app and for README screenshots.

    uv run python tests/make_sample.py /some/empty/folder
Then start the app with CLIMBING_COACH_DATA set to that folder.
"""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from coach import grades, schema
from coach.rules import monday
from coach.store import Store


def build(root: Path, today: date) -> None:
    root = Path(root)
    if root.exists() and any(root.iterdir()):
        raise SystemExit(f"{root} is not empty; choose another folder.")
    rnd, store = random.Random(7), Store(root)
    store.ensure()
    store.update("gyms", lambda _: [dict(gym="Sample Hall", discipline="boulder", colour=c, grade_low=a, grade_high=b)
                                    for c, a, b in (("green", "4+", "5+"), ("blue", "6A", "6A+"), ("red", "6B", "6C"), ("black", "6C+", "7A+"))])
    gear = ["gym", "hangboard", "pullup_bar", "bands", "mat", "rope"]
    mon = monday(today)
    for who, top in (("Alex", 12), ("Sam", 9)):
        c = store.create_climber(who, dict(years_climbing=4 if who == "Alex" else 2, max_climbing_per_week=3, max_strength_per_week=2, available_days=[], equipment=gear, blocked_exercises=[]))
        store.save_profile_text(c, "Sore ring finger two years ago, fully recovered. Enjoys slabs, avoids steep climbing.")
        lad = grades.FONT
        day = lambda w, d: mon + timedelta(weeks=w, days=d)
        # Plan: 2 weeks behind us, 3 ahead
        easy = [("Quiet feet and easy volume", ("silent-feet", 4, "1 problem"), ("volume-boulder", 1, "12 problems")),
                ("Flash circuit", ("read-and-plan", 3, "1 problem"), ("flash-circuit", 1, "10 problems")),
                ("Slab and foot swaps", ("precise-feet", 1, "10 min"), ("style-slab", 6, "3 goes")),
                ("Repeat and refine", ("hips-close", 1, "10 min"), ("repeat-refine", 3, "3 goes")),
                ("Open climbing", ("pace-breathe", 1, "10 min"), ("open-climbing", 1, "50 min"))]
        hard = [("Limit moves together: slopers", ("style-slopers", 5, "3 goes")), ("Strength triples together", ("strength-triples", 6, "3 problems")),
                ("Steep day together", ("hooks", 1, "10 min"), ("style-steep", 5, "3 goes")), ("Project together", ("project-sections", 2, "4 goes")),
                ("Project together: link it", ("project-sections", 2, "5 goes"))]
        fingers = [[("test-pullups-max", 1, "max"), ("test-bent-arm-hang", 1, "max")], [("hang-repeaters", 3, "6 x 7 s"), ("pullup", 3, "5"), ("plank", 3, "40 s")],
                   [("hang-repeaters", 3, "6 x 7 s"), ("pullup", 3, "6"), ("dead-bug", 3, "8 per side")], [("hang-repeaters", 2, "6 x 7 s"), ("pullup", 2, "5")],
                   [("hang-repeaters", 4, "6 x 7 s"), ("pullup", 4, "5"), ("hollow-hold", 3, "30 s")]]
        ps, px, n = [], [], 0
        for w in range(-2, 3):
            light = w == 1
            for d, title, kind, mins, eff, finger, joint, exs in (
                    (0, *easy[w + 2][:1], "boulder", 75, 5, "medium", "", [("warmup-climbing", 1, "15 min"), *easy[w + 2][1:]]),
                    (2, "Baseline tests" if w == -2 else "Finger strength", "fingers", 60, 7, "high", "", [("warmup-fingers", 1, "8 min"), *fingers[w + 2]]),
                    (5, *hard[w + 2][:1], "boulder", 90, 7, "high", "together", [("warmup-climbing", 1, "20 min"), *hard[w + 2][1:], ("cooldown", 1, "8 min")]),
                    (6, "Yoga: shoulders" if w % 2 else "Yoga: hips", "mobility", 40, 2, "none", "", [("yoga-shoulders" if w % 2 else "yoga-hips", 2, "15 min")])):
                sid = f"{c}-w{w + 3}-{n}"
                n += 1
                ps.append(dict(planned_session_id=sid, date=day(w, d), title=title, session_type=kind, minutes=45 if light and eff > 2 else mins, effort=eff - 1 if light and eff > 2 else eff,
                               finger_load=finger, week_type="lighter" if light else "normal",
                               joint_id=f"j{w + 3}" if joint else "", notes="Short rests are fine today; keep it playful." if d == 0 else ""))
                for o, (ex, sets, reps) in enumerate(exs, 1):
                    px.append(dict(planned_exercise_id=f"{sid}-x{o}", planned_session_id=sid, order=o, exercise_id=ex, sets=sets, reps=reps, rest_seconds=180 if ex == "hang-repeaters" else None,
                                   notes="Stop if your ring finger feels warm or sharp." if ex == "hang-repeaters" else ""))
        f = root / "climbers" / c / "plans" / "strength-base"
        f.mkdir(parents=True)
        (f / "plan.md").write_text("## Building a strength base\n\nYou climb well on technique but lose power on steep ground. This block keeps your climbing volume and adds one finger session a week.\n\n"
                                   "- **Week 4 is lighter** so your fingers can adapt.\n- Saturday is your joint session.\n- We retest pull-ups at the end.\n")
        (f / "sessions.csv").write_text(schema.to_csv(schema.SPECS["plan_sessions"], ps))
        (f / "exercises.csv").write_text(schema.to_csv(schema.SPECS["plan_exercises"], px))
        # Logs: 26 weeks, with two weeks nobody logged
        sessions, climbs, k = [], [], 0
        for w in range(-26, 1):
            if w in (-12, -11):
                continue
            plan_rows = [p for p in ps if p["date"] >= day(w, 0) and p["date"] < day(w + 1, 0)]
            for i, d in enumerate((0, 2, 5)):
                when = day(w, d)
                if when >= today or (rnd.random() < 0.18 and w < -2):
                    continue
                p = plan_rows[i] if plan_rows else None
                k += 1
                st = "done" if not p or i != 1 or w != -2 else "partial"
                row = dict(session_id=f"{c}-s{k}", date=when, status=st, session_type=p["session_type"] if p else "route" if i == 0 and w % 2 else "boulder", minutes=rnd.choice([60, 75, 90]), effort=rnd.choice([5, 6, 7]),
                           finger_load=p["finger_load"] if p else "medium", pain={"finger": 2} if w == -1 and i > 0 else {"elbow": 3} if w == -18 else {},
                           comment="Ring finger a bit stiff on the last set." if w == -1 and i == 1 else "Felt strong, good session." if rnd.random() < .3 else "")
                if p:
                    row.update(plan_id="strength-base", planned_session_id=p["planned_session_id"], planned_date=p["date"], planned_minutes=p["minutes"], planned_effort=p["effort"])
                sessions.append(row)
                if row["session_type"] == "boulder":
                    level = top - 4 + (w + 26) / 9
                    for off, cnt in ((-3, 4), (-2, 3), (-1, 2), (0, 1 if rnd.random() < .5 else 0)):
                        if cnt:
                            climbs.append(dict(climb_id=f"{c}-c{len(climbs)}", session_id=row["session_id"], date=when, discipline="boulder", grade=lad[int(level + off)], gym="Sample Hall",
                                               result="flash" if off < -1 else "send", count=rnd.randint(1, cnt)))
                if row["session_type"] == "route":
                    best = grades.FRENCH.index("6b" if who == "Alex" else "6a") + (w + 26) // 9
                    for off, cnt in ((-3, 2), (-2, 2), (-1, 1), (0, w % 3 == 0)):
                        if cnt:
                            climbs.append(dict(climb_id=f"{c}-c{len(climbs)}", session_id=row["session_id"], date=when, discipline="route", grade=grades.FRENCH[best + off], gym="Sample Hall",
                                               result="flash" if off < -1 else "send", count=int(cnt)))
        for key, rows in (("sessions", sessions), ("climbs", climbs)):
            store.update(key, lambda _, rows=rows: rows, c)
        a, b = day(-52, 0), day(-26, -1)
        store.update("pyramid_entries", lambda _: [dict(entry_id=f"{c}-e{i}", batch_id="start", created=b, kind="starting", period_start=a, period_end=b, discipline="boulder", grade=lad[g], count=x)
                                                   for i, (g, x) in enumerate(((top - 7, 40), (top - 6, 31), (top - 5, 14), (top - 4, 5)))]
                     + [dict(entry_id=f"{c}-r{i}", batch_id="start-routes", created=b, kind="starting", period_start=a, period_end=b, discipline="route", grade=g, count=x)
                        for i, (g, x) in enumerate((("5b", 12), ("5c", 15), ("5c+", 9), ("6a", 6)))], c)
        results = (("pullups-max", (5, 6, 8, 8)), ("max-hang-20mm", (4, 6, 7.5, 10)))
        store.update("benchmarks", lambda _: [dict(benchmark_id=f"{c}-{t}-{i}", date=day(-24 + 6 * i, 1), test_id=t, value=x)
                                              for t, xs in results for i, x in enumerate(xs)], c)
        wed = next(p for p in ps if p["date"] == day(1, 2))  # one session the climber moved
        store.update("moves", lambda _: [dict(planned_session_id=wed["planned_session_id"], from_date=wed["date"], to_date=day(1, 3), moved_on=today)], c)
        goal = dict(created=day(-20, 0), deadline=day(16, 0), status="active")
        store.update("personal_goals", lambda _: [dict(goal, goal_id=f"{c}-g1", title=f"Climb my first {lad[top]} boulder", metric="highest_grade", discipline="boulder", target=lad[top], notes="I have wanted this all year."),
                                                  dict(goal, goal_id=f"{c}-g2", title="Train three times a week", metric="sessions_per_week", target="3"),
                                                  dict(goal, goal_id=f"{c}-g3", title="Toprope 6c", metric="highest_grade", discipline="route", target="6c")], c)
        coach = [dict(goal, goal_id=f"{c}-k1", linked_goal_id=f"{c}-g1", title=f"Build a base: forty {lad[top - 2]} sends", metric="sends_at_grade", discipline="boulder", grade=lad[top - 2], target="40"),
                 dict(goal, goal_id=f"{c}-k2", linked_goal_id=f"{c}-g1", title=f"First {lad[top - 1]}", metric="highest_grade", discipline="boulder", target=lad[top - 1], deadline=day(6, 0)),
                 dict(goal, goal_id=f"{c}-k3", linked_goal_id=f"{c}-g1", title="Ten clean pull-ups", metric="benchmark", test_id="pullups-max", target="10", deadline=day(10, 0))]
        folder = root / "climbers" / c
        (folder / "coach_goals.csv").write_text(schema.to_csv(schema.SPECS["coach_goals"], coach))
        (folder / "plan_changes.csv").write_text(schema.to_csv(schema.SPECS["plan_changes"], [dict(change_id="ch1", date=day(-1, 6), plan_id="strength-base",
                                                 change="Repeaters stay at 3 sets instead of going to 4.", reason="You noted a stiff ring finger twice last week.")]))
        (folder / "reviews").mkdir()
        wk = day(-1, 0).isocalendar()
        (folder / "reviews" / f"{wk.year}-W{wk.week:02d}.md").write_text("**Week in short:** all three sessions done, with good technique work on Monday.\n\n"
                                                                        "You wrote that your ring finger felt stiff on the last set. That is mild, but it came back on Saturday, so we keep the hangs at three sets and watch it.\n\n"
                                                                        "**Next week:** same structure. Tell me how the finger feels after Wednesday.\n")
        store.update("projects", lambda _: [dict(project_id=f"{c}-j1", name="Blue slopers in the cave", discipline="boulder", grade=lad[top - 1], gym="Sample Hall", status="active", created=day(-3, 0),
                                                 beta="Left heel high before the big move. Keep hips close.", photos=[])], c)
        store.update("project_attempts", lambda _: [dict(attempt_id=f"{c}-t{i}", project_id=f"{c}-j1", date=day(-3 + i, 5), attempts=x, best_result=r) for i, (x, r) in enumerate(((6, "Fell at move 4"), (8, "Fell at move 6"), (5, "Fell at the top")))], c)


if __name__ == "__main__":
    build(Path(sys.argv[1]), date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else date.today())
