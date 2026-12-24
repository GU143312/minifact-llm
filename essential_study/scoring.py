"""Portable scoring. Works on de-identified decisions. No text, weights or GPU needed."""
import math
from collections import Counter, defaultdict
from direct_study.metrics import compare
from alignment_study.stats import table
from .core import REVERSE, require

FLAGS=('strict','missed','fp')
LOGICAL=('S','R','U')
PAIR_METHODS=(('P','K'),('V','W'),('N','I'))
CORE_METHODS=('D','C','P','K','V','W','N','I')


def proportion_interval(k,n):
    """Two-sided Wilson interval, treating cases as independent (descriptive)."""
    if not n:
        return None
    require(0 <= k <= n,'Proportion out of range')
    z=1.959963984540054
    p=k/n
    half=z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))
    return [max(0.,(p+z*z/(2*n)+d*half)/(1+z*z/n)) for d in (-1,1)]


def labels(rows, ref='truth'):
    target=[x[ref] for x in rows]
    require(set(target) <= set(LOGICAL),'Unresolved reference in denominator')
    return target


def checked(rows, arm='main'):
    require(rows and len(rows)==len({r['id'] for r in rows}), 'Empty or duplicate rows')
    methods=tuple(rows[0][arm])
    require(all(set(r[arm])==set(methods) and set(r[arm].values()) <= set('SRUX')
                for r in rows), 'Asymmetric coverage')
    return methods


def translated(values):
    return [REVERSE[k] for k in values]


def metric(y,z,negative=False):
    require(len(y)==len(z) and set(y)<=set(LOGICAL),'Bad reference')
    result=table(translated(y),translated(z))
    if negative:
        require(set(y)=={'R'},'Only the negative-only panel may omit accuracy')
        for key in ['accuracy','correct','recall_macro']:
            result.pop(key)
    return result


def summary(rows,arm='main',ref='truth',negative=False,slim=False):
    methods=checked(rows,arm)
    targets=labels(rows,ref)
    out={}
    for m in methods:
        t=metric(targets,[r[arm][m] for r in rows],negative)
        if slim:
            t={k:t[k] for k in ('correct','strict','missed','fp','invalid','abstain','retained') if k in t}
        else:
            denominators={'accuracy':(t.get('correct'), t['n']), 'missed':(t['missed'], t['f']),
                          'strict':(t['strict'], t['f']), 'fp':(t['fp'], t['t'])}
            t['wilson95_iid']={s:proportion_interval(k,n) for s,(k,n) in denominators.items()
                               if n and k is not None}
        out[m]=t
    return dict(n=len(rows), labels=dict(Counter(targets)), methods=out)


def events(y,z):
    return (y=='R' and z=='S', y=='R' and z!='R', y=='S' and z=='R')


def change(y,a,b):
    require(len(a)==len(b)==len(y) and set(y)<=set(LOGICAL) and
            set(a+b)<=set('SRUX'), 'Inconsistent row scores')
    wins=sum(x!=r==t for r,x,t in zip(y,a,b))
    losses=sum(t!=r==x for r,x,t in zip(y,a,b))
    risk={}
    for j,name in enumerate(FLAGS):
        diff=Counter(int(events(r,t)[j])-int(events(r,x)[j]) for r,x,t in zip(y,a,b))
        risk[name]=dict(new=diff[1],removed=diff[-1],net=diff[1]-diff[-1],
                        n=y.count('S' if j==2 else 'R'))
    return dict(switched=sum(x!=t for x,t in zip(a,b)),wins=wins,losses=losses,
                net=wins-losses,risk=risk)


def effect(rows,base,candidate,first='main',last='main',ref='truth',cluster='group'):
    y=labels(rows,ref)
    a,b=([r[key][m] for r in rows] for key,m in [(first,base),(last,candidate)])
    values=compare(translated(y),translated(a),translated(b),[r[cluster] for r in rows])
    if 'S' in y:
        values['checks']['positive_lower_bound_per_row']=(
            values['pair']['delta_ci95_per_row']['accuracy'][0]>0)
        delta=change(y,a,b)
        require(all(delta[k]==values['pair'][k] for k in ('wins','losses','net')),
                'Wrong matched accuracy change')
    values['all_numerical']=all(values['checks'].values())
    return values


