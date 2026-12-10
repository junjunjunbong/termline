import {appliedEdit, badge, changeName, decisionLabel, documentLocation, empty, gloss, h, heading, language, localDecision,
  nodeIndex, passageText, properties, ruleReason, shellArg} from "./ui.js";
import {linkTrial} from "./live_view.js";

function shortName(n) {
  if (n.label === "Passage") return [n.lang?.toUpperCase(), n.line != null ? "line " + n.line : n.kind].filter(Boolean).join(" · ");
  if (n.label === "Document") return (n.path || n.id).split("/").pop();
  return n.surface || n.text || n.name || n.id;
}

function passageCard(data, title, p, doc, spans, alignment, missingOffset = false) {
  if (!p) return h("section", {class: "panel passage-card"}, h("h2", {}, title),
    empty("No aligned passage", "This evidence record has no source-language alignment."));
  const text = h("div", {class: "excerpt", lang: p.lang, tabindex: "0"}, passageText(p, spans),
    missingOffset && h("small", {class: "hint"}, "The exported offsets do not identify the mention in this passage."));
  if (spans?.length) requestAnimationFrame(() => {
    const mark = text.querySelector("mark");
    if (mark && text.scrollHeight > text.clientHeight) {
      const offset = mark.getBoundingClientRect().top - text.getBoundingClientRect().top;
      if (offset > text.clientHeight - 40) text.scrollTop += offset - 40;
    }
  });
  return h("section", {class: "panel passage-card"}, h("div", {class: "detail-title"},
    h("h2", {}, title), h("span", {class: "lang-tag"}, language(p.lang))),
    h("small", {class: "path"}, documentLocation(data, doc?.path, p.line)),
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

function graphPanel(data, graph, index, root, highlights) {
  const inspector = h("aside", {class: "inspector", "aria-label": "Selected node properties"});
  function inspect(n) {
    const passage = n.label === "Mention" ? index.first(n, "IN") : n.label === "Passage" ? n : null;
    const doc = index.first(passage, "IN");
    inspector.replaceChildren(h("div", {class: "inspector-title"}, h("h3", {}, "Node properties"), h("span", {class: "status"}, n.label)),
      properties(n, highlights[n.id]));
    if (doc) inspector.append(documentLocation(data, doc.path, n.line, n.col));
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
        }}, n.label + " · " + (n.label === "Change" ? changeName(n, data) : shortName(n))) : ref.join(" · ");
      };
      return h("div", {}, nodeButton(e.from), h("code", {}, e.rel + " →"), nodeButton(e.to),
        Object.keys(props).length ? h("small", {class: "edge-props"}, Object.entries(props).map(([k, v]) => k + " = " + v).join(" · ")) : null);
    })));
  return h("section", {class: "panel graph-panel"}, h("div", {class: "section-head"},
    h("div", {}, h("h2", {}, "Saved evidence path"), h("p", {}, "Select a node to inspect its stored properties."))),
    h("div", {class: "graph-grid"}, h("div", {class: "graph-scroll", tabindex: "0", "aria-label": "Decision path graph"}, diagram.board),
      inspector), complete);
}

export function evidence(ctx) {
  const {data, plan, params, example, back, backLabel} = ctx;
  const id = params.id || example?.id;
  const row = plan?.mentions.find(r => r.id === id);
  const top = h("a", {class: "back-link", href: back}, backLabel || "← Back to change plan");
  if (!row) return [top, heading("Evidence", "Inspect the decision behind a mention."),
    empty("No mention selected", "Choose a mention from the change plan.")];
  const graph = data.evidence[id];
  const index = graph && nodeIndex(graph);
  const root = index?.get("Mention", id);
  const {surface: appliedSurface, replacement: term} = appliedEdit(row);
  const summary = h("section", {class: "panel decision"},
    h("div", {class: "decision-main"}, badge(row.action), h("h2", {lang: row.lang}, appliedSurface),
      gloss(data, row.lang, appliedSurface), h("p", {class: "path"}, documentLocation(data, row.path, row.line, row.col))),
    h("div", {}, h("h3", {}, "Suggested term"), h("strong", {lang: row.lang}, term || "None recorded"), gloss(data, row.lang, term)),
    h("div", {class: "decision-rule"}, h("h3", {}, ctx.withheld ? "Reason with links withheld" : "Reason"),
      h("p", {}, ruleReason(data, row.rule))));
  const parts = [top, heading("Evidence", "Follow one mention from its document to the rule and source behind the decision."), summary];
  if (!root) {
    const store = data.meta.store;
    parts.push(h("section", {class: "panel missing-evidence"}, empty("Plan entry only",
      "This export includes every rename and review, plus a sample of keeps. Inspect the store for this mention’s full path."),
      store && h("pre", {}, h("code", {}, "uv run termline why --store " + shellArg(store) + " " + shellArg(id)))));
    return parts;
  }
  const passage = index.first(root, "IN");
  const {start, end, surface} = root;
  const chars = Array.from(passage?.text || "");
  const exact = Number.isInteger(start) && Number.isInteger(end) && start >= 0 && end <= chars.length
    && chars.slice(start, end).join("") === surface;
  const highlights = {...row.source_highlights};
  if (passage) highlights[passage.id] = exact ? [[start, end]] : [];
  const decision = index.outgoing(root, "DECIDED_BY")[0]?.edge;
  const alignment = index.outgoing(passage, "TRANSLATION_OF").find(link =>
    !decision?.source_passage || link.node.id === decision.source_passage);
  if (alignment && (decision?.local_action || plan.translation_comparison)) {
    const linked = ctx.linkedPlan?.mentions.find(m => m.id === id) || row;
    const local = localDecision(linked, graph);
    parts.push(h("section", {class: "panel verdict-pair"},
      h("div", {}, h("h3", {}, "Saved with the translation link"), decisionLabel(linked), " · ", ruleReason(data, linked.rule)),
      h("div", {}, h("h3", {}, "Saved without translation links"), decisionLabel(local), " · ", ruleReason(data, local.rule))));
    const trial = linkTrial(ctx, passage, alignment.node);
    if (trial) parts.push(trial);
  }
  parts.push(h("div", {class: "passage-pair"}, passageCard(data, "Mention in context", passage, index.first(passage, "IN"),
    highlights[passage?.id], null, !exact),
    passageCard(data, "Aligned source passage", alignment?.node, index.first(alignment?.node, "IN"),
      highlights[alignment?.node.id], alignment?.edge)),
    graphPanel(data, graph, index, root, highlights));
  return parts;
}
