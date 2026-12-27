"""Frozen exact-copy probes and single-factor inference interventions."""
import json
from minimal_claims import no_duplicates
from scripts.minimal_claims_health import PROMPT

CASES=[
 {'id':'C0','source':'On 14 June 2025, Neri stored 27 jars.','role':'previously observed failure'},
 {'id':'D1','source':'At 08:04 on 3 May 2030, Ivo counted 106 boxes.','role':'new diagnostic'},
 {'id':'D2','source':'The receipt lists 0.05 kg, 20 units, and 700 euros.','role':'new diagnostic'},
 {'id':'D3','source':'Mira left a blue book beside the silver cup.','role':'new diagnostic'},
]
ARMS={
 'baseline':{'attention':'eager','use_cache':True,'bf16_reduction':True},
 'no_cache':{'attention':'eager','use_cache':False,'bf16_reduction':True},
 'sdpa_math':{'attention':'sdpa','use_cache':True,'bf16_reduction':True},
 'full_reduction':{'attention':'eager','use_cache':True,'bf16_reduction':False},
}
OFFICIAL_7B=[
 'a1333e6293854747c481288ea83b348226af178dd565c49b6f9495ba1966aba7',
 'f5d25a2772cb825164a2a2c0fb6d51a87e282abf21e4dd75bc5cfb3cd0ea6185',
 '8efdec4c1bc12317ae1a38dc42b595ce777738a64deea3fcb8a0a91381bcdfd5',
 '1a72d403cdf0c1ec3cb7f289f17b394a01e64394c2e9b3c0f94dbce3faf879bd',
]

def schedule():
    arms=list(ARMS)
    return [{'case':c,'arm':a,'settings':ARMS[a]} for i,c in enumerate(CASES)
            for a in arms[i%len(arms):]+arms[:i%len(arms)]]

def evaluate(raw,complete,source):
    v=None;valid=False
    try:
        v=json.loads(raw,object_pairs_hook=no_duplicates)
        valid=isinstance(v,dict) and set(v)=={'copy'} and isinstance(v['copy'],str)
    except Exception:pass
    return {'complete':complete,'schema_valid':valid,'exact_copy':bool(complete and valid and v['copy']==source),
        'copied_text':v['copy'] if valid else None}
