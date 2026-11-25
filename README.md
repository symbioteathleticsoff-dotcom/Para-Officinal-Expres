# Para Officinal Express

Local French-language purchasing workstation for pharmacies and parapharmacies. Search the supplied catalogue, prepare a draft product by product or from a pasted list, then explicitly confirm a simulated order.

## Start locally

Requires Python 3.9+ with SQLite and a current browser. From this directory, adjust the export path if necessary.

```sh
python3 -B catalogue.py ../wc-product-export-25-11-2026-1795628925859.csv
python3 -B server.py
```

Open [the local workstation](http://127.0.0.1:8000/). Use `--port 8001` if needed. Stop the server before importing a different catalogue and restart it to load the new index. The SQLite database is under `data/`. Its contents, test sessions and browser artifacts are local.

```sh
python3 -B -m unittest -v
python3 -B benchmark.py
node --check web/app.js
```

## Workflow

Enter a name, phrase or exact SKU. The `/` shortcut focuses search, and Arrow Down moves to the first quantity field. Choose an explicit reference and quantity. The draft, favorites, saved lists and simulated history survive a refresh in the same browser session. For bulk entry, enter one product per line, choose candidate SKUs and add confirmed lines. Any unresolved lines stay in the saved input.

## Scope

This is a loopback prototype. See [architecture](docs/ARCHITECTURE.md), [catalogue audit](docs/CATALOGUE_AUDIT.md), [search and benchmark](docs/SEARCH_ARCHITECTURE.md), [verification](docs/TEST_REPORT.md), [design system](docs/DESIGN_SYSTEM.md) and [roadmap and pilot plan](docs/DEVELOPMENT_ROADMAP.md).
