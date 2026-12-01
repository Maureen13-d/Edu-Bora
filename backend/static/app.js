// Edu-Bora single-page app. Plain JavaScript, no build step.
const $app = document.getElementById("app");
const $nav = document.getElementById("nav");
let session = JSON.parse(localStorageGet("edubora") || "null");
let charts = [];

function localStorageGet(k) { try { return localStorage.getItem(k); } catch { return null; } }
function localStorageSet(k, v) { try { v === null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch {} }
function esc(s) { return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
function pct(m) { return m == null ? "–" : Math.round(m * 100) + "%"; }
function bandPill(b) { return `<span class="pill ${b.code}" title="${esc(b.label)}">${esc(b.label)}</span>`; }
function toast(msg) { const t = document.getElementById("toast"); t.textContent = msg; t.classList.remove("hidden"); setTimeout(() => t.classList.add("hidden"), 3500); }
function sourceLabel(src) { return src === "mock" ? "Sample content (no AI connected)" : src === "authored" ? "Edu-Bora lesson" : src.startsWith("teacher") ? "Edited by teacher" : "AI-generated · " + src.split(":")[0]; }

async function api(path, opts = {}) {
  const headers = { "Content-Type": "application/json" };
  if (session?.token) headers.Authorization = "Bearer " + session.token;
  const res = await fetch(path, { ...opts, headers, body: opts.body ? JSON.stringify(opts.body) : undefined });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && path !== "/api/auth/login") { logout(); throw new Error("Please sign in again"); }
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail || data));
  return data;
}

function setNav(items, active) {
  if (!items.some(([k]) => k === "funders")) {
    const i = items.findIndex(([k]) => k === "analytics");
    items = [...items];
    items.splice(i < 0 ? items.length : i, 0, ["funders", "Funder view"]);
  }
  $nav.innerHTML = items.map(([k, label]) => `<button data-k="${k}" class="${k === active ? "active" : ""}">${label}</button>`).join("")
    + (session ? `<button data-k="logout">Sign out</button>` : "");
  $nav.querySelectorAll("button").forEach(b => b.onclick = () => go(b.dataset.k));
}

function clearCharts() { charts.forEach(c => c.destroy()); charts = []; }

const TEACHER_NAV = [["home", "Class"], ["insights", "Insights"], ["library", "Resource library"], ["analytics", "Education data"]];
let routeToken = 0;  // increases on every navigation; slow pages check it before drawing
function go(route, arg) {
  routeToken++;
  stopAslPlayer();
  studyTimer.stop();
  clearCharts();
  window.scrollTo(0, 0);
  if (route === "logout") return logout();
  if (route === "analytics") return viewAnalytics();
  const hash = route === "brief" ? "#brief/" + arg : route === "funders" ? "#funders" : route === "analytics" ? "#analytics" : "";
  if (location.hash !== hash) history.replaceState(null, "", hash || location.pathname);
  if (route === "funders") return viewFunders(arg);
  if (route === "brief") return viewBrief(arg);
  if (!session) return viewLogin();
  if (session.role === "teacher") {
    if (route === "library") return viewLibrary(arg);
    if (route === "insights") return viewInsights();
    if (route === "resource") return viewResource(arg);
    if (route === "student") return viewTeacherStudent(arg);
    return viewTeacherHome();
  }
  if (route === "lesson") return viewLesson(arg);
  if (route === "signready") return viewStudentSignReady(arg);
  if (route === "mymodel") return viewMyModel();
  return viewStudentHome();
}

function logout() { session = null; localStorageSet("edubora", null); viewLogin(); }

// ---------------- login ----------------
function viewLogin() {
  setNav([["analytics", "Education data"]], "");
  $app.innerHTML = `
  <div class="login-wrap">
    <div class="card">
      <div class="login-logo"><img src="/static/logo.svg" alt=""><div class="wm">Edu-Bora</div><div class="tg">One curriculum. Many learning experiences.</div></div>
      <h1 style="margin:0">Welcome</h1>
      <p class="muted">Kenya CBC Integrated Science, Grades 7–9. Lessons adapt to each learner's interests, level and language, and teachers stay in control.</p>
      <h3 style="margin-top:16px">Try the demo</h3>
      <div class="demo-btns">
        <button class="btn" data-u="amina">Student: Amina</button>
        <button class="btn" data-u="brian">Student: Brian</button>
        <button class="btn secondary" data-u="sim_faith">Student with history: Faith (simulated)</button>
        <button class="btn secondary" data-u="teacher">Teacher: Mrs. Achieng</button>
      </div>
      <details style="margin-top:14px"><summary class="muted small">Sign in with a username</summary>
        <label>Username</label><input id="u">
        <label>Password</label><input id="p" type="password">
        <button class="btn" id="login" style="margin-top:12px">Sign in</button>
      </details>
      <p class="muted small" style="margin-top:14px">Demo password: demo1234</p>
    </div>
    <div class="card">
      <h3>For funders and programme officers</h3>
      <p class="muted small">Which countries to help first, how fast each is improving, and what to fund there, with the evidence behind it. No sign-in needed.</p>
      <button class="btn secondary" onclick="go('funders')">Open the funder view</button>
    </div>
  </div>`;
  $app.querySelectorAll("[data-u]").forEach(b => b.onclick = () => doLogin(b.dataset.u, "demo1234"));
  document.getElementById("login").onclick = () => doLogin(document.getElementById("u").value, document.getElementById("p").value);
}

async function doLogin(u, p) {
  try {
    session = await api("/api/auth/login", { method: "POST", body: { username: u, password: p } });
    localStorageSet("edubora", JSON.stringify(session));
    go("home");
  } catch (e) { toast(e.message); }
}

// ---------------- shared look ----------------
const INTEREST_META = {
  sports: ["⚽", "Sports"], technology: ["💻", "Technology"], music_arts: ["🎨", "Music & art"],
  farming_nature: ["🌱", "Farming & nature"], business: ["🛒", "Business"], health: ["🩺", "Health"], general: ["🏠", "Everyday life"],
};
const STRAND_META = {
  "Scientific Investigation": ["🔬", "#e1ebfb", "#4a7fd4"],
  "Mixtures, Elements and Compounds": ["🧪", "#ffe6ee", "#ff7aa2"],
  "Living Things and their Environment": ["🌿", "#dcf3e8", "#2f9e6e"],
  "Force and Energy": ["⚡", "#fff4d6", "#ffc24b"],
};
const strandMeta = (s) => STRAND_META[s] || ["📘", "#ece6ff", "#7b5cd6"];
function fmtMinutes(m) {
  m = Math.round(m || 0);
  if (m < 60) return `${m} min`;
  return `${Math.floor(m / 60)} h ${m % 60 ? (m % 60) + " m" : ""}`.trim();
}
const ACACIA = `<svg class="acacia" viewBox="0 0 320 120" preserveAspectRatio="xMaxYMax meet" aria-hidden="true"><g fill="#2a1f5c">
  <path d="M150 120 L156 70 L138 54 L145 51 L160 64 L169 44 L176 46 L166 72 L172 120Z"/><ellipse cx="160" cy="46" rx="82" ry="14"/><ellipse cx="192" cy="37" rx="46" ry="10"/>
  <path d="M262 120 l3 -30 l-10 -10 h5 l7 8 l6 -14 h4 l-7 18 l3 28z"/><ellipse cx="268" cy="78" rx="38" ry="8"/></g></svg>`;

// Counts visible time on a lesson and reports it in small steps.
const studyTimer = {
  id: null, pending: 0, total: 0, last: 0, iv: null, el: null,
  async start(subStrandId, resourceId, el) {
    this.stop();
    this.el = el;
    try { this.id = (await api("/api/student/study/start", { method: "POST", body: { sub_strand_id: subStrandId, resource_id: resourceId } })).session_id; }
    catch { return; }
    this.total = 0; this.pending = 0; this.last = Date.now();
    this.iv = setInterval(() => this.tick(), 1000);
  },
  tick() {
    const t = Date.now(), dt = (t - this.last) / 1000; this.last = t;
    if (document.visibilityState === "visible" && dt < 5) { this.pending += dt; this.total += dt; }
    if (this.el) this.el.textContent = `⏱ ${Math.floor(this.total / 60)}:${String(Math.floor(this.total % 60)).padStart(2, "0")} on this lesson`;
    if (this.pending >= 60) this.flush();
  },
  flush(keepalive = false) {
    if (!this.id || this.pending < 1 || !session) return;
    const seconds = Math.round(this.pending); this.pending = 0;
    fetch(`/api/student/study/${this.id}`, { method: "POST", keepalive, headers: { "Content-Type": "application/json", Authorization: "Bearer " + session.token }, body: JSON.stringify({ seconds }) }).catch(() => {});
  },
  stop() { if (this.iv) clearInterval(this.iv); this.iv = null; this.flush(true); this.id = null; this.el = null; },
};
window.addEventListener("pagehide", () => studyTimer.flush(true));

