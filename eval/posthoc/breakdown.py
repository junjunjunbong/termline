# Post-hoc descriptive breakdown of the registered result (not a registered metric): the action each Test 1 and Test 2 rename row received.
# Run from the repository root: TERMLINE_SCORED_RUN=1 uv run python eval/posthoc/breakdown.py
import sys, collections, json
sys.path.insert(0, ".")
from eval.run import frozen_tables, read_raw
from eval.score import labels, Decisions
from eval.predict import FULL, ABLATION
tables, _ = frozen_tables()
rows = labels(tables)
batches = list(read_raw("eval/results/registered/predictions.jsonl.gz"))
out = {}
for method in (FULL, ABLATION):
    dec = Decisions(batches, method)
    for task in ("translation", "rename"):
        c = collections.Counter()
        for r in rows:
            if r.task != task: continue
            acts = dec.lines[r.point]
            if "rename" in acts: c["rename"] += 1
            elif "review" in acts: c["review"] += 1
            elif acts & {"keep", "unrelated"}: c["keep or unrelated"] += 1
            else: c["no mention"] += 1
        out[f"{method} / {task}"] = dict(c)
print(json.dumps(out, indent=1))
