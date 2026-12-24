---
name: ae-event-completeness
description: Use for AE event completeness, scenario coverage, trigger counts and users, or tracking recommendations. Inventories project assets (events, event properties, user properties) with trigger counts/users/sources, identifies the product category from asset semantics (user-confirmed, may remain undetermined), evaluates which metrics and analysis scenarios current assets support, recommends missing events and user properties from the category knowledge base (base-metric only when undetermined), and detects structural volume anomalies. Never modifies the tracking plan or data.
---

# AE Event Completeness v1.3.1

## Language and delivery

Use the language requested by the user, otherwise the conversation language, for confirmations, findings and the final report. Set `locale` to `zh`, `en`, `ja` or `ko` accordingly. Pass the same `--locale "$locale"` to both report generation and validation. Preserve project names, identifiers, source values and technical fields. Write the category label, evidence and knowledge-base explanations in that language. Preserve source terms. Deliver the verified Markdown without rewriting its data. For an explicit request for a Feishu document, use the lark-doc Skill only if available and authorized for that destination.

## Use This Skill When

Use when the user asks whether a project's current tracking assets (events AND user properties) can support the analysis scenarios and metrics appropriate for its product type, and what to add. Category-framework-driven, with an explicit undetermined fallback when the product type cannot be identified.

## Directory Guide

| Path | Purpose |
|---|---|
| `assets/knowledge/category-detection.md` | Product-category signal library and undetermined rules |
| `assets/knowledge/category-signals.json` | Category detection rules used by `detect_category.py` |
| `assets/knowledge/metric-scenarios.json` | Metric/scenario knowledge base (canonical scenario source for coverage evaluation) |
| `assets/knowledge/user-properties.md` | User-property recommendation library with cross-plan evidence |
| `assets/knowledge/library-stats.md` | Plan-library statistics (evidence base for all knowledge) |
| `assets/knowledge/frameworks/` | Event tiers, aliases, funnels, frequency rules per category |
| `references/method.md` | Comparison, matching, anomaly-detection, and recommendation rules |
| `scripts/check_prerequisites.py` | Python and ae-cli environment gate |
| `scripts/validate_assets.py` | Asset inventory contract gate |
| `scripts/build_inventory_sql.py` | Trigger-volume and source-breakdown SQL generation |
| `scripts/detect_category.py` | Category signal pre-scan (machine first pass, Agent review, user confirms) |
| `scripts/build_scenarios.py` | Scenario filtering + alias matching → evaluation input |
| `scripts/validate_input.py` | Standardized input contract gate |
| `scripts/evaluate_completeness.py` | Deterministic scenario coverage evaluation |
| `scripts/validate_output.py` | Deterministic recompute gate |
| `scripts/validate_report.py` | Final report contract gate (sections, undetermined restrictions, complete verdict) |
| `scripts/detect_anomalies.py` | Funnel/frequency/source structural-anomaly detection |
| `scripts/build_kb_queries.py` | Knowledge-base gameplay-keyword retrieval plan from confirmed category |
| `scripts/validate_kb_candidates.py` | KB candidate contract gate (judgment fields) |
| `scripts/check_kb_coverage.py` | Deterministic KB-candidate coverage check against assets |
| `scripts/generate_report.py` | localized Markdown report generation |
| `assets/examples/` | Input fixtures + project-2 integration fixture |

## Programmatic Guards

| Guard | Script | Trigger | Behavior |
|---|---|---|---|
| Environment | `scripts/check_prerequisites.py` | Step 0 | Missing Python or ae-cli exits 1 |
| Input contract | `scripts/validate_input.py` | Step 4 | Malformed scenarios/events/date range exits 1 |
| Deterministic evaluation | `scripts/evaluate_completeness.py` | Step 4 | Fixed coverage rules; no AI-rewritten verdicts |
| Output recompute | `scripts/validate_output.py` | Step 4 | Delivered JSON must equal deterministic recompute |
| Report contract | `scripts/validate_report.py` | Step 6 | Wrong sections, violated undetermined restrictions, or missing KB/summary consistency exits 1 |
| Assets contract | `scripts/validate_assets.py` | Step 1 | Malformed assets.json exits 1 |
| KB query plan | `scripts/build_kb_queries.py` | Step 4.5 | Undetermined category or empty keywords exits 1 |
| KB candidates | `scripts/validate_kb_candidates.py` | Step 4.5 | Malformed candidates or invalid status exits 1 |
| KB coverage | `scripts/check_kb_coverage.py` | Step 4.5 | Coverage verdicts are deterministic from assets and aliases |

## Style Conventions

