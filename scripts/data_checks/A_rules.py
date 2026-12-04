"""Extract and validate the rules against the two pinned Markdown articles."""
import csv
import re
from collections import Counter

from A_sources import ATTR, EN, GUIDE, HOW, NAME, OUT, URL, dump, read_source, sha, timed

BRAND = r'(?:Azure Active Directory(?:\s*\(Azure AD\))?|Azure AD|AAD)'
# ID, source, short exact quote, scope, matching expression or human matching hint.
# Only keep_span entries can explain an observed keep; a general caveat cannot.
SPECS = [
    ('AD', HOW, 'Don’t change instances of `Active Directory`', 'Windows Server AD and its related features', 'keep_span',
     r'(?<!Azure )\b(?:Windows Server )?Active Directory(?: Federation Services| Domain Services)?\b'),
    ('B2C', NAME, 'The name Azure AD B2C is not changing', 'Azure AD B2C service and name', 'keep_span', BRAND + r'\s+B2C\b'),
    ('LIB', NAME, 'Azure AD Authentication Library (ADAL)', 'ADAL and MSAL library names', 'keep_span',
     BRAND + r'\s+Authentication Library\b|\b(?:ADAL|MSAL|Microsoft Authentication Library)\b'),
    ('GRAPH', NAME, 'Azure Active Directory (Azure AD) Graph is deprecated', 'Azure AD Graph and Microsoft Graph', 'keep_span',
     BRAND + r'\s+Graph\b|\bMicrosoft Graph\b'),
    ('SHELL', NAME, 'Azure AD PowerShell module', 'PowerShell module names and cmdlet identifiers', 'keep_span',
     BRAND + r'\s+PowerShell\b|\b(?:AzureAD(?:Preview)?|MSOnline|Microsoft Graph PowerShell)\b|\b(?:Get|Set|New|Remove|Add|Update|Connect|Disconnect|Enable|Disable|Export|Import|Invoke|Restore|Revoke|Confirm|Register|Unregister|Test|Reset|Start|Stop|Grant|Clear|Select|Find)-(?:AzureAD|AAD|Msol|Mg)[a-z0-9]*\b'),
    ('SYNC', NAME, "DirSync and Azure AD Sync aren't supported", 'Retired Azure AD Sync and DirSync products', 'keep_span',
     BRAND + r'\s+Sync\b|\bDirSync\b'),
    ('RET', NAME, 'Any deprecated or retired functionality, feature, or service', 'Other named retired services', 'review',
     'Verify retirement and the exact product name as of the edit. No whole-sentence credit.'),
    ('ACCT', NAME, 'Work or school account', 'End-user account terminology and Microsoft account', 'keep_span',
     r'\b(?:Microsoft account|work or school account)\b'),
    ('PLATFORM', NAME, 'Microsoft identity platform', 'Identity platform name', 'keep_span', r'\bMicrosoft identity platform\b'),
    ('LOGIN', NAME, 'all existing login URLs', 'Existing sign-in endpoint address', 'keep_span',
     r'https?://(?:login\.(?:microsoftonline|windows|live)\.[\w.]+|[\w.-]+\.b2clogin\.com)/[^\s<>)\]]*'),
    ('API', NAME, 'APIs, PowerShell cmdlets', 'Named APIs and endpoint identifiers', 'keep_span',
     r'https?://(?:graph\.(?:microsoft|windows)\.[\w.]+|management\.azure\.com)/[^\s<>)\]]*|\b(?:AAD|AzureAD)[\w.]*\s+API\b'),
    ('DEV', NAME, "Identity developer and devops experiences aren't being renamed", 'Other developer tools and stable interfaces', 'review',
     'Resolve the identifier to a documented developer asset before crediting a keep.'),
    ('ERR', HOW, "Value = 'AADSTS'", 'AADSTS error prefix and numeric codes', 'keep_span', r'\bAADSTS\d*'),
    ('SHORTLINK', HOW, 'https?://aka.ms/', 'Short-link destinations guarded in the sample', 'keep_span',
     r'https?://aka\.ms/[a-z0-9/-]+'),
    ('RESOURCE', HOW, 'name=\\"', 'Resource names guarded by the sample', 'keep_span', r'\bname="[^"]*"'),
    ('COMPAT', HOW, "Don't make breaking changes.", 'Other compatibility-sensitive literals', 'review',
     'Prove that changing the literal breaks a consumer. A code fence or URL alone is insufficient.'),
    ('OLD', HOW, "It's okay to not rename old content.", 'Dated experiences such as videos and posts', 'review',
     'Require dated or archived material and a decision to preserve it.'),
    ('REACH', HOW, 'limited exposure to your end-users', 'Discretionary low-exposure content', 'review',
     'Requires audience evidence and editorial judgment.'),
    ('FORMER', HOW, 'formerly Azure Active Directory', 'Explicit former-name and transition notes', 'keep_span',
     r'(?:formerly(?: known as)?|previously known as)\s+' + BRAND + '|' + BRAND + r'\s+is now Microsoft Entra ID'),
    ('SUPPORT', NAME, 'Azure Active Directory/Microsoft Entra ID', 'Transitional UI support paths', 'keep_span',
     r'Azure Active Directory/Microsoft Entra ID'),
    ('FEATURE', HOW, "Don't replace all instances with Microsoft Entra ID.", 'Feature names use family attribution', 'rename_context',
     'Differentiate product, SKU, punctuation, following feature noun and possessive or article.'),
    ('SECOND', NAME, "You're not required to use the Microsoft Entra attribution with features.", 'Optional attribution and short second uses', 'rename_context',
     'Check glossary second uses, product/UI ID and feature context.'),
    ('ACRONYM', NAME, 'due to space limitations, use ME-ID', 'Conditional acronym replacement', 'rename_context',
     'Use the acronym only when space requires it.'),
    ('CASE', NAME, 'Only official product names are capitalized', 'Exceptions for Conditional Access and My * apps', 'rename_context',
     'Preserve listed proper names.'),
    ('SCOPE', HOW, 'ignoring .gitignored files', 'Sample only edits resx resources and skips ignored files', 'script_scope',
     'Filter files by extension and ignore patterns. The pilot adapts this to Markdown.'),
    ('REVIEW', HOW, 'you must review the outputs', 'Human review of the automated pass', 'review',
     'Treat the script as a baseline and check edge cases.'),
    ('IGNORE', HOW, 'docutune:ignore', 'Source-only suppression directive', 'source_markup',
     'A lint directive is structural metadata. Inspect its quoted terms separately.'),
    ('SERVICE', NAME, 'Licensing, terms, service-level agreements, product certifications', 'Commercial terms and service behavior stay the same', 'scope',
     'Names on plans change. No keep credit for a product mention in a pricing paragraph.'),
]
PAIR = re.compile(r"^\s*@\{ Key = '([^']*)'; Value = '([^']*)' \},?\s*$")


