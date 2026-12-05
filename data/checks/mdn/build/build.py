"""Rebuild the MDN answer tables from Git. Run from the termline repository root."""
import argparse
from collections import Counter, defaultdict
import csv
from functools import cache
from hashlib import sha256
from io import StringIO
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
from alignment import align, lines, pattern

CHECKS = Path("data/checks/mdn")
EVAL = Path("eval/mdn")
RAW = Path("data/raw/mdn")
EN, TR = "content", "translated-content"
EN_FIX = "af967bb052695baa631c004b9b149c6f91920776"
LOCAL_FIXES = (
    ("ja", "03bd1c94651bb163afe2f773e38c1cb3fdae661b"),
    ("zh-cn", "51cf7fa346b0052dd759ad8360078df9cd8a9969"),
    ("ja", "b241e0192edcc92b0a6ab595bcb507ce1439d49f"),
    ("zh-cn", "bd0dab5099cb79e8b859108d4be308074938f8cc"),
    ("ja", "59426724da3bd7c0b62a2013f9724d053149c5f6"),
)
EN_TIP = "0195a47bc7dc44f9652678214b53f91ed2725b17"
TR_VOCAB = "9898df11a3a07140eb00c880495c13db10eb80b7"
W3C = "https://github.com/w3c/webappsec-permissions-policy"
W3C_OLD = "0a9f4955eb1aa13a1fc8fab8598982a253236d36"
W3C_NEW = "14898d1f7029fc3776413244f0852f2541fa8305"
LICENSE = "CC BY-SA 2.5 or later"
W3C_LICENSE = "W3C Software and Document License (2015)"
FETCH_DATE = "2026-12-06"  # Date of acquisition in Asia/Seoul.
ROOT_URL = "https://github.com/mdn/"
FIELDS = {
    "english_renames": "sha parent parent_path before_line use old_form",
    "english_retained": "sha parent_path parent_line parent_col form eligible reason",
    "local_fixes": "eval_rev eval_path eval_line lang use en_rev fix_commit old_form new_form",
    "revisions": "kind lang rev en_rev path",
    "concepts": "id name definition status",
    "changes": "id from_concept to_term decided_by date note",
    "terms": "concept_id lang text status note source_id",
    "rules": "id action kind pattern concept_id rationale source_id referent_id",
    "sources": "id url rev license",
}


def git(repo, *args):
    return subprocess.check_output(["git", "-C", RAW / repo, *args]).decode()


@cache
def parent(repo, rev):
    return git(repo, "rev-parse", rev + "^1").strip()


@cache
def timestamp(repo, rev):
    return int(git(repo, "show", "-s", "--format=%ct", rev))


def timeline(repo, tip):
    # Explicit ordering also covers clock skew. Use the nearer-to-tip commit on ties.
    return [(int(t), h) for t, h in (line.split() for line in
            git(repo, "rev-list", "--first-parent", "--timestamp", tip).splitlines())]


def asof(history, cutoff):
    return max((pair for pair in history if pair[0] <= cutoff), key=lambda pair: pair[0])[1]


def blob(repo, rev, path):
    return git(repo, "show", f"{rev}:{path}")


def changed(repo, rev, locale):
    names = git(repo, "diff-tree", "-r", "--no-renames", "--name-status", parent(repo, rev), rev,
                "--", f"files/{locale}").splitlines()
    return {p: s for s, p in (line.split("\t") for line in names)}


def page_pairs(repo, rev, locale):
    changes = changed(repo, rev, locale)
    redirects = {}
    index = f"files/{locale}/_redirects.txt"
    if index in changes:
        for line in blob(repo, rev, index).splitlines():
            parts = line.lower().split()
            prefix = f"/{locale}/docs/"
            if len(parts) != 2 or not all(p.startswith(prefix) for p in parts):
                continue
            old, new = (f"files/{locale}/{p[len(prefix):]}/index.md" for p in parts)
            redirects[old] = new
    for path, status in sorted(changes.items()):
        if not path.endswith(".md") or status == "A":
            continue
        if "/conflicting/" in path or "/orphaned/" in path:
            continue
        if status == "M":
            yield path, path
        elif status == "D":
            target = path.replace("feature-policy", "permissions-policy").replace("feature_policy", "permissions_policy")
            if redirects.get(path) == target and changes.get(target) == "A":
                yield path, target