def shift(rows,first,last,ref='truth',negative=False,slim=False):
    methods=checked(rows,first)
    require(set(methods)==set(checked(rows,last)), 'Unequal arms')
    y=labels(rows,ref)
    return dict(start=summary(rows,first,ref,negative,slim),
                end=summary(rows,last,ref,negative,slim),
                change={m:change(y,[r[first][m] for r in rows],[r[last][m] for r in rows])
                        for m in methods})


def transitions(rows,first,last):
    methods=checked(rows,first)
    require(set(methods)==set(checked(rows,last)), 'Wrong transition arms')
    return {m:dict(Counter(r[first][m]+r[last][m] for r in rows)) for m in methods}


def deletion(rows,ref='truth',control=False):
    full=summary(rows,ref=ref)
    values={}
    for m in checked(rows):
        ok=[r for r in rows if r['main'][m]==r[ref]]
        def compare_subset(subset):
            return dict(n=len(subset),same=sum(r['gap'][m]==r[ref] for r in subset),
                unknown=sum(r['gap'][m]=='U' for r in subset),
                flipped=sum(r['gap'][m] in 'SR' and r['gap'][m]!=r[ref] for r in subset),
                invalid=sum(r['gap'][m]=='X' for r in subset))
        v=dict(original_correct=compare_subset(ok),
               supported=compare_subset([r for r in ok if r[ref]=='S']),
               refuted=compare_subset([r for r in ok if r[ref]=='R']),
               gap_unknown=sum(r['gap'][m]=='U' for r in rows),
               inverse_unknown=sum(r['main'][m]=='U' and r['gap'][m] in 'SR' for r in rows))
        if control:
            v.update(sham_still_correct=sum(r['sham'][m]==r[ref] for r in ok),
                     sham_unknown=sum(r['sham'][m]=='U' for r in ok),
                     lost_specific=sum(r['sham'][m]==r[ref] and r['gap'][m]!=r[ref] for r in ok),
                     recovered_unknown=sum(r['sham'][m]==r[ref] and r['gap'][m]=='U' for r in ok),
                     sham_only_unknown=sum(r['sham'][m]=='U' and r['gap'][m]!='U' for r in ok),
                     gap_only_unknown=sum(r['gap'][m]=='U' and r['sham'][m]!='U' for r in ok))
        values[m]=v
    return dict(full=full,removed=values,transitions=transitions(rows,'main','gap'))


def pairs(rows,arm='main'):
    groups=defaultdict(dict)
    for row in rows:
        key=row['truth']
        require(key in 'SR' and key not in groups[row['group']], 'Duplicate paired reference')
        groups[row['group']][key]=row[arm]
    require(all(set(d)=={'S','R'} for d in groups.values()),'Broken pair')
    out={}
    for method in checked(rows,arm):
        tab=Counter(d['S'][method]+d['R'][method] for d in groups.values())
        out[method]=dict(patterns=dict(tab),both=tab['SR'],reverse=tab['RS'],both_unknown=tab['UU'],
                         same=sum(n for k,n in tab.items() if k[0]==k[1]),
                         changed=sum(n for k,n in tab.items() if k[0]!=k[1]))
    return dict(groups=len(groups),by_method=out)


def contradictions(rows, ref='truth'):
    """Report lost conflict flags and a mechanical ceiling for changing only their readout."""
    columns={'strict':'item_votes','relaxed':'item_votes2'}
    if 'I_codes' in rows[0]['q']:
        columns['independent']='I_codes'
    result={}
    for name,key in columns.items():
        final={'strict':'K','relaxed':'K2','independent':'I'}[name]
        marked=[r for r in rows if 'R' in r['q'][key]]
        by_reference={}
        for y in sorted(set(labels(rows,ref))):
            target=[r for r in rows if r[ref]==y]
            flagged=[r for r in marked if r[ref]==y]
            by_reference[y]=dict(n=len(target),any=len(flagged),
                        passed=sum(r['main'][final]=='R' for r in flagged),
                        outcomes=dict(Counter(r['main'][final] for r in flagged)),
                        final_R=sum(r['main'][final]=='R' for r in target),
                        possible_R=sum('R' in r['q'][key] or r['main'][final]=='R' for r in target))
        result[name]=dict(rows=len(marked),labels=by_reference)
    return result


