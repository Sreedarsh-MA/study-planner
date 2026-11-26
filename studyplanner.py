"""
StudyPlanner — a daily study-task generator for three tracks:
  1) Python
  2) Maths for Machine Learning
  3) Maths for NIMCET (NIT MCA Common Entrance Test)

Each day it builds a plan of DAILY_TASK_COUNT tasks (default 20) spread across the
tracks by weight. Every day advances each track's curriculum pointer, and within a
track the tasks go DEEP on the current topic (learn -> practice -> self-quiz ->
teach-back -> problem-set -> spaced revision) instead of skimming many topics.

- Pure Python standard library (sqlite3). No installs needed.
- Idempotent per day: running it repeatedly never duplicates today's plan.
- Optional true daily automation via Windows Task Scheduler (menu 8).

Interactive:            python studyplanner.py
Generate + exit (cron):  python studyplanner.py --auto
Custom count:            python studyplanner.py --generate 20
Dashboard only:          python studyplanner.py --dashboard
Today's tasks only:      python studyplanner.py --today
"""
import os
import sys
import sqlite3
import argparse
import subprocess
from datetime import datetime, date, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "studyplanner.db")

# ----------------- Configuration (edit freely) -----------------
DAILY_TASK_COUNT = 20
EST_MINUTES_PER_TASK = 20
# How the 20 daily tasks are divided across tracks (normalized automatically).
TRACK_WEIGHTS = {"python": 8, "ml_maths": 6, "nimcet_maths": 6}

TRACKS = {
    "python": {"label": "Python", "kind": "code"},
    "ml_maths": {"label": "Maths for ML", "kind": "math"},
    "nimcet_maths": {"label": "Maths for NIMCET", "kind": "math"},
}

