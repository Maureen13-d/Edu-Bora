// Interactive diagrams: original drawings (no copyrighted images), tap a part to learn what it does.
// Each figure only shows what the KICD content scope for its sub-strand covers.
// The atom figure is built from data: pick any of the first 20 elements and it draws the shells.

const FIG_INK = "#241f3d";

const FIGURES = {
  animal_cell: {
    title: "An animal cell (as seen under a light microscope)",
    svg: `<svg viewBox="0 0 420 300" role="img" aria-label="Animal cell">
      <path data-part="membrane" d="M60 150 C55 80 140 40 220 48 C320 55 380 100 370 160 C362 230 290 262 200 258 C110 254 64 220 60 150Z" fill="#ffe6ee" stroke="#d84a7b" stroke-width="5"/>
      <path data-part="cytoplasm" d="M78 150 C76 92 148 62 220 68 C306 74 352 110 348 160 C343 218 284 240 202 238 C124 235 80 206 78 150Z" fill="#fff3f7" stroke="none"/>
      <circle data-part="nucleus" cx="205" cy="150" r="46" fill="#b7a3f0" stroke="#5b43b5" stroke-width="4"/>
      <circle data-part="nucleus" cx="214" cy="142" r="14" fill="#5b43b5"/>
      <ellipse data-part="vacuole" cx="300" cy="190" rx="18" ry="13" fill="#d9f1ff" stroke="#4a7fd4" stroke-width="3"/>
      <ellipse data-part="vacuole" cx="120" cy="110" rx="13" ry="10" fill="#d9f1ff" stroke="#4a7fd4" stroke-width="3"/>
      <g fill="#c27a0e"><circle cx="130" cy="190" r="3"/><circle cx="150" cy="210" r="3"/><circle cx="280" cy="100" r="3"/><circle cx="300" cy="125" r="3"/><circle cx="250" cy="220" r="3"/><circle cx="110" cy="160" r="3"/></g>
    </svg>`,
    parts: {
      membrane: ["Cell membrane", "A thin, flexible layer around the cell. It controls what goes into and out of the cell."],
      cytoplasm: ["Cytoplasm", "Jelly-like liquid that fills the cell. Most of the cell's chemical reactions happen here."],
      nucleus: ["Nucleus", "The control centre. It directs the cell's activities and carries the information passed on from parents."],
      vacuole: ["Small vacuoles", "Animal cells have only small, temporary vacuoles that store substances such as water and food."],
    },
  },

  plant_cell: {
    title: "A plant cell (as seen under a light microscope)",
    svg: `<svg viewBox="0 0 420 300" role="img" aria-label="Plant cell">
      <rect data-part="wall" x="40" y="30" width="340" height="240" rx="18" fill="#dff5e8" stroke="#2f9e6e" stroke-width="10"/>
      <rect data-part="membrane" x="56" y="46" width="308" height="208" rx="12" fill="#f3fbf6" stroke="#7cc8a2" stroke-width="3"/>
      <rect data-part="cytoplasm" x="62" y="52" width="296" height="196" rx="10" fill="#f3fbf6"/>
      <rect data-part="vacuole" x="120" y="80" width="210" height="140" rx="40" fill="#d9f1ff" stroke="#4a7fd4" stroke-width="3"/>
      <circle data-part="nucleus" cx="88" cy="96" r="24" fill="#b7a3f0" stroke="#5b43b5" stroke-width="4"/>
      <g data-part="chloroplast" fill="#3fb06f" stroke="#1d7a4b" stroke-width="2">
        <ellipse cx="90" cy="180" rx="16" ry="9"/><ellipse cx="96" cy="222" rx="16" ry="9"/>
        <ellipse cx="170" cy="62" rx="16" ry="8"/><ellipse cx="260" cy="64" rx="16" ry="8"/>
        <ellipse cx="342" cy="130" rx="9" ry="16"/><ellipse cx="300" cy="238" rx="16" ry="8"/><ellipse cx="200" cy="238" rx="16" ry="8"/>
      </g>
    </svg>`,
    parts: {
      wall: ["Cell wall", "A strong layer of cellulose outside the membrane. It gives the plant cell a fixed shape and support. Animal cells do not have one."],
      membrane: ["Cell membrane", "Lies just inside the cell wall and controls what enters and leaves the cell."],
      cytoplasm: ["Cytoplasm", "Jelly-like liquid where chemical reactions take place. In plant cells it is pushed to the edges by the big vacuole."],
      vacuole: ["Large central vacuole", "A big space filled with cell sap. It stores water and keeps the cell firm."],
      nucleus: ["Nucleus", "Controls the cell's activities. In plant cells it is usually pushed to one side."],
      chloroplast: ["Chloroplasts", "Green parts containing chlorophyll. They trap light to make food by photosynthesis. Animal cells do not have them."],
    },
  },

  fire_triangle: {
    title: "The fire triangle: tap a side to see how to break it",
    svg: `<svg viewBox="0 0 420 300" role="img" aria-label="Fire triangle">
      <polygon points="210,30 380,270 40,270" fill="#fff4d6" stroke="none"/>
      <line data-part="heat" x1="210" y1="30" x2="40" y2="270" stroke="#d84a5b" stroke-width="18" stroke-linecap="round"/>
      <line data-part="oxygen" x1="210" y1="30" x2="380" y2="270" stroke="#4a7fd4" stroke-width="18" stroke-linecap="round"/>
      <line data-part="fuel" x1="40" y1="270" x2="380" y2="270" stroke="#8a5a2b" stroke-width="18" stroke-linecap="round"/>
      <path d="M210 120 C240 160 250 190 235 215 C228 228 212 234 210 234 C190 234 172 222 170 200 C168 180 182 170 190 150 C196 168 204 172 208 168 C204 150 200 138 210 120Z" fill="#ff8a3d"/>
      <path d="M210 175 C224 192 226 206 218 218 C214 224 206 226 200 222 C192 216 192 204 200 194 C204 200 210 200 210 175Z" fill="#ffc24b"/>
      <text x="92" y="140" fill="#d84a5b" font-weight="800" font-size="20" transform="rotate(-55 92 140)">HEAT</text>
      <text x="300" y="120" fill="#4a7fd4" font-weight="800" font-size="20" transform="rotate(55 300 120)">OXYGEN</text>
      <text x="178" y="298" fill="#8a5a2b" font-weight="800" font-size="20">FUEL</text>
    </svg>`,
    parts: {
      heat: ["Heat", "Fire needs heat to start and keep burning. Break it by cooling: water on burning wood or paper (never on oil or electrical fires)."],
      oxygen: ["Oxygen", "Fire needs oxygen from the air. Break it by smothering: a fire blanket, sand, or a carbon dioxide extinguisher."],
      fuel: ["Fuel", "Anything that burns: wood, paper, paraffin, gas, cooking oil. Break it by removing the fuel: turn off the gas, move things away."],
    },
  },

  flower: {
    title: "Parts of a flower",
    svg: `<svg viewBox="0 0 420 300" role="img" aria-label="Flower">
      <rect x="203" y="230" width="14" height="70" fill="#2f9e6e"/>
      <path data-part="sepal" d="M150 222 C170 250 200 248 210 236 C220 248 250 250 270 222 C240 230 220 226 210 220 C200 226 180 230 150 222Z" fill="#3fb06f" stroke="#1d7a4b" stroke-width="3"/>
      <path data-part="petal" d="M210 210 C140 210 92 150 112 96 C150 110 190 160 210 210Z" fill="#ff9bbb" stroke="#d84a7b" stroke-width="3"/>
      <path data-part="petal" d="M210 210 C280 210 328 150 308 96 C270 110 230 160 210 210Z" fill="#ff9bbb" stroke="#d84a7b" stroke-width="3"/>
      <path data-part="ovary" d="M186 214 C186 190 234 190 234 214 C234 232 186 232 186 214Z" fill="#7cc8a2" stroke="#1d7a4b" stroke-width="3"/>
      <g data-part="ovule" fill="#fff4d6" stroke="#c27a0e" stroke-width="2"><circle cx="200" cy="214" r="5"/><circle cx="214" cy="210" r="5"/><circle cx="222" cy="220" r="5"/></g>
      <rect data-part="style" x="206" y="110" width="8" height="84" fill="#7cc8a2" stroke="#1d7a4b" stroke-width="2"/>
      <ellipse data-part="stigma" cx="210" cy="104" rx="16" ry="9" fill="#ffc24b" stroke="#c27a0e" stroke-width="3"/>
      <path data-part="filament" d="M196 200 C186 170 172 150 162 132 M224 200 C234 170 248 150 258 132" fill="none" stroke="#9a96ad" stroke-width="4"/>
      <ellipse data-part="anther" cx="160" cy="126" rx="12" ry="8" fill="#e0a526" stroke="#8a5a2b" stroke-width="3"/>
      <ellipse data-part="anther" cx="260" cy="126" rx="12" ry="8" fill="#e0a526" stroke="#8a5a2b" stroke-width="3"/>
    </svg>`,
    parts: {
      petal: ["Petals", "Brightly coloured and often scented to attract insects that carry pollen."],
      sepal: ["Sepals", "Green leaf-like parts that protect the flower while it is a bud."],
      anther: ["Anther (male part)", "Makes pollen grains. Anther + filament = the stamen."],
      filament: ["Filament", "The stalk that holds the anther up where insects or wind can reach the pollen."],
      stigma: ["Stigma (female part)", "Sticky top that receives pollen during pollination."],
      style: ["Style", "Joins the stigma to the ovary. Stigma + style + ovary = the pistil (carpel)."],
      ovary: ["Ovary", "Holds the ovules. After fertilisation it grows into the fruit."],
      ovule: ["Ovules", "Contain the female sex cells. After fertilisation each ovule becomes a seed."],
    },
  },

  urinary: {
    title: "The urinary system",
    svg: `<svg viewBox="0 0 420 300" role="img" aria-label="Urinary system">
      <rect data-part="artery" x="196" y="10" width="12" height="190" rx="6" fill="#d84a5b"/>
      <rect data-part="vein" x="214" y="10" width="12" height="190" rx="6" fill="#4a7fd4"/>
      <path data-part="artery" d="M196 80 L150 80" stroke="#d84a5b" stroke-width="8"/>
      <path data-part="artery" d="M208 72 L268 72" stroke="#d84a5b" stroke-width="8"/>
      <path data-part="vein" d="M214 96 L272 96" stroke="#4a7fd4" stroke-width="8"/>
      <path data-part="vein" d="M196 100 L150 100" stroke="#4a7fd4" stroke-width="8"/>
      <path data-part="kidney" d="M120 40 C80 40 70 90 82 120 C92 146 130 150 140 126 C146 112 136 104 146 90 C156 74 150 40 120 40Z" fill="#c45a6a" stroke="#8a2b3b" stroke-width="3"/>
      <path data-part="kidney" d="M300 40 C340 40 350 90 338 120 C328 146 290 150 280 126 C274 112 284 104 274 90 C264 74 270 40 300 40Z" fill="#c45a6a" stroke="#8a2b3b" stroke-width="3"/>
      <path data-part="ureter" d="M132 128 C150 170 170 200 188 232 M288 128 C270 170 250 200 232 232" fill="none" stroke="#e0a526" stroke-width="7"/>
      <path data-part="bladder" d="M168 236 C168 210 252 210 252 236 C252 266 230 276 210 276 C190 276 168 266 168 236Z" fill="#ffe08a" stroke="#c27a0e" stroke-width="3"/>
      <rect data-part="urethra" x="205" y="274" width="10" height="26" fill="#e0a526"/>
    </svg>`,
    parts: {
      kidney: ["Kidneys", "Two bean-shaped organs that filter waste, extra salts and extra water out of the blood. This makes urine."],
      artery: ["Renal artery", "Brings blood carrying waste to each kidney."],
      vein: ["Renal vein", "Takes cleaned blood away from each kidney."],
      ureter: ["Ureters", "Tubes that carry urine from each kidney down to the bladder."],
      bladder: ["Bladder", "A stretchy bag that stores urine until you go to the toilet."],
      urethra: ["Urethra", "The tube that carries urine out of the body."],
    },
  },

  photosynthesis: {
    title: "Photosynthesis: how a leaf makes food",
    svg: `<svg viewBox="0 0 420 300" role="img" aria-label="Photosynthesis">
      <g data-part="light"><circle cx="60" cy="55" r="32" fill="#ffc24b"/>
        <path d="M100 75 L160 110 M95 95 L150 140" stroke="#e0a526" stroke-width="5" stroke-dasharray="8 6"/></g>
      <path d="M205 300 C205 230 210 180 215 120" stroke="#2f9e6e" stroke-width="8" fill="none"/>
      <path data-part="chlorophyll" d="M215 150 C150 150 130 100 150 70 C190 70 220 110 215 150Z" fill="#3fb06f" stroke="#1d7a4b" stroke-width="3"/>
      <path data-part="chlorophyll" d="M213 190 C280 200 310 150 296 110 C250 110 215 150 213 190Z" fill="#3fb06f" stroke="#1d7a4b" stroke-width="3"/>
      <g data-part="co2"><text x="300" y="60" font-size="18" font-weight="800" fill="#6b6684">CO₂</text>
        <path d="M300 68 L262 120" stroke="#6b6684" stroke-width="4" marker-end="url(#ar)"/></g>
      <g data-part="o2"><text x="80" y="200" font-size="18" font-weight="800" fill="#4a7fd4">O₂</text>
        <path d="M170 130 L104 184" stroke="#4a7fd4" stroke-width="4" marker-end="url(#ar2)"/></g>
      <g data-part="water"><path d="M150 290 C170 280 190 285 205 270" stroke="#4a7fd4" stroke-width="4" fill="none"/>
        <text x="96" y="292" font-size="16" font-weight="800" fill="#4a7fd4">H₂O</text>
        <path d="M222 260 L218 200" stroke="#4a7fd4" stroke-width="4" marker-end="url(#ar2)"/></g>
      <g data-part="glucose"><rect x="300" y="200" width="100" height="40" rx="10" fill="#fff4d6" stroke="#c27a0e" stroke-width="3"/>
        <text x="312" y="226" font-size="15" font-weight="800" fill="#8a5a2b">glucose</text>
        <path d="M262 170 L300 210" stroke="#c27a0e" stroke-width="4" marker-end="url(#ar3)"/></g>
      <defs>
        <marker id="ar" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="#6b6684"/></marker>
        <marker id="ar2" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="#4a7fd4"/></marker>
        <marker id="ar3" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="#c27a0e"/></marker>
      </defs>
    </svg>`,
    parts: {
      light: ["Light", "Sunlight gives the energy for photosynthesis. No light, no food: that is why the starch test fails on leaves kept in the dark."],
      co2: ["Carbon dioxide", "Enters the leaf from the air through tiny pores called stomata."],
      water: ["Water", "Taken up by the roots and carried up the stem to the leaves in the xylem."],
      chlorophyll: ["Chlorophyll", "The green pigment in chloroplasts. It traps light energy."],
      glucose: ["Glucose (food)", "The sugar made by photosynthesis. Leaves store it as starch, which turns blue-black with iodine."],
      o2: ["Oxygen", "Given out into the air as a by-product. Carbon dioxide + water → glucose + oxygen (with light and chlorophyll)."],
    },
  },
};