def order_stability(meta,m):
    """First-max positional choice can conceal or create instability on tied logits."""
    complete=[]
    fixed=impossible=0
    count_ties=0
    for b in meta:
        options=[b['maxima'][m][str(i)] for i in range(3)]
        require(all(x and set(x)<=set('SRU') and len(x)==len(set(x)) for x in options)
                and ''.join(x[0] for x in options)==b['orders'][m], 'Inconsistent rotation winners')
        fixed+=int(len(set().union(*options))==1)
        impossible+=int(not set.intersection(*(set(x) for x in options)))
        ties=sum(len(x)>1 for x in options)
        count_ties+=ties
        if not ties:
            complete.append(b['orders'][m])
    return dict(n=len(meta),always_same=fixed,no_common_winner=impossible,
                depends_on_ties=len(meta)-fixed-impossible,tied_rounds=count_ties,
                unique_all=len(complete),unique_changed=sum(len(set(x))>1 for x in complete),
                unique_order_counts=[dict(Counter(t[j] for t in complete)) for j in range(3)])


def syntax(rows):
    meta=[r['q'] for r in rows]
    data=dict(n=len(rows),conflicts=contradictions(rows),links=sum(b['valid'] for b in meta),relaxed=sum(b['valid2'] for b in meta),
          items=dict(Counter(''.join(r['item_votes'] for r in meta))),
          relaxed_items=dict(Counter(''.join(r['item_votes2'] for r in meta))),
          missing_nli=sum(b['nli_deferred'] for b in meta),
          all_K=dict(Counter(r['main']['K'] for r in rows)),
          item_R_but_not_final=sum('R' in r['q']['item_votes'] and r['main']['K']!='R' for r in rows),
          final_R_missing_valid_item=sum('R' not in r['q']['item_votes'] and r['main']['K']=='R' for r in rows))
    if 'orders' in meta[0]:
        data.update(joint=sum(b['use_joint'] for b in meta),
                    unavailable=sum(b['unavailable'] for b in meta),
                    fallback=sum(b['raw_fallback'] for b in meta),
                    unanimous={m:sum(len(set(b['orders'][m]))==1 for b in meta) for m in ('V','W')},
                    by_order={m:[dict(Counter(b['orders'][m][j] for b in meta)) for j in range(3)]
                              for m in ('V','W')})
    if 'maxima' in meta[0]:
        data['stable']={m:order_stability(meta,m) for m in ('V','W')}
    if 'x' in rows[0]:
        data['extraction']={k:sum(r['x'][k] for r in rows) for k in rows[0]['x']}
    return data

def agreement(disputed,judge):
    """Agreement in disputes is descriptive only."""
    return {m:sum(v['main'][m]==v['human'][judge] for v in disputed) for m in checked(disputed)}


def development(rows):
    require(len(rows)==120,'Incomplete development panel')
    disputed=[r for r in rows if r['level']==0]
    silver=[dict(r,silver=r['human'][0]) for r in rows if r['level']>=1]
    erasure=[r for r in silver if 'basis' in r]
    follow=[r for r in silver if 'matched' in r]
    require(len(silver)==91 and len(disputed)==29 and len(follow)==23 and len(erasure)==53,
            'Incorrect development denominators')
    info=dict(syntax=syntax(rows),original=summary(rows),nested={},sensitive={},source={})
    info['silver_conflicts']=contradictions(silver,'silver')
    info['disputed']=dict(n=len(disputed),pairs=dict(Counter(''.join(d['human']) for d in disputed)),
                          agreement_A=agreement(disputed,0),agreement_B=agreement(disputed,1))
    for i,n in enumerate([91,59,37],1):
        part=[r for r in silver if r['level']>=i]
        require(len(part)==n,'Missing depth')
        info['nested'][str(n)]=summary(part,ref='silver')
        other=[r for r in part if not r['pending']]
        require(len(other)==[85,56,35][i-1],'Unrecognized rationale follow-up')
        info['sensitive'][str(len(other))]=summary(other,ref='silver',slim=True)
    for source in sorted({r['source'] for r in rows}):
        info['source'][source]=summary([r for r in silver if r['source']==source],ref='silver',slim=True)
    info['alignment']=dict(Counter(r['truth']+r['silver'] for r in silver))
    info['insufficient']=summary([r for r in silver if r['silver']=='U'],ref='silver',slim=True)
    info['focus']={status:summary([r for r in silver if r['focus']['focus']==status],ref='silver',slim=True)
                   for status in ('single','lost','split')}
    if 'format' in rows[0]:
        by_prompt={}
        for key in ('example_R','without_example'):
            z=[r['format'][key] for r in rows]
            by_prompt[key]=dict(distribution=dict(Counter(z)),
                  transitions=dict(Counter(r['main']['K']+r['format'][key] for r in rows)),
                  agreement=metric(labels(silver,'silver'),[r['format'][key] for r in silver]))
        info['by_prompt']=by_prompt
    subset=[r for r in follow if r['after'] in 'SR']
    changed=shift(follow,'main','matched')
    require(len(subset)==10 and len(follow)-len(subset)==13,'Lost targeted cases')
    info['follow']=dict(n=len(follow),after=dict(Counter(v['after'] for v in follow)),
        later=sum(r['later'] for r in follow),different=sum(r['truth']!=r['after'] for r in subset),
        dataset=changed,silver=shift(follow,'main','matched','silver',slim=True),
        unrelated=shift(follow,'main','unrelated',slim=True),
        clear=shift(subset,'main','matched','after'),clear_vs_decoy=shift(subset,'unrelated','matched','after',slim=True),
        against_updated=shift(follow,'main','matched','after',slim=True),
        transition=transitions(follow,'main','matched'))
    if 'gap' in erasure[0]:
        info['deletion']={key:deletion(group,'silver') for key,group in [
            ('all',erasure),('no_cue',[r for r in erasure if r['level']==3]),
            *((k,[r for r in erasure if r['basis']==k]) for k in ('cue','direct','scope'))]}
    return info


