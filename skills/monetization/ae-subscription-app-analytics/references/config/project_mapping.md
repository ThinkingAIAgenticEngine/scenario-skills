# Project Configuration Template

> **This is a read-only template for Step 01.** Resolve fields in the confirmed project, then record the verified mapping in `project_mapping_resolved.md` under the private run directory. A different project needs its own run and mapping.
>
> `{{event.xxx}}` / `{{prop.xxx}}` / `{{tag.xxx}}` are **business-concept placeholders**, not real field names.
> Leave anything uncertain blank — Step 01 will help discover it and the user will confirm it.
>
> Keep SQL implementation and customer field names out of the template. The confirmed field names belong in the resolved mapping.

---

## 1. Project identity

| Concept | Value | Notes | Example |
|------|-----|------|------|
| `{{project.id}}` | [to fill] | Analytics platform project ID | `1234` |
| `{{project.timezone}}` | [to fill] | Analytics timezone | `UTC0` |
| `{{project.app_name}}` | [to fill] | App name (used in the report title) | `Example App` |
| `{{project.platform}}` | [to fill] | iOS / Android / Both | `iOS` |
| `{{project.currency}}` | [to fill] | Currency | `USD` |
| `{{project.mode}}` | [to fill] | `single_project` / `cross_project` | `single_project` |
| `{{project.industry}}` | [to fill] | Tool / Content / Health / Other (selects the industry branch in methodology) | `Tool` |

## 2. Analysis window

| Concept | Value | Notes | Example |
|------|-----|------|------|
| `{{window.start}}` | [to fill] | Start date, format yyyy-MM-dd | `2026-08-01` |
| `{{window.end}}` | [to fill] | End date | `2026-10-31` |
| `{{window.as_of}}` | [to fill] | State judgment basis date (defaults to today) | `2026-11-01` |
| `{{window.cohort_start}}` | [to fill] | Cohort start date (may differ from the analysis window) | `2026-08-01` |

> ⚠️ Keep the analysis window at 180 days or less. Longer windows sharply increase the data volume for state machine and cohort analysis.

## 3. Subscription lifecycle events

> **Fill according to the "event structure" identified in Step 01:**
> - Single event + type property → record the subscription event and the exact discriminator values for each lifecycle role.
> - Split across multiple events → record the event for each applicable role. A missing state property is expected when the event itself identifies the role.
> - State snapshot or hybrid → record each source and its discriminator when applicable. Keep current-state values separate from event evidence of actual starts, payments, renewals, and refunds.
>
> **Leave unused rows blank.** Never guess a value just to "fill the table".

| Concept | Value | Notes | Applicable structure |
|------|-----|------|---------|
| `{{event.subscription}}` | [to fill] | Subscription main event (state distinguished by a property) | Single event / state snapshot |
| `{{event.subscribe_start}}` | [to fill] | Subscription start event | Multi-event split |
| `{{event.trial_start}}` | [to fill] | Trial start event | Multi-event split |
| `{{event.payment}}` | [to fill] | Verified successful payment event, with a filter if the event covers multiple outcomes | When payment evidence is needed |
| `{{event.renew}}` | [to fill] | Renewal event | Multi-event split |
| `{{event.cancel}}` | [to fill] | Cancellation event | Multi-event split |
| `{{event.refund}}` | [to fill] | Refund event (if separate from the subscription event) | Multi-event split |
| `{{event.app_start}}` | [to fill] | Launch / activation event (used for cohort and activation counts) | All |
| `{{event.app_install}}` | [to fill] | Install event (if present) | All |
| `{{event.ad_cost}}` | [to fill] | Ad cost event (used for CAC / ROI) | When ROI is needed |
| `{{event.attribution}}` | [to fill] | Attribution callback event (used for channel attribution) | When channel analysis is needed |

## 4. Property mapping