// Which figures appear on which topic
const TOPIC_FIGURES = {
  "IS-G8-2.1": ["animal_cell", "plant_cell"],
  "IS-G8-1.3": ["fire_triangle"],
  "IS-G9-2.3": ["flower"],
  "IS-G7-3.2": ["urinary"],
  "IS-G9-2.1": ["photosynthesis"],
  "IS-G9-1.1": ["atom"],
};

function figureHtml(key, i) {
  if (key === "atom") return atomHtml(i);
  const f = FIGURES[key];
  const first = Object.keys(f.parts)[0];
  return `<div class="fig" data-fig="${key}" id="fig-${i}">
    <div class="fig-title">${f.title}</div>
    <div class="fig-row"><div class="fig-art">${f.svg}</div>
      <div class="fig-side">
        <div class="fig-chips">${Object.entries(f.parts).map(([k, [name]]) => `<button class="fig-chip" data-k="${k}">${name}</button>`).join("")}</div>
        <div class="fig-info" aria-live="polite"><b>Tap a part of the drawing</b><div class="small">or a name above, to find out what it does.</div></div>
      </div></div></div>`;
}

function bindFigures(root) {
  root.querySelectorAll(".fig[data-fig]").forEach(el => {
    const key = el.dataset.fig;
    if (key === "atom") return bindAtom(el);
    const f = FIGURES[key];
    const show = (k) => {
      const [name, text] = f.parts[k];
      el.querySelectorAll("[data-part]").forEach(p => p.classList.toggle("lit", p.dataset.part === k));
      el.querySelectorAll(".fig-chip").forEach(c => c.classList.toggle("on", c.dataset.k === k));
      el.querySelector(".fig-info").innerHTML = `<b>${name}</b><div>${text}</div>`;
    };
    el.querySelectorAll("[data-part]").forEach(p => p.addEventListener("click", () => show(p.dataset.part)));
    el.querySelectorAll(".fig-chip").forEach(c => c.onclick = () => show(c.dataset.k));
  });
}

