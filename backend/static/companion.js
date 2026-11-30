// Learning companion (student chat panel), "What Edu-Bora thinks about me", and the teacher Insights page.
// Talks only to /api/student/companion, /api/student/learner-model and /api/teacher/insights.

const companion = { rid: null, step: 0, topic: "", open: false, busy: false, loaded: false };
const APPROACH_LABEL = { everyday_example: "real-life example", vocabulary_first: "key words first",
  worked_example: "step by step", guided_discovery: "questions to work it out" };

function companionHtml(topic) {
  return `<button class="cmp-fab" id="cmp-fab" aria-expanded="false" aria-controls="cmp-panel"><span aria-hidden="true">💬</span> Talk it through</button>
  <aside class="cmp-panel hidden" id="cmp-panel" aria-label="Study buddy">
    <header class="cmp-head"><div><b>Study buddy</b><div class="small" id="cmp-where">${esc(topic)}</div></div>
      <button class="cmp-x" id="cmp-close" aria-label="Close">✕</button></header>
    <div class="cmp-log" id="cmp-log" aria-live="polite"></div>
    <div class="cmp-quick" id="cmp-quick"></div>
    <form class="cmp-form" id="cmp-form"><input id="cmp-in" maxlength="400" placeholder="Ask about this lesson…" autocomplete="off">
      <button class="btn" type="submit">Send</button></form>
    <p class="cmp-note">AI helper for your Integrated Science lessons. It can make mistakes; your teacher can see what helped, not your chat.</p>
  </aside>`;
}

function mountCompanion(rid, topic, step) {
  Object.assign(companion, { rid, topic, step: step || 0, open: false, busy: false, loaded: false });
  $app.insertAdjacentHTML("beforeend", companionHtml(topic));
  const fab = document.getElementById("cmp-fab"), panel = document.getElementById("cmp-panel");
  const toggle = (on) => { companion.open = on; panel.classList.toggle("hidden", !on); fab.setAttribute("aria-expanded", on);
    fab.classList.toggle("hidden", on); if (on) { loadCompanion(); setTimeout(() => document.getElementById("cmp-in")?.focus(), 50); } };
  fab.onclick = () => toggle(true);
  document.getElementById("cmp-close").onclick = () => toggle(false);
  document.getElementById("cmp-form").onsubmit = (e) => { e.preventDefault(); const i = document.getElementById("cmp-in");
    const t = i.value.trim(); if (t) { i.value = ""; sendCompanion({ type: "message", text: t }, t); } };
}

function setCompanionStep(i, heading) {
  companion.step = i;
  const w = document.getElementById("cmp-where");
  if (w) w.textContent = `${companion.topic} · step ${i + 1}${heading ? ": " + heading : ""}`;
}

async function loadCompanion() {
  if (companion.loaded) return;
  companion.loaded = true;
  try {
    const h = await api(`/api/student/companion/${companion.rid}/history`);
    if (!h.consent) return cmpBubble("companion", { text: "The study buddy needs a parent or guardian's permission first. Ask your teacher to record it." });
    h.messages.forEach(m => cmpBubble(m.role, m, true));
    if (!h.messages.length) await sendCompanion({ type: "open" });
    else cmpQuick(["I don't get it", "Give me an example", "Test me"]);
  } catch (e) { cmpBubble("companion", { text: e.message }); }
}

async function sendCompanion(event, shown) {
  if (companion.busy) return;
  companion.busy = true;
  if (shown) cmpBubble("learner", { text: shown });
  const wait = cmpBubble("companion", { text: "Thinking…", thinking: true });
  try {
    const r = await api(`/api/student/companion/${companion.rid}`, { method: "POST", body: { step: companion.step, event } });
    wait.remove();
    (r.messages || []).forEach(m => cmpBubble("companion", m));
    cmpQuick(r.quick || []);
  } catch (e) { wait.remove(); cmpBubble("companion", { text: e.message }); }
  companion.busy = false;
}

function cmpQuick(list) {
  const q = document.getElementById("cmp-quick");
  if (!q) return;
  q.innerHTML = list.map(t => `<button class="chip" data-q="${esc(t)}">${esc(t)}</button>`).join("");
  q.querySelectorAll("[data-q]").forEach(b => b.onclick = () => sendCompanion({ type: "message", text: b.dataset.q }, b.dataset.q));
}

