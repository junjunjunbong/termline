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


def test_glossary_uses_only_terminology_table():
    body = "A | B |\n\nEnglish | 한글 | 비고\n--- | --- | ---\nmaster | 마스터 |\n\nOther | table |"
    assert list(markdown_table(body, ["English", "한글"])) == [(5, ["master", "마스터"])]
