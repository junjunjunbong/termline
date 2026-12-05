import {changeName, decisionLabel, empty, h, language, nodeIndex, passageText, ruleReason, table, verdict} from "./ui.js";
import {linkControl} from "./plan.js";
import {linkTrial} from "./live_view.js";

function exampleCard(ctx, original, title) {
  const row = ctx.plan.mentions.find(m => m.id === original.id);
  if (!row) return h("section", {class: "panel story-card"}, h("h3", {}, title),
    h("p", {}, "No verdict returned for this mention."));
  const graph = nodeIndex(ctx.data.evidence[row.id]);
  const root = graph.get("Mention", row.id);
  const passage = graph.first(root, "IN");
  const sourceId = graph.outgoing(root, "DECIDED_BY")[0]?.edge.source_passage;
  const source = graph.get("Passage", sourceId);
  const before = h("p", {lang: row.lang}, passageText(passage, [[root.start, root.end]]));
  let wording = before;
  if (source) {
    const chars = Array.from(passage.text);
    const end = row.edit ? root.start + Array.from(row.edit.surface).length : root.end;
    const after = h("p", {lang: row.lang}, chars.slice(0, root.start).join(""),
      h("mark", {}, row.edit?.replacement || row.replacement), chars.slice(end).join(""));
    wording = h("div", {class: "story-wording"}, h("div", {}, h("small", {}, "Before"), before),
      row.action === "rename" && row.replacement && h("div", {}, h("small", {}, "After the rename"), after));
  }
  const card = h("a", {class: "panel story-card", href: "#mention=" + encodeURIComponent(row.id)},
    h(source ? "h2" : "h3", {}, title),
    h("strong", {class: "status " + row.action}, decisionLabel(row)),
    wording,
    source && h("div", {}, h("small", {}, language(source.lang) + " source"),
      h("p", {lang: source.lang}, passageText(source, row.source_highlights?.[source.id]))),
    !source && h("p", {class: "card-reason"}, ruleReason(ctx.data, row.rule)), h("span", {class: "inspect-link"}, "Open evidence →"));
  if (!source) return card;
  const trial = linkTrial(ctx, passage, source, wording);
  if (trial) {
    const removed = ctx.run.mode.link?.src === passage.id && ctx.run.mode.link.dst === source.id;
    trial.prepend(h("p", {}, removed ? "Restoring the link lets termline rename this sentence again." :
      ctx.withheld ? "Try removing just this link to see the effect on this sentence." : "Removing the link sends this sentence to a person."));
  }
  return h("article", {class: "panel story-example"}, card, trial);
}

export function story(ctx) {
  const {data, linkedPlan, plan} = ctx;
  const change = data.changes.find(c => c.id === ctx.selectedChange);
  if (!plan || !change) return [empty("No recorded rename", "Choose a dataset with a recorded change.")];
  const rows = linkedPlan.mentions.filter(m => data.evidence[m.id]);
  const translated = rows.filter(m => m.action === "rename" && data.evidence[m.id].edges.some(e =>
    e.rel === "DECIDED_BY" && e.from[1] === m.id && e.local_action === "review"));
  const linked = translated.find(m => m.lang === "ko") || translated[0];
  const literal = rows.find(m => m.action === "keep" && data.rules.some(r => r.id === m.rule && r.kind === "flag"))
    || rows.find(m => m.action === "keep");
  const review = rows.find(m => m.action === "review");
  const actions = ["rename", "keep", "review"];
  const counts = Object.entries(plan.counts).map(([lang, totals]) => h("tr", {},
    h("th", {scope: "row"}, language(lang)), actions.map(action => {
      const before = linkedPlan.counts[lang][action];
      return h("td", {}, totals[action] !== before ? before + " → " + totals[action] : totals[action]);
    })));
  return [
    h("div", {class: "page-heading"}, h("h1", {}, "One rename, end to end")),
    ...(linked ? [exampleCard(ctx, linked, "A sentence from the " + language(linked.lang) + " handbook")] : []),
    h("section", {class: "feature story-decision"}, h("h2", {}, changeName(change, data)),
      h("p", {}, "Recorded by ", change.decided_by, " · ", change.date)),
    linkControl(ctx),
    h("section", {class: "panel breakdown", "aria-live": "polite"}, h("h2", {}, "By language"),
      table(["Language", ...actions.map(a => verdict[a])], counts, "numbers")),
    h("div", {class: "story-cards"}, [[literal, "A protected literal"],
      [review, "A passage for review"]].filter(([m]) => m).map(([m, title]) => exampleCard(ctx, m, title))),
  ];
}
