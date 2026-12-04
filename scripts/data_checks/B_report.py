"""Package provenance, verify the measurements, and render the English feasibility report."""
import collections
import csv
import datetime as dt
import gzip
import hashlib
import json
import statistics
import re
from pathlib import Path
from urllib.parse import unquote

from B_inventory import RAW, OUT, WEBSITE, HEAD, git, date
from B_sources import SOURCES, COMMUNITY, ENHANCEMENTS, author_sources, digest
from B_terms import KEEP, TECH, TERMS, save

REPORT = Path("docs/data_checks/B.md")
SITE = "https://github.com/kubernetes/website"
CC = "https://creativecommons.org/licenses/by/4.0/"
AREAS = [("docs","en"),("docs","ko"),("blog","en"),("blog","ko")]
CMD = "python3 scripts/data_checks/B_"

def load(name):
    p=OUT/name
    with (gzip.open(p,"rt") if p.suffix==".gz" else p.open()) as f:
        return list(csv.DictReader(f))

def days(a,b):
    return (dt.date.fromisoformat(b)-dt.date.fromisoformat(a)).days

def pct(n,d):
    return f"{100*n/d:.1f}%" if d else "n/a"

def ratio(n,d):
    return f"{n}/{d} ({pct(n,d)})" if d else "n/a"

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def source_ledger():
    entries=[]
    manifests={}
    license_url=SITE+"/blob/"+HEAD+"/LICENSE"
    website_manifest=RAW/"manifest.tsv"
    paths=sorted({line.split("\t")[0] for line in website_manifest.read_text().splitlines()})
    save(OUT/"manifest_paths.csv.gz",({"path":p} for p in paths),["path"])
    def entry(name,url,rev,lic,license_ref,hashed):
        entries.append(dict(name=name,url=url,revision=rev,license=lic,license_source=license_ref,sha256=hashed))
    entry("Website corpus path and blob manifest",SITE,HEAD,"CC BY 4.0",license_url,digest(website_manifest))
    for path in ["LICENSE","content/ko/docs/contribute/localization_ko.md",
                 "content/en/blog/_posts/2022/kubernetes-1-24-removals-and-deprecations.md"]:
        entry(path,SITE+"/blob/"+HEAD+"/"+path,HEAD,"CC BY 4.0",license_url,sha256(git("show",HEAD+":"+path)))
    for repo,rev in [("community",COMMUNITY),("enhancements",ENHANCEMENTS)]:
        prefix=f"https://raw.githubusercontent.com/kubernetes/{repo}/{rev}/"
        lines=[]
        for name,url in sorted(SOURCES.items()):
            if url.startswith(prefix):
                path=url[len(prefix):]
                h=digest(RAW/name)
                lines.append(path+"\t"+h)
                entry(name,url,rev,"Apache-2.0",prefix+"LICENSE",h)
        manifest=RAW/(repo+"-manifest.tsv")
        manifest.write_text("\n".join(sorted(lines))+"\n")
        manifests[repo]=digest(manifest)
    metadata="No separate license stated; factual metadata only"
    for name,url in [("issue-21621.json",SOURCES["issue-21621.json"]), *[("author-"+sha+".json",url) for sha,url in author_sources().values()]]:
        p=RAW/name
        when=dt.datetime.fromtimestamp(p.stat().st_mtime,dt.timezone.utc).date().isoformat()
        rev=("fetched "+when+" UTC") if name.startswith("issue") else name[7:-5]+"; fetched "+when+" UTC"
        entry(name,url,rev,metadata,"GitHub public issue or commit metadata",digest(p))
    # Check the repository license at both sides of every quoted Korean edit.
    license_blobs={}
    for sha in sorted({r["commit_sha"] for r in load("ko_fix_commits.csv")}):
        for rev in (sha,git("rev-parse",sha+"^").decode().strip()):
            oid=git("rev-parse",rev+":LICENSE").decode().strip()
            license_blobs.setdefault(oid,rev)
    for oid,rev in sorted(license_blobs.items()):
        license_text=git("cat-file","blob",oid)
        assert license_text.startswith(b"Attribution 4.0 International")
        url=SITE+"/blob/"+rev+"/LICENSE"
        entry("Historical website LICENSE",url,rev,"CC BY 4.0",url,sha256(license_text))
    save(OUT/"source_files.csv",entries,entries[0].keys())
    return entries,manifests

