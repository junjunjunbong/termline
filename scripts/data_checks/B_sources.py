"""Cache and fingerprint the primary sources used by part B."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

RAW = Path("data/raw/kubernetes")
OUT = Path("data/checks/B")
WEBSITE = RAW / "website"
HEAD = "d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f"
COMMUNITY = "66c4e8d5510591da8a44b1c30b4e8aa140607891"
ENHANCEMENTS = "a08f18b475dbb440bbd38ff85f6be89a273fbfe1"
KEP = "keps/sig-cluster-lifecycle/kubeadm/2067-rename-master-label-taint/"

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def source(name, repo, rev, path):
    return name, "https://raw.githubusercontent.com/kubernetes/{}/{}/{}".format(repo, rev, path)

SOURCES = dict([
    source("kep.md", "enhancements", ENHANCEMENTS, KEP + "README.md"),
    source("kep.yaml", "enhancements", ENHANCEMENTS, KEP + "kep.yaml"),
    source("enhancements-LICENSE", "enhancements", ENHANCEMENTS, "LICENSE"),
    source("naming.md", "community", COMMUNITY, "sig-architecture/naming/recommendations/001-master-control-plane.md"),
    source("allowlist.md", "community", COMMUNITY, "sig-architecture/naming/recommendations/002-blacklist-whitelist-allowlist-denylist.md"),
    source("community-LICENSE", "community", COMMUNITY, "LICENSE"),
    ("issue-21621.json", "https://api.github.com/repos/kubernetes/website/issues/21621"),
])

def author_sources():
    authors = json.loads((RAW / "authors.json").read_text())
    # A verified permitted-wording paraphrase falls outside the literal-pair scan.
    extra = subprocess.check_output(["git","-C",str(WEBSITE),"show","-s","--format=%ae%x09%H%x09%an","a91c341b"]).decode().strip().split("\t")
    authors.setdefault(extra[0],extra[1:])
    return {email: (sha, "https://api.github.com/repos/kubernetes/website/commits?sha=" + sha + "&per_page=1")
            for email, (sha, _) in authors.items()}


def handles(download=False):
    result = {}
    for email, (sha, url) in author_sources().items():
        path = RAW / ("author-" + sha + ".json")
        if download and not path.exists():
            subprocess.run(["curl", "--fail", "--retry", "3", "-LsS", url, "-o", str(path)], check=True)
        info, = json.loads(path.read_text())
        assert info["sha"] == sha and info["commit"]["author"]["email"].lower() == email.lower()
        result[email] = info["author"]["login"]
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--authors", action="store_true")
    args = parser.parse_args()
    if args.authors:
        print(list(handles(args.download).values()))
        raise SystemExit
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        path = RAW / name
        if args.download and not path.exists():
            subprocess.run(["curl", "--fail", "--retry", "3", "-LsS", url, "-o", str(path)], check=True)
        print(name, digest(path), url)
    issue = json.loads((RAW / "issue-21621.json").read_text())
    print(issue["created_at"], issue["closed_at"], issue["body"])
    print((RAW / "kep.yaml").read_text())
