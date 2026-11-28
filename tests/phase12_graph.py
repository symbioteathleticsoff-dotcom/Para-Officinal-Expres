"""Paired strict scoring of the experimental allocation projection."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from language_qa import score
from order_graph import clauses, project_allocations

out = Path('output/phase12')
total = Counter()
times = []
with (out/'graph-comparison.jsonl').open('w') as evidence:
    for row in map(json.loads, (out/'before.jsonl').read_text().splitlines()):
        started = perf_counter()
        graph = clauses(row['input'])
        original = row['observation']['payload']['lines']
        alternative = project_allocations(original)
        times.append(1000*(perf_counter()-started))
        comparison = score(row,{'payload':{'lines':alternative}})
        total['cases'] += 1
        total['original_strict'] += row['grade']=='PASS'
        total['alternative_strict'] += comparison['grade']=='PASS'
        total['selection_changes'] += row['selected']!=comparison['selected']
        total['changed_projections'] += alternative!=original
        total['spans_unavailable'] += sum(node['span'] is None for node in graph)
        print(json.dumps({'id':row['id'],'graph':graph,'original_grade':row['grade'],
                          'alternative_grade':comparison['grade'],
                          'original_selection':row['selected'],'alternative_selection':comparison['selected'],
                          'changed':alternative!=original},ensure_ascii=False),file=evidence)
print(json.dumps({**total,'graph_and_projection_p50_ms':round(median(times),3)},indent=2))