def bridge(rows,extended):
    audited=[r for r in rows if 'review' in r]
    require(len(audited)==60 and len(rows) in (60,200),'Incorrect bridge size')
    out=dict(source=summary(rows),syntax=syntax(rows),review=shift(audited,'main','review'),
             review_transition=transitions(audited,'main','review'))
    out['strata']={k:shift([r for r in audited if r[b]==val],'main','review',slim=True)
                   for k,b,val in [('one','multi',False),('many','multi',True),
                                   ('intact','complete',True),('incomplete','complete',False)]}
    if extended:
        out['vs_D']={m:effect(rows,'D',m) for m in ('K','C','W','I')}
    return out


def twins(rows):
    result=dict(full=summary(rows),pairs=pairs(rows),deletion=deletion(rows),
                masked=pairs(rows,'gap'),syntax=syntax(rows))
    # Both directions with the original evidence, then two U votes in the paired erasure.
    groups=defaultdict(dict)
    for item in rows:
        groups[item['group']][item['truth']]=item
    result['paired_changes']={}
    for m in checked(rows):
        table=Counter(''.join(g[y][arm][m] for arm in ['main','gap'] for y in 'SR')
                      for g in groups.values())
        result['paired_changes'][m]=dict(patterns=dict(table),
            both_right_then_unknown=table['SRUU'])
    result['by_axis']={k:pairs([r for r in rows if r['axis']==k])
                       for k in sorted({r['axis'] for r in rows})}
    return result


def audit_risk(rows):
    """Explain movements in source-label risk without overriding any source label."""
    result={}
    for m in checked(rows):
        def block(group):
            return dict(n=len(group),after=dict(Counter(r['after'] for r in group)),
                after_content=dict(Counter(r['after']+r['content'] for r in group)))
        def score(d,arm,key):
            return events(d['truth'],d[arm][m])[key]
        bucket={}
        for key,field in enumerate(FLAGS):
            before,after='main','augmented'
            incident=block([r for r in rows if not score(r,before,key) and score(r,after,key)])
            removal=block([r for r in rows if score(r,before,key) and not score(r,after,key)])
            bucket[field]=dict(added=incident,removed=removal)
        result[m]=bucket
    return result


