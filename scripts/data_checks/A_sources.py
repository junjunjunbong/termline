"""Acquire pinned Git objects and freeze the pilot draw. Run from the project root."""
import csv
import hashlib
import json
import random
import re
import subprocess
import time
import sys
from datetime import datetime, timezone
from collections import Counter
from pathlib import Path

RAW = Path('data/raw')
OUT = Path('data/checks/A')
AZ, EN = 'azure-docs', 'entra-docs'
BEFORE = '03c69623a02d16b432f928c9b26bf9cd9d9d64ab'
MIGRATION = '8aae8c357b26b3210a89ac5622d42faee4feffe7'
AFTER = 'e1f0a7113ebe68a6fa26d12ebc92397b06e92b88'
LATER = 'a4952e285aa4e60abf35d6ba9d135f4589efcb82'
GUIDE = '1c8d3b300ec237f94cb825bfec96f179181ded27'
BASE = 'articles/active-directory/'
REDIRECT = '.openpublishing.redirection.active-directory.json'
HOW = 'docs/fundamentals/how-to-rename-azure-ad.md'
NAME = 'docs/fundamentals/new-name.md'
SEED, SIZE = 2023, 60
ATTR = 'Microsoft Corporation and contributors. Adapted excerpts: CC BY 4.0. Code samples: MIT.'
URL = 'https://github.com/MicrosoftDocs/'


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args, data=None):
    return subprocess.check_output(['git', '-C', str(RAW / repo / 'git'), *args], input=data)


def clone(repo, tip):
    dest = RAW / repo / 'git'
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['git', 'clone', '-q', '--no-checkout', '--sparse', '--no-tags', '--filter=tree:0',
                        '--shallow-since=2023-07-01T00:00:00Z', '--revision=' + tip,
                        URL + repo + '.git', str(dest)], check=True)


def fetch(repo, ids, filter_spec='tree:0', force=False):
    ids = sorted(set(ids))
    if not ids:
        return
    feed = ('\n'.join(ids) + '\n').encode()
    if not force:
        info = git(repo, '--no-lazy-fetch', 'cat-file', '--batch-check', data=feed)
        ids = [line.split()[0] for line in info.decode().splitlines() if line.endswith(' missing')]
        if not ids:
            return
        feed = ('\n'.join(ids) + '\n').encode()
    git(repo, '-c', 'gc.auto=0', '-c', 'fetch.negotiationAlgorithm=noop', 'fetch', '-q',
        '--no-tags', '--refetch', '--no-write-fetch-head', '--filter=' + filter_spec,
        'origin', '--stdin', data=feed)


def inventory(repo, rev, directory):
    oid = git(repo, 'rev-parse', rev + ':' + directory).decode().strip()
    marker = RAW / repo / ('inventory-' + oid + '.tsv')
    if not marker.exists():
        fetch(repo, [oid], 'blob:none', force=True)
        marker.write_bytes(git(repo, 'ls-tree', '-r', oid))
    entries = {}
    for line in marker.read_text().splitlines():
        meta, path = line.split('\t', 1)
        entries[directory + '/' + path] = meta.split()[2]
    return entries


def read_source(repo, rev, path):
    return git(repo, 'show', rev + ':' + path)


def sample():
    old = inventory(AZ, BEFORE, BASE.rstrip('/'))
    new = inventory(EN, AFTER, 'docs')
    redirects = json.loads(read_source(AZ, MIGRATION, REDIRECT))['redirections']
    # Require a direct publisher redirect, same filename and a unique target in the
    # before inventory. Reject redirects to broad category pages and fragments.
    matches = {}
    for row in redirects:
        a = row.get('source_path_from_root', '').lstrip('/')
        url = row['redirect_url']
        if a not in old or not a.endswith('.md') or '/includes/' in a or '/media/' in a:
            continue
        if not re.fullmatch(r'/entra/[^?#]+', url):
            continue
        b = 'docs/' + url[len('/entra/'):] + '.md'
        if b in new and Path(a).name == Path(b).name:
            matches.setdefault(a, set()).add(b)
    unique = {a: next(iter(bs)) for a, bs in matches.items() if len(bs) == 1}
    freq = Counter(unique.values())
    frame = sorted(a for a, b in unique.items() if freq[b] == 1)
    draw = sorted(random.Random(SEED).sample(frame, SIZE))
    pairs = [(a, unique[a]) for a in draw]
    for repo, mapping, paths in [(AZ, old, draw), (EN, new, [b for _, b in pairs])]:
        fetch(repo, [mapping[p] for p in paths])
    return pairs, frame


