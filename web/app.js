import {cap, h, empty, exampleMention, heading, language, table, url} from "./ui.js";
import {changePlan, withoutLinks} from "./plan.js";
import {vocabulary} from "./vocabulary.js";
import {evidence} from "./evidence.js";
import {story} from "./story.js";
import {computedPlans, liveReport, provenance} from "./live_view.js";
import {decodedBytes} from "./compression.js";
import {chooseTour, refreshTour, startTour, tourSeen} from "./tour.js";

const main = document.querySelector("main");
// One overview page; every other screen opens from it and links back.
const names = {story: "Overview", plan: "All mentions", evidence: "Evidence", vocabulary: "Vocabulary", checks: "Draft checks"};
const home = "story";
const last = {};
let data;
let selectedChange;
let run = {mode: {}, busy: false};
let shownPlan;
let currentView;
let origin;
let tourPending = false;

async function rerun(mode) {
  if (run.busy) return;
  // Remember each verdict on screen, so the story can light up what the rerun changes.
  const before = new Map((shownPlan?.mentions || []).map(m => [m.id, m.action]));
  run = {mode, busy: true, message: "Loading Relate in your browser…"};
  render();
  try {
    if (!data.translation_run) throw Error("This export has no replay graph");
    const {browserRuntime, runTranslation} = await import("./live.js");
    const result = await runTranslation(await browserRuntime(), data.translation_run, mode, message => {
      run.message = message;
      const status = main.querySelector(".live-status");
      if (status) status.textContent = message;
    });
    run = {mode, result, plans: computedPlans(data, result, mode), before, fresh: true};
  } catch (error) {
    const reason = (error.message || String(error)).replace(/[.\s]+$/, "");
    run = {mode: {all: mode.all}, message: "Showing the saved result. The live run could not start: " + reason + "."};
  }
  render();
  main.querySelector(mode.trial ? ".trial-button" : "#withhold")?.focus({preventScroll: true});
}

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
// Each shipped dataset has its own tour.
const tour = {"quickstart.json.gz": "quickstart", "k8s-current.json.gz": "k8s"}[file];
// The Quickstart review also runs in the browser, from a recording of the review server (review.html).
const review = file === "quickstart.json.gz" ? "./review.html" : null;
if (tour) chooseTour(tour);
document.querySelector(".brand").href = url(home);
const selector = document.querySelector("#dataset");
if (![...selector.options].some(o => o.value === file)) selector.append(h("option", {value: file}, file));
selector.value = file;
selector.onchange = () => location.assign("?data=" + encodeURIComponent(selector.value));
const tourButton = document.querySelector("#tour-start");
if (tour) {
  tourButton.hidden = false;
  tourButton.onclick = () => {
    if (currentView === "story") return startTour();
    tourPending = true;
    location.hash = "story";
  };
}

async function load() {
  if (!file.endsWith(".json.gz") || /[/\\]/.test(file)) throw Error("Choose a .json.gz filename inside web/data.");
  const response = await fetch("./data/" + encodeURIComponent(file));
  if (!response.ok) throw Error(file + " could not be opened (HTTP " + response.status + ").");
  const json = JSON.parse(new TextDecoder().decode(await decodedBytes(response)));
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
    ...(data.checks.length ? data.checks.map(draft => h("section", {class: "panel draft-check"},
      h("div", {class: "detail-title"}, h("h2", {}, draft.path), h("span", {class: "lang-tag"}, language(draft.lang))),
      draft.findings.length ? table(["Finding", "Text", "Characters", "Advice"], draft.findings.map(f =>
        h("tr", {}, h("td", {}, cap(f.kind.replaceAll("_", " "))), h("td", {lang: draft.lang}, f.surface),
          h("td", {}, f.start + "–" + f.end), h("td", {}, f.message))))
        : h("p", {}, "No findings."))) : [empty("No drafts checked", "This export has no draft checks.")])];
}

