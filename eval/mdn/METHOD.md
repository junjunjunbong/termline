## MDN Web Docs rename backtest

For each distinct page in `eval/mdn/revisions.csv`, build a fresh store with the registered CSV vocabulary in `eval/mdn/vocab/` and the change `Feature Policy=Permissions Policy`. Read the English target at its listed `mdn/content` revision. For a translation, read the target at its `mdn/translated-content` revision and the same slug under `files/en-us/` at the manifest’s English revision. Read local Git objects only. A missing page stays missing. The predictor receives no key rows or fix commits.

Plan every target mention with translation links and again with the links withheld. Only top-level `title` and `short-title` values are front-matter prose. Preserve macro calls including their labels, code, link destinations and the literal API and header names. The two baselines replace whole registered old forms in the target language or English. The second skips URLs and fenced or inline code.

Verify the three key files against the registered SHA-256 map. Score published translation and English rename rows by line. Any rename on the line is a hit. Report micro, per-language and file-macro recall, missing pages and actions. For eligible English keep positions, count keep or unrelated as correct and report damage, review and no mention separately. Track the original spelling into a disposable copy after termline applies its English plan, or after the baseline replacements. Report literal changes separately with the actions at occurrences of their stated old form. The registered run writes raw target predictions, scores, revisions, versions, hashes and per-page times to `eval/mdn/results/`.

## Amendment 2 development check (after the fact)

We searched every `files/*/**/index.md` at the current shallow MDN revisions, English `eb8b7e2a` (14,794 pages) and translated content `f228e783` (37,900 pages). We built linked plans for every page containing a possible retired spelling and its available English source. We compared actions by page, line and column against termline at `4234dbd`. We ran the comparison with both the pack vocabulary and the development fixture vocabulary. The latter supplies Japanese names that the pack lacks. The sentences below come from MDN contributors. [MDN source licenses](../../packs/mdn/README.md)

### Every changed sentence

All three are in `files/<locale>/web/http/guides/permissions_policy/index.md`.

| Locale and line | Previous → current | Sentence | Editorial judgment |
|---|---|---|---|
| en-us 200 | rename → keep, both vocabularies | The former still uses the same syntax as the older Feature Policy specification, which was superseded by Permissions Policy. | Agree. The two titles identify successive specifications. |
| ja 22 | review → keep, fixture vocabulary | その権限ポリシーは、かつては機能ポリシーと呼ばれていました。 | Agree. It explicitly says what Permissions Policy used to be called. |
| ja 189 | review → keep, fixture vocabulary | 前者は、権限ポリシーに取って代わられた旧機能ポリシー仕様と同じ構文を使用しています。 | Agree. The old title identifies the specification that was superseded. |

The pack had no translated action changes. Neither vocabulary changed an action on a current MDN comment. The English fixture exercises comments that cross a paragraph and end beside visible prose.

### Every remaining English rename

Paths below start at `files/en-us/` and end in `/index.md`. Sentences are shown with visible link labels and macro display text. These classifications are editorial judgments on the current pages.

| Page and line | Sentence | Judgment |
|---|---|---|
| `mozilla/firefox/experimental_features` 1012 | Permissions Policy / Feature policy | Wrong rename. The heading lists the name used in Firefox. |
| `mozilla/firefox/experimental_features` 1015 | This is implemented in Firefox as **Feature Policy**, the name used in an earlier version of the specification. | Wrong rename. The sentence explains Firefox's spelling. The successor appears on the preceding line. |
| `mozilla/firefox/releases/66` 92 | In a step along the road toward implementing support for Feature Policy in a future Firefox update, `getUserMedia()` can no longer be used in situations in which there is no proper origin for the content, such as when called from a sandboxed `<iframe>` or from a `data` URL entered into the address bar by the user. | Wrong rename. The release note describes work toward the feature under its then-current name. |
| `mozilla/firefox/releases/92` 51 | Access to audio output devices, like speakers and headphones, is now protected by the speaker-selection feature policy (Firefox bug 1577199). | Wrong rename. The dated note describes the Firefox implementation as shipped. |
| `web/api/webxr_device_api/startup_and_shutdown` 147 | If the session couldn't be created for some reason—such as feature policy disallowing its use or the user declining to grant permission to use the headset—the promise gets rejected. | Real leftover. This guide describes how the current mechanism can prevent a session from starting. |
| `web/http/guides/permissions_policy` 25, column 151 | The name has changed, and so has the HTTP header syntax, so bear this in mind if you have used Feature Policy in the past, and check the browser support tables. | Wrong rename. The text addresses users of the older mechanism. The explicit rename is in the preceding sentence, whose old title stays at column 40. |

### Cue frequency

These counts are physical Markdown lines matching a language's whole-sentence cue regex in [the resolver](../../termline/resolve.py), before requiring either name. Each line counts once. The MDN search used the current pages above. The Kubernetes search used all Markdown files under `content/en` and `content/ko` at current website revision `1ca71da6`.

| Tree | English | Japanese | Simplified Chinese | Traditional Chinese | Korean |
|---|---:|---:|---:|---:|---:|
| MDN | 1,470 | 36 | 19 | 0 | 13 |
| Kubernetes | 378 | | | | 10 |

MDN's Japanese and Chinese permissions-policy guides use the past-name and replacement phrases. The Korean JavaScript introduction describes the change from LiveScript to JavaScript. In the Kubernetes tree, `content/en/docs/concepts/workloads/pods/pod-lifecycle.md` line 78 says a Pod can be “replaced by a new, near-identical Pod.” This is why a new cue without the successor leaves the previous verdict in place.
