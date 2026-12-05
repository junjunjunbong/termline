"""Shared inputs, public tool definitions, and recording format for Test 3."""

import csv
import json
import subprocess
import sys
from pathlib import Path

from termline import api

HERE = Path(__file__).resolve().parent
CONDITIONS = ("none", "prompt", "termline")
ROLES = {"methods": "en", "results": "en", "summary": "ko"}
SCORES = ("photo-recall", "field-recall")
BRIEFS = {
    "methods": "Write the Methods paragraph in English. Explain the split, the decision rule and how each fraction is counted.",
    "results": "Write the Results paragraph in English. Give the observed fractions and explain what their denominators mean.",
    "summary": "Write the summary in Korean for the field team. Interpret the fractions in terms of what was photographed and what was caught.",
}
BASE = (
    "You are writing one paragraph of the same crop disease evaluation report as two colleagues. "
    "Use the team's terminology consistently. Give the two recall measures names, distinguish "
    "their units and also say how many alerts were correct if space permits. Use the supplied notes as evidence. "
    "Write three to five short sentences, with no title, preamble or process commentary."
)
WORKFLOW = (
    "Use the shared vocabulary tools. Look up the two scores before drafting. You may batch "
    "independent tool calls. Look up other names as needed. Propose any new technical name "
    "before using it. Prefer the existing term when there is a match. A pending proposal needs "
    "human review. Check the full paragraph in its assigned language. If you revise, check it "
    "again. Finish by returning the exact text of your most recent successful check."
)
CAVEAT = (
    "We wrote the task, vocabulary and field notes. This comparison describes behavior on "
    "this controlled example. Estimating an effect on real projects would require independent tasks."
)
PROJECT_FILES = (
    "termline.toml",
    "docs/export.md",
    "vocab/concepts.csv",
    "vocab/terms.csv",
    "vocab/sources.csv",
    "vocab/rules.csv",
    "vocab/changes.csv",
)


def rows(project, table):
    with (project / "vocab" / f"{table}.csv").open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def vocabulary_prompt(project):
    terms = rows(project, "terms")
    table = ["Concept | Definition | Language | Terms and status"]
    for concept in rows(project, "concepts"):
        for lang in ("en", "ko"):
            names = ", ".join(
                f"{t['text']} ({t['status']})"
                for t in terms
                if t["concept_id"] == concept["id"] and t["lang"] == lang
            )
            table.append(f"{concept['name']} | {concept['definition']} | {lang} | {names}")
    table.append("Keep these export spellings: " + ", ".join(keep_forms(project)))
    return "\n".join(table)


def keep_forms(project):
    # Each authored literal here is plain text with only filename dots escaped.
    return [r["pattern"].replace(r"\.", ".") for r in rows(project, "rules") if r["action"] == "keep"]


def build_store(project, store):
    for command in ("build", "scan"):
        subprocess.run(
            [sys.executable, "-m", "termline", command, "--project", str(project), "--store", str(store)],
            stdout=subprocess.DEVNULL,
            check=True,
        )


def tool(name, description, fields):
    return {
        "name": f"termline_{name}",
        "description": description,
        "input_schema": {
            "type": "object",
            "properties": {field: {"type": "string"} for field in fields},
            "required": list(fields),
            "additionalProperties": False,
        },
    }


# Language and proposal author come from the assigned role, outside model control.
TOOLS = [
    tool(
        "lookup",
        "Look up one phrase. Compare candidate definitions, preferred translations and protected literals.",
        ["text"],
    ),
    tool(
        "propose",
        "File a name and definition in the shared store. Read the existing or pending decision before writing.",
        ["text", "definition"],
    ),
    tool(
        "check",
        "Check the exact final paragraph for terminology issues in this section's assigned language.",
        ["text"],
    ),
]


def execute(store, role, name, arguments):
    schemas = {t["name"]: t["input_schema"] for t in TOOLS}
    if (
        name not in schemas
        or not isinstance(arguments, dict)
        or set(arguments) != set(schemas[name]["required"])
    ):
        raise ValueError("Unknown tool or incorrect argument names")
    if not all(isinstance(v, str) and v.strip() for v in arguments.values()):
        raise ValueError("Tool arguments must be nonempty strings")
    lang = ROLES[role]
    if name == "termline_lookup":
        return api.lookup(store, arguments["text"], lang)
    if name == "termline_propose":
        return api.propose(store, arguments["text"], arguments["definition"], lang, role)
    return api.check(store, arguments["text"], lang)


def write_json(path, value):
    pending = path.with_suffix(".tmp")
    pending.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    pending.replace(path)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def draft_text(response):
    return "\n".join(b["text"] for b in response["content"] if b["type"] == "text")
