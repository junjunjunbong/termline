"""Measure original Azure edit and landing commits without fetching article collections."""
import csv
import io
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from A_sources import BAD, FIX, RETIRED, RETIRED_NEW, read_source, AFTER, AZ, BASE, BEFORE, EN, GUIDE, MIGRATION, OUT, RAW, URL, dump, fetch, git, sha, timed

# Each excerpt pair is checked against a removed and an added line in the actual patch.
REVIEWS = [
    (AZ, 'a80b17445', 'Microsoft Entra admin center', 'Azure portal'),
    (AZ, '33ba1d054', 'Microsoft Entra DS', 'Domain Services'),
    (AZ, '792d9860a', 'Microsoft Entra ID Graph API', 'Azure AD Graph API'),
    (EN, '84ec527e', 'Azure Identity Protection', 'Microsoft Entra ID Protection'),
    (EN, '74de171e', 'how-can-i-check-my-azure-ad-tenants-region', 'how-can-i-check-my-microsoft-entra-tenants-region'),
    (EN, '45b15f1f', 'Microsoft Entra portal', 'Microsoft Entra admin center'),
    (EN, 'e8e6e489', 'Microsoft Entra Connect cloud provisioning agent', 'Microsoft Entra Provisioning Agent'),
]


def get_trees(repo, ids, cache):
    needed = sorted(set(ids) - set(cache) - {''})
    if not needed:
        return
    fetch(repo, needed)
    stream = io.BytesIO(git(repo, 'cat-file', '--batch', data=('\n'.join(needed) + '\n').encode()))
    for oid in needed:
        got, kind, size = stream.readline().split()
        assert got.decode() == oid and kind == b'tree'
        raw = stream.read(int(size))
        assert stream.read(1) == b'\n'
        entries = {}
        pos = 0
        while pos < len(raw):
            space = raw.index(b' ', pos)
            end = raw.index(b'\0', space)
            name = raw[space + 1:end].decode()
            entries[name] = (raw[pos:space] == b'40000', raw[end+1:end+21].hex())
            pos = end + 21
        cache[oid] = entries


def records(repo, tip, *opts):
    lines = git(repo, 'log', '--format=%H%x09%T%x09%P%x09%aI%x09%an%x09%s',
                *opts, tip).decode().splitlines()
    return [line.split('\t', 5) for line in lines]


def landings(rows, tip):
    parent = {r[0]: r[2].split() for r in rows}
    main, here = [], tip
    while here in parent:
        main.append(here)
        if not parent[here]:
            break
        here = parent[here][0]
    first = {}
    for integrated in reversed(main):
        stack = [integrated]
        while stack:
            here = stack.pop()
            if here in first or here not in parent:
                continue
            first[here] = integrated
            stack.extend(parent[here])
    return first


def changes(repo, records_by_sha, candidates, scoped):
    trees = {k: row[1] for k, row in records_by_sha.items()}
    cache = {'': {}}
    roots = {c: (trees[records_by_sha[c][2].split()[0]], trees[c]) for c in candidates}
    if scoped:
        # Only compare whole-repository trees for commits changing the requested path.
        pairs = roots.copy()
        for segment in BASE.strip('/').split('/'):
            get_trees(repo, [oid for pair in pairs.values() for oid in pair], cache)
            pairs = {c: tuple(cache[t].get(segment, (True, ''))[1] for t in pair)
                     for c, pair in pairs.items()}
            pairs = {c: pair for c, pair in pairs.items() if pair[0] != pair[1]}
        roots = {c: roots[c] for c in pairs}
    work = [(c, '', *pair) for c, pair in roots.items()]
    changed = defaultdict(list)
    while work:
        get_trees(repo, [t for _, _, a, b in work for t in (a, b)], cache)
        nxt = []
        for c, prefix, a, b in work:
            for name in sorted(cache[a].keys() | cache[b].keys()):
                left, right = cache[a].get(name), cache[b].get(name)
                if left == right:
                    continue
                path = prefix + name
                if (left and left[0]) or (right and right[0]):
                    assert all(v is None or v[0] for v in [left, right])
                    nxt.append((c, path + '/', left[1] if left else '', right[1] if right else ''))
                else:
                    changed[c].append(path)
        work = nxt
    return changed


def patch(repo, commit):
    target = RAW / repo / (commit + '.patch')
    url = URL + repo + '/commit/' + commit + '.patch'
    if not target.exists():
        subprocess.run(['curl', '-fsSL', '--retry', '3', url, '-o', str(target)], check=True)
    return url, target.read_bytes()


