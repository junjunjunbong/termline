import {actions, badge, cap, empty, h, heading, language, number, paginate, searchBox,
  select, sourceLinks, sourceUrl, table, url} from "./ui.js";

const statusOrder = ["preferred", "allowed", "deprecated", "forbidden"];
const statusTag = s => h("span", {class: "status " + (s || "")}, cap(s || "Unspecified"));
const sections = ["concepts", "terms", "rules", "sources", "proposals"];

function termTable(terms, data, includeConcept) {
  return table(["Term", "Language", "Status", ...(includeConcept ? ["Concept"] : []), "Source"], terms.map(t => {
    const concept = includeConcept && data.concepts.find(c => c.id === t.concept_id);
    return h("tr", {}, h("td", {}, h("strong", {lang: t.lang}, t.text), t.note && h("small", {class: "hint"}, t.note)),
      h("td", {}, language(t.lang)), h("td", {}, statusTag(t.status)),
      includeConcept && h("td", {}, concept ? h("a", {href: url("vocabulary", {id: concept.id})}, concept.name) : "—"),
      h("td", {}, sourceLinks(t)));
  }));
}

function concepts({data, plan, params, replace}) {
  if (!data.concepts.length) return empty("No concepts", "This snapshot has no registered concepts.");
  const attached = new Map(data.concepts.map(c => [c.id, []]));
  for (const t of data.terms) attached.get(t.concept_id)?.push(t);
  const ordered = [...data.concepts].sort((a, b) =>
    attached.get(b.id).length - attached.get(a.id).length || a.name.localeCompare(b.name));
  const matches = h("div", {class: "concept-list", "aria-label": "Matching concepts"});
  const detail = h("section", {class: "panel concept-detail"});
  function show(c) {
    const terms = [...attached.get(c.id)].sort((a, b) => a.lang.localeCompare(b.lang)
      || statusOrder.indexOf(a.status) - statusOrder.indexOf(b.status) || a.text.localeCompare(b.text));
    const applicable = data.rules.filter(rule => rule.concept_id === c.id).map(r => r.id);
    const uniqueName = data.concepts.filter(other => other.name === c.name).length === 1;
    const observed = new Set((plan?.mentions || []).filter(m => m.concept === c.id || (uniqueName && m.concept === c.name))
      .map(m => m.rule));
    function ruleLinks(title, ids) {
      return ids.length ? [h("h3", {}, title), h("div", {class: "button-row"}, ids.map(id =>
        h("a", {class: "rule-link", href: url("vocabulary", {tab: "rules", id})}, id)))] : [];
    }
    detail.replaceChildren(h("div", {class: "detail-title"}, h("h2", {}, c.name), c.status && statusTag(c.status)),
      h("p", {class: "definition"}, c.definition || c.description || "No definition recorded."),
      h("h3", {}, "Terms by language"),
      terms.length ? termTable(terms, data, false) : empty("No linked terms", "This concept has no term assigned in the snapshot."),
      ...ruleLinks("Vocabulary rules", applicable),
      ...ruleLinks("Rules used in the selected plan", [...observed].sort()));
  }
  function update() {
    const q = (params.q || "").toLowerCase();
    const options = ordered.filter(c => [c.id, c.name, c.definition || c.description,
      ...attached.get(c.id).map(t => t.text)].some(s => s?.toLowerCase().includes(q)));
    const selected = options.find(c => c.id === params.id) || options[0];
    if (!selected) {
      matches.replaceChildren();
      detail.replaceChildren(empty("No matching concepts", "Try a concept name or one of its terms."));
      return;
    }
    matches.replaceChildren(...options.map(c => h("button", {
      class: "concept-button", "aria-pressed": String(c.id === selected.id),
      onclick: () => { replace({id: c.id}); update(); matches.querySelector('[aria-pressed="true"]').focus(); },
    }, c.name, h("span", {class: "mono"}, number(attached.get(c.id).length)))));
    show(selected);
  }
  update();
  return h("div", {class: "concepts-grid"}, h("aside", {class: "panel concept-picker"},
    searchBox("Find a concept", "Search concepts or terms…", params.q || "", v => { replace({q: v, id: ""}); update(); }),
    matches), detail);
}

