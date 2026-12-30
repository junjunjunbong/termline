// Replays translation resolution in memory. The browser and the disk parity check both use this module.
// The rules mirror resolve_translation_links in termline/resolve.py; change the two together.
export const engine = "termline-js";
export const engineVersion = "1";

const endpoints = {
  IN: ["Mention", "Passage"], TRANSLATION_OF: ["Passage", "Passage"], USES: ["Passage", "Term"],
  DECIDED_BY: ["Mention", "Rule"], REFERS_TO: ["Mention", "Concept"], HAS_FORM: ["Mention", "Term"],
  SUGGESTS: ["Mention", "Term"], FOR_CHANGE: ["Mention", "Change"], ADOPTS: ["Change", "Term"],
  NAMES: ["Term", "Concept"], REVIEWED_BY: ["Mention", "PassageDecision"],
};

function supported(graph) {
  if (graph.engine !== undefined) return graph.engine === engine && graph.engine_version === engineVersion;
  // Older exports name the Relate release that built them and carry its statements. Their nodes and edges have
  // the same shape, so the rules below replay them too; the statements themselves are not used.
  return graph.relate_version === "1.4.0";
}

class Graph {
  constructor({nodes, edges}) {
    this.nodes = Object.fromEntries(Object.values(endpoints).flat().map(label => [label, new Map()]));
    this.edges = Object.fromEntries(Object.keys(endpoints).map(type => [type, new Map()]));
    this.lastEdge = 0;
    for (const [label, rows] of Object.entries(nodes)) {
      if (!Object.hasOwn(this.nodes, label)) throw Error("Unrecognized graph node type");
      for (const row of rows) this.nodes[label].set(row.id, row);
    }
    for (const [type, rows] of Object.entries(edges)) {
      if (!Object.hasOwn(endpoints, type)) throw Error("Unrecognized graph relationship");
      for (const {src, dst, props} of rows) this.connect(type, src, dst, props);
    }
  }

  node(label, id) {
    return this.nodes[label].get(id);
  }

  out(type, src) {
    return this.edges[type].get(src) || [];
  }

  // An edge needs both of its nodes. Two edges can join the same pair, so each has its own key. The newest comes
  // first, which settles the verdict the viewer keeps when two history rules decide the same mention.
  connect(type, src, dst, props = {}) {
    const [from, to] = endpoints[type];
    if (!this.node(from, src) || !this.node(to, dst)) return;
    if (!this.edges[type].has(src)) this.edges[type].set(src, []);
    this.edges[type].get(src).unshift({key: ++this.lastEdge, src, dst, props});
  }

  remove(type, edges) {
    const removed = new Set(edges);
    for (const src of new Set([...removed].map(edge => edge.src))) {
      this.edges[type].set(src, this.out(type, src).filter(edge => !removed.has(edge)));
    }
    return removed.size;
  }
}

// Exports always record the check. Before it existed, every saved link was eligible.
const consistent = link => link.props.consistent ?? true;
// Like an optional match: carry on with one empty value when there is nothing to list.
const orNone = rows => rows.length ? rows : [undefined];

// Rules 1 to 3 each look at a mention in a translated passage and name the vocabulary rules that should decide it.
const linkRules = [
  {title: "Rule 1 · The paragraphs may be in a different order",
    logic: `WHEN the translation link failed its consistency check
 AND the mention has a translation rule
THEN builtin/reordered decides the mention`,
    decide: (graph, {mention, link}) =>
      consistent(link) === false && mention.translation_rule != null ? ["builtin/reordered"] : []},
  {title: "Rule 2 · The source uses the earlier name historically",
    logic: `WHEN the translation link passed its consistency check
 AND the source passage uses a term for the same concept under a history rule
 AND that rule is one of the mention's history candidates
THEN the history rule decides the mention`,
    decide: (graph, {mention, link, form}) => consistent(link) !== true ? [] : graph.out("USES", link.dst)
      .filter(use => graph.out("NAMES", use.dst).some(name => name.dst === form.concept_id))
      .map(use => use.props.history_rule).filter(id => id != null && mention.history_candidates?.includes(id))},
  {title: "Rule 3 · The source uses the adopted term in prose",
    logic: `WHEN the translation link passed its consistency check
 AND rules 1 and 2 left the mention alone
 AND the source passage uses the term that the mention's change adopts
THEN the mention's translation rule decides it`,
    decide(graph, {mention, link, decision}) {
      if (consistent(link) !== true || decision.props.source_passage != null) return [];
      const used = new Set(graph.out("USES", link.dst).map(use => use.dst));
      return graph.out("FOR_CHANGE", mention.id).some(({dst}) =>
        graph.out("ADOPTS", dst).some(adopted => used.has(adopted.dst))) ? [mention.translation_rule] : [];
    }},
];

function* linkedMentions(graph) {
  for (const mention of graph.nodes.Mention.values()) {
    for (const {dst: passage} of graph.out("IN", mention.id)) {
      for (const link of graph.out("TRANSLATION_OF", passage)) {
        for (const decision of graph.out("DECIDED_BY", mention.id)) {
          for (const referent of graph.out("REFERS_TO", mention.id)) {
            for (const {dst: term} of graph.out("HAS_FORM", mention.id)) {
              yield {mention, link, decision, referent, form: graph.node("Term", term)};
            }
          }
        }
      }
    }
  }
}

