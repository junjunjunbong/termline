import re

import pytest

from termline.markdown import blocks, occurrences
from termline.resolve import FLAGS, Policy, rules_for, spelling


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("Read [here](https://example.org/blob/cedar/file).", "git-ref"),
        ("Read [here](/docs/cedar).", "url"),
        ("Use --cedar-mode.", "flag"),
        ("Use example.org/cedar.", "key"),
        ("labels:\n  cedar: enabled", "key"),
        ('Read id="cedar".', "lookup"),
        ("---\naliases:\n- cedar\n---", "metadata"),
        ("Use \x60cedar\x60.", "code"),
        ("\x60\x60\x60\nlaunch cedar\n\x60\x60\x60", "code"),
        ("A line in “cedar” is quoted.", "quote"),
        ("> cedar.", "quote"),
        ("It was formerly called cedar.", "history"),
        ("Configure legacy-cedar-agent.", "identifier"),
        ("The cedar is ready.", "fallback"),
    ],
)
def test_generic_contexts(text, kind):
    policy = Policy(rules_for([]), "tree")
    block = blocks("page.md", text)[0]
    m, i, line, span = next(occurrences(block, re.compile(spelling("cedar"), FLAGS)))
    result = policy.decide("page.md", block, line, span, i)
    assert result["kind"] == kind


def test_scoped_rule_cannot_affect_other_concepts():
    custom = dict(
        id="botanical",
        action="unrelated",
        kind="sense",
        pattern="cedar tree",
        concept_id="person",
        rationale="Botanical sense",
        source_id="",
    )
    rules = list(rules_for([custom]))
    block = blocks("page.md", "a cedar tree")[0]
    span = (2, 7)
    assert Policy(rules, "person").decide("page.md", block, block.text, span, 0)["id"] == "botanical"
    assert Policy(rules, "plant").decide("page.md", block, block.text, span, 0)["action"] == "rename"


@pytest.mark.parametrize("options, first", [(None, "keep"), ({}, "keep"), ({"callouts": [r"^> BOX:.*$"]}, "rename")])
def test_callout_is_opt_in_and_only_the_first_line_opens_it(options, first):
    page = ('> BOX: cedar and “cedar”.\r\n> cedar.\r\n\r\n'
            '> A witness described cedar.\r\n> BOX: cedar.')
    policy = Policy(rules_for([]), "tree")
    actions = [policy.decide("a.md", block, line, span, index)["action"]
               for block in blocks("a.md", page, options)
               for _, index, line, span in occurrences(block, re.compile("cedar"))]
    assert actions == [first, "keep", first, "keep", "keep"]


def test_spelling_in_multiple_scripts():
    assert re.findall(spelling("карта", "ru"), "КАРТА карта атомкарта", FLAGS) == ["КАРТА", "карта"]
    assert re.findall(spelling("récit", "fr"), "un RÉCIT", FLAGS) == ["RÉCIT"]
    assert re.findall(spelling("평가 묶음", "ko"), "평가묶음을", FLAGS) == ["평가묶음"]
