import { $, page, state, busy, api, element, button, tell, setBusy, redraw, refresh, when, watch, again, openPatch, openPresent, confirmPull } from "/page.js";
import { drawDesk, openChecked, hackathonRow } from "/desk.js";
import { drawProjects, openProject } from "/projects.js";

page.controls = ["send", "talk", "thread", "vet-send"];
let soundOn = false, audio = null;

page.speak = async function speak(text) {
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
};

page.finished = job => {
  if (job.kind === "answers") {
    tell(job.result.say, { buttons: [button("See the answers", () => openProject(job.result.project))] });
    openProject(job.result.project);
    return true;
  }
  if (job.kind !== "vet" && job.kind !== "read") return false;
  tell(job.result.say, { buttons: [button("See why", () => openChecked(job.result))] });
  openChecked(job.result);
  return true;
};

// What she learned without being told: how you like your writing, and jobs your agent did for you.
function drawNoticed() {
  const jobs = state.diary.filter(entry => entry.how === "agent");
  $("noticed-box").hidden = !state.habits.length && !jobs.length;
  $("noticed-count").textContent = `(${state.habits.length + jobs.length})`;
  const row = (title, lines, side) => {
    const made = element("li"), text = element("div");
    text.append(element("strong", title), ...lines.map(line => element("p", line)));
    made.append(text, element("span", side, "small"));
    return made;
  };
  $("noticed").replaceChildren(
    ...[...state.habits].sort((a, b) => b.asked.length - a.asked.length).map(one =>
      row(one.job, one.rules.map(rule => `“${rule.words}” → ${rule.rule}`), one.asked.length === 1 ? "You asked once" : `You asked ${one.asked.length} times`)),
    ...jobs.map(entry => row(entry.said, [], `Your agent did it, ${when(entry.at)}`)));
}

page.drawn = function drawDiary() {
  drawNoticed();
  drawDesk();
  drawProjects();
  $("diary").hidden = !state.diary.length;
  const how = { head: "in her head", patch: "with a patch", broken: "a patch broke", pile: "from the reading pile", agent: "told by your agent", left: "from your projects" };
  $("entries").replaceChildren(...state.diary.map(entry => {
    const row = element("li"), text = element("div");
    text.append(element("strong", entry.said), element("p", entry.answer));
    row.append(text, element("span", [when(entry.at), how[entry.how]].filter(Boolean).join(", "), "small"));
    return row;
  }));
};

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
      if (reply.how === "hunt") {
        const list = element("ul", undefined, "found");
        list.append(...reply.hackathons.map(hackathonRow));
        $("next").append(list);
      }
    }
  } catch (error) {
    if (!$("said").value.trim()) $("said").value = said;
    tell(error.message);
  }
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
  try {
    recorder = new MediaRecorder(stream);
    recorder.ondataavailable = event => pieces.push(event.data);
    recorder.onstop = async () => {
      const kind = recorder.mimeType;
      recorder = null;
      $("talk").textContent = "Talk";
      $("talk").setAttribute("aria-pressed", "false");
      stream.getTracks().forEach(track => track.stop());
      setBusy(true);
      tell("Let me think…", { loud: false });
      try {
        const reply = await fetch("/api/listen", { method: "POST", headers: { "X-Knitmas": "1", "Content-Type": kind }, body: new Blob(pieces) });
        const type = reply.headers.get("Content-Type") || "";
        if (!type.includes("json")) throw new Error("I nodded off. Reload the page.");
        const data = await reply.json();
        if (!reply.ok) throw new Error(data.error || "I couldn't make that out.");
        if (!data.said) { setBusy(false); return tell("I didn't catch a word of that."); }
        setBusy(false);
        await ask(data.said);
      } catch (error) { setBusy(false); tell(error.message || "I couldn't make that out."); }
    };
    recorder.start();
  } catch {
    recorder = null;
    stream.getTracks().forEach(track => track.stop());
    return tell("I can't record audio in this browser. Type instead.");
  }
  $("talk").textContent = "Stop";
  $("talk").setAttribute("aria-pressed", "true");
  tell("I'm listening. Press Stop when you're done.", { loud: false });
});

$("sound").addEventListener("click", () => {
  soundOn = !soundOn;
  $("sound").textContent = soundOn ? "Sound on" : "Sound off";
  $("sound").setAttribute("aria-pressed", String(soundOn));
  if (soundOn) page.speak($("say").textContent); else audio?.pause();
});

page.greet = function greet() {
  if (state.present) return tell("I made you something last night.", { buttons: [button("Unwrap it", openPresent)] });
  if (!state.worn.length) {
    const ideas = ["Knit me a tool that says what's due this week", "Knit me a tool that turns any time zone into Nigeria time", "Knit me a tool that remembers when I last stood up"];
    return tell("I'm a bit bare. Ask me for something.", { buttons: ideas.map(idea => button(idea, () => ask(idea), "plain")) });
  }
  const damaged = state.worn.find(id => state.patches[id]?.damaged);
  if (damaged) return tell(`Something has chewed my ${state.patches[damaged].name} patch. Pull the newest thread and I'll be right again.`);
  const morning = state.night && !state.night.patch && Date.now() - new Date(state.night.at) < 12 * 3600e3;
  tell(morning ? state.night.say : "What do you need?");
};

(async function hello() {
  try {
    await refresh();
    setBusy(false);
    if (state.job && !state.job.done) { setBusy(true); await watch(state.job); setBusy(false); }
    else page.greet();
    const { damaged } = await api("/api/check", {}).catch(() => ({ damaged: [] }));
    if (damaged.length) { await refresh(); if (!busy) page.greet(); }
  } catch (error) { redraw(); tell(error.message); setBusy(false); }
})();
