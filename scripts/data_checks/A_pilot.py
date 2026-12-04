"""Align publisher sentences and term positions, then score a separate literal baseline."""
import csv
import difflib
import gzip
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from A_sources import AFTER, ATTR, AZ, BEFORE, EN, OUT, RAW, dump, read_source, timed

# Word tokens retain source offsets. A brand token may collapse an explicit long-name/alias pair.
BRAND = re.compile(r'(?:Microsoft\s+)?Azure Active Directory(?:\s*\(Azure AD\))?|Azure AD|AAD|'
                   r'Microsoft Entra(?: ID\b)?|\bEntra(?: ID\b)?\b|\bME-ID\b|\bAD(?= Connect)|'
                   r'Active Directory Federation Services', re.I)
WORD = re.compile(r'\w+|[^\w\s]', re.UNICODE)
LINK = re.compile(r'(?<=\]\()[^\s)]+|(?<=source=")[^"]+|(?<=src=")[^"]+', re.I)
TOKEN = '<brand>'
UNRESOLVED = 'rewritten or removed'
MISSING = 'file moved or deleted'
SIMILARITY, MARGIN = .74, .07


def lex(text):
    words = []
    pos = 0
    for brand in BRAND.finditer(text):
        words.extend((x.start(), x.end(), x.group().casefold()) for x in WORD.finditer(text, pos, brand.start()))
        words.append((brand.start(), brand.end(), TOKEN))
        pos = brand.end()
    words.extend((x.start(), x.end(), x.group().casefold()) for x in WORD.finditer(text, pos))
    return words


@dataclass
class Sentence:
    line: int
    col: int
    text: str
    kind: str
    words: list
    key: tuple


def sentences(raw):
    result = []
    front = fence = False
    for line_no, line in enumerate(raw.splitlines(), 1):
        if line_no == 1 and line.strip() == '---':
            front = True
        elif front and line.strip() == '---':
            front = False
        if re.match(r'^\s*(`{3}|~{3})', line):
            fence = not fence
        kind = 'metadata' if front else 'code' if fence else 'markdown'
        # Keep a source line as the unit for code and metadata. Preserve sentence coordinates.
        parts = [line] if kind != 'markdown' else re.split(r'(?<=[.!?])(?=\s+\S)', line)
        offset = 0
        for part in parts:
            s = part.strip()
            if s:
                key = tuple(w[2] for w in lex(LINK.sub('DEST', s)))
                result.append(Sentence(line_no, offset + part.index(s), s, kind, lex(s), key))
            offset += len(part)
    return result


def match(a, b):
    return difflib.SequenceMatcher(None, a, b, autojunk=False)


def align(before, after):
    out = {}
    matcher = match([s.key for s in before], [s.key for s in after])
    for tag, i, ii, j, jj in matcher.get_opcodes():
        if tag == 'equal':
            for n in range(ii-i):
                out[i+n] = (j+n, 'ordered exact skeleton')
        elif tag == 'replace':
            # Mutual clear best within an ordered gap, allowing abstentions.
            choices_a, choices_b = defaultdict(list), defaultdict(list)
            for a in range(i, ii):
                for b in range(j, jj):
                    x, y = before[a], after[b]
                    if x.kind != y.kind:
                        continue
                    m = match(x.key, y.key)
                    if m.quick_ratio() < SIMILARITY-MARGIN:
                        continue
                    r = m.ratio()
                    choices_a[a].append((r, b))
                    choices_b[b].append((r, a))
            def clear(pairs):
                ranked = sorted(pairs, reverse=True)
                if ranked and ranked[0][0] >= SIMILARITY and (len(ranked) == 1 or ranked[0][0]-ranked[1][0] >= MARGIN):
                    return ranked[0][1]
                return None
            mutual = []
            for a, opts in choices_a.items():
                b = clear(opts)
                if b is not None and clear(choices_b[b]) == a:
                    mutual.append((a, b))
            for a, b in mutual:
                if all((a-ax)*(b-bx) >= 0 for ax, bx in mutual):
                    out[a] = (b, 'local mutual fuzzy')
    return out