function terms({data, params, replace}) {
  const list = h("div");
  const languageCodes = [...new Set(data.terms.map(t => t.lang))].sort();
  const change = (key, v) => { replace({[key]: v, page: ""}); update(); };
  const sorted = [...data.terms].sort((a, b) => a.text.localeCompare(b.text));
  function update() {
    const q = (params.q || "").toLowerCase();
    const rows = sorted.filter(t => t.text.toLowerCase().includes(q)
      && (!params.lang || t.lang === params.lang) && (!params.status || t.status === params.status));
    list.replaceChildren(...(rows.length ? paginate(rows, params.page, 20,
      n => { replace({page: n}); update(); }, group => termTable(group, data, true))
      : [empty("No matching terms", "Try a different spelling, language or status.")]));
  }
  update();
  return h("section", {class: "panel list-panel"}, h("div", {class: "filters terms-filters"},
    searchBox("Term", "Search terms…", params.q || "", v => change("q", v)),
    select("Language", [["", "All languages"], ...languageCodes.map(l => [l, language(l)])],
      params.lang || "", v => change("lang", v)),
    select("Status", [["", "All statuses"], ...statusOrder.map(s => [s, cap(s)])],
      params.status || "", v => change("status", v))), list);
}

function rules({data, params, replace}) {
  const list = h("div", {class: "rule-list"});
  function update() {
    const q = (params.q || "").toLowerCase();
    const rows = data.rules.filter(r => (!params.action || r.action === params.action)
      && [r.id, r.kind, r.rationale].some(s => s?.toLowerCase().includes(q)))
      .sort((a, b) => Number(b.id === params.id) - Number(a.id === params.id));
    list.replaceChildren(...(rows.length ? rows.map(r => h("details", {class: "rule", open: r.id === params.id},
      h("summary", {}, badge(r.action), h("strong", {}, r.id), h("span", {class: "rule-hint"}, r.rationale)),
      h("dl", {class: "properties"}, h("dt", {}, "Kind"), h("dd", {}, r.kind || "—"),
        h("dt", {}, "Pattern"), h("dd", {}, h("code", {}, r.pattern || "—")),
        h("dt", {}, "Sources"), h("dd", {}, sourceLinks(r)),
        h("dt", {}, "Rationale"), h("dd", {}, r.rationale || "—"))))
      : [empty("No matching rules", "Try another action or rule name.")]));
  }
  update();
  return h("section", {class: "panel"}, h("div", {class: "filters rule-filters"},
    searchBox("Rule", "Search rules…", params.q || "", v => { replace({q: v}); update(); }),
    select("Action", [["", "All actions"], ...actions.map(a => [a, cap(a)])], params.action || "",
      v => { replace({action: v}); update(); })), list);
}

function sources({data, params}) {
  const sorted = [...data.sources].sort((a, b) => Number(b.id === params.id) - Number(a.id === params.id));
  return sorted.length ? h("div", {class: "source-list"}, sorted.map(s => h("article",
    {class: "panel source" + (s.id === params.id ? " selected" : "")},
    h("div", {class: "detail-title"}, h("h2", {}, s.id), s.license && h("span", {class: "status"}, s.license)),
    h("p", {}, sourceUrl(s.url)), h("small", {class: "mono"}, s.rev || "Revision unspecified"))))
    : empty("No sources", "This snapshot has no source records.");
}

function proposals({data}) {
  const pending = data.proposals.filter(p => p.status === "pending");
  const others = data.proposals.filter(p => p.status !== "pending");
  const records = rows => rows.map(p => h("details", {class: "rule"},
    h("summary", {}, h("strong", {}, p.text || p.id), statusTag(p.status)),
    h("p", {}, p.definition), h("small", {}, [p.proposed_by, p.lang, p.id].filter(Boolean).join(" · ")),
    p.similar?.length ? table(["Candidate concept", "Similarity"], p.similar.map(c =>
      h("tr", {}, h("td", {}, h("a", {href: url("vocabulary", {id: c.concept_id})}, c.concept)),
        h("td", {}, c.score.toFixed(3))))) : null));
  return h("section", {class: "panel"},
    pending.length ? [h("h2", {class: "section-head"}, "Proposal queue"), records(pending)] :
      empty("The proposal queue is empty", "Agents can propose new terms for a vocabulary owner to review."),
    others.length ? h("details", {class: "rule"}, h("summary", {}, "Other proposals"), records(others)) : null);
}

export function vocabulary(ctx) {
  const tab = sections.includes(ctx.params.tab) ? ctx.params.tab : "concepts";
  const render = {concepts, terms, sources, rules, proposals};
  return [heading("Vocabulary", "Look up an agreed term, its rules and the sources behind it."),
    h("nav", {class: "subnav", "aria-label": "Vocabulary sections"}, sections.map(id =>
      h("a", {"aria-current": tab === id ? "page" : null, href: url("vocabulary", {tab: id})},
        cap(id), h("span", {}, number(ctx.data[id].length))))), render[tab](ctx)];
}
