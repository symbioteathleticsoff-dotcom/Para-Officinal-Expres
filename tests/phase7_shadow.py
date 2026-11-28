"""Evaluate admissibility of recorded proposals under targeted assistance rules."""
from collections import Counter
import json
from pathlib import Path

from resolution_assist import candidate_packet, verify_archived_hint
from phase4_benchmark import read

ROOT = Path(__file__).resolve().parent.parent
def main():
    cases = read(ROOT/'output/phase7/live-audit.jsonl')
    from catalogue import Search
    search = Search.load()
    counts = Counter()
    observations = []
    for case in cases:
        if case['observed']['result']['route']!='ai':
            continue
        original = case['original_case']
        local = search.interpret(original['input'])
        for index,line in enumerate(local):
            try:
                packet = candidate_packet(local,index)
            except ValueError:
                continue
            matches = [candidate for candidate in case['observed']['result']['lines']
                       if candidate['original'].strip()==line['original'].strip()
                       and not candidate['pending'] and candidate['total']==1 and candidate['items']]
            if len(matches)!=1:
                continue
            candidate = matches[0]
            counts['source_aligned_singleton'] += 1
            hint = verify_archived_hint(packet,candidate['items'][0]['sku'],candidate['quantity'])
            counts['admitted_for_manual_review' if hint else 'rejected'] += 1
            observations.append({'case':case['case'],'configuration':case['config'],'packet':packet,'hint':hint})
    (ROOT/'output/phase7/targeted-shadow.jsonl').write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in observations))
    print(dict(counts))

if __name__=='__main__':
    main()
