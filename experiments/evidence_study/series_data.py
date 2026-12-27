"""Adapt TSVer for an evaluation-only evidence projection. Ignore annotated regions and ranges."""
from collections import defaultdict
from datetime import date
from functools import lru_cache
import csv
import json
import re

from direct_study.common import BASE, F, RAW, T, U, inputs, object_sha, read, require
from evidence_study.annual import Observation,packet
from evidence_study.numeric_data import QA,TS,TRANSFER,cohorts,get_rows,key_for
from evidence_study.quantities import year_roles
from scripts.select_news_structure_validation import article

FOLDER = TS/'time_series'
MIXED = 'CONFLICTING'
LABELS = {'Supported':T,'Refuted':F,'Not Enough Evidence':U,'Cherry-Picking/Conflicting Evidence':MIXED}
MONTHS = 'January February March April May June July August September October November December'.split()
ALIASES = {
    'GBR':'Britain|British|Great Britain|Britons|UK|U.K.|United Kingdom',
    'USA':'United States of America|United States|U.S.A.|U.S.|US|USA|America|Americans|American',
    'OWID_WRL':'world|worldwide|global|globally|planet|globe|earth',
    'AUS':'Australian|Australians','CAN':'Canadian|Canadians','GHA':'Ghanaian|Ghanaians',
    'NGA':'Nigerian|Nigerians','ZAF':'South African|South Africans','KEN':'Kenyan|Kenyans',
    'IND':'Indian|Indians','CHN':'Chinese','FRA':'French','DEU':'German|Germans',
    'ITA':'Italian|Italians','JPN':'Japanese','ESP':'Spanish|Spaniards','PAK':'Pakistani|Pakistanis',
    'NZL':'New Zealander|New Zealanders','BRA':'Brazilian|Brazilians','ARG':'Argentine|Argentinians',
    'MEX':'Mexican|Mexicans','IDN':'Indonesian|Indonesians','RUS':'Russian|Russians|Russia',
    'UKR':'Ukrainian|Ukrainians','TUR':'Turkey|Turkish','PHL':'Filipinos|Filipino','IRL':'Irish',
    'EGY':'Egyptian|Egyptians','THA':'Thai','POL':'Polish','BGR':'Bulgarian',
    'NLD':'Dutch|the Netherlands','NOR':'Norwegian','SWE':'Swedish','CHE':'Swiss','ISR':'Israeli',
    'KOR':'South Korean','IRN':'Iranian','VNM':'Vietnam|Vietnamese','ETH':'Ethiopian',
    'BGD':'Bangladeshi','UGA':'Ugandan|Ugandans','ZMB':'Zambian|Zambians',
    'OWID_AFR':'Africa|Africans|African','OWID_EU27':'European Union|EU','WB_SSA':'Sub-Saharan Africa',
}
SPECIAL = {'OWID_AFR':'Africa','OWID_EU27':'European Union','WB_SSA':'Sub-Saharan Africa'}
UPPER = ('US','USA','UK','EU','U.S.','U.K.','U.S.A.')


def rank(*args):
    return object_sha(['tsver-transfer-v2',*args])


def date_iso(text):
    month,day,year = text.replace(',','').split()
    return date(int(year),MONTHS.index(month)+1,int(day)).isoformat()


@lru_cache(maxsize=1)
def names():
    import yaml
    regions = yaml.safe_load((FOLDER/'country_codes.yaml').read_text(encoding='utf8'))
    regions.update({key:[name] for key,name in SPECIAL.items()})
    terms = {}
    for code,vals in regions.items():
        for term in [*vals,*ALIASES.get(code,'').split('|')]:
            if term and len(term)>1:
                terms[term.casefold()] = (code,term)
    expression = re.compile(r'(?<!\w)(?:'+'|'.join(sorted((re.escape(s) for s in terms),key=len,reverse=True))+
                            r')(?!\w)',re.I)
    return regions,terms,expression


def locations(claim):
    regions,terms,search = names()
    places = []
    for m in search.finditer(claim):
        code,token = terms[m[0].casefold()]
        if token in UPPER and m[0]!=token:
            continue
        if code not in places:
            places.append(code)
    return places


@lru_cache(maxsize=1)
def dictionary():
    desc = read(FOLDER/'metadata.json')
    require(len(desc)==len({a['title'] for a in desc})==400,'Series metadata drift')
    return {row['filename'][:-4]:row for row in desc}


@lru_cache(maxsize=12)
def columns(slug):
    metadata = dictionary()[slug]
    stream = defaultdict(dict)
    file = (FOLDER/'csv'/metadata['filename']).resolve()
    require(file.is_relative_to((FOLDER/'csv').resolve()),'Unregistered series file')
    with file.open(encoding='utf-8',newline='') as fp:
        for row in csv.DictReader(fp):
            year = int(row.pop('Date'))
            if year < 1:
                continue
            for key,v in row.items():
                if v.strip():
                    stream[key][year] = v.strip()
    return dict(stream)


def wanted(text,asof):
    explicit = sorted({k for k,_ in year_roles(text)})
    if re.search(r'\b(?:last year|the previous year)\b',text,re.I):
        explicit = sorted(set(explicit)|{asof-1})
    if re.search(r'\bthis year\b',text,re.I):
        explicit = sorted(set(explicit)|{asof})
    return explicit


