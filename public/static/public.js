import { $, page, state, busy, api, pause, element, button, tell, facts, setBusy, redraw, refresh, watch, openPatch, openPresent, again } from "/page.js";

page.controls = ["thread", "skip"];

// A ticket keeps your turn, even when pulling the thread restarts this page's own computer.
Object.defineProperty(page, "ticket", {
  get: () => sessionStorage.getItem("ticket"),
  set: value => { if (value) sessionStorage.setItem("ticket", value); },
});

// ---------- Her recorded voice ----------

const VOICE = {
  "I'm wearing three patches. Try one, or pull the thread and watch it go.": "hello",
  "I made you something last night.": "present",
  "Fine. I never liked that one either.": "pulled",
  "Good. It's yours. Ask me for it any time.": "kept",
  "Back on. I knew you'd miss it.": "again",
  "I'm a bit bare. Knit something back on, or let me sleep on it.": "bare",
};
let soundOn = false, audio = null;
page.speak = text => {
  audio?.pause();
  if (!soundOn || !VOICE[text]) return;
  audio = new Audio(`/voice-${VOICE[text]}.mp3`);
  audio.play().catch(() => {});
};
$("sound").addEventListener("click", () => {
  soundOn = !soundOn;
  $("sound").textContent = soundOn ? "Sound on" : "Sound off";
  $("sound").setAttribute("aria-pressed", String(soundOn));
  if (soundOn) page.speak($("say").textContent); else audio?.pause();
});

// ---------- Things to press ----------

const questions = patch => patch.questions ?? (patch.tomorrow ? [patch.tomorrow] : []);

function tryButtons() {
  return state.worn.filter(id => id !== state.present)
    .flatMap(id => questions(state.patches[id]).map((question, number) => button(question.said, () => tryPatch(id, number), "plain")));
}

function knitBackButtons() {
  return Object.values(state.patches).filter(patch => !state.worn.includes(patch.id) && !patch.sample && patch.questions)
    .map(patch => button(`Knit ${patch.name} again`, () => again(patch.id), "plain"));
}

page.after = () => [...knitBackButtons(), ...tryButtons()];
page.kept = id => [
  ...questions(state.patches[id]).map((question, number) => button(question.said, () => tryPatch(id, number))),
  ...state.worn.filter(other => other !== id && other !== state.present)
    .flatMap(other => questions(state.patches[other]).map((question, number) => button(question.said, () => tryPatch(other, number), "plain"))),
];

async function tryPatch(patch, question) {
  if (busy) return;
  setBusy(true);
  try {
    const reply = await api("/api/try", { patch, question });
    tell(reply.say, { ...reply, buttons: [button("Look at the patch", () => openPatch(patch)), ...tryButtons()] });
  } catch (error) {
    await refresh().catch(() => {});
    tell(error.message, { buttons: page.after() });
  }
  setBusy(false);
}

page.greet = function greet() {
  if (state.present) {
    tell("I made you something last night.", { buttons: [button("Unwrap it", openPresent)] });
    const made = state.patches[state.present].earlier;
    if (made) facts({ knitted_earlier: `${made.slice(0, 16)}. My free thinking is used up or busy, so this is one I made before.` });
    return;
  }
  if (!state.worn.length) return tell("I'm a bit bare. Knit something back on, or let me sleep on it.", { buttons: page.after() });
  const three = state.worn.length === 3 && state.worn.every(id => state.patches[id].questions);
  tell(three ? "I'm wearing three patches. Try one, or pull the thread and watch it go." : "What do you need?", { buttons: tryButtons() });
};

page.drawn = function drawSample() {
  $("tonight").hidden = !state.sample || Boolean(state.present);
  $("sample").replaceChildren(...(state.sample?.said ?? []).map(said => element("li", said)));
};

$("skip").addEventListener("click", async () => {
  if (busy || !state.sample) return;
  setBusy(true);
  $("tonight").hidden = true;
  try { await watch((await api("/api/night", { sample: state.sample.number })).job, "It's two in the morning. Let me look back over the diary."); }
  catch (error) {
    await refresh().catch(() => {});
    tell(error.message, { buttons: page.after() });
  }
  setBusy(false);
});

// ---------- Arriving, and waiting for a turn ----------

(async function arrive() {
  setBusy(true);
  await refresh().catch(() => redraw());
  let tidying = false, misses = 0;
  for (;;) {
    let reply;
    try { reply = await api("/api/hello", { again: tidying }, 10_000); misses = 0; }
    catch (error) {
      misses++;
      if (misses === 6) tell("Waking up the sweater…", { loud: false });
      else if (misses === 30) tell("I'm slow to wake today. Try reloading the page.");
      await pause(700);
      continue;
    }
    if (reply.wait) {  // someone else's turn: you can watch
      await refresh().catch(() => {});
      tell(reply.wait, { loud: false });
      await pause(2000);
      continue;
    }
    if (!reply.tidying) break;
    await refresh().catch(() => {});
    if (!tidying) tell("The last visitor left loose wool everywhere. Let me tidy up.", { loud: false });
    tidying = true;
    await pause(700);
  }
  try {
    await refresh();
    if (state.job && !state.job.done) await watch(state.job);
    else page.greet();
  } catch (error) { redraw(); tell(error.message); }
  setBusy(false);
})();