1. The knowledge base (`assets/knowledge/`) is a reference baseline, not a mandate: event lists, aliases, expected fields, funnels, and scenario entries may be adapted or extended to fit actual project semantics; deviations and extensions are disclosed as "outside the framework" in the report. Process gates (category confirmation, semantic-match confirmation, undetermined restrictions) always apply: knowledge content may inspire, but the five process gates are never overridden.
2. Category identification is evidence-based (signal library) and user-confirmable; when evidence is insufficient the status is undetermined, never a forced guess.
3. undetermined mode restricts recommendations to base-metric events and base user properties only — no gameplay/progression suggestions without a confirmed category.
4. A project whose assets already cover the framework gets an explicit "No additions needed" verdict; do not manufacture suggestions.
5. The evaluation verdict is deterministic; the Agent never rewrites scenario results.
6. Recommendations cover both events and user properties, graded base > metric > category-specific > advanced.
7. Trigger-volume facts are reported as measured; structural anomalies are machine-judged from framework rules; business-expectation judgments are marked pending confirmation.
8. Use ae-cli only for AE access (MCP is deprecated; do not use it), and never modify the tracking plan or data. Record confirmed aliases only in the current working files. Never edit the installed package or shared knowledge bases.

## Top-Level Flow

| # | Step | Output | Validation Gate |
|---|---|---|---|
| 0 | Pre-flight | PASS/FAIL | `scripts/check_prerequisites.py` |
| 1 | Inventory assets | Events + event properties + user properties + trigger volumes | `scripts/validate_assets.py` |
| 2 | Identify category | Confirmed category, or undetermined | user confirmation / explicit undetermined |
| 3 | Evaluate coverage | Supported metrics/scenarios vs gaps | `scripts/validate_output.py` |
| 4 | Recommend additions | Graded event + user-property suggestions | `scripts/validate_output.py` (deterministic recalculation) |
| 4.5 | KB gameplay check (optional) | KB-term candidates + coverage verdicts | `scripts/build_kb_queries.py` + `scripts/validate_kb_candidates.py` + `scripts/check_kb_coverage.py` |
| 5 | Structural volume analysis | Anomaly findings + facts | Rechecked by `scripts/validate_report.py` before delivery |
| 6 | Generate report | localized Markdown report | `scripts/validate_report.py` |

## Analysis Framework

### 1. Asset Inventory

Fetch the project's full asset list via the `ae-analysis` workflow: all events (with per-event trigger count, distinct users, and `#data_source`/`#lib` source breakdown in the user-confirmed window), event properties, and user properties. Tracking-plan events form `defined_events` when a plan exists.

### 2. Category Identification

Match asset names (events, properties, user properties) against `assets/knowledge/category-detection.md`: strong signal ≥1 or weak signals ≥2 → propose the category; user confirms. No/conflicting signals → undetermined, disclosed honestly. Identification evidence is recorded in the report appendix.

### 3. Coverage Evaluation

Confirmed category → merge base skeleton + category framework. undetermined → base skeleton only (game vs internet decided by the game-signal check). Deterministic evaluation maps assets to analysis scenarios (supported/partial/unsupported), going through the alias layer (exact → alias → semantic with user confirmation), per `references/method.md`.

### 4. Addition Recommendations

- Confirmed category: gameplay + progression + category-specific events AND category user properties from the knowledge base.
- undetermined: base-metric events + base user properties only.
- Assets already complete → explicit "No additions needed" verdict.
- Every suggestion carries its purpose from the knowledge base; missing-in-plan vs planned-but-unreported are distinguished.
- Optional KB gameplay check: read customer-uploaded knowledge bases (`ae-cli kb +list/+index/+grep/+read`), extract gameplay terms, map them to candidate events (Agent judgment, user-confirmed), and report uncovered ones as KB-sourced suggestions in section 3.4.

### 5. Structural Volume Analysis

Three machine-judged anomaly types only: funnel inversion (framework `funnels`), per-user frequency anomaly (`expected_frequency` rules), source-structure contradiction (`expected_source` vs observed). Business-expectation judgments are pending confirmation. "reporting compliance" verdicts quote ae-data-acceptance, never re-judged.

## Boundary Statement

This skill is NOT applicable when:

1. Tracking-plan conformance acceptance (unplanned data, type mismatches or high null rates) is requested; route to `ae-data-acceptance`.
2. ID fragmentation is requested; route to `ae-id-fragmentation`.
3. The user refuses both category confirmation and undetermined mode; do not proceed without a baseline.
4. Statistical quality or business-outcome guarantees are requested; verdicts are technical asset coverage only.
5. Modifying the tracking plan or data is requested; this skill is read-only.

## Degradation Strategy

