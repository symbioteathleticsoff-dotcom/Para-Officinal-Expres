"""Run both parsers and whole-order routing directly, using the frozen scoring."""
from collections import Counter,defaultdict
import json
from pathlib import Path
from statistics import median
from time import perf_counter
from catalogue import Search
from dual_language import DualDecoder
from dual_language_eval import known_cases,comparison_metrics,add_summary,OUT


def main():
    index=Search.load()
    decoder=DualDecoder(index)
    reports={}
    for suite in ('development','held-out','transfer','customer'):
        cases,synthetic=known_cases(suite)
        totals=Counter()
        timings=[]
        for case in cases:
            start=perf_counter()
            lines=decoder.interpret(case['input'])
            timings.append((perf_counter()-start)*1000)
            add_summary(totals,comparison_metrics(case,lines,synthetic),lines)
        reports[suite]={**totals,'p50_ms':round(median(timings),3),
                        'p95_ms':round(sorted(timings)[(95*len(timings)+99)//100-1],3)}
    (OUT/'direct-runtime.json').write_text(json.dumps(reports,indent=2)+'\n')


if __name__=='__main__':
    main()
