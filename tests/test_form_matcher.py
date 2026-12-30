import re

import pytest

from termline.graph import connect
from termline.markdown import blocks, occurrence_contexts
from termline.project import build
from termline.resolve import FLAGS, FormMatcher, first_word, spelling
from termline.similarity import Catalog
from termline.task_context import ContextPolicy


def forms(*terms, **options):
    """Longest term first, as the scanner orders its vocabulary."""
    patterns = {spelling(text, lang, **options): text for lang, text in terms}
    return sorted(patterns.items(), key=lambda form: (-len(form[1]), form[0]))


def found(ordered, text):
    matcher = FormMatcher((pattern, first_word(term)) for pattern, term in ordered)
    return [(m.span(), i) for m, i in matcher.matches(text)]


def alternation(ordered, text):
    """One regular expression with every pattern: leftmost match, then the first pattern in order."""
    regex = re.compile("|".join(f"(?P<f{i}>{pattern})" for i, (pattern, _) in enumerate(ordered)) or "(?!)", FLAGS)
    return [(m.span(), int(m.lastgroup[1:])) for m in regex.finditer(text)]


ENGLISH = forms(("en", "node"), ("en", "node pool"), ("en", "pool"), ("en", "pool node pool"), ("en", "control plane"),
                ("en", "Control Plane node"), ("en", "c++"), ("en", ".net"), ("en", "a|b"), ("en", "(x) [y]"))
KOREAN = [("ko", "마스터"), ("ko", "마스터 노드"), ("ko", "노드"), ("ko", "하하"), ("ko", "가"), ("ko", "API 서버")]
FOLDED = forms(("de", "Straße"), ("de", "straße nord"), ("tr", "İzmir"), ("tr", "ılık su"), ("fr", "école"),
               ("el", "σίγμα τελικό"), ("en", "k8s"), ("en", "is"), ("en", "nord"))
COMMON = forms(*(("en", text) for text in ("a", "in", "the", "to", "on", "a node", "the node", "in the loop", "to do",
                                           "the the node")))
SPACED = forms(("en", "  data   plane "), ("en", "data\u00a0center"), ("ja", "評価 バッチ"), ("zh", "控制平面"), ("en", "data"))


@pytest.mark.parametrize(("ordered", "text"), [
    (ENGLISH, "A node pool, node\n  pool; NODE-POOL node--pool nodepool node_pool pool node pool pool node poolside"),
    (ENGLISH, "control\r\nplane node, control plane nodes, Control-Plane-Node, xcontrol plane, controlplane"),
    (ENGLISH, "c++ C++x .NET x.net a|b A|B (x) [y] (X)-[Y]"),
    (forms(*KOREAN), "마스터가 마스터 노드를 마스터노드에서 노드들의 하하하 하하 가 가가 API서버 api 서버로"),
    (forms(*KOREAN, compounds=True), "마스터가 마스터 노드를 마스터노드에서 노드들의 하하하하하 가 가가 웹마스터노드 API서버의"),
    # The second 하하 overlaps an earlier occurrence of itself that the first match covers.
    (forms(("ko", "가하"), ("ko", "하하"), compounds=True), "가하하하 하하하하하"),
    (FOLDED, "STRASSE straße STRAẞE Straße Nord İzmir izmir İZMİR IZMIR ILIK SU ılık su ÉCOLE École e\u0301cole"),
    (FOLDED, "ΣΊΓΜΑ ΤΕΛΙΚΌ σίγμα τελικός İİİ is IS İs K8S \u212a8s ſtraße"),
    (COMMON, "In the node a node to do the the node in the loop on-the-node a a a at then into toe " * 20),
    (SPACED, "data plane data\n\tplane DATA-PLANE data\u00a0center data center 評価 バッチ 評価バッチ 控制平面 控制 平面 data"),
    (forms(("en", "guide"), ("en", "node"), ("en", "class"), plural=True), "guides guide's nodes nodess GUIDES classes class"),
    ([], "node"), (ENGLISH, ""), (forms(("en", "node")), "🙂node🙂 node"),
])
def test_same_matches_as_one_alternation(ordered, text):
    assert found(ordered, text) == alternation(ordered, text)
    # The order decides between patterns that match at one place, whichever comes first.
    assert found(ordered[::-1], text) == alternation(ordered[::-1], text)


def test_longest_first_and_no_overlap():
    ordered = [(spelling(t, "en"), t) for t in ("alpha beta gamma", "beta gamma delta", "alpha beta", "beta")]
    text = "alpha beta gamma delta alpha beta delta beta gamma delta"
    names = [(text[slice(*span)], ordered[i][1]) for span, i in found(ordered, text)]
    # "beta gamma delta" starts inside the first match, so it is found only where it stands alone.
    assert names == [("alpha beta gamma", "alpha beta gamma"), ("alpha beta", "alpha beta"),
                     ("beta gamma delta", "beta gamma delta")]


def test_shorter_match_follows_a_longer_candidate_that_fails():
    ordered = [(spelling(t, "en"), t) for t in ("node pool", "node")]
    assert [i for _, i in found(ordered, "node pools, node pool")] == [1, 0]


def test_no_prefix_tries_the_pattern_everywhere():
    pattern = spelling("node", "en")
    assert [m.span() for m, _ in FormMatcher([(pattern, "")]).matches("a node, node")] == [(2, 6), (8, 12)]
    assert not list(FormMatcher([(pattern, "")]).matches(""))


def test_character_that_changes_length_in_lower_case():
    # "İ".lower() has two characters. Positions after it must not move.
    assert found(forms(("en", "node")), "İİ node") == [((3, 7), 0)]


def test_spans_survive_a_reflowed_line():
    block, = blocks("guide.md", "Every control\nplane has a node.")
    matcher = FormMatcher((pattern, first_word(term)) for pattern, term in ENGLISH)
    places = [(m[0], index, line, span) for (m, _), index, line, span
              in occurrence_contexts(block, matcher.matches(block.scan_text))]
    assert places == [("control\nplane", 0, "Every control\nplane has a node.", (6, 19)), ("node", 1, "plane has a node.", (12, 16))]


def test_agent_context_finds_a_plural_that_changes_the_word(project):
    terms = [{**term, "text": "category"} if term["text"] == "scoring guide" else term for term in project.read("terms")]
    project.save("terms", terms)
    build(project)
    with connect(project.store) as db:
        policy = ContextPolicy(db, Catalog(db))
        text = "Two categories, one Category and a categorical answer."
        assert [m[0] for m, i in policy.matcher.matches(text)] == ["categories", "Category"]
