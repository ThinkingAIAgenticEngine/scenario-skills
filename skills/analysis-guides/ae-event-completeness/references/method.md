# Event-completeness Rules: Category-framework Driven (v1.0)

## 1. Overall Flow

Inventory assets → identify category (may stay tentative) → apply framework → compare for verdicts → graded suggestions (events + user properties) → structural volume analysis.

1. **Inventory project assets**: existing events + event properties + user-table properties, plus in-window trigger counts, distinct users, and source breakdown.
2. **Identify the product category**: asset semantics × the `assets/knowledge/category-detection.md` signal library, user-confirmed; when undetermined, enter the undetermined state (non-blocking, narrows suggestion scope).
3. **Load the category event framework**: `assets/knowledge/frameworks/<category>.json`, two layers — generic skeleton (base-game / internet-app) + category extension (`extends` inheritance); the undetermined state loads only the skeleton.
4. **Compare**: map actual assets to framework scenarios, yielding per-scenario/metric support (supported/partial/unsupported).
5. **Suggest**: gaps ordered by tier (base > metric > category-specific > advanced), distinguishing "planned but unreported" (investigate) from "not in plan" (suggest new); user-property suggestions come from `assets/knowledge/user-properties.md`, missing only; when assets are complete, state "no additions needed" explicitly.
6. **Structural volume analysis**: the three structural anomaly types (§5.1) + facts; business-expectation judgments are marked pending confirmation.

## 2. Product-type Identification

- Evidence sources: project name/notes + actual event-name semantics (e.g. draw_card/hero_upgrade → card game; order/cart → e-commerce).
- The Agent proposes a category and **the user must confirm** before the framework loads; the user's word overrides.
- When the confirmed category has no framework file, degrade: use user-provided or plan-inferred scenarios and note the missing framework in the report. Never invent framework content.

## 3. Category Framework Structure

