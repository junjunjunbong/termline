"""Position-sensitive rules adapted from scripts/data_checks/B_terms.py."""
import re
from dataclasses import dataclass

FLAGS = re.ASCII | re.IGNORECASE


def rx(pattern):
    return re.compile(pattern, FLAGS)


OLD = rx(r"\bmasters?\b|마스터")
NEW = rx(r"\bcontrol(?:-|[ \t]+|[ \t]*\n[ \t]*)planes?\b|컨트롤[ \t]*(?:\n[ \t]*)?플레인")
URL = rx(r"""(?:https?|ftp)://[^\s()<>"'\]]+|(?:\]\(|(?:href|src)=["']|^\s*\[[^\]]+\]:\s*)[^\s)<>"']+|(?:^|[\s`"(=\[])(?:\.\.?/|/)[\w./#%?-]+""")
GIT_REF = rx(r"(?:/(?:blob|tree|raw|edit|commits|refs/heads)/|raw\.githubusercontent\.com/[^/\s]+/[^/\s]+/)(master)\b")
KEY = rx(r"""[\w.-]+\.(?:io|com)/[\w.-]+|(?:^|[^\w-])(?:role|tier|app|component)\s*[:=]\s*["']?master\b|system:masters\b|&quot;master&quot;""")
BRANCH = rx(r"""마스터\s*브랜치|commits?(?: code)? to master|against master|website` master|master 이외의 브랜치|master에 대한 작은 PR|\bmaster[ -]?(?:branch|브랜치)|(?:branch(?: from)?|브랜치|origin|upstream|checkout|switch|rebase|merged? into|cherry[- ]picked from)[ "'`/]+master\b|\bmaster[`'" ]*(?:브랜치|branch)""")
FLAG = rx(r"(?<![a-z0-9_.-])--[a-z][a-z\d-]*|마스터\s*플래그|\bmaster flag\b")
LOOKUP = rx(r"""(?:term_id|id)=["']masters?["']|^\s*id:\s*master\b|\$\{?MASTER\b""")
METADATA = rx(r"^(?:aliases|slug|id|url|redirect_from|redirect_to):")
IDENT = rx(r"\b[\w]+(?:[-.][\w]+)+\b|<[^< >]*master[^< >]*>")
ROLE_COMPOUND = rx(r"\b(?:multi|single)[- ]masters?(?:[- ](?:VM|nodes?|clusters?))?|\bmaster[- ](?:nodes?|hosts?|VMs?)\b")
OTHER = rx(r"Spark\)? (?:master|마스터)|NFD master|master (?:database|nodes?, slave nodes?)|"
           r"(?:redis|mysql|postgres(?:ql)?|database|salt|chef|puppet|jenkins|mesos|elasticsearch|paddlepaddle|airflow|couchbase) +[“\"]?master|"
           r"(?:레디스|Redis|MySQL)\s*마스터")
ELECTION = rx(r"master[- ]elected|마스터\s*선출|acting master|master of the relevant lease")
ACADEMIC = rx(r"master[’']?s? degree|master (?:class|student|thesis|of science)")
SECRET_KEY = rx(r"master key|마스터\s*키")
REPOSITORY = rx(r"master (?:manifest )?repositor(?:y|ies)\b")
NODE_KEY = rx(r"\bnode-role\.kubernetes\.io/master(?![\w.-])")
GROUP = rx(r"\bsystem:masters\b")
MASTER_FLAG = rx(r"(?<![a-z0-9_.-])--master(?![\w-])|마스터\s*플래그|\bmaster flag\b")
INLINE = rx(r"(`+)(?!`)(.+?)\1")
HISTORY = rx(r"historically (?:called|known)|formerly|previously (?:known|called)|used to be called|이전.{0,24}불렸|과거에는|예전에는")
ROLE = rx(r"\b(?:kubernetes|k8s|cluster)[ -]masters?\b|\bmasters?[- ](?:nodes?|components?|hosts?|VMs?)\b|\b(?:multi|single)[ -]masters?\b|(?:쿠버네티스|클러스터)(?:의)?\s*마스터|마스터\s*(?:노드|VM|컴포넌트)")
RELEASE = rx(r"/releases?/|/[^/]*(?:release[-_.]|[-_.]release)[^/]*\.md$")
RELEASE_EVENT = rx(r"^\s*[-*]\s+(?:added|enabled|removed|deprecated|fixed|introduced|updated|made|implemented)\b")
RELEASE_PR = rx(r"\[#\d+\]|^\s*\[\d+\]:\s*https?://")
MEETING = rx(r"(?:meeting-notes|community-hangout)")
QUOTED = rx(r"^\s*>\s?|^\s*<blockquote\b")
HTML_CODE = rx(r"<(?:code|pre)(?:\s+[^>]*)?>.*?</(?:code|pre)>")
COMMENT = rx(r"^\s*(?:#|//)\s")
ASSET_APP = ("/examples/application/mysql/", "/examples/application/guestbook/",
             "/stateless-application/guestbook.md", "/run-replicated-stateful-application.md")


