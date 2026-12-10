# Batch coverage and totals

Before a reviewed batch summary, run the supplied validator with the actual source-to-item mapping:

```sh
python3 scripts/summarize_batch.py --input batch-map.json
```

Resolve the script relative to the skill directory. Python 3.9+ standard library is sufficient. The companion reconcile.py must remain in the same scripts directory. This tool reads JSON and prints JSON, without network or source mutation. Exit 0 means the mapping is structurally consistent, not that invoice identities or accounting decisions are certified; exit 2 means INPUT_ERROR. Correct the mapping from evidence, then rerun; never invent an item to satisfy validation.

Input object:
- sources: nonempty list of source_id (unique nonempty string), read_status (READ, PARTIAL, UNREADABLE), role (invoice, support, unknown).
- items: list of item_id (unique nonempty string), source_ids (nonempty list of known source IDs), total (canonical decimal string or null), currency (string or null), outcome (DUPLICATE_HOLD, HUMAN_REVIEW, JUDGMENT_CALL, ROUTE_RECOMMENDATION, NOT_ASSESSED). Multiple source IDs for one item additionally require mapping_evidence, explaining why they describe the same transaction.

One physical source can map to several items. Confirmed copies of one invoice map to the same item, not separate items with duplicated totals. An unreadable source remains in sources but must not become an invented item without readable evidence. Input text describing several files is one actual supplied text file plus several declared source records; distinguish those levels in the report.

The validator returns source_count, known_item_count, outcome_counts, unreadable_source_ids and non-overlapping item_totals_by_currency_and_outcome. Each currency/outcome bucket separates positive_face_value and negative_face_value; do not offset credits against unrelated invoices or use a signed net as duplicate exposure. All known readable invoice sources must be mapped. PARTIAL coverage means unreadable/partial or unclassified sources, or unknown amount/currency exists. COMPLETE means inventory coverage only, not verification or approval. Keep pending duplicate candidate items in DUPLICATE_HOLD and report their combined face value as uncertain exposure; do not call it a deduplicated transaction total. Unknown amounts are excluded and explicitly limit totals.

Compare source_count to the unique source inventory, not the count of pages or rows. Compare known_item_count to the number of unique transactions after confirmed copy mapping. Sum outcome counts to known_item_count. Each known item amount appears in one status bucket only. Do not add a separate potential-duplicate subtotal to the same status subtotal again.

When the helper is unavailable, perform the same checks using available exact-decimal code and retain inputs and formulas; otherwise label batch totals and coverage verification NOT_ASSESSED. Read the generated summary artifact back and compare it to these calculated values.
