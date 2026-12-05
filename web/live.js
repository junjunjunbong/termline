// Both the browser and the disk parity check use this bridge.
import {decodedBytes} from "./compression.js";

const vendor = "./vendor/relate-1.4.0/";
export const relateVersion = "1.4.0";
let loading;

export async function browserRuntime() {
  if (!loading) loading = (async () => {
    if (typeof WebAssembly === "undefined") throw Error("This browser does not support WebAssembly");
    const module = await import("./vendor/relate-1.4.0/relate.js");
    const response = await fetch(new URL(vendor + "relate_bg.wasm.gz", import.meta.url));
    if (!response.ok) throw Error("The Relate download returned HTTP " + response.status);
    await module.default({module_or_path: await decodedBytes(response)});
    return module;
  })().catch(error => { loading = null; throw error; });
  return loading;
}

const endpoints = {
  IN: ["Mention", "Passage"], TRANSLATION_OF: ["Passage", "Passage"], USES: ["Passage", "Term"],
  DECIDED_BY: ["Mention", "Rule"], REFERS_TO: ["Mention", "Concept"], HAS_FORM: ["Mention", "Term"],
  SUGGESTS: ["Mention", "Term"], FOR_CHANGE: ["Mention", "Change"], ADOPTS: ["Change", "Term"],
  NAMES: ["Term", "Concept"], REVIEWED_BY: ["Mention", "PassageDecision"],
};
const labels = new Set(Object.values(endpoints).flat());

function execute(db, statement, params) {
  const result = JSON.parse(db.execute(statement, params ? JSON.stringify(params) : null));
  if (result.error) throw Error(result.error);
  return result;
}

async function insert(db, statement, rows, yieldIfBusy) {
  for (let offset = 0; offset < rows.length; offset += 400) {
    execute(db, statement, {rows: rows.slice(offset, offset + 400)});
    await yieldIfBusy();
  }
}

async function hydrate(db, graph, yieldIfBusy) {
  for (const [label, rows] of Object.entries(graph.nodes)) {
    if (!labels.has(label)) throw Error("Unrecognized graph node type");
    execute(db, `CREATE CONSTRAINT ${label.toLowerCase()}_id FOR (n:${label}) REQUIRE n.id IS UNIQUE`);
    await insert(db, `UNWIND $rows AS r CREATE (n:${label}) SET n += r`, rows, yieldIfBusy);
  }
  for (const [type, rows] of Object.entries(graph.edges)) {
    if (!Object.hasOwn(endpoints, type)) throw Error("Unrecognized graph relationship");
    const [from, to] = endpoints[type];
    await insert(db, `UNWIND $rows AS r MATCH (a:${from} {id:r.src}), (b:${to} {id:r.dst})
      CREATE (a)-[e:${type}]->(b) SET e += r.props`, rows, yieldIfBusy);
  }
}

const readVerdicts = `MATCH (m:Mention)-[:DECIDED_BY]->(rule:Rule), (m)-[:REFERS_TO]->(concept:Concept)
OPTIONAL MATCH (m)-[f:FOR_CHANGE]->(change:Change)
OPTIONAL MATCH (m)-[:SUGGESTS]->(t:Term)
OPTIONAL MATCH (m)-[:REVIEWED_BY]->(choice:PassageDecision {change_id:change.id})
RETURN change.id AS change, m.id AS id, coalesce(choice.action, rule.action) AS action,
       CASE WHEN choice IS NULL THEN rule.id ELSE 'human/' + choice.action END AS rule,
       concept.name AS concept,
       CASE WHEN choice IS NOT NULL THEN CASE WHEN choice.replacement <> '' THEN choice.replacement END
            WHEN rule.action='rename' THEN coalesce(f.replacement, t.text) ELSE t.text END AS replacement
ORDER BY change, id`;

export async function runTranslation(runtime, graph, mode = {}, onProgress = () => {}) {
  if (graph.relate_version !== relateVersion) throw Error("This export needs a different Relate version");
  const db = new runtime.RelateDb();
  const trace = [];
  function run(statement, params) {
    const {rows, stats} = execute(db, statement, params);
    trace.push({statement, params, rows, stats});
    return rows;
  }
  try {
    let lastYield = performance.now();
    onProgress("Loading the vocabulary graph…");
    await hydrate(db, graph, async () => {
      if (performance.now() - lastYield > 45) {
        await new Promise(resolve => setTimeout(resolve, 0));
        lastYield = performance.now();
      }
    });
    onProgress("Checking translated passages…");
    await new Promise(resolve => setTimeout(resolve, 0));
    if (mode.all) {
      run("MATCH ()-[e:TRANSLATION_OF]->() DELETE e");
    } else if (mode.link) {
      run("MATCH (:Passage {id:$src})-[e:TRANSLATION_OF]->(:Passage {id:$dst}) DELETE e", mode.link);
      if (trace[0].stats.relationships_deleted !== 1) throw Error("The selected passage link could not be removed");
    }
    for (const statement of graph.statements) run(statement);
    const verdicts = run(readVerdicts);
    return {verdicts, trace};
  } finally {
    db.free();
  }
}
