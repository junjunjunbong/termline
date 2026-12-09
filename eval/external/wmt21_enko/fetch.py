"""Download the WMT21 terminology English-Korean data, scorer and Korean Stanza models.

Every file is checked against the per-file SHA-256 lock in sources.json. Use --record
only after reviewing a deliberate change of inputs.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import time
import zipfile

HERE = Path(__file__).resolve().parent
LOCK = HERE / "sources.json"
DATE = "2026-12-07"
SCORER = "040906f012d25539e0ec8d9c9ab0b61cdfc0a83e"
TICO = "d97615f9cffa28ec7de571e00fbd513e5a1c7fc7"
STANZA_KO = "a0af055a3eefd51fdfed7779fce2aaa660b014a6"  # Hub tag v1.11.0
RES = "101d0edc6fc05913d7f4ba3c1ab56f25ddb525fe"  # same index pin as data check C
TASK = "https://statmt.org/wmt21/terminology-task.html"
DRIVE = "https://drive.usercontent.google.com/download?export=download&confirm=t&id="
GH = "https://github.com/"
RAW_GH = "https://raw.githubusercontent.com/"
HF = "https://huggingface.co/"
ACL = "https://aclanthology.org/"
ARXIV = "https://arxiv.org/"
NO_DATA_LICENSE = ("No license in the archive or on the task page. The findings paper (Sec. 2.1) "
                   "says the English side and terminologies come from TICO-19 (CC0) and the "
                   "organizers created the Korean translations for release with TICO-19.")


def entry(folder, name, url, rev, license_note, files, extract=()):
    return dict(folder=folder, name=name, url=url, revision=rev, fetched=DATE,
                license=license_note, files=files, extract=list(extract))


def drive(name, file_id, archive, members, license_note=NO_DATA_LICENSE):
    page = f"https://drive.google.com/file/d/{file_id}/view"
    return entry("data", name, page, DATE, license_note, {archive: DRIVE + file_id},
                 [(archive, m) for m in members])


def github(folder, name, repo, rev, license_note, paths):
    return entry(folder, name, GH + repo, rev, license_note,
                 {p: f"{RAW_GH}{repo}/{rev}/{p}" for p in paths})


def catalog():
    acl = "ACL Anthology footer, CC BY 4.0 for publications from 2016 on"
    model_files = ["README.md", "models/tokenize/kaist.pt", "models/pos/kaist_nocharlm.pt",
                   "models/lemma/kaist_nocharlm.pt", "models/pretrain/conll17.pt"]
    stanza = entry("stanza/ko", "Stanza ko", HF + "stanfordnlp/stanza-ko", STANZA_KO,
                   "README.md model card, Apache-2.0",
                   # Stanza expects processor directories directly beneath the language code.
                   {p.removeprefix("models/"): f"{HF}stanfordnlp/stanza-ko/resolve/{STANZA_KO}/{p}"
                    for p in model_files})
    return [
        entry("task", "WMT21 task page", TASK, DATE, "No license stated on the task page",
              {"task.html": TASK}),
        drive("WMT21 test set", "1cnESz8Tc_0V7VDOzsOwcVykFPo1Pu2Cr", "TEST.zip",
              ["TEST/test.en-ko.en.sgm", "TEST/test.en-ko.ko.sgm"]),
        drive("WMT21 development set", "17UUY7I7-rNk3g2uYsp_LRk7kJ0mIQHiW", "dev.zip",
              ["DEV/dev.en-ko.en.sgm", "DEV/dev.en-ko.ko.sgm"]),
        drive("WMT21 terminologies", "1eKBWESzy7UJ9y9Q9Z04idrQ_6wiOoc17", "terminologies.zip",
              ["terminologies/terminology.en-ko.tsv"],
              "No license in the archive or on the task page. The findings paper (Sec. 2.1) and "
              "TICO-19 terminologies.md say the terminologies are TICO-19's Facebook and Google "
              "lists, free to use under CC0."),
        entry("paper", "WMT21 findings paper", ACL + "2021.wmt-1.69/", DATE, acl,
              {"paper.pdf": ACL + "2021.wmt-1.69.pdf", "paper.html": ACL + "2021.wmt-1.69/"}),
        entry("paper", "Terminology metric paper", ARXIV + "abs/2106.11891v2", "2106.11891v2",
              "arXiv non-exclusive distribution license 1.0",
              {"metric-paper.pdf": ARXIV + "pdf/2106.11891v2"}),
        github("scorer", "WMT21 terminology scorer", "mahfuzibnalam/terminology_evaluation", SCORER,
               "LICENSE is MIT. The term metric functions are unchanged since 2021-07-22.",
               ["evaluate_term_wmt.py", "TER.py", "TER_modified.py", "TER_util.py", "LICENSE",
                "README.md", "requirements.txt", "preprocess_outputs.sh", "unwrap-xml.py"]),
        github("tico19", "TICO-19 site", "tico-19/tico-19.github.io", TICO,
               "LICENSE.md is CC0 1.0. index.md and terminologies.md state CC0 for all content.",
               ["LICENSE.md", "index.md", "terminologies.md"]),
        github("stanza-resources", "Stanza resource index", "stanfordnlp/stanza-resources", RES,
               "No standalone license in tree, README.md links Stanza. See model card.",
               ["README.md", "resources_1.11.0.json"]),
        stanza,
    ]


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
                    "--max-time", "600", url, "-o", temp], check=True)
    temp.replace(path)


def extract(root, archive, member):
    # Member names are fixed in the catalog, so they cannot escape the source folder.
    target = root / member
    if not target.is_file():
        with zipfile.ZipFile(root / archive) as z:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(member))
    return member


def manifest(wmt21):
    result = []
    for s in catalog():
        root = wmt21 / s["folder"]
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(lambda p: download(root / p, s["files"][p]), s["files"]))
        paths = list(s["files"]) + [extract(root, a, m) for a, m in s["extract"]]
        hashes = {p: sha(root / p) for p in sorted(paths)}
        content = "".join(f"{value}  {p}\n" for p, value in hashes.items()).encode()
        path = wmt21 / "manifests" / (s["name"].replace(" ", "-") + ".sha256")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        record = {k: v for k, v in s.items() if k not in ("files", "extract")}
        record.update(manifest=str(path.relative_to(wmt21)), sha256=hashlib.sha256(content).hexdigest(),
                      files=hashes, urls=s["files"])
        if s["extract"]:
            record["extracted_from"] = {m: a for a, m in s["extract"]}
        result.append(record)
        print(s["name"], record["sha256"], flush=True)
    return result


def verify(previous, result):
    if [s["name"] for s in previous] != [s["name"] for s in result]:
        raise SystemExit("Source catalog differs from recorded inputs.")
    for old, new in zip(previous, result):
        for p, digest in new["files"].items():
            if old["files"].get(p) != digest:
                print("Changed since recorded fetch:", new["name"], p, digest)
                # Landing pages can change their HTML on every request. Keep the recorded
                # observation and require exact pins for data, scorer and models.
                if new["revision"] != DATE or not p.endswith(".html"):
                    raise SystemExit("Verify changed input before scoring.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("data/raw"),
                        help="ignored download root; files go to RAW/WMT21 (default: data/raw)")
    parser.add_argument("--record", action="store_true", help="write a reviewed source lock")
    args = parser.parse_args()
    start = time.monotonic()
    previous = json.loads(LOCK.read_text()) if LOCK.exists() else []
    result = manifest(args.raw / "WMT21")
    if args.record:
        LOCK.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    else:
        verify(previous, result)
    print(f"Source check elapsed {time.monotonic() - start:.1f} s")


if __name__ == "__main__":
    main()
