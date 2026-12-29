import {engine, engineVersion} from "./live.js";
import {decisionLabel, gloss, h, language, localDecision, number, ruleReason, shellArg} from "./ui.js";

const verdictFields = ["action", "rule", "concept", "replacement"];

export function computedPlans(data, result, mode) {
  const plans = new Map();
  for (const saved of Object.values(data.plans)) {
    const rows = new Map(result.verdicts.filter(r => r.change === saved.change).map(r => [r.id, r]));
    const differences = [];
    const counts = Object.fromEntries(Object.entries(saved.counts).map(([lang, actions]) =>
      [lang, Object.fromEntries(Object.keys(actions).map(a => [a, 0]))]));
    const mentions = [];
    for (const linked of saved.mentions) {
      const row = mode.all || mode.link ? localDecision(linked, data.evidence[linked.id], mode.link) : linked;
      const live = rows.get(row.id);
      if (live) {
        rows.delete(row.id);
        counts[row.lang][live.action]++;
        const mention = {...row, ...live};
        if (live.action !== "rename" || live.replacement !== row.replacement) delete mention.edit;
        mentions.push(mention);
      }
      if (!live || verdictFields.some(key => live[key] !== row[key])) differences.push({saved: row, live});
    }
    for (const live of rows.values()) differences.push({live});
    plans.set(saved.change, {plan: {...saved, counts, mentions}, differences});
  }
  return plans;
}

const count = (n, noun) => number(n) + " " + noun + (n === 1 ? "" : "s");

function traceDisclosure(trace) {
  const details = h("details", {class: "live-trace"}, h("summary", {}, "Resolution steps and returned rows"));
  details.addEventListener("toggle", () => {
    if (!details.open || details.childElementCount > 1) return;
    for (const {title, logic, params, rows, stats} of trace) {
      const writes = [];
      if (stats.links_removed) writes.push(count(stats.links_removed, "translation link") + " removed");
      if (stats.decisions_updated) writes.push(count(stats.decisions_updated, "decision") + " updated");
      if (stats.suggestions_removed) writes.push(count(stats.suggestions_removed, "suggestion") + " removed");
      if (stats.suggestions_added) writes.push(count(stats.suggestions_added, "suggestion") + " added");
      details.append(h("p", {class: "trace-step"}, h("strong", {}, title)), h("pre", {}, h("code", {}, logic)));
      if (params) details.append(h("pre", {}, JSON.stringify(params)));
      details.append(h("p", {}, [count(rows.length, "row") + " returned", ...writes].join(" · ")));
      if (rows.length) details.append(h("pre", {tabindex: "0"}, rows.map(row => JSON.stringify(row)).join("\n")));
    }
  });
  return details;
}

export function liveReport(ctx) {
  const {run, plan, linkedPlan, data} = ctx;
  if (!run.message && !run.result) return null;
  const block = h("section", {class: "live-report"});
  if (!run.result) {
    block.append(h("p", {role: "status", class: "live-status"}, run.message));
    return block;
  }
  const {differences} = run.plans.get(plan.change);
  const setting = run.mode.all ? "without translation links" : run.mode.link ? "with one translation link removed" : "with translation links";
  const reference = run.mode.all ? "the saved run without links" : run.mode.link ? "the saved verdicts for this link setting" : "the saved run with links";
  function automaticRenames(mentions) {
    const totals = new Map();
    for (const row of mentions) {
      if (row.action === "rename" && row.rule !== "human/rename") totals.set(row.lang, (totals.get(row.lang) || 0) + 1);
    }
    return totals;
  }
  const before = automaticRenames(linkedPlan.mentions);
  const after = automaticRenames(plan.mentions);
  const changes = [];
  for (const lang of Object.keys(linkedPlan.counts)) {
    const from = before.get(lang) || 0, to = after.get(lang) || 0;
    if (from !== to) changes.push(language(lang) + " " + number(from) + " → " + number(to));
  }
  const summary = changes.length ? new Intl.ListFormat("en").format(changes) + " automatic renames" :
    count([...after.values()].reduce((sum, n) => sum + n, 0), "automatic rename");
  block.append(h("p", {class: "live-status", role: "status"},
    "Computed in your browser by termline JS engine · " + setting + " · " + summary + " · " +
    (differences.length ? number(differences.length) + (differences.length === 1 ? " mention differs" : " mentions differ") +
      " from " + reference : "matches " + reference)));
  if (differences.length) {
    const description = row => row ? [decisionLabel(row), row.replacement, row.concept,
      ruleReason(data, row.rule)].filter(Boolean).join(" · ") : "No verdict returned";
    block.append(h("ul", {class: "live-differences"}, differences.map(({saved, live}) =>
      h("li", {}, h("a", {href: "#mention=" + encodeURIComponent((saved || live).id)},
        saved ? language(saved.lang) + " · " + saved.path + ", line " + saved.line : "Additional mention"),
      h("p", {}, "Saved · " + description(saved)), h("p", {}, "Computed · " + description(live))))));
  }
  block.append(traceDisclosure(run.result.trace));
  return block;
}

