"""Resolve the English authors with one pinned public metadata lookup per identity."""
import json
import subprocess
from D_source import RAW, OUT, digest, save

def run():
    rows=json.loads((RAW/"en.json").read_text())
    authors={}
    basis={}
    sources=[]
    for r in sorted(rows,key=lambda r:r["sha"]):
        email=r["email"].lower()
        if email in authors:
            continue
        url="https://api.github.com/repos/kubernetes/website/commits?sha="+r["sha"]+"&per_page=1"
        target=RAW/("author-"+r["sha"]+".json")
        if not target.exists():
            subprocess.run(["curl","-q","--fail","--retry","2","-sSL",url,"-o",str(target)],check=True)
        record,=json.loads(target.read_text())
        assert record["sha"]==r["sha"] and record["commit"]["author"]["email"].lower()==email
        authors[email]=(record.get("author") or {}).get("login") or "not measured"
        sources.append(dict(url=url,revision=r["sha"],file=target.name,sha256=digest(target),
                            license="public commit metadata; facts only"))
    # These profiles were absent from the public commit author field.
    # Report the associated PR opener explicitly as an inferred handle.
    for prefix in ("84fbb5db","59b166ed","79113f3f","e2457876","78f36756"):
        r=next(r for r in rows if r["sha"].startswith(prefix))
        sha=r["sha"]
        url="https://api.github.com/repos/kubernetes/website/commits/"+sha+"/pulls?per_page=5"
        target=RAW/("pr-author-"+sha+".json")
        if not target.exists():
            subprocess.run(["curl","-q","-fsSL","--retry","2",url,"-o",str(target)],check=True)
        pr,=json.loads(target.read_text())
        assert pr["base"]["repo"]["full_name"]=="kubernetes/website" and pr["merged_at"]
        if authors[r["email"].lower()]=="not measured":
            authors[r["email"].lower()]=pr["user"]["login"]
            basis[r["email"].lower()]="associated PR opener (inferred)"
        sources.append(dict(url=url,revision=sha,file=target.name,sha256=digest(target),
                            license="public PR metadata; facts only"))
    (RAW/"handle-basis.json").write_text(json.dumps(basis))
    (RAW/"handles.json").write_text(json.dumps(authors))
    save("author_sources.csv",sources,sources[0].keys())
    print("author records",len(sources))

if __name__=="__main__":
    run()
