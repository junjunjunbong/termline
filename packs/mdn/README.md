# MDN Web Docs

The pack reads Markdown pages under `data/raw/mdn/content/files/en-us/` and `data/raw/mdn/translated-content/files/<locale>/`. It pairs pages by the path after the locale. The English vocabulary language is `en`. Translation languages use the lowercase directory names, including regional codes.

Only the values of the top-level front-matter fields `title` and `short-title` contain prose. All other fields, including nested translation metadata, are literal. An entire double-brace macro is literal, including an optional display label. Termline also preserves code examples, link destinations, the `FeaturePolicy` interface, `document.featurePolicy` and the `Feature-Policy` header. Visible link text goes through the ordinary prose rules. [MDN page structure](https://developer.mozilla.org/en-US/docs/MDN/Writing_guidelines/Page_structures/Page_types) · [MDN macro syntax](https://developer.mozilla.org/en-US/docs/MDN/Writing_guidelines/Page_structures/Macros)

The pack reads MDN's note, warning and callout boxes as Markdown prose. It recognizes the standalone alert markers `[!NOTE]`, `[!WARNING]` and `[!CALLOUT]`, and older bold labels such as `**Warning:**`, `**メモ:**`, `**备注：**`, `**주의**:` and `**Attention :**`. A quotation inside a box still keeps its wording. [MDN Markdown guide](https://developer.mozilla.org/en-US/docs/MDN/Writing_guidelines/Howto/Markdown_in_MDN#notes_warnings_and_callouts)

With the two working trees and the registered CSV vocabulary in `eval/mdn/vocab/`, run from the repository root.

```sh
uv run termline build --project packs/mdn
uv run termline plan --project packs/mdn --change 'Feature Policy=Permissions Policy'
```

Build scans the available working-tree files. The backtest uses a separate temporary store for each manifest entry. For a local example using only authored text and a synthetic vocabulary, run `uv run python -m eval.mdn.run --fixture`. [Registered method](../../eval/mdn/METHOD.md)

To reproduce the development run with the shallow clones at the revisions in its manifest, run the command below. It prints store build and plan times for each page. The plan time covers both plans.

```sh
uv run python -m eval.mdn.predict eval/mdn/fixtures/current-revisions.csv .cache/mdn/current.jsonl.gz
```

At registration the reviewer supplies the manifest, vocabulary and `eval/mdn/freeze.json`. The JSON object maps each of the three key filenames, or its repo-relative path, to its lowercase SHA-256 digest. Make the required Git objects available locally before running the scored command. The runner reserves its results directory once.

```sh
TERMLINE_SCORED_RUN=1 uv run python -m eval.mdn.run
```

The pack preserves hidden HTML comments. It also preserves the old title in sentences explaining that Permissions Policy superseded Feature Policy. A heading such as *Permissions Policy / Feature policy* keeps both names. A possible reference to the former name goes to review.

MDN defines Firefox release notes as records for a particular version. The pack sends prose renames on numbered release pages to review so a person can check the name that version used. [MDN writing guidelines for Firefox page types](https://developer.mozilla.org/en-US/docs/MDN/Writing_guidelines/Page_structures/Page_types/Page_type_key#firefox_page_types)

The original callout comparison is in `eval/mdn/posthoc/callouts/`. The separate history and comment comparison uses `--after-the-fact history --amendment 2` after the reviewer commits the method. [Amendment 2 and reviewer command](../../eval/mdn/PROTOCOL.md#amendment-2-2026-12-06-after-the-fact)

MDN contributors license the upstream prose under Creative Commons Attribution-ShareAlike 2.5. Derivatives may use a later version with the same license elements. The upstream files distinguish prose and code examples. [English license](https://github.com/mdn/content/blob/eb8b7e2ae0154fe3b814349e25a95cadd1632b58/LICENSE.md) · [Translation license](https://github.com/mdn/translated-content/blob/f228e7835f93ac069a965536d697ef9be7e34cf6/LICENSE.md)
