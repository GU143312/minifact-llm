"""Minimise personal details shown by local readers. Never alter inputs or Unicode offsets."""
import re

# Text is from public webpages. These patterns catch contact details in unrelated
# menus and notices too. There is no guarantee that every identifier is found.
PATTERNS=(
    r'\d{14,}[Xx]?',
    r'(?:\+?86[\s-]*)?1[3-9][\s-]*\d(?:[\s-]*\d){8}',
    r'0\d{2,3}[\s—－()（）\-]{0,4}\d{7,8}',
    r'[0-9A-Za-z._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',
    r'(?:身份证(?:号码?|编码)?|公民身份号码|居民身份号码|证件号码|银行卡号|微信号|QQ号码?|'
    r'手机号(?:码)?|报警电话|联系(?:电话|方式|手机|民警)|举报电话|热线电话|传真|座机|电话)'
    r'[为是：:\s（）()\-]*[\dXxA-Za-z+*（）()_－—\-、\t ]{5,}',
    r'(?:户籍(?:所在)?(?:地址|地)?|家庭地址|现住址?|家庭住址|户口所在地|身份证住址|居住地址|'
    r'居住地|住址|家住|联系地址|住在)[是为在：:\s]*[^，。；！？,;、\n]{4,65}',
    r'[\u3400-\u9fffA-Za-z0-9]{1,16}(?:镇|乡|街道|社区|小区)[\u3400-\u9fff0-9A-Za-z\-]{1,24}'
    r'(?:村\d+组|\d+单元|\d+栋|\d+室|\d+号楼)',
)
PRIVATE=re.compile('|'.join('(?:'+p+')' for p in PATTERNS),re.I)


def hide(t):
    return PRIVATE.sub(lambda m:'＊'*len(m[0]),t)


def mask_parts(parts):
    # A long identifier or email can be split precisely at a snippet boundary.
    # Use both views to avoid recovering either part in the assembled display.
    s=''.join(parts)
    masked=list(hide(s))
    out=[]
    p=0
    for part in parts:
        text=''.join('＊' if a=='＊' else b for a,b in zip(masked[p:p+len(part)],hide(part),strict=True))
        out.append(text)
        p+=len(part)
    return out


def mask_item(item):
    result={**item}
    if 'text' in item:
        result['text']=hide(item['text'])
    pages={}
    for view,rows in item['pages'].items():
        texts=mask_parts([row['text'] for row in rows])
        pages[view]=[{**p,'text':s} for p,s in zip(rows,texts,strict=True)]
    result['pages']=pages
    if 'audit' in item:
        result['audit']={}
        for view,x in item['audit'].items():
            # Offsets alone suffice to highlight the already present material.
            result['audit'][view]={**x,'reason':hide(x['reason']),
                'citations':[dict(section=a['section'],start=a['start'],end=a['end']) for a in x['citations']]}
        result['facts']=[hide(s) for s in item['facts']]
        result['subject']=hide(item['subject'])
        result['automatic']=[{**r,'quote':hide(r['quote']),'text':hide(r['text'])} for r in item['automatic']]
        result['meaning']={**item['meaning'],'reason':hide(item['meaning']['reason'])}
    return result
