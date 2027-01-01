// Habit & Journal Coach frontend. Plain JS, no build step.
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const todayISO = () => {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
};
const daysAgoISO = (n) => {
  const d = new Date(); d.setDate(d.getDate() - n);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
};
const fmtDate = (iso) => new Date(iso + "T00:00").toLocaleDateString(undefined,
  { weekday: "short", month: "short", day: "numeric" });

async function api(path, opts = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(typeof err.detail === "string" ? err.detail : `Request failed (${res.status})`);
  }
  return res.status === 204 ? null : res.json();
}

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.remove("show"), 2200);
}

// ---------- Tabs ----------
const loaders = {};
$$("#tabs button").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.tab)));
function showTab(name) {
  $$("#tabs button").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  $$(".tab").forEach((s) => s.classList.toggle("active", s.id === `tab-${name}`));
  location.hash = name;
  loaders[name]?.();
}

// ---------- Shared renderers ----------
function todoItem(t, compact = false) {
  const overdue = t.due && !t.done && t.due < todayISO();
  const li = document.createElement("li");
  li.className = t.done ? "done" : "";
  li.innerHTML = `
    <input type="checkbox" ${t.done ? "checked" : ""} aria-label="Done">
    <span class="txt">${esc(t.text)}
      ${t.source === "journal" ? '<span class="from-journal">· from journal</span>' : ""}</span>
    ${t.priority === 1 ? '<span class="prio p1">high</span>' : t.priority === 3 && !compact ? '<span class="prio">low</span>' : ""}
    ${t.due ? `<span class="due ${overdue ? "overdue" : ""}">${overdue ? "overdue · " : ""}${fmtDate(t.due)}</span>` : ""}
    ${compact ? "" : '<button class="icon-btn" title="Delete">✕</button>'}`;
  $("input", li).addEventListener("change", async (e) => {
    await api(`/api/todos/${t.id}`, { method: "PATCH", body: { done: e.target.checked } });
    if (e.target.checked) toast("Nice, one less thing ✔");
    compact ? loadToday() : loadTodos();
  });
  $(".icon-btn", li)?.addEventListener("click", async () => {
    await api(`/api/todos/${t.id}`, { method: "DELETE" });
    loadTodos();
  });
  return li;
}

async function addTodo(text, extra = {}) {
  await api("/api/todos", { method: "POST", body: { text, ...extra } });
}

function suggestedTodosBox(container, items) {
  container.innerHTML = "";
  if (!items?.length) return;
  const box = document.createElement("div");
  box.className = "suggest";
  box.innerHTML = "<b>Spotted in your entry:</b> add as to-dos?<br>";
  items.forEach((item) => {
    const b = document.createElement("button");
    b.textContent = "+ " + item;
    b.addEventListener("click", async () => {
      await addTodo(item, { source: "journal" });
      b.disabled = true; b.textContent = "✔ " + item;
      loadToday();
    });
    box.appendChild(b);
  });
  container.appendChild(box);
}

// ---------- Today ----------
loaders.today = loadToday;
async function loadToday() {
  const d = await api("/api/today");
  const h = new Date().getHours();
  $("#greeting").textContent = `${h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening"}`;
  $("#wotd-word").textContent = d.word.word;
  $("#wotd-pos").textContent = d.word.part_of_speech;
  $("#wotd-def").textContent = d.word.definition;
  $("#wotd-ex").textContent = `“${d.word.example}”`;
  $("#prompt").textContent = d.prompt;
  $("#tip").textContent = d.tip;
  $("#focus-today").textContent = d.focus_minutes_today;
  $("#journaled-status").textContent = d.journaled_today ? "✔ You've journaled today" : "You haven't journaled today yet";

  const ul = $("#today-habits");
  ul.innerHTML = "";
  $("#today-habits-empty").style.display = d.habits.length ? "none" : "block";
  d.habits.forEach((hb) => {
    const li = document.createElement("li");
    li.innerHTML = `<span>${esc(hb.emoji)} ${esc(hb.name)}
        ${hb.stats.current ? `<span class="streak">🔥 ${hb.stats.current}</span>` : ""}</span>
      <button class="check ${hb.stats.done_today ? "on" : ""}" aria-label="Toggle">${hb.stats.done_today ? "✓" : ""}</button>`;
    $("button", li).addEventListener("click", async () => {
      const r = await api(`/api/habits/${hb.id}/toggle`, { method: "POST", body: {} });
      if (r.done && r.stats.current > 1) toast(`🔥 ${r.stats.current}-day streak!`);
      loadToday();
    });
    ul.appendChild(li);
  });

  const tl = $("#today-todos");
  tl.innerHTML = "";
  d.top_todos.forEach((t) => tl.appendChild(todoItem(t, true)));
  if (!d.top_todos.length) tl.innerHTML = '<li class="muted small">All clear 🎉</li>';
}

