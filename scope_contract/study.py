"""Prespecified arms, information boundaries and claim scoring."""
from copy import deepcopy
import minimal_claims as baseline
import math_task_comparison as previous
from grounded_validation import acceptance as direct
from next_eval.common import require
from scope_contract import interface as api

RELATION_ARMS = ('baseline', 'guided', 'guided_units', 'dual')


def specifications(regression, fresh):
    specs = []
    def add(identity, arm, cohort, system, request, cap, schema=None):
        specs.append(dict(id=identity, arm=arm, cohort=cohort, system=system, request=request, cap=cap, schema=schema))
    for health in previous.HEALTH[:2]:
        add(health['id'], 'copy', 'health', previous.HEALTH_PROMPT, {'source': health['source']}, 96)
    seen = set()
    for cohort, rows in [('regression', regression), ('fresh', fresh)]:
        for index, row in enumerate(rows):
            identity = row.get('group', row['id'])
            variants = ['candidate'] if cohort == 'regression' else ['baseline', 'candidate']
            # Alternate arm order on fresh cases; no inference output influences it.
            if index % 2: variants.reverse()
            for side in ('claim', 'evidence'):
                if side == 'claim' and identity in seen: continue
                for variant in variants:
                    request = baseline.request(row, side) if variant == 'baseline' else api.extraction_request(row, side)
                    schema = baseline.SCHEMA if variant == 'baseline' else api.extraction_schema(request)
                    add(identity if side == 'claim' else row['id'], variant + '_' + side, cohort,
                        baseline.PROMPT if variant == 'baseline' else api.EXTRACT, request, 384, schema)
            seen.add(identity)
            arms = list(RELATION_ARMS if cohort == 'fresh' else RELATION_ARMS[1:])
            arms = arms[index % len(arms):] + arms[:index % len(arms)]
            for arm in arms:
                request = direct.payload(row, 'minimal-0') if arm in ('baseline', 'guided') else api.relation_request(row)
                system = direct.prompt('minimal-0') if arm == 'baseline' else api.DUAL if arm == 'dual' else api.GUIDED
                add(row['id'], arm, cohort, system, request, 256 if arm == 'dual' else 16,
                    api.relation_schema(request) if arm == 'dual' else None)
    health = previous.HEALTH[-1]
    add(health['id'], 'copy', 'health', previous.HEALTH_PROMPT, {'source': health['source']}, 96)
    return specs


def output(spec, generation, rows):
    import runtime_integrity
    if spec['arm'] == 'copy':
        return runtime_integrity.evaluate(generation['raw_response'], generation['ended_with_eos'], spec['request']['source'])
    row = next(x for x in rows if x['id'] == spec['id'] or x.get('group') == spec['id'])
    if spec['arm'].endswith(('_claim', '_evidence')):
        variant, side = spec['arm'].split('_', 1)
        return baseline.parse(generation, row, side) if variant == 'baseline' else api.parse_extraction(generation, row, side)
    if spec['arm'] == 'dual': return api.parse_relation(generation, row)
    return {'label': direct.parse(generation) or 'execution_failure'}


def score_claim(row, claim, evidence, relation, review):
    t = previous.score_case(row, {'claim': claim, 'evidence': evidence, 'direct': relation}, review)
    ok = review['citation_supported_indices']; indices = set(range(len(claim['output']['facts'])))
    require(len(ok) == len(set(ok)) and set(ok) <= indices, 'Citation review indices')
    t['citation_supported_claims'] = len(ok)
    t['explicit_pointer_claims'] = 0
    for fact in claim['output']['facts']:
        if 'selected_spans' not in fact: continue
        lookup = {x['id']: x for x in api.units(row['text'])}
        require(fact['selected_spans'] == sorted([lookup[x] for x in fact['source_ids']], key=lambda u: u['start_idx']), 'Pointer binding')
        for u in fact['selected_spans']: require(row['text'][u['start_idx']:u['end_idx']] == u['text'], 'Pointer slice')
        t['explicit_pointer_claims'] += 1
    return t