def audit(rows):
    reviewed=[dict(x,**x['audit']) for x in rows if 'audit' in x]
    require(len(reviewed)==80 and Counter(x['truth'] for x in reviewed)==dict(S=40,R=40),
            'Uneven audit')
    clear=[x for x in reviewed if x['after'] in 'SR']
    before=[x for x in reviewed if x['before'] in 'SR']
    voice=[x for x in reviewed if x['content']!='-']
    contested=[x for x in voice if x['after']=='S' and x['content']=='R']
    require(len(clear)==50 and len(before)==12 and len(contested)==10,'Changed manual audit')
    for x in reviewed:
        if not x['additions']:
            require(x['main']==x['augmented'], 'Changed untouched score')
    return dict(n=len(reviewed),risks_by_reading=audit_risk(reviewed),reasons=dict(Counter(r['reason'] for r in reviewed)),
           with_notes=sum(bool(x['additions']) for x in reviewed),
           additions=sum(x['additions'] for x in reviewed),
           original=shift(reviewed,'main','augmented'),
           transitions=transitions(reviewed,'main','augmented'),
           reference_changes=dict(Counter(r['before']+r['after'] for r in reviewed)),
           first=dict(Counter(r['before'] for r in reviewed)),end=dict(Counter(r['after'] for r in reviewed)),
           first_vs_source=dict(Counter(r['truth']+r['before'] for r in reviewed)),
           end_vs_source=dict(Counter(r['truth']+r['after'] for r in reviewed)),
           before_clear=summary(before,ref='before',slim=True),
           after_clear=shift(clear,'main','augmented','after'),
           after_with_unknown=shift([x for x in reviewed if x['after']!='A'],'main','augmented','after',slim=True),
           first_with_unknown=summary([x for x in reviewed if x['before']!='A'],ref='before',slim=True),
           reported=len(voice),overlap=dict(Counter(r['truth']+r['content'] for r in voice)),
           opposed=shift(contested,'main','augmented',slim=True),
           opposed_as_claim=shift(contested,'main','augmented','content',slim=True),
           opposed_as_quote=shift(contested,'main','augmented','after',slim=True),
           residual=shift([x for x in reviewed if x['after']=='U'],'main','augmented','after',slim=True))


def retrieval(rows,negative=False):
    methods=checked(rows)
    views={key:summary(rows,key,negative=negative,slim=True) for key in ['lead','lex','diverse','target']}
    changes={}
    for a,b in (('lead','lex'),('lex','diverse'),('lex','target'),('diverse','target')):
        y=labels(rows)
        changes[a+'_'+b]={m:change(y,[r[a][m] for r in rows],[r[b][m] for r in rows]) for m in methods}
    return dict(views=views,changes=changes,
            different_packet={arm:sum(not r['same'][arm] for r in rows)
                              for arm in ('diverse','target','diverse_target')})


def primary(rows,negative,intervals):
    methods=checked(rows)
    result=dict(overall=summary(rows,negative=negative),syntax=syntax(rows),
                retrieval=retrieval(rows,negative))
    if not negative:
        result['pairs']=pairs(rows)
    strata={k:([r for r in rows if r[field]==flag]) for k,field,flag in [
            ('numbers','number',True),('no_numbers','number',False),
            ('attribution','attributed',True),('other','attributed',False)]}
    result['strata']={k:summary(v,negative=negative,slim=True) for k,v in strata.items() if v}
    sites=sorted({r['site'] for r in rows})
    result['sources']={k:summary([r for r in rows if r['site']==k],negative=negative,slim=True)
                       for k in sites}
    if intervals:
        result['vs_D']={m:effect(rows,'D',m) for m in methods if m!='D'}
        result['component']={m+'_'+n:effect(rows,m,n) for m,n in PAIR_METHODS if n in methods}
        result['whole_sites']=effect(rows,'D','K',cluster='site')['pair']['delta_ci95']
        result['search']={m:effect(rows,m,m,'lex','target') for m in methods if m in ['K','D','C']}
    return result


def news(rows,intervals=True):
    require(len(unique_rows(rows))==600, 'Incorrect news set')
    balanced=[r for r in rows if r['panel']=='balanced']
    negative=[r for r in rows if r['panel']=='risk']
    require(len(balanced)==400 and len(negative)==200 and
            len({r['group'] for r in rows})==400,'Overlapping or incomplete news groups')
    data={'main':primary(balanced,False,intervals),'extra':primary(negative,True,intervals)}
    if 'augmented' in next((r for r in balanced if 'augmented' in r),{}):
        data['audit']=audit(balanced)
    if intervals:
        gates={m:dict(balanced=data['main']['vs_D'][m]['all_numerical'],
                      additional=data['extra']['vs_D'][m]['all_numerical'],
                      independent_human_review=False)
               for m in data['main']['vs_D']}
        data['acceptance']=gates
    return data


def unique_rows(rows):
    checked(rows)
    return {r['id'] for r in rows}

def selection_compare(rows, left, right):
    a=[r['cover'][left] for r in rows]
    b=[r['cover'][right] for r in rows]
    return dict(n=len(rows), before=sum(a), after=sum(b),
                gained=sum(not u and v for u,v in zip(a,b)),
                lost=sum(u and not v for u,v in zip(a,b)))


