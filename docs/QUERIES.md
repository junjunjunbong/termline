# Query the vocabulary graph

Run these commands from the repository root after `uv sync --frozen`. Both stores ship with the checkout. The default table and `--format json` read the same Relate records. Stop any MCP HTTP process owning the selected store before opening it from the CLI.

```sh
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
Q=examples/quickstart/snapshot.rl
K=stores/k8s-current.rl
```

## Which terms name the batch?

```sh
uv run termline query --store "$Q" "MATCH (t:Term)-[:NAMES]->(:Concept {id:'batch'})
RETURN t.lang AS lang, t.text AS term, t.status AS status ORDER BY lang, term"
```

| lang | term | status |
| --- | --- | --- |
| en | eval batch | allowed |
| en | evaluation batch | preferred |
| en | test batch | deprecated |
| ko | 시험 묶음 | deprecated |
| ko | 평가 묶음 | preferred |

## Which passages will the batch rename edit?

```sh
uv run termline query --store "$Q" "MATCH (m:Mention)-[:FOR_CHANGE]->(:Change {id:'name-the-batch'})
MATCH (m)-[:DECIDED_BY]->(:Rule {action:'rename'})
MATCH (m)-[:IN]->(p:Passage)-[:IN]->(d:Document)
RETURN DISTINCT d.path AS path, p.line AS line ORDER BY path, line"
```

| path | line |
| --- | --- |
| en/evaluation.md | 5 |
| ko/evaluation.md | 3 |

## Which source passage justifies this Korean rename?

```sh
uv run termline query --store "$K" "MATCH (m:Mention {id:'m-6d2369ba901337a3118c'})-[d:DECIDED_BY]->(r:Rule)
MATCH (m)-[:IN]->(p:Passage)-[link:TRANSLATION_OF]->(s:Passage)-[:USES]->(t:Term)
WHERE d.source_passage=s.id AND d.translated_passage=p.id
RETURN r.id AS rule, link.basis AS alignment, s.line AS source_line, t.text AS term"
```

| rule | alignment | source_line | term |
| --- | --- | --- | --- |
| translated | literal:ClaimRef | 95 | control plane |

## Where does an aligned Korean passage still use a deprecated term?

```sh
uv run termline query --store "$K" "MATCH (m:Mention)-[:HAS_FORM]->(:Term {status:'deprecated'})
MATCH (m)-[:IN]->(p:Passage {lang:'ko'})-[:TRANSLATION_OF]->(:Passage)
MATCH (m)-[:DECIDED_BY]->(r:Rule)
RETURN r.action AS action, count(DISTINCT p) AS passages ORDER BY action"
```

| action | passages |
| --- | --- |
| keep | 227 |
| rename | 10 |
| review | 5 |
| unrelated | 3 |

A passage with several decisions can count in more than one row.

## Which concept is nearest to each pending proposal?

```sh
uv run termline query --store "$Q" "MATCH (p:Proposal {status:'pending'})
OPTIONAL MATCH (p)-[e:SIMILAR_TO]->(c:Concept)
WITH p, c, e ORDER BY e.score DESC, c.id
RETURN p.text AS proposal, head(collect(c.name)) AS nearest, max(e.score) AS score ORDER BY proposal"
```

| proposal | nearest | score |
| --- | --- | --- |
| pause interval | evaluation batch | 0.40876 |

Similarity orders the review queue. The writer's proposal remains pending.
