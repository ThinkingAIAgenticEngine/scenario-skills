# Arithmetic helper contract

Requires Python 3.9+ standard library only. Resolve paths relative to the installed skill directory; do not use an author's machine path. It reads one UTF-8 JSON file and prints JSON to stdout. It never modifies input or accesses the network. Save stdout only to an authorized new output file.

```sh
python3 scripts/reconcile.py --input assets/synthetic-invoice.json
```

For real work, replace the example input path with the current authorized normalized JSON file. When using a platform-hosted skill, first retrieve the script and required assets using the host's supported skill-file access, then run them in an authorized workspace. If script execution or retrieval is unavailable, disclose that limitation; do not claim the helper ran.

Required keys: `item_id` and `currency` as nonempty strings; `precision` as integer 0..6; `rounding` as ROUND_HALF_UP or ROUND_HALF_EVEN; `tolerance` as a nonnegative decimal string; `lines` as a nonempty list. Each line has `quantity`, `unit_price`, `amount` (decimal strings or null), and `basis` (net, unknown, or null). Top-level `subtotal`, `tax`, `total` are decimal strings or null. `adjustments` is a list of signed decimal strings or null. An empty list means explicitly no adjustments, never an unknown list. Use a decimal point when a fractional part is present; integer strings are also valid. Do not include currency symbols or separators. Negative values are allowed for supported credit items. Non-finite numbers, overly large decimals, and numeric JSON amounts are rejected.

This helper supports per-line rounding of quantity times net unit price, comparison to printed net line amounts, sum of printed net lines versus printed subtotal, and subtotal plus signed adjustments plus explicit tax versus printed total. Difference means calculated minus printed. It compares absolute difference to the supplied tolerance: abs(difference) <= tolerance passes, including equality; abs(difference) > tolerance fails. In the report, retain the signed difference for direction and display its absolute value for the comparison. It does not calculate statutory tax or infer inclusive-price treatment. Normalize other pricing models only with explicit supporting evidence; otherwise use unknown and retain a manual-review requirement. Keep source mapping in the report beside the JSON input.

Read `checks` for per-check PASS, FAIL, or NOT_ASSESSED. Overall status is FAIL if any explicit mismatch exists; otherwise INCOMPLETE if any check lacks input; otherwise PASS. A passed subtotal/total does not override a failed or unassessed line check. Exit code 0 means processing succeeded, including FAIL/INCOMPLETE business outcomes; exit 2 and INPUT_ERROR means invalid/unreadable input. Never interpret exit code 0 as approval. Fix schema from source and rerun; do not change numbers just to get PASS.

The asset is wholly synthetic: 4 times 12.50 equals 50.00, with explicit zero tax and no adjustments, producing arithmetic PASS. UNIT-A is a fictional unit, and the supplied tolerance/rounding are example settings, not a customer policy. Arithmetic tests do not test OCR quality, authenticity, duplicate handling, or AE deployment.

Canonical decimal strings use ASCII digits, an optional leading minus, and an optional decimal point followed by digits. No grouping separators, underscores, spaces, plus signs, exponent notation, or leading zeroes on multi-digit integer parts are accepted. Normalize only when the source convention is known, preserving the raw value and transformation in the report. Duplicate JSON keys at any level are rejected, not overwritten.

Map UNKNOWN or CONFLICT monetary fields to JSON null, preserving raw evidence and the reason in the report. Never pass the literal string UNKNOWN, choose one conflicting value, or replace missing amounts with zero. For adjustments, null means unknown; [] means explicitly none. This numeric normalization does not apply to invoice numbers: preserve their leading zeros as strings.
