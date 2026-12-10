# termline demo walkthrough

English · [Korean rehearsal guide](TUTORIAL_KO.md)

**Explore the viewer, practice decisions on a temporary handbook, then use `/termline:start` in your own project.** This walkthrough explains what each screen does and what to say while demonstrating it.

- Code baseline: [`0212042b69e4e79f6d9270f8193ef6e326f95498` on `main`][base]. The hosted site may change after a later deployment.
- Estimated time: **35-50 minutes**, excluding installation of Python, uv and Claude Code.
- Verification scope: the hosted viewer was opened and its interactions checked on December 11, 2026 KST. The local review demo was checked for startup, HTTP responses, saving a keep decision and shutdown; button behavior was checked against `review.html`. Part 3 describes the command definitions and UI code, rather than a completed Claude Code run in a user's project.

## Part 0. Know which screen you are using

**Estimated time: 2 minutes.** These three surfaces have different roles.

| Surface | How to open it | Address or command | Data shown | What you can do | Does it change your documents? |
|---|---|---|---|---|---|
| **Viewer** | Open the [hosted viewer][viewer], or start the local viewer server in Part 2. | `https://junjunjunbong.github.io/termline/` or `http://127.0.0.1:8473/`. A screen may add `#story`, `#plan` or another fragment. | Saved example data from **Quickstart** or **Kubernetes**. | Inspect proposed changes, evidence, vocabulary and saved draft checks. Recompute decisions with translation links removed in browser memory. | **No.** It does not write documents or saved decisions. |
| **Review page** | Open the URL supplied by a Claude Code command, or the address printed by `review_demo.py`. | `http://127.0.0.1:<random port>/<random token>/`. The browser tab title is **termline · Review decisions**. | Terms and documents from the project being reviewed. Part 2 uses a temporary handbook copy. | Choose standard names. Keep, change or defer individual passages. Inspect the reasons. | **It does not apply document edits.** It does save vocabulary choices and human decisions. |
| **Claude Code commands** | Enter `/termline:start`, `/termline:review` or `/termline:rename` in Claude Code chat. | Chat commands that provide a local review URL during the workflow. | The current project's documents and shared vocabulary. | Find terms, prepare review sessions, show the proposed document changes and apply approved changes. | **Only after you explicitly confirm the current document changes in chat.** |

For rehearsal, follow **viewer → temporary review demo → Claude Code in your project**.<br>
In a project, the flow is **chat command → choose terms in the browser → review documents in the browser → approve changes in chat**.<br>
The viewer explains the example; it is not a required step in the project workflow.<br>
**`/termline:start` opens the review page, not the GitHub Pages viewer.**<br>
“Change documents” means editing their content. Setup files, vocabulary choices and decision records can be saved earlier.

Sources: [README commands and setup][src-readme], [viewer routing][src-app], [review UI][src-review], [start command][src-start].

## Part 1. Explore the viewer — browser only

**Estimated time: 12-15 minutes / 10 steps.** You do not need a terminal or Claude Code for this part.

### 1. Check the opening screen

A **plan** lists how to handle each occurrence of a term in a document: rename it, keep it, or ask a person to decide.

- **Where:** Your web browser.
- **Click:** Open the [hosted viewer][viewer]. If another dataset is open, select **Quickstart** under **Dataset**, then click **One rename**.
- **Expected result:** The main heading is **One rename, end to end**. The tabs at the top are **One rename**, **Change plan**, **Evidence**, **Vocabulary**, and **Draft checks**.
- **Meaning:** Without `?data=`, the viewer loads `quickstart.json.gz`. Without a hash selecting another screen, it opens **One rename**, the screen associated with `#story`. The address does not have to show `#story` explicitly.
- **If you do not see it:** Check that **Dataset** is **Quickstart**. **Kubernetes** has no **One rename** tab. If the loading message remains, check that JavaScript and the data download are allowed.

Sources: [app.js][src-app], [index.html][src-index].

### 2. Read the Korean rename preview

A **translation link** connects a translated sentence or paragraph to its corresponding source sentence or paragraph.

A **verdict** is the decision for one occurrence of a term: rename it, keep it, or ask a person to decide.

