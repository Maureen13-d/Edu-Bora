// Funder dashboards: map, priority ranking, 2030 pace, country briefs.
// Static data only (backend/static/data/*.json), produced by data-science/src/funder_models.py.
const FD = { loaded: false };

const TYPE_COLORS = {
  leave_and_low_learning: "#b83b3b", leave: "#e0a526", low_learning: "#7a5cc2", smaller_gaps: "#4f9c7a",
};
const PACE_LABELS = {
  on_pace: ["On pace for 2030", "#127a4b"], too_slow: ["Too slow for 2030", "#c27a0e"],
  going_backwards: ["Going backwards", "#b83b3b"], near_universal: ["Near universal (95%+)", "#2f6fb5"],
  too_little_data: ["Too little data for a trend", "#c9cfca"], data_too_old: ["Data too old (before 2015)", "#a7b0aa"],
};
const HOT_COLORS = { "high-high": "#b83b3b", "low-low": "#2f6fb5", "high-low": "#e0a526", "low-high": "#9fb8ab", "not significant": "#e7ebe6" };
const STRENGTH = {
  review: "Review of many studies", rct: "Randomised trial", observational: "Observational research",
  official: "Official data / law", expert_guidance: "Expert guidance", team_note: "Our data note",
};

async function loadFunderData() {
  if (FD.loaded) return;
  const [countries, summary, evidence, world] = await Promise.all([
    fetch("/static/data/countries.json").then(r => r.json()),
    fetch("/static/data/funder_summary.json").then(r => r.json()),
    fetch("/static/data/evidence_cards.json").then(r => r.json()),
    fetch("/static/world-110m.json").then(r => r.json()),
  ]);
  Object.assign(FD, { countries, summary, evidence, world, loaded: true,
    byCode: Object.fromEntries(countries.map(c => [c.code, c])) });
}

function num(x, d = 1) { return x == null ? "–" : Number(x).toLocaleString(undefined, { maximumFractionDigits: d }); }

function countryColor(c, layer) {
  if (!c) return "#eef0ee";
  if (layer === "type") return c.type ? TYPE_COLORS[c.type] : "#dfe3de";
  if (layer === "priority") {
    if (c.priority_score == null) return "#dfe3de";
    return d3.interpolateYlOrRd(0.15 + 0.85 * c.priority_score / 100);
  }
  if (layer === "pace") return c.pace ? PACE_LABELS[c.pace.status][1] : "#eef0ee";
  if (layer === "hotspot") return c.hotspot ? HOT_COLORS[c.hotspot] : "#eef0ee";
}

function legendHtml(layer) {
  const item = (color, label) => `<span class="row" style="gap:6px;margin-right:14px"><span style="width:14px;height:14px;border-radius:3px;background:${color};display:inline-block"></span><span class="small">${esc(label)}</span></span>`;
  if (layer === "type") return Object.entries(FD.summary.types).map(([k, v]) => item(TYPE_COLORS[k], `${v.label} (${v.count})`)).join("") + item("#dfe3de", "Not scored: data missing or too old");
  if (layer === "priority") return item(d3.interpolateYlOrRd(0.2), "Lower priority") + item(d3.interpolateYlOrRd(0.6), "") + item(d3.interpolateYlOrRd(1), "Higher priority") + item("#dfe3de", "Not scored");
  if (layer === "pace") return Object.values(PACE_LABELS).map(([l, c]) => item(c, l)).join("");
  return item(HOT_COLORS["high-high"], "Hot spot: high priority, neighbours too") + item(HOT_COLORS["low-low"], "Cold spot") + item(HOT_COLORS["high-low"], "High, neighbours low") + item(HOT_COLORS["not significant"], "No significant pattern / not scored");
}

