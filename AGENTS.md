# Para Officinal Express

Use the loopback test environment and the supplied catalogue export. Preserve SKU and name strings exactly. Keep source records and search derivations separate. Never connect production services or submit real orders from this application.

Run the import before tests that use the real catalogue. Run `python3 -B -m unittest -v`, `python3 -B benchmark.py` and `node --check web/app.js`. Store local databases and browser artifacts outside Git.

Bulk entry may preselect a sole catalogue match. Require an explicit SKU choice for ambiguous results, including duplicate names, and explicit confirmation before adding any lines to a draft. Review [the architecture](docs/ARCHITECTURE.md) before changing storage or introducing a provider.
