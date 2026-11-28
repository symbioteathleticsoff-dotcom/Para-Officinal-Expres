"""Prepare a local teacher packet from reproducible V2.5 linguistic failures."""
import json
import re
from pathlib import Path

from catalogue import Search
from coverage_language import CoverageInterpreter
from language_qa import score
from order_language import redact

OUT = Path('output/engine-v25')
DATA = Path('output/accuracy-recovery/development-v2.jsonl')
PATTERNS = (
    ('D001', 'zidli', 'add new named or increment referenced'),
    ('D005', 'Sift lia', 'request lead'),
    ('D018', 'tlata w 3chrin', 'compound quantity'),
    ('D026', '2 mn', 'quantity and partitive'),
    ('D027', 'jouj', 'postposed count'),
    ('D028', 'bghit mno', 'postposed contextual count'),
    ('D029', 'dir lia 6 mno', 'postposed contextual count'),
    ('D031', '3x', 'multiplication versus quantity delimiter'),
    ('D032', '2novobac', 'attached count boundary'),
    ('D049', 'jouj khra mno', 'increment prior intention'),
    ('D050', 'machi 500', 'exclude conflicting volume'),
    ('M002', 'une douzaine', 'dozen quantity'),
    ('M006', 'unités chacune', 'pack count versus order count'),
    ('M010', 'flacons', 'order unit'),
    ('M013', 'du même', 'increment prior intention'),
    ('M014', 'non sam7i', 'self-correction and replacement count'),
    ('M024', 'machi 5', 'reject dimension alternative'),
    ('M075', ' + ', 'list versus pack punctuation'),
    ('F007', 'demi-douzaine', 'count expression'),
    ('F014', 'quantité :', 'postposed count field'),
    ('F019', '2savons', 'attached quantity'),
    ('F020', ' X ', 'count marker and list separator'),
    ('F076', 'du même produit', 'increment prior intention'),
)


def main():
    catalogue = Search.load()
    engine = CoverageInterpreter(catalogue)
    source = {row['id']: row for row in map(json.loads, DATA.open())}
    candidates, requests = [], []
    for identifier, expression, issue in PATTERNS:
        case = source[identifier]
        text = case['input']
        if redact(text) != text or expression not in text:
            continue
        parts = [re.fullmatch(r'SKU (\S+)=(\d+)', item.strip())
                 for item in case['expected'].split(';')]
        if not all(parts) or any(match[1] not in catalogue.products for match in parts):
            continue
        rows = engine.interpret(text)
        verdict = score(case, {'payload': {'lines': rows}})
        if verdict['grade'] == 'PASS':
            continue
        key = f'TEACH-{len(candidates)+1:02}'
        label = [{'sku': match[1], 'quantity': int(match[2]),
                  'name': catalogue.products[match[1]]['name']} for match in parts]
        requests.append({'id': key, 'request': text, 'focus_expression': expression,
                         'task': 'Explain the source-grounded meaning, operation and target if uniquely supported.'})
        candidates.append({'id': key, 'fixture_id': identifier, 'original_expression': expression,
                           'normalized_meaning': None, 'pattern': None,
                           'constraints': {'preserve_source_numbers': True, 'verify_catalogue': True},
                           'verification_evidence': {'provenance': 'historical_fixture_not_employee_verified',
                                                     'expected': label, 'local_grade': verdict['grade'],
                                                     'diagnosis': issue, 'employee_review': None},
                           'conflict_checks': [], 'approval_status': 'blocked_pending_teacher_and_reviewer',
                           'rollback': {'rule_id': None, 'prior_version': None, 'action': 'disable_rule'}})
        if len(candidates) == 20:
            break
    for name, records in [('teacher-requests', requests), ('teacher-private-review', candidates)]:
        (OUT/f'{name}.jsonl').write_text(''.join(json.dumps(row, ensure_ascii=False)+'\n' for row in records))
    print(f'{len(candidates)} reproducible local failures selected')


if __name__ == '__main__':
    main()
