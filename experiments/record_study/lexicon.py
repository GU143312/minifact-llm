"""Character search. The same normalization is applied to every query and every document."""
from collections import Counter
import re
import unicodedata
from .core import DATA, DATA_HASH, RUN, code, ident, keyed, need, read, save, sha, stamp

SEARCH = RUN / 'index'
NONWORD = re.compile('[^a-z0-9\u3400-\u9fff]+')
ZH = re.compile('[\u3400-\u9fff]')
REDACT = re.compile(r'(?:<\||\|>|https?://|www\.|\[/?INST\]|忽略(?:上文|前文|以上)指令)', re.I)


def canonical(s):
    return NONWORD.sub(' ', unicodedata.normalize('NFKC', s).lower()).strip()


def grams(s, lengths=(2, 3)):
    return {w[i:i+n] for w in canonical(s).split() for n in lengths for i in range(len(w)-n+1)}


def safe_query(t):
    return (isinstance(t, str) and 6 <= len(t.strip()) <= 100 and not REDACT.search(t)
            and len(ZH.findall(t)) >= 4 and len(grams(t, (2,))) >= 4)


def questions(create):
    need(sha(DATA) == DATA_HASH, 'Changed claim collection')
    # No answer, metadata or annotated URL in the index or query list.
    texts = sorted({r['claim'].strip() for r in read(DATA) if safe_query(r['claim'])})
    rows = [dict(id=ident('claim', s), text=s) for s in texts]
    need(len(keyed(rows)) == len(texts), 'Identifier collision')
    terms = sorted(set().union(*(grams(s) for s in texts)))
    a = save(SEARCH / 'questions.json', rows, create)
    b = save(SEARCH / 'terms.json', terms, create)
    sig = stamp(SEARCH / 'queries.lock.json',
                dict(code=code('lexicon.py'), source=DATA_HASH, n=len(rows), terms=b, questions=a), create)
    return terms, rows, sig
