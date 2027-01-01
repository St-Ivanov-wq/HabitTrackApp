"""Fill the database with 4 weeks of realistic demo data (for screenshots/demos).

Usage:  .venv/bin/python -m scripts.seed_demo            # writes data/coach.db
        COACH_DB=data/demo.db .venv/bin/python -m scripts.seed_demo
"""
import random
from datetime import date, timedelta

from app import analysis
from app.db import connect, init_db

GOOD = [
    "Went for a run this morning and felt great. Productive day at uni, finished the lab report.",
    "Had a relaxed evening with friends, laughed a lot. Grateful for them.",
    "Slept well and felt focused. I need to email my supervisor about the project.",
    "Nice walk in the park, calm and peaceful. Read 20 pages of my book.",
    "Proud of myself, I finished the assignment early. Remember to book the dentist.",
    "Gym session was awesome, energized all day. Tomorrow I'll start the presentation slides.",
]
BAD = [
    "Tired and stressed. Procrastinated most of the day and felt unproductive.",
    "Slept badly, exhausted. Skipped the gym. I should go to bed earlier.",
    "Anxious about the exam next week. I have to review chapters 3 and 4.",
    "Frustrated with the bug in my code, wasted hours. Felt a bit lonely too.",
]
MEH = [
    "Ordinary day. Lectures, some coding, dinner. Nothing special.",
    "Okay day, a bit bored in the afternoon. Need to buy groceries.",
]


def main():
    init_db()
    rng = random.Random(42)
    today = date.today()
    with connect() as conn:
        for t in ("entries", "habit_checks", "habits", "todos", "focus_sessions", "insights"):
            conn.execute(f"DELETE FROM {t}")
        habits = [("Exercise", "🏃"), ("Read 10 pages", "📚"), ("Sleep by 23:30", "😴"), ("Drink 2L water", "💧")]
        ids = [conn.execute("INSERT INTO habits (name, emoji) VALUES (?, ?)", h).lastrowid for h in habits]

        for i in range(27, -1, -1):
            d = today - timedelta(days=i)
            exercised = rng.random() < (0.75 if i < 10 else 0.45)
            slept = rng.random() < 0.6
            if exercised:
                conn.execute("INSERT INTO habit_checks VALUES (?, ?)", (ids[0], d.isoformat()))
            if rng.random() < 0.7:
                conn.execute("INSERT INTO habit_checks VALUES (?, ?)", (ids[1], d.isoformat()))
            if slept:
                conn.execute("INSERT INTO habit_checks VALUES (?, ?)", (ids[2], d.isoformat()))
            if rng.random() < 0.5:
                conn.execute("INSERT INTO habit_checks VALUES (?, ?)", (ids[3], d.isoformat()))
            if i > 0 and rng.random() < 0.15:
                continue  # skipped journaling that day
            mood_bias = (exercised + slept) / 2
            pool = GOOD if rng.random() < mood_bias else (BAD if rng.random() < 0.6 else MEH)
            text = rng.choice(pool)
            score, label = analysis.score_mood(text)
            conn.execute("INSERT INTO entries (date, content, mood_score, mood_label) VALUES (?, ?, ?, ?)",
                         (d.isoformat(), text, score, label))
            if rng.random() < 0.5:
                conn.execute("INSERT INTO focus_sessions (date, minutes, label) VALUES (?, ?, ?)",
                             (d.isoformat(), rng.choice([25, 25, 50]), "Study"))

        todos = [("Finish database coursework", 1, 2), ("Email supervisor about project", 1, 0),
                 ("Buy groceries", 2, None), ("Book dentist appointment", 3, 5), ("Update CV", 2, 7)]
        for text, prio, due in todos:
            conn.execute("INSERT INTO todos (text, priority, due) VALUES (?, ?, ?)",
                         (text, prio, (today + timedelta(days=due)).isoformat() if due is not None else None))
        conn.execute("INSERT INTO todos (text, done, done_at) VALUES ('Submit lab report', 1, datetime('now'))")
    print("Demo data written.")


if __name__ == "__main__":
    main()
