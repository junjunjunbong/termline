import {h} from "./ui.js";

// A walkthrough of the overview: five steps for the Quickstart, three for Kubernetes. While it is open, the page
// outside the step's own control is inert, so a stray click cannot leave the screen and end the tour.
const keys = {quickstart: "termline.tour", k8s: "termline.tour.k8s"};
let KEY = keys.quickstart;
const linkRemoved = () => document.querySelector(".story-inspector .trial-button")?.textContent === "Restore the link";
const linkCut = () => Boolean(document.querySelector('.story-node[data-role="linked"].is-cut'));
const withheld = () => !document.querySelector(".story-inspector .trial-button");
const LINKED = '.story-node[data-role="linked"]', SOURCE = '.story-node[data-role="source"]';
const LINK_ROW = [LINKED, ".edge-label", SOURCE];
const reviewLabel = () => document.querySelector(".outcome-review")?.textContent.replace(/ →$/, "");
// Each target is a selector, or a list of selectors lit as one area. The first area places the card.
const quickstartSteps = [
  {targets: [".term-chips"], title: "One vocabulary change",
    text: () => "These chips are the change. The team renamed test batch to evaluation batch, and the Japanese and Korean " +
      "handbooks retire their own words for it. termline now decides, sentence by sentence, whether to rename, keep, or ask a person."},
  {targets: [LINK_ROW], title: "A Korean sentence follows its source",
    text: () => linkCut()
      ? "This Korean sentence still uses the old Korean term (test batch). It translates an English sentence that already says " +
        "evaluation batch, but that link is removed right now, so the sentence needs a person. With the link, termline renames it automatically."
      : "This Korean sentence still uses the old Korean term (test batch). It is linked as a translation of an English " +
        "sentence that already says evaluation batch, so termline renames it automatically. The Selected sentence panel explains it in English."},
  {targets: [".story-inspector", LINK_ROW], allow: ".story-inspector .trial-button", title: "Is the link really the reason?",
    text: () => withheld()
      ? "Withhold translation links is on in All mentions, so every translated sentence needs a person. Turn it off " +
        "after the tour to try removing just this link."
      : linkRemoved()
      ? "The lit parts changed. Without the link there is no evidence, so termline no longer renames the sentence. " +
        "Needs a person means it waits in the review page for someone to decide. Press Restore the link to undo, or Next."
      : "termline renamed this Korean sentence only because of its link to the English source. Check it: press " +
        "Remove this link and rerun. Relate, running in this page, recomputes the verdicts without that link."},
  {targets: [['.story-node[data-role="literal"]', '.story-node[data-role="review"]']], title: "Not every match changes",
    text: () => "The command-line flag --test-batch keeps its fixed spelling. The pilot sentence goes to its owner, " +
      "who must confirm the scope."},
  {targets: [".story-outcome", ".store-id"], title: "The whole rename at a glance",
    text: () => "This card counts every place that uses the old name: renamed, kept, or sent to a person. " +
      (reviewLabel() ? reviewLabel() + " opens the review page, where you settle them and approve the exact diff. " : "") +
      "See all lists every place with its reason. Dataset switches to the real Kubernetes docs. Take the tour replays this."},
];

// Numbers come from the screen, so the text follows the shipped snapshot.
const outcome = name => document.querySelector(".story-outcome")?.dataset[name] || "";
const gitLinks = () => document.querySelector('.reason-list a[href*="rule=git-ref"] b')?.textContent;
const k8sSteps = [
  {targets: [".story-outcome"], title: "The same rename on real docs",
    text: () => "Kubernetes renamed master to control plane in 2020. In its English and Korean docs, termline found " +
      outcome("total") + " places that use master. It renames " + outcome("renamed") + " of them automatically. " +
      "The rest stay as they are or wait for a person."},
  {targets: [".story-reasons"], title: "Most of them must not change",
    text: () => (gitLinks() ? "The largest group, " + gitLinks() + " places, is master inside Git links, where renaming " +
      "would break the link. " : "") + "Each row is one reason termline keeps the old name or asks a person. " +
      "Select a row after the tour to list its places."},
  {targets: [".outcome-link", ".store-id"], title: "Check any verdict",
    text: () => "See all lists every place with filters. Each row opens its evidence: the graph path behind the verdict " +
      "and the exact line in the Kubernetes docs at the pinned commit. Dataset switches back to the Quickstart walkthrough."},
];
let steps = quickstartSteps;

// The app picks the tour for its dataset; a dataset without one hides Take the tour.
export function chooseTour(dataset) {
  steps = dataset === "k8s" ? k8sSteps : quickstartSteps;
  KEY = keys[dataset] || keys.quickstart;
}
let index = -1;
let paused = false;
let card = null;
let spot = null;
let marked = [];

