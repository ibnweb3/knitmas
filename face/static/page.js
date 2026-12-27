import { draw, hem, look } from "/sweater.js";

// Everything both pages share: her, the thread, the patch card, and watching real work happen.
export const $ = id => document.getElementById(id);
const sweater = $("sweater");
export let state = { worn: [], patches: {}, present: null, diary: [], pulls: [], job: null };
export let busy = true;

// What each page fills in for itself.
export const page = { greet() {}, drawn() {}, speak() {}, controls: ["thread"], ticket: null };

// ---------- Talking to the server ----------

export async function api(path, body, patience = 300_000) {
  const options = { signal: AbortSignal.timeout(patience) };
  if (body !== undefined) {
    const headers = { "X-Knitmas": "1", "Content-Type": "application/json" };
    if (page.ticket) headers["X-Ticket"] = page.ticket;
    Object.assign(options, { method: "POST", headers, body: JSON.stringify(body) });
  }
  let reply;
  try { reply = await fetch(path, options); } catch { throw new Error("I can't hear you. Check your connection."); }
  const type = reply.headers.get("Content-Type") || "";
  if (!type.includes("json")) throw new Error("I nodded off. Reload the page.");
  const data = await reply.json();
  if (!reply.ok) throw new Error(data.error || "Something snagged.");
  if (data.ticket) page.ticket = data.ticket;
  return data;
}

export const pause = ms => new Promise(done => setTimeout(done, ms));

// ---------- What she says ----------

export function element(tag, text, className) {
  const made = document.createElement(tag);
  if (text !== undefined) made.textContent = text;
  if (className) made.className = className;
  return made;
}

export function button(text, action, className) {
  const made = element("button", text, className);
  made.type = "button";
  made.addEventListener("click", action);
  return made;
}

function nice(value) {
  if (value === true) return "Yes";
  if (value === false) return "No";
  if (typeof value === "number") return value.toLocaleString("en", { maximumFractionDigits: 2 });
  if (value && typeof value === "object") {
    const parts = Object.entries(value).filter(([, part]) => part !== null && part !== undefined).map(([k, part]) => `${words(k)}: ${nice(part)}`);
    return parts.length ? parts.join(", ") : JSON.stringify(value);
  }
  const time = /^(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d)/.exec(value);
  if (!time) return String(value);
  const [, y, m, d, h, min] = time.map(Number);
  const clock = h || min ? { hour: "2-digit", minute: "2-digit" } : {};  // midnight means only the day is known
  return new Date(y, m - 1, d, h, min).toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", year: "numeric", ...clock });
}

const words = key => { const text = String(key ?? "").replaceAll("_", " "); return text ? text[0].toUpperCase() + text.slice(1) : ""; };

export function facts(answer) {
  $("facts").replaceChildren();
  for (const [key, value] of Object.entries(answer || {})) {
    if (value === null || (Array.isArray(value) && !value.length)) continue;
    const row = element("div"), dd = element("dd");
    if (Array.isArray(value)) {
      const list = element("ul");
      list.append(...value.map(item => element("li", typeof item === "object"
        ? [item.name, item.time, item.number].filter(part => part !== null && part !== undefined).map(nice).join(", ") : nice(item))));
      dd.append(list);
    } else dd.textContent = nice(value);
    if (dd.textContent.length > 90 && !Array.isArray(value)) row.className = "long";
    row.append(element("dt", words(key)), dd);
    $("facts").append(row);
  }
  $("facts").hidden = !$("facts").childElementCount;
}

const LABELS = { head: "In my head, so check it", broken: "That patch broke", pile: "From your reading pile", left: "From your projects", book: "From my pattern book" };

export function tell(say, { how, patch, file, answer, buttons = [], loud = true } = {}) {
  $("say").textContent = say;
  const label = how === "patch" ? `From the ${state.patches[patch]?.name ?? "new"} patch` : LABELS[how];
  $("how").hidden = !label;
  $("how").textContent = label ? label + (file ? `: ${file}` : "") : "";
  $("how").className = `how ${how || ""}`;
  $("stages").hidden = $("clock").hidden = true;
  facts(answer);
  $("next").replaceChildren(...buttons);
  if (loud) page.speak(say);
}

// ---------- Drawing ----------

export function setBusy(on) {
  busy = on;
  for (const id of page.controls) $(id).disabled = on;
}

export function redraw() {
  draw(sweater, state);
  for (const id of state.worn) wornNameThen[id] = wornName(id);
  const loose = state.worn.length > 0;
  $("thread").hidden = !loose;
  $("thread").setAttribute("aria-label", loose ? `Pull the thread on ${wornName(state.worn.at(-1))}, the newest patch` : "");
  restThread();
  drawBook();
  page.drawn();
}

