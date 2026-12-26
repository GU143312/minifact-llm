"""Build a self-contained local case explorer without raw traces or reviewer records."""
import csv
import json
from pathlib import Path

from mechanism_study.cohort import REPORT, seal_edits
from mechanism_study.design import propositions
from mechanism_study.history import DEFAULT, historic
from next_eval.backend import payload
from next_eval.common import read, require


def csv_rows(name):
    with (REPORT/name).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def build(d=DEFAULT):
    _,_,rows,arms,_=historic(d)
    checked=seal_edits(d)
    f=read(REPORT/'interventions_scored.json')
    b=read(d/'bf16/completed.json')['cases']
    new={x['id']:x for x in csv_rows('four_way_102.csv')}
    probes={x['id']:x for x in csv_rows('status_156.csv')}
    quality={x['key']:x for x in csv_rows('extraction_302.csv')}
    qa=read(REPORT/'qa_review.json')['cases']
    out=[]
    for x in csv_rows('interventions_200.csv'):
        sid=x['id']
        k=x['key']
        item=payload(rows[sid],'D')
        record=dict(control=x,source=item['statement'],context=item['context'],evidence=item['evidence'],
            old_auto=propositions(arms[sid]['F']['extraction']),old_notes=quality[x['quality_ref']]['reason'],status=probes.get(sid),
            old_errors=quality[x['quality_ref']]['error'],new=new.get(sid),review=qa.get(k))
        if k:
            record.update(checked=checked[k]['propositions'],auto=propositions(b[k]['rounds'][0]['extraction']),
                          auto_notes=quality[k]['reason'])
        out.append(record)
    require(len(out)==200 and f['matched']==200 and len(probes)==156,'Explorer requires a matched replay')
    app=Path(__file__).with_name('explorer.html').read_text(encoding='utf8')
    data=json.dumps(dict(rows=out,score=f['matched_effect']['correct'],
        stress={k:f['stress'][k] for k in ('any_switch','n')},recovery=f['loss_recovery']['regression_recovered']),
        ensure_ascii=False,separators=(',',':'))
    page=app.replace('__RECORDS__',data.replace('<','\\u003c').replace('&','\\u0026').replace('>','\\u003e'))
    target=d/'MiniFact_下降原因_逐题查看.html'
    target.write_text(page,encoding='utf-8')
    return target


if __name__=='__main__':print(build())
