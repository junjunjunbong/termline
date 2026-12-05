"""Match page-level edits from Git and recover their default-branch publication dates."""
import collections
import datetime as dt
import difflib
import functools
import json
import re
import sys
import subprocess
from D_source import GIT, PAGE, is_text, PIN, RAW, ZERO, git, prefetch

FMT = "%x1e%H%x09%ct%x09%an%x09%ae%x09%P%x09%s"

def records(lang, epoch=""):
    cache = RAW / (lang + epoch + ".log")
    if not cache.exists():
        dates = ["--since=2020-01-01T00:00:00Z"] if lang=="en" else []
        if epoch=="-early":
            dates=["--until=2019-12-31T23:59:59Z"]
        elif epoch=="-late":
            dates=["--since=2023-01-01T00:00:00Z"]
        elif lang == "en":
            dates.append("--until=2022-12-31T23:59:59Z")
        walk=(["--first-parent","--diff-merges=first-parent"] if epoch=="-land" else ["--full-history","--no-merges"])
        with cache.open("wb") as f:
            subprocess.run(GIT+["log",*walk,"--format="+FMT,"--raw",
                                "--no-abbrev","--no-renames",*dates,PIN,"--","content/"+lang+"/"],stdout=f,check=True)
    for record in cache.read_bytes().split(b"\x1e")[1:]:
        head, *diff = record.decode().splitlines()
        sha, stamp, author, email, parents, subject = head.split("\t",5)
        if not parents:
            continue
        changes = {}
        for entry in diff:
            if entry.startswith(":"):
                meta, p = entry.split("\t",1)
                if is_text(p):
                    changes[p] = tuple(meta.split()[2:4])
        for path,(old,new) in changes.items():
            if new == ZERO:
                continue
            prev = path
            if old == ZERO:
                # Recover simultaneous master -> control-plane path moves.
                prev = path.replace("control-plane","master")
                if prev == path or prev not in changes or changes[prev][1] != ZERO:
                    continue
                old = changes[prev][0]
            yield dict(sha=sha,stamp=int(stamp),author=author,email=email,parent=parents.split()[0],
                       subject=subject,path=path,prev=prev,old=old,new=new)

def prepare(lang, subset=None, epoch=""):
    data = [r for r in records(lang,epoch) if subset is None or r["path"].split("/",2)[2] in subset]
    ids = {r[k] for r in data for k in ("old","new")}
    print(lang,len(data),"edit pairs",len(ids),"page blobs",flush=True)
    manifest = RAW / (lang+epoch+".manifest")
    with manifest.open("w") as f:
        for p,oid in sorted({(r[k],r[v]) for r in data for k,v in [("prev","old"),("path","new")]}):
            f.write(p+"\t"+oid+"\n")
    prefetch(ids)
    return data

