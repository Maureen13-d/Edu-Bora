// How2Sign pose player. The motion is the research clip, drawn from its own joints.
// ASL research only. Not Kenyan Sign Language. Not a sign for the science words.

const ASL_PLAYBACK = 0.4;
const aslCache = new Map();
let aslRun = 0;
let aslFrameRun = 0;

function aslEsc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function stopAslPlayer() { aslRun += 1; }

function aslCardHtml() {
  return `<div class="card asl-card" id="asl">
    <h2 style="margin-top:0">A signer for the classroom</h2>
    <p class="notice small" id="asl-label">Loading the signer…</p>
    <div class="chips" id="asl-picks"></div>
    <canvas id="asl-canvas" class="asl-canvas" aria-label="Signing figure"></canvas>
    <p class="asl-caption" id="asl-caption"></p>
    <p class="muted small" id="asl-meta"></p>
  </div>`;
}

function mountAslPlayer() {
  const root = document.getElementById("asl");
  if (!root) return;
  const run = ++aslRun;
  fetch("/static/signing/asl/packets/manifest.json")
    .then(r => { if (!r.ok) throw new Error("missing"); return r.json(); })
    .then(manifest => {
      if (run !== aslRun || !document.getElementById("asl")) return;
      const label = document.getElementById("asl-label");
      const picks = document.getElementById("asl-picks");
      const meta = document.getElementById("asl-meta");
      if (label) label.textContent = (manifest.label || "") + " " + (manifest.note || "");
      if (meta) {
        meta.innerHTML = `${aslEsc(manifest.citation || "")} <a href="${aslEsc(manifest.license_url || "")}" target="_blank" rel="noopener">${aslEsc(manifest.license || "")}</a>`;
      }
      const clips = manifest.clips || [];
      if (picks) {
        picks.innerHTML = clips.map((c, i) =>
          `<button type="button" class="chip ${i === 0 ? "on" : ""}" data-clip="${aslEsc(c.id)}">${aslEsc(c.sentence)}</button>`
        ).join("");
        picks.querySelectorAll("[data-clip]").forEach(btn => {
          btn.onclick = () => {
            picks.querySelectorAll("[data-clip]").forEach(b => b.classList.toggle("on", b === btn));
            playAslClip(btn.dataset.clip, run);
          };
        });
      }
      if (clips[0]) playAslClip(clips[0].id, run);
    })
    .catch(() => {
      const label = document.getElementById("asl-label");
      if (label) label.textContent = "The signer did not load.";
    });
}

function loadAslClip(id) {
  if (aslCache.has(id)) return Promise.resolve(aslCache.get(id));
  return fetch("/static/signing/asl/packets/" + encodeURIComponent(id) + ".json")
    .then(r => { if (!r.ok) throw new Error("clip"); return r.json(); })
    .then(body => {
      if (!body?.frames?.length) throw new Error("empty");
      aslCache.set(id, body);
      return body;
    });
}

function playAslClip(id, pageRun) {
  const frameRun = ++aslFrameRun;
  const caption = document.getElementById("asl-caption");
  loadAslClip(id).then(clip => {
    if (pageRun !== aslRun || frameRun !== aslFrameRun) return;
    const canvas = document.getElementById("asl-canvas");
    if (!canvas) return;
    if (caption) caption.textContent = "This clip says: " + (clip.sentence || "");
    canvas.setAttribute("aria-label", "Signing figure. This clip says: " + (clip.sentence || ""));
    let index = 0;
    let last = 0;
    const rate = (clip.fps || 24) * ASL_PLAYBACK;
    const draw = (now) => {
      if (pageRun !== aslRun || frameRun !== aslFrameRun || !canvas.isConnected) return;
      const rect = canvas.getBoundingClientRect();
      const ratio = window.devicePixelRatio || 1;
      const width = Math.max(1, Math.round(rect.width * ratio));
      const height = Math.max(1, Math.round(rect.height * ratio));
      if (canvas.width !== width || canvas.height !== height) {
        canvas.width = width;
        canvas.height = height;
      }
      if (!last || now - last >= 1000 / rate) {
        last = now;
        paintHow2Sign(canvas, clip, clip.frames.length ? index % clip.frames.length : 0);
        index = (index + 1) % clip.frames.length;
      }
      requestAnimationFrame(draw);
    };
    requestAnimationFrame(draw);
  }).catch(() => {
    if (caption && pageRun === aslRun) caption.textContent = "This clip did not load.";
  });
}

const HEAD = 15, NECK = 12, SHOULDER_L = 16, SHOULDER_R = 17, ELBOW_L = 18, ELBOW_R = 19, WRIST_L = 20, WRIST_R = 21;

