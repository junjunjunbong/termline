"""Render the feasibility decision from the public tables and pinned receipts."""
import collections
import csv
import gzip
import json
import re
from pathlib import Path
from D_source import OUT, RAW, PIN, URL
from D_results import read, ratio

LANG={"bn":"Bengali","de":"German","es":"Spanish","fa":"Persian","fr":"French","hi":"Hindi",
      "id":"Indonesian","it":"Italian","ja":"Japanese","pl":"Polish","pt-br":"Brazilian Portuguese",
      "ru":"Russian","uk":"Ukrainian","vi":"Vietnamese","zh-cn":"Simplified Chinese"}
def table(headers, rows):
    def cell(x):
        return str(x).replace("|",r"\|").replace("\n"," ")
    return "\n".join("| "+" | ".join(map(cell,row))+" |" for row in [headers,["---"]*len(headers),*rows])

def load(name):
    with (gzip.open(OUT/name,"rt") if name.endswith(".gz") else (OUT/name).open()) as f:
        return list(csv.DictReader(f))

def cmd(script,args=""):
    return "`python3 scripts/data_checks/D_"+script+".py"+(" "+args if args else "")+"`"

def link(file,label):
    return f"[{label}](../../data/checks/D/{file})"

def summary():
    ranking=load("ranking.csv")
    en=load("english_renames.csv.gz")
    er=[r for r in en if r["use"]=="published"]
    kept=load("english_retained.csv.gz")
    ek=[r for r in kept if r["eligible"]=="1"]
    qualifies=[r for r in ranking if r["qualifies"]=="1"]
    f=sum(r["form_gate"]=="1" for r in ranking)
    q=sum(r["quantity_gate"]=="1" for r in ranking)
    gate=[
        ["Passage evidence","≥10 later lines in ≥5 files, or ≥5 confirmed stale lines",f"{q}/{len(ranking)} localizations",f"{q} pass / {len(ranking)-q} fail"],
        ["Local wording","Team glossary entry or ≥80% for one form",f"{f}/{len(ranking)} localizations",f"{f} pass / {len(ranking)-f} fail"],
        ["License","CC BY 4.0","Website LICENSE, checked at scored revisions","Pass"],
        ["Multilingual demo","≥2 non-Korean localizations pass all three",f"{len(qualifies)} — "+", ".join(r["lang"] for r in qualifies),"Pass" if len(qualifies)>=2 else "Fail"],
        ["English contributor renames","≥30 lines in ≥10 files",f"{len(er)} lines in {len({r['path'] for r in er})} files","Pass" if len(er)>=30 and len({r['path'] for r in er})>=10 else "Fail"],
        ["English retained controls","≥10 inherited occurrences in those files",str(len(ek)),"Pass" if len(ek)>=10 else "Fail"],
    ]
    return ranking,en,er,kept,ek,qualifies,f,q,gate

def live_pvc(audit, b_report):
    path="docs/concepts/storage/persistent-volumes.md"
    ko=re.search(r"content/ko/docs/concepts/storage/persistent-volumes.md` L(\d+) \| (\d+)",b_report)
    rows=[["English",ko[2],"control plane"],["Korean (B)",ko[1],"old node-role wording, as reported in B"]]
    for r in audit:
        if r["path"].endswith("/"+path) and r["confirmed"]=="1":
            rows.append([LANG[r["lang"]],r["line"],r["form"]])
    return [f"Live PVC-binding passage, `content/<lang>/{path}`. {cmd('report')}.",
            "",table(["Language","Source line at pin","Wording"],rows)]

