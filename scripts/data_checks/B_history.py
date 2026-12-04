"""Recover source edits and the first-parent history of HEAD path pairs."""
import collections
import difflib
import functools
import json
import re
from B_inventory import RAW, OUT, ZERO, HEAD, changes, tree, date, git
from B_terms import SEMANTIC, OLD, NEW, body, section, occurrences, save

FAMILIES = ("master", "whitelist")
BASE = ["ko_path", "commit_sha", "date", "author_handle", "before_line", "after_line",
        "en_commit_sha", "en_date"]
MORE = ["section","family","before_n","after_n","parent_ko_path","match","line_similarity","en_link","review"]

@functools.lru_cache(40000)
def state(oid, path):
    return frozenset(family for _,_,_,family,_,plain in occurrences(path, body(oid), SEMANTIC) if plain)

@functools.lru_cache(50000)
def lexical(oid):
    txt = body(oid)
    return frozenset(m.lastgroup for m in OLD.finditer(txt)), frozenset(k for k, rx in NEW.items() if rx.search(txt))

def simplify(s, fam):
    s = NEW[fam].sub("TERM", s)
    s = OLD.sub(lambda m: "TERM" if m.lastgroup == fam else m.group(), s)
    return re.sub(r"\s+", " ", s).strip()

def candidates(old, new):
    old_terms, next_terms = lexical(old)[0], lexical(new)[1]
    families = old_terms & next_terms
    if not families:
        return
    a, b = body(old).splitlines(), body(new).splitlines()
    # Exact unchanged lines are anchors. Unequal lines pair only within the same edit block.
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "replace":
            continue
        for fam in sorted(families):
            old_lines = [j for j in range(a1,a2) if any(m.lastgroup == fam for m in OLD.finditer(a[j]))]
            new_lines = [j for j in range(b1,b2) if NEW[fam].search(b[j])]
            pairs = []
            for i in old_lines:
                xold = sum(m.lastgroup == fam for m in OLD.finditer(a[i]))
                xnew = len(NEW[fam].findall(a[i]))
                for j in new_lines:
                    if (xold <= sum(m.lastgroup == fam for m in OLD.finditer(b[j])) or
                            xnew >= len(NEW[fam].findall(b[j]))):
                        continue
                    x, y = simplify(a[i],fam), simplify(b[j],fam)
                    score = difflib.SequenceMatcher(None,x,y,autojunk=False).ratio()
                    pairs.append((-score, abs((i-a1)/max(1,a2-a1) - (j-b1)/max(1,b2-b1)),i,j))
            used_a, used_b = set(), set()
            for neg, _, i, j in sorted(pairs):
                if i in used_a or j in used_b:
                    continue
                used_a.add(i)
                used_b.add(j)
                yield fam, i+1, j+1, a[i], b[j], -neg

def renamed_inputs():
    grouped = collections.defaultdict(lambda: [set(),set()])
    for sha, *_, p, a, b in changes("edits"):
        if p.startswith("content/ko/"):
            if a == ZERO:
                grouped[sha][0].add(p)
            elif b == ZERO:
                grouped[sha][1].add(p)
    found = {}
    for sha,(adds,dels) in grouped.items():
        if not adds or not dels:
            continue
        # Limit similarity detection to added/deleted text paths under the Korean tree.
        raw = git("diff-tree", "--no-commit-id", "-r", "-M", "--name-status", sha+"^", sha, "--", *sorted(adds|dels)).decode()
        for line in raw.splitlines():
            fields = line.split("\t")
            if fields[0].startswith("R"):
                found[(sha,fields[2])] = fields[1]
    return found

