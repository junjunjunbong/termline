"""Replay the reviewed bilingual edit pairs and check exposure on the default branch."""
import collections
import csv
import functools
import subprocess
from B_history import BASE
from B_inventory import HEAD, OUT, RAW, WEBSITE, git, date
from B_terms import OLD, section, save
from B_sources import handles

# These are matched document edits, adjudicated using both languages' diffs.
# A single commit sometimes updates more than one page.
LINKS = {
    "39282537":"5be3b2de", "ae291c71":"1b8eeb50", "b6760f3a":"c5abd770",
    "6166f998":"7e10eb67", "6338d1b8":"79113f3f", "f604a4b6":"6820d60f",
    "05da4dd6":"efc3c488", "64f9f3eb":"3f5d5999", "3f6dfb1e":"99ca9c03",
    "ff5d03a9":"ae44abdd", "25f168f2":"99ca9c03", "6f51f7fe":"806518df",
    "dd950df8":"e2457876", "baa9233f":"3b7a5610", "30c6cec1":"d5feed3e",
    "41a823b1":"71507509", "e9309252":"56dbcd67", "8819bdc0":"59b166ed",
    "a850ca2f":"84fea743", "efbf9a9e":"be7d845c", "663192c5":"be7d845c",
    "7d169115":"806518df", "ca62e217":"fb2dc4f2", "a91c341b":"e38b9dc9",
}
OMIT = {"20b88e92":"unrelated URL removed during rewrite", "6d27247c":"different passages in a page rewrite",
        "1c2c75b2":"replacement release notes", "ef35a914":"replacement release notes",
        "ee049c44":"timezone changed to controller-manager; separate sentence added"}
EXTRA_FIELDS = ["section","family","before_n","after_n","parent_ko_path","edit_type",
                "en_path","en_land_sha","en_land_date","ko_land_sha","ko_land_date",
                "eval_rev","eval_path","eval_line","use","reason"]
@functools.lru_cache(None)
def full(sha):
    return git("rev-parse",sha).decode().strip()

@functools.lru_cache(None)
def day(sha):
    return date(git("show","-s","--format=%ct",sha))

@functools.lru_cache(None)
def first_parents():
    return git("rev-list","--first-parent","--reverse",HEAD).decode().splitlines()

@functools.lru_cache(None)
def land(sha):
    chain=first_parents()
    lo, hi = 0,len(chain)
    while lo<hi:
        mid=(lo+hi)//2
        rc=subprocess.run(["git","-C",str(WEBSITE),"merge-base","--is-ancestor",sha,chain[mid]]).returncode
        if rc not in (0,1):
            raise RuntimeError("ancestry query failed")
        if rc==0:
            hi=mid
        else:
            lo=mid+1
    return chain[lo]

@functools.lru_cache(None)
def lines(sha,path):
    try:
        return git("show",sha+":"+path,stderr=subprocess.PIPE).decode().splitlines()
    except subprocess.CalledProcessError:
        return []

def supplement():
    # Paths created separately from the old page, line reflow and permitted paraphrases.
    comm="docs/concepts/architecture/control-plane-node-communication.md"
    policy="docs/concepts/policy/pod-security-policy.md"
    network="docs/concepts/services-networking/network-policies.md"
    large="docs/setup/best-practices/cluster-large.md"
    spec=[
        ("ca62e217",comm,comm.replace("control-plane","master"),"fb2dc4f2","wording",
         [(2,2),(9,11),(20,17),(22,18),(46,26),(49,28),(52,30),(54,31),(96,55),(110,63),(111,63),(115,64)]),
        ("34be3c1d",comm,comm,"c1693b52","wording",[(18,18)]),
        ("ff5d03a9","docs/reference/glossary/kube-apiserver.md",None,"ae44abdd","wording",[(7,7)]),
        ("dd950df8",large,None,"0600eaed","wording",[(18,6),(51,35)]),
        ("34be3c1d",policy,None,"e38b9dc9","allow paraphrase",[(n,n) for n in (34,401,407,438,469,555,579)]),
        ("a91c341b",network,None,"e38b9dc9","allow paraphrase",[(71,115),(73,120)]),
    ]
    for prefix,p,oldp,en,kind,coords in spec:
        sha=full(prefix)
        parent=full(sha+"^")
        path="content/ko/"+p
        prev="content/ko/"+(oldp or p)
        for i,j in coords:
            x=lines(parent,prev)[i-1]
            y=lines(sha,path)[j-1]
            yield dict(ko_path=path,parent_ko_path=prev,commit_sha=sha,date=day(sha),before_n=i,
                       after_n=j,before_line=x,after_line=y,family=OLD.search(x).lastgroup,
                       section=section(path),en_commit_sha=en,edit_type=kind)

