// Construct DOM nodes with text children, including all content from the store.
export function h(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs)) {
    if (value == null || value === false) continue;
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value === true ? "" : value);
  }
  for (const child of children.flat(Infinity)) {
    if (child != null && child !== false) node.append(child);
  }
  return node;
}

export const actions = ["rename", "keep", "review", "unrelated"];
export const meanings = {
  rename: "Use the successor term",
  keep: "Preserve the wording",
  review: "Needs a human decision",
  unrelated: "Names a different concept",
};
const marks = {rename: "↗", keep: "=", review: "?", unrelated: "∅"};
export const number = n => new Intl.NumberFormat("en").format(n);
export const cap = s => s ? s[0].toUpperCase() + s.slice(1) : "";
const languages = new Intl.DisplayNames("en", {type: "language"});
export function language(code) {
  try { return languages.of(code) || code; } catch { return code || "Unknown language"; }
}

export function badge(action) {
  return h("span", {class: "badge " + action}, h("b", {"aria-hidden": "true"}, marks[action]), cap(action));
}

export function url(view, params = {}) {
  const q = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) if (value != null && value !== "") q.set(key, value);
  return "#" + view + (q.size ? "?" + q : "");
}

export function select(label, choices, value, onChange) {
  const input = h("select", {onchange: e => onChange(e.target.value)},
    choices.map(([id, text]) => h("option", {value: id}, text)));
  input.value = value;
  return h("label", {class: "field"}, h("span", {}, label), input);
}

export function searchBox(label, placeholder, value, onInput) {
  return h("label", {class: "field search-field"}, h("span", {}, label),
    h("input", {type: "search", placeholder, value, oninput: e => onInput(e.target.value)}));
}

export function heading(title, desc, control) {
  return h("div", {class: "page-heading"}, h("div", {}, h("h1", {}, title), h("p", {}, desc)), control);
}

export function empty(title, message) {
  return h("div", {class: "empty"}, h("strong", {}, title), h("p", {}, message));
}

export function table(headers, rows, cls = "") {
  return h("div", {class: "table-wrap"}, h("table", {class: cls},
    h("thead", {}, h("tr", {}, headers.map(x => h("th", {scope: "col"}, x)))),
    h("tbody", {}, rows)));
}

export function paginate(rows, page, size, changePage, draw) {
  const pages = Math.max(1, Math.ceil(rows.length / size));
  const active = Math.min(pages, Math.max(1, Number.parseInt(page, 10) || 1));
  const start = (active - 1) * size;
  const controls = h("div", {class: "pager"},
    h("span", {}, number(start + 1), "–", number(Math.min(start + size, rows.length)), " of ", number(rows.length)),
    h("div", {class: "button-row"}, h("button", {disabled: active === 1, onclick: () => changePage(active - 1)}, "Previous"),
      h("button", {disabled: active === pages, onclick: () => changePage(active + 1)}, "Next")));
  return [draw(rows.slice(start, start + size)), controls];
}

export function sourceIds(row) {
  return Array.isArray(row.source_ids) ? row.source_ids : row.source_id ? [row.source_id] : [];
}

export function sourceLinks(row) {
  const ids = sourceIds(row);
  return ids.length ? ids.map((id, i) => [i ? ", " : "", h("a", {href: url("vocabulary", {tab: "sources", id})}, id)]) : "—";
}

export function changeName(change) {
  if (change.from && change.to) return change.from + " → " + change.to;
  if (change.from_concept && change.to_term) return change.from_concept + " → " + change.to_term;
  return change.name || change.id.replace("=", " → ");
}

export function nodeIndex(graph) {
  const key = (label, id) => JSON.stringify([label, id]);
  const nodes = new Map(graph.nodes.map(n => [key(n.label, n.id), n]));
  function outgoing(node, rel) {
    if (!node) return [];
    return graph.edges.filter(e => e.from[0] === node.label && e.from[1] === node.id && e.rel === rel)
      .map(edge => ({edge, node: nodes.get(key(...edge.to))})).filter(x => x.node);
  }
  return {get: (label, id) => nodes.get(key(label, id)), outgoing,
    first: (node, rel) => outgoing(node, rel)[0]?.node};
}

export function exampleMention(plan, graphs) {
  const rows = plan?.mentions || [];
  // Prefer the bilingual example documented with the sample store.
  const example = rows.find(r => r.id === "m-6d2369ba901337a3118c");
  if (example && graphs[example.id]) return example;
  const available = rows.filter(r => graphs[r.id]);
  return available.find(r => r.action === "rename" && graphs[r.id].edges.some(e => e.rel === "TRANSLATION_OF"))
    || available.find(r => r.action === "rename") || available[0];
}

export function properties(record) {
  return h("dl", {class: "properties"}, Object.entries(record).map(([key, value]) => [
    h("dt", {}, key), h("dd", {}, key === "url" && typeof value === "string" ? sourceUrl(value)
      : value == null ? "—" : typeof value === "object" ? JSON.stringify(value) : String(value)),
  ]));
}

export function sourceUrl(value) {
  return /^https?:\/\//i.test(value || "") ? h("a", {href: value, target: "_blank", rel: "noopener noreferrer"}, value)
    : h("code", {}, value || "—");
}
