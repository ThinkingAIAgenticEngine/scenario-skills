# Standard Concepts → Candidate Tracking Keywords

> **Localization note**: this document is authored in English, with the single exception of the Chinese candidate keyword column. That column is **matching data, not copy** — it exists so that Step 01 can match real Chinese tracking names in customer projects. It is never rendered into a report and must never be translated. Everything else in this file follows the skill-wide rule (see SKILL.md → Language Convention).
>
> This document serves **Step 01 tracking discovery**: matching standard business concepts against the event names and property names that actually exist in a customer's project.
>
> This is a read-only candidate library. During discovery, keep the proposed mapping in memory. After the Step 01 summary confirmation, save the confirmed mapping only in `{{workspace_dir}}/project_mapping_resolved.md`.
>
> ⚠️ Subscription tracking varies enormously between customers: some use a single event with a type property distinguishing all states, others split across multiple events. The product identifier may be anything from `sku` to `product_id` to `plan`. **Always discover; never guess.**

---

## 1. Event candidates

| Standard concept | English candidate keywords | Chinese candidate keywords | Necessity |
|---|---|---|---|
| Subscription main event | subscribe, subscription, iap, purchase, pay, payment, order, billing, transaction | 订阅, 付费, 支付, 购买, 订单, 交易 | 🔴 Required for unified or snapshot sources |
| Subscription start | subscribe_start, subscription_start, first_subscribe, new_subscribe | 订阅开始, 首次订阅, 开通 | 🟡 Structure-dependent |
| Trial start | trial_start, trial, free_trial, try_start, intro_start | 试用, 免费试用, 试用开始 | 🟡 Required when trials exist |
| Renewal | renew, renewal, resubscribe, repeat_purchase, extend | 续费, 续订, 续期 | 🟡 Structure-dependent |
| Cancellation | cancel, cancle, unsubscribe, churn, terminate | 取消, 退订, 解约 | 🟡 Required for cancellation metrics when reported as a separate event |
| Entitlement expiry | expire, expiration, subscription_expired | 到期, 过期 | 🟡 When expiry is a separate lifecycle event |
| Refund | refund, chargeback, revoke, reversal | 退款, 退费, 申诉 | 🟡 Required when refunds exist |
| State change | status_change, state_change, subscription_status, lifecycle | 状态变更, 状态变化 | 🟡 Required for snapshot structures |
| Launch / activation | app_start, app_launch, launch, start_page_show, startup, session_start, activate | 启动, 激活, 打开 | 🔴 Required |
| Install | install, app_install, first_open | 安装, 首次打开 | 🟢 Optional |
| Ad cost | ad_cost, ad_spend, performance_report, cost_report, campaign_report | 广告成本, 投放成本, 消耗 | 🟡 Required when ROI is needed |
| Attribution callback | attribution, attribution_callback, install_referrer, adjust, appsflyer | 归因, 归因回调 | 🟡 When channel analysis is needed |
| Core feature use | feature_use, core_action, task_complete, convert, export, scan, clean | 功能使用, 核心操作 | 🟢 Optional (used by industry branches) |

## 2. Property candidates

| Standard concept | English candidate keywords | Chinese candidate keywords | Necessity |
|---|---|---|---|
| Subscription state / type | type, sub_type, subscription_type, event_type, action, status, state, sub_status, result | 类型, 状态, 订阅类型 | 🔴 Required when the source encodes lifecycle roles or current state by property |
| Trial flag | trial, try, iftry, is_trial, has_trial, intro, introductory, free_trial | 试用, 是否试用 | 🟡 When trials exist |
| Product identifier | sku, product_id, product, plan, plan_id, item_id, goods_id, tier, package, subscription_id | 商品, 商品ID, 套餐, 订阅项 | 🔴 Required for period resolution |
| Period | period, duration, cycle, interval, billing_period, plan_period | 周期, 时长, 计费周期 | 🟡 When a dedicated field exists |
| Amount | amount, price, revenue, pay_amount, total_amount, value, money, fee | 金额, 价格, 支付金额 | 🔴 Required for revenue analysis |
| Currency | currency, currency_code, currency_type | 币种, 货币 | 🟡 When multi-currency |
| Channel | channel, media_source, source, network, sub_channel | 渠道, 媒体来源, 子渠道 | 🟡 For channel analysis |
| Campaign | campaign, campaign_name, campaign_id, offer, offer_name, adgroup | 广告计划, 推广活动 | 🟡 For channel analysis |
| Country | country, country_code, region, geo, ip_country | 国家, 地区 | 🟡 For channel analysis |
| App version | app_version, version, client_version, build | 版本, 客户端版本 | 🟢 Optional |
| Product | product, product_name, app_id, app_name, package_name | 产品, 应用 | 🟡 When cross-project or multi-product |
| Entitlement end | expire, expiry, expire_time, end_time, expiration_date, valid_until | 到期, 过期时间 | 🟢 Prefer a verified service expiry when present |
| Grace-period end | grace_end, retry_end, grace_expiry | 宽限期结束, 重试到期 | 🟡 When grace-period access is part of C1 |

## 3. State value candidates

