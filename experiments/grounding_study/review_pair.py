"""Optional independent reread of a fixed prefix of J, using only the blinded focus inputs."""
import argparse
import io
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
import zipfile

from .core import RUN, OUT, read, sha, require, order, keyed, save, stamp, object_sha
from .readthrough import fetch

DIR=RUN/'review20'
TEMPLATE=Path(__file__).with_name('review.html')
SCHEMA='minifact.confirm20.v1'
ROLES=('A','B')
LABELS=('S','R','U','A')
STATUS=('blind','exposed','assisted')
SPEECH=('yes','no','unclear')


def choose(rows):
    """Take five from each source in each batch, independently of any verdict."""
    require(len(keyed(rows,'item'))==200,'Unexpected sample size')
    by={}
    for name in ('article','search'):
        group=[r for r in rows if r['group']==name]
        require(len(group)==100,'Unexpected population')
        by[name]=sorted(group,key=lambda r:order(SCHEMA,'sample',r['item']))
    chosen={k:[] for k in ROLES}
    for i in (0,5):
        part=by['article'][i:i+5]+by['search'][i:i+5]
        a=sorted(part,key=lambda r:order(SCHEMA,'A',r['item']))
        for j in range(100):
            b=sorted(part,key=lambda r:order(SCHEMA,'B',j,r['item']))
            if all(x['item']!=y['item'] for x,y in zip(a,b,strict=True)):
                break
        else:
            raise ValueError('No alternate ordering')
        chosen['A'].extend(a)
        chosen['B'].extend(b)
    return chosen


def arrange(rows,blind):
    by=keyed(blind,'code')
    sets={}
    for role,group in choose(rows).items():
        cases=[]
        refs=[]
        for r in group:
            v=by[r['cases']['focus']]
            require(not v['context'] and len(v['evidence'])==2,'Need original context')
            k=order(SCHEMA,role,r['item'])[:20]
            cases.append(dict(id=k,text=v['text'],excerpts=v['evidence']))
            refs.append(dict(id=k,item=r['item'],group=r['group']))
        require(len(keyed(cases))==20,'Repeated subject')
        packet=object_sha([SCHEMA,role,cases])
        sets[role]=dict(form=dict(role=role,packet=packet,cases=cases),private=refs)
    return sets


