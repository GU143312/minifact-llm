"""Produce auditable follow-up questions on English source passages. Never decide truth from a number."""
from argparse import ArgumentParser
from datetime import date
import json
from pathlib import Path
import re

from direct_study.common import read,require
from direct_study.predict import normalize
from evidence_study.alignment import EXCLUDE
from evidence_study.quantities import TERM,amounts,calendar,year_roles

DROP = EXCLUDE | set(('last previous year years month months quarter day calendar this current now annual '
                      'during every first had reported also since between approximately new there same each '
                      'based could about least less most nearly only over past after before'
                      ).split())
RELATIVE = re.compile(r'\b(last year|(?:the )?previous year|this year|next year|currently|today|now|'
                      r'(?:past|last|prior|previous) (?:[a-z]+|\d+) (?:years?|months?)|\d+ years? ago)\b',re.I)
PRECISE = re.compile(r'\b(?:fiscal|financial|quarter(?:ly)?|q[1-4]|jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|'
                     r'apr(?:il)?|may(?=\s+(?:\d|of))|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|'
                     r'oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b|\b\d{4}[-/]\d\d?[-/]\d\d?\b',re.I)
COMPLEX = re.compile(r"\b(?:no longer|never|not|cannot|only|except|ago|declined|rose|increased?|"
                     r"grew|growth|fell|decreased?|doubled|raised|higher|lower|compared|between|"
                     r"(?:by|per) (?:the )?end|nearly|almost|projected|forecast|expected|plans?|"
                     r"will|would|might|if)\b|n't\b|\b\d+(?:\.\d+)?\s*(?:to|-|–)\s*\d+\b",re.I)
STOP = re.compile(r'[!?;。\n]|\.(?=\s+[A-Z]|\s*$)')
GENERAL = {'number','rank','events'}
TOPICS = ('N','U','Y')
MESSAGES = {
    'not_extracted':'没有识别到可自动定位的量。请手工核对语义及有无漏识别的数字。',
    'observation':'请找同一对象、同一动作和同一统计指标的独立观测。',
    'untagged':'请确认原数值的计量单位和所统计的对象。',
    'different_unit':'请提供同一单位的观测或可核实的换算关系。',
    'unknown_unit':'候选数缺少可确认的单位，需核实计量对象。',
    'denominator':'请补同一分母、群体和统计频率的数据。',
    'relative_date':'请查明相对时间的参照日和实际统计期。',
    'missing_period':'请补原句要求的观测年份，不能用相邻年替代。',
    'dated_elsewhere':'请核实匹配数字是否确实属于原句的观察期。',
    'ambiguous_period':'请区分基年、目标年、报道日与统计窗口。',
    'change_or_scope':'请核实变化方向、上下界和实际发生的条件，必要时分别查两个端点。',
    'inexact':'请查原始读数和精度，不能把约数或界限当作精确观测。',
    'multiple':'同一条件出现了不同读数，需确认是否有口径差异或来源冲突。',
    'value':'数值条件不符。请核验原表、换算与所指事实后再决定有无矛盾。',
    'candidate':'候选数值满足字面条件。仍要核实动作、主体、其他限定和来源是否独立。'}


def temporal(text,asof=None):
    """Calendar terms in evidence cannot inherit the date of the claim."""
    stated = year_roles(text)
    exact = [dict(span=[a,b],surface=text[a:b],year=y,role=r)
             for (a,b,y),(z,r) in zip(calendar(text),stated,strict=True) if y==z]
    rel = []
    for m in RELATIVE.finditer(text):
        y = None
        term = m[0].casefold()
        if asof and not stated and term in ('last year','previous year','the previous year','this year'):
            y = asof-(term!='this year')
        rel.append(dict(span=list(m.span()),surface=m[0],year=y,role='relative'))
    return sorted([*exact,*rel],key=lambda v:v['span'][0])


def mention(m,text,dates):
    require(m.surface==text[m.start:m.end],'Numeric span drift')
    start,end = 0,len(text)
    for stop in STOP.finditer(text):
        if stop.end()<=m.start:
            start=stop.end()
        if stop.start()>=m.end:
            end=stop.start()
            break
    sentence = text[start:end]
    moments = [v['year'] for v in dates if start<=v['span'][0] and v['span'][1]<=end]
    unclear = (len(set(moments))>1 or None in moments or bool(PRECISE.search(sentence)))
    when = moments[0] if len(set(moments))==1 and not unclear else None
    # Local words are a search aid, not a semantic alignment.
    words=set(TERM.findall((text[start:m.start]+' '+text[m.end:end]).casefold()))
    return dict(span=[m.start,m.end],surface=m.surface,base_value=str(m.value),unit=m.unit,
                denominator=m.scope,year=when,operator=m.op,unclear_period=unclear,
                complex=bool(COMPLEX.search(sentence)),
                anchor=sorted({w for w in m.around if len(w)>2 and w not in DROP and w in words}))