export function tourSeen() {
  try { return localStorage.getItem(KEY) === "done"; } catch { return false; }
}

export function startTour() {
  if (index < 0) listen(true);
  index = 0;
  paused = false;
  draw(true);
}

// The app replaces the screen on every render; point the open step at the new elements.
export function refreshTour() {
  if (index >= 0) draw(paused);
}

export function closeTour() {
  if (index < 0) return;
  index = -1;
  paused = false;
  highlight([]);
  card?.remove();
  spot?.remove();
  card = spot = null;
  listen(false);
  const start = document.querySelector("#tour-start");
  (start && !start.hidden ? start : document.querySelector("main"))?.focus({preventScroll: true});
  try { localStorage.setItem(KEY, "done"); } catch { /* the tour reopens next visit */ }
}

function onKey(event) {
  if (event.key === "Escape") return closeTour();
  if (event.key !== "Tab" || paused || !card) return;
  const allowed = steps[index].allow ? [...document.querySelectorAll(steps[index].allow)] : [];
  const items = [...card.querySelectorAll("button"), ...allowed].filter(el => !el.disabled);
  const at = items.indexOf(document.activeElement);
  event.preventDefault();
  items[at < 0 ? (event.shiftKey ? items.length - 1 : 0) : (at + (event.shiftKey ? -1 : 1) + items.length) % items.length]?.focus();
}

// Clicks outside the card and the step's own control do nothing while a step is shown.
function guard(event) {
  if (index < 0 || paused || !(event.target instanceof window.Node)) return;
  const target = event.target instanceof window.Element ? event.target : event.target.parentElement;
  if (card?.contains(target) || (steps[index].allow && target?.closest(steps[index].allow))) return;
  event.preventDefault();
  event.stopPropagation();
  if (event.type === "click") nudge();
}

function nudge() {
  card?.classList.remove("tour-nudge");
  void card?.offsetWidth;
  card?.classList.add("tour-nudge");
  card?.querySelector(".tour-hint")?.removeAttribute("hidden");
}

function listen(on) {
  const method = on ? "addEventListener" : "removeEventListener";
  for (const type of ["click", "mousedown", "pointerdown"]) document[method](type, guard, true);
  document[method]("keydown", onKey);
  window[method]("resize", refreshTour);
}

function highlight(targets) {
  for (const el of marked) el.classList.remove("tour-target");
  marked = targets;
  for (const el of marked) el.classList.add("tour-target");
}

function go(delta) {
  index += delta;
  draw(true);
}

function button(cls, label, onclick) {
  return h("button", {class: cls, type: "button", onclick}, label);
}

const SVG = "http://www.w3.org/2000/svg";
function svg(tag, attrs = {}) {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
  return node;
}

function ensureCard() {
  if (card && document.body.contains(card)) return;
  card = h("div", {class: "tour", role: "dialog", "aria-labelledby": "tour-title"});
  spot = svg("svg", {class: "tour-spot", "aria-hidden": "true"});
  document.body.append(spot, card);
}

// Someone left the overview, for example with the browser's back button. Keep the step for later.
function pause() {
  paused = true;
  highlight([]);
  ensureCard();
  spot.style.display = "none";
  card.classList.add("is-paused");
  card.style.cssText = "";
  card.replaceChildren(
    h("div", {class: "tour-head"}, h("span", {class: "tour-count"}, "Tour paused"),
      button("tour-close", "×", closeTour)),
    h("p", {}, "Step " + (index + 1) + " is on the overview."),
    h("div", {class: "tour-actions"}, button("tour-back", "End tour", closeTour),
      button("tour-next", "Back to the tour", () => { location.hash = "story"; })));
  card.querySelector(".tour-close").setAttribute("aria-label", "Close the tour");
}

function draw(moved) {
  const step = steps[index];
  const areas = step.targets.map(target => [target].flat().flatMap(selector => [...document.querySelectorAll(selector)]));
  if (!areas[0].length) return pause();
  const resumed = paused;
  paused = false;
  highlight(areas.flat());
  ensureCard();
  spot.style.display = "";
  card.classList.remove("is-paused", "tour-nudge");
  const last = index === steps.length - 1;
  card.replaceChildren(
    h("div", {class: "tour-head"},
      h("span", {class: "tour-count"}, "Step " + (index + 1) + " of " + steps.length),
      button("tour-close", "×", closeTour)),
    h("h2", {id: "tour-title", tabindex: "-1"}, step.title),
    h("p", {}, step.text()),
    h("p", {class: "tour-hint", hidden: true}, "Use Next or Back. Skip the tour to explore freely."),
    h("div", {class: "tour-actions"},
      index ? button("tour-back", "Back", () => go(-1)) : button("tour-back", "Skip tour", closeTour),
      button("tour-next", last ? "Finish" : "Next", () => last ? closeTour() : go(1))));
  card.querySelector(".tour-close").setAttribute("aria-label", "Close the tour");
  place(areas.filter(area => area.length), moved || resumed);
  if (moved || resumed) card.querySelector("#tour-title").focus({preventScroll: true});
}