@dataclass(frozen=True)
class Rule:
    action: str
    kind: str
    concept: str
    pattern: str
    rationale: str


RULES = {
    "git-ref": Rule("keep", "branch/url", "branch", GIT_REF.pattern, "This part of the link selects a Git ref."),
    "url": Rule("keep", "branch/url", "link", URL.pattern, "Changing a destination can break the link or select another Git ref."),
    "branch": Rule("keep", "branch/url", "branch", BRANCH.pattern, "The branch name identifies a Git ref."),
    "key": Rule("keep", "api key", "key", KEY.pattern, "The key, value or group has a literal API identity."),
    "node-key": Rule("keep", "api key", "node-key", NODE_KEY.pattern, "A selector, taint or toleration matches this exact key."),
    "group": Rule("keep", "api key", "group", GROUP.pattern, "Authorization uses this literal group name."),
    "master-flag": Rule("keep", "flag/option", "master-flag", MASTER_FLAG.pattern, "This names the command-line option literally."),
    "flag": Rule("keep", "flag/option", "flag", FLAG.pattern, "The spelling names an option accepted by a program."),
    "lookup": Rule("keep", "identifier", "identifier", LOOKUP.pattern, "The string is a lookup ID or variable."),
    "metadata": Rule("keep", "identifier", "identifier", METADATA.pattern, "This front matter field defines a stable page ID or redirect."),
    "identifier": Rule("keep", "identifier", "identifier", IDENT.pattern, "The spelling is part of a technical identifier."),
    "code": Rule("keep", "code", "literal", "fence, inline code, text asset or process listing", "Preserve the literal in this example or listing."),
    "other": Rule("unrelated", "unrelated", "app", OTHER.pattern, "This role belongs to the application in the example."),
    "election": Rule("unrelated", "unrelated", "election", ELECTION.pattern, "This names the elected leader."),
    "education": Rule("unrelated", "unrelated", "education", ACADEMIC.pattern, "This term identifies an educational qualification or activity."),
    "crypto": Rule("unrelated", "unrelated", "crypto", SECRET_KEY.pattern, "This term identifies a key."),
    "repository": Rule("unrelated", "unrelated", "repository", REPOSITORY.pattern, "The text describes a source repository."),
    "glossary": Rule("keep", "history", "role", "old-term glossary row or legacy entry", "The glossary records the old spelling explicitly."),
    "history": Rule("keep", "history", "role", HISTORY.pattern, "The text records an earlier name or a dated release change."),
    "record": Rule("keep", "history", "record", "release change entry, meeting record or block quotation", "Preserve the wording of the cited record."),
    "tense": Rule("review", "translation", "role", "aligned English historical wording", "The English passage describes an earlier name. Check the tense and visible wording together."),
    "translated": Rule("rename", "node-role prose", "role", "aligned English control plane in prose", "The English counterpart uses the successor in prose."),
    "role": Rule("rename", "node-role prose", "role", ROLE.pattern, "The wording describes the Kubernetes control plane or a node hosting it."),
    "unclear": Rule("review", "ambiguous", "unknown", "no decisive local or aligned cue", "The occurrence needs a human sense decision."),
}

