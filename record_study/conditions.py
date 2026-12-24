"""Inspectable date, quantity and comparison markers. These are features, never a truth label."""
from decimal import Decimal
from functools import lru_cache
import math
import re
import unicodedata
from .lexicon import grams

YEAR = re.compile(r'(?<!\d)((?:19|20)\d\d)\s*年')
YEAR_MONTH = re.compile(r'(?<!\d)((?:19|20)\d\d)\s*年\s*(0?[1-9]|1[012])\s*月')
MONTH_DAY = re.compile(r'(?<!\d)(0?[1-9]|1[012])\s*月\s*(0?[1-9]|[12]\d|3[01])\s*[号日]')
ISO = re.compile(r'(?<!\d)((?:19|20)\d\d)([-./])(0?[1-9]|1[012])\2(0?[1-9]|[12]\d|3[01])(?!\d)')
COUNT = ('部','件','所','家','枚','只','艘','辆','台','种','座','场','条','支','根','次','户','份','张','人次','剂次')
# Do not conflate people with doses, attendance with individuals, or rates with points.
MEASURE = {
    '吨':('mass',1000),'千克':('mass',1),'公斤':('mass',1),'克':('mass','.001'),'斤':('mass','.5'),
    '公里':('length',1000),'千米':('length',1000),'米':('length',1),'厘米':('length','.01'),
    '毫米':('length','.001'),'平方米':('area',1),'平方千米':('area',10**6),'平方公里':('area',10**6),
    '公顷':('area',10000),'人':('person',1),'名':('person',1),'位':('person',1),
    '剂':('dose',1),'剂次':('dose',1),'小时':('minutes',60),'分钟':('minutes',1),
    '日龄':('age_days',1),'岁':('age_years',1),'天':('days',1),'例':('case',1),
    '元':('yuan',1),'美元':('usd',1),'欧元':('eur',1),'英镑':('gbp',1),
    '个百分点':('points',1), '%':('percent',1),'倍':('ratio',1),'°C':('celsius',1),
    **{u:(u,1) for u in COUNT if u!='剂次'}}
MULT = {'':1,'千':10**3,'万':10**4,'百万':10**6,'千万':10**7,'亿':10**8,'万亿':10**12}
NUMBER = r'(?<![\d.])([-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)'
UNITS = '|'.join(re.escape(k) for k in sorted(MEASURE,key=len,reverse=True))
# Prefer the complete unit in e.g. 千米 and 千克 to reading 千 as an independent multiplier.
QTY = re.compile(NUMBER + r'\s*(?:(%s)|(%s)\s*(%s))' %
                 (UNITS,'|'.join(sorted((k for k in MULT if k),key=len,reverse=True)),UNITS))
SCOPE = {'同比':'year_on_year','环比':'period_on_period','累计':'cumulative','新增':'new',
         '人均':'per_person','每人':'per_person','平均':'mean','总计':'total','总量':'total',
         '占比':'share','增幅':'growth','增长率':'growth'}
CLAIM = re.compile(r'声称|号称|传言|网传|表示|发言|否认|透露|据报道|宣布|回应|称')
DENY = re.compile(r'辟谣|并无|不实|谣言|澄清|假的|假消息|并非|系伪造|没有(?:证据|依据)|虚假|否认')
RULING = re.compile(r'核查结论|判定为|查证结果|鉴定为|事实查核|谣言粉碎|核实结果|真相是|经核查|经核实|查证为|核查结果|查核结果')
REPORT = re.compile(r'通报|公告|公报|数据显示|统计局|官网|通知|声明|发布|公布|记者获悉')


def quantities(s):
    t = unicodedata.normalize('NFKC',s)
    for hit in QTY.finditer(t):
        value, bare, scale, scaled = hit.groups()
        unit = bare or scaled
        tail = t[hit.end():]
        if unit in ('人','位','名','元') and tail.startswith(('民币','民','单','置','额','次')):
            if not (unit=='元' and tail.startswith('人民币')):
                continue
        kind, factor = MEASURE[unit]
        x = Decimal(value.replace(',','')) * Decimal(factor) * MULT[scale or '']
        yield kind, x, (scale or '') + unit


def wordset(s):
    return grams(re.sub(r'[\d年号月日]+',' ',s),(2,))


@lru_cache(maxsize=16000)
def marks(text):
    s = unicodedata.normalize('NFKC', text)
    ym = {(int(y),int(m)) for y,m in YEAR_MONTH.findall(s)}
    md = {(int(m),int(d)) for m,d in MONTH_DAY.findall(s)}
    y = {int(z) for z in YEAR.findall(s)}
    from datetime import date
    for yy,_,mm,dd in ISO.findall(s):
        i,j,k = int(yy),int(mm),int(dd)
        try:
            date(i,j,k)
        except ValueError:
            continue
        y.add(i)
        ym.add((i,j))
        md.add((j,k))
    md = {(j,k) for j,k in md if k <= (29 if j==2 else 30 if j in (4,6,9,11) else 31)}
    qs = tuple(quantities(s))
    scope = {value for term,value in SCOPE.items() if term in s}
    return (y,ym,md,{q[0] for q in qs},scope,wordset(s),qs)


def recall(x,y):
    return len(x&y)/len(x) if x else 0.


def compare(q,r):
    return (recall(q,r), int(bool(q and r and not q&r)), int(bool(q and not r)))


def attributes(q, evidence):
    ty,tym,tmd,tu,ts,topic,num = marks(q)
    ey,eym,emd,eu,es,body,ev = marks(evidence)
    d = {}
    for name,u,v in [('year',ty,ey), ('month',tym,eym), ('day',tmd,emd),
                     ('unit',tu,eu), ('basis',ts,es)]:
        d[name],d[name+'_other'],d[name+'_missing'] = compare(u,v)
        d[name+'_asked'] = int(bool(u))
    same = {(k,v) for k,v,_ in num}
    present = {(k,v) for k,v,_ in ev}
    by_unit = {k for k,v in same} & {k for k,v in present}
    d.update(terms=recall(topic,body),literal=recall(grams(q,(2,)),grams(evidence,(2,))),
        equal=recall(same,present),
        different=int(bool(by_unit and not same & present)),
        converted=int(any(k==j and v==a and u!=b for k,v,u in num for j,a,b in ev)),
        mixed=int(bool(ty&ey and ey-ty)), multi_year=int(len(ty)>1),
        speech=int(bool(CLAIM.search(q))),voice=int(bool(CLAIM.search(evidence))),
        neg=int(bool(DENY.search(evidence))),ruling=int(bool(RULING.search(evidence))),
        record=int(bool(REPORT.search(evidence))))
    return d


def adjustment(x):
    # No dependence on the value, its direction, a mention of a verdict or document length.
    return (1.1*x['terms'] + .70*x['year'] - 1.10*x['year_other'] +
            .42*x['month'] - .35*x['month_other'] + .25*x['day'] +
            .75*x['unit'] - .25*x['unit_other'] + .5*x['basis'] - .2*x['basis_other'])