- undetermined category → base skeleton only, restricted recommendations; disclosed in the report.
- No tracking plan → `defined_events` empty; all gaps become suggestions; state this.
- Source breakdown unavailable → degrade to counts and users; disclose the lost dimension.
- User-property metadata unavailable → skip property recommendations with a stated gap.
- KB check unavailable (agent business disabled, no accessible KB, user declines, or grep finds no gameplay terms) → skip section 3.4 entirely and disclose the reason in the report.
- KB terms that cannot be mapped to events confidently → keep in pending confirmation (pending_semantic), never counted as coverage gaps.
- On ae-cli transport failure, report unavailable evidence and stop dependent steps; do not substitute guesses.

## Verification

- Every scenario appears exactly once in the output (enforced by `validate_output.py`).
- Suggested events must not already exist in project assets (including alias matches).
- undetermined mode output must not contain gameplay/progression suggestions (checked before delivery).
- Counts must come from complete query results; when `has_more=true`, use the ae-cli export path.
- Category identification evidence must appear in the appendix.

## Global Conventions

- Store intermediate files in `{workspace}/tmp/` and final outputs in `{workspace}/output/`.
- Status values: SUCCESS / EMPTY / ERROR / FATAL.

## Detailed Steps

### Step 0: Pre-flight

**Validation gate**: `python3 -B scripts/check_prerequisites.py`.
**Failure handling**: Missing dependency → FATAL.

### Step 1: Inventory Assets

**Input**: project_id, user-confirmed date range (offer recent-7-days default with concrete dates).
**Output**: Asset inventory in `{workspace}/tmp/assets.json` (events, event properties, user properties, trigger volumes).
**Executor**: Orchestrator using the `ae-analysis` workflow.
**Validation gate**: `python3 -B scripts/validate_assets.py <assets.json>`.
**Failure handling**: Transport or permission failure → FATAL with a sanitized reason and request ID.

### Step 2: Identify Category

**Input**: Asset inventory, `assets/knowledge/category-detection.md` and `assets/knowledge/category-signals.json`.
**Output**: Save the confirmed decision in `category.json` with `category`, `label`, `evidence` and `undetermined`. Use the same category ID throughout. For undetermined, set `undetermined` to true and use the appropriate `undetermined-*` skeleton.
**Executor**: Orchestrator; `scripts/detect_category.py` produces the machine first pass with signal-hit evidence, the Agent reviews semantics, the user confirms or overrides.
**Validation gate**: `python3 -B scripts/detect_category.py --assets <assets.json> --output <category-scan.json>`; the scan result's evidence enters the report appendix regardless of the user's final decision.
**Failure handling**: User rejects all proposals → undetermined with their consent, or stop.

### Step 3-4: Evaluate and Recommend

Start with `knowledge_dir=assets/knowledge`. If the user confirms an additional alias, copy the whole knowledge directory to a fresh directory under `{workspace}/tmp/`, set `knowledge_dir` to that copy, and add only the confirmed aliases to its framework files. Preserve the source field and record the confirmation separately. Rerun from this step using the same directory through final validation.

Run `python3 -B scripts/build_scenarios.py --knowledge-dir "$knowledge_dir" --assets <assets.json> --category <category> --output <input.json> --matches <matches.json>`. Retain the resulting matches for anomaly checks and report validation.

**Output**: `{workspace}/tmp/input.json` → `scripts/validate_input.py` → `scripts/evaluate_completeness.py` → `{workspace}/output/completeness.json` gated by `scripts/validate_output.py`; addition recommendations merged from knowledge base.
**Failure handling**: Contract violation or recompute mismatch → FATAL; never bypass.

### Step 4.5: Knowledge-base Gameplay Check (optional)

**Input**: Confirmed category, accessible knowledge bases from `ae-cli kb +list`, assets.json.
**Output**: `{workspace}/tmp/kb_candidates.json` (user-confirmed) → `{workspace}/tmp/kb_coverage.json`.
**Executor**: Orchestrator.
**Validation gate**: `python3 -B scripts/build_kb_queries.py --knowledge-dir "$knowledge_dir" --category <category> --locale "$kb_locale" --output <plan>` → `python3 -B scripts/validate_kb_candidates.py <kb_candidates.json>` → `python3 -B scripts/check_kb_coverage.py --knowledge-dir "$knowledge_dir" --candidates <kb_candidates.json> --assets <assets.json> --category <category> --output <kb_coverage.json>`.
**Failure handling**: KB unavailable / no accessible KB / user declines → skip section 3.4 and disclose; grep finds no gameplay terms → skip with disclosure; unresolvable terms stay pending_semantic.

Set `kb_locale` to the language of the selected knowledge base (zh, en, ja or ko), independently of the report language.