GRAPH = '84873da1f409c5a0f5e90ebb08aa586f2b1cc945'
PS = 'de39c0d41be78cd922b0d251378b2df686b3ad6f'
JULY = '92bbe12ce918ecb951a6298fc9c4e912ba0620f3'
FIX = '792d9860a78acaafc3daff180fb8a57a65472483'
BAD = '5d6e15ae7cf9843195496811fa5bce8cf29110ac'
RETIRED = BASE + 'fundamentals/what-is-deprecated.md'
RETIRED_NEW = 'docs/fundamentals/what-is-deprecated.md'
SAMPLE_CMDLET = 'microsoftgraph/graph-powershell-1.0/Microsoft.Graph.Users.Actions/Set-MgUserLicense.md'
CONTRACTS = [
    ('graph-docs', 'microsoftgraph/microsoft-graph-docs-contrib', GRAPH, [
        'api-reference/v1.0/resources/subscribedsku.md', 'api-reference/v1.0/resources/serviceplaninfo.md',
        'LICENSE', 'LICENSE-CODE']),
    ('graph-docs-powershell', 'MicrosoftDocs/microsoftgraph-docs-powershell', PS, [
        SAMPLE_CMDLET, 'LICENSE', 'LICENSE-CODE', 'ThirdPartyNotices.md']),
]


def contract_sources():
    rows = []
    docs = {}
    for folder, repo, rev, paths in CONTRACTS:
        for path in paths:
            dest = RAW / folder / Path(path).name
            dest.parent.mkdir(parents=True, exist_ok=True)
            url = 'https://raw.githubusercontent.com/' + repo + '/' + rev + '/' + path
            if not dest.exists():
                subprocess.run(['curl','-fsSL','--retry','3',url,'-o',str(dest)],check=True)
            data = dest.read_bytes()
            docs[Path(path).name] = data.decode('utf-8-sig')
            rows.append('\t'.join([repo, rev, sha(data), path]))
    assert 'licensing-service-plan-reference' in docs['subscribedsku.md']
    assert 'serviceplaninfo.md' in docs['subscribedsku.md']
    assert all(x in docs['serviceplaninfo.md'] for x in ('servicePlanId', 'servicePlanName'))
    assert 'Where ServicePlanName -in ("AAD_PREMIUM_P2", "AAD_PREMIUM")' in docs['Set-MgUserLicense.md']
    return rows


def source_main():
    for repo, tip, cutoff, selected in [(AZ, MIGRATION, '2023-09-17T23:59:59Z', BEFORE),
                                       (EN, LATER, '2023-12-15T23:59:59Z', AFTER)]:
        clone(repo, tip)
        latest = git(repo,'rev-list','--first-parent','-1','--before='+cutoff,tip).decode().strip()
        assert latest == selected, (repo,latest,selected)
    OUT.mkdir(parents=True, exist_ok=True)
    pairs, frame = sample()
    sources = {(AZ, BEFORE): [a for a, _ in pairs] + [RETIRED] + ['LICENSE', 'LICENSE-CODE', 'ThirdPartyNotices.md', 'README.md'],
               (EN, AFTER): [b for _, b in pairs] + [RETIRED_NEW] + ['LICENSE', 'LICENSE-CODE', 'ThirdPartyNotices.md', 'README.md'],
               (EN, GUIDE): [HOW, NAME, 'LICENSE', 'LICENSE-CODE', 'ThirdPartyNotices.md'], (AZ, MIGRATION): [REDIRECT], (AZ, BAD): [RETIRED], (AZ, FIX): [RETIRED], (AZ, JULY): [BASE + 'fundamentals/active-directory-whatis.md']}
    notice = (ATTR + '\nhttps://creativecommons.org/licenses/by/4.0/\n'
              'Source paths and pinned revisions are in source_manifest.tsv. '
              'Occurrences, excerpts, matching hints and labels are derived.\n'
              'No trademark rights granted.\n\n')
    for repo, rev in [(AZ, BEFORE), (EN, AFTER)]:
        notice += URL + repo + '/blob/' + rev + '/ThirdPartyNotices.md\n'
    for path in ['LICENSE', 'LICENSE-CODE']:
        notice += '\n' + read_source(EN, GUIDE, path).decode().strip() + '\n'
    (OUT / 'NOTICE.txt').write_text(notice)
    rows = contract_sources()
    for (repo, rev), paths in sources.items():
        for path in sorted(paths):
            body = read_source(repo, rev, path)
            rows.append('\t'.join(['MicrosoftDocs/'+repo, rev, sha(body), path]))
            if path.startswith('LICENSE'):
                print(repo, path, body.decode('utf-8-sig').splitlines()[:4])
    manifest = OUT / 'source_manifest.tsv'
    manifest.write_text('repo\trevision\tsha256\tpath\n' + '\n'.join(rows) + '\n')
    frame_bytes = ('\n'.join(frame) + '\n').encode()
    (RAW / AZ / 'pilot-frame.txt').write_bytes(frame_bytes)
    meta = dict(attribution=ATTR, before=BEFORE, after=AFTER, after_history_anchor=LATER, redirects=MIGRATION, guide=GUIDE,
                seed=SEED, eligible=len(frame), sample_size=len(pairs), frame_sha256=sha(frame_bytes),
                manifest_sha256=sha(manifest.read_bytes()), files=pairs)
    dump(OUT / 'sample.json', meta)
    print({k: v for k, v in meta.items() if k != 'files'})


