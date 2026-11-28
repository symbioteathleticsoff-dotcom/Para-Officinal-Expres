# Quote-first pilot readiness

The authorization covers TEACH-03, 07, 11, 15 and 16. The runner checks the full frozen preview SHA-256, checks every payload against its exact synthetic case, and verifies both inference and counting hashes against provider evidence. The original ledger is checked read-only and all five prior outcomes must be invalid. The original experiment and V2.5 checkpoint digests still match.

The fixed inference configuration is `gpt-5.4-mini-2026-03-17`, reasoning none, standard tier, no tools, 700 output tokens and no retries. The five-request ceiling at 2,000 input tokens per request is $0.02325 standard or **$0.025575 with a 10% margin**, below the authorized $0.03 cap. Charges are conditional on the documented prices and provider honoring the verified counts, model, tier and limits. An exclusive lock and a persistent separate SQLite ledger reserve $0.005115 per attempt before transport. Unexpected usage or an interrupted transport halts the pilot with its reservation retained. [Official snapshot and price](https://developers.openai.com/api/docs/models/gpt-5.4-mini)

## Owner terminal commands

The first block obtains free counts and verifies them offline. The second block is paid and should be run only after preflight succeeds. Use macOS zsh. Enter the key only at the hidden prompts. [OpenAI counting and billing documentation](https://help.openai.com/en/articles/4936856-understanding-and-counting-tokens)

```zsh
(
  cd /Users/youssefmahir/Downloads/paraofficinal || exit 1
  unsetopt XTRACE VERBOSE
  trap 'unset OPENAI_API_KEY' EXIT
  read -rs 'OPENAI_API_KEY?OpenAI API key (hidden): ' || exit 1
  printf '\n'
  [[ -n "$OPENAI_API_KEY" ]] || exit 1
  export OPENAI_API_KEY
  PYTHONPATH=. python3 -B tests/teacher_quote_pilot.py count --evidence "$TMPDIR/v26-quote-pilot-counts.json" &&
    PYTHONPATH=. python3 -B tests/teacher_quote_pilot.py preflight --evidence "$TMPDIR/v26-quote-pilot-counts.json"
)
```

```zsh
(
  cd /Users/youssefmahir/Downloads/paraofficinal || exit 1
  unsetopt XTRACE VERBOSE
  trap 'unset OPENAI_API_KEY' EXIT
  read -rs 'OPENAI_API_KEY?OpenAI API key (hidden): ' || exit 1
  printf '\n'
  [[ -n "$OPENAI_API_KEY" ]] || exit 1
  export OPENAI_API_KEY
  PYTHONPATH=. python3 -B tests/teacher_quote_pilot.py execute --evidence "$TMPDIR/v26-quote-pilot-counts.json"
)
```

From the workspace, `PYTHONPATH=. python3 -B tests/teacher_quote_pilot.py report` reads the new ledger without using a key. Each case records its original rejected outcome and new completion, redacted provider text, focus, interpretation or abstention, token usage, diagnostic and provider request ID if available. The aggregate distinguishes JSON parsed, structurally valid, source aligned, locally accepted and abstained. Semantic correctness, correct abstentions, independently verified reuse and activation require human evidence and are separate.

## Observed outcome

No API credential was present in the execution environment. Provider counts for these five payloads remain unavailable. The older 20-case counts do not match their hashes. The pilot stopped before counting or paid dispatch. Attempts and actual expenditure are zero. New response quality, comparative improvement and genuine local learning are unmeasured.

Proceed with free counting when the owner can provide the credential in Terminal. Continue under the existing authorization only if preflight validates all five counts. Review the five recorded results individually against the original rejected cases before deciding whether any independently verified candidate warrants provider-off tests for product and quantity variation, customer isolation, contradiction, restart and rollback. No additional authorization is requested here.
