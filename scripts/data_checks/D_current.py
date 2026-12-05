"""Count pages, align corresponding visible lines, and draw the seed-zero stale audit."""
import collections
import difflib
import functools
import json
import random
import re
from pathlib import Path
from D_source import PAGE, PIN, RAW, REPO, git, tree
from D_terms import LOCAL, WHITE, combined, occurrences, patterns, uncomment, visible

def shape(line):
    m=re.match(r"^\s*(#{1,6} |\|+|[-*] |\d+\. |<[a-z]+|[\w.-]+:\s|$)",line,re.I)
    return m[0].strip() if m else "prose"

def anchors(line,lang):
    marks=[]
    m=re.match(r"^(title|linkTitle|description):",line)
    if m:
        marks.append(("field",m[1]))
    heading=re.match(r"^#+\s+(.+)",line)
    if heading:
        m=re.search(r"\{#([^}]+)\}",line)
        if m:
            marks.append(("section",m[1]))
        elif lang=="en":
            marks.append(("section",re.sub(r"[^\w -]",""," ".join(heading[1].lower().split())).replace(" ","-")))
    for ident in re.findall(r'term_id="([^"]+)"',line):
        marks.append(("term",ident))
    for href in re.findall(r'\]\(([^ )]+)',line):
        marks.append(("link",href.removeprefix("/"+lang+"/") if href.startswith("/"+lang+"/") else href.lstrip("/")))
    return marks

def linepairs(x,y,lang):
    # Pair irrespective of the target-language spelling. Repeated anchors cannot vote.
    a,b=(uncomment(s).splitlines() for s in (x,y))
    seen=[]
    for lines,lg in [(a,"en"),(b,lang)]:
        idx=collections.defaultdict(set)
        for i,line in enumerate(lines):
            for mark in anchors(line,lg):
                idx[mark].add(i)
        seen.append(idx)
    hits=collections.defaultdict(set)
    for mark in seen[0].keys() & seen[1].keys():
        left,right=seen[0][mark],seen[1][mark]
        if len(left)==len(right)==1:
            hits[next(iter(left))].update(right)
    # Add short, equally sized intervals between verbatim nonblank anchors.
    # Both ends must exist; all line types and blank positions must agree.
    aa=[(i,s.strip()) for i,s in enumerate(a) if s.strip()]
    bb=[(i,s.strip()) for i,s in enumerate(b) if s.strip()]
    seq=difflib.SequenceMatcher(None,[s for i,s in aa],[s for i,s in bb],autojunk=True)
    matches=[(aa[p+i][0],bb[q+i][0]) for p,q,k in seq.get_matching_blocks() for i in range(k)]
    for i,j in matches:
        hits[i].add(j)
    for (i,j),(k,l) in zip(matches,matches[1:]):
        if 1<k-i<=9 and k-i==l-j and [shape(s) for s in a[i+1:k]]==[shape(s) for s in b[j+1:l]]:
            for off in range(1,k-i):
                hits[i+off].add(j+off)
    singleton={i:next(iter(js)) for i,js in hits.items() if len(js)==1}
    freq=collections.Counter(singleton.values())
    return {i+1:j+1 for i,j in singleton.items() if freq[j]==1}

@functools.lru_cache(1500)
def english(p):
    txt=(REPO/p).read_text()
    return txt, [{n for n,_,_,lab in occurrences(p,txt,combined("en",new),dated_blog=False) if lab=="plain"} for new in [False,True]]

def run():
    files=tree()
    stats={}
    aligns=[]
    candidates=[]
    for lang in sorted(LOCAL):
        counts=collections.Counter()
        for path in sorted(p for p in files if p.startswith("content/"+lang+"/")):
            suffix=path.split("/",2)[2]
            area=suffix.split("/")[0]
            is_page=Path(path).suffix.lower() in PAGE
            if is_page:
                counts[area if area in ("blog","docs") else "other"]+=1
            ep="content/en/"+suffix
            if ep not in files:
                continue
            counts["paired"]+=1
            counts["paired_page"]+=int(is_page)
            if lang=="en":
                continue
            local=(REPO/path).read_text()
            raw=local.splitlines()
            en,(old_en,new_en)=english(ep)
            if is_page:
                counts["en_new_lines"]+=len(new_en)
            counts["whitelist"]+=sum(1 for _ in WHITE.finditer(uncomment(local)))
            if not old_en:
                byline=collections.defaultdict(list)
                for n,c,s,label in occurrences(path,local,combined(lang),dated_blog=False):
                    if label=="plain":
                        byline[n].append((c,s))
                for n,mentions in byline.items():
                    candidates.append(dict(lang=lang,path=path,line=n,col=mentions[0][0],form=mentions[0][1],text=raw[n-1]))
            if not is_page or not(old_en or new_en):
                continue
            aligned=linepairs(en,local,lang)
            local_lines=uncomment(local).splitlines()
            for new,locs in [(False,old_en),(True,new_en)]:
                for i in sorted(locs & aligned.keys()):
                    j=aligned[i]
                    line=visible(local_lines[j-1])
                    if not line.strip():
                        continue
                    vals=[m[0] for rx in patterns(lang,new) if (m:=rx.search(line))]
                    aligns.append(dict(lang=lang,path=path,family="new" if new else "old",en_line=i,line=j,
                                       matches=vals,text=raw[j-1]))
        stats[lang]=dict(counts)
    candidates.sort(key=lambda r:(r["lang"],r["path"],r["line"]))
    sample=random.Random(0).sample(candidates,min(20,len(candidates)))
    for i,r in enumerate(sample,1):
        r["draw"]=i
    for name,data in [("stats",stats),("aligned",aligns),("stale",candidates),("draw",sample)]:
        (RAW/(name+".json")).write_text(json.dumps(data,ensure_ascii=False))
    print(stats)
    print("stale",collections.Counter(r["lang"] for r in candidates))
    for lang in stats:
        rr=[r for r in aligns if r["lang"]==lang and r["family"]=="new"]
        print(lang,sum(bool(r["matches"]) for r in rr),len(rr),collections.Counter(s.lower() for r in rr for s in r["matches"]).most_common(5))

if __name__=="__main__":
    run()
