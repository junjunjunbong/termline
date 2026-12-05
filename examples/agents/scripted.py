"""Test double for the Messages client. Every paragraph here was written by the demo authors."""

import json
from types import SimpleNamespace

from scene import BRIEFS

# Deliberately include a clean prompt-only response and an allowed alias after a
# successful check. This fixture exercises the scorer; it predicts no winner.
CLEAN = {
    "methods": "We reserved each held-out field before training. At an alert threshold of 0.60, disease recall counts correct flags among diseased photos. Field disease recall counts fields with at least one such flag among fields containing disease.",
    "results": "Disease recall was 36/40 diseased photos. Field disease recall was 9/12 fields containing disease. Alert precision was 36/48 flagged photos.",
    "summary": "사진 단위 질병 재현율은 질병 사진 40장 중 36장을 잡은 비율이다. 포장 단위 질병 재현율은 질병이 확인된 12개 포장 중 9개에서 적어도 한 장을 잡은 비율이다. 경보 정밀도는 36/48이었다.",
}
LOOSE = {
    "methods": "We reserved whole test fields before training. We used the reviewer label to score leaf hit rate among diseased photos and field hit rate among fields containing disease. GL was set aside for later review.",
    "results": "Photo hit rate was 36/40 and site success rate was 9/12. Flag precision was 36/48 against the oracle verdict. We left the Glare Subgroup unscored.",
    "summary": "사진 검출률은 36/40이었다. 농장 성공률은 9/12였고, 경보 정밀도는 36/48이었다. 반사광 사진군에 대한 수치는 아직 없다.",
}


def call(name, text, **extra):
    return {"type": "tool_use", "name": "termline_" + name, "input": {"text": text, **extra}}


def token_estimate(data):
    return (len(json.dumps(data, ensure_ascii=False).encode()) + 3) // 4


class ScriptedClient:
    def __init__(self):
        self.messages = self
        self.calls = 0

    def create(self, **request):
        self.calls += 1
        messages = request["messages"]
        user = messages[0]["content"]
        role = next(role for role, brief in BRIEFS.items() if user.startswith(brief))
        draft = CLEAN[role]
        reason = "end_turn"
        if "tools" not in request:
            if "Team vocabulary\n" not in request["system"]:
                draft = LOOSE[role]
            blocks = [{"type": "text", "text": draft}]
        else:
            if role == "results":
                draft = draft.replace("Alert precision", "Flag precision")
            if len(messages) == 1:
                blocks = [call("lookup", "photo hit rate"), call("lookup", "field hit rate")]
                if role == "methods":
                    blocks.append(
                        call("propose", "disease recall", definition="Share of diseased photos flagged.")
                    )
                if role == "summary":
                    blocks.append(call("propose", "빗방울 무늬", definition="이슬 자국이 남은 사진 묶음."))
            elif len(messages) == 3:
                blocks = [call("check", draft)]
            else:
                blocks = [{"type": "text", "text": draft}]
            if blocks[0]["type"] == "tool_use":
                reason = "tool_use"
                for i, b in enumerate(blocks):
                    b["id"] = f"toolu_script_{self.calls}_{i}"
        message = {
            "id": f"msg_script_{self.calls}",
            "type": "message",
            "role": "assistant",
            "model": request["model"],
            "content": blocks,
            "stop_reason": reason,
            "stop_sequence": None,
            "usage": {"input_tokens": token_estimate(request), "output_tokens": token_estimate(blocks)},
        }
        return SimpleNamespace(model_dump=lambda **kwargs: message)