$("#quick-todo").addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = e.target.text.value.trim();
  if (!text) return;
  await addTodo(text);
  e.target.reset();
  loadToday();
});

$("#quick-entry").addEventListener("submit", async (e) => {
  e.preventDefault();
  const content = e.target.content.value.trim();
  if (!content) return;
  const entry = await api("/api/entries", { method: "POST", body: { content } });
  e.target.reset();
  toast(`Saved · mood looks ${entry.mood_label}`);
  suggestedTodosBox($("#suggested-todos"), entry.suggested_todos);
  loadToday();
});

// ---------- Focus timer ----------
const timer = { minutes: 25, left: 25 * 60, handle: null };
function renderTimer() {
  const m = Math.floor(timer.left / 60), s = timer.left % 60;
  $("#timer").textContent = `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  document.title = timer.handle ? `${$("#timer").textContent} · Focus` : "Habit.Coach";
}
function setTimer(min) {
  clearInterval(timer.handle); timer.handle = null;
  timer.minutes = min; timer.left = min * 60;
  $("#timer-start").textContent = "Start";
  $$(".focus .chip").forEach((c) => c.classList.toggle("active", +c.dataset.min === min));
  renderTimer();
}
$$(".focus .chip").forEach((c) => c.addEventListener("click", () => setTimer(+c.dataset.min)));
$("#timer-reset").addEventListener("click", () => setTimer(timer.minutes));
$("#timer-start").addEventListener("click", () => {
  if (timer.handle) {
    clearInterval(timer.handle); timer.handle = null;
    $("#timer-start").textContent = "Resume";
    return renderTimer();
  }
  $("#timer-start").textContent = "Pause";
  timer.handle = setInterval(async () => {
    timer.left -= 1;
    renderTimer();
    if (timer.left <= 0) {
      const done = timer.minutes;
      setTimer(done);
      if (done >= 10) {
        await api("/api/focus", { method: "POST", body: { minutes: done, label: $("#focus-label").value || null } });
        toast(`Focus session done: ${done} min logged 🎯`);
        loadToday();
      } else {
        toast("Break over. Back to it!");
      }
      try { new Audio("data:audio/wav;base64,UklGRigAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQQAAAB/f39/").play(); } catch {}
    }
  }, 1000);
});

// ---------- Journal ----------
loaders.journal = loadJournal;
let allEntries = [];
async function loadJournal() {
  $("#entry-date").value ||= todayISO();
  allEntries = await api("/api/entries");
  renderEntries();
}
function renderEntries() {
  const q = $("#journal-search").value.toLowerCase();
  const list = $("#entries");
  list.innerHTML = "";
  const shown = allEntries.filter((e) => !q || e.content.toLowerCase().includes(q));
  if (!shown.length) list.innerHTML = '<p class="muted">No entries yet. Your first one is the hardest. ✍️</p>';
  shown.forEach((e) => {
    const div = document.createElement("div");
    div.className = "entry";
    div.innerHTML = `
      <header>
        <b>${fmtDate(e.date)}</b>
        <span>
          <span class="mood ${esc(e.mood_label)}" title="${e.mood_source === "ai" ? "Scored by AI" : "Estimated locally"}">
            ${esc(e.mood_label)}${e.mood_source === "ai" ? " ✦" : ""}</span>
          <button class="icon-btn" title="Delete">✕</button>
        </span>
      </header>
      <div class="content">${esc(e.content)}</div>`;
    $(".icon-btn", div).addEventListener("click", async () => {
      if (!confirm("Delete this entry?")) return;
      await api(`/api/entries/${e.id}`, { method: "DELETE" });
      loadJournal();
    });
    list.appendChild(div);
  });
}
$("#journal-search").addEventListener("input", renderEntries);
$("#entry-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const content = e.target.content.value.trim();
  if (!content) return;
  const entry = await api("/api/entries", { method: "POST", body: { content, date: e.target.date.value } });
  e.target.content.value = "";
  toast(`Saved · mood looks ${entry.mood_label}`);
  loadJournal();
  const box = document.createElement("div");
  $("#entries").before(box);
  suggestedTodosBox(box, entry.suggested_todos);
});

// ---------- Habits ----------
loaders.habits = loadHabits;
async function loadHabits() {
  const habits = await api("/api/habits");
  const list = $("#habit-list");
  list.innerHTML = "";
  if (!habits.length) list.innerHTML = '<p class="muted">Start small: "Drink water", "Walk 10 min", "Read 5 pages".</p>';
  habits.forEach((h) => {
    const card = document.createElement("article");
    card.className = "card habit-card";
    const recent = new Set(h.recent);
    const dots = Array.from({ length: 14 }, (_, i) => daysAgoISO(13 - i))
      .map((d) => `<button class="dot ${recent.has(d) ? "on" : ""} ${d === todayISO() ? "today" : ""}"
         data-date="${d}" title="${fmtDate(d)}"></button>`).join("");
    card.innerHTML = `
      <div>
        <div class="name">${esc(h.emoji)} ${esc(h.name)}</div>
        <div class="dots">${dots}</div>
        <div class="habit-nums">
          <span>🔥 <b>${h.stats.current}</b> current</span>
          <span>🏆 <b>${h.stats.best}</b> best</span>
          <span>📅 <b>${Math.round(h.stats.rate_30d * 100)}%</b> last 30 days</span>
        </div>
      </div>
      <button class="icon-btn" title="Archive habit">✕</button>`;
    $$(".dot", card).forEach((dot) => dot.addEventListener("click", async () => {
      await api(`/api/habits/${h.id}/toggle`, { method: "POST", body: { date: dot.dataset.date } });
      loadHabits();
    }));
    $(".icon-btn", card).addEventListener("click", async () => {
      if (!confirm(`Archive "${h.name}"? Its history is kept.`)) return;
      await api(`/api/habits/${h.id}`, { method: "DELETE" });
      loadHabits();
    });
    list.appendChild(card);
  });
}
$("#habit-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = e.target.name.value.trim();
  if (!name) return;
  await api("/api/habits", { method: "POST", body: { name, emoji: e.target.emoji.value || "✅" } });
  e.target.name.value = "";
  loadHabits();
});

// ---------- To-dos ----------
loaders.todos = loadTodos;
async function loadTodos() {
  const todos = await api("/api/todos");
  const ul = $("#todo-list");
  ul.innerHTML = "";
  todos.forEach((t) => ul.appendChild(todoItem(t)));
  if (!todos.length) ul.innerHTML = '<p class="muted">Nothing here. Enjoy it, or add something.</p>';
}
$("#todo-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = e.target;
  const text = f.text.value.trim();
  if (!text) return;
  await addTodo(text, { priority: +f.priority.value, due: f.due.value || null });
  f.text.value = ""; f.due.value = "";
  loadTodos();
});
$("#clear-done").addEventListener("click", async () => {
  const r = await api("/api/todos/clear-done", { method: "POST" });
  toast(`Cleared ${r.deleted} completed`);
  loadTodos();
});

// ---------- Insights ----------
loaders.insights = loadInsights;
async function loadInsights() {
  const [d, today, latest] = await Promise.all([api("/api/insights"), api("/api/today"), api("/api/coach/latest")]);
  const t = d.trend;
  const badge = $("#trend-badge");
  badge.textContent = t.direction;
  badge.className = `badge ${t.direction}`;
  $("#mood-chart").innerHTML = moodChart(t.series);
  $("#weekday-note").textContent = t.best_weekday
    ? `Your best day tends to be ${t.best_weekday}; the hardest is ${t.worst_weekday}.` : "";

  $("#week-stats").innerHTML = [
    ["Journal entries", d.week.entries],
    ["Habit check-ins", d.week.habit_checks],
    ["To-dos completed", d.week.todos_done],
    ["Focus minutes", d.week.focus_minutes],
  ].map(([k, v]) => `<li><span>${k}</span><b>${v}</b></li>`).join("");

  $("#themes").innerHTML = d.themes.length
    ? d.themes.map((w) => `<span class="tag">${esc(w)}</span>`).join("")
    : '<span class="muted small">Appears after a few entries.</span>';

  const links = d.habits.filter((h) => h.mood_link);
  $("#habit-mood").innerHTML = links.length
    ? links.map((h) => {
        const diff = h.mood_link.diff, w = Math.min(50, Math.abs(diff) * 50);
        return `<div class="bar-row"><span>${esc(h.emoji)} ${esc(h.name)}</span>
          <div class="bar"><span class="${diff < 0 ? "neg" : ""}" style="left:${diff < 0 ? 50 - w : 50}%;width:${w}%"></span></div>
          <b>${diff > 0 ? "+" : ""}${diff.toFixed(2)}</b></div>`;
      }).join("") + '<p class="muted small">Mood on days you did the habit, compared with days you didn\'t.</p>'
    : '<p class="muted small">Once you have a week or two of journal entries and habit check-ins, you\'ll see which habits go with better days.</p>';

  $("#coach-mode").textContent = today.ai_enabled
    ? "Uses Claude to read your entries (one call, about 2-5 cents)."
    : "Claude isn't set up, so the coach runs the free offline analysis. See README to enable AI.";
  if (latest) renderCoach(latest);
}

function moodChart(series) {
  const W = 700, H = 180, P = 24;
  const x = (i) => P + (i * (W - 2 * P)) / (series.length - 1);
  const y = (v) => H / 2 - v * (H / 2 - P);
  const pts = series.map((p, i) => (p.mood == null ? "" : `<circle cx="${x(i)}" cy="${y(p.mood)}" r="3.5" fill="var(--pink)"><title>${p.date}: ${p.mood}</title></circle>`)).join("");
  let path = "", started = false;
  series.forEach((p, i) => {
    if (p.rolling == null) return;
    path += `${started ? "L" : "M"}${x(i)},${y(p.rolling)} `; started = true;
  });
  const labels = series.map((p, i) => (i % 7 === 0 || (i === series.length - 1 && i % 7 > 3))
    ? `<text x="${x(i)}" y="${H - 4}" text-anchor="middle">${p.date.slice(5)}</text>` : "").join("");
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Mood chart">
    <line x1="${P}" x2="${W - P}" y1="${y(0)}" y2="${y(0)}" stroke="var(--line)" stroke-dasharray="4 4"/>
    <text x="2" y="${y(0.9)}" fill="var(--accent)">HI</text><text x="2" y="${y(-0.85)}" style="fill:var(--pink)">LO</text>
    ${path ? `<path d="${path}" fill="none" stroke="var(--accent)" stroke-width="2.5" style="filter:drop-shadow(0 0 4px var(--accent))"/>` : ""}
    ${pts}${labels}</svg>`;
}