| Concept | Value | Belongs to | Notes |
|------|-----|------|------|
| `{{prop.sub_state}}` | [to fill] | Subscription or snapshot event | Exact source discriminator or reported state. May be inapplicable for a split source. |
| `{{prop.trial_flag}}` | [to fill] | Subscription event | Trial flag (may be left blank if the state property already encodes trial) |
| `{{prop.sku}}` | [to fill] | Subscription event | Product identifier (used for period resolution) |
| `{{prop.period}}` | [to fill] | Subscription event | Dedicated period field (may be left blank if the product identifier already encodes period) |
| `{{prop.entitlement_end}}` | [to fill] | Subscription or snapshot event | Verified service expiry for the current subscription cycle |
| `{{prop.grace_end}}` | [to fill] | Billing or snapshot event | Verified end of access during grace or retry, when applicable |
| `{{prop.entitlement_active}}` | [to fill] | Snapshot event | Verified access flag effective at the observation point |
| `{{prop.amount}}` | [to fill] | Subscription event | Amount |
| `{{prop.currency}}` | [to fill] | Subscription event | Currency (required when multi-currency) |
| `{{prop.channel}}` | [to fill] | User / event | Channel |
| `{{prop.campaign}}` | [to fill] | User / event | Campaign |
| `{{prop.country}}` | [to fill] | User / event | Country |
| `{{prop.app_version}}` | [to fill] | User / event | Client version |
| `{{prop.product}}` | [to fill] | User / event | Product (required when cross-project or multi-product) |

> ⚠️ **User property vs event property**: the same concept may exist on both sides, but with **different values**. A user property holds the *current* value; an event property holds the value *at the moment the event fired*. Prefer the event property for cohort and attribution analysis — using the user property projects the user's later state back onto history and introduces bias. When filling this in, note which side each value came from.

## 5. Lifecycle roles and state values

> Verify each source with scoped aggregated counts. Use event names as role evidence for split sources. For property-driven sources, verify each observed value and spelling variant. Record which evidence supports the lifecycle role and which describes current state.
>
> For a confirmed reference comparison, normalize lifecycle roles to `type` (`subscribe`, `renew`, `trial`, `payment`, `cancel`, `refund`, `grace`, or `snapshot`). Use `state` or `sub_state` for the mapped business state. Where available, project verified `entitlement_end`, `grace_end`, `entitlement_active`, `paid`, `refunded`, and `cancelled` for the same subscription cycle. Preserve unknown values and the effective timestamp.

| Concept | Value | Notes |
|------|-----|------|
| `{{enum.subscribe}}` | [to fill] | Value for first subscription |
| `{{enum.trial}}` | [to fill] | Value for trial start |
| `{{enum.renew}}` | [to fill] | Value for renewal |
| `{{enum.cancel}}` | [to fill] | Value for cancellation (**include every spelling variant**) |
| `{{enum.refund}}` | [to fill] | Value for refund |
| `{{enum.intermediate}}` | [to fill] | Value for intermediate states (leave blank if none) |
| `{{enum.state_mapping}}` | [to fill] | Full mapping: each enum value → `active` / `intermediate` / `cancelled` / `unknown` |

For renewal analysis, record a stable source ID and its verified project/event/filter, cohort path, ordinal field if available, subscription chain key, and deduplication key when available. Use the same source IDs in `C8_renewal_sources`.

## 6. Cohort source

| Concept | Value | Notes |
|------|-----|------|
| `{{cohort.source}}` | [to fill] | `user_tag` (preferred) / `event_min` (fallback; must flag the deviation risk) |
| `{{tag.cohort_date}}` | [to fill] | Cohort date tag name (required when source=user_tag) |
| `{{cohort.date_field}}` | [to fill] | Cohort date field (required when source=event_min) |

> ⚠️ Computing the cohort by taking the `MIN` over the event stream gives **different results** from the platform's user tag (measured differences reach 20%), and the event-stream approach will never reconcile with the platform tag. Prefer the tag.

## 7. Period resolution rules

