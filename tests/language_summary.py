"""Summarize the offline UI benchmark without sending fixture or result data anywhere."""
from collections import Counter
from pathlib import Path
import re
import sys

from language_qa import SKU, read, split_oracle

CORRECTION = re.compile(
    r'\b(?:zidhom|na9si|7y(?:e)?d\w*|retire\w*|supprime\w*|annule\w*|'
    r'remplace\w*|inverse|double|finalement|pardon|non\s+\d+)\b', re.I
)

def totals(label, cases):
    grades = Counter(row['grade'] for row in cases)
    corrections = [row for row in cases if CORRECTION.search(row['input'])]
    informational = [row for row in cases if row['no_order_auto_selected'] is not None]
    no_order_intent = sum(any(line.get('pending') == 'information'
                              for line in row['observation'].get('payload', {}).get('lines', []))
                          for row in informational)
    wrong_quantities = 0
    selected = 0
    under_count = 0
    for row in cases:
        if not row['directives']:
            expected = {match[1]: int(match[2]) for part in split_oracle(row['expected'])
                        for match in [SKU.fullmatch(part)] if match and match[2] != '?'}
            selected += len(row['selected'])
            wrong_quantities += sum(sku in expected and expected[sku] != qty
                                    for sku, qty in row['selected'].items())
        if not row['directives']:
            rendered = len(row['observation'].get('ui', row['observation'].get('payload', {}).get('lines', [])))
            under_count += max(0, row['expected_skus'] - rendered)
    print(label,dict(grades), 'correction_pass/total',
          (sum(row['grade'] == 'PASS' for row in corrections),len(corrections)),
          'intent_marked/eligible', (no_order_intent,len(informational)),
          'false_selection/eligible',(sum(row['no_order_auto_selected'] for row in informational),len(informational)),
          'wrong_qty/selected',(wrong_quantities,selected),
          'plain_under_count',under_count)
    for row in cases:
        fixture_count = re.search(r'EXACT_REQUEST_LINES=(\d+)',row['expected'])
        if fixture_count:
            lines = row['observation'].get('payload',{}).get('lines',[])
            counted = int(fixture_count[1])
            quantity_rows = [line for line in lines if line['quantity'] and line['quantity'] > 0]
            print(row['id'],'expected/rendered/quantity_rows',counted,len(lines),len(quantity_rows),
                  'parsed units',sum(line['quantity'] for line in quantity_rows),
                  'expected_skus_found',row['identified_skus'],'sku_and_qty_correct',row['correct_quantities'],
                  'auto_selected',len(row['selected']),'ms',row['observation'].get('ms'))

def main():
    for file in sys.argv[1:]:
        path = Path(file)
        totals(path.name,read(path))

if __name__ == '__main__':
    main()
