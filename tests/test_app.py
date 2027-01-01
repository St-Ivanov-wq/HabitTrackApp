from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app import analysis, coach, daily


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("COACH_DB", str(tmp_path / "test.db"))
    monkeypatch.setenv("COACH_AI", "off")  # never call the API in tests
    from app.main import app
    with TestClient(app) as c:
        yield c


# --- analysis ---------------------------------------------------------------

def test_mood_positive_negative_and_negation():
    assert analysis.score_mood("I feel really happy and grateful today")[0] > 0.3
    assert analysis.score_mood("Exhausted, stressed and anxious")[0] < -0.3
    assert analysis.score_mood("I was not happy at all")[0] < 0
    assert analysis.score_mood("The meeting is at 3pm") == (0.0, "neutral")


def test_streaks():
    t = date(2026, 5, 10)
    days = [(t - timedelta(days=i)).isoformat() for i in (0, 1, 2, 5, 6, 7, 8)]
    s = analysis.streaks(days, t)
    assert s["current"] == 3 and s["best"] == 4 and s["done_today"]


def test_streak_survives_until_end_of_today():
    t = date(2026, 5, 10)
    s = analysis.streaks([(t - timedelta(days=i)).isoformat() for i in (1, 2)], t)
    assert s["current"] == 2 and not s["done_today"]
    s = analysis.streaks([(t - timedelta(days=i)).isoformat() for i in (2, 3)], t)
    assert s["current"] == 0


def test_mood_trend_direction():
    t = date(2026, 5, 20)
    entries = [{"date": (t - timedelta(days=i)).isoformat(), "mood_score": 0.6 if i < 7 else -0.4}
               for i in range(14)]
    trend = analysis.mood_trend(entries, t)
    assert trend["direction"] == "improving"
    assert len(trend["series"]) == 30


def test_extract_action_items():
    items = analysis.extract_action_items("Long day. I need to email my supervisor. Remember to buy milk!")
    assert "Email my supervisor" in items and "Buy milk" in items


def test_word_of_day_is_stable_per_date():
    d = date(2026, 3, 1)
    assert daily.daily_bundle(d) == daily.daily_bundle(d)
    assert daily.daily_bundle(d)["word"] != daily.daily_bundle(d + timedelta(days=1))["word"]


# --- API --------------------------------------------------------------------

def test_journal_flow(client):
    r = client.post("/api/entries", json={"content": "Great run, felt amazing. I need to call mum."})
    assert r.status_code == 201
    body = r.json()
    assert body["mood_label"] in {"good", "great"}
    assert "Call mum" in body["suggested_todos"]
    assert len(client.get("/api/entries").json()) == 1
    assert client.delete(f"/api/entries/{body['id']}").status_code == 204


def test_habit_toggle_and_streak(client):
    hid = client.post("/api/habits", json={"name": "Read", "emoji": "📚"}).json()["id"]
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    client.post(f"/api/habits/{hid}/toggle", json={"date": yesterday})
    r = client.post(f"/api/habits/{hid}/toggle", json={}).json()
    assert r["done"] and r["stats"]["current"] == 2
    r = client.post(f"/api/habits/{hid}/toggle", json={}).json()
    assert not r["done"] and r["stats"]["current"] == 1


def test_todos(client):
    t = client.post("/api/todos", json={"text": "Write report", "priority": 1}).json()
    client.post("/api/todos", json={"text": "Later", "priority": 3})
    assert client.get("/api/todos").json()[0]["text"] == "Write report"
    done = client.patch(f"/api/todos/{t['id']}", json={"done": True}).json()
    assert done["done"] == 1 and done["done_at"]
    assert client.post("/api/todos/clear-done").json()["deleted"] == 1
    assert client.post("/api/todos", json={"text": "x", "due": "not-a-date"}).status_code == 422


def test_today_focus_and_insights(client):
    client.post("/api/focus", json={"minutes": 25, "label": "study"})
    today = client.get("/api/today").json()
    assert today["focus_minutes_today"] == 25
    assert today["word"]["word"] and today["prompt"] and today["tip"]
    assert today["ai_enabled"] is False
    assert client.get("/api/insights").json()["week"]["focus_minutes"] == 25


def test_coach_offline_fallback(client):
    client.post("/api/entries", json={"content": "Tired and stressed. I should sleep earlier."})
    r = client.post("/api/coach").json()
    assert r["source"] == "local"
    assert "Sleep earlier" in r["report"]["action_items"]
    assert client.get("/api/coach/latest").json()["id"] == r["id"]


def test_coach_uses_ai_and_stores_moods(client, monkeypatch):
    entry = client.post("/api/entries", json={"content": "A day."}).json()
    fake = {"summary": "s", "mood_trend": "stable", "mood_drivers": {"lifts": [], "drains": []},
            "themes": [], "habit_insights": [], "suggestions": [], "action_items": [],
            "entry_moods": [{"id": entry["id"], "score": 0.8, "label": "great"}]}
    monkeypatch.setattr(coach, "ai_configured", lambda: True)
    monkeypatch.setattr(coach, "ai_report", lambda *a: fake)
    assert client.post("/api/coach").json()["source"] == "ai"
    stored = client.get("/api/entries").json()[0]
    assert stored["mood_label"] == "great" and stored["mood_source"] == "ai"


def test_coach_falls_back_when_ai_errors(client, monkeypatch):
    client.post("/api/entries", json={"content": "Fine day."})
    monkeypatch.setattr(coach, "ai_configured", lambda: True)

    def boom(*a):
        raise RuntimeError("network down")
    monkeypatch.setattr(coach, "ai_report", boom)
    r = client.post("/api/coach").json()
    assert r["source"] == "local" and "failed" in r["note"]
