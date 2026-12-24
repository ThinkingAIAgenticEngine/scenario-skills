# Final output contract

Deliver a localized Markdown report, the complete JSON, and a `sequences/` directory beside the Markdown when there are findings. Use a fresh directory for every run. Keep raw account and device identifiers in the authorized workspace.

## Six sections

1. **Findings** — State the date window, binding conclusion, distinct account and pair counts, verified causes, unresolved accounts, excluded count and server audit coverage. `No ID binding issues found` applies only to a successful empty result within the covered scope. Count all split accounts and pairs regardless of attribution. For zero post-fix account events, report `INSUFFICIENT_DATA` and `Insufficient data to verify the fix`.
2. **Split accounts and causes** — Merge each account's visitor IDs and their user IDs on one row. Include account-side user ID, registration time, evidence status, cause events, window scenario and reporting source. Group by cause event or evidence status, prioritize Scenario 1 and show at most five accounts per group. Include every finding in JSON. Keep accounts excluded from attribution and their evidence separately in `excluded_accounts`, including when every account is excluded.
3. **Server events missing visitor IDs** — Show event, library, data source, device if available, count, example account and first/last missing timestamps. A verified client-only window states `No server events. Audit does not apply` with null audit counts. Distinguish missing device metadata from zero affected devices.
4. **Recommended fixes** — For verified missing visitor IDs use the client `getDistinctId` and server propagation steps. For unresolved findings request the missing evidence. Historical data stays unchanged.
5. **Recheck** — State the strict post-fix registration boundary for new accounts and event-time boundary for server gaps. The fix timestamp itself is excluded. Do not equate a skipped audit with a passed audit.
6. **Verify event sequences** — Include an example generated query and UTC0/200-row caveat when findings exist. Otherwise explain that no SQL files are needed.

## Evidence and files

Only `server event missing a visitor ID` and `user property write missing a visitor ID` are confirmed cause labels. The [evidence rules](method.md) keep `insufficient evidence for attribution` in findings with a reason and an empty `problem_types` array. Empty lookups alone cannot establish a property write. Client-only missing-ID batches and batches already carrying visitor IDs are counted separately when no verified cause exists.

The generator writes exactly one SQL file for every account in `findings`, including unresolved accounts and those omitted by the Markdown display limit. Use each finding's `sequence_file` field for its safe filename. The output validator recomputes the JSON, Markdown and expected SQL. Missing, extra, empty or mismatched SQL files fail validation.
