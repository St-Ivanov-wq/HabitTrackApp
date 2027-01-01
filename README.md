# 🌱 Smart Habit & Journal Coach

*Created by **Stilyan Ivanov**.*

A personal productivity app that reads your journal, spots mood trends and
habit streaks, and coaches you with small, concrete suggestions. Comes with a
word of the day, to-do lists, a focus timer and a weekly review.

Built to be **cheap**: everything runs locally on SQLite, and the AI part is a
single optional Claude call that only runs when you click **Run coach**.
Without an API key the whole app still works, using a free offline analysis.

## Features

| Area | What it does |
|---|---|
| **Journal** | Daily entries with a rotating writing prompt. Each entry gets an instant mood score (offline lexicon with negation handling). Searchable. |
| **Mood trends** | 30-day chart with a 7-day rolling average, "improving / declining / stable" badge, and your best and hardest weekday. |
| **Habits & streaks** | Check habits off daily, tap any of the last 14 days to back-fill. Current streak, best streak, 30-day completion rate. A streak stays alive until the end of today. |
| **Habits ↔ mood** | Compares your mood on days you did each habit against days you didn't, so you can see which habits go with better days. |
| **To-dos** | Priorities, due dates, overdue highlighting. **Action items are spotted in your journal** ("I need to email my supervisor") and offered as one-click to-dos. |
| **Word of the day** | A new word with definition and example every day, plus a daily productivity tip. |
| **Focus timer** | Pomodoro-style 25/50 minute sessions and breaks, logged and counted in the weekly review. |
| **AI coach** | One Claude call reads your last 30 days of entries and habit stats and returns a structured report: summary, what lifts and drains you, themes, habit insights, suggestions for this week and action items (each one can become a to-do). It also re-scores every entry's mood more accurately than the lexicon. |
| **Weekly review & export** | Entries, habit check-ins, to-dos done and focus minutes this week. Export everything as JSON. |

## Tech stack

- **Backend:** Python 3.10+, FastAPI, SQLite (no database server)
- **Frontend:** plain HTML, CSS and JavaScript, no build step; charts are hand-drawn SVG
- **AI:** Claude via the official `anthropic` Python SDK, with structured JSON output (`app/coach.py`)
- **Tests:** pytest (13 tests, none of which call the API)

## Run it

```bash
./run.sh
```

Then open http://127.0.0.1:8000. The first run creates `.venv` and installs
the dependencies. Your data is stored in `data/coach.db`.

Want to see it full of data first? Load four weeks of demo entries (this
**replaces** what's in the database):

```bash
.venv/bin/python -m scripts.seed_demo
```

Or keep your real data separate: `COACH_DB=data/demo.db .venv/bin/python -m scripts.seed_demo`
and start the app with the same `COACH_DB=data/demo.db ./run.sh`.

## Turn on the AI coach

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

Restart the app, and the Insights tab will say the coach uses Claude.

| Setting (env var) | Default | Notes |
|---|---|---|
| `COACH_MODEL` | `claude-opus-5-6` | Best quality. Set `claude-haiku-5-5` for a much cheaper run. |
| `COACH_EFFORT` | `low` | Summarising is an easy task, so low effort keeps it cheap. |
| `COACH_AI` | `on` | `off` forces the free offline analysis. |
| `COACH_DB` | `data/coach.db` | Where the SQLite file lives. |

**Cost:** a report over 30 days of entries is roughly 3-6k input tokens and
about 1-2k output tokens. On Claude Opus 5.6 ($4 / $20 per million tokens) that's
about 2-5 cents per run; on Claude Haiku 5.5 it's a fraction of a cent. Daily
use costs well under a dollar a month. Claude Opus 5.6 needs your organization's
standard 30-day data retention; under zero data retention, use `claude-opus-5-5`.

If Claude declines a request, the API retries it on a fallback model in the same
call (`fallbacks: "default"`). If the call fails for any reason (no network, no
credits), the app shows the offline report instead of an error.

## Project layout

```
app/
  main.py      FastAPI routes (journal, habits, to-dos, focus, insights, coach, export)
  analysis.py  offline mood scoring, trends, streaks, habit-mood link, action items
  coach.py     the Claude call + the offline fallback report
  daily.py     word of the day, journal prompts, productivity tips
  db.py        SQLite schema and connection
static/        single-page frontend (index.html, app.js, style.css)
scripts/seed_demo.py   demo data
tests/         pytest suite
```

## Tests

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

## Ideas for later

- Weekly email or notification with the coach report
- Mobile-friendly PWA install and reminders
- Calendar view of habits
- Goal tracking (monthly goals broken into habits and to-dos)

## Author

Created by **Stilyan Ivanov**.