function cmpBubble(role, m, old) {
  const log = document.getElementById("cmp-log");
  if (!log) return document.createElement("div");
  const div = document.createElement("div");
  div.className = `cmp-msg ${role}${m.thinking ? " thinking" : ""}`;
  const text = esc(m.text || "").replace(/\n/g, "<br>");
  const src = (m.sources || []).filter(s => s && s !== "step");
  div.innerHTML = `<div class="cmp-bubble">${text}
    ${m.item && !old ? `<div class="cmp-item"><b>${esc(m.item.question)}</b>${m.item.options.map((o, j) => `<button class="tryit-opt" data-o="${j}">${esc(o)}</button>`).join("")}</div>` : ""}
    ${(m.buttons || []).map(b => `<button class="btn small secondary cmp-btn" ${b.lesson ? `data-lesson="${b.lesson}"` : ""} ${b.step != null ? `data-step="${b.step}"` : ""}>${esc(b.label)}</button>`).join("")}
    </div>
    ${role === "companion" && m.reason ? `<div class="cmp-why">Why this: ${esc(m.reason)}${m.approach ? ` <span class="pill gray">${esc(APPROACH_LABEL[m.approach] || m.approach)}</span>` : ""}</div>` : ""}
    ${role === "companion" && src.length && !old ? `<div class="cmp-src">${src.slice(0, 3).map(s => `<span title="${esc(s)}">${s.startsWith("IS-") || s.includes("/scope") || s.includes("/kiq") ? "📘 curriculum" : s.startsWith("mix-") || s.startsWith("acid-") || s.startsWith("energy-") || s.startsWith("atom-") ? "👩🏾‍🏫 teacher-checked tip" : "📗 Edu-Bora lesson"}</span>`).join("")}</div>` : ""}
    ${role === "companion" && m.approach && !old ? `<div class="cmp-fb">Did that help? <button data-h="1" aria-label="Yes, it helped">👍</button><button data-h="0" aria-label="No, it did not help">👎</button></div>` : ""}`;
  log.appendChild(div);
  log.scrollTop = log.scrollHeight;
  div.querySelectorAll(".cmp-item .tryit-opt").forEach(b => b.onclick = () => {
    div.querySelectorAll(".cmp-item .tryit-opt").forEach(x => x.disabled = true);
    b.classList.add("picked");
    sendCompanion({ type: "answer", item_id: m.item.id, option: Number(b.dataset.o) }, b.textContent);
  });
  div.querySelectorAll(".cmp-fb button").forEach(b => b.onclick = async () => {
    div.querySelector(".cmp-fb").textContent = b.dataset.h === "1" ? "Thanks! I'll remember what helps." : "Thanks, I'll try a different way next time.";
    try { await api(`/api/student/companion/${companion.rid}`, { method: "POST", body: { step: companion.step, event: { type: "feedback", helpful: b.dataset.h === "1" } } }); } catch {}
  });
  div.querySelectorAll(".cmp-btn").forEach(b => b.onclick = () => {
    if (b.dataset.lesson) return go("lesson", { id: b.dataset.lesson });
    if (b.dataset.step != null && window.__showStep) window.__showStep(b.dataset.step);
  });
  return div;
}

