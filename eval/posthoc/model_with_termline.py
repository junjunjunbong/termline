"""Compare frozen occurrence decisions with archived rewrites without making model calls."""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from eval.alone import inputs, report, responses
from eval.alone.calls import run_lock
from eval.baselines import BLIND, SKIP
from eval.predict import FULL, ROOT
from eval.run import EVAL, read_raw, require_release

GUARDED = "model edits guarded by termline"
CARDS = "termline with model answers on review cards"
REGISTERED = EVAL / "results/registered/predictions.jsonl.gz"


def archived_lines(answers, doc):
    prompt = inputs.prompt_bytes(answers / "prompts", doc)
    lines = inputs.target_lines(prompt, doc["target_lines"])
    _, raw, failure = report.read_answer(answers, doc)
    return lines, raw, failure


def position(row):
    return row["line"], row["col"]


def model_span(opcodes, lo, hi):
    """Project a changed occurrence into the rewritten line, including internal insertions.

    A replacement with no aligned interior belongs to its first original
    character. Deletions project to an empty span.
    """
    left, right = 0, opcodes[-1][4]
    for tag, a, b, x, y in opcodes:
        if a < lo <= b:
            left = x + lo - a if tag == "equal" else y
        if a <= hi < b:
            right = x + hi - a if tag == "equal" else (x if hi == a else y)
            break
    return left, right


def rewrite(line, changes):
    end = len(line)
    for lo, hi, replacement in sorted(changes, reverse=True):
        if not 0 <= lo <= hi <= end:
            raise ValueError("Overlapping or invalid edits in the combined English line.")
        line = line[:lo] + replacement + line[hi:]
        end = lo
    return line


def spelling_after_edits(doc, lines, rewrites):
    raw = json.dumps({"rename": [{"line": n, "new": s} for n, s in rewrites.items()], "uncertain": []}).encode()
    result, _, failure = responses.predictions(doc, lines, raw)
    if failure:
        raise ValueError(failure)
    return result["spelling"]


def combinations(doc, lines, plan, model, edits):
    """Select each action at its original coordinate and check both combined English texts."""
    frozen = {position(m): m for m in plan}
    alone = {position(m): m for m in model["mentions"]}
    guarded = {**alone}
    cards = {**frozen}
    restore, accept = defaultdict(list), defaultdict(list)
    alignments = {}
    for p, mention in frozen.items():
        if p not in alone or alone[p]["surface"] != mention["surface"]:
            raise ValueError("Archived model mapping does not cover a frozen occurrence.")
        action = mention["action"]
        if action == "keep":
            guarded[p] = mention
        elif action == "review":
            cards[p] = alone[p]
        if doc["language"] != "en":
            continue
        n, col = p
        old = lines[n-1]
        lo, hi = col-1, col-1 + len(mention["surface"])
        if old[lo:hi] != mention["surface"]:
            raise ValueError("The frozen English spelling differs from the original line.")
        if action == "rename":
            accept[n].append((lo, hi, mention["replacement"]))
        elif action in {"keep", "review"} and alone[p]["action"] == "rename":
            new = edits[n]
            if n not in alignments:
                alignments[n] = SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
            x, y = model_span(alignments[n], lo, hi)
            if action == "keep":
                restore[n].append((x, y, old[lo:hi]))
            else:
                accept[n].append((lo, hi, new[x:y]))
    guarded_spellings, card_spellings = [], []
    if doc["language"] == "en":
        guarded_lines = {n: rewrite(new, restore[n]) for n, new in edits.items()}
        card_lines = {n: rewrite(lines[n-1], changes) for n, changes in accept.items()}
        guarded_spellings = spelling_after_edits(doc, lines, guarded_lines)
        card_spellings = spelling_after_edits(doc, lines, card_lines)
    return (dict(mentions=list(guarded.values()), spelling=guarded_spellings),
            dict(mentions=list(cards.values()), spelling=card_spellings))


def scored(answers, fixture=False):
    if not fixture:
        require_release()
    with run_lock(answers, shared=True):
        manifest = inputs.read_manifest(answers / "prompts")
        if manifest["fixture"] is not fixture:
            raise ValueError("Use --fixture only with fixture prompts.")
        tables = inputs.tables_for(fixture)
        batches = report.reference_batches(tables, fixture)
        original = report.compare(answers, manifest, tables, batches)
        # The frozen report accepts fixed method names. Use its two baseline
        # slots in a separate pass, then publish those rows under their own names.
        augmented = {b["rev"]: {**b, "methods": {**b["methods"],
                     BLIND: {"mentions": [], "spelling": []}, SKIP: {"mentions": [], "spelling": []}}}
                     for b in batches}
        for doc in manifest["documents"]:
            lines, raw, failure = archived_lines(answers, doc)
            model, _, failure = responses.predictions(doc, lines, raw, failure)
            edits = {} if failure else responses.parse_answer(raw, len(lines))[0]
            methods = augmented[doc["revision"]]["methods"]
            plan = [m for m in methods[FULL]["mentions"] if m["path"] == doc["path"]]
            for slot, combined in zip((BLIND, SKIP), combinations(doc, lines, plan, model, edits)):
                for kind, rows in combined.items():
                    methods[slot][kind].extend(rows)
        combined = report.compare(answers, manifest, tables, augmented.values())
        for slot, name in ((BLIND, GUARDED), (SKIP, CARDS)):
            for task in ("test1", "test2"):
                original[task]["methods"][name] = combined[task]["methods"][slot]
            original["reviews"][name] = combined["reviews"][slot]
        return original


