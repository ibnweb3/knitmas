// Draws her. Everything on the sweater comes from the real list of patches.
const NS = "http://www.w3.org/2000/svg";
const INK = "#1B2A22", RED = "#C4122F", GREEN = "#0B6B3A", MUSTARD = "#F2B705", PINK = "#FF4FA3", PAPER = "#FFF6E0";

const line = (d, width = 3, colour = INK) =>
  `<path d="${d}" fill="none" stroke="${colour}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round"/>`;
const shape = (d, fill, width = 3) => `<path d="${d}" fill="${fill}" stroke="${INK}" stroke-width="${width}" stroke-linejoin="round"/>`;
const dot = (x, y, r, fill, width = 0) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}" stroke="${INK}" stroke-width="${width}"/>`;

// Each picture sits in a 64 by 64 square.
const PICTURES = {
  calendar: shape("M12 16h40v38H12z", PAPER) + shape("M12 16h40v9H12z", RED) + line("M21 34l8 4M43 34l-8 4M23 48q9-7 18 0") + line("M22 11v8M42 11v8", 4),
  clock: dot(32, 32, 21, PAPER, 3) + line("M32 18v14l10 6", 4) + dot(32, 32, 3, RED) + line("M15 12l6 5M49 12l-6 5", 4),
  chair: shape("M20 8h6v26h22v7H20z", MUSTARD) + line("M23 41l-8 14h-5M45 41l8 14h5", 4),
  envelope: shape("M9 18h46v30H9z", PAPER) + line("M9 18l23 17 23-17") + shape("M16 48l5-7 5 7 6-7 6 7 5-7 5 7z", "#fff", 2),
  coins: dot(25, 40, 14, MUSTARD, 3) + dot(41, 25, 14, MUSTARD, 3) + line("M25 34v12M41 19v12", 4),
  mug: shape("M14 22h28v26q0 6-6 6H20q-6 0-6-6z", PAPER) + line("M42 28q12 0 10 9t-10 7", 4) + line("M22 15q-4-4 0-8M33 15q-4-4 0-8"),
  book: shape("M32 18q-10-7-22-4v34q12-3 22 4 10-7 22-4V14q-12-3-22 4z", PAPER) + line("M32 18v34M17 24l9 2M17 33l9 2M47 24l-9 2M47 33l-9 2"),
  bell: shape("M32 9q15 3 15 21 0 11 7 15H10q7-4 7-15Q17 12 32 9z", MUSTARD) + dot(32, 51, 5, RED, 3),
  tree: shape("M32 6l12 15h-6l11 14h-7l11 14H11l11-14h-7l11-14h-6z", GREEN) + shape("M28 49h8v9h-8z", MUSTARD) + dot(31, 27, 3, PINK) + dot(24, 42, 3, MUSTARD) + dot(39, 41, 3, RED),
  turkey: shape("M8 42q0-24 24-24t24 24q-6 10-24 10T8 42z", "#A65A1F") + shape("M49 28l9-12 5 5-10 12z", PAPER) + line("M18 40q6-9 14-9"),
};

const SPOTS = [[220, 288], [301, 284], [382, 290], [219, 367], [302, 370], [380, 366], [221, 446], [299, 448], [381, 444]];
const TILT = [-5, 3, -2, 4, -3, 6, 2, -4, 5];

const bulbs = [[214, 200], [241, 217], [270, 228], [300, 231], [330, 228], [359, 217], [386, 200]];
const lights = line("M198 188q102 88 204 0", 4) +
  `<g pointer-events="none">${bulbs.map(([x, y], n) => `<ellipse class="bulb" cx="${x}" cy="${y}" rx="7" ry="10" fill="${[MUSTARD, PINK, "#7FE0FF"][n % 3]}" stroke="${INK}" stroke-width="2"/>`).join("")}</g>`;
