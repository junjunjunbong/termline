# Query the store

Run these commands from the repository root after `uv sync --frozen`. Both stores ship with the checkout. The default table and `--format json` print the same rows. The command accepts one read-only SQLite `SELECT`; `termline/schema.sql` describes the tables.

```sh
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
Q=examples/quickstart/snapshot.db
K=stores/k8s-current.db
```

## Which terms name the batch?

```sh
uv run termline query --store "$Q" "SELECT lang, text AS term, status FROM terms WHERE concept_id = 'batch' ORDER BY lang, term"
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
uv run termline query --store "$Q" "SELECT DISTINCT d.path, p.line FROM mention_changes c
JOIN mentions m ON m.id = c.mention_id JOIN rules r ON r.id = m.rule_id
JOIN passages p ON p.id = m.passage_id JOIN documents d ON d.id = p.document_id
WHERE c.change_id = 'name-the-batch' AND r.action = 'rename' ORDER BY d.path, p.line"
```

| path | line |
| --- | --- |
| en/evaluation.md | 5 |
| ko/evaluation.md | 3 |

## Which source passage justifies this Korean rename?

```sh
uv run termline query --store "$K" "SELECT m.rule_id AS rule, link.basis AS alignment, s.line AS source_line, t.text AS term FROM mentions m
JOIN translation_links link ON link.passage_id = m.passage_id AND link.source_passage_id = m.decision_source_passage
JOIN passages s ON s.id = link.source_passage_id
JOIN passage_uses u ON u.passage_id = s.id JOIN terms t ON t.id = u.term_id
WHERE m.id = 'm-6d2369ba901337a3118c'"
```

| rule | alignment | source_line | term |
| --- | --- | --- | --- |
| translated | literal:ClaimRef | 95 | control plane |

## Where does an aligned Korean passage still use a deprecated term?

```sh
uv run termline query --store "$K" "SELECT r.action, count(DISTINCT p.id) AS passages FROM mentions m
JOIN terms t ON t.id = m.form_term_id AND t.status = 'deprecated'
JOIN passages p ON p.id = m.passage_id AND p.lang = 'ko' JOIN translation_links link ON link.passage_id = p.id
JOIN rules r ON r.id = m.rule_id GROUP BY r.action ORDER BY r.action"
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
uv run termline query --store "$Q" "SELECT p.text AS proposal, c.name AS nearest, max(e.score) AS score FROM proposals p
LEFT JOIN proposal_similar e ON e.proposal_id = p.id LEFT JOIN concepts c ON c.id = e.concept_id
WHERE p.status = 'pending' GROUP BY p.id ORDER BY proposal"
```

| proposal | nearest | score |
| --- | --- | --- |
| pause interval | evaluation batch | 0.40876 |

Similarity orders the review queue. The writer's proposal remains pending.
