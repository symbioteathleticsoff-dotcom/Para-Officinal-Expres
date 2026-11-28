# Blind customer evaluation protocol

Use new, anonymized customer requests collected with permission. A reviewer who has not seen engine outputs should verify source product spans, explicit count spans, correction targets, intended product variants and genuine ambiguities. Record independently verified catalogue identity using exact string SKUs. Keep ambiguous and incomplete requests in the sample. Preserve the original wording after redaction. Group repeated requests by customer or source when drawing the split. Report the mix by language, order length and operation type.

Use the existing Phase 12 employee template for request-level labels and hold out at least 50 reviewed requests. The custodian should retain the frozen answer file and SHA-256 separately from the development workspace. Use a separate annotation file for spans and operation links. The custodian can run the existing `independent_review.py` freeze and evaluate commands on loopback with an isolated store. See [the existing independent evaluation steps](LANGUAGE_PHASE12_ACCURACY.md).

Score first-pass complete orders and safe clarification using the frozen request and labels. Then replay the same questions with an employee who records the corrections and final resolved choices in a separate result file, keyed only by anonymized case ID. Report assisted exact SKU and quantity separately, including the number of unresolved requests, abstentions, questions and manual actions. Do not score assisted accuracy when independent follow-up is absent. Never treat benchmark answers or customer identity as routing features.

No labels or authentic customer requests were supplied for this cycle. The nine synthetic controls are development coverage and are separate from this collection.