function paintHow2Sign(canvas, clip, index) {
  const context = canvas.getContext("2d");
  if (!context) return;
  const width = canvas.width, height = canvas.height;
  const bg = context.createLinearGradient(0, 0, 0, height);
  bg.addColorStop(0, "#f7f3ee");
  bg.addColorStop(1, "#efe6da");
  context.fillStyle = bg;
  context.fillRect(0, 0, width, height);
  const frame = clip?.frames[index];
  if (!frame?.proj?.length) return;

  const used = [HEAD, NECK, SHOULDER_L, SHOULDER_R, ELBOW_L, ELBOW_R, WRIST_L, WRIST_R];
  if (frame.left_hand) for (let j = 25; j <= 39; j++) used.push(j);
  if (frame.right_hand) for (let j = 40; j <= 54; j++) used.push(j);

  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const joint of used) {
    const point = frame.proj[joint];
    if (!point) continue;
    minX = Math.min(minX, point[0]);
    minY = Math.min(minY, point[1]);
    maxX = Math.max(maxX, point[0]);
    maxY = Math.max(maxY, point[1]);
  }
  if (!Number.isFinite(minX)) return;
  const padX = (maxX - minX) * 0.08, padY = (maxY - minY) * 0.08;
  minX -= padX; maxX += padX; minY -= padY; maxY += padY;
  const scale = Math.min((width * 0.96) / Math.max(maxX - minX, 1), (height * 0.94) / Math.max(maxY - minY, 1));
  const originX = width / 2 - ((minX + maxX) / 2) * scale;
  const originY = height / 2 - ((minY + maxY) / 2) * scale;
  const at = (joint) => {
    const point = frame.proj[joint];
    if (!point) return null;
    return [originX + point[0] * scale, originY + point[1] * scale];
  };

  const left = at(SHOULDER_L), right = at(SHOULDER_R), neck = at(NECK), head = at(HEAD);
  if (!left || !right || !neck || !head) return;
  const span = Math.hypot(left[0] - right[0], left[1] - right[1]) || 48;
  const thick = Math.max(8, span * 0.22);
  const midX = (left[0] + right[0]) / 2;
  const shoulderY = (left[1] + right[1]) / 2;
  const hemY = shoulderY + span * 1.05;

  context.fillStyle = "rgba(44, 40, 36, 0.08)";
  context.beginPath();
  context.ellipse(midX, hemY + span * 0.08, span * 0.55, span * 0.08, 0, 0, Math.PI * 2);
  context.fill();

  const limb = (a, b, color, weight) => {
    const start = at(a), end = at(b);
    if (!start || !end) return;
    context.strokeStyle = color;
    context.lineWidth = weight;
    context.lineCap = "round";
    context.beginPath();
    context.moveTo(start[0], start[1]);
    context.lineTo(end[0], end[1]);
    context.stroke();
  };
  limb(SHOULDER_L, ELBOW_L, "#2a2622", thick * 0.7);
  limb(SHOULDER_R, ELBOW_R, "#2a2622", thick * 0.7);

  context.fillStyle = "#2a2622";
  context.beginPath();
  context.moveTo(midX - span * 0.42, shoulderY - span * 0.02);
  context.quadraticCurveTo(midX - span * 0.5, shoulderY + span * 0.45, midX - span * 0.36, hemY);
  context.lineTo(midX + span * 0.36, hemY);
  context.quadraticCurveTo(midX + span * 0.5, shoulderY + span * 0.45, midX + span * 0.42, shoulderY - span * 0.02);
  context.quadraticCurveTo(midX, shoulderY - span * 0.16, midX - span * 0.42, shoulderY - span * 0.02);
  context.closePath();
  context.fill();

  limb(ELBOW_L, WRIST_L, "#c49262", thick * 0.46);
  limb(ELBOW_R, WRIST_R, "#c49262", thick * 0.46);

  const lean = Math.max(-1, Math.min(1, (head[0] - midX) / span));
  const headR = span * 0.32;
  const headX = midX + lean * span * 0.12;
  const headY = shoulderY - headR * 1.15;
  context.strokeStyle = "#e4b98a";
  context.lineWidth = Math.max(10, span * 0.2);
  context.lineCap = "round";
  context.beginPath();
  context.moveTo(midX, shoulderY + span * 0.02);
  context.lineTo(headX, headY + headR * 0.35);
  context.stroke();
  context.fillStyle = "#e4b98a";
  context.beginPath();
  context.arc(headX, headY, headR, 0, Math.PI * 2);
  context.fill();
  context.strokeStyle = "#c49262";
  context.lineWidth = Math.max(1.5, headR * 0.06);
  context.stroke();

  const hand = (wrist, start, show) => {
    if (!show) return;
    const palm = at(wrist);
    if (!palm) return;
    const bone = Math.max(5, thick * 0.28);
    const strokeChain = (weight, color) => {
      context.strokeStyle = color;
      context.lineWidth = weight;
      context.lineCap = "round";
      context.lineJoin = "round";
      context.beginPath();
      for (let finger = 0; finger < 5; finger++) {
        const joint = start + finger * 3;
        const chain = [wrist, joint, joint + 1, joint + 2];
        for (let link = 0; link < chain.length - 1; link++) {
          const from = at(chain[link]), to = at(chain[link + 1]);
          if (!from || !to) continue;
          context.moveTo(from[0], from[1]);
          context.lineTo(to[0], to[1]);
        }
      }
      context.stroke();
    };
    strokeChain(bone + 3, "#1c1916");
    strokeChain(bone, "#e4b98a");
    context.fillStyle = "#e4b98a";
    context.strokeStyle = "#1c1916";
    context.lineWidth = Math.max(2, thick * 0.08);
    context.beginPath();
    context.arc(palm[0], palm[1], thick * 0.42, 0, Math.PI * 2);
    context.fill();
    context.stroke();
  };
  hand(WRIST_L, 25, frame.left_hand);
  hand(WRIST_R, 40, frame.right_hand);
}
