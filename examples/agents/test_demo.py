"""Offline regression checks for the public recording and replay paths."""

import json
import shutil
import sys
from decimal import Decimal
from types import SimpleNamespace

import pytest
import run
from scene import BASE, BRIEFS, CONDITIONS, ROLES, TOOLS, execute, read_json
from score import Names, measure_run
from scripted import ScriptedClient

from termline import api


@pytest.fixture(scope="module")
def recording(tmp_path_factory):
    folder = tmp_path_factory.mktemp("field-photo") / "rehearsal"
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(run, "RUNS", folder.parent)
        patch.setitem(sys.modules, "anthropic", None)
        patch.delenv("ANTHROPIC_API_KEY", raising=False)
        run.main(["--scripted", "--run-id", folder.name])
    return folder


def test_full_comparison(recording):
    metrics = read_json(recording / "metrics.json")
    manifest = read_json(recording / "manifest.json")
    assert manifest["source"] == metrics["source"] == "scripted"
    assert metrics["estimated_usd"] == manifest["estimated_usd"]
    assert {k: metrics["usage"][k] for k in manifest["usage"]} == manifest["usage"]
    assert "Scripted rehearsal" in (recording / "report.md").read_text()
    prompts = {}
    for condition in CONDITIONS:
        for role in ROLES:
            turns = read_json(recording / condition / f"{role}.json")
            first = turns[0]["request"]
            assert first["messages"][0]["content"].startswith(BRIEFS[role])
            assert first["messages"] == prompts.setdefault(role, first["messages"])
            assert first.get("tools") == (TOOLS if condition == "termline" else None)
            assert ("농장 성공률 (deprecated)" in first["system"]) == (condition == "prompt")
            if condition == "none":
                assert first["system"] == BASE
            for i, turn in enumerate(turns):
                assert turn["request"]["model"] == run.SONNET
                assert turn["request"]["max_tokens"] == run.MAX_TOKENS
                assert "temperature" not in turn["request"]
                if turn["tools"]:
                    messages = turns[i + 1]["request"]["messages"]
                    assert messages[-2]["content"] == turn["response"]["content"]
                    results = messages[-1]["content"]
                    assert [r["tool_use_id"] for r in results] == [t["id"] for t in turn["tools"]]
                    assert [json.loads(r["content"]) for r in results] == [
                        t["result"] for t in turn["tools"]
                    ]
            if condition == "termline":
                assert (
                    turns[-2]["tools"][-1]["input"]["text"] == turns[-1]["response"]["content"][0]["text"]
                )

    none, prompt, team = (metrics["conditions"][c] for c in CONDITIONS)
    assert none["concepts"]["photo-recall"]["distinct"] == 3
    assert (
        prompt["concepts"]["photo-recall"]["distinct"] == team["concepts"]["photo-recall"]["distinct"] == 2
    )
    assert [
        none["counts"][k] for k in ("deprecated", "forbidden", "unregistered", "undefined_abbreviation")
    ] == [3, 1, 1, 1]
    assert none["korean"] == {
        "accepted_mentions": 3,
        "mentions": 4,
        "consistent_shared": 3,
        "shared": 4,
        "consistent_required": 1,
        "required": 2,
    }
    assert team["proposal_status"] == {"existing": 1, "pending": 1}
    assert team["counts"]["synonym_drift"] == 1
    assert not none["proposals"] and not prompt["proposals"]


def test_real_store_and_keep_forms(recording, tmp_path):
    import gzip

    store = recording / "team.db"
    hit = api.lookup(store, "field hit rate", "ko")["matches"][0]
    assert hit["use"]["ko"] == "포장 단위 질병 재현율"
    assert set(hit["keep_forms"]) == {"field_hit", "field-hit-rate.csv"}
    out = tmp_path / "graph.json.gz"
    api.export(store, out)
    with gzip.open(out, "rt", encoding="utf-8") as handle:
        graph = json.load(handle)
    assert len(graph["concepts"]) == 8
    assert {(p["proposed_by"], p["status"]) for p in graph["proposals"]} == {
        ("methods", "existing"),
        ("summary", "pending"),
    }
    names = Names(recording / "project", store)
    body = "field_hit in field-hit-rate.csv and photo_hit. Field disease recall was recorded twice: field disease recall."
    assert [m["concept"] for m in names.measure(body, "en")["mentions"]] == ["field-recall", "field-recall"]
    ko = names.measure("질병 사진에서 disease recall과 사진 단위 질병 재현율을 비교했다.", "ko")
    assert [m["language"] for m in ko["mentions"]] == ["en", "ko"]