function drawMap(el, layer) {
  el.innerHTML = "";
  const width = el.clientWidth || 900;
  const height = Math.round(Math.min(width * 0.72, 560));
  const geo = topojson.feature(FD.world, FD.world.objects.countries);
  geo.features = geo.features.filter(f => f.properties.name !== "Antarctica");
  const proj = d3.geoOrthographic().scale(height * 0.46).translate([width / 2, height / 2]).clipAngle(90).rotate([-22, -6]);
  const path = d3.geoPath(proj);
  const svg = d3.select(el).append("svg").attr("viewBox", `0 0 ${width} ${height}`).attr("width", "100%").attr("role", "img")
    .attr("aria-label", "Globe of education priorities. Drag to turn it.");
  const tip = d3.select(el).append("div").attr("class", "maptip hidden");
  svg.append("defs").append("radialGradient").attr("id", "ocean").attr("cx", "38%").attr("cy", "36%")
    .html(`<stop offset="0%" stop-color="#f4fbff"/><stop offset="55%" stop-color="#c5ddf5"/><stop offset="100%" stop-color="#8fb4d8"/>`);
  svg.append("circle").attr("class", "globe-sea").attr("cx", width / 2).attr("cy", height / 2).attr("r", proj.scale())
    .attr("fill", "url(#ocean)").attr("stroke", "#6f97bf").attr("stroke-width", 1.5);
  const graticule = svg.append("path").datum(d3.geoGraticule10()).attr("fill", "none").attr("stroke", "#d5e4f4").attr("stroke-width", 0.6);
  const countries = svg.append("g").selectAll("path").data(geo.features).join("path")
    .attr("class", "country")
    .attr("fill", f => countryColor(FD.byCode[f.properties.iso3], layer))
    .attr("stroke", f => {
      const c = FD.byCode[f.properties.iso3];
      return layer === "pace" && c && c.pace && (c.pace.status === "too_slow" || c.pace.status === "going_backwards") ? "#4a2c22" : "#fff";
    })
    .attr("stroke-width", f => {
      const c = FD.byCode[f.properties.iso3];
      return layer === "pace" && c && c.pace && (c.pace.status === "going_backwards") ? 1.1 : 0.4;
    })
    .style("cursor", f => FD.byCode[f.properties.iso3] ? "pointer" : "default");
  const redraw = () => { graticule.attr("d", path); countries.attr("d", path); };
  redraw();
  let moved = 0;
  countries.on("mousemove", (ev, f) => {
      const c = FD.byCode[f.properties.iso3];
      const [x, y] = d3.pointer(ev, el);
      tip.classed("hidden", false).style("left", (x + 12) + "px").style("top", (y + 12) + "px")
        .html(`<b>${esc(c?.name || f.properties.name)}</b><br>${tipLine(c, layer)}`);
    })
    .on("mouseleave", () => tip.classed("hidden", true))
    .on("click", (ev, f) => { if (moved < 5 && FD.byCode[f.properties.iso3]) go("brief", f.properties.iso3); });
  svg.call(d3.drag().on("start", () => { moved = 0; tip.classed("hidden", true); }).on("drag", (ev) => {
    moved += Math.abs(ev.dx) + Math.abs(ev.dy);
    const r = proj.rotate();
    proj.rotate([r[0] + ev.dx * 0.4, Math.max(-70, Math.min(70, r[1] - ev.dy * 0.35))]);
    redraw();
  }));
}

function tipLine(c, layer) {
  if (!c) return "No data";
  if (layer === "type") return c.type_label ? esc(c.type_label) : "Not scored";
  if (layer === "priority") return c.priority_score != null ? `Priority ${c.priority_score} (rank ${c.priority_rank} of ${FD.summary.counts.complete})` : "Not scored";
  if (layer === "pace") return c.pace ? esc(PACE_LABELS[c.pace.status][0]) : "No enrolment trend";
  return c.hotspot ? esc(c.hotspot) : "Not scored";
}

