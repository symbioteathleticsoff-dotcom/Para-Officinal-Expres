# Para Officinal Express release readiness

**Decision for November 27, 2026.** Ready for supervised internal simulated acceptance. Customer rollout remains blocked. V1 remains the live deterministic engine. V2.5 is the frozen evaluation candidate and is exercised separately from the live workstation. Paid teacher work is suspended. The local evaluation and review workflow require no API credential.

## What is complete

| Area | Verified scope |
|---|---|
| Conversational ordering | Local Chromium exercised French and Darija orders, contextual quantity edits, manual cart changes, ambiguous variant clarification, duplicate message handling, refresh recovery and exact 100-reference handling. |
| Search and photographs | Catalogue import retained 16,159 active references. Chromium loaded real local JPEGs in chat, bulk entry, candidate selection, replacement, search, draft and review at 1440 × 900 and 390 × 844. The frozen photo reconciliation reports coverage of 10,117 active SKUs, with 6,042 lacking usable photographs. |
| Confirmation | Explicit simulated confirmation, revision checks and immutable snapshots remain required. An unresolved replacement now blocks confirmation in the browser and API even when the caller elects to carry ordinary pending requests forward. A replacement with no catalogue result is kept as pending when it targets an existing cart line. |
| Employee review | The shared reviewer credential gates learning and photo-review data. Chromium exercised learning proposal, approval, local reuse and rollback in a disposable database. Photo decision persistence is covered by isolated regressions and prior browser evidence. A live staff identity system is still needed for a remote deployment. |
| Isolation and persistence | Loopback host and origin checks, per-browser and per-conversation isolation, stale revision rejection, restart persistence and order idempotency have regression coverage. Browser identities are local session credentials. |
| Performance and mobile | Existing search benchmark and Chromium responsive checks were rerun. These results describe local execution. Production load behavior, comprehensive accessibility and authentic operator preparation times require separate evidence. |

The supplied catalogue import, 141 Python tests, catalogue performance benchmark and JavaScript syntax checks passed. The learning browser test passed in a clean review store. Repeating its one-time proposal on the same store timed out waiting for a new pending row, because that rule had already been reviewed and disabled.

The confirmation fix is limited to the workstation and simulated confirmation path. The V2.5 decoder, guarded resolver, catalogue data and experiment evidence were not changed. It also does not solve every unfamiliar correction. A request that the language engine entirely fails to recognize still needs operator supervision. [Browser verification](../output/release/browser-final.txt) · [Learning browser verification](../output/release/browser-rerun.txt) · [Photo reconciliation](FULL_CATALOGUE_IMAGE_ACQUISITION.md)

## Intelligence backlog and release risks

Frozen V2.5 measures **475/500** strict orders, **66/66** necessary clarifications and zero observed wrong automatic selections on the comparative customer suite. Long orders measure **35/45**, with **2,000/2,000** mentions and quantity bindings. The historical comparison remains **123/320 versus V1 at 190/320**, and the older held-out set remains **10/80 versus 16/80**. Synthetic results do not estimate customer accuracy.

The 25 remaining comparative failures split into 17 expected candidates present but ineligible and eight expected candidates absent. The ten long failures comprise nine ineligible and one absent candidate. Existing broader retrieval surfaced all eight absent candidates for review, without proving unique identity. The answer-assisted oracle can recover 11 complete orders, including six long orders. Those figures explain the opportunity and do not justify weaker eligibility, substitution or duplicate-title safeguards. Historical V1-only cases also include missing expected SKUs, misbound counts, under-segmentation, unfamiliar correction wording and compound scope. Keep these as acceptance failure categories. Prioritize observed missing references and stale corrections from real operator sessions. [Residual audit](../output/engine-v26/v25-residual-audit.jsonl) · [Historical cases](../output/engine-v26/historical-gaps.jsonl) · [Review-only retrieval probes](../output/engine-v26/recovery-residual-probes.jsonl)

## Provider-off continuous learning

Open `/internal/learning` on the trusted loopback workstation with the configured staff review credential. Use **Proposer une règle globale** to submit a scoped descriptive alias, product description or operation expression. Supply an independently checked, anonymized evidence reference. If it originated in manually supplied AI text, record that provenance and the independent employee verification in the evidence field, without copying credentials, full order text or personal information. A second reviewer should inspect the expression, target and conflicting variants, then approve, reject or mark ambiguity using the existing decision workflow. Global publication requires independent evidence. Customer-specific preferences use the existing private scope and should remain out of global proposals. Keep the old remote import route unused during acceptance.

