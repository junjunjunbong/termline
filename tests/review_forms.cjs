// Drive the quickstart review page served by the Python test.
const assert = require("node:assert/strict");
const { JSDOM } = require("jsdom");

async function exercise() {
  const url = new URL(process.argv[2]);
  const requests = [];
  const dom = await JSDOM.fromURL(url.href, {
    runScripts: "dangerously",
    beforeParse(window) {
      window.HTMLElement.prototype.scrollIntoView = () => {};
      window.fetch = async (path, options) => {
        const body = options.body && JSON.parse(options.body);
        requests.push({ path, body });
        return fetch(new URL(path,url), {...options, headers: {...options.headers, Origin:url.origin}});
      };
    },
  });
  try {
    const { document, Event } = dom.window;
    async function until(condition) {
      const deadline = Date.now() + 5000;
      while (!condition()) {
        if (Date.now() > deadline) throw new Error("Page did not update: " + document.getElementById("notice").textContent);
        await new Promise(resolve => setTimeout(resolve, 10));
      }
    }
    await until(() => document.querySelector("article"));
    const cards = [...document.querySelectorAll("article")];
    const button = (card, label) => [...card.querySelectorAll("button")].find(b => b.textContent === label);
    const meanings = cards.find(c => c.querySelector("h2").textContent.includes("different meanings"));
    button(meanings, "Two concepts").click();
    const names = [...meanings.querySelectorAll("label input:not([type])")];
    assert.deepEqual(names.map(n => n.value), ["evaluation batch", "alert display"]);
    const definition = "A set of examples scored together in one evaluation run.";
    assert.ok(names[0].parentElement.nextElementSibling.textContent.includes(definition));
    names[1].value = "alert preview";
    names[1].dispatchEvent(new Event("input"));
    assert.equal(names[1].parentElement.nextElementSibling.textContent, "");

    const variants = cards.find(c => c.querySelector("h2").textContent.includes("several names"));
    const [english, korean] = variants.querySelectorAll("fieldset");
    assert.equal(variants.querySelector(":checked"), null);
    const own = english.querySelector('input[type="text"]');
    assert.ok(own.hidden);
    [...english.querySelectorAll("label")].find(l => l.textContent === "Write my own").click();
    assert.equal(own.hidden, false);
    assert.equal(own.value, "evaluation batch");
    assert.ok(english.textContent.includes(definition));
    assert.equal(korean.querySelector('input[type="text"]').value, "");
    own.value = "eval batch";
    own.dispatchEvent(new Event("input"));
    assert.ok(english.textContent.includes("eval batch already exists"));
    own.value = "STRASSE";
    own.dispatchEvent(new Event("input"));
    assert.ok(english.textContent.includes(definition));
    assert.deepEqual(requests.map(r => r.path), ["state"]);

    assert.equal(document.getElementById("ask-name").hidden, false);
    button(meanings, "Save both names").click();
    assert.equal(document.activeElement.id, "person");
    assert.equal(requests.length, 1);
    document.getElementById("person").value = "Page Reviewer";
    button(meanings, "Save both names").click();
    await until(() => document.querySelector(".saved"));
    assert.deepEqual(requests.slice(1).map(r => r.path), ["reviewer", "decision"]);
    assert.deepEqual(requests.at(-1).body.values.names, ["evaluation batch", "alert preview"]);
    assert.equal(document.getElementById("ask-name").hidden, true);
    assert.ok(document.getElementById("reviewer").textContent.includes("Page Reviewer"));
    button(document, "Change").click();
    await until(() => !document.querySelector(".saved"));
    assert.equal(document.getElementById("ask-name").hidden, true);
  } finally {
    dom.window.close();
  }
}
exercise().catch(error => { console.error(error); process.exitCode = 1; });