async function viewFunders(layer = "pace") {
  const token = routeToken;
  navFor("funders");
  $app.innerHTML = `<div class="card"><p>Loading country data…</p></div>`;
  await loadFunderData();
  if (token !== routeToken) return;
  const s = FD.summary, p = s.pace, cl = s.clustering.priority_score;
  const t = s.types;
  const offPace = p.too_slow + p.going_backwards;
  const top = FD.countries.filter(c => c.priority_rank != null).sort((a, b) => a.priority_rank - b.priority_rank).slice(0, 20);
  $app.innerHTML = `
    <h1>Where should education funding go first?</h1>
    <p class="muted">For funders and programme officers. Click any country for a one-page brief with a recommended package, the evidence behind it, and where the data falls short.</p>
    <div class="kpis">
      <div class="kpi"><div class="v">${s.counts.complete}</div><div class="l">countries with complete, recent data (of ${s.counts.countries_listed})</div></div>
      <div class="kpi"><div class="v" style="color:var(--be)">${t.leave_and_low_learning.count}</div><div class="l">where children leave <i>and</i> learn little</div></div>
      <div class="kpi"><div class="v" style="color:var(--ae)">${offPace} of ${p.assessed}</div><div class="l">too slow or going backwards for universal secondary by 2030</div></div>
      <div class="kpi"><div class="v">${cl.clustered ? "Yes" : "No"}</div><div class="l">do the worst-off countries cluster? (Moran's I ${cl.I}, p ${cl.p_value < 0.001 ? "< 0.001" : "= " + cl.p_value})</div></div>
    </div>
    ${s.forecast_check && s.forecast_check.ok ? `<div class="card"><h2 style="margin-top:0">The latest year, checked</h2>
      ${s.forecast_check.sentences.map(x => `<p>${esc(x)}</p>`).join("")}
      <p class="muted small">${esc(s.forecast_check.rules)}</p>
      <button class="btn secondary" id="insight-go">Ask a model to rephrase this</button>
      <div id="insight-out"></div></div>` : ""}
    <div class="card">
      <div class="row spread"><h2 style="margin:0">Globe</h2>
        <div class="chips" id="layers">${[["type", "Problem type"], ["priority", "Priority score"], ["pace", "Pace to 2030"], ["hotspot", "Hot spots"]].map(([k, l]) => `<button class="chip ${k === layer ? "on" : ""}" data-l="${k}">${l}</button>`).join("")}</div></div>
      <div class="row" style="margin-top:10px">
        <input id="csearch" list="clist" placeholder="Find a country…" style="max-width:280px"><datalist id="clist">${FD.countries.map(c => `<option value="${esc(c.name)}">`).join("")}</datalist>
      </div>
      <p class="small" style="margin:8px 0 0">Drag the globe. On the pace colours, amber is too slow for 2030 and red is going backwards. Those countries are still behind. Click one for its brief.</p>
      <div id="map" class="mapbox"></div>
      <div class="row" style="flex-wrap:wrap;margin-top:8px">${legendHtml(layer)}</div>
    </div>

    ${askHtml()}
    <div class="card"><h2 style="margin-top:0">Finding 1: the problems come together</h2>
      <p>In the data, <b>${t.low_learning.count} countries</b> have low learning without children also leaving before secondary. Where learning is low, children leave too, so packages need to address both access and learning together.</p>
      <details><summary class="muted small">How robust is this? Thresholds and cross-check</summary>
        <p class="small">Types use two simple tests: enrolment drop-off of at least ${s.thresholds.dropoff_high} points between primary and secondary, and fewer than ${s.thresholds.lays_low} learning-adjusted years. Across nine threshold combinations, "stay but learn little" never exceeds ${Math.max(...s.type_sensitivity.map(x => x.low_learning))} countries. An unsupervised k-means grouping of the same two measures agrees with these types (adjusted Rand index ${s.kmeans_check.adjusted_rand_index}).</p>
        <div class="table-wrap"><table class="small"><tr><th>Drop-off ≥</th><th>Learning <</th><th>Leave + learn little</th><th>Leave</th><th>Stay, learn little</th><th>Smaller gaps</th></tr>
        ${s.type_sensitivity.map(x => `<tr><td>${x.dropoff_threshold}</td><td>${x.lays_threshold}</td><td>${x.leave_and_low_learning}</td><td>${x.leave}</td><td>${x.low_learning}</td><td>${x.smaller_gaps}</td></tr>`).join("")}</table></div>
      </details></div>

    <div class="card"><h2 style="margin-top:0">Finding 2: almost everyone is too slow for 2030</h2>
      <p>Of ${p.assessed} countries with a recent trend in secondary enrolment, only <b>${p.on_pace}</b> are moving fast enough to reach 100% by 2030. <b>${p.too_slow}</b> are too slow and <b>${p.going_backwards}</b> are going backwards. ${p.data_too_old} more, including Kenya, have no enrolment data since 2015.</p>
      <canvas id="paceChart" height="90"></canvas></div>

    <div class="card"><h2 style="margin-top:0">Finding 3: the worst-off countries sit next to each other</h2>
      <p>Neighbouring countries have strikingly similar priority scores: Moran's I = <b>${cl.I}</b> across ${cl.countries} countries with land neighbours (about ${cl.expected_if_random} if there were no pattern; p ${cl.p_value < 0.001 ? "< 0.001" : "= " + cl.p_value}, permutation test).
        The same holds for learning-adjusted years (I = ${s.clustering.lays.I}) and enrolment drop-off (I = ${s.clustering.dropoff.I}).
        Significant hot spots: ${s.hotspots.map(c => `<a href="#" data-c="${c}">${esc(FD.byCode[c]?.name || c)}</a>`).join(", ")}. Regional programmes can share materials, teacher training and evidence across borders.</p></div>

    <div class="card"><h2 style="margin-top:0">Priority ranking</h2>
      <p class="muted small">Score = average of three scaled measures: enrolment drop-off, learning gap and adults with no schooling. To test the equal weights, countries were re-ranked under ${s.priority.weights.includes("2,000") ? "2,000" : "many"} random weightings. <span class="pill EE">Robust</span> means ${esc(s.priority.robust_rule)}.</p>
      <div class="table-wrap"><table><tr><th>#</th><th>Country</th><th>Problem type</th><th>Score</th><th>Rank range</th><th></th></tr>
      ${top.map(c => `<tr class="click" data-c="${c.code}"><td>${c.priority_rank}</td><td>${esc(c.name)}</td><td><span class="dot" style="background:${TYPE_COLORS[c.type]}"></span> ${esc(c.type_label)}</td>
        <td>${c.priority_score}</td><td class="small muted">${c.rank_range[0]}–${c.rank_range[1]}</td><td>${s.priority.robust_top.includes(c.code) ? `<span class="pill EE">Robust</span>` : ""}</td></tr>`).join("")}
      </table></div></div>

    <div class="card"><h3>What this data cannot tell you</h3><ul class="limits">${s.caveats.map(c => `<li>${esc(c)}</li>`).join("")}<li>${esc(FD.evidence.cards.find(x => x.id === "D01").finding)}</li></ul></div>`;

  drawMap(document.getElementById("map"), layer);
  const insight = document.getElementById("insight-go");
  if (insight) insight.onclick = () => loadForecastInsight(insight);
  bindAsk();
  $app.querySelectorAll("#layers .chip").forEach(b => b.onclick = () => viewFunders(b.dataset.l));
  $app.querySelectorAll("[data-c]").forEach(el => el.onclick = (ev) => { ev.preventDefault(); go("brief", el.dataset.c); });
  document.getElementById("csearch").onchange = (ev) => {
    const c = FD.countries.find(x => x.name.toLowerCase() === ev.target.value.trim().toLowerCase());
    if (c) go("brief", c.code); else toast("Country not found");
  };
  const keys = ["on_pace", "too_slow", "going_backwards", "near_universal", "data_too_old", "too_little_data"];
  charts.push(new Chart(document.getElementById("paceChart"), {
    type: "bar",
    data: { labels: ["Countries"], datasets: keys.map(k => ({ label: PACE_LABELS[k][0], data: [p[k]], backgroundColor: PACE_LABELS[k][1] })) },
    options: { indexAxis: "y", plugins: { legend: { position: "bottom" } }, scales: { x: { stacked: true }, y: { stacked: true, display: false } } },
  }));
}

