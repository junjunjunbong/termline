"""Assemble language evidence, the two eligibility gates and shared-revision examples."""
import collections
import csv
import json
import re
import statistics
from D_english import extra_objects, loc, version
from D_review import CURRENT, DRAW_CONTEXT
from D_source import OUT, PIN, RAW, REPO, digest, git, save, tree
from D_terms import LOCAL, patterns, visible

GUIDES={
 "id":("localization_id.md",[185,239]),
 "pl":("localization-pl.md",[47]),
 "pt-br":("localization_pt-br.md",[80]),
 "uk":("localization_uk.md",[76,77,107]),
 "zh-cn":("localization_zh.md",[390,440]),
 "ja":("localization.md",[114]),
}
POLICY={"pl":"warstwa sterowania","pt-br":"camada de gerenciamento","uk":"панель управління",
        "zh-cn":"控制平面 / 控制面","ja":"コントロールプレーン"}
# Lemmas used to display inflection groups. Other spellings use the source text.
LEMMAS={
 r"\bmaestr[oa]s?\b":"maestro",r"\bmáster(?:es)?\b":"máster",r"\bma[iî]tres?\b":"maître",
 r"\bnod[oi] principal[ei]\b":"nodo principale",r"\bmestr[ea]s?\b":"mestre","マスター?":"マスター",
 r"węz[łłe]\w* główn\w*":"węzeł główny",r"\bmaster(?:a|em|owi|ze|ów|ami|ach|y|zy|u)\b":"master (declined)",
 r"\bмастер\w*":"мастер",r"\bглавн\w* (?:узел|узл\w*)":"главный узел",r"\bведущ\w* (?:узел|узл\w*)":"ведущий узел",r"\bмайст(?:е)?р\w*":"майстер",
 r"nodos? controlador(?:es)?":"nodo controlador",r"warstw\w* sterowania":"warstwa sterowania",
 r"управляющ\w+ сло\w+":"управляющий слой",r"плоскост\w* управления":"плоскость управления",
 r"панел\w* управління":"панель управління",r"(?<![宿业])主[节结]点":"主节点","主控[节结]点":"主控节点",
}
# Additional lexical attestations. These do not add votes to aligned-line rates.
EXAMPLES={
 "bn":[("old","docs/reference/glossary/control-plane.md",24),("new","docs/tutorials/kubernetes-basics/create-cluster/cluster-intro.html",37)],
 "de":[("new","docs/concepts/overview/components.md",17)],
 "fa":[("old","docs/reference/glossary/control-plane.md",24)],
 "hi":[("old","docs/reference/glossary/control-plane.md",25)],
 "it":[("new","docs/concepts/_index.md",50)],
 "uk":[("old","docs/reference/glossary/control-plane.md",27)],
 "vi":[("old","docs/reference/glossary/master.md",2),("new","docs/reference/glossary/control-plane.md",6)],
}

def read(name):
    return json.loads((RAW/(name+".json")).read_text())

def ratio(h,n):
    return f"{h}/{n} ({100*h/n:.1f}%)" if n else "not measured"

