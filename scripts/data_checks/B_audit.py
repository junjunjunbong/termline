"""Score the context inspection of the fixed uniform sample of HEAD positions."""
import collections
import csv
import hashlib
from B_inventory import RAW, OUT
from B_terms import KEEP, TECH, save

# Each entry is in the order of the seed-zero draw. Read the marked column
# plus surrounding source lines before assigning the reference category.
NOTES = """SIG Node README link
API Machinery source link
Container name inside a fenced Couchbase manifest
Versioned changelog link
GMSA CRD download link
Glossary shortcode lookup ID, distinct from visible plural
Previous release changelog link
Release announcement changelog link
Authorization implementation link
Earlier release changelog link
Korean client-library page linking to SIG ownership
RBAC generator source link
DNS specification link
ComponentConfig KEP link
Prow script link
Release team credit link
Working-group charter link
SIG Storage repository link
Literal toleration key in a manifest
Verbatim kube-proxy log message
Release team roster link
SIG Storage meeting notes link
Kompose Quick Start link
JavaScript response string in example code
SIG Scheduling link
Explicit branch name in the merge instructions
Flannel backend link
kubeadm release process link
KEP for standard application protocols
Previous release changelog link
SELinux relabeling KEP link
nginx example configuration link
SIG Storage meeting notes link
RuntimeClass scheduling design link
Bound service account tokens KEP link
Present-tense guidance for operators running multi-control-plane clusters
Published NFD feature documentation URL
Release team link
Literal redis-master service name used for DNS
Contextual logging KEP link
Historical release entry describing a feature added in that release
Jenkins controller role
HugePages KEP link
Historical blog links to Fluentd example source
Cassandra seed provider source link
Prose describing the allowed syscalls in a profile
SIG mailing-list directory link
Node special-interest group link
HugePages KEP link
Literal generated service name in fenced console output""".splitlines()
GOLD = {3:"code",6:"identifier",19:"api key",20:"code",24:"code",36:"plain",
        39:"identifier",41:"history",42:"unrelated",46:"plain",50:"code"}
FIRST = {3:"flag/option",6:"plain",19:"api key",20:"code",24:"code",36:"flag/option",
         39:"flag/option",41:"history",42:"unrelated",46:"plain",50:"flag/option"}

def run():
    rows=list(csv.DictReader((RAW/"sample.csv").open()))
    fingerprint="\n".join("|".join(r[k] for k in ("path","line","col","term")) for r in rows)
    assert hashlib.sha256(fingerprint.encode()).hexdigest()=="e270f1f2b9f87e1bf92ba3763cfca9d0d47eb456e35daeaa4d3dae3869e3b1b6"
    assert len(NOTES)==len(rows)
    for i,r in enumerate(rows,1):
        r.update(draw=i,review=GOLD.get(i,"branch/url"),first_rule=FIRST.get(i,"branch/url"),reason=NOTES[i-1])
    save(OUT/"keep_audit.csv",rows,rows[0].keys())
    for field in ("first_rule","rule"):
        for area in ("all","docs","blog"):
            rr=[r for r in rows if area=="all" or r["section"]==area]
            positives=[r for r in rr if r[field] in KEEP]
            print(field,area,"exact",sum(r[field]==r["review"] for r in rr),len(rr),
                  "keep precision",sum(r["review"] in KEEP for r in positives),len(positives),
                  "literal independently checked",sum(r["review"] in TECH for r in rr))
if __name__=="__main__":
    run()
