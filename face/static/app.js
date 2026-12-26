import { draw, hem, look } from "/sweater.js";

const $ = id => document.getElementById(id);
const sweater = $("sweater");
let state = { worn: [], patches: {}, present: null, diary: [], pulls: [], job: null };
let busy = true, soundOn = false, audio = null;

// ---------- Talking to the server ----------

async function api(path, body) {
  const options = body === undefined ? {} : { method: "POST", headers: { "X-Knitmas": "1", "Content-Type": "application/json" }, body: JSON.stringify(body) };
  let reply;
  try { reply = await fetch(path, options); } catch { throw new Error("I can't hear you. Check your connection."); }
  const type = reply.headers.get("Content-Type") || "";
  if (!type.includes("json")) throw new Error("I nodded off. Reload the page.");
  const data = await reply.json();
  if (!reply.ok) throw new Error(data.error || "Something snagged.");
  return data;
}

const pause = ms => new Promise(done => setTimeout(done, ms));

// ---------- What she says ----------

function element(tag, text, className) {
  const made = document.createElement(tag);
  if (text !== undefined) made.textContent = text;
  if (className) made.className = className;
  return made;
}

function button(text, action, className) {
  const made = element("button", text, className);
  made.type = "button";
  made.addEventListener("click", action);
  return made;
}

function nice(value) {
  if (value === true) return "Yes";
  if (value === false) return "No";
  if (typeof value === "number") return value.toLocaleString("en", { maximumFractionDigits: 2 });
  const time = /^(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d)/.exec(value);
  if (!time) return String(value);
  const [, y, m, d, h, min] = time.map(Number);
  return new Date(y, m - 1, d, h, min).toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

const words = key => { const text = key.replaceAll("_", " "); return text[0].toUpperCase() + text.slice(1); };

function facts(answer) {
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
    row.append(element("dt", words(key)), dd);
    $("facts").append(row);
  }
  $("facts").hidden = !$("facts").childElementCount;
}

const LABELS = { head: "In my head, so check it", broken: "That patch broke", pile: "From your reading pile", book: "From my pattern book" };

function tell(say, { how, patch, file, answer, buttons = [], loud = true } = {}) {
  $("say").textContent = say;
  const label = how === "patch" ? `From the ${state.patches[patch]?.name ?? "new"} patch` : LABELS[how];
  $("how").hidden = !label;
  $("how").textContent = label ? label + (file ? `: ${file}` : "") : "";
  $("how").className = `how ${how || ""}`;
  $("stages").hidden = $("clock").hidden = true;
  facts(answer);
  $("next").replaceChildren(...buttons);
  if (loud) speak(say);
}

async function speak(text) {
  if (!soundOn) return;
  try {
    const reply = await fetch("/api/say", { method: "POST", headers: { "X-Knitmas": "1", "Content-Type": "application/json" }, body: JSON.stringify({ text }) });
    if (!reply.ok) return;
    audio?.pause();
    const link = URL.createObjectURL(await reply.blob());
    audio = new Audio(link);
    audio.addEventListener("ended", () => URL.revokeObjectURL(link));
    await audio.play();
  } catch { /* the words are on the page either way */ }
}

// ---------- Drawing ----------

function setBusy(on) {
  busy = on;
  for (const id of ["send", "talk", "thread"]) $(id).disabled = on;
}

function redraw() {
  draw(sweater, state);
  const loose = state.worn.length > 0;
  $("thread").hidden = !loose;
  $("thread").setAttribute("aria-label", loose ? `Pull the thread on ${wornName(state.worn.at(-1))}, the newest patch` : "");
  restThread();
  drawBook();
  drawDiary();
}

const wornName = id => id === state.present ? "the wrapped present" : state.patches[id].name;