const spikes = (cx, cy, width, tilt) => {
  let d = "";
  for (let n = 0; n <= 14; n++) d += `${n ? "L" : "M"}${(n / 14 - .5) * width} ${n % 2 ? -17 : 15}`;
  return `<g transform="translate(${cx} ${cy}) rotate(${tilt})">${line(d, 11)}${line(d, 6, MUSTARD)}</g>`;
};
const tinsel = long => spikes(86, 432, 78, 14) + spikes(long ? 535 : 514, long ? 520 : 432, 78, -14);
const reindeer = `<g transform="translate(300 545)">
  ${line("M-16-26l-10-22M-22-38l-14-4M16-26l10-22M22-38l14-4", 5, MUSTARD)}
  <ellipse rx="25" ry="29" fill="#A65A1F" stroke="${INK}" stroke-width="3"/>
  ${dot(-10, -7, 10, "#fff", 2)}${dot(10, -7, 10, "#fff", 2)}
  <g class="pupils">${dot(-10, -7, 4.5, INK)}${dot(10, -7, 4.5, INK)}</g>${dot(0, 13, 8, PINK, 2)}</g>`;
const poms = [[150, 206, MUSTARD], [450, 206, PINK], [178, 556, PINK], [422, 556, MUSTARD]]
  .map(([x, y, c]) => `<g>${dot(x, y, 21, c, 3)}${line(`M${x - 11} ${y - 6}l22 12M${x - 11} ${y + 6}l22-12M${x} ${y - 13}v26`, 2)}</g>`).join("");

const zig = (y, colour) => {
  let d = `M176 ${y}`;
  for (let n = 1; n <= 16; n++) d += `L${176 + n * 15.5} ${y + (n % 2 ? -13 : 0)}`;
  return line(d, 6, colour);
};

const head = `<g>
  <g class="needles" pointer-events="none">${line("M262 22l78 76M338 22l-78 76", 8)}${line("M262 22l78 76M338 22l-78 76", 4, MUSTARD)}${dot(262, 22, 8, PINK, 3)}${dot(338, 22, 8, PINK, 3)}</g>
  ${dot(300, 48, 25, "#D9DEDB", 3)}${line("M286 44q14-14 28 0M288 56q12 8 24 0", 2)}
  <path d="M243 118q-6-58 57-58t57 58q4 14-8 22H251q-12-8-8-22z" fill="#D9DEDB" stroke="${INK}" stroke-width="3"/>
  <path d="M256 112q8-26 44-26t44 26v24q0 40-44 40t-44-40z" fill="#8D5A3B" stroke="${INK}" stroke-width="3"/>
  ${dot(279, 122, 17, "#fff", 4)}${dot(321, 122, 17, "#fff", 4)}${line("M296 120q4-4 8 0M262 118l-10-4M338 118l10-4", 4)}
  <g class="pupils">${dot(279, 122, 7, INK)}${dot(321, 122, 7, INK)}</g>
  ${dot(266, 146, 6, PINK)}${dot(334, 146, 6, PINK)}
  <path class="mouth" d="M287 151q13 12 26 0" fill="none" stroke="${INK}" stroke-width="4" stroke-linecap="round"/></g>`;

const escape = text => text.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