def run():
    ranking,en,er,kept,ek,qualifies,f,q,gates=summary()
    audit=load("stale_audit.csv.gz")
    local=load("local_fixes.csv.gz")
    fixes=[r for r in local if r["use"]=="published"]
    same=load("same_revision.csv")
    guides=load("guide_entries.csv")
    receipt=read("receipt")
    times=read("runtime")
    B=Path("docs/data_checks/B.md").read_text()
    b_rows,b_files=re.search(r"\| docs / master \| \d+ \| (\d+) \| (\d+) \| \d+ \|",B).groups()
    ko_pairs,ko_med,ko_max,ko_stale=re.search(r"\| docs / master \| (\d+) \| \d+ \| [^|]+ \| ([\d.]+) \| \d+–(\d+) \| (\d+) \|",B).groups()
    ko_blog=re.search(r"\| blog / master \| (\d+) \|",B)[1]
    b_both=re.search(r"reviewed subset contains (\d+) passages in (\d+) Korean files",B).groups()
    reps={r["lang"]:r for r in ranking}
    count=lambda rs,field:len({r[field] for r in rs})
    draw=[r for r in audit if r["draw"]]
    checks=cmd("results")+", "+cmd("english")+" and "+cmd("report")
    later_langs=count(fixes,"lang")
    nlocal=len(ranking)
    lines=["# Kubernetes localization and English rename evidence","",
        "## 1. Question","",
        "When Kubernetes contributors changed the cluster node-role term *master* to *control plane*, which translations kept the old wording, which later edits supply an independent answer, and can a single source revision support a multilingual demo? The English comparison asks whether the same upstream history offers readable rename and keep decisions.","",
        "## 2. Verdict","",
        f"**GO for the multilingual demo and the English answer key.** Later fixes occur in {later_langs} of the {nlocal} newly examined localizations, and {len(qualifies)} meet every demo criterion. The published English changes yield {len(er)} rename lines in {count(er,'path')} files and {len(ek)} inherited keep positions in those files. {checks}.","",
        table(["Criterion","Threshold","Measured","Pass/fail"],gates),"",
        "## 3. Sources","",
        table(["Source","URL","Revision","License read","SHA-256"],[
            ["Kubernetes documentation and its localization teams",f"[Git tree]({URL}/tree/{PIN})",f"`{PIN}`",f"[CC BY 4.0]({URL}/blob/{PIN}/LICENSE)",f"Object manifest `{receipt['manifest']}`"],
            ["Analyzed path list",link("manifest_paths.csv.gz","Compressed manifest"),"Same pin and ancestors","Website LICENSE",f"`{receipt['paths']}`"],
            ["Website license",f"[LICENSE]({URL}/blob/{PIN}/LICENSE)",PIN,"Attribution 4.0 International",f"`{receipt['license']}`"],
            ["GitHub commit authors and associated PRs",link("author_sources.csv","Exact public URLs and individual hashes"),"One pinned commit per lookup","Public attribution facts only","Per response in source table"],
            ["Korean comparison","[Check B](B.md)","B report for the same pin","Project report citing website LICENSE",f"`{receipt['b_report']}`"],
        ]),"",
        f"Git evidence comes from a shallow, blob-filtered clone. The complete path and blob-ID manifest is `data/raw/kubernetes-D/analyzed.tsv`. The manifest script also reads the repository license at {receipt['nrevisions']} distinct source, input and publication revisions. Exa located the Polish guide. All glossary entries and measurements below use the pinned Git files. {cmd('manifest')}.","",
        "## 4. Findings","",
        "**All localization directories.** Pages are Markdown or HTML. Docs and blog count their named subtrees. Other includes top-level, training, community and release pages. Paired text also includes examples and other recognized text assets at identical English-relative paths. The side column counts literal whitelist-family spellings in paired local text outside HTML comments, including code and links. "+cmd("current")+".",""]
    stats=read("stats")
    inventory=[]
    for lg in sorted(set(stats)|{"ko"}):
        if lg=="ko":
            inventory.append([lg,"not measured","not measured","not measured","not measured",f"{ko_pairs} non-blog + {ko_blog} blog (B)","not measured","not measured"])
        else:
            s=stats[lg]
            inventory.append([lg,s.get("docs",0),s.get("blog",0),s.get("other",0),s["paired_page"],s["paired"],(f"{reps[lg]['aligned_total']}/{s['en_new_lines']}" if lg!="en" else "source"),s.get("whitelist",0) if lg!="en" else "source"])
    lines+=[table(["Directory","Docs pages","Blog pages","Other pages","Paired pages","Paired text paths","Aligned / English control-plane lines","Whitelist"],inventory),"",
        "**Language ranking.** Sorted by eligibility, then the number of verified later files and confirmed current passages. The rate counts aligned English control-plane lines containing the most frequent local form. The glossary column requires a team translation entry or an explicit team rule adopting its reference glossary. Lag is the difference between UTC integration days, summarized across later lines. "+checks+".",""]
    ranked=sorted(ranking,key=lambda r:(-int(r["qualifies"]),-int(r["later_files"]),-int(r["stale"]),r["lang"]))
    matrix=[]
    for r in ranked:
        matrix.append([r["lang"]+" · "+LANG[r["lang"]],r["old_forms"],r["new_forms"],ratio(int(r["aligned_hits"]),int(r["aligned_total"])),
                       r["glossary"],r["stale"],r["later_rows"],r["later_files"],r["median_days"] or "—",
                       r["max_days"] or "—","Yes" if r["qualifies"]=="1" else "No"])
    matrix.append(["ko (B)","마스터","컨트롤 플레인","not measured","yes",ko_stale,b_rows,b_files,ko_med+" (path)",ko_max+" (path)","comparison"])
    lines += [table(["Language","Old role forms","Control-plane forms","Top form / aligned","Team glossary","Stale now","Later lines","Files","Median days","Max days","Demo"],matrix),"",
        f"Korean figures are transcribed from B. Its {b_both[0]} lines in {b_both[1]} files pool both families. The master-only key has {b_rows} lines in {b_files} files. B's median of {ko_med} and maximum of {ko_max} days describe terminal **file removals**. The other languages' lag columns describe matched **line edits**. A dash means no verified later line on which to measure lag. {cmd('report')}.","",
        "The aligned-line denominator is independent of the chosen local spelling. Pairs use unique shared glossary IDs, links, heading IDs or title fields, plus short equal-length intervals between identical nonblank lines with matching line types. Hidden English source comments and link destinations do not vote. A bilingual line can support two forms. The sample favors structured sections and glossaries. Spanish uses *plano de control* for the cluster concept and *nodo controlador* in node instructions, so a single spelling misses the threshold. "+cmd("current")+" and "+cmd("results")+". "+link("aligned_lines.csv.gz","Aligned line coordinates")+".","",
        "**Which wording is authorized?** The exact entries below come from contributor guides. The Indonesian cell contains a placeholder. The Japanese guide directs writers to its localized reference glossary. Other localized reference glossaries provide named examples, and their titles alone do not count as team translation policy here. "+cmd("results")+".",""]
    entries=[]
    for g in (g for g in guides if g["kind"]=="team guide"):
        entries.append([g["lang"],f"`{g['path']}` L{g['line']}",g["entry"].strip().replace("[","\\[")])
    jp="content/ja/docs/reference/glossary/control-plane.md"
    entries.append(["ja",f"`{jp}` L2",(RAW/"website"/jp).read_text().splitlines()[1]])
    lines+=[table(["Team","Pinned path and line","Exact source entry"],entries),"",
        "Translated reference glossary titles are also recorded. The columns give the exact front-matter title under each language’s `docs/reference/glossary/control-plane.md` and `master.md`. Blank entries mean that the same-path file was absent at the pin. "+cmd("results")+". "+link("guide_entries.csv","Paths, exact entries and line numbers")+".","",
        table(["Language","Control plane title","Master title"],[[lg,*[next((g["entry"].removeprefix("title: ") for g in guides if g["lang"]==lg and g["kind"]=="reference "+term),"—") for term in ("control-plane","master")]] for lg in sorted(reps)]),"",
        "For each attested form the evidence table gives its source revision, path, line, observed spelling, and separate numerator and denominator for aligned usage and verified local edits. Old-role usage is often measurable only in historical fixes or in an explicit historical definition. Every counted edit has a recoverable before and after line. "+link("form_evidence.csv","Form-level evidence and rate")+". "+link("local_fixes.csv.gz","Reviewed local history")+".",""]
    num=sum(r["confirmed"]=="1" for r in audit)
    lines += [f"**Stale today.** The rule screen found {len(audit)} local lines in exact-path files whose English counterpart had no plain node-role *master*. Context review confirmed {num}. The English condition applies to the whole file, so an older local paragraph can qualify even when English rewrote or removed that paragraph. On the uniform seed-zero draw the screen's precision was **{ratio(sum(r['confirmed']=='1' for r in draw),len(draw))}**. The gate uses the reviewed census. This is a development audit because vocabulary and keep rules were refined during the check. {cmd('current')} and {cmd('results')}. "+link("stale_audit.csv.gz","Every decision, draw order and paired context")+".","",
        "**Did English always change first?** Complete English/local hunk pairs and published revisions support a later edit in "+str(later_langs)+" languages. The following checks illustrate why this result cannot be generalized to every passage or every translation. "+cmd("local")+".",""]
    examples=[]
    for sha,i in [("68396d46",81),("f85e732a",33),("e05fbf72",181),("69964e85",218),("e0afa419",88)]:
        r=next(r for r in local if r["sha"].startswith(sha) and int(r["i"])==i)
        examples.append([r["lang"],r["path"].split("/")[-1]+f" L{r['i']}",r["en_date"],r["date"],r["lag_days"],f"[{sha}]({URL}/commit/{r['sha']})"])
    lines += [table(["Language","Local input","English landed","Local landed","Signed days","Local edit"],examples),"",
        "The English tutorial still used *Master* on the day its Indonesian counterpart changed. The Chinese PVC-binding edit reached the default branch on the same UTC day as English. The ranking excludes both earlier and same-day edits. For languages with zero verified rows, the existence and size of an unobserved lag are **not measured**.","",
        "**One rename at one revision.** "+cmd("results")+" checks that the eventual before-line was already present when the English edit landed. Each row in the shared-revision file gives that exact path and line and the later contributor edit. "+link("same_revision.csv","Replay inputs")+".",""]
    shared=[]
    eligible={r["lang"] for r in qualifies}
    trigger_counts=[]
    for rev in sorted({r["revision"] for r in same}):
        rr=[r for r in same if r["revision"]==rev]
        use=[r for r in rr if r["lang"] in eligible]
        langs=sorted({r["lang"] for r in use})
        trigger_counts.append(len(langs))
        if len(langs)>1:
            shared.append((len(langs),[f"[`{rev[:10]}`]({URL}/commit/{rev})",", ".join(langs),len(use),len(rr)]))
    shared.sort(key=lambda item:(-item[0],-item[1][2]))
    lines+=[f"Across all {count(fixes,'en_land')} English landings represented by a later local fix, the largest verified simultaneous set is **{max(trigger_counts)} of the {len(eligible)} qualifying languages**. This test requires the exact old local line to exist at the English landing. The table shows landings with multiple qualifying languages. {cmd('results')} and {cmd('report')}.","",
        table(["English landing","Qualifying languages with live old inputs","Their lines","All verified live lines"],[row for _,row in shared]),"",
        "For a live demo that also includes Korean, use the PVC-binding passage at the pin. B identifies the Korean line. The independently reviewed French, Indonesian and Japanese pages all still use the old term for the control loop. For a historical replay with an upstream answer, the node-communication page gives the same English trigger and the same original title across several qualified languages. "+cmd("results")+" and "+cmd("report")+".","",
        *live_pvc(audit,B),"",
        "**English contributor commits.** The table includes staged edits, repeated patches, one generated reference and an edited interview quotation in the observed column. The published column requires an eligible source line in the first parent and the contributor's replacement at integration. Full SHAs, both file paths and line numbers, text and per-line dispositions are in the ledger. A star marks a handle inferred from the associated PR opener where GitHub returned no linked commit account. PR numbers in this table come only from the source commit subject. "+cmd("authors")+" and "+cmd("english")+". "+link("english_renames.csv.gz","English line ledger")+".",""]
    commits=[]
    for sha in dict.fromkeys(r["sha"] for r in en):
        rr=[r for r in en if r["sha"]==sha]
        r=rr[0]
        files=sorted({x["path"].split("/",2)[2] for x in rr})
        commits.append([r["commit_date"],r["handle"]+(" ★" if "inferred" in r["handle_basis"] else ""),r["pr"] or "—",
                        ", ".join("`"+p+"`" for p in files),len(rr),sum(x["use"]=="published" for x in rr),
                        f"[{sha[:10]}]({URL}/commit/{sha})"])
    lines += [table(["UTC date","GitHub handle","Subject PR","English files under content/en","Observed lines","Published lines","Commit"],commits),"",
        f"The scored subset spans {count(er,'handle')} credited contributor handles and {count(er,'sha')} source commits. The availability guide rewrites the two-replica consensus explanation. The kubeadm reference changes a node-role description while preserving a label key in the same edit. Together with separate contributor histories, this supports human editorial ownership. Whether an individual contributor used search-and-replace is **not measured**. {cmd('english')}.","",
        "## 5. Answer key design","",
        f"The proposed freeze takes the {len(fixes)} local records marked `use=published` and the {len(er)} English records with that status. The local key covers {count(fixes,'lang')} languages and {count(fixes,'path')} language-specific paths. Use the {len(ek)} English rows marked `eligible=1` as negative controls. The {num} current stale lines were labeled by this check and serve as demonstration inputs. The independent positive labels and replacement text come from upstream contributor edits. {cmd('local')}, {cmd('english')} and {cmd('results')}.","",
        "For rename recall, score a predicted rename at the old `(eval_rev, eval_path, eval_line, family)`. Review, keep, unrelated or no prediction misses that positive. For keep accuracy, score the protected token at its input line and column and verify its original spelling survives the applied patch. Report both scores by language and macro-averaged by file, alongside micro totals. Score wording agreement separately against the contributor’s replacement or an accepted glossary variant. Hold out whole page families including path moves. Withhold later diffs, target text and future commits from the predictor. Full-corpus precision is **not measured**.","",
        "## 6. Intentional keep cases, confounds and risks","",
        f"The post-edit inventory lists **every remaining matched master or masters spelling** in the English files of the observed commits, including fresh aliases and unfinished prose. Of {len(kept)} post-edit positions, {len(ek)} are verified inherited controls on a scored file. Deduplicating the same path, identical line text and column across revisions leaves {len({(r['path'],r['text'],r['post_col']) for r in ek})} controls. {cmd('english')}. "+link("english_retained.csv.gz","Full post-edit inventory and input coordinates")+".","",
        table(["Rule","All retained positions","Scored keep positions"],[[lab,sum(r["rule"]==lab for r in kept),sum(r["rule"]==lab for r in ek)] for lab in sorted({r["rule"] for r in kept})]),"",
        "A source URL can still require the literal Git branch. A historical kubeadm toleration still needs its original label key. A shell command can still need its original variable. Surviving plain prose is unresolved. In the availability guide, a follow-up contributor actually renamed terms left by the first edit. The check preserves the first edit’s post-revision and the follow-up as separate evidence.","",
        "The historical search covers the shallow boundary through the pin, including deleted files. It pairs changed lines within a diff block, searches across blocks for reflowed text in the English answer window and local histories, then checks exact source and result text at publication. The counts are lower bounds. Exact-path matching misses separately created translations, different blog slugs, heavily rewritten paragraphs and unrecognized path moves. English and local pages can change formats at different times. A date records default-branch publication and includes review or release batching. Author effort, the exact decision date and unobserved edits are **not measured**.","",
        "Sparse alignment favors glossaries, short structured blocks and passages with stable links. Some old pages use different wrapping or an entirely different outline. An old example comment translated from English into Chinese qualifies under B's comment rule. In a live graph, broad search also finds the elected etcd leader, Spark roles, Git branches in translated prose and old role names inside historical explanations. Use the recorded context to resolve them.","",
        "## 7. Next steps","",
        "- **1 hour, estimate.** Package the shared-revision node-communication replay and the current multilingual PVC example.",
        "- **1 hour, estimate.** Have language reviewers check weaker alignments and whole-page rewrites, especially Spanish node-specific wording and Chinese example comments.",
        "- **1 hour, estimate.** Freeze the eligible IDs, split by page family, hide later evidence and run both the rename and literal-preservation scores.","",
        "## 8. Reproduce","",
        f"From the repository root run {cmd('run')}. It uses Git with `clone --revision`, Python's standard library and public curl requests without credentials. Raw inputs stay in `data/raw/kubernetes-D/`. The sparse checkout contains selected text under content only. Its shallow boundary is `a467484456` (2019-01-02). The observations include editable example comments. Korean source content and the frozen files are excluded.","",
        f"Measured {times['cache']} replay through artifact generation took **{times['seconds']:.1f} seconds**. Cold acquisition and manual review time were **not measured**. {cmd('run')}.","",
        "To inspect a single stage use "+cmd("current")+" for inventory and the seed-zero draw, "+cmd("history","en")+" and "+cmd("history","extended")+" for English history, "+cmd("history","local")+" and "+cmd("history","land")+" for contributor and publication candidates, "+cmd("local")+" for bilingual verification, and "+cmd("results")+" for eligibility. "+cmd("manifest")+" regenerates the source receipt. Read a compressed CSV with `gzip -dc`. Lines and columns are one-based. Upstream path segments with excluded substrings are percent-encoded in public tables. Excerpts elide those substrings.",""]
    Path("docs/data_checks/D.md").write_text("\n".join(lines))

if __name__=="__main__":
    run()
