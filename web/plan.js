import {actions, appliedEdit, badge, changeName, documentLocation, empty, gloss, h, heading, language, localDecision,
  number, paginate, ruleReason, searchBox, select, table, url, verdict} from "./ui.js";

export function withoutLinks(plan, graphs) {
  const counts = Object.fromEntries(Object.keys(plan.counts).map(lang =>
    [lang, Object.fromEntries(actions.map(action => [action, 0]))]));
  const mentions = plan.mentions.map(row => {
    const local = localDecision(row, graphs[row.id]);
    counts[row.lang][local.action]++;
    return local;
  });
  return {...plan, counts, mentions};
}

export function linkControl({plan, withheld, toggleLinks, run}) {
  const available = plan.translation_comparison;
  return h("div", {class: "link-control"},
    h("label", {}, h("input", {id: "withhold", type: "checkbox", role: "switch", checked: withheld,
      disabled: !available || run.busy, onchange: event => toggleLinks(event.target.checked)}), " Withhold translation links"),
    h("small", {}, available ? "Relate recomputes the verdicts without any translation link. Nothing is recorded or changed on disk."
      : "Export this project again to compare the two plans."));
}

const total = (plan, action) => Object.values(plan.counts).reduce((n, counts) => n + (counts[action] || 0), 0);
const shift = (before, now) => before === now ? number(now) : number(before) + " → " + number(now);

// Verdicts that occur in this plan; a verdict nobody got is left out.
function shown(ctx) {
  return actions.filter(action => total(ctx.linkedPlan || ctx.plan, action) || total(ctx.plan, action));
}

function metrics(ctx) {
  const {plan, linkedPlan = plan} = ctx;
  return h("section", {class: "metrics", "aria-label": "Mentions by verdict"}, shown(ctx).map(action =>
    h("div", {class: "metric"}, badge(action), h("strong", {}, shift(total(linkedPlan, action), total(plan, action))))));
}

function byLanguage(ctx) {
  const {plan, linkedPlan = plan} = ctx;
  const columns = shown(ctx);
  const languages = Object.entries(plan.counts).map(([lang, counts]) => h("tr", {},
    h("th", {scope: "row"}, language(lang)),
    columns.map(action => h("td", {}, shift(linkedPlan.counts[lang]?.[action] || 0, counts[action] || 0)))));
  return h("section", {class: "panel breakdown"}, h("h2", {}, "By language"),
    table(["Language", ...columns.map(action => verdict[action])], languages, "numbers"));
}

function mentions(ctx) {
  const {params, plan, selectedChange, replace, data} = ctx;
  const languageCodes = Object.keys(plan.counts);
  const ruleNames = [...new Set(plan.mentions.map(m => m.rule))].sort();
  // Two rules can share a rationale; name the rule too so the choices stay distinct.
  const reasons = ruleNames.map(r => ruleReason(data, r));
  const ruleLabel = (r, i) => reasons.indexOf(reasons[i]) !== reasons.lastIndexOf(reasons[i]) ? reasons[i] + " (" + r + ")" : reasons[i];
  const results = h("div");
  const count = h("span", {class: "count", role: "status"});
  const field = (name, value) => { replace({[name]: value, page: ""}); update(); };
  const reset = h("button", {class: "text-button", onclick: () => {
    replace({lang: "", action: "", rule: "", path: "", page: ""});
    form.querySelectorAll("input,select").forEach(input => { input.value = ""; });
    update();
  }}, "Clear filters");
  const form = h("div", {class: "filters"},
    select("Language", [["", "All languages"], ...languageCodes.map(l => [l, language(l)])], params.lang || "", v => field("lang", v)),
    select("Verdict", [["", "All verdicts"], ...actions.map(a => [a, verdict[a]])], params.action || "", v => field("action", v)),
    select("Reason", [["", "All reasons"], ...ruleNames.map((r, i) => [r, ruleLabel(r, i)])], params.rule || "", v => field("rule", v)),
    searchBox("Document path", "Search paths…", params.path || "", v => field("path", v)));
  function update() {
    const path = (params.path || "").trim().toLowerCase();
    const rows = plan.mentions.filter(r => (!params.lang || r.lang === params.lang)
      && (!params.action || r.action === params.action) && (!params.rule || r.rule === params.rule)
      && (!path || r.path.toLowerCase().includes(path)));
    count.textContent = number(rows.length) + " matched";
    reset.hidden = !(params.lang || params.action || params.rule || params.path);
    if (!rows.length) {
      results.replaceChildren(empty("No matching mentions", "Clear a filter or try another document path."));
      return;
    }
    const page = n => { replace({page: n}); update(); form.scrollIntoView({block: "nearest"}); };
    results.replaceChildren(...paginate(rows, params.page, 15, page, group => table(
      ["Mention / document", "Language", "Verdict", "Reason", "Suggested term", ""], group.map(r => {
        const href = url("evidence", {change: selectedChange, id: r.id});
        const {surface, replacement} = appliedEdit(r);
        return h("tr", {}, h("td", {class: "mention-cell"}, h("a", {href, class: "mention-name"}, surface),
          gloss(data, r.lang, surface, replacement), h("small", {class: "path"}, documentLocation(data, r.path, r.line, r.col))),
        h("td", {}, language(r.lang)), h("td", {}, badge(r.action)), h("td", {}, ruleReason(data, r.rule)),
        h("td", {}, replacement || "—"), h("td", {}, h("a", {href, class: "inspect-link",
          "aria-label": (data.evidence[r.id] ? "Inspect evidence for " : "Inspect plan entry for ") + r.path + ":" + r.line + ":" + r.col},
          data.evidence[r.id] ? "Evidence →" : "Plan entry →")));
      }), "mention-table")));
  }
  update();
  return h("section", {class: "panel list-panel"}, h("div", {class: "section-head"},
    h("h2", {}, "Mentions ", count), reset), form, results);
}

export function changePlan(ctx) {
  const {data, selectedChange, plan} = ctx;
  const choices = Object.keys(data.plans).map(id => [id, changeName(data.changes.find(c => c.id === id) || {id}, data)]);
  const change = data.changes.find(c => c.id === selectedChange);
  const from = change && data.terms.find(t => t.concept_id === change.from_concept && t.lang === "en" && t.status === "deprecated");
  const langs = plan ? Object.keys(plan.counts).map(language) : [];
  const list = langs.length > 1 ? langs.slice(0, -1).join(", ") + " and " + langs.at(-1) : langs[0];
  const intro = from && change.to_term && list ? [change.decided_by || "The team", " renamed ", h("i", {}, from.text), " to ",
    h("i", {}, change.to_term), change.date ? " on " + change.date : "", ". Each row below is one place in the " + list +
    " docs that uses the old name, with termline's verdict and the reason. Filter the rows, or open the evidence for any of them."]
    : "See how a vocabulary change affects documents in each language.";
  return [heading("All mentions", intro,
    choices.length ? select("Change", choices, selectedChange, change => { location.hash = url("plan", {change}); }) : null),
    ...(plan ? [linkControl(ctx), metrics(ctx), byLanguage(ctx), mentions(ctx)] : [empty("No change plans", "The snapshot contains no planned changes.")])];
}