def csv_bytes(header, rows, sep=","):
    result = StringIO(newline="")
    writer = csv.writer(result, delimiter=sep, lineterminator="\n")
    writer.writerow(header.split())
    writer.writerows(rows)
    return result.getvalue().encode()


def url(repo, rev, path=""):
    return f"{ROOT_URL}{repo}/" + (f"blob/{rev}/{path}" if path else f"tree/{rev}")


def extract():
    en_history = timeline(EN, EN_TIP)
    tables = defaultdict(list)
    docs, provenance, fix_counts = set(), set(), {}
    for lang, rev in (("en", EN_FIX), *LOCAL_FIXES):
        repo = EN if lang == "en" else TR
        locale = "en-us" if lang == "en" else lang
        base = parent(repo, rev)
        en_rev = base if repo == EN else asof(en_history, timestamp(repo, base))
        fix_counts[lang, rev] = Counter()
        for old, new in page_pairs(repo, rev, locale):
            provenance.add((repo, base, old, rev, new))
            text = blob(repo, base, old)
            if not pattern(lang).search(text):
                continue
            before, after = lines(text, lang), lines(blob(repo, rev, new), lang)
            events = align(before, after)
            by_line, retained = defaultdict(list), []
            for n, token, child_line, dest in events:
                if dest is not None and not dest.old:
                    use = "published" if token.use == dest.use == "published" else "literal_change"
                    by_line[n].append((use, token, dest))
                elif repo == EN:
                    kept = dest is not None and token.form == dest.form
                    reason = (f"Exact token at child {child_line}:{dest.col}" if kept
                              else "No matching child position under the alignment rule")
                    retained.append((rev, old, n, token.col, token.form, int(kept), reason))
            if not by_line:
                continue
            docs.add(("english" if repo == EN else "translation", lang, base, en_rev, old))
            if repo == EN:
                tables["english_retained"].extend(retained)
            for n, replacements in sorted(by_line.items()):
                use, t, d = min(replacements, key=lambda item: (item[0] != "published", item[1].col))
                fix_counts[lang, rev][use] += 1
                if repo == EN:
                    tables["english_renames"].append((rev, base, old, n, use, t.form))
                else:
                    tables["local_fixes"].append((base, old, n, lang, use, en_rev, rev, t.form, d.form))
    tables["revisions"] = sorted(docs)
    return tables, provenance, fix_counts


def vocabulary():
    base = parent(EN, EN_FIX)
    tr_history = timeline(TR, LOCAL_FIXES[-1][1])
    assert asof(tr_history, timestamp(EN, base)) == TR_VOCAB
    sources = [
        ("old-title", f"{W3C}/blob/{W3C_OLD}/index.bs#L2", W3C_OLD, W3C_LICENSE),
        ("adoption", f"{W3C}/blob/{W3C_NEW}/index.bs#L2", W3C_NEW, W3C_LICENSE),
    ]
    terms = []
    for lang in ("en", "ja", "zh-cn"):
        repo, rev = (EN, base) if lang == "en" else (TR, TR_VOCAB)
        locale = "en-us" if lang == "en" else lang
        glossary = f"files/{locale}/glossary"
        guides = f"docs/{locale}"
        candidates = git(repo, "ls-tree", "-r", "--name-only", rev, "--", glossary, guides).splitlines()
        # Check the full glossary for the mechanism and the guide for any entry.
        # Historical incidental references to the legacy header have a known location.
        matches = git_grep(repo, rev, glossary, guides)
        expected = {"en": 27, "ja": 23, "zh-cn": 22}[lang]
        assert len(matches) == 1 and f"{glossary}/forbidden_header_name/index.md:{expected}:" in matches[0]
        assert "Feature-Policy" in matches[0]
        sources.append((lang + "-glossary", f"{ROOT_URL}{repo}/tree/{rev}/{glossary}", rev, LICENSE))
        if lang == "zh-cn":
            guide = "docs/zh-cn/translation-guide.md"
            assert guide in candidates
            sources.append(("zh-cn-guide", url(repo, rev, guide), rev, LICENSE))
        if lang == "ja":
            assert not any(path.startswith(guides + "/") for path in candidates)
        terms.append(("policy", lang, "Feature Policy", "deprecated", "Decision from-term, index.bs line 2.", "old-title"))
    return {
        "concepts": [("policy", "Permissions Policy", "The mechanism that controls which web features a document may use.", "active")],
        "changes": [("Feature Policy=Permissions Policy", "policy", "Permissions Policy", "W3C Web Application Security Working Group",
                     "2020-05-26", "Specification title adopted on merge. See adoption, index.bs line 2.")],
        "terms": terms, "sources": sources, "rules": [],
    }


