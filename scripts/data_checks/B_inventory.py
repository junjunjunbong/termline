"""Materialize only text objects needed for the B measurements."""
import collections
import datetime as dt
import os
import sqlite3
import subprocess
import zlib
from pathlib import Path
from B_sources import RAW, HEAD, WEBSITE, OUT, digest

ZERO = "0" * 40
DB = RAW / "objects.sqlite"
BINARY = {".gif", ".png", ".jpeg", ".jpg", ".xcf", ".mp4", ".webp", ".pdf", ".ico",
          ".woff", ".woff2", ".tiff", ".mov", ".zip", ".psd", ".gz", ".tgz", ".pptx"}
FMT = "%x1e%H%x09%ct%x09%at%x09%an%x09%ae%x09%P"

def git(*args, **kw):
    return subprocess.check_output(["git", "-C", str(WEBSITE), "-c", "core.quotePath=false", *args], **kw)

def prepare():
    for name, args in [("edits", ["--full-history", "--no-merges"]), ("combined", ["--full-history","--min-parents=2","--diff-merges=combined"]), ("mainline", ["--first-parent", "--diff-merges=first-parent"])]:
        with (RAW / (name + ".log")).open("wb") as out:
            subprocess.run(["git", "-C", str(WEBSITE), "-c", "core.quotePath=false", "log",
                            "--format=" + FMT, "--raw", "--no-abbrev", "--no-renames", *args, HEAD,
                            "--", *(["content/ko"] if name == "combined" else ["content/en","content/ko"])], check=True, stdout=out)

def changes(name):
    for item in (RAW / (name + ".log")).read_bytes().split(b"\x1e")[1:]:
        header, *lines = item.decode().splitlines()
        sha, ct, at, author, email, parents = header.split("\t")
        for line in lines:
            if not line:
                continue
            mode, path = line.split("\t")
            if Path(path).suffix.lower() in BINARY:
                continue
            if mode.startswith("::"):
                n = len(mode) - len(mode.lstrip(":"))
                ids = mode.split()[n+1:-1]
                for old in ids[:-1]:
                    yield sha, int(ct), int(at), author, email, parents, path, old, ids[-1]
                continue
            _, _, old, new, _ = mode.split()
            yield sha, int(ct), int(at), author, email, parents, path, old, new

def tree(sha):
    files = {}
    for line in git("ls-tree", "-rz", sha, "--", "content/en", "content/ko").split(b"\0"):
        if line:
            header, path = line.decode().split("\t")
            if Path(path).suffix.lower() not in BINARY:
                files[path] = header.split()[2]
    return files

def date(ts):
    return dt.datetime.fromtimestamp(int(ts), dt.timezone.utc).date().isoformat()

def snapshots():
    end = date(git("show", "-s", "--format=%ct", HEAD))
    for year in range(2020, int(end[:4]) + 1):
        stamp = str(year) + "-01-01"
        sha = git("rev-list", "--first-parent", "-1", "--before=" + stamp + "T00:00:00Z", HEAD).decode().strip()
        yield stamp, sha
    yield "HEAD", HEAD

def cache():
    paths = collections.defaultdict(set)
    for _, sha in snapshots():
        for path, oid in tree(sha).items():
            paths[path].add(oid)
    ko = {r[6][11:] for r in changes("edits") if r[6].startswith("content/ko/")}
    for name in ("edits", "mainline", "combined"):
        for *_, path, old, new in changes(name):
            if path[11:] in ko:
                paths[path].update({old, new} - {ZERO})
    manifest = RAW / "manifest.tsv"
    with manifest.open("w") as f:
        for path, objs in sorted(paths.items()):
            for oid in sorted(objs):
                f.write(path + "\t" + oid + "\n")
        f.write("LICENSE\t" + git("rev-parse", HEAD + ":LICENSE").decode().strip() + "\n")
    conn = sqlite3.connect(DB)
    conn.execute("CREATE TABLE IF NOT EXISTS blobs(oid TEXT PRIMARY KEY, data BLOB)")
    todo = sorted(set.union(*paths.values()) - {r[0] for r in conn.execute("SELECT oid FROM blobs")})
    print("manifest", digest(manifest), "new text objects", len(todo), flush=True)
    # --batch-check with lazy fetch disabled distinguishes cached from promised objects.
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1")
    for ix in range(0, len(todo), 4000):
        group = todo[ix:ix + 4000]
        ids = ("\n".join(group) + "\n").encode()
        missing = [l.split()[0] for l in git("cat-file", "--batch-check=%(objectname)", input=ids, env=env).splitlines()
                   if l.endswith(b" missing")]
        if missing:
            git("-c", "fetch.negotiationAlgorithm=noop", "-c", "maintenance.auto=false", "fetch",
                "--no-tags", "--no-write-fetch-head", "--recurse-submodules=no", "--stdin", "origin",
                input=b"\n".join(missing) + b"\n", stderr=subprocess.PIPE)
        child = subprocess.Popen(["git", "-C", str(WEBSITE), "cat-file", "--batch"],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        for oid in group:
            child.stdin.write((oid + "\n").encode())
            child.stdin.flush()
            obj, typ, size = child.stdout.readline().split()
            assert obj.decode() == oid and typ == b"blob"
            data = child.stdout.read(int(size))
            assert child.stdout.read(1) == b"\n"
            if b"\x00" in data[:8000]:
                data = b""
            conn.execute("INSERT INTO blobs VALUES (?,?)", (oid, zlib.compress(data, 1)))
        child.stdin.close()
        assert child.wait() == 0
        conn.commit()
        print("cached", ix + len(group), "/", len(todo), flush=True)
    conn.close()

if __name__ == "__main__":
    prepare()
    cache()
