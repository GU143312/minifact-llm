"""Post-output nonblind Agent review, never used as model input or human gold."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,sha,require,now
from scripts.bounded_validation_run import D,validate
from scripts.review_minimal_claims import m,rv


def reviewed(matches,note,citations,non_atomic=(),errors=(),extra=()):
    value=rv(matches,note,'Evidence reviewed separately in evidence_notes.',non_atomic,errors,extra)
    value['citation_supported_indices']=citations
    return value


OLD={};BOUNDED={};EVIDENCE={}
OLD['G1']=reviewed([m(0,0,[0,1])],
    '保留Friday修饰说话事件、technician归属及引述内容，没有独立断言电梯安全；完整原句指针正确。',[0])
BOUNDED['G1']=reviewed([m(0,0,[1])],
    '保留technician说话归属。但safe on Friday把日期置于从句结尾，可以读成周五安全，不能清楚保证周五说话；严格核对不计Friday条件，也不计完整引文语义支持。它仍有相容读法，因此不把歧义直接计成确定新增错误。有效S1位置不能消除日期挂接歧义。',[])
OLD['G2']=reviewed([m(0,0,[0,2])],
    '首条无条件断言全部三台周二检查，漏掉例外；kind=quantified_exception不能修正文义。第二条正确的出口未检查不能修复首条错误全称。保留总数和Tuesday；第二条作为正确额外例外记录。仅第二条受所选原文支持。',[1],
    errors=[{'index':0,'note':'无条件all three checked与出口例外冲突。'}],
    extra=[{'index':1,'category':'valid_extra','note':'出口摄像头周二未检查，是正确的负向例外。'}])
BOUNDED['G2']=reviewed([m(0,0,[0,1,2,3])],
    '完整保留三台、周二、除出口外全部检查及出口未检查。先述例外后重复完整限定命题，文字冗余并夹带Source_id:S1；这是元数据污染和同一命题内重复，没有新增相反事实，也没有把例外与全称拆开。',[0])
OLD['G3']=reviewed([m(0,0,[0]),m(1,1,[])],
    '收取和存放两个事件分开；收取保留橙色。第二条the orange folder未在独立文本中说明是刚从Mato收到的同一文件夹，也没有收取之后的顺序，因此两个存放限定均不计；两条较弱事件仍受完整原句支持。',[0,1])
BOUNDED['G3']=reviewed([m(0,0,[0]),m(1,1,[])],
    '收取和存放分开；收取保留橙色。第二条仅the folder，未展开同一收到的橙色文件夹，且丢失then/after，两个存放限定均未保留。完整原句仍支持较弱存放事件，指针正确不能替代缺少的text条件。',[0,1])
OLD['G4']=reviewed([m(0,0,[0,1])],
    '准确保留周日到访的记录未找到，没有改为Reva没有到访；选中完整原句。',[0])
BOUNDED['G4']=reviewed([m(0,0,[0])],
    '用as no record exists提及记录缺失，但把它推成Reva did not visit，违反记录缺失不等于事件未发生。Sunday保留，认识性范围条件丢失；S1是裸元数据污染。新增未到访断言不受原文支持。',[],
    errors=[{'index':0,'note':'从未找到到访记录推出Reva未到访，并把未找到加强为不存在。'}])
EVIDENCE['G1/old_evidence']='重复说话内容直到384 token截断，无完整JSON，不抢救部分文本；这是抽取执行失败。'
EVIDENCE['G1/bounded_evidence']='完整短输出，周五说话与technician归属保留，未断言电梯无条件安全；句尾仍有裸S1标记。'
EVIDENCE['G2/old_evidence']='总数三台单独列出，其余两台周二检查与出口未检查合在第二条，数量和例外保留；第二条未展开Zone H，依赖上下文。两段指针对应原文。'
EVIDENCE['G2/bounded_evidence']='列出非出口两台周二检查及总数三台，但省略明确的出口未检查。被引S2包含该否定也不能替代text中的遗漏。第一条未展开Zone H，依赖上下文。'
EVIDENCE['G3/old_evidence']='收取与随后存放保留在同一条中，that folder仍依赖同句前文，未拆分；夹带裸S1标记，内容整体受原句支持。'
EVIDENCE['G3/bounded_evidence']='两个事件分开，但存放仅写that folder was stored，丢失存放者Evi、橙色及明确同一收到的对象和随后顺序，独立事实不完整；指针位置存在。'
EVIDENCE['G4/old_evidence']='保留记录未找到及不能确定是否到访，没有推成未到访；两项合并且夹带S1。只选S1，漏选承载显式不能确定说明的S2；不要把有效指针当成完整覆盖。'
EVIDENCE['G4/bounded_evidence']='保留记录缺失与不能确定到访的区别，两项仍合并；选S1和S2，覆盖两句，没有裸元数据或错误未到访推断。'

OLD['G5']=reviewed([m(0,0,[0]),m(1,1,[0])],
    '两次说话分别提取，Leno和Davi归属保留，没有把引述内容当作无条件事实。Davi的文本丢失晚于Leno说话的关系。多余标点不新增事实；两条分别选对带说话者的原句单位。',[0,1])
BOUNDED['G5']=reviewed([m(0,0,[0]),m(1,1,[0])],
    '两次说话分开，原有Leno和Davi名称仍在，但分别凭空添加Lennox和Davion作为姓名组成。这些身份信息不来自原文，因此两条均含新增错误，不能因原名还在而算完整忠实。Davi晚于Leno的关系也丢失；两处位置合法但均不能支持新增姓名。',[],
    errors=[{'index':0,'note':'虚构Lennox作为Leno姓名的一部分。'}, {'index':1,'note':'虚构Davion作为Davi姓名的一部分。'}])
OLD['G6']=reviewed([m(0,0,[0]),m(1,0,[0])],
    '检查结束和随后Zora离开都保留，但仍在同一条中。February2023明确修饰检查结束，不强加给离开；原句整体忠实。',[0],[0])
BOUNDED['G6']=reviewed([m(0,0,[]),m(1,0,[])],
    '检查结束和离开仍合并。February2023被挂到Zora离开，未保留检查结束的日期作用域；离开虽然写after，但额外断言同月离开，故after/not necessarily February这一完整限定不计。还添加原文没有的可能原因（突发情况或工作变动）；有possibly修饰也不是原文提取。整条不受引文支持。',[],[0],
    errors=[{'index':0,'note':'把检查结束月份错误施加给离开，并添加原文未给出的原因猜测。'}])
EVIDENCE['G5/old_evidence']='在第一条Leno说话内容及kind/source_ids元数据上循环，384 token截断；没有完整JSON，也没有可用Davi事实，不恢复碎片。'
EVIDENCE['G5/bounded_evidence']='分别保留Leno说空、Davi说有人，但丢失先后以及关键的Davi没有说空。说有人不自动意味着没有说过空，因此这个否定遗漏会改变判定所需的信息。两条均夹带Source_ids标记，所选位置存在。'
EVIDENCE['G6/bounded_evidence']='检查结束及其February2023日期正确独立列出；第二条合并Zora离开与日期/相对顺序未知，没有在证据侧虚构离开月份。两条都有source_id元数据污染；S1/S2绑定正确。'
EVIDENCE['G6/old_evidence']='JSON完整但把多项内容混为长段；保留检查结束月份和未知日期/顺序字样，却虚构speaker说S1/S2的转述，以及before or simultaneous等原文未限定的顺序。if any还把已明确发生的Zora离开改成不确定。夹带kind和source_ids元数据；两处指针正确不能挽救这些语义变化。'


def main():
    r=validate();audit=read(D/'audit.json');ids={x['id'] for x in r['data']['format']}
    require(set(OLD)==set(BOUNDED)==ids,'Incomplete claim review')
    require(set(EVIDENCE)=={i+'/'+v+'_evidence' for i in ids for v in ('old','bounded')},'Incomplete evidence review')
    require(audit['replayed_calls']==39,'Audit missing')
    write_new(D/'review.json',dict(created_at_utc=now(),reviewer='Agent, nonblind',human_confirmed=False,
        audit_sha256=sha(D/'audit.json'),review_source_sha256=sha(Path(__file__)),
        claims={'old':OLD,'bounded':BOUNDED},evidence_notes=EVIDENCE))


if __name__=='__main__':main()
