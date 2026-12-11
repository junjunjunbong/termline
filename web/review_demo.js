// The review page in the browser. web/review.html is termline/review.html with this script added. The page sends
// its requests to the local review server through fetch; here a recording of that server answers them instead.
// web/tools/export_review_demo.py made the recording with the real engine on the Quickstart handbook: the first
// state, every saved decision and evidence text, and for each combination of button choices the finish summary,
// the apply result and the Git diff. Wording a person writes is filled in with the page's own agreement rules.
"use strict";
(() => {
  const realFetch = window.fetch.bind(window);
  // As in compression.js: some static hosts decode gzip files on the way, and old browsers lack DecompressionStream.
  async function decoded(response) {
    const bytes = new Uint8Array(await response.arrayBuffer());
    if (bytes[0] !== 0x1f || bytes[1] !== 0x8b) return bytes;
    if (typeof window.DecompressionStream !== "function") return (await import("./compression.js")).decodedBytes(new Response(bytes));
    const stream = new Blob([bytes]).stream().pipeThrough(new window.DecompressionStream("gzip"));
    return new Uint8Array(await new Response(stream).arrayBuffer());
  }
  const recording = realFetch(new URL("data/review-demo.json.gz", document.baseURI))
    .then(async response => {
      if (!response.ok) throw Error("The review recording did not load (HTTP " + response.status + ").");
      return JSON.parse(new TextDecoder().decode(await decoded(response)));
    });
  const ENDPOINTS = new Set(["state", "reviewer", "decision", "undo", "evidence", "accept-all", "approve-new", "finish"]);
  let rec, items, rows, reviewer = "", saved = {}, finished = false, approved = false, result;

  const today = () => {
    const d = new Date();
    return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map(n => String(n).padStart(2, "0")).join("-");
  };
  const clone = value => JSON.parse(JSON.stringify(value));
  const json = (value, status = 200) =>
    new Response(JSON.stringify(value), {status, headers: {"Content-Type": "application/json; charset=utf-8"}});
  const fail = message => { throw Object.assign(Error(message), {status: 400}); };

  // The page's capitalized() and sentence() rules, which follow termline/agreement.py and termline/korean.py.
  function capitalized(word) {
    const [first] = Array.from(word), token = word.split(/\s/)[0], dash = token.indexOf("-");
    const head = dash > 1 ? token.slice(0, dash) : token;
    return first !== first.toUpperCase() && head === head.toLowerCase() ? first.toUpperCase() + word.slice(first.length) : word;
  }
  function fitted(text, start, item, word) {
    const chars = Array.from(text);
    let tail = chars.slice(start + Array.from(item.surface).length).join("");
    if (item.capital) word = capitalized(word);
    const forms = item.particle;
    if (forms && tail.startsWith(forms.original)) {
      const last = Array.from(word.normalize("NFC")).pop().codePointAt(0) - 0xAC00;
      if (last >= 0 && last < 11172) {
        const final = last % 28;
        tail = forms[final === 0 ? "vowel" : final === 8 ? "rieul" : "consonant"] + tail.slice(forms.original.length);
      }
    }
    return chars.slice(0, start).join("") + word + tail;
  }

  function currentState() {
    return {...clone(rec.state), reviewer, saved: clone(saved), editable: approved ? [] : Object.keys(saved)};
  }
  // A saved decision as the server records it, with this person's name and today's date.
  function record(id, choice, replacement) {
    const entry = clone(rec.saved[id][choice]);
    if (choice === "B") entry.replacement = replacement;
    return {...entry, date: today(), decided_by: reviewer};
  }
  // The letters that name a recorded combination: A keep, B change, - undecided; renames A when changed to Keep.
  function combination() {
    const {items: order, renames} = rec.meta.order;
    return order.map(id => !saved[id] ? "-" : saved[id].action === "keep" ? "A" : "B").join("") +
      renames.map(id => saved[id] ? "A" : "-").join("");
  }
  function written(id) {
    const entry = saved[id];
    return entry && entry.action === "rename" && entry.replacement !== items.get(id).replacement ? entry.replacement : null;
  }
  function fillPerson(text) {
    const name = JSON.stringify(reviewer).slice(1, -1);
    return text.replaceAll('"@date@"', '"' + today() + '"').replaceAll('"@reviewer@"', '"' + name + '"');
  }

  // Put wording a person wrote into the recorded result for the same passages changed to the suggested name.
  function finishResult() {
    const out = clone(rec.results[combination()]);
    for (const id of rec.meta.order.items) {
      const word = written(id);
      if (!word) continue;
      const item = items.get(id);
      const change = out.finish.changes.find(c => c.id === id);
      change.replacement = word;
      change.after = fitted(item.sentence, item.start, item, word);
      if (out.diff) out.diff = rewriteLine(out.diff, change, item, word);
      // The engine reports a translated passage left with none of its language's registered forms.
      if (item.lang !== "en" && !(rec.meta.forms[item.lang] || []).some(form => word.includes(form)) && out.applied) {
        out.applied.gap_notice = rec.meta.gap_notice;
        out.applied.message += " " + rec.meta.gap_notice;
      }
    }
    return out;
  }
  function rewriteLine(diff, change, item, word) {
    const lines = diff.split("\n");
    let file = null, oldNo = 0, newNo = 0, original = null;
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      if (line.startsWith("diff --git ")) file = line.split(" b/")[1];
      else if (line.startsWith("@@")) {
        const m = /^@@ -(\d+)(?:,\d+)? \+(\d+)/.exec(line);
        oldNo = Number(m[1]); newNo = Number(m[2]);
      } else if (file !== change.path || line.startsWith("---") || line.startsWith("+++")) continue;
      else if (line.startsWith("-")) { if (oldNo++ === change.line) original = line.slice(1); }
      else if (line.startsWith("+")) {
        if (newNo++ === change.line) lines[i] = "+" + fitted(original, change.col - 1, item, word);
      } else { oldNo++; newNo++; }
    }
    return lines.join("\n");
  }

  const handlers = {
    state: () => currentState(),
    reviewer({name}) {
      if (typeof name !== "string" || !name.trim() || name.trim().split(/\r?\n/).length !== 1)
        fail("Enter your name to record this decision.");
      if (reviewer && reviewer !== name.trim()) fail("This review session already has a reviewer.");
      reviewer = name.trim();
      return {reviewer};
    },
    decision(body) {
      if (!body || typeof body !== "object" ||
          Object.keys(body).some(k => !["id", "choice", "text", "definition", "concept", "values"].includes(k)))
        fail("Invalid decision.");
      const {id, choice, text} = body;
      const item = items.get(id) || rows.get(id);
      if (!item) fail("Unknown item id.");
      if (rows.has(id) && (item.action !== "rename" || item.rule.startsWith("human/") || choice !== "A"))
        fail("Only an automatic rename can be changed to Keep.");
      if (approved) fail("This review has already been applied.");
      if (!reviewer) fail("Enter your name to record this decision.");
      if (!["A", "B", "Edit"].includes(choice)) fail("Unknown passage decision.");
      // Wording is trimmed here; the recording has no wording with surrounding spaces.
      const replacement = choice === "Edit" ? (typeof text === "string" ? text.trim() : text) : item.replacement;
      if (choice !== "A" && !(typeof replacement === "string" && replacement)) fail("Supply the replacement wording.");
      const applied = replacement && item.capital ? capitalized(replacement) : (replacement || "");
      const keep = choice === "A" || applied === item.surface;
      saved[id] = record(id, keep ? "A" : "B", replacement);
      return currentState();
    },
    undo({id}) {
      if (!items.has(id) && !rows.has(id)) fail("Unknown item id.");
      if (approved) fail("This review has already been applied.");
      delete saved[id];
      return currentState();
    },
    evidence({id}) {
      const texts = rec.evidence[id];
      if (!texts) fail("This item is no longer in the review.");
      const entry = saved[id];
      let text = texts[!entry ? "-" : entry.action === "keep" ? "A" : "B"];
      const word = items.has(id) && written(id);
      if (word) {
        // The heading line, the reviewer's sentence and the saved decision name the wording.
        const suggested = items.get(id).replacement, cut = text.indexOf("\n");
        const heading = text.slice(0, cut).endsWith(" → " + suggested)
          ? text.slice(0, cut - suggested.length) + word : text.slice(0, cut);
        text = (heading + text.slice(cut)).replace("wording “" + suggested + "”", "wording “" + word + "”")
          .replace('"replacement":' + JSON.stringify(suggested), '"replacement":' + JSON.stringify(word));
      }
      return {text: fillPerson(text)};
    },
    "accept-all": () => currentState(),
    "approve-new": () => currentState(),
    finish() {
      result = finishResult();
      finished = true;
      // The page locks every button and posts its own notice after Finish. Stage 3 starts once that notice is up.
      const notice = document.getElementById("notice");
      const watch = new MutationObserver(() => {
        if (!notice.textContent.startsWith(result.finish.message)) return;
        watch.disconnect();
        showApproval();
      });
      watch.observe(notice, {childList: true, characterData: true, subtree: true});
      return {...result.finish, stage: "documents", resume: "review"};
    },
  };

  window.fetch = async (input, options = {}) => {
    const url = new URL(typeof input === "string" ? input : input.url, document.baseURI);
    const endpoint = url.pathname.split("/").pop();
    if (url.origin !== location.origin || !ENDPOINTS.has(endpoint) || url.pathname !== new URL(endpoint, location.href).pathname)
      return realFetch(input, options);
    try {
      rec = rec || await recording;
      items = items || new Map(rec.state.items.map(i => [i.id, i]));
      rows = rows || new Map(rec.state.automatic_rows.map(i => [i.id, i]));
      const body = options.body ? JSON.parse(options.body) : {};
      return json(await handlers[endpoint](body));
    } catch (error) {
      return json({error: error.message}, error.status || 500);
    }
  };

  // Stage 3. In Claude Code the agent shows this preview in chat and writes only after a yes.
  const languageNames = new Intl.DisplayNames(["en"], {type: "language"});
  function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (key === "class") node.className = value;
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value);
    }
    node.append(...children.flat().filter(c => c !== null && c !== undefined && c !== false));
    return node;
  }
  function marked(text, start, word, style) {
    const chars = Array.from(text), length = Array.from(word).length;
    return [chars.slice(0, start).join(""), el("mark", {class: style}, word), chars.slice(start + length).join("")];
  }
  // One changed sentence before and after. The highlight covers the replaced words and any changed particle.
  function changeRow(change) {
    const before = Array.from(change.sentence), after = Array.from(change.after);
    const length = Array.from(change.surface).length, word = after.length - before.length + length;
    return el("div", {class: "grid demo-change"},
      el("p", {lang: change.lang}, ...marked(change.sentence, change.start, change.surface, "removed")),
      el("p", {lang: change.lang}, ...marked(change.after, change.start, after.slice(change.start, change.start + word).join(""), "added")));
  }
  function byFile(list) {
    const files = new Map();
    for (const row of list) {
      if (!files.has(row.path)) files.set(row.path, []);
      files.get(row.path).push(row);
    }
    return files;
  }
  function diffBlock(diff) {
    // One block per line, so the colored lines span the width and a copy keeps one line break each.
    return el("pre", {class: "demo-diff", "aria-label": "git diff"}, diff.replace(/\n$/, "").split("\n").map(line =>
      el("span", {class: line.startsWith("+++") || line.startsWith("---") || line.startsWith("diff ") ? "meta"
        : line.startsWith("@@") ? "hunk" : line.startsWith("+") ? "add" : line.startsWith("-") ? "del" : ""}, line || " ")));
  }
  function showApproval() {
    const notice = document.getElementById("notice");
    const {finish, applied, diff} = result;
    const count = finish.changes.length;
    notice.textContent = finish.decided + " decided, " + finish.left_for_later + " left for later. " +
      (count ? "Approve the diff below to write the documents." : "Nothing would change, so there is no diff to approve.") +
      (finish.left_for_later ? " Passages left for later return in the next review." : "");
    notice.hidden = false;
    const panel = el("section", {id: "demo-approve", class: "demo-approve", "aria-labelledby": "demo-approve-title"},
      el("h2", {id: "demo-approve-title"}, "3 · Approve the diff"),
      el("p", {class: "meta"}, count
        ? "These are the exact edits, grouped by file. Nothing is written until you approve them. In Claude Code the agent shows this preview in chat and asks before writing."
        : "Every place that uses the old name stays as it is."));
    for (const [path, changes] of byFile(finish.changes)) {
      panel.append(el("h3", {}, path, el("span", {class: "meta"}, " · " + languageNames.of(changes[0].lang))),
        ...changes.map(changeRow));
    }
    if (finish.kept.length) {
      panel.append(el("details", {class: "demo-kept"}, el("summary", {}, finish.kept.length + " kept unchanged"),
        el("ul", {}, finish.kept.map(k => el("li", {lang: k.lang}, k.path + ":" + k.line + " · " + k.sentence)))));
    }
    const done = el("div", {class: "demo-done", hidden: ""});
    const approve = el("button", {class: "primary", type: "button", onclick() {
      approved = true;
      approve.disabled = true;
      approve.textContent = "Approved";
      const files = applied.diff_summary.length, lines = applied.diff_summary.reduce((n, f) => n + f.added, 0);
      done.replaceChildren(
        el("p", {}, el("strong", {}, "Written. "), lines + (lines === 1 ? " line" : " lines") + " changed in " +
          files + (files === 1 ? " file" : " files") + ", and nothing else. This is git diff after the write:"),
        diffBlock(diff),
        applied.gap_notice ? el("p", {class: "meta"}, "termline also reports: " + applied.gap_notice) : null,
        el("p", {}, el("a", {href: "./"}, "← Back to the overview"), " · ",
          el("a", {href: "", onclick(e) { e.preventDefault(); location.reload(); }}, "Start the review again")));
      done.hidden = false;
      done.scrollIntoView({block: "start", behavior: "smooth"});
    }}, "Approve and write the files");
    if (count) panel.append(el("div", {class: "actions"}, approve), done);
    else panel.append(el("p", {}, el("a", {href: "./"}, "← Back to the overview"), " · ",
      el("a", {href: "", onclick(e) { e.preventDefault(); location.reload(); }}, "Start the review again")));
    document.getElementById("notice").after(panel);
    panel.scrollIntoView({block: "start", behavior: "smooth"});
  }

  // A short note on what this page is, with the way back.
  document.addEventListener("DOMContentLoaded", () => {
    document.head.append(el("style", {}, `
.demo-bar { display:flex; flex-wrap:wrap; gap:6px 16px; justify-content:space-between; align-items:baseline; font-size:.88rem;
  color:var(--sub); padding:10px 14px; margin:0 0 18px; background:var(--tint); border-radius:8px }
.demo-bar a, .demo-approve a { color:var(--accent); font-weight:600 }
.demo-approve { background:var(--paper); margin:20px 0; padding:clamp(14px,3vw,28px); border:1px solid var(--line);
  border-radius:12px; scroll-margin:12px }
.demo-approve h3 { font-size:1rem; margin:1.4em 0 .2em }
.demo-change { margin:8px 0 }
.demo-change p { margin:0; padding:10px 12px; border:1px solid var(--line); border-radius:8px; overflow-wrap:anywhere }
.demo-kept { margin:16px 0 }
.demo-kept ul { margin:.5em 0; padding-left:1.2em; color:var(--sub) }
.demo-done { margin-top:18px }
.demo-diff { font:13px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace; background:var(--bg); border:1px solid var(--line);
  border-radius:8px; padding:12px 14px; max-height:none }
.demo-diff span { display:block; min-height:1.5em }
.demo-diff .add { background:var(--new) }
.demo-diff .del { background:var(--old) }
.demo-diff .hunk, .demo-diff .meta { color:var(--sub) }
@media(max-width:580px) { .demo-change { grid-template-columns:1fr } }`));
    document.querySelector("main").prepend(el("p", {class: "demo-bar"},
      el("span", {}, "Running in your browser on the Quickstart handbook. Answers come from a recording of the termline review server; nothing is saved."),
      el("a", {href: "./"}, "← Back to the overview")));
  });
})();
