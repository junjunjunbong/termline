"""WMT21 English-Korean scorer checks on a few test segments.

Skips unless the ignored downloads exist (run fetch.py) and the scorer dependencies are
installed. Set TERMLINE_RAW to use a download root other than <repo>/data/raw.
"""
import os
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
RAW = Path(os.environ.get("TERMLINE_RAW", HERE.parents[2] / "data" / "raw"))
WMT21 = RAW / "WMT21"
for module in ("bs4", "lxml", "sacremoses", "stanza"):
    pytest.importorskip(module)
if not (WMT21 / "stanza" / "ko" / "lemma" / "kaist_nocharlm.pt").is_file():
    pytest.skip(f"WMT21 downloads absent under {WMT21}", allow_module_level=True)

import score  # noqa: E402  (sibling script, importable once the skips pass)

# Single terms, a repeated term, and two segments whose source and target tag order differ.
IDS = ["9", "24", "36", "145", "186"]


@pytest.fixture(scope="module")
def nlp():
    return score.korean_pipeline(WMT21)


def test_upstream_fallback_counts_an_unmatched_term_as_correct():
    # evaluate_term_wmt.py lines 119 and 132-133: with SUPPORTED False a surface miss
    # skips the lemma branch and lands in `count_correct += 1`.
    ref = (" diabetes ", " 당뇨병 ", [], [], ["diabetes ||| 0 --> 당뇨|당뇨병 ||| 0"])
    disabled = score.load_metric(WMT21, None, supported=False)
    assert disabled["compare_EXACT"](" completely unrelated ", ref) == (1, 0, 0, 0)


def test_wrapper_stops_when_stanza_fails(monkeypatch):
    def broken(*args, **kwargs):
        raise OSError("models unavailable")

    monkeypatch.setattr(score.stanza, "Pipeline", broken)
    with pytest.raises(OSError):
        score.korean_pipeline(WMT21)

    class Word:
        lemma = None

    class Sentence:
        words = [Word()] * len(score.PROBE.split())

    class Doc:
        sentences = [Sentence()]

    monkeypatch.setattr(score.stanza, "Pipeline", lambda *args, **kwargs: lambda text: Doc())
    with pytest.raises(RuntimeError, match="no usable lemmas"):
        score.korean_pipeline(WMT21)


def test_controls_on_a_few_segments(nlp):
    result = score.run_controls(WMT21, nlp, ids=IDS)
    hits = {name: {k: r["exact_match"]["hits"] for k, r in arms.items()} for name, arms in result.items()}
    assert {r["terms"] for arms in result.values() for r in arms.values()} == {10}
    for tokenize in ("none", "moses"):
        assert hits["reference"][tokenize] == 10
        # Segment 186 requires SARS-CoV-2, which the glossary also accepts in Latin script.
        assert hits["source_copy"][tokenize] == 1
        assert hits["terms_removed"][tokenize] == 0
        assert hits["terms_placeholder"][tokenize] == 0
        # A particle glued to each term: the Korean lemmas keep it ("당뇨병+이"), so no credit.
        assert hits["terms_with_particle"][tokenize] == 0
    # The upstream fallback turns both degraded controls into perfect scores.
    assert hits["source_copy"]["none_with_stanza_disabled"] == 10
    assert hits["terms_removed"]["none_with_stanza_disabled"] == 10


def test_hypothesis_ids_must_cover_the_gold_set(nlp):
    scorer = score.Scorer(WMT21, "test", nlp)
    with pytest.raises(ValueError, match="lack a hypothesis"):
        scorer.score({"9": "호흡"})
    with pytest.raises(ValueError, match="not in the gold set"):
        scorer.score({"no-such-id": "x"}, allow_missing=True)