def run():
    rows=[]
    rejected=[]
    for r in csv.DictReader((RAW/"ko_candidates.csv").open()):
        h=r["commit_sha"][:8]
        name=r["ko_path"].split("/")[-1]
        if h in OMIT:
            rejected.append([h,name,OMIT[h]])
            continue
        if h=="4a1fc7f3":
            en="6b261c76" if name=="pod-lifecycle.md" else "c3444e39"
        elif h=="814b9f92":
            en="25a21cb8" if name=="cluster-intro.html" else "e78c0380"
        else:
            en=LINKS[h]
        kind="wording"
        if h in ("6f51f7fe","41a823b1") or name=="container-runtimes.md":
            kind="literal migration"
        if name.endswith(".yaml"):
            kind="example comment"
        r.update(en_commit_sha=en, edit_type=kind)
        rows.append(r)
    rows.extend(supplement())
    mapped=handles()
    positions={s:i for i,s in enumerate(first_parents())}
    for r in rows:
        ko=r["commit_sha"]
        path=r["ko_path"]
        oldp=r["parent_ko_path"]
        en=full(r["en_commit_sha"])
        ep="content/en/"+path[11:]
        enland=land(en)
        koland=land(ko)
        rev=full(koland+"^")
        old=r["before_line"]
        x=lines(full(ko+"^"),oldp)[int(r["before_n"])-1]
        y=lines(ko,path)[int(r["after_n"])-1]
        assert (x,y)==(old,r["after_line"])
        assert OLD.search(x) and lines(en,ep)
        email=git("show","-s","--format=%ae",ko).decode().strip()
        matches=[n for n,line in enumerate(lines(rev,oldp),1) if line==old]
        loc=min(matches, key=lambda n:abs(n-int(r["before_n"]))) if matches else ""
        eligible = r["edit_type"]!="literal migration" and positions[enland]<positions[koland] and bool(loc)
        why="matched earlier English passage and published Korean input"
        if r["edit_type"]=="literal migration":
            why="link, asset or versioned selector migration"
        elif positions[enland]>=positions[koland]:
            why="English edit had not landed before the Korean integration"
        elif not matches:
            why="input absent before integration (staging or repeated patch)"
        elif not lines(rev,ep):
            eligible=False
            why="English source page absent at the evaluation revision"
        elif old in lines(koland,oldp):
            eligible=False
            why="new page published while the original Korean line remained live"
        elif y not in lines(koland,path):
            eligible=False
            why="post-edit wording revised again before publication"
        if ko.startswith("663192c5"):
            eligible=False
            why="repeat of an already integrated Korean patch"
        r.update(author_handle=mapped[email],en_commit_sha=en,en_date=day(en),en_path=ep,
                 en_land_sha=enland,en_land_date=day(enland),ko_land_sha=koland,ko_land_date=day(koland),
                 eval_rev=rev,eval_path=oldp,eval_line=loc,use="score" if eligible else "context",reason=why)
    keys=[(r["commit_sha"],r["ko_path"],int(r["before_n"])) for r in rows]
    assert len(keys)==len(set(keys))
    rows.sort(key=lambda r:(r["date"],r["ko_path"],int(r["before_n"])))
    save(OUT/"ko_fix_commits.csv", ({k:r[k] for k in BASE+EXTRA_FIELDS} for r in rows),BASE+EXTRA_FIELDS)
    print("rejected",collections.Counter(r[2] for r in rejected))
    for label,rr in [("all",rows),("scored",[r for r in rows if r["use"]=="score"])]:
        print(label,len(rr),len({r["ko_path"] for r in rr}),len({r["commit_sha"] for r in rr}),
              collections.Counter((r["section"],r["family"],r["edit_type"]) for r in rr))
    print("context",collections.Counter(r["reason"] for r in rows if r["use"]!="score"))

if __name__=="__main__":
    run()
