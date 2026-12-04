"""Render the feasibility report from measured artifacts or verify source coordinates."""
import csv
import gzip
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

from A_pilot import MISSING, UNRESOLVED, metrics, pct
from A_sources import (AFTER, AZ, BAD, BASE, BEFORE, CONTRACTS, EN, FIX, GRAPH, GUIDE, HOW, JULY,
                       MIGRATION, NAME, OUT, PS, RAW, SAMPLE_CMDLET, URL, git, read_source, sha)

REPORT = Path('docs/data_checks/A.md')


def obj(name):
    return json.loads((OUT / name).read_text())


def receipt(name):
    return sha((OUT / name).read_bytes())


def tsv(name):
    with (OUT / name).open() as f:
        return list(csv.DictReader(f,delimiter='\t'))


def dictionary():
    with (OUT / 'rename_dictionary.csv').open() as f:
        return list(csv.DictReader(x for x in f if not x.startswith('#')))


def ledger():
    with gzip.open(OUT/'occurrences.jsonl.gz','rt') as f:
        return [json.loads(line) for line in f]


def cmd(stage):
    return '`python3 scripts/data_checks/A_' + stage + '.py`'


def link(repo, rev, path=''):
    return 'https://github.com/' + repo + ('/blob/'+rev+'/'+path if path else '/commit/'+rev)


def commit(repo,rev):
    return '[' + rev[:10] + '](' + link('MicrosoftDocs/'+repo,rev) + ')'


def cell(value):
    return str(value).replace('|',r'\|').replace('\n',' ').replace('\t',' ')


def table(head, rows):
    def line(row):
        return '| ' + ' | '.join(map(cell,row)) + ' |'
    return '\n'.join([line(head),line(['---']*len(head)),*(line(r) for r in rows)])


def verify():
    sample, stats, hist = obj('sample.json'), obj('pilot_stats.json'), obj('history_evidence.json')
    assert receipt('source_manifest.tsv') == sample['manifest_sha256']
    assert sha(Path(hist['path_manifest']).read_bytes()) == hist['path_manifest_sha256']
    for r in tsv('source_manifest.tsv'):
        repo = r['repo'].split('/')[-1]
        if repo in (AZ,EN):
            data = read_source(repo,r['revision'],r['path'])
        else:
            folder, = [x[0] for x in CONTRACTS if x[1]==r['repo']]
            data = (RAW/folder/Path(r['path']).name).read_bytes()
        assert sha(data)==r['sha256'], r['path']
    for item in [*hist['reviews'],hist['diff_example'],*hist['cross_history'].values()]:
        repo = item['url'].split('/')[4]
        assert sha((RAW/repo/(item['sha']+'.patch')).read_bytes()) == item.get('sha256',item.get('patch_sha256'))
    rows = ledger()
    primary = [r for r in rows if r['primary']]
    assert metrics(primary)==stats['canonical'] and metrics(rows)==stats['all_distinct_spans']
    by_id = defaultdict(list)
    for r in rows:
        by_id[r['file']].append(r)
    terms = {r['old'].casefold() for r in dictionary()}
    assert {'azure ad','azure active directory','aad'} <= terms
    for fid,(a,b) in enumerate(sample['files']):
        old = read_source(AZ,BEFORE,a).decode('utf-8-sig').splitlines()
        new = read_source(EN,AFTER,b).decode('utf-8-sig').splitlines()
        # Independent census over whole source lines, before sentence segmentation.
        expected = {(i,m.start()+1,m.group()) for word in terms for i,s in enumerate(old,1)
                    for m in re.finditer(re.escape(word),s,re.I)}
        actual = {(r['line'],r['column'],r['old']) for r in by_id[fid]}
        assert expected == actual and len(actual)==len(by_id[fid]), a
        for r in by_id[fid]:
            sc = r['sentence_col']-1
            assert old[r['line']-1][sc:sc+len(r['sentence'])] == r['sentence']
            if r['after_sentence'] is not None:
                ac = r['after_col']-1
                assert new[r['after_line']-1][ac:ac+len(r['after_sentence'])]==r['after_sentence']
                if r['after_span'] is not None:
                    l,h = r['after_span']
                    assert r['after_sentence'][l:h] == r['observed']
            if r['fate']=='kept':
                assert r['observed'].casefold() == r['old'].casefold()
    size = sum(p.stat().st_size for p in OUT.iterdir() if p.is_file())
    assert size < 1_000_000
    print('Verified all',len(rows),'distinct spans, both source coordinates when paired,',
          len(sample['files']),'document pairs and content hashes. Committed data bytes:',size)