Provider-disabled evaluation in a disposable SQLite store recovered **6/6 unseen synthetic variations** from a baseline of **0/6**, across multiple quantities, wordings, customers and two distinct product mappings. Four exact repetitions also passed and are counted separately. The operation regression binds a synthetic learned correction to the current product context and rejects unsafe counts. Regression coverage checks conflicting rules, explicit product constraints, private customer scope, restart and rollback. No external provider was invoked. These are synthetic controls of the existing review and local reuse mechanism. No actual employee approval, teacher proposal activation or automated AI learning is claimed. V2.5’s experimental standalone evaluator does not automatically consume the workstation’s live learned rules. [Reproducible provider-off results](../output/release/provider-off-learning.json)

## 50-order acceptance run

**Blocker:** No authentic anonymized orders with independent employee verification were supplied. First-pass customer accuracy, final assisted accuracy, errors and preparation time remain unmeasured. Reuse the [blank employee collection CSV](../output/phase12/independent-review-template.csv). The custodian should remove personal information, group related conversations to avoid leakage and obtain independent SKU, quantity and clarification labels before operators see the answers. Include French, Darija, mixed wording, replacements, quantity corrections and long lists. Keep the acceptance cases out of learning proposals.

1. Seal the reviewed CSV. Store the label file outside the workspace used by the test operator. Give operators only the case ID and anonymized input, plus independent scripted responses for genuinely requested clarifications.
2. Run each request through both arms. For V1, a staff operator uses the loopback browser with a fresh session per case. For V2.5, use the offline simulated console. Time from the initial submission to deliberate confirmation or stop, including clarification and review. Record aborted or unresolved cases instead of dropping them.
3. Have the observer classify clarification interactions against the sealed intent. Store one JSONL row per case with `id`, `v1` and `v25`. Each arm carries `cart` as a SKU-to-integer-count map, `simulated_confirmed` as a boolean, `preparation_seconds`, `necessary_clarifications` and `unnecessary_clarifications`. Preserve exact leading-zero SKU strings. Record any verified wrong cart even if it was blocked before confirmation.
4. Score in the custodian’s environment. Compare first-pass strict accuracy, wrong products, wrong quantities, missing references, required and unnecessary clarification, final exact simulated orders and median operator preparation time. Automated interpretation latency is recorded separately from operator time. First-pass strict scoring follows the sealed evaluation definition. An order that requires a clarification can earn an assisted pass after a correct final confirmation.

```sh
python3 -B independent_review.py /secure/reviewed.csv /secure/sealed-cases.jsonl
python3 -B release_simulation.py /secure/input-only-case.json /secure/new-v25-observation.json
python3 -B release_evaluation.py /secure/sealed-cases.jsonl CASE_SHA256 /secure/new-results.jsonl \
  --assisted /secure/sealed-observations.jsonl --assisted-sha256 OBSERVATION_SHA256
```

The simulation console writes a real `SIM-` snapshot through the existing adapter in a disposable SQLite database after explicit operator confirmation. It does not create live workspaces. The scoring command accepts first-pass-only evaluation by omitting assisted arguments. Metadata and digests do not establish employee independence by themselves. The business custodian verifies that condition.

## Production integration requirements and owner actions

- [x] Preserve the frozen V2.5 and original teacher evidence. Leave paid teacher tools inactive and V1 live.
- [x] Exercise no-key deterministic ordering and the provider-off approval mechanism locally.
- [x] Block confirmation of pending replacements that could otherwise leave the stale SKU in the final snapshot.
- [ ] Owner assigns a label custodian and independent employee reviewers. Collect and seal at least 50 authentic anonymized orders and assisted responses. Do not mix acceptance records with development or learning evidence.
- [ ] Owner designates supervised operators and agrees on acceptance measures before opening the labels. Require zero wrong confirmed SKU/quantity outcomes and explicit handling of unresolved replacements, missed references and unsafe corrections. Review comparative first-pass, assisted completion and operator time before selecting a replacement engine.
- [ ] Owner verifies catalogue freshness, photo association and usage rights, exact SKU/account mapping, prices, stock semantics and review ownership. Provide separate staging credentials and written authorization before any external integration.
- [ ] For a protected remote pilot, implement authenticated customer and employee identities, role enforcement, secure sessions, controlled hosting, audit and monitoring, backup and recovery, accessibility and load checks. For any future ordering integration, require a staged idempotency and reconciliation contract and explicit owner approval for real order dispatch.

A browser session is adequate for supervised loopback use. It cannot substitute for customer and staff authorization in production. No production service was contacted and all order confirmations in this audit were simulated.
