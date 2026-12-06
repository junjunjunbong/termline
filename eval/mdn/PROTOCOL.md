# MDN policy rename

2026-12-06. This answer key is registered before any prediction on these data. The method section is reserved for the separate method registration. The sample covers the migration and localization commits listed below.

## Decision and selection

The Web Application Security Working Group adopted *Permissions Policy* as the specification title. The specification and the header changed in separate edits. Use the old and new titles from line 2 of the corresponding specification revisions. [Decision discussion](https://github.com/w3c/webappsec-permissions-policy/issues/359) · [Merged specification change](https://github.com/w3c/webappsec-permissions-policy/pull/379)

Use the landed English migration in [content #22439](https://github.com/mdn/content/pull/22439). For Japanese and Simplified Chinese, take the migration syncs and the explicitly named policy updates in the case search. [Japanese sync](https://github.com/mdn/translated-content/pull/10614), [Chinese sync](https://github.com/mdn/translated-content/pull/10626), [Japanese adoption](https://github.com/mdn/translated-content/pull/14767), [Chinese accelerometer update](https://github.com/mdn/translated-content/pull/22049) and [Japanese header update](https://github.com/mdn/translated-content/pull/26850). Use the first parent on the public main branch. Inspect the parent and child blobs of changed locale Markdown pages. An addition without a parent document and a redirect to a broader landing page do not establish a rename. Pair a moved page by its matching policy-substituted slug and the child redirect. Skip archive or conflict destinations when looking for published translations.

For each translation parent take the English mainline state with the latest committer time at or before that parent's committer time. Pin the search tip. Use UTC instants and first-parent mainline commits throughout. The translation's fix commit and its after-text belong only to the extractor. The selection given to the method contains document paths and revisions only.

## Extraction rules fixed before counting

- Match the space-separated and hyphenated English forms with ASCII case folding. Also match the exact identifiers `FeaturePolicy` and `featurePolicy`. The character immediately before and after a complete form may be absent or anything except an ASCII letter or digit. Underscores are boundaries. An underscore between the two words is not a spelling of the term. Apply the same boundary to local forms.
- For local text, include the team's old entries and old forms for which the local edits show a replacement. Keep the two sources distinct. The latter can identify a key coordinate but cannot add a vocabulary entry. Match the attested counterpart in the child. Keep exact source spelling.
- Compare original and revised lines within the paired document. Align exact lines, including moves, then use surrounding unchanged text and character alignment in edited passages with whole term spans treated as units. Pair old and new occurrences only with positive textual evidence of a substitution. Added text, deleted text, mere co-occurrence, and unchanged old tokens beside a rewritten token are insufficient. Document the deterministic alignment and exclusions. Coordinates are one-based Unicode character offsets and physical lines of the parent.
- One rename row per original line, even with several replacements. A change in prose, a heading, a page title value, or a visible link label is `published`. A change in a fenced or inline code span, URL, link target, macro argument, front matter key or machine field, header name, or API identifier is `literal_change`. This includes a hyphenated HTTP header printed as a label. Give an actual published substitution priority on mixed lines, then take the leftmost substitution in the winning class. Front matter keywords and tags are metadata. Use `other` only for an English replacement outside both classes and state the reason.
- In each English commit and parent path with a rename row of any use, inspect the entire file, including unchanged lines outside the diff. Each old token whose exact complete spelling survives at its aligned child position is eligible, in every context. A disappeared token cannot be a successful retention. Keep mechanically excluded parent positions visible with `eligible=0` and a reason, except for tokens already accounted for as substitutions. A kept position and a rename can share a line.
- Freeze vocabulary separately, from glossary headwords or explicit term-guide entries before the English MDN migration. Read English glossary pages and each locale's glossary and translation guides in that historical tree. Mentions in a different term's article do not define a headword. Include the decision's old title in each language as in Kubernetes Amendment 1. The decision records its adopted English title independently of glossary coverage. Leave missing team entries out, including a missing successor. Keep all published rows in the denominator. Use no rules inferred from the answer key.

## Frozen implementation

The extraction rules above were written before the first row count. During inspection of the Git pairs we refined the implementation for page moves, reflowed sentences, dissimilar directive names and additions of historical notes. All refinements preceded the key freeze. [Alignment code](../../data/checks/mdn/build/alignment.py) · [Git selection and tables](../../data/checks/mdn/build/build.py)

Use the Markdown body at the same path or, for a deletion, the new Markdown page at the direct redirect whose slug differs only by the policy rename. Ignore standalone redirects, entirely new articles, deleted guides with no matching successor and archive copies. The English glossary revision is the first parent of the migration. The localization glossary revision is the latest translated-content mainline state by that time. For English snapshots at translation time, search all first-parent ancestors of `0195a47bc7dc44f9652678214b53f91ed2725b17`. Break ties in favor of the nearer commit to the search tip.

The child matcher accepts the grammatical plural *Permissions Policies*. In English, the first word of the adopted name must be plural. The localized matcher also recognizes attested local names and the singular English gloss inside Chinese text. Parent spellings keep the boundary and inflections specified above.

Python's `SequenceMatcher` first anchors identical physical lines with automatic junk suppression off. Blank lines cannot anchor a hunk by themselves. Within each unmatched region and across moves, the extractor compares term spans in compatible contexts. Front matter fields, list entries, headings, code and other body lines have distinct roles. For comparison only, policy spans share a marker by kind and the old and new policy slugs can match in link destinations. The case and characters of every actual output form come from the source blobs.

Candidate pairs are ranked by identical normalized lines, exact surviving heading text, adjacent matching text, line similarity, common words and link targets. The final fallback requires the only eligible name on each side of a hunk or document and other shared context. A directive suffix or the first directive in a header example must match. References to different external pages in a list are excluded. Each child occurrence can account for at most one parent occurrence. Separate parent lines may map to different tokens on one child line after reflow. The code fixes the numerical cutoffs and tie order. A completely rewritten paragraph can leave insufficient evidence to align a token. The retained table records this exclusion as “No matching child position under the alignment rule.”

A bare lowercase hyphenated form in running prose can name the mechanism. A hyphenated header, code span, URL, metadata value or macro argument is literal. Both the parent occurrence and its replacement must be published to count as a published line. A retained position requires an exact spelling match, including case. Its reason gives the child line and column. The counts and checksum receipt are on the answer-key side. [Counts and source pages](../../data/checks/mdn/SUMMARY.md) · [Manifest](../../data/checks/mdn/manifest.tsv)

## Historical vocabulary

The team's glossary search covers the English and localized glossary trees, and all files under the translated repository's locale guide directory when present. The forbidden-header entry lists the old HTTP header in all three trees. Each language lacks a glossary headword for the mechanism's successor. The Chinese guide has no corresponding term entry and the Japanese guide directory was absent. The vocabulary records the old W3C title for each language. The adopted title and date appear in the decision. The rule table has only its header. [Pinned vocabulary sources](vocab/sources.csv) · [Terms and source lines](vocab/terms.csv)

## Scoring

Apply the label and scoring rules of `eval/score.py`. Test 1 scores published translation lines. Any rename on the labeled line is a hit. Review, keep, unrelated or absence is a miss. Report micro, per-language and unweighted mean file recall, the counts of absent inputs, and recall with translation links withheld. Test 2 scores published English lines the same way. For each eligible English position, keep or unrelated counts as correct, rename counts as damage, and review and no mention are reported separately. Check the complete original spelling after apply. Report line and position counts and file means. A file is grouped by language and parent path across revisions.

The runner `eval/mdn/run.py` verifies the three key files against `eval/mdn/freeze.json`, keeps the native MDN paths, and scores with `eval/mdn/score.py`. That module builds the same labels (published rows are renames, eligible retained positions are keeps) and reuses the decision and recall functions of `eval/score.py`. The path converter in `data/checks/mdn/build/score_paths.py` was written with the key as an alternative and is not used.

Use whole-word find-and-replace and find-and-replace skipping URLs and fenced or inline code. The optional model-alone baseline requires separate registration and authorization. [Original tests and spelling boundary](../PROTOCOL.md)

## Method

The method was written separately from the key and never read it. It was developed on synthetic pages and on the current MDN tree, and committed before the key was merged. [Method description](METHOD.md) · [Pack](../../packs/mdn/termline.toml)

For each distinct page in `eval/mdn/revisions.csv`, build a fresh store with the registered CSV vocabulary in `eval/mdn/vocab/` and the change `Feature Policy=Permissions Policy`. Read the English target at its listed `mdn/content` revision. For a translation, read the target at its `mdn/translated-content` revision and the same slug under `files/en-us/` at the manifest’s English revision. Read local Git objects only. A missing page stays missing. The predictor receives no key rows or fix commits.

Plan every target mention with translation links and again with the links withheld. Only top-level `title` and `short-title` values are front-matter prose. Preserve macro calls including their labels, code, link destinations and the literal API and header names. The two baselines replace whole registered old forms in the target language or English. The second skips URLs and fenced or inline code.

Verify the three key files against the registered SHA-256 map. Score published translation and English rename rows by line. Any rename on the line is a hit. Report micro, per-language and file-macro recall, missing pages and actions. For eligible English keep positions, count keep or unrelated as correct and report damage, review and no mention separately. Track the original spelling into a disposable copy after termline applies its English plan, or after the baseline replacements. Report literal changes separately with the actions at occurrences of their stated old form. The registered run writes raw target predictions, scores, revisions, versions, hashes and per-page times to `eval/mdn/results/`.

## Registration (2026-12-06, before any prediction on these data)

- **English successor.** The key part recorded the adopted English title in the decision but left it out of `terms.csv`. Without it the method has no English successor and cannot rename anything. The reviewer added one row: the English to-term *Permissions Policy* from the adoption source, just as the from-term comes from the old title. No local successor was added. Japanese and Chinese rows stay in the denominator, as Spanish did for Kubernetes.
- **Protected spellings.** The pack protects `FeaturePolicy`, `featurePolicy`, `Feature-Policy` and `feature-policy` (any case), and every macro call including its label. They encode the convention, stated in the method's task before the key existed, that API and header names and macro arguments are literals. Keep accuracy on those spellings follows from this configuration. The spaced form *Feature Policy* is where the method decides. A lowercase hyphenated form that the key counts as prose stays a keep under this configuration.
- **Missing English sources.** 22 of the 53 translation pages have no English page at the same slug at their English revision, because the English page moved. They are read without an English source.
- **One run.** `TERMLINE_SCORED_RUN=1 uv run python -m eval.mdn.run` runs once and writes `eval/mdn/results/`. A failure for a code reason is reported with its fix and the rerun.

## Amendment 1 (2026-12-06, after the fact)

After the registered scores were seen, two English lines that contributors renamed were found in MDN note boxes. The engine had kept their wording because Markdown uses the same blockquote marker for quotations and notes. Projects can now declare callout openers in the Markdown configuration. The MDN pack recognizes its note, warning and callout alerts and older bold labels in English and translations. The contents follow the same rules as other Markdown prose.

The registered result stays in `eval/mdn/results/`. After the amended method is committed, run it once on the same revision manifest and vocabulary, with the same frozen key and scorer. The command below writes predictions, scores, a comparison with the registered scores and a run receipt to `eval/mdn/posthoc/callouts/`.

```sh
TERMLINE_SCORED_RUN=1 uv run python -m eval.mdn.run --after-the-fact callouts
```

## Amendment 2 (2026-12-06, after the fact)

After seeing both the registered result and the Amendment 1 result, we found that the engine changed the old title in a current sentence explaining the rename. It also changed old names inside hidden HTML comments in the registered evaluation. The history rule now checks both sides of an occurrence for the successor and a succession cue in the same sentence. The linked English source uses the same test. The MDN pack now preserves HTML comments in Markdown prose.

The Firefox feature heading records the name under which the browser shipped the feature. We leave that known error open. The registered result and the Amendment 1 result remain as published.

After committing the amended method, run once with the same revision manifest, vocabulary, frozen key and scorer. The command writes predictions, scores and the run receipt to `eval/mdn/posthoc/history/`. Each score pair compares the registered result with this amendment.

```sh
TERMLINE_SCORED_RUN=1 uv run python -m eval.mdn.run --after-the-fact history --amendment 2
```

## Amendment 3 (2026-12-06, after the fact)

After seeing the registered result and both earlier amendment results, we found five intentional uses of the old name on current English pages. The development comparison and editorial judgments are recorded in the [method](METHOD.md#amendment-3-development-check-after-the-fact).

A heading or short label that presents both names as alternatives keeps the old name. A succession cue connected to the old name alone, the immediately preceding rename sentence in the same paragraph, or a heading naming both terms can send the occurrence to review. Numbered Firefox release notes also go to review because each page describes a particular version. A person checks which name applies to the event. [MDN writing guidelines for Firefox page types](https://developer.mozilla.org/en-US/docs/MDN/Writing_guidelines/Page_structures/Page_types/Page_type_key#firefox_page_types)

All earlier results stay as published. After committing this amendment, run once with the same manifest, vocabulary, frozen key and scorer. The command writes the comparison and run receipt to `eval/mdn/posthoc/past/`.

```sh
TERMLINE_SCORED_RUN=1 uv run python -m eval.mdn.run --after-the-fact past --amendment 3
```

## Amendment 4 (2026-12-06, after the fact, exploratory)

The registered method renamed none of the seven published translation lines. At their pinned English revisions, 22 of 53 selected translations lacked an English page at the same path. Four Japanese lines used a local old spelling absent from the team vocabulary. Neither the Japanese nor the Chinese vocabulary gave a local successor. The registered result and the results of Amendments 1 to 3 stand as published; this amendment runs on the method as amended through Amendment 3. [Registered scores](results/scores.md)

**Pairing.** Use every translation in the frozen revision manifest. Try its English path first. On a miss, read the configured redirect tables from the English repository at the English revision and the translated repository at the translation revision. Follow whole-page redirects and check for a real source at the recorded English revision. Keep the original target path and both revisions in every prediction. A redirect can lead to a consolidated guide. The existing passage checks decide whether the linked text supports a rename.

**Finder and simulated old spelling approvals.** Run the unlimited spelling finder with the change and language in each paired or unpaired snapshot. It receives the team vocabulary and the scanned pages. Record every returned passage and proposed word before joining the key. Report whether a returned passage in the same snapshot covers each missed line, including lines already sent to review. As in Kubernetes Amendment 5, only recovered no-mention lines supply approvals. Use the physical before-line at the frozen revision and path as the person reading the passage. Require its text to agree with the corresponding line of the finder evidence. Approve a proposed word only when the finder cites that line, the word occurs there exactly, agrees with the row’s frozen old form, and is missing for that concept and language. Group approved words by concept, language and normalized spelling. Plan all translation pages again with those simulated approvals. A word can become visible on another page. A missing local standard can still send it to review.

**Separate successor simulation.** Before either approval, search the scanned translation passages for an explicit bilingual gloss of the adopted name. Pool candidates only within one language and the same pair of Git revisions. For a missing local standard, use a single distinct attested suggestion. Conflicting suggestions leave the choice open. Compare it exactly with each published row’s later `new_form` and report match, mismatch or no suggestion. Separately simulate approval of the suggestion alongside the old spelling approvals, even when its later spelling differs. An approved old spelling cannot also become the standard. A later spelling never enters discovery, selection or planning.

**Scoring and reproduction.** Use the published aggregate as the registered column. Recompute the full and link-withheld plans. Run the two text baselines with their registered vocabulary at every stage. Keep every published translation row in the denominator. Give rename priority, followed by review, keep (including unrelated), and no mention. Count a row as visible when its plan says rename or review. Report passage recovery separately. Preserve the raw plans, finder evidence, scores and run receipt under `eval/mdn/posthoc/translations/`.

From the repository root, list the required objects without the key. The output gives the repository and a tab-separated `rev:path`. Fetch the listed commit trees and locale redirect blobs first if the listing is incomplete, then repeat it. Before scoring offline, supply every listed blob in its corresponding repository under `data/raw/mdn/`. The listing and scorer both disable lazy fetching.

```sh
uv run python -m eval.mdn.translations --list-objects
```

After committing the method, run once with the frozen key and an unused output directory.

```sh
TERMLINE_SCORED_RUN=1 uv run python -m eval.mdn.translations
```

Rehearse all stages with `uv run python -m eval.mdn.translations --fixture`.