def main():
    entries,manifests=source_ledger()
    counts=load("snapshots.csv")
    hits=load("head_occurrences.csv.gz")
    keys=load("ko_fix_commits.csv")
    lags=load("path_lags.csv.gz")
    audit=load("keep_audit.csv")
    scored=[r for r in keys if r["use"]=="score"]
    key_paths={r["ko_path"] for r in scored}
    manual_docs=sum(r["review"] in TECH and r["section"]=="docs" for r in audit)
    rule_docs=sum(r["rule"] in TECH and r["section"]=="docs" for r in hits)
    distinct=len(key_paths)
    licensed=git("show",HEAD+":LICENSE").startswith(b"Attribution 4.0 International")
    passed=[len(scored)>=30 and distinct>=15,manual_docs>=10,licensed]
    verdict="GO" if all(passed) else "STOP" if len(scored)<10 or not licensed else "PATCH"
    assert len(hits)==sum(int(r["occurrences"]) for r in counts if r["snapshot"]=="HEAD" and r["term"]=="any old")
    assert len({(r["eval_rev"],r["eval_path"],r["eval_line"],r["family"]) for r in scored})==len(scored)
    assert len({(r["path"],r["line"],r["col"]) for r in hits})==len(hits)
    assert all(r["en_land_date"]<=r["ko_land_date"] for r in scored)
    with (RAW/"website-shallow-check.tsv").open("w") as f:
        for sha in sorted((WEBSITE/".git/shallow").read_text().splitlines()):
            present=git("ls-tree",sha,"--","content/ko").decode().strip()
            assert not present,"Korean history reaches a shallow boundary"
            f.write(sha+"\tno Korean tree\n")
    table=[]
    def add(s=""):
        table.append(s)
    def heading(s):
        add("\n## "+s+"\n")
    def caption(s):
        add("\n"+s+"\n")
    def grid(cols,rows):
        add()
        add("| "+" | ".join(cols)+" |")
        add("|"+"|".join("---" for _ in cols)+"|")
        for row in rows:
            add("| "+" | ".join(str(v) for v in row)+" |")
    def command(name):
        return "`"+CMD+name+".py`"
    R=command("report")
    K=command("key")
    C=command("counts")
    H=command("history")
    A=command("audit")
    S=command("sources")
    add("# Kubernetes terminology in English and Korean")
    heading("1. Question")
    add("Did Korean pages retain old cluster or access-control terminology after the English source changed? "
        "Can a later contributor edit identify the exact Korean passage that needed updating, while literal names and historical references remain useful controls?")
    heading("2. Verdict")
    add(f"**{verdict}.** The published Korean docs lagged English in both rename families. "
        f"The reviewed subset contains {len(scored)} passages in {distinct} Korean files, and the independent upstream edits supply the target wording. "
        f"The blog contributed no scored pairs. {R}")
    caption("The review threshold uses confirmed non-blog literals in the sample. The larger rule count is an inventory.")
    grid(["Criterion","Threshold","Measured","Pass/fail","Command"],[
         ["Korean answer key","≥30 rows and ≥15 files",f"{len(scored)} rows, {distinct} files","Pass" if passed[0] else "Fail",K],
         ["Non-blog keeps a blind edit would damage","≥10 occurrences",f"{manual_docs} checked, {rule_docs} classified as branch/URL, flag or key","Pass" if passed[1] else "Fail",A+" and "+C],
         ["Reuse","Attribution permitted","CC BY 4.0","Pass" if licensed else "Fail",R]])
    heading("3. Sources")
    add(f"The observed upstream HEAD was `{HEAD}` on {date(git('show','-s','--format=%ct',HEAD))} UTC. "
        "Full download URLs and individual SHA-256 digests, including license texts and author lookups, are in "
        f"[source_files.csv](../../data/checks/B/source_files.csv). {R}")
    issue=next(r for r in entries if r["name"]=="issue-21621.json")
    lic=next(r for r in entries if r["name"]=="LICENSE")
    accounts=[r for r in entries if r["name"].startswith("author-")]
    grid(["Name and URL","Revision","License read","SHA-256 or manifest"],[
        [f"[Website]({SITE}/tree/{HEAD})",f"`{HEAD}`",f"[CC BY 4.0]({lic['url']})",f"`{entries[0]['sha256']}`"],
        [f"[Korean localization glossary]({entries[2]['url']})","Website HEAD","Website LICENSE",f"`{entries[2]['sha256']}`"],
        [f"[Kubeadm removal announcement]({entries[3]['url']})","Website HEAD","Website LICENSE",f"`{entries[3]['sha256']}`"],
        [f"[WG Naming recommendations](https://github.com/kubernetes/community/tree/{COMMUNITY}/sig-architecture/naming/recommendations)",f"`{COMMUNITY}`","Apache-2.0, community/LICENSE",f"`{manifests['community']}`"],
        [f"[KEP-2067]({SOURCES['kep.md']})",f"`{ENHANCEMENTS}`","Apache-2.0, enhancements/LICENSE",f"`{manifests['enhancements']}`"],
        [f"[Website issue]({SITE}/issues/21621)",issue["revision"],"No separate issue license stated, facts only",f"`{issue['sha256']}`"],
        [f"[GitHub commit author metadata]({accounts[0]['url']})",f"{len(accounts)} pinned commit lookups","Facts only","Individual hashes in source_files.csv"]])
    add("\nThe website manifest in `data/raw/kubernetes/manifest.tsv` lists path and Git blob ID. "
        "The smaller [path list](../../data/checks/B/manifest_paths.csv.gz) travels with the results. "
        "The community and enhancements manifests list each pinned file and its SHA-256. Both sides of every quoted Korean edit had a CC BY 4.0 repository license. "
        "Exa located the primary material. The measurements use Git objects and the downloaded primary records.")
    kep=(RAW/"kep.md").read_text()
    assert all("implementable for "+v in kep for v in ("1.20", "1.24", "1.25", "1.26"))
    glossary=git("show",HEAD+":content/ko/docs/contribute/localization_ko.md").decode()
    assert re.search(r"^control plane *\| *컨트롤 플레인",glossary,re.I|re.M)
    assert re.search(r"^master *\| *마스터",glossary,re.I|re.M)
    assert not re.search(r"^(?:white|allow)[ -]?list *\|",glossary,re.I|re.M)
    issue_data=json.loads((RAW/"issue-21621.json").read_text())
    caption(f"Policy chronology and observed usage. {S} and {R}")
    grid(["Source","What changed","What survives"],[
        [f"Issue opened {issue_data['created_at'][:10]}","Requested whitelist → allowlist and explicitly permitted an allowed/denied rewrite. Its master/slave suggestion was tentative.","API compatibility and historical names need separate evidence."],
        ["WG Naming, "+(RAW/"naming.md").read_text().split("**Last Updated**: ")[1][:10],"Use control plane for the whole and the specific component or role when appropriate.","Direct references to actual fields, flags, commands and Git branches may retain their spelling."],
        ["WG Naming, "+(RAW/"allowlist.md").read_text().split("**Last Updated**: ")[1][:10],"Recommends allowlist/denylist or an allowed/denied prefix.","A grammatical paraphrase can satisfy the guidance."],
        ["KEP-2067, stages 1.20 / 1.24 / 1.25 / 1.26","Stage 1 added the parallel control-plane label and CoreDNS toleration. Stage 2 retired the master label on new nodes and added the new taint. Stages 3 and 4 targeted removal of the old taint and CoreDNS toleration.","The KEP records implementable milestones. The 1.24 blog independently confirms the label change on new clusters. Old keys still identify earlier releases and migration instructions."],
        ["Korean localization guide","The table includes control plane → 컨트롤 플레인 and master → 마스터. Neither allowlist nor whitelist has a glossary entry.","The system-metrics page uses 허용 목록, including the English gloss allow-list. The historical fixes also use 목록 with a qualifying phrase."]])
    heading("4. Findings")
    caption(f"**Yearly snapshots.** Each cell gives distinct files / occurrences of any old spelling. Midnight UTC on January 1 uses the last default-branch first-parent revision by that instant. The CSV also gives each SHA, corpus denominator and every individual term for every snapshot. {C}")
    order=list(dict.fromkeys(r["snapshot"] for r in counts))
    def view(stamp,t,area,lang):
        r=next(r for r in counts if (r["snapshot"],r["term"],r["section"],r["lang"])==(stamp,t,area,lang))
        return r["files"]+" / "+r["occurrences"]
    labels=["EN docs","KO docs","EN blog","KO blog"]
    grid(["Snapshot",*labels],[[stamp,*[view(stamp,"any old",s,l) for s,l in AREAS]] for stamp in order])
    caption(f"**HEAD by spelling.** Files / occurrences in raw text, including examples, metadata and links. The 마스터 노드 count is nested within 마스터. {C}")
    grid(["Spelling",*labels],[[t,*[view("HEAD",t,s,l) for s,l in AREAS]] for t in TERMS])
    add("\nDocs denotes all text under the language root outside its top-level blog directory. Counts include Markdown, HTML, YAML and other text assets. "
        "Binary media are outside the text denominator. English literals use case-insensitive ASCII word boundaries so Hangul particles can follow them. Korean forms allow horizontal space. "
        "The English successor columns pool space and hyphen spellings, with allowlist also accepting the joined form. Case variants are pooled. "
        "[All snapshot counts](../../data/checks/B/snapshots.csv)")
    caption(f"**When the last plain use disappeared.** Each lag is the Korean default-branch integration day minus the English integration day in UTC. {H} and {R}")
    grid(["Area / family","Matched text paths","Both removals dated","KO later / same / earlier","Median days","Min–max days","KO present, EN clean"],[
        lag_summary(lags,area,fam) for area in ("docs","blog") for fam in ("master","whitelist")])
    add("\nThe [paired-path table](../../data/checks/B/path_lags.csv.gz) records both integration SHAs and dates, and the matching contributor edit SHA where uniquely identifiable. "
        "A clean page at creation has no removal date. The current exact-path lifetime starts again after deletion and recreation. "
        "The path calculation includes English plurals and whitelist inflections, applies the context rules, and counts editable example comments. "
        "Blog location alone does not suppress a plain mention for this calculation. A rewrite or deletion of a paragraph can end a file’s exposure without supplying a passage-level rename. "
        "Each classified path family has its own row, including unobserved, still-present and media states.")
    # These two apparent divergences were checked against both files at the observation.
    reviewed={
        "docs/concepts/storage/persistent-volumes.md":("stale wording","마스터의 컨트롤 루프", "A control loop in the control plane","Korean still assigns PVC binding to the master."),
        "docs/reference/glossary/control-plane.md":("historical qualifier missing",'text="마스터"', "historically called","English marks masters as historical. Korean says the hosts are called 마스터 today. Preserve the shortcode target.")}
    stale=[]
    for r in lags:
        if r["ko_status"]!="present" or r["en_status"] not in ("never observed","removed"):
            continue
        p=unquote(r["path"])
        kind,kot,ent,note=reviewed[p]
        def locate(lang,word):
            return next(i for i,l in enumerate(git("show",HEAD+":content/"+lang+"/"+p).decode().splitlines(),1) if word in l)
        stale.append(dict(ko_path="content/ko/"+p,ko_line=locate("ko",kot),en_path="content/en/"+p,en_line=locate("en",ent),
                          section=r["section"],family=r["family"],finding=kind,en_removed=r["en_date"],note=note))
    assert {r["ko_path"][11:] for r in stale}==set(reviewed)
    save(OUT/"current_stale.csv",stale,stale[0].keys())
    caption(f"**Current Korean passages.** Each line was checked against its same-path English page. {R}")
    grid(["Area","Korean path and line","English line","Interpretation"],[[r["section"],f"`{r['ko_path']}` L{r['ko_line']}",r["en_line"],r["note"]] for r in stale])
    add("\nThe glossary divergence has no measured English removal event. English introduced that explanation in the past tense. No blog path passed the stale screen.")
    caption(f"**Examples of published fixes.** Both change dates are default-branch integration days. {K} and {R}")
    examples=[]
    for suffix,old_n,description in [
            ("architecture/nodes.md","338","마스터로부터 분할 → 컨트롤 플레인으로부터 분할 in the zone-partition explanation."),
            ("policy/pod-security-policy.md","407","The list of allowed volume types became 허용되는 볼륨 유형의 목록."),
            ("services-networking/network-policies.md","71","The ingress bullet now describes rules that are allowed.")]:
        row=next(r for r in scored if r["ko_path"].endswith(suffix) and r["before_n"]==old_n)
        examples.append([row["section"],row["family"],row["ko_path"].split("/")[-1],row["en_land_date"],row["ko_land_date"],
                         days(row["en_land_date"],row["ko_land_date"]),description])
    grid(["Area","Family","Korean page","English landed","Korean landed","Days","Changed passage"],examples)
    add("\nThe Pod Security Policy page supplies historical evidence even though it no longer exists at HEAD. "
        "Only NetworkPolicy contributes to the whitelist lag table for surviving paired paths.")
    heading("5. Answer key design")
    caption(f"Freeze `use=score` in [ko_fix_commits.csv](../../data/checks/B/ko_fix_commits.csv). These are old Korean-side lines that existed at `eval_rev`, the default-branch revision immediately before the Korean integration. The reviewed English edit had already landed. The old line disappeared and the new line was present when the Korean change reached the default branch. {K}")
    grid(["Area / family","Recorded rows","Scored rows","Distinct scored files","Distinct scored KO commits"],[
         key_summary(keys,s,f) for s in ("docs","blog") for f in ("master","whitelist")])
    cap=max(collections.Counter(r["ko_path"] for r in scored).values())
    strict=[r for r in scored if r["family"]=="master" and r["edit_type"]=="wording"]
    add(f"\nThe full CSV has {len(keys)} candidate rows with paired source evidence across {len(set(r['ko_path'] for r in keys))} paths. "
        f"Restricting to master wording outside example comments still gives {len(strict)} rows in {len(set(r['ko_path'] for r in strict))} files. "
        f"The largest page supplies {cap} scored lines. The context rows include literal migrations, a repeated patch, a replacement page published alongside its predecessor, and wording edited again in staging. "
        f"All {sum(r['family']=='whitelist' for r in scored)} whitelist rows are permitted-wording paraphrases. The literal-pair scan found zero Korean edits to an exact allowlist spelling. {K}")
    add("\nThe extractor compares changed lines inside each Git edit block, requires fewer old and more new mentions, then pairs by normalized text similarity. "
        "Inspection of both language diffs removed coincidental co-edits and recovered reflow, a separately created replacement page, and whitelist paraphrases. "
        "Git rename detection handled simultaneous moves. The broader pass checked same-path edits outside the block and novel merge-result blobs. "
        "Upstream contributors supplied the text changes. This check supplied the cross-language alignment, eligibility decisions and keep labels. The handle identifies the primary Git author. Squashed translations can have additional co-authors.")
    add("\nScore a prediction on `(eval_rev, eval_path, eval_line, family)`. A rename on that exact input is a true positive. Keep, unrelated, review or no result on a scored positive is a miss. "
        "Report positive recall overall, per family and macro-averaged by file. Score literal preservation separately on reviewed controls. "
        "Full-corpus precision is **not measured** because unlabelled passages have no negative judgment. "
        "Keep entire pages, renamed predecessors and copied examples in the same split. Hide future Korean diffs, the after lines and their SHAs at inference.")
    heading("6. Intentional keep cases, confounds and risks")
    caption(f"**HEAD rule inventory.** The keep ratio is branch/URL + flag + API key + code + identifier + history divided by all old matches. Unrelated is its own graph decision. {C} and {R}")
    hit_counts={k:collections.Counter(r["rule"] for r in hits if (r["section"],r["lang"])==k) for k in AREAS}
    grid(["Rule",*labels],[[k,*[hit_counts[a][k] for a in AREAS]] for k in ("branch/url","flag/option","api key","code","identifier","history","unrelated","plain")]+[
        ["Keep / all",*[ratio(sum(hit_counts[a][k] for k in KEEP),sum(hit_counts[a].values())) for a in AREAS]]])
    add("\nRules use the exact match position within the line. A label key inside a shell snippet keeps its API classification, and a branch inside a link keeps its URL classification. "
        "Code includes fenced or inline literals and text assets such as manifests. Plain explanatory comments can still qualify as wording. "
        "The blog/history fallback labels otherwise unclassified blog prose as historical, which inflates the broad blog keep count.")
    ratios = []
    for area in ("docs","blog","all"):
        rr=[r for r in hits if area=="all" or r["section"]==area]
        ratios.append(f"{area} **{ratio(sum(r['rule'] in KEEP for r in rr),len(rr))}**")
    add("\nThe broad keep ratios were " + ", ".join(ratios) + ". " + R)
    caption(f"**Seed-zero context audit.** Uniform draw from sorted path, line and column. I inspected the marked occurrence and neighboring lines. The first-pass predictions were retained. Corrections to the flag and identifier rules reused this sample, so the final-rule figures are in-sample checks. {A}")
    grid(["Area","First exact category","Final exact category","First keep precision","Final keep precision"],
         [audit_summary(audit,area) for area in ("docs","blog","all")])
    add("\nExact category agreement is micro-precision across all assigned categories. Keep precision uses only predicted keeps as the denominator. "
        "Source links dominate this draw. The first pass mistook hyphenated names for flags. The final error is present-tense “multi-master” guidance in a blog classified as history. "
        "The [annotated draw](../../data/checks/B/keep_audit.csv) includes both predictions, the reference class and a reason for every position.")
    add("\nReplacing `/blob/master/` changes a Git ref in a URL. Replacing `--master` changes the argument passed to a binary. "
        "Replacing `node-role.kubernetes.io/master` in a historical toleration changes which nodes it matches. "
        "Rule counts describe the text at the pinned revision. URL reachability, flag support in each binary version and private author intent were **not measured**. "
        "A code example can contain a comment worth translating. An old blog post can contain current advice. "
        "[All positions and rules](../../data/checks/B/head_occurrences.csv.gz)")
    add("\nExact path pairing misses translations with different filenames, especially dated blog posts. "
        "The scan starts before the Korean tree appears at the shallow boundaries. Unmerged work, unrecognized copy histories, misspellings such as 컨트롤 플래인, and continuity across heavily rewritten pages can escape matching. "
        "Elapsed publication days include review queues, release batching and merged maintenance branches. Time spent translating is **not measured**.")
    heading("7. Next steps")
    add("- **1 hour, estimate.** Package the scored inputs at their recorded revisions and reserve whole page families for evaluation.\n"
        "- **1 hour, estimate.** Have a second bilingual reviewer inspect paraphrases and repeated templates before using them in the public demo.\n"
        "- **2 hours, estimate.** Add a fresh, stratified keep sample covering flags, keys, IDs and dated prose, then score the baseline and graph query.")
    heading("8. Reproduce")
    add("From the project root, run `python3 scripts/data_checks/B_run.py`. It makes the shallow, blob-filtered sparse clone, fetches only required text history and public source records, "
        "then runs inventory, snapshots, both history screens, author lookup, key verification, the audit and this report. The analysis uses the pinned SHA even if the upstream branch advances.")
    timing_path=RAW/"timing.json"
    if timing_path.exists():
        t=json.loads(timing_path.read_text())
        add(f"\nMeasured {'warm-cache' if t['warm'] else 'cold-cache'} replay through the audit took **{t['seconds']['total']:.1f} seconds**. "
            f"History took {t['seconds']['history']:.1f} seconds and passage verification {t['seconds']['key']:.1f} seconds. "
            "Cold network time for the initial acquisition was **not measured**. Measured with `python3 scripts/data_checks/B_run.py`.")
    add("\nFor the annual per-term detail use `data/checks/B/snapshots.csv`. Decompress a `.csv.gz` with `gzip -dc`. "
        "Decode percent escapes in public path fields before Git lookup. Source lines are one-based. All dates use UTC. "
        "The hashes, upstream text attribution and licensing are recorded alongside the data.")
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    REPORT.write_text(re.sub(r"\n{3,}", "\n\n", "\n".join(table))+"\n")
    payload=sum(p.stat().st_size for p in OUT.iterdir() if p.is_file())
    assert payload < 1_000_000, "published data exceeds the size budget"
    print("published data bytes",payload)
    print(verdict,"scored",len(scored),"files",distinct,"literal_checked",manual_docs,"literal_classified",rule_docs)
    print("keep ratios", [(area,ratio(sum(r["rule"] in KEEP for r in hits if area=="all" or r["section"]==area),
                                   sum(area=="all" or r["section"]==area for r in hits))) for area in ("docs","blog","all")])

