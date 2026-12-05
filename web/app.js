import {h, empty, exampleMention, heading, language, table, url} from "./ui.js";
import {changePlan} from "./plan.js";
import {vocabulary} from "./vocabulary.js";
import {evidence} from "./evidence.js";

const main = document.querySelector("main");
const names = {vocabulary: "Vocabulary", plan: "Change plan", evidence: "Evidence", checks: "Draft checks"};
const last = {};
let data;
let selectedChange;

const theme = document.querySelector("#theme");
const system = matchMedia("(prefers-color-scheme: dark)");
let preference;
try { preference = localStorage.getItem("termline.theme"); } catch { /* storage is optional */ }
function applyTheme() {
  const dark = preference ? preference === "dark" : system.matches;
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  theme.title = theme.ariaLabel = "Use " + (dark ? "light" : "dark") + " theme";
  theme.textContent = dark ? "☀" : "◐";
}
theme.onclick = () => {
  preference = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  try { localStorage.setItem("termline.theme", preference); } catch { /* session only */ }
  applyTheme();
};
system.addEventListener("change", applyTheme);
applyTheme();

document.querySelector(".skip").onclick = event => { event.preventDefault(); main.focus(); };

const file = new URLSearchParams(location.search).get("data") || "quickstart.json.gz";
const selector = document.querySelector("#dataset");
if (![...selector.options].some(o => o.value === file)) selector.append(h("option", {value: file}, file));
selector.value = file;
selector.onchange = () => location.assign("?data=" + encodeURIComponent(selector.value) + "#plan");

async function load() {
  if (!file.endsWith(".json.gz") || /[/\\]/.test(file)) throw Error("Choose a .json.gz filename inside web/data.");
  const response = await fetch("./data/" + encodeURIComponent(file));
  if (!response.ok) throw Error(file + " could not be opened (HTTP " + response.status + ").");
  const bytes = await response.arrayBuffer();
  const signature = new Uint8Array(bytes, 0, Math.min(2, bytes.byteLength));
  let json;
  if (signature[0] === 0x1f && signature[1] === 0x8b) {
    if (!("DecompressionStream" in window)) throw Error("Use a browser with native gzip decompression.");
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    json = await new Response(stream).json();
  } else {
    // Hosts with Content-Encoding: gzip already decompressed the response.
    json = JSON.parse(new TextDecoder().decode(bytes));
  }
  for (const key of ["concepts", "terms", "rules", "sources", "changes", "proposals", "documents"]) {
    if (!Array.isArray(json[key])) throw Error("The export is missing its " + key + " list.");
  }
  for (const key of ["meta", "plans", "evidence", "stats"]) {
    if (!json[key] || typeof json[key] !== "object" || Array.isArray(json[key])) throw Error("Invalid export field: " + key);
  }
  json.checks ??= [];
  if (!Array.isArray(json.checks)) throw Error("Invalid export field: checks");
  return json;
}

function checks({data}) {
  return [heading("Draft checks", "Findings from the exported drafts."),
    ...(data.checks.length ? data.checks.map(draft => h("section", {class: "panel"},
      h("div", {class: "detail-title"}, h("h2", {}, draft.path), h("span", {class: "lang-tag"}, language(draft.lang))),
      draft.findings.length ? table(["Finding", "Text", "Offsets", "Advice"], draft.findings.map(f =>
        h("tr", {}, h("td", {}, f.kind), h("td", {lang: draft.lang}, f.surface),
          h("td", {}, f.start + "–" + f.end), h("td", {}, f.message))))
        : h("p", {}, "No findings."))) : [empty("No drafts checked", "This export has no draft checks.")])];
}

function nav(view) {
  document.querySelector("#screens").replaceChildren(...Object.entries(names).map(([id, label]) =>
    h("a", {href: last[id] || url(id), "aria-current": view === id ? "page" : null}, label)));
}

function render() {
  const hash = location.hash.slice(1);
  const split = hash.indexOf("?");
  const view = (split < 0 ? hash : hash.slice(0, split)) || "plan";
  const params = Object.fromEntries(new URLSearchParams(split < 0 ? "" : hash.slice(split + 1)));
  const remember = () => { last[view] = url(view, params); nav(view); };
  function replace(update) {
    Object.assign(params, update);
    history.replaceState(null, "", url(view, params));
    remember();
  }
  if (params.change && data.plans[params.change]) selectedChange = params.change;
  if (!selectedChange || !data.plans[selectedChange]) selectedChange = Object.keys(data.plans)[0];
  const plan = data.plans[selectedChange];
  const example = exampleMention(plan, data.evidence);
  if (view === "plan" && plan && !last.evidence?.startsWith(url("evidence", {change: selectedChange}) + "&")) {
    last.evidence = url("evidence", {change: selectedChange, id: example?.id});
  }
  const ctx = {data, params, replace, selectedChange, plan, example,
    back: last.plan || url("plan", {change: selectedChange})};
  const draw = Object.hasOwn(names, view) ? {plan: changePlan, vocabulary, evidence, checks}[view] : null;
  main.replaceChildren(...(typeof draw === "function" ? draw(ctx) :
    [empty("Screen unavailable", "Use the navigation above to open the change plan or vocabulary.")]));
  remember();
  document.title = (names[view] || "Viewer") + " · termline";
}

try {
  data = await load();
  selector.title = data.meta.store;
  document.querySelector("#footer").append(h("span", {}, "Read-only vocabulary snapshot"),
    h("span", {class: "mono", title: data.meta.rev}, data.meta.name, data.meta.rev ? " · " + data.meta.rev.slice(0, 12) : ""));
  render();
  window.addEventListener("hashchange", () => { render(); window.scrollTo(0, 0); main.focus({preventScroll: true}); });
} catch (error) {
  main.replaceChildren(empty("Could not open the viewer", error.message),
    h("p", {}, "Serve the repository with ", h("code", {}, "python3 -m http.server --directory web"),
      " and open the local server address."));
}