def history():
    rows = records(AZ, MIGRATION)
    by_sha = {r[0]: r for r in rows}
    landed = landings(rows, MIGRATION)
    candidates = [c for c, _, p, _, _, msg in rows if len(p.split()) == 1 and
                  re.search(r'(?:DocuTune|bulk).*?re-?brand|re-?brand.*?bulk', msg, re.I)]
    moves = [c for c in by_sha if c.startswith(('9ae8b3489', 'ed1cf976e'))]
    edits = changes(AZ, by_sha, candidates, scoped=True)
    moves_diff = changes(AZ, by_sha, moves, scoped=False)
    path_rows = ['revision\tpath']
    day_parts = defaultdict(list)
    with (OUT / 'history.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['repo', 'sha', 'authored', 'author', 'first_parent_landing', 'landed_committer_time',
                         'all_changed_paths', 'changed_under_old_root', 'subject'])
        for c, paths in sorted((edits | moves_diff).items(), key=lambda i: (by_sha[i[0]][3], i[0])):
            _, _, _, date, author, msg = by_sha[c]
            inside = [p for p in paths if p.startswith(BASE)]
            merge = landed[c]
            when = git(AZ, 'log', '-1', '--format=%cI', merge).decode().strip()
            writer.writerow([AZ, c, date, author, merge, when, len(paths), len(inside), msg])
            path_rows.extend(c + '\t' + p for p in sorted(paths))
            if c in edits:
                day_parts[date[:10]].append((c, author, inside, when[:10]))
    days = {}
    for day, group in sorted(day_parts.items()):
        days[day] = dict(commits=len(group), authors=sorted({a for _, a, _, _ in group}),
                         distinct_paths=len({p for _, _, paths, _ in group for p in paths}),
                         landings=sorted({d for _, _, _, d in group}), example=group[0][0])
    manifest = RAW / AZ / 'history-paths.tsv'
    manifest.write_text('\n'.join(path_rows) + '\n')
    reviews = []
    for repo, abbrev, old, new in REVIEWS:
        tip = MIGRATION if repo == AZ else AFTER
        c = git(repo, 'rev-parse', abbrev + '^{commit}').decode().strip()
        subprocess.run(['git', '-C', str(RAW / repo / 'git'), 'merge-base', '--is-ancestor', c, tip], check=True)
        row = records(repo, c, '-1')[0]
        url, body = patch(repo, c)
        text = body.decode()
        minus = [x for x in text.splitlines() if x.startswith('-') and not x.startswith('---')]
        plus = [x for x in text.splitlines() if x.startswith('+') and not x.startswith('+++')]
        assert any(old.casefold() in x.casefold() for x in minus), (c, old)
        assert any(new.casefold() in x.casefold() for x in plus), (c, new)
        reviews.append(dict(repo=repo, sha=c, date=row[3], author=row[4], subject=row[5], removed=old, added=new,
                            paths=re.findall(r'^\+\+\+ b/(.+)$', text, re.M), url=url, sha256=sha(body)))
    # One example of a batch diff. Count changed prose lines containing either surface form.
    c = days['2023-09-18']['example']
    url, body = patch(AZ, c)
    lines = body.decode().splitlines()
    minus = [x for x in lines if x.startswith('-') and not x.startswith('---')]
    plus = [x for x in lines if x.startswith('+') and not x.startswith('+++')]
    demo = dict(sha=c, url=url, sha256=sha(body), removed_lines=len(minus), added_lines=len(plus),
                old_on_removed=sum(bool(re.search('Azure AD|Azure Active Directory|AAD', x, re.I)) for x in minus),
                new_on_added=sum('microsoft entra' in x.lower() for x in plus))
    # Compare an independently rewritten Entra history object with the same patch in the original repo.
    cross = {}
    for repo, ab in [(AZ, 'a80b17445'), (EN, '610c3c15')]:
        c = git(repo, 'rev-parse', ab + '^{commit}').decode().strip()
        url, body = patch(repo, c)
        edits_only = [x for x in body.splitlines() if x[:1] in (b'-', b'+') and not x.startswith((b'---', b'+++'))]
        cross[repo] = dict(sha=c, author=records(repo,c,'-1')[0][4], authored=records(repo,c,'-1')[0][3], patch_sha256=sha(body), changed_lines_sha256=sha(b'\n'.join(edits_only)),
                           path=re.search(rb'^\+\+\+ b/(.+)$', body, re.M).group(1).decode(), url=url)
    assert len({v['changed_lines_sha256'] for v in cross.values()}) == 1
    assert len({(v['author'],v['authored']) for v in cross.values()})==1
    guidance_history = []
    for ab in ['714dfb87','bbe1c55f','cca90a67','45b15f1f',GUIDE]:
        row = records(EN, ab, '-1')[0]
        guidance_history.append(dict(sha=row[0], date=row[3], author=row[4], subject=row[5]))
    review_traces = []
    for old, bad, final, rule in [
        ('Azure AD Graph API', 'Microsoft Entra ID Graph API', 'Azure AD Graph API','GRAPH'),
        ('Azure AD PowerShell and MSOnline PowerShell','Microsoft Entra ID PowerShell and MSOnline PowerShell',
         'Azure AD PowerShell and MSOnline PowerShell','SHELL'),
        ('Azure AD MFA Server','Microsoft Entra ID MFA Server','Azure Multifactor Authentication Server','RET')]:
        stages = []
        for repo,rev,path,name in [(AZ,BEFORE,RETIRED,old),(AZ,BAD,RETIRED,bad),
                                    (AZ,FIX,RETIRED,old),(EN,AFTER,RETIRED_NEW,final)]:
            rows = read_source(repo,rev,path).decode().splitlines()
            line, = [i for i,s in enumerate(rows,1) if '|['+name+'](' in s]
            stages.append(dict(repo=repo,sha=rev,path=path,line=line,surface=name))
        review_traces.append(dict(rule_id=rule, stages=stages))
    result = dict(review_traces=review_traces, history_tip=MIGRATION, after=AFTER, before=BEFORE, days=days, reviews=reviews, diff_example=demo,
                  moves={c: [len(paths), sum(p.startswith(BASE) for p in paths)] for c, paths in moves_diff.items()},
                  path_manifest=str(manifest), path_manifest_sha256=sha(manifest.read_bytes()),
                  cross_history=cross, guidance_history=guidance_history)
    dump(OUT / 'history_evidence.json', result)
    print(days, result['moves'], demo, result['path_manifest_sha256'])


if __name__ == '__main__':
    timed('history', history)
