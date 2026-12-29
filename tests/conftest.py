import shutil
from pathlib import Path

import pytest

from termline.ingest import scan
from termline.project import Project, build


@pytest.fixture
def project(tmp_path, monkeypatch):
    config = tmp_path / "test.gitconfig"
    config.write_text("[user]\n\tname = Test Reviewer\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    root = tmp_path / "manual"
    shutil.copytree(Path("examples/quickstart"), root, ignore=shutil.ignore_patterns("*.db", "*.rl", "__pycache__"))
    # Each test seeds its own queue. The walkthrough tests the shipped submission separately.
    (root / "vocab/proposals.csv").unlink(missing_ok=True)
    project = Project(root)
    build(project)
    scan(project)
    return project
