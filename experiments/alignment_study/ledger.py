"""Conservative numeric verifier. Only the public directory, the assertion and presented rows are inputs."""
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
import re

from .shared import F, T, U

TYPE = {('live births', False): 'LBIRTH', ('deaths', False): 'DEATH',
        ('live births', True): 'GBIRTHRT', ('deaths', True): 'GDEATHRT'}
NUM = r'(?:[1-9]\d{0,2}(?:,\d{3})+|0|[1-9]\d*)(?:\.\d+)?'
RATE = r'(?:per|for every) (?P<base>100|1,?000|10,?000) (?:people|residents|inhabitants|persons)'
OBS = re.compile(r'Eurostat demo_r_gind3 \| (.+?) \[([A-Z0-9]{5})\] \| ([12]\d{3}) \| '
                 r'(Live births|Deaths) \| (' + NUM + r') \| (count|per 1,000 people)')
FACT = re.compile(r'(?P<value>' + NUM + r') (?:(?P<sign>more|fewer) )?'
                  r'(?P<item>live births|deaths)(?: ' + RATE + r')?')
YEAR = re.compile(r'\b(?:in|during|for) ([12]\d{3})\b')
# An explicit grammar declines to interpret approximations, attributions, conjunctions or negations.
LAYOUTS = [
    r'TIME,? PLACE (?:registered|reported|had|recorded|saw) NUM',
    r'PLACE (?:registered|reported|had|recorded|saw) NUM TIME',
    r'PLACE TIME (?:recorded|had|registered) NUM',
    r'(?:eurostat|the table) (?:lists|reports|shows) NUM (?:in|for) PLACE TIME',
    r'(?:the figure|the value) for PLACE TIME (?:was|stood at) NUM',
    r'NUM were (?:registered|recorded|reported) in PLACE TIME',
    r'TIME,? (?:the figure|the value) for PLACE (?:was|stood at) NUM',
    r'TIME,? PLACE (?:registered|reported|recorded|had|saw) NUM than TIME',
    r'PLACE (?:registered|reported|recorded|had|saw) NUM TIME than TIME',
]


@dataclass(frozen=True)
class Query:
    code: str
    years: tuple
    series: str
    reported: Decimal
    base: int

    def keys(self):
        return [(self.code, y, self.series) for y in self.years]


def decimal(s):
    return Decimal(s.replace(',', ''))


def simple(x):
    return ' '.join(x.casefold().split())


@lru_cache(maxsize=4)
def gazetteer(names):
    by_name = {}
    for k, v in names:
        by_name.setdefault(simple(v), []).append(k)
    rx = re.compile(r'(?<!\w)(?:' + '|'.join(re.escape(x) for x in sorted(by_name, key=lambda x: (-len(x), x)))
                    + r')(?!\w)')
    return rx, by_name


def parse(text, directory):
    """Return a typed assertion only when every clause is accounted for."""
    rx, by_name = gazetteer(tuple(sorted(directory.items())))
    s = simple(text).removesuffix('.')
    places = rx.findall(s)
    if len(places) != 1 or len(by_name[places[0]]) != 1:
        return None
    code, = by_name[places[0]]
    s = rx.sub('PLACE', s)
    fields = list(FACT.finditer(s))
    if len(fields) != 1:
        return None
    found = fields[0]
    s = FACT.sub('NUM', s)
    years = tuple(int(m) for m in YEAR.findall(s))
    layout = YEAR.sub('TIME', s)
    if not any(re.fullmatch(spec, layout) for spec in LAYOUTS):
        return None
    delta = bool(found['sign'])
    if len(years) != (2 if delta else 1) or len(set(years)) != len(years):
        return None
    base = int(decimal(found['base'])) if found['base'] else 0
    value = decimal(found['value'])
    if (delta and (not value or base)) or (not base and value % 1):
        return None
    if found['sign'] == 'fewer':
        value = -value
    return Query(code, years, TYPE[found['item'], bool(base)], value, base)


def evidence(line, directory):
    m = OBS.fullmatch(line)
    if not m or directory.get(m[2]) != m[1]:
        return None
    val = decimal(m[5])
    rate = m[6] != 'count'
    if not rate and val % 1:
        return None
    return (m[2], int(m[3]), TYPE[m[4].lower(), rate]), val


def mismatch(need, nearby):
    axes = ('region', 'period', 'series')
    candidates = [tuple(a for a, b, c in zip(axes, need, k) if b != c) for k in nearby]
    return sorted({v[0] for v in candidates if len(v) == 1})


def verify(text, passages, directory, lookup=None):
    """Do not use a claim value as a search term. Never infer a count from a rate alone."""
    q = parse(text, directory)
    if q is None:
        return dict(verdict=U, reason='outside_grammar', used=[], added=[])
    available = {}
    used, added, conflicts, missing = [], [], [], []
    for pos, line in enumerate(passages):
        obs = evidence(line, directory)
        if obs is None:
            return dict(verdict=U, reason='unverified_format', used=[], added=[])
        k, value = obs
        available.setdefault(k, {}).setdefault(value, pos)
    for k in q.keys():
        if len(available.get(k, ())) > 1:
            conflicts.append(list(k))
        if k not in available and lookup is not None:
            line = lookup(k)
            if line:
                obs = evidence(line, directory)
                if obs is not None and obs[0] == k:
                    available[k] = {obs[1]: len(passages) + len(added)}
                    added.append(line)
        if k not in available:
            missing.append(dict(key=list(k), differences=mismatch(k, available)))
        else:
            used.extend(sorted(available[k].values()))
    common = dict(keys=[list(k) for k in q.keys()], used=used, added=added)
    if conflicts:
        return dict(verdict=U, reason='conflicting_records', conflicts=conflicts, **common)
    if missing:
        return dict(verdict=U, reason='missing_fields', missing=missing, **common)
    values = [next(iter(available[k])) for k in q.keys()]
    actual = values[0] if len(values) == 1 else values[0] - values[1]
    if q.base:
        actual = actual * q.base / 1000
    ok = actual == q.reported
    return dict(verdict=T if ok else F, reason='exact' if ok else 'value_conflict',
                stated=str(q.reported), observed=str(actual), denominator=q.base, **common)
