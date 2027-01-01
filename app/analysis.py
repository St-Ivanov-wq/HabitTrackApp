"""Free, offline analysis: mood scoring, streaks, trends and correlations.

Everything here runs locally with no API calls, so the app is fully usable
without an API key. The AI coach (coach.py) builds on top of these numbers.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from statistics import mean

# --- Mood lexicon -----------------------------------------------------------
# A small hand-picked lexicon. Weights are in -3..3. Good enough to draw a trend
# line; the AI coach can re-score entries more accurately on demand.
LEXICON: dict[str, int] = {
    # positive
    "happy": 3, "great": 3, "amazing": 3, "awesome": 3, "excited": 3, "love": 3,
    "loved": 3, "wonderful": 3, "fantastic": 3, "proud": 3, "grateful": 3,
    "thankful": 2, "joy": 3, "good": 2, "glad": 2, "calm": 2, "relaxed": 2,
    "productive": 2, "motivated": 2, "energized": 2, "energetic": 2, "fun": 2,
    "nice": 1, "fine": 1, "okay": 0, "ok": 0, "hopeful": 2, "peaceful": 2,
    "accomplished": 3, "confident": 2, "rested": 2, "content": 2, "enjoyed": 2,
    "progress": 1, "win": 2, "won": 2, "better": 1, "focused": 2, "laughed": 2,
    "smile": 2, "smiled": 2, "inspired": 3, "refreshed": 2, "satisfied": 2,
    # negative
    "sad": -3, "angry": -3, "terrible": -3, "awful": -3, "horrible": -3,
    "depressed": -3, "hate": -3, "miserable": -3, "anxious": -2, "anxiety": -2,
    "stressed": -2, "stress": -2, "worried": -2, "worry": -2, "tired": -2,
    "exhausted": -3, "bored": -1, "lonely": -2, "upset": -2, "frustrated": -2,
    "annoyed": -2, "bad": -2, "sick": -2, "overwhelmed": -3, "lazy": -1,
    "procrastinated": -2, "unproductive": -2, "hurt": -2, "cried": -2,
    "nervous": -2, "failed": -2, "fail": -2, "worse": -2, "drained": -2,
    "burnout": -3, "burned": -1, "lost": -1, "difficult": -1, "hard": -1,
    "sleepless": -2, "insomnia": -2, "headache": -1, "pain": -2, "disappointed": -2,
}
NEGATORS = {"not", "no", "never", "n't", "hardly", "barely", "didn't", "don't",
            "wasn't", "isn't", "couldn't", "wouldn't", "won't", "can't"}
INTENSIFIERS = {"very": 1.5, "really": 1.5, "so": 1.3, "extremely": 2.0,
                "super": 1.5, "quite": 1.2, "bit": 0.6, "slightly": 0.6}

WORD_RE = re.compile(r"[a-zA-Z']+")


def score_mood(text: str) -> tuple[float, str]:
    """Return (score in -1..1, label) using the lexicon with negation handling."""
    tokens = [t.lower() for t in WORD_RE.findall(text)]
    total, hits = 0.0, 0
    for i, tok in enumerate(tokens):
        if tok not in LEXICON:
            continue
        weight = float(LEXICON[tok])
        window = tokens[max(0, i - 3):i]
        if any(w in NEGATORS or w.endswith("n't") for w in window):
            weight *= -0.7
        if i > 0 and tokens[i - 1] in INTENSIFIERS:
            weight *= INTENSIFIERS[tokens[i - 1]]
        total += weight
        hits += 1
    if hits == 0:
        return 0.0, "neutral"
    score = max(-1.0, min(1.0, total / (hits * 3) * min(1.0, 0.5 + hits / 6)))
    return round(score, 3), mood_label(score)


def mood_label(score: float) -> str:
    if score >= 0.5:
        return "great"
    if score >= 0.15:
        return "good"
    if score > -0.15:
        return "neutral"
    if score > -0.5:
        return "low"
    return "rough"


# --- Mood trends ------------------------------------------------------------

def daily_mood(entries: list[dict]) -> dict[str, float]:
    """Average mood per date."""
    by_day: dict[str, list[float]] = {}
    for e in entries:
        if e.get("mood_score") is not None:
            by_day.setdefault(e["date"], []).append(e["mood_score"])
    return {d: round(mean(v), 3) for d, v in sorted(by_day.items())}


def mood_trend(entries: list[dict], today: date | None = None) -> dict:
    """Compare the last 7 days with the 7 before. Returns direction and series."""
    today = today or date.today()
    daily = daily_mood(entries)
    series = []
    for i in range(29, -1, -1):
        d = (today - timedelta(days=i)).isoformat()
        series.append({"date": d, "mood": daily.get(d)})
    # 7-day rolling average over days that have data
    for i, point in enumerate(series):
        window = [p["mood"] for p in series[max(0, i - 6):i + 1] if p["mood"] is not None]
        point["rolling"] = round(mean(window), 3) if window else None

    def avg_between(start: int, end: int):
        vals = [daily[d] for d in daily
                if start <= (today - date.fromisoformat(d)).days < end]
        return round(mean(vals), 3) if vals else None

    recent, previous = avg_between(0, 7), avg_between(7, 14)
    if recent is None or previous is None:
        direction = "not enough data"
    elif recent - previous > 0.1:
        direction = "improving"
    elif previous - recent > 0.1:
        direction = "declining"
    else:
        direction = "stable"

    weekday_avgs: dict[str, list[float]] = {}
    for d, v in daily.items():
        weekday_avgs.setdefault(date.fromisoformat(d).strftime("%A"), []).append(v)
    weekday = {k: round(mean(v), 3) for k, v in weekday_avgs.items()}
    best_day = max(weekday, key=weekday.get) if len(weekday) >= 3 else None
    worst_day = min(weekday, key=weekday.get) if len(weekday) >= 3 else None

    return {
        "direction": direction,
        "recent_avg": recent,
        "previous_avg": previous,
        "series": series,
        "best_weekday": best_day,
        "worst_weekday": worst_day,
    }


# --- Habit streaks ----------------------------------------------------------

def streaks(check_dates: list[str], today: date | None = None) -> dict:
    """Current streak, best streak and 30-day completion rate.

    The current streak stays alive through today even if today isn't checked
    yet, so you don't "lose" a streak in the morning.
    """
    today = today or date.today()
    days = sorted({date.fromisoformat(d) for d in check_dates})
    day_set = set(days)

    best, run, prev = 0, 0, None
    for d in days:
        run = run + 1 if prev and (d - prev).days == 1 else 1
        best = max(best, run)
        prev = d

    current = 0
    cursor = today if today in day_set else today - timedelta(days=1)
    while cursor in day_set:
        current += 1
        cursor -= timedelta(days=1)

    last30 = sum(1 for d in days if 0 <= (today - d).days < 30)
    return {
        "current": current,
        "best": best,
        "done_today": today in day_set,
        "rate_30d": round(last30 / 30, 3),
        "total": len(days),
    }


def habit_mood_link(habit_dates: list[str], daily: dict[str, float]) -> dict | None:
    """Average mood on days the habit was done vs. days it wasn't."""
    done_set = set(habit_dates)
    with_h = [v for d, v in daily.items() if d in done_set]
    without = [v for d, v in daily.items() if d not in done_set]
    if len(with_h) < 3 or len(without) < 3:
        return None
    diff = round(mean(with_h) - mean(without), 3)
    return {"with": round(mean(with_h), 3), "without": round(mean(without), 3), "diff": diff}