- **Where:** The **A sentence from the Korean handbook** card in **One rename**.
- **Click:** Do not click the card yet. Read **Before**, **After the rename**, and **English source** in order.
- **Expected result:** **Before** reads `시험 묶음을 준비하고 기준 답안을 첨부한다.` **After the rename** reads `평가 묶음을 준비하고 기준 답안을 첨부한다.` **English source** reads `Prepare an evaluation batch and attach a reference answer.` The verdict is **Renamed automatically**.
- **Meaning:** The Korean name changes from `시험 묶음` (“test batch”) to `평가 묶음` (“evaluation batch”). The linked English source already uses `evaluation batch`, so termline proposes the registered Korean name for the same meaning.
- **If you do not see it:** Return through **Dataset → Quickstart → One rename**. If a previous trial left **Restore the link** visible, click it first. Refresh the page if you want the initial **Before** display again.

Sources: [README walkthrough][src-readme], [Korean card code][src-story], [Quickstart Korean text][src-ko], [English text][src-en].

### 3. Remove one link and watch the verdict change

- **Where:** The link trial button beside the Korean card.
- **Click:** **Remove this link and rerun**.
- **Expected result:** **Loading Relate in your browser…** may appear briefly. When the calculation finishes, the button becomes **Restore the link**. **Before · saved** shows `평가 묶음` with **Renamed automatically**. **After · computed now** shows `시험 묶음` with **Needs a person**.
- **Meaning:** Removing this Korean-to-English link from memory leaves insufficient source evidence to rename the Korean sentence automatically. You are comparing the verdict with that evidence removed; the viewer has not reverted a document file.
- **If you do not see it:** Check whether the calculation has finished. A message beginning **Showing the saved result. The live run could not start:** means the live calculation failed. Treat that display as a saved result, and check WebAssembly support and resource downloads before demonstrating a successful rerun.

**The two “Before” labels mean different things.** In step 2, **Before** shows the original text. Here, **Before · saved** previews the *saved verdict applied to the text*, so it already says `평가 묶음`.

Sources: [Rerun status][src-app], [Single-link removal][src-live], [Comparison columns][src-live-view].

### 4. Restore the link

- **Where:** Beside the Korean card.
- **Click:** **Restore the link**.
- **Expected result:** **After · computed now** returns to `평가 묶음` with **Renamed automatically**. The button returns to **Remove this link and rerun**.
- **Meaning:** Restoring the source evidence makes the sentence eligible for an automatic rename again. **Renamed automatically** describes the preview's verdict; it does not report that your document was saved.
- **If you do not see it:** If **Withhold translation links** is on, turn it off and compare again. That switch withholds all translation links. The button you just used affects this sentence's single link.

Sources: [Story button descriptions][src-story], [Link comparison][src-live-view], [Whole-plan link switch][src-plan].

### 5. Check the protected flag and the sentence left to a person

A **passage** is a sentence or paragraph containing the context around a term.

- **Where:** The **A protected literal** and **A passage for review** cards near the bottom of **One rename**.
- **Click:** First read both cards. To inspect either verdict, click its **Open evidence →** link. Click **One rename** to return.
- **Expected result:** **A protected literal** shows `The archived command uses --test-batch.` with **Kept**. **A passage for review** shows `Inspect the pilot test batch with its owner.` with **Needs a person**.
- **Meaning:** `--test-batch` keeps its fixed command-line spelling. The pilot sentence requires its owner to confirm the scope, so termline leaves that decision to a person.
- **If you do not see it:** Scroll down and check that **Dataset** is **Quickstart**. **Needs a person** in this viewer does not provide decision buttons. You will practice making that decision on the review page in Part 2.

Sources: [The two exception cards][src-story], [Quickstart rules][src-rules].

### 6. Expand the Cypher statements and returned rows

**Cypher** is a query language for reading or changing information and relationships in a graph.

- **Where:** Below the calculation status on **One rename**, after a successful rerun.
- **Click:** Expand **Cypher and returned rows**.
- **Expected result:** You see the executed Cypher statements, the number of rows returned, and JSON rows for queries that returned data. Verdict rows include fields such as `action`, `rule`, and `replacement`.
- **Meaning:** This shows the graph calculations behind the displayed verdicts. The graph changes happen in browser memory and do not edit project documents.
- **If you do not see it:** This section appears after a successful calculation. If you refreshed the page, click **Remove this link and rerun**, wait for it to finish, and look again. Finish the trial with **Restore the link**.

