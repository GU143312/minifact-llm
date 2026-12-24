"""Format sensitivity only, fixed after seeing development syntax. No dropped rows."""
import re


def relaxed(raw,n,answers,done=True):
    # Some responses contain a bare class. Others use U followed by a citation to
    # incomplete evidence rather than the requested zero. No guesses from prose.
    lines=[s.strip() for s in raw.splitlines() if s.strip()]
    parsed=dict(vote='X',links=[],valid=False)
    if not lines or not done:
        return parsed
    last=re.fullmatch(r'(?:ALL\s+)?([SRU])',lines[-1])
    if not last:
        return parsed
    parsed['vote']=last[1]
    if len(lines)!=n+1:
        return parsed
    votes=[]
    for i,s in enumerate(lines[:-1],1):
        m=re.fullmatch(str(i)+r'\s+([SRU])([0-9]{1,3})',s)
        if not m or not 0<=int(m[2])<=answers or m[1]!='U' and int(m[2])==0:
            return parsed
        votes.append(dict(code=m[1],ref=int(m[2])))
    parsed.update(links=votes,valid=True)
    return parsed