Frameworks have two layers (distilled from the customer plan library; see each framework file's `source` field):

- **Generic skeleton** (`base-game.json` / `internet-app.json`): base data, tutorial, payment, resource/item events shared by all categories.
- **Category extensions** (`card-game.json` / `slg-game.json` etc.): `extends` points to the skeleton; only category-specific modules, advanced events, and category metrics.

Event entry fields:

| Field | Purpose |
|---|---|
| `event_name` / `display_name` / `purpose` | Framework event identity, display name (rendered into the report), and intent |
| `aliases` | Naming variants (the same event is often spelled differently across customer plans, e.g. guide_complete / order_finish) |
| `expected_source` | Expected reporting side: client / server / any |
| `expected_frequency` | Expected per-user frequency: once / daily / few / many |
| `auto_collected` | Whether the SDK auto-collects it (ta_app_* family) |

Framework-level rules: `funnels` (funnel steps; descending is normal, inversion is an anomaly), `frequency_rules` (per-user frequency rules). Metric→event mapping lives solely in `assets/knowledge/metric-scenarios.json`; framework files no longer carry it.

Deterministic framework-to-scenario conversion rules:

- Scenarios are **not** generated from frameworks; they come from `assets/knowledge/metric-scenarios.json` (single source of truth): all `category=null` generic scenarios always load, `category=game` scenarios load for game products, category scenarios (card-game / slg-game etc.) load for the confirmed category; the undetermined state loads only `category=null` + `tier=base` scenarios.
- Each scenario entry carries required_events / any_of_event_groups / required_user_properties directly — that is the evaluation input.
- Framework files provide only event tiers (for suggestion ordering), `funnels` and `frequency_rules` (for anomaly detection), and `aliases` (for matching).
- Generated evaluation input is marked `scenario_source=framework` with the knowledge id and version; user-defined scenarios win on conflict.

## 3.1 Event Matching (alias mechanism)

Match against events with positive in-window counts first, then against planned events. Within each group, check exact names before aliases so a planned name cannot hide a triggered alias.

1. **Exact**: actual name = framework event_name.
2. **Alias**: actual name ∈ the framework entry's `aliases` (common variants maintained in the framework).
3. **Semantic**: when neither hits, the Agent judges from event semantics (display name, description, properties) whether it is the same event (e.g. actual `order_finish` ≈ framework `payment`). Semantic hits must be listed individually and confirmed by the user; record confirmed aliases in local analysis files only.
4. Only when all three miss does it count as "framework event missing" or "actual event outside the framework".

Every match (exact/alias/semantic) must be labeled with its level in the report; semantic hits count as coverage only after user confirmation.

## 4. Actual-event Collection

| Field | Rule |
|---|---|
| `event_count` | In-window trigger count |
| `user_count` | `COUNT(DISTINCT "#user_id")` — distinct triggering users |
| `sources` | Count breakdown grouped by `#data_source` / `#lib` |
| `defined_events` | Plan event list from `ae-cli tracking plan get`. Extraction: collect the event-name field (usually `event_name`) from the returned plan entry array; if the structure is unexpected, fall back to `ae-cli tracking plan export` and extract from the export file; if both fail, leave `defined_events` empty, degrade to "no plan", and disclose it in the report |
| User-property list | Discover the user table (`v_user_*`) via `ae-cli analysis sql-table list/columns`, then read its columns (anything without a `#`/`$` prefix is a custom user property) |

Collection rules: table/column names come from `ae-cli analysis sql-table list/columns`; event queries must carry `$part_date`; the window must be user-confirmed (default: the most recent 7 days including today); `has_more=true` requires the export path for full results.

## 5. Comparison and Suggestion Rules

- Count each required event, each any-of group and each required user property once. Coverage is the percentage of these requirements verified as satisfied. All verified means supported, some means partial, and none means unsupported. Use §3.1 for event matching.
- An empty `user_properties` list confirms no properties were found. If the field is absent or null, mark required properties as unverified, disclose the limitation and skip property recommendations.
- Planned but not triggered in the window → **reporting investigation** (P0/P1), actions: 1. check whether it simply did not fire in the window; 2. confirm instrumentation with engineering.
- Needed by scenarios but absent from the plan → **suggest new events**, ordered by framework tier: skeleton base > base metrics > category-specific > advanced.
- "Reported or not" verdicts are owned by ae-data-acceptance; this report quotes them and never re-judges.

## 5.1 Structural Anomaly Detection (the machine-judgeable part of volumes)

"Reported or not" overlaps with KR3; this skill judges only three **structural anomalies**:

| Anomaly | Basis | Example |
|---|---|---|
| Funnel inversion | Step order from framework `funnels`; downstream volume > upstream is anomalous | payment count > order_init count |
| Per-user frequency anomaly | Framework `expected_frequency` + `frequency_rules` | register (once) averaging 5 triggers per user → suspected duplicate reporting |
| Source-structure contradiction | Framework `expected_source` vs actual `sources` distribution | An event with expected_source=client arriving entirely via Restful_API |

Whether volumes meet business expectations (e.g. "DAU should be in the thousands") has **no objective standard**: present the facts (counts/users/per-user) and mark pending confirmation for the user to judge.

## 6. Input JSON Contract (v0.2)

`scenario_source` values: `user_provided` / `tracking_plan` / `inferred` / `framework`.

- `framework` requires `framework_id`; scenarios convert deterministically from framework files.
- `inferred` requires `assumptions` and user confirmation.
- `observed_events` supports the optional extensions `user_count` and `sources`; the legacy format (only `event_count`) stays compatible.

## 7. Report Structure (initial)

1. **Category and framework**: confirmed product type, framework and version used.
2. **Scenario support verdicts**: scenarios/metrics already supported (supported list), partial and unsupported lists.
3. **Missing-event suggestions**: ordered by framework tier, distinguishing "investigate reporting" from "suggest new".
4. **Volume facts**: per-event count/users/sources; factual alerts (zero-trigger, low volume, source contradiction).
5. **Appendix**: window, thresholds, collection scope, framework id.
