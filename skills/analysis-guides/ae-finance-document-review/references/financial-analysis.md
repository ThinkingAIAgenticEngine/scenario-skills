# Optional business analysis and period-close review

Use this branch only when requested. Preserve supplied entity, period, currency, units, consolidation scope, eliminations, accounting basis, and source completeness. Missing detail allows summary analysis, not claims of transaction-level verification. Ask only for gaps material to the requested conclusion.

## Business analysis

1. Build a metric mapping: business meaning, formula, numerator/denominator, dimensions/grain, time basis, source field/type/value range, refresh frequency, owner if known, and definition version. Show conflicting definitions side by side; do not modify a metric system.
2. Recalculate applicable revenue, cost, profit, cash flow, budget variance, and historical comparisons using reproducible decimal calculations. Match periods and scope before comparing. Missing values are not zero. Growth from a zero base is undefined. Aggregate ratios from summed numerators and denominators, never mean subgroup ratios.
3. Test relevant statement relationships, such as assets versus liabilities plus equity and opening cash plus movements versus closing cash. State missing components. Separate definition changes, data problems, and business changes.
4. Use current supplied thresholds. Without them, label candidate anomalies and rank known monetary impact; do not invent a corporate alert. Break down supported dimensions such as product, region, business line, and period. Correlation is not a root cause; provide alternatives and evidence needed to distinguish them.
5. Report finding, amount or metric impact, source, possible explanation, validation action, suggested owner role, and recheck metric. Revenue is not receipts; profit is not operating cash flow. No guarantee of improved performance, fraud detection, or audit acceptance.

Synthetic arithmetic examples: revenue 100 and 300, costs 60 and 270 yield revenue 400, cost 330, profit 70 and margin 17.5%, not 25%. If the second cost is missing, total margin is unverified. Actual revenue 400 versus budget 500 yields -100 and -20%, without implying a policy breach. Profit 70 alone says nothing about net cash movement.

## Period close

Check only requested payroll summaries, intercompany balances, accruals, and FX conversions. Keep both entities, accounting periods, original currencies, values, and evidence. Never subtract different currencies directly. Conversion requires approved rate, effective date, direction, and source; show original-currency and converted differences separately. Accrual formula, recognition period, reversal arrangement, and accounts come from supplied policy.

Each control is PASS, FAIL, or NOT_ASSESSED with evidence. Overall FAIL if any explicit inconsistency exists; otherwise INCOMPLETE when key scope is not assessed; PASS only if agreed scope is covered with no unresolved exception. An arithmetic match is not a posted elimination.

Synthetic example: one side is 120 UNIT-A, the other 100 UNIT-B. Without a rate the comparison is NOT_ASSESSED, never a difference of 20. With a supplied example rate of 1 UNIT-B = 1.20 UNIT-A, converted balances match, but no posting has occurred.

Do not give unsupported legal/tax conclusions. If current statutory treatment is requested, obtain current authoritative sources for the relevant jurisdiction or report that the treatment is unverified. Return to Step 5 for output verification.
