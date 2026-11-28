"""Paired, offline replay. Answers are passed to scorers only after routing."""
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from catalogue import Search, normalize
from candidate_retrieval import attributes, catalogue_facts, validate
from customer_accuracy import FIXTURE, active, evaluate
from dual_language import align_by_query, compare, eligible, sku
from language_qa import read, score
from engine_v2_eval import OLDER

OUT = Path('output/engine-v21')
SRC = Path('output/engine-v2')


def signature(rows):
    return sorted((normalize(row['query']),str(row['quantity']),
                   tuple(sorted(item['sku'] for item in row['items'])),str(row['pending']),
                   bool(row.get('review_required'))) for row in rows)


def selection(rows):
    return sorted((sku(row),row['quantity']) for row in rows if eligible(row))


def recovery_signals(text, old, new):
    text = text.lower()
    probes = {
        'darija_or_arabic':r'[\u0600-\u06ff]|\b(?:bghit|3afak|3tini|zid|jouj|tlata|wahed|khlli)\b',
        'correction_or_scope':r'\b(?:annul\w*|7y\w*|finalement|dir|remplace|retire|n9es|pardon|non)\b',
        'context_or_ellipsis':r'\b(?:même|meme|nafs|autres|précédent|mno|ceux|celui|l\x27autre)\b',
        'negation_or_condition':r'\b(?:sans|pas|ni|machi|bla|sauf|ila|sinon|si)\b',
        'shared_quantity':r'\b(?:chaque|chacun|jouj jouj|kola)\b',
        'repeat_or_increment':r'\b(?:encore|zid|ajoute|autres|du même)\b',
    }
    import re
    flags = [key for key,pattern in probes.items() if re.search(pattern,text)]
    if len(active(new)) != len(active(old)):
        flags.append('different_active_mention_count')
    if any(row['total']>1 or row.get('review_required') for row in new):
        flags.append('lattice_ambiguity_or_review_gate')
    if any(row.get('learned_rule') for row in old):
        flags.append('activated_knowledge_evidence')
    if any(row.get('retrieval') for row in [*old,*new]):
        flags.append('catalogue_query_repair_or_recovery')
    if any(normalize(a['query'])!=normalize(b['query'])
           for a,b in zip(active(old),active(new))):
        flags.append('different_description_or_alias')
    return flags or ['unisolated']


def known_cases(label):
    if label=='customer':
        return read(FIXTURE),True
    if label=='transfer':
        return read(Path('tests/fixtures/engine-v2-transfer.jsonl')),True
    if label=='development':
        return read(Path('output/accuracy-recovery/development-v2.jsonl')),False
    cases = read(Path('tests/fixtures/natural-language.jsonl'))
    oracle = {row['id']:row for row in read(OLDER)}
    for case in cases:
        if case['split']=='held_out':
            row = oracle[case['id']]
            case['expected'] = ';'.join([f"SKU {item['sku']}={item['quantity'] if item['quantity'] is not None else '?'}"
                                         for item in row['items']]+[d['source'] for d in row['directives']])
    return [case for case in cases if case['split']=='held_out'],False


def wrongs(metrics):
    return bool(metrics.get('wrong_auto_cases') or metrics.get('unexpected_selected_on_plain_cases'))


def comparison_metrics(case,rows,customer):
    if customer:
        return evaluate(case,rows)[0]
    verdict=score(case,{'payload':{'lines':rows}})
    return {'strict_pass':verdict['grade']=='PASS',
            'candidate_recalled':verdict['identified_skus'],
            'quantity_correct':verdict['correct_quantities'],
            'unexpected_selected_on_plain_cases':verdict['unexpected_selected_on_plain_cases']}


def add_summary(target,metrics,rows):
    target['requests'] += 1
    target['strict'] += metrics['strict_pass']
    target['automatic_rows'] += sum(map(eligible,rows))
    target['active_rows'] += len(active(rows))
    target['cases_wrong_automatic'] += wrongs(metrics)
    target['wrong_auto_sku'] += metrics.get('wrong_auto_sku',0)
    target['wrong_auto_quantity'] += metrics.get('wrong_auto_quantity',0)
    for key in ('candidate_recalled','quantity_correct','clarification_detected','clarification_needed',
                'clarification_unnecessary','ordinary_clear_refs','refs'):
        target[key] += metrics.get(key,0)


