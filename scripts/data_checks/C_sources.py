"""Download the public benchmark inputs and verify their per-file SHA-256 manifest."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import time

RAW = Path("data/raw")
LOCK = Path("data/checks/C/sources.json")
DATE = "2026-12-04"
KUEST = "1f944c69a0262cac7f3e4747fe55ec17979f99b6"
W23 = "2e913e4cd5dbcf495fe97d2455e7130b374ea5c6"
W25 = "b8aedb75b0cb37e4533ead83607367b9fb44588c"
RES = "101d0edc6fc05913d7f4ba3c1ab56f25ddb525fe"
HF = "https://huggingface.co/"
GH = "https://github.com/"
ACL = "https://aclanthology.org/"
W25_FILES = [
    "LICENSE.txt", "README.md",
    "ranking/metric_track1/evaluate_track1.py",
    "ranking/metric_track1/evaluate_track1_utils.py",
    "ranking/metric_track1/track1_score_dict.json",
    "ranking/metric_track2/evaluate_track2.py",
    "ranking/metric_track2/evaluate_track2_utils.py",
    *(f"ranking/references/track1/full_data.en{x}.jsonl" for x in ("de", "es", "ru")),
    *(f"ranking/references/track2/full_data_{year}.jsonl" for year in range(2015, 2025)),
]


def fetched(folder, name, url, rev, license_note, files):
    return dict(folder=folder, name=name, url=url, revision=rev, license=license_note, files=files)


def hub(folder, name, path, rev, license_note, files):
    url = HF + path
    return fetched(folder, name, url, rev, license_note,
                   {f: f"{url}/resolve/{rev}/{f}" for f in files})


def repo(folder, name, path, rev, license_note, files):
    return dict(folder=folder, name=name, url=GH + path, revision=rev,
                license=license_note, paths=files)


def page(folder, name, url, filename, license_note):
    return fetched(folder, name, url, DATE, license_note, {filename: url})


def catalog():
    acl_license = "ACL Anthology footer, CC BY 4.0 for this publication"
    sources = [
        hub("KUEST", "KUEST release", "datasets/JudyChoi/KUEST", KUEST,
            "README.md and companion licenses/DATASET-LICENSE.md, mixed per record",
            ["README.md", "KUEST.jsonl"]),
        fetched("KUEST", "KUEST file list", HF + "datasets/JudyChoi/KUEST", KUEST,
                "Hub file metadata, see README.md for data terms",
                {"tree.json": HF + f"api/datasets/JudyChoi/KUEST/tree/{KUEST}"}),
        page("KUEST", "KUEST split listing", "https://datasets-server.huggingface.co/splits?dataset=JudyChoi%2FKUEST",
             "splits.json", "Hub viewer metadata, see README.md for data terms"),
        repo("KUEST/repo", "KUEST companion", "Pseudo-Lab/KUEST",
             "f7647c2b8dfdb9af9bf4c4f3c6ea9380981984e1",
             "licenses/DATASET-LICENSE.md and both license texts",
             ["README_en.md", "licenses/DATASET-LICENSE.md", "licenses/CC-BY-SA-3.0.txt",
              "licenses/GPL-2.0.txt"]),
        fetched("KUEST", "KUEST paper", ACL + "2026.wmt-main.86/", DATE, acl_license,
                {"paper.pdf": ACL + "2026.wmt-main.86.pdf", "paper.html": ACL + "2026.wmt-main.86/"}),
        hub("WMT23", "WMT23 release", "datasets/zouhar/wmt-terminology-2023", W23,
            "README.md has only the generic cc tag, with source-specific terms",
            ["README.md", "test.json"]),
        fetched("WMT23", "WMT23 file list", HF + "datasets/zouhar/wmt-terminology-2023", W23,
                "Hub file metadata, see README.md for data terms",
                {"tree.json": HF + f"api/datasets/zouhar/wmt-terminology-2023/tree/{W23}"}),
        repo("WMT23/repo", "WMT23 companion", "wmt-conference/wmt23-terminology-data",
             "c8c082ba540deed476476ad0d304300e40b2de0b",
             "README.md lists component sources, no top-level license file", ["README.md"]),
        page("WMT23", "WMT23 paper", ACL + "2023.wmt-1.54.pdf", "paper.pdf", acl_license),
        fetched("WMT23", "WMT23 correction", "https://wmt-conference.github.io/wmt23-terminology-website/",
                DATE, "No explicit license in the task notice",
                {"task.html": "https://wmt-conference.github.io/wmt23-terminology-website/",
                 "stats.txt": "https://wmt-conference.github.io/wmt23-terminology-website/stats_description.txt"}),
        page("WMT23", "WMT23 scorer", "https://drive.usercontent.google.com/download?id=1b_M4tHnJxYT1JHZakjq44YJJIVsOP38h&export=download&confirm=t",
             "scoring.ipynb", "No license stated in notebook, linked by WMT25 task FAQ"),
        page("WMT23", "UFAL abstracts", "https://lindat.mff.cuni.cz/repository/xmlui/handle/11234/1-4922",
             "ufal.html", "Record links CC BY 4.0 for this component"),
        dict(folder="WMT23", name="MuchMore project page", url="https://muchmore.dfki.de/resources1.htm",
             revision=DATE, license="No corpus license stated in the Exa extraction",
             snapshot="muchmore-exa.txt"),
        fetched("WMT23", "BWB paper", ACL + "2023.acl-long.435/", DATE,
                acl_license + ". Ethical Considerations discusses fair use of annotated texts.",
                {"bwb.html": ACL + "2023.acl-long.435/", "bwb.pdf": ACL + "2023.acl-long.435.pdf"}),
        repo("WMT23/BWB/repo", "BWB companion", "EleanorJiang/BlonDe",
             "af187136c6451a32fba0b93d17c960d3a76e4af1",
             "LICENSE is MIT for software and documentation. BWB/README.md describes annotations.",
             ["LICENSE", "BWB/README.md"]),
        repo("WMT25/repo", "WMT25 task repository", "wmt-conference/wmt25-terminology", W25,
             "LICENSE.txt and README.md, CC BY-NC 4.0", W25_FILES),
        page("WMT25", "WMT25 task FAQ", "https://www2.statmt.org/wmt25/terminology.html",
             "task.html", "No separate license stated on the task page"),
        repo("stanza-resources/repo", "Stanza resource index", "stanfordnlp/stanza-resources", RES,
             "No standalone license in tree, README.md links Stanza. See model cards.",
             ["README.md", "resources_1.11.0.json"]),
        page("Kiwi", "Kiwi morphology model", "https://pypi.org/pypi/kiwipiepy-model/0.22.1/json",
             "release.json", "Package metadata and installed METADATA state LGPL v3"),
    ]
    for lang, rev, package, charlm in (
        ("en", "3485d1dd01841c4cace1834d8078395a6f5e4520", "combined", "1billion"),
        ("ru", "50b33a3ee872de67e1e7cf1d42ade1d4b15bb9f1", "syntagrus", "newswiki"),
        # The external Track 1 runs also score German and Spanish (Amendment 6). Each revision is the
        # stanza-<lang> v1.11.0 tag, which also names the Russian revision above.
        ("de", "9c9bd3f3451d92e43fa1928c78f39280aa39aff7", "combined", "newswiki"),
        ("es", "398932059e06fff6f193ecfbaaf3f94b9d8b082b", "combined", "newswiki"),
    ):
        files = ["README.md", f"models/tokenize/{package}.pt", f"models/lemma/{package}_nocharlm.pt",
                 f"models/pos/{package}_charlm.pt", "models/pretrain/conll17.pt",
                 f"models/forward_charlm/{charlm}.pt", f"models/backward_charlm/{charlm}.pt"]
        if lang != "ru":  # Russian has no multi-word token model
            files.append("models/mwt/combined.pt")
        model = hub(f"stanza/{lang}", f"Stanza {lang}", f"stanfordnlp/stanza-{lang}", rev,
                    "README.md model card, Apache-2.0", files)
        # Stanza expects the processor directories directly beneath the language code.
        model["files"] = {p.removeprefix("models/"): url for p, url in model["files"].items()}
        sources.append(model)
    return sources


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download(path, url):
    if path.is_file():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".part")
    # No credentials, optional curl configuration, or implicit login.
    subprocess.run(["curl", "-q", "-fsSL", "--retry", "2", "--connect-timeout", "12",
                    "--max-time", "240", url, "-o", temp], check=True)
    temp.replace(path)


def checkout(path, source):
    rev = source["revision"]
    if not (path / ".git").exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--no-checkout", "--filter=blob:none", "--depth=1",
                        "--sparse", source["url"], path], check=True)
    git = ["git", "-C", path]
    if subprocess.run(git + ["cat-file", "-e", rev + "^{commit}"], capture_output=True).returncode:
        subprocess.run(git + ["fetch", "--filter=blob:none", "--depth=1", "origin", rev], check=True)
    subprocess.run(git + ["sparse-checkout", "set", "--no-cone", "--stdin"],
                   input="".join("/" + f + "\n" for f in source["paths"]), text=True, check=True)
    subprocess.run(git + ["checkout", "-q", "--detach", rev], check=True)


def manifest(previous):
    sources = catalog()
    result = []
    for s in sources:
        root = RAW / s["folder"]
        if "snapshot" in s:
            paths = [s["snapshot"]]
            if not (root / paths[0]).exists():
                print("Optional Exa license-page extract unavailable locally:", s["url"])
                if s["name"] not in previous:
                    raise SystemExit("Record the Exa page extract before creating the initial source lock.")
                result.append(previous[s["name"]])
                continue
        elif "paths" in s:
            checkout(root, s)
            paths = s["paths"]
        else:
            with ThreadPoolExecutor(max_workers=3) as pool:
                list(pool.map(lambda p: download(root / p, s["files"][p]), s["files"]))
            paths = list(s["files"])
        hashes = {p: sha(root / p) for p in sorted(paths)}
        # Relative upstream paths in each Git manifest. For other sources these
        # are relative to the local source directory and the URLs are explicit.
        content = "".join(f"{value}  {p}\n" for p, value in hashes.items()).encode()
        digest = hashlib.sha256(content).hexdigest()
        path = RAW / "C-manifests" / (s["name"].replace(" ", "-") + ".sha256")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        record = {k: v for k, v in s.items() if k not in ("files", "paths")}
        record.update(manifest=str(path), sha256=digest, files=hashes)
        if "files" in s:
            record["urls"] = s["files"]
        result.append(record)
        print(s["name"], digest, flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="write a reviewed source lock")
    args = parser.parse_args()
    start = time.monotonic()
    previous = json.loads(LOCK.read_text()) if LOCK.exists() else []
    result = manifest({s["name"]: s for s in previous})
    if args.record:
        LOCK.parent.mkdir(parents=True, exist_ok=True)
        LOCK.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    else:
        if [s["name"] for s in previous] != [s["name"] for s in result]:
            raise SystemExit("Source catalog differs from recorded inputs.")
        for old, new in zip(previous, result):
            for p, digest in new["files"].items():
                if old["files"].get(p) != digest:
                    print("Changed since recorded fetch:", new["name"], p, digest)
                    # A landing page can change its HTML on every request. Keep
                    # the recorded observation and require exact pins for scoring.
                    if new["revision"] != DATE or not p.endswith(".html"):
                        raise SystemExit("Verify changed input before scoring.")
    print(f"Source check elapsed {time.monotonic() - start:.1f} s")


if __name__ == "__main__":
    main()
