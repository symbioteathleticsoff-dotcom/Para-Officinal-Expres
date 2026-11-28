# Para Officinal Express

Local purchasing workstation for pharmacies and parapharmacies. Prepare a draft through conversation, catalogue search or a pasted list, then explicitly confirm a simulated order.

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

Open **Nouvelle commande** to start or resume a conversation. Write a product request, correction or list in French or Darija. Enter sends a message on desktop and Shift+Enter adds a line. The live draft shows catalogue candidates, pending requests, editable quantities and totals. Review candidate SKUs where names are duplicated, and choose **Ajouter les références choisies** before confirming the simulated order. **Rechercher** opens product search, and **Commande par liste** remains available from the composer and the catalogue.

The microphone records a previewable audio message. Optional offline transcription requires the local Whisper and FFmpeg configuration in [Architecture](docs/ARCHITECTURE.md). You can edit or type the transcription before sending. Darija recognition accuracy has yet to be benchmarked on Moroccan customer recordings.

## Scope

This is a loopback prototype. See [architecture](docs/ARCHITECTURE.md), [catalogue audit](docs/CATALOGUE_AUDIT.md), [search and benchmark](docs/SEARCH_ARCHITECTURE.md), [verification](docs/TEST_REPORT.md), [400-case language QA](docs/LANGUAGE_QA.md), [Phase 3 provider setup and retrieval results](docs/LANGUAGE_PHASE3.md), [design system](docs/DESIGN_SYSTEM.md) and [roadmap and pilot plan](docs/DEVELOPMENT_ROADMAP.md).

[Phase 4 provider benchmark and usage dashboard](docs/LANGUAGE_PHASE4.md)

[Phase 5 diagnostics and proposed paid follow-up](docs/LANGUAGE_PHASE5_DIAGNOSTICS.md)

[Phase 6 product intention architecture and experiment](docs/LANGUAGE_PHASE6.md)

[Phase 7 retrieval, resolution and review results](docs/LANGUAGE_PHASE7.md)

[Continuous learning architecture and evaluation](docs/CONTINUOUS_LEARNING_ARCHITECTURE.md)

# Para-Officinal-Expres