def grounding(rows):
    core=[r for r in rows if r['minimum']<=2]
    scores={}
    for k in rows[0]['cited']:
        actual=[r for r in rows if r['citations'][k]]
        correct=[r for r in rows if r['truth']==r['main'][k]]
        scores[k]=dict(n=len(rows),issued=len(actual),full=sum(r['cited'][k] for r in actual),
                 count=sum(r['citations'][k] for r in rows),
                 with_correct_vote=sum(r['cited'][k] for r in correct),correct=len(correct),
                 fits=len(core),hit_on_fit=sum(r['cited'][k] for r in core))
        scores[k]['direction']={}
        for label in 'SR':
            selected=[r for r in rows if r['truth']==label and r['cited'][k]]
            scores[k]['direction'][label]=dict(n=len(selected),
                main=dict(Counter(r['main'][k] for r in selected)),
                only=dict(Counter(r['only'][k] for r in selected)))
    return dict(n=len(rows),fits_two=len(core),rationale_sizes=dict(Counter(str(r['minimum']) for r in rows)),
                citation=scores,coverage={k:sum(r['cover'][k] for r in rows) for k in rows[0]['cover']},
                selections={a+'_'+b:selection_compare(rows,a,b) for a,b in
                            [('lead','lex'),('lex','diverse'),('lex','target'),('diverse','target')]})


def removal_contrast(rows):
    """Within-abstract change from placebo deletion to rationale deletion.

    Compare what is *predicted*, never reassign ground truth after deletion.
    Resample the same abstracts on both sides, separately within S and R.
    """
    import numpy as np
    methods=checked(rows)
    require(set(checked(rows,'gap'))==set(checked(rows,'sham'))==set(methods),'Unpaired deletion')
    target=labels(rows)
    require(set(target)=={'S','R'} and len({x['group'] for x in rows})==len(rows),
            'Requires two exclusive labels and one row per abstract')
    def change_vote(m,code):
        result={}
        deltas=[]
        for arm in ('sham','gap'):
            result[arm]=sum(x[arm][m]==code for x in rows)
        # Compress the empirical distribution of -1,0,+1 exactly within each label.
        # Sampling counts from this multinomial is equivalent to resampling articles.
        rng=np.random.default_rng(42)
        sim=np.zeros(10000,dtype='int64')
        for y in ('S','R'):
            part=[int(r['gap'][m]==code)-int(r['sham'][m]==code) for r in rows if r['truth']==y]
            counts=Counter(part)
            sample=rng.multinomial(len(part),[counts[j]/len(part) for j in (-1,0,1)],size=len(sim))
            sim+=sample[:,2]-sample[:,0]
            result[y]=dict(added=counts[1],removed=counts[-1],n=len(part))
            deltas.extend(part)
        result.update(n=len(rows),added=deltas.count(1),removed=deltas.count(-1),
                net=sum(deltas),rate=sum(deltas)/len(rows),
                interval=np.quantile(sim/len(rows),[.025,.975]).tolist())
        require(result['gap']-result['sham']==result['net'],'Unpaired vote count')
        return result
    return {m:{code:change_vote(m,code) for code in 'SRUX'} for m in methods}


def science(rows,intervals=True):
    require(len(unique_rows(rows))==260 and len({r['group'] for r in rows})==260,
            'Inconsistent scientific sample')
    known=[r for r in rows if r['truth']!='U']
    lack=[r for r in rows if r['truth']=='U']
    require(Counter(r['truth'] for r in known)==dict(S=100,R=100) and len(lack)==60,
            'Scientific strata drift')
    result=dict(full=summary(rows),evidence=summary(known),no_rationale=summary(lack),
                split={k:summary([r for r in rows if r['split']==k],slim=True)
                               for k in ('train','dev')},syntax=syntax(rows),
                removal=deletion(known,control=True),contrast=removal_contrast(known),sham=summary(known,'sham'),
                only=summary(known,'only'),vs_sham=shift(known,'main','sham',slim=True),
                vs_only=shift(known,'main','only',slim=True),position=grounding(known),
                retrieval=retrieval(known),unknown_retrieval=retrieval(lack))
    if intervals:
        result['vs_D']={m:effect(known,'D',m) for m in ('K','C','W','I')}
        result['component']={m+'_'+n:effect(known,m,n) for m,n in PAIR_METHODS}
    for arm in ('lex','target'):
        result['by_coverage_'+arm]={}
        for v,flag in [('complete',True),('missing',False)]:
            sub=[r for r in known if r['cover'][arm]==flag]
            if sub:
                result['by_coverage_'+arm][v]=summary(sub,arm,slim=True)
    return result


def external(package):
    n=news(package['news'])
    require('audit' in n,'Missing news supplement')
    return dict(news=n,science=science(package['science']))
