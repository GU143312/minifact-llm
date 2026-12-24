"""Audit residual wording and bind a comparison to its reference year before reading a table."""
from decimal import Decimal
import re

from .interpret import quantities, normalize
from .ledger import simple, gazetteer, NUM

# Words allowed after matching the place, years, quantity, event and denominator.
# These describe familiar reporting formats. The list is intentionally closed.
WORDS = frozenset("""
a an the of for on in at to by from with its that there this as during was were is are
came stood reached amounted put across according
all whole full entire total annual calendar year years region area throughout
tally number count counts figure figures records record data table report statistics
breakdown show shows showed lists list listed reports reported registered registrations
had saw recorded counted overall
crude rate average population
yearly period reference base baseline taking relative compared comparison
than against difference
""".split())
SCALE = re.compile(r'\b(?:per|for every) (?:(?P<base>(?:one )?hundred|(?:one )?thousand|ten thousand) '
                   r'(?:people|residents|inhabitants|persons))\b|[%‰]')
EVENT = re.compile(r'\blive births\b|\bdeaths\b|\b(?:death|live birth) rate\b')
TREND = re.compile(r'\b(?:fell short of|surpassed|exceeded|outnumbered|trailed|above|below|less|more|'
                   r'fewer|higher|lower|larger|smaller|greater|rose|fell|decreased|increased)\b')
POSITIVE = {'surpassed','exceeded','outnumbered','above','more','higher','larger','greater','rose','increased'}
VALUE = re.compile(r'(?<![\w.])'+NUM+r'(?!\w)')
ANNUAL = re.compile(r"\b(?:all (?:ages|groups) combined|both sexes (?:combined|together)|"
                    r"(?:the )?(?:full|whole|entire) (?:calendar )?year|"
                    r"(?:the )?(?:full|whole|entire) (?:region|area))\b")


def direction(sentence, years):
    """Return whether the first year in the string has the larger total. None means unhandled."""
    trends = list(TREND.finditer(sentence))
    if len(trends)!=1 or len(years)!=2:
        return None
    trend = trends[0]
    left,right = [sentence.index(y) for y in years]
    prior = sentence[:left].strip()
    middle = sentence[left+4:right]
    reference_first = bool(re.search(r'\b(?:relative to|compared (?:to|with)|against|from)\s*(?:the )?$', prior)
                           or re.search(r'\b(?:as (?:the |a )?(?:baseline|base|reference))\b', middle))
    if reference_first:
        # The first year names the comparison base; the direction describes the second.
        if ' than ' in middle or (prior.endswith('from') and ' to ' not in middle):
            return None
    elif ' than ' in middle:
        if trend.start() > right:
            return None
    elif not left < trend.start() < right:
        return None
    return (trend[0] in POSITIVE) != reference_first


def inspect(text, names):
    q = quantities(text,names)
    if not q or len(q['value'])>18:
        return None
    rx,_ = gazetteer(tuple(sorted(names.items())))
    if not text.isprintable() or len(text)>1200 or '@' in text:
        return None
    s = rx.sub(' @ ',simple(text).removesuffix('.')).replace(" @ 's"," @ ")
    s = simple(s)
    events = list(EVENT.finditer(s))
    scales = list(SCALE.finditer(s))
    years = q['years']
    if len(events)!=1 or len(scales)>1 or len(VALUE.findall(s))!=len(years)+1:
        return None
    scales_text = scales[0][0] if scales else ''
    if not scales and ('rate' in s.split() or events[0][0].endswith('rate') or
                       Decimal(q['value'])%1 or 'population' in s):
        return None
    event = int(events[0][0].startswith('death'))
    if len(years)>1:
        if scales or Decimal(q['value'])<=0:
            return None
        high = direction(s,years)
        if high is None:
            return None
        code = ('IJ','KL')[event][int(not high)]
    else:
        if TREND.search(s):
            return None
        pair = ('AB' if not scales_text else
                'EF' if 'hundred' in scales_text or scales_text=='%' else
                'GH' if 'ten thousand' in scales_text else 'CD')
        code = pair[event]
    rest = s
    for pattern in (ANNUAL,SCALE,EVENT,TREND,VALUE):
        rest = pattern.sub(' ',rest)
    rest = rest.replace(',',' ').replace('@',' ')
    if any(token not in WORDS for token in rest.split()):
        return None
    return code


def resolve(text, model, names):
    """The reference-only change keeps the original scope decision. Agreement checks type first."""
    split, free = model['split']['choice'], model['unchecked']['choice']
    explicit = inspect(text,names)
    raw = quantities(text,names)
    directed = split
    if raw and len(raw['years'])==2 and split in 'IJKL':
        rx,_ = gazetteer(tuple(sorted(names.items())))
        high = direction(simple(rx.sub(' place ', simple(text))),raw['years'])
        directed = 'X' if high is None else ('IJ' if split in 'IJ' else 'KL')[int(not high)]
    typed = explicit is not None and (explicit==free or
                    any(explicit in options and free in options for options in ['IJ','KL']))
    scope = free if typed else 'X'
    answer = dict(split=split,unchecked=free,scope=scope,direction=directed,
                  both=explicit if typed else 'X',rules=explicit or 'X')
    return {m:dict(choice=c,decoded=list(normalize(text,c,names))) for m,c in answer.items()}
