"""Deterministic, conservative event proxies. No embeddings, verdicts or model scores."""
from collections import defaultdict
import re
import unicodedata

from scripts.select_news_structure_validation import STOP

COMMON = STOP | set('we me you your my our there they at which or will did do would while what does '
                    'can could these those than people all one first many when more how about who '
                    'after over some if per only out up also any into i t s he she still said'.split())


def words(value):
    value = unicodedata.normalize('NFKD', value.casefold()).encode('ascii', 'ignore').decode()
    return re.findall(r'[a-z]+|[0-9]+', value.replace("'", '').replace(',', ''))


def terms(value):
    return frozenset(words(value)) - COMMON


def shingles(value, width=10):
    seq = words(value)
    return {tuple(seq[i:i+width]) for i in range(len(seq) - width + 1)}


def close(a, b):
    common = len(a & b)
    return bool(common and (100*common >= 40*(len(a)+len(b)-common)
                            or (common >= 4 and 5*common >= 4*min(len(a), len(b)))))


class Index:
    def __init__(self):
        self.texts = set()
        self.articles = set()
        self.postings = defaultdict(list)
        self.evidence = set()

    def reason(self, text, article='', snippets=()):
        if article and article in self.articles:
            return 'same_article'
        if tuple(words(text)) in self.texts:
            return 'same_claim'
        key = terms(text)
        checked = set()
        for word in sorted(key):
            for old in self.postings.get(word, ()):
                if old not in checked and close(key, old):
                    return 'similar_claim'
                checked.add(old)
        if any(self.evidence.intersection(shingles(s)) for s in snippets):
            return 'shared_passage'
        return None

    def add(self, text, article='', snippets=()):
        if article:
            self.articles.add(article)
        key = tuple(words(text))
        if key not in self.texts:
            self.texts.add(key)
            token_set = terms(text)
            for word in token_set:
                self.postings[word].append(token_set)
        for s in snippets:
            self.evidence.update(shingles(s))

    def inspect(self, item):
        return self.reason(item['text'], item['article'], item['answers'])

    def include(self, item):
        self.add(item['text'], item['article'], item['answers'])
