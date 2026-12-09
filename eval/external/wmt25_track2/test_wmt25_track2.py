"""Controls on one pilot chapter per direction and the scorer's fail-loud checks.

Skips without the WMT25 download (data/raw/WMT25/repo, or WMT25_REPO). Imports only track2lib,
so sibling benchmark folders with their own score.py or export.py cannot shadow it.
"""
import json

import pytest

import track2lib as lib

PILOT = json.loads((lib.HERE / "pilot.json").read_text())


@pytest.fixture(scope="module")
def chapters():
    try:
        return lib.by_id()
    except lib.DataMissing as e:
        pytest.skip(str(e))


@pytest.mark.parametrize("direction", lib.DIRECTIONS)
def test_controls_on_one_pilot_chapter(chapters, direction):
    c = chapters[PILOT[direction][0]]

    def rate(hyp):
        block = lib.score({c["id"]: hyp}, quality=False)["directions"][direction]
        assert block["chapters"] == 1 and block["eligible_entries"] > 20
        return block["term_success"]

    assert rate(c["ref"]) >= 0.9
    assert rate(c["src"]) <= 0.05
    stripped, removed = lib.strip_scored_targets(c)
    assert removed > 0 and rate(stripped) == 0.0


def test_pilot_ids_follow_the_recorded_rule(chapters):
    assert (PILOT["seed"], PILOT["rule"]) == (lib.PILOT_SEED, lib.PILOT_RULE)
    for direction in lib.DIRECTIONS:
        stats = [dict(id=c["id"], source_chars=len(c["src"])) for c in lib.chapters(direction)]
        assert lib.select_pilot(stats)[0] == PILOT[direction]


def test_empty_target_is_a_hit_upstream_and_an_error_here(chapters):
    official = lib.official()[0]["get_term_success_rate"]
    assert official("the HKMA said", "no term here", "HKMA", [""], lowercase=True) == 1.0
    with pytest.raises(lib.ScorerHazard):
        lib.check_term_dict({"HKMA": [""]}, "synthetic")
    with pytest.raises(lib.ScorerHazard):
        lib.check_term_dict({"HKMA": [" 金管局"]}, "synthetic")


def test_hypotheses_file_is_validated(chapters, tmp_path):
    cid = PILOT["en-zh"][0]
    path = tmp_path / "hyps.jsonl"
    for lines in ([{"id": cid, "hyp": "x"}, {"id": cid, "hyp": "y"}],
                  [{"id": "full_data_2015.jsonl#99", "hyp": "x"}],
                  [{"id": cid, "hyp": "x", "extra": 1}]):
        path.write_text("".join(json.dumps(r) + "\n" for r in lines))
        with pytest.raises(ValueError):
            lib.read_hypotheses(path)
    with pytest.raises(ValueError, match="empty hypothesis"):
        lib.score({cid: "  "}, quality=False)