async function loadForecastInsight(btn) {
  const out = document.getElementById("insight-out");
  btn.disabled = true; btn.textContent = "Asking…";
  try {
    const r = await (await fetch("/api/funder/insight", { method: "POST" })).json();
    if (r.detail) throw new Error(r.detail);
    const fromModel = r.source && r.source !== "check";
    out.innerHTML = `<p style="margin-top:12px"><span class="pill ${fromModel ? "" : "gray"}">${fromModel ? "Rephrased by " + esc(r.source) : "No model is connected. The sentences above are the check, and no number was added."}</span></p>`
      + (fromModel ? (r.sentences || []).map(s => `<p>${esc(s)}</p>`).join("") : "");
    btn.textContent = "Done";
  } catch (e) { toast(e.message); btn.disabled = false; btn.textContent = "Ask a model to rephrase this"; }
}

function cardHtml(card) {
  const src = card.source ? FD.evidence.sources[card.source] : null;
  return `<div class="evcard ${card.role}" id="ev-${card.id}">
    <div class="row spread"><b>${esc(card.title)}</b><span class="pill gray">${esc(STRENGTH[card.strength] || card.strength)}</span></div>
    <div class="small" style="margin-top:4px">${esc(card.finding)}</div>
    <div class="muted small" style="margin-top:4px">[${card.id}] ${src ? (src.url ? `<a href="${esc(src.url)}" target="_blank" rel="noopener">${esc(src.title)}</a>` : esc(src.title)) : "Edu-Bora team note"}
      ${card.verify ? ` · <span class="pill warn">source to verify</span>` : ""}</div></div>`;
}

