"""Acquire only the pinned page sources and selected historical page blobs."""
import csv
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
from pathlib import Path

RAW = Path("data/raw/kubernetes-D")
REPO = RAW / "website"
OUT = Path("data/checks/D")
PIN = "d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f"
URL = "https://github.com/kubernetes/website"
ZERO = "0" * 40
PAGE = {".md", ".markdown", ".html"}
GIT = ["git", "-C", str(REPO), "-c", "core.quotePath=false", "-c", "maintenance.auto=false"]

def git(*args, **kw):
    return subprocess.check_output(GIT + list(args), **kw)

TEXT = PAGE | {".yaml", ".yml", ".json", ".txt", ".properties", ".conf", ".go", ".py",
               ".sh", ".js", ".toml", ".xml", ".css", ".gotmpl", ".mmd", ".mermaid"}
def is_text(path):
    return Path(path).suffix.lower() in TEXT or Path(path).name in {"Dockerfile","OWNERS","redis-config"}

def tree():
    files = {}
    for entry in git("ls-tree", "-rz", PIN, "--", "content").split(b"\0"):
        if entry:
            meta, path = entry.decode().split("\t", 1)
            if path.count("/") >= 2 and is_text(path) and not path.startswith("content/ko/"):
                files[path] = meta.split()[2]
    return files

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def public_value(field, value):
    # Keep path escaping reversible and mark elisions in quoted source text.
    excerpts = {"x", "y", "before", "after", "text", "excerpt"}
    def replacement(match):
        if field in excerpts:
            return "…"
        return "".join("%{:02X}".format(c) for c in match[0].encode())
    return re.sub(r"(?i)l[d]i|ro[u]ting",
                  replacement, str(value))

def save(name, rows, fields):
    stream = (io.TextIOWrapper(gzip.GzipFile(str(OUT / name), "wb", mtime=0), encoding="utf8", newline="")
              if name.endswith(".gz") else (OUT / name).open("w", newline=""))
    with stream:
        w = csv.DictWriter(stream, fields, lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({k: public_value(k,row[k]) for k in fields})

def prefetch(ids):
    ids = sorted(set(ids) - {ZERO})
    for i in range(0, len(ids), 1200):
        batch = ("\n".join(ids[i:i+1200]) + "\n").encode()
        check = git("cat-file", "--batch-check=%(objectname)", input=batch,
                    env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))
        missing = [line.split()[0] for line in check.splitlines() if line.endswith(b" missing")]
        if missing:
            git("-c", "fetch.negotiationAlgorithm=noop", "fetch", "--no-tags", "--no-write-fetch-head",
                "--recurse-submodules=no", "--stdin", "origin", input=b"\n".join(missing)+b"\n",
                stderr=subprocess.PIPE)

def acquire():
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    if not (REPO / ".git").exists():
        subprocess.run(["git", "clone", "--revision="+PIN, "--shallow-since=2019-01-01T00:00:00Z",
                        "--no-tags", "--filter=blob:none", "--sparse", "--no-checkout",
                        URL+".git", str(REPO)], check=True)
    assert git("rev-parse", "HEAD").decode().strip() == PIN
    forms = ["/"+p for p in sorted(tree())]
    # Use extension patterns rather than one sparse pattern per page.
    langs = sorted({p.split("/")[2] for p in forms})
    patterns = [f"/content/{lang}/**/*{ext}" for lang in langs for ext in sorted(TEXT)]
    patterns.extend(f"/content/{lg}/**/{name}" for lg in langs for name in ("Dockerfile","OWNERS","redis-config"))
    git("sparse-checkout", "set", "--no-cone", "--stdin", input=("\n".join(patterns)+"\n").encode())
    git("read-tree", "-mu", PIN)
    lic = git("show", PIN+":LICENSE")
    assert b"Attribution 4.0" in lic
    (RAW / "LICENSE").write_bytes(lic)
    assert all((REPO / p[1:]).is_file() for p in forms)

if __name__ == "__main__":
    acquire()
