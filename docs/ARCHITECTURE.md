# Architecture, database and isolation

The workstation uses static browser assets, a Python loopback HTTP process and a file-backed SQLite database. The browser requests result pages and draft state. The process builds a token index from SQLite at startup. A single local process avoids cloud accounts, hosted databases, third-party package installation and service costs during the first increment. Python's HTTP server is for local development. A protected network pilot needs a separate deployment design, production-grade HTTP runtime, HTTPS, authentication and operational controls. [Python HTTP server documentation](https://docs.python.org/3/library/http.server.html)

## Database

Migration `001.sql` establishes the schema. `imports` records file digests and filenames. `source_rows` holds original values keyed by digest and record number. `products` keeps the current name and visibility keyed by exact SKU. `search_names` stores derived names separately. `workspaces` contains browser-scoped JSON state and a revision. `simulated_orders` uses an immutable line snapshot and a uniqueness constraint on workspace plus draft revision. SQLite writes use parameterized statements and transactions. [Python SQLite documentation](https://docs.python.org/3/library/sqlite3.html)

Stop the process before copying the data directory for a local backup. Copy the complete directory with any WAL files and validate a restored copy by reading the import digest and running the catalogue and order tests. The browser cookie is the local workspace key. Backing up the database alone preserves audit and order records but does not restore an expired browser session.

## API and concurrency

`GET /api/search` returns a ranked page or browse page. `GET /api/workspace` loads state and creates an opaque session if needed. `POST /api/workspace` validates products and quantities and uses compare-and-swap on the revision. Stale revisions return HTTP 409. `POST /api/interpret` returns candidate SKUs for each original list line. `POST /api/confirm` requires explicit confirmation and the reviewed draft revision. Inserting the simulated snapshot and clearing the draft happen in one transaction. Retrying a successful confirmation returns the same identifier.

## Security and production isolation

The process binds to loopback, checks Host and mutation Origin, scopes workspace data by an HttpOnly SameSite cookie and rate-limits requests. Input is bounded and browser rendering uses text nodes for imported and customer-supplied content. Static paths are explicitly allowed. There are no application secrets, integration credentials or remote order endpoints. Recorded voice messages use the optional offline transcription adapter described below.

Local anonymous sessions do not provide authenticated customer identity or cross-device access. A protected pilot also needs role-based access, audit logging, session expiration and revocation, monitoring, recovery drills and accessibility and security review. Limit local access to a trusted machine.

## Hosted simulator

The Vercel project serves the workstation and its same-origin Python routes in one deployment. Its Preview runtime uses the dedicated Turso test database. The hosted transport allows only ordering routes and selects the deterministic interpreter. Catalogue import starts from a fresh database containing the supplied export, then copies source records, catalogue entries and search derivations to Turso as separate tables. The hosted seed does not include local workspaces, orders or media. The deployment packages display JPEGs from verified local photo mappings as static files. The photo manifest binds each image to the exact SKU and catalogue name hash. It leaves original files and the local review database in the workspace.

The standard Vercel domain is an alias of the verified Preview deployment. A future Production deployment can reassign that alias. Keep the test database credentials in Preview and verify that the full workstation and workspace API respond after changing the alias.

## Future integration

Review the authorized WooCommerce order route and existing customer pricing and discount handling with the owner before connecting any systems. Verify SKU mapping, account mapping, catalogue field provenance, stock timestamps, image rights and idempotency in a separate environment. The reported 15-minute stock interval means stock views need a freshness timestamp and order submission will need an explicit stock-validation and reconciliation contract. Plan failure retries, duplicate handling, audit, rollback and owner sign-off. The local order adapter only writes simulated records.

## Conversations and audio

Migration `003.sql` links each conversation and its independent workspace revision to the local browser session. Favorites, saved lists and simulated order history are scoped to that owner. The first conversation moves any legacy draft into its own workspace. This prototype relies on the existing browser cookie. There is no authenticated identity or cross-device synchronization.

Message submissions use a client request ID and a draft revision. The server writes the message pair, structured event and draft in one transaction. A retry with the same ID returns the committed snapshot, and stale revisions fail with HTTP 409. A conversational confirmation with unresolved requests requires an explicit decision to leave them pending or to remove them first. Archived conversations can be restored or deleted, while confirmed order snapshots stay in the order history.

The conversation defaults to the deterministic catalogue engine. The existing Terra/Sol provider configuration, validation and spending controls remain available through the list interpreter. A format clarification refines the same intention and presents verified catalogue choices. The SKU and quantity still require explicit review before adding lines.

Audio is recorded only after a user action with microphone permission. Hidden tabs stop recording. Preview and up to three sent audio clips stay in memory for playback in the current tab until the conversation changes or the page closes. Refresh restores text and duration metadata. Raw audio stays out of SQLite. Optional offline transcription passes encoded audio to FFmpeg and writes the converted WAV and transcript to a private temporary directory during inference. Ordinary completion and handled failures remove those files. Abrupt server termination may leave temporary files for the host to clean up.

Set `EXPRESS_WHISPER_CLI` and `EXPRESS_WHISPER_MODEL` to a locally installed whisper.cpp CLI and a multilingual model. FFmpeg is required. Transcription is opt-in, one recording at a time, at most five minutes and 5 MB per recording. The browser lets the customer edit the transcription and submit it as a separate explicit action. Darija accuracy, code-switching and catalogue product names remain unverified on Moroccan customer recordings. [whisper.cpp CLI](https://github.com/ggml-org/whisper.cpp/tree/master/examples/cli)

For a future authorized comparison, Google Chirp 3 lists Moroccan Arabic and OpenAI offers multilingual recorded-file transcription. Language listings alone do not establish mixed-language ordering accuracy. Evaluate quantity and SKU errors against consented Moroccan customer-style recordings before claiming support. [Google Cloud supported languages](https://docs.cloud.google.com/speech-to-text/docs/speech-to-text-supported-languages) [OpenAI file transcription](https://developers.openai.com/api/docs/guides/speech-to-text)
