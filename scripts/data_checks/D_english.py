"""Verify source pairs, published inputs and inherited literal controls."""
import collections
import difflib
import functools
import json
import re
from D_history import RAW, body, day, english_events, landing
from D_source import ZERO, git, save
from D_terms import combined, occurrences

extra_objects=set()
@functools.lru_cache(4096)
def version(rev,path):
    hit=git("ls-tree",rev,"--",path).decode().strip()
    if not hit:
        return ""
    oid=hit.split()[2]
    extra_objects.add((path,oid))
    return body(oid)

@functools.lru_cache(None)
def parent(sha):
    return git("rev-parse",sha+"^").decode().strip()

def loc(text,line,expected):
    found=[i for i,s in enumerate(text.splitlines(),1) if s==line]
    return min(found,key=lambda i:abs(i-expected)) if found else 0

def exposure(r):
    lands,stamps=landing()
    land=lands[r["sha"]]
    rev=parent(land)
    path=r["prev"]
    source=version(rev,path)
    if not source and "/setup/independent/" in path:
        path=path.replace("/setup/independent/","/setup/production-environment/tools/kubeadm/")
        source=version(rev,path)
    if not source and "control-plane" in path:
        path=path.replace("control-plane","master")
        source=version(rev,path)
    before=loc(source,r["x"],r["i"])
    after=version(land,r["path"]) or version(land,path)
    if not before:
        why="input absent before integration"
    elif r["y"] not in after.splitlines():
        why="result absent at integration"
    elif r["x"] in after.splitlines() or (r["path"]!=path and r["x"] in version(land,path).splitlines()):
        why="old wording still published"
    else:
        why="published"
    return dict(land=land,date=day(stamps[land]),eval_rev=rev,eval_path=path,eval_line=before,status=why)

def adjust(r,i,j):
    x,y=body(r["old"]).splitlines()[i-1],body(r["new"]).splitlines()[j-1]
    return dict(r,i=i,j=j,x=x,y=y)

def reviewed():
    # Adjudicated reflow and mistaken same-block co-edits. Coordinates refer to
    # the contributor's revision and its parent, independently of merge time.
    groups=collections.defaultdict(list)
    for r in english_events():
        groups[r["sha"][:8],r["path"]].append(r)
    output=[]
    for (sha,path),rows in groups.items():
        if sha in {"ebb393c7","78f36756","12fe1f0d","9da5cd4c","87c959d6"}:
            continue
        pairs={r["i"]:r["j"] for r in rows}
        if sha in {"fb2dc4f2","0a9d5836"}:
            pairs.update({26:22,50:30,53:32,117:67})
        if sha=="56dbcd67":
            pairs.update({58:58,113:117})
        if sha in {"6a97c40e","d992ea3b"}:
            continue  # timezone changes to that of a specific controller
        if sha=="ae44abdd":
            pairs[14]=16
        if sha=="b51345a6" and path.endswith("/create-cluster-kubeadm.md"):
            pairs.update({656:655,657:656,664:662})
        if sha=="3e58334b":
            pairs.pop(31,None)  # multi-master became high availability
        if sha=="c5abd770" and path.endswith("taint-and-toleration.md"):
            continue  # network partition cause removed; actor added in another clause
        if sha=="ffa36a92":
            pairs.pop(185,None)  # upgrade vs drain are distinct instructions
        for i,j in pairs.items():
            r=adjust(rows[0],i,j)
            assert combined("en").search(r["x"]) and combined("en",True).search(r["y"]), (sha,i,j)
            r.update(exposure(r))
            if "/generated/" in path or sha=="f51ed056":
                r["status"]="generated reference"
            if sha=="690f1ade":
                r["status"]="edited interview quotation"
            output.append(r)
    used=set()
    for r in sorted(output,key=lambda v:(v["date"],v["stamp"],v["sha"],v["i"])):
        if r["status"]=="published":
            key=(r["eval_rev"],r["eval_path"],r["eval_line"])
            if key in used:
                r["status"]="same published input"
            used.add(key)
    return output

GUARDED={"branch/url","flag/option","api key","code","identifier","history"}