def test_replay_uses_raw_turns(recording, tmp_path, monkeypatch, capsys):
    folder = tmp_path / "copy"
    shutil.copytree(recording, folder, ignore=shutil.ignore_patterns(
        "metrics.json", "report.md", "*.db", "*.db-wal", "*.db-shm", "*.rl"))
    monkeypatch.setattr(run, "RUNS", tmp_path)
    monkeypatch.setitem(sys.modules, "anthropic", None)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    run.main(["--replay", "copy"])
    assert (folder / "metrics.json").read_bytes() == (recording / "metrics.json").read_bytes()
    assert (folder / "report.md").read_bytes() == (recording / "report.md").read_bytes()
    assert capsys.readouterr().out == (folder / "report.md").read_text()

    path = folder / "termline" / "summary.json"
    turns = read_json(path)
    turns[-1]["response"]["content"][0]["text"] += "!"
    path.write_text(json.dumps(turns))
    with pytest.raises(ValueError, match="last successful check"):
        measure_run(folder)


def test_unchecked_return_then_revision(recording, tmp_path):
    texts = ["Unchecked paragraph.", "Old text.", "Revised text.", "Revised text.", "Revised text."]
    responses = []
    for i, text in enumerate(texts):
        check = i in (1, 3)
        block = (
            {"type": "tool_use", "id": f"toolu_{i}", "name": "termline_check", "input": {"text": text}}
            if check
            else {"type": "text", "text": text}
        )
        responses.append(
            {
                "content": [block],
                "stop_reason": "tool_use" if check else "end_turn",
                "model": run.SONNET,
                "usage": {"input_tokens": 1, "output_tokens": 1},
            }
        )

    def create(**request):
        return SimpleNamespace(model_dump=lambda **kwargs: responses.pop(0))

    path = tmp_path / "methods.json"
    run.deliver(
        SimpleNamespace(messages=SimpleNamespace(create=create)),
        run.Budget(run.Settings()),
        recording / "team.db",
        "termline",
        "methods",
        BASE,
        BRIEFS["methods"],
        path,
    )
    turns = read_json(path)
    assert len(turns) == len(texts)
    assert all("last checked paragraph" in turns[i]["request"]["messages"][-1]["content"] for i in (1, 3))
    with pytest.raises(ValueError):
        execute(recording / "team.db", "summary", "termline_check", {"text": "ok", "lang": "en"})


def test_cap_protects_first_and_later_requests(tmp_path):
    client = ScriptedClient()
    folder = tmp_path / "low-budget"
    with pytest.raises(ValueError, match="before request"):
        run.record(folder, client, run.Settings(max_usd=Decimal("0.01")), "scripted")
    assert client.calls == 0
    assert read_json(folder / "manifest.json")["state"] == "incomplete"
    with pytest.raises(ValueError, match="incomplete"):
        measure_run(folder)
    with pytest.raises(FileExistsError):
        run.record(folder, client, run.Settings(), "scripted")

    full = run.Budget(run.Settings())
    one_reservation = full.dollars(full.context, run.MAX_TOKENS)
    with pytest.raises(ValueError, match="before request"):
        run.record(tmp_path / "one-call", client, run.Settings(max_usd=one_reservation), "scripted")
    assert client.calls == 1
    with pytest.raises(ValueError, match="at most 3"):
        run.Settings(max_usd=Decimal("3.01"))
    assert run.Settings(run.HAIKU, 0.3).request_settings()["extra_body"] == {"temperature": 0.3}
    with pytest.raises(ValueError, match="provider-controlled"):
        run.Settings(temperature=0.3)


def test_truncation_is_recorded_without_retry(tmp_path):
    class Truncated(ScriptedClient):
        def create(self, **request):
            raw = super().create(**request).model_dump()
            raw["stop_reason"] = "max_tokens"
            return SimpleNamespace(model_dump=lambda **kwargs: raw)

    client = Truncated()
    folder = tmp_path / "cut-short"
    with pytest.raises(ValueError, match="max_tokens"):
        run.record(folder, client, run.Settings(), "scripted")
    assert client.calls == 1
    assert read_json(folder / "none" / "methods.json")[0]["response"]["stop_reason"] == "max_tokens"
    assert read_json(folder / "manifest.json")["usage"]["output_tokens"] > 0
