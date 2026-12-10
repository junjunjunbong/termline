import {decisionLabel, empty, gloss, h, language, nodeIndex, passageText, ruleReason, table, verdict} from "./ui.js";
import {linkControl} from "./plan.js";
import {linkTrial} from "./live_view.js";

// A mention's passage, its document and, for a translated rename, the source passage its verdict relied on.
function located(data, row) {
  const graph = nodeIndex(data.evidence[row.id]);
  const root = graph.get("Mention", row.id);
  const passage = graph.first(root, "IN");
  const sourceId = graph.outgoing(root, "DECIDED_BY")[0]?.edge.source_passage;
  const source = graph.get("Passage", sourceId);
  return {root, passage, source, sourceDoc: graph.first(source, "IN")};
}

const sameLink = (a, b) => a?.src === b.src && a?.dst === b.dst;

function linkCut(ctx, passage, source) {
  return ctx.withheld || Boolean(source && sameLink(ctx.run.mode.link, {src: passage.id, dst: source.id}));
}

// True right after a rerun that changed this mention's verdict.
function changed(ctx, row) {
  const before = ctx.run.fresh && ctx.run.before?.get(row.id);
  return Boolean(before && before !== row.action);
}

function inspector(ctx, original) {
  const {data} = ctx;
  const row = ctx.plan.mentions.find(m => m.id === original.id);
  if (!row) return h("aside", {class: "story-inspector"}, h("p", {}, "No verdict returned for this sentence."));
  const {root, passage, source, sourceDoc} = located(data, original);
  const renamed = row.action === "rename" && row.replacement;
  const chars = Array.from(passage.text);
  const end = row.edit ? root.start + Array.from(row.edit.surface).length : root.end;
  const replacement = row.edit?.replacement || row.replacement;
  const wording = h("div", {class: "story-wording"},
    h("div", {}, h("small", {}, "Before"), h("p", {lang: row.lang}, passageText(passage, [[root.start, root.end]])),
      gloss(data, row.lang, original.surface)),
    renamed ? h("div", {}, h("small", {}, "After the rename"),
      h("p", {lang: row.lang}, chars.slice(0, root.start).join(""), h("mark", {}, replacement), chars.slice(end).join("")),
      gloss(data, row.lang, replacement))
      : h("div", {}, h("small", {}, "After"),
        h("p", {class: "unchanged"}, row.action === "review" ? "Unchanged. termline asks a person to decide." : "Unchanged.")));
  const cut = source && linkCut(ctx, passage, source);
  const card = h("div", {class: "story-card"},
    h("small", {class: "story-kicker"}, "Selected sentence"),
    h("h3", {}, "A sentence from the " + language(row.lang) + " handbook"),
    h("p", {class: "story-verdict"}, h("strong", {class: "status " + row.action + (changed(ctx, row) ? " is-changed" : "")}, decisionLabel(row))),
    h("p", {class: "card-reason"}, ruleReason(data, row.rule)),
    wording,
    source && h("div", {class: "story-source"},
      h("small", {}, (cut ? "Translation of this " : "Linked as a translation of this ") + language(source.lang) + " sentence" +
        (sourceDoc ? " · " + sourceDoc.path + ":" + source.line : "")),
      h("p", {lang: source.lang}, passageText(source, original.source_highlights?.[source.id]))),
    h("a", {class: "inspect-link", href: "#mention=" + encodeURIComponent(row.id)}, "Open evidence →"));
  const trial = source && linkTrial(ctx, passage, source, false);
  if (trial && !ctx.withheld) {
    const removed = sameLink(ctx.run.mode.link, {src: passage.id, dst: source.id});
    const other = language(source.lang);
    trial.prepend(h("p", {}, removed
      ? "The link is removed. Without the " + other + " sentence as evidence, termline no longer renames this sentence; " +
        "a person decides it in review. Restore the link to rename it again."
      : "Try it: remove the link to the " + other + " sentence. Relate recomputes the verdicts in this page without it."));
  }
  return h("aside", {class: "story-inspector", "aria-label": "Selected sentence", "aria-live": "polite"}, card, trial);
}

function select(ctx, id) {
  ctx.replace({sentence: id});
  ctx.redraw();
  document.querySelector('.story-node[aria-pressed="true"]')?.focus({preventScroll: true});
}

function graphNode(ctx, original, role, selected) {
  const row = ctx.plan.mentions.find(m => m.id === original.id);
  const {root, passage, source} = located(ctx.data, original);
  const cut = source && linkCut(ctx, passage, source);
  return h("button", {type: "button", class: "story-node" + (cut ? " is-cut" : "") + (row && changed(ctx, row) ? " is-changed" : ""), "data-role": role,
    "aria-pressed": String(selected), onclick: () => select(ctx, original.id)},
    h("small", {}, language(original.lang) + " · " + original.path + ":" + original.line),
    h("span", {class: "story-node-text", lang: original.lang},
      passage ? passageText(passage, [[root.start, root.end]]) : original.surface),
    row ? h("span", {class: "story-node-verdict"}, h("strong", {class: "status " + row.action}, decisionLabel(row)),
      row.action === "rename" && row.replacement ? h("span", {lang: row.lang}, " → " + row.replacement) : null)
      : h("strong", {class: "status"}, "No verdict returned"),
    gloss(ctx.data, original.lang, original.surface, row?.action === "rename" && row.replacement));
}

