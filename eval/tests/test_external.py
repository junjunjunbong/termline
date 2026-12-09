"""Offline checks for the external CLI benchmark harness (no model calls)."""
import json

from eval.external import cli_translate as ct
from eval.external import compare

SEGS = [{"id": "a#1", "src": "Open the lineage view.", "terms": [["lineage view", "представление происхождения"]]},
        {"id": "a#2", "src": "Select a contract.", "terms": [["contract", "контракт"]]}]
GLOSSARY = [{"id": "t1", "source": "contract", "preferred": "контракт", "allowed": ["договор"]}]


def found_terms(store, text, tgt):
    return ["contract → контракт (also: договор)"] if "contract" in text else []


def test_only_the_condition_changes_terminology_access(monkeypatch):
    monkeypatch.setattr(ct, "term_lines", found_terms)
    prompts = {c: ct.prompt(c, SEGS, GLOSSARY, "en", "ru") for c in ct.PROMPT_CONDITIONS}
    assert "контракт" not in prompts["none"] and "termline" not in prompts["none"]
    assert "- contract → контракт (also: договор)" in prompts["glossary"]
    assert '"terms"' in prompts["oracle"] and "договор" not in prompts["oracle"]
    assert "termline_context" in prompts["termline"] and "контракт" not in prompts["termline"]
    tail = prompts["none"].split("Segments:")[1]
    assert tail == prompts["glossary"].split("Segments:")[1] == prompts["termline"].split("Segments:")[1]
    assert tail == prompts["termline2"].split("Segments:")[1]
    items = json.loads(prompts["inject"].split("Segments:")[1])
    assert "terms" not in items[0] and items[1]["terms"] == ["contract → контракт (also: договор)"]
    assert "termline_context once" in prompts["termline2"] and "termline_context" not in prompts["inject"]
    assert 'scope "text"' in prompts["termline3"] and "termline_context" not in prompts["termline3"]
    assert tail == prompts["termline3"].split("Segments:")[1] and ct.TOOLS["termline3"] == ("termline_lookup",)


def test_translations_take_the_final_json_after_narration():
    text = ('I will look up {terms} first.{"translations":[{"id":"a#1","text":"x"}]} then '
            '{"translations": [{"id": "a#1", "text": "Откройте"}, {"id": "a#2", "text": "Выберите"}]}')
    assert ct.translations(text, ["a#1", "a#2"]) == {"a#1": "Откройте", "a#2": "Выберите"}
    assert ct.translations('{"translations": [{"id": "a#1", "text": "x"}]}', ["a#1", "a#2"]) is None
    assert ct.translations("no json", ["a#1"]) is None


def test_each_cli_parse_reads_text_usage_and_tools():
    codex = "\n".join(json.dumps(e) for e in [
        {"type": "item.completed", "item": {"type": "mcp_tool_call", "tool": "termline_lookup"}},
        {"type": "item.completed", "item": {"type": "agent_message", "text": "done"}},
        {"type": "turn.completed", "usage": {"input_tokens": 5, "output_tokens": 2}}])
    assert ct.parse("codex", codex) | {} == {"text": "done", "usage": {"input_tokens": 5, "output_tokens": 2},
                                             "tools": ["termline_lookup"], "turns": None}
    grok = "\n".join(json.dumps(e) for e in [
        {"type": "text", "data": "he"}, {"type": "text", "data": "llo"},
        {"type": "tool_call", "toolName": "use_tool", "rawInput": {"tool_name": "termline_bench__termline_lookup"}},
        {"type": "end", "usage": {"input_tokens": 9}, "num_turns": 2}])
    g = ct.parse("grok", grok)
    assert (g["text"], g["tools"], g["turns"]) == ("hello", ["use_tool:termline_bench__termline_lookup"], 2)


def test_grok_denies_the_users_other_mcp_servers_in_every_condition():
    for cond in ct.CONDITIONS:
        cmd = ct.command("grok", "grok-4.7", "medium", cond, "/s.rl", "hi", "/w")
        assert all(f"MCPTool({s}__*)" in cmd for s in ct.GROK_OTHER_MCP)
        removed = cmd[cmd.index("--disallowed-tools") + 1]
        assert ("use_tool" in removed) == (cond not in ct.MCP_CONDITIONS)
        assert removed.startswith("x_search,")


def test_paired_difference_is_zero_for_identical_conditions():
    rows = [{"id": str(i), "matched": i % 2, "eligible": 1} for i in range(20)]
    diff, lo, hi = compare.compare(rows, rows)
    assert diff == lo == hi == 0


def test_every_condition_asks_for_the_answer_in_the_reply(monkeypatch):
    monkeypatch.setattr(ct, "term_lines", found_terms)
    for cond in ct.PROMPT_CONDITIONS:
        text = ct.prompt(cond, SEGS, GLOSSARY, "en", "ru")
        assert "Do not inspect files or the workspace" in text and "Give the JSON in this reply." in text
    assert "one paragraph at a time" in ct.prompt("termline", SEGS, GLOSSARY, "en", "ru")


def test_glossary_groups_by_source_term_and_keeps_first_form_on_ties():
    from eval.external.glossary_store import group
    entries = group([("Contract", "договор"), ("contract", "контракт"), ("contract", "Договор"), ("合約", "contract")])
    assert entries == [
        {"id": "t0001", "source": "Contract", "preferred": "договор", "allowed": ["контракт"]},
        {"id": "t0002", "source": "合約", "preferred": "contract", "allowed": []}]


