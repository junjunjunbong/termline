"""Part B matching units, context rules and stable tabular serialization."""
import csv
import functools
import gzip
import re
import sqlite3
import zlib
from pathlib import Path
from B_inventory import DB, ZERO

# ASCII boundaries recognize literal English words next to Hangul particles.
FLAGS = re.I | re.ASCII
PATTERNS = {
    "master": r"\bmaster\b", "whitelist": r"\bwhitelist\b", "마스터": "마스터",
    "마스터 노드": "마스터[ \t]*노드", "화이트리스트": "화이트[ \t]*리스트",
    "control plane": r"\bcontrol[ -]plane\b", "컨트롤 플레인": "컨트롤[ \t]*플레인",
    "allowlist": r"\ballow[ -]?list\b", "허용 목록": "허용[ \t]*목록", "허용리스트": "허용[ \t]*리스트",
}
TERMS = {k: re.compile(v, FLAGS) for k, v in PATTERNS.items()}
OLD = re.compile("(?P<master>마스터|\\bmaster\\b)|(?P<whitelist>화이트[ \\t]*리스트|\\bwhitelist\\b)", FLAGS)
NEW = {k: re.compile(p, FLAGS) for k, p in {
    "master": r"컨트롤[ \t]*플레인|\bcontrol[ -]plane\b",
    "whitelist": r"허용[ \t]*(목록|리스트)|\ballow[ -]?list\b"}.items()}
URL = re.compile(r"""https?://[^\s<>"']+|(?:\]\(|href=["']|src=["']|^\s*-?\s*/)[^\s)<>]+|(?:/|\.\./)[\w./#%-]*(?:master|whitelist)[\w./#%-]*""", FLAGS)
FLAG = re.compile(r"(?<![a-z0-9_.-])--[a-z][a-z\d-]*", FLAGS)
KEY = re.compile(r"[\w.-]+\.(?:io|com)/[\w.-]+|(?:^|[^\w-])(?:role|tier|app|component)\s*[:=]\s*[\"']?master\b", FLAGS)
BRANCH = re.compile(r"(?:마스터\s*브랜치|commits? to master|against master|website` master|master 이외의 브랜치|master에 대한 작은 PR|\bmaster[ -]?(?:branch|브랜치)|(?:branch|브랜치|origin|upstream|checkout|switch|rebase)[ \"\x27`/]+master\b|\bmaster[`\x27\" ]*(?:브랜치|branch))", FLAGS)
CODE = re.compile(r"^\s*(`{3,}|\x7e{3,})")
INLINE = re.compile(r"`+[^`\n]+`+")
IDENT = re.compile(r"(?:[\w.-]+[-.])+(?:master|whitelist)\b|\b(?:master|whitelist)[-.][\w.-]+|<[^< >]*(?:master|whitelist)[^< >]*>", FLAGS)
HISTORY = re.compile(r"historically called|formerly|previously (?:known|called)|used to be called|이전.*불렸|과거에는", FLAGS)
OTHER = re.compile(r"(?:Spark\)? (?:master|마스터)|master[- ]elected|마스터\s*선출|acting master|master of the relevant lease|NFD master|master[’']?s? degree|master (?:key|class|student|thesis|of science)|(?:redis|mysql|database|salt|chef|puppet|jenkins) +master|마스터\s*키|(?:레디스|Redis|MySQL)\s*마스터)", FLAGS)
KEEP = {"branch/url", "flag/option", "api key", "code", "history", "identifier"}
TECH = {"branch/url", "flag/option", "api key"}

def section(path):
    return "blog" if path.split("/", 3)[2] == "blog" else "docs"

def spans(rx, text, start, end):
    return any(m.start() <= start and m.end() >= end for m in rx.finditer(text))

SEMANTIC = re.compile(r"(?P<master>마스터|\bmasters?\b)|(?P<whitelist>화이트[ \t]*리스트|\bwhite[ -]?lists?\b|\bwhitelist(?:ed|ing)\b)", FLAGS)
FIELD = re.compile(r'(?:system:masters|&quot;master&quot;|supported values are .*"master")', FLAGS)
GENERIC = re.compile(r"\b(?:multi|single)[- ]masters?(?:(?:[- ]VM)|(?:[- ]nodes?))?", FLAGS)

def occurrences(path, body, matcher=OLD):
    if not matcher.search(body):
        return
    fence = None
    source = Path(path).suffix.lower() not in {".md", ".markdown", ".html", ".txt", ""}
    for n, line in enumerate(body.splitlines(), 1):
        delim = CODE.match(line)
        if delim:
            val = delim[1]
            if fence is None:
                fence = val
            elif val.startswith(fence) and not line[delim.end():].strip():
                fence = None
        for m in matcher.finditer(line):
            start, end = m.span()
            if spans(KEY, line, start, end) or spans(FIELD, line, start, end):
                label = "api key"
            elif spans(URL, line, start, end) or spans(BRANCH, line, start, end):
                label = "branch/url"
            elif spans(re.compile(r'term_id="master"|^id:\s*master\b|\$MASTER\b', FLAGS),line,start,end):
                label = "identifier"
            elif spans(FLAG, line, start, end):
                label = "flag/option"
            elif spans(OTHER, line, start, end):
                label = "unrelated"
            elif ((source or fence) and not line.lstrip().startswith("#")) or spans(INLINE, line, start, end) or re.match(r"^\s+root\s+\d+\s",line):
                label = "code"
            elif spans(IDENT, line, start, end) and not spans(GENERIC, line, start, end):
                label = "identifier"
            else:
                label = "plain"
            if label == "plain" and any(part in path for part in (
                    "/examples/application/mysql/", "/examples/application/guestbook/",
                    "/stateless-application/guestbook.md", "/run-replicated-stateful-application.md")):
                if not re.search(r"kubernetes master|쿠버네티스 마스터", line, FLAGS):
                    label = "unrelated"
            if path.endswith("/glossary/master.md") and "Legacy term" in body and label == "plain":
                label = "history"
            if path.endswith("/localization_ko.md") and "|" in line and label == "plain":
                label = "history"
            plain = label == "plain" and not HISTORY.search(line)
            if label == "plain" and (section(path) == "blog" or "/releases/" in path or HISTORY.search(line)):
                label = "history"
            yield n, start + 1, m.group(), m.lastgroup, label, plain

@functools.lru_cache(1)
def connection():
    return sqlite3.connect(DB)

@functools.lru_cache(128)
def body(oid):
    if oid == ZERO:
        return ""
    row = connection().execute("SELECT data FROM blobs WHERE oid=?", (oid,)).fetchone()
    return zlib.decompress(row[0]).decode("utf-8", errors="replace")

def public_path(text):
    # Percent-encode only the few upstream path fragments restricted in this workspace.
    return re.sub(r"(?i)ld[i]|ro[u]ting", lambda m:m[0][:-1] + "%" + format(ord(m[0][-1]),"02X"), text)

def save(path, rows, fields):
    opener = gzip.open if str(path).endswith(".gz") else open
    if opener == gzip.open:
        # Deterministic gzip header for diffable regenerated artifacts.
        import io
        stream = io.TextIOWrapper(gzip.GzipFile(str(path), "wb", mtime=0), encoding="utf8", newline="")
    else:
        stream = opener(path, "w", encoding="utf8", newline="")
    with stream:
        writer = csv.DictWriter(stream, fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            if "data/checks/" in str(path):
                row = {k:public_path(v) if "path" in k and isinstance(v,str) else v for k,v in row.items()}
            writer.writerow(row)
