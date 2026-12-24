"""Create a local-only, checksummed JSON kit. Excludes train/dev, reserve and private reviewer files."""
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import json

from direct_study.boundary import check_cohort
from direct_study.common import DATA, BASE, F, ROOT, T, U, inputs, object_sha, read, require, sha
from direct_study.finalize import key_for
from direct_study.review import NOTICE

HELP = """MiniFact 外部验证集　2026-12-14

这 760 题已经用于一次固定方法的评价。以后用于历史回归，不能当作新的盲测。
1. 交给模型的只有 test.inputs.json。id 只用于关联答案，不写入提示。
2. 先保存全部预测，再读取 scoring/reference.json，按 id 关联。两个数组没有采用相同排序。
3. 原句是 text。context 提供必要背景，evidence 是问题与答案的列表。普通文本片段使用统一的通用问题。
4. scoring/reference.json 中的 panel 是分组，verdict 是上游对整句的参考裁决。SUPPORTED 为真，REFUTED 为假。预测弃答用 NOT_ENOUGH_INFO，计为失分。单个片段不一定足以支持参考裁决，禁止把缺少证据等同于反驳。
5. 分组只用于评分。不同组不能混成一个“总准确率”。不要依据分组修改推理。

liar 　 380 条，LIAR-PLUS v1 的原始验证与测试分区，各类 190 条。
av_risk 180 条，AVeriTeC 新的反例。只评估假新闻判真、假新闻未被判假这两种漏检。
quantemp　200 条，QuanTemp 的数字和时间题。各类 100 条，含重新排序的检索片段。

完整筛选、数据版本与局限见 DATA.md 和 sources.json。仅供本地研究。
"""


def build():
    require((BASE/'final/comparison.json').exists(), 'Release only after the one-shot comparison')
    rows = inputs('independent')
    meta = check_cohort()['stages']['independent']
    keys = key_for('independent',rows)
    require(len(rows)==len(keys)==760,'Wrong independent panel')
    out = BASE/'delivery'
    out.mkdir(exist_ok=True,parents=True)
    blob = {
        'README.txt':b'\xef\xbb\xbf'+(HELP+'\n'+NOTICE[NOTICE.index('资料来源与处理'):]).encode('utf8'),
        'test.inputs.json':(DATA/'independent.inputs.json').read_bytes(),
        'scoring/reference.json':(DATA/'independent.answers.json').read_bytes(),
        'DATA.md':(ROOT/'reports/direct_20261214/DATA.md').read_bytes(),
        'sources.json':(ROOT/'direct_study/sources.json').read_bytes(),
        'manifest.json':(json.dumps(meta,indent=2,ensure_ascii=False)+'\n').encode('utf8')}
    archive = out/'MiniFact_independent_760.zip'
    if not archive.exists():
        with ZipFile(archive,'x') as z:
            for name,data in blob.items():
                info = ZipInfo(name, date_time=(2026,12,14,0,0,0))
                info.compress_type = ZIP_DEFLATED
                z.writestr(info,data)
    with ZipFile(archive) as z:
        require(z.testzip() is None and set(z.namelist())==set(blob) and
                all(z.read(k)==v for k,v in blob.items()),'Wrong delivery contents')
        require(object_sha(json.loads(z.read('test.inputs.json')))==meta['inputs'] and
                object_sha(json.loads(z.read('scoring/reference.json')))==meta['answers'],'Dataset checksum')
    print(archive.name,archive.stat().st_size,sha(archive))


if __name__=='__main__':
    build()