def git_grep(repo, rev, *paths):
    expr = "feature[ _-]?policy|permissions?[ _-]?policy"
    proc = subprocess.run(["git", "-C", RAW / repo, "grep", "-inE", expr, rev, "--", *paths],
                          stdout=subprocess.PIPE, check=False)
    if proc.returncode not in (0, 1):
        raise RuntimeError("Git glossary search failed")
    return proc.stdout.decode().splitlines()


def summary(tables, fix_counts):
    by_file = defaultdict(Counter)
    by_lang = defaultdict(Counter)
    for _, base, path, _, use, _ in tables["english_renames"]:
        by_file["en", base, path][use] += 1
        by_lang["en"][use] += 1
    for rev, path, _, _, _, eligible, _ in tables["english_retained"]:
        key = "retained" if eligible else "excluded"
        by_file["en", parent(EN, rev), path][key] += 1
        by_lang["en"][key] += 1
    for base, path, _, lang, use, *_ in tables["local_fixes"]:
        by_file[lang, base, path][use] += 1
        by_lang[lang][use] += 1
    body = [
        "# MDN answer key", "",
        "English rows describe contributor edits. Japanese and Simplified Chinese rows describe "
        "edits to pages in those locale trees. A translated page can contain an English label.", "",
        "| Language | Published lines | Literal lines | Other lines | Eligible retained tokens | Excluded tokens | Distinct paths | Revision and path pairs |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for lang in ("en", "ja", "zh-cn"):
        c = by_lang[lang]
        selected = [(rev, path) for _, loc, rev, _, path in tables["revisions"] if lang == loc]
        retention = f"{c['retained']} | {c['excluded']}" if lang == "en" else "— | —"
        body.append(f"| {lang} | {c['published']} | {c['literal_change']} | {c['other']} | {retention} | "
                    f"{len({path for _, path in selected})} | {len(selected)} |")
    body += ["", f"Test 1 has {by_lang['ja']['published'] + by_lang['zh-cn']['published']} published translation lines. "
             f"Test 2 has {by_lang['en']['published']} published English lines and "
             f"{by_lang['en']['retained']} eligible positions. Repeated positions on one line count separately "
             "for retention. All selected parent documents exist.", "",
             "## Landed edits", "",
             "| Language | Commit | Published | Literal |", "|---|---|---:|---:|"]
    for (lang, rev), counts in fix_counts.items():
        repo = EN if lang == "en" else TR
        body.append(f"| {lang} | [{rev[:12]}]({ROOT_URL}{repo}/commit/{rev}) | "
                    f"{counts['published']} | {counts['literal_change']} |")
    body += ["", "The Chinese accelerometer page was added without a parent page. Its landed edit supplies "
             "no historical fix coordinate. The Japanese migration sync changed machine-readable paths. "
             "The Japanese adoption also changed an English page title in the Japanese tree.", "",
             "## Vocabulary and observed forms", "",
             "All three languages receive the registered from-term from the old W3C title. "
             "The pre-migration glossaries mention the legacy header in the forbidden-header lists "
             "at English line 27, Japanese line 23 and Chinese line 22. None defines either name as a "
             "headword. The Chinese translation guide has no entry. The Japanese docs guide directory "
             "did not exist at the vocabulary revision. The adopted English title is recorded in the decision. "
             "All three languages lack a glossary-sourced successor.", "",
             "Japanese contributors replaced 機能ポリシー with 権限ポリシー. The Chinese edits show "
             "功能策略 and an English phrase in Chinese prose replaced with 权限策略. A bilingual parenthesis "
             "uses the singular English gloss permission policy in the child. These forms are evidence for "
             "the key only. 許可ポリシー occurs in new Japanese writing and supplies no separate term entry.", "",
             "## Counts by document", "",
             "Each link opens the complete parent page. The dates for selecting the English sources are "
             "Git committer times. The revision list records the exact English snapshots.", "",
             "| Language | Parent page | Published | Literal | Other | Eligible | Excluded |",
             "|---|---|---:|---:|---:|---:|---:|"]
    for (lang, base, path), c in sorted(by_file.items()):
        repo = EN if lang == "en" else TR
        body.append(f"| {lang} | [{path} at {base[:8]}]({url(repo, base, path)}) | {c['published']} | "
                    f"{c['literal_change']} | {c['other']} | {c['retained']} | {c['excluded']} |")
    body += ["", "## Reproduction", "",
             "From the repository root, run the following with the MDN partial clones in place.", "",
             "```sh", "uv run --no-project python data/checks/mdn/build/build.py --check", "```", "",
             "The command regenerates the tables in memory, checks their bytes and prints matching "
             "SHA-256 digests. Omit the flag to write the tables, summary and manifest. The manifest "
             "also covers the source code, notice and protocol. Its own digest is printed separately.", ""]
    return "\n".join(body).encode()


def manifest(outputs, tables, provenance):
    sources = set()

    def source(address, revision, license=LICENSE):
        sources.add(("source", "", address, revision, license, FETCH_DATE, ""))

    for _, address, rev, license in tables["sources"]:
        source(address, rev, license)
    for repo, base, old, rev, new in provenance:
        source(url(repo, base, old), base)
        source(url(repo, rev, new), rev)
    for lang, rev in (("en", EN_FIX), *LOCAL_FIXES):
        repo = EN if lang == "en" else TR
        for pin in (rev, parent(repo, rev)):
            source(url(repo, pin), pin)
        locale = "en-us" if lang == "en" else lang
        redirects = f"files/{locale}/_redirects.txt"
        if redirects in changed(repo, rev, locale):
            source(url(repo, rev, redirects), rev)
    for _, _, _, rev, _ in tables["revisions"]:
        source(url(EN, rev), rev)
    source(url(EN, EN_TIP), EN_TIP)
    source(url(TR, TR_VOCAB), TR_VOCAB)
    base = parent(EN, EN_FIX)
    source(url(EN, base, "files/en-us/mdn/writing_guidelines/attrib_copyright_license/index.md#L20"), base)
    source(url(EN, base, "LICENSE.md"), base)
    source(f"{W3C}/blob/{W3C_NEW}/LICENSE.md", W3C_NEW, W3C_LICENSE)
    source(f"{W3C}/issues/359", W3C_NEW, "Decision reference")
    source(f"{W3C}/pull/379", W3C_NEW, W3C_LICENSE)
    for (lang, rev), pr in zip((("en", EN_FIX), *LOCAL_FIXES), (22439, 10614, 10626, 14767, 22049, 26850)):
        repo = EN if lang == "en" else TR
        source(f"{ROOT_URL}{repo}/pull/{pr}", rev, "Change reference")
    rows = sorted(sources)
    for path, data in sorted(outputs.items()):
        license = LICENSE if path.suffix != ".py" else "Apache-2.0 code, MDN forms under " + LICENSE
        rows.append(("derived", str(path), "", "", license, FETCH_DATE, sha256(data).hexdigest()))
    return csv_bytes("kind path url revision license fetch_date sha256", rows, "\t")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare regenerated bytes without writing")
    args = parser.parse_args()
    vocab = vocabulary()
    tables, provenance, counts = extract()
    tables.update(vocab)
    outputs = {}
    for name, fields in FIELDS.items():
        folder = EVAL / "vocab" if name in vocab else EVAL if name == "revisions" else CHECKS
        outputs[folder / (name + ".csv")] = csv_bytes(fields, tables[name])
    outputs[CHECKS / "SUMMARY.md"] = summary(tables, counts)
    generated = set(outputs)
    for path in (CHECKS / "NOTICE.md", EVAL / "PROTOCOL.md", *(CHECKS / "build").glob("*.py")):
        outputs[path] = path.read_bytes()
    receipt = CHECKS / "manifest.tsv"
    outputs[receipt] = manifest(outputs, tables, provenance)
    generated.add(receipt)
    for path, data in sorted(outputs.items()):
        if args.check:
            if path.read_bytes() != data:
                raise SystemExit(f"Byte mismatch: {path}")
            print(sha256(data).hexdigest(), path, sep="  ")
        elif path in generated:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)


if __name__ == "__main__":
    main()
