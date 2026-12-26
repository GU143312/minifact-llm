"""Historical 56-item development workflow. Never pool it with the old 200 or the 102."""
from collections import Counter

from benchmark_eval.backend import ReplayRepairBackend
from mechanism_study.cohort import REPORT
from mechanism_study.design import propositions
from mechanism_study.history import DEFAULT, immutable, table
from mechanism_study.score import cnt, pair
from next_eval.common import ROOT, object_sha, read, require, sha


def recount(d=DEFAULT):
    base=ROOT/'reports/pipeline_adjustments_20261130'
    review=read(base/'diagnosis.review.json')
    packet=read(base/'diagnosis.packet.json')
    raw=read(d.parent/'pipeline_repair_20261130/dev_v1.run.json')
    require(object_sha(raw)==packet['run_sha256'] and object_sha(packet)==review['packet_sha256'],
            'Development data changed')
    rows={r['id']:r for r in read(ROOT/'data/pipeline_repair_v1/dev.inputs.json')}
    truth={r['id']:r['gold']['verdict'] for r in read(ROOT/'data/pipeline_repair_v1/dev.dataset.json')['samples']}
    judgments={r['id']:r for r in review['feedback_rows']}
    out=[]
    for r in raw['results']:
        sid=r['id']
        a,b=r['arms']['P1'],r['arms']['P2']
        for k,gen in (('P1',a),('P2',b)):
            ReplayRepairBackend(gen).check(rows[sid],k)
        trigger=b['rounds'][0]['feedback_used']
        require(a['calls'][0]==b['calls'][0] and trigger==(sid in judgments),'Unpaired development branch')
        j=judgments.get(sid,{})
        if trigger:
            require((a['verdict']==truth[sid])==j['P1_correct'] and
                    (b['verdict']==truth[sid])==j['P2_correct'], 'Stale reviewer labels')
        def effective(arm):
            return [] if arm['fallback_to_D'] else propositions(arm['extraction'])
        out.append(dict(id=sid,gold=truth[sid],P1=a['verdict'],P2=b['verdict'],trigger=trigger,
           format_retry=b['rounds'][0]['retry_reason']=='format_validation',
           changed_usable=effective(a)!=effective(b),changed_raw=a['extraction']['raw_items']!=b['extraction']['raw_items'],
           changed_final_input=a['generation']['prompt_input_ids']!=b['generation']['prompt_input_ids'],
           old_category=j.get('feedback_category',''),old_effect=j.get('semantic_effect',''),
           P1_seconds=a['elapsed_seconds'],P2_seconds=b['elapsed_seconds'],P2_fallback=b['fallback_to_D']))
    active=[r for r in out if r['trigger']]
    require(len(out)==len(rows)==56 and len(active)==len(judgments)==45,'Dev count mismatch')
    require(cnt(active,'old_effect')==review['counts']['semantic_effects'] and
            cnt(active,'old_category')==review['counts']['feedback_categories'],'Old assessment mismatch')
    export=dict(data_scope='old dev only, different P1/P2 controllers, no independent human review',
        run_sha256=object_sha(raw),review_sha256=object_sha(review),n=len(out),identical_first_extractions=len(out),
        triggers=len(active),format_retries=sum(r['format_retry'] for r in out),
        changed_usable=sum(r['changed_usable'] for r in active),changed_raw=sum(r['changed_raw'] for r in active),
        changed_final_input=sum(r['changed_final_input'] for r in active),fallbacks=sum(r['P2_fallback'] for r in active),
        categories=cnt(active,'old_category'),effects=cnt(active,'old_effect'),
        all_pair=pair(out,'P1','P2'),triggered_pair=pair(active,'P1','P2'),
        costs={k:sum(r[k+'_seconds'] for r in out) for k in ('P1','P2')})
    table(REPORT/'dev_feedback_56.csv',out)
    immutable(REPORT/'dev_feedback.json',export)
    return export


if __name__=='__main__':print(recount())
