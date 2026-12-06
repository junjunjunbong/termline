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


@pytest.mark.parametrize(("text", "expected"), [
    ("## Pine / Cedar\n\nUse Cedar here.\n\n## Setup\n\nUse Cedar here.", ["keep", "review", "rename"]),
    ("Pine (Cedar)", ["keep"]),
    ("- Cedar (now Pine)", ["keep"]),
    ("## [Pine](/tree) / **Cedar** ##", ["keep"]),
    ("Pine (now Cedar)", ["rename"]),
    ("Run Pine / Cedar in parallel.", ["rename"]),
    ("Cedar was replaced by a faster option.", ["review"]),
    ("Cedar has since been replaced by a faster option.", ["review"]),
    ("We shipped Cedar, a title used in the earlier specification.", ["review"]),
    ("Cedar was the term used in the earlier version of the specification.", ["review"]),
    ("Cedar loads a file that was replaced by a package.", ["rename"]),
    ("Cedar logs the words \x60replaced by\x60.", ["rename"]),
    ("Pine was renamed from Cedar.\nUsers of Cedar should check. Enable Cedar.", ["keep", "review", "rename"]),
    ("Pine was renamed from Cedar.\n\nEnable Cedar.", ["keep", "rename"]),
    ("Elm was renamed to Pine. Enable Cedar.", ["rename"]),
    ("Cedar appears beside Pine. Enable Cedar.", ["rename", "rename"]),
    ("## Migrating from Cedar to Pine\n\nCedar controls access.", ["rename", "review"]),
    ("## [Pine](/Cedar)\n\nCedar controls access.", ["keep", "rename"]),
    ("## Cedar / Cedarwood\n\nCedar controls access.", ["rename", "rename"]),
    ("A session may fail because Cedar disallows its use.", ["rename"]),
])
def test_history_in_visible_context(text, expected):
    policy = Policy(rules_for([]), "tree")
    old = re.compile(spelling("Cedar"), FLAGS)
    successor = re.compile(spelling("Pine"), FLAGS)
    assert [policy.decide("guide.md", block, line, span, index, successor=successor)["action"]
            for block in blocks("guide.md", text) for _, index, line, span in occurrences(block, old)] == expected


def test_local_weak_history_and_sentence_boundary():
    text = "この方式は杉と呼ばれていました。杉を使います。"
    block, = blocks("guide.md", text)
    policy = Policy(rules_for([]), "tree")
    assert [policy.decide("guide.md", block, line, span, index, lang="ja", successor=re.compile("松"))["action"]
            for _, index, line, span in occurrences(block, re.compile("杉"))] == ["review", "rename"]


def test_overlapping_names_in_a_label():
    block, = blocks("guide.md", "## Paper Birch / Birch")
    policy = Policy(rules_for([]), "tree")
    assert [policy.decide("guide.md", block, line, span, index, successor=re.compile("Paper Birch"))["action"]
            for _, index, line, span in occurrences(block, re.compile("Birch"))] == ["keep", "keep"]


def test_a_different_rename_in_the_previous_sentence():
    block, = blocks("guide.md", "Cedar measures light; Elm was renamed to Pine. Enable Cedar.")
    policy = Policy(rules_for([]), "tree")
    _, index, line, span = list(occurrences(block, re.compile("Cedar")))[-1]
    assert policy.decide("guide.md", block, line, span, index, successor=re.compile("Pine"))["action"] == "rename"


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
