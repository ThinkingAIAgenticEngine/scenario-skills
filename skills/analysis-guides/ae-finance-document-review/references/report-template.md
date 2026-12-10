# Report contract

Respond in the user's language using the requested format. Small extraction tasks can use one table plus a coverage note; large batches can use linked detail tables.

1. Scope: requested mode, entity/period if relevant, files received/read/unreadable, items identified, rule versions, and actual tools used.
2. Summary: extraction complete/partial; unresolved items; confirmed and potential duplicate amounts separately by currency. No cross-currency total without a documented conversion basis.
3. Fields: item ID, source file/page/row, field, raw value, normalized value, field status, and review note.
4. Calculations when requested: calculation ID, item, formula, source inputs, decimal precision, rounding, tolerance and its source, calculated value, printed value, calculated-minus-printed difference, PASS/FAIL/NOT_ASSESSED.
5. Duplicates when reviewed: group, all source IDs, match evidence, conflicts, candidate/confirmed copy status, and pending action.
6. Decisions when requested: item, terminal outcome, all findings, supported route/code, suggested responsible role or confirmed owner, next action, and completion evidence required.
7. Coverage: input-to-item mapping, unsupported files, skipped checks, unresolved rules and extraction ambiguities, and self-check result.
8. Boundary: authenticity NOT_VERIFIED unless a separately authorized verification actually ran; `EXTERNAL_WRITE=NOT_EXECUTED`.

Prioritize actual mismatches and blocking evidence gaps; quantify impact only where supported. To verify, the reviewer opens the cited source location, checks the transcription, reruns the stated formula using the same rounding and tolerance, and reviews duplicate evidence and current policy. Re-run affected checks when an input or policy changes; do not reuse the old result.

## Numerical and identity wording checks

- Report the signed difference as calculated minus printed, and compare its magnitude with tolerance: PASS when abs(difference) <= tolerance, FAIL when abs(difference) > tolerance. Equality is within tolerance. For example, a difference of -1.00 with tolerance 0.00 must be written as abs(-1.00) = 1.00 > 0.00, never -1.00 > 0.00. Apply this consistently to summaries, tables, and explanations; missing inputs remain NOT_ASSESSED.
- If any invoice number is unreadable, masked, or conflicting, do not summarize all numbers as different, all identities as distinct, or duplicate risk as eliminated. State which readable identifiers differ and which remain unknown. It is valid to say no duplicate group was identified from the available evidence while retaining the unresolved identity gap; do not create a duplicate hold solely because a number is unknown. When identity gaps prevent a complete duplicate assessment, potential duplicate exposure is NOT_QUANTIFIED, not zero, none, or eliminated. Report the face value of affected records separately if known; it is not a quantified duplicate loss.
- Re-read the full final report, including its summary, against field statuses and calculation results. Correct contradictions before delivery. A summary must not silently upgrade UNKNOWN to a confirmed distinction or remove a limitation stated in the detail.