async function refresh() {
  state = await api("/api/state");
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

function when(stamp) {
  return new Date(stamp).toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

function drawDiary() {
  $("diary").hidden = !state.diary.length;
  const how = { head: "in her head", patch: "with a patch", broken: "a patch broke", pile: "from the reading pile" };
  $("entries").replaceChildren(...state.diary.map(entry => {
    const row = element("li"), text = element("div");
    text.append(element("strong", entry.said), element("p", entry.answer));
    row.append(text, element("span", `${when(entry.at)}, ${how[entry.how] || ""}`, "small"));
    return row;
  }));
}

// ---------- The thread ----------

const REST = { x: 566, y: 612 };  // in the sweater's own measurements

function placeThread(point) {
  const svg = sweater.querySelector("svg");
  if (!svg || $("thread").hidden) return;
  // Slack wool hangs in a loop, and the loop straightens as it is pulled.
  const slack = Math.max(0, 1 - Math.hypot(point.x - REST.x, point.y - REST.y) / 110) * 62;
  const middle = (416 + point.x) / 2, low = Math.max(612, point.y) + slack;
  const d = `M416 612C${416 + slack / 3} ${low} ${middle - slack} ${low + slack / 3} ${middle} ${(612 + point.y) / 2 + slack * .55}S${point.x - slack / 2} ${point.y + slack} ${point.x} ${point.y}`;
  svg.querySelector("#yarn").setAttribute("d", d);
  svg.querySelector("#yarn-top").setAttribute("d", d);
  const at = new DOMPoint(point.x, point.y).matrixTransform(svg.getScreenCTM());
  const box = sweater.parentElement.getBoundingClientRect();
  $("thread").style.translate = `${at.x - box.x}px ${at.y - box.y}px`;
}
function restThread() {
  const svg = sweater.querySelector("svg");
  if (!svg) return;
  // On a narrow screen, hang the handle a little further in so it stays on the page.
  const edge = sweater.parentElement.getBoundingClientRect().right - 58;
  const most = new DOMPoint(edge, 0).matrixTransform(svg.getScreenCTM().inverse()).x;
  placeThread({ x: Math.min(REST.x, most), y: REST.y + (most < REST.x ? 24 : 0) });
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
  const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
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

function confirmPull(id) {
  if (busy || !id || $("pull").open) return;
  const off = state.worn.slice(state.worn.indexOf(id)).reverse();
  $("pull-text").textContent = off.length === 1 ? "This comes off:" : `These ${off.length} come off, because they were knitted after it:`;
  if (off.length > 1) $("pull-text").textContent = `Everything knitted after ${wornName(id)} comes off too:`;
  $("pull-list").replaceChildren(...off.map(patch => element("li", wornName(patch))));
  $("patch").close();
  $("pull").returnValue = "no";
  $("pull").onclose = () => { if ($("pull").returnValue === "yes") start("/api/unravel", { patch: id }); };
  $("pull").showModal();
}

// ---------- Long work ----------

const OPENING = { knit: "Needles out. Give me a moment.", again: "I kept the pattern. Hold still.", night: "Let me look back over the diary.", unravel: "There goes the wool…" };

async function start(path, body) {
  setBusy(true);
  tell(OPENING[path.split("/").pop()], { loud: false });
  try { await watch((await api(path, body)).job); }
  catch (error) { tell(error.message); }
  setBusy(false);
}

async function watch(job) {
  tell(OPENING[job.kind]);
  document.body.classList.add("working");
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
    try { job = (await api("/api/job")).job ?? job; } catch { /* keep the last news and try again */ }
  }
  running = false;
  document.body.classList.remove("working");
  await refresh().catch(() => {});
  if (job.error) return tell(job.error);
  if (job.kind === "unravel") {
    tell(job.result.say, { buttons: [] });
    facts({ came_off: job.result.off.map(id => state.patches[id].name), time_to_go_back: `${job.result.seconds} seconds` });
  } else if (job.result.patch && job.result.patch !== state.present) {
    const patch = state.patches[job.result.patch];
    tell(job.result.say, { buttons: [button(`Look at ${patch.name}`, () => openPatch(patch.id), "plain")] });
    facts({ new_patch: patch.name, what_it_does: patch.does });
  } else greet();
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

const again = id => { $("patch").close(); return start("/api/again", { patch: id }); };

// ---------- Asking ----------

async function ask(said, fresh = false) {
  if (busy) return;
  setBusy(true);
  tell("Let me think…", { loud: false });
  try {
    const reply = await api("/api/ask", { said, fresh });
    if (reply.job) await watch(reply.job);
    else {
      await refresh().catch(() => {});
      const buttons = [];
      if (reply.how === "head") buttons.push(button("Knit me a patch for this", () => ask(`Knit me a patch for requests like this: ${said}`.slice(0, 600)), "plain"));
      if (reply.how === "broken") buttons.push(button("Pull its thread", () => confirmPull(reply.patch)));
      if (reply.how === "patch") buttons.push(button("Look at the patch", () => openPatch(reply.patch), "plain"));
      if (reply.how === "book") {
        if (!reply.worn) buttons.push(button("Knit it again", () => again(reply.patch)));
        buttons.push(button("Make a new one", () => ask(said, true), "plain"));
      }
      tell(reply.say, { ...reply, buttons });
    }
  } catch (error) { tell(error.message); }
  setBusy(false);
}

$("ask").addEventListener("submit", event => {
  event.preventDefault();
  const said = $("said").value.trim();
  if (!said || busy) return;
  $("said").value = "";
  ask(said);
});

// ---------- Talking out loud ----------

let recorder = null;
$("talk").addEventListener("click", async () => {
  if (recorder) return recorder.stop();
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
  catch { return tell("I can't hear you. Let this page use your microphone, or type instead."); }
  const pieces = [];
  recorder = new MediaRecorder(stream);
  recorder.ondataavailable = event => pieces.push(event.data);
  recorder.onstop = async () => {
    const kind = recorder.mimeType;
    recorder = null;
    $("talk").textContent = "Talk";
    stream.getTracks().forEach(track => track.stop());
    tell("Let me think…", { loud: false });
    try {
      const reply = await fetch("/api/listen", { method: "POST", headers: { "X-Knitmas": "1", "Content-Type": kind }, body: new Blob(pieces) });
      const data = await reply.json();
      if (!reply.ok) throw new Error(data.error);
      if (!data.said) return tell("I didn't catch a word of that.");
      await ask(data.said);
    } catch (error) { tell(error.message || "I couldn't make that out."); }
  };
  recorder.start();
  $("talk").textContent = "Stop";
  tell("I'm listening. Press Stop when you're done.", { loud: false });
});

// ---------- The patch card ----------

function openPatch(id) {
  const patch = state.patches[id];
  if (id === state.present) return openPresent();
  const on = state.worn.includes(id);
  $("patch-name").textContent = patch.name;
  $("patch-does").textContent = patch.does;
  $("patch-meta").textContent = `${patch.by === "night" ? "Knitted overnight" : "You asked for it"}, ${when(patch.knitted)}. Passed on try ${patch.tries}.` + (patch.damaged ? " Another patch has damaged this one, so I won't use it. Pulling the thread on the patch after it puts it right." : "");
  $("patch-why").replaceChildren();
  if (patch.because) {
    const list = element("ul");
    list.append(...patch.because.map(entry => element("li", `“${entry.said}” (${when(entry.at)})`)));
    $("patch-why").append(element("p", "Because you asked:"), list);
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

function openPresent() {
  const patch = state.patches[state.present];
  const test = patch.tests.find(row => row.right);
  tell(`It's a ${patch.name.toLowerCase()} patch. ${patch.does}`, {
    buttons: [
      button("Keep it", async () => {
        try { await api("/api/unwrap", { patch: patch.id }); await refresh(); tell("Good. It's yours. Ask me for it any time."); }
        catch (error) { tell(error.message); }
      }),
      button("Pull the thread", () => confirmPull(patch.id), "danger"),
    ],
  });
  facts({ because_you_asked: (patch.because || []).map(entry => entry.said), one_it_passed: test ? test.said : null });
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
  $("calm").setAttribute("aria-pressed", String(on));
}
setCalm((localStorage.getItem("calm") ?? String(matchMedia("(prefers-reduced-motion: reduce)").matches)) === "true");
$("calm").addEventListener("click", () => {
  const on = !root.classList.contains("calm");
  setCalm(on);
  localStorage.setItem("calm", String(on));
});
$("sound").addEventListener("click", () => {
  soundOn = !soundOn;
  $("sound").textContent = soundOn ? "Sound on" : "Sound off";
  $("sound").setAttribute("aria-pressed", String(soundOn));
  if (soundOn) speak($("say").textContent); else audio?.pause();
});
addEventListener("pointermove", event => { if (!root.classList.contains("calm")) look(sweater, event.clientX, event.clientY); }, { passive: true });
addEventListener("resize", restThread);
document.fonts.ready.then(restThread);

function greet() {
  if (state.present) return tell("I made you something last night.", { buttons: [button("Unwrap it", openPresent)] });
  if (!state.worn.length) {
    const ideas = ["Knit me a tool that says what's due this week", "Knit me a tool that turns any time zone into Nigeria time", "Knit me a tool that remembers when I last stood up"];
    return tell("I'm a bit bare. Ask me for something.", { buttons: ideas.map(idea => button(idea, () => ask(idea), "plain")) });
  }
  const damaged = state.worn.find(id => state.patches[id].damaged);
  if (damaged) return tell(`Something has chewed my ${state.patches[damaged].name} patch. Pull the newest thread and I'll be right again.`);
  const morning = state.night && !state.night.patch && Date.now() - new Date(state.night.at) < 12 * 3600e3;
  tell(morning ? state.night.say : "What do you need?");
}

(async function hello() {
  try {
    await refresh();
    setBusy(false);
    if (state.job && !state.job.done) { setBusy(true); await watch(state.job); setBusy(false); }
    else greet();
    const { damaged } = await api("/api/check", {});
    if (damaged.length) { await refresh(); if (!busy) greet(); }
  } catch (error) { redraw(); tell(error.message); setBusy(false); }
})();