function packageFor(c) {
  const cards = FD.evidence.cards;
  const type = c.type;  // unscored countries get the general package across all types
  const fits = (x) => type ? x.applies_to.includes(type) : !x.applies_to.includes("girls_gap") && !x.applies_to.includes("all") && !x.applies_to.some(a => /^[A-Z]{3}$/.test(a));
  const pick = (pkg) => cards.filter(x => x.package === pkg && fits(x));
  const girls = (c.out_of_school_girls_share != null && c.out_of_school_girls_share > 0.5) || (c.secondary_gpi != null && c.secondary_gpi < 0.97);
  const access = pick("access").filter(x => x.role === "recommend");
  if (girls) access.push(cards.find(x => x.id === "E13"));
  return {
    learning: pick("learning"), access,
    caution: cards.filter(x => x.role === "caution" && fits(x)),
    context: cards.filter(x => x.package === "context" && fits(x)),
    deaf: cards.filter(x => x.package === "deaf" && (x.applies_to.includes("all") || x.applies_to.includes(c.code))),
    girls,
  };
}

function headline(c) {
  if (!c.complete) return "Not scored: the data is missing or too old to compare fairly. The general evidence and deaf-learner steps below still apply.";
  const lead = {
    leave_and_low_learning: "Children leave before secondary and those in school learn little. Fund access and learning together.",
    leave: "Many children leave before secondary, but learning is comparatively stronger. Lead with access to secondary.",
    low_learning: "Children stay in school but learn little. Lead with teaching quality.",
    smaller_gaps: "Gaps are smaller than elsewhere. Focus on teaching quality and the learners still left out.",
  }[c.type];
  return lead;
}

