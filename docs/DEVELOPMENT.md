# Development notes

## Layout

| Path | What it does |
|---|---|
| `coach/schema.py` | Definition of every data file, parsing, and checks between files |
| `coach/rules.py` | Load and injury safeguards. All limits are constants at the top |
| `coach/grades.py` | Grade ladders and gym colours |
| `coach/store.py` | Safe reading and writing for the dashboard |
| `coach/moves.py` | Moving planned sessions to other days |
| `coach/history.py` | Pyramid totals, catch-up entries, import overlaps |
| `coach/metrics.py` | Series and goal progress for charts |
| `coach/toplogger.py` | Optional TopLogger import |
| `docs/TRAINING_GUIDE.md` | How the coach builds plans. Its exercise IDs are checked by a test |
| `app/` | Streamlit screens; each has one `render(ctx)` |
| `validate.py` | Command-line check, used by the coach |

`schema.py`, `rules.py`, `grades.py` and `validate.py` must run on Python 3.9 with the standard library only, because the coach may run them outside the project environment.

## Design rules

- **One writer per file.** `Spec.owner` says who. `Store` refuses to write coach files.
- **Nothing is half saved.** `Store.update_many` checks every change before writing, and each file is replaced in one step. It refuses to touch a file that contains errors.
- **Unknown is not zero.** Weeks without logs, or with sessions lacking minutes or effort, have no load. Keep it that way in new calculations.
- **Moves are applied, not written into the plan.** `moves.csv` belongs to the dashboard. Always read planned dates through `Climber.planned_sessions()`, which applies moves; `plans[...]["sessions"]` holds the coach's dates.
- **Session groups** (`GROUPS` in `schema.py`) decide which weekly maximum applies. Recovery is left out of load, maximums and available days.
- **Older files keep working.** `Col.old_name` and `Col.may_lack` let the app read files from earlier versions; they are upgraded on the next save.
- **Logged plan sessions are frozen.** Logs copy the planned date, minutes and effort, so `check_links` can detect later changes.
- **Benchmark tests in a plan** are library exercises named `test-<test_id>`. One exercise can cover `<test_id>-left` and `-right` (`metrics.tests_in`). Results entered with a session have the ID `<session_id>-<test_id>`, so they change and disappear with it.
- **Weights and Tindeq pickups come in pairs** with the same dose; a test compares them.
- **Pyramid corrections are separate rows** with a `batch_id`, so logs stay untouched and any change can be undone. An entry counts in a period when its end date falls inside it.
- Charts: colours come from one fixed set in `app/charts.py`. Goal lines are solid for personal and dashed for coach goals.

## Working on it

```bash
uv sync
uv run pytest
uv run python tests/make_sample.py /tmp/climbing-demo
CLIMBING_COACH_DATA=/tmp/climbing-demo uv run streamlit run app/main.py
```

`CLIMBING_COACH_TODAY=2026-03-04` fixes the date, for screenshots. Never commit anything from `data/`; a test checks this.

## TopLogger

There is no official export. `toplogger.py` sends two read-only requests to `app.toplogger.nu/graphql`, the address the web app uses. Result codes, taken from that web app in December 2026: 0 try, 1 top, 2 flash, 3 onsight. Grades are numbers: 600 is 6a, 617 is 6a+, 633 is 6b. If the answer looks different, nothing is imported. The login token is kept in memory for the request only.