export function draw(holder, { worn, patches, present }) {
  const count = worn.length, long = count >= 5;
  const right = long
    ? "M414 176q50 14 72 92l88 236-72 32-84-206z"
    : "M414 176q50 14 72 92l66 148-72 32-66-128z";
  const shown = worn.slice(-SPOTS.length);
  const spots = shown.map((id, n) => {
    const patch = patches[id], [x, y] = SPOTS[n];
    const wrapped = id === present;
    const label = wrapped ? "A wrapped present. Open it" : `${patch.name} patch${patch.damaged ? ", damaged" : ""}. Look at it`;
    const art = wrapped
      ? `<rect class="edge" width="72" height="72" fill="${MUSTARD}" stroke="${INK}" stroke-width="3"/>${line("M36 0v72M0 36h72", 10, RED)}${shape("M36 2q-24-24-26-6t26 6q24-24 26-6t-26 6z", RED)}`
      : `<rect class="edge" width="72" height="72" rx="3" fill="${PINK}" stroke="${INK}" stroke-width="3" stroke-dasharray="8 5"/>
         <g transform="translate(4 4)">${PICTURES[patch.picture] || PICTURES.tree}</g>
         ${patch.damaged ? line("M6 6l60 60M66 6L6 66", 7) : ""}`;
    return `<g class="patch-spot" role="button" tabindex="0" data-id="${escape(id)}" aria-label="${escape(label)}" transform="translate(${x - 36} ${y - 36}) rotate(${TILT[n]} 36 36)"><title>${escape(wrapped ? "A present" : patch.name)}</title>${art}</g>`;
  }).join("");

  holder.innerHTML = `<svg xmlns="${NS}" viewBox="0 0 600 680" role="group" aria-label="An ugly Christmas sweater with a grandma in it, wearing ${count} ${count === 1 ? "patch" : "patches"}">
    <defs>
      <pattern id="stitch" width="16" height="13" patternUnits="userSpaceOnUse"><path d="M1 2l7 8 7-8" fill="none" stroke="#9C0C24" stroke-width="3" stroke-linecap="round"/></pattern>
      <clipPath id="left"><rect id="hem" width="600" height="680"/></clipPath>
    </defs>
    <path id="yarn" pointer-events="none" fill="none" stroke="${INK}" stroke-width="9" stroke-linecap="round"/><path id="yarn-top" pointer-events="none" fill="none" stroke="${RED}" stroke-width="5" stroke-linecap="round"/>
    <g clip-path="url(#left)">
      ${[["M186 176q-50 14-72 92L48 416l72 32 66-128z"], [right]].map(([d]) =>
        `<path d="${d}" fill="${RED}"/><path d="${d}" fill="url(#stitch)"/><path d="${d}" fill="none" stroke="${INK}" stroke-width="4" stroke-linejoin="round"/>`).join("")}
      ${line("M58 394l72 32", 16, GREEN)}${long ? line("M565 480l-72 32", 16, GREEN) : line("M542 394l-72 32", 16, GREEN)}
      ${["M186 176q56-20 72-20h84q16 0 72 20l12 414H174z"].map(d =>
        `<path d="${d}" fill="${RED}"/><path d="${d}" fill="url(#stitch)"/>`).join("")}
      ${zig(505, MUSTARD)}${zig(519, GREEN)}
      <path d="M174 590h252l-2 34H176z" fill="${GREEN}" stroke="${INK}" stroke-width="4" stroke-linejoin="round"/>
      ${line("M194 594v26M216 594v26M238 594v26M260 594v26M282 594v26M304 594v26M326 594v26M348 594v26M370 594v26M392 594v26M410 594v26", 3)}
      <path d="M186 176q56-20 72-20h84q16 0 72 20l12 414H174z" fill="none" stroke="${INK}" stroke-width="4" stroke-linejoin="round"/>
      ${count >= 3 ? reindeer : ""}${count >= 2 ? tinsel(long) : ""}${count >= 4 ? poms : ""}
      ${spots}
    </g>
    ${head}
    <path d="M250 158q50 46 100 0l8 14q-58 56-116 0z" fill="${GREEN}" stroke="${INK}" stroke-width="4" stroke-linejoin="round"/>
    ${count >= 1 ? lights : ""}
  </svg>`;
}

// How much of the sweater is left while the thread runs: 1 is all of it.
export function hem(holder, left) {
  const height = 190 + 490 * left;
  holder.querySelector("#hem")?.setAttribute("height", String(height));
  const y = Math.min(612, height);
  const d = `M416 ${y}C446 ${y + 26} 472 ${y + 10} 496 ${y + 38}S532 ${y + 52} 556 ${y + 55}`;
  holder.querySelector("#yarn")?.setAttribute("d", d);
  holder.querySelector("#yarn-top")?.setAttribute("d", d);
}

export function look(holder, x, y) {
  for (const eyes of holder.querySelectorAll(".pupils")) {
    const box = eyes.getBoundingClientRect();
    const dx = x - box.x - box.width / 2, dy = y - box.y - box.height / 2;
    const far = Math.max(1, Math.hypot(dx, dy) / 5);
    eyes.setAttribute("transform", `translate(${(dx / far).toFixed(1)} ${(dy / far).toFixed(1)})`);
  }
}