class Vocabulary:
    def __init__(self):
        with (OUT / 'rename_dictionary.csv').open() as f:
            pairs = list(csv.DictReader(x for x in f if not x.startswith('#')))
        self.terms = {}
        for p in pairs:
            self.terms.setdefault(p['old'].casefold(), p['new'])
        self.patterns = [re.compile(re.escape(key), re.I) for key in self.terms]
        rules = json.loads((OUT / 'rename_rules.json').read_text())
        self.protect = [(row['rule_id'], re.compile(row['matching_hint'], re.I))
                        for row in rules['rules'] if row['kind'] == 'keep_span']
        self.post = sorted(rules['post_transforms'], key=lambda t: -len(t['old']))
        self.post_re = [(re.compile(re.escape(r['old']), re.I), r['new']) for r in self.post]

    def hits(self, text):
        hits = sorted({m.span() for rx in self.patterns for m in rx.finditer(text)},
                      key=lambda x: (x[0], -x[1]))
        end = -1
        for start, stop in hits:
            primary = start >= end
            if primary:
                end = stop
            yield start, stop, primary

    def protected(self, s):
        return [(m.start(), m.end(), k) for k, rx in self.protect for m in rx.finditer(s)]

    def postprocess(self, text):
        for rx, new in self.post_re:
            text = rx.sub(lambda _: new, text)
        return text


GUID_RX = re.compile(r'\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b', re.I)
TABLE_HEAD = '| Product name | String ID | GUID | Service plans included | Service plans included (friendly names) |'


def license_table(units):
    if not any('skuPartNumber' in s.text and 'String ID' in s.text for s in units):
        return {}
    header = next((i for i,s in enumerate(units) if s.text == TABLE_HEAD), None)
    if header is None:
        return {}
    result = {}
    for i in range(header+1, len(units)):
        cells = units[i].text.split('|')
        if len(cells) != 7:
            break
        key = cells[3].strip().lower()
        if GUID_RX.fullmatch(key):
            result[i] = key
    return result


def identifier_type(s, start, end, licensed_row):
    if any(m.start() <= start and end <= m.end() for m in GUID_RX.finditer(s)):
        return 'GUID substring'
    if licensed_row:
        col = s[:start].count('|')
        if col in (2,4):
            for m in re.finditer(r'(?<![A-Za-z0-9_])[A-Z][A-Z0-9_]+(?![A-Za-z0-9_])', s):
                if m.start() <= start and end <= m.end():
                    if col == 2:
                        return 'documented SKU API value'
                    pair = re.match(r'\s*\(([^)]+)\)', s[m.end():])
                    if pair and GUID_RX.fullmatch(pair[1]):
                        return 'service plan identifier'
    return None


def regions(s, table):
    if not table:
        return {'sentence': list(range(len(s.words)))}
    # Match entries within the same column and plan ID even when the list is reordered.
    result = {}
    for col,cell in enumerate(re.finditer(r'(?<=\|)[^|]+(?=\|)',s.text), 1):
        parts = [(str(col),cell.start(),cell.end())]
        if col in (4,5):
            parts = []
            for item in re.finditer(r'(?:^|<br\s*/?>)(.*?)(?=<br\s*/?>|$)', cell.group(), re.I):
                guid = GUID_RX.search(item[1])
                if guid:
                    parts.append((str(col)+'/'+guid[0].lower(),cell.start()+item.start(1),cell.start()+item.end(1)))
        for key,left,right in parts:
            if key in result:
                result[key] = []  # ambiguous duplicate
            else:
                result[key] = [i for i,(a,b,_) in enumerate(s.words) if left <= a and b <= right]
    return result


def position_map(s,t,table):
    pairs = {}
    before, after = regions(s,table), regions(t,table)
    for key in before.keys() & after.keys():
        a,b = before[key],after[key]
        matcher = match([s.words[i][2] for i in a],[t.words[i][2] for i in b])
        for l,r,n in matcher.get_matching_blocks():
            pairs.update((a[l+j],b[r+j]) for j in range(n))
    return pairs


