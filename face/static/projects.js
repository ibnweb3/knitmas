// What you are entering: the form answers and what is left. Only on her private page.
import { $, state, busy, api, element, button, start, refresh, when } from "/page.js";

let open = null;  // the project in the dialog
const project = () => state.projects.find(one => one.id === open);

const count = (text, unit) => unit === "words" ? text.split(/\s+/).filter(Boolean).length : text.replaceAll("\n", "\r\n").length;

function trouble(text = "") { $("project-trouble").textContent = text; $("project-trouble").hidden = !text; }

async function send(path, body) {
  trouble();
  try {
    const reply = await api(path, body);
    await refresh();
    return reply;
  } catch (error) { trouble(error.message); }
}

// ---------- The list on the page ----------

export function drawProjects() {
  $("projects-count").textContent = state.projects.length ? `(${state.projects.length})` : "";
  $("projects").replaceChildren(...state.projects.map(one => {
    const row = element("li"), text = element("div");
    text.append(element("strong", one.name), element("p", [one.due && `Due ${when(one.due)}`, one.left.length ? `${one.left.length} left to do` : "Nothing left. Send it in."].filter(Boolean).join(" · ")));
    if (one.clash.length) text.append(element("p", `Due within a week of ${one.clash.join(" and ")}. Which one will you drop?`));
    row.append(text, button("Open", () => openProject(one.id), "plain"));
    return row;
  }));
  if (open && $("project").open) {
    if (project()) drawLeft();
    else $("project").close();
  }
}

$("project-new").addEventListener("submit", async event => {
  event.preventDefault();
  const send = $("project-add");
  $("project-new-trouble").hidden = true;
  send.disabled = true;
  try {
    const made = await api("/api/project", { name: $("project-title").value, due: $("project-due").value || null });
    event.target.reset();
    await refresh();
    openProject(made.project);
  } catch (error) {
    $("project-new-trouble").textContent = error.message;
    $("project-new-trouble").hidden = false;
  }
  send.disabled = false;
});

// ---------- One project ----------

function drawLeft() {
  const one = project();
  const counted = one.left.filter(item => !one.todo.some(todo => todo.text === item));
  $("still-left").replaceChildren(...counted.map(item => element("li", item)), ...one.todo.map(todo => {
    const row = element("li"), label = element("label"), box = element("input");
    box.type = "checkbox";
    box.checked = todo.done;
    box.addEventListener("change", () => send("/api/todo", { id: one.id, text: todo.text, done: box.checked }));
    label.append(box, element("span", todo.text));
    row.append(label);
    return row;
  }));
}

function answerRow(answer, number) {
  const row = element("li"), label = element("label", answer.question), box = element("textarea"), under = element("div", undefined, "under");
  const note = element("p"), copy = button("Copy", async () => {
    try { await navigator.clipboard.writeText(box.value); copy.textContent = "Copied"; } catch { copy.textContent = "Select it and copy"; }
    setTimeout(() => { copy.textContent = "Copy"; }, 1500);
  }, "plain");
  box.id = `answer-${number}`;
  label.htmlFor = box.id;
  box.value = answer.text;
  box.rows = Math.min(10, Math.max(2, Math.ceil(answer.text.length / 60)));
  let saved = answer;
  const show = () => {
    const long = count(box.value.trim(), saved.unit), over = saved.limit && long > saved.limit, same = box.value.trim() === saved.text;
    const parts = [`${long}${saved.limit ? ` of ${saved.limit}` : ""} ${saved.unit}`];
    if (over) parts.push(`${long - saved.limit} too many`);
    if (same && saved.missing.length) parts.push(`I still need: ${saved.missing.join("; ")}`);
    if (same && saved.doubt.length) parts.push(`Not in your notes, so check: ${saved.doubt.join(", ")}`);
    note.textContent = parts.join(". ");
    row.className = over || same && !saved.ready ? "waiting" : "";
    copy.disabled = !box.value.trim();
    fine.hidden = over || !same || saved.ready;
  };
  const keep = async sure => {
    const reply = await send("/api/answer", { id: open, number, text: box.value, fine: sure });
    if (reply) { saved = reply.answer; show(); }
  };
  const fine = button("Fine as it is", () => keep(true), "plain"), buttons = element("div", undefined, "answer-buttons");
  box.addEventListener("input", show);
  box.addEventListener("change", () => keep(false));
  show();
  buttons.append(fine, copy);
  under.append(note, buttons);
  row.append(label, box, under);
  return row;
}

export function openProject(id) {
  open = id;
  const one = project();
  trouble();
  $("project-name").textContent = one.name;
  $("project-when").textContent = one.due ? `Due ${when(one.due)}` : "No due date.";
  $("notes").value = one.notes;
  $("form-text").value = "";
  $("answers-title").hidden = !one.answers.length;
  $("answers").replaceChildren(...one.answers.map(answerRow));
  drawLeft();
  if (!$("project").open) $("project").showModal();
  $("project").scrollTop = 0;
}

$("notes").addEventListener("change", () => send("/api/project", { id: open, notes: $("notes").value }));

$("draft-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (busy) return trouble("My hands are full. Let me finish this first.");
  const id = open, form = $("form-text").value;
  if (!await send("/api/project", { id, notes: $("notes").value })) return;
  if ($("notes").value.trim().length < 80) return trouble("Your notes are too thin. Tell me what you built, who it's for and what works, or I'd be making it up.");
  $("project").close();
  start("/api/answers", { id, form });
});

$("todo-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (await send("/api/todo", { id: open, text: $("todo").value, done: false })) $("todo").value = "";
});

let sure = false;
$("project-forget").addEventListener("click", async () => {
  if (!sure) {
    sure = true;
    $("project-forget").textContent = "Really forget it all?";
    return setTimeout(() => { sure = false; $("project-forget").textContent = "Forget this project"; }, 4000);
  }
  await send("/api/forget", { id: open });
});
$("project").addEventListener("close", () => { open = null; });
