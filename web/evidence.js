import {badge, cap, empty, h, heading, language, nodeIndex, properties, url} from "./ui.js";

function shortName(n) {
  if (n.label === "Passage") return [n.lang?.toUpperCase(), n.line != null ? "line " + n.line : n.kind].filter(Boolean).join(" · ");
  if (n.label === "Document") return (n.path || n.id).split("/").pop();
  return n.surface || n.text || n.name || n.id;
}

function excerpt(p, mention) {
  if (!mention) return p.text;
  // Offsets count Unicode code points, including characters outside the BMP.
  const chars = Array.from(p.text);
  const {start, end, surface} = mention;
  const exact = Number.isInteger(start) && Number.isInteger(end) && start >= 0 && end <= chars.length
    && chars.slice(start, end).join("") === surface;
  if (!exact) return [p.text, h("small", {class: "hint"}, "The exported offsets do not identify the mention in this passage.")];
  return [chars.slice(0, start).join(""), h("mark", {}, surface), chars.slice(end).join("")];
}

function passageCard(title, p, doc, mention, alignment) {
  if (!p) return h("section", {class: "panel passage-card"}, h("h2", {}, title),
    empty("No aligned passage", "This evidence record has no source-language alignment."));
  const text = h("div", {class: "excerpt", lang: p.lang, tabindex: "0"}, excerpt(p, mention));
  if (mention) requestAnimationFrame(() => {
    const mark = text.querySelector("mark");
    if (mark && text.scrollHeight > text.clientHeight) {
      const offset = mark.getBoundingClientRect().top - text.getBoundingClientRect().top;
      if (offset > text.clientHeight - 40) text.scrollTop += offset - 40;
    }
  });
  return h("section", {class: "panel passage-card"}, h("div", {class: "detail-title"},
    h("h2", {}, title), h("span", {class: "lang-tag"}, language(p.lang))),
    h("small", {class: "path"}, [doc?.path, mention?.line ?? p.line, mention?.col].filter(x => x != null).join(":")),
    text, alignment && h("small", {class: "alignment"}, ["Alignment", alignment.method, alignment.basis].filter(Boolean).join(" · ")));
}

function svg(tag, attrs, content) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) n.setAttribute(key, value);
  if (content != null) n.textContent = content;
  return n;
}

// Lay out the actual directed decision paths as a tree. Shared source records
// can appear on multiple branches; each occurrence opens the same properties.
function pathDiagram(index, root, inspect) {
  const branches = {Mention: ["IN", "DECIDED_BY", "SUGGESTS"], Passage: ["IN", "TRANSLATION_OF", "USES"],
    Rule: ["FROM"], Term: ["TRANSLATES", "FROM"]};
  const items = [];
  const edges = [];
  let nextLeaf = 0;
  function visit(node, depth, seen) {
    const key = JSON.stringify([node.label, node.id]);
    const item = {node, x: 14 + depth * 230};
    const children = [];
    const ancestors = new Set([...seen, key]);
    for (const rel of branches[node.label] || []) {
      for (const link of index.outgoing(node, rel)) {
        if (ancestors.has(JSON.stringify([link.node.label, link.node.id]))) continue;
        const child = visit(link.node, depth + 1, ancestors);
        children.push(child);
        edges.push({parent: item, child, rel, line: link.edge.line});
      }
    }
    item.y = children.length ? (children[0].y + children[children.length - 1].y) / 2 : 33 + nextLeaf++ * 64;
    items.push(item);
    return item;
  }
  visit(root, 0, new Set());
  const nodeWidth = 128;
  const width = Math.max(...items.map(i => i.x)) + nodeWidth + 14;
  const height = Math.max(...items.map(i => i.y)) + 36;
  const board = h("div", {class: "graph-board", style: "width:" + width + "px;height:" + height + "px"});
  const lines = svg("svg", {width, height, "aria-hidden": "true", class: "wires"});
  const defs = svg("defs", {});
  const marker = svg("marker", {id: "arrow", markerWidth: 6, markerHeight: 6, refX: 5, refY: 3, orient: "auto"});
  marker.append(svg("path", {d: "M0 0 L6 3 L0 6 Z", class: "arrowhead"}));
  defs.append(marker);
  lines.append(defs);
  for (const {parent, child, rel, line} of edges) {
    const start = parent.x + nodeWidth, end = child.x - 2, turn = start + 13;
    const d = "M " + start + " " + parent.y + " H " + turn + " V " + child.y + " H " + end;
    lines.append(svg("path", {d, class: "wire", "marker-end": "url(#arrow)"}),
      svg("text", {x: end - 5, y: child.y - 6, "text-anchor": "end", class: "wire-label"}, rel));
    if (rel === "TRANSLATES" && line != null) {
      lines.append(svg("text", {x: end - 5, y: child.y + 13, "text-anchor": "end", class: "wire-label"}, "line " + line));
    }
  }
  board.append(lines);
  const buttons = items.map(item => {
    const n = item.node;
    const title = n.label + " · " + shortName(n);
    const button = h("button", {class: "graph-node", title, "aria-label": title, "aria-pressed": "false",
      style: "left:" + item.x + "px;top:" + (item.y - 22) + "px",
      onclick: () => inspect(n)}, h("small", {}, n.label), h("strong", {}, shortName(n)));
    board.append(button);
    return {button, n};
  });
  return {board, mark(node) {
    buttons.forEach(({button, n}) => button.setAttribute("aria-pressed", String(n.label === node.label && n.id === node.id)));
  }};
}

