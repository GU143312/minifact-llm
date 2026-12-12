"""Frozen representation and minimal-instruction contrasts for stage 1."""
import copy
import json
import math
import model_format_study as previous
from next_eval.common import require

CONDITIONS=('raw','expanded','structured','minimal')
MINIMAL=(
    'Classify the relationship between the complete statement and the supplied evidence. '
    'Read each answer together with its question. Use only this evidence. '
    'SUPPORTED means the evidence establishes the whole statement. '
    'REFUTED means the evidence establishes a fact incompatible with the statement about the same target. '
    'NOT_ENOUGH_INFO means neither is established. Missing information is not refutation. '
    'Reply with exactly SUPPORTED, REFUTED, or NOT_ENOUGH_INFO and nothing else.'
)


def prompt(condition):
    require(condition in CONDITIONS,'Unknown condition')
    return MINIMAL if condition=='minimal' else previous.system('semantic',0)


def payload(row,condition):
    require(condition in CONDITIONS,'Unknown condition')
    original=copy.deepcopy(row['original'])
    if condition=='expanded':original['evidence'][0]['answer']=row['expanded_answer']
    request=previous.request(original)
    if condition=='structured':
        request['claim_structure']=copy.deepcopy(row['claim_structure'])
        request['evidence_structure']=copy.deepcopy(row['evidence_structure'])
    return request


def parse(generation):return previous.parse(generation,'semantic',0)


def audit_generation(g,tokenizer,row,condition,config,eos_ids):
    messages=[{'role':'system','content':prompt(condition)},
              {'role':'user','content':json.dumps(payload(row,condition),ensure_ascii=False)}]
    require(g['messages']==messages,'Input differs')
    require(g['prompt_input_ids']==tokenizer.apply_chat_template(messages,add_generation_prompt=True,tokenize=True),'Prompt encoding differs')
    ids=g['generated_token_ids'];trace=g['token_trace']
    require(0<len(ids)<=16 and len(ids)==len(trace),'Trace length differs')
    require(g['raw_response']==tokenizer.decode(ids,skip_special_tokens=True),'Decoding differs')
    require(g['ended_with_eos']==bool(ids[-1] in eos_ids),'EOS differs')
    for i,(token,t) in enumerate(zip(ids,trace)):
        require(t['step']==i and t['token_id']==token,'Token trace differs')
        require(math.isfinite(t['raw_logprob']) and t['raw_logprob']<=1e-6,'Nonfinite/positive logprob')
        require(math.isfinite(t['full_vocab_entropy_nats']) and t['full_vocab_entropy_nats']>=-1e-6,'Invalid entropy')
    expected={k:config[k] for k in ('max_new_tokens','do_sample','num_beams','repetition_penalty','temperature','top_p','top_k','use_cache')}
    require(g['generation_params']==expected,'Generation parameters differ')


def metrics(results,refs,condition):
    expected={r['id']:r for r in refs};p=[r for r in results if expected[r['id']]['kind']=='primary']
    a=[r for r in results if expected[r['id']]['kind']=='anchor']
    pred=lambda r:r['calls'][condition]['relation']
    classes={label:{'correct':sum(pred(r)==label for r in p if expected[r['id']]['relation']==label),
                    'total':sum(expected[r['id']]['relation']==label for r in p)}
             for label in ('supports','contradicts','unresolved')}
    return {'by_class':classes,'correct':sum(v['correct'] for v in classes.values()),'total':len(p),
        'valid':sum(pred(r) is not None for r in p),'anchors_correct':sum(pred(r)==expected[r['id']]['relation'] for r in a),
        'anchors_total':len(a),'invalid_all':sum(pred(r) is None for r in results),
        'elapsed_seconds':sum(r['calls'][condition]['elapsed_seconds'] for r in results),
        'generated_tokens':sum(len(r['calls'][condition]['generation']['generated_token_ids']) for r in results)}
