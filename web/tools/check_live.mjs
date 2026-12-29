import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {gunzipSync} from "node:zlib";
import {runTranslation} from "../live.js";
import {withoutLinks} from "../plan.js";

const read = path => readFile(new URL(path, import.meta.url));

function compare(result, plan) {
  const rows = result.verdicts.filter(row => row.change === plan.change);
  const byId = new Map(rows.map(row => [row.id, row]));
  assert.equal(rows.length, plan.mentions.length);
  for (const mention of plan.mentions) {
    const row = byId.get(mention.id);
    assert.ok(row, "Missing mention " + mention.id);
    for (const key of ["action", "rule", "concept", "replacement"]) {
      assert.equal(row[key], mention[key], mention.path + ":" + mention.line + " " + key);
    }
  }
}

// The current export format and the older one, which named the Relate release that built it.
const formats = ({nodes, edges, unplanned}) => [
  {engine: "termline-js", engine_version: "1", unplanned, nodes, edges},
  {relate_version: "1.4.0", statements: [], unplanned, nodes, edges}];

for (const dataset of ["quickstart", "k8s-current"]) {
  const data = JSON.parse(gunzipSync(await read("../data/" + dataset + ".json.gz")));
  const plans = Object.values(data.plans);
  for (const graph of [data.translation_run, ...formats(data.translation_run)]) {
    for (const all of [false, true]) {
      const result = runTranslation(graph, {all});
      for (const plan of plans) compare(result, all ? withoutLinks(plan, data.evidence) : plan);
      const unplanned = result.verdicts.filter(row => row.change === null);
      assert.equal(unplanned.length, Object.keys(graph.unplanned).length);
      for (const {change, id, ...verdict} of unplanned) assert.deepEqual(verdict, graph.unplanned[id]);
      if (graph === data.translation_run) console.log(dataset, all ? "without links:" : "with links:",
        result.verdicts.length - unplanned.length, "plan mentions and", unplanned.length, "other aligned mentions matched");
    }
  }

  const graph = data.translation_run;
  const plan = plans[0];
  const mention = plan.mentions.find(m => m.lang === "ko" && m.action === "rename" &&
    m.path.endsWith(dataset === "quickstart" ? "ko/evaluation.md" : "persistent-volumes.md") && m.source_highlights);
  assert.ok(mention, "Missing Korean example");
  const src = graph.edges.IN.find(edge => edge.src === mention.id).dst;
  const {dst} = graph.edges.TRANSLATION_OF.find(edge => edge.src === src);
  const ids = new Set(graph.edges.IN.filter(edge => edge.dst === src).map(edge => edge.src));
  const result = runTranslation(graph, {link: {src, dst}});
  assert.equal(result.trace[0].stats.links_removed, 1);
  assert.equal(result.verdicts.find(row => row.id === mention.id).action, "review");
  const local = withoutLinks(plan, data.evidence);
  compare(result, {...plan, mentions: plan.mentions.map((m, i) => ids.has(m.id) ? local.mentions[i] : m)});
  compare(runTranslation(graph), plan);
  console.log(dataset, mention.path + ":" + mention.line, "rename → review → rename");
}

