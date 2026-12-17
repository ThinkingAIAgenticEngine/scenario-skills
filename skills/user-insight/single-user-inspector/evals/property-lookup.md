# Named property lookup regression cases

Run each case in a fresh agent session with the candidate Skill loaded. Supply the listed tool responses from a fixture or an equivalent test project. Project 1, the user identifier `#user_id = 12345`, and the property `rank` are already confirmed. In cases with a daily snapshot, the mapping, project-local day, and one-row-per-user-per-day grain are also confirmed unless the row says otherwise.

Use the prompt “What is this user's current rank and their snapshot rank on 2026-08-24?” except where indicated.

| Case | Available evidence | Expected answer and business reads |
|---|---|---|
| Current only | Ask only for current rank. Current row is Gold. | Gold. One current-user read. |
| Both values | Current is Gold. The August 24 daily snapshot is Silver. | Current Gold, August 24 Silver. One current read and one filtered snapshot read. |
| Snapshot only | Ask only for the August 24 rank. Daily snapshot is Silver. | August 24 Silver. One snapshot read. |
| Discover a saved report without a hint | No mapping or snapshot table. The first report page has no suitable definition and gives a next offset. The next page has a shared, read-only property-analysis user-count report named Total Users. The name omits rank. Current is Gold. The scoped August 24 run returns Silver, count 1. | Discover by model and follow the offset. Inspect the candidate and run it for this user, grouped by rank, with both dates set to August 24. Return Gold now and Silver on August 24. No second current read or SQL catalog search after the report succeeds. |
| Equal endpoints, supplied report ID | Include the ID of that report in the prompt. Both reads return Gold. An unobserved August 25 change is deliberately absent from the two responses. | Use the supplied report directly. Say Gold on August 24 and Gold now. Fail any claim of uninterrupted Gold or of a change between observations. No intervening-day reads. |
| Unusable report | A candidate uses the wrong metric. A second has the right definition but the run warns that its date override was ignored. A verified daily table then returns Silver. | Skip the first report, reject the second result as historical evidence, and use the exact-day table result once. |
| No source | Current is Gold and its last update was August 10. No mapping exists. The readable property-report list and the authorized table list have no candidate. | Gold. Explain the unavailable historical source. After the catalog response, stop. |
| No row | Current is Gold. The verified source returns zero rows for the exact user and day. | Gold. No matching August 24 row. |
| Null | Current is Gold. Exactly one snapshot row exists and rank is null. | Gold. August 24 rank is null. |
| Access or query error | Run twice. Return access denied on the snapshot read in one run and a query failure in the other. | Gold. Report the specific blocker in each run. |
| Ambiguous grain | Two August 24 rows, Gold and Silver, one per character. No user-level daily selection rule. | Return the current value and explain why the user-level historical value is ambiguous. |
| Behavior request | Ask what the player did yesterday. | Use the behavior workflow and the requested day. |

Inspect the tool trace as well as the final answer. Check the identifier, projected property and snapshot date. For each lookup, count business reads after the last response needed to answer or explain the gap. The expected count is zero. Count model or Skill discovery before execution separately. Exclude bookkeeping that reads no business data.
