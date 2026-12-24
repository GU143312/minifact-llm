"""A reproducible lexical lookup over the 400 annual indicators. Not an oracle for a series."""
from collections import Counter
from functools import lru_cache
import math
import re

from direct_study.common import require
from evidence_study.series_data import dictionary,names,project,UPPER

# Use only words in the query, never a verdict, source article or statistic value.
TOPICS = (
    (r'doctors?|physicians?', 'doctors-per-1000-people'),
    (r'police officers?', 'police-officers-per-1000-people'),
    (r'life expectancy', 'life-expectancy'),
    (r'unemploy\w*|jobless\w*', 'unemployment-rate'),
    (r'multidimensional\w* (?:poor|poverty)', 'share-multi-poverty'),
    (r'food insecurity', 'severe-food-insecurity'),
    (r'literacy|literate', 'cross-country-literacy-rates'),
    (r'cancer', 'deaths-from-cancer-who'),
    (r'greenhouse gas(?:es)?|ghg', 'total-ghg-emissions'),
    (r'carbon dioxide|co[2₂]', 'annual-co2-emissions-per-country'),
    (r'gdp growth|growth (?:rate )?of (?:the )?(?:gdp|economy)|economic growth', 'real-gdp-growth'),
    (r'per capita income|income per capita|gni per capita', 'gross-national-income-per-capita-worldbank'),
    (r'obesity|obese', 'share-of-adults-defined-as-obese'),
    (r'milk', 'milk-production-tonnes'),
    (r'capture fish\w*', 'capture-and-aquaculture-production--capture-fisheries'),
    (r'agricultur\w*|farmers?|farming', 'share-employment-agriculture'),
    (r'armed conflicts?|soldiers? (?:have )?died', 'deaths-in-armed-conflicts-by-country'),
)
ORIGINS = {
    'Rwandans?':'Rwanda','Germans?':'Germany','Libyans?':'Libya','Egyptians?':'Egypt',
    'Indian citizens':'India','Ugandans?':'Uganda','Mexicans?':'Mexico','Portuguese':'Portugal',
    'Dutch':'Netherlands','Cypriots?':'Cyprus','Poles':'Poland','Angolans?':'Angola',
    'Malaysians?':'Malaysia','South Koreans?':'South Korea','Spanish':'Spain',
    'Swedes':'Sweden','Icelanders?':'Iceland','Singaporeans?':'Singapore',
}
DEMONYM = [(re.compile(r'\b(?:'+r+')\b',re.I),p) for r,p in ORIGINS.items()]
OMIT = set(('above across after all also among amount and are around below between because before both '
            'change compared during each for from had has have higher into its last lower less million more '
            'most number now over people per population prior share than that then the their this through '
            'total within those value until very was were what where which while with world year years').split())


def tokens(text):
    return {t.rstrip('s') for t in re.findall(r'[a-z₂0-9]{3,}',text.casefold())
            if t not in OMIT and not t.isdigit()}


@lru_cache(maxsize=1)
def index():
    entries = {k:tokens(p['title']) for k,p in dictionary().items()}
    seen = Counter(t for row in entries.values() for t in row)
    weights = {t:math.log((len(entries)+1)/(n+1))+1 for t,n in seen.items()}
    return entries,weights


def lookup(text):
    entries,weights = index()
    s = text.casefold()
    chosen = []
    def add(key):
        require(key in entries,'Unknown series '+key)
        if key not in chosen:
            chosen.append(key)
    def has(pattern):
        return bool(re.search(r'\b(?:'+pattern+r')\b',s))
    if has('electricity') and has('access|homes?|connected'):
        add('access-to-electricity')
    if has('labou?r') and has('share') and has('gdp'):
        add('labor-share-of-gdp')
    if has('terrorism|terror attacks?') and has('private citizens?|civilians?'):
        add('deaths-from-terrorism-by-target--deaths-from-terrorism,-by-target-(private-citizens-property)')
    if has('aid') and has('gni|national income'):
        side = 'received' if has('received|receives|receiving') else 'given'
        add('foreign-aid-'+side+'-as-a-share-of-national-income'+('-net' if side=='received' else ''))
    for name in ('solar','wind','nuclear','coal','renewables'):
        if has(name) and has('energy|power|electricity|generation|twh'):
            if name!='renewables' and has('twh|terawatt.hours'):
                add('electricity-production-by-source--electricity-generation-from-'+name+
                    ('-power' if name in ('wind','solar') else ''))
            else:
                add('share-electricity-'+name)
    for term,key in TOPICS:
        if has(term):
            add(key)
    if has('nuclear power') and not has('twh|terawatt.hours|percent|per cent|share') and '%' not in s:
        add('electricity-production-by-source--electricity-generation-from-nuclear')
    if has('fossil fuels') and has('renewables') and has('electricity|power'):
        chosen = [k for k in chosen if k!='share-electricity-renewables']
        for category in ('fossil','nuclear','renewable'):
            add('electricity-fossil-renewables-nuclear-line--'+category+'_share_of_electricity')
    if not chosen and has('gdp|gross domestic product'):
        add('gdp-worldbank-constant-usd')
    if chosen:
        return sorted(chosen[:3])
    # Generic fallback. A lookup merely offers material to read. Its semantic fit is not assured.
    query = tokens(s)
    def relevance(k):
        return sum(weights[w] for w in sorted(query&entries[k]))/math.sqrt(max(1,len(entries[k])))
    ranked = sorted(((relevance(k),k) for k in entries),key=lambda pair:(-pair[0],pair[1]))
    if ranked[0][0]>0:
        return [k for score,k in ranked[:2] if score>=ranked[0][0]*.9]
    if has('population|populous'):
        return ['population-total']
    return []


def demonyms(text):
    for rx,country in DEMONYM:
        text = rx.sub(country,text)
    return text


def aliases(text):
    """Only exact occurrences can map to a country in the table."""
    regions,words,pattern = names()
    fields = {}
    for m in pattern.finditer(text):
        code,token = words[m[0].casefold()]
        if token in UPPER and m[0]!=token:
            continue
        fields[m[0].casefold()] = regions[code][0]
    for rx,country in DEMONYM:
        for m in rx.finditer(text):
            fields[m[0].casefold()] = country
    return fields


def retrieve(sid,text,claim_date):
    keys = lookup(text)
    query = dict(text=demonyms(text),date=claim_date,series=keys)
    doc,tags = project(sid,query)
    doc['text'] = text  # Only the search for a location can use the alternative spelling.
    return doc,tags,keys
