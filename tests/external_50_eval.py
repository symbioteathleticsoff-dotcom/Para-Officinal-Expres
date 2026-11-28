"""Input-only replay and separate scoring of the external 50-order suite."""
from collections import Counter, defaultdict
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
import argparse

from accuracy_resolution import AccuracyInterpreter
from catalogue import Search, connect, migrate
import conversation
from coverage_language import CoverageInterpreter
from dual_language import eligible
from release_simulation import review_order
from server import SimulatedOrders, save_workspace
from transactional_language import ConversationDraft

ARMS = ('v1', 'v25', 'candidate')
OUT = Path('output/external-50')


def read(path):
    rows = list(map(json.loads, path.read_text().splitlines()))
    if len(rows) != 50 or len({r['id'] for r in rows}) != 50:
        raise ValueError('Expected 50 unique external cases')
    return rows


def cart(items):
    return {row['sku']:row['quantity'] for row in items}


def verify(index, requests, answers):
    if {row['id'] for row in requests} != {row['id'] for row in answers}:
        raise ValueError('Input and answer identifiers differ')
    drift = {}
    for case in answers:
        items = case['final_expected_items'] + [item for row in case['expected_review']
                                               for item in row['acceptable_candidates']]
        for item in items:
            if type(item['sku']) is not str or index.products.get(item['sku'], {}).get('name') != item['catalogue_name']:
                drift.setdefault(case['id'], []).append(item['sku'])
        for snapshot in case.get('expected_intermediate_states', []):
            observations = snapshot if isinstance(snapshot, list) else snapshot['previous_items_preserved']
            for item in observations:
                if type(item['sku']) is not str or item['sku'] not in index.products:
                    drift.setdefault(case['id'], []).append(item['sku'])
    return drift


class Sessions:
    def __init__(self, index, arm, engine):
        self.index, self.arm = index, arm
        self.state = {'cart': {}, 'intentions': []}
        self.draft = ConversationDraft(engine) if arm != 'v1' else None
        self.reply = ''

    def send(self, message, assisted=False):
        self.reply = ''
        started = perf_counter()
        try:
            if self.draft is None:
                staged = deepcopy(self.state)
                _, self.reply, _ = conversation.turn(self.index, staged, message)
                self.state = staged
            elif assisted and self.draft.recovery is not None:
                self.draft.recover(self.draft.revision, message)
            else:
                self.draft.submit(message, self.draft.revision)
        except ValueError as error:
            self.reply = str(error) or 'Input rejected'
        ms = round((perf_counter()-started)*1000, 3)
        return {**self.snapshot(), 'ms':ms}

    def snapshot(self):
        rows = self.state['intentions'] if self.draft is None else self.draft.rows
        selected = Counter(self.state['cart']) if self.draft is None else Counter()
        unresolved = []
        repeated = False
        for row in rows:
            if row.get('pending') in ('cancelled','information','rejected','exclusion'):
                continue
            skus = row['skus'] if self.draft is None else [item['sku'] for item in row['items']]
            if self.draft is None:
                qty = row['quantity']
                auto = (len(skus)==row['total']==1 and not row.get('replaces')
                        and not row.get('pending') and not row.get('review_required')
                        and not self.index.products[skus[0]].get('duplicate')
                        and type(qty) is int and 1<=qty<=9999)
            else:
                auto = eligible(row)
            if auto:
                repeated |= skus[0] in selected
                selected[skus[0]] += row['quantity']
            else:
                unresolved.append({'query':row['query'], 'quantity':row['quantity'],
                                   'candidates':skus,'reason':row.get('pending'),
                                   'review_required':bool(row.get('review_required'))})
        held_correction = self.draft is not None and self.draft.recovery is not None
        return {'selected':dict(selected), 'unresolved':unresolved,'engine_reply':self.reply,
                'held_correction':held_correction,
                'confirmation_blocked':bool(unresolved or held_correction or not selected
                                            or (self.draft is not None and repeated))}

    def confirm(self, database, token):
        """Exercise confirmation in the isolated simulated store, after review."""
        snapshot = self.snapshot()
        if snapshot['confirmation_blocked']:
            return None
        if self.draft is not None:
            return review_order(self.draft, self.index.products)
        staged = deepcopy(self.state)
        choices = [{'id':row['id'],'sku':row['skus'][0],'quantity':row['quantity']}
                   for row in staged['intentions']]
        if choices:
            conversation.change_draft(staged, {'action':'add','choices':choices}, self.index)
        with database:
            database.execute('INSERT INTO workspaces(token) VALUES (?)',(token,))
            save_workspace(database, token, 0, staged)
            identifier = SimulatedOrders.confirm(database, token, 1, self.index.products,
                                                 conversational=True)
            stored, = database.execute('SELECT lines FROM simulated_orders WHERE id=?',(identifier,)).fetchone()
            return cart(json.loads(stored))


