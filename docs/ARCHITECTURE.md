# Architecture, database and isolation

The workstation uses static browser assets, a Python loopback HTTP process and a file-backed SQLite database. The browser requests result pages and draft state. The process builds a token index from SQLite at startup. A single local process avoids cloud accounts, hosted databases, third-party package installation and service costs during the first increment. Python's HTTP server is for local development. A protected network pilot needs a separate deployment design, production-grade HTTP runtime, HTTPS, authentication and operational controls. [Python HTTP server documentation](https://docs.python.org/3/library/http.server.html)

## Database

Migration `001.sql` establishes the schema. `imports` records file digests and filenames. `source_rows` holds original values keyed by digest and record number. `products` keeps the current name and visibility keyed by exact SKU. `search_names` stores derived names separately. `workspaces` contains browser-scoped JSON state and a revision. `simulated_orders` uses an immutable line snapshot and a uniqueness constraint on workspace plus draft revision. SQLite writes use parameterized statements and transactions. [Python SQLite documentation](https://docs.python.org/3/library/sqlite3.html)

Stop the process before copying the data directory for a local backup. Copy the complete directory with any WAL files and validate a restored copy by reading the import digest and running the catalogue and order tests. The browser cookie is the local workspace key. Backing up the database alone preserves audit and order records but does not restore an expired browser session.

## API and concurrency

`GET /api/search` returns a ranked page or browse page. `GET /api/workspace` loads state and creates an opaque session if needed. `POST /api/workspace` validates products and quantities and uses compare-and-swap on the revision. Stale revisions return HTTP 409. `POST /api/interpret` returns candidate SKUs for each original list line. `POST /api/confirm` requires explicit confirmation and the reviewed draft revision. Inserting the simulated snapshot and clearing the draft happen in one transaction. Retrying a successful confirmation returns the same identifier.

## Security and production isolation

The process binds to loopback, checks Host and mutation Origin, scopes workspace data by an HttpOnly SameSite cookie and rate-limits requests. Input is bounded and browser rendering uses text nodes for imported and customer-supplied content. Static paths are explicitly allowed. There are no application secrets, integration credentials or remote order endpoints. Browser dictation, when available and explicitly started, may use a browser vendor service. Do not use confidential real orders with it during this increment.

Local anonymous sessions do not provide authenticated customer identity or cross-device access. A protected pilot also needs role-based access, audit logging, session expiration and revocation, monitoring, recovery drills and accessibility and security review. Limit local access to a trusted machine. No external deployment was performed.

## Future integration

Review the authorized WooCommerce order route and existing customer pricing and discount handling with the owner before connecting any systems. Verify SKU mapping, account mapping, catalogue field provenance, stock timestamps, image rights and idempotency in a separate environment. The reported 15-minute stock interval means stock views need a freshness timestamp and order submission will need an explicit stock-validation and reconciliation contract. Plan failure retries, duplicate handling, audit, rollback and owner sign-off. The local order adapter only writes simulated records.
