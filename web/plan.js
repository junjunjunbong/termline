import {actions, appliedEdit, badge, cap, changeName, documentLocation, empty, gloss, h, heading, language, localDecision,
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

function metrics(plan) {
  return h("section", {class: "metrics", "aria-label": "Mentions by action"}, actions.map(action => {
    const total = Object.values(plan.counts).reduce((n, counts) => n + (counts[action] || 0), 0);
    return h("div", {class: "metric"}, badge(action), h("strong", {}, number(total)), h("small", {}, verdict[action]));
  }));
}

function overview(ctx) {
  const {plan, selectedChange, data, example} = ctx;
  const languages = Object.entries(plan.counts).map(([lang, counts]) => h("tr", {},
    h("th", {scope: "row"}, language(lang)), actions.map(action => h("td", {}, number(counts[action] || 0)))));
  const counts = h("section", {class: "panel breakdown"}, h("h2", {}, "By language"),
    table(["Language", ...actions.map(cap)], languages, "numbers"));
  if (!example) return counts;
  const location = documentLocation(data, example.path, example.line);
  const {surface, replacement} = appliedEdit(example);
  return h("div", {class: "overview"}, counts, h("section", {class: "feature"},
    h("div", {class: "feature-label"}, h("span", {class: "graph-symbol", "aria-hidden": "true"}, "⑂"), "Evidence preview"),
    h("h2", {}, surface, replacement ? [" → ", replacement] : null),
    gloss(data, example.lang, surface, replacement),
    h("p", {}, language(example.lang), " · ", ruleReason(data, example.rule)),
    typeof location !== "string" && h("small", {class: "feature-source"}, location),
    h("a", {class: "feature-link", href: url("evidence", {change: selectedChange, id: example.id})},
      "Inspect decision ", h("span", {"aria-hidden": "true"}, "→"))));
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
    select("Action", [["", "All actions"], ...actions.map(a => [a, cap(a)])], params.action || "", v => field("action", v)),
    select("Rule", [["", "All rules"], ...ruleNames.map((r, i) => [r, ruleLabel(r, i)])], params.rule || "", v => field("rule", v)),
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
      ["Mention / document", "Language", "Action", "Rule", "Suggested term", ""], group.map(r => {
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
    h("i", {}, change.to_term), change.date ? " on " + change.date : "", ". Each row below is one mention in the " + list +
    " documents and what termline does with it. Inspect decision follows one example to its evidence."]
    : "See how a vocabulary change affects documents in each language.";
  return [heading("Change plan", intro,
    choices.length ? select("Change", choices, selectedChange, change => { location.hash = url("plan", {change}); }) : null),
    ...(plan ? [linkControl(ctx), metrics(plan), overview(ctx), mentions(ctx)] : [empty("No change plans", "The snapshot contains no planned changes.")])];
}
