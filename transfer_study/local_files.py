"""Small deterministic offline archives. Raw material and optional reviewer inputs stay on E:."""
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import argparse

from direct_study.common import ROOT,object_sha,read,require,sha
from direct_study.review import payload,render
from transfer_study.base import HERE,RAW
from transfer_study.materials import VIT
from transfer_study.panels import DIR,valid
from transfer_study.review import DEST,blind
from transfer_study.trial import RUN,packets,sealed

OUTPUT = HERE/'delivery'
NOTICE = """数据来源及处理
LIAR2，研究摘录。根据原始编号、陈述日期和文本去重，移除评级及其后的内容，另做空白规范化。
https://github.com/chengxuphd/liar2/tree/c965a62ac3b58ec0abfd431c701cf6499e80c387
VitaminC，Schuster 等，2021。限原始真实修订测试材料，按页面、句子及编辑跨度筛选，加入标题并规范空白。
https://huggingface.co/datasets/tals/vitaminc/tree/be6febb761b0b2807687e61e0b5282e459df2fa0
https://aclanthology.org/2021.naacl-main.52/
维基百科材料的适用条款见原页面和随附许可文件。CC BY-SA 3.0 见 https://creativecommons.org/licenses/by-sa/3.0/ 。
这些文件只供本地研究核对。上游文本权利归原作者，不要将新闻原文、答案和个人填写结果作为公开材料上传。
"""
HELP = """MiniFact　较晚新闻与材料对照
请先解压，然后双击 index.html。独自阅读，不查网页，不与另一人交换答案。双人都从空表开始。
核心 60 条和补充 40 条可分开完成。每条只判断给定片段与整句的关系。
补充题中可能有相同的句子，按本题眼前的材料判断。某一处没提到并不自动说明原句有误。
进度仅保存在本机，建议每次离开前导出 JSON。可导入自己的备份，交回前请按实际情况选择是否看过答案或预填。
"""
KIT = """MiniFact　时间外推研究
这批材料已参加一次正式比较，后续只能作历史记录或明确披露的开发材料。
模型输入只能使用 packets.json。ID 只作关联。先封存全部预测，再按 id 和 scoring/key.json 关联。
time 是年份与形式配平的 380 条较晚新闻。risk 是另 400 条反例。两组分开，后者不报整体准确率。
reversal 是同一主张、支持与反驳各一份的 200 对材料。absence 是支持和材料不足各一份的 100 对。
成对材料按 event 拆分后要求两边都对，不能混入真实新闻分数。只有 absence 含明确的 NOT_ENOUGH_INFO 金标。
SUPPORTED 表示支持，REFUTED 表示反驳。两类新闻上弃答和无效一律失分，年份为陈述年份，非推理时的实际年份。
"""


def local_archive(path,files):
    path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists():
        with ZipFile(path,'x') as archive:
            for k,v in files.items():
                entry = ZipInfo(k,(2026,12,14,0,0,0))
                entry.compress_type = ZIP_DEFLATED
                archive.writestr(entry,v)
    with ZipFile(path) as z:
        require(z.testzip() is None and sorted(z.namelist())==sorted(files)
                and all(z.read(k)==v for k,v in files.items()), 'Existing export changed')
    print(path.name,path.stat().st_size,sha(path))


def notice(text):
    return {'README.txt':b'\xef\xbb\xbf'+(text+'\n'+NOTICE).encode('utf8'),
            'LICENSE-LIAR2.txt':(RAW/'LICENSE').read_bytes(),
            'LICENSE-VitaminC.txt':(VIT/'LICENSE').read_bytes()}


def reviewers():
    items,_ = blind()
    for role in ('A','B'):
        target = DEST/role
        target.mkdir(parents=True,exist_ok=True)
        page = render(payload(items,role)).decode().replace(
            '<title>MiniFact · 证据核对</title>','<title>MiniFact · 较晚新闻与证据核对</title>').replace(
            'MiniFact　证据核对 <span','MiniFact　较晚新闻核对 <span').replace(
            '研究用材料来自 LIAR-PLUS、AVeriTeC 和 QuanTemp。','研究用材料来自 LIAR2 和 VitaminC。').replace(
            '判断<strong>左侧证据能否说明原句成立','判断<strong>给定证据能否说明原句成立').replace(
            "link.download='MiniFact_'","link.download='MiniFact_time_'")
        require('研究用材料来自 LIAR2 和 VitaminC。' in page,'Incorrect source credit')
        files = {'index.html':page.encode('utf8'),**notice(HELP)}
        for name,value in files.items():
            path = target/name
            if not path.exists():
                with path.open('xb') as f:
                    f.write(value)
            require(path.read_bytes()==value,'Private form changed')
        local_archive(DEST/f'MiniFact_time_{role}.zip',files)


def deliver():
    require(read(RUN/'results.json')['predictions']==sealed(),'Score before bundling')
    _,inp = packets()
    meta,key = read(DIR/'manifest.json'),read(DIR/'key.json')
    require(meta['key']==object_sha(key) and valid(inp,key)==meta['labels'],'Incorrect key export')
    blob = {**notice(KIT),'packets.json':(DIR/'packets.json').read_bytes(),
            'scoring/key.json':(DIR/'key.json').read_bytes(),'manifest.json':(DIR/'manifest.json').read_bytes(),
            'sources.json':(ROOT/'transfer_study/sources.json').read_bytes(),
            'sampling.md':(ROOT/'docs/TRANSFER_SAMPLE.md').read_bytes()}
    local_archive(OUTPUT/'MiniFact_780_news_and_300_pairs.zip',blob)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=('review','dataset'))
    if p.parse_args().mode=='review':
        reviewers()
    else:
        deliver()