function svg(tag, attrs, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

// Node positions are fixed in styles.css; the edges use the same percentages of the graph box.
function graph(ctx, change, nodes, selected) {
  const {linked, translated, literal, review} = nodes;
  const {passage, source, sourceDoc} = located(ctx.data, linked);
  const linkedCut = linkCut(ctx, passage, source);
  const target = change.to_term || ctx.data.terms.find(t => t.concept_id === change.from_concept &&
    t.lang === source?.lang && t.status === "preferred")?.text;
  const line = (x1, y1, x2, y2, cls = "edge") => svg("line", {x1, y1, x2, y2, class: cls, "vector-effect": "non-scaling-stroke"});
  const translation = cut => "edge edge-translation" + (cut ? " is-cut" : "");
  const edges = svg("svg", {class: "story-edges", viewBox: "0 0 100 100", preserveAspectRatio: "none", "aria-hidden": "true"},
    ...[source && [50, 10, 18.5, 27], [50, 10, 81.5, 27], translated && [50, 10, 62, 50],
      literal && [50, 10, 26, 80], review && [50, 10, 74, 80]].filter(Boolean).map(xy => line(...xy)),
    ...(source ? [line(67, 36, 33, 36, translation(linkedCut))] : []),
    ...(source && translated ? [line(40, 57, 20, 43, translation(ctx.withheld))] : []));
  const node = (row, role) => row && graphNode(ctx, row, role, row.id === selected.id);
  return h("div", {class: "story-graph", role: "group", "aria-label": "Sentences that mention the term and their links"},
    edges,
    target && h("div", {class: "story-concept"}, "concept · ", h("b", {}, target)),
    source && h("div", {class: "story-node", "data-role": "source"},
      h("small", {}, language(source.lang) + (sourceDoc ? " · " + sourceDoc.path + ":" + source.line : "") + " · already uses the new term"),
      h("span", {class: "story-node-text", lang: source.lang}, passageText(source, linked.source_highlights?.[source.id]))),
    source && h("div", {class: "edge-label" + (linkedCut ? " is-cut" : "") +
      (changed(ctx, ctx.plan.mentions.find(m => m.id === linked.id) || linked) ? " is-changed" : "")},
      linkedCut ? "link removed" : "translation of"),
    node(linked, "linked"), node(translated, "translated"), node(literal, "literal"), node(review, "review"));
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

const sectionLabel = (number, title, note) =>
  h("div", {class: "section-label"}, h("span", {"aria-hidden": "true"}, number), h("h2", {}, title), note && h("p", {}, note));

export function story(ctx) {
  const {data, linkedPlan, plan} = ctx;
  const change = data.changes.find(c => c.id === ctx.selectedChange);
  if (!plan || !change) return [empty("No recorded rename", "Choose a dataset with a recorded change.")];
  const rows = linkedPlan.mentions.filter(m => data.evidence[m.id]);
  const translatedRows = rows.filter(m => m.action === "rename" && data.evidence[m.id].edges.some(e =>
    e.rel === "DECIDED_BY" && e.from[1] === m.id && e.local_action === "review"));
  const linked = translatedRows.find(m => m.lang === "ko") || translatedRows[0];
  const nodes = {
    linked,
    translated: translatedRows.find(m => m !== linked),
    literal: rows.find(m => m.action === "keep" && data.rules.some(r => r.id === m.rule && r.kind === "flag"))
      || rows.find(m => m.action === "keep" && m.rule === "builtin/flag") || rows.find(m => m.action === "keep"),
    review: rows.find(m => m.action === "review"),
  };
  const shown = Object.values(nodes).filter(Boolean);
  const selected = shown.find(m => m.id === ctx.params.sentence) || linked;
  const total = linkedPlan.mentions.length;
  const actions = ["rename", "keep", "review"];
  const counts = Object.entries(plan.counts).map(([lang, totals]) => h("tr", {},
    h("th", {scope: "row"}, language(lang)), actions.map(action => {
      const before = linkedPlan.counts[lang][action];
      return h("td", {}, totals[action] !== before ? before + " → " + totals[action] : totals[action]);
    })));
  const chips = termChips(data, change, Object.keys(plan.counts));
  const from = data.terms.find(t => t.concept_id === change.from_concept && t.lang === "en" && t.status === "deprecated");
  return [
    h("div", {class: "page-heading story-hero"},
      h("p", {class: "eyebrow"}, "One vocabulary change"),
      h("h1", {}, "One rename, end to end"),
      h("p", {class: "lede"}, "The team renamed ", from ? h("i", {}, from.text) : "a term", " to ", h("i", {}, change.to_term),
        " in the English, Japanese and Korean handbooks. Each card below is a sentence that mentions it. Each line is a " +
        "relationship Relate uses to decide whether the sentence is renamed, kept, or sent to a person."),
      h("section", {class: "story-decision", "aria-label": "The change"},
        chips.length && h("ul", {class: "term-chips"}, chips),
        h("p", {}, "Recorded by ", change.decided_by, " · ", change.date))),
    ...(linked ? [h("article", {class: "story-example"},
      sectionLabel("01", "The sentences and their links", shown.length + " of the " + total + " sentences that use the old term" +
        (located(data, linked).source ? ", plus the English sentence the translations follow" : "") +
        ". Select one to see its verdict and the reason."),
      h("div", {class: "story-stage"}, graph(ctx, change, nodes, selected), inspector(ctx, selected)))] : []),
    linkControl(ctx),
    h("section", {class: "panel breakdown", "aria-live": "polite"}, sectionLabel("02", "Across the handbook", "All " + total + " mentions, by language."),
      table(["Language", ...actions.map(a => verdict[a])], counts, "numbers")),
  ];
}
