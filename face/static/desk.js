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

function drawHackathons() {
  $("hunt-count").textContent = state.hunted ? `(${state.hackathons.length} open, checked ${when(state.hunted)})` : "(she looks tonight)";
  const shown = state.hackathons.filter(FILTERS[filter]);
  $("hunt-filters").replaceChildren(...Object.keys(FILTERS).map(name => {
    const made = button(name, () => { filter = name; drawHackathons(); $("hunt-filters").children[Object.keys(FILTERS).indexOf(name)].focus(); }, "plain");
    made.setAttribute("aria-pressed", String(name === filter));
    return made;
  }));
  $("hackathons").replaceChildren(...shown.map(hackathonRow));
  if (!shown.length) $("hackathons").append(element("li", filter === "New" ? "Nothing new since yesterday." : "None right now."));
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
  const groups = [["Must", "musts"], ["Hand in", "hand_in"], ["Careful", "blockers"], ["Prize", "prizes"], ["Judged", "judging"]];
  $("verdict-rows").replaceChildren(...(found.kind === "idea"
    ? found.rows.map(row => line(STAMP[row.verdict], row.verdict.replace(" ", ""), row.check, row.why, row.proof))
    : groups.flatMap(([mark, key]) => event[key].map(row => line(mark, "", row.what, "", [{ text: row.quote }])))));
  $("verdict-fix").replaceChildren(...(found.fix ? [element("strong", "Change this first"), element("p", found.fix)] : []));
  if (!$("verdict").open) $("verdict").showModal();
}

export function drawDesk() {
  drawHackathons();
  $("checks").hidden = !state.checked.length;
  $("checked").replaceChildren(...state.checked.map(found => {
    const row = element("li"), text = element("div");
    text.append(element("strong", found.kind === "idea" ? found.idea.slice(0, 110) : found.event.name), element("p", `${found.say} ${when(found.at)}`));
    row.append(text, button("Look", () => openChecked(found), "plain"));
    return row;
  }));
}

$("vet-form").addEventListener("submit", event => {
  event.preventDefault();
  if (!busy) start("/api/vet", { idea: $("idea").value.trim(), link: $("event").value.trim(), rules: $("rules").value.trim() });
});
