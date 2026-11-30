// Original Edu-Bora avatars, drawn for this project (no third-party characters).
// Mostly Kenyan wildlife, plus a robot and an astronaut. Each is a 120x120 SVG.
const EYE = (x, y, r = 5) => `<circle cx="${x}" cy="${y}" r="${r}" fill="#24203a"/><circle cx="${x + r * 0.35}" cy="${y - r * 0.35}" r="${r * 0.35}" fill="#fff"/>`;
const CHEEKS = (y = 74, c = "#ff8fab") => `<circle cx="38" cy="${y}" r="6" fill="${c}" opacity=".55"/><circle cx="82" cy="${y}" r="6" fill="${c}" opacity=".55"/>`;
const SMILE = (y = 80, w = 10) => `<path d="M${60 - w} ${y} Q60 ${y + w * 0.9} ${60 + w} ${y}" stroke="#24203a" stroke-width="3.5" fill="none" stroke-linecap="round"/>`;

const AVATARS = {
  lion: { name: "Shujaa the lion", bg: "#ffe3a3", svg: `
    <g fill="#e8892f">${Array.from({ length: 12 }, (_, i) => { const a = i * Math.PI / 6; return `<circle cx="${60 + 34 * Math.cos(a)}" cy="${64 + 34 * Math.sin(a)}" r="15"/>`; }).join("")}</g>
    <circle cx="60" cy="64" r="32" fill="#f7bf4b"/>
    <circle cx="36" cy="40" r="8" fill="#f7bf4b"/><circle cx="84" cy="40" r="8" fill="#f7bf4b"/>
    ${EYE(48, 58)}${EYE(72, 58)}
    <ellipse cx="60" cy="76" rx="14" ry="10" fill="#fde7b5"/>
    <path d="M54 70 h12 l-6 7z" fill="#7a3e1d"/>${SMILE(80, 6)}${CHEEKS(72)}` },
  elephant: { name: "Tembo the elephant", bg: "#d6e6ff", svg: `
    <ellipse cx="26" cy="60" rx="20" ry="26" fill="#8e9bb5"/><ellipse cx="94" cy="60" rx="20" ry="26" fill="#8e9bb5"/>
    <ellipse cx="26" cy="60" rx="12" ry="17" fill="#f2a7bd"/><ellipse cx="94" cy="60" rx="12" ry="17" fill="#f2a7bd"/>
    <circle cx="60" cy="58" r="30" fill="#a7b3cb"/>
    <path d="M52 70 q-4 26 10 34 q6 3 8 -3 q-8 -6 -6 -31z" fill="#a7b3cb"/>
    ${EYE(48, 54)}${EYE(72, 54)}${CHEEKS(66)}
    <path d="M50 74 q-8 6 -14 2" stroke="#fff" stroke-width="5" fill="none" stroke-linecap="round"/>` },
  giraffe: { name: "Twiga the giraffe", bg: "#fff1c9", svg: `
    <line x1="46" y1="30" x2="42" y2="14" stroke="#c98a3b" stroke-width="5" stroke-linecap="round"/><line x1="74" y1="30" x2="78" y2="14" stroke="#c98a3b" stroke-width="5" stroke-linecap="round"/>
    <circle cx="42" cy="13" r="5" fill="#8a5a24"/><circle cx="78" cy="13" r="5" fill="#8a5a24"/>
    <ellipse cx="30" cy="42" rx="11" ry="6" fill="#f2c25c" transform="rotate(-25 30 42)"/><ellipse cx="90" cy="42" rx="11" ry="6" fill="#f2c25c" transform="rotate(25 90 42)"/>
    <ellipse cx="60" cy="58" rx="28" ry="32" fill="#f2c25c"/>
    <circle cx="44" cy="40" r="5" fill="#c98a3b"/><circle cx="78" cy="46" r="6" fill="#c98a3b"/><circle cx="64" cy="36" r="4" fill="#c98a3b"/><circle cx="40" cy="64" r="4" fill="#c98a3b"/>
    ${EYE(49, 54)}${EYE(71, 54)}
    <ellipse cx="60" cy="80" rx="18" ry="11" fill="#f7dc9c"/><circle cx="54" cy="78" r="2.5" fill="#7a4a1d"/><circle cx="66" cy="78" r="2.5" fill="#7a4a1d"/>${SMILE(84, 5)}` },
  zebra: { name: "Punda the zebra", bg: "#dff5ea", svg: `
    <path d="M44 22 q16 -14 32 0 l-4 12 h-24z" fill="#2b2b3a"/>
    <ellipse cx="34" cy="34" rx="7" ry="12" fill="#f4f4f6" transform="rotate(-20 34 34)"/><ellipse cx="86" cy="34" rx="7" ry="12" fill="#f4f4f6" transform="rotate(20 86 34)"/>
    <ellipse cx="60" cy="60" rx="28" ry="34" fill="#f4f4f6"/>
    <path d="M34 48 q10 4 14 -2 M86 48 q-10 4 -14 -2 M36 62 q8 2 10 -4 M84 62 q-8 2 -10 -4 M52 30 q8 6 16 0" stroke="#2b2b3a" stroke-width="5" fill="none" stroke-linecap="round"/>
    ${EYE(49, 56)}${EYE(71, 56)}
    <ellipse cx="60" cy="84" rx="19" ry="12" fill="#3b3b4d"/><circle cx="53" cy="82" r="2.5" fill="#f4f4f6"/><circle cx="67" cy="82" r="2.5" fill="#f4f4f6"/>` },
  cheetah: { name: "Duma the cheetah", bg: "#ffe9d1", svg: `
    <path d="M34 36 l-4 -16 l14 8z M86 36 l4 -16 l-14 8z" fill="#e9a940"/>
    <circle cx="60" cy="62" r="32" fill="#f3b94e"/>
    ${[[42, 40], [52, 34], [70, 36], [80, 44], [38, 56], [84, 60], [46, 86], [76, 86]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="3" fill="#5c3a1a"/>`).join("")}
    ${EYE(49, 58)}${EYE(71, 58)}
    <path d="M47 64 q-3 10 3 18 M73 64 q3 10 -3 18" stroke="#24203a" stroke-width="3" fill="none" stroke-linecap="round"/>
    <path d="M55 72 h10 l-5 5z" fill="#24203a"/>${SMILE(80, 6)}` },
  rhino: { name: "Kifaru the rhino", bg: "#e6e3ff", svg: `
    <ellipse cx="34" cy="34" rx="8" ry="12" fill="#9a93b8" transform="rotate(-25 34 34)"/><ellipse cx="86" cy="34" rx="8" ry="12" fill="#9a93b8" transform="rotate(25 86 34)"/>
    <ellipse cx="60" cy="62" rx="32" ry="30" fill="#b3acd1"/>
    <path d="M60 30 l-8 22 h16z" fill="#efe9dc"/>
    ${EYE(46, 58)}${EYE(74, 58)}
    <ellipse cx="60" cy="82" rx="22" ry="12" fill="#c9c3e3"/><ellipse cx="52" cy="80" rx="3" ry="4" fill="#5a527a"/><ellipse cx="68" cy="80" rx="3" ry="4" fill="#5a527a"/>${CHEEKS(72)}` },
  hippo: { name: "Kiboko the hippo", bg: "#ffd9e4", svg: `
    <circle cx="38" cy="34" r="8" fill="#a98bc4"/><circle cx="82" cy="34" r="8" fill="#a98bc4"/>
    <ellipse cx="60" cy="54" rx="30" ry="24" fill="#b99ad3"/>
    ${EYE(48, 48)}${EYE(72, 48)}
    <ellipse cx="60" cy="80" rx="34" ry="22" fill="#cdb3e3"/>
    <ellipse cx="48" cy="74" rx="4" ry="5" fill="#6d4f8a"/><ellipse cx="72" cy="74" rx="4" ry="5" fill="#6d4f8a"/>${SMILE(88, 10)}` },
  monkey: { name: "Tumbili the monkey", bg: "#ffe7cf", svg: `
    <circle cx="26" cy="60" r="12" fill="#9b6a43"/><circle cx="94" cy="60" r="12" fill="#9b6a43"/><circle cx="26" cy="60" r="6" fill="#f3cfa5"/><circle cx="94" cy="60" r="6" fill="#f3cfa5"/>
    <circle cx="60" cy="58" r="32" fill="#9b6a43"/>
    <path d="M60 40 c-22 -8 -30 22 -14 30 c-4 14 34 14 28 0 c16 -8 8 -38 -14 -30z" fill="#f3cfa5"/>
    ${EYE(50, 54)}${EYE(70, 54)}<ellipse cx="60" cy="68" rx="3" ry="2" fill="#5c3a1a"/>${SMILE(74, 8)}` },
  owl: { name: "Bundi the owl", bg: "#dff0ff", svg: `
    <path d="M30 40 l6 -16 l10 12z M90 40 l-6 -16 l-10 12z" fill="#8d6748"/>
    <ellipse cx="60" cy="64" rx="34" ry="36" fill="#a57c58"/>
    <ellipse cx="60" cy="84" rx="20" ry="14" fill="#e9d2b0"/>
    <circle cx="45" cy="54" r="14" fill="#fff"/><circle cx="75" cy="54" r="14" fill="#fff"/>
    ${EYE(45, 54, 7)}${EYE(75, 54, 7)}
    <path d="M60 62 l-6 6 l6 8 l6 -8z" fill="#f2a93b"/>` },
  flamingo: { name: "Heroe the flamingo", bg: "#ffe0ec", svg: `
    <circle cx="60" cy="58" r="30" fill="#ff8fb3"/>
    <path d="M60 30 q6 -10 14 -6" stroke="#ff6f9d" stroke-width="5" fill="none" stroke-linecap="round"/>
    ${EYE(50, 54)}${EYE(70, 54)}
    <path d="M52 68 q8 -6 18 0 q6 4 2 16 q-4 -6 -10 -6 q-6 0 -10 -10z" fill="#fff3e6"/>
    <path d="M70 72 q6 6 0 16" stroke="#2b2338" stroke-width="5" fill="none" stroke-linecap="round"/>${CHEEKS(66, "#ff5c8a")}` },
  robot: { name: "Roboti", bg: "#d9f2ff", svg: `
    <line x1="60" y1="16" x2="60" y2="28" stroke="#5a6b8c" stroke-width="4"/><circle cx="60" cy="14" r="6" fill="#ffc24b"/>
    <rect x="24" y="28" width="72" height="64" rx="18" fill="#9fb4d6"/>
    <rect x="16" y="50" width="10" height="20" rx="4" fill="#7b90b5"/><rect x="94" y="50" width="10" height="20" rx="4" fill="#7b90b5"/>
    <rect x="34" y="42" width="52" height="26" rx="12" fill="#24203a"/>
    <circle cx="48" cy="55" r="6" fill="#4be3c1"/><circle cx="72" cy="55" r="6" fill="#4be3c1"/>
    <rect x="44" y="76" width="32" height="7" rx="3.5" fill="#24203a"/><rect x="48" y="78" width="6" height="3" fill="#ffc24b"/><rect x="58" y="78" width="6" height="3" fill="#ff7aa2"/><rect x="68" y="78" width="4" height="3" fill="#4be3c1"/>` },
  astronaut: { name: "Mwanaanga the astronaut", bg: "#e4e1ff", svg: `
    <circle cx="60" cy="60" r="38" fill="#f4f4fb"/><circle cx="60" cy="60" r="38" fill="none" stroke="#c9c6e8" stroke-width="4"/>
    <rect x="30" y="40" width="60" height="40" rx="20" fill="#2f2a5c"/>
    <path d="M40 52 q6 -8 16 -6" stroke="#8fd3ff" stroke-width="5" fill="none" stroke-linecap="round" opacity=".8"/>
    ${EYE(50, 62, 4)}${EYE(70, 62, 4)}<path d="M54 70 q6 5 12 0" stroke="#fff" stroke-width="3" fill="none" stroke-linecap="round"/>
    <circle cx="94" cy="34" r="5" fill="#ffc24b"/><circle cx="22" cy="86" r="3" fill="#ff7aa2"/>` },
};

function avatarSvg(id, size = 56) {
  const a = AVATARS[id] || AVATARS.owl;
  return `<svg class="avatar" width="${size}" height="${size}" viewBox="0 0 120 120" role="img" aria-label="${a.name}"><circle cx="60" cy="60" r="60" fill="${a.bg}"/>${a.svg}</svg>`;
}