# Ordered syllabus per track: (topic, focus). Add/extend freely — the planner loops
# back into revision rounds once a list is exhausted.
CURRICULUM = {
    "python": [
        ("Variables & data types", "int, float, str, bool; naming; assignment vs =="),
        ("Input & type casting", "input(), int(), float(), str(); validating user data"),
        ("Strings & f-strings", "indexing, slicing, methods, formatting with {}"),
        ("Lists: basics", "indexing, append, len, negative indices"),
        ("Lists: edit & slice", "remove, pop, insert, slicing s[1:4], step, reverse"),
        ("for loops & range", "iterating lists/strings, range(start,stop,step)"),
        ("while loops", "conditionals, break/continue, avoiding infinite loops"),
        ("Dictionaries", "key/value, get, items(), nested dicts"),
        ("Tuples & sets", "immutability, set ops: union/intersection/difference"),
        ("Nested conditionals", "if inside if; combining and/or/not"),
        ("Functions: basics", "def, parameters, return, scope"),
        ("Functions: arguments", "default args, *args, **kwargs, keyword args"),
        ("Modules & imports", "import, from..import, writing your own module"),
        ("File I/O", "open/read/write/with, text & CSV basics"),
        ("Error handling", "try/except/else/finally, raising errors"),
        ("List comprehensions", "[x for x in .. if ..], dict/set comprehensions"),
        ("OOP: classes & objects", "__init__, attributes, methods, self"),
        ("OOP: inheritance", "subclassing, super(), overriding"),
        ("Working with JSON", "json.load/dump, APIs returning JSON"),
        ("Mini-project: contact book", "CRUD app using dicts + file persistence"),
        ("NumPy arrays", "ndarray, shape, dtype, vectorized ops, indexing"),
        ("NumPy math & broadcasting", "dot, reshape, broadcast rules"),
        ("Pandas: Series & DataFrame", "creating, indexing, loc/iloc"),
        ("Pandas: cleaning data", "missing values, dropna/fillna, dtypes"),
        ("Pandas: group & aggregate", "groupby, agg, pivot, sorting"),
        ("Matplotlib basics", "line/bar/scatter plots, labels, saving figures"),
    ],
    "ml_maths": [
        ("Sets, logic & proof basics", "set ops, implications, contradiction/induction"),
        ("Functions & graphs", "domain/range, common functions, transformations"),
        ("Linear equations & slopes", "y=mx+c, intercepts, parallel/perpendicular"),
        ("Vectors", "components, magnitude, addition, scalar mult, unit vectors"),
        ("Dot & cross products", "dot=|a||b|cosθ, projections, cross product"),
        ("Matrix basics", "shape, add, scalar mult, transpose"),
        ("Matrix multiplication", "row·column rule, non-commutativity"),
        ("Determinants", "2x2/3x3, properties, geometric meaning"),
        ("Inverse matrices", "invertibility, A⁻¹, solving Ax=b"),
        ("Systems of equations", "Gaussian elimination, row echelon form"),
        ("Eigenvalues & eigenvectors", "characteristic equation, intuition for ML"),
        ("Vector spaces & basis", "span, linear independence, rank"),
        ("Limits", "definition, evaluating, continuity"),
        ("Derivatives: basics", "slope of tangent, power rule"),
        ("Derivative rules", "product, quotient, chain rule"),
        ("Partial derivatives", "∂/∂x, multivariable functions"),
        ("Gradients & Jacobian", "gradient vector, direction of steepest ascent"),
        ("Integrals: basics", "antiderivatives, definite integrals, area"),
        ("Probability: axioms", "sample space, events, addition/multiplication rules"),
        ("Conditional probability & Bayes", "P(A|B), Bayes theorem, priors/posteriors"),
        ("Random variables & distributions", "pmf/pdf, expectation, common distributions"),
        ("Mean, variance, std", "population vs sample, spread"),
        ("Normal & Gaussian", "bell curve, z-scores, standard normal"),
        ("Covariance & correlation", "cov matrix, Pearson r, decorrelation"),
        ("Optimization: extrema", "min/max, critical points, second derivative"),
        ("Gradient descent", "update rule, learning rate, convergence intuition"),
    ],
    "nimcet_maths": [
        ("Number system & simplification", "divisibility, HCF/LCM, BODMAS, surds"),
        ("Ratio & proportion", "ratios, proportion, partnership problems"),
        ("Percentage & averages", "% change, weighted average, mixtures"),
        ("Algebraic identities", "(a±b)², a²−b², factorization"),
        ("Quadratic equations", "roots, discriminant, sum/product of roots"),
        ("Progressions (AP & GP)", "nth term, sum to n terms, infinite GP"),
        ("Logarithms", "laws of logs, change of base, equations"),
        ("Straight lines", "slope, forms of a line, angle between lines"),
        ("Circles", "equation, centre/radius, tangents"),
        ("Trigonometric ratios", "sin/cos/tan, values, signs by quadrant"),
        ("Trigonometric identities", "Pythagorean, angle sum/double angle"),
        ("Heights & distances", "angle of elevation/depression problems"),
        ("Limits & continuity", "standard limits, evaluating"),
        ("Differentiation", "rules, implicit, higher order"),
        ("Application of derivatives", "increasing/decreasing, maxima/minima"),
        ("Integration", "standard integrals, substitution, by parts"),
        ("Area under curves", "definite integrals as area"),
        ("Vectors (NIMCET)", "addition, dot product, magnitude"),
        ("Permutation & combination", "arrangements, selections, nPr/nCr"),
        ("Probability (NIMCET)", "classical probability, dice/cards"),
        ("Statistics: central tendency", "mean, median, mode, grouped data"),
        ("Data interpretation", "tables, bar/line/pie charts, reasoning"),
    ],
}

TASK_TYPES = ["learn", "practice", "quiz", "explain", "build", "revise"]


