import pytest

from termline.graph import connect
from termline.project import Project, build, init
from termline.similarity import Catalog, embedding, grams, lexical, normalize

CONCEPTS = [
    ("plane", "control plane", "The components that manage a cluster.", "active"),
    ("node", "node", "", "active"),
    ("street", "Straße", "노드가 놓인 길", "active"),
    ("batch", "evaluation batch", "Examples scored together.", "active"),
    ("old", "control plain", "A retired spelling of the control plane.", "retired"),
    ("termless", "control plane node", "No spelling is registered.", "active"),
    ("signs", "---", "", "active"),
]
TERMS = [
    ("plane", "en", "control plane", "preferred"), ("plane", "en", "Control-Plane", "allowed"),
    ("plane", "en", "master", "deprecated"), ("plane", "ko", "컨트롤 플레인", "preferred"),
    ("node", "en", "node", "preferred"), ("node", "de", "node", "preferred"), ("node", "ko", "노드", "preferred"),
    ("street", "de", "Straße", "preferred"), ("street", "en", "street", "preferred"),
    ("batch", "en", "evaluation batch", "preferred"), ("batch", "en", "master", "allowed"),
    ("batch", "ja", "評価バッチ", "preferred"), ("old", "en", "control plain", "preferred"),
    ("signs", "en", "***", "preferred"),
]
PHRASES = ["", "  \n", "---", "***", "_", "a", "node", "NODE", "nodes", "node node node", "master", "control  plane",
           "Ｃｏｎｔｒｏｌ Ｐｌａｎｅ", "control-plane", "control plain", "STRASSE", "straße", "컨트롤플레인", "컨트롤 플레인", "노드",
           "노드\u1100", "評価", "評価バッチ", "e\u0301valuation", "évaluation batches", "unrelated words", "x" * 300]


def rank_every_spelling(catalog, text, definition="", limit=5):
    """The definition of the score: compare the phrase with each spelling of each concept."""
    weights = [(i, x) for i, x in enumerate(embedding(text + " " + definition)) if x]
    if not normalize(text) or not weights:
        return []
    ranked = []
    for cid, vector in catalog.vectors.items():
        if catalog.concepts[cid]["status"] != "active" or not catalog.terms[cid]:
            continue
        scores = {s: lexical(grams(text), grams(s)) for s in catalog.neighbors[cid]}
        neighbor = max(scores.values(), default=0.0)
        translated = max((scores[s] for s in catalog.translations[cid]), default=0.0)
        cosine = max(0.0, sum(x * vector[i] for i, x in weights))
        score = max(0.68 * neighbor + 0.32 * cosine, 0.88 * neighbor, 0.82 * cosine)
        score += 0.035 * translated * (1 - score)
        if normalize(text) in map(normalize, scores):
            score = 1.0
        if grams(definition):
            score = 0.8 * score + 0.2 * lexical(grams(definition), grams(catalog.concepts[cid]["definition"]))
        ranked.append((cid, round(score, 5)))
    return sorted(ranked, key=lambda pair: (-pair[1], pair[0]))[:limit]


@pytest.fixture
def catalog(tmp_path):
    init(tmp_path)
    project = Project(tmp_path)
    project.save("concepts", [dict(zip(("id", "name", "definition", "status"), row)) for row in CONCEPTS])
    project.save("terms", [dict(zip(("concept_id", "lang", "text", "status"), row), note="", source_id="")
                           for row in TERMS])
    build(project)
    with connect(project.store) as db:
        yield Catalog(db)


@pytest.mark.parametrize("definition", ["", "...", "The components that manage a cluster.", "노드가 놓인 길"])
def test_rank_finds_what_comparing_every_spelling_finds(catalog, definition):
    for text in PHRASES:
        for limit in (None, 1, 0):
            assert catalog.rank(text, definition, limit) == rank_every_spelling(catalog, text, definition, limit), text


def test_rank_ties_and_exclusions(catalog):
    # One spelling of two concepts is an exact match of both, in order of concept ID.
    assert catalog.rank("Master", limit=2) == [("batch", 1.0), ("plane", 1.0)]
    assert not {"old", "termless", "signs"} & dict(catalog.rank("control plain", limit=None)).keys()
    assert catalog.rank("---", "The components that manage a cluster.")[0][0] == "plane"


def test_rank_without_vocabulary(tmp_path):
    init(tmp_path)
    project = Project(tmp_path)
    build(project)
    with connect(project.store) as db:
        assert Catalog(db).rank("node") == []
