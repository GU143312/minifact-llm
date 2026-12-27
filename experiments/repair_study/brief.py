"""Render the two-page, aggregate-only research brief. Optional Windows dependency.

Run with Python, ReportLab 4.4.9 and pypdf 6.10.0. Reads the anonymous JSON
summaries, never the local corpus or annotations. The report contains no scripts.
"""
from argparse import ArgumentParser
from io import BytesIO
import json
from pathlib import Path
import os


ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'reports'/'repair_20261223'
W=595.27559055
H=841.88976378
M=36
RIGHT=W-M
WIDTH=RIGHT-M
DARK='#113E3D'
INK='#172F34'
SLATE='#476065'
MUTED='#53686B'
RULE='#D2DDDA'
SOFT='#EDF3F0'
TINT='#E0F2EA'
GREEN='#026855'
RUST='#9F3B1C'
CLAY='#B64A27'
AMBER='#FBEEE4'


def read(name):
    return json.loads((DATA/(name+'.json')).read_text('utf8'))


def require(ok,message):
    if not ok:
        raise ValueError('Brief: '+message)


class Sheet:
    def __init__(self):
        from reportlab.pdfgen.canvas import Canvas
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.lib.colors import HexColor
        self.buffer=BytesIO()
        self.color=HexColor
        self.families={}
        self.length=pdfmetrics.stringWidth
        for tag,f in [('R','msyh.ttc'),('B','msyhbd.ttc'),('V','segoeui.ttf'),('N','segoeuib.ttf')]:
            face=TTFont(tag,str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/f),subfontIndex=0)
            self.families[tag]=face.face.charWidths
            pdfmetrics.registerFont(face)
        # Fixed at first rendering (UTC). Do not use ReportLab's default year 2000.
        previous=os.environ.get('SOURCE_DATE_EPOCH')
        try:
            os.environ['SOURCE_DATE_EPOCH']='1798108001'
            self.c=Canvas(self.buffer,pagesize=(W,H),invariant=True,pageCompression=1)
        finally:
            if previous is None:
                del os.environ['SOURCE_DATE_EPOCH']
            else:
                os.environ['SOURCE_DATE_EPOCH']=previous
        self.c.setTitle('MiniFact | 关键证据与漏检风险')
        self.c.setAuthor('MiniFact')
        self.c.setSubject('两批中文事实核查实验')
        self.c.setCreator('MiniFact research brief')
        self.c.setProducer('MiniFact')
        self.c.setViewerPreference('DisplayDocTitle','true')

    def box(self,x,y,w,h,fill,r=0):
        c=self.c
        require(0<=x<=x+w<=W+.1 and 0<=y<=y+h<=H+.1,'Rectangle outside page')
        c.setFillColor(self.color(fill))
        c.roundRect(x,H-y-h,w,h,r,stroke=0,fill=1)

    def line(self,x,y,x1,y1,color=RULE,width=.65):
        c=self.c
        c.setStrokeColor(self.color(color))
        c.setLineWidth(width)
        c.line(x,H-y,x1,H-y1)

    def dot(self,x,y,r,color):
        self.c.setFillColor(self.color(color))
        self.c.circle(x,H-y,r,stroke=0,fill=1)

    def text(self,x,y,s,size=10,font='R',color=INK,align='l',available=None):
        s=str(s)
        bad=[t for t in s if ord(t) not in self.families[font]]
        require(not bad,'Missing glyph '+str(bad))
        length=self.length(s,font,size)
        left=x-(length if align=='r' else length/2 if align=='c' else 0)
        require(0<=left and left+length<=W and 0<=y<=H and
                (available is None or length<=available+.01),
                'Line is too long '+repr(s)+' '+str(round(length,2))+'/'+str(available))
        c=self.c
        c.setFillColor(self.color(color))
        c.setFont(font,size)
        c.drawString(left,H-y,s)
        return length

    def rule(self,y):
        self.line(M,y,RIGHT,y)

    def head(self,n,section,title,sub):
        name='p'+str(n)
        self.c.bookmarkPage(name)
        self.c.addOutlineEntry(title,name)
        self.box(0,0,W,6,DARK)
        self.box(M,30,8,8,GREEN)
        self.box(M+4,26,8,8,'#85B799')
        self.text(M+19,38,'MiniFact',14,'N',DARK)
        self.line(124,27,124,39,'#9AB7B1')
        self.text(135,37.6,section,9,'B',GREEN)
        self.text(RIGHT,37.6,'2026.12.24    /    中文新闻核查研究',9,'R',SLATE,'r')
        self.text(M,81,title,22,'B',INK,available=WIDTH)
        self.text(M,106,sub,10.4,'R',SLATE,available=WIDTH)

    def section(self,y,number,label):
        self.text(M,y,number,11.4,'N',GREEN)
        self.text(M+24,y,label,13,'B',DARK)
        self.rule(y+9)

    def footer(self,i,note):
        self.rule(793)
        self.text(M,812,note,8.05,'R',MUTED,available=439)
        self.text(RIGHT,812,f'{i}   /   2',9.4,'N',DARK,'r')
        self.c.showPage()

    def finish(self):
        self.c.save()
        return self.buffer.getvalue()


