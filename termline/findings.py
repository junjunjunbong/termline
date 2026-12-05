"""File attested glossary findings and compile the person's decisions into vocabulary rows."""
import json
import os
import re
from collections import Counter, defaultdict
from bisect import bisect_right
from datetime import date
from pathlib import Path

from .decisions import vocabulary_edit
from .graph import connect, uid
from .ingest import eligible
from .markdown import blocks
from .project import HEADERS, explicit_changes
from .passages import Sentences
from .resolve import FLAGS, spelling
from .similarity import normalize

AUTHOR = "termline:start"


def packed(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def word(value):
    if not isinstance(value, str) or not value.strip() or any(c in value for c in "\r\n\0"):
        raise ValueError("Supply nonempty, single-line wording.")
    return value.strip()


def form(value):
    if not isinstance(value, dict) or not {"lang", "text"}.issubset(value):
        raise ValueError("A spelling needs text and language.")
    return {"lang": word(value["lang"]).lower(), "text": word(value["text"])}


def documents(project, db, *, existing_only=False):
    result = {}
    for row in db.execute("MATCH (d:Document) RETURN d.project_path AS path, d.lang AS lang ORDER BY path"):
        path = row["path"]
        if path and Path(path).suffix.lower() in (".md", ".markdown"):
            try:
                body = (project.root / path).read_bytes().decode()
            except FileNotFoundError:
                if existing_only:
                    continue
                raise
            result[path] = (row["lang"], body)
    return result


class SpellingExamples:
    def __init__(self, docs):
        self.passages = [(path, lang, block) for path, (lang, body) in docs.items()
                         for block in blocks(path, body)]
        self.sentences = {path: Sentences(body) for path, (_, body) in docs.items()}

    def count(self, form):
        matcher = re.compile(spelling(form["text"], form["lang"]), FLAGS)
        counts, examples = Counter(), []
        for path, lang, block in self.passages:
            for hit in matcher.finditer(block.text):
                counts[lang] += 1
                if len(examples) < 3:
                    sentences = self.sentences[path]
                    offset = sentences.lines[block.line - 1] + hit.start()
                    sentence = sentences.location(path, lang, offset, hit[0])["sentence"]
                    example = dict(file=path, line=bisect_right(sentences.lines, offset), sentence=sentence)
                    if example not in examples:
                        examples.append(example)
        return {**form, "count": sum(counts.values()), "counts": dict(counts), "examples": examples}


def scope(project, docs):
    languages = Counter(lang for lang, _ in docs.values())
    skipped = Counter()
    configs = [(project.root / c["root"], c) for c in project.config.get("corpus", [])]
    # Inventory names only. Exclude project machinery and the same dependency/cache
    # directories as the scanner. Never open a skipped file to classify it.
    ignore = {".git", ".cache", ".hf", ".uv-cache", ".venv", "__pycache__", "node_modules"}
    for base, dirs, names in os.walk(project.root):
        base = Path(base)
        dirs[:] = [d for d in dirs if d not in ignore and base/d != project.vocab and not (base/d).is_symlink()]
        for name in names:
            path = base / name
            if (path.relative_to(project.root).as_posix() in docs or path == project.store or path.is_symlink()
                    or name.startswith(".") or path == project.root / "termline.toml" or not path.is_file()):
                continue
            if path.suffix.lower() not in (".md", ".markdown"):
                skipped["not Markdown"] += 1
                continue
            matched = False
            for root, config in configs:
                if not path.is_relative_to(root):
                    continue
                rel = path.relative_to(root).as_posix()
                if config.get("langs") and not any(rel.startswith(p.rstrip("/")+"/") for p in config["langs"]):
                    continue
                reason = ("excluded by the file patterns" if not eligible(rel, config.get("include", ["**/*.md"]))
                          else "absent from the scanned documents")
                skipped[reason] += 1
                matched = True
                break
            if not matched:
                skipped["outside the configured folders"] += 1
    return dict(documents=len(docs), languages=dict(sorted(languages.items())), skipped=dict(sorted(skipped.items())))


def validated(entries, docs, filed, known):
    if not isinstance(entries, list):
        raise ValueError("Supply a JSON array of findings.")
    examples = SpellingExamples(docs)
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Each finding must be an object.")
        kind = entry.get("kind")
        required = {"variants":{"kind","definition","forms"}, "meanings":{"kind","lang","text","meanings"},
                    "new":{"kind","lang","text","definition"}}
        if not isinstance(kind, str) or kind not in required or set(entry) != required[kind]:
            raise ValueError("A finding must use the documented fields for variants, meanings or new terms.")
        meanings = []
        definition = "" if kind == "meanings" else word(entry.get("definition"))
        if kind == "variants":
            if not isinstance(entry["forms"], list) or any(not isinstance(f, dict) or set(f) != {"lang","text"} for f in entry["forms"]):
                raise ValueError("Supply the language and text of each attested spelling.")
            forms = [form(f) for f in entry["forms"]]
            if len({(f["lang"], normalize(f["text"])) for f in forms}) != len(forms) or len(forms) < 2:
                raise ValueError("A variants group needs distinct attested spellings.")
            forms.sort(key=lambda f: (f["lang"], normalize(f["text"])))
        elif kind in ("new", "meanings"):
            forms = [form(entry)]
        else:
            raise ValueError("Unknown finding kind.")
        identity = [kind, *(f["lang"] + "/" + normalize(f["text"]) for f in forms)]
        group_id = uid("finding", *identity)
        first = forms[0]
        if group_id in filed or (kind == "new" and (first["lang"], normalize(first["text"])) in known):
            continue
        forms = [examples.count(f) for f in forms]
        for f in forms:
            if not f["count"]:
                raise ValueError("Spelling absent from the corpus: " + f["text"])
        if kind == "meanings":
            matcher = re.compile(spelling(first["text"], first["lang"]), FLAGS)
            if not isinstance(entry["meanings"], list) or len(entry["meanings"]) != 2:
                raise ValueError("Supply two meanings with examples.")
            for example in entry["meanings"]:
                if not isinstance(example, dict) or set(example) != {"file","line","definition"}:
                    raise ValueError("Each meaning needs a definition, file and line.")
                path, line = example["file"], example["line"]
                if path not in docs or type(line) is not int or not 1 <= line <= len(docs[path][1].splitlines()):
                    raise ValueError("Meaning examples need a corpus file and a valid line.")
                sentence = docs[path][1].splitlines()[line-1]
                hit = matcher.search(sentence)
                if not hit:
                    raise ValueError("The cited line does not contain the shared name.")
                text = Sentences(docs[path][1])
                sentence = text.location(path, first["lang"], text.lines[line-1]+hit.start(), hit[0])["sentence"]
                meanings.append(dict(definition=word(example["definition"]), file=path, line=line, sentence=sentence))
            if len(meanings) != 2 or len({m["definition"] for m in meanings}) != 2:
                raise ValueError("Supply two distinct meanings and their examples.")
        yield dict(id=group_id, kind=kind, text=first["text"], lang=first["lang"],
                   definition=definition, forms=packed(forms), meanings=packed(meanings),
                   status="pending", decision="", date="")


def submit(project, entries):
    with vocabulary_edit(project) as save:
        terms = {(t["lang"], normalize(t["text"])): t for t in project.read("terms")}
        groups = {r["id"]: r for r in project.read("findings")}
        proposals = project.read("proposals")
        known = {(r["lang"], normalize(r["text"])) for r in proposals}
        with connect(project.store) as db:
            candidates = list(validated(entries, documents(project, db), groups, known | terms.keys()))
        grouped = {(f["lang"], normalize(f["text"])) for r in candidates if r["kind"] != "new"
                   for f in json.loads(r["forms"])}
        if any((r["lang"], normalize(r["text"])) in grouped for r in candidates if r["kind"] == "new"):
            raise ValueError("A grouped spelling cannot also be submitted as a conflict-free new term.")
        added = []
        for row in candidates:
            k = row["lang"], normalize(row["text"])
            if row["kind"] == "new":
                if k in known or k in terms:
                    continue
                proposal = dict.fromkeys(HEADERS["proposals"].split(","), "")
                pid = uid("proposal", k[1], row["definition"], k[0], AUTHOR)
                proposal.update(id=pid, text=row["text"], lang=k[0], definition=row["definition"],
                                proposed_by=AUTHOR, date=date.today().isoformat(), status="pending")
                known.add(k)
                proposals.append(proposal)
                added.append(pid)
            elif row["id"] not in groups:
                if row["kind"] == "variants":
                    matches = [terms.get((f["lang"], normalize(f["text"]))) for f in json.loads(row["forms"])]
                    if all(matches) and len({t["concept_id"] for t in matches}) == 1 and all(
                            t["status"] in ("preferred", "deprecated") for t in matches):
                        continue
                groups[row["id"]] = row
                added.append(row["id"])
        if proposals != project.read("proposals"):
            save("proposals", proposals)
        if list(groups.values()) != project.read("findings"):
            save("findings", groups.values())
    return added


def cards(project):
    return [{**r, "forms": json.loads(r["forms"]), "meanings": json.loads(r["meanings"])}
            for r in project.read("findings") if r["status"] == "pending"]


def validate_choice(item, choice, values):
    values = values or {}
    if not isinstance(values, dict):
        raise ValueError("The finding decision needs a values object.")
    if item["kind"] == "variants" and choice == "Standards":
        langs = {f["lang"] for f in item["forms"]}
        if set(values) == langs:
            return {lang: word(values[lang]) for lang in sorted(langs)}
    if item["kind"] == "meanings":
        if choice == "One":
            selected = {"definition": word(values.get("definition"))}
            if values.get("edit_approved_definition") is True:
                selected["edit_approved_definition"] = True
            return selected
        if choice == "Split" and isinstance(values.get("names"), list):
            names = [word(n) for n in values.get("names", [])]
            if len(names) == 2 and len({normalize(n) for n in [*names, item["text"]]}) == 3:
                return {"names": names}
    raise ValueError("Choose a standard in every language, one definition, or two distinct new names.")


def decide(project, item, choice, values, decided_by):
    values = validate_choice(item, choice, values)
    with vocabulary_edit(project) as save:
        rows = project.read("findings")
        row = next((r for r in rows if r["id"] == item["id"] and r["status"] == "pending"), None)
        if not row:
            raise ValueError("This finding has already been decided.")
        terms, concepts, changes = (project.read(k) for k in ("terms", "concepts", "changes"))
        owners = defaultdict(set)
        for t in terms:
            owners[t["lang"], normalize(t["text"])].add(t["concept_id"])

        def concept(names, definition, existing=None):
            ids = {cid for lang, name in names.items() for cid in owners[lang, normalize(name)]}
            if existing:
                ids.add(existing)
            if len(ids) > 1:
                raise ValueError("These spellings already belong to different concepts.")
            name = next(iter(names.values()))
            cid = next(iter(ids), uid("c", next(iter(names)), normalize(name)))
            c = next((c for c in concepts if c["id"] == cid), None)
            if c is None:
                concepts.append(dict(id=cid, name=names.get("en", name), definition=definition, status="active"))
            return cid

        def term(cid, lang, name, status):
            t = next((t for t in terms if t["concept_id"] == cid and t["lang"] == lang and
                      normalize(t["text"]) == normalize(name)), None)
            if t:
                t["status"] = status
            else:
                terms.append(dict(concept_id=cid, lang=lang, text=name, status=status, note="", source_id=""))

        forms = item["forms"]
        existing = {cid for f in forms for cid in owners[f["lang"], normalize(f["text"])]}
        if len(existing) > 1:
            raise ValueError("The spellings belong to multiple registered concepts.")
        old = next(iter(existing), None)
        if old:
            changes = explicit_changes(project, old, terms, changes)
        lang = item["lang"]
        if choice == "Standards":
            cid = concept(values, item["definition"], old)
            if not old:
                changes = explicit_changes(project, cid, terms, changes)
            spellings = {(t["lang"], normalize(t["text"])): t["text"] for t in terms if t["concept_id"] == cid}
            values = {lang: spellings.get((lang, normalize(name)), name) for lang, name in values.items()}
            former = [(f["lang"], f["text"]) for f in forms]
            former.extend((t["lang"], t["text"]) for t in terms if t["concept_id"] == cid and
                          t["status"] == "preferred" and t["lang"] in values)
            for language, name in dict.fromkeys(former):
                preferred = values[language]
                name = spellings.get((language, normalize(name)), name)
                if normalize(name) != normalize(preferred):
                    term(cid, language, name, "deprecated")
                    change_id = uid("change", cid, language, normalize(name), normalize(preferred))
                    if not any(c["id"] == change_id for c in changes):
                        changes.append(dict(id=change_id, from_concept=cid, from_term=name, lang=language,
                                            to_term=preferred, decided_by=decided_by, date=date.today().isoformat(),
                                            note=item["id"]))
            for language, preferred in values.items():
                term(cid, language, preferred, "preferred")
        elif choice == "One":
            cid = concept({lang: item["text"]}, values["definition"], old)
            existing_concept = next(c for c in concepts if c["id"] == cid)
            if values.get("edit_approved_definition"):
                existing_concept["definition"] = values["definition"]
            else:
                values["definition"] = existing_concept["definition"]
            status = "allowed" if any(t["concept_id"] == cid and t["lang"] == lang and t["status"] == "preferred"
                                      and normalize(t["text"]) != normalize(item["text"]) for t in terms) else "preferred"
            term(cid, lang, item["text"], status)
        else:
            ids = []
            names = values["names"]
            registered = [owners[lang, normalize(name)] for name in names]
            for cid in set().union(*registered) - {old}:
                changes = explicit_changes(project, cid, terms, changes)
            reuse = None
            if old and not any(old in matches for matches in registered):
                reuse = next((i for i, matches in enumerate(registered) if not matches), None)
                if reuse is None:
                    raise ValueError("One split name must identify the original concept or be a new name for it.")
            for i, name in enumerate(names):
                cid = concept({lang: name}, item["meanings"][i]["definition"], old if i == reuse else None)
                if cid in ids:
                    raise ValueError("The two names already belong to the same concept.")
                # An existing alias identifies its concept. Keep its established standard.
                has_standard = any(t["concept_id"] == cid and t["lang"] == lang and t["status"] == "preferred"
                                   and normalize(t["text"]) != normalize(item["text"]) for t in terms)
                if has_standard and not registered[i]:
                    raise ValueError("Use the existing concept's standard name for this meaning.")
                if not has_standard:
                    term(cid, lang, name, "preferred")
                term(cid, lang, item["text"], "deprecated")
                ids.append(cid)
            values["concept_ids"] = ids
        row.update(status="approved", decision=packed({"choice": choice, **values}), date=date.today().isoformat(),
                   decided_by=decided_by)
        for table, data in (("terms", terms), ("concepts", concepts), ("changes", changes), ("findings", rows)):
            if project.read(table) != data:
                save(table, data)
    return row