def long_diagnosis(case,rows,index,baseline_rows):
    lines = active(rows)
    metrics,aligned = evaluate(case,rows)
    references = []
    _,old_alignment = evaluate(case,baseline_rows)
    old_lines = active(baseline_rows)
    for entry,old_entry in zip(aligned,old_alignment):
        expected = case['expected'][entry['expected']]
        row = lines[entry['row']] if entry['row'] is not None else None
        other = old_lines[old_entry['row']] if old_entry['row'] is not None else None
        flags = []
        candidate = set(expected['skus'])
        displayed = [item['sku'] for item in row['items']] if row else []
        if not row:
            flags.append('missing_intention')
        elif not entry['recall']:
            # Distinguish outside shortlist from absent in the same lookup.
            deeper = index.find(row['query'],limit=80,allow_sku=False)['items']
            rank = next((rank for rank,item in enumerate(deeper,1) if item['sku'] in candidate),None)
            if rank:
                flags.append('candidate_below_display_cutoff')
            else:
                findings = [validate(attributes(row['query']),catalogue_facts(index.products[item]['name']))
                            for item in candidate]
                contradictory = findings and all(any(status=='CONTRADICTION' for _,status in result)
                                                 for result in findings)
                flags.append('source_constraint_conflict' if contradictory else 'candidate_absent')
        if row and entry['recall'] and row['total']>1:
            flags.append('ambiguous_catalogue_result')
            matches = [item['sku'] for item in row['items'] if normalize(item['name'])==normalize(row['query'])]
            if len(matches)==1 and matches[0] in candidate and not index.products[matches[0]].get('duplicate'):
                flags.append('unique_exact_title_in_shortlist')
            else:
                flags.append('no_proven_unique_title')
            title_constraints = tuple(attributes(row['query']))
            if any(item['sku'] not in candidate and any(status=='CONTRADICTION' for _,status in
                    validate(title_constraints,catalogue_facts(item['name']))) for item in row['items']):
                flags.append('conflicting_variant_in_shortlist')
            if displayed[0] not in candidate:
                flags.append('expected_candidate_ranked_lower')
        if row and entry['recall'] and entry['hold'] and not expected['clarify'] and row['total']==1:
            flags.append('singleton_held')
        if not entry['quantity_correct']:
            flags.append('incorrect_quantity_binding')
            if row and row.get('operations'):
                flags.append('correction_scope_or_amount')
            elif other and old_entry['quantity_correct']:
                flags.append('quantity_recoverable_from_v1')
            else:
                flags.append('count_missing_or_local_binding')
            if row and row['original'].lower().startswith(('temnya ','3echra ')):
                flags.append('unrecognized_darija_transliteration')
            if row and row['original'].lower().count(' x ') and row['quantity'] is None:
                flags.append('dimension_or_pack_count_competing')
        if expected['clarify']:
            flags.append('clarification_intended')
        if flags:
            references.append({'expected':expected,'observed_qty':row['quantity'] if row else None,
                'source_span':row.get('source_span') if row else None,
                'quantity_span':row.get('quantity_span') if row else None,
                'observed_source':row['original'] if row else None,
                'query':row['query'] if row else None,'displayed_skus':displayed,
                'v1_quantity':other['quantity'] if other else None,'flags':flags,
                'strict_line':entry['strict_line']})
    return metrics,references