def build_page(book,template):
    require(template.count('__ROLE__')==2 and template.count('__DATA__')==1,'Invalid template')
    require(book['role'] in ROLES,'Invalid review book')
    raw=json.dumps(book,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    template=template.replace('__ROLE__',book['role']).replace('__DATA__',raw)
    return template.encode('utf8')


def archive(filename,body):
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w') as dest:
        one=zipfile.ZipInfo(filename,date_time=(2026,12,21,0,0,0))
        one.compress_type=zipfile.ZIP_DEFLATED
        dest.writestr(one,body)
    return buffer.getvalue()


def file_check(path,content,write):
    if write and not path.exists():
        with path.open('xb') as f:
            f.write(content)
    require(path.read_bytes()==content,'Changed form '+path.name)
    return sha256(content).hexdigest()


def prepare(write):
    # No raw scores, annotations, source labels or model results are needed here.
    j=RUN/'reading/J'
    blind=fetch('J')
    books=arrange(read(j/'index.json'),blind)
    template=TEMPLATE.read_text('utf8')
    path=DIR/'packet.lock.json'
    if write and not path.exists():
        require(all(not (RUN/'predictions'/(k+'.json')).exists() for k in ('article','search')),
                'Cannot register the optional pilot retrospectively')
        DIR.mkdir(parents=True,exist_ok=True)
    files={}
    for role,record in books.items():
        base='MiniFact20_'+role
        page=build_page(record['form'],template)
        files[base+'.html']=file_check(DIR/(base+'.html'),page,write)
        files[base+'.zip']=file_check(DIR/(base+'.zip'),archive(base+'.html',page),write)
    mapping=save(DIR/'private.json',{k:b['private'] for k,b in books.items()},write)
    receipt=stamp(path,dict(inputs=sha(j/'input.lock.json'),mapping=mapping,files=files,
        protocol=sha(OUT/'REVIEW.md'),version=SCHEMA,program=sha(Path(__file__)),
        template=sha(TEMPLATE)),write)
    return books,receipt


def distinct(pairs):
    require(len(dict(pairs))==len(pairs),'回执含重名字段')
    return dict(pairs)


def get_form(file):
    require(0<file.stat().st_size<=1500000,'回执大小异常')
    return json.loads(file.read_text('utf-8-sig'),object_pairs_hook=distinct)


def check_quote(case,row,where):
    e,q,ref=row['evidence'],row['quote'],row['origin']
    require(e in (['none'],['E1'],['E2'],['E1','E2'],['E2','E1']),where+'，依据选择不符')
    require(isinstance(q,str) and len(q.encode('utf-16-le'))<=1200,where+'，引文格式不符')
    span=row['span']
    if not q and ref=='':
        require(span is None and row['whole'] not in ('S','R') and row['inside'] not in ('S','R'),
                where+'，明确方向缺少引文')
        return
    require(ref in ('E1','E2') and ref in e,where+'，引文来源未勾选')
    p=case['excerpts'][int(ref[1])-1]
    q=q.strip().strip('\ufeff').strip()
    i=p.find(q)
    require(len(q)>=2 and i>=0 and i==p.rfind(q) and isinstance(span,dict)
            and type(span.get('start')) is int and type(span.get('end')) is int
            and span=={'start':i,'end':i+len(q),'text':q}
            and p[span['start']:span['end']]==q,where+'，引文或字符位置不符')


def parse(record,books):
    require(isinstance(record,dict) and
            set(record)==set('schema role packet kind method at completed answers'.split()),
            '回执字段不符')
    role=record['role']
    require(role in ROLES and record['schema']==SCHEMA and record['method'] in STATUS,'卷别或核读情况有误')
    form=books[role]['form']
    require(record['packet']==form['packet'],'题本不匹配')
    kind=record['kind']
    n=10 if kind=='first' else 20
    require(kind in ('first','complete') and type(record['completed']) is int
            and record['completed']==n and type(record['at']) is int and 0<=record['at']<n
            and isinstance(record['answers'],list) and len(record['answers'])==n,'须交第一组或全卷，不能使用进度稿')
    result={}
    for i,row in enumerate(record['answers']):
        where=f'{role} 卷第 {i+1} 题'
        case=form['cases'][i]
        require(isinstance(row,dict) and
            set(row)==set('id whole speech inside evidence quote origin reason span'.split()) and
            row['id']==case['id'],where+'，编号或格式不符')
        require(row['whole'] in LABELS and row['speech'] in SPEECH and
            (row['inside'] in LABELS if row['speech']=='yes' else row['inside']==''),
            where+'，请核对转述与内容')
        check_quote(case,row,where)
        r=row['reason']
        require(isinstance(r,str) and len(r.encode('utf-16-le'))<=1600 and
                sum(not c.isspace() and c not in '\u200b\u200c\u200d\u200e\u200f\u2060\ufeff'
                    for c in r)>=4,where+'，请补充理由')
        ref=books[role]['private'][i]
        require(ref['id']==case['id'] and ref['item'] not in result,'题本顺序或编号重复')
        result[ref['item']]=dict(row,number=i+1,group=ref['group'])
    return role,result


def compare(forms,books):
    require(len(forms)==2,'需要两份独立回执')
    pair=dict(parse(f,books) for f in forms)
    require(set(pair)==set(ROLES),'需要 A、B 各一份')
    a,b=pair['A'],pair['B']
    keys=[k for k in a if k in b]
    require(len(keys) in (10,20) and len(keys)==min(len(a),len(b)),'两卷题号不对应')

    def table(group,field):
        v=Counter((a[k][field],b[k][field]) for k in group)
        return dict(n=len(group),same=sum(n for (x,y),n in v.items() if x==y),
                    counts={x+'/'+y:n for (x,y),n in sorted(v.items())})

    def part(group):
        speech=[k for k in group if a[k]['speech']==b[k]['speech']=='yes']
        return dict(whole=table(group,'whole'),speech=table(group,'speech'),inside=table(speech,'inside'),
             same_segments=sum(set(a[k]['evidence'])==set(b[k]['evidence']) for k in group),
             opposing=sum({a[k]['whole'],b[k]['whole']}=={'S','R'} for k in group))
    todo=[]
    for k in keys:
        d=[name for name in ('whole','speech','inside') if a[k][name]!=b[k][name]]
        if set(a[k]['evidence'])!=set(b[k]['evidence']):
            d.append('evidence')
        if d:
            todo.append(dict(A=a[k]['number'],B=b[k]['number'],different=d))
    return dict(n=len(keys),received={k:len(v) for k,v in pair.items()},
          method={r['role']:r['method'] for r in forms},
          summary=part(keys),by_material={g:part([k for k in keys if a[k]['group']==g])
               for g in ('article','search')},review=todo)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('verb',choices=('make','verify','compare'))
    parser.add_argument('files',type=Path,nargs='*')
    opt=parser.parse_args()
    require(len(opt.files)==(2 if opt.verb=='compare' else 0),'Unexpected file count')
    books,receipt=prepare(opt.verb=='make')
    if opt.verb=='compare':
        print(json.dumps(compare([get_form(p) for p in opt.files],books),ensure_ascii=False,indent=2))
    else:
        print(SCHEMA,'2 x 20',receipt)
