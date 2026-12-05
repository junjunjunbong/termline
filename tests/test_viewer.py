import gzip
import json
import shutil
import subprocess

import pytest

from termline import query
from termline.graph import connect


def test_viewer_dom():
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require.resolve('jsdom')"], capture_output=True).returncode:
        pytest.skip("Expose jsdom through NODE_PATH to run the viewer DOM checks.")
    subprocess.run([node, "web/tools/check_viewer.cjs"], check=True, timeout=120)


def test_exported_link_switch_matches_both_kubernetes_plans():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is needed to compare the viewer with the store.")
    result = subprocess.run([node, "--input-type=module", "-e", """
        import {readFileSync} from "node:fs";
        import {gunzipSync} from "node:zlib";
        import {withoutLinks} from "./web/plan.js";
        const data = JSON.parse(gunzipSync(readFileSync("web/data/k8s-current.json.gz")));
        const linked = Object.values(data.plans)[0];
        const plans = [linked, withoutLinks(linked, data.evidence)];
        console.log(JSON.stringify(plans.map(p => ({counts: p.counts, rows: p.mentions.map(m =>
          [m.id, m.action, m.rule, m.replacement, m.concept])}))));
    """], capture_output=True, text=True, check=True)
    with connect("stores/k8s-current.rl") as db:
        for linked, viewer in zip((True, False), json.loads(result.stdout)):
            plan = query.plan(db, "master=control plane", translation_links=linked)
            assert viewer["counts"] == plan["counts"]
            assert viewer["rows"] == [[m[k] for k in ("id", "action", "rule", "replacement", "concept")]
                                      for m in plan["mentions"]]


def test_aligned_kubernetes_mentions_have_source_context():
    with gzip.open("web/data/k8s-current.json.gz", "rt") as file:
        data = json.load(file)
    with connect("stores/k8s-current.rl") as db:
        aligned = {r["id"] for r in db.execute(
            "MATCH (m:Mention)-[:IN]->(:Passage)-[:TRANSLATION_OF]->(:Passage) RETURN DISTINCT m.id AS id")}
    assert aligned <= data["evidence"].keys()
    plan = next(iter(data["plans"].values()))
    assert plan["translation_comparison"]
    for m in plan["mentions"]:
        if m["id"] not in aligned:
            continue
        graph = data["evidence"][m["id"]]
        for pid, spans in m["source_highlights"].items():
            text = next(n["text"] for n in graph["nodes"] if n["id"] == pid)
            assert all(0 <= start < end <= len(text) for start, end in spans)
