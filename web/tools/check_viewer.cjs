// Optional DOM regression check for the static viewer; see web/README.md.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {gunzipSync, gzipSync} = require("node:zlib");
const {JSDOM} = require("jsdom");

const web = path.join(__dirname, "..");
const fixture = fs.readFileSync(path.join(web, "data", "k8s-current.json.gz"));
const data = JSON.parse(gunzipSync(fixture));
const quick = fs.readFileSync(path.join(web, "data", "quickstart.json.gz"));
const entry = pathToFileURL(path.join(web, "app.js")).href;
let boots = 0;

async function boot(suffix = "", response = fixture, status = 200, options = {}) {
  const dom = new JSDOM(fs.readFileSync(path.join(web, "index.html"), "utf8"), {
    url: "http://localhost/" + suffix, pretendToBeVisual: true,
  });
  const w = dom.window;
  // jsdom implements hash changes but delegates full-page navigation to the host.
  const navigations = [];
  const location = {
    get search() { return w.location.search; },
    get hash() { return w.location.hash; },
    set hash(value) { w.location.hash = value; },
    assign(target) { navigations.push(target); },
  };
  Object.assign(global, {window: w, document: w.document, location, history: w.history,
    localStorage: w.localStorage, matchMedia: () => ({matches: false, addEventListener() {}}),
    requestAnimationFrame: w.requestAnimationFrame.bind(w)});
  w.DecompressionStream = options.legacyGzip ? undefined : DecompressionStream;
  // The tour opens on a first visit; most checks start as a returning visitor.
  if (!options.tour) for (const key of ["termline.tour", "termline.tour.k8s"]) w.localStorage.setItem(key, "done");
  w.scrollTo = () => {};
  w.HTMLElement.prototype.scrollIntoView = () => {};
  const requests = [];
  global.fetch = async file => {
    requests.push(file);
    return new Response(response, {status});
  };
  await import(entry + "?run=" + ++boots);
  return {dom, requests, navigations};
}

const find = (selector, root = document) => {
  const el = root.querySelector(selector);
  assert.ok(el, "Missing element " + selector);
  return el;
};
function field(label, value) {
  const el = [...document.querySelectorAll("label")].find(l => l.firstChild.textContent === label);
  assert.ok(el, "Missing field " + label);
  const input = el.querySelector("input,select");
  input.value = value;
  input.dispatchEvent(new window.Event(input.tagName === "SELECT" ? "change" : "input", {bubbles: true}));
}
async function go(fn) {
  const next = new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(Error("Navigation did not finish")), 3000);
    window.addEventListener("hashchange", () => { clearTimeout(timer); resolve(); }, {once: true});
  });
  fn();
  await next;
}
const openHash = hash => go(() => { location.hash = hash; });

function compute(selector) {
  find(selector).click();
  assert.match(find(".live-status").textContent, /^Computed in your browser/);
  find(".live-trace");
}

function checkFlag(passage, marked = true) {
  assert.ok(!passage.textContent.includes("`"), "Inline code delimiters are visible");
  const code = find("code", passage);
  assert.equal(code.textContent, "--test-batch");
  if (marked) assert.equal(find("mark", code).textContent, "test-batch");
}

