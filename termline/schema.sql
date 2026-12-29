-- termline store, version 1. Each file is a rebuildable index over vocab/*.csv and the scanned documents.
--
-- Vocabulary tables may keep "" where a CSV cell is empty, so their references to sources and concepts
-- are checked by compile_vocab instead of a foreign key. References written by the scanner are NULL when absent.

CREATE TABLE sources (
    id TEXT PRIMARY KEY NOT NULL,
    url TEXT,
    rev TEXT,
    license TEXT
);

CREATE TABLE concepts (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT,
    definition TEXT,
    status TEXT,
    proposal_id TEXT,
    vector BLOB                         -- 256 little-endian 32-bit floats
);

CREATE TABLE terms (
    id TEXT PRIMARY KEY NOT NULL,
    concept_id TEXT NOT NULL REFERENCES concepts(id),
    lang TEXT NOT NULL,
    text TEXT NOT NULL,
    status TEXT NOT NULL,
    note TEXT,
    source_id TEXT
);

CREATE TABLE rules (
    id TEXT PRIMARY KEY NOT NULL,
    action TEXT NOT NULL,
    kind TEXT NOT NULL,
    pattern TEXT,
    concept_id TEXT,                    -- the concept the rule applies to; "" for every concept
    referent_id TEXT,                   -- the concept a matching mention refers to instead
    rationale TEXT,
    source_id TEXT,
    sort_order INTEGER NOT NULL,        -- position in rules.csv; negative for built-in rules
    options TEXT                        -- JSON
);

CREATE TABLE changes (
    id TEXT PRIMARY KEY NOT NULL,
    from_concept TEXT,
    from_term TEXT,
    lang TEXT,
    to_term TEXT,
    decided_by TEXT,
    date TEXT,
    note TEXT,
    rev TEXT,
    translation_links INTEGER           -- 1 when the scan recorded translation links
);

CREATE TABLE documents (
    id TEXT PRIMARY KEY NOT NULL,
    path TEXT NOT NULL,                 -- relative to the corpus
    project_path TEXT,                  -- relative to the project
    lang TEXT NOT NULL,
    rev TEXT,
    blocks INTEGER,
    english_plurals INTEGER,
    aligned INTEGER,
    paired INTEGER,
    digest TEXT,
    source_id TEXT REFERENCES sources(id)
);

CREATE TABLE passages (
    id TEXT PRIMARY KEY NOT NULL,
    document_id TEXT REFERENCES documents(id) ON DELETE CASCADE,
    line INTEGER,
    kind TEXT,
    text TEXT,
    lang TEXT,
    content TEXT,
    literal_spans TEXT,                 -- JSON
    digest TEXT
);

CREATE TABLE passage_decisions (
    id TEXT PRIMARY KEY NOT NULL,
    change_id TEXT,
    scope TEXT,
    path TEXT,
    lang TEXT,
    sentence TEXT,
    occurrence INTEGER,
    occurrences INTEGER,
    start INTEGER,
    surface TEXT,
    action TEXT,
    replacement TEXT,
    date TEXT,
    decided_by TEXT,
    applied TEXT,
    previous_scopes TEXT
);

CREATE TABLE mentions (
    id TEXT PRIMARY KEY NOT NULL,
    passage_id TEXT REFERENCES passages(id) ON DELETE CASCADE,
    scope TEXT,
    surface TEXT,
    start INTEGER,
    "end" INTEGER,
    line INTEGER,
    col INTEGER,
    target_term TEXT,                   -- the term to suggest if a source passage supports the rename
    translation_rule TEXT,
    history_candidates TEXT,            -- JSON array of rule ids
    concept_id TEXT REFERENCES concepts(id),
    form_term_id TEXT REFERENCES terms(id),
    rule_id TEXT REFERENCES rules(id),
    suggested_term_id TEXT REFERENCES terms(id),
    -- Set when a source passage decided: both passages and the local decision it replaced.
    decision_source_passage TEXT,
    decision_translated_passage TEXT,
    decision_local_rule TEXT,
    decision_local_action TEXT,
    decision_local_concept TEXT,
    decision_local_replacement TEXT
);

CREATE TABLE proposals (
    id TEXT PRIMARY KEY NOT NULL,
    key TEXT,
    text TEXT,
    lang TEXT,
    definition TEXT,
    proposed_by TEXT,
    date TEXT,
    status TEXT,
    decision TEXT,
    concept_id TEXT,
    term_id TEXT,
    edited_text TEXT,
    edited_definition TEXT,
    decided_on TEXT,
    decided_by TEXT,
    spelling_kind TEXT,
    evidence_ids TEXT,                  -- JSON array of passage ids
    change_targets TEXT,                -- JSON object from change id to wording
    became_term_id TEXT REFERENCES terms(id)
);

CREATE TABLE findings (
    id TEXT PRIMARY KEY NOT NULL,
    kind TEXT,
    text TEXT,
    lang TEXT,
    definition TEXT,
    forms TEXT,                         -- JSON
    meanings TEXT,                      -- JSON
    status TEXT,
    decision TEXT,                      -- JSON
    date TEXT,
    decided_by TEXT
);

CREATE TABLE change_sources (
    change_id TEXT NOT NULL REFERENCES changes(id) ON DELETE CASCADE,
    source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    PRIMARY KEY (change_id, source_id)
) WITHOUT ROWID;

CREATE TABLE change_retires (
    change_id TEXT NOT NULL REFERENCES changes(id) ON DELETE CASCADE,
    term_id TEXT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    replacement TEXT,
    PRIMARY KEY (change_id, term_id)
) WITHOUT ROWID;

CREATE TABLE change_adopts (
    change_id TEXT NOT NULL REFERENCES changes(id) ON DELETE CASCADE,
    term_id TEXT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    PRIMARY KEY (change_id, term_id)
) WITHOUT ROWID;

CREATE TABLE term_translates (
    src_term_id TEXT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    dst_term_id TEXT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    PRIMARY KEY (src_term_id, dst_term_id)
) WITHOUT ROWID;

CREATE TABLE term_replaced_by (
    old_term_id TEXT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    new_term_id TEXT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    PRIMARY KEY (old_term_id, new_term_id)
) WITHOUT ROWID;

CREATE TABLE translation_links (
    passage_id TEXT NOT NULL REFERENCES passages(id) ON DELETE CASCADE,
    source_passage_id TEXT NOT NULL REFERENCES passages(id) ON DELETE CASCADE,
    method TEXT,
    basis TEXT,
    consistent INTEGER,                 -- 1 passed the content check, 0 contradicted, NULL not recorded
    check_detail TEXT,
    PRIMARY KEY (passage_id, source_passage_id)
) WITHOUT ROWID;

CREATE TABLE passage_uses (
    passage_id TEXT NOT NULL REFERENCES passages(id) ON DELETE CASCADE,
    term_id TEXT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    history_rule TEXT,
    PRIMARY KEY (passage_id, term_id)
) WITHOUT ROWID;

CREATE TABLE mention_changes (
    mention_id TEXT NOT NULL REFERENCES mentions(id) ON DELETE CASCADE,
    change_id TEXT NOT NULL REFERENCES changes(id) ON DELETE CASCADE,
    replacement TEXT,
    PRIMARY KEY (mention_id, change_id)
) WITHOUT ROWID;

CREATE TABLE mention_reviews (
    mention_id TEXT NOT NULL REFERENCES mentions(id) ON DELETE CASCADE,
    decision_id TEXT NOT NULL REFERENCES passage_decisions(id) ON DELETE CASCADE,
    PRIMARY KEY (mention_id, decision_id)
) WITHOUT ROWID;

CREATE TABLE proposal_similar (
    proposal_id TEXT NOT NULL REFERENCES proposals(id) ON DELETE CASCADE,
    concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    score REAL,
    method TEXT,
    PRIMARY KEY (proposal_id, concept_id)
) WITHOUT ROWID;

CREATE INDEX terms_concept ON terms(concept_id);
CREATE INDEX terms_lang_status ON terms(lang, status);
CREATE INDEX rules_concept ON rules(concept_id);
CREATE INDEX documents_path ON documents(path);
CREATE INDEX documents_project_path ON documents(project_path, lang);
CREATE INDEX passages_document ON passages(document_id);
CREATE INDEX passages_lang ON passages(lang);
CREATE INDEX passage_decisions_path ON passage_decisions(path, lang);
CREATE INDEX passage_decisions_change ON passage_decisions(change_id, scope);
CREATE INDEX mentions_passage ON mentions(passage_id);
CREATE INDEX mentions_scope ON mentions(scope);
CREATE INDEX mentions_rule ON mentions(rule_id);
CREATE INDEX mentions_concept ON mentions(concept_id);
CREATE INDEX mentions_form ON mentions(form_term_id);
CREATE INDEX mention_changes_change ON mention_changes(change_id);
CREATE INDEX mention_reviews_decision ON mention_reviews(decision_id);
CREATE INDEX translation_links_source ON translation_links(source_passage_id);
CREATE INDEX passage_uses_term ON passage_uses(term_id);
CREATE INDEX proposals_key ON proposals(key);
CREATE INDEX proposals_status ON proposals(status);

PRAGMA user_version = 1;
