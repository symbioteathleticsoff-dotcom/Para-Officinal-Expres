# V2.6 teacher experiment recovery

V1 remains live. V2.5 is frozen and all orders remain simulated. No request was dispatched and actual experiment expenditure is **$0.00**.

## Credential and commands

Use a trusted owner terminal running macOS zsh. The offline preflight exports only the twenty authorized payloads and their hashes, with no credential or network use. Choose a fresh export directory. Store provider-count evidence outside the repository. The evidence file contains no API key.

```zsh
cd /Users/youssefmahir/Downloads/paraofficinal
python3 -B tests/teacher_run.py --preflight --export-payloads "$TMPDIR/v26-teacher-payloads"
```

The evidence file must have `model` equal to `gpt-5.4-mini-2026-03-17`, `source` equal to `provider_verified_exact`, and a `cases` object keyed by all 20 case IDs. Each entry must contain `body_sha256` from the offline export and `input_tokens` from provider verification of the exact request context, including its structured output schema, instructions and framing. The local validator checks the hashes and numeric bounds. It cannot certify the origin of a manually supplied count. Obtain documented provider evidence before labelling it provider-verified. The API offers a separate token-count endpoint, but this preparation does not call it or assume its billing and request treatment. Do not add those requests under the existing twenty-generation authorization without establishing their treatment and obtaining authorization where needed. [Official token-counting documentation](https://developers.openai.com/api/docs/guides/token-counting)

Once the exact-count evidence is available, the following validates it offline. The subsequent command is the execution command. It prompts for the API credential with echo disabled, uses a subshell to contain the environment variable and clears it on exit. Enter the key only at that terminal prompt.

```zsh
cd /Users/youssefmahir/Downloads/paraofficinal
python3 -B tests/teacher_run.py --preflight \
  --input-evidence "$TMPDIR/v26-provider-input-counts.json"

(
  unsetopt XTRACE VERBOSE
  trap 'unset OPENAI_API_KEY' EXIT
  read -rs 'OPENAI_API_KEY?OpenAI API key (hidden): ' || exit 1
  printf '\n'
  [[ -n "$OPENAI_API_KEY" ]] || exit 1
  export OPENAI_API_KEY
  python3 -B tests/teacher_run.py --execute \
    --input-evidence "$TMPDIR/v26-provider-input-counts.json"
)
```

Provide the secret through shell input only. The runner never writes or prints it. The owner should use a restricted experiment credential. No environment file or shell command argument carries the secret.

## Spending enforcement

The general runner rejects the pinned snapshot because it is absent from its price registry, uses a byte-based estimate for input reservations and offers retries for other workloads. The dedicated runner leaves that live architecture unchanged. It pins the existing authorized case packet digest, snapshot, request hashes, standard service tier, explicit low reasoning, disabled truncation and a 600-token output cap. Tools, stored responses and retries are absent. It validates every input-count record before acquiring its process lock or dispatching.

At $0.75 per million input tokens and $4.50 per million output tokens, standard cost is bounded at $0.0042 per call for up to 2,000 input and 600 output tokens. The runner reserves **$0.00462 per call** after adding a conservative 10% pricing margin, for a **conditional maximum of $0.0924 across 20 cases**, below the $0.10 ceiling. Output tokens include reasoning, so reasoning is neither omitted nor double-counted. It records standard-priced usage reconciliation separately from reservations. [Pinned model and price](https://developers.openai.com/api/docs/models/gpt-5.4-mini) · [Reasoning and output limits](https://developers.openai.com/api/docs/guides/reasoning)

The private local ledger `data/v26-teacher.sqlite3` commits a full reservation under a transaction before any transport. An exclusive process lock prevents concurrent workers. Reservations are never reclaimed automatically. Each case can be attempted once. Interruption, timeout or missing or unexpected usage stops the experiment and requires reconciliation. Retain this ledger and its lock path. Recreating the ledger would discard the attempt history.

The $0.0924 bound is conditional on authentic exact input counts for these hashes, published prices and the provider honoring output and service-tier limits. The runner cannot independently authenticate manually imported counts or guarantee how an anomalous provider bill would be settled. It fails closed without verified input evidence and stops on unexpected reported usage. No provider-authenticated input counts are present in this run. **Live dispatch remains blocked.** Simulated responses exercised all 20 reservations, over-cap input and unexpected usage, interruption, restart, duplicate suppression and source-grounded proposal handling.

## Employee review

Run the local terminal review from the catalogue workspace. Use a reviewer identifier chosen by the authorized employee. Omit `--case` to walk through all 20 in order.

```zsh
cd /Users/youssefmahir/Downloads/paraofficinal
PYTHONPATH=.:tests python3 -B tests/teacher_review.py --reviewer employee-id --case TEACH-01
```

The interface shows the original expression, focus, frozen historical SKU and quantity projection, and the teacher proposal only if recorded. Historical answers are labelled as unverified. Employees can confirm, correct using catalogue search and explicit SKU/count pairs, reject, skip or resume. A rationale is required for every recorded decision. Exact SKU strings, leading zeros and quantity bounds are preserved. Decisions append to a separate local review database and never activate rules. The terminal tool assumes the operator is authorized on the local account. It does not authenticate an employee or certify independence. Isolated test decisions were exercised without entering approvals for any study case.

## Remaining failures

The frozen V2.5 audit partitions 25 failures into 17 eligibility cases and eight missing candidates. Isolated interventions recover one complete order by ranking, one by clearing a singleton review hold, and one by exact-title evidence under the diagnostic scorer. The combined answer-assisted oracle can recover 11 orders, including six of the ten long failures. Those are potential gains with oracle answers, not deployable automatic-selection improvements.

The existing lexical shortlist extended to 40 did not find any of the eight absent candidates. The separate broad-plus-lexical review-only probe brought all eight into the non-contradictory pool. Unknown catalogue evidence remains unknown, and the list can still contain competing products. Consequently eight are recoverable for human review, and no safe automatic selection improvement has been established. A separate typo and near-volume development control preserved the two identical 500 ml titles as distinct review choices and excluded the 1 L contradiction. Duplicate title, explicit review and operation guards remain in place. No accuracy policy was deployed. [Case probes](../output/engine-v26/recovery-residual-probes.jsonl)

The V2.5 checkpoint remains recoverable. This cycle adds operational preparation without activating V2.6 knowledge or starting V2.7.

## Official provider counting

The official Responses counting API is free and separate from generation. The counter now accepts the exact frozen model, instructions, serialized input, reasoning settings, structured-output schema, tools and truncation settings. The generation-only output limit, storage and service tier remain pinned in the inference body and its hash. Unknown parameters, endpoint rejection, malformed responses or any count above 2,000 stop the run. The counter never falls back to local estimates or another model. The reference documents the relevant fields, and the model documentation lists the pinned snapshot for Responses. Live acceptance of that exact snapshot and schema is still unverified in this environment because the API credential was unavailable. [Count endpoint reference](https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count) · [OpenAI billing explanation](https://help.openai.com/en/articles/4936856-understanding-and-counting-tokens)

Use this owner-terminal command to obtain the evidence and run the offline preflight in one step. It makes no generation requests. The output is atomically replaced only after validating all twenty records. Each record includes the full inference payload digest, counting payload digest, pinned model, UTC timestamp, returned count and request ID when available.

```zsh
(
  cd /Users/youssefmahir/Downloads/paraofficinal || exit 1
  unsetopt XTRACE VERBOSE
  trap 'unset OPENAI_API_KEY' EXIT
  read -rs 'OPENAI_API_KEY?OpenAI API key (hidden): ' || exit 1
  printf '\n'
  [[ -n "$OPENAI_API_KEY" ]] || exit 1
  export OPENAI_API_KEY
  python3 -B tests/teacher_token_counts.py --output "$TMPDIR/v26-provider-input-counts.json" &&
    python3 -B tests/teacher_run.py --preflight --input-evidence "$TMPDIR/v26-provider-input-counts.json"
)
```

The earlier execution command is a separate step after successful counting and preflight. Actual provider counts would yield the narrower modeled bound printed by the counting script. Reservations remain $0.0924 total and the inference ceiling remains $0.10.
