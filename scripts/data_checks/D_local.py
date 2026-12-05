"""Review corresponding passages and verify both edits on the public branch."""
import collections
import datetime as dt
import json
from D_english import adjust, exposure, extra_objects, loc, parent, version
from D_history import RAW, body, day, landing
from D_source import git, save
from D_terms import combined

# Each tuple identifies the local contributor edit, page, English edit and
# corresponding old line numbers in both diffs. A third number overrides a
# reflowed local after-line. All coordinates are checked against the source.
COMM="control-plane-node-communication.md"
CREATE="create-cluster-kubeadm.md"
CLUSTER="cluster-intro.html"
EXPLORE="explore-intro.html"
MANAGER="kube-controller-manager.md"
SCHED="kube-scheduler.md"
API="kube-apiserver.md"
OVERVIEW="components.md"
LINKS=[
 ("b9998630",COMM,"fb2dc4f2",[(2,6),(9,13),(17,24),(19,26),(30,50),(32,53),(34,56),(36,58),(66,100)]),
 ("814150a4",COMM,"fb2dc4f2",[(4,6),(17,24),(26,50),(28,53),(30,56),(32,58),(55,100)]),
 ("814150a4",COMM,"c1693b52",[(19,22)]),
 ("48766a92",COMM,"fb2dc4f2",[(2,6),(17,24),(30,50),(32,53),(34,56),(36,58),(68,100,90)]),
 ("48766a92",COMM,"c1693b52",[(19,22)]),
 ("48766a92","nodes.md","c5abd770",[(14,14),(132,147)]),
 ("48766a92","nodes.md","5be3b2de",[(162,338)]),
 ("db1e142f",OVERVIEW,"99ca9c03",[(16,26)]),
 ("6a097c4c",EXPLORE,"09fb7112",[(131,81)]),
 ("e0afa419",CREATE,"b51345a6",[(88,80),(117,109),(119,111),(249,242),(443,426),(444,427),(460,443),(535,522),(538,525),(578,565),(674,656),(675,657),(680,664)]),
 ("e0afa419",CREATE,"0247da1b",[(97,92),(114,108)]),
 ("ece48287",COMM,"fb2dc4f2",[(2,6),(9,13),(18,24),(38,56),(40,58),(70,100)]),
 ("ece48287",COMM,"c1693b52",[(21,22)]),
 ("93262be5",COMM,"fb2dc4f2",[(3,6),(10,13),(21,24),(50,53,27),(53,56,30),(55,58,32)]),
 ("629a0979",COMM,"fb2dc4f2",[(2,6),(17,24),(31,50,26),(33,53,28),(35,56,30),(37,58,32),(66,100,59)]),
 ("629a0979",COMM,"c1693b52",[(19,22)]),
 ("004bcd1f",CREATE,"b51345a6",[(2,4),(109,109),(535,522)]),
 ("23b206f6","node-conformance.md","e2457876",[(29,30)]),
 ("69964e85","pod-lifecycle.md","6b261c76",[(218,282)]),
 ("e21280f1","nodes.md","c5abd770",[(9,14),(118,147)]),
 ("e6bd3010",CLUSTER,"25a21cb8",[(34,36),(72,74),(73,75),(78,80),(85,87)]),
 ("fe4096ef",OVERVIEW,"79113f3f",[(31,36)]),
 ("3b241356",OVERVIEW,"99ca9c03",[(23,26),(25,28),(27,31)]),
 ("3b241356","cluster.md","99ca9c03",[(17,17)]),
 ("9314e3be",OVERVIEW,"79113f3f",[(30,36)]),
 ("38ad80e5",COMM,"fb2dc4f2",[(5,6),(12,13),(23,24),(25,26),(51,53),(54,56),(56,58),(97,100)]),
 ("38ad80e5",COMM,"c1693b52",[(26,22)]),
 ("0ad241f4",CLUSTER,"25a21cb8",[(38,36),(76,74),(77,75,80),(81,80),(88,87,82)]),
 ("27327325",MANAGER,"99ca9c03",[(7,7)]),
 ("92917a76","_index.md","7e10eb67",[(131,67)]),
 ("d27bf0b7","encrypt-data.md","3e58334b",[(233,134)]),
 ("e05fbf72","persistent-volumes.md","2717c633",[(181,91)]),
 ("c75ed0a9","fluentd-daemonset.yaml","806518df",[(22,22),(23,23)]),
]
for sha in ("44e52c14","1511ed35","485fecc8","3b241356"):
    LINKS.append((sha,MANAGER,"99ca9c03",[(14,14)] if sha=="3b241356" else [(7,7),(14,14)]))
for sha in ("44e52c14","1511ed35","332a99a4","3b241356"):
    LINKS.append((sha,SCHED,"99ca9c03",[(7,7),(13,13)]))
