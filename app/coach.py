"""The AI coach: one Claude call turns recent journal entries + habit stats into
a structured report. If no Claude credentials are set up, or the call fails, a
local rule-based report with the same shape is returned instead, so the app
always works and costs nothing by default.

Cost: one report reads ~30 days of entries, roughly 3-6k input tokens and ~1k
output tokens. It only runs when you click "Run coach", and the result is saved.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from . import analysis

log = logging.getLogger("coach")

MODEL = os.environ.get("COACH_MODEL", "claude-opus-5-6")
EFFORT = os.environ.get("COACH_EFFORT", "low")  # a summary task: low effort keeps it cheap

SYSTEM_PROMPT = """You are a warm, practical habit and journaling coach inside a personal app.
You receive the user's recent journal entries and their habit statistics.
Read them carefully and produce an honest, encouraging report:
- Score the mood of every entry from -1 (very low) to 1 (very high).
- Describe the overall mood trend and what seems to drive good and bad days.
- Connect habits to mood where the data supports it; don't invent correlations.
- Pull concrete action items the user wrote about wanting or needing to do.
- Give at most 4 suggestions; each must be small, specific and doable this week.
Write to the user directly ("you"), plainly, without clinical language. If entries
suggest the user may be in crisis, gently suggest talking to someone they trust or
a professional."""

REPORT_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string", "description": "2-4 sentence overview of the period."},
        "mood_trend": {"type": "string", "enum": ["improving", "declining", "stable", "mixed", "not enough data"]},
        "mood_drivers": {
            "type": "object",
            "properties": {
                "lifts": {"type": "array", "items": {"type": "string"}},
                "drains": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["lifts", "drains"],
            "additionalProperties": False,
        },
        "themes": {"type": "array", "items": {"type": "string"}},
        "habit_insights": {"type": "array", "items": {"type": "string"}},
        "suggestions": {"type": "array", "items": {"type": "string"}},
        "action_items": {"type": "array", "items": {"type": "string"}},
        "entry_moods": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "score": {"type": "number"},
                    "label": {"type": "string", "enum": ["great", "good", "neutral", "low", "rough"]},
                },
                "required": ["id", "score", "label"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["summary", "mood_trend", "mood_drivers", "themes", "habit_insights",
                 "suggestions", "action_items", "entry_moods"],
    "additionalProperties": False,
}


def ai_configured() -> bool:
    """True when Claude credentials are likely available and AI isn't switched off."""
    if os.environ.get("COACH_AI", "on").lower() == "off":
        return False
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    # `ant auth login` stores a profile here, which the SDK picks up automatically.
    return (Path.home() / ".config" / "anthropic").exists()


def build_user_message(entries: list[dict], habit_stats: list[dict], trend: dict) -> str:
    lines = ["## Journal entries (oldest first)"]
    for e in entries:
        lines.append(f"[id={e['id']}] {e['date']}: {e['content'].strip()}")
    lines.append("\n## Habits")
    for h in habit_stats:
        s = h["stats"]
        link = h.get("mood_link")
        link_txt = f", mood with/without: {link['with']}/{link['without']}" if link else ""
        lines.append(f"- {h['name']}: current streak {s['current']}, best {s['best']}, "
                     f"30-day rate {int(s['rate_30d'] * 100)}%{link_txt}")
    lines.append(f"\n## Local mood estimate\nLast 7 days avg: {trend['recent_avg']}, "
                 f"previous 7 days avg: {trend['previous_avg']} ({trend['direction']})")
    return "\n".join(lines)