def inspect_fate(src, tgt, start, end, mapping):
    if not tgt:
        return UNRESOLVED, None, None
    old = src.text[start:end]
    ids = [i for i,(l,r,_) in enumerate(src.words) if l < end and start < r]
    brand_ids = [i for i in ids if src.words[i][2] == TOKEN]
    if not brand_ids or any(i not in mapping for i in brand_ids):
        return UNRESOLVED, None, None
    anchor = mapping[brand_ids[0]]
    left, right, _ = tgt.words[anchor]
    # Check the actual old spelling at the aligned token (including an alias inside it).
    for m in re.finditer(re.escape(old), tgt.text, re.I):
        if m.start() < right and left < m.end():
            return 'kept', m.group(), m.span()
    replacement = tgt.text[left:right]
    if not re.search(r'Entra|ME-ID|Active Directory Federation Services', replacement, re.I):
        return UNRESOLVED, None, None
    # Project the old phrase endpoints from matched words. If the tail changed too,
    # use an adjacent matched boundary. Abstain from exact surface scoring if uncertain.
    first, last = ids[0], ids[-1]
    l = tgt.words[mapping[first]][0] if first in mapping else None
    r = tgt.words[mapping[last]][1] if last in mapping else None
    if l is None and first > 0 and first-1 in mapping:
        l = tgt.words[mapping[first-1]][1]
    if r is None and last+1 < len(src.words) and last+1 in mapping:
        r = tgt.words[mapping[last+1]][0]
    if first == 0 and l is None:
        l = 0
    if last+1 == len(src.words) and r is None:
        r = len(tgt.text)
    # Include adjacent inserted words within unchanged outside anchors. This
    # distinguishes e.g. an inserted 'Connect' from a bare family replacement.
    if r is not None and last+1 in mapping and src.words[last][1] <= end:
        boundary = tgt.words[mapping[last+1]][0]
        if boundary >= r and re.fullmatch(r'(?:\s+[\w-]+){1,5}\s*', tgt.text[r:boundary]):
            r = boundary
    if l is not None and first-1 in mapping and src.words[first][0] >= start:
        boundary = tgt.words[mapping[first-1]][1]
        if boundary <= l and re.fullmatch(r'\s*(?:[\w-]+\s+){1,5}', tgt.text[boundary:l]):
            l = boundary
    # The inserted family or product name is established, but some changed feature
    # phrases cannot be isolated without human judgment.
    if l is None or r is None or not (l <= left < right <= r):
        return 'renamed', None, None
    # Literal keys can end inside a plural or inflection. Leave a shared suffix
    # outside the replacement span, exactly as the literal baseline would.
    if src.words[last][2] != TOKEN and end < src.words[last][1]:
        suffix = src.text[end:src.words[last][1]]
        if tgt.text[l:r].casefold().endswith(suffix.casefold()):
            r -= len(suffix)
    while l < r and tgt.text[l].isspace():
        l += 1
    while l < r and tgt.text[r-1].isspace():
        r -= 1
    return 'renamed', tgt.text[l:r], (l,r)


def category(src, start, end):
    if src.kind != 'markdown':
        return src.kind
    for m in LINK.finditer(src.text):
        if m.start() <= start < m.end():
            return 'link or asset destination'
    if any(m.start() <= start < m.end() for m in re.finditer(r'https?://[^\s\])>]+', src.text)):
        return 'link or asset destination'
    if any(m.start() <= start < m.end() for m in re.finditer(r'`[^`]*`', src.text)):
        return 'inline code'
    if src.text.lower().startswith('<!--') or src.text.startswith('[!INCLUDE'):
        return 'source markup'
    if src.text.lstrip('*# ').lower().startswith(('alt-text=', ':::image', '![')):
        return 'image markup'
    return 'other Markdown'


def rows_for_file(fid, a, b, vocab, sentence_scores):
    before = sentences(read_source(AZ, BEFORE, a).decode('utf-8-sig'))
    after = sentences(read_source(EN, AFTER, b).decode('utf-8-sig'))
    alignment = align(before, after)
    old_table, new_table = license_table(before), license_table(after)
    old_freq, new_freq = Counter(old_table.values()), Counter(new_table.values())
    new_rows = {v:k for k,v in new_table.items()}
    if old_table and new_table:
        # Never pair two different products on prose similarity. Use a publisher ID
        # independent of the display name in just this documented table.
        alignment = {i: v for i,v in alignment.items() if i not in old_table and v[0] not in new_table}
        for i,key in old_table.items():
            if old_freq[key] == new_freq[key] == 1:
                alignment[i] = (new_rows[key], 'unique SKU GUID')
    for i, s in enumerate(before):
        hits = list(vocab.hits(s.text))
        if not hits:
            continue
        target, method = alignment.get(i, (None, 'unpaired'))
        t = after[target] if target is not None else None
        mapping = position_map(s,t,i in old_table) if t else {}
        protected = vocab.protected(s.text)
        edits = []
        for start, end, primary in hits:
            old = s.text[start:end]
            # A neighboring protected word inside a longer hit cannot protect an
            # unrelated brand. Require the protection to overlap the brand core itself.
            cores = [m for m in BRAND.finditer(s.text) if m.start() < end and start < m.end()]
            rule_ids = list(dict.fromkeys(k for l,r,k in protected if any(
                max(l,start,c.start()) < min(r,end,c.end()) for c in cores)))
            structure = identifier_type(s.text, start, end, i in old_table)
            if structure in ('documented SKU API value', 'service plan identifier') and 'API' not in rule_ids:
                rule_ids.append('API')
            prediction = old if rule_ids else vocab.terms[old.casefold()]
            fate, observed, span = inspect_fate(s, t, start, end, mapping)
            if primary:
                edits.append((start, end, prediction))
            yield dict(file=fid, line=s.line, column=s.col+start+1, sentence_col=s.col+1, start=start,
                       stop=end, primary=primary, old=old, sentence=s.text, after_line=t.line if t else None,
                       after_col=t.col+1 if t else None, after_sentence=t.text if t else None,
                       after_span=span, observed=observed, fate=fate, alignment=method,
                       rule_ids=rule_ids, structure=structure, prediction=prediction, context=category(s,start,end))
        predicted_sentence = s.text
        for start, end, prediction in reversed(edits):
            predicted_sentence = predicted_sentence[:start] + prediction + predicted_sentence[end:]
        if t:
            sentence_scores.append((predicted_sentence == t.text, vocab.postprocess(predicted_sentence) == t.text))