const wornNameThen = {};  // a patch's name, for after it is gone
export const wornName = id => id === state.present ? "the wrapped present" : state.patches[id].name;

export async function refresh() {
  state = await api("/api/state", undefined, 8000);
  redraw();
}

function drawBook() {
  const off = Object.values(state.patches).filter(patch => !state.worn.includes(patch.id)).reverse();
  $("book").hidden = !off.length;
  $("book-count").textContent = `(${off.length} not on the sweater)`;
  $("patterns").replaceChildren(...off.map(patch => {
    const row = element("li"), text = element("div");
    text.append(element("strong", patch.name), element("p", patch.does));
    row.append(text, button("Knit it again", () => again(patch.id)), button("Look", () => openPatch(patch.id), "plain"));
    return row;
  }));
}

export function when(stamp) {
  if (!stamp) return "";
  const date = new Date(stamp);
  if (Number.isNaN(date.getTime())) return String(stamp);
  return date.toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

// ---------- The thread ----------

const REST = { x: 566, y: 612 };  // in the sweater's own measurements

function placeThread(point) {
  const svg = sweater.querySelector("svg");
  if (!svg || $("thread").hidden) return;
  const ctm = svg.getScreenCTM();
  if (!ctm) return;
  // Slack wool hangs in a loop, and the loop straightens as it is pulled.
  const slack = Math.max(0, 1 - Math.hypot(point.x - REST.x, point.y - REST.y) / 110) * 62;
  const middle = (416 + point.x) / 2, low = Math.max(612, point.y) + slack;
  const d = `M416 612C${416 + slack / 3} ${low} ${middle - slack} ${low + slack / 3} ${middle} ${(612 + point.y) / 2 + slack * .55}S${point.x - slack / 2} ${point.y + slack} ${point.x} ${point.y}`;
  svg.querySelector("#yarn").setAttribute("d", d);
  svg.querySelector("#yarn-top").setAttribute("d", d);
  const at = new DOMPoint(point.x, point.y).matrixTransform(ctm);
  const box = sweater.parentElement.getBoundingClientRect();
  $("thread").style.translate = `${at.x - box.x}px ${at.y - box.y}px`;
}
export function restThread() {
  const svg = sweater.querySelector("svg");
  if (!svg) return;
  const ctm = svg.getScreenCTM();
  if (!ctm) return;
  // On a narrow screen, hang the handle cleanly below the green hem (y=624) with an 8px gap.
  const half = Math.max(58, ($("thread").offsetWidth || 104) / 2 + 8);
  const edge = sweater.parentElement.getBoundingClientRect().right - half;
  const most = new DOMPoint(edge, 0).matrixTransform(ctm.inverse()).x;
  const narrow = most < REST.x;
  const y = narrow ? Math.max(REST.y, 624 + 34 / Math.max(0.2, ctm.d)) : REST.y;
  placeThread({ x: Math.min(REST.x, most), y });
}

let drag = null, dragged = false;
$("thread").addEventListener("pointerdown", event => {
  drag = { x: event.clientX, y: event.clientY };
  dragged = false;
  $("thread").setPointerCapture(event.pointerId);
});
$("thread").addEventListener("pointermove", event => {
  if (!drag) return;
  const pulled = Math.hypot(event.clientX - drag.x, event.clientY - drag.y);
  if (pulled < 6 && !dragged) return;
  dragged = true;
  const svg = sweater.querySelector("svg");
  const ctm = svg?.getScreenCTM();
  if (!ctm) return;
  const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(ctm.inverse());
  placeThread(point);
  if (pulled > 130) { letGo(); confirmPull(state.worn.at(-1)); }
});
function letGo() { if (drag) { drag = null; restThread(); } }
$("thread").addEventListener("pointerup", letGo);
$("thread").addEventListener("pointercancel", letGo);
$("thread").addEventListener("click", () => {
  if (!dragged) confirmPull(state.worn.at(-1));
  dragged = false;
});

export function confirmPull(id) {
  if (busy || !id || $("pull").open) return;
  const off = state.worn.slice(state.worn.indexOf(id)).reverse();
  $("pull-text").textContent = off.length === 1 ? "This comes off:" : `These ${off.length} come off, because everything knitted after ${wornName(id)} goes too:`;
  $("pull-list").replaceChildren(...off.map(patch => element("li", wornName(patch))));
  $("patch").close();
  $("pull").returnValue = "no";
  $("pull").onclose = () => { if ($("pull").returnValue === "yes") start("/api/unravel", { patch: id }); };
  $("pull").showModal();
}

// ---------- Long work ----------

const OPENING = { knit: "Needles out. Give me a moment.", again: "I kept the pattern. Hold still.", night: "Let me look back over the diary.", unravel: "There goes the wool…",
  vet: "Glasses on. Let me be harsh.", read: "Glasses on. Let me read it all.",
  answers: "Pencil out. Let me write it down." };

export async function start(path, body) {
  setBusy(true);
  tell(OPENING[path.split("/").pop()], { loud: false });
  try { await watch((await api(path, body)).job); }
  catch (error) {
    await refresh().catch(() => {});
    tell(error.message, { buttons: page.after?.() ?? [] });
  }
  setBusy(false);
}

export async function watch(job, opening = OPENING[job.kind]) {
  const boot = state.boot, expected = state.worn;
  tell(opening, { loud: job.kind !== "unravel" });
  document.body.classList.add("working");
  if (job.kind === "unravel") $("thread").hidden = true;
  const began = performance.now() - job.seconds * 1000;
  let running = true;
  const calm = document.documentElement.classList.contains("calm");
  (function tick() {
    if (!running) return;
    const seconds = (performance.now() - began) / 1000;
    $("clock").textContent = `${seconds.toFixed(1)} s`;
    if (job.kind === "unravel" && !calm) hem(sweater, Math.exp(-seconds / 3));
    requestAnimationFrame(tick);
  })();
  while (!job.done) {
    showStages(job);
    await pause(400);
    let news;
    try { news = await api("/api/job", undefined, 5000); } catch { continue; /* keep the last news and try again */ }
    if (boot && news.boot !== boot) {
      // This page's own computer went back in time, and its memory of the job with it. See what is really left.
      try { await refresh(); } catch { continue; }
      const off = expected.filter(id => !state.worn.includes(id)).reverse();
      job = { ...job, done: true, at: null, result: { off, seconds: +((performance.now() - began) / 1000).toFixed(1), say: "Fine. I never liked that one either." },
              error: off.length ? null : "I went back, but nothing came off. Try again." };
    } else job = news.job ?? job;
  }
  running = false;
  document.body.classList.remove("working");
  const names = Object.fromEntries(expected.map(id => [id, wornNameThen[id]]));
  await refresh().catch(redraw);
  if (job.error) return tell(job.error, { buttons: page.after?.() ?? [] });
  if (page.finished?.(job)) return;
  if (job.kind === "unravel") {
    tell(job.result.say, { buttons: page.after?.() ?? [] });
    facts({ came_off: job.result.off.map(id => names[id] ?? "a patch"), time_to_go_back: `${job.result.seconds} seconds` });
  } else if (job.result.patch && job.result.patch !== state.present) {
    const patch = state.patches[job.result.patch];
    tell(job.result.say, { buttons: [button(`Look at ${patch.name}`, () => openPatch(patch.id), "plain"), ...(page.after?.() ?? [])] });
    facts({ new_patch: patch.name, what_it_does: patch.does });
  } else page.greet();
}

function showStages(job) {
  $("clock").hidden = $("stages").hidden = false;
  $("stages").replaceChildren(...job.stages.map(stage => {
    const now = stage.key === job.at, done = stage.seconds !== null;
    const row = element("li", undefined, now ? "now" : done ? "done" : "");
    row.append(element("b", done ? "✓" : now ? "…" : ""), element("span", stage.label), element("span", done ? `${stage.seconds} s` : ""));
    return row;
  }));
  const early = ["plan", "examples", "write", "try"].includes(job.at);
  const extra = [];
  if (job.tries > 1) extra.push(element("p", `Dropped a stitch. This is try ${job.tries} of 3.`));
  if (job.kind === "knit" && early) extra.push(button("Stop", () => api("/api/cancel", {}).catch(() => {}), "plain"));
  // Rebuild only when something changed, so the Stop button never vanishes under a finger.
  const mark = `${job.tries}${early}`;
  if ($("next").dataset.mark !== mark || !$("next").childElementCount) $("next").replaceChildren(...extra);
  $("next").dataset.mark = mark;
}

export const again = id => { $("patch").close(); return start("/api/again", { patch: id }); };

// ---------- The patch card ----------

export function openPatch(id) {
  const patch = state.patches[id];
  if (!patch) return;
  if (id === state.present) return openPresent();
  const on = state.worn.includes(id);
  $("patch-name").textContent = patch.name;
  $("patch-does").textContent = patch.does;
  const passed = patch.tries === 1 ? "Passed on the first try." : `Passed on try ${patch.tries}.`;
  $("patch-meta").textContent = `${patch.by === "night" ? "Knitted overnight" : "You asked for it"}, ${when(patch.knitted)}. ${passed}` + (patch.damaged ? " Another patch has damaged this one, so I won't use it. Pulling the thread on the patch after it puts it right." : "");
  $("patch-why").replaceChildren();
  if (patch.because) {
    const list = element("ul");
    list.append(...patch.because.map(entry => element("li", `${entry.rule ? `${entry.rule}: ` : ""}“${entry.said}” (${when(entry.at)})`)));
    $("patch-why").append(element("p", patch.kind === "recipe" ? "Because you said:" : "Because you asked:"), list);
    if (patch.sample) $("patch-why").append(element("p", `A made-up example: ${patch.sample.about}`), element("p", `Before: “${patch.sample.before}”`), element("p", `With it: “${patch.sample.after}”`));
  }
  $("patch-tests").replaceChildren(...patch.tests.map(test => {
    const row = element("li");
    row.append(element("p", `${test.right ? "✓ Right" : "✗ Different from what she expected"}: ${test.about}`), element("p", `She said: “${test.said}”`));
    if (!test.right) row.append(element("code", `Expected ${JSON.stringify(test.expected)}, got ${JSON.stringify(test.got)}`));
    return row;
  }));
  $("patch-code").textContent = patch.code;
  $("patch-buttons").replaceChildren(on ? button("Pull this thread", () => confirmPull(id), "danger") : button("Knit it again", () => again(id)));
  $("patch").showModal();
  $("patch").scrollTop = 0;
}

// What a recipe changes, on a made-up example.
const difference = patch => patch.sample ? { made_up_example: patch.sample.about, before: patch.sample.before, with_it: patch.sample.after } : {};

export function openPresent() {
  const patch = state.patches[state.present];
  if (!patch) return;
  const test = patch.tests.find(row => row.right);
  const keep = button("Keep it", async () => {
    keep.disabled = true;
    try {
      await api("/api/unwrap", { patch: patch.id });
      await refresh();
      tell("Good. It's yours. Ask me for it any time.", { buttons: page.kept?.(patch.id) ?? [] });
    }
    catch (error) { keep.disabled = false; tell(error.message); }
  });
  const recipe = patch.kind === "recipe";
  tell(recipe ? `You keep asking for this: ${patch.asked.replace(/\.$/, "").toLowerCase()}. From now on I do it your way the first time.` : `It's a ${patch.name.toLowerCase()} patch. ${patch.does}`, {
    buttons: [
      keep,
      button("Pull the thread", () => confirmPull(patch.id), "danger"),
    ],
  });
  if (recipe) {
    const show = () => facts({ because_you_said: patch.because.map(entry => `${entry.rule}: “${entry.said}”`), ...difference(patch) });
    show();
    if (!patch.sample) api("/api/sample", { id: patch.id }, 50_000).then(sample => { patch.sample = sample; if (keep.isConnected) show(); }).catch(() => {});
  }
  else facts({ because_you_asked: (patch.because || []).map(entry => entry.said), one_it_passed: test ? test.said : null });
}

sweater.addEventListener("click", event => {
  const spot = event.target.closest(".patch-spot");
  if (spot && !busy) openPatch(spot.dataset.id);
});
sweater.addEventListener("keydown", event => {
  if ((event.key === "Enter" || event.key === " ") && event.target.matches(".patch-spot")) {
    event.preventDefault();
    if (!busy) openPatch(event.target.dataset.id);
  }
});

// ---------- Switches, eyes and the first hello ----------

const root = document.documentElement;
function setCalm(on) {
  root.classList.toggle("calm", on);
  root.classList.toggle("motion", !on);
  $("calm").setAttribute("aria-pressed", String(on));
}
setCalm((localStorage.getItem("calm") ?? String(matchMedia("(prefers-reduced-motion: reduce)").matches)) === "true");
$("calm").addEventListener("click", () => {
  const on = !root.classList.contains("calm");
  setCalm(on);
  localStorage.setItem("calm", String(on));
});
// A press outside a dialog closes it. Not where you type: a slip there would lose your words.
for (const dialog of document.querySelectorAll("dialog:not(:has(textarea))")) {
  dialog.addEventListener("pointerdown", event => {
    const box = dialog.getBoundingClientRect();
    if (event.target === dialog && (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom)) dialog.close();
  });
}
addEventListener("pointermove", event => { if (!root.classList.contains("calm")) look(sweater, event.clientX, event.clientY); }, { passive: true });
addEventListener("resize", restThread);
if ("ResizeObserver" in window) new ResizeObserver(restThread).observe(sweater);
document.fonts.ready.then(restThread);
