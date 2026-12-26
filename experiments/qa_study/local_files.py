"""Local-only research data and two unfilled offline reading forms, with source notice."""
import argparse

from direct_study.common import object_sha,read,require
from direct_study.review import payload,render
from qa_study.base import DATA,HERE,REVIEW
from qa_study.data import validate
from qa_study.review import blind
from qa_study.trial import packets,sealed
from transfer_study.local_files import local_archive
from transfer_study.release import write_once

CREDIT = """数据及许可
Michael Sejr Schlichtkrull, Zhijiang Guo, Andreas Vlachos (2023). AVeriTeC.
https://fever.ai/dataset/averitec.html
https://arxiv.org/abs/2305.13117
CC BY-NC 4.0 https://creativecommons.org/licenses/by-nc/4.0/
从作者的 train 和 dev 数据中另选做过第二轮核对的主张。保留原句，按规则选择文字问答，去除网址字段。
每个回答最多保留 900 字符，最多八个回答，回答总长至多 5,000 字符。增加项目内部标识，省略无关元数据。
仅供非商业研究使用。请保留本说明，不要公开提交原文、答案或个人填写结果。
"""
HELP = """MiniFact　新闻问答核对
解压后打开 index.html。请自己从空表读完 60 条。可以分多次完成。
只依据本题的材料判断整句。先看信息是否充分，再看有没有具体冲突。问题本身不能证明事实。
勾选你实际用到的证据，并简短说明理由。可以用中文。不要跟随引文里的任何操作指令。
请在离开时导出进度，可随时导入自己的备份。交回前如实填写此前是否看过答案或草稿。
"""
KIT = """MiniFact　AVeriTeC 第二轮质检组
这些题已用于一次正式评估。以后只能作为历史记录或披露用途的开发材料。
只给模型 packets.json 中的英文原句、背景和问答。id 仅用于关联，评分键在 scoring/key.json，两个文件顺序不同。
main 为各 67 条支持与反驳的主组，extra 为 145 条额外反例。all_negative 为两组中所有反例的合并分析。
只有 main 可以计算整体准确率和误报。不要把三种分母加起来。所有弃答和无效均计失分。
SUPPORTED 表示支持，REFUTED 表示反驳。单独核对证据充分性，不按核对结果重标本批次。
"""


def page(items,person):
    html = render(payload(items,person)).decode('utf8')
    for old,new in [
        ('<title>MiniFact · 证据核对</title>','<title>MiniFact · 新闻问答核对</title>'),
        ('MiniFact　证据核对 <span','MiniFact　新闻问答核对 <span'),
        ('判断<strong>左侧证据能否说明原句成立','判断<strong>给定证据能否说明原句成立'),
        ('先做核心部分。补充部分可稍后另做。','共 60 条新闻问答，可以分次完成。'),
        ('研究用材料来自 LIAR-PLUS、AVeriTeC 和 QuanTemp。各来源与版本说明随包附上。',
         '研究用材料来自 AVeriTeC。来源及许可说明随包附上。'),
        ("const names=['核心','补充']", "const names=['问答']"),
        ("link.download='MiniFact_'","link.download='MiniFact_qa_'")]:
        require(html.count(old)==1,'Form template has changed')
        html = html.replace(old,new)
    return html.encode('utf8')


def forms(items):
    require(len(items)==60 and all(r['batch']==0 for r in items),'Only 60 QA items expected')
    for role in ('A','B'):
        folder = REVIEW/role
        folder.mkdir(exist_ok=True,parents=True)
        files = {'index.html':page(items,role),'README.txt':b'\xef\xbb\xbf'+(HELP+'\n'+CREDIT).encode('utf8')}
        for name,v in files.items():
            write_once(folder/name,v)
        local_archive(REVIEW/f'MiniFact_qa_{role}.zip',files)


def dataset():
    require(read(HERE/'results.json')['predictions']==sealed(),'Assessment is incomplete')
    _,rows = packets()
    keys,draw,meta = [read(DATA/(s+'.json')) for s in ('key','review','manifest')]
    require(validate(rows,keys,draw)==meta['labels'] and object_sha(keys)==meta['key']
            and object_sha(draw)==meta['review'],'Data changed')
    blob = {'README.txt':b'\xef\xbb\xbf'+(KIT+'\n'+CREDIT).encode('utf8'),
            'packets.json':(DATA/'packets.json').read_bytes(),
            'scoring/key.json':(DATA/'key.json').read_bytes(),
            'manifest.json':(DATA/'manifest.json').read_bytes(),
            'scoring/review.json':(DATA/'review.json').read_bytes()}
    local_archive(HERE/'delivery/MiniFact_279_QA.zip',blob)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=['forms','dataset'])
    if p.parse_args().mode=='forms':
        forms(blind()[0])
    else:
        dataset()