for sha in ("ded85bd6","44e52c14","0a60e461","7f8147ad"):
    LINKS.append((sha,API,"ae44abdd",[(15,14)] if sha=="7f8147ad" else [(7,7),(14,14)]))
for sha in ("03e1e82f","a02aee02"):
    LINKS.append((sha,OVERVIEW,"99ca9c03",[(28,32)]))
for sha in ("18447be4","f6f2ee83"):
    LINKS.append((sha,OVERVIEW,"99ca9c03",[(24,26),(27,28),(29,31)]))
for sha in ("f85e732a","6a70647d","d53d7bcc","50064a1b"):
    LINKS.append((sha,"deploy-intro.html","e78c0380",[(44 if sha=="50064a1b" else 33,34)]))
for sha in ("d30b591c","ec733866"):
    LINKS.append((sha,CLUSTER,"25a21cb8",[(i,i) for i in (36,74,75,80,87)]))
for sha in ("68396d46","d30b591c","4d8feb67"):
    LINKS.append((sha,EXPLORE,"09fb7112",[(78,77),(82,81)] if sha=="4d8feb67" else [(77,77),(81,81)]))

def run():
    from D_terms import LOCAL
    src=json.loads((RAW/"en-reviewed.json").read_text())
    # The same tutorial PR changes capitalization during review. Its landed
    # diff contains both final sentences, independently verifiable at these lines.
    seed=next(r for r in src if r["sha"].startswith("84fea743"))
    merge=seed["land"]
    for i in (77,81):
        p=seed["path"]
        old=version(parent(merge),p).splitlines()[i-1]
        new=version(merge,p).splitlines()[i-1]
        assert combined("en").search(old) and combined("en",True).search(new) and not combined("en").search(new)
        src.append(dict(seed,sha=merge,i=i,j=i,x=old,y=new,status="published"))
    sources={(r["sha"][:8],r["path"].split("/")[-1],r["i"]):r for r in src}
    candidates={}
    for lang in LOCAL.keys()-{"en"}:
        for r in json.loads((RAW/(lang+".json")).read_text())+json.loads((RAW/(lang+"-cross-block.json")).read_text()):
            candidates.setdefault((r["sha"][:8],r["path"].split("/")[-1]),{})[r["i"]]=r
    output=[]
    for sha,file,en,positions in LINKS:
        group=candidates[sha,file]
        for i,ei,*override in positions:
            r=adjust(next(iter(group.values())),i,override[0]) if override else dict(group[i])
            e=sources[en,file,ei]
            assert combined(r["path"].split("/")[1]).search(r["x"])
            assert combined(r["path"].split("/")[1],True).search(r["y"])
            r.update(exposure(r))
            ep="content/en/"+r["path"].split("/",2)[2]
            assert ep in {e["path"],e["eval_path"]}, (sha,ep,e["path"])
            days=(dt.date.fromisoformat(r["date"])-dt.date.fromisoformat(e["date"])).days
            use=r["status"]
            if e["status"]!="published":
                use="English input or result absent at integration"
            elif days<=0:
                use="English did not land on an earlier UTC day"
            elif not version(r["eval_rev"],ep):
                use="English page absent before local integration"
            early=(loc(version(r["land"],ep),e["x"],ei) if days<0 else "")
            if days<0:
                assert early, (sha,ei)
            r.update(english_old_line_at_early_local_land=early,lang=r["path"].split("/")[1],en_sha=e["sha"],en_path=e["path"],en_before=ei,
                     en_after=e["j"],en_land=e["land"],en_date=e["date"],lag_days=days,use=use)
            output.append(r)
    seen=set()
    for r in sorted(output,key=lambda r:(r["date"],r["stamp"],r["sha"])):
        key=(r["eval_rev"],r["eval_path"],r["eval_line"])
        if r["use"]=="published":
            if key in seen:
                r["use"]="repeated public input"
            seen.add(key)
    output.sort(key=lambda r:(r["lang"],r["path"],r["date"],r["i"]))
    (RAW/"local-reviewed.json").write_text(json.dumps(output,ensure_ascii=False))
    fields="lang sha parent prev i j path x y land date eval_rev eval_path eval_line en_sha en_path en_before en_after en_land en_date lag_days english_old_line_at_early_local_land use".split()
    save("local_fixes.csv.gz",output,fields)
    (RAW/"local-extra.manifest").write_text("".join(p+"\t"+o+"\n" for p,o in sorted(extra_objects)))
    print("Published",collections.Counter(r["lang"] for r in output if r["use"]=="published"))
    print("Disposition",collections.Counter(r["use"] for r in output))

if __name__=="__main__":
    run()
