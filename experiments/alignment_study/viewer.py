"""Build the optional local-only case reader. The text-bearing output never enters the repository."""
from collections import Counter
from pathlib import Path
import argparse
import json

from . import readback, basis, citations
from .outcomes import clean_id
from .segments import load
from .shared import ROOT, OUT, RUN, T, F, U, require, object_sha, inputs, key, read, sha
from .stats import VOTE

PATH = RUN / 'review' / 'index.html'
SOURCE = ROOT / 'alignment_study/viewer.html'
NAMES = {T: '支持', F: '反驳', U: '证据不足', 'AMBIGUOUS': '有歧义'}
NOTES = {'insufficient': '没有找到满足依据与方向要求的引文。',
         'incompatible': '有引文指向支持，也有引文指向冲突。先保留不足。',
         'score_disagreement': '候选引文与综合评分没有同时满足确认条件。标出有待核查的片段。',
         'anchored': '下面标出模型选择的相关引文。需要核对引文是否真正证明或反驳整句。'}


def public(phase):
    return {r['id']: r for r in read(OUT / 'decisions' / (phase + '.json'))}


def document(x):
    return [a['answer'] for a in x['evidence']]


OPERATIONS = dict(zip('ABCDEFGHIJKLX', ['活产人数', '死亡人数', '每千人活产', '每千人死亡',
                '每百人活产', '每百人死亡', '每万人活产', '每万人死亡', '活产较多的是第一个年份',
                '活产较多的是第二个年份', '死亡较多的是第一个年份', '死亡较多的是第二个年份', '跳过']))