def pct(n, d):
    return round(100*n/d, 2) if d else None


def metrics(rows):
    counts = Counter(r['fate'] for r in rows)
    keep = [r for r in rows if r['fate'] == 'kept']
    aligned = [r for r in rows if r['fate'] in ('kept','renamed')]
    explained = [r for r in keep if r['rule_ids']]
    surface = [r for r in aligned if r['observed'] is not None]
    action_ok = sum(bool(r['rule_ids']) == (r['fate']=='kept') for r in aligned)
    text_ok = sum(r['prediction'].casefold()==r['observed'].casefold() for r in surface)
    disagree = Counter()
    for r in surface:
        if r['prediction'].casefold() == r['observed'].casefold():
            continue
        if r['fate'] == 'kept':
            k = 'changed a retained string'
        elif r['rule_ids']:
            k = 'protected a renamed string'
        elif r['prediction'] == 'Microsoft Entra ID' and r['observed'].casefold() == 'microsoft entra':
            k = 'product name predicted for family name'
        elif r['prediction'] == 'ME-ID':
            k = 'acronym predicted for a renamed string'
        else:
            k = 'other replacement wording'
        disagree[k] += 1
    return dict(n=len(rows), fates={k:counts[k] for k in ['renamed','kept',UNRESOLVED,MISSING]},
                aligned=len(aligned), align_pct=pct(len(aligned),len(rows)), kept_explained=len(explained),
                explained_pct=pct(len(explained),len(keep)),
                kept_by_rule=dict(Counter(r['rule_ids'][0] for r in explained).most_common()),
                kept_structure=dict(Counter(r['structure'] or 'other' for r in keep).most_common()),
                kept_sites=len({r['file'] for r in keep}),
                lexical_only=sum(bool(r['rule_ids']) and r['structure'] not in ('documented SKU API value','service plan identifier') for r in keep),
                without_plan_field=sum(bool(r['rule_ids']) and r['structure']!='service plan identifier' for r in keep),
                keep_context=dict(Counter(r['context'] for r in keep).most_common()),
                unmatched_keep_context=dict(Counter(r['context'] for r in keep if not r['rule_ids']).most_common()),
                methods=dict(Counter(r['alignment'] for r in aligned)), action_correct=action_ok,
                action_pct=pct(action_ok,len(aligned)), surface_n=len(surface), surface_correct=text_ok,
                surface_pct=pct(text_ok,len(surface)), disagreements=dict(disagree.most_common()))


def pilot():
    vocab = Vocabulary()
    sample = json.loads((OUT / 'sample.json').read_text())
    rows, sentence_scores = [], []
    for fid,(a,b) in enumerate(sample['files']):
        rows.extend(rows_for_file(fid,a,b,vocab,sentence_scores))
    primary = [r for r in rows if r['primary']]
    result = dict(attribution=ATTR, canonical=metrics(primary), all_distinct_spans=metrics(rows),
                  sentence_exact=sum(x for x,_ in sentence_scores), sentence_n=len(sentence_scores),
                  post_sentence_exact=sum(y for _,y in sentence_scores),
                  sentence_pct=pct(sum(x for x,_ in sentence_scores),len(sentence_scores)),
                  post_sentence_pct=pct(sum(y for _,y in sentence_scores),len(sentence_scores)),
                  files_with_hits=len({r['file'] for r in rows}), seed=sample['seed'],
                  saas_files=sum('/saas-apps/' in a for a,b in sample['files']))
    raw = ''.join(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n' for row in rows)
    (RAW / EN / 'occurrences.jsonl').write_text(raw)
    with (OUT / 'occurrences.jsonl.gz').open('wb') as dest:
        with gzip.GzipFile(filename='',fileobj=dest,mode='wb',mtime=0) as gz:
            gz.write(raw.encode())
    dump(OUT / 'pilot_stats.json', result)
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    timed('pilot', pilot)