async function viewBrief(code) {
  const token = routeToken;
  navFor("funders");
  await loadFunderData();
  if (token !== routeToken) return;
  const c = FD.byCode[code];
  if (!c) { $app.innerHTML = `<div class="card">Unknown country.</div>`; return; }
  const s = FD.summary, pk = packageFor(c), pace = c.pace;
  const robust = s.priority.robust_top.includes(c.code);
  const paceText = !pace ? "No secondary enrolment trend in the data." :
    pace.status === "data_too_old" ? `Latest secondary enrolment is from ${pace.latest_year} (${pace.latest}%): too old to judge the pace today.` :
    pace.status === "too_little_data" ? `Only ${pace.points} data point(s) between ${pace.first_year} and ${pace.latest_year}: too few for a reliable trend.` :
    pace.status === "near_universal" ? `Secondary enrolment is already ${pace.latest}% (${pace.latest_year}).` :
    `Secondary enrolment is ${pace.latest}% (${pace.latest_year}). It has changed by ${pace.slope > 0 ? "+" : ""}${pace.slope} points a year; reaching 100% by 2030 needs +${pace.needed} a year.` +
      (pace.status === "on_pace" ? " On pace." : pace.reach_year && pace.reach_year <= 2150 ? ` At today's pace: around ${pace.reach_year}.` : pace.status === "going_backwards" ? " It is going backwards." : " At today's pace: not this century.");
  $app.innerHTML = `
    <div class="row noprint"><button class="btn secondary" onclick="go('funders')">← Map</button><button class="btn secondary" onclick="window.print()">Print / save as PDF</button></div>
    <div class="card brief" style="margin-top:12px">
      <div class="row spread"><div><div class="muted small">Edu-Bora country brief</div><h1 style="margin:2px 0">${esc(c.name)}</h1></div>
        ${c.type ? `<span class="pill" style="background:${TYPE_COLORS[c.type]};color:#fff">${esc(c.type_label)}</span>` : `<span class="pill gray">Not scored</span>`}</div>
      <p style="font-size:17px;margin:10px 0">${esc(headline(c))}</p>
      ${c.data_notes.length ? `<p class="notice small">${c.data_notes.map(esc).join(" ")}</p>` : ""}
      <div class="kpis" style="margin-top:10px">
        ${tile("Primary enrolment", c.primary_enrolment, "%", c.primary_year)}
        ${tile("Secondary enrolment", c.secondary_enrolment, "%", c.secondary_year)}
        ${tile("Drop-off", c.dropoff, " pts", c.secondary_year)}
        ${tile("Learning-adjusted years", c.lays, " yrs", c.lays_year)}
        ${tile("Adults with no schooling", c.no_schooling_pct, "%", c.no_schooling_pct != null ? 2020 : null)}
        ${tile("Out of school", c.out_of_school, "", c.out_of_school_year)}
      </div>
      ${c.priority_score != null ? `<p>Priority score <b>${c.priority_score}</b>, rank <b>${c.priority_rank}</b> of ${s.counts.complete} (range ${c.rank_range[0]}–${c.rank_range[1]} under different weightings) ${robust ? `<span class="pill EE">Robust top ${s.priority.top_n}</span>` : ""}
        ${c.hotspot === "high-high" ? ` <span class="pill BE">Regional hot spot</span>` : ""}</p>` : ""}
    </div>
    <div class="card" id="aibrief"><div class="row spread"><h2 style="margin:0">Funder summary</h2>
      <button class="btn" id="ai-go">Write the summary</button></div>
      <p class="muted small" style="margin:6px 0 0">Written from the evidence cards on this page. Every recommendation cites the card it rests on, and the checks reject any number not in ${esc(c.name)}'s data. Made once per country, then reused.</p>
      <div id="ai-out"></div></div>
    <div class="card"><h2 style="margin-top:0">Pace to 2030</h2><p>${esc(paceText)}</p>${pace && pace.series.length > 1 ? `<canvas id="bpace" height="110"></canvas>` : ""}
      <p class="muted small">Measures secondary net enrolment, not completion: the datasets do not include completion rates.</p></div>
    ${code === "KEN" ? `<div class="card" id="schools">
      <h2 style="margin-top:0">Schools on the map</h2>
      <p>A second list, kept beside this brief. It is OpenStreetMap, not one of the four files, and it is not the Ministry register. <b id="school-count">…</b> schools have a name and a point. Many schools are missing. A point is a place someone mapped, not an inspection.</p>
      <p class="notice small">The picture can show a roof when it is sharp enough. It cannot show a missing sheet, and it cannot show learning. Kenya's score on this page does not use these points.</p>
      <label for="school-q">School name</label>
      <input id="school-q" placeholder="Type at least 3 letters" autocomplete="off">
      <p class="muted small" id="school-match"></p>
      <div id="school-hits"></div>
      <div id="school-photo"></div>
      <p class="muted small">Source: <a href="https://data.humdata.org/dataset/hotosm_ken_education_facilities" target="_blank" rel="noopener">Humanitarian OpenStreetMap Team, Kenya education facilities</a>, snapshot 2 November 2026. © OpenStreetMap contributors, <a href="https://opendatacommons.org/licenses/odbl/1-0/" target="_blank" rel="noopener">ODbL</a>. Picture: Esri World Imagery.</p>
    </div>` : ""}
    <div class="card"><h2 style="margin-top:0">Recommended package</h2>
      ${c.type ? "" : `<p class="notice small">General package: not tailored to ${esc(c.name)} because its data is missing or too old. Check local data before choosing.</p>`}
      <h3>1 · Learning</h3>${pk.learning.map(cardHtml).join("")}
      <h3 style="margin-top:14px">2 · Access to secondary</h3>${pk.access.length ? pk.access.map(cardHtml).join("") : `<p class="muted small">Access is less pressing here than teaching quality.</p>`}
      ${pk.girls ? `<p class="small notice">Girls: ${c.out_of_school_girls_share != null ? `${Math.round(c.out_of_school_girls_share * 100)}% of out-of-school children are girls (${c.out_of_school_year})` : ""}${c.secondary_gpi != null ? `${c.out_of_school_girls_share != null ? "; " : ""}secondary gender parity ${c.secondary_gpi}` : ""}.</p>` : ""}
      <h3 style="margin-top:14px">3 · Avoid or use with care</h3>${pk.caution.map(cardHtml).join("")}
    </div>
    <div class="card"><h2 style="margin-top:0">Deaf learners</h2>
      <p class="small">The datasets do not show deaf children at all, so this section applies the best available evidence to every country.</p>
      ${pk.deaf.map(cardHtml).join("")}</div>
    <div class="card"><h3>Context and caveats</h3>${pk.context.map(cardHtml).join("")}<ul class="limits">${s.caveats.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>`;
  document.getElementById("ai-go").onclick = (ev) => loadAiBrief(c, ev.target);
  if (pace && pace.series.length > 1) {
    const last = pace.series[pace.series.length - 1];
    const sets = [{ label: "Secondary net enrolment (%)", data: pace.series.map(([x, y]) => ({ x, y })), borderColor: "#0f6e4e" }];
    if (pace.status !== "data_too_old" && pace.status !== "near_universal")
      sets.push({ label: "Needed path to 100% by 2030", data: [{ x: last[0], y: last[1] }, { x: 2030, y: 100 }], borderColor: "#b83b3b", borderDash: [6, 4], pointRadius: 0 });
    charts.push(new Chart(document.getElementById("bpace"), {
      type: "line", data: { datasets: sets },
      options: { animation: false, scales: { x: { type: "linear", min: 2000, max: 2030, ticks: { stepSize: 5, callback: v => String(v) } }, y: { min: 0, max: 100 } } },
    }));
  }
  if (code === "KEN") mountKenyaSchools(token);
}

