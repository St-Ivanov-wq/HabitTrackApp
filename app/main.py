"""Smart Habit & Journal Coach: FastAPI backend + static single-page frontend."""
from __future__ import annotations

import json
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import analysis, coach, daily
from .db import connect, init_db, rows

STATIC = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Smart Habit & Journal Coach", description="Created by Stilyan Ivanov", lifespan=lifespan)


def today() -> date:
    return date.today()


# --- Models -----------------------------------------------------------------

class EntryIn(BaseModel):
    content: str = Field(min_length=1, max_length=20000)
    date: str | None = None  # YYYY-MM-DD, defaults to today


class HabitIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    emoji: str = Field(default="✅", max_length=8)


class ToggleIn(BaseModel):
    date: str | None = None


class TodoIn(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    priority: int = Field(default=2, ge=1, le=3)
    due: str | None = None
    source: str = "manual"


class TodoPatch(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=300)
    done: bool | None = None
    priority: int | None = Field(default=None, ge=1, le=3)
    due: str | None = None


class FocusIn(BaseModel):
    minutes: int = Field(ge=1, le=240)
    label: str | None = Field(default=None, max_length=120)


def valid_date(value: str | None) -> str:
    if not value:
        return today().isoformat()
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise HTTPException(422, "date must be YYYY-MM-DD")


# --- Helpers ----------------------------------------------------------------

def load_entries(days: int | None = None) -> list[dict]:
    with connect() as conn:
        if days:
            since = (today() - timedelta(days=days - 1)).isoformat()
            cur = conn.execute("SELECT * FROM entries WHERE date >= ? ORDER BY date, id", (since,))
        else:
            cur = conn.execute("SELECT * FROM entries ORDER BY date, id")
        return rows(cur)


def habit_stats() -> list[dict]:
    entries = load_entries(90)
    mood_by_day = analysis.daily_mood(entries)
    with connect() as conn:
        habits = rows(conn.execute("SELECT * FROM habits WHERE archived = 0 ORDER BY id"))
        for h in habits:
            dates = [r["date"] for r in conn.execute(
                "SELECT date FROM habit_checks WHERE habit_id = ? ORDER BY date", (h["id"],))]
            h["stats"] = analysis.streaks(dates, today())
            h["mood_link"] = analysis.habit_mood_link(dates, mood_by_day)
            last14 = {(today() - timedelta(days=i)).isoformat() for i in range(14)}
            h["recent"] = sorted(d for d in dates if d in last14)
    return habits


# --- Today / daily content --------------------------------------------------

@app.get("/api/today")
def get_today():
    t = today().isoformat()
    with connect() as conn:
        todos = rows(conn.execute(
            "SELECT * FROM todos WHERE done = 0 ORDER BY priority, COALESCE(due, '9999'), id LIMIT 5"))
        entry_today = conn.execute("SELECT COUNT(*) FROM entries WHERE date = ?", (t,)).fetchone()[0]
        focus = conn.execute("SELECT COALESCE(SUM(minutes), 0) FROM focus_sessions WHERE date = ?",
                             (t,)).fetchone()[0]
    return {
        **daily.daily_bundle(today()),
        "habits": habit_stats(),
        "top_todos": todos,
        "journaled_today": entry_today > 0,
        "focus_minutes_today": focus,
        "ai_enabled": coach.ai_configured(),
    }


# --- Journal ----------------------------------------------------------------

@app.get("/api/entries")
def list_entries(days: int | None = None):
    return list(reversed(load_entries(days)))


@app.post("/api/entries", status_code=201)
def create_entry(body: EntryIn):
    d = valid_date(body.date)
    score, label = analysis.score_mood(body.content)
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO entries (date, content, mood_score, mood_label) VALUES (?, ?, ?, ?)",
            (d, body.content.strip(), score, label))
        entry = dict(conn.execute("SELECT * FROM entries WHERE id = ?", (cur.lastrowid,)).fetchone())
    entry["suggested_todos"] = analysis.extract_action_items(body.content)
    return entry