def timed(stage, func):
    start = time.monotonic()
    func()
    elapsed = round(time.monotonic()-start, 2)
    path = RAW / EN / ('time-' + stage + '.json')
    dump(path, dict(stage=stage, seconds=elapsed))
    print(stage, 'seconds', elapsed)


def discovery():
    # Mutable navigation receipts are separate from the immutable inputs to the pilot.
    learn = 'https://learn.microsoft.com/en-us/'
    items = []
    def add(repo, filename, url, license_url):
        items.append((repo, filename, url, license_url))
    for repo,rev,dates in [(AZ,BEFORE,['2023-07-10','2023-09-01','2023-10-31']),
                           (EN,GUIDE,['2023-12-15','2023-12-29'])]:
        license_url = URL + repo + '/blob/' + rev + '/ThirdPartyNotices.md'
        for day in dates:
            add(repo, 'tip-'+day+'.json','https://api.github.com/repos/MicrosoftDocs/'+repo+
                '/commits?until='+day+'T23:59:59Z&per_page=1',license_url)
    lic = URL+EN+'/blob/'+GUIDE+'/ThirdPartyNotices.md'
    for name in ['how-to-rename-azure-ad','new-name']:
        add(EN,name+'.html',learn+'entra/fundamentals/'+name,lic)
    add(EN,'path-history.json','https://api.github.com/repos/MicrosoftDocs/entra-docs/commits?path='
        'docs%2Ffundamentals%2Fhow-to-rename-azure-ad.md&per_page=100',lic)
    for folder,repo,rev,_ in CONTRACTS:
        url = 'https://github.com/'+repo+'/blob/'+rev+'/LICENSE'
        add(folder,'tip.json','https://api.github.com/repos/'+repo+
            '/commits?until=2023-09-17T23:59:59Z&per_page=1',url)
        if folder=='graph-docs':
            add(folder,'serviceplaninfo.html',learn+'graph/api/resources/serviceplaninfo?view=graph-rest-1.0',url)
        else:
            add(folder,'set-mguserlicense.html',learn+'powershell/module/'
                'microsoft.graph.users.actions/set-mguserlicense?view=graph-powershell-1.0',url)
    with (OUT/'discovery.tsv').open('w',newline='') as f:
        writer=csv.writer(f,delimiter='\t')
        writer.writerow(['local_receipt','url','fetch_date_utc','sha256','source_license_notice'])
        for folder,filename,url,lic in items:
            path=RAW/folder/filename
            if not path.exists():
                path.parent.mkdir(parents=True,exist_ok=True)
                subprocess.run(['curl','-fsSL','--retry','3',url,'-o',str(path)],check=True)
            date=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).date().isoformat()
            writer.writerow([path,url,date,sha(path.read_bytes()),lic])
    print('Discovery manifest',sha((OUT/'discovery.tsv').read_bytes()))


if __name__ == '__main__':
    if sys.argv[1:] == ['--discovery']:
        discovery()
    else:
        timed('sources', source_main)