let KENYA_SCHOOLS = null;
function mountKenyaSchools(token) {
  const q = document.getElementById("school-q");
  const hits = document.getElementById("school-hits");
  const photo = document.getElementById("school-photo");
  if (!q || !hits) return;
  const ready = KENYA_SCHOOLS ? Promise.resolve(KENYA_SCHOOLS) : fetch("/static/data/kenya_schools.json").then(r => {
    if (!r.ok) throw new Error("School list did not load");
    return r.json();
  });
  ready.then(data => {
    if (token !== routeToken) return;
    KENYA_SCHOOLS = data;
    const count = document.getElementById("school-count");
    if (count) count.textContent = Number(data.named_schools).toLocaleString();
    q.oninput = () => {
      const needle = q.value.trim().toLowerCase();
      photo.innerHTML = "";
      if (needle.length < 3) {
        hits.innerHTML = "";
        document.getElementById("school-match").textContent = "";
        return;
      }
      const list = data.schools.filter(s => s[0].toLowerCase().includes(needle));
      document.getElementById("school-match").textContent = list.length
        ? `${list.length.toLocaleString()} mapped name${list.length === 1 ? "" : "s"} match. Showing ${Math.min(12, list.length)}.`
        : "No mapped school with that name.";
      hits.innerHTML = list.slice(0, 12).map((s, i) =>
        `<button type="button" class="choice" data-i="${i}">${esc(s[0])}<span class="muted"> · ${esc(s[3])}${s[4] ? ", " + esc(s[4]) : ""}</span></button>`
      ).join("");
      hits.querySelectorAll("button").forEach(btn => {
        btn.onclick = () => showSchoolPhoto(list[Number(btn.dataset.i)], data);
      });
    };
  }).catch(() => {
    if (hits) hits.innerHTML = `<p class="muted small">The school list did not load.</p>`;
  });
}

function showSchoolPhoto(s, data) {
  const photo = document.getElementById("school-photo");
  if (!photo) return;
  const [name, lat, lon, county, sub] = s;
  const d = 0.0012;
  const bbox = [lon - d, lat - d, lon + d, lat + d].map(n => n.toFixed(5)).join(",");
  const img = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export?bbox="
    + bbox + "&bboxSR=4326&imageSR=4326&size=640,420&format=jpg&f=image";
  const osm = `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=18/${lat}/${lon}`;
  photo.innerHTML = `
    <h3 style="margin-top:14px">${esc(name)}</h3>
    <p class="muted small">${esc(county)}${sub ? ", " + esc(sub) : ""} · ${Number(lat).toFixed(5)}, ${Number(lon).toFixed(5)}</p>
    <img alt="Satellite photo centred on the mapped point for ${esc(name)}" src="${img}" width="640" height="420">
    <p class="small">When this photo is sharp, a large bright roof can be seen. A missing sheet, rust, or a sagging classroom needs a closer picture than this. The photo does not show a child, and it does not change Kenya's score.</p>
    <p class="muted small">Picture: ${esc(data.imagery_credit)}. Point: OpenStreetMap contributors, ODbL, snapshot ${esc(data.snapshot)}. <a href="${osm}" target="_blank" rel="noopener">Open the point on OpenStreetMap</a>.</p>`;
}

function tile(label, v, unit, year) {
  return `<div class="kpi"><div class="v" style="font-size:22px">${v == null ? "–" : num(v, unit === "" ? 0 : 1) + unit}</div><div class="l">${esc(label)}${year ? ` · ${year}` : ""}</div></div>`;
}

function navFor(active) {
  const items = session ? (session.role === "teacher" ? [["home", "Class"], ["library", "Resource library"]] : [["home", "My learning"]]) : [];
  setNav([...items, ["funders", "Funder view"], ["analytics", "Education data"]], active);
  if (!session) $nav.insertAdjacentHTML("beforeend", `<button onclick="viewLogin()">Sign in</button>`);
}