function calendarHtml(cal) {
  const day = 86400000, today = new Date(cal.today + "T00:00:00");
  let start = new Date(cal.start + "T00:00:00");
  start = new Date(start - ((start.getDay() + 6) % 7) * day);           // back to Monday
  const cells = [], months = [];
  let col = 0, lastMonth = -1;
  for (let d = new Date(start); d <= new Date(+today + ((7 - ((today.getDay() + 6) % 7)) - 1) * day); d = new Date(+d + day)) {
    const iso = d.toISOString().slice(0, 10), info = cal.days[iso];
    if ((d.getDay() + 6) % 7 === 0) { if (d.getMonth() !== lastMonth) { months.push([col, d.toLocaleString(undefined, { month: "short" })]); lastMonth = d.getMonth(); } col++; }
    const n = info ? info.sessions : 0, lvl = n >= 4 ? 4 : n;
    const future = d > today;
    cells.push(`<div class="d ${future ? "future" : lvl ? "l" + lvl : ""} ${iso === cal.today ? "today" : ""}" title="${future ? "" : `${iso}: ${n} session${n === 1 ? "" : "s"}${info ? ", " + fmtMinutes(info.minutes) : ""}`}"></div>`);
  }
  const monthRow = Array.from({ length: col }, (_, i) => { const m = months.find(x => x[0] === i); return `<span>${m ? m[1] : ""}</span>`; }).join("");
  return `<div class="cal-months" style="grid-template-columns:repeat(${col},1fr)">${monthRow}</div>
    <div class="cal" style="grid-template-columns:repeat(${col},1fr)">${cells.join("")}</div>
    <div class="cal-legend">Less <span class="d" style="background:#efecfa"></span><span class="d" style="background:#cbbcf6"></span><span class="d" style="background:#9d84ea"></span><span class="d" style="background:#6b4bd0"></span><span class="d" style="background:#3b2a7a"></span> More</div>`;
}

// ---------------- student ----------------
async function viewStudentHome() {
  const token = routeToken;
  setNav([["home", "My learning"], ["analytics", "Education data"]], "home");
  const me = await api("/api/me");
  if (token !== routeToken) return;
  if (!me.profile) return viewOnboarding();
  if (!me.profile.diagnostic_done) return viewDiagnostic();
  const p = await api("/api/student/progress");
  if (token !== routeToken) return;
  const rec = p.recommendation, st = p.study;
  const byStrand = {};
  p.topics.forEach(t => (byStrand[t.strand] ??= []).push(t));
  const interests = p.profile.interests?.length ? p.profile.interests : [p.profile.interest];
  $app.innerHTML = `
    <section class="hero">
      ${ACACIA}<div class="ground"></div>
      <div class="hero-in">
        ${avatarSvg(p.profile.avatar, 96)}
        <div>
          <h1>Hi ${esc(session.display_name)}!</h1>
          <p>Grade ${p.profile.grade} Integrated Science · learning through ${interests.map(i => INTEREST_META[i]?.[0] || "").join(" ")}</p>
          <div class="stickers">
            <span class="sticker">${st.streak_days ? `🔥 ${st.streak_days}-day streak` : "🔥 Start a streak today"}</span>
            <span class="sticker">⏱ ${fmtMinutes(st.total_minutes)} studied</span>
            <span class="sticker">📅 ${st.sessions_this_month} sessions this month</span>
          </div>
        </div>
      </div>
    </section>
    <div class="home-grid">
      <div>
        ${recCard(rec)}
        ${planHtml(p.plan)}
        ${Object.entries(byStrand).map(([strand, ts]) => { const [emo, soft] = strandMeta(strand); return `
          <div class="strand-head"><span class="badge" style="background:${soft}">${emo}</span><h2>${esc(strand)}</h2></div>
          <div class="grid">${ts.map(t => `
            <div class="card topic" data-id="${t.id}" tabindex="0" role="button">
              <div class="row spread"><span class="muted small">${t.number}</span>${t.restricted ? `<span class="pill gray">With your teacher</span>` : bandPill(t.band)}</div>
              <h3 style="margin:6px 0 10px">${esc(t.title)}</h3>
              <div class="bar"><span style="width:${(t.mastery || 0) * 100}%"></span></div>
              <div class="muted small" style="margin-top:4px">Mastery ${pct(t.mastery)}</div>
            </div>`).join("")}</div>`; }).join("")}
        <p class="muted small" style="margin-top:20px">Levels follow the CBC rubric: Exceeds, Meets, Approaches or Below expectations.</p>
      </div>
      <aside>
        ${patternCard(p.pattern)}
        <div class="card">
          <h3>What I study most</h3>
          ${st.total_minutes > 0 ? `
            <div class="donut-wrap"><canvas id="studyDonut" height="220"></canvas>
              <div class="donut-center"><div><div style="font-size:22px">⏱</div><div class="t">${fmtMinutes(st.total_minutes)}</div><div class="muted small">in total</div></div></div></div>
            ${st.by_strand.map(b => `<div class="legend-row"><span class="sw" style="background:${strandMeta(b.strand)[2]}"></span>${strandMeta(b.strand)[0]} ${esc(b.strand)}<span class="m">${fmtMinutes(b.minutes)}</span></div>`).join("")}`
          : `<p class="muted">Open a lesson and your study time will appear here.</p>`}
        </div>
        <div class="card">
          <h3>My learning days</h3>
          <p class="muted small" style="margin:0 0 10px">${st.sessions_this_month} sessions this month. Each square is a day.</p>
          ${calendarHtml(st.calendar)}
        </div>
        <button class="btn secondary" id="edit-profile" style="width:100%">Change my avatar or interests</button>
      </aside>
    </div>`;
  bindRec(rec);
  bindPlan($app);
  $app.querySelectorAll(".topic").forEach(c => { c.onclick = () => go("lesson", { id: c.dataset.id }); c.onkeydown = e => { if (e.key === "Enter") c.click(); }; });
  document.getElementById("edit-profile").onclick = () => viewOnboarding(me.profile);
  if (st.total_minutes > 0) {
    charts.push(new Chart(document.getElementById("studyDonut"), {
      type: "doughnut",
      data: { labels: st.by_strand.map(b => b.strand), datasets: [{ data: st.by_strand.map(b => b.minutes), backgroundColor: st.by_strand.map(b => strandMeta(b.strand)[2]), borderWidth: 3, borderColor: "#fff" }] },
      options: { cutout: "68%", plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => ` ${fmtMinutes(c.raw)}` } } } },
    }));
  }
}

function recCard(rec) {
  if (!rec || rec.action === "complete") return `<div class="card rec"><h3>🎉 ${esc(rec?.reason || "All done")}</h3></div>`;
  const verb = { assigned: "📌 From your teacher", review_prerequisite: "🧱 Build the base first", restudy: "🔁 Try again, step by step", practise: "💪 Practise", start: "🚀 Start next" }[rec.action] || "Next";
  return `<div class="card rec"><div class="row spread" style="align-items:flex-start"><div style="flex:1;min-width:220px">
      <div class="small" style="font-weight:800;color:var(--ae)">${verb}</div>
      <h2>${esc(rec.title)} <span class="muted small">Grade ${rec.grade}</span></h2>
      <div>${esc(rec.reason)}</div>
      ${rec.focus?.length ? `<div class="muted small" style="margin-top:6px">Focus on: ${rec.focus.map(f => esc(f.text)).join("; ")}</div>` : ""}
    </div><button class="btn sun" id="rec-go">Let's go (${esc(rec.level)})</button></div></div>`;
}
function patternCard(pt) {
  if (!pt || pt.style === "new") return `<div class="card pattern"><h3>🧠 How I learn</h3><p class="small" style="margin:0">Answer the quick checks in your lessons and Edu-Bora will learn how you learn best.</p>
    <button class="btn small secondary" style="margin-top:10px" onclick="go('mymodel')">What Edu-Bora thinks about me</button></div>`;
  const msg = { flying: ["🚀", "You get most quick checks right first time, so your lessons now stretch you a bit further."],
                steady: ["🌱", "You often get there with a clue. Lessons stay at your level, with clues when you need them."],
                needs_support: ["🤝", "Clues are helping you a lot right now, so lessons give you simpler steps and more examples first."] }[pt.style];
  return `<div class="card pattern"><h3>🧠 How I learn</h3>
    <div class="pt-row"><div class="pt-big">${Math.round(pt.first_try_rate * 100)}%</div><div class="small">of my last ${pt.checks} quick checks right first time</div></div>
    <p class="small" style="margin:8px 0 0">${msg[0]} ${msg[1]}</p>
    <button class="btn small secondary" style="margin-top:10px" onclick="go('mymodel')">What Edu-Bora thinks about me</button></div>`;
}
const PLAN_ICON = { assigned: "📌", review_prerequisite: "🧱", restudy: "🔁", practise: "💪", start: "🚀" };
function planHtml(plan, title = "My learning plan") {
  const rest = (plan || []);
  if (rest.length < 2) return "";
  return `<div class="card plan"><h3>${esc(title)}</h3>
    <p class="muted small" style="margin:0 0 8px">Every topic to work on, in the best order. Topics that others build on come first.</p>
    <ol class="plan-list">${rest.map((r, i) => `<li><button class="plan-item ${i === 0 ? "now" : ""}" data-id="${r.sub_strand_id}" data-level="${esc(r.level)}">
      <span class="plan-ico">${PLAN_ICON[r.action] || "•"}</span>
      <span class="plan-txt"><b>${esc(r.title)}</b>${r.grade ? ` <span class="muted small">Grade ${r.grade}</span>` : ""}<br>
        <span class="small">${esc(r.action === "review_prerequisite" ? `Foundation for ${r.for_topic || "a weak topic"}` : r.reason)}</span></span>
      <span class="plan-go">${i === 0 ? "Start" : "Open"} ›</span></button></li>`).join("")}</ol></div>`;
}
function bindPlan(root) { root.querySelectorAll(".plan-item").forEach(b => b.onclick = () => go("lesson", { id: b.dataset.id, level: b.dataset.level })); }
function bindRec(rec) { const b = document.getElementById("rec-go"); if (b) b.onclick = () => go("lesson", { id: rec.sub_strand_id, level: rec.level }); }