def ai_report(entries: list[dict], habit_stats: list[dict], trend: dict) -> dict:
    import anthropic  # imported lazily so the app starts without the SDK configured

    client = anthropic.Anthropic()
    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM_PROMPT,
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": REPORT_SCHEMA}},
        # If a safety classifier declines, the API retries on a fallback model in the same call.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": build_user_message(entries, habit_stats, trend)}],
    )
    if response.stop_reason != "end_turn":
        raise RuntimeError(f"Claude returned no usable report (stop_reason={response.stop_reason})")
    text = "".join(b.text for b in response.content if b.type == "text")
    report = json.loads(text)
    report["usage"] = {"input_tokens": response.usage.input_tokens,
                       "output_tokens": response.usage.output_tokens,
                       "model": response.model}
    return report


def local_report(entries: list[dict], habit_stats: list[dict], trend: dict) -> dict:
    """Rule-based report with the same shape as the AI one."""
    sorted_entries = sorted(entries, key=lambda e: e.get("mood_score") or 0)
    lows = [e for e in sorted_entries if (e.get("mood_score") or 0) < -0.15][:2]
    highs = [e for e in reversed(sorted_entries) if (e.get("mood_score") or 0) > 0.15][:2]

    habit_insights, suggestions = [], []
    for h in habit_stats:
        s, link = h["stats"], h.get("mood_link")
        if s["current"] >= 3:
            habit_insights.append(f"{h['name']}: {s['current']}-day streak going. Keep it alive today.")
        elif s["best"] >= 3 and s["current"] == 0:
            habit_insights.append(f"{h['name']}: your best run was {s['best']} days. Restart with a tiny version today.")
        if link and link["diff"] > 0.1:
            habit_insights.append(f"Your mood is noticeably higher on days you do '{h['name']}'.")
        if s["rate_30d"] < 0.3 and s["total"] > 0:
            suggestions.append(f"Shrink '{h['name']}' to a 2-minute version so it's easy to do daily.")

    if trend["direction"] == "declining":
        suggestions.append("Your mood dipped this week. Schedule one thing you enjoy in the next 48 hours.")
    if trend.get("worst_weekday"):
        suggestions.append(f"{trend['worst_weekday']}s tend to be your hardest day. Plan something light for them.")
    if not suggestions:
        suggestions.append("Keep journaling daily; the trends get sharper with more entries.")

    actions: list[str] = []
    for e in entries[-14:]:
        for item in analysis.extract_action_items(e["content"]):
            if item not in actions:
                actions.append(item)

    n = len(entries)
    summary = (f"You wrote {n} entr{'y' if n == 1 else 'ies'} in this period. "
               f"Mood trend: {trend['direction']}"
               + (f" (last 7 days average {trend['recent_avg']:+.2f})." if trend["recent_avg"] is not None else ".")
               + " This is the free offline analysis; connect Claude for a deeper read.")
    return {
        "summary": summary,
        "mood_trend": trend["direction"] if trend["direction"] in
        {"improving", "declining", "stable"} else "not enough data",
        "mood_drivers": {
            "lifts": [f"{e['date']}: \"{e['content'][:80]}\"" for e in highs],
            "drains": [f"{e['date']}: \"{e['content'][:80]}\"" for e in lows],
        },
        "themes": analysis.top_words(entries),
        "habit_insights": habit_insights,
        "suggestions": suggestions[:4],
        "action_items": actions[:8],
        "entry_moods": [],
    }


def generate_report(entries: list[dict], habit_stats: list[dict], trend: dict) -> tuple[dict, str, str | None]:
    """Return (report, source, note). Source is 'ai' or 'local'."""
    if not entries:
        return local_report(entries, habit_stats, trend), "local", "Write a few journal entries first."
    if not ai_configured():
        return (local_report(entries, habit_stats, trend), "local",
                "Claude isn't set up, so this is the free offline analysis. See README to enable AI.")
    try:
        return ai_report(entries, habit_stats, trend), "ai", None
    except Exception as exc:  # network, auth, credits, refusal: fall back, never break the app
        log.warning("AI coach failed, using local report: %s", exc)
        return (local_report(entries, habit_stats, trend), "local",
                f"Claude call failed ({type(exc).__name__}); showing the offline analysis instead.")