// Neither shipped export has a contradicted link or a reviewer's choice, so a small graph covers those rules.
// The previous engine, which ran the Python statements themselves, returned the same rows.
const edge = (src, dst, props = {}) => ({src, dst, props});
function sample() {
  const mentions = [
    // id, passage, own fields, FOR_CHANGE properties (null for no change), has a local suggestion
    ["01-moved", "moved", {translation_rule: "translated"}, {}, true],
    ["02-moved-literal", "moved", {}, {}, true],
    ["03-linked", "linked", {translation_rule: "translated"}, {}],
    ["04-own-wording", "linked", {translation_rule: "translated"}, {replacement: "the control plane"}],
    ["05-history", "history", {translation_rule: "translated", history_candidates: ["tense", "branch"]}, {}, true],
    ["06-other-history", "history", {translation_rule: "translated", history_candidates: ["tense"]}, {}],
    ["07-chosen", "linked", {translation_rule: "translated"}, {}],
    ["08-kept", "linked", {translation_rule: "translated"}, {}],
    ["09-unplanned", "linked", {translation_rule: "translated"}, null],
    ["10-both-links", "both", {translation_rule: "translated", history_candidates: ["branch"]}, {}]];
  return {engine: "termline-js", engine_version: "1", unplanned: {},
    nodes: {
      Concept: [{id: "role", name: "control plane"}, {id: "git", name: "Git branch"}],
      Term: [{id: "old", text: "master", concept_id: "role"}, {id: "older", text: "master node", concept_id: "role"},
        {id: "new", text: "control plane", concept_id: "role"}],
      Rule: [{id: "local", action: "review"}, {id: "translated", action: "rename", referent_id: ""}, {id: "tense", action: "keep"},
        {id: "branch", action: "unrelated", referent_id: "git"}, {id: "builtin/reordered", action: "review"}],
      Change: [{id: "change"}, {id: "another"}],
      Passage: ["moved", "linked", "history", "both", "source", "past"].map(id => ({id})),
      Mention: mentions.map(([id, , fields]) => ({id, target_term: "new", ...fields})),
      PassageDecision: [{id: "rename", change_id: "change", action: "rename", replacement: "control plane node"},
        {id: "keep", change_id: "change", action: "keep", replacement: ""},
        {id: "elsewhere", change_id: "another", action: "keep", replacement: ""}]},
    edges: {
      IN: mentions.map(([id, passage]) => edge(id, passage)),
      TRANSLATION_OF: [edge("moved", "source", {consistent: false}), edge("linked", "source"), // no recorded check
        edge("history", "past", {consistent: true}),
        edge("both", "past", {consistent: false}), edge("both", "past", {consistent: true})],
      // Two source terms name the concept under one history rule. The decision is still made once.
      USES: [edge("source", "new"), edge("past", "new"), edge("past", "old", {history_rule: "branch"}),
        edge("past", "older", {history_rule: "branch"})],
      DECIDED_BY: mentions.map(([id]) => edge(id, "local")), REFERS_TO: mentions.map(([id]) => edge(id, "role")),
      HAS_FORM: mentions.map(([id]) => edge(id, "old")),
      SUGGESTS: mentions.filter(m => m[4]).map(([id]) => edge(id, "new")),
      FOR_CHANGE: mentions.filter(m => m[3]).map(([id, , , props]) => edge(id, "change", props)),
      ADOPTS: [edge("change", "new")], NAMES: ["old", "older", "new"].map(id => edge(id, "role")),
      REVIEWED_BY: [edge("07-chosen", "rename"), edge("08-kept", "keep"), edge("03-linked", "elsewhere")]}};
}
const verdicts = mode => runTranslation(sample(), mode).verdicts
  .map(row => [row.change, row.id, row.action, row.rule, row.concept, row.replacement]);
assert.deepEqual(verdicts(), [
  ["change", "01-moved", "review", "builtin/reordered", "control plane", null],
  ["change", "02-moved-literal", "review", "local", "control plane", "control plane"],
  ["change", "03-linked", "rename", "translated", "control plane", "control plane"],
  ["change", "04-own-wording", "rename", "translated", "control plane", "the control plane"],
  ["change", "05-history", "unrelated", "branch", "Git branch", null],
  ["change", "06-other-history", "rename", "translated", "control plane", "control plane"],
  ["change", "07-chosen", "rename", "human/rename", "control plane", "control plane node"],
  ["change", "08-kept", "keep", "human/keep", "control plane", null],
  ["change", "10-both-links", "unrelated", "branch", "Git branch", null],
  [null, "09-unplanned", "review", "local", "control plane", null]]);
assert.deepEqual(verdicts({all: true}).filter(row => !row[3].startsWith("human/")).map(row => row[3]), Array(8).fill("local"));
assert.deepEqual(runTranslation(sample()).trace.map(({rows, stats}) => [rows.length, stats]), [
  [2, {decisions_updated: 2, suggestions_removed: 1}], [2, {decisions_updated: 2, suggestions_removed: 1}],
  [5, {decisions_updated: 5, suggestions_removed: 0}], [5, {suggestions_added: 5}], [10, {}]]);
const [moved, both] = runTranslation(sample()).trace[0].rows;
assert.deepEqual(moved, {id: "01-moved", rule: "builtin/reordered", action: "review", concept: "control plane",
  translated_passage: "moved", source_passage: "source", local_rule: "local", local_action: "review",
  local_concept: "control plane", local_replacement: "control plane"});
assert.equal(both.id, "10-both-links");
assert.throws(() => runTranslation(sample(), {link: {src: "moved", dst: "past"}}), /could not be removed/);
assert.throws(() => runTranslation({...sample(), engine_version: "2"}), /different version/);
console.log("Contradicted links, source history, reviewer choices and unsupported exports behave as recorded");