def extract(doc, array):
    region = doc.split('$' + array + ' = @(\n', 1)[1].split('\n)', 1)[0]
    return [PAIR.fullmatch(line).groups() for line in region.splitlines()]


def rules():
    data = {p: read_source(EN, GUIDE, p).decode('utf-8-sig') for p in [HOW, NAME]}
    base = URL + EN + '/blob/' + GUIDE + '/'
    entries = []
    for key, path, quote, what, typ, hint in SPECS:
        line = next(i for i, line in enumerate(data[path].splitlines(), 1) if quote in line)
        if typ == 'keep_span':
            re.compile(hint, re.I)
        entries.append(dict(rule_id=key, short_verbatim_text=quote, protects=what, kind=typ,
                            matching_hint=hint, source=path, line=line))
    pairs = extract(data[HOW], 'terminology')
    post = extract(data[HOW], 'postTransforms')
    dump(OUT / 'rename_rules.json', dict(attribution=ATTR, revision=GUIDE, sources=[base+HOW, base+NAME],
         rules=entries, field_matchers=[dict(rule_id='API', requires='A before table documents String ID as subscribedSku.skuPartNumber',
         applies_to='Match the String ID, or an uppercase service-plan identifier paired with its GUID in Service plans included. Exclude GUID substrings and friendly names.',
         evidence='The pinned subscribedSku schema links to this table. Its servicePlanInfo resource pairs ID and name; the cmdlet example filters the machine name. See source_manifest.tsv.')],
         post_transforms=[dict(order=i, old=a, new=b) for i, (a, b) in enumerate(post, 1)]))
    with (OUT / 'rename_dictionary.csv').open('w', newline='') as f:
        f.write('# ' + ATTR + '\n# Source: ' + base + HOW + '\n# Revision: ' + GUIDE + '\n')
        writer = csv.writer(f)
        writer.writerow(['order', 'old', 'new'])
        writer.writerows((i, a, b) for i, (a, b) in enumerate(pairs, 1))
    print('rules', len(entries), 'pairs', len(pairs), 'distinct keys', len(set(a.casefold() for a,b in pairs)),
          'post transforms', len(post), 'rule kinds', dict(Counter(r['kind'] for r in entries)))


if __name__ == '__main__':
    timed('rules', rules)
