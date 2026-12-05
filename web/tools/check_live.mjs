import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {gunzipSync} from "node:zlib";
import * as runtime from "../vendor/relate-1.4.0/relate.js";
import {runTranslation} from "../live.js";
import {withoutLinks} from "../plan.js";

const read = path => readFile(new URL(path, import.meta.url));
await runtime.default({module_or_path: gunzipSync(await read("../vendor/relate-1.4.0/relate_bg.wasm.gz"))});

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

for (const dataset of ["quickstart", "k8s-current"]) {
  const data = JSON.parse(gunzipSync(await read("../data/" + dataset + ".json.gz")));
  const graph = data.translation_run;
  const plans = Object.values(data.plans);
  for (const all of [false, true]) {
    const result = await runTranslation(runtime, graph, {all});
    for (const plan of plans) compare(result, all ? withoutLinks(plan, data.evidence) : plan);
    const unplanned = result.verdicts.filter(row => row.change === null);
    assert.equal(unplanned.length, Object.keys(graph.unplanned).length);
    for (const {change, id, ...verdict} of unplanned) assert.deepEqual(verdict, graph.unplanned[id]);
    console.log(dataset, all ? "without links:" : "with links:", result.verdicts.length - unplanned.length,
      "plan mentions and", unplanned.length, "other aligned mentions matched");
  }

  const plan = plans[0];
  const mention = plan.mentions.find(m => m.lang === "ko" && m.action === "rename" &&
    m.path.endsWith(dataset === "quickstart" ? "ko/evaluation.md" : "persistent-volumes.md") && m.source_highlights);
  assert.ok(mention, "Missing Korean example");
  const src = graph.edges.IN.find(edge => edge.src === mention.id).dst;
  const {dst} = graph.edges.TRANSLATION_OF.find(edge => edge.src === src);
  const ids = new Set(graph.edges.IN.filter(edge => edge.dst === src).map(edge => edge.src));
  const result = await runTranslation(runtime, graph, {link: {src, dst}});
  assert.equal(result.trace[0].stats.relationships_deleted, 1);
  assert.equal(result.verdicts.find(row => row.id === mention.id).action, "review");
  const local = withoutLinks(plan, data.evidence);
  compare(result, {...plan, mentions: plan.mentions.map((m, i) => ids.has(m.id) ? local.mentions[i] : m)});
  compare(await runTranslation(runtime, graph), plan);
  console.log(dataset, mention.path + ":" + mention.line, "rename → review → rename");
}