@app.put("/api/entries/{entry_id}")
def update_entry(entry_id: int, body: EntryIn):
    d = valid_date(body.date)
    score, label = analysis.score_mood(body.content)
    with connect() as conn:
        cur = conn.execute(
            "UPDATE entries SET date = ?, content = ?, mood_score = ?, mood_label = ?, mood_source = 'local' "
            "WHERE id = ?", (d, body.content.strip(), score, label, entry_id))
        if cur.rowcount == 0:
            raise HTTPException(404, "entry not found")
        return dict(conn.execute("SELECT * FROM entries WHERE id = ?", (entry_id,)).fetchone())


@app.delete("/api/entries/{entry_id}", status_code=204)
def delete_entry(entry_id: int):
    with connect() as conn:
        if conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,)).rowcount == 0:
            raise HTTPException(404, "entry not found")


# --- Habits -----------------------------------------------------------------

@app.get("/api/habits")
def list_habits():
    return habit_stats()


@app.post("/api/habits", status_code=201)
def create_habit(body: HabitIn):
    with connect() as conn:
        cur = conn.execute("INSERT INTO habits (name, emoji) VALUES (?, ?)", (body.name.strip(), body.emoji))
        return {"id": cur.lastrowid, "name": body.name.strip(), "emoji": body.emoji}


@app.delete("/api/habits/{habit_id}", status_code=204)
def archive_habit(habit_id: int):
    with connect() as conn:
        if conn.execute("UPDATE habits SET archived = 1 WHERE id = ?", (habit_id,)).rowcount == 0:
            raise HTTPException(404, "habit not found")


@app.post("/api/habits/{habit_id}/toggle")
def toggle_habit(habit_id: int, body: ToggleIn):
    d = valid_date(body.date)
    with connect() as conn:
        if not conn.execute("SELECT 1 FROM habits WHERE id = ?", (habit_id,)).fetchone():
            raise HTTPException(404, "habit not found")
        exists = conn.execute("SELECT 1 FROM habit_checks WHERE habit_id = ? AND date = ?",
                              (habit_id, d)).fetchone()
        if exists:
            conn.execute("DELETE FROM habit_checks WHERE habit_id = ? AND date = ?", (habit_id, d))
        else:
            conn.execute("INSERT INTO habit_checks (habit_id, date) VALUES (?, ?)", (habit_id, d))
    habit = next(h for h in habit_stats() if h["id"] == habit_id)
    return {"done": not exists, "date": d, "stats": habit["stats"]}


# --- To-dos -----------------------------------------------------------------

@app.get("/api/todos")
def list_todos(include_done: bool = True):
    q = "SELECT * FROM todos" + ("" if include_done else " WHERE done = 0")
    q += " ORDER BY done, priority, COALESCE(due, '9999'), id"
    with connect() as conn:
        return rows(conn.execute(q))


@app.post("/api/todos", status_code=201)
def create_todo(body: TodoIn):
    due = valid_date(body.due) if body.due else None
    with connect() as conn:
        cur = conn.execute("INSERT INTO todos (text, priority, due, source) VALUES (?, ?, ?, ?)",
                           (body.text.strip(), body.priority, due, body.source))
        return dict(conn.execute("SELECT * FROM todos WHERE id = ?", (cur.lastrowid,)).fetchone())


@app.patch("/api/todos/{todo_id}")
def update_todo(todo_id: int, body: TodoPatch):
    fields = body.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(422, "nothing to update")
    if "due" in fields and fields["due"]:
        fields["due"] = valid_date(fields["due"])
    if "done" in fields:
        fields["done_at"] = datetime.now().isoformat(timespec="seconds") if fields["done"] else None
        fields["done"] = int(fields["done"])
    sets = ", ".join(f"{k} = ?" for k in fields)
    with connect() as conn:
        cur = conn.execute(f"UPDATE todos SET {sets} WHERE id = ?", (*fields.values(), todo_id))
        if cur.rowcount == 0:
            raise HTTPException(404, "todo not found")
        return dict(conn.execute("SELECT * FROM todos WHERE id = ?", (todo_id,)).fetchone())


