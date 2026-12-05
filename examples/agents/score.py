"""Frozen Test 3 metrics. All conditions use the same project snapshot and checker."""

import re
from collections import Counter
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from scene import (
    CAVEAT,
    CONDITIONS,
    ROLES,
    SCORES,
    build_store,
    draft_text,
    execute,
    keep_forms,
    read_json,
    rows,
)

from termline import api


class Names:
    """Count registered names even when check quite correctly returns no finding."""

    def __init__(self, project, store):
        self.store = store
        self.terms = sorted(rows(project, "terms"), key=lambda t: -len(t["text"]))
        variants = []
        for i, term in enumerate(self.terms):
            words = list(map(re.escape, term["text"].split()))
            if term["lang"] == "en":
                form = r"(?:\s+|-)".join(words)
                # Count regular plurals of the project's English count nouns.
                if words[-1] in {"photograph", "photo", "label", "field", "threshold", "subset", "rate"}:
                    form += "s?"
                form = r"(?<!\w)" + form + r"(?!\w)"
            else:
                form = r"(?<![가-힣\w])" + r"\s*".join(words)
            variants.append(f"(?P<t{i}>{form})")
        self.pattern = re.compile("|".join(variants), re.IGNORECASE | re.ASCII)
        self.literals = re.compile("|".join(map(re.escape, keep_forms(project))))
        self.resolve = lru_cache(maxsize=None)(self._resolve)

    def _resolve(self, text, lang):
        matches = api.lookup(self.store, text, lang)["matches"]
        exact = [m for m in matches if m["query_status"] != "unknown"]
        if len(exact) != 1:
            raise ValueError(f"Expected one registered concept for {text!r}")
        return exact[0]

    def measure(self, text, lang):
        checked = api.check(self.store, text, lang)
        protected = [m.span() for m in self.literals.finditer(text)]

        def is_literal(lo, hi):
            return any(a <= lo and hi <= b for a, b in protected)

        findings = [f for f in checked["findings"] if not is_literal(f["start"], f["end"])]
        coins = [f for f in findings if f["kind"] == "unregistered" and f["concept_id"]]
        mentions = []
        for m in self.pattern.finditer(text):
            if is_literal(*m.span()) or any(f["start"] <= m.start() and m.end() <= f["end"] for f in coins):
                continue
            t = self.terms[int(m.lastgroup[1:])]
            hit = self.resolve(t["text"], t["lang"])
            mentions.append(
                {
                    "start": m.start(),
                    "end": m.end(),
                    "surface": m[0],
                    "name": t["text"],
                    "concept": hit["concept_id"],
                    "language": t["lang"],
                    "status": hit["query_status"],
                }
            )
        for f in coins:
            mentions.append(
                {
                    "start": f["start"],
                    "end": f["end"],
                    "surface": f["surface"],
                    "name": f["surface"].casefold(),
                    "concept": f["concept_id"],
                    "language": lang,
                    "status": "unregistered",
                }
            )
        return {
            "text": text,
            "mentions": sorted(mentions, key=lambda m: m["start"]),
            "check": checked,
            "counts": dict(Counter(f["kind"] for f in findings)),
        }


def accepted_korean(mention):
    return mention["language"] == "ko" and mention["status"] in {"preferred", "allowed"}


def score_condition(folder, concept_rows, names, condition):
    sections, proposals = {}, {}
    counts = Counter()
    usage = Counter(requests=0, input_tokens=0, output_tokens=0)
    for role, lang in ROLES.items():
        turns = read_json(folder / condition / f"{role}.json")
        checked_text = None
        for turn in turns:
            billed = turn["response"]["usage"]
            usage.update(
                requests=1, input_tokens=billed["input_tokens"], output_tokens=billed["output_tokens"]
            )
            for call in turn["tools"]:
                if call.get("is_error"):
                    continue
                if call["name"] == "termline_check":
                    checked_text = call["input"]["text"]
                if call["name"] == "termline_propose":
                    result = execute(names.store, role, call["name"], call["input"])
                    if any(result[k] != call["result"][k] for k in ("proposal_id", "status")):
                        raise ValueError(f"Proposal outcome differs from the {role} recording")
                    proposals[result["proposal_id"]] = {
                        "role": role,
                        **call["input"],
                        "id": result["proposal_id"],
                        "status": result["status"],
                    }
        response = turns[-1]["response"]
        draft = draft_text(response)
        if response["stop_reason"] != "end_turn" or not draft.strip():
            raise ValueError(f"Incomplete {condition}/{role} draft")
        if condition == "termline" and draft != checked_text:
            raise ValueError(f"Final {role} text differs from its last successful check")
        sections[role] = names.measure(draft, lang)
        counts.update(sections[role]["counts"])

    concepts = {}
    shared = consistently_shared = required_ok = 0
    for c in concept_rows:
        cid = c["id"]
        by_role = {
            r: [m for m in section["mentions"] if m["concept"] == cid] for r, section in sections.items()
        }
        all_names = sorted({m["name"] for mentions in by_role.values() for m in mentions})
        ko = by_role["summary"]
        english = bool(by_role["methods"] or by_role["results"])
        consistent = bool(ko) and all(accepted_korean(m) for m in ko)
        shared += int(english and bool(ko))
        consistently_shared += int(english and consistent)
        required_ok += int(cid in SCORES and consistent)
        concepts[cid] = {
            "label": c["name"],
            "distinct": len(all_names),
            "names": all_names,
            "by_role": {r: sorted({m["name"] for m in mentions}) for r, mentions in by_role.items()},
        }
    ko_mentions = sections["summary"]["mentions"]
    return {
        "concepts": concepts,
        "counts": dict(counts),
        "proposals": list(proposals.values()),
        "proposal_status": dict(Counter(p["status"] for p in proposals.values())),
        "korean": {
            "accepted_mentions": sum(map(accepted_korean, ko_mentions)),
            "mentions": len(ko_mentions),
            "consistent_shared": consistently_shared,
            "shared": shared,
            "consistent_required": required_ok,
            "required": len(SCORES),
        },
        "sections": sections,
        "usage": dict(usage),
    }


