"""Part B's position-specific literal rules, extended for translated page prose."""
import re
from pathlib import Path

A = re.I | re.ASCII
ENG_OLD = r"(?<![a-zA-Z0-9])masters?(?![a-zA-Z0-9])"
ENG_NEW = r"(?<![a-zA-Z0-9])control[ -]planes?(?![a-zA-Z0-9])"
# Alternate inflections are grouped with their lemma. Forms are tested separately
# for usage; only an attested form or guide entry is reported.
LOCAL = {
    "en": ([], []),
    "bn": (["মাস্টার"], ["কন্ট্রোল প্লেন","নিয়ন্ত্রণ প্যানেল"]),
    "de": ([r"\bMaster(?:knoten|komponent\w*)"], ["Steuerungsebene","Steuerebene","Kontrollebene"]),
    "es": ([r"\bmaestr[oa]s?\b",r"\bmáster(?:es)?\b"], ["plano de control",r"nodos? controlador(?:es)?"]),
    "fa": (["مستر"], ["صفحه کنترل","صفحهٔ کنترل","لایه کنترل"]),
    "fr": ([r"\bma[iî]tres?\b"], ["plan de contrôle"]),
    "hi": (["मास्टर"], ["कंट्रोल प्लेन","कण्ट्रोल प्लेन","नियंत्रण तल"]),
    "id": ([], ["bidang kontrol","bidang kendali"]),
    "it": ([r"\bnod[oi] principal[ei]\b"], ["piano di controllo"]),
    "ja": (["マスター?"], ["コントロールプレーン"]),
    "pl": ([r"\bmaster(?:a|em|owi|ze|ów|ami|ach|y|zy|u)\b",r"węz[łłe]\w* główn\w*"], [r"warstw\w* sterowania"]),
    "pt-br": ([r"\bmestr[ea]s?\b"], ["camada de gerenciamento","plano de controle"]),
    "ru": ([r"\bмастер\w*",r"\bглавн\w* (?:узел|узл\w*)",r"\bведущ\w* (?:узел|узл\w*)"], [r"управляющ\w+ сло\w+",r"плоскост\w* управления",
                             r"панел\w* управления"]),
    "uk": ([r"\bмайст(?:е)?р\w*",r"\bмастер\w*"], [r"панел\w* управління",r"площин\w* керування"]),
    "vi": ([], ["tầng điểu khiển","tầng điều khiển","mặt phẳng điều khiển","bộ điều khiển trung tâm"]),
    "zh-cn": ([r"(?<![宿业])主[节结]点","主控[节结]点"], ["控制平面","控制面"]),
}
def patterns(lang, new=False):
    terms = [ENG_NEW if new else ENG_OLD, *LOCAL[lang][int(new)]]
    return [re.compile(p,re.I) for p in terms]

def combined(lang,new=False):
    return re.compile("|".join(p.pattern for p in patterns(lang,new)),re.I)