Flow: `kb +list` → user confirms which knowledge bases to read (default all) → `build_kb_queries.py` produces the gameplay keyword plan from the confirmed category framework → `kb +index` for navigation, then `kb +grep` per keyword and `kb +read` for hit sections → the Agent extracts gameplay terms and maps them to candidate events with purpose (semantic judgment, shown to and confirmed by the user; unresolvable terms stay pending) → `validate_kb_candidates.py` gate → `check_kb_coverage.py` marks each confirmed candidate covered/missing through the exact → alias layer → section 3.4 renders suggestions with source KB and page.

### Step 5: Structural Volume Analysis

**Input**: `{workspace}/tmp/assets.json`, `{workspace}/tmp/matches.json`.
**Output**: `{workspace}/tmp/anomalies.json` — anomaly findings (funnel inversion / frequency / source) plus volume facts.
**Executor**: Orchestrator.
**Validation gate**: `python3 -B scripts/detect_anomalies.py --knowledge-dir "$knowledge_dir" --assets <assets.json> --matches <matches.json> --output <anomalies.json>`; results are re-verified by `scripts/validate_report.py` before delivery.
**Failure handling**: Missing user_count or sources → degrade that check and disclose.

### Step 6: Generate Report

**Input**: `{workspace}/tmp/assets.json`, `matches.json`, `anomalies.json`, `category.json`, `{workspace}/output/completeness.json`, optionally `{workspace}/tmp/kb_coverage.json`.
**Output**: Localized Markdown and the complete JSON report. Include the optional knowledge-base section only when checked.
**Executor**: Orchestrator; judgment fields and undetermined restrictions confirmed with the user before delivery.
**Generate**: `python3 -B scripts/generate_report.py --knowledge-dir "$knowledge_dir" --assets <assets> --matches <matches> --completeness <completeness> --anomalies <anomalies> --category <category> [--kb-coverage <kb>] --output-json <json> --output-md <md> --locale "$locale"`.
**Validation gate**: `python3 -B scripts/validate_report.py --knowledge-dir "$knowledge_dir" --assets <assets> --matches <matches> --completeness <completeness> --anomalies <anomalies> --category <category> [--kb-coverage <kb>] --report-json <json> --report-md <md> --locale "$locale"`.
**Failure handling**: Contract mismatch → FATAL; correct the source data or generator before delivery.

## Output Contract

The final deliverable is a localized Markdown report with five fixed sections plus a closing section (and an optional 3.4 subsection when the KB check ran): (1) Category assessment with identification evidence; (2) Scenario coverage grouped by supported / partial / unsupported, each scenario carrying its achievable analysis; (3) Prioritized recommendations covering investigations (P0/P1), new-event suggestions with purpose, user-property suggestions, the "No additions needed" verdict when complete, and a pending confirmation semantic-match section; (4) Event volume and structural anomalies limited to the three machine-judged anomaly types; (4b) optional 3.4 KB gameplay-term suggestions (term, suggested event, purpose, source KB/page, coverage verdict) when the KB check ran; (5) Appendix with window, knowledge-base versions, match-level statistics, and identification evidence; (6) a closing pointer directing readers to the Data Plan Assistant Agent with the section-3 suggestions as design input. Structure details live in `references/method.md` §7; the report is validated by `scripts/validate_report.py` before delivery.

## Self-check

Use the `cli-self-check` approach for independent command verification when needed. Automated checks remain authoritative.

### Pre-flight
- #1/#3 environment and tools — `scripts/check_prerequisites.py`.
- #5 parameters and asset contract — `scripts/validate_assets.py`.

### Mid-flight
- #1/#2 result completeness — `scripts/validate_input.py` and `scripts/validate_output.py`.
- #6 scenario/match structure — `scripts/build_scenarios.py` gates unknown categories and unresolved framework chains.

### Post-flight
- #4 required report sections — `scripts/validate_report.py`.
- #6 undetermined restrictions, complete verdict, appendix evidence — `scripts/validate_report.py`.
- #8 no credentials or raw internal envelopes in the final report.

## Known Pitfalls

| Pitfall | Impact | Prevention |
|---|---|---|
| Applying a framework before category confirmation | Wrong baseline | User confirms or explicitly accepts undetermined |
| Gameplay suggestions under undetermined mode | Fabricated fit | Restrict to base skeleton; verified before delivery |
| Manufacturing suggestions for complete projects | Noise and lost trust | Explicit "No additions needed" verdict |
| Comparing events by bare string equality | False "missing" verdicts | Alias layer: exact → alias → semantic (user-confirmed) |
| Re-judging whether events are reported | Duplicates ae-data-acceptance | Quote its verdict; only structural anomalies here |
| Recommending events without purpose | Unactionable advice | Every suggestion carries knowledge-base purpose |
| Preview-only counts | Wrong totals | Export when `has_more=true` |
