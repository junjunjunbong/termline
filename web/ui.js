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
export const verdict = {rename: "Renamed automatically", keep: "Kept", review: "Needs a person", unrelated: "Kept for a different meaning"};
export function decisionLabel(row) {
  return row.rule === "human/rename" ? "Renamed by a reviewer" : verdict[row.action];
}
export function appliedEdit(row) {
  const edit = row.action === "rename" && typeof row.edit?.replacement === "string" && row.edit.replacement.trim()
    ? row.edit : null;
  const surface = edit && typeof edit.surface === "string" && edit.surface.trim() ? edit.surface : row.surface;
  return {surface, replacement: edit ? edit.replacement : row.replacement};
}
export function ruleReason(data, rule) {
  if (rule.startsWith("human/")) return "A reviewer chose this wording.";
  return data.rules.find(r => r.id === rule)?.rationale || "The project vocabulary sets this wording.";
}
export function localDecision(row, graph, removedLink) {
  const edge = graph?.edges.find(e => e.rel === "DECIDED_BY" && e.from[1] === row.id);
  if (!edge?.local_rule) return row;
  if (removedLink && (edge.translated_passage !== removedLink.src || edge.source_passage !== removedLink.dst)) return row;
  if (row.rule.startsWith("human/")) return {...row, concept: edge.local_concept};
  return {...row, action: edge.local_action, rule: edge.local_rule, concept: edge.local_concept,
    replacement: edge.local_replacement ?? null};
}
export const meanings = {
  rename: "Use the successor term",
  keep: "Preserve the wording",
  review: "Needs a human decision",
  unrelated: "Names a different concept",
};
const marks = {rename: "↗", keep: "=", review: "?", unrelated: "∅"};
export const number = n => new Intl.NumberFormat("en").format(n);
export const cap = s => s ? s[0].toUpperCase() + s.slice(1) : "";
export function shellArg(s) {
  return /^[\w./-]+$/.test(s) ? s : "'" + s.replaceAll("'", "'\\''") + "'";
}
const languages = new Intl.DisplayNames("en", {type: "language"});
export function language(code) {
  try { return languages.of(code) || code; } catch { return code || "Unknown language"; }
}

