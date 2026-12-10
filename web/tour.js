import {h} from "./ui.js";

// A five-step walkthrough of the One rename screen. Each step points at an element the story renders.
const KEY = "termline.tour";
const steps = [
  {target: ".story-hero", title: "One vocabulary change",
    text: "The team renamed one concept in every language. The graph below shows each sentence that mentions it."},
  {target: '.story-node[data-role="linked"]', title: "A sentence follows its source",
    text: "This sentence is linked to an English sentence that already uses the new name, so termline renames it automatically."},
  {target: ".story-inspector .trial-button", title: "Remove the link",
    text: "Press this button. Relate reruns the plan in your browser without the link, and the sentence goes to a person. " +
      "Press it again to restore the link."},
  {target: '.story-node[data-role="literal"]', also: '.story-node[data-role="review"]', title: "Not every match changes",
    text: "A command-line flag keeps its fixed spelling. A sentence whose scope is unclear is left to its owner."},
  {target: "#screens", title: "Inspect the rest",
    text: "Change plan lists every occurrence. Evidence shows the graph path behind one verdict. " +
      "Switch the dataset to Kubernetes for real documentation."},
];
let index = -1;
let card = null;
let marked = [];

export function tourSeen() {
  try { return localStorage.getItem(KEY) === "done"; } catch { return false; }
}

export function startTour() {
  index = 0;
  draw(true);
}

// The app replaces the screen on every render; point the open step at the new elements.
export function refreshTour() {
  if (index >= 0) draw(false);
}

function onKey(event) {
  if (event.key === "Escape") closeTour();
}

export function closeTour() {
  if (index < 0) return;
  index = -1;
  highlight([]);
  card?.remove();
  card = null;
  document.removeEventListener("keydown", onKey);
  window.removeEventListener("resize", refreshTour);
  try { localStorage.setItem(KEY, "done"); } catch { /* the tour reopens next visit */ }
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

function draw(moved) {
  const step = steps[index];
  const targets = [step.target, step.also].filter(Boolean).flatMap(selector => [...document.querySelectorAll(selector)]);
  if (!targets.length) {
    // The visitor left the story screen; the remaining steps have nothing to point at.
    if (!moved) return closeTour();
    if (index < steps.length - 1) return go(1);
    return closeTour();
  }
  highlight(targets);
  if (!card || !document.body.contains(card)) {
    card = h("div", {class: "tour", role: "dialog", "aria-labelledby": "tour-title"});
    document.body.append(card);
    document.addEventListener("keydown", onKey);
    window.addEventListener("resize", refreshTour);
  }
  const last = index === steps.length - 1;
  card.replaceChildren(
    h("div", {class: "tour-head"},
      h("span", {class: "tour-count"}, "Step " + (index + 1) + " of " + steps.length),
      h("button", {class: "tour-close", type: "button", "aria-label": "Close the tour", onclick: closeTour}, "×")),
    h("h2", {id: "tour-title", tabindex: "-1"}, step.title),
    h("p", {}, step.text),
    h("div", {class: "tour-actions"},
      index ? h("button", {class: "tour-back", type: "button", onclick: () => go(-1)}, "Back")
        : h("button", {class: "tour-back", type: "button", onclick: closeTour}, "Skip tour"),
      h("button", {class: "tour-next", type: "button", onclick: () => last ? closeTour() : go(1)}, last ? "Finish" : "Next")));
  place(targets, moved);
  if (moved) card.querySelector("#tour-title").focus({preventScroll: true});
}

// Place the card below the first target, or above it near the bottom of the page, then scroll both into view.
function place(targets, moved) {
  const view = document.documentElement;
  const width = Math.min(340, view.clientWidth - 24);
  card.style.width = width + "px";
  const box = targets[0].getBoundingClientRect();
  const top = box.top + window.scrollY, bottom = box.bottom + window.scrollY;
  const height = card.offsetHeight;
  const below = bottom + 14 + height <= view.scrollHeight || top - 14 - height < 0;
  const y = below ? bottom + 14 : top - 14 - height;
  // Past the right edge of the content, line the card up with the target's right side instead of its left.
  const edge = Math.min(view.clientWidth - 12, document.querySelector("main")?.getBoundingClientRect().right ?? Infinity);
  const start = box.left + width > edge ? box.right - width : box.left;
  const x = Math.min(Math.max(12, start + window.scrollX), window.scrollX + view.clientWidth - width - 12);
  card.style.top = y + "px";
  card.style.left = x + "px";
  if (!moved) return;
  const from = Math.min(top, y), to = Math.max(bottom, y + height);
  const scroll = to - from < window.innerHeight - 40 ? from - (window.innerHeight - (to - from)) / 2 : from - 80;
  if (Math.abs(window.scrollY - scroll) > 4) window.scrollTo({top: Math.max(0, scroll), behavior: "smooth"});
}