def compare(claim,candidate):
    if claim.unit in GENERAL or candidate.unit in GENERAL:
        return 'unknown_unit'
    if claim.unit!=candidate.unit:
        return 'different_unit'
    if claim.scope!=candidate.scope:
        return 'denominator'
    return 'same'


def inspect(r):
    text=r['text']
    stated=r.get('context',{}).get('claim_date')
    try:
        asof=date.fromisoformat(stated).year if stated else None
    except (TypeError,ValueError):
        asof=None
    dates=temporal(text,asof)
    needed={z['year'] for z in dates if z['year']}
    observed=set()
    candidates=[]
    calendar_info=[]
    for i,e in enumerate(r['evidence'],1):
        s=e['answer']
        col=temporal(s)
        observed.update(z['year'] for z in col if z['year'])
        calendar_info.append(dict(evidence=i,dates=col))
        for b in amounts(s):
            candidates.append((b,dict(**mention(b,s,col),evidence=i)))
    absent=sorted(needed-observed)
    global_issues=[]
    if absent:
        global_issues.append('missing_period')
    if any(x['year'] is None for x in dates):
        global_issues.append('relative_date')
    if len(needed)>1 or PRECISE.search(text):
        global_issues.append('ambiguous_period')
    points=[]
    for a in amounts(text):
        query=mention(a,text,dates)
        warnings=[]
        if a.unit in GENERAL:
            warnings.append('untagged')
        if query['unclear_period'] or (dates and not query['year']):
            warnings.append('ambiguous_period')
        if query['complex']:
            warnings.append('change_or_scope')
        if a.op=='approx':
            warnings.append('inexact')
        matches=[]
        for b,m in candidates:
            overlap=sorted(set(query['anchor'])&set(m['anchor']))
            if not overlap:
                continue
            unit=compare(a,b)
            if m['unclear_period']:
                timing='ambiguous_period'
            elif query['year']!=m['year']:
                timing='dated_elsewhere'
            else:
                timing='same'
            problems=[v for v in (unit,timing) if v!='same']
            if m['operator']!='eq':
                problems.append('inexact')
            if m['complex']:
                problems.append('change_or_scope')
            ok=None
            if not any((global_issues,warnings,problems)):
                x,y=a.value,b.value
                ok={'gt':y>x,'ge':y>=x,'lt':y<x,'le':y<=x,'eq':y==x}[a.op]
            matches.append(dict(**m,common=overlap,unit_check=unit,period_check=timing,
                                blocked=problems,satisfies=ok))
        eligible=[x for x in matches if x['satisfies'] is not None]
        if not matches:
            warnings.append('observation')
        elif not eligible:
            # Each possible alignment has its own blockers. Do not hide independent mismatches.
            warnings.extend(p for x in matches for p in x['blocked'])
        elif len({s['base_value'] for s in eligible})>1:
            warnings.append('multiple')
        elif not eligible[0]['satisfies']:
            warnings.append('value')
        else:
            warnings.append('candidate')
        points.append(dict(query=query,nearby=matches,reasons=list(dict.fromkeys(warnings))))
    why=list(dict.fromkeys([*global_issues,*(v for x in points for v in x['reasons'])]))
    if not points and not why:
        why=['not_extracted']
    topics=dict(N=any(v in why for v in ('observation','change_or_scope','multiple','inexact','value')),
                U=any(v in why for v in ('untagged','unknown_unit','different_unit','denominator')),
                Y=any(v in why for v in ('missing_period','relative_date','dated_elsewhere','ambiguous_period')))
    return dict(id=r['id'],claim_calendar=dates,evidence_calendar=calendar_info,missing_years=absent,
                mentions=points,flags=topics,all_located=bool(points) and why==['candidate'],
                follow_up=[dict(code=v,request=MESSAGES[v]) for v in why],
                caution='只检查文本线索。所有候选都需核对主体、量纲、时间、说法及材料来源。')


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('file',type=Path)
    print(json.dumps([inspect(row) for row in normalize(read(cli.parse_args().file))],ensure_ascii=False,indent=2))
