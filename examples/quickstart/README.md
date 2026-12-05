# A bilingual evaluation handbook

The evaluation team has renamed *test batch* to *evaluation batch* and *시험 묶음* to *평가 묶음*. The external fixture still has its old name. The pilot owner needs to review one passage.

Run these commands from the repository root. `init` fills in missing project files and preserves the supplied term tables.

```sh
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
Q=examples/quickstart
uv run termline init --project "$Q"
uv run termline build --project "$Q"
uv run termline scan --project "$Q"
uv run termline lookup --project "$Q" 'score guide' --lang en
uv run termline propose --project "$Q" 'scoring guide' --definition 'Instructions for assigning scores' --lang en --proposed-by guide-editor
uv run termline propose --project "$Q" 'pause interval' --definition 'Time between evaluation runs.' --lang en --proposed-by writer
uv run termline check --project "$Q" "$Q/drafts/clean.md" --lang en
uv run termline check --project "$Q" "$Q/drafts/drift.md" --lang en
uv run termline plan --project "$Q" --change name-the-batch
uv run termline why --project "$Q" m-df3a3c59c732cb4acbc1
uv run termline apply --project "$Q" --change name-the-batch
uv run termline export --project "$Q" --out web/data/quickstart.json.gz
```

The first proposal finds the existing guide. The second enters the review queue. The clean draft passes. The other draft uses an allowed synonym, a deprecated term, an undefined abbreviation and a coined name. The Korean explanation links a mention of 시험 묶음 to the English paragraph that already uses *evaluation batch*.

The apply command above previews the patch and lists the pilot passage for review. To try the edit on a copy, use the following commands. Read the changed Korean file alongside its English counterpart.

```sh
mkdir -p .cache
copy=$(mktemp -d .cache/handbook.XXXXXX)
cp -R "$Q/docs/." "$copy"
uv run termline apply --project "$Q" --change name-the-batch --root "$copy" --lang ko --write
cat "$copy/ko/evaluation.md"
```

A person can accept the queued proposal with `uv run termline approve --project "$Q" proposal-e4bb31a8ef6c60100f9b`. To attach a proposal as an alias for an existing concept, include `--concept-id ID`.