def keep_rows(r, group):
    before=body(r["old"])
    after=body(r["new"])
    a,b=before.splitlines(),after.splitlines()
    old_pos={(n,c): (w,l) for n,c,w,l in occurrences(r["prev"],before,combined("en"))}
    # An unchanged line is direct evidence of survival at this edit; new aliases
    # and surviving named tokens on edited lines stay in the unscored inventory.
    backward={j+k+1:i+k+1 for i,j,size in difflib.SequenceMatcher(None,a,b,autojunk=False).get_matching_blocks()
              for k in range(size)}
    for n,c,w,label in occurrences(r["path"],after,combined("en")):
        i=backward.get(n,0)
        old_col=c
        origin="unchanged line" if i else "unverified on input"
        if not i:
            for changed in (v for v in group if v["j"]==n):
                blocks=difflib.SequenceMatcher(None,changed["x"],changed["y"],autojunk=False).get_matching_blocks()
                for left,right,length in blocks:
                    if right<=c-1 and c-1+len(w)<=right+length and length>=len(w)+4:
                        col=left+c-right
                        if old_pos.get((changed["i"],col))==(w,label):
                            i,old_col=changed["i"],col
                            origin="unchanged span in paired edit"
                            break
                if i:
                    break
        if "mountPath: /" in b[n-1]:
            label="code"
        if b[n-1].strip()=="- master-node-communication":
            label="identifier"
        if "Automated HA master deployment - design doc" in b[n-1] and label=="plain":
            label="history"
        inherited=bool(i and (i,old_col) in old_pos and old_pos[i,old_col][0]==w)
        yield dict(sha=r["sha"],path=r["path"],post_line=n,post_col=c,form=w,rule=label,
                   parent_path=r["prev"],parent_line=i if inherited else "",parent_col=old_col if inherited else "",continuity=origin,
                   text=b[n-1],eligible=int(inherited and label in GUARDED and not (label=="identifier" and b[n-1].startswith("!["))))

def run():
    rows=reviewed()
    (RAW/"en-reviewed.json").write_text(json.dumps(rows,ensure_ascii=False))
    window=[r for r in rows if "2020"<=day(r["stamp"])[:4]<="2022"]
    handles=json.loads((RAW/"handles.json").read_text())
    basis=json.loads((RAW/"handle-basis.json").read_text())
    public=[]
    groups=collections.defaultdict(list)
    for r in sorted(window,key=lambda v:(v["stamp"],v["sha"],v["path"],v["i"])):
        groups[(r["sha"],r["path"])].append(r)
        pr=re.search(r"#(\d+)",r["subject"])
        public.append(dict(sha=r["sha"],commit_date=day(r["stamp"]),handle=handles[r["email"].lower()],
                           handle_basis=basis.get(r["email"].lower(),"commit author"),pr=pr[1] if pr else "",path=r["path"],parent=r["parent"],parent_path=r["prev"],
                           before_line=r["i"],after_line=r["j"],before=r["x"],after=r["y"],
                           land=r["land"],land_date=r["date"],eval_rev=r["eval_rev"],eval_path=r["eval_path"],
                           eval_line=r["eval_line"],use=r["status"]))
    save("english_renames.csv.gz",public,public[0].keys())
    keeps=[]
    for group in groups.values():
        use=any(r["status"]=="published" for r in group)
        for row in keep_rows(group[0],group):
            r=group[0]
            pre=version(r["eval_rev"],r["eval_path"])
            n=(loc(pre,body(r["old"]).splitlines()[row["parent_line"]-1],row["parent_line"])
               if row["parent_line"] else 0)
            live=loc(version(r["land"],r["path"]),row["text"],row["post_line"])
            row.update(eval_rev=r["eval_rev"],eval_path=r["eval_path"],eval_line=n or "",
                       eligible=int(row["eligible"] and use and n>0 and live>0))
            keeps.append(row)
    # Deduplicate multiple source edits for the same public input.
    seen=set()
    for k in keeps:
        key=(k["eval_rev"],k["eval_path"],k["eval_line"],k["parent_col"])
        if k["eligible"] and key in seen:
            k["eligible"]=0
        if k["eligible"]:
            seen.add(key)
    save("english_retained.csv.gz",keeps,keeps[0].keys())
    (RAW/"en-extra.manifest").write_text("".join(p+"\t"+oid+"\n" for p,oid in sorted(extra_objects)))
    print("English",collections.Counter(r["use"] for r in public),"retained",len(keeps),
          "eligible",collections.Counter(r["rule"] for r in keeps if r["eligible"]))

if __name__=="__main__":
    run()
