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


@pytest.mark.parametrize("sentence", [
    "Cedar, which was superseded by Pine, is documented below.",
    "Cedar was replaced by\nPine.",
    "Cedar was renamed to Pine.",
    "Pine was renamed from Cedar.",
    "Cedar was renamed as Pine.",
    "Pine (formerly Cedar) is the default.",
    "Previously Cedar, the option is now Pine.",
    "Pine was called Cedar.",
    "Cedar is now called Pine.",
    "Cedar, now known as Pine, controls access.",
    "Pine follows the older Cedar specification.",
    "Cedar was the original name for Pine.",
    "The earlier name for Pine was Cedar.",
])
def test_former_name_and_its_successor(sentence):
    policy = Policy(rules_for([]), "tree")
    block, = blocks("guide.md", sentence)
    _, index, line, span = next(occurrences(block, re.compile("Cedar")))
    assert policy.decide("guide.md", block, line, span, index, successor=re.compile(spelling("Pine"), FLAGS))[
        "kind"] == "history"


@pytest.mark.parametrize("sentence", [
    "Enable Cedar.",
    "Load Pine alongside Cedar.",
    "Cedar was replaced by a faster option.",
    "Enable Cedar. A flag was renamed to Pine.",
    "The earlier name was Pine.\nEnable Cedar.",
    "**Pine was formerly available.** Enable Cedar.",
    "Cedar。Pine was renamed from a module.",
    "Cedar was replaced by `Pine`.",
    "Cedar was replaced by [another mode](/Pine).",
    "Cedar prints `renamed to` beside Pine.",
    "Cedar uses a file renamed to archive, and Pine uses a directory.",
    "Cedar Pine was replaced by another mode.",
])
def test_incidental_cues_do_not_hide_renames(sentence):
    policy = Policy(rules_for([]), "tree")
    block, = blocks("guide.md", sentence)
    _, index, line, span = next(occurrences(block, re.compile("Cedar Pine|Cedar")))
    assert policy.decide("guide.md", block, line, span, index, successor=re.compile(spelling("Pine"), FLAGS))[
        "action"] == "rename"


@pytest.mark.parametrize(("lang", "old", "new", "sentence"), [
    ("ja", "杉", "松", "松はかつて杉と呼ばれていました。"),
    ("zh-cn", "杉木", "松木", "杉木已被松木所取代。"),
    ("ko", "삼나무", "소나무", "삼나무에서 소나무로 이름이 변경되었다."),
])
def test_local_succession_cues(lang, old, new, sentence):
    policy = Policy(rules_for([]), "tree")
    block, = blocks("guide.md", sentence)
    _, index, line, span = next(occurrences(block, re.compile(spelling(old, lang), FLAGS)))
    successor = re.compile(spelling(new, lang), FLAGS)
    assert policy.decide("guide.md", block, line, span, index, lang=lang, successor=successor)["action"] == "keep"
    assert policy.decide("guide.md", block, line, span, index, lang="en", successor=successor)["action"] == "rename"


def test_hidden_comments_are_opt_in_and_start_in_prose():
    page = ("Show `<!--`, then Cedar.\n\n```html\n<!--\n```\n\n"
            r"Show \<!-- Cedar --> too." "\n\nCedar <!-- Cedar.\n\nCedar --> Cedar. <!-- Cedar -->\n")
    def masked(options):
        return [block.is_literal(*m.span()) for block in blocks("guide.md", page, options)
                for m in re.finditer("Cedar", block.text)]
    assert masked({}) == [False] * 7
    assert masked({"html_comments": True}) == [False, False, False, True, True, False, True]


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
