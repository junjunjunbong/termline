"""Try the spelling review on a disposable handbook, without a model."""

import argparse
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from termline import api
from termline.gaps import link_label
from termline.project import Project, build
from termline.review import Review, prepare
from termline.review_server import serve


def demonstrate(project, interactive):
    change, word = "name-the-batch", "試験組"
    for lang, sentence in (("en", "Review the evaluation batch before publication."),
                           ("ja", "公開前に試験組を確認する。")):
        (project.root / "docs" / lang / "publication.md").write_text(sentence + "\n", encoding="utf-8")
    build(project, scan_corpus=True)
    group, = api.gaps(project.store, change, "ja")["groups"]
    passage, = [p for p in group["passages"] if p["path"] == "ja/publication.md"]
    print(f'Missing Japanese spelling at {passage["path"]}, line {passage["line"]}')
    print(passage["text"])
    print("Source:", passage["marked_source"])
    print("Link:", link_label(passage))
    proposal = api.propose(project.store, word, lang="ja", proposed_by="Scripted agent", kind="old-spelling",
                           concept_id=group["concept_id"], evidence_ids=[passage["id"]])
    assert proposal["status"] == "pending"
    print("Scripted agent proposed", word, "as an old Japanese spelling of", group["concept"] + ".")
    if interactive:
        review = Review(project, prepare(project)["session"])
        print("Open the printed address. Decide the spelling, then click Finish.", flush=True)
        serve(review, browser=True)
    else:
        api.approve(project.store, proposal["proposal_id"], decided_by="Scripted person")
        print("Scripted person approved the spelling.")

    plan = api.plan(project.store, change, "ja")
    rows = [r for r in plan["mentions"] if r["path"] == passage["path"]]
    if interactive and not rows:
        print("This passage has no approved old spelling in the plan.")
        return
    row, = rows
    assert row["action"] == "rename"
    evidence = api.why(project.store, row["id"])
    decision, = [e for e in evidence["edges"] if e["rel"] == "DECIDED_BY" and e.get("source_passage")]
    assert decision["source_passage"] == passage["source_id"] and decision["local_action"] == "review"
    source = next(n for n in evidence["nodes"] if n["label"] == "Passage" and n["id"] == decision["source_passage"])
    assert any(e["rel"] == "USES" and e["from"] == ["Passage", source["id"]] for e in evidence["edges"])
    print(f'Automatic rename: {row["surface"]} → {row["replacement"]}')
    print("The aligned source already uses the adopted term:", source["text"])
    print("Without the translation link this passage needs review.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", action="store_true", help="decide the proposal yourself on the local review page")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="termline-spelling-") as folder:
        root = shutil.copytree(Path(__file__).resolve().parent, Path(folder) / "handbook",
                               ignore=shutil.ignore_patterns("*.db", "*.db-wal", "*.db-shm", "*.rl",
                                                             ".env", ".env.*", ".cache", "__pycache__"))
        demonstrate(Project(root), args.review)
    print("Temporary handbook removed.")


if __name__ == "__main__":
    main()
