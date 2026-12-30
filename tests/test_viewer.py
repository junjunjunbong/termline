import gzip
import hashlib
import json
import shutil
import subprocess

import pytest

from termline import api, query
from termline.graph import connect


def test_live_export_names_its_engine_and_store(project, tmp_path):
    fresh = tmp_path / "live.json.gz"
    api.export(project.store, fresh, live=True)
    with gzip.open(fresh, "rt") as stream:
        data = json.load(stream)
    run = data["translation_run"]
    assert set(run) == {"engine", "engine_version", "unplanned", "nodes", "edges"}
    assert (run["engine"], run["engine_version"]) == ("termline-js", "1")
    assert data["meta"]["store_sha256"] == hashlib.sha256(project.store.read_bytes()).hexdigest()
    # The export starts from the local decisions, so replaying it has something left to resolve.
    local = {(e["src"], e["dst"]) for e in run["edges"]["DECIDED_BY"]}
    plan = api.plan(project.store, "name-the-batch", translation_links=False)
    assert {(m["id"], m["rule"]) for m in plan["mentions"]} <= local
    assert all(not e["props"] for e in run["edges"]["DECIDED_BY"])
    assert all(type(e["props"]["consistent"]) is bool for e in run["edges"]["TRANSLATION_OF"])


def ordered(path):
    """The export, after checking that evidence follows the plans and every other object has sorted keys."""
    objects = []

    def pairs(items):
        objects.append([key for key, _ in items])
        return dict(items)
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        data = json.load(stream, object_pairs_hook=pairs)
    planned = dict.fromkeys(m["id"] for plan in data["plans"].values() for m in plan["mentions"])
    evidence = [mention for mention in planned if mention in data["evidence"]]
    assert list(data["evidence"]) == evidence
    assert all(keys == sorted(keys) for keys in objects if keys != evidence)
    return data


def test_export_is_reproducible_with_evidence_in_plan_order(project, tmp_path):
    first, second = tmp_path / "live.json.gz", tmp_path / "again" / "live.json.gz"
    for path in (first, second):
        api.export(project.store, path, live=True, drafts=[("drafts/drift.md", "en", "Read the score guide.\n")])
    assert first.read_bytes() == second.read_bytes()
    data = ordered(first)
    with connect(project.store) as db:
        evidence = query.Evidence(db)
        assert data["evidence"] == {mention: json.loads(json.dumps(evidence.why(mention))) for mention in data["evidence"]}


@pytest.mark.parametrize("name", ["k8s-current", "quickstart"])
def test_shipped_exports_keep_evidence_in_plan_order(name):
    assert ordered(f"web/data/{name}.json.gz")["evidence"]


def test_live_engine_matches_shipped_plans():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is needed to replay the shipped exports.")
    subprocess.run([node, "web/tools/check_live.mjs"], check=True, timeout=120)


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
    with connect("stores/k8s-current.db") as db:
        for linked, viewer in zip((True, False), json.loads(result.stdout)):
            plan = query.plan(db, "master=control plane", translation_links=linked)
            assert viewer["counts"] == plan["counts"]
            assert viewer["rows"] == [[m[k] for k in ("id", "action", "rule", "replacement", "concept")]
                                      for m in plan["mentions"]]


def test_aligned_kubernetes_mentions_have_source_context():
    with gzip.open("web/data/k8s-current.json.gz", "rt") as file:
        data = json.load(file)
    with connect("stores/k8s-current.db") as db:
        aligned = {r["id"] for r in db.execute(
            "SELECT DISTINCT m.id FROM mentions m JOIN translation_links l ON l.passage_id = m.passage_id")}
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
