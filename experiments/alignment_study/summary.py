"""Tabular export with explicit task labels. No pooled score across unlike populations."""
from argparse import ArgumentParser
import csv
from io import StringIO
from .shared import U, OUT, read, require, sha

DEST = OUT / 'scores.csv'
HEADER = ('panel','endpoint','method','groups','n','t','f','correct','accuracy_pct','vs_D_pp',
          'strict','missed','fp','abstain','invalid','correct_with_basis','correct_when_unresolved')


def facts(k, endpoint, cohort, methods, basis=None):
    """Keep unavailable statistics empty. Never label a screening flag as a refutation."""
    counts = cohort['counts']
    ref = counts['D']
    for m in methods:
        c = counts[m]
        n, t, f = [c[name] for name in ('n','t','f')]
        require(n==cohort['n']==t+f and (t,f)==(ref['t'],ref['f']) and c['u']==0
                and c['strict']<=c['missed']==f-c['false_hit'] and c['fp']+c['true_hit']<=t
                and n==c['true_hit']+c['false_hit']+c['fp']+c['strict']+c['abstain']+c['invalid'],
                'Counts do not conserve class totals')
        fields = {a:c[a] for a in ('n','t','f','strict','missed','abstain','invalid')}
        if t:
            require(c['correct']==c['true_hit']+c['false_hit'], 'Inconsistent correct count')
            fields.update(correct=c['correct'],fp=c['fp'],accuracy_pct=f"{100*c['correct']/n:.4f}",
                          vs_D_pp=f"{100*(c['correct']-ref['correct'])/n:.4f}")
        else:
            require('correct' not in c, 'Negative-only panel has no accuracy')
        if basis is not None:
            h = basis['methods'][m]
            parts = [h['t_to_t'],h['f_to_f']]
            require(sum(s['n'] for s in parts)==c['correct'], 'Reading and verdict panels differ')
            fields.update(correct_with_basis=sum(s['adequate'] for s in parts),
                          correct_when_unresolved=sum(s['relation'].get(U,0) for s in parts))
        yield dict(panel=k, endpoint=endpoint, method=m, groups=cohort['groups'], **fields)


def archive_rows(tag, entry):
    """Keep the frozen extension and its replay apart. No D prediction was made on older editions."""
    pairs = entry['main']['pairs']
    require(pairs==11*entry['months'] and pairs>0, 'Unexpected month size')
    for method in ['B','expanded']:
        c = entry['main'][method]
        require(c['support']+c['refute']==c['correct'] and c['missed']==pairs-c['refute']
                and c['correct']+c['strict']+c['fp']+c['unresolved']==2*pairs,
                'Archive counts do not balance')
        yield dict(panel='ellipsis_'+tag, endpoint='table_extension', method=method,
                   groups=entry['months'],n=2*pairs,t=pairs,f=pairs,correct=c['correct'],
                   accuracy_pct=f"{50*c['correct']/pairs:.4f}", strict=c['strict'],
                   missed=c['missed'],fp=c['fp'],abstain=c['unresolved'],invalid=0)


def scores():
    def metrics(name):
        return read(OUT/'metrics'/(name+'.json'))
    original = metrics('claims_test')
    basis = metrics('basis')['combined']
    additional = metrics('support')
    def linked(original, followup):
        require(all(original['counts'][m]==followup['counts'][m] for m in ('D','C','local')) and
                original['groups']==followup['groups'], 'Transferred comparison uses different controls')
        return followup
    for arm in ('main','extra'):
        standard = ['D','C','adapt','score','verify','local']
        yield from facts('claims_'+arm,'publisher_verdict',original[arm],standard,
                         basis if arm=='main' else None)
        yield from facts('claims_'+arm,'publisher_verdict',
                         linked(original[arm], additional['claims_test']['paired' if arm=='main' else arm]),['E'])
    for tag in ('news_test','news_reserve'):
        yield from facts(tag,'summary_alignment',metrics(tag)['main'],['D','C','local','joint','frozen'])
        yield from facts(tag,'summary_alignment',linked(metrics(tag)['main'],additional[tag]['paired']),['E'])
    for tag, methods in [('records_test',['ledger','local']), ('wording_test',['ledger','parsed','value_only']),
                         ('bulletin_test',['B','route','first','presence'])]:
        yield from facts(tag,'table_alignment',metrics(tag)['main'],['D','C',*methods])
    for name, entry in metrics('ellipsis').items():
        yield from archive_rows(name, entry)
    for name in ('replay','new'):
        cohort = metrics('slots_test')[name]['main']
        yield from facts('slots_'+name,'table_alignment',cohort,
                         ['D','C','ledger','flat','split','forward','reverse','unchecked'])
    for family, group in metrics('coverage')['fresh']['trials'].items():
        yield from facts('coverage_'+family,'table_followup',group['metrics'],
                         ['D','C','split','unchecked','scope','direction','both','rules'])
    for name, paired in metrics('vintage_test')['paired'].items():
        yield from facts('vintage_'+name,'version_alignment',paired,['D','C','V','first','latest','either'])
    for label, group in metrics('edits_test').items():
        yield from facts('edits_'+label,'requires_review',group['paired_screen'],['D','C','local','whole','M'])
        yield from facts('edits_'+label,'explicit_only',group['explicit'],['D','C','local','E','loose'])


def publish(create=False):
    records = list(scores())
    require(len({(r['panel'],r['endpoint'],r['method']) for r in records})==len(records),
            'Duplicate output line')
    buf = StringIO()
    writer = csv.DictWriter(buf,fieldnames=HEADER,lineterminator='\n')
    writer.writeheader()
    writer.writerows(records)
    payload = buf.getvalue().encode('utf8')
    if create:
        with DEST.open('xb') as f:
            f.write(payload)
    require(payload==DEST.read_bytes(), 'CSV check failed')
    return len(records),sha(DEST)


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('--create',action='store_true')
    print(publish(cli.parse_args().create))
