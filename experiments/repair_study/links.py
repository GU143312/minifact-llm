"""Text-only features. Co-occurrence is an input to the classifier, never itself a verdict."""
from decimal import Decimal
from functools import lru_cache
import re
import unicodedata
from record_study import conditions as co
from record_study.lexicon import canonical,grams
from .shared import need

SEPS=re.compile(r'[。!?！？;；\n]+')
YEAR=re.compile(r'(?<!\d)((?:19|20)\d{2})\s*(?:年|(?=[./-]\d{1,2}))')
DIRECTION=re.compile('增加|增长|上涨|攀升|提升|提高|上升|高于|扩大|超过|下降|减少|降至|降低|下跌|下滑|低于|收窄|减少|回落')
DECREASE={'下降','减少','降至','降低','下跌','下滑','低于','收窄','回落'}
BOUND=re.compile('不低于|至少|逾|超过|多于|大于|不足|低于|小于|(?:约|近|多达|最高|最低|将近|仅有|不到|超)(?=.{0,2}[0-9])')
DIGITS=re.compile(r'\d+(?:[.]\d+)?')
STATEMENT=re.compile('预测|计划|有望|即将|可能|预计|或将|拟于|准备|打算|争取|预计|预期')
SCOPE=('同比','环比','累计','新增','人均','平均','占比','比重','当月','全年','分别','其中','截至','截止','将','已','首次','只有','均为','各地','全部','所有','都')
EXTRA=('显示','数据','调查','发生','发布','通报','声明','记者','新闻','来源','原标题','标题','专家','表示','称','不会','并未','不代表','证实','错误','认为','根据','网友','相关','我们','信息','近日','昨日','当日','当天','当地','年','月','日','来源：','更多','关注','转载','点击','评论','首页','本站','如有','版权','页面')
FIELDS=('terms','literal','year','year_other','year_missing','year_asked','month','month_other',
        'month_missing','month_asked','day','day_other','day_missing','day_asked','unit','unit_other',
        'unit_missing','unit_asked','basis','basis_other','basis_missing','basis_asked',
        'mixed','multi_year','speech','voice','neg','ruling','record')


def recall(x,y):
    return len(x&y)/max(1,len(x))


def topic(t):
    return re.sub('[^A-Za-z\u3400-\u9fff]','',re.sub(r'\d+\s*[年月日号]?','',t))


def windows(s):
    # Local comparisons use a continuous region of at most 142 source characters.
    if len(s)<=142:
        return [(0,len(s))]
    starts={0,len(s)-142}
    starts.update(range(0,len(s)-141,70))
    starts.update(m.end() for m in SEPS.finditer(s) if m.end()<len(s)-142 and m.end()-m.start()<=3)
    return [(i,i+142) for i in sorted(starts)]


def local(q,t):
    """Focus on nearby topic words. No target value or outcome used for choosing a quote."""
    terms=co.marks(q)[5]
    if len(t)<=142:
        return 0,len(t)
    a,b=max(windows(t),key=lambda ab:(sum(w in t[ab[0]:ab[1]] for w in terms),-ab[0]))
    return a,b


@lru_cache(maxsize=8000)
def query(s):
    t=topic(s)
    return t,tuple(grams(t,(k,)) for k in (1,2,3,4,6)),co.marks(s)


def proximity(a,b):
    # mappable topic spans, as opposed to matching digits somewhere on a page
    if not a or not b:
        return [0.,0.,0.,0.]
    seq=[i for i in range(len(a)-1) if a[i:i+2] in b]
    if not seq:
        return [0.,0.,0.,0.]
    run=best=1
    for x,y in zip(seq,seq[1:]):
        run=run+1 if y==x+1 else 1
        best=max(best,run)
    return [best/max(1,len(a)-1),len(seq)/max(1,len(a)-1),float(seq[0]==0),float(seq[-1]==len(a)-2)]


