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
function sourceLabel(src) { return src === "mock" ? "Sample content (no AI connected)" : src.startsWith("teacher") ? "Edited by teacher" : "AI-generated · " + src.split(":")[0]; }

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

let routeToken = 0;  // increases on every navigation; slow pages check it before drawing
function go(route, arg) {
  routeToken++;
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
    if (route === "resource") return viewResource(arg);
    if (route === "student") return viewTeacherStudent(arg);
    return viewTeacherHome();
  }
  if (route === "lesson") return viewLesson(arg);
  return viewStudentHome();
}

function logout() { session = null; localStorageSet("edubora", null); viewLogin(); }

// ---------------- login ----------------
function viewLogin() {
  setNav([["analytics", "Education data"]], "");
  $app.innerHTML = `
  <div class="login-wrap">
    <div class="card">
      <h1>Welcome to Edu-Bora</h1>
      <p class="muted">Kenya CBC Integrated Science, Grades 7–9. Lessons adapt to each learner's interests, level and language, and teachers stay in control.</p>
      <h3 style="margin-top:16px">Try the demo</h3>
      <div class="demo-btns">
        <button class="btn" data-u="amina">Student: Amina</button>
        <button class="btn" data-u="brian">Student: Brian</button>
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

// ---------------- student ----------------
async function viewStudentHome() {
  setNav([["home", "My learning"], ["analytics", "Education data"]], "home");
  const me = await api("/api/me");
  if (!me.profile) return viewOnboarding();
  if (!me.profile.diagnostic_done) return viewDiagnostic();
  const p = await api("/api/student/progress");
  const rec = p.recommendation;
  const byStrand = {};
  p.topics.forEach(t => (byStrand[t.strand] ??= []).push(t));
  $app.innerHTML = `
    <h1>Hi ${esc(session.display_name)} 👋</h1>
    <p class="muted">Grade ${p.profile.grade} Integrated Science · learning through <b>${esc(p.profile.interest.replace("_", " & "))}</b> · ${p.profile.language === "sw" ? "Kiswahili" : "English"}</p>
    ${recCard(rec)}
    ${Object.entries(byStrand).map(([strand, ts]) => `
      <h2>${esc(strand)}</h2>
      <div class="grid">${ts.map(t => `
        <div class="card topic" data-id="${t.id}">
          <div class="row spread"><span class="muted small">${t.number}</span>${t.restricted ? `<span class="pill gray">Teacher-led</span>` : bandPill(t.band)}</div>
          <h3 style="margin-top:6px">${esc(t.title)}</h3>
          <div class="bar"><span style="width:${(t.mastery || 0) * 100}%"></span></div>
          <div class="muted small" style="margin-top:4px">Mastery ${pct(t.mastery)}</div>
        </div>`).join("")}</div>`).join("")}
    <p class="muted small" style="margin-top:20px">Mastery levels use the CBC rubric: Exceeds, Meets, Approaches, Below expectations.</p>`;
  bindRec(rec);
  $app.querySelectorAll(".topic").forEach(c => c.onclick = () => go("lesson", { id: c.dataset.id }));
}

function recCard(rec) {
  if (!rec || rec.action === "complete") return `<div class="card rec"><h3>🎉 ${esc(rec?.reason || "All done")}</h3></div>`;
  const verb = { assigned: "Assigned by your teacher", review_prerequisite: "Review first", restudy: "Try again, step by step", practise: "Practise", start: "Start next" }[rec.action] || "Next";
  return `<div class="card rec"><div class="row spread"><div>
      <div class="muted small">Recommended next · ${esc(verb)}</div>
      <h2 style="margin:4px 0">${esc(rec.title)} <span class="muted small">Grade ${rec.grade}</span></h2>
      <div>${esc(rec.reason)}</div>
      ${rec.focus?.length ? `<div class="muted small" style="margin-top:6px">Focus on: ${rec.focus.map(f => esc(f.text)).join("; ")}</div>` : ""}
    </div><button class="btn" id="rec-go">Start · ${esc(rec.level)} level</button></div></div>`;
}
function bindRec(rec) { const b = document.getElementById("rec-go"); if (b) b.onclick = () => go("lesson", { id: rec.sub_strand_id, level: rec.level }); }

async function viewOnboarding() {
  setNav([["analytics", "Education data"]], "");
  const opts = await api("/api/options");
  const state = { grade: 7, interest: "general", language: "en", difficult: new Set() };
  $app.innerHTML = `
    <div class="card" style="max-width:720px;margin:0 auto">
      <h1>Let's set up your learning</h1>
      <p class="muted">This shapes your examples, the level and the language. You can change it later.</p>
      <label>Your grade</label><div class="chips" id="grades">${[7, 8, 9].map(g => `<button class="chip ${g === 7 ? "on" : ""}" data-g="${g}">Grade ${g}</button>`).join("")}</div>
      <label>What do you enjoy most?</label><div class="chips" id="interests">${Object.entries(opts.interests).map(([k, v]) => `<button class="chip ${k === "general" ? "on" : ""}" data-i="${k}">${esc(v)}</button>`).join("")}</div>
      <label>Preferred language</label><div class="chips" id="langs">${Object.entries(opts.languages).map(([k, v]) => `<button class="chip ${k === "en" ? "on" : ""}" data-l="${k}">${esc(v)}</button>`).join("")}</div>
      <label>Any topics you find hard? <span class="muted small">(optional)</span></label><div class="chips" id="hard"></div>
      <button class="btn" id="save" style="margin-top:18px">Continue to a quick check-in quiz</button>
    </div>`;
  const pick = (sel, attr, key) => $app.querySelectorAll(`${sel} .chip`).forEach(c => c.onclick = () => {
    $app.querySelectorAll(`${sel} .chip`).forEach(x => x.classList.remove("on")); c.classList.add("on");
    state[key] = attr === "g" ? Number(c.dataset.g) : c.dataset[attr]; if (key === "grade") loadHard();
  });
  pick("#grades", "g", "grade"); pick("#interests", "i", "interest"); pick("#langs", "l", "language");
  async function loadHard() {
    state.difficult.clear();
    const topics = await api("/api/curriculum/" + state.grade);
    const el = document.getElementById("hard");
    el.innerHTML = topics.filter(t => !t.restricted).map(t => `<button class="chip" data-id="${t.id}">${esc(t.title)}</button>`).join("");
    el.querySelectorAll(".chip").forEach(c => c.onclick = () => { c.classList.toggle("on"); c.classList.contains("on") ? state.difficult.add(c.dataset.id) : state.difficult.delete(c.dataset.id); });
  }
  loadHard();
  document.getElementById("save").onclick = async () => {
    try {
      await api("/api/student/profile", { method: "POST", body: { grade: state.grade, interest: state.interest, language: state.language, difficult_topics: [...state.difficult] } });
      viewDiagnostic();
    } catch (e) { toast(e.message); }
  };
}

async function viewDiagnostic() {
  const qs = await api("/api/student/diagnostic");
  $app.innerHTML = `
    <div class="card" style="max-width:760px;margin:0 auto">
      <h1>Quick check-in</h1>
      <p class="muted">${qs.length} questions, one per topic. This is not a test: it helps Edu-Bora choose where you start.</p>
      ${qs.map((q, i) => `<div style="margin-top:16px"><div class="muted small">${esc(q.topic)}</div><b>${i + 1}. ${esc(q.question)}</b>
        ${q.options.map((o, j) => `<label class="choice"><input type="radio" name="${q.id}" value="${j}"> ${esc(o)}</label>`).join("")}</div>`).join("")}
      <button class="btn" id="submit" style="margin-top:16px">See my starting point</button>
    </div>`;
  document.getElementById("submit").onclick = async () => {
    const answers = {};
    qs.forEach(q => { const c = $app.querySelector(`input[name="${q.id}"]:checked`); answers[q.id] = c ? Number(c.value) : null; });
    try {
      const r = await api("/api/student/diagnostic", { method: "POST", body: { answers } });
      $app.innerHTML = `<div class="card" style="max-width:760px;margin:0 auto">
        <h1>You got ${r.score} of ${r.total}</h1><p class="muted">Here's where you start. Topics you got wrong get simpler explanations first.</p>
        ${r.results.map(x => `<div class="row spread" style="padding:6px 0;border-bottom:1px solid var(--line)"><span>${esc(x.topic)}</span><span class="pill ${x.correct ? "EE" : "AE"}">${x.correct ? "Got it" : "Let's work on it"}</span></div>`).join("")}
        </div>${recCard(r.recommendation)}`;
      bindRec(r.recommendation);
    } catch (e) { toast(e.message); }
  };
}

async function viewLesson({ id, level }) {
  setNav([["home", "My learning"], ["analytics", "Education data"]], "home");
  $app.innerHTML = `<div class="card"><p>Preparing your lesson… <span class="muted">If no one has learned this with your interests before, the AI writes a new one. Otherwise it reuses one from the library.</span></p></div>`;
  let L;
  try { L = await api(`/api/student/lesson/${id}` + (level ? `?level=${level}` : "")); }
  catch (e) { $app.innerHTML = `<div class="card">${esc(e.message)}</div>`; return; }
  if (!L.available) {
    $app.innerHTML = `<div class="card"><h1>${esc(L.topic.title)}</h1><p class="notice">${esc(L.message)}</p><button class="btn secondary" onclick="go('home')">Back</button></div>`;
    return;
  }
  const r = L.resource, c = r.content;
  $app.innerHTML = `
    <button class="btn secondary" onclick="go('home')">← My learning</button>
    <div class="card" style="margin-top:12px">
      <div class="row" style="gap:6px">
        <span class="pill">${esc(sourceLabel(r.source))}</span>
        <span class="pill ${r.status === "approved" ? "EE" : "warn"}">${r.status === "approved" ? "Teacher-approved" : "Awaiting teacher review"}</span>
        <span class="pill gray">${L.reused ? "♻ Reused from library" : "✨ Newly created for you"}</span>
        <span class="pill gray">${esc(L.level)} level</span>
      </div>
      <h1 style="margin-top:10px">${esc(c.title)}</h1>
      <p style="font-size:17px">${esc(c.hook)}</p>
    </div>
    ${(c.sections || []).map(s => `<div class="card"><h3>${esc(s.heading)}</h3><div class="section-body">${esc(s.body)}</div></div>`).join("")}
    ${c.real_world_example ? `<div class="card"><h3>Real-world example</h3><div class="section-body">${esc(c.real_world_example)}</div></div>` : ""}
    <div class="card"><h3>Key points</h3><ul>${(c.key_points || []).map(k => `<li>${esc(k)}</li>`).join("")}</ul>
      ${c.sdg12_connection ? `<p class="notice">🌍 ${esc(c.sdg12_connection)}</p>` : ""}</div>
    ${(c.flashcards || []).length ? `<h2>Flashcards <span class="muted small">tap to flip</span></h2><div class="flashcards">${c.flashcards.map((f, i) => `<div class="flash" data-i="${i}">${esc(f.front)}</div>`).join("")}</div>` : ""}
    <h2>Quiz</h2>
    <div class="card" id="quiz">${c.quiz.map((q, i) => `<div style="margin-bottom:14px"><b>${i + 1}. ${esc(q.question)}</b>
      ${q.options.map((o, j) => `<label class="choice" data-q="${i}" data-o="${j}"><input type="radio" name="q${i}" value="${j}"> ${esc(o)}</label>`).join("")}<div class="muted small expl" id="ex${i}"></div></div>`).join("")}
      <button class="btn" id="submit">Check my answers</button></div>
    <div id="result"></div>`;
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
        document.getElementById("ex" + x.index).textContent = (x.correct ? "✔ " : "✘ ") + x.explanation;
      });
      document.getElementById("submit").disabled = true;
      document.getElementById("result").innerHTML = `
        <div class="card"><h2 style="margin-top:0">${res.score} / ${res.total} correct</h2>
          <p>Mastery of this topic: <b>${pct(res.mastery_before)}</b> → <b>${pct(res.mastery_after)}</b> ${bandPill(res.band)}</p></div>
        ${recCard(res.recommendation)}`;
      bindRec(res.recommendation);
      document.getElementById("result").scrollIntoView({ behavior: "smooth" });
    } catch (e) { toast(e.message); }
  };
}

// ---------------- teacher ----------------
async function viewTeacherHome() {
  setNav([["home", "Class"], ["library", "Resource library"], ["analytics", "Education data"]], "home");
  const o = await api("/api/teacher/overview");
  const e = o.resource_efficiency;
  const support = o.students.filter(s => s.needs_support);
  $app.innerHTML = `
    <h1>Class overview</h1>
    <p class="muted">AI: ${o.ai.ready ? esc(o.ai.provider + (o.ai.model ? " · " + o.ai.model : "")) : "not configured, using sample content"}.
      Students marked <span class="pill sim">Simulated</span> are demo data, not real learners.</p>
    <div class="kpis">
      <div class="kpi"><div class="v">${o.students.length}</div><div class="l">Students</div></div>
      <div class="kpi"><div class="v" style="color:var(--be)">${support.length}</div><div class="l">Need support</div></div>
      <div class="kpi"><div class="v">${e.lessons_served}</div><div class="l">Lessons served</div></div>
      <div class="kpi"><div class="v" style="color:var(--brand)">${e.reuse_rate == null ? "–" : Math.round(e.reuse_rate * 100) + "%"}</div><div class="l">Served from library (${e.generations_avoided} AI generations avoided)</div></div>
      <div class="kpi"><div class="v" style="color:var(--ae)">${e.awaiting_review}</div><div class="l">Awaiting your review</div></div>
    </div>
    <div class="card"><h2 style="margin-top:0">Students</h2><div class="table-wrap"><table>
      <tr><th>Name</th><th>Grade</th><th>Overall</th><th>Topics below expectations</th><th></th></tr>
      ${o.students.map(s => `<tr class="click" data-id="${s.id}"><td>${esc(s.display_name)} ${s.is_simulated ? `<span class="pill sim">Simulated</span>` : ""}</td>
        <td>${s.grade ?? "–"}</td><td>${bandPill(s.band)} <span class="muted small">${pct(s.avg_mastery)}</span></td>
        <td class="small">${s.below_expectations.map(esc).join(", ") || "<span class='muted'>None</span>"}</td>
        <td>${s.needs_support ? `<span class="pill BE">Needs support</span>` : ""}</td></tr>`).join("")}
    </table></div></div>
    <div class="card"><h2 style="margin-top:0">Hardest topics for this class</h2><canvas id="topicsChart"></canvas></div>`;
  $app.querySelectorAll("tr.click").forEach(tr => tr.onclick = () => go("student", Number(tr.dataset.id)));
  const t = o.difficult_topics.slice(0, 10);
  charts.push(new Chart(document.getElementById("topicsChart"), {
    type: "bar",
    data: { labels: t.map(x => `G${x.grade} ${x.title}`), datasets: [{ label: "Average mastery %", data: t.map(x => Math.round(x.avg_mastery * 100)), backgroundColor: t.map(x => x.avg_mastery < 0.4 ? "#b83b3b" : x.avg_mastery < 0.6 ? "#c27a0e" : "#2f6fb5") }] },
    options: { indexAxis: "y", plugins: { legend: { display: false }, tooltip: { callbacks: { afterLabel: c => `${t[c.dataIndex].struggling} of ${t[c.dataIndex].students} students below 60%` } } }, scales: { x: { min: 0, max: 100 } } },
  }));
}

async function viewTeacherStudent(id) {
  setNav([["home", "Class"], ["library", "Resource library"], ["analytics", "Education data"]], "home");
  const d = await api(`/api/teacher/students/${id}`);
  const rec = d.recommendation;
  $app.innerHTML = `
    <button class="btn secondary" onclick="go('home')">← Class</button>
    <h1 style="margin-top:12px">${esc(d.student.display_name)} ${d.student.is_simulated ? `<span class="pill sim">Simulated</span>` : ""}</h1>
    <p class="muted">${d.profile ? `Grade ${d.profile.grade} · interest: ${esc(d.profile.interest)} · ${d.profile.language}` : "Has not completed onboarding"}</p>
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
  setNav([["home", "Class"], ["library", "Resource library"], ["analytics", "Education data"]], "library");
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
  setNav([["home", "Class"], ["library", "Resource library"], ["analytics", "Education data"]], "library");
  const r = await api(`/api/teacher/resources/${id}`);
  const c = r.content;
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
      <p style="margin-top:12px">${esc(c.hook)}</p></div>
    ${(c.sections || []).map(s => `<div class="card"><h3>${esc(s.heading)} <span class="muted small">${(s.outcome_ids || []).map(esc).join(", ")}</span></h3><div class="section-body">${esc(s.body)}</div></div>`).join("")}
    <div class="card"><h3>Quiz (answers shown)</h3>${(c.quiz || []).map((q, i) => `<p><b>${i + 1}. ${esc(q.question)}</b> <span class="muted small">${esc(q.outcome_id)}</span><br>
      ${q.options.map((o, j) => j === q.answer_index ? `✔ <b>${esc(o)}</b>` : esc(o)).join(" · ")}<br><span class="muted small">${esc(q.explanation)}</span></p>`).join("")}</div>
    <div class="card hidden" id="editor"><h3>Edit (saved as a new approved version; the old one is kept)</h3>
      <textarea class="code" id="json">${esc(JSON.stringify(c, null, 2))}</textarea>
      <div class="row" style="margin-top:10px"><button class="btn" id="save">Save new version</button></div></div>`;
  const review = async (action) => { try { await api(`/api/teacher/resources/${id}/review`, { method: "POST", body: { action } }); toast(action === "approve" ? "Approved: now reusable by all students" : "Rejected"); viewResource(id); } catch (e) { toast(e.message); } };
  document.getElementById("approve").onclick = () => review("approve");
  document.getElementById("reject").onclick = () => review("reject");
  document.getElementById("edit").onclick = () => document.getElementById("editor").classList.toggle("hidden");
  document.getElementById("save").onclick = async () => {
    let content; try { content = JSON.parse(document.getElementById("json").value); } catch { return toast("That is not valid JSON"); }
    try { const n = await api(`/api/teacher/resources/${id}/edit`, { method: "POST", body: { content } }); toast("Saved as version " + n.version); go("resource", n.id); }
    catch (e) { toast(e.message); }
  };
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