const bounds = rects => ({left: Math.min(...rects.map(r => r.left)), right: Math.max(...rects.map(r => r.right)),
  top: Math.min(...rects.map(r => r.top)), bottom: Math.max(...rects.map(r => r.bottom))});
const overlaps = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;

// Dim the page except one hole per area, outlined in the accent colour. Overlapping holes merge into one.
function light(areas) {
  const pad = 10;
  let holes = areas.map(area => {
    const box = bounds(area.map(el => el.getBoundingClientRect()));
    return {left: box.left + window.scrollX - pad, right: box.right + window.scrollX + pad,
      top: box.top + window.scrollY - pad, bottom: box.bottom + window.scrollY + pad};
  });
  for (let merged = true; merged;) {
    merged = false;
    for (let i = 0; i < holes.length && !merged; i++) for (let j = i + 1; j < holes.length && !merged; j++) {
      if (overlaps(holes[i], holes[j])) {
        holes[i] = bounds([holes[i], holes[j]]);
        holes.splice(j, 1);
        merged = true;
      }
    }
  }
  spot.setAttribute("width", "0");
  spot.setAttribute("height", "0");
  const width = document.documentElement.scrollWidth, height = document.documentElement.scrollHeight;
  spot.setAttribute("width", width);
  spot.setAttribute("height", height);
  const r = 14;
  const round = b => `M${b.left + r} ${b.top}H${b.right - r}A${r} ${r} 0 0 1 ${b.right} ${b.top + r}V${b.bottom - r}` +
    `A${r} ${r} 0 0 1 ${b.right - r} ${b.bottom}H${b.left + r}A${r} ${r} 0 0 1 ${b.left} ${b.bottom - r}` +
    `V${b.top + r}A${r} ${r} 0 0 1 ${b.left + r} ${b.top}Z`;
  spot.replaceChildren(svg("path", {class: "tour-dim", "fill-rule": "evenodd", d: `M0 0H${width}V${height}H0Z` + holes.map(round).join("")}),
    ...holes.map(b => svg("path", {class: "tour-ring", d: round(b)})));
}

// Light up the areas, place the card below the first one (or above near the bottom of the page), then scroll into view.
function place(areas, moved) {
  light(areas);
  const view = document.documentElement;
  const box = bounds(areas[0].map(el => el.getBoundingClientRect()));
  const all = bounds(areas.flat().map(el => el.getBoundingClientRect()));
  const width = Math.min(360, view.clientWidth - 24);
  card.style.width = width + "px";
  const top = box.top + window.scrollY, bottom = box.bottom + window.scrollY;
  const height = card.offsetHeight;
  const below = bottom + 16 + height <= view.scrollHeight || top - 16 - height < 0;
  const y = below ? bottom + 16 : top - 16 - height;
  // Past the right edge of the content, line the card up with the area's right side instead of its left.
  const edge = Math.min(view.clientWidth - 12, document.querySelector("main")?.getBoundingClientRect().right ?? Infinity);
  const start = box.left + width > edge ? box.right - width : box.left;
  const x = Math.min(Math.max(12, start + window.scrollX), window.scrollX + view.clientWidth - width - 12);
  card.style.top = y + "px";
  card.style.left = x + "px";
  // Show every lit area with the card when they fit; otherwise the first area with the card.
  const fits = (from, to) => to - from < window.innerHeight - 40;
  let from = Math.min(all.top + window.scrollY, y), to = Math.max(all.bottom + window.scrollY, y + height);
  if (!fits(from, to)) { from = Math.min(top, y); to = Math.max(bottom, y + height); }
  // Leave the page where it is if what matters is already on screen. A redraw only needs the card in view.
  const visible = (a, b) => a >= window.scrollY + 8 && b <= window.scrollY + window.innerHeight - 8;
  if (moved ? visible(from, to) : visible(y, y + height)) return;
  const scroll = fits(from, to) ? from - (window.innerHeight - (to - from)) / 2 : y + height - window.innerHeight + 20;
  if (Math.abs(window.scrollY - scroll) > 4) window.scrollTo({top: Math.max(0, scroll), behavior: "smooth"});
}
