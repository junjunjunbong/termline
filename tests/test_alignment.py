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