Sources: [Query and result display][src-live-view], [Browser calculation][src-live].

### 7. Separate the full plan from one sentence's evidence

A **mention** is one occurrence of a term at a specific position in a document. The same word appearing in three places produces three mentions.

- **Where:** The tabs at the top of the viewer.
- **Click:** Click **Change plan**. Then return to **One rename** and click **Open evidence →** on the Korean card.
- **Expected result:** **Change plan** shows totals by language, a **Mentions** list, and **Language**, **Action**, **Rule**, and **Document path** filters. **Evidence**, opened from the Korean card, shows **Mention in context**, **Aligned source passage**, and **Saved evidence path**.
- **Meaning:** **Change plan** collects the proposed actions across document locations. **Evidence** explains the verdict for one selected mention.
- **If you do not see it:** If **Evidence** shows a different sentence, open it again from the Korean card in **One rename**. Selecting a node in **Saved evidence path** updates **Node properties**; it does not choose whether to edit the document.

Sources: [Change plan][src-plan], [Evidence][src-evidence].

### 8. Look up the team's standard names

A **concept** is one meaning that different expressions, including expressions in different languages, refer to. In this example, `evaluation batch` and `평가 묶음` refer to the same concept.

- **Where:** The tabs at the top of the viewer.
- **Click:** Click **Vocabulary**. Under **Concepts**, select **evaluation batch**.
- **Expected result:** The subtabs are **Concepts**, **Terms**, **Rules**, **Sources**, and **Proposals**. Under **Terms by language**, `evaluation batch`, `評価バッチ`, and `평가 묶음` are **Preferred**. `test batch`, `テストバッチ`, and `시험 묶음` are **Deprecated**.
- **Meaning:** This screen shows the agreed names for a meaning in each language. Keeping the meaning and language-specific spellings together lets termline evaluate more than matching strings.
- **If you do not see it:** Set **Dataset** to **Quickstart** and select **Concepts**. This tab has no **Save standard names** button. You will select and save standards on the review page in Part 3.

Sources: [Vocabulary code][src-vocabulary], [Quickstart terms][src-terms].

### 9. Read the draft check results

- **Where:** The tabs at the top of the viewer.
- **Click:** **Draft checks**.
- **Expected result:** `drafts/clean.md` shows **No findings.** `drafts/drift.md` has **Finding**, **Text**, **Offsets**, and **Advice** columns. For example, the advice for `test batch` is `Use evaluation batch.`
- **Meaning:** This tab displays saved check results for example drafts. It has no input field for pasting your own document and running a new check.
- **If you do not see it:** Check that **Quickstart** is selected. The shipped **Kubernetes** dataset has no draft check results, so **No drafts checked** is expected there.

Sources: [Draft checks rendering][src-app], [Viewer data guide][src-web-readme].

### 10. Open a real Kubernetes document example

- **Where:** **Dataset** at the top of the viewer.
- **Click:** Select **Kubernetes**. On the **Change plan** screen, click **Inspect decision →** in **Evidence preview**. Then click a file-and-line link in **Mention in context** or **Aligned source passage**.
- **Expected result:** The **One rename** tab disappears. The example becomes `마스터 → 컨트롤 플레인` (“master” to “control plane”). Line 66 of `content/ko/docs/concepts/storage/persistent-volumes.md` is linked to line 95 of `content/en/docs/concepts/storage/persistent-volumes.md`. Each file-and-line link opens the corresponding line at a fixed GitHub revision in a new tab.
- **Meaning:** You are inspecting the same decision process on a saved example from real Kubernetes documents. This does not modify Kubernetes documents or check their latest contents live.
- **If you do not see it:** Check that the address contains `?data=k8s-current.json.gz`. Use **Evidence preview** to reach this specific Korean example. To start again, select **Dataset → Quickstart**.

Sources: [Dataset switching][src-app], [Featured example][src-plan], [Fixed source links][src-ui], [Kubernetes evidence in the README][src-readme].