BATCHES=(('late','较晚组'),('early','较早组'))
X='aligned.X'
Y='joint.Y'


def main_results(s,news):
    s.head(1,'01   判决与风险','准确率提高了，漏检风险仍未过线',
           '两批各 720 条新主张。主组 200 真、200 假，另有 200 条反例和 120 条原生证据不足。')
    s.box(M,125,WIDTH,127,SOFT,7)
    s.line(297.5,140,297.5,238,'#BFCECA',.8)
    for i,(g,title) in enumerate(BATCHES):
        x=M+17+261*i
        a,b=news[g]['all'][X],news[g]['all'][Y]
        delta=(b['correct']-a['correct'])/4
        lo,hi=news[g]['prior']['delta']['pairs']
        s.text(x,148,title+'  ·  本轮 Y',10.5,'B',SLATE)
        s.text(x+225,148,f"{b['correct']} / 400",10.8,'N',SLATE,'r')
        s.text(x,184,f"{b['correct']/4:.2f}%",25,'N',DARK)
        s.text(x+126,182,f'提高 {delta:.2f} 个百分点',10.5,'B',GREEN)
        s.text(x,206,f"原方案 X 为 {a['correct']/4:.2f}%。真例多对 {b['true_correct']-a['true_correct']} 条，反例"
               +('多' if b['false_correct']>a['false_correct'] else '少')+
               f"对 {abs(b['false_correct']-a['false_correct'])} 条。",9.15,'R',INK,available=231)
        s.text(x,232,f'整对重抽 95% 增量区间为 {100*lo:+.2f} 至 {100*hi:+.2f} 个百分点。',8.45,'R',SLATE,available=232)
    s.section(282,'01','明确支持了多少反例？总共有多少没能检出？')
    s.text(M,314,'以题库标签为准。假判真指明确支持了反例，未检出还包括回答不足或无效的反例。两项不能相加。',9.65,'R',SLATE)
    s.text(M,332,'每行分母均为 200 条反例。差值为本轮 Y 减原方案 X，负值表示风险下降。',9.65,'R',SLATE)
    # The whisker reaches the prespecified one-sided upper bound. It is not a two-sided interval.
    chart=lambda p:304+20*p
    s.text(M,358,'时期',8.8,'B',SLATE)
    s.text(85,358,'错误指标',8.8,'B',SLATE)
    s.text(179,358,'X',9,'N',SLATE,'r')
    s.text(208,358,'Y',9,'N',SLATE,'r')
    for k in (-3,0,3,6):
        s.text(chart(k),358,str(k),8.4,'N',MUTED,'c')
    s.text(498,358,'差值',8.8,'B',SLATE,'r')
    s.text(RIGHT-3,358,'风险上界',8.8,'B',SLATE,'r')
    s.rule(366)
    for k in (-3,0,3,6):
        s.line(chart(k),367,chart(k),566,'#829B95' if not k else '#DFE6E4',.9 if not k else .55)
    labels={'strict':'主组假判真','missed':'主组未检出','extra_strict':'额外假判真','extra_missed':'额外未检出'}
    for i,(g,title) in enumerate(BATCHES):
        risk=news[g]['prior']['risks']
        top=383+101*i
        s.text(M,top,title,9.2,'B',INK)
        for j,(key,label) in enumerate(labels.items()):
            v=risk[key]
            y=top+24*j
            a,b=v['change']*100,v['limit']*100
            require(v['n']==200 and -3<=a<=b<=7.5,'Risk range')
            color=CLAY if a>0 else GREEN
            s.text(85,y,label,9.5,'R',INK)
            s.text(179,y,v['before'],10,'V',SLATE,'r')
            s.text(208,y,v['after'],10,'N',INK,'r')
            s.line(chart(a),y-3.2,chart(b),y-3.2,'#9FABA9',1.4)
            s.line(chart(b),y-7.5,chart(b),y+1.1,RUST,1.45)
            s.dot(chart(a),y-3.2,3.4,color)
            s.text(498,y,f'{a:+.2f}',10,'N',color,'r')
            s.text(RIGHT-3,y,f'{b:+.2f}',10,'N',RUST,'r')
        s.rule(top+82)
    s.dot(40,588,3.4,GREEN)
    s.text(49,591,'观察差值下降',8.6,'R',SLATE)
    s.dot(127,588,3.4,CLAY)
    s.text(136,591,'观察差值上升',8.6,'R',SLATE)
    s.line(216,584,216,592,RUST,1.5)
    s.text(225,591,'保守单侧 95% 上界',8.6,'R',SLATE)
    s.text(RIGHT,591,'单位为百分点',8.6,'R',SLATE,'r')
    s.box(M,610,WIDTH,92,AMBER,6)
    s.text(M+15,634,'判断标准要求每项上界都不高于零。八项都没有满足。',11.9,'B',RUST)
    s.text(M+15,657,'较晚组主组虽然少漏了 2 条，明确支持反例的错误却新增 6 条、消除 3 条。较早组四项计数都上升。',9.65,'R',INK,available=WIDTH-30)
    s.text(M+15,677,'目前不能排除风险增加，也没有足够证据断言总体风险已经上升。维持现用配置。',9.65,'R',INK)
    s.text(M,729,'对照条件',10,'B',DARK)
    s.text(M+58,729,'X 使用 4B 与原材料，Y 增加补查材料和 9B 读数。仅用旧题训练外部分类器。',9.45,'R',INK)
    s.text(M+58,748,'原生不足单列，Y 只保留了 16/120 和 8/120。较晚组真判假还比原 3B 词项基线多 1 条。',9.45,'R',INK)
    s.text(M+58,767,'2022 年 6 月 1 日起为较晚组，此前为较早组。主组按同年、同领域配对，判不足也计错。',9.45,'R',SLATE)
    s.footer(1,'来源  TrendFact 中文短主张，MiniFact 双时段同题实验。计算细节见 REPORT.md 与 CHECKS.md。')