function graphPanel(graph, index, root) {
  const inspector = h("aside", {class: "inspector", "aria-label": "Selected node properties"});
  function inspect(n) {
    inspector.replaceChildren(h("div", {class: "inspector-title"}, h("h3", {}, "Node properties"), h("span", {class: "status"}, n.label)),
      properties(n));
    diagram.mark(n);
  }
  const diagram = pathDiagram(index, root, inspect);
  inspect(root);
  const complete = h("details", {class: "all-edges"}, h("summary", {}, "All evidence relationships"),
    h("div", {class: "edge-list"}, graph.edges.map(e => {
      const props = Object.fromEntries(Object.entries(e).filter(([k]) => !["from", "to", "rel"].includes(k)));
      const nodeButton = ref => {
        const n = index.get(...ref);
        return n ? h("button", {class: "text-button", title: n.id, onclick: () => {
          inspect(n); inspector.scrollIntoView({block: "nearest"});
        }}, n.label + " · " + shortName(n)) : ref.join(" · ");
      };
      return h("div", {}, nodeButton(e.from), h("code", {}, e.rel + " →"), nodeButton(e.to),
        Object.keys(props).length ? h("small", {class: "edge-props"}, Object.entries(props).map(([k, v]) => k + " = " + v).join(" · ")) : null);
    })));
  return h("section", {class: "panel graph-panel"}, h("div", {class: "section-head"},
    h("div", {}, h("h2", {}, "Evidence path"), h("p", {}, "Select a node to inspect its stored properties."))),
    h("div", {class: "graph-grid"}, h("div", {class: "graph-scroll", tabindex: "0", "aria-label": "Decision path graph"}, diagram.board),
      inspector), complete);
}

function shellArg(s) {
  return /^[\w./-]+$/.test(s) ? s : "'" + s.replaceAll("'", "'\\''") + "'";
}

export function evidence(ctx) {
  const {data, plan, params, example, back} = ctx;
  const id = params.id || example?.id;
  const row = plan?.mentions.find(r => r.id === id);
  const top = h("a", {class: "back-link", href: back}, "← Back to change plan");
  if (!row) return [top, heading("Evidence", "Inspect the decision behind a mention."),
    empty("No mention selected", "Choose a mention from the change plan.")];
  const graph = data.evidence[id];
  const index = graph && nodeIndex(graph);
  const root = index?.get("Mention", id);
  const rule = index?.first(root, "DECIDED_BY") || data.rules.find(r => r.id === row.rule);
  const term = index?.first(root, "SUGGESTS")?.text || row.replacement;
  const summary = h("section", {class: "panel decision"},
    h("div", {class: "decision-main"}, badge(row.action), h("h2", {lang: row.lang}, row.surface),
      h("p", {class: "path"}, row.path + ":" + row.line + ":" + row.col)),
    h("div", {}, h("h3", {}, "Suggested term"), h("strong", {lang: row.lang}, term || "None recorded")),
    h("div", {class: "decision-rule"}, h("h3", {}, "Decision rule · ", row.rule),
      h("p", {}, rule?.rationale || row.concept)));
  const parts = [top, heading("Evidence", "Follow one mention from its document to the rule and source behind the decision."), summary];
  if (!root) {
    const store = data.meta.store;
    parts.push(h("section", {class: "panel missing-evidence"}, empty("Plan entry only",
      "This export includes every rename and review, plus a sample of keeps. Inspect the store for this mention’s full path."),
      store && h("pre", {}, h("code", {}, "uv run termline why --store " + shellArg(store) + " " + shellArg(id)))));
    return parts;
  }
  const passage = index.first(root, "IN");
  const alignment = index.outgoing(passage, "TRANSLATION_OF")[0];
  parts.push(h("div", {class: "passage-pair"}, passageCard("Mention in context", passage, index.first(passage, "IN"), root),
    passageCard("Aligned source passage", alignment?.node, index.first(alignment?.node, "IN"), null, alignment?.edge)),
    graphPanel(graph, index, root));
  return parts;
}
