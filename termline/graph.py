"""The permitted graph schema, bulk writer, and pinned policy records."""
import hashlib
import re
from collections import defaultdict
from pathlib import Path

from .resolve import CONCEPTS, RULES

PIN = "d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f"
CHANGE = "master=control plane"
GUIDE = "content/ko/docs/contribute/localization_ko.md"
WG = "66c4e8d5510591da8a44b1c30b4e8aa140607891"
KEP = "a08f18b475dbb440bbd38ff85f6be89a273fbfe1"
LABELS = ("Change", "Source", "Rule", "Concept", "Term", "Document", "Passage", "Mention")
EDGES = (
    ("Change", "FROM", "Source"), ("Change", "RETIRES", "Term"), ("Change", "ADOPTS", "Term"),
    ("Rule", "FROM", "Source"), ("Term", "FROM", "Source"), ("Term", "TRANSLATES", "Term"),
    ("Term", "REPLACED_BY", "Term"), ("Term", "NAMES", "Concept"), ("Document", "FROM", "Source"),
    ("Passage", "IN", "Document"), ("Passage", "TRANSLATION_OF", "Passage"),
    ("Mention", "IN", "Passage"), ("Mention", "REFERS_TO", "Concept"),
    ("Mention", "DECIDED_BY", "Rule"), ("Mention", "FOR_CHANGE", "Change"),
    ("Mention", "SUGGESTS", "Term"), ("Mention", "HAS_FORM", "Term"),
)


def uid(prefix, *parts):
    digest = hashlib.sha256("\0".join(map(str, parts)).encode()).hexdigest()[:20]
    return prefix + "-" + digest


# Upstream excerpts occasionally contain project-private substrings. Preserve the
# source losslessly and keep coordinates in the original Unicode text. See ENGINE.md.
ESCAPE = re.compile(r"ld[i]|ro[u]ting|ret[r]iever|way[l]ight|oi[b]c|도[현]|교[수]", re.I)


def public(value):
    return ESCAPE.sub(lambda m: m[0][:-1] + "".join(f"%{b:02X}" for b in m[0][-1].encode()),
                      value.replace("%", "%25"))


class Graph:
    def __init__(self):
        self.nodes = {label: {} for label in LABELS}
        self.edges = {edge: {} for edge in EDGES}

    def node(self, label, id, **props):
        self.nodes[label][id] = {"id": id, **props}
        return id

    def edge(self, source, rel, target, a, b, **props):
        self.edges[source, rel, target][a, b] = props

    def write(self, db):
        def execute_batches(query, rows):
            for start in range(0, len(rows), 500):
                db.execute(query, {"rows": rows[start:start + 500]})

        for label in LABELS:
            db.execute(f"CREATE CONSTRAINT {label.lower()}_id IF NOT EXISTS "
                       f"FOR (n:{label}) REQUIRE n.id IS UNIQUE")
            records = self.nodes[label]
            # Keep comparable text together in each property column on disk.
            fields = {"Passage": ("kind", "text"), "Term": ("lang", "text"),
                      "Document": ("lang", "path")}.get(label, ("id",))
            rows = sorted(records.values(), key=lambda r: tuple(r[f] for f in fields))
            execute_batches(f"UNWIND $rows AS r CREATE (n:{label}) SET n += r",
                            rows)
        for source, rel, target in EDGES:
            links = self.edges[source, rel, target]
            rows = [{"a": a, "b": b, "p": links[a, b]} for a, b in sorted(links)]
            execute_batches(f"UNWIND $rows AS r MATCH (a:{source} {{id:r.a}}), "
                            f"(b:{target} {{id:r.b}}) CREATE (a)-[e:{rel}]->(b) SET e += r.p", rows)


def glossary(body):
    in_table = False
    for line_no, line in enumerate(body.splitlines(), 1):
        cells = [s.strip() for s in line.strip().strip("|").split("|")]
        if cells[:2] == ["English", "한글"]:
            in_table = True
        elif in_table:
            if len(cells) < 2:
                break
            if cells[0] and cells[1] and not cells[0].startswith("---"):
                yield line_no, cells[0], cells[1]


def policy(graph, rev, guide):
    repo = "https://github.com/kubernetes/"
    sources = {
        "website": (repo + "website/tree/" + rev, rev, "CC BY 4.0"),
        "glossary": (repo + "website/blob/" + rev + "/" + GUIDE, rev, "CC BY 4.0"),
        "naming": (repo + "community/blob/" + WG + "/sig-architecture/naming/recommendations/001-master-control-plane.md", WG, "Apache-2.0"),
        "kep": (repo + "enhancements/blob/" + KEP + "/keps/sig-cluster-lifecycle/kubeadm/2067-rename-master-label-taint/README.md", KEP, "Apache-2.0"),
        "issue": (repo + "website/issues/21621", "issue opened 2020-06-10", "facts only"),
        "check-b": ("scripts/data_checks/B_terms.py", "git blob 68998634f26d5f49a4e2467736c5306b3e9b63d2", "repository source"),
        "resolver": ("termline/resolve.py", "sha256:" + hashlib.sha256(
            Path(__file__).with_name("resolve.py").read_bytes()).hexdigest(), "repository source"),
    }
    for id, (url, revision, license) in sources.items():
        graph.node("Source", id, url=url, rev=revision, license=license)
    graph.node("Change", CHANGE, **{"from": "master", "to": "control plane"},
               decided_by="Kubernetes WG Naming", date="2020-10-16", rev=rev)
    for source, basis in (("naming", "Accepted recommendation, date last updated"),
                          ("kep", "Versioned kubeadm label and taint migration"),
                          ("issue", "Terminology discussion")):
        graph.edge("Change", "FROM", "Source", CHANGE, source, basis=basis)
    for id, (name, description) in CONCEPTS.items():
        graph.node("Concept", id, name=name, description=description)
    for id, rule in RULES.items():
        graph.node("Rule", id, **{k: getattr(rule, k) for k in ("action", "kind", "pattern", "rationale")})
        graph.edge("Rule", "FROM", "Source", id, "resolver")
        if rule.kind in {"branch/url", "api key", "flag/option", "unrelated", "identifier", "history", "code"}:
            graph.edge("Rule", "FROM", "Source", id, "check-b")
        if id in {"translated", "role", "tense", "history"}:
            graph.edge("Rule", "FROM", "Source", id, "naming")
        if id == "node-key":
            graph.edge("Rule", "FROM", "Source", id, "kep")

    special = defaultdict(dict)
    for line, en, ko in glossary(guide):
        status = {"master": "former", "control plane": "current"}.get(en.lower(), "listed")
        terms = []
        for lang, word in (("en", en), ("ko", ko)):
            id = uid("t", lang, word)
            graph.node("Term", id, lang=lang, text=public(word), status=status)
            graph.edge("Term", "FROM", "Source", id, "glossary")
            if status in {"former", "current"}:
                graph.edge("Term", "NAMES", "Concept", id, "role")
                special[lang][status] = id
            terms.append(id)
        graph.edge("Term", "TRANSLATES", "Term", terms[1], terms[0], line=line)
    if any(set(special[lang]) != {"former", "current"} for lang in ("en", "ko")):
        raise ValueError("The glossary must supply both names in English and Korean")
    for lang, terms in special.items():
        graph.edge("Term", "REPLACED_BY", "Term", terms["former"], terms["current"])
    for rel, status in (("ADOPTS", "current"), ("RETIRES", "former")):
        graph.edge("Change", rel, "Term", CHANGE, special["en"][status])
    return special