export function badge(action) {
  return h("span", {class: "badge " + action}, h("b", {"aria-hidden": "true"}, marks[action]), verdict[action] || cap(action));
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

export function changeName(change, data) {
  const mention = data.plans[change.id]?.mentions.find(m => data.evidence[m.id]);
  const graph = mention && nodeIndex(data.evidence[mention.id]);
  const decision = graph?.get("Change", change.id);
  const adopted = graph?.first(decision, "ADOPTS");
  const target = adopted?.text || change.to_term || change.to;
  let retired = graph?.outgoing(decision, "RETIRES").map(link => link.node) || [];
  const former = change.from_term || change.from;
  const terms = data.terms.filter(t => t.concept_id === change.from_concept);
  if (!retired.length) {
    // A plan without mentions has no evidence graph. Compact changes retire the deprecated terms.
    retired = former ? [{text: former, lang: change.lang}] : terms.filter(t => t.status === "deprecated");
  }
  const source = change.lang || adopted?.lang || terms.find(t => t.text === target)?.lang;
  const spellings = [...new Set([...retired.filter(t => t.lang === source), ...retired.filter(t => t.lang !== source)]
    .map(t => t.text))];
  if (spellings.length && target) {
    const [first, ...others] = spellings;
    return first + " → " + target + (others.length ? " (also retires " + others.join(", ") + ")" : "");
  }
  return change.name || (change.id.includes("=") ? change.id.replace("=", " → ") : target ? "Rename to " + target : "Rename");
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

// Keep offsets in the original passage until both formatting and highlights have been applied.
export function passageText(passage, spans = []) {
  const chars = Array.from(passage.text);
  function highlighted(from, to, code = false) {
    function slice(start, end) {
      const value = chars.slice(start, end).join("");
      return code ? value.replace(/\r\n?|\n/g, " ") : value;
    }
    const parts = [];
    let cursor = from;
    for (const [start, end] of spans) {
      if (start < 0 || end > chars.length) continue;
      const lo = Math.max(cursor, start), hi = Math.min(to, end);
      if (lo >= hi) continue;
      parts.push(slice(cursor, lo), h("mark", {}, slice(lo, hi)));
      cursor = hi;
    }
    return [...parts, slice(cursor, to)];
  }
  if (["code", "frontmatter", "asset"].includes(passage.kind)) return highlighted(0, chars.length);

  // Markdown closes a code span with the next backtick run of the same length.
  const runs = [], nextRun = new Map();
  for (let i = chars.length - 1; i >= 0; i--) {
    if (chars[i] !== "`") continue;
    const end = i + 1;
    while (i > 0 && chars[i - 1] === "`") i--;
    let escape = i;
    while (escape > 0 && chars[escape - 1] === "\\") escape--;
    const start = i + (i - escape) % 2;
    const close = nextRun.get(end - start);
    if (close) runs.push({start, end, close});
    nextRun.set(end - i, {start: i, end});
  }
  const parts = [];
  let cursor = 0;
  for (const {start, end, close} of runs.reverse()) {
    if (start < cursor) continue;
    let lo = end, hi = close.start;
    const raw = chars.slice(lo, hi).join("");
    if (/^[ \r\n]/.test(raw) && /[ \r\n]$/.test(raw) && /[^ \r\n]/.test(raw)) {
      lo += raw.startsWith("\r\n") ? 2 : 1;
      hi -= raw.endsWith("\r\n") ? 2 : 1;
    }
    parts.push(...highlighted(cursor, start), h("code", {}, highlighted(lo, hi, true)));
    cursor = close.end;
  }
  return [...parts, ...highlighted(cursor, chars.length)];
}

export function properties(record, spans) {
  return h("dl", {class: "properties"}, Object.entries(record).map(([key, value]) => [
    h("dt", {}, key), h("dd", {}, key === "url" && typeof value === "string" ? sourceUrl(value)
      : key === "text" && record.label === "Passage" ? passageText(record, spans)
      : value == null ? "—" : typeof value === "object" ? JSON.stringify(value) : String(value)),
  ]));
}

export function sourceUrl(value) {
  return /^https?:\/\//i.test(value || "") ? h("a", {href: value, target: "_blank", rel: "noopener noreferrer"}, value)
    : h("code", {}, value || "—");
}

export function documentLocation(data, path, line, col) {
  const label = [path, line, col].filter(x => x != null).join(":");
  const rev = data.meta.rev;
  const repo = "https://github.com/kubernetes/website";
  if (!Number.isSafeInteger(line) || line < 1 || !path?.startsWith("content/") ||
      path.split("/").some(part => !part || part === "." || part === "..") ||
      !/^[a-f0-9]{40}$/.test(rev) || !data.sources.some(s => s.url === repo + "/tree/" + rev)) return label;
  const href = repo + "/blob/" + rev + "/" + path.split("/").map(encodeURIComponent).join("/") + "#L" + line;
  return h("a", {class: "upstream", href, target: "_blank", rel: "noopener noreferrer",
    title: "Open this line in the Kubernetes source"}, label);
}

// The English term for the same concept and status, so readers without the other language can follow along.
// A Korean particle can follow the term (마스터와), so the longest term that starts the text also counts.
export function englishTerm(data, lang, text) {
  if (lang === "en" || !text) return null;
  const term = data.terms.find(t => t.lang === lang && t.text === text) || data.terms
    .filter(t => t.lang === lang && t.text && text.startsWith(t.text)).sort((a, b) => b.text.length - a.text.length)[0];
  if (!term) return null;
  const english = data.terms.filter(t => t.lang === "en" && t.concept_id === term.concept_id);
  return (english.find(t => t.status === term.status) || english.find(t => t.status === "preferred"))?.text || null;
}

// "In English: test batch → evaluation batch" beside a Korean or Japanese term.
export function gloss(data, lang, from, to) {
  const before = englishTerm(data, lang, from);
  if (!before) return null;
  const after = to && englishTerm(data, lang, to);
  return h("span", {class: "gloss"}, "In English: ", h("i", {}, before), after ? [" → ", h("i", {}, after)] : null);
}
