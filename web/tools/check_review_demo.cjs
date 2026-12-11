// Drive the browser review page (web/review.html) the way a person would and print what it shows.
// tests/test_review_demo.py runs the same decisions through the real review server and compares.
// Usage: node web/tools/check_review_demo.cjs NAME KOREAN_WORDING
const fs = require("node:fs");
const path = require("node:path");
const {JSDOM} = require("jsdom");

const web = path.join(__dirname, "..");
const [name, wording] = process.argv.slice(2);

async function until(test, what) {
  for (let i = 0; i < 200; i++) {
    const value = test();
    if (value) return value;
    await new Promise(resolve => setTimeout(resolve, 10));
  }
  throw Error("Timed out waiting for " + what);
}

async function main() {
  const html = fs.readFileSync(path.join(web, "review.html"), "utf8");
  const shim = fs.readFileSync(path.join(web, "review_demo.js"), "utf8");
  const tag = '<script src="./review_demo.js"></script>';
  if (!html.includes(tag)) throw Error("web/review.html does not load review_demo.js");
  const dom = new JSDOM(html.replace(tag, "<script>" + shim + "</script>"), {
    runScripts: "dangerously", url: "http://localhost/termline/review.html", pretendToBeVisual: true,
    beforeParse(w) {
      Object.assign(w, {Response, Blob, TextDecoder, DecompressionStream});
      w.HTMLElement.prototype.scrollIntoView = () => {};
      w.fetch = async input => {
        const url = new URL(String(input), w.location.href);
        const file = url.pathname.replace(/^\/termline\//, "");
        if (file !== "data/review-demo.json.gz") return new Response("Not found", {status: 404});
        return new Response(fs.readFileSync(path.join(web, file)));
      };
    },
  });
  const w = dom.window, document = w.document;
  const notice = () => document.getElementById("notice").textContent;
  const cards = () => [...document.querySelectorAll("#cards article")];
  const click = (root, label) => {
    const b = [...root.querySelectorAll("button")].find(b => b.textContent === label);
    if (!b) throw Error("Missing button " + label);
    b.click();
  };
  const saved = async step => {
    await until(() => notice() === "Decision saved.", step);
    document.getElementById("notice").textContent = "";
  };

  await until(() => cards().length === 2, "the two cards");
  document.getElementById("person").value = name;
  document.getElementById("ask-name").requestSubmit();
  await until(() => document.getElementById("reviewer").textContent === "Reviewed by " + name, "the reviewer");

  click(cards()[0], "B, change");
  await saved("the English decision");
  click(cards()[1], "Write my own");
  const form = cards()[1].querySelector("form");
  const input = form.querySelector("input");
  input.value = wording;
  input.dispatchEvent(new w.Event("input", {bubbles: true}));
  form.requestSubmit();
  await saved("the Korean wording");

  // Change the Japanese automatic rename to Keep.
  for (const details of document.querySelectorAll("#automatic details")) {
    details.open = true;
    details.dispatchEvent(new w.Event("toggle"));
  }
  const japanese = await until(() => [...document.querySelectorAll("#automatic .evidence-row")]
    .find(row => row.querySelector("strong").textContent.startsWith("docs/ja/") &&
      [...row.querySelectorAll("button")].some(b => b.textContent === "Keep this one instead")), "the Japanese rename");
  click(japanese, "Keep this one instead");
  await saved("the Japanese keep");
  const counter = document.getElementById("counter").textContent;

  const evidence = {};
  const state = await (await w.fetch("state")).json();
  for (const item of [...state.items, ...state.automatic_rows]) {
    const response = await w.fetch("evidence", {method: "POST", body: JSON.stringify({id: item.id})});
    evidence[item.id] = (await response.json()).text;
  }

  document.getElementById("finish").click();
  const panel = await until(() => document.getElementById("demo-approve"), "stage 3");
  const finishNotice = notice();
  const preview = [...panel.querySelectorAll(".demo-change")].map(row =>
    [...row.querySelectorAll("p")].map(p => p.textContent));
  const kept = panel.querySelector(".demo-kept summary")?.textContent ?? null;
  click(panel, "Approve and write the files");
  const done = await until(() => panel.querySelector(".demo-done:not([hidden])"), "the written diff");
  const diff = [...done.querySelectorAll(".demo-diff span")].map(span => span.textContent).join("\n") + "\n";
  const gap = [...done.querySelectorAll("p.meta")].map(p => p.textContent).join(" ");
  process.stdout.write(JSON.stringify({counter, notice: finishNotice, preview, kept, diff, gap, evidence,
    saved: state.saved, reviewer: state.reviewer}));
  w.close();
}

main().catch(error => { console.error(error); process.exit(1); });