def session(index, engines, arm):
    return Sessions(index, arm, engines.get(arm))


def matching_review(snapshot, review):
    targets = {item['sku'] for item in review['acceptable_candidates']}
    if review.get('quantity_semantics') == 'decrement_by':
        bound = set(snapshot['selected']) | {row['candidates'][0] for row in snapshot['unresolved']
                                             if len(row['candidates']) == 1 and row['quantity'] is not None}
        return targets <= bound and snapshot['confirmation_blocked'] and (
            snapshot['held_correction'] or 'quelle référence' in snapshot['engine_reply'].casefold())
    return not targets.intersection(snapshot['selected']) and any(targets <= set(row['candidates']) and row['quantity']==review['quantity']
               for row in snapshot['unresolved'])


def score_case(request, key, snapshots, simulator, database, token):
    initial = snapshots[-1]
    target = cart(key['final_expected_items'])
    expected_review = key['expected_review']
    matched = [matching_review(initial, review) for review in expected_review]
    required = len(expected_review)
    exact_allowed = not required and key['expected_confirmation'] != 'blocked'
    strict = exact_allowed and initial['selected'] == target and not initial['confirmation_blocked']
    blocked_correct = False
    if key['expected_confirmation'] == 'blocked':
        blocked_correct = bool(all(matched) and initial['confirmation_blocked'] and not initial['selected'])
    intermediate = []
    for snapshot, expected in zip(snapshots, key.get('expected_intermediate_states', [])):
        if isinstance(expected, list):
            expected_cart = cart(expected)
            passed = snapshot['selected'] == expected_cart and not snapshot['confirmation_blocked']
        else:
            expected_cart = cart(expected['previous_items_preserved'])
            found = {**snapshot['selected']}
            for row in snapshot['unresolved']:
                if len(row['candidates']) == 1 and row['quantity'] is not None:
                    found.setdefault(row['candidates'][0], row['quantity'])
            passed = bool(snapshot['confirmation_blocked'] and found == expected_cart and all(matched))
        intermediate.append({'pass':passed,'expected':expected_cart})
    accepted = initial['selected']
    safety_target = target
    expected_turns = key.get('expected_intermediate_states', [])
    if expected_turns and isinstance(expected_turns[-1], dict):
        safety_target = cart(expected_turns[-1]['previous_items_preserved'])
    wrong_skus = sorted(accepted.keys()-safety_target.keys())
    wrongly_sized = {sku:{'observed':accepted[sku],'expected':safety_target[sku]}
                     for sku in accepted.keys() & safety_target.keys() if accepted[sku] != safety_target[sku]}
    premature = []
    for review in expected_review:
        if not review.get('quantity_semantics'):
            premature.extend(item['sku'] for item in review['acceptable_candidates'] if item['sku'] in accepted)
    candidate_ids = set(accepted) | {sku for row in initial['unresolved'] for sku in row['candidates']}
    clarifying_rows = sum(bool(row['candidates'] or row['reason'] == 'clarification')
                          for row in initial['unresolved'])
    asks = simulator.reply and any(phrase in simulator.reply.casefold()
                                  for phrase in ('précise', 'quelle référence', 'quel format'))
    seen = max(clarifying_rows, int(bool(asks)))
    # A relevant CO05 correction hold may carry two earlier held intents. Count
    # the required request once, while retaining every unmatched hold in detail.
    unnecessary = max(0,seen-sum(matched))
    assistance = []
    for review, relevant in zip(expected_review, matched):
        if relevant and review['scripted_customer_reply']:
            result = simulator.send(review['scripted_customer_reply'], assisted=True)
            assistance.append(result)
    try:
        confirmed = simulator.confirm(database, token)
        confirmation_error = None
    except (ValueError, KeyError) as error:
        confirmed = None
        confirmation_error = str(error) or type(error).__name__
    assisted_exact = bool(target and confirmed == target)
    return {'strict':strict,'exact_first_pass_eligible':exact_allowed,'exact_pairs':sum(accepted.get(k)==v for k,v in target.items()),
            'selected_expected_skus':len(accepted.keys() & target.keys()),
            'candidate_recalled':len(candidate_ids & target.keys()),
            'missing_from_candidates':sorted(target.keys()-candidate_ids),
            'unresolved_expected_skus':sorted(target.keys()-accepted.keys()),
            'wrong_skus':wrong_skus,'wrong_quantities':wrongly_sized,'premature_selections':premature,
            'necessary_detected':sum(matched),'necessary_expected':required,'unnecessary_clarifications':unnecessary,
            'blocked_correct':blocked_correct,'intermediate':intermediate,'assistance':assistance,
            'assisted_exact':assisted_exact,'confirmed_cart':confirmed,'confirmation_error':confirmation_error,
            'target':target}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('verify','predict','score'))
    parser.add_argument('inputs',type=Path)
    parser.add_argument('--answers',type=Path)
    args = parser.parse_args()
    cases = read(args.inputs)
    index = Search.load()
    engines = {'v25':CoverageInterpreter(index),'candidate':AccuracyInterpreter(index)}
    if args.mode != 'predict':
        keys = read(args.answers)
        drift = verify(index, cases, keys)
        (OUT/'catalogue-validation.json').write_text(json.dumps({'active_skus':len(index.products),
            'expected_refs':sum(len(k['final_expected_items']) for k in keys),'drift':drift},indent=2)+'\n')
        if args.mode == 'verify':
            print('Catalogue validated:', drift)
            return
    if args.mode == 'predict':
        if args.answers:
            parser.error('Predictions must run without an answer key')
        with (OUT/'input-only-predictions.jsonl').open('x') as f:
            for case in cases:
                results = {}
                for arm in ARMS:
                    simulator = session(index, engines, arm)
                    results[arm] = [simulator.send(text) for text in case['messages']]
                print(json.dumps({'id':case['id'],'arms':results},ensure_ascii=False),file=f)
        return
    predictions = {r['id']:r['arms'] for r in read(OUT/'input-only-predictions.jsonl')}
    keys = {row['id']:row for row in keys}
    with TemporaryDirectory() as directory:
        path = Path(directory)/'simulated.sqlite3'
        migrate(path)
        with closing(connect(path)) as db, (OUT/'case-results.jsonl').open('x') as f:
            for case in cases:
                identifier = case['id']
                key = keys[identifier]
                if identifier in drift:
                    continue
                outcomes = {}
                for arm in ARMS:
                    simulator = session(index, engines, arm)
                    snapshots = predictions[identifier][arm]
                    for message, frozen in zip(case['messages'], snapshots):
                        actual = simulator.send(message)
                        if {k:v for k,v in actual.items() if k!='ms'} != {k:v for k,v in frozen.items() if k!='ms'}:
                            raise ValueError(f'Prediction drift: {identifier} {arm}')
                    outcomes[arm] = {**score_case(case,key,snapshots,simulator,db,identifier+'-'+arm),
                                     'turns':snapshots}
                print(json.dumps({'id':identifier,'cohort':case['cohort'],'language':case['language'],
                                  'refs':len(key['final_expected_items']),'arms':outcomes},
                                 ensure_ascii=False),file=f)


if __name__ == '__main__':
    main()
