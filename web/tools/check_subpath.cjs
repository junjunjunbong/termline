// Run with --experimental-vm-modules and the URL of the served viewer.
const assert = require("node:assert/strict");
const vm = require("node:vm");
const {JSDOM} = require("jsdom");

async function check(address) {
  const base = new URL(address);
  assert.notEqual(base.pathname, "/", "Serve the viewer under a subpath.");
  let pending = Promise.resolve();
  function read(url) {
    assert.equal(url.origin, base.origin);
    assert.ok(url.pathname.startsWith(base.pathname), "Asset escaped the viewer directory: " + url.pathname);
    // Keep concurrent module imports within a small static server's listen backlog.
    const request = pending.then(async () => {
      const response = await fetch(url);
      assert.ok(response.ok, "Unable to load " + url.pathname);
      return response;
    });
    pending = request.catch(() => {});
    return request;
  }
  const dom = new JSDOM(await (await read(base)).text(), {url: base.href, runScripts: "outside-only",
    pretendToBeVisual: true});
  try {
    const w = dom.window, doc = w.document;
    w.matchMedia = () => ({matches: false, addEventListener() {}});
    w.scrollTo = () => {};
    Object.assign(w, {DecompressionStream, Response, Blob, TextDecoder, TextEncoder});
    w.fetch = path => read(new URL(path, doc.baseURI));
    const css = doc.querySelector('link[rel="stylesheet"]');
    assert.ok((await (await read(new URL(css.href))).text()).includes(".story-card"));
    const modules = new Map();
    const link = (path, from) => load(new URL(path, from.identifier));
    function load(url) {
      if (!modules.has(url.href)) modules.set(url.href, read(url).then(r => r.text()).then(code =>
        new vm.SourceTextModule(code, {context: dom.getInternalVMContext(), identifier: url.href,
          initializeImportMeta(meta) { meta.url = url.href; },
          async importModuleDynamically(path, from) {
            const target = await link(path, from);
            if (target.status === "unlinked") await target.link(link);
            await target.evaluate();
            return target;
          }})));
      return modules.get(url.href);
    }
    const entry = await load(new URL(doc.querySelector('script[type="module"]').src));
    await entry.link(link);
    await entry.evaluate();
    assert.equal(doc.querySelector("h1")?.textContent, "Rename a term without breaking the docs");
    // A first visit opens the tour, which holds the page until it is closed.
    assert.equal(doc.querySelector(".tour .tour-count")?.textContent, "Step 1 of 5");
    doc.querySelector(".tour-close").click();
    doc.querySelector(".trial-button").click();
    const deadline = Date.now() + 20000;
    while (!doc.querySelector(".live-trace")) {
      const status = doc.querySelector(".live-status")?.textContent || "";
      assert.ok(!status.startsWith("Showing the saved"), status);
      assert.ok(Date.now() < deadline, "Timed out waiting for Relate");
      await new Promise(resolve => setTimeout(resolve, 20));
    }
    assert.match(doc.querySelector(".outcome-legend").textContent, /3 → 2/);
    const changed = new Promise(resolve => w.addEventListener("hashchange", resolve, {once: true}));
    w.location.hash = doc.querySelector(".story-inspector .inspect-link").hash;
    await changed;
    assert.equal(doc.querySelector(".passage-card:last-child mark")?.textContent, "evaluation batch");
    w.location.hash = "story";
    await new Promise(resolve => w.addEventListener("hashchange", resolve, {once: true}));
    await review(new URL(doc.querySelector(".outcome-review").getAttribute("href"), doc.baseURI), read);
    console.log("PASS: served styles, modules, compressed data, switch, evidence and the browser review under", base.pathname);
  } finally {
    dom.window.close();
  }
}

// The review page loads its script and recording from the same directory and opens on the two cards.
async function review(url, read) {
  const html = await (await read(url)).text();
  const tag = /<script src="([^"]+)"><\/script>/.exec(html);
  assert.ok(tag, "The review page has no script to answer its requests.");
  const script = await (await read(new URL(tag[1], url))).text();
  // The script runs where its tag is, before the page's own script asks for the first state.
  const page = new JSDOM(html.replace(tag[0], () => "<script>" + script + "</script>"), {url: url.href,
    runScripts: "dangerously", pretendToBeVisual: true, beforeParse(w) {
      Object.assign(w, {DecompressionStream, Response, Blob, TextDecoder});
      w.fetch = path => read(new URL(path, w.document.baseURI));
    }});
  try {
    const doc = page.window.document;
    const deadline = Date.now() + 10000;
    while (doc.querySelectorAll("#cards article").length !== 2) {
      assert.ok(!doc.getElementById("notice").textContent, doc.getElementById("notice").textContent);
      assert.ok(Date.now() < deadline, "Timed out waiting for the review cards");
      await new Promise(resolve => setTimeout(resolve, 20));
    }
    assert.equal(doc.getElementById("counter").textContent, "0 / 2 decided");
  } finally {
    page.window.close();
  }
}
check(process.argv[2]).catch(error => { console.error(error); process.exitCode = 1; });