def evidence(s,news,gaps,numbers,signal,swaps):
    s.head(2,'02   关键证据','找到指定网页后，还有两步需要核实',
           '第一步看材料能否决定整句，第二步看模型会不会随证据改变判断。两项都与题库答对数分开统计。')
    s.section(143,'01','多找到一百多篇指定报道，有多少能决定原句真假？')
    s.text(M,175,'每组 400 条。浅色为原材料 A，深色为加入补查并去重后的 J。每组横条按 400 条满宽绘制。',9.65,'R',SLATE)
    for i,(g,title) in enumerate(BATCHES):
        x=149+211*i
        hit=news[g]['retrieval']['balanced']['hit']
        s.text(x,202,title,10.25,'B',DARK)
        targets=[(hit['A']['document'],hit['J']['document']),
                 tuple(gaps[g]['evidence_'+k]['current']['correct'] for k in 'AJ')]
        for j,(a,b) in enumerate(targets):
            y=222+j*54
            s.box(x,y-7,131,7,SOFT,1)
            s.box(x,y-7,131*a/400,7,'#88B8A8',1)
            s.box(x,y+6,131,7,SOFT,1)
            s.box(x,y+6,131*b/400,7,GREEN,1)
            s.text(x+157,y,a,9,'V',SLATE,'r')
            s.text(x+157,y+13,b,9,'N',GREEN,'r')
            s.text(x+193,y+7,f'+{b-a}',10,'N',GREEN,'r')
    for j,label in enumerate(['找到指定网页','读出同向依据']):
        s.text(M,229+54*j,label,10.25,'B',INK)
    s.rule(309)
    s.text(M,331,'同向依据要求实际材料能支持题库真例，或给出一处足以排除反例的冲突。假定总能选对证据，',9.7,'R',INK)
    s.text(M,349,'即使在 J 和指定正文间逐题择优，仍只能为 142、141 条反例读出反证，距每批 170 条还差 28、29 条。',9.7,'R',INK,available=WIDTH)
    s.text(M,367,'首次合读时，Y 答对的题里还有 85、76 条没有读出与标签同向的依据。',9.7,'R',INK)
    s.section(405,'02','完整资料能答对，缺少关键行却仍下结论')
    s.text(M,437,'另用 19 份中文月报的 114 个原始片段做受控试验。每次只改一项，同一片段的变化不当作独立新闻。',9.65,'R',SLATE,available=WIDTH)
    treatment=numbers['table']['methods']['Y']['conditions']
    v=signal['numeric']['verdicts']['Y']
    cases=[('数字不变，换成错误单位','应反驳',treatment['unit']['correct'],114,GREEN),
           ('保持金额相等、正确换算','应支持',treatment['convert']['correct'],114,RUST),
           ('原文与改数句，完整记录','两句都答对',v['full'],114,GREEN),
           ('在答对两句的组中撤行','两句都应停判',v['both'],v['full'],RUST)]
    for i,(label,action,m,n,color) in enumerate(cases):
        y=467+28*i
        s.text(M,y,label,9.75,'R',INK)
        s.text(189,y,action,9.35,'R',SLATE)
        s.box(280,y-8,204,8,SOFT,1)
        s.box(280,y-8,204*m/n,8,color,.6)
        s.text(RIGHT-5,y,f'{m} / {n}',10.75,'N',color,'r')
    s.rule(565)
    flip=[swaps['summary'][axis]['full']['methods']['Y']['all'] for axis in ('year','period','entity')]
    s.text(M,587,'在另外的模拟表里，两个数字都出现，只交换它们对应的年份、期间或指标。要求两句话在交换前后',9.55,'R',INK)
    s.text(M,605,f'四次全答对，Y 分别做对 {flip[0]}、{flip[1]}、{flip[2]} 组。完整输入上的高分没有延伸到撤行后的判断。',9.55,'R',INK)
    s.box(M,628,WIDTH,91,TINT,6)
    s.text(M+15,652,'后续验证要同时问两件事',12,'B',DARK)
    s.text(M+15,676,'反驳一条新闻时，能否引用同一事件、同一时期、同一统计口径下不能同时成立的事实？',9.8,'R',INK)
    s.text(M+15,697,'撤去这项依据后，能否及时承认证据不足，同时继续检出有充分反证的其他假新闻？',9.8,'R',INK)
    s.text(M,746,'边界',9.6,'B',DARK)
    s.text(M+37,746,'核读意见来自同一 Agent 的多次阅读，尚缺独立人工复核。核读只评价可见文字。',9.4,'R',INK)
    s.text(M+37,765,'月报试验限于固定格式，模拟数值不代表真实统计，不计入新闻准确率。',9.4,'R',SLATE)
    s.footer(2,'来源  MiniFact 核读与干预实验，国家统计局社会消费品零售总额月报。见 BASIS.md 与 NUMBERS.md。')


