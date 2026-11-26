# study-planner

A terminal study planner that builds a daily task list across three tracks and keeps a per-track syllabus pointer so you move forward every day.

```
1) Generate today's plan (20 tasks)
2) Dashboard
3) Today's remaining tasks
4) Today's ALL tasks
5) Done <id>      (mark a task complete)
6) Skip <id>
7) Up-next topics per track
8) Enable daily auto-run (Task Scheduler)
9) Disable daily auto-run
10) Add a custom task
11) Reset today's plan
```

## Why it works this way

Most "study plan" tools spread you across many topics and you never go deep. This one gives each track one new topic per day and spends the day's slots on that topic in order: learn, practice, quiz, teach-back, problem set, spaced revision. When a syllabus list runs out it loops back, so the same topics come up again for revision instead of disappearing.

Tracks and weights live at the top of `studyplanner.py`, so the split is one line to change:

```python
DAILY_TASK_COUNT = 20
TRACK_WEIGHTS = {"python": 8, "ml_maths": 6, "nimcet_maths": 6}
```

## Run

```bash
python studyplanner.py              # interactive menu
python studyplanner.py --auto       # generate today's plan and exit (for cron)
python studyplanner.py --generate 10
python studyplanner.py --dashboard
python studyplanner.py --today
```

Python 3.8+ and the standard library only — state lives in `studyplanner.db` (SQLite) next to the script.

## Notes

- Generating is idempotent per day: running it twice does not duplicate tasks. Use menu 11 to wipe the day and rebuild.
- Streak counts consecutive days where every task was marked done.
- Auto-run on Windows uses `schtasks`; on Linux/macOS point cron at `--auto`.
