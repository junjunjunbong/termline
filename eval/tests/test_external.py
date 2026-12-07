"""Offline checks for the external CLI benchmark harness (no model calls)."""
import json

from eval.external import cli_translate as ct
from eval.external import compare

SEGS = [{"id": "a#1", "src": "Open the lineage view.", "terms": [["lineage view", "представление происхождения"]]},
        {"id": "a#2", "src": "Select a contract.", "terms": [["contract", "контракт"]]}]
GLOSSARY = [{"id": "t1", "source": "contract", "preferred": "контракт", "allowed": ["договор"]}]


def test_only_the_condition_changes_terminology_access():
    prompts = {c: ct.prompt(c, SEGS, GLOSSARY, "en", "ru") for c in ct.CONDITIONS}
    assert "контракт" not in prompts["none"] and "termline" not in prompts["none"]
    assert "- contract → контракт (also: договор)" in prompts["glossary"]
    assert '"terms"' in prompts["oracle"] and "договор" not in prompts["oracle"]
    assert "termline_context" in prompts["termline"] and "контракт" not in prompts["termline"]
    tail = prompts["none"].split("Segments:")[1]
    assert tail == prompts["glossary"].split("Segments:")[1] == prompts["termline"].split("Segments:")[1]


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
        assert ("use_tool" in removed) == (cond != "termline")
        assert removed.startswith("x_search,")


def test_paired_difference_is_zero_for_identical_conditions():
    rows = [{"id": str(i), "matched": i % 2, "eligible": 1} for i in range(20)]
    diff, lo, hi = compare.compare(rows, rows)
    assert diff == lo == hi == 0


def test_every_condition_asks_for_the_answer_in_the_reply():
    for cond in ct.CONDITIONS:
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