async function viewOnboarding(existing) {
  setNav([["analytics", "Education data"]], "");
  const opts = await api("/api/options");
  const state = {
    step: 0, avatar: existing?.avatar || null, grade: existing?.grade || 7,
    interests: new Set(existing?.interests?.length ? existing.interests : []), language: existing?.language || "en",
    difficult: new Set(existing?.difficult_topics || []),
  };
  const steps = ["avatar", "grade", "interests", "language", "hard"];
  let hardToken = 0;
  async function render() {
    const s = steps[state.step];
    const head = `<div class="steps">${steps.map((_, i) => `<span class="${i <= state.step ? "done" : ""}"></span>`).join("")}</div>`;
    let body = "";
    if (s === "avatar") body = `<h1>Pick your buddy</h1><p class="muted">Your buddy appears on your home page.</p>
      <div class="avatar-grid">${opts.avatars.map(a => `<button class="avatar-pick ${state.avatar === a ? "on" : ""}" data-a="${a}">${avatarSvg(a, 76)}${esc(AVATARS[a].name)}</button>`).join("")}</div>`;
    if (s === "grade") body = `<h1>Which grade are you in?</h1>
      <div class="tile-grid">${[7, 8, 9].map(g => `<button class="tile-pick ${state.grade === g ? "on" : ""}" data-g="${g}"><span class="e">${["🌱", "🌿", "🌳"][g - 7]}</span>Grade ${g}</button>`).join("")}</div>`;
    if (s === "interests") body = `<h1>What do you love?</h1><p class="muted">Pick up to 3. Your lessons use examples from these, and you can switch between them in any lesson.</p>
      <div class="tile-grid">${Object.keys(opts.interests).map(k => { const on = state.interests.has(k); return `<button class="tile-pick ${on ? "on" : ""}" data-i="${k}" ${!on && state.interests.size >= 3 ? "disabled" : ""}><span class="e">${INTEREST_META[k]?.[0] || "⭐"}</span>${esc(INTEREST_META[k]?.[1] || opts.interests[k])}</button>`; }).join("")}</div>`;
    if (s === "language") body = `<h1>Which language do you prefer?</h1>
      <div class="tile-grid">${Object.entries(opts.languages).map(([k, v]) => `<button class="tile-pick ${state.language === k ? "on" : ""}" data-l="${k}"><span class="e">${k === "sw" ? "🗣️" : "💬"}</span>${esc(v)}</button>`).join("")}</div>`;
    if (s === "hard") body = `<h1>Any Grade ${state.grade} topics you find hard?</h1><p class="muted">Optional. We'll give these extra support.</p><div class="chips" id="hard"><span class="muted">Loading Grade ${state.grade} topics…</span></div>`;
    const canNext = (s === "avatar" && state.avatar) || (s === "interests" && state.interests.size > 0) || ["grade", "language", "hard"].includes(s);
    $app.innerHTML = `<div class="wizard card">${head}${body}
      <div class="row spread" style="margin-top:20px">
        <button class="btn secondary" id="back" ${state.step === 0 ? "style='visibility:hidden'" : ""}>Back</button>
        <button class="btn ${s === "hard" ? "sun" : ""}" id="next" ${canNext ? "" : "disabled"}>${s === "hard" ? (existing?.diagnostic_done ? "Save" : "Start my check-in quiz") : "Next"}</button>
      </div></div>`;
    $app.querySelectorAll("[data-a]").forEach(b => b.onclick = () => { state.avatar = b.dataset.a; render(); });
    $app.querySelectorAll("[data-g]").forEach(b => b.onclick = () => { if (state.grade !== Number(b.dataset.g)) state.difficult.clear(); state.grade = Number(b.dataset.g); render(); });
    $app.querySelectorAll("[data-i]").forEach(b => b.onclick = () => { state.interests.has(b.dataset.i) ? state.interests.delete(b.dataset.i) : state.interests.add(b.dataset.i); render(); });
    $app.querySelectorAll("[data-l]").forEach(b => b.onclick = () => { state.language = b.dataset.l; render(); });
    document.getElementById("back").onclick = () => { state.step--; render(); };
    document.getElementById("next").onclick = async () => {
      if (s !== "hard") { state.step++; return render(); }
      try {
        await api("/api/student/profile", { method: "POST", body: { grade: state.grade, interests: [...state.interests], avatar: state.avatar, language: state.language, difficult_topics: [...state.difficult] } });
        existing?.diagnostic_done ? go("home") : viewDiagnostic();
      } catch (e) { toast(e.message); }
    };
    if (s === "hard") {
      const mine = ++hardToken, grade = state.grade;        // ignore answers for an earlier grade
      const topics = await api("/api/curriculum/" + grade);
      if (mine !== hardToken || grade !== state.grade || steps[state.step] !== "hard") return;
      const el = document.getElementById("hard");
      el.innerHTML = topics.filter(t => !t.restricted).map(t => `<button class="chip ${state.difficult.has(t.id) ? "on" : ""}" data-id="${t.id}">${strandMeta(t.strand)[0]} ${esc(t.title)}</button>`).join("");
      el.querySelectorAll(".chip").forEach(c => c.onclick = () => { c.classList.toggle("on"); c.classList.contains("on") ? state.difficult.add(c.dataset.id) : state.difficult.delete(c.dataset.id); });
    }
  }
  render();
}

async function viewDiagnostic() {
  const qs = await api("/api/student/diagnostic");
  $app.innerHTML = `
    <div class="card wizard">
      <h1>Quick check-in 🧭</h1>
      <p class="muted">${qs.length} questions, one per topic. This isn't a test: it helps Edu-Bora choose where you start.</p>
      ${qs.map((q, i) => `<div style="margin-top:18px"><div class="small" style="font-weight:800;color:var(--jacaranda)">${esc(q.topic)}</div><b>${i + 1}. ${esc(q.question)}</b>
        ${q.options.map((o, j) => `<label class="choice"><input type="radio" name="${q.id}" value="${j}"> ${esc(o)}</label>`).join("")}</div>`).join("")}
      <button class="btn sun" id="submit" style="margin-top:16px">See my starting point</button>
    </div>`;
  document.getElementById("submit").onclick = async () => {
    const answers = {};
    qs.forEach(q => { const c = $app.querySelector(`input[name="${q.id}"]:checked`); answers[q.id] = c ? Number(c.value) : null; });
    try {
      const r = await api("/api/student/diagnostic", { method: "POST", body: { answers } });
      $app.innerHTML = `<div class="card wizard">
        <h1>You got ${r.score} of ${r.total} ✨</h1><p class="muted">Here's where you start. Topics you missed get simpler explanations first.</p>
        ${r.results.map(x => `<div class="row spread" style="padding:8px 0;border-bottom:1px solid var(--line)"><span>${esc(x.topic)}</span><span class="pill ${x.correct ? "EE" : "AE"}">${x.correct ? "Got it" : "Let's work on it"}</span></div>`).join("")}
        <div style="margin-top:14px">${planHtml(r.plan, "Your learning plan") || recCard(r.recommendation)}</div><button class="btn secondary" onclick="go('home')">Go to my home page</button></div>`;
      bindRec(r.recommendation);
      bindPlan($app);
    } catch (e) { toast(e.message); }
  };
}