def main():
    index = Search.load()
    overall, long_counts, long_potential = {},Counter(),Counter()
    with (OUT/'paired-cases.jsonl').open('w') as details, \
         (OUT/'historical-capability-losses.jsonl').open('w') as losses, \
         (OUT/'long-order-failures.jsonl').open('w') as long_cases, \
         (OUT/'long-quantity-bindings.jsonl').open('w') as bad_counts:
        for suite in ('development','held-out','transfer','customer'):
            cases,synth = known_cases(suite)
            projections = defaultdict(dict)
            for item in read(SRC/f'{suite}-paired.jsonl'):
                if item['engine'] in {'v1','lattice'}:
                    projections[item['id']][item['engine']] = item
            union, totals, groups, routing, times = Counter(),defaultdict(Counter),defaultdict(Counter),Counter(),defaultdict(list)
            for case in cases:
                source = case['input']
                pair = projections[case['id']]
                old,new = (pair[key]['lines'] for key in ('v1','lattice'))
                selected_old,selected_new = selection(old),selection(new)
                v,l = (comparison_metrics(case,rows,synth) for rows in (old,new))
                p,q = v['strict_pass'],l['strict_pass']
                kind = 'both_correct' if p and q else 'only_v1' if p else 'only_lattice' if q else 'both_incorrect'
                disagreement = selected_old!=selected_new
                agrees = signature(old)==signature(new)
                different_ambiguity = p and q and not agrees and (
                    any(row['total']>1 for row in [*old,*new]) or
                    synth and any(item['clarify'] for item in case['expected']))
                aligned = [(a,b) for a,b in align_by_query(active(old),active(new)) if b]
                candidate_conflict = any(a['items'] and b['items'] and
                    not {item['sku'] for item in a['items']}.intersection(item['sku'] for item in b['items'])
                    for a,b in aligned)
                bound_conflict = any(a['quantity'] is not None and b['quantity'] is not None and
                    a['quantity']!=b['quantity'] for a,b in aligned)
                old_skus,new_skus = dict(selected_old),dict(selected_new)
                count_conflict = any(old_skus[sku]!=new_skus[sku] for sku in old_skus.keys() & new_skus.keys())
                union.update({kind:1,'oracle_union':p or q,'agree_incorrect':not p and not q and agrees,
                              'different_correct_ambiguity':different_ambiguity,'automatic_disagreements':disagreement,
                              'agree_incorrect_nonempty_preselection':not p and not q and bool(selected_old) and not disagreement,
                              'aligned_disjoint_candidates':candidate_conflict,
                              'aligned_conflicting_quantities':bound_conflict,
                              'shared_sku_quantity_conflicts':count_conflict,
                              'different_automatic_sku_sets':old_skus.keys()!=new_skus.keys(),
                              'both_nonempty_different_sku_sets':bool(old_skus and new_skus and old_skus.keys()!=new_skus.keys())})
                if kind=='only_v1':
                    print(json.dumps({'suite':suite,'id':case['id'],'input':source,
                        'signals':recovery_signals(source,old,new),'v1':old,'lattice':new},ensure_ascii=False),file=losses)
                decisions={}
                for mode in ('whole','intention','coverage'):
                    start=perf_counter()
                    projected,reason=compare(source,old,new,mode)
                    elapsed=(perf_counter()-start)*1000
                    metrics=comparison_metrics(case,projected,synth)
                    decisions[mode]={'strict':metrics['strict_pass'],'route':reason}
                    times[mode].append(elapsed+sum(pair[arm]['ms'] for arm in pair))
                    routing[f'{mode}:{reason}']+=1
                    add_summary(totals[mode],metrics,projected)
                    if synth:
                        for group in ('category:'+case['category'],'length:'+str(case['reference_count'])):
                            add_summary(groups[mode+':'+group],metrics,projected)
                add_summary(totals['v1'],v,old)
                add_summary(totals['lattice'],l,new)
                print(json.dumps({'suite':suite,'id':case['id'],'outcome':kind,'full_agreement':agrees,
                    'different_correct_ambiguity':different_ambiguity,'product_disagreement':old_skus.keys()!=new_skus.keys(),
                    'quantity_conflict':count_conflict,'aligned_conflicting_quantities':bound_conflict,
                    'aligned_disjoint_candidates':candidate_conflict,
                    'v1_automatic':selected_old,'lattice_automatic':selected_new,
                    'dual':decisions},ensure_ascii=False),file=details)
                if suite=='customer' and case['reference_count']>=20 and not q:
                    metrics,references=long_diagnosis(case,new,index,old)
                    blockers = [set(row['flags']) for row in references if not row['strict_line']]
                    signals = set().union(*blockers)
                    long_counts.update(signals)
                    for flag in signals:
                        long_potential[flag]+=all(flag in flags for flags in blockers) and not metrics['extra_rows']
                    for row in references:
                        if 'incorrect_quantity_binding' in row['flags']:
                            print(json.dumps({'id':case['id'],**row},ensure_ascii=False),file=bad_counts)
                    print(json.dumps({'id':case['id'],'input':source,'references':references,
                                      'metrics':metrics},ensure_ascii=False),file=long_cases)
            overall[suite]={'paired':dict(union),'runtime':totals,'runtime_slices':groups,'routes':routing,
                'replay_estimated_end_to_end_p50_ms':{arm:round(median(values),3) for arm,values in times.items()}}
    overall['long_order_diagnostics']={'failure_cases_with_signal':long_counts,
                             'optimistic_if_flag_repaired_per_line':long_potential}
    (OUT/'comparison.json').write_text(json.dumps(overall,indent=2)+'\n')


if __name__=='__main__':
    main()
