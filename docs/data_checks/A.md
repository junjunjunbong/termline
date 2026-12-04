# Microsoft’s Azure AD rename in its own documentation

## Question

Can a glossary system apply Microsoft’s published naming guidance to a historical passage and predict which occurrence a writer renamed or retained? The observation is a term at a source position, paired with Microsoft’s later published wording. A second edit that undoes a replacement supplies stronger evidence of editorial intent.

## Verdict

**PATCH (reviewer decision; the measuring run proposed GO).** The sources, license and alignment are solid: Microsoft’s revisions provide 1,489 aligned decisions at 95.27% automatic alignment, and Microsoft’s own guidance is pinned. Two things keep this from GO. First, the keep criterion passes only through a field matcher written after inspecting the pilot; under the stricter reading fixed in advance it is 68/156 (43.59%), below the 50% threshold, and 113 of the 156 kept strings come from one licensing table. Second, the September wave was applied by one scripted tool, so most "renamed" labels record that tool’s output (a naive dictionary already agrees on 95.63% of rename-or-keep decisions). The human judgment we need sits in the later correction commits, of which only 7 were confirmed here. The patch is to mine those corrections across both repositories and freeze the matcher before looking (see Next steps). `python3 scripts/data_checks/A_pilot.py`

| Criterion | Threshold | Measured value | Result | Command |
| --- | --- | --- | --- | --- |
| Guidance | Pinned exceptions and full dictionary | 28 rule rows, 167 ordered entries at [1c8d3b300e](https://github.com/MicrosoftDocs/entra-docs/commit/1c8d3b300ec237f94cb825bfec96f179181ded27) | Pass | `python3 scripts/data_checks/A_rules.py` |
| Alignment | At least 70% | 1,489/1,563 (95.27%) | Pass | `python3 scripts/data_checks/A_pilot.py` |
| Retained strings | At least 30 kept and at least 50% explained | 156 kept; 91/156 (58.33%) with a matcher added after inspection, 68/156 (43.59%) without it | Fail as pre-decided (pass only with the post-hoc matcher) | `python3 scripts/data_checks/A_report.py` |
| License | Reuse with attribution | CC BY 4.0 for docs and MIT for code in the legal notices | Pass | `python3 scripts/data_checks/A_sources.py` |

Reviewer spot checks (2026-12-05): the pilot rerun reproduced `pilot_stats.json` exactly and `A_report.py --check` verified all 1,830 spans; the pinned guidance file fetched from GitHub has the same hash as the local copy and its terminology array has 167 entries; the correction patch [792d9860a7](https://github.com/MicrosoftDocs/azure-docs/commit/792d9860a78acaafc3daff180fb8a57a65472483) ("Undo replacing Azure AD with archived topics") restores "Azure AD Graph API" and "Azure AD PowerShell". The same file still reads "Microsoft Authentication Library to Microsoft Authentication Library update", a replacement artifact that survived review and is a candidate demo case.

## Sources

Microsoft Corporation and contributors supplied the documents and code. This pilot extracts dictionary entries, pairs excerpts, and adds automated labels. The notice accompanies the data. [Attribution and notices](../../data/checks/A/NOTICE.txt)

| Name | URL | Revision | License | SHA-256 or manifest |
| --- | --- | --- | --- | --- |
| Azure midyear article | [source](https://github.com/MicrosoftDocs/azure-docs/blob/92bbe12ce918ecb951a6298fc9c4e912ba0620f3/articles/active-directory/fundamentals/active-directory-whatis.md) | `92bbe12ce918ecb951a6298fc9c4e912ba0620f3` | [CC BY 4.0](https://github.com/MicrosoftDocs/azure-docs/blob/92bbe12ce918ecb951a6298fc9c4e912ba0620f3/ThirdPartyNotices.md), [MIT code](https://github.com/MicrosoftDocs/azure-docs/blob/92bbe12ce918ecb951a6298fc9c4e912ba0620f3/LICENSE-CODE) | File manifest |
| Azure before snapshot | [source](https://github.com/MicrosoftDocs/azure-docs/blob/03c69623a02d16b432f928c9b26bf9cd9d9d64ab/articles/active-directory/enterprise-users/licensing-service-plan-reference.md) | `03c69623a02d16b432f928c9b26bf9cd9d9d64ab` | [CC BY 4.0](https://github.com/MicrosoftDocs/azure-docs/blob/03c69623a02d16b432f928c9b26bf9cd9d9d64ab/ThirdPartyNotices.md), [MIT code](https://github.com/MicrosoftDocs/azure-docs/blob/03c69623a02d16b432f928c9b26bf9cd9d9d64ab/LICENSE-CODE) | File manifest |
| Azure publishing redirects | [source](https://github.com/MicrosoftDocs/azure-docs/blob/8aae8c357b26b3210a89ac5622d42faee4feffe7/.openpublishing.redirection.active-directory.json) | `8aae8c357b26b3210a89ac5622d42faee4feffe7` | [CC BY 4.0](https://github.com/MicrosoftDocs/azure-docs/blob/8aae8c357b26b3210a89ac5622d42faee4feffe7/ThirdPartyNotices.md), [MIT code](https://github.com/MicrosoftDocs/azure-docs/blob/8aae8c357b26b3210a89ac5622d42faee4feffe7/LICENSE-CODE) | File manifest |
| Intermediate, before correction | [source](https://github.com/MicrosoftDocs/azure-docs/blob/5d6e15ae7cf9843195496811fa5bce8cf29110ac/articles/active-directory/fundamentals/what-is-deprecated.md) | `5d6e15ae7cf9843195496811fa5bce8cf29110ac` | [CC BY 4.0](https://github.com/MicrosoftDocs/azure-docs/blob/5d6e15ae7cf9843195496811fa5bce8cf29110ac/ThirdPartyNotices.md), [MIT code](https://github.com/MicrosoftDocs/azure-docs/blob/5d6e15ae7cf9843195496811fa5bce8cf29110ac/LICENSE-CODE) | File manifest |
| Azure correction | [source](https://github.com/MicrosoftDocs/azure-docs/blob/792d9860a78acaafc3daff180fb8a57a65472483/articles/active-directory/fundamentals/what-is-deprecated.md) | `792d9860a78acaafc3daff180fb8a57a65472483` | [CC BY 4.0](https://github.com/MicrosoftDocs/azure-docs/blob/792d9860a78acaafc3daff180fb8a57a65472483/ThirdPartyNotices.md), [MIT code](https://github.com/MicrosoftDocs/azure-docs/blob/792d9860a78acaafc3daff180fb8a57a65472483/LICENSE-CODE) | File manifest |
| Entra after snapshot | [source](https://github.com/MicrosoftDocs/entra-docs/blob/e1f0a7113ebe68a6fa26d12ebc92397b06e92b88/docs/identity/users/licensing-service-plan-reference.md) | `e1f0a7113ebe68a6fa26d12ebc92397b06e92b88` | [CC BY 4.0](https://github.com/MicrosoftDocs/entra-docs/blob/e1f0a7113ebe68a6fa26d12ebc92397b06e92b88/ThirdPartyNotices.md), [MIT code](https://github.com/MicrosoftDocs/entra-docs/blob/e1f0a7113ebe68a6fa26d12ebc92397b06e92b88/LICENSE-CODE) | File manifest |
| Entra guidance and companion | [source](https://github.com/MicrosoftDocs/entra-docs/blob/1c8d3b300ec237f94cb825bfec96f179181ded27/docs/fundamentals/how-to-rename-azure-ad.md) | `1c8d3b300ec237f94cb825bfec96f179181ded27` | [CC BY 4.0](https://github.com/MicrosoftDocs/entra-docs/blob/1c8d3b300ec237f94cb825bfec96f179181ded27/ThirdPartyNotices.md), [MIT code](https://github.com/MicrosoftDocs/entra-docs/blob/1c8d3b300ec237f94cb825bfec96f179181ded27/LICENSE-CODE) | File manifest |
| Graph resource definitions | [source](https://github.com/microsoftgraph/microsoft-graph-docs-contrib/blob/84873da1f409c5a0f5e90ebb08aa586f2b1cc945/api-reference/v1.0/resources/subscribedsku.md) | `84873da1f409c5a0f5e90ebb08aa586f2b1cc945` | [CC BY 4.0](https://github.com/microsoftgraph/microsoft-graph-docs-contrib/blob/84873da1f409c5a0f5e90ebb08aa586f2b1cc945/LICENSE), [MIT code](https://github.com/microsoftgraph/microsoft-graph-docs-contrib/blob/84873da1f409c5a0f5e90ebb08aa586f2b1cc945/LICENSE-CODE) | File manifest |
| Graph cmdlet example | [source](https://github.com/MicrosoftDocs/microsoftgraph-docs-powershell/blob/de39c0d41be78cd922b0d251378b2df686b3ad6f/microsoftgraph/graph-powershell-1.0/Microsoft.Graph.Users.Actions/Set-MgUserLicense.md) | `de39c0d41be78cd922b0d251378b2df686b3ad6f` | [CC BY 4.0](https://github.com/MicrosoftDocs/microsoftgraph-docs-powershell/blob/de39c0d41be78cd922b0d251378b2df686b3ad6f/LICENSE), [MIT code](https://github.com/MicrosoftDocs/microsoftgraph-docs-powershell/blob/de39c0d41be78cd922b0d251378b2df686b3ad6f/LICENSE-CODE) | File manifest |
| Azure edit history | [Git tree](https://github.com/MicrosoftDocs/azure-docs/commit/8aae8c357b26b3210a89ac5622d42faee4feffe7) | 8aae8c357b26b3210a89ac5622d42faee4feffe7 | Azure notices as above | 605f5af65139f345e3ad5006f70515f4728aecb04871ec0d33d4aff7a8604253 |
| Review and bulk patches | [Per-patch URLs, revisions and hashes](../../data/checks/A/history_evidence.json) | Individual Git SHAs | Corresponding repository notices | Per-patch SHA-256 |

File manifest SHA-256 is `3b4fa8de656e1b0bd4a9c47fce50689d648b4b2207db15686d5062109b1eca82`. Each row gives the repository, revision, individual file hash and path. Use them to construct a GitHub blob URL. The separate history path manifest is regenerated under `data/raw/azure-docs/`. `python3 scripts/data_checks/A_sources.py` `python3 scripts/data_checks/A_history.py` [File manifest](../../data/checks/A/source_manifest.tsv)

The Entra root LICENSE contains the MIT text at the selected revisions. Its ThirdPartyNotices expressly grants CC BY 4.0 for documentation and MIT for code. Both grants permit attributed reuse. The accompanying notice preserves the MIT terms and identifies adaptations. `python3 scripts/data_checks/A_sources.py` [Entra LICENSE](https://github.com/MicrosoftDocs/entra-docs/blob/1c8d3b300ec237f94cb825bfec96f179181ded27/LICENSE) [Entra legal notice](https://github.com/MicrosoftDocs/entra-docs/blob/1c8d3b300ec237f94cb825bfec96f179181ded27/ThirdPartyNotices.md)

The live Learn pages and GitHub discovery requests were used to locate sources. Dated URLs and response hashes are separate from the immutable measurement inputs. [Discovery receipts](../../data/checks/A/discovery.tsv) [Rename guidance](https://learn.microsoft.com/en-us/entra/fundamentals/how-to-rename-azure-ad) [Name change](https://learn.microsoft.com/en-us/entra/fundamentals/new-name)

## Findings

### Guidance and extraction

The how-to delegates exceptions to the companion’s “What names aren’t changing?” table. The extracted rows identify their source line, scope and matching hint. Human-judgment clauses such as limited exposure or archived content never explain an entire page automatically. Compatibility rules apply to the matched identifier. [Pinned how-to](https://github.com/MicrosoftDocs/entra-docs/blob/1c8d3b300ec237f94cb825bfec96f179181ded27/docs/fundamentals/how-to-rename-azure-ad.md) [Pinned companion](https://github.com/MicrosoftDocs/entra-docs/blob/1c8d3b300ec237f94cb825bfec96f179181ded27/docs/fundamentals/new-name.md)

| Measure | Result | Command |
| --- | --- | --- |
| PowerShell terminology array | 167 rows in original order, 152 distinct case-insensitive keys | `python3 scripts/data_checks/A_rules.py` |
| Separate post-transform array | 23 repairs, stored separately in source order | `python3 scripts/data_checks/A_rules.py` |
| Rules | 15 keep span, 6 review, 4 rename context, 1 script scope, 1 source markup, 1 scope | `python3 scripts/data_checks/A_rules.py` |
| Conflicting AAD entries | row 26 → ME-ID, row 136 → Microsoft Entra ID | `python3 scripts/data_checks/A_rules.py` |

| Guidance milestone | Authored date | Revision | Command |
| --- | --- | --- | --- |
| Updated the naming guidance and added new article on renaming Azure AD | 2023-09-14 | [714dfb87b2](https://github.com/MicrosoftDocs/entra-docs/commit/714dfb87b21c15f280700572b02d1bff9bb13621) | `python3 scripts/data_checks/A_history.py` |
| Added sample PowerShell script | 2023-09-27 | [bbe1c55f77](https://github.com/MicrosoftDocs/entra-docs/commit/bbe1c55f77b31340691e6e6a66dd4e1c4b0d9cdd) | `python3 scripts/data_checks/A_history.py` |
| Update regex in how-to-rename-azure-ad.md | 2023-10-03 | [cca90a676d](https://github.com/MicrosoftDocs/entra-docs/commit/cca90a676db13a284282e4ae18dabaf721776df8) | `python3 scripts/data_checks/A_history.py` |
| Scrubbed incorrect reference to portal | 2023-10-26 | [45b15f1f70](https://github.com/MicrosoftDocs/entra-docs/commit/45b15f1f70368ea0238375453d0e3e7b736c4791) | `python3 scripts/data_checks/A_history.py` |
| (AzureCXP) fixes MicrosoftDocs/azure-docs#16 | 2023-12-07 | [1c8d3b300e](https://github.com/MicrosoftDocs/entra-docs/commit/1c8d3b300ec237f94cb825bfec96f179181ded27) | `python3 scripts/data_checks/A_history.py` |

### Edit waves, writers and migration

The July snapshot contains the identity articles under `articles/active-directory`. The bulk table covers non-merge original Azure commits reachable from the October history tip with DocuTune or bulk and rebrand in the subject and a change under that directory. Authored dates use author-local time. Landing dates use the first Azure first-parent commit whose ancestry contains the edit. Files are distinct within each day and can recur. The CSV records every measured SHA, author, landing SHA, time, and both whole-repository and scoped file counts. `python3 scripts/data_checks/A_history.py` [Commit ledger](../../data/checks/A/history.csv)

| Authored | Landed | Author | Edit commits | Distinct paths under old root | Example edit | Command |
| --- | --- | --- | --- | --- | --- | --- |
| 2023-08-23 | 2023-09-14 | Alex Buck | 1 | 2 | [c2e83d84a0](https://github.com/MicrosoftDocs/azure-docs/commit/c2e83d84a0cbe81e59172cfb009d88b7ff06751d) | `python3 scripts/data_checks/A_history.py` |
| 2023-09-18 | 2023-09-20, 2023-09-21 | Alex Buck | 54 | 1,686 | [dc94578599](https://github.com/MicrosoftDocs/azure-docs/commit/dc9457859940606119a95a025b0da9a489f0b3b3) | `python3 scripts/data_checks/A_history.py` |
| 2023-09-20 | 2023-09-20, 2023-09-21 | Alex Buck | 45 | 1,795 | [d75bde203d](https://github.com/MicrosoftDocs/azure-docs/commit/d75bde203def144f1fa5fa247d11e5243afac9ee) | `python3 scripts/data_checks/A_history.py` |
| 2023-09-21 | 2023-09-21 | Alex Buck | 2 | 49 | [b15b1f6467](https://github.com/MicrosoftDocs/azure-docs/commit/b15b1f6467bf517b16916a835e70989eb25f63a2) | `python3 scripts/data_checks/A_history.py` |
| 2023-09-29 | 2023-09-29 | Alex Buck | 1 | 2 | [a569f47340](https://github.com/MicrosoftDocs/azure-docs/commit/a569f47340a816a4ec4c9ce329364d98e98b373f) | `python3 scripts/data_checks/A_history.py` |
| 2023-10-12 | 2023-10-12 | Bill Mathers | 1 | 47 | [444b5c124a](https://github.com/MicrosoftDocs/azure-docs/commit/444b5c124a2e31e2e296e8dc9fa14818c19161cd) | `python3 scripts/data_checks/A_history.py` |
| 2023-10-16 | 2023-10-17 | Alex Buck | 3 | 64 | [67727cbde5](https://github.com/MicrosoftDocs/azure-docs/commit/67727cbde57a982da83518f6c74a0cb4ead0a3ff) | `python3 scripts/data_checks/A_history.py` |

The main September wave reached 3,481 distinct files in the old identity directory across 101 edit commits. The first-parent landings were September 20 and 21. `python3 scripts/data_checks/A_report.py`

The August batch standardized formatting. In the sampled September bulk patch, 582/607 removed lines contain an old name and 601/633 added lines contain “Microsoft Entra.” The repeated tool name, author and substitutions support scripted editing. Git does not identify who ran the tool or reviewed each change. `python3 scripts/data_checks/A_history.py` [Bulk diff](https://github.com/MicrosoftDocs/azure-docs/commit/dc9457859940606119a95a025b0da9a489f0b3b3.patch)

John Flores’s deletion touched 12,410 paths under the old root. The redirect file maps source paths to Entra Learn destinations. Earlier edits survived in rewritten form in Entra history. For example, the Azure and Entra copies of the portal revert have the same author, authored time and byte-identical added/removed lines under different paths and commit IDs. No universal SHA mapping was established. `python3 scripts/data_checks/A_history.py` [Deletion](https://github.com/MicrosoftDocs/azure-docs/commit/9ae8b34890b0a22fd515bc70322ae7068171ab14) [Azure patch](https://github.com/MicrosoftDocs/azure-docs/commit/a80b17445035c50191786f43c1e6c97c8d85c3d1.patch) [Entra patch](https://github.com/MicrosoftDocs/entra-docs/commit/610c3c15dd1bd9db91d398b4a05114471759b537.patch)

| Migration edit | Author | Authored | Landed | Files in repository | Command |
| --- | --- | --- | --- | --- | --- |
| [ed1cf976ed](https://github.com/MicrosoftDocs/azure-docs/commit/ed1cf976ed370d2be48440d812b208ad1a7e47b5) | John Flores | 2023-10-20 | 2023-10-23 | 1 | `python3 scripts/data_checks/A_history.py` |
| [9ae8b34890](https://github.com/MicrosoftDocs/azure-docs/commit/9ae8b34890b0a22fd515bc70322ae7068171ab14) | John Flores | 2023-10-23 | 2023-10-23 | 12410 | `python3 scripts/data_checks/A_history.py` |

### Verified corrections

| Authored | Author | Edit | Files | Removed wording → replacement | Command |
| --- | --- | --- | --- | --- | --- |
| 2023-09-18 | Ken Withee | [a80b174450](https://github.com/MicrosoftDocs/azure-docs/commit/a80b17445035c50191786f43c1e6c97c8d85c3d1) | 1 | Microsoft Entra admin center → Azure portal | `python3 scripts/data_checks/A_history.py` |
| 2023-09-21 | Justinha | [33ba1d054f](https://github.com/MicrosoftDocs/azure-docs/commit/33ba1d054f20b53db96cd008e2fd443993fb9e09) | 8 | Microsoft Entra DS → Domain Services | `python3 scripts/data_checks/A_history.py` |
| 2023-10-03 | Lori Eide | [792d9860a7](https://github.com/MicrosoftDocs/azure-docs/commit/792d9860a78acaafc3daff180fb8a57a65472483) | 5 | Microsoft Entra ID Graph API → Azure AD Graph API | `python3 scripts/data_checks/A_history.py` |
| 2023-10-16 | John Flores | [84ec527edf](https://github.com/MicrosoftDocs/entra-docs/commit/84ec527edfe8b5e0c5868f48c2e67ba83be81297) | 4 | Azure Identity Protection → Microsoft Entra ID Protection | `python3 scripts/data_checks/A_history.py` |
| 2023-12-06 | Christer Ljung | [74de171e37](https://github.com/MicrosoftDocs/entra-docs/commit/74de171e37d0323622ad7d051ba3d29b6d107043) | 1 | how-can-i-check-my-azure-ad-tenants-region → how-can-i-check-my-microsoft-entra-tenants-region | `python3 scripts/data_checks/A_history.py` |
| 2023-10-26 | Celeste de Guzman | [45b15f1f70](https://github.com/MicrosoftDocs/entra-docs/commit/45b15f1f70368ea0238375453d0e3e7b736c4791) | 1 | Microsoft Entra portal → Microsoft Entra admin center | `python3 scripts/data_checks/A_history.py` |
| 2023-12-13 | Bill Mathers | [e8e6e4896d](https://github.com/MicrosoftDocs/entra-docs/commit/e8e6e4896d291c2f924527ddc5702e927fb057c0) | 3 | Microsoft Entra Connect cloud provisioning agent → Microsoft Entra Provisioning Agent | `python3 scripts/data_checks/A_history.py` |

These are selected patch-confirmed cases. The Domain Services edit includes the neighboring service directory. Some fixes restore an old name, others correct a feature, destination, or generated replacement. Total corrections across Microsoft documentation were not measured.

| Before the bulk wave | In the correction parent | Writer restored | December wording | Command |
| --- | --- | --- | --- | --- |
| Azure AD Graph API | Microsoft Entra ID Graph API | Azure AD Graph API | Azure AD Graph API | `python3 scripts/data_checks/A_history.py` |
| Azure AD PowerShell and MSOnline PowerShell | Microsoft Entra ID PowerShell and MSOnline PowerShell | Azure AD PowerShell and MSOnline PowerShell | Azure AD PowerShell and MSOnline PowerShell | `python3 scripts/data_checks/A_history.py` |
| Azure AD MFA Server | Microsoft Entra ID MFA Server | Azure AD MFA Server | Azure Multifactor Authentication Server | `python3 scripts/data_checks/A_history.py` |

### Pilot population and alignment

The before snapshot is the final Azure first-parent commit before the September wave cutoff. The after snapshot is the final first-parent merge at the December cutoff and includes the provisioning-agent correction. The draw uses seed 2023 and samples 60 sorted paths uniformly without replacement from 3,589 eligible articles. Eligibility requires a direct publisher redirect to a present Entra Markdown file with the same basename and a unique source and destination. Media, includes, fragments and broad redirects are excluded. The seed and eligibility criteria were fixed before examining occurrence outcomes. `python3 scripts/data_checks/A_sources.py` [Later merge used to verify the after cutoff](https://github.com/MicrosoftDocs/entra-docs/commit/a4952e285aa4e60abf35d6ba9d135f4589efcb82) [Sample and paths](../../data/checks/A/sample.json)

| Snapshot | Committer timestamp | SHA | Command |
| --- | --- | --- | --- |
| azure-docs | 2023-09-17T19:43:03Z | [03c69623a0](https://github.com/MicrosoftDocs/azure-docs/commit/03c69623a02d16b432f928c9b26bf9cd9d9d64ab) | `python3 scripts/data_checks/A_report.py` |
| entra-docs | 2023-12-15T16:27:02-06:00 | [e1f0a7113e](https://github.com/MicrosoftDocs/entra-docs/commit/e1f0a7113ebe68a6fa26d12ebc92397b06e92b88) | `python3 scripts/data_checks/A_report.py` |

The census is case-insensitive over literal dictionary keys, including substrings inside identifiers. Repeated dictionary entries share a span. Each distinct span has a row. The headline counts use leftmost-longest non-overlapping spans so a feature and its contained product name do not vote twice. Separate long-name and parenthetical abbreviation spans both remain, even when they collapse to one name. [Occurrence ledger](../../data/checks/A/occurrences.jsonl.gz)

A sentence is delimited within a source line at terminal punctuation followed by whitespace. Code and metadata keep source-line units. The aligner pairs ordered sentences on a brand-normalized token skeleton, masks Markdown destinations for sentence matching, then seeks a mutual best match inside unmatched gaps. It requires token similarity of at least 0.74 and a 0.07 lead over alternatives. For the licensing table it joins unique SKU GUIDs, columns and individual plan GUIDs. Raw tokens within the paired unit locate the actual before and after span. Alignment uses neither the baseline prediction nor an exception label. `python3 scripts/data_checks/A_pilot.py`

| Fate or measure | Non-overlapping occurrences | All distinct spans | Command |
| --- | --- | --- | --- |
| renamed | 1333 | 1590 | `python3 scripts/data_checks/A_pilot.py` |
| kept | 156 | 156 | `python3 scripts/data_checks/A_pilot.py` |
| rewritten or removed | 74 | 84 | `python3 scripts/data_checks/A_pilot.py` |
| file moved or deleted | 0 | 0 | `python3 scripts/data_checks/A_pilot.py` |
| Automatically aligned | 1,489/1,563 (95.27%) | 1,746/1,830 (95.41%) | `python3 scripts/data_checks/A_pilot.py` |

Aligned means an old string survived at the mapped position or a new brand replaced it there. “Rewritten or removed” includes unresolved positions in paired sentences and sentences without a confident mate. A resolved cross-repository move remains eligible for term alignment. Unresolved file moves or deletions are excluded by the common-file sampling frame.

| Paired by | Decisive occurrences | Command |
| --- | --- | --- |
| ordered exact skeleton | 1051 | `python3 scripts/data_checks/A_pilot.py` |
| local mutual fuzzy | 222 | `python3 scripts/data_checks/A_pilot.py` |
| unique SKU GUID | 216 | `python3 scripts/data_checks/A_pilot.py` |

### Examples from the ledger

| Fate | Before location | Before excerpt | Observed span or alignment result | Command |
| --- | --- | --- | --- | --- |
| renamed | [application-proxy-application-gateway-waf.md](https://github.com/MicrosoftDocs/azure-docs/blob/03c69623a02d16b432f928c9b26bf9cd9d9d64ab/articles/active-directory/app-proxy/application-proxy-application-gateway-waf.md#L25) | Azure AD Application Proxy | Microsoft Entra application proxy | `python3 scripts/data_checks/A_report.py` |
| renamed | [troubleshoot-mac-sso-extension-plugin.md](https://github.com/MicrosoftDocs/azure-docs/blob/03c69623a02d16b432f928c9b26bf9cd9d9d64ab/articles/active-directory/devices/troubleshoot-mac-sso-extension-plugin.md#L762) | Azure AD Identity Protection | Microsoft Entra ID Protection | `python3 scripts/data_checks/A_report.py` |
| renamed | [licensing-service-plan-reference.md](https://github.com/MicrosoftDocs/azure-docs/blob/03c69623a02d16b432f928c9b26bf9cd9d9d64ab/articles/active-directory/enterprise-users/licensing-service-plan-reference.md#L46) | Azure Active Directory Premium P1 | Microsoft Entra ID P1 | `python3 scripts/data_checks/A_report.py` |
| kept | [powershell-get-all-app-proxy-apps-basic.md](https://github.com/MicrosoftDocs/azure-docs/blob/03c69623a02d16b432f928c9b26bf9cd9d9d64ab/articles/active-directory/app-proxy/scripts/powershell-get-all-app-proxy-apps-basic.md#L40) | Azure AD PowerShell module | Azure AD (SHELL) | `python3 scripts/data_checks/A_report.py` |
| kept | [quickstart-v2-netcore-daemon.md](https://github.com/MicrosoftDocs/azure-docs/blob/03c69623a02d16b432f928c9b26bf9cd9d9d64ab/articles/active-directory/develop/quickstart-v2-netcore-daemon.md#L78) | AADSTS50011 | AAD (ERR) | `python3 scripts/data_checks/A_report.py` |
| kept | [licensing-service-plan-reference.md](https://github.com/MicrosoftDocs/azure-docs/blob/03c69623a02d16b432f928c9b26bf9cd9d9d64ab/articles/active-directory/enterprise-users/licensing-service-plan-reference.md#L45) | AAD_BASIC | AAD (API) | `python3 scripts/data_checks/A_report.py` |
| kept | [how-to-mfa-additional-context.md](https://github.com/MicrosoftDocs/azure-docs/blob/03c69623a02d16b432f928c9b26bf9cd9d9d64ab/articles/active-directory/authentication/how-to-mfa-additional-context.md#L196) | a229e768-961a-4401-aadb-11d836885c11 | aad | `python3 scripts/data_checks/A_report.py` |
| rewritten or removed | [custom-extension-troubleshoot.md](https://github.com/MicrosoftDocs/azure-docs/blob/03c69623a02d16b432f928c9b26bf9cd9d9d64ab/articles/active-directory/develop/custom-extension-troubleshoot.md#L15) | ms.custom: aaddev | Sentence unpaired | `python3 scripts/data_checks/A_report.py` |
| rewritten or removed | [archie-tutorial.md](https://github.com/MicrosoftDocs/azure-docs/blob/03c69623a02d16b432f928c9b26bf9cd9d9d64ab/articles/active-directory/saas-apps/archie-tutorial.md#L44) | select the **Azure Active Directory** service | Sentence unpaired | `python3 scripts/data_checks/A_report.py` |
| file moved or deleted | No example | All sampled files have verified destinations. | — | `python3 scripts/data_checks/A_report.py` |

### Naive baseline against the later text

Apply the longest literal dictionary match at each position, break equal-key ties by original order, and preserve protected spans. Replacement strings come directly from the extracted dictionary. The action comparison asks whether to change the string. The surface comparison also requires the observed replacement, case-insensitive. Whole-sentence comparisons are case-sensitive and include surrounding prose and markup. The last row separately applies the published post-transforms.

| Comparison | Agreement | Denominator | Command |
| --- | --- | --- | --- |
| Rename or keep | 1,424/1,489 (95.63%) | Decisive non-overlapping occurrences | `python3 scripts/data_checks/A_pilot.py` |
| Replacement surface | 653/1,489 (43.85%) | Decisive occurrences with a projectable span | `python3 scripts/data_checks/A_pilot.py` |
| Whole sentence | 354/1,206 (29.35%) | Paired sentences containing at least one old-name hit | `python3 scripts/data_checks/A_pilot.py` |
| Whole sentence with post-transforms | 392/1,206 (32.50%) | Same paired sentences | `python3 scripts/data_checks/A_pilot.py` |

| Surface disagreement | Occurrences | Command |
| --- | --- | --- |
| product name predicted for family name | 763 | `python3 scripts/data_checks/A_pilot.py` |
| changed a retained string | 65 | `python3 scripts/data_checks/A_pilot.py` |
| other replacement wording | 8 | `python3 scripts/data_checks/A_pilot.py` |

## Answer key design

Freeze 1,452 candidate before-snapshot occurrences for passage triage and 3 separate correction traces. The before-set contains 1,333 observed renames, 91 supported keeps, and 28 incidental matches inside GUIDs proposed as unrelated. Withhold 111 ambiguous or unsupported occurrences for adjudication. The intermediate examples test review on the erroneous published wording. In the original passages a known exception can correctly receive keep. `python3 scripts/data_checks/A_report.py`

For each case freeze the two repository revisions and paths, before line and column, sentence, span, actual replacement or surviving literal, alignment method and exception ID. The ledger uses zero-based file IDs into the sample, one-based lines and columns, and zero-based half-open offsets within sentences. The correction traces include the pre-wave, erroneous, restored and December wordings with source positions. Release only the before passage and relevant glossary to the predictor. Reserve later text, repair commits and deterministic labels for scoring.

Score one prediction per non-overlapping source span. Report macro-F1 and per-class precision/recall on rename, keep and unrelated, replacement accuracy on rename, and named-rule accuracy on supported keeps. Report review recall separately on the correction traces. Also group documents by template and API cases by identifier, reporting group-macro scores alongside occurrence-micro scores. Missing predictions count as misses. Unmatched rewrites stay outside scoring until independently labeled. Final manually validated accuracy is not measured.

## Intentional keep cases, confounds and risks

| Named rule | Supported keeps | Share of all keeps | Command |
| --- | --- | --- | --- |
| API | 86 | 55.13% | `python3 scripts/data_checks/A_report.py` |
| SHELL | 4 | 2.56% | `python3 scripts/data_checks/A_report.py` |
| ERR | 1 | 0.64% | `python3 scripts/data_checks/A_report.py` |

SHELL covers module and cmdlet names. ERR is grounded in the sample’s repair of the AADSTS prefix. API includes the String ID field documented as subscribedSku.skuPartNumber and uppercase machine plan names paired with GUIDs in the service-plan field. This last mapping is our interpretation of the no-breaking-changes and unchanged-API guidance. The pre-wave Graph resource links to the exact table, its child schema pairs servicePlanName with servicePlanId, and Microsoft’s cmdlet example filters on the literal machine names. Friendly display names and incidental hex substrings receive no API credit. The field matcher was added after inspecting the pilot. [Graph link to catalog](https://github.com/microsoftgraph/microsoft-graph-docs-contrib/blob/84873da1f409c5a0f5e90ebb08aa586f2b1cc945/api-reference/v1.0/resources/subscribedsku.md) [Field definition](https://github.com/microsoftgraph/microsoft-graph-docs-contrib/blob/84873da1f409c5a0f5e90ebb08aa586f2b1cc945/api-reference/v1.0/resources/serviceplaninfo.md) [Executable example](https://github.com/MicrosoftDocs/microsoftgraph-docs-powershell/blob/de39c0d41be78cd922b0d251378b2df686b3ad6f/microsoftgraph/graph-powershell-1.0/Microsoft.Graph.Users.Actions/Set-MgUserLicense.md)

| Sensitivity or concentration | Measured result | Command |
| --- | --- | --- |
| All supported keeps | 91/156 (58.33%) | `python3 scripts/data_checks/A_report.py` |
| Count machine plan values only for the literals independently used in the cmdlet example | 68/156 (43.59%) | `python3 scripts/data_checks/A_report.py` |
| Omit the service-plan field, retain documented SKU String ID | 10/156 (6.41%) | `python3 scripts/data_checks/A_report.py` |
| Lexical rules alone | 5/156 (3.21%) | `python3 scripts/data_checks/A_report.py` |
| Largest source of kept strings | 113/156 in licensing-service-plan-reference.md | `python3 scripts/data_checks/A_report.py` |
| Outside that document | 5/43 kept explained | `python3 scripts/data_checks/A_report.py` |
| Template concentration | 33/60 sampled files are SaaS tutorials | `python3 scripts/data_checks/A_report.py` |
| Literal census | 59/60 files contain a hit, 28 kept hits are inside GUIDs | `python3 scripts/data_checks/A_report.py` |

Unchanged slugs, code comments and old keywords alone do not establish an author’s intent. The repeated API values explain why the literal threshold passes while coverage of distinct editorial decisions remains thin. The B2C service has a sibling source directory outside the draw. Plain on-premises Active Directory usually lacks an old cloud-name hit. The December snapshot incorporates observed fixes and still contains older terminology. No terminal state for the entire documentation collection was measured. The public guidance postdates part of the bulk wave, so the comparison is retrospective. Using the same dictionary to generate both predictions and gold would leak the answer.

## Next steps

| Work | Effort estimate | Command |
| --- | --- | --- |
| Adjudicate unsupported keeps and unresolved passages against surrounding paragraphs and Git diffs. | 3 hours (estimate) | `python3 scripts/data_checks/A_report.py` |
| Draw a separate sample across B2C, Graph, retired features and hybrid identity. Freeze the field matcher before inspecting outcomes. | 2 hours (estimate) | `python3 scripts/data_checks/A_report.py` |
| Deduplicate templates and identifiers, review the correction traces, then freeze the scoring split. | 1 hour (estimate) | `python3 scripts/data_checks/A_report.py` |

## Reproduce

Run from the repository root with Python and Git supporting revision-pinned partial clone. The history clone excludes trees and blobs initially. Only the necessary subtrees are fetched with a blob filter, and only selected content is materialized. Warm-cache stage times below came from the recorded executions. Cold network runtime and authoring time were not measured.

| Run in this order | Recorded elapsed time |
| --- | --- |
| `python3 scripts/data_checks/A_sources.py` | 6.77 s |
| `python3 scripts/data_checks/A_history.py` | 6.43 s |
| `python3 scripts/data_checks/A_rules.py` | 0.05 s |
| `python3 scripts/data_checks/A_pilot.py` | 10.03 s |
| `python3 scripts/data_checks/A_report.py` | Render tables and examples |
| `python3 scripts/data_checks/A_report.py --check` | Verify source hashes, full literal census and aligned coordinates |

The commit-ready data occupies 243,027 bytes. `python3 scripts/data_checks/A_sources.py --discovery` refreshes navigation receipts when missing. Their response hashes may change on later dates. All pilot measurements use the pinned Git content. `python3 scripts/data_checks/A_report.py`