def run():
    files = tree(HEAD)
    pairs = {p[11:] for p in files if p.startswith("content/ko/") and "content/en/"+p[11:] in files}
    en_needed = {r[6][11:] for r in changes("edits") if r[6].startswith("content/ko/")}
    origins = collections.defaultdict(list)
    en_events = collections.defaultdict(list)
    ko_rows, authors = [], {}
    moves = renamed_inputs()
    for sha, ct, at, author, email, parents, path, old, new in changes("edits"):
        if new == ZERO or path[11:] not in en_needed:
            continue
        parent_path = moves.get((sha,path),path)
        if parent_path != path:
            old = git("rev-parse", sha+"^:"+parent_path).decode().strip()
        if old == ZERO:
            continue
        origins[(path, old, new)].append(sha)
        olds = lexical(old)[0]
        if not olds:
            continue
        is_ko = path.startswith("content/ko/")
        for fam, i, j, before, after, score in candidates(old,new):
            item = dict(sha=sha,date=date(ct),before_n=i,after_n=j,before=before,after=after,score=round(score,3))
            if not is_ko:
                en_events[(path[11:],fam)].append(item)
                continue
            authors[email] = (sha,author)
            ko_rows.append(dict(ko_path=path,commit_sha=sha,date=date(ct),author_handle=email,before_line=before,after_line=after,
                                en_commit_sha="",en_date="",section=section(path),family=fam,before_n=i,after_n=j,
                                parent_ko_path=parent_path,match="same edit block",line_similarity=round(score,3),
                                en_link="",review=""))
    # Raw evidence for per-passage cross-language verification, with all candidate source revisions retained.
    (RAW / "en_events.json").write_text(json.dumps({k[0]+"|"+k[1]:v for k,v in en_events.items() if v},ensure_ascii=False))
    (RAW / "authors.json").write_text(json.dumps(authors,ensure_ascii=False))
    # Track terminal file states on the published branch, clearing history on path recreation.
    stops, tip = {}, {}
    for sha, ct, _, _, _, _, path, old, new in reversed(list(changes("mainline"))):
        if path[11:] not in pairs:
            continue
        assert tip.get(path, old) == old, ("disconnected path history", sha, path)
        tip[path] = new
        for fam in FAMILIES:
            key = (path,fam)
            if old == ZERO or new == ZERO:
                stops.pop(key,None)
            before, after = fam in state(old,path), fam in state(new,path)
            if after:
                stops.pop(key,None)
            elif before and new != ZERO:
                orig = origins.get((path,old,new),[])
                stops[key] = (sha,date(ct),orig[0] if len(orig)==1 else "")
    assert all(tip.get(p) == oid for p,oid in files.items() if p[11:] in pairs)
    lagrows = []
    from datetime import date as parsed
    for suffix in sorted(pairs):
        for fam in FAMILIES:
            row = dict(path=suffix,section=section("content/ko/"+suffix),family=fam)
            for lang in ("en","ko"):
                p = "content/"+lang+"/"+suffix
                key = (p,fam)
                status = "present" if fam in state(files[p],p) else "removed" if key in stops else "never observed"
                sha,when,origin = stops.get(key,("","",""))
                row.update({lang+"_status":status,lang+"_sha":sha,lang+"_date":when,lang+"_edit_sha":origin})
            row["lag_days"] = ((parsed.fromisoformat(row["ko_date"])-parsed.fromisoformat(row["en_date"])).days
                               if row["en_date"] and row["ko_date"] else "")
            lagrows.append(row)
    raw_paths = {p.decode() for p in git("ls-tree","-rz","--name-only",HEAD,"--","content/en","content/ko").split(b"\0") if p}
    media = sorted(p[11:] for p in raw_paths if p.startswith("content/ko/") and p[11:] not in pairs and "content/en/"+p[11:] in raw_paths)
    for suffix in media:
        for fam in FAMILIES:
            row = dict.fromkeys(lagrows[0],"")
            row.update(path=suffix,section=section("content/ko/"+suffix),family=fam,en_status="media",ko_status="media")
            lagrows.append(row)
    save(OUT / "path_lags.csv.gz",lagrows,lagrows[0].keys())
    stale = [r for r in lagrows if r["ko_status"]=="present" and r["en_status"]!="present"]
    save(RAW/"stale_screen.csv",stale,lagrows[0].keys())
    save(RAW/"ko_candidates.csv",sorted(ko_rows,key=lambda r:(r["ko_path"],r["commit_sha"],r["before_n"])),BASE+MORE)
    print("KO",len(ko_rows),len({r["ko_path"] for r in ko_rows}),"EN candidate lines",sum(map(len,en_events.values())),
          "paired text paths",len(pairs),"stale path families",len(stale),"edits with path move",len(moves))
    print("KO counts by area and family",collections.Counter((r["section"],r["family"]) for r in ko_rows))
    print("path lag status",collections.Counter((r["section"],r["en_status"],r["ko_status"]) for r in lagrows))

if __name__ == "__main__":
    run()