async function viewLesson({ id, level, interest }) {
  const token = routeToken;
  setNav([["home", "My learning"], ["analytics", "Education data"]], "home");
  $app.innerHTML = `<div class="card"><p>Getting your lesson ready… <span class="muted">If nobody has learned this with your interests yet, the AI writes a new one. Otherwise it reuses one from the library.</span></p></div>`;
  let L;
  const q = new URLSearchParams(); if (level) q.set("level", level); if (interest) q.set("interest", interest);
  try { L = await api(`/api/student/lesson/${id}` + (q.toString() ? "?" + q : "")); }
  catch (e) { $app.innerHTML = `<div class="card">${esc(e.message)}</div>`; return; }
  if (token !== routeToken) return;
  if (!L.available) {
    $app.innerHTML = `<div class="card"><h1>${esc(L.topic.title)}</h1><p class="notice">${esc(L.message)}</p><button class="btn secondary" onclick="go('home')">Back</button></div>`;
    return;
  }
  const r = L.resource, c = r.content, [emo, soft] = strandMeta(L.topic.strand);
  $app.innerHTML = `
    <div class="row spread"><button class="btn secondary" onclick="go('home')">← My learning</button><span class="timer" id="timer">⏱ 0:00 on this lesson</span></div>
    <div class="card" style="margin-top:12px;background:linear-gradient(0deg,#fff 40%,${soft})">
      <div class="row" style="gap:6px">
        <span class="pill">${esc(sourceLabel(r.source))}</span>
        <span class="pill ${r.status === "approved" ? "EE" : "warn"}">${r.status === "approved" ? "Teacher-approved" : "Waiting for teacher review"}</span>
        <span class="pill gray">${L.reused ? "♻ From the library" : "✨ Made for you"}</span>
        <span class="pill gray">${esc(L.level)} level</span>
      </div>
      <h1 style="margin-top:10px">${emo} ${esc(c.title)}</h1>
      ${L.sign_ready_id ? `<button class="btn sr-btn" id="sr-open">🖐️ Simple words + pictures</button>` : ""}
      ${L.interests && L.interests.length > 1 ? `<div class="row" style="margin:6px 0 10px"><span class="small" style="font-weight:800">Examples about:</span>
        <div class="chips">${L.interests.map(i => `<button class="chip ${i === L.interest ? "on" : ""}" data-int="${i}">${INTEREST_META[i]?.[0] || ""} ${esc(INTEREST_META[i]?.[1] || i)}</button>`).join("")}</div></div>` : ""}
      <p style="font-size:18px">${esc(c.hook)}</p>
      ${(c.sections || []).length ? `<div class="learn-map"><div class="small" style="font-weight:800">In this lesson you will learn:</div>
        <ol>${c.sections.map(s => `<li>${esc(s.heading)}</li>`).join("")}</ol></div>` : ""}
    </div>
    ${aslCardHtml()}
    ${stepsHtml(c.sections || [])}
    ${(TOPIC_FIGURES[id] || []).length ? `<h2 class="sec-h">🔎 Look closer <span class="muted small">tap the drawings</span></h2>
      ${TOPIC_FIGURES[id].map((k, i) => `<div class="card">${figureHtml(k, i)}</div>`).join("")}` : ""}
    ${c.real_world_example ? `<div class="card realworld"><div class="rw-ico">🌍</div><div><h3>In real life</h3><div class="section-body">${esc(c.real_world_example)}</div></div></div>` : ""}
    ${simHtml(L.simulation)}
    <div class="card takeaways"><h2>✅ Lesson takeaways</h2>
      <ul class="tk-list">${(c.key_points || []).map(k => `<li>${esc(k)}</li>`).join("")}</ul>
      ${c.sdg12_connection ? `<p class="tk-sdg">♻️ ${esc(c.sdg12_connection)}</p>` : ""}</div>
    ${(c.flashcards || []).length ? `<h2 class="sec-h">🃏 Test yourself <span class="muted small">tap a card to flip it</span></h2><div class="flashcards">${c.flashcards.map((f, i) => `<button class="flash" data-i="${i}">${esc(f.front)}</button>`).join("")}</div>` : ""}
    <h2 class="sec-h">Quiz time 🎯</h2>
    <div class="card" id="quiz">${c.quiz.map((q, i) => `<div style="margin-bottom:14px"><b>${i + 1}. ${esc(q.question)}</b>
      ${q.options.map((o, j) => `<label class="choice" data-q="${i}" data-o="${j}"><input type="radio" name="q${i}" value="${j}"> ${esc(o)}</label>`).join("")}<div class="muted small expl" id="ex${i}"></div></div>`).join("")}
      <button class="btn sun" id="submit">Check my answers</button></div>
    <div id="result"></div>`;
  studyTimer.start(id, r.id, document.getElementById("timer"));
  mountAslPlayer();
  const srBtn = document.getElementById("sr-open");
  if (srBtn) srBtn.onclick = () => go("signready", { id: L.sign_ready_id, lesson: { id, level: L.level, interest: L.interest } });
  $app.querySelectorAll("[data-int]").forEach(b => b.onclick = () => go("lesson", { id, level: L.level, interest: b.dataset.int }));
  const showStep = bindSteps($app, c.sections || [], r.id);
  window.__showStep = showStep;
  if (!L.restricted) { mountCompanion(r.id, L.topic.title, 0); setCompanionStep(0, c.sections?.[0]?.heading); }
  bindFigures($app);
  bindSim($app);
  $app.querySelectorAll(".flash").forEach(el => el.onclick = () => {
    const f = c.flashcards[el.dataset.i]; const back = el.classList.toggle("back"); el.textContent = back ? f.back : f.front;
  });
  document.getElementById("submit").onclick = async () => {
    const answers = c.quiz.map((_, i) => { const x = $app.querySelector(`input[name="q${i}"]:checked`); return x ? Number(x.value) : null; });
    try {
      const res = await api(`/api/student/quiz/${r.id}`, { method: "POST", body: { answers } });
      res.results.forEach(x => {
        $app.querySelectorAll(`.choice[data-q="${x.index}"]`).forEach(el => {
          const o = Number(el.dataset.o);
          if (o === x.correct_index) el.classList.add("correct"); else if (o === x.given) el.classList.add("wrong");
        });
        const ex = document.getElementById("ex" + x.index);
        if (x.correct) { ex.textContent = "✔ " + x.explanation; return; }
        const si = (c.sections || []).findIndex(s => (s.outcome_ids || []).includes(x.outcome_id));
        ex.innerHTML = `✘ ${x.why_not ? esc(x.why_not) + " " : ""}${esc(x.explanation)}
          ${si >= 0 && showStep ? `<button class="btn small secondary revisit" data-step="${si}">↩ Revisit step ${si + 1}: ${esc(c.sections[si].heading)}</button>` : ""}`;
      });
      document.getElementById("submit").disabled = true;
      $app.querySelectorAll(".revisit").forEach(b => b.onclick = () => showStep(b.dataset.step));
      document.getElementById("result").innerHTML = `
        <div class="card" style="text-align:center"><h2 style="margin-top:0">${res.score === res.total ? "🏆" : res.score >= res.total / 2 ? "⭐" : "💪"} ${res.score} / ${res.total} correct</h2>
          <p>Your mastery of this topic: <b>${pct(res.mastery_before)}</b> → <b>${pct(res.mastery_after)}</b> ${bandPill(res.band)}</p></div>
        ${recCard(res.recommendation)}`;
      bindRec(res.recommendation);
      document.getElementById("result").scrollIntoView({ behavior: "smooth" });
    } catch (e) { toast(e.message); }
  };
}

// ---------------- lesson steps, pictures, simulations ----------------
function stepsHtml(sections) {
  if (!sections.length) return "";
  return `<div class="lsteps" id="steps">
    <div class="lsteps-top"><span class="lsteps-count" id="steps-count">Step 1 of ${sections.length}</span>
      <div class="lsteps-dots">${sections.map((s, i) => `<button class="dot ${i === 0 ? "on" : ""}" data-go="${i}" aria-label="Step ${i + 1}: ${esc(s.heading)}"></button>`).join("")}</div></div>
    ${sections.map((s, i) => `<section class="step ${i === 0 ? "" : "hidden"}" data-step="${i}">
      <h2 class="step-title">${esc(s.heading)}</h2>
      <div class="step-grid ${s.picture ? "" : "solo"}">
        <div class="step-body">${sentences(s.body).map(t => `<span class="sent">${esc(t)}</span>`).join(" ")}</div>
        ${s.picture ? pictureHtml(s.picture, false) : ""}
      </div>
      ${s.try_it ? `<div class="tryit" data-step="${i}"><div class="tryit-q">✋ Quick check: ${esc(s.try_it.question)}</div>
        <div class="tryit-opts">${s.try_it.options.map((o, j) => `<button class="tryit-opt" data-o="${j}">${esc(o)}</button>`).join("")}</div>
        <div class="tryit-fb" aria-live="polite"></div></div>` : ""}
      <div class="step-nav">${i > 0 ? `<button class="btn secondary" data-go="${i - 1}">← Back</button>` : "<span></span>"}
        ${i < sections.length - 1 ? `<button class="btn" data-go="${i + 1}">Next step →</button>` : `<button class="btn sun" data-go="done">On to the quiz ✓</button>`}</div>
    </section>`).join("")}</div>`;
}

function sentences(text) { return String(text || "").split(/(?<=[.!?])\s+/).filter(Boolean); }
const STOP = new Set("the a an of to in on and or is are it its this that with for from by as at be your you what which why how into than then".split(" "));
function words(t) { return new Set(String(t).toLowerCase().match(/[a-z0-9]+/g)?.filter(w => w.length > 2 && !STOP.has(w)) || []); }
function clueIndex(stepEl, q) {   // the sentence in this step that best leads to the right answer
  const target = new Set([...words(q.options[q.answer_index]), ...words(q.question)]);
  let best = -1, bestScore = 0;
  stepEl.querySelectorAll(".sent").forEach((el, i) => {
    const w = words(el.textContent); let sc = 0; w.forEach(x => { if (target.has(x)) sc += 1; });
    if (sc > bestScore) { bestScore = sc; best = i; }
  });
  return best;
}

