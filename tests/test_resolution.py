import pytest

from termline.api import plan
from termline.ingest import Scanner, scan
from termline.markdown import blocks
from termline.project import Project, build, compile_vocab, markdown_table


def decisions(text, path="content/en/docs/page.md"):
    project = Project("packs/kubernetes")
    graph = compile_vocab(project)
    engine = Scanner(graph, project.config["corpus"][0])
    return [engine.policies["role"].decide(path, b, line, m.span(), i)["id"]
            for b in blocks(path, text) for i, line in enumerate(b.text.splitlines())
            for m in engine.old["role"].finditer(line)]


@pytest.mark.parametrize(("text", "rules"), [
    ("The master node uses [the repo](https://github.com/org/p/blob/master/master.md).",
     ["role", "git-ref", "url"]),
    ("Switch to the master branch before editing the Kubernetes master.", ["branch", "role"]),
    ("Use `--master=https://host` with `node-role.kubernetes.io/master`.", ["master-flag", "node-key"]),
    ("Use --master-only with role=master.", ["flag", "key"]),
    ("Use the Kubernetes master node with the redis-master node.", ["role", "identifier"]),
    ("Use master-node-communication for the old alias.", ["identifier"]),
    ("---\naliases:\n- master\ntitle: Kubernetes master\n---", ["metadata", "role"]),
    ("Choose a multi-master cluster.", ["role"]),
    ("The old group is system:masters.", ["group"]),
    ('{{< glossary_tooltip text="마스터" term_id="master" >}}', ["unclear", "lookup"]),
    ("The Kubernetes master and the Jenkins master share a host.", ["role", "other"]),
    ("The master's degree and master key belong to the maintainer.", ["education", "crypto"]),
    ("The acting master uses the master manifest repository.", ["election", "repository"]),
    ("It was formerly called master.", ["history"]),
    ("> Set up the Kubernetes master node.", ["record"]),
    ("An arbitrary master appears here.", ["unclear"]),
    ("Use `master`, then inspect <code>master</code>.", ["code", "code"]),
    ("```sh\necho master\n# configure the master node\n```\nThe master node runs.", ["code", "role", "role"]),
    ("mastery masterclass postmaster mastermind 마스터가 masters", ["unclear", "unclear"]),
])
def test_occurrence_precedence(text, rules):
    assert decisions(text) == rules


def test_context_and_alignment_rules():
    assert decisions("master | 마스터 |", "content/ko/docs/contribute/localization_ko.md") == ["glossary"] * 2
    assert decisions("* Added HA to master", "content/en/blog/kubernetes-release-abc.md") == ["dated-record"]
    assert decisions("Use a multi-master cluster.", "content/en/blog/today.md") == ["role"]
    assert decisions("image: master", "content/en/examples/pod.yaml") == ["code"]


def test_graph_alignment_rules(tmp_path):
    project = Project("packs/kubernetes", tmp_path / "example.rl")
    cfg = project.config["corpus"][0]
    cfg.update(root=str(tmp_path), rev="")
    sources = ["The control plane handles this.", "Read [the page](/docs/control-plane).",
               "The master and the control plane communicate.", "These were historically called masters."]
    for lang, paragraphs in [("en", sources), ("ko", ["마스터가 동작한다."] * len(sources))]:
        tree = tmp_path / "content" / lang
        tree.mkdir(parents=True)
        (tree / "page.md").write_text("\n\n".join(paragraphs))
    build(project)
    scan(project)
    change = project.read("changes")[0]["id"]
    rows = plan(project.store, change, "ko")["mentions"]
    assert [m["rule"] for m in rows] == ["translated", "unclear", "unclear", "tense"]
    local = plan(project.store, change, "ko", translation_links=False)["mentions"]
    assert [m["rule"] for m in local] == ["unclear"] * len(sources)


def test_history_uses_the_target_of_the_recorded_change(project):
    from termline import api

    project.save("changes", [dict(id="shorten", from_concept="batch", lang="en", from_term="test batch",
                                  to_term="eval batch", decided_by="Team")])
    page = project.root / "docs/en/names.md"
    page.write_text("The test batch was renamed to eval batch.\n\n"
                    "The test batch was renamed to evaluation batch.\n")
    build(project)
    rows = [m for m in plan(project.store, "shorten", "en")["mentions"] if m["path"] == "en/names.md"]
    assert [m["action"] for m in rows] == ["keep", "review"]
    findings = api.check(project.store, page.read_text(), "en")["findings"]
    assert [f["start"] for f in findings if f["kind"] == "deprecated"] == [page.read_text().rindex("test batch")]


def test_source_history_only_applies_to_the_same_change(project):
    project.save("terms", [*project.read("terms"), dict(concept_id="batch", lang="ja", text="試行組",
                                                      status="deprecated", source_id="handbook")])
    project.save("changes", [
        dict(id=change, from_concept="batch", lang=lang, from_term=old, to_term=new, decided_by="Team")
        for change, lang, old, new in [("first", "en", "test batch", "evaluation batch"),
                                       ("first", "ja", "テストバッチ", "評価バッチ"),
                                       ("second", "ja", "試行組", "評価バッチ")]])
    for lang, body in [("en", "The test batch was renamed to evaluation batch."),
                       ("ja", "テストバッチと試行組を記録する。")]:
        (project.root / f"docs/{lang}/history.md").write_text(body)
    build(project)
    def rule(change):
        row, = [m for m in plan(project.store, change, "ja")["mentions"] if m["path"] == "ja/history.md"]
        return row["rule"]
    assert rule("first") == "builtin/translated-history"
    assert rule("second") == "builtin/unconfirmed"