// ---------- atom builder (first 20 elements) ----------
const ELEMENTS = [["Hydrogen", "H", 1], ["Helium", "He", 4], ["Lithium", "Li", 7], ["Beryllium", "Be", 9], ["Boron", "B", 11],
  ["Carbon", "C", 12], ["Nitrogen", "N", 14], ["Oxygen", "O", 16], ["Fluorine", "F", 19], ["Neon", "Ne", 20],
  ["Sodium", "Na", 23], ["Magnesium", "Mg", 24], ["Aluminium", "Al", 27], ["Silicon", "Si", 28], ["Phosphorus", "P", 31],
  ["Sulphur", "S", 32], ["Chlorine", "Cl", 35], ["Argon", "Ar", 40], ["Potassium", "K", 39], ["Calcium", "Ca", 40]];
const METALS = new Set(["Li", "Be", "Na", "Mg", "Al", "K", "Ca"]);

function shells(z) { const out = []; for (const cap of [2, 8, 8, 2]) { if (z <= 0) break; out.push(Math.min(cap, z)); z -= cap; } return out; }

function atomSvg(z) {
  const [, sym, mass] = ELEMENTS[z - 1], arr = shells(z), cx = 150, cy = 150;
  let s = `<svg viewBox="0 0 300 300" role="img" aria-label="Atom of ${ELEMENTS[z - 1][0]}">`;
  arr.forEach((n, k) => {
    const r = 52 + k * 28;
    s += `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#cfc5f3" stroke-width="2"/>`;
    for (let e = 0; e < n; e++) {
      const a = (e / n) * 2 * Math.PI - Math.PI / 2 + k * 0.3;
      const x = cx + r * Math.cos(a), y = cy + r * Math.sin(a);
      s += k % 2 ? `<g stroke="#d84a7b" stroke-width="3"><line x1="${x - 5}" y1="${y - 5}" x2="${x + 5}" y2="${y + 5}"/><line x1="${x - 5}" y1="${y + 5}" x2="${x + 5}" y2="${y - 5}"/></g>`
                 : `<circle cx="${x}" cy="${y}" r="6" fill="#7b5cd6"/>`;
    }
  });
  s += `<circle cx="${cx}" cy="${cy}" r="34" fill="#ffc24b" stroke="#c27a0e" stroke-width="3"/>
    <text x="${cx}" y="${cy - 2}" text-anchor="middle" font-weight="800" font-size="15" fill="${FIG_INK}">${z}p</text>
    <text x="${cx}" y="${cy + 16}" text-anchor="middle" font-weight="800" font-size="15" fill="${FIG_INK}">${mass - z}n</text></svg>`;
  return s;
}