function bindSteps(root, sections, resourceId) {
  const box = root.querySelector("#steps");
  if (!box) return;
  const show = (i) => {
    if (i === "done") return root.querySelector("#quiz")?.scrollIntoView({ behavior: "smooth", block: "start" });
    i = Number(i);
    box.querySelectorAll(".step").forEach(el => el.classList.toggle("hidden", Number(el.dataset.step) !== i));
    box.querySelectorAll(".dot").forEach((d, j) => { d.classList.toggle("on", j === i); d.classList.toggle("seen", j < i); });
    box.querySelector("#steps-count").textContent = `Step ${i + 1} of ${sections.length}`;
    if (typeof setCompanionStep === "function") setCompanionStep(i, sections[i]?.heading);
    box.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  box.querySelectorAll("[data-go]").forEach(b => b.onclick = () => show(b.dataset.go));
  box.querySelectorAll(".tryit").forEach(t => {
    const step = Number(t.dataset.step), q = sections[step].try_it, stepEl = t.closest(".step");
    let tries = 0, done = false; const wrongs = [];
    const fb = t.querySelector(".tryit-fb");
    const report = () => { if (resourceId) api(`/api/student/practice/${resourceId}`, { method: "POST", body: { step, attempts: tries, wrong_options: wrongs } }).catch(() => {}); };
    t.querySelectorAll(".tryit-opt").forEach(b => b.onclick = () => {
      if (done) return;
      const pick = Number(b.dataset.o), right = pick === q.answer_index, why = q.feedback?.[pick];
      tries++;
      stepEl.querySelectorAll(".sent").forEach(x => x.classList.remove("clue"));
      if (right) {
        done = true; b.classList.add("correct");
        t.querySelectorAll(".tryit-opt").forEach(x => x.disabled = true);
        fb.innerHTML = `<b>${tries === 1 ? "Yes, first time!" : "Yes, you got there!"}</b> ${esc(q.explanation || "")}`;
        return report();
      }
      b.classList.add("wrong"); b.disabled = true; wrongs.push(pick);
      if (tries === 1) {   // first slip: a clue from where the learner is, not a restart
        const i = clueIndex(stepEl, q);
        if (i >= 0) stepEl.querySelectorAll(".sent")[i].classList.add("clue");
        fb.innerHTML = `<b>Not quite.</b> ${why ? esc(why) + " " : ""}${i >= 0 ? "Clue: read the <mark>highlighted sentence</mark> again, then try once more." : "Read the step again, then try once more."}`;
      } else {             // second slip: show the way from their answer to the right one
        done = true;
        const ok = t.querySelector(`.tryit-opt[data-o="${q.answer_index}"]`);
        ok.classList.add("correct"); t.querySelectorAll(".tryit-opt").forEach(x => x.disabled = true);
        fb.innerHTML = `<b>Here's how to get there.</b> ${why ? esc(why) + " " : ""}The answer is <b>${esc(q.options[q.answer_index])}</b>: ${esc(q.explanation || "")}`;
        report();
      }
    });
  });
  bindPictures(box);
  return show;
}

function splitLabel(t) { const k = t.indexOf(": "); return k > 0 && k < 40 ? [t.slice(0, k), t.slice(k + 2)] : [t, ""]; }

function pictureHtml(p, staticView) {
  const title = p.title ? `<div class="pic-title">${esc(p.title)}</div>` : "";
  if (p.kind === "flow") {
    return `<figure class="pic flow ${staticView ? "all" : ""}" data-shown="1">${title}
      <ol class="flow-row">${p.items.map((t, i) => `<li class="flow-box ${i === 0 || staticView ? "in" : ""}"><span class="flow-n">${i + 1}</span>${esc(t)}</li>`).join("")}</ol>
      ${staticView ? "" : `<button class="btn small flow-next">Show what happens next ▸</button>`}</figure>`;
  }
  if (p.kind === "parts") {
    const split = p.items.map(splitLabel), hidden = !staticView && split.some(([, b]) => b);
    return `<figure class="pic parts">${title}${hidden ? `<div class="small muted">Tap a card to find out more</div>` : ""}
      <div class="parts-grid">${split.map(([a, b]) => b
        ? `<button class="part ${hidden ? "" : "open"}" aria-expanded="${!hidden}"><b>${esc(a)}</b><span>${esc(b)}</span></button>`
        : `<div class="part label"><b>${esc(a)}</b></div>`).join("")}</div></figure>`;
  }
  if (p.kind === "compare") {
    const col = (side, cls) => `<div class="cmp ${cls}"><div class="cmp-h">${esc(side.title || "")}</div><ul>${side.items.map(t => `<li>${esc(t)}</li>`).join("")}</ul></div>`;
    return `<figure class="pic compare">${title}<div class="cmp-row">${col(p.left, "l")}<div class="cmp-vs">vs</div>${col(p.right, "r")}</div></figure>`;
  }
  return "";
}

function bindPictures(root) {
  root.querySelectorAll(".pic.flow").forEach(f => {
    const btn = f.querySelector(".flow-next"); if (!btn) return;
    const boxes = f.querySelectorAll(".flow-box");
    btn.onclick = () => {
      let n = Number(f.dataset.shown);
      if (n >= boxes.length) { boxes.forEach((b, i) => b.classList.toggle("in", i === 0)); n = 1; }
      else { boxes[n].classList.add("in"); n++; }
      f.dataset.shown = n;
      btn.textContent = n >= boxes.length ? "Watch it again ↺" : "Show what happens next ▸";
    };
  });
  root.querySelectorAll("button.part").forEach(b => b.onclick = () => b.setAttribute("aria-expanded", b.classList.toggle("open")));
}

function simHtml(sim) {
  if (!sim) return "";
  return `<div class="card sim" id="sim"><div class="row spread"><div><h3 style="margin:0">🔬 Explore it yourself: ${esc(sim.title)}</h3>
      <p class="small" style="margin:4px 0 0">${esc(sim.prompt)}</p></div>
      <button class="btn" id="sim-open" data-url="${esc(sim.embed_url)}">Open the simulation</button></div>
    <div id="sim-frame"></div>
    <p class="small muted" style="margin:8px 0 0">${esc(sim.attribution)}. Needs internet. <a href="${esc(sim.page_url)}" target="_blank" rel="noopener">Open on PhET's website</a></p></div>`;
}

function bindSim(root) {
  const b = root.querySelector("#sim-open"); if (!b) return;
  b.onclick = () => {  // loaded only when asked for, so learners do not spend data by accident
    root.querySelector("#sim-frame").innerHTML = `<div class="sim-wrap"><iframe src="${b.dataset.url}" title="PhET simulation" allowfullscreen loading="lazy"></iframe></div>`;
    b.remove();
  };
}

// ---------------- teacher ----------------
function ringHtml(value, color, label) {
  const v = value == null ? 0 : Math.round(value * 100);
  return `<div><div class="ring" style="background:conic-gradient(${color} ${v * 3.6}deg,#efecfa 0)"><div>${value == null ? "–" : v + "%"}</div></div><div class="small" style="font-weight:800">${esc(label)}</div></div>`;
}

async function viewTeacherHome() {
  const token = routeToken;
  setNav(TEACHER_NAV, "home");
  const o = await api("/api/teacher/overview");
  if (token !== routeToken) return;
  const e = o.resource_efficiency, k = o.class, sp = k.spotlight;
  const support = o.students.filter(s => s.needs_support);
  const simCount = o.students.filter(s => s.is_simulated).length;
  const spot = (title, s, fmt) => s ? `<div class="spot" data-id="${s.id}" tabindex="0" role="button">${avatarSvg(s.avatar, 54)}<div><div class="small muted" style="font-weight:800">${title}</div>
      <div style="font-weight:800">${esc(s.name)} ${s.is_simulated ? `<span class="pill sim">Simulated</span>` : ""}</div><div class="v">${fmt(s.value)}</div></div></div>` :
    `<div class="spot"><div><div class="small muted" style="font-weight:800">${title}</div><div class="muted small">Not enough data yet</div></div></div>`;
  const gradeTotal = Object.values(k.grades).reduce((a, b) => a + b, 0) || 1;
  $app.innerHTML = `
    <div class="tband">
      <div><div class="muted small" style="font-weight:800">Mrs. Achieng's class · Integrated Science</div><h1>Class dashboard</h1></div>
      <div class="small" style="text-align:right">AI: <b>${o.ai.ready ? esc(o.ai.provider + (o.ai.model ? " · " + o.ai.model : "")) : "not connected (sample content)"}</b><br>
        <span class="muted">${simCount} of ${o.students.length} students are simulated demo data</span></div>
    </div>
    <div class="kpis">
      <div class="kpi"><div class="v">${o.students.length}</div><div class="l">Students</div></div>
      <div class="kpi"><div class="v" style="color:var(--jacaranda)">${pct(k.avg_mastery)}</div><div class="l">Average mastery</div></div>
      <div class="kpi"><div class="v" style="color:var(--be)">${support.length}</div><div class="l">Need support</div></div>
      <div class="kpi"><div class="v">${fmtMinutes(k.minutes_this_week)}</div><div class="l">Studied this week (${k.active_this_week} active)</div></div>
      <div class="kpi"><div class="v" style="color:var(--acacia)">${e.reuse_rate == null ? "–" : Math.round(e.reuse_rate * 100) + "%"}</div><div class="l">Lessons served from the library (${e.generations_avoided} AI runs saved)</div></div>
      <div class="kpi"><div class="v" style="color:var(--ae)">${e.awaiting_review}</div><div class="l">Lessons waiting for your review</div></div>
    </div>
    <div class="t-grid">
      <div class="card"><h3>Students by grade</h3>
        <div class="row" style="align-items:center;gap:18px">
          <div style="width:170px"><canvas id="gradeDonut" height="170"></canvas></div>
          <div class="grade-bars" style="flex:1;min-width:180px">${Object.entries(k.grades).map(([g, n], i) => `<div class="r"><span>${esc(g)}</span><div class="bar"><span style="width:${n / gradeTotal * 100}%;background:${["#7b5cd6", "#ff7aa2", "#2f9e6e", "#ffc24b"][i % 4]}"></span></div><span>${n}</span></div>`).join("")}</div>
        </div></div>
      <div class="card"><h3>Spotlight</h3><div class="spots">
        ${spot("Highest mastery", sp.top_mastery, v => pct(v))}
        ${spot("Most improved", sp.most_improved, v => "+" + pct(v))}
        ${spot("Most study time", sp.most_time, v => fmtMinutes(v))}
        ${spot("Needs the most support", sp.needs_most, v => pct(v))}
      </div></div>
      <div class="card"><h3>Quiz results by strand</h3><p class="muted small" style="margin-top:0">Each quiz attempt: mastered 80%+, getting there 50–79%, needs help below 50%.</p><canvas id="strandResults" height="210"></canvas></div>
      <div class="card"><h3>Average mastery by strand</h3><div class="rings" style="margin-top:12px">${Object.entries(k.strand_mastery).map(([s, v]) => ringHtml(v, strandMeta(s)[2], strandMeta(s)[0] + " " + s)).join("")}</div></div>
    </div>
    <div class="card" style="margin-top:16px"><h3>Students</h3><div class="table-wrap"><table>
      <tr><th></th><th>Name</th><th>Grade</th><th>Overall</th><th>Study time</th><th>Topics below expectations</th><th></th></tr>
      ${o.students.map(s => `<tr class="click" data-id="${s.id}"><td style="width:44px">${avatarSvg(s.avatar, 36)}</td><td><b>${esc(s.display_name)}</b> ${s.is_simulated ? `<span class="pill sim">Simulated</span>` : ""}</td>
        <td>${s.grade ?? "–"}</td><td>${bandPill(s.band)} <span class="muted small">${pct(s.avg_mastery)}</span></td><td class="small" style="white-space:nowrap">${fmtMinutes(s.study_minutes)}</td>
        <td class="small">${s.below_expectations.map(esc).join(", ") || "<span class='muted'>None</span>"}</td>
        <td>${s.needs_support ? `<span class="pill BE">Needs support</span>` : ""}</td></tr>`).join("")}
    </table></div></div>
    <div class="card"><h3>Hardest topics for this class</h3><canvas id="topicsChart"></canvas></div>`;
  $app.querySelectorAll("tr.click, .spot[data-id]").forEach(el => { el.onclick = () => go("student", Number(el.dataset.id)); el.onkeydown = ev => { if (ev.key === "Enter") el.click(); }; });
  const gColors = ["#7b5cd6", "#ff7aa2", "#2f9e6e", "#ffc24b"];
  charts.push(new Chart(document.getElementById("gradeDonut"), {
    type: "doughnut", data: { labels: Object.keys(k.grades), datasets: [{ data: Object.values(k.grades), backgroundColor: gColors, borderColor: "#fff", borderWidth: 3 }] },
    options: { cutout: "62%", plugins: { legend: { display: false } } },
  }));
  const strands = Object.keys(k.strand_results);
  charts.push(new Chart(document.getElementById("strandResults"), {
    type: "bar",
    data: { labels: strands.map(s => strandMeta(s)[0] + " " + (s.length > 22 ? s.slice(0, 20) + "…" : s)), datasets: [
      { label: "Mastered", data: strands.map(s => k.strand_results[s].mastered), backgroundColor: "#2f9e6e", borderRadius: 6 },
      { label: "Getting there", data: strands.map(s => k.strand_results[s].getting_there), backgroundColor: "#ffc24b", borderRadius: 6 },
      { label: "Needs help", data: strands.map(s => k.strand_results[s].needs_help), backgroundColor: "#d84a5b", borderRadius: 6 }] },
    options: { plugins: { legend: { position: "bottom" } }, scales: { y: { title: { display: true, text: "Quiz attempts" } } } },
  }));
  const t = o.difficult_topics.slice(0, 8);
  charts.push(new Chart(document.getElementById("topicsChart"), {
    type: "bar",
    data: { labels: t.map(x => `G${x.grade} ${x.title}`), datasets: [{ label: "Average mastery %", data: t.map(x => Math.round(x.avg_mastery * 100)), borderRadius: 6, backgroundColor: t.map(x => x.avg_mastery < 0.4 ? "#d84a5b" : x.avg_mastery < 0.6 ? "#ffc24b" : "#4a7fd4") }] },
    options: { animation: false, indexAxis: "y", plugins: { legend: { display: false }, tooltip: { callbacks: { afterLabel: c => `${t[c.dataIndex].struggling} of ${t[c.dataIndex].students} students below 60%` } } }, scales: { x: { min: 0, max: 100 } } },
  }));
}

async function viewTeacherStudent(id) {
  setNav(TEACHER_NAV, "home");
  const d = await api(`/api/teacher/students/${id}`);
  const rec = d.recommendation;
  $app.innerHTML = `
    <button class="btn secondary" onclick="go('home')">← Class</button>
    <div class="row" style="margin-top:12px">${avatarSvg(d.profile?.avatar, 64)}<div>
      <h1 style="margin:0">${esc(d.student.display_name)} ${d.student.is_simulated ? `<span class="pill sim">Simulated</span>` : ""}</h1>
      <p class="muted" style="margin:0">${d.profile ? `Grade ${d.profile.grade} · interests: ${(d.profile.interests?.length ? d.profile.interests : [d.profile.interest]).map(i => (INTEREST_META[i]?.[0] || "") + " " + esc(INTEREST_META[i]?.[1] || i)).join(", ")} · ${d.profile.language === "sw" ? "Kiswahili" : "English"}` : "Has not completed onboarding"}</p></div></div>
    <div class="card" style="margin-top:14px"><div class="row spread"><h3>Learning days</h3><span class="muted small">${fmtMinutes(d.study.total_minutes)} studied · ${d.study.sessions_this_month} sessions this month · ${d.study.streak_days}-day streak</span></div>${calendarHtml(d.study.calendar)}</div>
    ${rec && rec.action !== "complete" ? `<div class="card rec"><div class="muted small">System recommendation</div><b>${esc(rec.title)}</b>: ${esc(rec.reason)}</div>` : ""}
    <div class="card"><h2 style="margin-top:0">Assign a topic</h2><div class="row">
      <select id="as-topic" style="max-width:320px">${d.topics.map(t => `<option value="${t.id}">${esc(t.title)}</option>`).join("")}</select>
      <input id="as-note" placeholder="Note to the student (optional)" style="max-width:320px">
      <button class="btn" id="as-go">Assign</button></div>
      ${d.assignments.length ? `<p class="muted small">Assignments: ${d.assignments.map(a => `${esc(a.sub_strand_id)} (${a.status})`).join(", ")}</p>` : ""}</div>
    <div class="card"><h2 style="margin-top:0">Mastery by topic</h2><div class="table-wrap"><table>
      <tr><th>Topic</th><th>Level</th><th>Weakest outcomes</th></tr>
      ${d.topics.map(t => `<tr><td>${esc(t.title)}</td><td>${bandPill(t.band)} <span class="muted small">${pct(t.mastery)}</span></td>
        <td class="small">${t.weakest_outcomes.map(w => `${esc(w.text)} (${pct(w.mastery)})`).join("<br>") || ""}</td></tr>`).join("")}
    </table></div></div>`;
  document.getElementById("as-go").onclick = async () => {
    try { await api("/api/teacher/assignments", { method: "POST", body: { student_id: id, sub_strand_id: document.getElementById("as-topic").value, note: document.getElementById("as-note").value || null } }); toast("Assigned"); viewTeacherStudent(id); }
    catch (e) { toast(e.message); }
  };
}

async function viewLibrary(status) {
  setNav(TEACHER_NAV, "library");
  const list = await api("/api/teacher/resources" + (status ? `?status=${status}` : ""));
  const g7 = await api("/api/curriculum/7"), g8 = await api("/api/curriculum/8"), g9 = await api("/api/curriculum/9");
  const all = [...g7, ...g8, ...g9];
  $app.innerHTML = `
    <h1>Resource library</h1>
    <p class="muted">Every lesson pack is stored once and reused by every learner with the same topic, interest, level and language. Approve good ones so they can be trusted and reused.</p>
    <div class="row" style="margin-bottom:12px">${[["", "All"], ["draft", "Awaiting review"], ["approved", "Approved"], ["rejected", "Rejected / superseded"]].map(([k, l]) => `<button class="chip ${(status || "") === k ? "on" : ""}" data-s="${k}">${l}</button>`).join("")}</div>
    <div class="card"><h3>Prepare a teacher-led lesson</h3><p class="muted small">Sensitive topics are never personalised. Generate a neutral draft, review it, then approve it for students.</p>
      <div class="row"><select id="gen-topic" style="max-width:360px">${all.map(t => `<option value="${t.id}">${t.id.slice(3, 5)} · ${esc(t.title)}${t.restricted ? " (teacher-led)" : ""}</option>`).join("")}</select>
      <button class="btn" id="gen-go">Generate draft</button></div></div>
    <div class="table-wrap card"><table><tr><th>#</th><th>Lesson</th><th>For</th><th>Status</th><th>Served</th><th>Source</th></tr>
      ${list.map(r => `<tr class="click" data-id="${r.id}"><td>${r.id}</td><td><b>${esc(r.title)}</b><div class="muted small">Grade ${r.grade} · ${esc(r.sub_strand_title)} · v${r.version}</div>
        ${r.warnings.length ? `<span class="pill warn">${r.warnings.length} warning(s)</span>` : ""}</td>
        <td class="small">${esc(r.personalisation_key.replaceAll("|", " · "))}</td>
        <td><span class="pill ${r.status === "approved" ? "EE" : r.status === "draft" ? "warn" : "gray"}">${r.status}</span></td>
        <td>${r.times_served}</td><td class="small muted">${esc(sourceLabel(r.source))}</td></tr>`).join("") || `<tr><td colspan="6" class="muted">No resources yet. They appear as students open lessons.</td></tr>`}
    </table></div>`;
  $app.querySelectorAll("[data-s]").forEach(b => b.onclick = () => go("library", b.dataset.s || undefined));
  $app.querySelectorAll("tr.click").forEach(tr => tr.onclick = () => go("resource", Number(tr.dataset.id)));
  document.getElementById("gen-go").onclick = async (ev) => {
    ev.target.disabled = true; ev.target.textContent = "Generating…";
    try { const r = await api("/api/teacher/resources/generate", { method: "POST", body: { sub_strand_id: document.getElementById("gen-topic").value } }); go("resource", r.id); }
    catch (e) { toast(e.message); ev.target.disabled = false; ev.target.textContent = "Generate draft"; }
  };
}

async function viewResource(id) {
  setNav(TEACHER_NAV, "library");
  const r = await api(`/api/teacher/resources/${id}`);
  const c = r.content;
  if (c.kind === "sign_ready") return viewSignReadyReview(r);
  $app.innerHTML = `
    <button class="btn secondary" onclick="go('library')">← Library</button>
    <div class="card" style="margin-top:12px">
      <div class="row spread"><div><span class="pill ${r.status === "approved" ? "EE" : r.status === "draft" ? "warn" : "gray"}">${r.status}</span>
        <span class="pill gray">v${r.version}</span> <span class="pill gray">${esc(r.personalisation_key.replaceAll("|", " · "))}</span>
        <span class="pill">${esc(sourceLabel(r.source))}</span></div>
        <div class="row"><button class="btn" id="approve">Approve</button><button class="btn danger" id="reject">Reject</button><button class="btn secondary" id="edit">Edit</button></div></div>
      <h1 style="margin-top:10px">${esc(c.title)}</h1><p class="muted">Grade ${r.grade} · ${esc(r.sub_strand_title)} · targets ${r.outcome_ids.map(esc).join(", ")}</p>
      ${r.review_note ? `<p class="muted small">Note: ${esc(r.review_note)}</p>` : ""}
      ${r.warnings.length ? `<div class="notice"><b>Automatic checks flagged:</b><ul>${r.warnings.map(w => `<li>${esc(w)}</li>`).join("")}</ul></div>` : `<p class="pill EE">All automatic checks passed</p>`}
      <p style="margin-top:12px">${esc(c.hook)}</p>
      ${r.status !== "rejected" ? `<div class="sr-offer"><div><b>🖐️ Deaf learners in your class?</b><br><span class="small">Make a version with short sentences, picture cues and a list of science words to check with a Deaf educator.</span></div>
        ${r.sign_ready ? `<button class="btn secondary" onclick="go('resource', ${r.sign_ready.id})">Open sign-ready version (${esc(r.sign_ready.status)})</button>` : `<button class="btn" id="make-sr">Make sign-ready version</button>`}</div>` : ""}</div>
    ${(c.sections || []).map(s => `<div class="card"><h3>${esc(s.heading)} <span class="muted small">${(s.outcome_ids || []).map(esc).join(", ")}</span></h3><div class="section-body">${esc(s.body)}</div>
      ${s.picture ? pictureHtml(s.picture, true) : ""}
      ${s.try_it ? `<p class="small" style="margin-top:10px"><b>Try it:</b> ${esc(s.try_it.question)} · ${s.try_it.options.map((o, j) => j === s.try_it.answer_index ? `✔ <b>${esc(o)}</b>` : esc(o)).join(" · ")}</p>` : ""}</div>`).join("")}
    <div class="card"><h3>Quiz (answers shown)</h3>${(c.quiz || []).map((q, i) => `<p><b>${i + 1}. ${esc(q.question)}</b> <span class="muted small">${esc(q.outcome_id)}</span><br>
      ${q.options.map((o, j) => j === q.answer_index ? `✔ <b>${esc(o)}</b>` : esc(o)).join(" · ")}<br><span class="muted small">${esc(q.explanation)}</span></p>`).join("")}</div>
    <div class="card hidden" id="editor"><h3>Edit (saved as a new approved version; the old one is kept)</h3>
      <textarea class="code" id="json">${esc(JSON.stringify(c, null, 2))}</textarea>
      <div class="row" style="margin-top:10px"><button class="btn" id="save">Save new version</button></div></div>`;
  const review = async (action) => { try { await api(`/api/teacher/resources/${id}/review`, { method: "POST", body: { action } }); toast(action === "approve" ? "Approved: now reusable by all students" : "Rejected"); viewResource(id); } catch (e) { toast(e.message); } };
  const mk = document.getElementById("make-sr");
  if (mk) mk.onclick = async () => {
    mk.disabled = true; mk.textContent = "Making it…";
    try { const n = await api(`/api/teacher/resources/${id}/sign-ready`, { method: "POST" }); go("resource", n.id); }
    catch (e) { toast(e.message); mk.disabled = false; mk.textContent = "Make sign-ready version"; }
  };
  document.getElementById("approve").onclick = () => review("approve");
  document.getElementById("reject").onclick = () => review("reject");
  document.getElementById("edit").onclick = () => document.getElementById("editor").classList.toggle("hidden");
  document.getElementById("save").onclick = async () => {
    let content; try { content = JSON.parse(document.getElementById("json").value); } catch { return toast("That is not valid JSON"); }
    try { const n = await api(`/api/teacher/resources/${id}/edit`, { method: "POST", body: { content } }); toast("Saved as version " + n.version); go("resource", n.id); }
    catch (e) { toast(e.message); }
  };
}

// ---------------- sign-ready (deaf learners) ----------------
function signReadyHtml(c, teacher) {
  return `${(c.sections || []).map(s => `<div class="card sr-sec"><h3>${esc(s.heading)}${teacher ? ` <span class="muted small">${(s.outcome_ids || []).map(esc).join(", ")}</span>` : ""}</h3>
      ${(s.sentences || []).map(t => `<div class="sr-line"><span class="sr-emo" aria-hidden="true">${esc(t.emoji)}</span><div><div class="sr-text">${esc(t.text)}</div>
        ${teacher && t.draw ? `<div class="sr-draw">✏️ Draw: ${esc(t.draw)}</div>` : ""}</div></div>`).join("")}</div>`).join("")}
    <div class="card"><h3>📘 Science words</h3>${teacher ? `<p class="small muted">${esc(c.sign_status)}</p>` : `<p class="small">Ask your teacher to show you the sign for each word.</p>`}
      <p class="small">The signer on this page does not sign these words. A Deaf educator agrees any sign. Until then the sign column stays blank.</p>
      <div class="sr-terms">${(c.terms || []).map(t => `<div class="sr-term"><span class="sr-emo">${esc(t.emoji)}</span><div><b>${esc(t.term)}</b>
        <div class="small">${t.meaning ? esc(t.meaning) : (teacher ? `<span class="muted">Add a meaning in class</span>` : "")}</div>
        <span class="sr-flag">🖐️ Sign: check with a Deaf educator</span></div></div>`).join("")}</div></div>`;
}

function glossaryHtml(c) {
  return `<div id="glossary" class="glossary"><h2>${esc(c.title)}: science words</h2>
    <p class="small">${esc(c.sign_status)} Fill in the agreed sign with a Deaf educator; leave it blank if no sign is agreed yet.</p>
    <table><tr><th>Word</th><th>Meaning</th><th>Picture</th><th>Agreed sign (video link)</th><th>Agreed by</th></tr>
    ${(c.terms || []).map(t => `<tr><td><b>${esc(t.term)}</b></td><td>${esc(t.meaning || "")}</td><td style="font-size:22px">${esc(t.emoji)}</td><td></td><td></td></tr>`).join("")}</table>
    <p class="small">${esc(c.limits)}</p></div>`;
}

function viewSignReadyReview(r) {
  const c = r.content, id = r.id;
  $app.innerHTML = `
    <button class="btn secondary" onclick="go('resource', ${r.parent_id})">← Full lesson</button>
    <div class="card" style="margin-top:12px">
      <div class="row spread"><div><span class="pill ${r.status === "approved" ? "EE" : r.status === "draft" ? "warn" : "gray"}">${r.status}</span>
        <span class="pill">🖐️ Sign-ready</span> <span class="pill gray">${esc(r.source === "automatic" ? "Made without AI" : sourceLabel(r.source))}</span></div>
        <div class="row"><button class="btn" id="approve">Approve for students</button><button class="btn danger" id="reject">Reject</button><button class="btn secondary" id="print">Print word list</button></div></div>
      <h1 style="margin-top:10px">${esc(c.title)}</h1>
      <p class="muted">Grade ${r.grade} · ${esc(r.sub_strand_title)} · targets ${r.outcome_ids.map(esc).join(", ")}</p>
      ${r.warnings.length ? `<div class="notice"><b>Note:</b><ul>${r.warnings.map(w => `<li>${esc(w)}</li>`).join("")}</ul></div>` : ""}
      <div class="notice">${esc(c.limits)}</div>
      <p class="small muted">Check every sentence still says what the full lesson says. Sign-ready versions are approved or rejected, not edited: to change one, edit the full lesson and make a new version.</p>
    </div>
    ${aslCardHtml()}
    ${signReadyHtml(c, true)}
    ${glossaryHtml(c)}`;
  mountAslPlayer();
  const review = async (action) => { try { await api(`/api/teacher/resources/${id}/review`, { method: "POST", body: { action } }); toast(action === "approve" ? "Approved: learners now see a “Simple words + pictures” button" : "Rejected"); go("resource", id); } catch (e) { toast(e.message); } };
  document.getElementById("approve").onclick = () => review("approve");
  document.getElementById("reject").onclick = () => review("reject");
  document.getElementById("print").onclick = () => { document.body.classList.add("print-glossary"); window.print(); document.body.classList.remove("print-glossary"); };
}

async function viewStudentSignReady({ id, lesson }) {
  const token = routeToken;
  setNav([["home", "My learning"], ["analytics", "Education data"]], "home");
  let R;
  try { R = await api(`/api/student/sign-ready/${id}`); } catch (e) { $app.innerHTML = `<div class="card">${esc(e.message)}</div>`; return; }
  if (token !== routeToken) return;
  const c = R.content;
  $app.innerHTML = `
    <div class="row spread"><button class="btn secondary" id="back">← Full lesson and quiz</button><span class="timer" id="timer">⏱ 0:00 on this lesson</span></div>
    <div class="card" style="margin-top:12px"><span class="pill EE">Teacher-approved</span>
      <h1 style="margin-top:8px">🖐️ ${esc(c.title)}</h1><p class="small">Short sentences with pictures. When you are ready, go back for the quiz.</p></div>
    ${aslCardHtml()}
    ${signReadyHtml(c, false)}
    <button class="btn sun" id="back2">I'm ready for the quiz 🎯</button>`;
  studyTimer.start(R.sub_strand_id, R.lesson_id, document.getElementById("timer"));
  mountAslPlayer();
  const back = () => go("lesson", lesson || { id: R.sub_strand_id });
  document.getElementById("back").onclick = back;
  document.getElementById("back2").onclick = back;
}

// ---------------- analytics ----------------
async function viewAnalytics() {
  const items = session ? (session.role === "teacher" ? [["home", "Class"], ["library", "Resource library"]] : [["home", "My learning"]]) : [];
  setNav([...items, ["analytics", "Education data"]], "analytics");
  if (!session) $nav.insertAdjacentHTML("beforeend", `<button onclick="viewLogin()">Sign in</button>`);
  const a = await api("/api/analytics");
  const [oos, lays, gen] = a.analyses;
  const k = oos.key_figures, lk = lays.key_figures;
  $app.innerHTML = `
    <h1>Why Edu-Bora: what the education data shows</h1>
    <p class="muted">${esc(a.level_of_data)} Source: hackathon datasets, processed by <code>${esc(a.generated_by)}</code>.</p>
    <div class="kpis">
      <div class="kpi"><div class="v">${k.world_change_pct}%</div><div class="l">Change in out-of-school children worldwide, ${k.first_year}–${k.last_year}</div></div>
      <div class="kpi"><div class="v" style="color:var(--be)">+${k.ssa_change_pct}%</div><div class="l">Change in Sub-Saharan Africa over the same period</div></div>
      <div class="kpi"><div class="v">${k.ssa_share_last_pct}%</div><div class="l">Sub-Saharan Africa's share of all out-of-school children (${k.ssa_share_first_pct}% in ${k.first_year})</div></div>
      <div class="kpi"><div class="v" style="color:var(--be)">${lk.gap_years_2020} yrs</div><div class="l">Learning gap: high- vs low-income countries (2020)</div></div>
    </div>
    ${block(oos, `<canvas id="c1"></canvas>`)}
    ${block(lays, `<div class="row" style="align-items:flex-start"><div style="flex:1;min-width:280px"><canvas id="c2"></canvas></div><div style="flex:1;min-width:280px"><canvas id="c3"></canvas></div></div>`)}
    ${block(gen, `<canvas id="c4"></canvas><div class="table-wrap"><table><tr><th>Lowest secondary parity</th><th>Year</th><th>GPI</th><th>Girls / boys enrolled</th></tr>
      ${gen.levels.secondary.lowest_gpi.map(r => `<tr><td>${esc(r.country)}</td><td>${r.year}</td><td>${r.gpi}</td><td>${r.girls_ner}% / ${r.boys_ner}%</td></tr>`).join("")}</table></div>`)}
    <div class="card"><h2 style="margin-top:0">What this means for Edu-Bora</h2><ul>
      <li><b>Learning, not just attendance:</b> the learning gap is measured in years, so we focus on whether each learner understands, through mastery tracking per outcome.</li>
      <li><b>Every resource counts:</b> where schools have the least, a lesson made once and reused by many learners stretches scarce teacher time and money (SDG 12).</li>
      <li><b>Gender works both ways:</b> teachers see each learner's progress individually rather than assuming who is behind.</li></ul>
      <p class="muted small">These are country-level statistics. They inform where tools like Edu-Bora matter; they are never used to predict or judge an individual learner.</p></div>`;
  const s = oos.series;
  charts.push(new Chart(document.getElementById("c1"), { type: "line", data: { labels: s.years, datasets: [
    { label: "World (millions)", data: s.world_total_m, borderColor: "#8a948d", yAxisID: "y" },
    { label: "Sub-Saharan Africa (millions)", data: s.ssa_total_m, borderColor: "#b83b3b", yAxisID: "y" },
    { label: "SSA share of world (%)", data: s.ssa_share_of_world_pct, borderColor: "#e0a526", borderDash: [5, 4], yAxisID: "y2" }] },
    options: { scales: { y: { title: { display: true, text: "Millions" } }, y2: { position: "right", min: 0, max: 50, grid: { display: false }, title: { display: true, text: "%" } } } } }));
  const ig = lays.income_groups, gNames = Object.keys(ig).filter(x => x !== "Africa");
  charts.push(new Chart(document.getElementById("c2"), { type: "bar", data: { labels: gNames.map(n => n.replace(" countries", "")), datasets: [{ label: "Learning-adjusted years (2020)", data: gNames.map(n => ig[n]["2020"]), backgroundColor: ["#b83b3b", "#c27a0e", "#2f6fb5", "#127a4b"] }] }, options: { plugins: { legend: { display: false }, title: { display: true, text: "By income group, 2020" } } } }));
  const ea = lays.east_africa_latest;
  charts.push(new Chart(document.getElementById("c3"), { type: "bar", data: { labels: Object.keys(ea).map(n => n.replace("Democratic Republic of Congo", "DR Congo")), datasets: [{ label: "Learning-adjusted years", data: Object.values(ea).map(v => v.lays), backgroundColor: Object.keys(ea).map(n => n === "Kenya" ? "#0f6e4e" : "#9fb8ab") }] }, options: { indexAxis: "y", plugins: { legend: { display: false }, title: { display: true, text: "East Africa, latest year" } } } }));
  const lv = gen.levels;
  charts.push(new Chart(document.getElementById("c4"), { type: "bar", data: { labels: [`Primary (${lv.primary.countries} countries)`, `Secondary (${lv.secondary.countries} countries)`], datasets: [
    { label: "Girls disadvantaged (GPI < 0.97)", data: [lv.primary.bands.girls_disadvantaged, lv.secondary.bands.girls_disadvantaged], backgroundColor: "#b83b3b" },
    { label: "Near parity", data: [lv.primary.bands.near_parity, lv.secondary.bands.near_parity], backgroundColor: "#9fb8ab" },
    { label: "Boys disadvantaged (GPI > 1.03)", data: [lv.primary.bands.boys_disadvantaged, lv.secondary.bands.boys_disadvantaged], backgroundColor: "#2f6fb5" }] },
    options: { scales: { x: { stacked: true }, y: { stacked: true, title: { display: true, text: "Countries" } } } } }));
}
function block(an, inner) {
  return `<div class="card"><h2 style="margin-top:0">${esc(an.title)}</h2><p class="muted small">${esc(an.unit)} · from ${esc(an.source_file)}</p>${inner}
    <details style="margin-top:8px"><summary class="muted small">Limitations</summary><ul class="limits">${an.limitations.map(l => `<li>${esc(l)}</li>`).join("")}</ul></details></div>`;
}

function routeFromHash() {
  const h = location.hash.slice(1);
  if (h === "analytics" || h === "funders") return go(h);
  if (h.startsWith("brief/")) return go("brief", h.slice(6));
  go("home");
}
window.addEventListener("hashchange", routeFromHash);
routeFromHash();