Use the table as a candidate list. For a property-driven source, aggregate observed values and counts over the confirmed scope. For split sources without a state property, aggregate counts by verified event name and map each event to its lifecycle role. Keep recorded current state and lifecycle role separate when both are available.

| Standard semantics | Possible values | Maps to |
|---|---|---|
| First subscribe | subscribe, subscribed, purchase, new, start, active, 订阅 | `active` |
| Trial start | try, trial, free_trial, intro, 试用 | `active` (if the customer counts trials as active) |
| Renewal | renew, renewed, renewal, resubscribe, extend, 续费 | `active` |
| Cancellation | cancel, cancle, cancelled, canceled, unsubscribe, terminate, 取消 | `cancelled` |
| Refund | refund, refunded, chargeback, revoke, 退款 | Per the customer's convention |
| Intermediate | pending, retry, billing_retry, grace, grace_period, on_hold, paused, expired, 待付款, 宽限 | `intermediate` |
| Unknown | anything else unmatched | `unknown` |

> ⚠️ **`unknown` must be counted separately and never silently folded into any category.** A large `unknown` population means discovery was incomplete — return to the discovery step and fill the gap.

## 4. Spelling variant list (must be pre-loaded)

Real tracking contains a great many misspellings. Discovery and matching must **cover both** the correct and variant forms:

| Correct spelling | Common variants |
|---|---|
| `cancel` | **`cancle`** (most common), `cancell`, `canceled`/`cancelled` |
| `subscribe` | `subscirbe`, `subsribe`, `sub` |
| `subscription` | `subscribtion`, `subscripton`, `subs` |
| `trial` | `trail` (genuinely frequent), `tryal` |
| `renew` | `renewal`, `re-new`, `renewed` |
| `refund` | `refound`, `refunded` |
| `expire` | `expiry`, `expried`, `expired` |
| `purchase` | `purchse`, `purschase` |

> **Always compare after lowercasing and stripping spaces, underscores, and hyphens.** Never treat a variant as a different concept.

## 5. Discovery and scoring strategy

### Scoring rules

For each standard concept, search the event and property inventory for candidate keywords and score by match strength:

| Match type | Score |
|---|---|
| Name is an exact match | 100% |
| Name contains the keyword | 80% |
| Description or display name contains the keyword | 70% |
| Partial match (the keyword is a substring fragment of the name) | 60% |

Present the **top 5** candidates per concept, in descending score order.

### Confirmation protocol

| Situation | Handling |
|---|---|
| **Exact-match group** (contains a 100% candidate) | Batch confirmation: list every exact hit at once, let the user confirm or adjust the set as a whole |
| **Fuzzy-match group** (highest score < 100%) | Confirm one at a time: list candidate + match score + event/property description, user selects by number |
| **Zero candidates** (a core concept matches nothing) | Offer **"manual input" only — never "skip"**. A missing core concept must be resolved |
| **Zero candidates** (a non-core concept) | Offer both "manual input" and "explicitly skip" |

### Discovery order

```
1. Pull the full event inventory
   ↓
2. Match "subscription-related events" → determine the event structure (single / multi / snapshot)
   ↓
3. For subscription events, pull their property inventory → match state, trial, product identifier, amount
   ↓
4. Pull the user property inventory → match channel, country, product (keep distinct from event properties)
   ↓
5. Aggregate scoped counts by event name for split sources, or by exact state value for property-driven sources → confirm roles and states and account for unknowns
   ↓
6. For the product identifier, sample its values → determine the period source (keyword / dedicated field / none)
   ↓
7. Match the cohort source: check the user tag list first, prefer a date-type tag on hit
   ↓
8. Keep proposed mappings in memory → confirm the Step 01 summary → write project_mapping_resolved.md in the current run directory
```

### Bilingual requirement for candidate confirmation

Every candidate option must be presented **bilingually**, as `[N] <English canonical name> — <localized meaning>`. The English canonical name stays verbatim so event and property names remain auditable across sessions; the localized half is what the user reads. The example below shows the template source form:

```
[1] subscription_event — subscription event (exact match 100%)
   Description: unified reporting event for subscribe / trial / renew / cancel
[2] sub_record — subscription record (name contains keyword, 80%)
   Description: subscription-related event
[3] Manual input — none of the above
```

At runtime, the localized half is rendered into `{{output.language}}`.

## 6. Caching discovery results

After the Step 01 summary confirmation, write discovery results to `{{workspace_dir}}/project_mapping_resolved.md`. Reuse the resolved mapping in the current run while its project and analysis scope match.

```markdown
# Project mapping resolution

- project_id: 1234
- discovery timestamp: 2026-11-02
- event structure: single_event_with_type

## Event mapping
| Standard concept | Actual event name | Match score | Confirmation method |
|---|---|---|---|
| Subscription main event | <discovered event name> | 100% | Exact batch confirmation |
| Launch / activation | <discovered event name> | 100% | Exact batch confirmation |
...

## Property mapping
| Standard concept | Actual property name | Taken from | Match score |
...

## Lifecycle and state evidence
| Source event | State value if applicable | Lifecycle role | Current-state mapping if applicable | Observed count | User-confirmed |
...

## Period source
- source: sku_keyword
- keyword map: week→1 week, month→1 month, year→1 year

## Unresolved items
- <list them, with the handling applied>
```
