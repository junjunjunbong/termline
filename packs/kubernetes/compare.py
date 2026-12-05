"""Compare a saved termline plan on stdin with the rebuilt pack, by stable mention ID."""

import json
import sys
from collections import Counter

from termline.api import plan
from termline.project import Project


def main():
    baseline = json.load(sys.stdin)
    project = Project("packs/kubernetes")
    current = plan(project.store, baseline["change"])
    if baseline["rev"] != current["rev"]:
        raise ValueError("The plans cover different corpus revisions")
    old, new = ({m["id"]: m for m in p["mentions"]} for p in (baseline, current))
    changed, rule_changes = [], Counter()
    for key in sorted(old.keys() & new.keys()):
        a, b = old[key], new[key]
        if a["action"] != b["action"]:
            changed.append(
                dict(
                    id=key,
                    path=b["path"],
                    line=b["line"],
                    col=b["col"],
                    before=a["action"],
                    after=b["action"],
                    old_rule=a["rule"],
                    new_rule=b["rule"],
                )
            )
        if a["rule"] != b["rule"]:
            rule_changes[a["rule"] + " → " + b["rule"]] += 1
    result = {
        "baseline_counts": baseline["counts"],
        "current_counts": current["counts"],
        "compared": len(old.keys() & new.keys()),
        "added": sorted(new.keys() - old.keys()),
        "removed": sorted(old.keys() - new.keys()),
        "action_changes": changed,
        "rule_changes": rule_changes,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(bool(result["added"] or result["removed"] or changed))


if __name__ == "__main__":
    raise SystemExit(main())