async function check() {
  // The replay needs nothing beyond the snapshot, in the current export format and the older one.
  const replayed = JSON.parse(gunzipSync(quick));
  const {unplanned, nodes: replayNodes, edges: replayEdges} = replayed.translation_run;
  for (const versions of [{engine: "termline-js", engine_version: "1"}, {relate_version: "1.4.0", statements: []}]) {
    replayed.translation_run = {...versions, unplanned, nodes: replayNodes, edges: replayEdges};
    const page = await boot("#plan", JSON.stringify(replayed));
    compute("#withhold");
    assert.match(find(".live-status").textContent, /matches the saved run without links$/);
    assert.match(find(".provenance").textContent, /Engine versiontermline-js 1/);
    assert.deepEqual(page.requests, ["./data/quickstart.json.gz"]);
    page.dom.window.close();
  }
  // An export from a newer engine falls back to the saved plans.
  replayed.translation_run = {engine: "termline-js", engine_version: "2", unplanned, nodes: replayNodes, edges: replayEdges};
  const newer = await boot("#plan", gzipSync(JSON.stringify(replayed)), 200, {legacyGzip: true});
  find("#withhold").click();
  assert.equal(find(".live-status").textContent,
    "Showing the saved result. The live run could not start: This export needs a different version of the termline JS engine.");
  assert.match(find(".numbers").textContent, /1 → 0/);
  assert.equal(document.querySelector(".trial-comparison"), null);
  newer.dom.window.close();

  const demo = await boot("", quick, 200, {tour: true});
  assert.deepEqual(demo.requests, ["./data/quickstart.json.gz"]);
  assert.equal(find("#dataset").value, "quickstart.json.gz");
  assert.equal(find("h1").textContent, "Rename a term without breaking the docs");
  assert.equal(document.title, "termline");
  assert.equal(document.querySelector("#screens"), null);
  assert.deepEqual([...document.querySelectorAll(".footer-links a")].map(a => [a.textContent, a.hash]),
    [["All mentions", "#plan"], ["Vocabulary", "#vocabulary"], ["Draft checks", "#checks"]]);
  assert.equal(find(".outcome-total").textContent, "3 of 10");
  assert.equal(find(".outcome-link").hash, "#plan?change=name-the-batch");
  // The Quickstart review also runs in the browser; the button counts the linked plan's sentences.
  assert.equal(find(".outcome-review").getAttribute("href"), "./review.html");
  assert.equal(find(".outcome-review").textContent, "Decide the 2 that need a person →");
  assert.equal(find(".video-link").getAttribute("href"), "https://youtu.be/WW3Wr5znwfw");
  assert.equal(find(".repo-link").getAttribute("href"), "https://github.com/junjunjunbong/termline");
  assert.equal(find(".repo-link").getAttribute("aria-label"), "Source code on GitHub");
  const reasonRows = () => [...document.querySelectorAll(".reason-list a")].map(a =>
    [find(".reason-text", a).textContent, find(".status", a).textContent, find("b", a).textContent]);
  assert.deepEqual(reasonRows(), [
    ["The command-line option has a fixed spelling.", "Kept", "3"],
    ["External fixture names are stable.", "Kept", "2"],
    ["The pilot owner must confirm the scope.", "Needs a person", "1"],
    ["The translation needs source evidence for the adopted term.", "Needs a person", "1"]]);
  assert.equal(find(".reason-list a").hash, "#plan?change=name-the-batch&action=keep&rule=builtin%2Fflag");
  const opening = find("main > .story-hero + .story-example");
  assert.deepEqual([...opening.querySelectorAll("p[lang=ko]")].map(p => [p.textContent, find("mark", p).textContent]), [
    ["시험 묶음을 준비하고 기준 답안을 첨부한다.", "시험 묶음"],
    ["평가 묶음을 준비하고 기준 답안을 첨부한다.", "평가 묶음"],
  ]);
  assert.equal(find("p[lang=en] mark", opening).textContent, "evaluation batch");
  assert.deepEqual([...opening.querySelectorAll(".story-wording .gloss")].map(g => g.textContent),
    ["In English: test batch", "In English: evaluation batch"]);
  assert.equal(find(".card-reason", opening).textContent, "The source passage uses the preferred term in prose.");
  assert.equal(find(".link-trial p", opening).textContent,
    "Try it: remove the link to the English sentence. termline recomputes the verdicts in this page without it.");
  assert.equal(find(".trial-button", opening).textContent, "Remove this link and rerun");
  assert.deepEqual([...document.querySelectorAll(".term-chips li")].map(li => li.textContent),
    ["ENtest batch → evaluation batch", "JAテストバッチ → 評価バッチ", "KO시험 묶음 → 평가 묶음"]);
  assert.match(find(".story-decision").textContent, /Evaluation team.*2026-12-05/);
  const title = "test batch → evaluation batch (also retires 시험 묶음, テストバッチ)";
  const node = role => find(`.story-node[data-role="${role}"]`);
  const cutLinks = () => document.querySelectorAll(".edge-translation.is-cut").length;
  assert.equal(find(".story-concept").textContent, "concept · evaluation batch");
  assert.equal(find(".edge-label").textContent, "translation of");
  assert.equal(cutLinks(), 0);
  assert.equal(find(".story-node-verdict", node("linked")).textContent, "Renamed automatically → 평가 묶음");
  assert.equal(find(".story-node-verdict", node("translated")).textContent, "Renamed automatically → 評価バッチ");
  assert.equal(find(".gloss", node("linked")).textContent, "In English: test batch → evaluation batch");
  assert.equal(node("linked").getAttribute("aria-pressed"), "true");
  const storyCounts = () => [...document.querySelectorAll(".outcome-legend li")].map(li => [li.dataset.action, find("b", li).textContent]);
  assert.deepEqual(storyCounts(), [["rename","3"],["keep","5"],["review","2"]]);
  console.log("Quickstart with links", JSON.stringify(storyCounts()));
  // The tour opens on the first visit. Clicks outside it do nothing, so the screen cannot change under it.
  assert.equal(find(".tour .tour-count").textContent, "Step 1 of 5");
  assert.ok(find(".term-chips").classList.contains("tour-target"));
  node("translated").click();
  find(".story-inspector .inspect-link").click();
  assert.equal(node("translated").getAttribute("aria-pressed"), "false");
  assert.equal(location.hash, "");
  assert.equal(find(".tour-hint").hidden, false);
  // Tab stays inside the card.
  const tab = shiftKey => document.dispatchEvent(new window.KeyboardEvent("keydown", {key: "Tab", shiftKey, bubbles: true}));
  tab(false);
  assert.equal(document.activeElement, find(".tour-close"));
  tab(true);
  assert.equal(document.activeElement, find(".tour-next"));
  assert.match(find(".story-example .section-label p").textContent, /^4 of the 10 sentences that use the old term, plus the English sentence the translations follow\./);
  find(".tour-next").click();
  assert.equal(find(".tour .tour-count").textContent, "Step 2 of 5");
  assert.ok(node("linked").classList.contains("tour-target"));
  find(".tour-next").click();
  assert.ok(find(".story-inspector").classList.contains("tour-target"));
  assert.equal(find(".tour h2").textContent, "Is the link really the reason?");
  assert.match(find(".tour p").textContent, /^termline renamed this Korean sentence only because of its link/);
  // The panel and the link row are lit together.
  for (const lit of [find(".story-inspector"), node("linked"), node("source"), find(".edge-label")]) assert.ok(lit.classList.contains("tour-target"));
  // Step 3 asks for the link button, which still works and updates the step.
  compute(".trial-button");
  assert.equal(find(".tour .tour-count").textContent, "Step 3 of 5");
  assert.match(find(".tour p").textContent, /^The lit parts changed\. Without the link there is no evidence/);
  // What the rerun changed glows once: the Korean card, its link label and the verdict in the panel.
  assert.ok(node("linked").classList.contains("is-changed"));
  assert.ok(find(".edge-label").classList.contains("is-changed"));
  assert.ok(find(".story-inspector .status").classList.contains("is-changed"));
  assert.ok(!node("translated").classList.contains("is-changed"));
  // The last step names the review button by its label.
  find(".tour-next").click();
  find(".tour-next").click();
  assert.equal(find(".tour .tour-count").textContent, "Step 5 of 5");
  assert.match(find(".tour p").textContent, /Decide the 2 that need a person opens the review page/);
  find(".tour-close").click();
  assert.equal(document.querySelector(".tour, .tour-target, .tour-spot"), null);
  assert.equal(document.activeElement, find("#tour-start"));
  assert.equal(localStorage.getItem("termline.tour"), "done");
  const trial = () => find(".trial-comparison").textContent;
  const status = () => find(".live-status").textContent;
  const prefix = "Computed in your browser by termline JS engine · ";
  assert.equal(status(), prefix + "with one translation link removed · Korean 1 → 0 automatic renames · matches the saved verdicts for this link setting");
  assert.equal(document.querySelector(".live-differences, .trial-comparison"), null);
  const inspector = () => find(".story-inspector");
  assert.equal(find(".status", inspector()).textContent, "Needs a person");
  assert.equal(find(".card-reason", inspector()).textContent, "The translation needs source evidence for the adopted term.");
  assert.equal(find(".unchanged", inspector()).textContent, "Unchanged. termline asks a person to decide.");
  assert.match(find(".link-trial p", inspector()).textContent, /^The link is removed\./);
  assert.deepEqual(storyCounts(), [["rename","3 → 2"],["keep","5"],["review","2 → 3"]]);
  assert.equal(find(".outcome-total").textContent, "2 of 10");
  assert.equal(find(".outcome-review").textContent, "Decide the 2 that need a person →");
  assert.deepEqual(reasonRows()[2], ["The translation needs source evidence for the adopted term.", "Needs a person", "2"]);
  assert.equal(find(".trial-button").textContent, "Restore the link");
  assert.equal(cutLinks(), 1);
  assert.equal(find(".edge-label").textContent, "link removed");
  assert.ok(node("linked").classList.contains("is-cut"));
  assert.equal(find(".status", node("linked")).textContent, "Needs a person");
  find(".live-trace summary").click();
  await new Promise(resolve => setTimeout(resolve, 20));
  const steps = find(".live-trace").textContent;
  assert.match(steps, /Withhold one translation link.*1 translation link removed.*Rule 1 ·.*Rule 2 ·.*Rule 3 ·.*1 decision updated/s);
  assert.match(steps, /Rule 4 ·.*1 suggestion added.*Read back the verdicts.*21 rows returned/s);
  compute(".trial-button");
  assert.equal(find(".status", inspector()).textContent, "Renamed automatically");
  assert.equal(find(".story-node-verdict", node("linked")).textContent, "Renamed automatically → 평가 묶음");
  assert.equal(status(), prefix + "with translation links · 3 automatic renames · matches the saved run with links");
  assert.equal(cutLinks(), 0);
  // Withholding every link is a switch on All mentions; the overview shows the result.
  await openHash("plan");
  assert.equal(find(".back-link").textContent, "← Back to overview");
  compute("#withhold");
  assert.equal(status(), prefix + "without translation links · Japanese 1 → 0 and Korean 1 → 0 automatic renames · matches the saved run without links");
  assert.deepEqual([...find(".numbers tbody").rows].map(row => [...row.cells].map(c => c.textContent)),
    [["English","1","2","1"],["Japanese","1 → 0","2","0 → 1"],["Korean","1 → 0","1","1 → 2"]]);
  await openHash("story");
  assert.deepEqual(storyCounts(), [["rename","3 → 1"],["keep","5"],["review","2 → 4"]]);
  console.log("Quickstart with links withheld", JSON.stringify(storyCounts()));
  assert.equal(cutLinks(), 2);
  const nodes = ["linked", "literal", "review"].map(node);
  assert.deepEqual(nodes.map(n => find(".status", n).textContent), ["Needs a person", "Kept", "Needs a person"]);
  assert.equal(find(".story-card p[lang=en] mark").textContent, "evaluation batch");
  checkFlag(find(".story-node-text", nodes[1]));
  assert.match(find(".link-trial p", inspector()).textContent, /^All translation links are withheld/);
  assert.equal(document.querySelector(".story-inspector .trial-button"), null);
  // Selecting a sentence stays on this screen; only Open evidence leaves it.
  const links = [];
  for (const role of ["linked", "literal", "review"]) {
    node(role).click();
    assert.equal(node(role).getAttribute("aria-pressed"), "true");
    assert.match(location.hash, /^#story\?sentence=m-/);
    assert.equal(find("h1").textContent, "Rename a term without breaking the docs");
    const link = find(".inspect-link", inspector());
    links.push(link.hash);
    await go(() => link.click());
    assert.equal(find(".back-link").textContent, "← Back to overview");
    assert.match(find(".back-link").hash, /^#story\?sentence=m-/);
    assert.ok(find(".graph-node"));
    if (role === "literal") checkFlag(find(".excerpt"));
    assert.equal(find(".graph-node").closest("main").querySelector("h1").textContent, "Evidence");
    await openHash("story");
  }
  await openHash("plan");
  compute("#withhold");
  const quickData = JSON.parse(gunzipSync(quick));
  const flag = Object.values(quickData.plans)[0].mentions.find(m => m.lang === "ko" && m.surface === "test-batch");
  await openHash("mention=" + flag.id);
  checkFlag(find(".excerpt[lang=ko]"));
  checkFlag(find(".excerpt[lang=en]"), false);
  find('.graph-node[title^="Passage · KO"]').click();
  checkFlag(find(".properties dd:has(code)"));
  await openHash("plan");
  assert.equal(find(".page-heading option:checked").textContent, title);
  const direct = await boot(links[0], quick);
  assert.match(find(".decision-main").textContent, /시험 묶음/);
  direct.dom.window.close();
  // Restore the original window for the navigation checks below.
  demo.dom.window.close();
  const quickNav = await boot("#story", quick, 200, {tour: true});
  assert.equal(find(".tour .tour-count").textContent, "Step 1 of 5");
  assert.deepEqual([...find("#dataset").options].map(o => o.textContent), ["Quickstart", "Kubernetes"]);
  await openHash("checks");
  // Leaving the overview pauses the tour instead of ending it.
  assert.equal(find(".tour .tour-count").textContent, "Tour paused");
  await go(() => find(".tour .tour-next").click());
  assert.equal(find(".tour .tour-count").textContent, "Step 1 of 5");
  find(".tour-close").click();
  await openHash("checks");
  assert.equal(document.querySelector(".tour"), null);
  assert.match(find("main").textContent, /No findings\./);
  assert.match(find("main").textContent, /drafts\/drift.md/);
  assert.deepEqual([...find("tbody").rows].map(row => row.cells[1].textContent),
    JSON.parse(gunzipSync(quick)).checks[1].findings.map(f => f.surface));
  await openHash("vocabulary?tab=proposals");
  assert.match(find("main").textContent, /pause interval/);
  assert.match(find("main").textContent, /Candidate concept/);
  find("#dataset").value = "k8s-current.json.gz";
  find("#dataset").dispatchEvent(new window.Event("change", {bubbles: true}));
  assert.deepEqual(quickNav.navigations, ["?data=k8s-current.json.gz"]);
  quickNav.dom.window.close();
  const first = await boot(quickNav.navigations[0]);
  assert.deepEqual(first.requests, ["./data/k8s-current.json.gz"]);
  // The Kubernetes overview has a three-step tour, and its long paragraphs skip the sentence graph.
  assert.equal(find("h1").textContent, "Rename a term without breaking the docs");
  assert.equal(document.querySelector(".tour"), null);
  find("#tour-start").click();
  assert.equal(find(".tour .tour-count").textContent, "Step 1 of 3");
  assert.match(find(".tour p").textContent, /found 2,572 places that use master\. It renames 67 of them automatically\./);
  assert.ok(find(".story-outcome").classList.contains("tour-target"));
  find(".tour-next").click();
  assert.match(find(".tour p").textContent, /^The largest group, 1,922 places, is master inside Git links/);
  find(".tour-next").click();
  assert.equal(find(".tour h2").textContent, "Check any verdict");
  find(".tour-next").click();
  assert.equal(document.querySelector(".tour"), null);
  assert.equal(localStorage.getItem("termline.tour.k8s"), "done");
  assert.equal(document.querySelector(".story-example"), null);
  assert.equal(find(".outcome-total").textContent, "67 of 2,572");
  // Only the Quickstart review is recorded for the browser.
  assert.equal(document.querySelector(".outcome-review"), null);
  assert.equal(find(".story-reasons .section-label span").textContent, "01");
  assert.deepEqual([...find(".reason-list li").querySelectorAll(".reason-text, b")].map(n => n.textContent),
    ["This part of the link selects a Git ref.", "1,922"]);
  assert.match(find(".reason-more").textContent, /^And 166 more for 15 other reasons\./);
  await go(() => find(".reason-list a").click());
  assert.equal(find(".count").textContent, "1,922 matched");
  await openHash("plan");
  assert.equal(find("h1").textContent, "All mentions");
  assert.equal(find(".page-heading option:checked").textContent, "master → control plane (also retires 마스터)");
  assert.match(find(".page-heading p").textContent,
    /^Kubernetes WG Naming renamed master to control plane on 2020-10-16\. Each row below is one place in the English and Korean docs/);
  const change = data.changes[0].id;
  const plan = data.plans[change];
  const graphs = data.evidence;
  const rows = plan.mentions;
  const docs = new Set(data.documents.map(d => JSON.stringify([d.lang, d.path])));
  for (const row of rows) assert.ok(docs.has(JSON.stringify([row.lang, row.path])));
  for (const [lang, counts] of Object.entries(plan.counts)) {
    for (const [action, n] of Object.entries(counts)) {
      assert.equal(n, rows.filter(r => r.lang === lang && r.action === action).length);
    }
  }
  const keeps = new Map();
  for (const row of rows.filter(r => r.action === "keep")) {
    const counts = keeps.get(row.rule) || {all: 0, saved: 0};
    counts.all++;
    counts.saved += Number(!!graphs[row.id]);
    keeps.set(row.rule, counts);
  }
  for (const {all, saved} of keeps.values()) assert.ok(saved >= Math.min(all, 50));
  const withheldCounts = {en: {rename: 57, keep: 2010, review: 125, unrelated: 37},
    ko: {rename: 9, keep: 322, review: 8, unrelated: 4}};
  function screenCounts() {
    return Object.fromEntries([...find(".numbers tbody").rows].map(row => {
      const [lang, ...cells] = [...row.cells].map(c => c.textContent);
      return [{English: "en", Korean: "ko"}[lang], Object.fromEntries(["rename", "keep", "review", "unrelated"]
        .map((a, i) => [a, Number(cells[i].split("→").pop().trim().replaceAll(",", ""))]))];
    }));
  }
  assert.deepEqual(screenCounts(), plan.counts);
  console.log("Viewer with links", JSON.stringify(screenCounts()));
  const capital = rows.find(row => row.surface === "Master" && row.edit?.replacement === "Control plane");
  assert.ok(capital, "Missing sentence-initial Kubernetes rename");
  assert.equal(capital.replacement, "control plane", "The glossary keeps its dictionary spelling");
  assert.deepEqual(capital.edit, {surface: "Master", replacement: "Control plane"});
  async function capitalPreview() {
    field("Language", "en");
    field("Verdict", "rename");
    field("Document path", capital.path);
    const link = [...document.querySelectorAll(".inspect-link")].find(a => a.hash.includes(capital.id));
    assert.ok(link, "Missing capitalized rename in the plan");
    assert.equal(link.closest("tr").cells[4].textContent, "Control plane");
    await go(() => link.click());
    assert.equal(find(".decision > div:nth-child(2) strong").textContent, "Control plane");
    await openHash("plan");
  }
  await capitalPreview();
  compute("#withhold");
  assert.deepEqual(screenCounts(), withheldCounts);
  assert.match(status(), /Korean 10 → 9 automatic renames · matches the saved run without links/);
  console.log("Viewer with links withheld", JSON.stringify(screenCounts()));
  await capitalPreview();
  field("Language", "ko");
  field("Verdict", "review");
  field("Document path", "persistent-volumes");
  assert.match(find(".mention-table").textContent, /마스터/);
  await go(() => find(".inspect-link").click());
  assert.match(find(".verdict-pair").textContent, /Renamed automatically.*Needs a person/);
  assert.match(find(".decision-rule").textContent, /human sense/);
  await openHash("plan");
  compute("#withhold");
  for (const row of rows.filter(r => ["rename", "review"].includes(r.action))) assert.ok(graphs[row.id]);
  const firstPage = find(".mention-cell").textContent;
  find(".pager button:last-child").click();
  assert.notEqual(find(".mention-cell").textContent, firstPage);

  field("Language", "ko");
  field("Verdict", "rename");
  field("Reason", "translated");
  field("Document path", "persistent-volumes");
  const filtered = rows.filter(r => r.lang === "ko" && r.action === "rename" && r.rule === "translated" && r.path.includes("persistent-volumes"));
  assert.ok(filtered.length);
  const blob = "https://github.com/kubernetes/website/blob/" + data.meta.rev + "/";
  assert.equal(find(".mention-cell .upstream").href, blob + filtered[0].path + "#L" + filtered[0].line);
  assert.equal(find(".count").textContent, filtered.length + " matched");
  const bookmark = location.hash;
  await go(() => find(".inspect-link").click());
  assert.equal(find("mark").textContent, filtered[0].surface);
  assert.equal(find(".passage-card:last-child mark").textContent, "control plane");
  assert.equal(find(".passage-card:last-child .upstream").href, blob + "content/en/docs/concepts/storage/persistent-volumes.md#L95");
  assert.ok(find(".alignment").textContent.includes("ClaimRef"));
  compute(".trial-button");
  assert.match(trial(), /Saved plan · with the link.*Renamed automatically.*Computed now · without the link.*Needs a person/);
  assert.match(status(), /Korean 10 → 9 automatic renames · matches the saved verdicts for this link setting/);
  compute(".trial-button");
  assert.match(trial(), /Computed now · with the link.*Renamed automatically/);
  const outgoing = [...document.querySelectorAll(".wire-label")].map(n => n.textContent);
  for (const rel of ["IN", "TRANSLATION_OF", "DECIDED_BY", "SUGGESTS", "TRANSLATES", "FROM"]) assert.ok(outgoing.includes(rel));
  find('.graph-node[title="Source · glossary"]').click();
  assert.ok(find(".inspector").textContent.includes("CC BY 4.0"));
  await go(() => find(".back-link").click());
  assert.equal(location.hash, bookmark);
  assert.equal(find(".count").textContent, filtered.length + " matched");
  field("Document path", "absent.text");
  assert.match(find("main").textContent, /No matching mentions/);
  find(".section-head .text-button").click();
  assert.equal(find(".count").textContent, rows.length.toLocaleString("en") + " matched");

  await openHash("vocabulary?id=role");
  assert.ok(find(".concept-detail").textContent.includes("Kubernetes control plane"));
  assert.ok(find(".concept-detail").textContent.includes("Deprecated"));
  await go(() => find('.concept-detail a[href*="id=translated"]').click());
  assert.equal(find("details[open] summary strong").textContent, "translated");
  await openHash("vocabulary");
  field("Find a concept", "Git branch");
  assert.equal(find(".concept-detail h2").textContent, "Git branch");
  await openHash("vocabulary?tab=terms");
  field("Language", "ko");
  field("Status", "preferred");
  field("Term", "컨트롤 플레인");
  assert.equal(find("tbody").rows.length, 1);
  await go(() => find("tbody td:last-child a").click());
  assert.equal(find(".source.selected h2").textContent, "glossary");
  await openHash("vocabulary?tab=rules&id=translated");
  assert.ok(find("details[open]").textContent.includes("naming"));
  await openHash("vocabulary?tab=proposals");
  assert.match(find("main").textContent, /proposal queue is empty/);
  find("#theme").click();
  assert.equal(document.documentElement.dataset.theme, "dark");

  const {evidence} = await import(pathToFileURL(path.join(web, "evidence.js")));
  const {changePlan} = await import(pathToFileURL(path.join(web, "plan.js")));
  // Korean particle-agreed renames must pair edit.surface and edit.replacement together.
  const koreanEdit = rows.find(row => row.lang === "ko" && row.action === "rename" && row.edit?.surface === "마스터와");
  assert.ok(koreanEdit, "Missing Korean particle-agreed Kubernetes rename");
  assert.deepEqual(koreanEdit.edit, {surface: "마스터와", replacement: "컨트롤 플레인과"});
  {
    const preview = {data, plan: {...plan, mentions: [koreanEdit]}, linkedPlan: plan, selectedChange: change,
      example: koreanEdit, params: {id: koreanEdit.id}, replace() {}, run: {mode: {}}, back: "#plan"};
    const list = document.createElement("main");
    list.append(...changePlan(preview));
    assert.equal(find(".mention-table tbody tr .mention-name", list).textContent, "마스터와");
    assert.equal(find(".mention-table tbody tr", list).cells[4].textContent, "컨트롤 플레인과");
    const detail = document.createElement("main");
    detail.append(...evidence(preview));
    assert.equal(find(".decision-main h2", detail).textContent, "마스터와");
    assert.equal(find(".decision-main .gloss", detail).textContent, "In English: master");
    assert.equal(find(".decision > div:nth-child(2) strong", detail).textContent, "컨트롤 플레인과");
  }
  // Applied spelling only decorates actual renames. Legacy exports can lack it.
  for (const [action, edit, expectedSurface, expected] of [
    ["rename", capital.edit, "Master", "Control plane"],
    ["rename", {surface: "마스터와", replacement: "컨트롤 플레인과"}, "마스터와", "컨트롤 플레인과"],
    ["rename", {replacement: "Control plane"}, "Master", "Control plane"],
    ["rename", undefined, "Master", "control plane"],
    ["rename", {}, "Master", "control plane"],
    ["rename", {replacement: 23}, "Master", "control plane"],
    ["rename", {replacement: " "}, "Master", "control plane"],
    ["review", capital.edit, "Master", "control plane"],
    ["keep", capital.edit, "Master", "control plane"],
  ]) {
    const row = {...capital, action, edit};
    const preview = {data, plan: {...plan, mentions: [row]}, selectedChange: change, example: row,
      params: {id: row.id}, replace() {}, run: {mode: {}}, back: "#plan"};
    const list = document.createElement("main");
    list.append(...changePlan(preview));
    assert.equal(find(".mention-table tbody tr .mention-name", list).textContent, expectedSurface);
    assert.equal(find(".mention-table tbody tr", list).cells[4].textContent, expected);
    const detail = document.createElement("main");
    detail.append(...evidence(preview));
    assert.equal(find(".decision-main h2", detail).textContent, expectedSurface);
    assert.equal(find(".decision > div:nth-child(2) strong", detail).textContent, expected);
  }
  const {documentLocation, passageText} = await import(pathToFileURL(path.join(web, "ui.js")));
  const sample = document.createElement("p");
  const prose = "😀 Use `` `x` `` or `<flag>`, then a lone `.";
  const offset = Array.from(prose).indexOf("<");
  sample.append(...passageText({text: prose}, [[offset, offset + 6]]));
  assert.equal(sample.textContent, "😀 Use `x` or <flag>, then a lone `.");
  assert.deepEqual([...sample.querySelectorAll("code")].map(c => c.textContent), ["`x`", "<flag>"]);
  assert.equal(find("code mark", sample).textContent, "<flag>");
  assert.equal(sample.querySelector("flag"), null);
  sample.replaceChildren(...passageText({text: prose, kind: "code"}));
  assert.equal(sample.textContent, prose);
  const ids = new Set(rows.map(r => r.id));
  assert.equal(ids.size, rows.length);
  for (const row of rows) assert.equal(documentLocation(data, row.path, row.line).href,
    blob + row.path.split("/").map(encodeURIComponent).join("/") + "#L" + row.line);
  for (const [id, graph] of Object.entries(graphs)) {
    assert.ok(ids.has(id));
    const nodes = new Set(graph.nodes.map(n => JSON.stringify([n.label, n.id])));
    for (const e of graph.edges) assert.ok(nodes.has(JSON.stringify(e.from)) && nodes.has(JSON.stringify(e.to)));
    const root = document.createElement("main");
    root.append(...evidence({data, plan, params: {id}, back: "#plan"}));
    assert.equal(find("mark", root).textContent, rows.find(r => r.id === id).surface);
    assert.ok(find(".graph-node", root));
    for (const p of graph.nodes.filter(n => n.label === "Passage")) {
      const docId = graph.edges.find(e => e.from[1] === p.id && e.rel === "IN").to[1];
      const doc = graph.nodes.find(n => n.id === docId);
      const href = blob + doc.path.split("/").map(encodeURIComponent).join("/") + "#L" + p.line;
      assert.ok([...root.querySelectorAll(".passage-card .upstream")].some(a => a.href === href));
    }
  }
  const missing = rows.find(r => !graphs[r.id]);
  await openHash("evidence?id=" + missing.id);
  assert.match(find("main").textContent, /Plan entry only/);
  assert.equal(find(".decision-main .upstream").href, blob + missing.path + "#L" + missing.line);
  assert.ok(find("pre").textContent.endsWith(missing.id));
  first.dom.window.close();

  // A second contract-shaped export exercises states absent from the sample.
  const extra = structuredClone(data);
  extra.terms = [{text: "old form", status: "forbidden", lang: "en", concept_id: extra.concepts[0].id, source_id: "policy"}];
  extra.proposals = [{id: "proposal", text: "proposed name", status: "pending", proposed_by: "editor"}];
  extra.changes.push({id: "other", from_concept: "old", to_term: "new"});
  extra.plans.other = {change: "other", rev: "", counts: {}, mentions: []};
  const other = await boot("?data=another.json.gz", JSON.stringify(extra));
  assert.deepEqual(other.requests, ["./data/another.json.gz"]);
  await openHash("plan");
  await go(() => field("Change", "other"));
  assert.match(find(".count").textContent, /0 matched/);
  await openHash("vocabulary?tab=terms&status=forbidden");
  assert.ok(find("tbody").textContent.includes("Forbidden"));
  await openHash("vocabulary?tab=proposals");
  assert.ok(find("details").textContent.includes("proposed name"));
  other.dom.window.close();
  const failed = await boot("?data=absent.json.gz", "", 404);
  assert.ok(find("main").textContent.includes("HTTP 404"));
  failed.dom.window.close();
  const legacy = JSON.parse(gunzipSync(quick));
  for (const plan of Object.values(legacy.plans)) {
    delete plan.translation_comparison;
    for (const m of plan.mentions) delete m.source_highlights;
  }
  const old = await boot("#plan", JSON.stringify(legacy));
  assert.ok(find("#withhold").disabled);
  assert.match(find(".numbers").textContent, /English/);
  await openHash(links[0]);
  assert.ok(find(".graph-node"));
  old.dom.window.close();
  const inconsistent = JSON.parse(gunzipSync(quick));
  const wrongPlan = Object.values(inconsistent.plans)[0];
  const wrong = wrongPlan.mentions.find(m => m.lang === "en" && m.action === "rename");
  wrong.action = "keep";
  wrongPlan.counts.en.rename--;
  wrongPlan.counts.en.keep++;
  const mismatch = await boot("#story", JSON.stringify(inconsistent));
  compute(".trial-button");
  assert.match(status(), /1 mention differs from the saved verdicts for this link setting/);
  assert.equal(find(".live-differences a").hash, "#mention=" + wrong.id);
  await openHash("plan");
  compute("#withhold");
  assert.match(status(), /1 mention differs from the saved run without links/);
  assert.ok(find(".live-differences").textContent.includes(wrong.path));
  field("Language", "en");
  field("Verdict", "rename");
  assert.match(find(".count").textContent, /1 matched/);
  mismatch.dom.window.close();
  console.log("Verified", rows.length, "mentions,", Object.keys(graphs).length, "evidence graphs and highlights");
  console.log("Passed change selection, filters, pagination, graph selection, vocabulary, proposal, theme and missing-data checks");
}

check().catch(error => { console.error(error); process.exitCode = 1; });
