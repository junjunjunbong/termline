import json
import subprocess

import pytest

from termline import api
from termline.cli import main
from termline.graph import connect
from termline.ingest import eligible, files_at, scan
from termline.project import HEADERS, Project, build, init


def test_importers_merge_tables_by_headers_and_language(tmp_path):
    init(tmp_path)
    project = Project(tmp_path)
    for name, header in HEADERS.items():
        assert (project.vocab / f"{name}.csv").read_text().strip() == header
    table = tmp_path / "glossary.md"
    table.write_text(
        "Wrong | Header\n---|---\nA|B\n\n| 한글 | 뜻 | English |\n|:---|---|---:|\n"
        "| 기준 | note | base |\n| 점수 | note | score |\n| | missing | skip |\n"
    )
    args = [
        "import",
        "markdown-table",
        str(table),
        "--columns",
        "English=en,한글=ko",
        "--project",
        str(tmp_path),
    ]
    main(args)
    main(args)
    init(tmp_path)
    assert len(project.read("terms")) == 4
    data = tmp_path / "terms.csv"
    data.write_text('Source,Target\nbase,"기준, 기본"\nbase,기준\n', encoding="utf-8")
    main(
        [
            "import",
            "csv-dictionary",
            str(data),
            "--from-col",
            "Source",
            "--to-col",
            "Target",
            "--lang",
            "ko",
            "--project",
            str(tmp_path),
        ]
    )
    build(project)
    match = api.lookup(project.store, "기준, 기본", "ko")["matches"][0]
    assert match["query_status"] == "allowed" and match["use"] == {"en": "base", "ko": "기준"}
    with connect(project.store) as db:
        assert db.execute("MATCH (:Term)-[e:TRANSLATES]->(:Term) RETURN count(e) AS n").fetchone()["n"] == 3
    table.write_text("Wrong | Header\n---|---\nA|B")
    with pytest.raises(SystemExit):
        main(args)


def test_empty_project_and_invalid_rebuild_preserve_store(tmp_path):
    init(tmp_path)
    p = Project(tmp_path)
    build(p)
    scan(p)
    assert api.lookup(p.store, "word") == {"query": "word", "matches": []}
    assert api.check(p.store, "QXZ", "en")["counts"] == {"undefined_abbreviation": 1}
    old = p.store.read_bytes()
    p.save("concepts", [dict(id="c", name="word", definition="", status="active")])
    p.save("terms", [dict(concept_id="c", text="a", lang="en", status="allowed", note="", source_id="")])
    with pytest.raises(ValueError, match="exactly one preferred"):
        build(p)
    assert p.store.read_bytes() == old


def test_globs_and_working_tree_exclusions(tmp_path):
    assert eligible("en/index.md", ["en/**/*.md"])
    assert eligible("en/topic/nested/a.md", ["en/**/*.md"])
    assert not eligible("ko/nested/en/a.md", ["en/**/*.md"])
    assert not eligible("en/a.txt", ["**/*.md"])
    (tmp_path / "valid.md").write_text("a\r\nb")
    (tmp_path / "bad.md").write_bytes(b"\xff")
    (tmp_path / "link.md").symlink_to(tmp_path / "valid.md")
    assert files_at(tmp_path, {}) == ("working-tree", {"valid.md": "a\r\nb"})


def test_changed_lines_in_git(project, capsys):
    # An index tree suffices as the diff base. No commit or branch is needed.
    root = project.root

    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()

    git("init", "-q")
    draft = root / "draft with spaces.md"
    draft.write_text("A test batch.\nNothing to edit.\n")
    git("add", draft.name)
    tree = git("write-tree")
    draft.write_text("A test batch.\nUse the score guide.\n")
    main(["check", "--project", str(root), "--diff", tree, "--lang", "en", "--format", "json"])
    findings = json.loads(capsys.readouterr().out)["findings"]
    assert [(f["surface"], f["line"], f["path"]) for f in findings] == [("score guide", 2, draft.name)]


def test_git_snapshot_reads_blobs_independently_of_working_copy(tmp_path):
    from pathlib import Path

    root = Path.cwd()
    git_dir = subprocess.check_output(["git", "rev-parse", "--absolute-git-dir"], text=True).strip()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    (tmp_path / ".git").write_text(f"gitdir: {git_dir}\n")
    (tmp_path / "README.md").write_text("An unsaved version for this test.")
    expected = subprocess.check_output(["git", "-C", str(root), "show", revision + ":README.md"]).decode()
    assert files_at(tmp_path, {"rev": revision, "include": ["README.md"]}) == (
        revision,
        {"README.md": expected},
    )


def test_multiple_corpora_working_paths_and_raw_percent_text(project):
    separate = project.root / "notes"
    separate.mkdir()
    doc = separate / "90%20complete.md"
    doc.write_bytes("90% ready.\r\nUse the test batch.".encode())
    with (project.root / "termline.toml").open("a") as f:
        f.write('\n[[corpus]]\nroot = "notes"\nlang = "fr"\ninclude = ["**/*.md"]\n')
    project = Project(project.root)
    scan(project)
    row = api.plan(project.store, "name-the-batch", "fr")["mentions"][0]
    assert row["path"] == "notes/90%20complete.md"
    assert row["action"] == "review" and row["replacement"] is None
    evidence = api.why(project.store, row["id"])
    assert any(n.get("text") == doc.read_bytes().decode() for n in evidence["nodes"])