# Preserve words and punctuation in spaced scripts. In Japanese and Chinese,
# a whitespace-delimited token can be a whole sentence. Split at script changes
# and individual ideographs so the output can identify a changed spelling.
TOKENS = re.compile(r"[\u30a0-\u30ff]+|[\u3040-\u309f]+|[\u3400-\u9fff]|"
                    r"(?:(?![\u3040-\u30ff\u3400-\u9fff])\w)+|\s+|.", re.S)


def replaced_spans(old, new):
    a, b = TOKENS.findall(old), TOKENS.findall(new)
    for tag, i, j, x, y in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag != "equal":
            yield "".join(a[i:j]), "".join(b[x:y])


def label_free(answers, batches, policy, store_languages):
    """Use frozen predictions as the inventory, including the baseline's old-term lines."""
    from termline.guard import edit_findings

    with run_lock(answers, shared=True):
        # The prompt hashes in the archive suffice here. This inventory needs
        # neither the original prompt template nor any vocabulary or scoring table.
        manifest = json.loads((answers / "prompts/manifest.json").read_bytes())
        methods = {b["rev"]: b["methods"] for b in batches}
        changed, failures = [], []
        spans, outside, guard_counts, pairs = Counter(), Counter(), {}, Counter()
        for doc in manifest["documents"]:
            rev, path, lang = doc["revision"], doc["path"], doc["language"]
            if doc["id"] != inputs.document_id(rev, path):
                raise ValueError("The archived document ID disagrees with its revision and path.")
            lines, raw, failure = archived_lines(answers, doc)
            edits = {}
            if failure is None:
                try:
                    edits, _ = responses.parse_answer(raw, len(lines))
                except (ValueError, RecursionError) as exc:
                    failure = str(exc)
            if failure:
                failures.append(dict(revision=rev, path=path, reason=failure))
            known = {m["line"] for m in methods[rev][BLIND]["mentions"] if m["path"] == path}
            planned = defaultdict(list)
            for m in methods[rev][FULL]["mentions"]:
                if m["path"] == path and m["action"] in {"keep", "review"}:
                    planned[m["line"]].append(m)
            counts = guard_counts.setdefault(lang, Counter(kept_spelling=0, needs_review=0))
            for n, old in enumerate(lines, 1):
                new = edits.get(n, old)
                pairs[lang] += 1
                counts.update(f["kind"] for f in edit_findings(old, new, lang, policy, path))
                if new == old:
                    continue
                if n not in known:
                    outside[lang] += 1
                    spans.update((lang, a, b) for a, b in replaced_spans(old, new))
                matches = SequenceMatcher(None, old, new, autojunk=False).get_matching_blocks()
                for m in planned[n]:
                    token = re.compile(re.escape(m["surface"])).match(old, m["col"] - 1)
                    if not token:
                        raise ValueError("Frozen occurrence does not match the archived prompt.")
                    if responses.aligned_span(matches, token) is None:
                        changed.append(dict(revision=rev, path=path, lang=lang, line=n, col=m["col"],
                                            surface=m["surface"], action=m["action"], rule=m["rule"],
                                            before=old, after=new))
    return dict(changed_positions=changed, lines_without_old_term=dict(sorted(outside.items())),
                replacements=[dict(lang=lang, old=a, new=b, count=count)
                              for (lang, a, b), count in sorted(spans.items())],
                guard_counts=guard_counts, store_languages=sorted(store_languages),
                line_pairs=dict(sorted(pairs.items())), failed_answers=failures)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("label-free", "scored"))
    parser.add_argument("--answers", type=Path, default=EVAL / "alone/run")
    parser.add_argument("--fixture", action="store_true", help="Score a synthetic answer archive.")
    parser.add_argument("--json", action="store_true", help="Print scored results as JSON.")
    args = parser.parse_args()
    if args.mode == "scored":
        result = scored(args.answers, args.fixture)
        if not args.json:
            heading = "# Post-hoc fixture comparison" if args.fixture else "# Post-hoc comparison using archived answers"
            _, _, body = report.format_report(result, args.fixture).partition("\n")
            print(heading + "\n" + body, end="")
            return
    else:
        if args.fixture:
            parser.error("Label-free mode requires the registered prediction archive.")
        from termline.check import DraftPolicy
        from termline.graph import connect
        from termline.project import Project
        from termline.similarity import Catalog
        project = Project(ROOT / "packs/kubernetes")
        with connect(project.store) as db:
            policy = DraftPolicy(db, Catalog(db))
            languages = [r["lang"] for r in db.execute("MATCH (t:Term) RETURN DISTINCT t.lang AS lang")]
            result = label_free(args.answers, read_raw(REGISTERED), policy, languages)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
