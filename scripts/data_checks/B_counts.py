"""Count raw terms and classify each HEAD occurrence. Draw the blind audit sample."""
import collections
import functools
import random
from B_inventory import OUT, RAW, git, tree, HEAD, snapshots, date
from B_terms import OLD, TERMS, section, occurrences, body, save, KEEP, TECH

@functools.lru_cache(None)
def count_terms(oid):
    txt = body(oid)
    return [sum(1 for _ in rx.finditer(txt)) for rx in [*TERMS.values(), OLD]]

def run():
    counts, all_hits = [], []
    for snap, sha in snapshots():
        agg = collections.defaultdict(collections.Counter)
        for p, oid in sorted(tree(sha).items()):
            key = (section(p), p.split("/")[1])
            c = agg[key]
            c["files"] += 1
            for term, n in zip([*TERMS,"any old"], count_terms(oid)):
                c[term] += n
                c[term + "_files"] += n > 0
            if snap == "HEAD":
                for n, col, term, family, label, plain in occurrences(p, body(oid)):
                    all_hits.append(dict(path=p, line=n, col=col, term=term, family=family, rule=label, section=key[0], lang=key[1]))
        for s in ("docs","blog"):
            for lang in ("en","ko"):
                agg[(s,lang)]
        for (s, lang), c in sorted(agg.items()):
            for t in [*TERMS,"any old"]:
                counts.append(dict(snapshot=snap, sha=sha, section=s, lang=lang, corpus_files=c["files"],
                                   term=t, files=c[t + "_files"], occurrences=c[t]))
    save(OUT / "snapshots.csv", counts, counts[0].keys())
    save(OUT / "head_occurrences.csv.gz", all_hits, all_hits[0].keys())
    sample = random.Random(0).sample(all_hits, 50)
    files = tree(HEAD)
    with (RAW / "sample_context.txt").open("w") as f:
        for i, row in enumerate(sample, 1):
            path, n = row["path"], row["line"]
            f.write(f"\n{i} {path} L{n}:{row['col']} {row['term']}\n")
            lines = body(files[path]).splitlines()
            for j in range(max(0, n - 3), min(len(lines), n + 2)):
                f.write(f"{j + 1} {lines[j][:1000]}\n")
    save(RAW / "sample.csv", sample, sample[0].keys())
    for key in sorted({(r["section"],r["lang"]) for r in all_hits}):
        c = collections.Counter(r["rule"] for r in all_hits if (r["section"],r["lang"]) == key)
        print(key, dict(c), "keep", sum(c[k] for k in KEEP), "literal", sum(c[k] for k in TECH))
    print("HEAD", HEAD, date(git("show","-s","--format=%ct",HEAD)))

if __name__ == "__main__":
    run()
