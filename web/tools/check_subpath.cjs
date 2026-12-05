// Run with --experimental-vm-modules and the URL of the served viewer.
const assert = require("node:assert/strict");
const vm = require("node:vm");
const {JSDOM} = require("jsdom");

async function check(address) {
  const base = new URL(address);
  assert.notEqual(base.pathname, "/", "Serve the viewer under a subpath.");
  const read = async url => {
    assert.equal(url.origin, base.origin);
    assert.ok(url.pathname.startsWith(base.pathname), "Asset escaped the viewer directory: " + url.pathname);
    const response = await fetch(url);
    assert.ok(response.ok, "Unable to load " + url.pathname);
    return response;
  };
  const dom = new JSDOM(await (await read(base)).text(), {url: base.href, runScripts: "outside-only",
    pretendToBeVisual: true});
  try {
    const w = dom.window, doc = w.document;
    w.matchMedia = () => ({matches: false, addEventListener() {}});
    w.scrollTo = () => {};
    Object.assign(w, {DecompressionStream, Response, Blob, TextDecoder});
    w.fetch = path => read(new URL(path, doc.baseURI));
    const css = doc.querySelector('link[rel="stylesheet"]');
    assert.ok((await (await read(new URL(css.href))).text()).includes(".story-card"));
    const modules = new Map();
    function load(url) {
      if (!modules.has(url.href)) modules.set(url.href, read(url).then(r => r.text()).then(code =>
        new vm.SourceTextModule(code, {context: dom.getInternalVMContext(), identifier: url.href})));
      return modules.get(url.href);
    }
    const entry = await load(new URL(doc.querySelector('script[type="module"]').src));
    await entry.link((path, from) => load(new URL(path, from.identifier)));
    await entry.evaluate();
    assert.equal(doc.querySelector("h1")?.textContent, "One rename, end to end");
    doc.querySelector("#withhold").click();
    assert.match(doc.querySelector(".numbers").textContent, /1 → 0/);
    const changed = new Promise(resolve => w.addEventListener("hashchange", resolve, {once: true}));
    w.location.hash = doc.querySelector(".story-card").hash;
    await changed;
    assert.equal(doc.querySelector(".passage-card:last-child mark")?.textContent, "evaluation batch");
    console.log("PASS: served styles, modules, compressed data, switch and evidence under", base.pathname);
  } finally {
    dom.window.close();
  }
}
check(process.argv[2]).catch(error => { console.error(error); process.exitCode = 1; });