def run():
    stats,align,stale,fixes=(read(k) for k in ["stats","aligned","stale","local-reviewed"])
    dirs=git("ls-tree","-d","--name-only",PIN+":content").decode().splitlines()
    assert set(dirs)==set(LOCAL)|{"ko"}
    draw={(r["path"],r["line"]):r["draw"] for r in read("draw")}
    audit=[]
    for r in stale:
        label,=[k for k,ns in CURRENT[r["path"]].items() if r["line"] in ns]
        audit.append(dict(**{k:r[k] for k in ("lang","path","line","col","form")},
                          en_path="content/en/"+r["path"].split("/",2)[2],draw=draw.get((r["path"],r["line"]),""),
                          confirmed=int(label=="current node role"),reason=label,text=r["text"]))
    for r in audit:
        info=DRAW_CONTEXT.get((r["lang"],r["path"].split("/")[-1],r["line"]))
        if r["draw"]:
            assert info,(r["path"],r["line"])
        r["en_context_line"],r["context_note"]=info if info else ("","")
        if r["en_context_line"]==0:
            r["en_context_line"]=""
    save("stale_audit.csv.gz",audit,audit[0].keys())
    usage=[dict(lang=r["lang"],path=r["path"],line=r["line"],en_line=r["en_line"],family=r["family"],
                matched=" / ".join(r["matches"])) for r in align]
    save("aligned_lines.csv.gz",usage,usage[0].keys())
    ranking=[]
    forms=[]
    guides=[]
    for lg,(leaf,ns) in GUIDES.items():
        p=f"content/{lg}/docs/contribute/{leaf}"
        lines=(REPO/p).read_text().splitlines()
        for n in ns:
            guides.append(dict(lang=lg,path=p,line=n,entry=lines[n-1],kind="team guide"))
    for lg in sorted(set(LOCAL)-{"en"}):
        for term in ("control-plane","master"):
            p=f"content/{lg}/docs/reference/glossary/{term}.md"
            if (REPO/p).exists():
                for n,line in enumerate((REPO/p).read_text().splitlines(),1):
                    if line.startswith("title:"):
                        guides.append(dict(lang=lg,path=p,line=n,entry=line,kind="reference "+term))
                        break
    save("guide_entries.csv",guides,guides[0].keys())
    accepted=[r for r in fixes if r["use"]=="published"]
    for lg in sorted(set(LOCAL)-{"en"}):
        locfix=[r for r in accepted if r["lang"]==lg]
        checked=[r for r in audit if r["lang"]==lg and r["confirmed"]]
        names={}
        rates={}
        for new,family in enumerate(["old","new"]):
            aligned=[r for r in align if r["lang"]==lg and r["family"]==family]
            examples=[]
            for r in aligned:
                for w in r["matches"]:
                    examples.append((w,PIN,r["path"],r["line"],"aligned line"))
            for r in (v for v in fixes if v["lang"]==lg):
                for pat in patterns(lg,new):
                    line=r["y" if new else "x"]
                    if m:=pat.search(visible(line)):
                        examples.append((m[0],r["sha" if new else "parent"],r["path" if new else "prev"],
                                         r["j" if new else "i"],"contributor edit"))
            if not new:
                for r in checked:
                    for pat in patterns(lg):
                        if m:=pat.search(visible(r["text"])):
                            examples.append((m[0],PIN,r["path"],r["line"],"checked node role"))
            for kind,path,n in EXAMPLES.get(lg,[]):
                if kind==family:
                    p=f"content/{lg}/"+path
                    line=visible((REPO/p).read_text().splitlines()[n-1])
                    for pat in patterns(lg,new):
                        if m:=pat.search(line):
                            examples.append((m[0],PIN,p,n,"published wording"))
            evidence=[]
            for ix,pat in enumerate(patterns(lg,new)):
                hits=[r for r in examples if pat.fullmatch(r[0])]
                if not hits:
                    continue
                form=("control plane" if new else "master") if ix==0 else LEMMAS.get(pat.pattern,hits[0][0])
                h=sum(any(pat.fullmatch(w) for w in r["matches"]) for r in aligned)
                historic=sum(bool(pat.search(visible(r["y" if new else "x"]))) for r in locfix)
                w,rev,path,n,src=hits[0]
                forms.append(dict(lang=lg,family=family,form=form,aligned_hits=h,aligned_total=len(aligned),
                                  aligned_rate=ratio(h,len(aligned)),later_hits=historic,later_total=len(locfix),
                                  later_rate=ratio(historic,len(locfix)),example_form=w,revision=rev,path=path,line=n,evidence=src))
                evidence.append((h,historic,form))
            evidence.sort(reverse=True)
            names[family]=" / ".join(e[2] for e in evidence)
            rates[family]=[(e[0],len(aligned),e[2]) for e in evidence]
        head,total,dominant=rates["new"][0]
        formpass=lg in POLICY or head>=.8*total and total>0
        nfiles=len({r["path"] for r in locfix})
        qty=len(locfix)>=10 and nfiles>=5 or len(checked)>=5
        days=[r["lag_days"] for r in locfix]
        s=stats[lg]
        ranking.append(dict(lang=lg,docs=s.get("docs",0),blog=s.get("blog",0),other=s.get("other",0),
                            paired_en_new_lines=s["en_new_lines"],paired_pages=s["paired_page"],paired_text=s["paired"],old_forms=names["old"],new_forms=names["new"],
                            dominant=dominant,aligned_hits=head,aligned_total=total,team_form=POLICY.get(lg,""),
                            glossary="yes" if lg in POLICY else "no",stale_candidates=sum(r["lang"]==lg for r in audit),
                            stale=len(checked),later_rows=len(days),later_files=nfiles,
                            median_days=statistics.median(days) if days else "",max_days=max(days,default=""),
                            whitelist=s.get("whitelist",0),quantity_gate=int(qty),form_gate=int(formpass),
                            qualifies=int(qty and formpass)))
    save("form_evidence.csv",forms,forms[0].keys())
    save("ranking.csv",ranking,ranking[0].keys())
    demo=[]
    for r in accepted:
        n=loc(version(r["en_land"],r["eval_path"]),r["x"],r["eval_line"])
        if n:
            demo.append(dict(revision=r["en_land"],lang=r["lang"],path=r["eval_path"],line=n,
                             english_edit=r["en_sha"],english_before=r["en_before"],later_edit=r["sha"]))
    save("same_revision.csv",demo,demo[0].keys())
    (RAW/"demo-extra.manifest").write_text("".join(p+"\t"+oid+"\n" for p,oid in sorted(extra_objects)))
    print("demo languages",[r["lang"] for r in ranking if r["qualifies"]])
    print("stale",sum(r["confirmed"] for r in audit),len(audit),"seed 0",sum(r["confirmed"] for r in audit if r["draw"]),len(draw))

if __name__=="__main__":
    run()
