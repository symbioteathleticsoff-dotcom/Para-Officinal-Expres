"""Compare offline alternatives without giving either access to expected outputs."""
from collections import Counter
import json
import re
from time import perf_counter

from catalogue import Search
from candidate_retrieval import Retrieval
from language_qa import score
import order_language as language

from accuracy_recovery_development import OUT, read

REPEAT = re.compile(
    r'(?P<head>.+?)\s+puis\s+encore\s+(?P<count>'+language.NUMBER+
    r')\s+(?:du |de ce )?m[eê]me produit[.!? ]*',re.I
)


def repeat_projection(index, text, rows):
    """Bind an explicit same-product continuation to one preceding mention."""
    match = REPEAT.fullmatch(language.normalize_input(text).strip())
    if not match or '\n' in text or language.pending_reason(text):
        return rows
    if len(rows)!=1 or rows[0]['total'] or rows[0]['pending']:
        return rows
    prior = index.interpret(match['head'])
    increment = language.amount(match['count'])
    if len(prior)!=1 or increment is None or not 1<=increment<=9999:
        return rows
    row = prior[0]
    if row['quantity'] is None or not 1<=row['quantity']+increment<=9999 or (
            row['pending'] or row.get('review_required')):
        return rows
    edit = {'action':'increment','source':text[match.start('count'):],
            'target_id':row['mention_id'],'before':row['quantity'],'after':row['quantity']+increment}
    return [{**row,'original':rows[0]['original'],'quantity':edit['after'],'edits':[edit]}]


def review_retrieval(retrieval, rows):
    output = []
    for row in rows:
        if (row['total'] or row['pending'] or row.get('intention_kind')!='product' or
                len(row['query'].split())<2):
            output.append(row)
            continue
        candidates = retrieval.retrieve(row['query'])['eligible']
        if not candidates:
            output.append(row)
            continue
        output.append({**row,'status':'ambiguous' if len(candidates)>1 else 'candidate',
                       'total':len(candidates),'review_required':True,
                       'items':[retrieval.index.products[item['sku']] for item in candidates[:8]]})
    return output


def main():
    index = Search.load()
    retrieval = Retrieval(index)
    counts = {arm:Counter() for arm in ('v1','scoped_repeat','typed_review_retrieval')}
    with (OUT/'development-alternatives.jsonl').open('w') as output:
        for case in read(OUT/'development-v1.jsonl'):
            rows = case['observation']['payload']['lines']
            comparisons = {}
            for arm,call in [('v1',lambda:rows),('scoped_repeat',lambda:repeat_projection(index,case['input'],rows)),
                             ('typed_review_retrieval',lambda:review_retrieval(retrieval,rows))]:
                start = perf_counter()
                projected = call()
                ms = (perf_counter()-start)*1000
                result = score(case,{'payload':{'lines':projected}})
                counts[arm].update({'strict_pass':result['grade']=='PASS',
                    'expected_candidates':result['identified_skus'],
                    'sku_quantity':result['correct_quantities'],
                    'gains':case['grade']!='PASS' and result['grade']=='PASS',
                    'regressions':case['grade']=='PASS' and result['grade']!='PASS',
                    'changed_projections':projected!=rows,'changed_selections':case['selected']!=result['selected'],
                    'unexpected_automatic':result['unexpected_selected_on_plain_cases'] or 0})
                comparisons[arm] = {'grade':result['grade'],'selected':result['selected'],
                                    'candidate_recall':result['identified_skus'],'incremental_ms':ms}
            print(json.dumps({'id':case['id'],'arms':comparisons}),file=output)
    retrieval.close()
    print(json.dumps(counts,indent=2))


if __name__=='__main__':
    main()