function render() {
  const hash = location.hash.slice(1);
  const split = hash.indexOf("?");
  const mentionLink = hash.startsWith("mention=");
  const view = mentionLink ? "evidence" : (split < 0 ? hash : hash.slice(0, split)) || home;
  const params = Object.fromEntries(new URLSearchParams(split < 0 ? "" : hash.slice(split + 1)));
  if (mentionLink) {
    params.id = new URLSearchParams(hash).get("mention");
    params.change = Object.keys(data.plans).find(id => data.plans[id].mentions.some(row => row.id === params.id));
  }
  const remember = () => { last[view] = url(view, params); };
  if (view !== "evidence") origin = view;
  const fromList = origin === "plan";
  function replace(update) {
    Object.assign(params, update);
    history.replaceState(null, "", url(view, params));
    remember();
  }
  if (params.change && data.plans[params.change]) selectedChange = params.change;
  if (!selectedChange || !data.plans[selectedChange]) selectedChange = Object.keys(data.plans)[0];
  const linkedPlan = data.plans[selectedChange];
  const withheld = Boolean(run.mode.all && linkedPlan?.translation_comparison);
  const plan = run.plans?.get(selectedChange)?.plan ||
    (withheld ? withoutLinks(linkedPlan, data.evidence) : linkedPlan);
  const featured = exampleMention(linkedPlan, data.evidence);
  const example = plan?.mentions.find(row => row.id === featured?.id);
  const ctx = {data, params, replace, selectedChange, plan, linkedPlan, example, withheld, run, review,
    rerun, redraw: render, toggleLinks(all) { return rerun({all}); },
    back: fromList ? last.plan || url("plan", {change: selectedChange}) : last.story || url("story"),
    backLabel: fromList ? "← Back to all mentions" : "← Back to overview"};
  const draw = Object.hasOwn(names, view) ? {story, plan: changePlan, vocabulary, evidence, checks}[view] : null;
  const content = typeof draw === "function" ? draw(ctx) :
    [empty("Screen unavailable", "Select termline at the top to return to the overview.")];
  if (["plan", "vocabulary", "checks"].includes(view) && typeof draw === "function") {
    content.unshift(h("a", {class: "back-link", href: last.story || url("story")}, "← Back to overview"));
  }
  const report = plan && ["plan", "story", "evidence"].includes(view) && liveReport(ctx);
  if (report) {
    const controls = content.findIndex(el => ["link-control", "decision", "story-example"].some(cls => el.classList?.contains(cls)));
    content.splice(controls + 1, 0, report);
  }
  if (selectedChange && data.translation_run && data.meta.store_sha256) {
    content.push(provenance(data, selectedChange));
  }
  main.replaceChildren(...content);
  shownPlan = plan;
  run.fresh = false;
  remember();
  document.title = view === home ? "termline" : (names[view] || "Viewer") + " · termline";
  currentView = view;
  if (tourPending && view === "story") {
    tourPending = false;
    setTimeout(startTour);
  } else refreshTour();
}

try {
  data = await load();
  selector.title = data.meta.store;
  document.querySelector("#footer").append(
    h("nav", {class: "footer-links", "aria-label": "More screens"},
      ["plan", "vocabulary", "checks"].map(view => h("a", {href: url(view)}, names[view]))),
    h("span", {}, "Read-only vocabulary snapshot"),
    h("span", {class: "mono", title: data.meta.rev}, data.meta.name, data.meta.rev ? " · " + data.meta.rev.slice(0, 12) : ""));
  render();
  if (tour && currentView === "story" && !tourSeen()) startTour();
  // Scroll and focus before drawing, so an open tour step can take both over.
  window.addEventListener("hashchange", () => { window.scrollTo(0, 0); main.focus({preventScroll: true}); render(); });
} catch (error) {
  main.replaceChildren(empty("Could not open the viewer", error.message),
    h("p", {}, "Serve the repository with ", h("code", {}, "python3 -m http.server --directory web"),
      " and open the local server address."));
}
