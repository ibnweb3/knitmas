// The hackathons she found, and the ideas she checked. Only on her private page.
import { $, state, busy, element, button, start, when } from "/page.js";

const day = iso => iso ? new Date(`${iso}T12:00`).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" }) : null;

function link(href, text) {
  const made = element("a", text);
  if (/^https?:\/\//.test(href)) Object.assign(made, { href, target: "_blank", rel: "noopener noreferrer" });
  return made;
}

// ---------- Hackathons ----------

const isNew = event => Date.now() - new Date(event.found) < 36 * 3600e3 && state.hackathons.some(other => new Date(event.found) - new Date(other.found) > 3600e3);
const FILTERS = { All: () => true, New: isNew, Online: event => event.online, Cash: event => event.cash };
let filter = "All";

export function hackathonRow(event) {
  const row = element("li"), text = element("div"), name = element("div");
  name.append(link(event.link, event.name));
  if (isNew(event)) name.append(" ", element("span", "New", "fresh"));
  const prize = event.prize_usd && `$${event.prize_usd.toLocaleString("en")}${event.cash || event.by ? "" : ", not marked as cash"}`;
  text.append(name, element("p", [event.closes ? `Closes ${day(event.closes)}` : "No closing date given", prize, event.online ? "Online" : "In person", event.by && `From a post on X by @${event.by}, so check the page`].filter(Boolean).join(" · ")));
  row.append(text);
  return row;
}

const EMPTY_FILTER = {
  New: "Nothing new since yesterday.",
  Online: "No online hackathons in this list.",
  Cash: "No cash-prize hackathons in this list.",
  All: "None right now.",
};

function drawHackathons() {
  $("hunt-count").textContent = state.hunted ? `(${state.hackathons.length} open, checked ${when(state.hunted)})` : "(she looks tonight)";
  const hasAny = state.hackathons.length > 0;
  $("hunt-filters").hidden = !hasAny;
  if (!hasAny) {
    $("hunt-filters").replaceChildren();
    $("hackathons").replaceChildren(element("li", state.hunted ? "No open hackathons found on the last check." : "She checks Devpost and Devfolio at 02:00 and lists open hackathons here.", "empty"));
    return;
  }
  const names = Object.keys(FILTERS);
  const shown = state.hackathons.filter(FILTERS[filter]);
  $("hunt-filters").replaceChildren(...names.map((name, index) => {
    const count = state.hackathons.filter(FILTERS[name]).length;
    const made = button(`${name} (${count})`, () => { filter = name; drawHackathons(); $("hunt-filters").children[index].focus(); }, "plain");
    made.setAttribute("aria-pressed", String(name === filter));
    return made;
  }));
  $("hackathons").replaceChildren(...shown.map(hackathonRow));
  if (!shown.length) $("hackathons").append(element("li", EMPTY_FILTER[filter] || "None right now.", "empty"));
}

// ---------- Checked ideas ----------

const STAMP = { pass: "Pass", fail: "Fail", "not yet": "Not yet" };

function proofs(rows) {
  const list = element("ul");
  list.append(...rows.map(row => {
    const item = element("li");
    item.append(row.link ? link(row.link, row.text) : `“${row.text}”`);
    if (row.note) item.append(element("div", `Yours adds: ${row.note}`));
    return item;
  }));
  return list;
}

function line(mark, kind, title, why, proof = []) {
  const row = element("li"), text = element("div");
  text.append(element("strong", title));
  if (why) text.append(element("p", why));
  if (proof.length) text.append(proofs(proof));
  row.append(element("span", mark, `stamp ${kind}`), text);
  return row;
}

export function openChecked(found) {
  const { event } = found;
  $("verdict-say").textContent = found.kind === "idea" ? found.say : event.name;
  $("verdict-about").replaceChildren(...(found.kind === "idea" ? [found.idea] : [`Closes ${day(event.closes) ?? "on a day I couldn't find"}. `]));
  if (event?.link) $("verdict-about").append(" ", link(event.link, found.kind === "idea" ? `For ${event.name}` : "Open its page"));
  else if (found.kind === "idea" && event?.name) $("verdict-about").append(` For ${event.name}`);
  const groups = [["Must", "musts"], ["Hand in", "hand_in"], ["Careful", "blockers"], ["Prize", "prizes"], ["Judged", "judging"]];
  $("verdict-rows").replaceChildren(...(found.kind === "idea"
    ? found.rows.map(row => line(STAMP[row.verdict] ?? row.verdict, row.verdict.replace(" ", ""), row.check, row.why, row.proof))
    : groups.flatMap(([mark, key]) => event[key].map(row => line(mark, "", row.what, "", [{ text: row.quote }])))));
  $("verdict-fix").replaceChildren(...(found.fix ? [element("strong", "Change this first"), element("p", found.fix)] : []));
  if (!$("verdict").open) $("verdict").showModal();
  $("verdict").scrollTop = 0;
}

export function drawDesk() {
  drawHackathons();
  $("checks").hidden = !state.checked.length;
  $("checked").replaceChildren(...state.checked.map(found => {
    const row = element("li"), text = element("div");
    const title = found.kind === "idea" ? (found.idea.length > 110 ? `${found.idea.slice(0, 109).trimEnd()}…` : found.idea) : found.event.name;
    text.append(element("strong", title), element("p", `${found.say} · ${when(found.at)}`));
    row.append(text, button("Look", () => openChecked(found), "plain"));
    return row;
  }));
}

function vetTrouble(text = "") {
  $("vet-trouble").textContent = text;
  $("vet-trouble").hidden = !text;
}
for (const id of ["idea", "event", "rules"]) $(id).addEventListener("input", () => vetTrouble());

$("vet-form").addEventListener("submit", event => {
  event.preventDefault();
  vetTrouble();
  if (busy) return vetTrouble("My hands are full. Let me finish this first.");
  const idea = $("idea").value.trim(), link = $("event").value.trim(), rules = $("rules").value.trim();
  const short = idea.split(/\s+/).filter(Boolean).length < 5;
  if ((!idea && !link && !rules) || (idea && short && !link && !rules)) {
    return vetTrouble("Tell me the idea in a sentence (at least 5 words), or give me a link or the rules.");
  }
  $("card").scrollIntoView({ behavior: document.documentElement.classList.contains("calm") ? "auto" : "smooth", block: "nearest" });
  start("/api/vet", { idea, link, rules });
});