// ---- AI summary and "Ask the evidence" (backend: app/evidence.py) ----
function citeChips(ids) {
  return (ids || []).map(id => `<a href="#ev-${id}" class="pill" data-cite="${id}">${id}</a>`).join(" ");
}
function bindCites(root) {
  root.querySelectorAll("[data-cite]").forEach(a => a.onclick = ev => {
    ev.preventDefault();
    const el = document.getElementById("ev-" + a.dataset.cite);
    if (el) { el.scrollIntoView({ behavior: "smooth", block: "center" }); el.style.outline = "3px solid var(--sun)"; setTimeout(() => el.style.outline = "", 1600); }
    else toast("Card " + a.dataset.cite + ": see the evidence library");
  });
}
async function loadAiBrief(c, btn) {
  const out = document.getElementById("ai-out");
  btn.disabled = true; btn.textContent = "Writing…";
  try {
    const r = await (await fetch(`/api/funder/brief/${c.code}`, { method: "POST" })).json();
    if (r.detail) throw new Error(r.detail);
    const b = r.brief, ai = r.source !== "template";
    const recs = (p) => b.recommendations.filter(x => (x.priority || "next") === p);
    out.innerHTML = `
      <p style="margin-top:12px"><span class="pill ${ai ? "" : "gray"}">${ai ? "AI-written · " + esc(r.source.split(":")[0]) : "Assembled from the evidence cards (no AI connected)"}</span>
        ${r.cached ? `<span class="pill gray">♻ Reused</span>` : ""}</p>
      ${b.ai_note ? `<p class="notice small">${esc(b.ai_note)}</p>` : ""}
      <p style="font-size:17px">${esc(b.summary)}</p>
      ${recs("first").length ? `<h3>Fund first</h3>${recs("first").map(x => `<p><b>${esc(x.title)}</b>: ${esc(x.why)} ${citeChips(x.card_ids)}</p>`).join("")}` : ""}
      ${recs("next").length ? `<h3>Then</h3>${recs("next").map(x => `<p><b>${esc(x.title)}</b>: ${esc(x.why)} ${citeChips(x.card_ids)}</p>`).join("")}` : ""}
      ${(b.cautions || []).length ? `<h3>Avoid or use with care</h3>${b.cautions.map(x => `<p>${esc(x.text)} ${citeChips(x.card_ids)}</p>`).join("")}` : ""}
      ${(b.data_gaps || []).length ? `<p class="muted small">Data gaps: ${b.data_gaps.map(esc).join(" ")}</p>` : ""}`;
    bindCites(out);
    btn.textContent = "Done"; 
  } catch (e) { toast(e.message); btn.disabled = false; btn.textContent = "Write the summary"; }
}

function askHtml() {
  const examples = ["What works for girls in secondary school?", "Do textbooks raise learning?", "How can we help deaf learners?", "Are cash transfers worth it?"];
  return `<div class="card"><h2 style="margin-top:0">Ask the evidence</h2>
    <p class="muted small" style="margin-top:0">Answers come only from Edu-Bora's evidence library and cite each card. If the library has nothing on your question, it says so.</p>
    <form class="row" id="askform"><input id="askq" maxlength="300" placeholder="e.g. What works for girls in secondary school?" style="flex:1;min-width:220px"><button class="btn" type="submit">Ask</button></form>
    <div class="chips" style="margin-top:10px">${examples.map(q => `<button class="chip" data-q="${esc(q)}">${esc(q)}</button>`).join("")}</div>
    <div id="askout"></div></div>`;
}
function bindAsk() {
  const form = document.getElementById("askform"), out = document.getElementById("askout");
  const run = async (q) => {
    if (!q || q.trim().length < 3) return;
    out.innerHTML = `<p class="muted">Searching the evidence…</p>`;
    try {
      const res = await fetch("/api/funder/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: q }) });
      const r = await res.json();
      if (!res.ok) throw new Error(typeof r.detail === "string" ? r.detail : "Please write a longer question");
      const cardsHtml = r.cards.map(x => cardHtml(FD.evidence.cards.find(c => c.id === x.id) || x)).join("");
      out.innerHTML = r.answer
        ? `<p style="margin-top:12px"><span class="pill">AI answer · ${esc(r.source.split(":")[0])}</span></p><p style="font-size:17px">${esc(r.answer).replace(/\[([ED]\d{2})\]/g, (m, id) => citeChips([id]))}</p>${cardsHtml}`
        : `<p class="${r.cards.length ? "" : "notice"}" style="margin-top:12px">${esc(r.message)}</p>${cardsHtml}`;
      bindCites(out);
    } catch (e) { out.innerHTML = `<p class="notice">${esc(e.message)}</p>`; }
  };
  form.onsubmit = (ev) => { ev.preventDefault(); run(document.getElementById("askq").value); };
  document.querySelectorAll("[data-q]").forEach(b => b.onclick = () => { document.getElementById("askq").value = b.dataset.q; run(b.dataset.q); });
}
