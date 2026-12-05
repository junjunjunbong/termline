import shutil
from pathlib import Path

import pytest

from termline.ingest import scan
from termline.project import Project, build


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "manual"
    shutil.copytree(Path("examples/quickstart"), root, ignore=shutil.ignore_patterns("*.rl", "__pycache__"))
    # Each test seeds its own queue. The walkthrough tests the shipped submission separately.
    (root / "vocab/proposals.csv").unlink(missing_ok=True)
    project = Project(root)
    build(project)
    scan(project)
    return project
