"""Prepare catalogue display values and a source-row reconciliation report."""
import csv
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import sys

from catalogue import EXCLUDED, read_source
from visual_catalogue import title_hash


def main(catalogue, export, manifest, report):
    _, catalogue_rows = read_source(catalogue)
    products = {sku: name for _, sku, name in catalogue_rows}
    aliases = defaultdict(list)
    for sku, name in products.items():
        if sku.isascii() and sku.isdecimal():
            aliases[sku.lstrip('0'), name].append(sku)

    with export.open(newline='', encoding='utf-8-sig') as handle:
        reader = csv.DictReader(handle, strict=True)
        if reader.fieldnames != ['SKU', 'Name', 'Stock', 'Regular price', 'Images']:
            raise ValueError('Unexpected stock export columns')
        groups = defaultdict(list)
        for row_number, row in enumerate(reader, 2):
            groups[row['SKU']].append((row_number, row))

    by_sku = defaultdict(list)
    issues = []
    for sku, group in groups.items():
        if sku in EXCLUDED:
            continue
        conflicting = len({(row['Stock'], row['Regular price']) for _, row in group}) > 1
        for row_number, row in group:
            name, stock, price = (row[column] for column in ('Name', 'Stock', 'Regular price'))
            candidates = [sku] if products.get(sku) == name else aliases.get((sku, name), [])
            matched = candidates[0] if len(candidates) == 1 else ''
            reason = ''
            if conflicting:
                reason = 'Conflicting stock or price for exported SKU'
            elif not matched:
                reason = 'Exact SKU name differs' if sku in products else 'No unambiguous catalogue SKU'
            try:
                amount = Decimal(price)
                if (not stock.isascii() or not stock.isdecimal() or int(stock) > 9007199254740991
                        or not amount.is_finite() or not 0 <= amount <= Decimal('999999999999.99')
                        or amount * 100 != (amount * 100).to_integral_value()):
                    raise ValueError
                values = (int(stock), int(amount * 100))
            except (InvalidOperation, ValueError):
                reason = reason or 'Invalid stock or price'
                values = None
            entry = [row_number, sku, name, stock, price, matched, reason]
            if matched:
                by_sku[matched].append((values, entry))
            elif reason:
                issues.append(entry)

    published = {}
    for sku, entries in by_sku.items():
        values = {value for value, _ in entries}
        blocked = any(row[-1] for _, row in entries) or len(values) != 1
        if blocked:
            for _, row in entries:
                row[-1] = row[-1] or 'Another row for this catalogue SKU needs correction'
                issues.append(row)
        else:
            stock, price = values.pop()
            published[sku] = [title_hash(products[sku]), stock, price]

    manifest.write_text(json.dumps(published, separators=(',', ':')), encoding='utf-8')
    with report.open('w', newline='', encoding='utf-8-sig') as handle:
        writer = csv.writer(handle)
        writer.writerow(['Source record', 'Exported SKU', 'Exported Name', 'Stock', 'Regular price',
                         'Matched catalogue SKU', 'Needs correction'])
        writer.writerows(sorted(issues))
    print('Published catalogue SKUs:', len(published))
    print('Report records:', dict(Counter(row[-1] for row in issues)))


if __name__ == '__main__':
    main(*(Path(argument) for argument in sys.argv[1:]))