class Reader:
    def __init__(self):
        self.texts = {}
        self.views = []

    def entry(self, source, refs, truth, predictions, method, ident, spans=(), mark=(), **kwargs):
        code = object_sha(refs)[:18]
        require(refs == self.texts.setdefault(code, refs), 'Local reference hash collision')
        for a, b, _ in spans:
            require(0 <= a < b <= len(source), 'Invalid summary location')
        for i, a, b in mark:
            require(0 <= i < len(refs) and 0 <= a < b <= len(refs[i]), 'Invalid source location')
        return dict(text=source, truth=VOTE[truth], vote=VOTE[predictions[method]],
                    d=VOTE[predictions['D']] if 'D' in predictions else None,
                    c=VOTE[predictions['C']] if 'C' in predictions else None, id=ident, material=code, spans=spans, mark=mark, **kwargs)

    def section(self, title, method, rows, note, reason, claim='完整声明', ref='可见引文', article=False):
        require(len(rows) == len({r['id'] for r in rows}), 'Duplicate reader ID')
        self.views.append(dict(name=title, method=method, rows=rows, note=note, reason=reason,
                               claim=claim, ref=ref, article=article))

    def claims(self):
        phase = 'claims_test'
        results = public(phase)
        notes = {sid: read(readback.FOLDER / 'notes' / (k + '.json'))
                 for k, sid in read(readback.FOLDER / 'links.json').items()}
        docs = {d['id']: d for d in inputs(phase)}
        extended = public('basis')
        details = {code:read(basis.FOLDER/'notes'/f'{i:03d}.json') for i,code in
                   enumerate(read(basis.FOLDER/'links.json'),1)}
        excerpts = {code:read(citations.BASE/'notes'/f'{i:03d}.json') for i,code in
                    enumerate(read(citations.BASE/'links.json'),1)}
        require(extended.keys()==details.keys() and len(excerpts)==180, 'Missing local reading')
        groups = {False: [], True: []}
        for x in key(phase)['rows']:
            r = results[clean_id(x['id'])]
            d = docs[x['doc']]
            spot = r['point']
            spans = [[spot['paragraph'], spot['lo'], spot['hi']]] if spot else []
            note = notes.get(x['id'])
            reading = {}
            if not r['extra']:
                first = note is not None
                if not first:
                    entry = details[r['id']]
                    note = {**extended[r['id']], 'note':entry['note']}
                    require(note['relation']==basis.RELATIONS[entry['tag']] and
                            note['evidence']==entry['refs'], 'Wrong linked reading')
                when = '原先核读' if first else '事后补读'
                nums = '、'.join(str(j) for j in note['evidence'])
                wording = f"{when}　{NAMES[note['relation']]}（引文 {nums}）。{note['note']}"
                reading.update(audit=wording, prior=first, basis=VOTE.get(note['relation'],'A'),
                               gap=note['reason'] if note['relation']==U else None, number=r['number'])
                if not first and r['main']['verify'] in (T,F):
                    reading['excerpt'] = excerpts[r['id']]['reason']
            groups[r['extra']].append(self.entry(d['text'], document(d), r['truth'], r['main'], 'verify',
                r['id'], mark=spans, reason=NOTES[r['reason']], **reading,
                additional=VOTE[r['main']['score']], adapt=VOTE[r['main']['adapt']],
                info='资料取自 Snopes 研究版。未向核对器提供原始评级或图片。'))
        for extra, rows in groups.items():
            self.section('新闻原句 · ' + ('追加反例' if extra else '主比较'), '查证版', rows,
                         '参考来自原核查者。高亮为查证版选中的引文或候选片段。前三项错题筛选对应查证版。', '')

    def summaries(self, phase, name):
        results = public(phase)
        docs = {d['id']: d for d in inputs(phase)}
        by = {v['id']: v for v in load(phase)}
        rows = []
        for x in key(phase)['rows']:
            r = results[clean_id(x['id'])]
            d = docs[x['doc']]
            spans = [[s['lo'], s['hi'], 'original'] for s in r['spans']]
            vote = r['main']['local']
            reasons = []
            if any(t['kind'] == F for t in r['spans']):
                reasons.append('原标注中有冲突。')
            if any(t['kind'] == U for t in r['spans']):
                reasons.append('原标注中有缺少依据的内容。')
            if not spans:
                reasons.append('原标注没有指明错误。')
            refs = [' '.join(document(d))]
            marks = []
            if vote in (F, U):
                peak = r['local']['local'][int(vote == U)]
                spans.append([*(peak['span'] or peak['interval']), 'chosen'])
                selected = next(s for s in by[d['id']]['parts'] if [s['lo'], s['hi']] == peak['interval'])
                marks = [[0, a, b] for a, b in selected['references']]
                reasons.append('原文标色部分是核对疑点时读到的内容，可能包含无关句。')
            rows.append(self.entry(d['text'], refs, r['truth'], r['main'], 'local', r['id'], spans, marks,
                        reason=''.join(reasons), info=('配平主组' if r['paired'] else '只计入全体三分类') +
                        f"　·　{r['collection']}　·　{r['parts']} 个待核片段"))
        self.section(name, '局部核对', rows,
                     '橙色底纹表示原人工标记，蓝绿色下划线表示核对器定位。', '',
                     '模型生成的摘要', '原始新闻', True)

    def contrasts(self):
        from . import focus
        names = dict(entity='对象', time='时间', number='数值', unit='计数口径', speaker='引文归属',
                     relation='关系')
        docs = {d['id']:d for d in inputs(focus.PHASE)}
        results = {r['id']:r for r in read(OUT/'decisions/focus_test.json')['rows']}
        audit = {x['parent']:(x,a) for x,a,_ in focus.audited() if len(a)==7}
        lookup = {r['parent']:r['number'] for r,a in audit.values()}
        records = sorted(key(focus.PHASE)['rows'], key=lambda r:(lookup[r['parent']], r['truth']!=T))
        rows = []
        for index, item in enumerate(records):
            _, note = audit[item['parent']]
            r = results[item['id']]
            axis, frame, yes, no, _, _, reason = note
            choice = yes if item['truth']==T else no
            offset = frame.index('{}')
            for mode in focus.MODES:
                d = docs[item['cases'][mode]]
                require(d['text'][offset:offset+len(choice)]==choice, 'Changed contrast field')
                gold = U if mode=='gap' else item['truth']
                tag = f"第 {1+index//2} 组　·　{names[axis]}　·　原摘要编号 {r['parent']}"
                if mode=='auto':
                    tag += '　·　' + ('选全了已标出的依据' if item['included'] else '未选全已标出的依据')
                row = self.entry(d['text'], document(d), gold, r[mode], 'local', r['id']+'/'+mode,
                    spans=[[offset,offset+len(choice),'original']], variant=mode, pair=r['group'],
                    short=r['id'], native=VOTE[r[mode]['native']], info=tag,
                    reason='单个 Agent 在看到判决前写下的辨别依据　'+reason)
                rows.append(row)
        self.section('同文对照 · 只改一处', '局部核对', rows,
                     '橙色标出两句话唯一不同之处。缺项应判不足，自动节选仍按完整报道方向计分。'
                     '下方判据来自原文，仅供对照，模型看不到。', '', '改写短句', '本次模型看到的材料')
        self.views[-1]['twin'] = True
        self.views[-1]['modes'] = dict(full='报道全文', key='已核关键句', gap='同篇缺项', restored='补回关键句',
                                       auto='自动节选')

    def supplemented(self):
        from . import rescue
        phase='rescue_test'
        scores=public(phase)
        docs={d['id']:d for p in ('claims_test',phase) for d in inputs(p)}
        rows=[]
        for x in key(phase)['rows']:
            rec=read(rescue.DIR/'records'/f"{x['index']:02d}.json")
            code=clean_id(x['id'])
            public_row=scores[code]
            for view in ('original','extended','only'):
                if view not in public_row:
                    continue
                doc=docs[x.get(view,x['original'])]
                refs=document(doc)
                added=0 if view=='original' else x['added']
                mark=[[i,0,len(refs[i])] for i in range(len(refs)-added,len(refs))]
                reason=('原核读仅凭所给材料无法判断整句。' if view=='original' else rec['reason'])
                sources=[] if not added else [q['publisher']+' · '+q['scope'] for q in public_row['sources']]
                audit='先补齐再判断的记录　'+NAMES[public_row['relation']]
                if public_row['exposed']:
                    audit+='。检索时可能见到其他结论。'
                rows.append(self.entry(doc['text'],refs,public_row['truth'],public_row[view],'verify',
                    code+'/'+view,short=code,variant=view,mark=mark,reason=reason,
                    info=f"补查序号 {x['index']}　·　新增摘记 {added} 段",sources=sources,
                    after=None if view=='original' else audit,additional=VOTE[public_row[view]['score']]))
        self.section('补查来源 · 24 次尝试','查证版',rows,
               '蓝绿色底纹标记新增的事实摘记。参考列沿用原核查者的标签。新材料只看单个 Agent 的核读，'
               '没有合适摘记的六条不进入“只看新增”条件。','')
        self.views[-1]['modes']=dict(original='原材料 · 24',extended='追加材料 · 24',only='只看新增 · 18')

    def editions(self):
        from . import edits
        scores=public(edits.PHASE)
        docs={d['id']:d for d in inputs(edits.PHASE)}
        cases=key(edits.PHASE)['rows']
        seeds={r['article']:docs[r['doc']]['text'] for r in cases if r['seed']}
        for kind,title in [('news','新闻'),('ectsum','业绩电话会')]:
            rows=[]
            for c in cases:
                if c['domain']!=kind or not c['unique'] or c['seed']:
                    continue
                r=scores[clean_id(c['id'])]
                doc=docs[c['doc']]
                text=doc['text']
                spans=[]
                reason='原文对各句的最低支持读数为 '+format(min(x[0] for x in r['input']['parts']),'.1%')+'。'
                reason+='三态判反还要求同一片段出现冲突信号。'
                if 'loc' in r:
                    loc=r['loc']
                    words=list(edits.WORD.finditer(text))
                    require(len(words)==loc['n'], 'Reader word mismatch')
                    v=words[loc['drop']]
                    spans.append([v.start(), v.end(), 'chosen'])
                    if loc['target']:
                        a,b=loc['target']
                        spans.append([words[a].start(),words[b-1].end(),'original'])
                    else:
                        reason+='本条不属于单段可标记的短改写，未计入定位。'
                    if not loc['increased']:
                        reason+='删去任何单词都没有提高支持分。'
                rows.append(self.entry(text,[' '.join(document(doc))],r['truth'],r['main'],'E',r['id'],
                    spans=spans,reason=reason,seed=seeds[c['article']],probe='loc' in r,
                    info=('同文配平组' if r['pair'] else '只计入全部改写')+'　·　'+
                         ('需复核' if r['main']['M']==F else '可放行')+'（二分类）'))
            self.section(title+' · 外部改写','支持＋反证',rows,
                 '橙色底纹标出可评分的改动。蓝绿色下划线标出删词后最能提高整句支持分的位置。'
                 '只在选入删词检查的子集显示定位。', '', '待核改写', '给定原文',True)
            self.views[-1]['edits']=True

    def redrawn(self):
        from . import context
        results = public(context.PHASE)
        docs = {d['id']:d for d in inputs(context.PHASE)}
        notes = [read(f) for f in sorted((context.FOLDER/'notes').glob('*.json'))]
        files = {x['id']:x for x in notes}
        cases = []
        for x in key(context.PHASE)['rows']:
            code = clean_id(x['id'])
            p = results[code]
            if p['check'] != U:
                continue
            doc = docs[x['near']]
            cases.append(self.entry(doc['text'],document(doc),U,p['near'],'verify',code,
                reason=files[x['id']]['note'], info=f"共同实词 {x['overlap']} 个　·　"
                f"引文数从 {x['before']} 段到 {x['after']} 段",additional=VOTE[p['near']['score']]))
        self.section('相近主题 · 材料不足','查证版',cases,
             '参考列来自单个 Agent 对本次材料的核读。这里只看 59 条核读为不足的替换题，不用网站真假当答案。',
             '同名人物或相似主题不一定能说明当前事件。')

    def earlier(self):
        from . import ellipsis, ellipsis_analysis
        archive = {r['id']:r for r in read(ellipsis_analysis.DECISIONS)['archive']}
        rows = []
        modes = dict(original='原句', changed='改动句', incomplete='原句缺项',
                     changed_gap='改动句缺项', equivalent='等值换写')
        for rec, docs, date in ellipsis_analysis.scenarios():
            r = archive[rec['id']]
            for kind, item in docs.items():
                current = ellipsis.evaluate(item)
                require(current['B']==r[kind]['expanded'], 'Wrong extended proof')
                truth = U if kind in ('incomplete','changed_gap') else F if kind=='changed' else T
                edits = []
                if kind in ('changed','changed_gap','equivalent'):
                    edits = rec['conversion' if kind=='equivalent' else 'positions']
                spans = [[*edit['revised'],'original'] for edit in edits]
                details = []
                for c in current['checks']:
                    if c['ok'] is False:
                        spans.extend([lo,hi,'chosen'] for lo,hi in c['positions'])
                    if c['ok'] is not None:
                        label = c['region']+' · '+c['at']
                        if c['before']:
                            label += ' 相对 '+c['before']
                        op = dict(level='数值',direction='方向（1 上升，−1 下降，0 持平）',delta='人数变化（千）')
                        details.append(f"{label} · {op[c['operation']]}　主张 {c['expected']}，核算 {c['actual']}")
                why = ('句法未覆盖。' if not current['parsed'] else
                       '已读出条件，当前材料缺少相应指标。' if truth==U else
                       '试验版发现与表中数据冲突的条件。' if current['B']==F else '试验版逐项核对通过。')
                rows.append(self.entry(item['text'],document(item),truth,r[kind],'expanded',r['id']+'/'+kind,
                            spans=spans,variant=kind,short=r['id'],base=VOTE[r[kind]['B']],reason=why,
                            info='发布日期 '+date+' · 仅比较两种查表程序',sources=details))
        self.section('较早月报 · 省略句复验','试验版',rows,
                     '统计期为 2024 年 1 至 5 月。橙色标改写位置，下划线标试验版指出的冲突。'
                     '切换条件可看同一对原句和改动句。','', '月报句子','同期统计表')
        self.views[-1]['modes'] = modes

    def releases(self):
        from . import bulletin_plan as bp, vintage
        repair = {r['id']:r for r in read(OUT/'decisions/ellipsis.json')['replay']}
        scores = public(bp.PHASE)
        docs = {d['id']:d for d in inputs(bp.PHASE)}
        reads = read(bp.WORK/'observations.json')
        names = dict(rate='百分比', region='地区', population='人群', period='比较期',
                     direction='方向',amount='人数',unit='单位')
        rows = []
        modes = dict(original='原句', changed='改动句', incomplete='原句缺项',
                     changed_gap='改动句缺项', equivalent='等值换写')
        for x in sorted(key(bp.PHASE)['rows'],key=lambda r:(r['kind']!='count',r['id'])):
            r = scores[x['id']]
            for k in modes:
                if k not in x:
                    continue
                doc = docs[x[k]]
                evidence = reads[x[k]]
                truth = U if k in ('incomplete','changed_gap') else F if k=='changed' else T
                spans = []
                if k in ('changed','changed_gap','equivalent'):
                    edits = x['conversion'] if k=='equivalent' else x['positions']
                    spans = [[*a['revised'],'original'] for a in edits]
                flags = [v for v in evidence['checks'] if v['ok'] is False]
                if flags:
                    spans.extend([a,b,'chosen'] for v in flags for a,b in v['positions'])
                why = ('限定句式无法解析，保留不足。' if not evidence['parsed'] else
                       '所需的指标不在当前资料中。' if truth==U else
                       '出现与原表冲突的字段。' if flags else '在所给统计表内，逐项相符。')
                proof = []
                for c in evidence['checks']:
                    if c['ok'] is None:
                        continue
                    field = dict(count='总人数（千）', young='青年人数（千）', all='总体失业率（%）',
                                 under25='青年失业率（%）', men='男性失业率（%）',women='女性失业率（%）')[c['series']]
                    label = c['region']+' · '+field+' · '+c['at']
                    if c['before']:
                        label += ' 相对 '+c['before']
                    if c['operation']=='direction':
                        label += ' 的方向（增长 1、持平 0、下降 −1）'
                    elif c['operation']=='delta':
                        label += ' 的差额'
                    proof.append(f"{label}　主张 {c['expected']}，表中 {c['actual']}")
                rows.append(self.entry(doc['text'],document(doc),truth,r[k],'B',x['id']+'/'+k,spans=spans,
                    variant=k, short=x['id'],reason=why, sources=proof, revision=VOTE[repair[x['id']][k]['expanded']],
                    info='原句对照含'+names[r['edit']]+'改动' if k!='equivalent' else '单位不同，人数不变'))
        self.section('统计月报 · 真实发布','逐项查表',rows,
                '橙色为改写位置。下划线标出程序指出冲突时用到的成分。原文取自 Eurostat。原读法的解释与筛选保持不变，试验版为事后回放。',
                '', '月报句子', '同期统计表')
        self.views[-1]['modes'] = modes
        scores = public(vintage.PHASE)
        docs = {d['id']:d for d in inputs(vintage.PHASE)}
        rows = []
        for x in key(vintage.PHASE)['rows']:
            p = scores[x['id']]
            for mode in vintage.VIEWS:
                doc = docs[x[mode]]
                truth = U if mode=='missing' else x['truth']
                start = len(vintage.PREFIX)
                end = doc['text'].index('. ',start)
                date = doc['text'][start:end]
                mark = []
                for i,ref in enumerate(document(doc)):
                    if date+'.' in ref:
                        a = ref.index(date+'.')
                        mark.append([i,a,a+len(date)])
                require(len(mark) == int(mode!='missing'),'Publication date was not matched')
                rows.append(self.entry(doc['text'],document(doc),truth,p[mode],'V',x['id']+'/'+mode,
                    spans=[[start,end,'original']], mark=mark, short=x['id'], variant=mode,
                    pair=x['original']+'/'+x['content'], info='统计月和发布日期分别核对',
                    reason='所指定的发布版次未给出。' if mode=='missing' else
                    '人数与指定版本相符。' if truth==T else '人数取自另一次发布。'))
        self.section('发布日期 · 同月两版','按日期查表',rows,
            '橙色是提问指定的发布日期，蓝绿色是相符的发布页日期。切换日期会沿用相同人数与统计月份。',
            '', '指定版次的说法','可见发布版本')
        self.views[-1].update(twin=True, change='换指定日期',
                             modes=dict(forward='先早后晚', reverse='先晚后早', missing='移除指定版本'))

    def coverage(self):
        from .coverage_sample import CONDITIONS, WHOLE
        phase = 'coverage_test'
        modes = dict(plain_true='普通真句', plain_false='普通错句', gap_true='真句缺行', gap_false='错句缺行',
                     narrow='缩小统计范围', whole='强调整体', rewrite_true='换说法的真句', rewrite_false='换说法的错句')
        reasons = dict(plain='已给出目标记录，按原句所指的对象、单位和参照年份查表。',
                       gap='抽走了必要的年度记录。相邻年份或其他指标不能代替，应该保留不足。',
                       narrow='统计范围缩小。即使总数完全相等，整年全地区的数据也不能确认这一子集的值。',
                       whole='新加的短语强调整体，统计范围保持不变，原有记录仍能证明真句。',
                       rewrite='只是换个说法。先核对整句指向的操作，再看给定的数据。')
        docs = {d['id']:d for d in inputs(phase)}
        result = {r['id']:r for r in read(OUT/'decisions/coverage.json')['fresh']}
        rows = []
        for r in key(phase)['rows']:
            p = result[r['id']]
            for condition,ident in r['cases'].items():
                doc = docs[ident]
                gap = condition=='gap'
                kind = 'gap' if gap else r['family']
                truth = U if gap else p['truth']
                variant = kind if kind in ('narrow','whole') else kind+('_true' if p['truth']==T else '_false')
                spans = []
                if kind in ('narrow','whole'):
                    term = (CONDITIONS if kind=='narrow' else WHOLE)[r['style']]
                    start = doc['text'].index(term)
                    spans.append([start,start+len(term),'original'])
                verdicts = p['gap' if gap else 'main']
                chosen = p['choice']
                info = (f"按原句出现的年份顺序，预期操作为{OPERATIONS[p['wanted']]}。"
                        f"三问为{OPERATIONS[chosen['split']]}，修订后为{OPERATIONS[chosen['both']]}，"
                        f"只用规则为{OPERATIONS[chosen['rules']]}。")
                rows.append(self.entry(doc['text'],document(doc),truth,verdicts,'both',p['id']+'/'+condition,
                            original3=VOTE[verdicts['split']], rules=VOTE[verdicts['rules']],
                            variant=variant,short=p['pair'],spans=spans,reason=reasons[kind],info=info))
        rows.sort(key=lambda v:(v['short'],v['variant']))
        require(len({(r['short'],r['variant']) for r in rows})==len(rows)==672 and
                Counter(r['variant'] for r in rows)=={k:84 for k in modes}, 'Missing local comparison')
        self.section('限定与年份 · 84 地','修订后',rows,
                     '切换条件可对照同一地区的八种输入。橙色为新增的范围词。三问与修订版共用模型读数，纯规则单独查表。',
                     '', '统计声明','提供的统计记录')
        self.views[-1]['modes'] = modes

    def numbers(self, phase, name, mode, label, kinds):
        semantic = mode == 'split'
        if semantic:
            part = 'new' if phase=='slots_test' else 'replay'
            results = {q['id']:q for q in read(OUT/'decisions/slots_test.json')[part]}
            decoded = OPERATIONS
        else:
            results = public(phase)
        docs = {d['id']: d for d in inputs(phase)}
        rows = []
        for r in key(phase)['rows']:
            p = results[r['id']]
            for condition in kinds:
                if condition not in r['cases']:
                    continue
                z = r['cases'][condition]
                d = docs[z['doc'] if isinstance(z, dict) else z]
                key_name = 'main' if condition == 'equal' else condition
                gold = U if condition == 'gap' else p['truth']
                info = {'equal': '等量材料', 'gap': '缺少关键记录', 'append': '补回记录'}[condition]
                if r.get('limited'):
                    info = '主张附加了原表没有的范围限定'
                if semantic:
                    first, split = [decoded[p['choice'][k]] for k in ['flat','split']]
                    info += (f"。按句中出现顺序，预期操作为{decoded[p['wanted']]}。"
                             f"一次选为{first}，分问为{split}。一次选的判决为{NAMES[p[key_name]['flat']]}。")
                rows.append(self.entry(d['text'], document(d), gold, p[key_name], mode,
                                       r['id'] + '/' + condition, info=info))
        self.section(name, label, rows, '比较统计对象、地区、年份、单位和数值。错误对照句由项目编写。',
                     '原始记录按 Eurostat 表内口径核对。缺少目标行时，相邻年份或另一地区的数字不能代替。')