URL = re.compile(r"""https?://[^\s<>"']+|(?:\]\(|href=["']|src=["']|^\s*-?\s*/)[^\s)<>]+|(?:/|\.\./)[\w./#%-]*(?:master|whitelist)[\w./#%-]*""", A)
FLAG = re.compile(r"(?<![a-z0-9_.-])--[a-z][a-z\d-]*", A)
KEY = re.compile(r"""[\w.-]+\.(?:io|com)/[\w.-]+|(?:^|[^\w-])(?:role|tier|app|component)\s*[:=]\s*["']?master\b|system:masters|&quot;master&quot;|supported values are .*"master" """.strip(), A)
BRANCH = re.compile(r"(?:commits? to master|against master|website` master|master\W{0,4}(?:branch|ブランチ|分支)|(?:branch|branche|rama|ветк\w*|ветв\w*|origin|upstream|checkout|switch|rebase|cabang)\W{1,8}master\b)",re.I)
CODE = re.compile(r"^\s*(`{3,}|\x7e{3,})")
INLINE = re.compile(r"`+[^`\n]+`+")
IDENT = re.compile(r"(?:[\w.-]+[-.])+(?:master|whitelist)\b|\b(?:master|whitelist)[-.][\w.-]+|<[^< >]*(?:master|whitelist)[^< >]*>|\$MASTER\b",A)
HISTORY = re.compile(r"historically|formerly|previously (?:known|called)|used to be called|legacy term|historique|historiquement|anciennement|anteriormente|históricamente|historisch|antigamente|ранее|исторически|застаріл|історично|歴史的|呼ばれていました|曾被称为|过去被称|以前称|遗留术语|sebelumnya disebut|trước đây",re.I)
OTHER = re.compile(r"(?:Spark\)? master|master[- ]elected|acting master|master of the relevant lease|NFD master|master[’']?s? degree|master (?:key|class|student|thesis|of science)|(?:redis|mysql|database|salt|chef|puppet|jenkins|spark|nfd)[- ]+(?:master|maître|maestro)|master[-/]slave|master/slave)",re.I)
GENERIC = re.compile(r"(?:\b(?:multi|single)[- ]masters?(?:(?:[- ]VM)|(?:[- ]nodes?))?|masters?[- ](?:node\w*|komponente\w*|knoten|VMs?|components?))",re.I)
HTMLCOMMENT = re.compile(r"<!--.*?(?:-->|\Z)",re.S)
MASK = re.compile(r'''\]\([^)]*\)|https?://[^\s)<>"']+|\{#[^}]+\}|\b(?:term_id|href|src|id|class|name)="[^"]*"|<[^<>\n]*?>|\{\{[^{}]*?\}\}''',re.I)
WHITE = re.compile(r"\bwhite[ -]?list(?:s|ed|ing)?\b",A)

def blank(match):
    return re.sub(r"[^\r\n]", " ", match[0])

def uncomment(body):
    return HTMLCOMMENT.sub(blank,body)

def mask(match):
    # Keep visible Hugo tooltip text, including its exact columns.
    visible = re.search(r'\btext="([^"]*)"',match[0])
    if not visible:
        return blank(match)
    a,b=visible.span(1)
    return " "*a + match[0][a:b] + " "*(len(match[0])-b)

def visible(line):
    return MASK.sub(mask,line)

def spans(rx, text, start, end):
    return any(m.start()<=start and m.end()>=end for m in rx.finditer(text))

def occurrences(path, body, matcher, dated_blog=True):
    if not matcher.search(body):
        return
    area=path.split("/",2)[-1]
    fence=None
    front=body.startswith("---")
    field=""
    for n,line in enumerate(uncomment(body).splitlines(),1):
        if front and n>1:
            if line.strip()=="---":
                front=False
            elif (key:=re.match(r"^([a-z_]+):",line)):
                field=key[1]
        delim=CODE.match(line)
        if delim:
            val=delim[1]
            if fence is None:
                fence=val
            elif val.startswith(fence) and not line[delim.end():].strip():
                fence=None
        for m in matcher.finditer(line):
            a,b=m.span()
            if front and field in {"aliases","aka","id","tags","full_link"}:
                label="identifier"
            elif spans(KEY,line,a,b):
                label="api key"
            elif spans(URL,line,a,b) or spans(BRANCH,line,a,b):
                label="branch/url"
            elif spans(FLAG,line,a,b):
                label="flag/option"
            elif ("nfd-master.html" in line and line[a:b].casefold()=="master"
                  or "master of the relevant lease" in line or spans(OTHER,line,a,b)) or any(k in area for k in ("guestbook","run-replicated-stateful-application","examples/application/mysql/")) and not re.search("Kubernetes.{0,12}master",line,re.I):
                label="unrelated"
            elif re.search(r"│\s*(?:control-plane|master)#",line,re.I):
                label="code"
            elif (fence or Path(path).suffix.lower() not in {".md",".markdown",".html",".txt"}) and not line.lstrip().startswith("#") or spans(INLINE,line,a,b) or re.match(r"^\s+root\s+\d+\s",line):
                label="code"
            elif 'class="metric_name"' in line or re.match(r"^id:\s",line) or not visible(line)[a:b].strip() or (spans(IDENT,line,a,b) and not spans(GENERIC,line,a,b)):
                label="identifier"
            elif ((dated_blog and area.startswith("blog/")) or area.startswith(("release/","releases/")) or area.endswith("/glossary/master.md")
                  or "/contribute/localization" in area or HISTORY.search(line)):
                label="history"
            else:
                label="plain"
            yield n,a+1,m[0],label