@functools.lru_cache(1)
def reader():
    return subprocess.Popen(GIT+["cat-file","--batch"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)

@functools.lru_cache(512)
def body(oid):
    proc = reader()
    proc.stdin.write((oid+"\n").encode())
    proc.stdin.flush()
    obj,typ,size = proc.stdout.readline().split()
    assert obj.decode()==oid and typ==b"blob"
    data = proc.stdout.read(int(size))
    assert proc.stdout.read(1)==b"\n"
    return data.decode("utf8",errors="replace")

def day(stamp):
    return dt.datetime.fromtimestamp(int(stamp),dt.timezone.utc).date().isoformat()

@functools.lru_cache(1)
def landing():
    parents = {}
    stamps = {}
    for line in git("rev-list","--timestamp","--parents",PIN).decode().splitlines():
        stamp,sha,*ps=line.split()
        parents[sha]=ps
        stamps[sha]=stamp
    assigned = {}
    for tip in git("rev-list","--reverse","--first-parent",PIN).decode().splitlines():
        todo=[tip]
        while todo:
            sha=todo.pop()
            if sha not in assigned:
                assigned[sha]=tip
                todo.extend(parents[sha])
    return assigned,stamps

if __name__=="__main__" and sys.argv[1:]==["--fetch-en"]:
    prepare("en")

from D_terms import combined, occurrences, visible, uncomment

def match(r, lang):
    old_rx, new_rx = combined(lang), combined(lang,True)
    before,after=body(r["old"]),body(r["new"])
    if not old_rx.search(before) or not new_rx.search(after):
        return
    a,b=before.splitlines(),after.splitlines()
    changed_old=set(a)-set(b)
    changed_new=set(b)-set(a)
    if not any(old_rx.search(s) for s in changed_old) or not any(new_rx.search(s) for s in changed_new):
        return
    olds={n-1 for n,_,_,lab in occurrences(r["prev"],before,old_rx,dated_blog=False) if lab=="plain"}
    news={n-1 for n,_,_,lab in occurrences(r["path"],after,new_rx,dated_blog=False) if lab=="plain"}
    if not olds or not news:
        return
    def normal(s):
        return " ".join(new_rx.sub("TERM",old_rx.sub("TERM",visible(s))).casefold().split())
    def gain(x,y):
        return (len(old_rx.findall(x))>len(old_rx.findall(y)) and
                len(new_rx.findall(y))>=max(1,len(new_rx.findall(x))))
    for op,i1,i2,j1,j2 in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
        if op!="replace":
            continue
        pairs=[]
        for i in sorted(olds.intersection(range(i1,i2))):
            if a[i] not in changed_old:
                continue
            for j in sorted(news.intersection(range(j1,j2))):
                if b[j] in changed_new and gain(visible(a[i]),visible(b[j])):
                    score=difflib.SequenceMatcher(None,normal(a[i]),normal(b[j]),autojunk=False).ratio()
                    pairs.append((-score,abs((i-i1)/max(1,i2-i1)-(j-j1)/max(1,j2-j1)),i,j))
        used_a,used_b=set(),set()
        for neg,_,i,j in sorted(pairs):
            if i not in used_a and j not in used_b:
                used_a.add(i)
                used_b.add(j)
                yield dict(**r,i=i+1,j=j+1,x=a[i],y=b[j],sim=round(-neg,4))

def cross_block(data, rows, lang):
    """Find reflowed candidates missed by a same-block pairing."""
    found={(r["sha"],r["path"],r["i"]) for r in rows}
    old_rx,new_rx=combined(lang),combined(lang,True)
    def normal(s):
        return " ".join(new_rx.sub("TERM",old_rx.sub("TERM",visible(s))).casefold().split())
    candidates=[]
    for r in data:
        if not old_rx.search(body(r["old"])) or not new_rx.search(body(r["new"])):
            continue
        a,b=(body(r[k]).splitlines() for k in ("old","new"))
        old_lines,new_lines=set(a)-set(b),set(b)-set(a)
        if not any(old_rx.search(s) for s in old_lines) or not any(new_rx.search(s) for s in new_lines):
            continue
        old={n for n,_,_,lab in occurrences(r["prev"],body(r["old"]),old_rx,False)
             if lab=="plain" and a[n-1] in old_lines and (r["sha"],r["path"],n) not in found}
        new={n for n,_,_,lab in occurrences(r["path"],body(r["new"]),new_rx,False)
             if lab=="plain" and b[n-1] in new_lines}
        for i in sorted(old):
            x=a[i-1]
            pairs=[(difflib.SequenceMatcher(None,normal(x),normal(b[j-1]),autojunk=False).ratio(),j)
                   for j in sorted(new) if len(old_rx.findall(visible(x)))>len(old_rx.findall(visible(b[j-1])))]
            score,j=max(pairs,default=(0,0))
            if score>=0.56:
                candidates.append(dict(r,i=i,j=j,x=x,y=b[j-1],sim=round(score,4)))
    (RAW/(lang+"-cross-block.json")).write_text(json.dumps(candidates,ensure_ascii=False))
    if lang!="en":
        return
    # Inspection of the removed setup paragraph and the new introduction also
    # recovers the cluster definition in the same contributor edit.
    seed=next(r for r in candidates if r["sha"].startswith("0600eaed") and r["i"]==54)
    rows.append(seed)
    rows.append(dict(seed,i=21,j=11,x=body(seed["old"]).splitlines()[20],y=body(seed["new"]).splitlines()[10]))

def mine(lang, subset=None, epoch=""):
    data=prepare(lang,subset,epoch)
    rows=[]
    for r in data:
        rows.extend(match(r,lang))
    if not epoch:
        cross_block(data,rows,lang)
    (RAW/(lang+epoch+".json")).write_text(json.dumps(rows,ensure_ascii=False))
    print(lang,len(rows),"pairs",flush=True)
    return rows

if __name__=="__main__" and sys.argv[1:]==["en"]:
    mine("en")

if __name__=="__main__" and sys.argv[1:]==["extended"]:
    for epoch in ("-early","-late"):
        mine("en",epoch=epoch)

def english_events():
    return [row for name in ("en-early","en","en-late")
            for row in json.loads((RAW/(name+".json")).read_text())]

def local(epoch=""):
    from D_terms import LOCAL
    paths={r[k].split("/",2)[2] for r in english_events() for k in ("path","prev")}
    for lang in sorted(LOCAL.keys()-{"en"}):
        mine(lang,paths,epoch)

if __name__=="__main__" and sys.argv[1:]==["local"]:
    local()

if __name__=="__main__" and sys.argv[1:]==["land"]:
    local("-land")