def _type_sequence(k):
    """Task-type order for one track's daily allocation of k tasks.
    First pass = one of each distinct type (starting with 'learn'); any extra tasks
    cycle through the non-'learn' types and get a '(set N)' label to avoid dupes."""
    base = TASK_TYPES
    seq = []
    for i in range(k):
        if i < len(base):
            seq.append((base[i], None))
        else:
            j = i - len(base)
            t = base[1 + (j % (len(base) - 1))]
            seq.append((t, 2 + j // (len(base) - 1)))
    return seq


# ----------------- Database -----------------
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _today():
    return date.today().isoformat()


def init_db():
    with get_conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                day_key TEXT NOT NULL,
                track TEXT NOT NULL,
                task_type TEXT NOT NULL,
                topic TEXT NOT NULL,
                title TEXT NOT NULL,
                detail TEXT,
                est_minutes INTEGER,
                status TEXT NOT NULL DEFAULT 'pending',
                position INTEGER,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS progress (
                track TEXT PRIMARY KEY,
                next_index INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT
            );
            """
        )
        for tr in TRACKS:
            c.execute(
                "INSERT OR IGNORE INTO progress (track, next_index, updated_at) VALUES (?,?,?)",
                (tr, 0, _now()),
            )


# ----------------- Plan generation -----------------
def _allocate(count):
    """Split `count` tasks across tracks by TRACK_WEIGHTS (sums exactly to count)."""
    total_w = sum(TRACK_WEIGHTS.values())
    alloc, rem = {}, count
    for tr, w in TRACK_WEIGHTS.items():
        a = count * w // total_w
        alloc[tr] = a
        rem -= a
    for tr, _ in sorted(TRACK_WEIGHTS.items(), key=lambda x: -x[1]):
        if rem <= 0:
            break
        alloc[tr] += 1
        rem -= 1
    return alloc


def _task_text(kind, ttype, topic, focus, prev_topic):
    if kind == "code":
        return {
            "learn": (f"Learn: {topic}", f"Study '{topic}' ({focus}). Follow a tutorial/chapter, type every example yourself, and write 3 key takeaways."),
            "practice": (f"Practice: {topic}", f"Write 6-8 short programs using '{topic}'. Focus: {focus}. Run and fix them."),
            "quiz": (f"Self-quiz: {topic}", f"Write 5 questions about '{topic}', answer from memory, then verify. Score yourself /5 and re-study misses."),
            "explain": (f"Teach-back: {topic}", f"Explain '{topic}' out loud in plain words (Feynman technique). Note the gaps, then re-study them."),
            "build": (f"Mini-project: {topic}", f"Build something small end-to-end that uses '{topic}'. {focus}"),
            "revise": (f"Spaced revision: {topic}", f"Redo 2 exercises from '{prev_topic}' and 1 from '{topic}' without looking at solutions."),
        }[ttype]
    return {
        "learn": (f"Learn: {topic}", f"Study '{topic}' ({focus}). Work through the theory and 2-3 solved examples; write down the key formulas."),
        "practice": (f"Practice: {topic}", f"Solve 10 problems on '{topic}', easy -> hard. Focus: {focus}. Check every answer."),
        "quiz": (f"Self-quiz: {topic}", f"5 timed questions on '{topic}' from memory. Mark /5, then review each mistake."),
        "explain": (f"Teach-back: {topic}", f"Derive/explain the main result of '{topic}' step by step without notes."),
        "build": (f"Problem set: {topic}", f"8 past-exam-style questions on '{topic}' under a timer. {focus}"),
        "revise": (f"Spaced revision: {topic}", f"Redo 3 problems from '{prev_topic}' and 2 from '{topic}' cold."),
    }[ttype]


def tasks_for_today():
    with get_conn() as c:
        return c.execute("SELECT COUNT(*) n FROM tasks WHERE day_key = ?", (_today(),)).fetchone()["n"]


def generate_daily_plan(count=DAILY_TASK_COUNT, verbose=True):
    """Build today's study plan. Idempotent: does nothing if today already has tasks."""
    if tasks_for_today() > 0:
        if verbose:
            print(f"Plan for {_today()} already exists ({tasks_for_today()} tasks). Nothing generated.")
        return 0

    alloc = _allocate(count)
    now, today = _now(), _today()
    created = 0
    with get_conn() as c:
        pos = 0
        for tr, k in alloc.items():
            if k <= 0:
                continue
            kind = TRACKS[tr]["kind"]
            units = CURRICULUM[tr]
            row = c.execute("SELECT next_index FROM progress WHERE track = ?", (tr,)).fetchone()
            idx = row["next_index"] if row else 0
            topic, focus = units[idx % len(units)]
            prev_topic = units[(idx - 1) % len(units)][0]
            day_types = _type_sequence(k)
            # Advance the pointer by ONE new topic per day per track (depth over breadth).
            c.execute("UPDATE progress SET next_index = ?, updated_at = ? WHERE track = ?",
                      ((idx + 1) % len(units) if idx + 1 < len(units) else idx + 1, now, tr))
            for i in range(k):
                ttype, variant = day_types[i]
                title, detail = _task_text(kind, ttype, topic, focus, prev_topic)
                if variant:
                    title = f"{title} (set {variant})"
                pos += 1
                c.execute(
                    """INSERT INTO tasks
                       (day_key, track, task_type, topic, title, detail, est_minutes,
                        status, position, created_at, updated_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                    (today, tr, ttype, topic, title, detail, EST_MINUTES_PER_TASK,
                     "pending", pos, now, now),
                )
                created += 1
    if verbose:
        parts = ", ".join(f"{TRACKS[t]['label']} {n}" for t, n in alloc.items() if n)
        print(f"Generated {created} study tasks for {today} ({parts}). ~{created * EST_MINUTES_PER_TASK} min of work.")
    return created


# ----------------- Views -----------------
def _fmt_rows(rows, widths):
    def line(vals):
        return "  ".join(str(v)[:w].ljust(w) for v, w in zip(vals, widths))
    out = []
    for r in rows:
        out.append(line(r))
    return "\n".join(out)


def _streak():
    with get_conn() as c:
        rows = c.execute(
            "SELECT day_key, COUNT(*) tot, SUM(CASE WHEN status='done' THEN 1 ELSE 0 END) dn "
            "FROM tasks GROUP BY day_key"
        ).fetchall()
    complete = sorted(r["day_key"] for r in rows if r["tot"] > 0 and r["dn"] == r["tot"])
    if not complete:
        return 0
    d = date.fromisoformat(complete[-1])
    streak = 0
    today = date.today()
    # allow streak to count if last complete day is today or yesterday
    if d not in (today, today - timedelta(days=1)):
        return 0
    for k in complete[::-1]:
        if date.fromisoformat(k) == d:
            streak += 1
            d -= timedelta(days=1)
    return streak


def dashboard():
    with get_conn() as c:
        tot = c.execute("SELECT COUNT(*) n FROM tasks WHERE day_key=?", (_today(),)).fetchone()["n"]
        done = c.execute("SELECT COUNT(*) n FROM tasks WHERE day_key=? AND status='done'", (_today(),)).fetchone()["n"]
        prog = c.execute("SELECT track, next_index FROM progress").fetchall()
    pmap = {r["track"]: r["next_index"] for r in prog}
    print("\n================ STUDY DASHBOARD ================")
    print(f"  Date: {_today()}    Streak: {_streak()} day(s) fully complete")
    pct = (done / tot * 100) if tot else 0
    print(f"  Today: {done}/{tot} tasks done ({pct:.0f}%)   Remaining: {max(0, tot - done)} (~{(tot - done) * EST_MINUTES_PER_TASK} min)")
    print("\n  Track progress through syllabus:")
    for tr in TRACKS:
        units = len(CURRICULUM[tr])
        idx = pmap.get(tr, 0)
        rounds = idx // units
        cur = CURRICULUM[tr][idx % units][0]
        ppct = min(100, (idx % units) / units * 100)
        rnd = f" (round {rounds + 1})" if rounds else ""
        print(f"    {TRACKS[tr]['label']:<16} {ppct:5.1f}%{rnd}  next: {cur}")
    print("=================================================\n")


def show_today(show_all=False):
    with get_conn() as c:
        q = "SELECT id, position, track, task_type, title, status FROM tasks WHERE day_key=?"
        q += "" if show_all else " AND status != 'done'"
        rows = c.execute(q + " ORDER BY position", (_today(),)).fetchall()
    if not rows:
        print("No tasks for today (generate a plan first) — or all done!" if not show_all else "No tasks today.")
        return
    mark = {"done": "[x]", "pending": "[ ]", "skipped": "[-]"}
    data = []
    for r in rows:
        data.append((r["id"], mark.get(r["status"], "[ ]"), TRACKS[r["track"]]["label"], r["title"]))
    print()
    print(_fmt_rows(data, [4, 4, 16, 46]))
    print(f"\n{len(rows)} task(s). Complete one with: done <id>\n")


def complete_task(task_id, status="done"):
    status = status.strip().lower()
    if status not in ("done", "pending", "skipped"):
        print("Status must be done, pending, or skipped.")
        return
    with get_conn() as c:
        cur = c.execute("UPDATE tasks SET status=?, updated_at=? WHERE id=? AND day_key=?",
                        (status, _now(), int(task_id), _today()))
        if cur.rowcount == 0:
            print(f"No task #{task_id} in today's plan.")
            return
        left = c.execute("SELECT COUNT(*) n FROM tasks WHERE day_key=? AND status='pending'", (_today(),)).fetchone()["n"]
    print(f"Task #{task_id} -> {status}. {left} pending left today." + ("  🎉 Day complete!" if left == 0 and status == "done" else ""))


def reset_today():
    with get_conn() as c:
        n = c.execute("DELETE FROM tasks WHERE day_key=?", (_today(),)).rowcount
    print(f"Cleared {n} task(s) from today. Run generate to rebuild the plan.")


def add_custom_task(title, track="python"):
    if track not in TRACKS:
        print(f"Track must be one of: {', '.join(TRACKS)}")
        return
    with get_conn() as c:
        pos = c.execute("SELECT COALESCE(MAX(position),0)+1 p FROM tasks WHERE day_key=?", (_today(),)).fetchone()["p"]
        c.execute(
            """INSERT INTO tasks (day_key, track, task_type, topic, title, detail, est_minutes,
               status, position, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (_today(), track, "custom", title, title, "(custom task)", EST_MINUTES_PER_TASK,
             "pending", pos, _now(), _now()),
        )
    print(f"Added custom task to today ({TRACKS[track]['label']}): {title}")


def show_next_topics():
    with get_conn() as c:
        prog = {r["track"]: r["next_index"] for r in c.execute("SELECT track, next_index FROM progress").fetchall()}
    print("\nUp next on each track (next 3 topics):")
    for tr in TRACKS:
        units = CURRICULUM[tr]
        idx = prog.get(tr, 0)
        upcoming = [units[(idx + i) % len(units)][0] for i in range(3)]
        print(f"  {TRACKS[tr]['label']:<16} -> " + " | ".join(upcoming))
    print()


# ----------------- Windows Task Scheduler -----------------
def _task_name():
    return "StudyPlannerDaily"


def enable_autorun(hour=7, minute=0):
    if sys.platform != "win32":
        print("Auto-run via Task Scheduler is Windows-only. Elsewhere use cron: python studyplanner.py --auto")
        return
    when = f"{hour:02d}:{minute:02d}"
    cmd = ["schtasks", "/Create", "/F", "/SC", "DAILY", "/TN", _task_name(),
           "/TR", f'"{sys.executable}" "{os.path.abspath(__file__)}" --auto', "/ST", when]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0:
        print(f"Scheduled task '{_task_name()}' created — builds your plan daily at {when}.")
    else:
        print(f"schtasks failed: {res.stderr.strip() or res.stdout.strip()}")


def disable_autorun():
    if sys.platform != "win32":
        print("Windows-only.")
        return
    res = subprocess.run(["schtasks", "/Delete", "/F", "/TN", _task_name()], capture_output=True, text=True)
    print("Auto-run task removed." if res.returncode == 0 else f"Delete failed: {res.stderr.strip()}")


# ----------------- CLI -----------------
MENU = """
 ===== StudyPlanner =====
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
  0) Quit
"""


def _ask(prompt):
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        return ""


def main_cli():
    init_db()
    if tasks_for_today() == 0:
        generate_daily_plan()
    dashboard()
    show_today()

    while True:
        print(MENU)
        raw = _ask("> ")
        if not raw:
            continue
        parts = raw.split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""
        if cmd in ("0", "q", "quit", "exit"):
            print("Keep the streak alive. Goodbye!")
            break
        elif cmd in ("1", "generate", "gen"):
            n = int(arg) if arg.isdigit() else DAILY_TASK_COUNT
            generate_daily_plan(n)
            show_today()
        elif cmd in ("2", "dashboard", "dash"):
            dashboard()
        elif cmd in ("3", "today", "tasks"):
            show_today()
        elif cmd in ("4", "all"):
            show_today(show_all=True)
        elif cmd in ("5", "done", "complete"):
            tid = arg or _ask("Task id: ")
            if tid.isdigit():
                complete_task(tid, "done")
        elif cmd in ("6", "skip"):
            tid = arg or _ask("Task id: ")
            if tid.isdigit():
                complete_task(tid, "skipped")
        elif cmd in ("7", "next"):
            show_next_topics()
        elif cmd == "8":
            hh = _ask("Hour (0-23) [7]: ") or "7"
            mm = _ask("Minute (0-59) [0]: ") or "0"
            try:
                enable_autorun(int(hh), int(mm))
            except ValueError:
                print("Invalid time.")
        elif cmd == "9":
            disable_autorun()
        elif cmd in ("10", "add"):
            t = arg or _ask("Task title: ")
            if t:
                tr = _ask(f"Track ({'/'.join(TRACKS)}) [python]: ") or "python"
                add_custom_task(t, tr)
        elif cmd in ("11", "reset"):
            reset_today()
        else:
            print("Unknown option.")


def main():
    parser = argparse.ArgumentParser(description="StudyPlanner — daily study tasks")
    parser.add_argument("--auto", action="store_true", help="Generate today's plan and exit")
    parser.add_argument("--generate", type=int, metavar="N", help="Generate a plan of N tasks and exit")
    parser.add_argument("--dashboard", action="store_true", help="Print dashboard and exit")
    parser.add_argument("--today", action="store_true", help="Print today's remaining tasks and exit")
    args = parser.parse_args()

    init_db()
    if args.auto:
        generate_daily_plan()
        return
    if args.generate is not None:
        generate_daily_plan(count=args.generate)
        return
    if args.dashboard:
        dashboard()
        return
    if args.today:
        show_today()
        return
    main_cli()


if __name__ == "__main__":
    main()