// Replace each matching decision, keeping the local one it overrides on the new edge. Every match is found before
// anything is written, so a rule never sees its own changes.
function reassign(graph, decide) {
  const matches = new Map();
  for (const row of linkedMentions(graph)) {
    const {mention, link, decision, referent, form} = row;
    for (const id of decide(graph, row)) {
      const rule = graph.node("Rule", id);
      const concept = rule && graph.node("Concept", rule.referent_id || form.concept_id);
      if (!concept) continue;
      // Several links or source terms can lead to the same decision. It is made once.
      const key = JSON.stringify([mention.id, link.src, link.dst, decision.key, referent.key, form.id, id]);
      if (!matches.has(key)) matches.set(key, {...row, rule, concept});
    }
  }
  const rows = [], replaced = {DECIDED_BY: [], REFERS_TO: [], SUGGESTS: []};
  for (const {mention, link, decision, referent, rule, concept} of matches.values()) {
    const local = graph.node("Rule", decision.dst);
    for (const suggestion of orNone(graph.out("SUGGESTS", mention.id))) {
      const record = {translated_passage: link.src, source_passage: link.dst,
        local_rule: local.id, local_action: local.action, local_concept: graph.node("Concept", referent.dst).name,
        local_replacement: suggestion ? graph.node("Term", suggestion.dst).text : null};
      graph.connect("DECIDED_BY", mention.id, rule.id, record);
      graph.connect("REFERS_TO", mention.id, concept.id);
      if (suggestion) replaced.SUGGESTS.push(suggestion);
      rows.push({id: mention.id, rule: rule.id, action: rule.action, concept: concept.name, ...record});
    }
    replaced.DECIDED_BY.push(decision);
    replaced.REFERS_TO.push(referent);
  }
  graph.remove("DECIDED_BY", replaced.DECIDED_BY);
  graph.remove("REFERS_TO", replaced.REFERS_TO);
  return {rows, stats: {decisions_updated: rows.length, suggestions_removed: graph.remove("SUGGESTS", replaced.SUGGESTS)}};
}

function suggestTargets(graph) {
  const rows = [];
  for (const mention of graph.nodes.Mention.values()) {
    const term = graph.node("Term", mention.target_term);
    for (const decision of graph.out("DECIDED_BY", mention.id)) {
      if (!term || decision.props.source_passage == null || graph.node("Rule", decision.dst).action !== "rename") continue;
      graph.connect("SUGGESTS", mention.id, term.id);
      rows.push({id: mention.id, suggests: term.text});
    }
  }
  return {rows, stats: {suggestions_added: rows.length}};
}

function removeLinks(graph, selected) {
  const links = (selected ? graph.out("TRANSLATION_OF", selected.src).filter(link => link.dst === selected.dst)
    : [...graph.edges.TRANSLATION_OF.values()].flat());
  return {rows: [], stats: {links_removed: graph.remove("TRANSLATION_OF", links)}};
}

// Mentions outside every change come last.
function byChangeAndId(a, b) {
  if (a.change !== b.change) return a.change === null ? 1 : b.change === null ? -1 : a.change < b.change ? -1 : 1;
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
}

function readVerdicts(graph) {
  const rows = [];
  for (const {id} of graph.nodes.Mention.values()) {
    const choices = graph.out("REVIEWED_BY", id).map(edge => graph.node("PassageDecision", edge.dst));
    for (const decision of graph.out("DECIDED_BY", id)) {
      const rule = graph.node("Rule", decision.dst);
      for (const referent of graph.out("REFERS_TO", id)) {
        for (const planned of orNone(graph.out("FOR_CHANGE", id))) {
          for (const suggestion of orNone(graph.out("SUGGESTS", id))) {
            const change = planned?.dst ?? null;
            const suggested = suggestion ? graph.node("Term", suggestion.dst).text : null;
            const wording = rule.action === "rename" ? planned?.props.replacement ?? suggested : suggested;
            for (const choice of orNone(choices.filter(c => change !== null && c.change_id === change))) {
              rows.push({change, id, action: choice?.action ?? rule.action,
                rule: choice ? "human/" + choice.action : rule.id, concept: graph.node("Concept", referent.dst).name,
                replacement: choice ? choice.replacement || null : wording});
            }
          }
        }
      }
    }
  }
  return {rows: rows.sort(byChangeAndId), stats: {}};
}

// mode.all withholds every translation link; mode.link ({src, dst}) withholds one.
export function runTranslation(exported, mode = {}) {
  if (!supported(exported)) throw Error("This export needs a different version of the termline JS engine");
  const graph = new Graph(exported);
  const trace = [];
  function step({title, logic, params}, {rows, stats}) {
    trace.push({title, logic, params, rows, stats});
    return {rows, stats};
  }
  if (mode.all) {
    step({title: "Withhold every translation link", logic: "REMOVE all translation links from this copy of the graph"},
      removeLinks(graph));
  } else if (mode.link) {
    const {stats} = step({title: "Withhold one translation link", params: mode.link,
      logic: "REMOVE the link from passage src to passage dst from this copy of the graph"}, removeLinks(graph, mode.link));
    if (stats.links_removed !== 1) throw Error("The selected passage link could not be removed");
  }
  for (const rule of linkRules) step(rule, reassign(graph, rule.decide));
  step({title: "Rule 4 · Suggest the new wording",
    logic: `WHEN the rule chosen from the source passage renames the mention
THEN suggest the mention's target term`}, suggestTargets(graph));
  const {rows: verdicts} = step({title: "Read back the verdicts",
    logic: `FOR EACH mention, ordered by change and id
  action       a reviewer's choice for the change, or else the deciding rule's action
  replacement  the reviewer's wording if there is a choice; for a rename, the change's
               own wording or else the suggested term; otherwise the suggested term, if any`}, readVerdicts(graph));
  return {verdicts, trace};
}