def test_historical_record_glob_on_project_path(project):
    from termline import api

    project.config["history"] = {"paths": ["docs/*/releases/*/index.md"]}
    path = "docs/en/releases/spring/index.md"
    dest = project.root / path
    dest.parent.mkdir(parents=True)
    body = "We shipped the test batch."
    dest.write_text(body)
    build(project)
    mention, = [m for m in plan(project.store, "name-the-batch", "en")["mentions"]
                if m["path"] == "en/releases/spring/index.md"]
    assert (mention["action"], mention["rule"]) == ("review", "builtin/historical-record")
    rewritten = body.replace("test batch", "evaluation batch")
    findings = api.check(project.store, rewritten, "en", path, before=body)["findings"]
    assert [f["kind"] for f in findings if f["kind"] == "needs_review"] == ["needs_review"]


def test_glossary_uses_only_terminology_table():
    body = "A | B |\n\nEnglish | 한글 | 비고\n--- | --- | ---\nmaster | 마스터 |\n\nOther | table |"
    assert list(markdown_table(body, ["English", "한글"])) == [(5, ["master", "마스터"])]


def test_korean_boundaries_in_plan_apply_and_check(project):
    from termline import api

    project.config["corpus"][0].pop("pairing")
    rows = project.read("terms")
    for row in rows:
        if row["concept_id"] == "batch" and row["lang"] == "ko":
            row["text"] = "바구니" if row["status"] == "preferred" else "창"
    rows.append(dict(concept_id="batch", lang="ko", text="마스터", status="deprecated", note="", source_id=""))
    project.save("terms", rows)
    path = project.root / "docs/ko/boundaries.md"
    body = "창고에 작업창 창을 창에서는 창으로는 창에도 창동네 마스터노드 작업마스터 마스터가."
    path.write_text(body)
    build(project)
    mentions = [m for m in api.plan(project.store, "name-the-batch", "ko")["mentions"]
                if m["path"] == "ko/boundaries.md"]
    assert [(m["surface"], m["action"]) for m in mentions] == [
        ("창", "rename")] * 4 + [("마스터", "review")] * 2 + [("마스터", "rename")]
    why = api.why(project.store, mentions[-2]["id"])
    assert any(n.get("rationale") == "joined to another word" for n in why["nodes"])
    assert [m["surface"] for m in api.check(project.store, body, "ko")["findings"]] == ["창"] * 4 + ["마스터"]
    api.apply(project.store, "name-the-batch", project.root / "docs", "ko", write=True)
    assert path.read_text() == "창고에 작업창 바구니를 바구니에서는 바구니로는 바구니에도 창동네 마스터노드 작업마스터 바구니가."


@pytest.mark.parametrize(("lang", "term", "body", "match"), [
    ("zh-cn", "主节点", "在主节点上运行", True),
    ("ja-JP", "評価", "再評価する", True),
    ("ko-KR", "창", "작업창을", False),
    ("ko-KR", "창", "창으로는", True),
])
def test_regional_spellings(lang, term, body, match):
    import re
    from termline.resolve import spelling
    assert bool(re.search(spelling(term, lang), body)) is match


@pytest.mark.parametrize(("body", "lang"), [
    ("The guide quotes the word 창 in this example.", "en"),
    ("문서를 작성할 때 한글을 사용한다. Test.", "ko"),
    ("この文書で手順を説明します。", "ja"),
    ("在主节点上运行", "zh"),
    ("かなだけ", "ja"),
])
def test_document_script_shares(body, lang):
    from termline.ingest import document_language
    assert document_language("auto", "manual.md", body) == lang


def test_configured_directory_language_wins_over_text(project):
    from termline.graph import connect

    root = project.root / "notes"
    path = root / "fr/guide.md"
    path.parent.mkdir(parents=True)
    path.write_text("Entirely English sample text.")
    project.config["corpus"].extend([
        {"root": "docs", "langs": {"french/": "fr"}},
        {"root": "notes", "lang": "auto"},
    ])
    scan(project)
    with connect(project.store) as db:
        assert db.execute("MATCH (d:Document {path:'notes/fr/guide.md'}) RETURN d.lang AS lang").fetchone()["lang"] == "fr"


def test_regional_korean_apply_keeps_language_and_agrees_particle(project):
    from termline import api

    project.config["corpus"][0]["langs"]["ko/"] = "ko-KR"
    rows = project.read("terms")
    for row in rows:
        if row["lang"] == "ko":
            row["lang"] = "ko-KR"
            if row["text"] == "평가 묶음":
                row["text"] = "평가 배치"
    project.save("terms", rows)
    build(project)
    root = project.root / "docs"
    api.apply(project.store, "name-the-batch", root, "ko-KR", write=True)
    assert "평가 배치를 준비" in (root / "ko/evaluation.md").read_text()
