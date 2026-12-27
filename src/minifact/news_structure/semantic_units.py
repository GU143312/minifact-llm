"""Analysis-only semantic grouping, never imported by the predictor.

A date, location or purpose is not a new independent event just because it is
stored as another typed constraint. These grouping choices need human review.
"""
DEVELOPMENT_GROUPS={
    'MFN-2432':[
        {'name':'DA official opposition status','core_any':[0],'rows':[0],'modifier_rows':[]},
        {'name':'manifesto launch with date and place','core_any':[1,2],'rows':[1,2],'modifier_rows':[1,2]}],
    'MFN-0194':[
        {'name':'new daily allowance amount with year/place','core_any':[0],'rows':[0,1],'modifier_rows':[1]}],
    'MFN-2804':[
        {'name':'irregular-expenditure change across two financial years','core_any':[0,1,2],'rows':[0,1,2],'modifier_rows':[0,1,2]}],
    'EB12':[
        {'name':'seating rearrangement with stated purpose','core_any':[0],'rows':[0,1],'modifier_rows':[1]}],
}


def groups(reference):
    if 'claim_fact_groups' in reference:return reference['claim_fact_groups']
    if reference['id'] in DEVELOPMENT_GROUPS:return DEVELOPMENT_GROUPS[reference['id']]
    return [{'name':f['subject']+' / '+f['attribute'],'core_any':[i],'rows':[i],'modifier_rows':[]}
            for i,f in enumerate(reference['structure']['claim'])]
