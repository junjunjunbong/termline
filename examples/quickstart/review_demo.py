"""Run from the repository root: uv run python examples/quickstart/review_demo.py"""

import argparse
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from termline import batch
from termline.project import Project, build
from termline.review import Review, prepare
from termline.review_server import serve


def main(argv=None):
    parser = argparse.ArgumentParser(description="Open the quickstart apply review on a temporary copy.")
    parser.add_argument("--no-browser", action="store_true", help="print the URL without opening a browser")
    args = parser.parse_args(argv)
    source = Path(__file__).resolve().parent
    try:
        with TemporaryDirectory(prefix="termline-review-") as temporary:
            root = shutil.copytree(source, Path(temporary) / "handbook", ignore=shutil.ignore_patterns(
                "*.db", "*.db-wal", "*.db-shm", "*.rl", "*.termline-server.json", ".cache", "__pycache__", ".env", ".env.*"))
            project = Project(root.resolve())
            build(project, scan_corpus=True)
            session = prepare(project, batch.ALL)["session"]
            serve(Review(project, session), browser=not args.no_browser)
    except KeyboardInterrupt:
        pass
    except OSError as exc:
        parser.exit(1, f"Could not open the local review page: {exc.strerror or exc}\n")


if __name__ == "__main__":
    main()
