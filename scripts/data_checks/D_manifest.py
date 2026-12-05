"""Fingerprint the analyzed Git paths and objects, including the applicable licenses."""
import collections
import json
from pathlib import Path
from D_source import RAW, OUT, PIN, URL, digest, git, save, tree
from D_terms import LOCAL

def run():
    entries={(p,oid) for p,oid in tree().items()}
    names=["en","en-early","en-late","en-extra","local-extra","demo-extra"]
    names.extend(lg+suffix for lg in LOCAL.keys()-{"en"} for suffix in ("","-land"))
    for name in sorted(names):
        manifest=RAW/(name+".manifest")
        entries.update(tuple(line.split("\t")) for line in manifest.read_text().splitlines())
    revisions={PIN}
    for name in ["en-reviewed","local-reviewed"]:
        for r in json.loads((RAW/(name+".json")).read_text()):
            revisions.update(r[k] for k in ("sha","parent","land","eval_rev"))
    licenses={}
    for rev in sorted(revisions):
        oid=git("rev-parse",rev+":LICENSE").decode().strip()
        entries.add(("LICENSE",oid))
        if oid not in licenses:
            import hashlib
            data=git("cat-file","blob",oid)
            assert data.startswith(b"Attribution 4.0 International")
            licenses[oid]=hashlib.sha256(data).hexdigest()
    assert all(p=="LICENSE" or p.startswith("content/") and not p.startswith("content/ko/") for p,_ in entries)
    manifest=RAW/"analyzed.tsv"
    manifest.write_text("".join(p+"\t"+oid+"\n" for p,oid in sorted(entries)))
    paths=sorted({p for p,_ in entries})
    save("manifest_paths.csv.gz",({"path":p} for p in paths),["path"])
    receipt=dict(manifest=digest(manifest),paths=digest(OUT/"manifest_paths.csv.gz"),licenses=licenses,
                 nrevisions=len(revisions),b_report=digest(Path("docs/data_checks/B.md")),
                 license=digest(RAW/"LICENSE"))
    (RAW/"receipt.json").write_text(json.dumps(receipt,indent=2))
    (OUT/"NOTICE.md").write_text(f"""Text excerpts, terminology and document coordinates derive from Kubernetes documentation and its localization contributors, [kubernetes/website]({URL}). The inventory uses revision `{PIN}`. Historical records identify their own commits.

The source documentation is licensed under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Check D selected and aligned passages and added classifications. GitHub contributor and PR metadata are recorded as facts. The report describes selection limits and the public record for each handle.
""")
    print("Git object manifest",receipt["manifest"],"license revisions",len(revisions))

if __name__=="__main__":
    run()
