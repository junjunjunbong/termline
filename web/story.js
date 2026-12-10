import {decisionLabel, empty, h, language, nodeIndex, passageText, table, verdict} from "./ui.js";
import {linkControl} from "./plan.js";
import {linkTrial} from "./live_view.js";

// A mention's passage and, for a translated rename, the source passage its verdict relied on.
function located(data, row) {
  const graph = nodeIndex(data.evidence[row.id]);
  const root = graph.get("Mention", row.id);
  const passage = graph.first(root, "IN");
  const sourceId = graph.outgoing(root, "DECIDED_BY")[0]?.edge.source_passage;
  return {root, passage, source: graph.get("Passage", sourceId)};
}

const sameLink = (a, b) => a?.src === b.src && a?.dst === b.dst;

function inspector(ctx, original) {
  const row = ctx.plan.mentions.find(m => m.id === original.id);
  if (!row) return h("aside", {class: "story-inspector"}, h("p", {}, "No verdict returned for this mention."));
  const {root, passage, source} = located(ctx.data, row);
  const before = h("p", {lang: row.lang}, passageText(passage, [[root.start, root.end]]));
  const chars = Array.from(passage.text);
  const end = row.edit ? root.start + Array.from(row.edit.surface).length : root.end;
  const after = h("p", {lang: row.lang}, chars.slice(0, root.start).join(""),
    h("mark", {}, row.edit?.replacement || row.replacement), chars.slice(end).join(""));
  const wording = h("div", {class: "story-wording"}, h("div", {}, h("small", {}, "Before"), before),
    row.action === "rename" && row.replacement && h("div", {}, h("small", {}, "After the rename"), after));
  const card = h("a", {class: "story-card", href: "#mention=" + encodeURIComponent(row.id)},
    h("small", {class: "story-kicker"}, "Selected sentence"),
    h("h3", {}, "A sentence from the " + language(row.lang) + " handbook"),
    h("strong", {class: "status " + row.action}, decisionLabel(row)),
    wording,
    source && h("div", {class: "story-source"}, h("small", {}, language(source.lang) + " source"),
      h("p", {lang: source.lang}, passageText(source, row.source_highlights?.[source.id]))),
    h("span", {class: "inspect-link"}, "Open evidence →"));
  const trial = source && linkTrial(ctx, passage, source, wording);
  if (trial) {
    const removed = sameLink(ctx.run.mode.link, {src: passage.id, dst: source.id});
    trial.prepend(h("p", {}, removed ? "Restoring the link lets termline rename this sentence again." :
      ctx.withheld ? "Try removing just this link to see the effect on this sentence." : "Removing the link sends this sentence to a person."));
  }
  return h("aside", {class: "story-inspector", "aria-label": "Selected sentence"}, card, trial);
}

function graphNode(ctx, original, role, note, cut = false) {
  const row = ctx.plan.mentions.find(m => m.id === original.id);
  const {root, passage} = located(ctx.data, original);
  return h("a", {class: "story-node" + (cut ? " is-cut" : ""), "data-role": role, href: "#mention=" + encodeURIComponent(original.id)},
    h("small", {}, [original.path + ":" + original.line, note].filter(Boolean).join(" · ")),
    h("span", {class: "story-node-text", lang: original.lang},
      passage ? passageText(passage, [[root.start, root.end]]) : original.surface),
    row ? h("strong", {class: "status " + row.action}, decisionLabel(row),
      row.action === "rename" && row.replacement ? h("span", {lang: row.lang}, " · " + row.replacement) : null)
      : h("strong", {class: "status"}, "No verdict returned"));
}