def select(series,asof,years,limit):
    """Only pre-statement annual data, plus the statement year if named. Exact endpoints first."""
    available = sorted([y for y in series if y<asof or (y==asof and y in years)],reverse=True)
    selected = []
    def add(y):
        if y in available and y not in selected and len(selected)<limit:
            selected.append(y)
    for y in years:
        add(y)
    for y in available[:3]:
        add(y)
    for y in years:
        for j in (-1,1):
            add(y+j)
    if years:
        for y in available:
            if y>=min(years):
                add(y)
    return sorted(selected)


def safe_fields(raw):
    """Only the identity of the supplied series crosses. Never use locations, intervals, justifications or labels."""
    return dict(text=raw['Claim'],date=date_iso(raw['Date']),series=sorted(raw['TimeSeries'].keys()))


def meeting(meta):
    """Metadata definition, independent of the claim. Include complete sentences up to 300 characters."""
    s = ' '.join(meta['description'].split())
    if len(s)<=300:
        return s
    pos = s.rfind('. ',0,301)
    return s[:pos+1] if pos>=49 else ''


def project(sid,value):
    require(set(value)=={'text','date','series'},'Forbidden annotation in evidence projection')
    claim = value['text']
    asof = date.fromisoformat(value['date']).year
    names_in_text = locations(claim)
    years = wanted(claim,asof)
    observations,notes = [],[]
    ids = value['series']
    regions,_,__ = names()
    pairs = [(slug,place) for slug in ids for place in names_in_text]
    # Limit the number of table rows displayed. Report omissions without dropping examples.
    if len(pairs)>10:
        pairs = pairs[:10]
    limit = min(19,max(3,42//max(1,len(pairs))))
    for slug,place in pairs:
        meta = dictionary()[slug]
        series = columns(slug).get(place,{})
        title,unit = meta['title'].strip(),meta['unit'].strip()
        for yr in select(series,asof,years,limit):
            observations.append(Observation(regions[place][0],title,yr,series[yr],unit))
        definition = meeting(meta)
        if definition and len(ids)<=3:
            note = 'Indicator definition for '+title+'. '+definition
            if note not in notes:
                notes.append(note)
    if observations:
        notes.append('Only the displayed annual records are available. A missing year has no reported value here. '
                     'An amount in another year need not be the same. Dates are calendar years.')
    doc = packet(sid,claim,value['date'],observations,notes)
    tags = dict(series_count=len(ids),region_count=len(names_in_text),n_points=len(observations),
                explicit_years=len(years),clipped=len(ids)*len(names_in_text)>len(pairs),
                absent_year=any(y not in {r.year for r in observations} for y in years),
                no_region=not names_in_text)
    return doc,tags


def source(part):
    require(part in ('dev','test'),'Unsupported source split')
    items = [json.loads(x) for x in (TS/f'tsver_{part}.jsonl').read_text(encoding='utf8').splitlines()]
    require(len(items)=={'dev':24,'test':280}[part] and len({r['Claim'] for r in items})==len(items),
            'Unexpected TSVer inventory')
    return items


def history():
    _,__,___,idx = cohorts({})
    for s in ('fit','dev','bridge','independent','reserve'):
        for r in inputs(s):
            idx.add(r['text'])
    for folder in (QA,TRANSFER):
        for r in read(folder/'data/packets.json'):
            idx.add(r['text'])
    for r in read(RAW/'QuanTemp/data/raw_data/test_claims_quantemp.json'):
        idx.add(r['claim'],article(r['url']))
    for name in ('fit','dev','new'):
        for r in get_rows(name):
            idx.add(r['text'])
    # Include the source articles of our chosen numeric news. No inspection of their verdicts.
    from evidence_study.numeric_data import QUAN
    for name,parts in [('train',('fit','dev')),('val',('new',))]:
        examples = read(QUAN/(name+'_claims_quantemp.json'))
        for group in parts:
            for v in key_for(group):
                r = examples[v['offset']]
                idx.add(r['claim'],article(r['url']))
    for r in source('dev'):
        idx.add(r['Claim'],article(r['URL']))
    return idx


def independent(raw):
    idx = history()
    decisions = {}
    for i in sorted(range(len(raw)),key=lambda k:rank('dedup',k)):
        r = raw[i]
        text,url = r['Claim'],article(r['URL'])
        code = idx.reason(text,url)
        decisions[i] = code or 'independent'
        if not code:
            idx.add(text,url)
    return decisions


def cohort(part='test'):
    rows = source(part)
    subsets = independent(rows) if part=='test' else dict.fromkeys(range(len(rows)),'interface')
    docs,keys = [],[]
    for i,raw in enumerate(rows):
        sid = 'Y-'+rank('handle',part,i)[:18]
        safe = safe_fields(raw)
        doc,features = project(sid,safe)
        docs.append(doc)
        keys.append(dict(id=sid,truth=LABELS[raw['Verdict']],groups=[rank('series',x)[:16] for x in safe['series']],
                         packet=object_sha(doc),selection=subsets[i],**features))
    return sorted(docs,key=lambda x:rank('input',x['id'])),sorted(keys,key=lambda x:rank('key',x['id']))