def key_summary(rows,area,family):
    rr=[r for r in rows if r["section"]==area and r["family"]==family]
    scored=[r for r in rr if r["use"]=="score"]
    return [area+" / "+family,len(rr),len(scored),len({r["ko_path"] for r in scored}),len({r["commit_sha"] for r in scored})]

def lag_summary(rows,area,family):
    rr=[r for r in rows if r["section"]==area and r["family"]==family and r["en_status"]!="media"]
    ds=[int(r["lag_days"]) for r in rr if r["lag_days"]]
    return [area+" / "+family,len(rr),len(ds),f"{sum(d>0 for d in ds)} / {ds.count(0)} / {sum(d<0 for d in ds)}",
            statistics.median(ds) if ds else "n/a",f"{min(ds)}–{max(ds)}" if ds else "n/a",
            sum(r["ko_status"]=="present" and r["en_status"]!="present" for r in rr)]

def audit_summary(rows,area):
    rr=[r for r in rows if area=="all" or r["section"]==area]
    out=[area]
    for field in ("first_rule","rule"):
        out.append(ratio(sum(r["review"]==r[field] for r in rr),len(rr)))
    for field in ("first_rule","rule"):
        pp=[r for r in rr if r[field] in KEEP]
        out.append(ratio(sum(r["review"] in KEEP for r in pp),len(pp)))
    return out

if __name__=="__main__":
    main()