def matches(q,t):
    t=unicodedata.normalize('NFKC',t)
    d=co.attributes(q,t)
    top,groups,_=query(q)
    body=topic(t)
    a,b=local(q,t)
    spot=t[a:b]
    sub=co.attributes(q,spot)
    def sc(w):
        return {k for k in SCOPE if k in w}
    statement=bool(STATEMENT.search(t))
    return ([d[x] for x in FIELDS]+[sub[x] for x in FIELDS if x not in
            ('multi_year','speech') and not x.endswith('_asked')]+
            [sum(k in body for k in group)/max(1,len(group)) for group in groups]+
            proximity(top,body)+proximity(top,topic(spot))+
            [recall(sc(q),sc(t)),recall(sc(q),sc(spot)),bool(STATEMENT.search(q)),statement,
             bool(BOUND.search(q)),bool(BOUND.search(t)),len(q),len(t),len(body),len(t.splitlines()),
             sum(len(l.strip())<=7 for l in t.splitlines()),len(SEPS.findall(t)),len(YEAR.findall(t)),
             len(DIGITS.findall(t)),len(co.marks(t)[-1]),len(co.marks(t)[0]),len(co.marks(q)[-1]),
             len(co.marks(q)[0]),len(co.marks(t)[5]),len(co.marks(q)[5]),len(DIGITS.findall(q))]+
            [min(t.count(term),4) for term in EXTRA])


def search_features(ranks,doc):
    out=[]
    for view in ('topic','literal'):
        ranked=ranks[view]
        i,value=next(((j+1,x) for j,(p,x) in enumerate(ranked) if p==doc),(41,0.))
        best=ranked[0][1]
        out.extend([i,1/i,value,value/max(1e-8,best),best-value])
    return out


def direction(s):
    m=DIRECTION.findall(s)
    return 0 if not m else -1 if m[-1] in DECREASE else 1


def values(s):
    """Extract signed quantities, linking only local cues. Preserve missing attributes."""
    text=unicodedata.normalize('NFKC',s)
    for m in co.QTY.finditer(text):
        left,right=m.span()
        amount,unit,scale,last=m.groups()
        unit=unit or last
        if unit in ('人','名','位','元') and text[right:].startswith(('民币','民','单','置','额','次')):
            if unit!='元' or not text[right:].startswith('人民币'):
                continue
        kind,factor=co.MEASURE[unit]
        value=Decimal(amount.replace(',',''))*Decimal(factor)*co.MULT[scale or '']
        context=re.split('[。！？;；\\n]',text[max(0,left-95):left])[-1]
        clause=re.split('[,，、]',context)[-1]
        after=text[right:right+12]
        sign=direction(clause[-14:])
        value=value if sign!=-1 else -abs(value)
        qualifiers=frozenset(co.SCOPE[u] for u in co.SCOPE if u in clause[-22:])
        yield (kind,value,sign,qualifiers,tuple(YEAR.findall(context)),co.wordset(clause[-24:]+after),
               bool(BOUND.search(clause[-10:])))


def compare_numbers(q,t):
    targets=list(values(q))
    corpus=list(values(t))
    def row(a):
        kind,v,sg,basis,date,words,bound=a
        comp=[]
        old_years=set(date) or set(YEAR.findall(q))
        for g,z,u,other,when,context,hedge in corpus:
            if kind!=g:
                continue
            near=recall(words,context)
            same=v==z
            uses=set(when)
            yr=int(bool(uses&old_years))-int(bool(old_years and uses and not uses&old_years))
            scope=int(bool(basis&other))-int(bool(basis and other and not basis&other))
            match=near+.18*yr+.12*scope
            comp.append([match,near,yr,scope,same,bool(v and abs(v)==abs(z)),
              bool(sg and u and sg!=u),int(hedge),bool(old_years and not uses),
              float(abs(v-z)/max(abs(v),abs(z),Decimal(1)))])
        choose=max(comp,key=lambda x:x[0]) if comp else [0]*10
        return [int(bound),int(bool(comp)),any(c[4] for c in comp),any(c[4] and c[2]>0 for c in comp),
                any(c[4] and (c[2]<0 or c[3]<0) for c in comp),
                any(not c[4] and c[2]>0 and c[1]>.15 for c in comp),*choose]
    x=[row(a) for a in targets] or [[0]*16]
    return [len(targets),len(corpus)]+[float(fn(a)) for fn in (min,max) for a in zip(*x)]


def evidence(q,excerpts):
    """Features for the verdict stage only, including direction, numbers and local conflicts."""
    need(excerpts,'No material')
    result=[]
    for part in excerpts:
        a,b=local(q,part)
        region=part[a:b]
        attr=co.attributes(q,part)
        raw=co.attributes(q,region)
        tags=('equal','different','converted','year','month','day','unit','basis',
              'year_other','month_other','day_other','unit_other','basis_other',
              'terms','literal','mixed','neg','record','voice')
        result.append(compare_numbers(q,part)+[attr[w] for w in tags]+[raw[w] for w in tags]+
           [direction(q)*direction(region),bool(STATEMENT.search(region)),bool(BOUND.search(region))]+
           proximity(topic(q),topic(region)))
    return [float(fn(a)) for fn in (min,max) for a in zip(*result)]
