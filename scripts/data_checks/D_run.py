"""Replay part D from the repository root, then check outputs and source coordinates."""
import csv
import gzip
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from D_source import OUT, PIN, RAW, digest, git, public_value

def run(script,*args):
    start=time.monotonic()
    subprocess.run([sys.executable,"scripts/data_checks/D_"+script+".py",*args],check=True)
    return time.monotonic()-start

def verify():
    from D_report import load
    from D_english import version
    from urllib.parse import unquote
    ranks=load("ranking.csv")
    positive=load("local_fixes.csv.gz")
    english=load("english_renames.csv.gz")
    keeps=load("english_retained.csv.gz")
    assert len(ranks)==len(git("ls-tree","-d","--name-only",PIN+":content").splitlines())-2
    for name,rs in [("local",positive),("English",english)]:
        ids=set()
        for r in rs:
            if r["use"]!="published":
                continue
            key=r["eval_rev"],r["eval_path"],int(r["eval_line"])
            assert key not in ids,key
            ids.add(key)
            src=version(key[0],unquote(key[1])).splitlines()[key[2]-1]
            expected=r["x" if name=="local" else "before"]
            assert expected==public_value("before",src),key
            if name=="local":
                assert int(r["lag_days"])>0
    for r in keeps:
        if r["eligible"]=="1":
            old=version(r["eval_rev"],unquote(r["eval_path"])).splitlines()[int(r["eval_line"])-1]
            new=version(r["sha"],unquote(r["path"])).splitlines()[int(r["post_line"])-1]
            for s,c in [(old,int(r["parent_col"])),(new,int(r["post_col"]))]:
                assert s[c-1:c-1+len(r["form"])]==r["form"],r
    historical_lines={(x["sha"],x["eval_path"],x["en_before"],x["en_land"],x["x"])
                      for x in positive if x["use"]=="published"}
    live=set()
    for r in load("same_revision.csv"):
        key=r["revision"],r["path"],int(r["line"])
        assert key not in live,key
        live.add(key)
        src=version(key[0],unquote(key[1])).splitlines()[key[2]-1]
        assert (r["later_edit"],r["path"],r["english_before"],r["revision"],
                public_value("x",src)) in historical_lines,key
    audit=load("stale_audit.csv.gz")
    assert sorted(int(r["draw"]) for r in audit if r["draw"])==list(range(1,21))
    for r in ranks:
        h=[v for v in positive if v["use"]=="published" and v["lang"]==r["lang"]]
        assert len(h)==int(r["later_rows"]) and len({v["path"] for v in h})==int(r["later_files"])
        assert sum(int(v["confirmed"]) for v in audit if v["lang"]==r["lang"])==int(r["stale"])
    forbidden=re.compile(r"(?i)l[d]i|ro[u]ting")
    report=Path("docs/data_checks/D.md")
    assert len(re.findall(r"^## [1-8]\. ",report.read_text(),re.M))==8
    for link in re.findall(r"\]\((\.\./[^ )]+)\)",report.read_text()):
        assert (report.parent/link).exists(),link
    for path in [report,*Path("scripts/data_checks").glob("D_*.py"),*OUT.iterdir()]:
        raw=gzip.decompress(path.read_bytes()) if path.suffix==".gz" else path.read_bytes()
        assert not forbidden.search(raw.decode()),path
        assert not re.search(rb"/(?:Use[r]s|hom[e])/[\w.-]+/",raw),path
    assert sum(p.stat().st_size for p in OUT.iterdir())<1_000_000
    assert digest(RAW/"analyzed.tsv")==json.loads((RAW/"receipt.json").read_text())["manifest"]
    print("Part D artifact checks passed")

def main():
    start=time.monotonic()
    warm=(RAW/"en.json").exists()
    stages={}
    for script,args in [("source",[]),("current",[]),("history",["en"]),("history",["extended"]),
                        ("history",["local"]),("history",["land"]),("authors",[]),("english",[]),
                        ("local",[]),("results",[]),("manifest",[])]:
        stages[" ".join([script,*args])]=round(run(script,*args),2)
    runtime=dict(cache="warm-cache" if warm else "cold-cache",seconds=round(time.monotonic()-start,1),stages=stages)
    (RAW/"runtime.json").write_text(json.dumps(runtime,indent=2))
    run("report")
    verify()
    print(runtime)

if __name__=="__main__":
    verify() if sys.argv[1:]==["--verify"] else main()
