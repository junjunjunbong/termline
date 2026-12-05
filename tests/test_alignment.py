from termline.markdown import align, blocks


def test_reflow_preserves_coordinates_and_blocks():
    en = blocks("a.md", "---\ntitle: Example\n---\n# Binding\n\nThe PVC is\nwatched.\n- One\n- Two\n```\nx\n```")
    ko = blocks("b.md", "---\ntitle: 예\n---\n# 바인딩 {#binding}\n\nPVC를 감시한다.\n- 하나\n- 둘\n```\nx\n```")
    pairs = align(ko, en)
    assert [(k, e) for k, e, _, _ in pairs] == list(zip(range(6), range(6)))
    assert [b.kind for b in en] == ["frontmatter", "heading1", "paragraph", "list", "list", "code"]
    assert en[2].line == 6 and en[2].text == "The PVC is\nwatched."
    assert pairs[1][2] == "shared anchor" and pairs[3][2] == "block order"


def test_inserted_or_ambiguous_blocks_do_not_shift_later_anchor():
    en = blocks("a.md", "An introduction\n\nOnly in English\n\n# Logs\n\nUse `kubectl`.")
    ko = blocks("b.md", "소개\n\n# 로그 {#logs}\n\n`kubectl`을 쓴다.")
    assert align(ko, en) == [(1, 2, "shared anchor", "heading:logs"), (2, 3, "shared anchor", "literal:kubectl")]
    assert not align(ko, [])


def test_positional_evidence_in_store(project):
    from termline import api
    from termline.ingest import scan

    root = project.root / "docs"
    en = ["The evaluation batch contains 24 examples with a reference answer.",
          "Read the scoring guide for 57 test batch cases."]
    ko = ["채점 지침에서 시험 묶음 사례 57개를 확인한다.", "시험 묶음에는 기준 답안이 있는 사례가 24개다."]
    for lang, paragraphs in [("en", en), ("ko", ko)]:
        (root / lang / "order.md").write_text("\n\n".join(["# Start", *paragraphs, "# Middle",
            "The evaluation batch is ready." if lang == "en" else "시험 묶음을 준비한다.", "# End"]))
    scan(project)
    rows = api.plan(project.store, "name-the-batch", "ko")["mentions"]
    reordered, second, single = [m for m in rows if m["path"] == "ko/order.md"]
    assert reordered["action"] == second["action"] == "review"
    assert single["action"] == "rename"
    showcase = next(m for m in rows if m["id"] == "m-df3a3c59c732cb4acbc1")
    assert showcase["action"] == "rename"
    for row, passed in ((reordered, False), (second, False), (single, True), (showcase, True)):
        why = api.why(project.store, row["id"])
        edge = next(e for e in why["edges"] if e["rel"] == "TRANSLATION_OF")
        assert edge["method"] == "block order" and edge["consistent"] is passed and edge["check"]
        if not passed:
            assert any(n.get("rationale") == "paragraphs between the shared anchors may have been reordered"
                       for n in why["nodes"])


def test_length_outlier_stays_linked():
    from termline.markdown import checked_alignment

    en = blocks("en.md", "\n\n".join(["# Start", "abcdef", "ghijkl", "mnopqr", "# End"]))
    ko = blocks("ko.md", "\n\n".join(["# Start", "가나다", "라마바" * 12, "사아자", "# End"]))
    edges = list(checked_alignment(ko, en, lambda text: set()))
    assert [edge[4] for edge in edges] == [True, True, False, True, True]
    assert "length" in edges[2][5]


def test_empty_blocks_in_positional_gap():
    from termline.markdown import Block, checked_alignment

    source = [Block(1, "paragraph", "first"), Block(3, "paragraph", "next")]
    for blank in ("", "   "):
        translation = [Block(1, "paragraph", blank), Block(3, "paragraph", "suite")]
        for left, right in ((translation, source), (source, translation)):
            empty, neighbor = checked_alignment(left, right, lambda text: set())
            assert empty[:3] == (0, 0, "block order") and empty[4] is False
            assert "empty block" in empty[5]
            assert neighbor[:3] == (1, 1, "block order") and neighbor[4] is True
            assert "No other pair" in neighbor[5]


def test_distinguishing_features_check_all_source_partners():
    from termline.markdown import checked_alignment

    def check(left, right, signal, concepts=lambda text: set()):
        # Repeat each distinguishing cue so it cannot supply a unique anchor.
        en = blocks("en.md", "\n\n".join(["# Start", *(f"Read {s}." for s in right * 2), "# End"]))
        ko = blocks("ko.md", "\n\n".join(["# Start", *(f"{s} 확인." for s in left * 2), "# End"]))
        gap = [edge for edge in checked_alignment(ko, en, concepts) if edge[2] == "block order"]
        assert len(gap) == 4 and all(not passed and signal in why for *_, passed, why in gap)

    check(["37", "18"], ["18", "37"], "numbers")
    check(["`beta`", "`alpha`"], ["`alpha`", "`beta`"], "inline code")
    check(["[문서](beta)", "[문서](alpha)"], ["[page](alpha)", "[page](beta)"], "link targets")
    terms = {"guide": "guide", "지침": "guide", "answer": "answer", "답안": "answer"}
    check(["답안", "지침"], ["guide", "answer"], "concepts",
          lambda text: {cid for term, cid in terms.items() if term in text})