| Concept | Value | Notes |
|------|-----|------|
| `{{period.source}}` | [to fill] | `sku_keyword` / `explicit_field` / `user_specified` / `fixed_days` |
| `{{period.trial_days}}` | [to fill] | Confirmed positive trial length in days (leave blank if no trial) |
| `{{period.trial_values}}` | [to fill] | Confirmed trial status values (`C9_trial_values` in the conventions file) |
| `{{period.trial_sku_keywords}}` | [to fill] | Confirmed trial SKU keywords (`C9_trial_sku_keywords`) |
| `{{period.keyword_map}}` | [to fill] | Ordered keyword → natural period for SKU-based resolution (`C9_period_keyword_map`) |
| `{{period.field_map}}` | [to fill] | Stored value → natural period for a dedicated period field (`C9_period_field_map`) |
| `{{period.user_map}}` | [to fill] | **Fill when source=user_specified**: the period rules given directly by the business side, where `*` is the global default and a specific product may override it |
| `{{period.fixed_map}}` | [to fill] | Natural period unit → positive day count for the fixed-days source (`C9_fixed_days`). Explain month-end drift to the customer. |

**`{{period.user_map}}` example** (used when the business side specifies it — **always fill natural periods, never day counts**):

```json
{
  "*": "month",
  "com.app.premium.yearly": "year"
}
```

> The example above means: monthly by default, `com.app.premium.yearly` billed yearly.
> If the business side says "we only sell monthly" → fill `{"*": "month"}` and stop.

> ⚠️ **Technical traps (cross-customer, non-negotiable)**:
> 1. Use calendar arithmetic for natural periods (week/month/quarter/year). Apply fixed day counts only for the confirmed fixed-days source.
> 2. **The trial check must be evaluated first** — trial product identifiers frequently contain the `week`/`month` keyword, and if evaluated later they get captured as a 7-day or 30-day period
> 3. Take the period from the user's **last** subscription event, not the historical maximum period
> 4. Users whose period cannot be resolved are labelled "unknown" and counted separately — **never folded into active or inactive**

## 8. Revenue and cost

| Concept | Value | Notes |
|------|-----|------|
| `{{revenue.basis}}` | [to fill] | Confirm `before_share` or `after_share` for each net-revenue scope |
| `{{revenue.share_ratio}}` | [to fill] | Confirm the fraction received when the recorded amount is before share |
| `{{revenue.refund_handling}}` | [to fill] | `negative`: refunds already in the revenue amount. `excluded`: subtract independently verified eligible refunds. |
| `{{revenue.tax_included}}` | [to fill] | Tax-inclusive / tax-exclusive |
| `{{revenue.mixed_types}}` | [to fill] | Paid mechanisms other than subscription (list them when monetization is mixed — they must be split out) |
| `{{cost.source_event}}` | [to fill] | Source event for ad cost |
| `{{cost.field}}` | [to fill] | Cost field |
| `{{cost.self_report_field}}` | [to fill] | Platform self-reported cost field (for feed-interruption comparison) |
| `{{cost.attribution_field}}` | [to fill] | Attributed cost field (for feed-interruption comparison) |

## 9. Judgment thresholds

> The following are **tunable defaults**. When the customer has an existing baseline or an industry benchmark, theirs wins.

| Concept | Default | Notes |
|------|------|------|
| `{{threshold.renewal_rate_healthy}}` | `60%` | Healthy line for first-period renewal rate |
| `{{threshold.churn_rate_warning}}` | `10%` | Warning line for cancellation rate |
| `{{threshold.trial_conversion_warning}}` | `30%` | Warning line for trial conversion rate |
| `{{threshold.payback_days_warning}}` | `90` | Payback period warning (days) |
| `{{threshold.small_sample_n}}` | `30` | Small-sample threshold: any grouped conclusion below this must be labelled "insufficient sample" |

## 10. Output

| Concept | Value | Notes |
|------|-----|------|
| `{{workspace_dir}}` | [to fill] | This project's private run directory, allocated as described in Working Directory in SKILL.md |
| `{{output.language}}` | `中文` | Report language. Every user-facing string is rendered into this language at runtime |
| `{{output.audience}}` | `Customer business stakeholders` | Report audience (drives terminology and level of detail; see `templates/output_variants.md` V6) |

---

## Mapping persistence

After the Step 01 summary confirmation, write the verified mapping only to `{{workspace_dir}}/project_mapping_resolved.md`. Both this template and `concept_candidates.md` are read-only package references.