def test_a_refused_call_is_a_limit_not_an_answer():
    from eval.external.cli_translate import limit_reached
    refused = json.dumps(dict(type="result", is_error=True, api_error_status=429, api_error="usage_limit_reached",
                              result="You've hit your 5-hour limit"))
    answered = json.dumps(dict(type="result", is_error=False, result="I can't help with that."))
    assert limit_reached("claude", refused, "")
    assert not limit_reached("claude", answered, "")
    assert limit_reached("codex", json.dumps(dict(type="turn.failed", error=dict(message="You've hit your usage limit"))), "")
    assert not limit_reached("codex", json.dumps(dict(type="item.completed", item=dict(type="agent_message",
                                                                                     text="rate limit"))), "")
    assert limit_reached("grok", "", "Error: rate limit exceeded")


def test_repair_keeps_a_revision_only_if_it_adds_a_term_and_loses_none(tmp_path, monkeypatch):
    import argparse
    import termline.verify
    segs = SEGS + [{"id": "a#3", "src": "Sign the contract in the lineage view.", "terms": []}]
    base = tmp_path / "inject"
    base.mkdir()
    hyps = {"a#1": "Откройте представление происхождения.", "a#2": "Выберите сделку.",
            "a#3": "Подпишите сделку в представлении происхождения."}
    (base / "translations.jsonl").write_text("".join(json.dumps(dict(id=k, hyp=v), ensure_ascii=False) + "\n"
                                                     for k, v in hyps.items()))
    (base / "calls.json").write_text(json.dumps([dict(batch=0, attempt=1, ok=True)]))
    concepts = {"contract": ("c1", "контракт"), "lineage view": ("c2", "представлени")}

    def verify(store, items, lang):
        out = []
        for item in items:
            found, missing = [], []
            for source, (cid, form) in concepts.items():
                if source in item["source"]:
                    term = dict(source=source, concept_ids=[cid], use=[form], also=[])
                    (found if form in item["translation"] else missing).append(term)
            out.append(dict(id=item["id"], checked=len(found) + len(missing), missing=missing, found=found))
        return dict(items=out, missing_total=sum(len(i["missing"]) for i in out))

    sent = []

    def fake_call(args, stem, text, ids, store, work, calls, info):
        sent.append((text, ids))
        calls.append(dict(**info, attempt=1, ok=True))
        # a#2 gains the term; a#3 gains it but drops the lineage view, so it is not kept.
        return {"a#2": "Выберите контракт.", "a#3": "Подпишите контракт."}, False

    monkeypatch.setattr(termline.verify, "verify_translations", verify)
    monkeypatch.setattr(ct, "call", fake_call)
    args = argparse.Namespace(base=base, batch=20)
    results, calls = {}, []
    glossary = {"src": "en", "tgt": "ru", "entries": GLOSSARY}
    assert ct.repair(args, segs, glossary, None, tmp_path, tmp_path, results, calls) is None
    assert results == {**hyps, "a#2": "Выберите контракт."}
    assert sent[0][1] == ["a#2", "a#3"] and "contract → контракт" in sent[0][0]
    assert [c.get("stage") for c in calls] == ["inject", "repair"]
    log = json.loads((tmp_path / "repairs.json").read_text())
    assert log["a#1"] == dict(checked=1, missing_before=0)
    assert log["a#2"]["accepted"] and not log["a#3"]["accepted"]


def meta_reply(content=None, calls=(), prompt=10, cached=0, out=3):
    message = {"role": "assistant", "content": content}
    if calls:
        message["tool_calls"] = [{"id": f"c{i}", "type": "function", "function": {"name": n, "arguments": a}}
                                 for i, (n, a) in enumerate(calls)]
    return {"choices": [{"message": message, "finish_reason": "tool_calls" if calls else "stop"}],
            "usage": {"prompt_tokens": prompt, "completion_tokens": out, "prompt_tokens_details": {"cached_tokens": cached},
                      "completion_tokens_details": {"reasoning_tokens": 1}}}


def test_meta_client_retries_rate_limits_and_refuses_tools_it_does_not_offer(tmp_path, monkeypatch):
    import asyncio
    import httpx
    key = tmp_path / "key"
    key.write_text("LLM_test\n")
    monkeypatch.setattr(ct, "META_KEY", key)
    answer = json.dumps({"translations": [{"id": "a#1", "text": "x"}]})
    queue = [(429, {"error": "slow down"}), (200, meta_reply(calls=[("termline_lookup", '{"text": "x"}')])),
             (200, meta_reply(answer, prompt=20, cached=5))]
    sent = []

    async def post(self, url, json=None, headers=None):
        sent.append((json, headers))
        status, body = queue.pop(0)
        return httpx.Response(status, json=body, headers={"retry-after": "0"})

    async def no_wait(seconds):
        return None
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    monkeypatch.setattr(asyncio, "sleep", no_wait)
    raw, err, code = ct.meta_call("muse-ember-1.1", "medium", "none", "/s.rl", "hi", 10)
    assert code == 0 and err == "" and not queue
    assert sent[0][1] == {"Authorization": "Bearer LLM_test"} and "LLM_test" not in raw
    assert "tools" not in sent[0][0] and sent[0][0]["reasoning_effort"] == "medium"
    assert sent[-1][0]["messages"][-1] == {"role": "tool", "tool_call_id": "c0",
                                            "content": "Tool termline_lookup is not available."}
    parsed = ct.parse("meta", raw)
    assert parsed["text"] == answer and parsed["tools"] == ["termline_lookup"] and parsed["denied"] == ["termline_lookup"]
    assert parsed["usage"] == {"input_tokens": 30, "cached_input_tokens": 5, "output_tokens": 6,
                               "reasoning_output_tokens": 2}
    assert ct.translations(parsed["text"], ["a#1"]) == {"a#1": "x"}
    assert not ct.limit_reached("meta", raw, err)
    assert ct.limit_reached("meta", json.dumps({"type": "failed", "turn": 1, "status": 429}), "")