CONCEPTS = {
    "role": ("Kubernetes control plane", "Cluster control functions, including references to the nodes hosting them."),
    "link": ("Link destination", "A URL or path literal, often containing a Git ref."),
    "branch": ("Git branch", "The named branch in a version control operation."),
    "key": ("API literal", "A label, annotation, selector, group or other API value."),
    "node-key": ("node-role.kubernetes.io/master", "The legacy kubeadm node-role label and taint key."),
    "group": ("system:masters", "The Kubernetes authorization group."),
    "master-flag": ("--master option", "A binary's option for addressing the server."),
    "flag": ("Command-line option", "An option name or an explicit reference to that option."),
    "identifier": ("Technical identifier", "A variable, lookup key, resource or host name."),
    "literal": ("Code literal", "A verbatim program, manifest, log or inline code sample."),
    "app": ("Application controller or primary", "The application's own controller, database primary or service role."),
    "election": ("Elected leader", "The holder of a lease or elected application role."),
    "education": ("Academic usage", "A degree, class or related educational term."),
    "crypto": ("Master key", "A key used to protect or manage other keys."),
    "repository": ("Source repository", "The primary repository containing source or manifests."),
    "record": ("Recorded wording", "A quoted statement, dated meeting record or release entry."),
    "unknown": ("Unresolved sense", "The available evidence does not identify a referent."),
}


def covers(pattern, line, start, end):
    return any(m.start() <= start and end <= m.end() for m in pattern.finditer(line))


def prose_successor(block):
    if not block or block.kind in {"code", "asset", "frontmatter"}:
        return False
    text = block.text.replace("\n", " ")
    if OLD.search(text):
        return False
    return any(not any(covers(p, text, *m.span()) for p in (URL, INLINE, KEY, LOOKUP, IDENT))
               for m in NEW.finditer(text))


def classify(path, block, line, match, counterpart=None, legacy_entry=False, line_index=0):
    start, end = match.span()
    if covers(URL, line, start, end):
        return "git-ref" if any(m.span(1) == match.span() for m in GIT_REF.finditer(line)) else "url"
    for pattern, rule in ((NODE_KEY, "node-key"), (GROUP, "group"), (KEY, "key"), (BRANCH, "branch"),
                          (LOOKUP, "lookup"), (MASTER_FLAG, "master-flag"), (FLAG, "flag"),
                          (OTHER, "other"), (ELECTION, "election"), (ACADEMIC, "education"),
                          (SECRET_KEY, "crypto"), (REPOSITORY, "repository")):
        if covers(pattern, line, start, end):
            return rule
    if block.kind == "frontmatter":
        fields = (s for s in reversed(block.text.splitlines()[:line_index + 1]) if re.match(r"^[\w-]+:", s))
        if METADATA.match(next(fields, "")):
            return "metadata"
    if ((block.kind in {"code", "asset"} and not COMMENT.match(line))
            or covers(INLINE, line, start, end) or covers(HTML_CODE, line, start, end)
            or re.match(r"^\s+root\s+\d+\s", line)):
        return "code"
    for token in IDENT.finditer(line):
        if token.start() <= start and end <= token.end() and not ROLE_COMPOUND.fullmatch(token[0]):
            return "identifier"
    if legacy_entry or (path.endswith("/localization_ko.md") and block.kind == "table"):
        return "glossary"
    if any(part in path for part in ASSET_APP) and not covers(ROLE, line, start, end):
        return "other"
    if (block.kind == "quote" or QUOTED.match(line) or MEETING.search(path)
            or (RELEASE.search(path) and (RELEASE_EVENT.match(line) or RELEASE_PR.search(line)))):
        return "record"
    before = re.split(r"[.!?]\s+|[;|]", line[:start])[-1]
    if HISTORY.search(before):
        return "history"
    if counterpart and HISTORY.search(counterpart.text) and OLD.search(counterpart.text):
        return "tense"
    if covers(ROLE, line, start, end) or covers(ROLE_COMPOUND, line, start, end):
        return "role"
    if prose_successor(counterpart):
        return "translated"
    return "unclear"
