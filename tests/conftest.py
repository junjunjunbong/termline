import shutil
from pathlib import Path

import pytest

from termline.ingest import scan
from termline.project import Project, build


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "manual"
    shutil.copytree(Path("examples/quickstart"), root, ignore=shutil.ignore_patterns("*.rl", "__pycache__"))
    project = Project(root)
    build(project)
    scan(project)
    return project
