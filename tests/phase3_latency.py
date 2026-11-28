"""Measure cold-independent language, retrieval and full local interpretation time."""
import json
from statistics import median
from time import perf_counter

from catalogue import Search
from order_language import fragments
from language_qa import FIXTURES, read

class TimedSearch(Search):
    retrieval_seconds = 0
    depth = 0

    def find(self, *args, **kwargs):
        start = perf_counter()
        self.depth += 1
        try:
            return super().find(*args, **kwargs)
        finally:
            self.depth -= 1
            if self.depth == 0:
                self.retrieval_seconds += perf_counter()-start

def main():
    source = next(row for row in read(FIXTURES) if row['id']=='H098')
    mentions = source['input'].splitlines()[1:101]
    index = TimedSearch.load()
    for size in (1,5,10,20,50,100):
        value = '\n'.join(mentions[:size])
        timings = []
        for _ in range(5):
            start = perf_counter()
            list(fragments(value))
            segmentation = perf_counter()-start
            index.retrieval_seconds = 0
            start = perf_counter()
            lines = index.interpret(value)
            elapsed = perf_counter()-start
            timings.append((segmentation,index.retrieval_seconds,elapsed))
            assert len(lines) == size
        print(json.dumps({'references':size,'rows':len(lines),'units':sum(row['quantity'] or 0 for row in lines),
                          **{label:round(1000*median(row[i] for row in timings),2)
                             for i,label in enumerate(('segmentation_ms','retrieval_ms','end_to_end_ms'))}}))

if __name__ == '__main__':
    main()
