import {actions, decisionLabel, empty, gloss, h, language, nodeIndex, number, passageText, ruleReason, url, verdict} from "./ui.js";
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
    h("h3", {}, "A sentence from the " + language(row.lang) + " docs"),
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
      : "Try it: remove the link to the " + other + " sentence. termline recomputes the verdicts in this page without it."));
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

const sectionLabel = (index, title, note) =>
  h("div", {class: "section-label"}, h("span", {"aria-hidden": "true"}, index), h("h2", {}, title), note && h("p", {}, note));

const total = (plan, action) => Object.values(plan.counts).reduce((n, counts) => n + (counts[action] || 0), 0);
const shift = (before, now) => before === now ? number(now) : number(before) + " → " + number(now);
const list = items => items.length > 1 ? items.slice(0, -1).join(", ") + " and " + items.at(-1) : items[0];

// The whole rename at a glance: how many mentions termline renames, keeps or sends to a person.
function outcome(ctx) {
  const {plan, linkedPlan, selectedChange, review} = ctx;
  const people = total(linkedPlan, "review");
  const all = plan.mentions.length;
  const shown = actions.filter(action => total(linkedPlan, action) || total(plan, action));
  return h("aside", {class: "story-outcome", "aria-label": "Every mention", "aria-live": "polite",
    "data-total": number(all), "data-renamed": number(total(plan, "rename"))},
    h("small", {class: "story-kicker"}, "Across all the docs"),
    h("p", {class: "outcome-total"}, h("strong", {}, number(total(plan, "rename"))), " of " + number(all)),
    h("p", {class: "outcome-text"}, "places that use the old name are renamed automatically. The rest are kept or go to a person."),
    h("div", {class: "outcome-bar", "aria-hidden": "true"},
      shown.map(action => h("span", {class: action, style: "flex-grow: " + total(plan, action)}))),
    h("ul", {class: "outcome-legend"}, shown.map(action => h("li", {"data-action": action},
      h("span", {class: "swatch " + action, "aria-hidden": "true"}), h("span", {}, verdict[action]),
      h("b", {}, shift(total(linkedPlan, action), total(plan, action)))))),
    h("a", {class: "outcome-link", href: url("plan", {change: selectedChange})}, "See all " + number(all) + " →"),
    // The recorded review keeps every link, so it offers the linked plan's sentences.
    review && people > 0 && h("a", {class: "outcome-review", href: review},
      "Decide the " + number(people) + (people === 1 ? " that needs" : " that need") + " a person →"));
}

// Why the mentions that are not renamed stay: one row per verdict and reason, largest first.
function reasons(ctx, index) {
  const {data, plan, selectedChange} = ctx;
  const groups = new Map();
  for (const row of plan.mentions.filter(m => m.action !== "rename")) {
    const key = row.action + " " + row.rule;
    if (!groups.has(key)) groups.set(key, {action: row.action, rule: row.rule, count: 0});
    groups.get(key).count++;
  }
  const sorted = [...groups.values()].sort((a, b) => b.count - a.count);
  const top = sorted.slice(0, 6), rest = sorted.slice(6);
  const largest = top[0]?.count || 1;
  const others = rest.reduce((n, group) => n + group.count, 0);
  const stay = plan.mentions.length - total(plan, "rename");
  return h("section", {class: "story-reasons", "aria-live": "polite"},
    sectionLabel(index, "Why the rest are not renamed",
      number(stay) + " places stay as they are or wait for a person. Select a reason to list them."),
    h("ol", {class: "reason-list"}, top.map(group => h("li", {},
      h("a", {href: url("plan", {change: selectedChange, action: group.action, rule: group.rule})},
        h("span", {class: "reason-text"}, ruleReason(data, group.rule)),
        h("strong", {class: "status " + group.action}, verdict[group.action]),
        h("span", {class: "reason-bar", "aria-hidden": "true"},
          h("i", {class: group.action, style: "width: " + (100 * group.count / largest).toFixed(1) + "%"})),
        h("b", {}, number(group.count)))))),
    rest.length ? h("p", {class: "reason-more"}, "And " + number(others) + " more for " + rest.length + " other reasons. ",
      h("a", {href: url("plan", {change: selectedChange})}, "See all mentions →")) : null);
}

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
  // The graph cards hold a sentence or two. Long paragraphs, as in the Kubernetes docs, skip the graph.
  const source = linked && located(data, linked).source;
  const fits = linked && [...shown.map(m => located(data, m).passage), source]
    .every(passage => !passage || Array.from(passage.text).length <= 240);
  const selected = shown.find(m => m.id === ctx.params.sentence) || linked;
  const all = linkedPlan.mentions.length;
  const chips = termChips(data, change, Object.keys(plan.counts));
  const from = data.terms.find(t => t.concept_id === change.from_concept && t.lang === "en" && t.status === "deprecated");
  return [
    h("div", {class: "story-hero"},
      h("div", {class: "story-intro"},
        h("p", {class: "eyebrow"}, "One vocabulary change"),
        h("h1", {}, "Rename a term without breaking the docs"),
        h("p", {class: "lede"}, change.decided_by || "The team", " renamed ", from ? h("i", {}, from.text) : "a term", " to ",
          h("i", {}, change.to_term), " in the " + list(Object.keys(plan.counts).map(language)) + " docs. termline read every " +
          "sentence that uses the old name and decided whether to rename it, keep it, or ask a person. Each decision " +
          "follows links between the docs and the team's vocabulary.")),
      outcome(ctx),
      h("section", {class: "story-decision", "aria-label": "The change"},
        chips.length && h("ul", {class: "term-chips"}, chips),
        h("p", {}, "Recorded by ", change.decided_by, " · ", change.date))),
    ...(fits ? [h("article", {class: "story-example"},
      sectionLabel("01", "How termline decides one sentence", shown.length + " of the " + number(all) + " sentences that use the old term" +
        (source ? ", plus the " + language(source.lang) + " sentence the translations follow" : "") +
        ". Select one to see its verdict and the reason."),
      h("div", {class: "story-stage"}, graph(ctx, change, nodes, selected), inspector(ctx, selected)))] : []),
    reasons(ctx, fits ? "02" : "01"),
  ];
}