function sameLink(a, b) {
  return a?.src === b.src && a?.dst === b.dst;
}

export function linkTrial(ctx, passage, source, comparisonTarget) {
  const graph = ctx.data.translation_run;
  if (!graph || !ctx.plan.translation_comparison || !source) return null;
  const link = {src: passage.id, dst: source.id};
  if (ctx.withheld) return h("section", {class: "link-trial"}, h("p", {},
    "All translation links are withheld, so this sentence has no link to remove. " +
    "Turn off Withhold translation links on All mentions to try this link alone."));
  const removed = sameLink(ctx.run?.mode.link, link);
  const active = sameLink(ctx.run?.mode.trial, link);
  const section = h("section", {class: "link-trial", "aria-label": "Try this translation link"},
    h("button", {class: "trial-button", onclick: () =>
      ctx.rerun({trial: link, link: removed ? undefined : link})},
    removed ? "Restore the link" : "Remove this link and rerun"));
  if (!active || !ctx.run.result || comparisonTarget === false) return section;

  const ids = new Set(graph.edges.IN.filter(edge => edge.dst === passage.id).map(edge => edge.src));
  const saved = new Map(ctx.linkedPlan.mentions.map(m => [m.id, m]));
  const computed = new Map(ctx.run.result.verdicts.filter(row => row.change === ctx.plan.change || !row.change)
    .map(row => [row.id, row]));
  // Only this change's terms: other vocabulary in the passage does not depend on the link.
  const terms = graph.nodes.Mention.filter(m => ids.has(m.id) && saved.has(m.id))
    .sort((a, b) => a.start - b.start);
  function column(title, getRow) {
    const text = Array.from(passage.text);
    const preview = [];
    let cursor = 0;
    for (const m of terms) {
      const row = getRow(m.id);
      if (m.start < cursor || text.slice(m.start, m.end).join("") !== m.surface) continue;
      const original = saved.get(m.id);
      const edit = row?.action === "rename" && row.replacement === original?.replacement && original?.edit;
      const end = edit ? m.start + Array.from(edit.surface).length : m.end;
      const wording = row?.action === "rename" ? edit?.replacement || row.replacement : null;
      preview.push(text.slice(cursor, m.start).join(""), h("mark", {}, wording || m.surface));
      cursor = end;
    }
    preview.push(text.slice(cursor).join(""));
    return h("div", {}, h("h3", {}, title), h("p", {class: "trial-passage", lang: passage.lang}, preview), terms.map(m => {
      const row = getRow(m.id);
      return h("p", {}, h("strong", {lang: passage.lang}, m.surface),
        row?.replacement && row.action === "rename" && h("span", {lang: passage.lang}, " → " + row.replacement),
        gloss(ctx.data, passage.lang, m.surface, row?.action === "rename" && row.replacement),
        h("span", {class: "trial-verdict"}, row ? decisionLabel(row) : "No verdict returned"));
    }));
  }
  const comparison = h("div", {class: "trial-comparison"},
    column("Saved plan · with the link", id => saved.get(id)),
    column("Computed now · " + (removed ? "without the link" : "with the link"), id => computed.get(id)));
  if (comparisonTarget) comparisonTarget.replaceChildren(comparison);
  else section.append(comparison);
  return section;
}

export function provenance({meta}, change) {
  return h("details", {class: "panel provenance"}, h("summary", {}, "Source store and terminal command"),
    h("dl", {}, h("dt", {}, "Store"), h("dd", {}, h("code", {}, meta.store)),
      h("dt", {}, "SHA-256"), h("dd", {}, h("code", {}, meta.store_sha256)),
      h("dt", {}, "Engine version"), h("dd", {}, engine + " " + engineVersion)),
    h("p", {}, "Repeat the plan with translation links withheld from the repository root."),
    /^examples\/quickstart\/quickstart\.\w+$/.test(meta.store) &&
      h("p", {}, "On a fresh checkout, first run ", h("code", {}, "uv run termline build --project examples/quickstart"), "."),
    h("pre", {}, h("code", {}, "uv run termline plan --store " + shellArg(meta.store) +
      " --change " + shellArg(change) + " --without translation-links")));
}
