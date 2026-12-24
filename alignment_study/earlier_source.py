"""Decode 2024 HTML table headers and reconstruct editorial variants for the independent audit."""
from . import bulletin_source as s, bulletin_audit as audit, earlier_plan as plan
from .shared import OUT, require, read, object_sha, sha

INDEX = OUT/'earlier.json'
CHAIN = '732bc91801e7a4b68db845cd5d154ff76bdd74c43ae52592656a1aa4b67d560e'


def releases():
    chain = read(INDEX)['source'] if INDEX.is_file() else plan.catalog()
    require(object_sha(chain)==CHAIN, 'Different early archive')
    return {r['published']:(r['reference'],r) for r in chain}


def table(raw, period):
    # Normalize header strings only. Check every numeric cell against the unmodified DOM.
    canonical = raw.replace('(%), by gender','(%), by sex').replace('>June<','>Jun<')
    data, lineage = s.table(canonical,period)
    parser = audit.Tables()
    parser.feed(raw)
    parser.close()
    for row in lineage:
        found = parser.tables[row['table']-1][row['row']-1]
        require(found[0]==row['area'] and found[row['column']-1]==row['printed'],
                'Earlier cell pointer did not replay')
    return data, lineage


def match(text, t, j, data):
    # Only the audit can expand these phrases. Inference always sees the unaltered release.
    copy = text.replace(' in previous month',' in the previous month')
    if j in (0,1):
        copy = copy.replace(' and compared with ',' and with ').replace(' and to ', ' and with ')
    if j==9 and ' in the EU, both stable' in copy:
        both = ' and the unemployment rate for '
        require(copy.count(' in the EU')==1 and copy.count(both)==1 and
                all(copy.count('unemployment rate for '+who+' was')==1 for who in ('women','men')),
                'Unexpected shared location')
        copy = copy.replace(' in the EU, both stable',', both stable').replace(both,' in the EU'+both)
    return s.audit(copy,t,j,data)=='matched'


def load():
    sources = plan.catalog()
    require(object_sha(sources)==CHAIN, 'Archive changed')
    for meta in sources:
        file = plan.RAW_DIR/(meta['key']+'.html')
        require(sha(file)==meta['raw'], 'Changed HTML edition')
        t = meta['reference']
        raw = file.read_text(encoding='utf8')
        data, lineage = table(raw,t)
        text = s.passages(raw)
        require(len(text)==11 and len(lineage)==36 and s.calendar_name(t) in text[0],
                'Wrong reference period or count')
        for j,x in enumerate(text):
            require(match(x,t,j,data), 'Cannot reconstruct an original from its own table')
        yield meta, text, data
