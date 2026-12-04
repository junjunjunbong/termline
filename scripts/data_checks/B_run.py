"""Fetch the pinned inputs and replay part B from the project root."""
import json
import subprocess
import sys
import time
from B_sources import RAW, OUT, HEAD, WEBSITE

def acquire():
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    if not (WEBSITE / ".git").exists():
        subprocess.run(["git","clone","--shallow-since=2018-01-01T00:00:00Z","--single-branch","--no-tags",
                        "--filter=blob:none","--sparse","--no-checkout","https://github.com/kubernetes/website.git",
                        str(WEBSITE)],check=True)
    args=["git","-C",str(WEBSITE)]
    subprocess.run(args+["sparse-checkout","set","--no-cone","--stdin"],check=True,
                   input=b"/LICENSE\n/content/en/\n/content/ko/\n!*.png\n!*.jpg\n!*.jpeg\n!*.gif\n!*.mp4\n!*.xcf\n!*.webp\n!*.pdf\n")
    subprocess.run(args+["read-tree","-mu",HEAD],check=True)

if __name__=="__main__":
    warm=(RAW/"objects.sqlite").exists()
    start=time.monotonic()
    acquire()
    times={"checkout":round(time.monotonic()-start,2)}
    for name,flags in [("sources",["--download"]),("inventory",[]),("counts",[]),("history",[]),
                       ("review_inputs",[]),("sources",["--authors","--download"]),("key",[]),("audit",[])]:
        then=time.monotonic()
        subprocess.run([sys.executable,"scripts/data_checks/B_"+name+".py",*flags],check=True)
        times[" ".join([name,*flags])]=round(time.monotonic()-then,2)
    times["total"]=round(time.monotonic()-start,2)
    (RAW/"timing.json").write_text(json.dumps(dict(warm=warm,seconds=times),indent=2))
    subprocess.run([sys.executable,"scripts/data_checks/B_report.py"],check=True)