function renderCoach(r) {
  const rep = r.report;
  $("#coach-mode").style.display = r.note ? "none" : "";
  const list = (title, items, withAdd = false) => items?.length ? `<h4>${title}</h4><ul>${items.map((i) =>
    `<li>${esc(i)}${withAdd ? ` <button class="add-todo" data-text="${esc(i)}">+ to-do</button>` : ""}</li>`).join("")}</ul>` : "";
  $("#coach-report").innerHTML = `
    <p class="muted small">${r.source === "ai" ? "✦ AI report" : "Offline report"}${r.created_at ? " · " + esc(r.created_at) : ""}
      ${rep.usage ? ` · ${rep.usage.input_tokens + rep.usage.output_tokens} tokens` : ""}</p>
    ${r.note ? `<p class="muted small">${esc(r.note)}</p>` : ""}
    <p>${esc(rep.summary)}</p>
    <p><b>Mood trend:</b> ${esc(rep.mood_trend)}</p>
    ${list("What lifts you", rep.mood_drivers?.lifts)}
    ${list("What drains you", rep.mood_drivers?.drains)}
    ${rep.themes?.length ? `<h4>Themes</h4><div class="tags">${rep.themes.map((t) => `<span class="tag">${esc(t)}</span>`).join("")}</div>` : ""}
    ${list("Habit insights", rep.habit_insights)}
    ${list("Suggestions for this week", rep.suggestions, true)}
    ${list("Action items from your journal", rep.action_items, true)}`;
  $$("#coach-report .add-todo").forEach((b) => b.addEventListener("click", async () => {
    await addTodo(b.dataset.text, { source: "journal" });
    b.disabled = true; b.textContent = "✔ added";
  }));
}

$("#run-coach").addEventListener("click", async (e) => {
  const btn = e.target;
  btn.disabled = true; btn.textContent = "Thinking…";
  try {
    renderCoach(await api("/api/coach", { method: "POST" }));
    loadInsights();
  } catch (err) {
    toast(err.message);
  } finally {
    btn.disabled = false; btn.textContent = "Run coach";
  }
});

// ---------- Boot ----------
window.addEventListener("unhandledrejection", (e) => toast(e.reason?.message || "Something went wrong"));
setTimer(25);
const tabFromHash = () => (loaders[location.hash.slice(1)] ? location.hash.slice(1) : "today");
window.addEventListener("hashchange", () => {
  if (!$(`#tab-${tabFromHash()}`).classList.contains("active")) showTab(tabFromHash());
});
showTab(tabFromHash());