// ---------------- what Edu-Bora thinks about me ----------------
async function viewMyModel() {
  const token = routeToken;
  setNav([["home", "My learning"], ["analytics", "Education data"]], "home");
  let v;
  try { v = await api("/api/student/learner-model"); } catch (e) { $app.innerHTML = `<div class="card">${esc(e.message)}</div>`; return; }
  if (token !== routeToken) return;
  const conf = c => ({ none: "no evidence yet", low: "a first guess", medium: "fairly sure", high: "sure" }[c] || c);
  $app.innerHTML = `
    <button class="btn secondary" onclick="go('home')">← My learning</button>
    <div class="card" style="margin-top:12px"><h1>🧠 What Edu-Bora thinks about my learning</h1>
      <p>This is everything Edu-Bora uses to choose your lessons and explanations. If something is wrong, tell it. You are the expert on you.</p>
      <div class="mm-key"><span class="pill">💬 You told us</span><span class="pill EE">📊 Your answers show</span><span class="pill warn">🤔 Edu-Bora's guesses</span></div></div>
    <div class="card"><h2>💬 You told us</h2>${v.stated.length ? `<ul>${v.stated.map(s => `<li>${esc(s.text)}</li>`).join("")}</ul>` : `<p class="muted">Nothing yet.</p>`}
      <button class="btn small secondary" onclick="viewOnboarding()">Change my interests</button></div>
    <div class="card"><h2>📊 Your answers show</h2>
      ${v.knowledge.length ? v.knowledge.map(t => `<h3 style="margin-top:12px">${esc(t.topic)}</h3>${t.outcomes.map(o => `
        <div class="mm-row"><div class="mm-text">${esc(o.text)}</div>
          <div class="mm-bar" title="${Math.round((o.mastery || 0) * 100)}%"><span style="width:${(o.mastery || 0) * 100}%"></span></div>
          <div class="small muted mm-conf">${conf(o.confidence)} · ${o.evidence} answer${o.evidence === 1 ? "" : "s"}</div></div>`).join("")}`).join("")
        : `<p class="muted">Answer some questions and this fills in.</p>`}
      ${v.misconceptions.length ? `<h3 style="margin-top:16px">Ideas we're working on</h3><ul class="mm-mis">${v.misconceptions.map(m => `<li class="${m.status}">
        ${m.status === "resolved" ? "✅" : "🔧"} ${esc(m.text)} <span class="muted small">(${esc(m.topic)}; ${m.status === "resolved" ? "sorted!" : m.status === "confirmed" ? "seen a few times" : "seen once"})</span></li>`).join("")}</ul>` : ""}
      ${v.observed.length ? `<h3 style="margin-top:16px">What has helped you</h3><ul>${v.observed.map(o => `<li>${esc(o.text)}</li>`).join("")}</ul>` : ""}</div>
    <div class="card"><h2>🤔 Edu-Bora's guesses</h2>
      <p class="small muted">Guesses from your chats with the study buddy. Your teacher does not see these. Edu-Bora keeps testing them and drops ones that turn out wrong.</p>
      ${v.inferred.length ? v.inferred.map(h => `<div class="mm-guess"><div>${esc(h.text)} <span class="muted small">(${h.confidence >= 0.6 ? "fairly sure" : "not sure yet"})</span></div>
        <button class="btn small secondary" data-reject="${h.id}">That's not right</button></div>`).join("") : `<p class="muted">No guesses yet.</p>`}</div>
    <p class="small muted">Your chats are deleted after 14 days. Edu-Bora keeps only what your answers show. ${v.consent ? "" : "The study buddy is off until a parent or guardian gives permission."}</p>`;
  $app.querySelectorAll("[data-reject]").forEach(b => b.onclick = async () => {
    await api(`/api/student/learner-model/hypotheses/${b.dataset.reject}/reject`, { method: "POST" });
    toast("Thanks: Edu-Bora won't use that guess again.");
    viewMyModel();
  });
}

// ---------------- teacher insights ----------------
async function viewInsights() {
  const token = routeToken;
  setNav(TEACHER_NAV, "insights");
  const d = await api("/api/teacher/insights");
  if (token !== routeToken) return;
  const pct = (a, b) => (b ? Math.round(100 * a / b) + "%" : "–");
  const names = { everyday_example: "Real-life example", vocabulary_first: "Key words first", worked_example: "Step by step", guided_discovery: "Guided questions" };
  $app.innerHTML = `
    <h1>Insights from the study buddy</h1>
    <p class="muted">Evidence only: what learners' answers show and which explanations helped. Edu-Bora never shows guesses about a learner's personality, ability or home life.</p>
    ${d.safeguarding.is_lead ? `<div class="card ${d.safeguarding.open_alerts ? "sg-alert" : ""}"><div class="row spread"><h2 style="margin:0">🛡️ Safeguarding</h2>
      <button class="btn small secondary" id="sg-open">${d.safeguarding.open_alerts ? `${d.safeguarding.open_alerts} to review` : "No open alerts"}</button></div>
      <div id="sg-list"></div></div>` : ""}
    <div class="card"><h2>Common misconceptions</h2>
      ${d.misconceptions.length ? `<div class="table-wrap"><table><tr><th>Idea learners struggle with</th><th>Topic</th><th>Seen once</th><th>Confirmed</th><th>Sorted</th></tr>
        ${d.misconceptions.map(m => `<tr><td>${esc(m.description)}</td><td>${esc(m.topic)}</td><td>${m.suspected}</td><td><b>${m.confirmed}</b></td><td>${m.resolved}</td></tr>`).join("")}</table></div>`
        : `<p class="muted">None yet. They appear as learners answer questions.</p>`}</div>
    <div class="card"><h2>What explanations worked</h2>
      ${d.approaches.length ? `<div class="table-wrap"><table><tr><th>Topic</th><th>Approach</th><th>Helped</th><th>No change</th><th>Success</th></tr>
        ${d.approaches.map(a => `<tr><td>${esc(a.topic)}</td><td>${esc(names[a.approach] || a.approach)}</td><td>${a.helped}</td><td>${a.no_change}</td><td><b>${pct(a.helped, a.helped + a.no_change + a.unclear)}</b></td></tr>`).join("")}</table></div>`
        : `<p class="muted">Appears after the study buddy has explained things and learners have answered follow-up questions.</p>`}</div>
    <div class="card"><h2>👩🏾‍🏫 Needs a person</h2><p class="small muted">Two or more explanations didn't help on the same learning outcome.</p>
      ${d.attention.length ? `<ul>${d.attention.map(a => `<li><b>${esc(a.display_name)}</b>: ${esc(a.outcome_id)}${a.description ? ` (${esc(a.description)})` : ""}, ${a.failed} explanations didn't help</li>`).join("")}</ul>` : `<p class="muted">Nobody right now.</p>`}</div>
    ${d.proposed_misconceptions.length ? `<div class="card"><h2>New misconceptions suggested by the AI</h2><p class="small muted">Not used until you approve them.</p>
      ${d.proposed_misconceptions.map(p => `<div class="row spread mm-guess"><div>${esc(p.description)} <span class="muted small">${esc(p.outcome_id)}</span></div>
        <div class="row"><button class="btn small" data-mis="${p.id}" data-act="approve">Approve</button><button class="btn small danger" data-mis="${p.id}" data-act="reject">Reject</button></div></div>`).join("")}</div>` : ""}
    <div class="card"><h2>Guardian consent for the study buddy</h2><p class="small muted">Record consent once the signed form is back. Withdrawing consent switches the study buddy off and deletes that learner's chats and guesses.</p>
      ${d.students.map(s => `<div class="row spread mm-guess"><div>${esc(s.display_name)}</div><label class="small"><input type="checkbox" data-consent="${s.id}" ${s.consent ? "checked" : ""}> consent on file</label></div>`).join("")}</div>`;
  $app.querySelectorAll("[data-mis]").forEach(b => b.onclick = async () => {
    await api(`/api/teacher/misconceptions/${b.dataset.mis}/review`, { method: "POST", body: { action: b.dataset.act } }); viewInsights(); });
  $app.querySelectorAll("[data-consent]").forEach(cb => cb.onchange = async () => {
    try { await api(`/api/teacher/students/${cb.dataset.consent}/consent`, { method: "POST", body: { given: cb.checked } });
      toast(cb.checked ? "Consent recorded" : "Consent withdrawn: study buddy off, chats deleted"); } catch (e) { toast(e.message); } });
  const sg = document.getElementById("sg-open");
  if (sg) sg.onclick = async () => {
    const alerts = await api("/api/teacher/safeguarding");
    const kinds = { self_harm: "may be at risk of self-harm", abuse: "may be experiencing abuse", distress: "seems very upset" };
    document.getElementById("sg-list").innerHTML = alerts.length ? alerts.map(a => `<div class="mm-guess row spread"><div><b>${esc(a.display_name)}</b> ${kinds[a.category] || a.category}
      <span class="muted small">${esc(a.created_at.slice(0, 16).replace("T", " "))} · ${a.status}</span></div>
      <div class="row"><button class="btn small secondary" data-tr="${a.id}">Read the chat</button>${a.status === "open" ? `<button class="btn small" data-ack="${a.id}">Mark followed up</button>` : ""}</div></div>`).join("")
      : `<p class="muted">No alerts.</p>`;
    document.querySelectorAll("[data-ack]").forEach(b => b.onclick = async () => { await api(`/api/teacher/safeguarding/${b.dataset.ack}/acknowledge`, { method: "POST" }); viewInsights(); });
    document.querySelectorAll("[data-tr]").forEach(b => b.onclick = async () => {
      const t = await api(`/api/teacher/safeguarding/${b.dataset.tr}/transcript`);
      b.closest(".mm-guess").insertAdjacentHTML("afterend", `<div class="sg-tr small">${t.messages.map(m => `<div><b>${m.role === "learner" ? "Learner" : "Study buddy"}:</b> ${esc(m.text)}</div>`).join("") || "The chat has already been deleted (kept 14 days)."}<p class="muted">Viewing this chat is recorded in the audit log.</p></div>`);
      b.remove();
    });
  };
}
