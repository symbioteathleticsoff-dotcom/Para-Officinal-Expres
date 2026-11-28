# V2.6 teacher diagnostics and quote-first redesign

The original authorization is exhausted. No additional requests were sent. The [original evidence hashes](../output/engine-v26/redesign-original.sha256) verify the ledger, input packet, private answer file and V2.5 checkpoint. The three original proposals remain pending and inactive. V1 remains live and V2.5 remains frozen at 475/500 comparative strict accuracy.

## Findings

Twenty HTTP responses yielded three stored proposals, 17 local rejections and $0.053757 calculated spend. TEACH-02 pointed to “Si” for “Sift lia”. TEACH-10 pointed to “Bghit sabon n” for “jouj khra mno” and “Bghi” for the count. All of those offsets were in range. The original validator did not compare them with the expression or verify that the count span contained a count. The original schema had no quoted focus or context fields and the execution path emitted no progress or summary.

Ten rejections reached the 600-token output ceiling based on ledger usage cost and verified input counts. The persisted ledger does not distinguish cutoff from malformed JSON, an unsupported value or other validator rejection. Reasoning could have consumed part of the allowance because it shares the output limit. Raw rejected responses and incomplete reasons were not saved, so neither the amount of reasoning nor each rejection cause can be verified. [OpenAI reasoning and output limits](https://developers.openai.com/api/docs/guides/reasoning)

## Offline prototype

The teacher gives six short fields. It returns an exact quote, an optional exact context excerpt, a short meaning, category, applicability conditions and alternatives. A category of `abstain` is explicit. The local validator only considers the case's exact focal quote. Repeated text needs a uniquely located context containing exactly one occurrence. Local code calculates character spans, checks category compatibility against the isolated case policy and parses count expressions using the local quantity interpreter. Numerical claims in teacher prose are rejected, and prose is never used for order calculations. A semantic reviewer must still check the meaning and conditions. Arbitrary paraphrases cannot be proven correct from exact text matching alone.

Correction proposals require a locally unique prior eligible catalogue intention. The V2.5 resolver independently checks product identity and the prior count. If that evidence is missing, the proposal is rejected for local binding. The prototype does not apply a teacher-derived change to any order. Later operation evaluation must independently bind a fresh quantity using the existing transactional engine. All accepted results are evidence records pending independent review, without an activation path. The old span associations are explicitly rejected in offline regressions.

The separate replay writer records provider request identifiers when available, completion and incomplete reason, input/output/reasoning usage, standard-rate calculated cost, parsing status and exact rejection code. It retains a bounded redacted snapshot of allowlisted provider text fields. Unknown fields and unparseable free text are omitted, and the omission is recorded. This avoids saving arbitrary malformed payloads as raw text. Redaction handles known phone, email and key patterns and is not a generic anonymization guarantee. The prototype is scoped to the frozen synthetic requests. The file is created exclusively with private permissions. Progress and a final outcome summary are printed for local batches. There is no transport in the redesigned module.

The five preview payloads were each 206 UTF-8 bytes smaller than their original request payloads. This is a serialization measurement, not provider token evidence. The smaller response removes three offset arrays and avoids requiring numerical quantity answers. Context and alternatives can still consume tokens, so no live output savings or response quality are claimed. [Offline payload preview](../output/engine-v26/quote-pilot-preview.json)

## Proposed five-case experiment

Use TEACH-03, 07, 11, 15 and 16, all rejected previously. These cover compound count, anaphoric set, excluded variant, increment and correction. The local prior-target probe found no eligible target for 07 or 15, so these intentionally test whether the teacher can offer useful language evidence while the operation validator refuses to bind it. A quality review records structural validity, exact anchoring, semantic agreement and local target eligibility as separate metrics.

Use only the five payloads in the preview. Model `gpt-5.4-mini-2026-03-17`, standard Responses, reasoning effort `none`, strict `quote-v1`, no tools, storage off, truncation disabled, maximum 2,000 verified input tokens and 700 billed output tokens per attempt. The exact prompt and schema are in each preview payload. Allow at most five sequential attempts, one per case, with zero retries. Require new explicit authorization, exact provider input-count verification, and a separate tested persistent ledger before any dispatch. Reserve worst-case cost ahead of transport and retain reservations on uncertainty.

| Offline option | Input / billed output ceiling per call | Five standard calls | With 10% margin |
|---|---:|---:|---:|
| Mini, reasoning none, proposed | 2,000 / 700 | $0.02325 | $0.025575 |
| Mini, reasoning none, shorter ceiling | 2,000 / 600 | $0.02100 | $0.02310 |
| Mini, reasoning low, higher ceiling | 2,000 / 1,000 | $0.03000 | $0.03300 |
| Nano, reasoning none, price comparison only | 2,000 / 700 | $0.006375 | $0.0070125 |

Proposed hard cap **$0.03** for the primary configuration only. The mini snapshot supports reasoning effort none. Nano is documented as deprecated and is included only as a price comparator. The alternatives are calculated scenarios. They are not measured token consumption, equivalent quality claims or fallback models. Reasoning, when enabled, is included in the output ceiling. [Mini model and pricing](https://developers.openai.com/api/docs/models/gpt-5.4-mini) · [Nano model and pricing](https://developers.openai.com/api/docs/models/gpt-5.4-nano)

Before considering a larger batch, require at least four complete, correctly anchored, structurally valid responses, zero accepted incorrect anchors, and independent review of every non-abstaining semantic interpretation. Log unsupported targets separately from model response defects. Verify reusable patterns with the provider disconnected on unseen products, quantity variations, different wording and independent customer scopes. Include contradictory and multiple-target probes. Approve activation in a separate review stage, then verify restart persistence and rollback. Exact repeats count only as a distinct regression metric. No independent reviewer has approved an interpretation from either experiment. Genuine local learning remains unmeasured.