def measure_run(folder):
    manifest = read_json(folder / "manifest.json")
    if manifest["state"] != "complete":
        raise ValueError("This recording is incomplete. Inspect its manifest and turns.")
    project = folder / "project"
    with TemporaryDirectory() as tmp:
        store = Path(tmp) / "replay.rl"
        build_store(project, store)
        names = Names(project, store)
        concepts = rows(project, "concepts")
        conditions = {c: score_condition(folder, concepts, names, c) for c in CONDITIONS}
    total = Counter()
    for section in conditions.values():
        total.update(section["usage"])
    rates = manifest["price_usd_per_million"]
    cost = (
        Decimal(total["input_tokens"] * rates["input"] + total["output_tokens"] * rates["output"])
        / 1_000_000
    )
    return {
        "rules_version": 1,
        "source": manifest["source"],
        "caveat": CAVEAT,
        "usage": dict(total),
        "estimated_usd": str(cost),
        "conditions": conditions,
    }


def markdown(metrics):
    scripted = metrics["source"] == "scripted"
    title = "Scripted rehearsal · no model responses" if scripted else "Live Anthropic recording"
    usage = metrics["usage"]
    spend = (
        f"{usage['requests']} requests · {usage['input_tokens']} input + {usage['output_tokens']} output "
        f"tokens · estimated USD {metrics['estimated_usd']}"
    )
    if scripted:
        spend += " at simulated usage · billed USD 0"
    lines = [
        f"# Field photo audit · {title}",
        "",
        "Of the 40 diseased photos, 36 triggered an alert. What did each writer call that fraction?",
        "",
        "| Condition | Methods · EN | Results · EN | Summary · KO |",
        "|---|---|---|---|",
    ]

    def role_cells(concept):
        return [", ".join(s.replace("|", r"\|") for s in concept["by_role"][r]) or "—" for r in ROLES]

    for condition, score in metrics["conditions"].items():
        lines.append(f"| {condition} | " + " | ".join(role_cells(score["concepts"]["photo-recall"])) + " |")
    lines += [
        "",
        "The field-level fraction uses a different denominator. The team caught disease in 9 of 12 affected fields.",
        "A dash means the scorer found no name. An English name and its Korean translation count as two distinct names.",
        "",
        CAVEAT,
        "",
        spend,
        "",
        "| Condition | Deprecated | Forbidden | Coined | Undefined abbreviations | Proposals |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for condition, score in metrics["conditions"].items():
        n = score["counts"]
        statuses = ", ".join(f"{v} {k}" for k, v in sorted(score["proposal_status"].items())) or "0"
        lines.append(
            f"| {condition} | {n.get('deprecated', 0)} | {n.get('forbidden', 0)} | "
            f"{n.get('unregistered', 0)} | {n.get('undefined_abbreviation', 0)} | {statuses} |"
        )
    lines += [
        "",
        "| Condition | Accepted Korean uses | Consistent shared concepts | Both recall names in Korean |",
        "|---|---:|---:|---:|",
    ]
    for condition, score in metrics["conditions"].items():
        ko = score["korean"]
        lines.append(
            f"| {condition} | {ko['accepted_mentions']}/{ko['mentions']} | "
            f"{ko['consistent_shared']}/{ko['shared']} | "
            f"{ko['consistent_required']}/{ko['required']} |"
        )
    for condition, score in metrics["conditions"].items():
        lines += [
            "",
            f"## {condition}",
            "",
            "| Concept | Distinct names | Methods · EN | Results · EN | Summary · KO |",
            "|---|---:|---|---|---|",
        ]
        for c in score["concepts"].values():
            lines.append(f"| {c['label']} | {c['distinct']} | " + " | ".join(role_cells(c)) + " |")
        lines += ["", "<details><summary>Read the three final paragraphs</summary>"]
        for role, section in score["sections"].items():
            lines += ["", f"**{role.capitalize()}**", "", section["text"]]
        lines += ["", "</details>"]
    return "\n".join(lines) + "\n"