def generate(create=False):
    v = Reader()
    v.claims()
    v.summaries('news_test', '新闻摘要 · 正式')
    v.summaries('news_reserve', '新闻摘要 · 复验')
    v.numbers('records_test', '统计原句 · 三种材料', 'ledger', '字段核对', ['equal', 'gap', 'append'])
    v.numbers('wording_test', '统计改写 · 额外限定', 'parsed', '解析查表', ['equal', 'gap'])
    v.contrasts()
    v.supplemented()
    v.editions()
    v.redrawn()
    v.releases()
    v.numbers('slots_test', '三问核对 · 新地区', 'split', '分开问', ['equal','gap'])
    v.numbers('wording_test', '三问核对 · 旧题重查', 'split', '分开问', ['equal','gap'])
    v.earlier()
    v.coverage()
    sample = dict(views=v.views, texts=v.texts)
    body = json.dumps(sample, ensure_ascii=False, separators=(',', ':'), allow_nan=False).replace('<', r'\u003c')
    template = SOURCE.read_text(encoding='utf8')
    require(template.count('__LOCAL_RESEARCH_DATA__') == 1, 'Bad reader template')
    data = template.replace('__LOCAL_RESEARCH_DATA__', body).encode('utf8')
    require(not PATH.resolve().is_relative_to(ROOT.resolve()), 'Text-bearing output cannot go in the repository')
    if create and not PATH.exists():
        PATH.parent.mkdir(parents=True, exist_ok=True)
        with PATH.open('xb') as f:
            f.write(data)
    require(PATH.read_bytes() == data, 'Reader content changed')
    return dict(rows=[len(page['rows']) for page in v.views], bytes=len(data), sha256=sha(PATH))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--create', action='store_true')
    print(generate(p.parse_args().create))