@app.delete("/api/todos/{todo_id}", status_code=204)
def delete_todo(todo_id: int):
    with connect() as conn:
        if conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,)).rowcount == 0:
            raise HTTPException(404, "todo not found")


@app.post("/api/todos/clear-done")
def clear_done():
    with connect() as conn:
        return {"deleted": conn.execute("DELETE FROM todos WHERE done = 1").rowcount}


# --- Focus timer ------------------------------------------------------------

@app.post("/api/focus", status_code=201)
def log_focus(body: FocusIn):
    with connect() as conn:
        conn.execute("INSERT INTO focus_sessions (date, minutes, label) VALUES (?, ?, ?)",
                     (today().isoformat(), body.minutes, body.label))
    return focus_stats()


@app.get("/api/focus")
def focus_stats():
    since = (today() - timedelta(days=6)).isoformat()
    with connect() as conn:
        per_day = {r["date"]: r["m"] for r in conn.execute(
            "SELECT date, SUM(minutes) AS m FROM focus_sessions WHERE date >= ? GROUP BY date", (since,))}
    week = [{"date": (today() - timedelta(days=i)).isoformat(),
             "minutes": per_day.get((today() - timedelta(days=i)).isoformat(), 0)} for i in range(6, -1, -1)]
    return {"today": week[-1]["minutes"], "week_total": sum(d["minutes"] for d in week), "week": week}


# --- Insights & AI coach ----------------------------------------------------

@app.get("/api/insights")
def insights():
    """Free, instant, local stats: mood trend, weekly review numbers."""
    entries = load_entries(90)
    trend = analysis.mood_trend(entries, today())
    week_ago = (today() - timedelta(days=6)).isoformat()
    with connect() as conn:
        done_week = conn.execute("SELECT COUNT(*) FROM todos WHERE done = 1 AND substr(done_at, 1, 10) >= ?",
                                 (week_ago,)).fetchone()[0]
        checks_week = conn.execute("SELECT COUNT(*) FROM habit_checks WHERE date >= ?", (week_ago,)).fetchone()[0]
    return {
        "trend": trend,
        "themes": analysis.top_words(load_entries(30)),
        "habits": habit_stats(),
        "week": {
            "entries": sum(1 for e in entries if e["date"] >= week_ago),
            "todos_done": done_week,
            "habit_checks": checks_week,
            "focus_minutes": focus_stats()["week_total"],
        },
    }


@app.post("/api/coach")
def run_coach(days: int = 30):
    entries = load_entries(days)
    stats = habit_stats()
    trend = analysis.mood_trend(entries, today())
    report, source, note = coach.generate_report(entries, stats, trend)

    # Claude re-scores each entry's mood more accurately than the lexicon: store it.
    valid_ids = {e["id"] for e in entries}
    with connect() as conn:
        for m in report.get("entry_moods", []):
            if m["id"] in valid_ids:
                score = max(-1.0, min(1.0, float(m["score"])))
                conn.execute("UPDATE entries SET mood_score = ?, mood_label = ?, mood_source = 'ai' WHERE id = ?",
                             (score, m["label"], m["id"]))
        cur = conn.execute("INSERT INTO insights (source, payload) VALUES (?, ?)",
                           (source, json.dumps({**report, "note": note})))
    return {"id": cur.lastrowid, "source": source, "note": note, "report": report}


@app.get("/api/coach/latest")
def latest_coach():
    with connect() as conn:
        row = conn.execute("SELECT * FROM insights ORDER BY id DESC LIMIT 1").fetchone()
    if not row:
        return None
    payload = json.loads(row["payload"])
    return {"id": row["id"], "created_at": row["created_at"], "source": row["source"],
            "note": payload.pop("note", None), "report": payload}


# --- Export -----------------------------------------------------------------

@app.get("/api/export")
def export_all():
    with connect() as conn:
        return {t: rows(conn.execute(f"SELECT * FROM {t}"))
                for t in ("entries", "habits", "habit_checks", "todos", "focus_sessions", "insights")}


# --- Frontend ---------------------------------------------------------------

app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