function atomHtml(i) {
  return `<div class="fig" data-fig="atom" id="fig-${i}">
    <div class="fig-title">Build an atom: pick an element</div>
    <div class="fig-row"><div class="fig-art atom-art"></div>
      <div class="fig-side">
        <label class="small" style="font-weight:800">Element
          <select class="atom-pick">${ELEMENTS.map(([n, s], k) => `<option value="${k + 1}" ${k === 10 ? "selected" : ""}>${k + 1}. ${n} (${s})</option>`).join("")}</select></label>
        <div class="fig-info atom-info" aria-live="polite"></div>
        <p class="small muted">Dots and crosses show electrons in alternate shells, as in a dot-and-cross diagram.</p>
      </div></div></div>`;
}

function bindAtom(el) {
  const pick = el.querySelector(".atom-pick");
  const draw = () => {
    const z = Number(pick.value), [name, sym, mass] = ELEMENTS[z - 1], arr = shells(z);
    el.querySelector(".atom-art").innerHTML = atomSvg(z);
    el.querySelector(".atom-info").innerHTML = `<b>${name} (${sym})</b>
      <div>Atomic number <b>${z}</b>: ${z} protons, so ${z} electrons.</div>
      <div>Mass number <b>${mass}</b>: ${z} protons + ${mass - z} neutrons.</div>
      <div>Electron arrangement <b>${arr.join(",")}</b> (${arr[arr.length - 1]} in the outer shell).</div>
      <div>${METALS.has(sym) ? "A <b>metal</b>: few outer electrons, which it tends to lose." : [2, 10, 18].includes(z) ? "A <b>non-metal</b> with a full outer shell: very unreactive." : "A <b>non-metal</b>."}</div>`;
  };
  pick.onchange = draw;
  draw();
}