function svg(tag, attrs, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

// Node positions are fixed in styles.css; the edges use the same percentages of the graph box.
function graph(ctx, change, linked, translated, literal, review) {
  const {passage, source} = located(ctx.data, linked);
  const linkedCut = ctx.withheld || Boolean(source && sameLink(ctx.run.mode.link, {src: passage.id, dst: source.id}));
  const target = change.to_term || ctx.data.terms.find(t => t.concept_id === change.from_concept &&
    t.lang === source?.lang && t.status === "preferred")?.text;
  const line = (x1, y1, x2, y2, cls = "edge") => svg("line", {x1, y1, x2, y2, class: cls, "vector-effect": "non-scaling-stroke"});
  const translation = cut => "edge edge-translation" + (cut ? " is-cut" : "");
  const edges = svg("svg", {class: "story-edges", viewBox: "0 0 100 100", preserveAspectRatio: "none", "aria-hidden": "true"},
    ...[source && [50, 11, 18.5, 29], [50, 11, 81.5, 29], translated && [50, 11, 62, 52],
      literal && [50, 11, 26, 79], review && [50, 11, 74, 79]].filter(Boolean).map(xy => line(...xy)),
    ...(source ? [line(67, 39, 33, 39, translation(linkedCut))] : []),
    ...(source && translated ? [line(40, 58, 20, 44, translation(ctx.withheld))] : []));
  return h("div", {class: "story-graph", role: "group", "aria-label": "Sentences that mention the term and their links"},
    edges,
    target && h("div", {class: "story-concept"}, "concept · ", h("b", {}, target)),
    source && h("div", {class: "story-node", "data-role": "source"},
      h("small", {}, "linked " + language(source.lang) + " source"),
      h("span", {class: "story-node-text", lang: source.lang}, passageText(source, linked.source_highlights?.[source.id]))),
    source && h("div", {class: "edge-label" + (linkedCut ? " is-cut" : "")}, linkedCut ? "link withheld" : "translation of"),
    graphNode(ctx, linked, "linked", "selected", linkedCut),
    translated && graphNode(ctx, translated, "translated"),
    literal && graphNode(ctx, literal, "literal"),
    review && graphNode(ctx, review, "review"));
}

function termChips(data, change, langs) {
  return langs.map(lang => {
    const old = data.terms.filter(t => t.concept_id === change.from_concept && t.lang === lang && t.status === "deprecated");
    const next = data.terms.find(t => t.concept_id === (change.to_concept || change.from_concept) &&
      t.lang === lang && t.status === "preferred");
    return old.length && next && h("li", {lang},
      h("span", {class: "lang-code", lang: "en"}, lang.toUpperCase()), old.map(t => t.text).join(", ") + " → ", h("b", {}, next.text));
  }).filter(Boolean);
}

const sectionLabel = (number, title) =>
  h("div", {class: "section-label"}, h("span", {"aria-hidden": "true"}, number), h("h2", {}, title));

export function story(ctx) {
  const {data, linkedPlan, plan} = ctx;
  const change = data.changes.find(c => c.id === ctx.selectedChange);
  if (!plan || !change) return [empty("No recorded rename", "Choose a dataset with a recorded change.")];
  const rows = linkedPlan.mentions.filter(m => data.evidence[m.id]);
  const translatedRows = rows.filter(m => m.action === "rename" && data.evidence[m.id].edges.some(e =>
    e.rel === "DECIDED_BY" && e.from[1] === m.id && e.local_action === "review"));
  const linked = translatedRows.find(m => m.lang === "ko") || translatedRows[0];
  const translated = translatedRows.find(m => m !== linked);
  const literal = rows.find(m => m.action === "keep" && data.rules.some(r => r.id === m.rule && r.kind === "flag"))
    || rows.find(m => m.action === "keep" && m.rule === "builtin/flag") || rows.find(m => m.action === "keep");
  const review = rows.find(m => m.action === "review");
  const actions = ["rename", "keep", "review"];
  const counts = Object.entries(plan.counts).map(([lang, totals]) => h("tr", {},
    h("th", {scope: "row"}, language(lang)), actions.map(action => {
      const before = linkedPlan.counts[lang][action];
      return h("td", {}, totals[action] !== before ? before + " → " + totals[action] : totals[action]);
    })));
  const chips = termChips(data, change, Object.keys(plan.counts));
  return [
    h("div", {class: "page-heading story-hero"},
      h("p", {class: "eyebrow"}, "One vocabulary change"),
      h("h1", {}, "One rename, end to end"),
      h("p", {class: "lede"}, "Every sentence that mentions the term is a node. Each line is a relationship Relate uses " +
        "to decide whether the sentence changes, stays, or goes to a person."),
      h("section", {class: "story-decision", "aria-label": "The change"},
        chips.length && h("ul", {class: "term-chips"}, chips),
        h("p", {}, "Recorded by ", change.decided_by, " · ", change.date))),
    ...(linked ? [h("article", {class: "story-example"}, sectionLabel("01", "The sentences and their links"),
      h("div", {class: "story-stage"}, graph(ctx, change, linked, translated, literal, review), inspector(ctx, linked)))] : []),
    linkControl(ctx),
    h("section", {class: "panel breakdown", "aria-live": "polite"}, sectionLabel("02", "Across the handbook"),
      table(["Language", ...actions.map(a => verdict[a])], counts, "numbers")),
  ];
}