# --- Action items from journal text (offline fallback) ----------------------
ACTION_PATTERNS = [
    re.compile(r"\b(?:todo|to-do|to do)\s*[:\-]\s*(.+)", re.I),
    re.compile(r"\b(?:i|I) (?:need|have|want|ought) to ([^.!?\n]+)"),
    re.compile(r"\b(?:i|I) (?:should|must|will|gotta) ([^.!?\n]+)"),
    re.compile(r"\b(?:remember|don't forget) to ([^.!?\n]+)", re.I),
    re.compile(r"\btomorrow (?:i'll|i will|i need to) ([^.!?\n]+)", re.I),
]


def extract_action_items(text: str, limit: int = 5) -> list[str]:
    found: list[str] = []
    for pat in ACTION_PATTERNS:
        for m in pat.finditer(text):
            item = m.group(1).strip(" ,;:")
            item = re.split(r"\b(?:but|because|although|though)\b", item)[0].strip(" ,;:")
            if 3 <= len(item) <= 120:
                item = item[0].upper() + item[1:]
                if item.lower() not in {f.lower() for f in found}:
                    found.append(item)
    return found[:limit]


def top_words(entries: list[dict], n: int = 8) -> list[str]:
    """Most frequent meaningful words: a cheap stand-in for 'themes'."""
    stop = set("""a an the and or but if then so to of in on at for with from by is
    was were be been am are it its this that these those i me my we our you your he
    she they them his her their not no yes just really very also too there here what
    when where which who how all any some more most much many can could would should
    will did do does done had has have get got go went going today day time like
    about after before into out up down over again still even than only because
    feel felt bit lot things thing something one two make made need nothing
    special want tomorrow yesterday week morning evening night""".split())
    counts: dict[str, int] = {}
    for e in entries:
        for tok in WORD_RE.findall(e["content"].lower()):
            if len(tok) > 3 and tok not in stop and tok not in LEXICON:
                counts[tok] = counts.get(tok, 0) + 1
    return [w for w, c in sorted(counts.items(), key=lambda kv: -kv[1]) if c > 1][:n]