def render():
    s, h, stats, rules = (obj(x) for x in ['sample.json','history_evidence.json','pilot_stats.json','rename_rules.json'])
    pairs, all_rows = dictionary(), ledger()
    primary = [r for r in all_rows if r['primary']]
    gold = stats['canonical']
    n, aligned = gold['n'], gold['aligned']
    fates, mapped = gold['fates'], gold['kept_explained']
    kept = fates['kept']
    api = gold['kept_by_rule']['API']
    guid = gold['kept_structure']['GUID substring']
    review = len(h['review_traces'])
    candidate_key = fates['renamed']+mapped+guid
    size = sum(p.stat().st_size for p in OUT.iterdir() if p.is_file())
    text = []
    add = text.append
    def section(title):
        add('## '+title)
    def sub(title):
        add('### '+title)
    def grid(head, rows, stage):
        add(table([*head,'Command'],[[*r,cmd(stage)] for r in rows]))
    add('# Microsoft’s Azure AD rename in its own documentation')
    section('Question')
    add('Can a glossary system apply Microsoft’s published naming guidance to a historical passage and predict which occurrence a writer renamed or retained? The observation is a term at a source position, paired with Microsoft’s later published wording. A second edit that undoes a replacement supplies stronger evidence of editorial intent.')
    section('Verdict')
    def allows_reuse(repo, rev):
        notice = read_source(repo,rev,'ThirdPartyNotices.md').decode()
        return 'Creative Commons Attribution 4.0' in notice and 'MIT License' in notice
    licensed = all(allows_reuse(repo,rev) for repo,rev in [(AZ,BEFORE),(EN,GUIDE),(EN,AFTER)])
    doc = read_source(EN,GUIDE,HOW).decode()
    array = doc.split('$terminology = @(',1)[1].split('\n)',1)[0]
    original = re.findall(r"Key = '([^']*)'; Value = '([^']*)'",array)
    assert [(r['old'],r['new']) for r in pairs] == original
    assert [int(r['order']) for r in pairs] == list(range(1,len(original)+1))
    assert rules['revision']==GUIDE and rules['rules']
    gates = [True, aligned/n>=.70, kept>=30 and mapped/kept>=.50, licensed]
    outcome = 'GO' if all(gates) else 'PATCH' if licensed and aligned else 'STOP'
    status = ['Pass' if ok else 'Fail' for ok in gates]
    add(f'**{outcome} for an occurrence-level feasibility pilot.** Microsoft’s revisions provide {aligned:,} aligned decisions, including {kept} retained strings. The exception threshold depends on recognizing machine identifiers in the licensing reference, where the same identifier appears under multiple products. {cmd("pilot")}')
    add(table(['Criterion','Threshold','Measured value','Result','Command'],[
        ['Guidance','Pinned exceptions and full dictionary',f'{len(rules["rules"])} rule rows, {len(pairs)} ordered entries at {commit(EN,GUIDE)}',status[0],cmd('rules')],
        ['Alignment','At least 70%',f'{aligned:,}/{n:,} ({gold["align_pct"]:.2f}%)',status[1],cmd('pilot')],
        ['Retained strings','At least 30 kept and at least 50% explained',f'{kept} kept, {mapped}/{kept} ({gold["explained_pct"]:.2f}%) mapped to a named exception',status[2],cmd('pilot')],
        ['License','Reuse with attribution','CC BY 4.0 for docs and MIT for code in the legal notices',status[3],cmd('sources')]]))
    section('Sources')
    add('Microsoft Corporation and contributors supplied the documents and code. This pilot extracts dictionary entries, pairs excerpts, and adds automated labels. The notice accompanies the data. [Attribution and notices](../../data/checks/A/NOTICE.txt)')
    manifest = receipt('source_manifest.tsv')
    records = [
        ('Azure midyear article',AZ,JULY,BASE+'fundamentals/active-directory-whatis.md'),
        ('Azure before snapshot',AZ,BEFORE,BASE+'enterprise-users/licensing-service-plan-reference.md'),
        ('Azure publishing redirects',AZ,MIGRATION,'.openpublishing.redirection.active-directory.json'),
        ('Intermediate, before correction',AZ,BAD,BASE+'fundamentals/what-is-deprecated.md'),
        ('Azure correction',AZ,FIX,BASE+'fundamentals/what-is-deprecated.md'),
        ('Entra after snapshot',EN,AFTER,'docs/identity/users/licensing-service-plan-reference.md'),
        ('Entra guidance and companion',EN,GUIDE,HOW),
        ('Graph resource definitions','microsoftgraph/microsoft-graph-docs-contrib',GRAPH,'api-reference/v1.0/resources/subscribedsku.md'),
        ('Graph cmdlet example','MicrosoftDocs/microsoftgraph-docs-powershell',PS,SAMPLE_CMDLET)]
    sr=[]
    for label,repo,rev,path in records:
        org = 'MicrosoftDocs/'+repo if repo in (AZ,EN) else repo
        lic = 'ThirdPartyNotices.md' if repo in (AZ,EN) else 'LICENSE'
        sr.append([label,'[source]('+link(org,rev,path)+')','`'+rev+'`',
                   '[CC BY 4.0]('+link(org,rev,lic)+'), [MIT code]('+link(org,rev,'LICENSE-CODE')+')',
                   'File manifest'])
    sr.append(['Azure edit history','[Git tree]('+link('MicrosoftDocs/'+AZ,MIGRATION)+')',MIGRATION,'Azure notices as above',h['path_manifest_sha256']])
    sr.append(['Review and bulk patches','[Per-patch URLs, revisions and hashes](../../data/checks/A/history_evidence.json)','Individual Git SHAs','Corresponding repository notices','Per-patch SHA-256'])
    add(table(['Name','URL','Revision','License','SHA-256 or manifest'],sr))
    add(f'File manifest SHA-256 is `{manifest}`. Each row gives the repository, revision, individual file hash and path. Use them to construct a GitHub blob URL. The separate history path manifest is regenerated under `data/raw/azure-docs/`. {cmd("sources")} {cmd("history")} [File manifest](../../data/checks/A/source_manifest.tsv)')
    add('The Entra root LICENSE contains the MIT text at the selected revisions. Its ThirdPartyNotices expressly grants CC BY 4.0 for documentation and MIT for code. Both grants permit attributed reuse. The accompanying notice preserves the MIT terms and identifies adaptations. '+cmd('sources')+
        ' [Entra LICENSE]('+link('MicrosoftDocs/'+EN,GUIDE,'LICENSE')+') [Entra legal notice]('+link('MicrosoftDocs/'+EN,GUIDE,'ThirdPartyNotices.md')+')')
    add('The live Learn pages and GitHub discovery requests were used to locate sources. Dated URLs and response hashes are separate from the immutable measurement inputs. [Discovery receipts](../../data/checks/A/discovery.tsv) [Rename guidance](https://learn.microsoft.com/en-us/entra/fundamentals/how-to-rename-azure-ad) [Name change](https://learn.microsoft.com/en-us/entra/fundamentals/new-name)')
    section('Findings')
    sub('Guidance and extraction')
    add('The how-to delegates exceptions to the companion’s “What names aren’t changing?” table. The extracted rows identify their source line, scope and matching hint. Human-judgment clauses such as limited exposure or archived content never explain an entire page automatically. Compatibility rules apply to the matched identifier. [Pinned how-to]('+link('MicrosoftDocs/'+EN,GUIDE,HOW)+') [Pinned companion]('+link('MicrosoftDocs/'+EN,GUIDE,NAME)+')')
    grid(['Measure','Result'],[
        ['PowerShell terminology array',f'{len(pairs)} rows in original order, {len(set(x["old"].casefold() for x in pairs))} distinct case-insensitive keys'],
        ['Separate post-transform array',f'{len(rules["post_transforms"])} repairs, stored separately in source order'],
        ['Rules',', '.join(f'{v} {k.replace("_"," ")}' for k,v in Counter(x['kind'] for x in rules['rules']).items())],
        ['Conflicting AAD entries',', '.join(f'row {x["order"]} → {x["new"]}' for x in pairs if x['old']=='AAD')]],'rules')
    grid(['Guidance milestone','Authored date','Revision'],[[v['subject'],v['date'][:10],commit(EN,v['sha'])] for v in h['guidance_history']],'history')
    sub('Edit waves, writers and migration')
    add('The July snapshot contains the identity articles under `articles/active-directory`. The bulk table covers non-merge original Azure commits reachable from the October history tip with DocuTune or bulk and rebrand in the subject and a change under that directory. Authored dates use author-local time. Landing dates use the first Azure first-parent commit whose ancestry contains the edit. Files are distinct within each day and can recur. The CSV records every measured SHA, author, landing SHA, time, and both whole-repository and scoped file counts. '+cmd('history')+' [Commit ledger](../../data/checks/A/history.csv)')
    grid(['Authored','Landed','Author','Edit commits','Distinct paths under old root','Example edit'],
         [[day,', '.join(d['landings']),', '.join(d['authors']),d['commits'],f'{d["distinct_paths"]:,}',commit(AZ,d['example'])] for day,d in h['days'].items()],'history')
    with (OUT/'history.csv').open() as f:
        main_wave={r['sha'] for r in csv.DictReader(f) if r['authored'][:10] in
                   ('2023-09-18','2023-09-20','2023-09-21')}
    with Path(h['path_manifest']).open() as f:
        paths={r['path'] for r in csv.DictReader(f,delimiter='\t') if r['revision'] in main_wave and r['path'].startswith(BASE)}
    add(f'The main September wave reached {len(paths):,} distinct files in the old identity directory across {len(main_wave)} edit commits. The first-parent landings were September 20 and 21. {cmd("report")}')
    d=h['diff_example']
    add(f'The August batch standardized formatting. In the sampled September bulk patch, {d["old_on_removed"]}/{d["removed_lines"]} removed lines contain an old name and {d["new_on_added"]}/{d["added_lines"]} added lines contain “Microsoft Entra.” The repeated tool name, author and substitutions support scripted editing. Git does not identify who ran the tool or reviewed each change. {cmd("history")} [Bulk diff]({d["url"]})')
    c = next(c for c in h['moves'] if c.startswith('9ae'))
    a,b = h['cross_history'][AZ],h['cross_history'][EN]
    add(f'John Flores’s deletion touched {h["moves"][c][0]:,} paths under the old root. The redirect file maps source paths to Entra Learn destinations. Earlier edits survived in rewritten form in Entra history. For example, the Azure and Entra copies of the portal revert have the same author, authored time and byte-identical added/removed lines under different paths and commit IDs. No universal SHA mapping was established. {cmd("history")} [Deletion]({link("MicrosoftDocs/"+AZ,c)}) [Azure patch]({a["url"]}) [Entra patch]({b["url"]})')
    with (OUT/'history.csv').open() as f:
        move = [r for r in csv.DictReader(f) if r['sha'] in h['moves']]
    grid(['Migration edit','Author','Authored','Landed','Files in repository'],[[commit(AZ,r['sha']),r['author'],r['authored'][:10],r['landed_committer_time'][:10],r['all_changed_paths']] for r in move],'history')
    sub('Verified corrections')
    grid(['Authored','Author','Edit','Files','Removed wording → replacement'],
         [[r['date'][:10],r['author'],commit(r['repo'],r['sha']),len(r['paths']),r['removed']+' → '+r['added']] for r in h['reviews']],'history')
    add('These are selected patch-confirmed cases. The Domain Services edit includes the neighboring service directory. Some fixes restore an old name, others correct a feature, destination, or generated replacement. Total corrections across Microsoft documentation were not measured.')
    grid(['Before the bulk wave','In the correction parent','Writer restored','December wording'],
         [[*[x['surface'] for x in trace['stages']]] for trace in h['review_traces']],'history')
    sub('Pilot population and alignment')
    add(f'The before snapshot is the final Azure first-parent commit before the September wave cutoff. The after snapshot is the final first-parent merge at the December cutoff and includes the provisioning-agent correction. The draw uses seed {s["seed"]} and samples {s["sample_size"]} sorted paths uniformly without replacement from {s["eligible"]:,} eligible articles. Eligibility requires a direct publisher redirect to a present Entra Markdown file with the same basename and a unique source and destination. Media, includes, fragments and broad redirects are excluded. The seed and eligibility criteria were fixed before examining occurrence outcomes. {cmd("sources")} [Later merge used to verify the after cutoff]({link("MicrosoftDocs/"+EN,s["after_history_anchor"])}) [Sample and paths](../../data/checks/A/sample.json)')
    dates=[]
    for repo,rev in [(AZ,BEFORE),(EN,AFTER)]:
        dates.append([repo,git(repo,'log','-1','--format=%cI',rev).decode().strip(),commit(repo,rev)])
    grid(['Snapshot','Committer timestamp','SHA'],dates,'report')
    add('The census is case-insensitive over literal dictionary keys, including substrings inside identifiers. Repeated dictionary entries share a span. Each distinct span has a row. The headline counts use leftmost-longest non-overlapping spans so a feature and its contained product name do not vote twice. Separate long-name and parenthetical abbreviation spans both remain, even when they collapse to one name. [Occurrence ledger](../../data/checks/A/occurrences.jsonl.gz)')
    add('A sentence is delimited within a source line at terminal punctuation followed by whitespace. Code and metadata keep source-line units. The aligner pairs ordered sentences on a brand-normalized token skeleton, masks Markdown destinations for sentence matching, then seeks a mutual best match inside unmatched gaps. It requires token similarity of at least 0.74 and a 0.07 lead over alternatives. For the licensing table it joins unique SKU GUIDs, columns and individual plan GUIDs. Raw tokens within the paired unit locate the actual before and after span. Alignment uses neither the baseline prediction nor an exception label. '+cmd('pilot'))
    full = stats['all_distinct_spans']
    grid(['Fate or measure','Non-overlapping occurrences','All distinct spans'],
         [[f,fates[f],full['fates'][f]] for f in fates]+[['Automatically aligned',f'{aligned:,}/{n:,} ({gold["align_pct"]:.2f}%)',f'{full["aligned"]:,}/{full["n"]:,} ({full["align_pct"]:.2f}%)']],'pilot')
    add('Aligned means an old string survived at the mapped position or a new brand replaced it there. “Rewritten or removed” includes unresolved positions in paired sentences and sentences without a confident mate. A resolved cross-repository move remains eligible for term alignment. Unresolved file moves or deletions are excluded by the common-file sampling frame.')
    grid(['Paired by','Decisive occurrences'],list(gold['methods'].items()),'pilot')
    sub('Examples from the ledger')
    examples=[]
    def example(r,oldtext=None):
        fid=r['file']
        before=s['files'][fid][0]
        location='['+Path(before).name+']('+link('MicrosoftDocs/'+AZ,BEFORE,before)+'#L'+str(r['line'])+')'
        snippet = oldtext or r['old']
        assert snippet in r['sentence']
        observed=r['observed'] or ('Position unresolved' if r['after_sentence'] else 'Sentence unpaired')
        if r['rule_ids']:
            observed+=' ('+', '.join(r['rule_ids'])+')'
        examples.append([r['fate'],location,snippet,observed])
    for term in ['Azure AD Application Proxy','Azure AD Identity Protection','Azure Active Directory Premium P1']:
        example(next(r for r in primary if r['fate']=='renamed' and r['old']==term))
    for cond, snippet in [
        (lambda r:'SHELL' in r['rule_ids'],'Azure AD PowerShell module'),
        (lambda r:'ERR' in r['rule_ids'],'AADSTS50011'),
        (lambda r:r['structure']=='service plan identifier','AAD_BASIC'),
        (lambda r:r['structure']=='GUID substring','a229e768-961a-4401-aadb-11d836885c11')]:
        example(next(r for r in primary if r['fate']=='kept' and cond(r) and snippet in r['sentence']),snippet)
    for snippet in ['ms.custom: aaddev','select the **Azure Active Directory** service']:
        example(next(r for r in primary if r['fate']==UNRESOLVED and snippet in r['sentence']),snippet)
    examples.append([MISSING,'No example','All sampled files have verified destinations.','—'])
    grid(['Fate','Before location','Before excerpt','Observed span or alignment result'],examples,'report')
    sub('Naive baseline against the later text')
    add('Apply the longest literal dictionary match at each position, break equal-key ties by original order, and preserve protected spans. Replacement strings come directly from the extracted dictionary. The action comparison asks whether to change the string. The surface comparison also requires the observed replacement, case-insensitive. Whole-sentence comparisons are case-sensitive and include surrounding prose and markup. The last row separately applies the published post-transforms.')
    grid(['Comparison','Agreement','Denominator'],[
        ['Rename or keep',f'{gold["action_correct"]:,}/{aligned:,} ({gold["action_pct"]:.2f}%)','Decisive non-overlapping occurrences'],
        ['Replacement surface',f'{gold["surface_correct"]:,}/{gold["surface_n"]:,} ({gold["surface_pct"]:.2f}%)','Decisive occurrences with a projectable span'],
        ['Whole sentence',f'{stats["sentence_exact"]}/{stats["sentence_n"]:,} ({stats["sentence_pct"]:.2f}%)','Paired sentences containing at least one old-name hit'],
        ['Whole sentence with post-transforms',f'{stats["post_sentence_exact"]}/{stats["sentence_n"]:,} ({stats["post_sentence_pct"]:.2f}%)','Same paired sentences']],'pilot')
    grid(['Surface disagreement','Occurrences'],list(gold['disagreements'].items()),'pilot')
    section('Answer key design')
    add(f'Freeze {candidate_key:,} candidate before-snapshot occurrences for passage triage and {review} separate correction traces. The before-set contains {fates["renamed"]:,} observed renames, {mapped} supported keeps, and {guid} incidental matches inside GUIDs proposed as unrelated. Withhold {n-candidate_key} ambiguous or unsupported occurrences for adjudication. The intermediate examples test review on the erroneous published wording. In the original passages a known exception can correctly receive keep. {cmd("report")}')
    add('For each case freeze the two repository revisions and paths, before line and column, sentence, span, actual replacement or surviving literal, alignment method and exception ID. The ledger uses zero-based file IDs into the sample, one-based lines and columns, and zero-based half-open offsets within sentences. The correction traces include the pre-wave, erroneous, restored and December wordings with source positions. Release only the before passage and relevant glossary to the predictor. Reserve later text, repair commits and deterministic labels for scoring.')
    add('Score one prediction per non-overlapping source span. Report macro-F1 and per-class precision/recall on rename, keep and unrelated, replacement accuracy on rename, and named-rule accuracy on supported keeps. Report review recall separately on the correction traces. Also group documents by template and API cases by identifier, reporting group-macro scores alongside occurrence-micro scores. Missing predictions count as misses. Unmatched rewrites stay outside scoring until independently labeled. Final manually validated accuracy is not measured.')
    section('Intentional keep cases, confounds and risks')
    grid(['Named rule','Supported keeps','Share of all keeps'],
         [[k,v,f'{pct(v,kept):.2f}%'] for k,v in gold['kept_by_rule'].items()],'report')
    add('SHELL covers module and cmdlet names. ERR is grounded in the sample’s repair of the AADSTS prefix. API includes the String ID field documented as subscribedSku.skuPartNumber and uppercase machine plan names paired with GUIDs in the service-plan field. This last mapping is our interpretation of the no-breaking-changes and unchanged-API guidance. The pre-wave Graph resource links to the exact table, its child schema pairs servicePlanName with servicePlanId, and Microsoft’s cmdlet example filters on the literal machine names. Friendly display names and incidental hex substrings receive no API credit. The field matcher was added after inspecting the pilot. [Graph link to catalog]('+link('microsoftgraph/microsoft-graph-docs-contrib',GRAPH,'api-reference/v1.0/resources/subscribedsku.md')+') [Field definition]('+link('microsoftgraph/microsoft-graph-docs-contrib',GRAPH,'api-reference/v1.0/resources/serviceplaninfo.md')+') [Executable example]('+link('MicrosoftDocs/microsoftgraph-docs-powershell',PS,SAMPLE_CMDLET)+')')
    top, count = Counter(r['file'] for r in primary if r['fate']=='kept').most_common(1)[0]
    outside=[r for r in primary if r['fate']=='kept' and r['file']!=top]
    exact_names={'AAD_PREMIUM','AAD_PREMIUM_P2'}
    exact=sum(any(m.group() in exact_names and m.start()<=r['start']<m.end() for m in re.finditer(r'[A-Z][A-Z0-9_]+',r['sentence'])) for r in primary if r['fate']=='kept' and r['structure']=='service plan identifier')
    grid(['Sensitivity or concentration','Measured result'],[
        ['All supported keeps',f'{mapped}/{kept} ({gold["explained_pct"]:.2f}%)'],
        ['Count machine plan values only for the literals independently used in the cmdlet example',f'{gold["without_plan_field"]+exact}/{kept} ({pct(gold["without_plan_field"]+exact,kept):.2f}%)'],
        ['Omit the service-plan field, retain documented SKU String ID',f'{gold["without_plan_field"]}/{kept} ({pct(gold["without_plan_field"],kept):.2f}%)'],
        ['Lexical rules alone',f'{gold["lexical_only"]}/{kept} ({pct(gold["lexical_only"],kept):.2f}%)'],
        ['Largest source of kept strings',f'{count}/{kept} in {Path(s["files"][top][0]).name}'],
        ['Outside that document',f'{sum(bool(r["rule_ids"]) for r in outside)}/{len(outside)} kept explained'],
        ['Template concentration',f'{stats["saas_files"]}/{s["sample_size"]} sampled files are SaaS tutorials'],
        ['Literal census',f'{stats["files_with_hits"]}/{s["sample_size"]} files contain a hit, {guid} kept hits are inside GUIDs']],'report')
    add('Unchanged slugs, code comments and old keywords alone do not establish an author’s intent. The repeated API values explain why the literal threshold passes while coverage of distinct editorial decisions remains thin. The B2C service has a sibling source directory outside the draw. Plain on-premises Active Directory usually lacks an old cloud-name hit. The December snapshot incorporates observed fixes and still contains older terminology. No terminal state for the entire documentation collection was measured. The public guidance postdates part of the bulk wave, so the comparison is retrospective. Using the same dictionary to generate both predictions and gold would leak the answer.')
    section('Next steps')
    grid(['Work','Effort estimate'],[
        ['Adjudicate unsupported keeps and unresolved passages against surrounding paragraphs and Git diffs.','3 hours (estimate)'],
        ['Draw a separate sample across B2C, Graph, retired features and hybrid identity. Freeze the field matcher before inspecting outcomes.','2 hours (estimate)'],
        ['Deduplicate templates and identifiers, review the correction traces, then freeze the scoring split.','1 hour (estimate)']],'report')
    section('Reproduce')
    add('Run from the repository root with Python and Git supporting revision-pinned partial clone. The history clone excludes trees and blobs initially. Only the necessary subtrees are fetched with a blob filter, and only selected content is materialized. Warm-cache stage times below came from the recorded executions. Cold network runtime and authoring time were not measured.')
    timings=[]
    for stage in ['sources','history','rules','pilot']:
        tm=json.loads((RAW/EN/('time-'+stage+'.json')).read_text())
        timings.append([cmd(stage),f'{tm["seconds"]:.2f} s'])
    add(table(['Run in this order','Recorded elapsed time'],timings+[[cmd('report'),'Render tables and examples'],['`python3 scripts/data_checks/A_report.py --check`','Verify source hashes, full literal census and aligned coordinates']]))
    add(f'The commit-ready data occupies {size:,} bytes. `python3 scripts/data_checks/A_sources.py --discovery` refreshes navigation receipts when missing. Their response hashes may change on later dates. All pilot measurements use the pinned Git content. {cmd("report")}')
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    REPORT.write_text('\n\n'.join(text)+'\n')
    print(REPORT, outcome, gold['aligned'], gold['kept_explained'], '/', kept, 'freeze', candidate_key, '+', review)


if __name__=='__main__':
    start=time.monotonic()
    if sys.argv[1:]==['--check']:
        verify()
    else:
        render()
    print('Elapsed seconds',round(time.monotonic()-start,2))
