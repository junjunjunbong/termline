// Optional DOM regression check for the static viewer; see web/README.md.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {gunzipSync} = require("node:zlib");
const {JSDOM} = require("jsdom");

const web = path.join(__dirname, "..");
const fixture = fs.readFileSync(path.join(web, "data", "k8s-current.json.gz"));
const data = JSON.parse(gunzipSync(fixture));
const quick = fs.readFileSync(path.join(web, "data", "quickstart.json.gz"));
const entry = pathToFileURL(path.join(web, "app.js")).href;
let boots = 0;

async function boot(suffix = "", response = fixture, status = 200) {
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
  w.DecompressionStream = DecompressionStream;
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

async function check() {
  const demo = await boot("", quick);
  assert.deepEqual(demo.requests, ["./data/quickstart.json.gz"]);
  assert.equal(find("#dataset").value, "quickstart.json.gz");
  assert.deepEqual([...find("#dataset").options].map(o => o.textContent), ["Quickstart", "Kubernetes"]);
  await openHash("checks");
  assert.match(find("main").textContent, /No findings\./);
  assert.match(find("main").textContent, /drafts\/drift.md/);
  assert.deepEqual([...find("tbody").rows].map(row => row.cells[1].textContent),
    JSON.parse(gunzipSync(quick)).checks[1].findings.map(f => f.surface));
  await openHash("vocabulary?tab=proposals");
  assert.match(find("main").textContent, /pause interval/);
  assert.match(find("main").textContent, /Candidate concept/);
  find("#dataset").value = "k8s-current.json.gz";
  find("#dataset").dispatchEvent(new window.Event("change", {bubbles: true}));
  assert.deepEqual(demo.navigations, ["?data=k8s-current.json.gz#plan"]);
  demo.dom.window.close();
  const first = await boot(demo.navigations[0]);
  assert.deepEqual(first.requests, ["./data/k8s-current.json.gz"]);
  assert.equal(find("h1").textContent, "Change plan");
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
  for (const {all, saved} of keeps.values()) assert.equal(saved, Math.min(all, 50));
  for (const row of rows.filter(r => ["rename", "review"].includes(r.action))) assert.ok(graphs[row.id]);
  const firstPage = find(".mention-cell").textContent;
  find(".pager button:last-child").click();
  assert.notEqual(find(".mention-cell").textContent, firstPage);

  field("Language", "ko");
  field("Action", "rename");
  field("Rule", "translated");
  field("Document path", "persistent-volumes");
  const filtered = rows.filter(r => r.lang === "ko" && r.action === "rename" && r.rule === "translated" && r.path.includes("persistent-volumes"));
  assert.ok(filtered.length);
  assert.equal(find(".count").textContent, filtered.length + " matched");
  const bookmark = location.hash;
  await go(() => find(".inspect-link").click());
  assert.equal(find("mark").textContent, filtered[0].surface);
  assert.ok(find(".alignment").textContent.includes("ClaimRef"));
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
  const ids = new Set(rows.map(r => r.id));
  assert.equal(ids.size, rows.length);
  for (const [id, graph] of Object.entries(graphs)) {
    assert.ok(ids.has(id));
    const nodes = new Set(graph.nodes.map(n => JSON.stringify([n.label, n.id])));
    for (const e of graph.edges) assert.ok(nodes.has(JSON.stringify(e.from)) && nodes.has(JSON.stringify(e.to)));
    const root = document.createElement("main");
    root.append(...evidence({data, plan, params: {id}, back: "#plan"}));
    assert.equal(find("mark", root).textContent, rows.find(r => r.id === id).surface);
    assert.ok(find(".graph-node", root));
  }
  const missing = rows.find(r => !graphs[r.id]);
  await openHash("evidence?id=" + missing.id);
  assert.match(find("main").textContent, /Plan entry only/);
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
  console.log("Verified", rows.length, "mentions,", Object.keys(graphs).length, "evidence graphs and highlights");
  console.log("Passed change selection, filters, pagination, graph selection, vocabulary, proposal, theme and missing-data checks");
}

check().catch(error => { console.error(error); process.exitCode = 1; });