## Part 2. Follow the review page — terminal required

**Estimated time: 8-12 minutes / 7 steps.** Start with the repository downloaded and your terminal in its root directory. You need Python 3.10 or newer and `uv`. This demo does not need Claude Code or a model API key.

The setup and run commands below are copied exactly from [README][src-readme] and [JUDGES][src-judges]. This part uses a **temporary copy**, so your practice decisions do not change the original handbook documents.

### 1. Check the setup and start the local viewer

- **Where:** Your first terminal, in the repository root.
- **Click or enter:** Run these three lines in order.

```sh
uv sync --frozen
uv run python examples/judge_check.py
uv run python -m http.server 8473 --bind 127.0.0.1 --directory web
```

- **Expected result:** The second command ends with **PASS**. The third command keeps the server running. Open the [local viewer](http://127.0.0.1:8473/) to see **One rename**, as in Part 1.
- **Meaning:** The first command installs the project dependencies. The second checks the example decisions and evidence. The third serves the **viewer**; you will start the review server separately in the next step.
- **If you do not see it:** Check that your current directory contains `README.md`, `pyproject.toml`, and `examples/`. If `uv` is not found, follow the README's [uv installation link](https://docs.astral.sh/uv/). If port 8473 is already in use, check whether you already have this viewer server running.

### 2. Open the review page for a temporary handbook

- **Where:** A **second terminal**, in the same repository root.
- **Click or enter:** Run this command, then paste the complete printed `url` value into your browser's address bar.

```sh
uv run python examples/quickstart/review_demo.py --no-browser
```

- **Expected result:** The address has the form `http://127.0.0.1:<random port>/<random token>/`. The browser tab title is **termline · Review decisions**, and the large page heading is **Review documents**. The stage indicator highlights **2 · Review documents**.
- **Meaning:** `--no-browser` prints the address without opening the page automatically. This demo uses the example's existing standard names and starts at the **document review stage**.
- **If you do not see it:** Open the address just printed, rather than the viewer's `8473` address. Include the token after the port. It is normal for this demo to have no **Save standard names** button; Part 3 covers that button on the standard-name selection cards.

Sources: [review_demo.py][src-demo], [review address generation][src-server], [page titles and stages][src-review].

### 3. Find the Korean row in the automatic renames

- **Where:** The collapsed groups near the top of **Review documents**.
- **Click or enter:** Expand **renamed automatically**, which has a count before its name. Find the row labeled `docs/ko/evaluation.md · line 3`.
- **Expected result:** **Before** shows `시험 묶음을 준비하고 기준 답안을 첨부한다.` and **After** shows `평가 묶음을 준비하고 기준 답안을 첨부한다.` The row has **Why** and **Keep this one instead** controls.
- **Meaning:** A person can inspect the evidence and choose an exception even when the engine classifies a passage for automatic renaming. This is still a preview; the document text has not changed.
- **If you do not see it:** Expand the inner group for the decision reason as well. If **Withhold translation links** is on, turn it off. On the review page, that switch opens a comparison view and hides the decision controls.

Sources: [automatic decision groups and comparison mode][src-review], [JUDGES review sequence][src-judges].

### 4. Read the evidence for the Korean row

- **Where:** The Korean row you just found.
- **Click or enter:** Expand **Why**, then expand **Show graph path** inside it.
- **Expected result:** **Korean sentence** and **English source passage** appear together. The English source is `Prepare an evaluation batch and attach a reference answer.` **Show graph path** displays the evidence path as text.
- **Meaning:** This answers the same question as **Evidence** in Part 1: why can this passage be renamed? The review page shows the graph path as text, while the viewer also provides a graph drawing.
- **If you do not see it:** Check that you opened **Why** on the correct row. **Show graph path** is inside **Why** and fetches the evidence from the server when first expanded. The demo must still be running in the second terminal.

Sources: [Why and graph path display][src-review], [evidence response][src-server].

### 5. Choose to keep this Korean passage unchanged

- **Where:** The same Korean row. Also check the top of the page if a name field appears.
- **Click or enter:** If you see **Your name for these decisions**, enter your name and click **Use this name**. Then click **Keep this one instead** on the Korean row.
- **Expected result:** A **Decision saved.** message appears. The Korean row moves into **Earlier passage decision** under **kept**, with the explanation `A reviewer chose to keep this passage unchanged.`
- **Meaning:** You have saved an exception for this occurrence; the standard name `평가 묶음` remains in place. In this demo, only the decision records in the temporary copy change.
- **If you do not see it:** If the page says `Enter your name to save these decisions.`, save your name first. If the row disappears from **renamed automatically**, look under **kept**. To choose again, use **Edit decision** on the saved row.

Source: [keep control, decision saving, and reviewer name][src-review].

### 6. Defer the uncertain pilot passage

- **Where:** The undecided passage cards on the same review page. Find `docs/en/release.md · line 3`.
- **Click or enter:** Click **Decide later** on the card containing `Inspect the pilot test batch with its owner.`
- **Expected result:** The card gains **Left for later**, and focus moves to another undecided card. If no other undecided, undeferred card remains, focus moves to **Finish document review**.
- **Meaning:** The passage remains undecided; you have approved neither a change nor a keep decision. In a real project, it returns in the next review, but this temporary demo does not preserve its state after shutdown.
- **If you do not see it:** If focus moved away, scroll back up to find the pilot passage. A card with a saved decision has no **Decide later** button, so choose the still-undecided pilot card.

Sources: [deferral behavior][src-review], [pilot passage][src-pilot], [rule requiring a person's decision][src-rules].

### 7. Stop the demo

- **Where:** The **second terminal**, where the review demo is running.
- **Click or enter:** Press `Ctrl-C`. If you also want to stop the local viewer, press `Ctrl-C` separately in the first terminal.
- **Expected result:** The demo exits and the terminal prompt returns. The browser may still display the page it already loaded, but refreshing it cannot reconnect to the stopped review server.
- **Meaning:** This removes the temporary handbook copy and its practice decisions. The original documents in `examples/quickstart` remain unchanged.
- **If you do not see it:** Check that you pressed `Ctrl-C` in the terminal running the review demo, rather than the viewer server. To practice again, rerun the command from step 2 and open the newly printed address.

This is where the JUDGES walkthrough ends the demo. In a real project, **Finish document review** also does not apply document edits by itself. Part 3 connects that button to the final approval in chat.

Sources: [temporary copy creation and cleanup][src-demo], [JUDGES shutdown instructions][src-judges].

## Part 3. Use `/termline:start` in your project

**Estimated time: 10-15 minutes / one setup step and three workflow steps.** Allow more time for larger projects or more terminology decisions.

This part uses the **Claude Code marketplace plugin**. It reads your project's documents, so the cards will reflect your own terms and passages. The Korean sentence and pilot card from Quickstart are examples, not required content in your project.

### Setup. Install the plugin in Claude Code

- **Where:** Claude Code chat, with your project open. Enter these commands in chat.
- **Click or enter:** Enter the following commands from the README. After installation, run `/reload-plugins`.

```text
/plugin marketplace add junjunjunbong/termline
/plugin install termline@termline
```

- **Expected result:** `/termline:start`, `/termline:review`, and `/termline:rename` become available in Claude Code.
- **Meaning:** You can now start the term selection and document review workflow in your project. `uv` must also be available on the PATH used by Claude Code.
- **If you do not see it:** Check that you ran `/reload-plugins` after installation. If you already use the separate project installation, its command names use a hyphen, such as `/termline-start`. The README presents these as alternative installation methods and advises against enabling both sets of hooks in the same project.

Sources: [Plugin installation and the separate project installation in the README][src-readme].

### 1. Find the terms

- **Where:** Claude Code chat in your project.
- **Click or enter:** Enter `/termline:start`. No browser interaction is needed for this step.
- **Expected result:**

  - **In chat:** Claude initializes the project if needed and scans its Markdown. It reads the documents and prepares review candidates: different names for the same meaning, one name used for different meanings, and new terms.
  - **In the browser:** This stage does not open a review page yet. It also does not replace the example data in the Part 1 viewer with your project.

- **Meaning:** Part 1 showed a prepared example. This step gathers the terms and evidence from your actual documents. Claude must ground its proposals in wording found in those documents.
- **If you do not see it:** Check that Claude Code has the intended project open. Inspect which documents were read and which files were skipped. If you supplied a folder argument to `/termline:start [folder]`, check that it identifies the folder you intended.

Source: [Find the terms in the start command][src-start].

### 2. Choose the standards

- **Where:** The local review URL provided in chat. The browser tab title is **termline · Review decisions**.
- **Click or enter:** If a card groups several names for the same meaning, select a standard name for each language and click **Save standard names**. To use your own wording for a standard, choose **Write my own**, enter the wording, then save the standard names. Use **Decide later** to leave a card pending. When you have finished your choices, click **Finish term choices**, return to chat, and say you have finished.
- **Expected result:**

  - **In chat:** Claude prepares a suggestion and reason for each candidate and provides the review URL. After you finish choosing standards, Claude checks the saved results and continues to document review within the same `/termline:start` workflow.
  - **In the browser:** The heading is **Choose your first terms**, with **1 · Choose terms** as the current stage. A card for multiple names of one concept shows **Same concept, several names** and choices for each language. After saving, the card shows the names you selected.

- **Meaning:** This is where you choose the agreement shown in Part 1's **Vocabulary**: which name the project uses for each meaning. **Save standard names** updates the vocabulary. It does not apply those names throughout the document text.
- **If you do not see it:** If there are no term cards to decide, the workflow skips the empty term selection page and continues to document review. **Save standard names** appears only on cards that group several names for one meaning. Cards for different meanings or new terms have their own choices. If the page asks for your name, use **Your name for these decisions** and **Use this name**, as in Part 2.

You do not need to enter `/termline:review` to continue. The same start workflow proceeds from your term choices to document review.

Sources: [Choose the standards in the start command][src-start], [Standard selection cards and finish buttons][src-review].

### 3. Review the document changes and approve the diff in chat

A **diff** shows the before-and-after changes to the document text before they are written.

- **Where:** The document review URL provided next in chat, followed by Claude Code chat.
- **Click or enter:** As in Part 2, open **renamed automatically → Why** to inspect the evidence. Use **Keep this one instead** for an exception to an automatic rename. On undecided cards, choose **A, keep**, **B, change**, **Write my own**, or **Decide later**, as appropriate. If you enter custom wording through **Write my own**, click **Save wording**. When the review is complete, click **Finish document review** and return to chat. Read the exact diff, then answer “yes” if you approve those changes.
- **Expected result:**

  - **In chat:** Claude prepares the document preview from your chosen standards. After browser review, Claude shows the before-and-after changes grouped by file, followed by the passages that will stay unchanged, and asks for explicit confirmation. After you approve, Claude reports the diff summary for the files it updated.
  - **In the browser:** The heading is **Review documents**, and **2 · Review documents** is the current stage. You see the same kinds of automatic verdict lists, passage cards, and **Why** panels as in Part 2. After **Finish document review**, the stage changes to **3 · Approve the diff**. If changes remain, the page displays `Return to chat to inspect and approve the exact diff.`

- **Meaning:** Saving standards or passage decisions in the browser and writing document text are separate steps. **Document text changes only after you approve the current diff in chat.**
- **If you do not see it:** If there are no decisions to make and no changes to apply, the workflow can finish with nothing to apply. If all proposed changes are automatic, the document review page still opens so you can inspect the evidence and keep exceptions. When a card asks you to choose between two meanings, A and B may select different names; **A, keep** and **B, change** are not universal labels. If the documents or decisions changed after the preview, you need a fresh preview and confirmation.

Sources: [Review the document updates in the start command][src-start], [Document cards and finish behavior][src-review], [Checks against the current preview before applying it][src-review-py].

### Which command should you use next?

| What you want to do | Command | Starting point |
|---|---|---|
| Find the project's terms and choose its first standards. | `/termline:start [folder]` | Find terms → choose standards |
| Review pending proposals, unregistered translated spellings, deferred cards, and terminology in the documents. | `/termline:review [file or folder]` | Check the project's open terminology questions |
| Apply a new name you have already chosen. | `/termline:rename <old> -> <new> [language]` | Record the new standard name and who chose it |

Square brackets mark optional arguments. Replace `<old>` and `<new>` with the names you want to use. All three commands lead through the required document review to final diff approval in chat. The rename command records the naming decision first; it writes document text only after final approval.

Sources: [start][src-start], [review][src-review-command], [rename][src-rename].

## Five questions you should be able to answer after the demo

### 1. “Does `/termline:start` open the GitHub Pages screen you just showed?”

**Sample answer:** No. GitHub Pages hosts the viewer for example data. The start command reads my project and opens the local review pages it needs. The screens have different roles and show different data.

### 2. “Why does the Korean sentence change while `--test-batch` stays the same?”

**Sample answer:** The linked English source already uses the new name, which supports changing the Korean sentence. `--test-batch` is a fixed command option, so it keeps its spelling. termline judges each occurrence in its own context.

### 3. “How can you show that the translation link affects the decision?”

**Sample answer:** On the Korean card, **Remove this link and rerun** changes the verdict from **Renamed automatically** to **Needs a person**. **Restore the link** brings back the automatic rename. **Cypher and returned rows** shows the computation that ran.

### 4. “What if an automatic decision is wrong, or I am not ready to decide?”

**Sample answer:** I can open **Why** on the review page to inspect the evidence, then use **Keep this one instead** to preserve an exception. I can leave an undecided passage pending with **Decide later**. Deferring a passage does not record a permanent keep decision.

### 5. “When do the actual documents change? Does a save button change them immediately?”

**Sample answer:** Standards and passage choices are saved during review. Document text changes only after **Finish document review**, when I inspect the exact diff in chat and answer “yes” to approve it. The viewer never writes documents, and the Part 2 demo uses a temporary copy for practice.

Answer sources: [README][src-readme], [Story][src-story], [Review page][src-review], [Final confirmation in the start command][src-start].

## Glossary

| Term | Plain meaning | Example in this walkthrough |
|---|---|---|
| concept | One meaning shared by terms in one or more languages. | A set of examples scored together in one evaluation run. |
| mention | One occurrence of a term at a specific document location. | `시험 묶음` on line 3 of `ko/evaluation.md`. |
| passage | A sentence or paragraph span that provides context for a term. | `시험 묶음을 준비하고 기준 답안을 첨부한다.` |
| translation link | A connection between a translated passage and its corresponding source passage. | The Korean preparation sentence linked to `Prepare an evaluation batch…`. |
| plan | The collected decisions about which occurrences to rename, keep or send to a person. | The list in **Change plan**. |
| verdict | The decision for one mention. | `rename`, `keep` or `review`; `unrelated` preserves an occurrence with a different meaning. |
| Cypher | A query language for reading or changing graph data and relationships. | The statements and returned rows in **Cypher and returned rows**. |
| diff | The exact before-and-after document changes you review before applying them. | `시험 묶음 → 평가 묶음` in the chat preview. |

Definition sources: [data contract][src-contract], [engine description][src-engine], [final change approval][src-start].

[base]: https://github.com/junjunjunbong/termline/tree/0212042b69e4e79f6d9270f8193ef6e326f95498
[viewer]: https://junjunjunbong.github.io/termline/
[src-readme]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/README.md
[src-judges]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/JUDGES.md
[src-web-readme]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/README.md
[src-app]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/app.js
[src-index]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/index.html
[src-story]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/story.js
[src-live]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/live.js
[src-live-view]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/live_view.js
[src-plan]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/plan.js
[src-evidence]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/evidence.js
[src-ui]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/ui.js
[src-vocabulary]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/vocabulary.js
[src-review]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/termline/review.html
[src-review-py]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/termline/review.py
[src-server]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/termline/review_server.py
[src-start]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/plugin/commands/start.md
[src-review-command]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/plugin/commands/review.md
[src-rename]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/plugin/commands/rename.md
[src-demo]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/examples/quickstart/review_demo.py
[src-ko]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/examples/quickstart/docs/ko/evaluation.md
[src-en]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/examples/quickstart/docs/en/evaluation.md
[src-pilot]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/examples/quickstart/docs/en/release.md
[src-rules]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/examples/quickstart/vocab/rules.csv
[src-terms]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/examples/quickstart/vocab/terms.csv
[src-contract]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/docs/CONTRACT.md
[src-engine]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/docs/ENGINE.md
