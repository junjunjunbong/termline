"""List loose diff evidence missed by single-line pairing for human adjudication."""
import collections
import csv
import difflib
from B_history import candidates, renamed_inputs, lexical
from B_inventory import changes, date, git, RAW, ZERO
from B_terms import OLD, NEW, body

def run():
    combined = set()
    for sha,ct,at,who,email,parents,p,old,new in changes("combined"):
        if old != ZERO and new != ZERO:
            combined.update((sha,p,j) for _,_,j,_,_,_ in candidates(old,new))
    print("Korean novel merge-result path/line candidates",len(combined))
    moves = renamed_inputs()
    with (RAW/"loose_edits.txt").open("w") as out:
        for sha,ct,at,who,email,parents,p,old,new in changes("edits"):
            if not p.startswith("content/ko/") or new==ZERO:
                continue
            if (sha,p) in moves:
                old = git("rev-parse",sha+"^:"+moves[(sha,p)]).decode().strip()
            if old==ZERO or not (lexical(old)[0] & lexical(new)[1]):
                continue
            a,b=body(old).splitlines(),body(new).splitlines()
            ops=difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes()
            existing=list(candidates(old,new))
            for fam in sorted(lexical(old)[0] & lexical(new)[1]):
                left=[]; right=[]
                for op,aa,ab,ba,bb in ops:
                    if op=="equal":
                        continue
                    left.extend((i+1,a[i]) for i in range(aa,ab) if any(m.lastgroup==fam for m in OLD.finditer(a[i])))
                    right.extend((j+1,b[j]) for j in range(ba,bb) if NEW[fam].search(b[j]))
                # Remove identical text carried across a diff (e.g., a moved section).
                al={s for _,s in left}; bl={s for _,s in right}
                used={v[1] for v in existing if v[0]==fam}
                left=[(i,s) for i,s in left if i not in used and s not in bl]
                right=[(j,s) for j,s in right if s not in al]
                if left and right:
                    print("\n",sha[:10],date(ct),p,fam,file=out)
                    for i,s in left:
                        print("-",i,s[:230],file=out)
                    for j,s in right:
                        print("+",j,s[:230],file=out)
if __name__ == "__main__":
    run()