def prepare():
    news=read('news')
    gaps=read('gaps')
    table=read('numbers')
    signals=read('focus')
    swaps=read('swap')
    ref=read('reference')
    for (g,_),expected in zip(BATCHES,[(346,16,142,85),(332,8,141,76)],strict=True):
        r=news[g]
        yh=r['all'][Y]
        require(all(r['prior']['risks'][k]['limit']>0 for k in ('strict','missed','extra_strict','extra_missed')),
                'Risk conclusion')
        supported=gaps[g]['evidence_J']['current']['correct']-(gaps[g]['readable']['best']['correct']-yh['correct'])
        require((yh['correct'],yh['unknown_kept'],ref[g]['ceiling']['answer']['negative'],
                 yh['correct']-supported)==expected,'Data changed')
    require(news['late']['prior']['risks']['strict']['added']==6 and
            news['late']['prior']['risks']['strict']['removed']==3 and
            news['late']['primary']['excess']['fp']==1,'Risk details changed')
    pdf=Sheet()
    main_results(pdf,news)
    evidence(pdf,news,gaps,table,signals,swaps)
    return pdf.finish()


def inspect(raw):
    from pypdf import PdfReader
    r=PdfReader(BytesIO(raw))
    require(len(r.pages)==2,'Page count')
    for page,needles in zip(r.pages,[
           ['准确率提高了','86.50%','83.00%','原方案','+6.10','+6.91','维持现用配置'],
           ['指定网页','28、29','同向依据','19 / 114','1 / 107','独立人工复核']],strict=True):
        text=page.extract_text()
        require(all(w in text for w in needles) and '\ufffd' not in text,'Missing visible text')
        require(not page.get('/Annots'),'Unexpected annotations')
    require(not r.attachments and not r.root_object.get('/OpenAction'),'Unexpected attachments or actions')


def render(path,create):
    require(path.suffix.lower()=='.pdf','Expected a PDF path')
    raw=prepare()
    inspect(raw)
    if create and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as f:
            f.write(raw)
    require(path.read_bytes()==raw,'File differs; choose a new path for a different font or library version')
    print('Two-page summary verified',len(raw),'bytes')


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('action',choices=('create','verify'))
    p.add_argument('path',type=Path)
    args=p.parse_args()
    render(args.path,args.action=='create')
