"""Make one local data kit. The three original archives are read-only."""
from hashlib import sha256
import json
from zipfile import ZipFile

from next_eval.common import encoded
from direct_study.common import BASE,ROOT,check_packet,object_sha,require,sha
from qa_study.base import HERE,REPORT
from qa_study.portable_score import PAIRS,check
from transfer_study.base import HERE as SECOND
from transfer_study.local_files import local_archive

SOURCES = {'direct':(BASE,'MiniFact_independent_760.zip'),
           'transfer':(SECOND,'MiniFact_780_news_and_300_pairs.zip'),
           'qa':(HERE,'MiniFact_279_QA.zip')}
NOTICES = {'direct':['README.txt','DATA.md','sources.json'],
           'transfer':['README.txt','LICENSE-LIAR2.txt','LICENSE-VitaminC.txt','sources.json','sampling.md'],
           'qa':['README.txt']}
OUTPUT = HERE/'delivery/MiniFact_1819_news_300_pairs.zip'
INFO = """MiniFact　跨来源事实核查实验 | 2026-12-14 | 本地研究资料
打开 review.html 查看本轮得分、逐题变化、风险与局限。它不会读取本地答案或发送数据。
如果只需要模型输入，只取 news.json 或 controls.json。模型执行过程中请隔离 scoring 目录和结果页面。
本包为历史复现材料。已经使用并评分，不能再声称是新的独立测试。各来源条款见 sources 下的原始说明与许可。
其中 AVeriTeC 限非商业使用。请保留来源及许可，不要将本包、新闻内容或答案整体上传。

一、文件
news.json 有 1,819 条英文主张。controls.json 有 600 个输入，构成 300 对证据变化对照。
每项的 text 是整条待核查原句，context 是上下文，evidence 为 question 与 answer 的数组。
只将这三项交给模型。id 只作关联。务必先生成整批结果并保存，再用 scoring 目录的同名文件计分。
两份文件的顺序不同。packet 是未排序键名、UTF-8、缩进 2 格并保留末尾换行的单条 JSON 的 SHA-256。
id 沿用三批内部登记号，顺序重新打散。group 对应的原始分发包登记列在 manifest.json。
sources 下的原始说明描述分发前的文件名。原始上游编号、核对记录和机器内部的权重不随合并包发放。

二、分组
新闻以 panel 分组。liar 为 380 条 LIAR-PLUS，av_risk 为 180 条 AVeriTeC 反例，quantemp 为 200 条数量时间题。
time 为 380 条较晚新闻，risk 为另 400 条反例。main 为 134 条问答，extra 为另外 145 条问答反例。
有真有假的各组分别计算准确率。三组纯反例只报告风险。不能合并得出一个总分。
对照按 panel 和 event 成对。reversal 为支持变反驳 200 对，absence 为支持变证据不足 100 对，两边都对才算成功。

三、复算（解压全部文件，使用 Python 3.11，无需额外依赖）
python score.py verify
python score.py news --predictions mine_news.json
python score.py controls --predictions mine_pairs.json
预测格式为 JSON 数组，每项示意 {"id":"原编号","verdict":"REFUTED"}。也可在 predictions 属性中放入这个数组。
标签为 SUPPORTED、REFUTED、NOT_ENOUGH_INFO。可用 --field C 选择另一列，每次只评估一个方法。
每个编号必须出现且只出现一次。其他取值或 null 记为无效，新闻上无效和弃答都失分。
strict 是把反例判为支持的次数。missed 是反例中全部没有判反驳的次数。fp 是把正例判为反驳的次数。
脚本只计算各组点估计，不进行模型选择或认证。关联风险区间、成本和细分分析仍以项目报告和原始登记为准。
"""


def join(rows,keys,group):
    ix = {k['id']:k for k in keys}
    require(len(ix)==len(rows)==len(keys) and {r['id'] for r in rows}==set(ix),'ID mismatch')
    for row in rows:
        check_packet(row)
        k = ix[row['id']]
        packet = k['input_sha256' if group=='direct' else 'packet']
        require(packet==object_sha(row),'Key digest drift')
        item = dict(id=k['id'],group=group,panel=k['panel'],verdict=k['verdict'],packet=packet)
        kind = 'news'
        if k['panel'] in PAIRS:
            kind = 'controls'
            item['event'] = k['event']
        yield kind,row,item


def build():
    ds = {k:([],[]) for k in ('news','controls')}
    receipts,files = {},{}
    for group,(folder,name) in SOURCES.items():
        path = folder/'delivery'/name
        with ZipFile(path) as z:
            require(z.testzip() is None and len(set(z.namelist()))==len(z.namelist()),'Invalid archive')
            raw = json.loads(z.read('manifest.json'))
            if group=='direct':
                rows,keys = [json.loads(z.read(k)) for k in ('test.inputs.json','scoring/reference.json')]
                inp,out = raw['inputs'],raw['answers']
            else:
                rows,keys = [json.loads(z.read(k)) for k in ('packets.json','scoring/key.json')]
                inp,out = raw['packets'],raw['key']
            require(inp==object_sha(rows) and out==object_sha(keys) and
                    (group=='qa' or raw['order']==object_sha([r['id'] for r in rows])),'Changed dataset')
            for kind,r,k in join(rows,keys,group):
                ds[kind][0].append(r)
                ds[kind][1].append(k)
            receipts[group] = dict(file=name,sha256=sha(path),n=len(rows))
            for n in NOTICES[group]:
                files['sources/'+group+'/'+n] = z.read(n)
    ids = set()
    for kind,(ip,keys) in ds.items():
        ip.sort(key=lambda v:object_sha(['input',v['id']]))
        keys.sort(key=lambda v:object_sha(['key',v['id']]))
        labels = check(ip,keys,kind)
        require(ids.isdisjoint(labels),'Repeated identifier')
        ids.update(labels)
        files[kind+'.json'] = encoded(ip)
        files['scoring/'+kind+'.json'] = encoded(keys)
    files['README.txt'] = b'\xef\xbb\xbf'+INFO.encode('utf8')
    files['score.py'] = (ROOT/'qa_study/portable_score.py').read_bytes()
    files['review.html'] = (REPORT/'review.html').read_bytes()
    files['manifest.json'] = encoded(dict(sources=receipts,
        files={k:sha256(v).hexdigest() for k,v in sorted(files.items())}))
    return files


if __name__=='__main__':
    local_archive(OUTPUT,build())
