---
name: ae-subscription-app-analytics
version: 1.4
description: Subscription (IAP) business analytics and subscription-convention diagnosis for subscription-based Apps already onboarded to the TE/AE platform with AE Agent. Discovers the customer's subscription model and conventions first (never assumes a fixed convention), then runs a 7-step pipeline covering subscription scale and structure, conversion funnel, renewal and churn, revenue and unit economics, and channel quality, plus a standalone diagnosis branch for 'the numbers look wrong'. Produces a template-driven Markdown report. Trigger when analyzing subscription business, active subscriptions / cancellations / trial conversion, renewal rate, churn, ARPU / ARPPU / LTV / CAC / ROI, channel quality, or when a customer reports that subscription numbers do not reconcile (zero active subscriptions, mismatched renewal rate, a whole channel missing for a month). Use ae-cli exclusively; read the matching references/ command manual; never guess project_id, event names, or parameter formats. For non-subscription Apps (pure IAA, one-time purchase, consumable top-up) route to ae-analysis or the matching vertical skill; for single-metric pulls route to ae-analysis-intent; for generic data-inconsistency triage route to filter-result-deviation-troubleshooting.
---

# ae-subscription-app-analytics

> **CRITICAL — this skill orchestrates a multi-step analysis pipeline.** Read the step files under `references/steps/` before executing. Do not skip steps. Do not fabricate data.
> **CRITICAL — Step 01 is the mandatory configuration gate.** The subscription model, tracking map, and **convention divergence points** must be explicitly confirmed by the user through numbered text replies. `project_profile.json` and `conventions.json` **must not be persisted** before the 1.6 summary confirmation. Step 01 unconfirmed → do not enter Steps 02-07. If the 1.5 feasibility self-check fails → branch to Step 08; **never run the pipeline on a broken foundation**.
> **CRITICAL — 1.2.0 is the applicability precondition.** First confirm the project is **recurring subscription** (has a period, has subscription state events, bills periodically). If it resolves to content purchase / consumable top-up / one-time purchase, raise `STEP_FATAL` immediately with the evidence and **do not force the subscription framework onto it** — the word "subscription" is a notorious false friend (a reading App's "subscription" often means subscribing to a single book's updates, which is a content purchase).
> **CRITICAL — never apply a preset convention.** This skill does not assume which subscription model the customer runs, nor any "standard convention". Every convention comes from Step 01 confirmation. Anything handled by common practice because it could not be confirmed must be recorded in `degraded_items` and surfaced in Chapter 7 of the report.
> **CRITICAL — resolve business concepts against the confirmed project.** Read the mapping template in `references/config/project_mapping.md`. Save confirmed fields for `{{event.xxx}}`, `{{prop.xxx}}`, and `{{tag.xxx}}` in the current run's `project_mapping_resolved.md`.
> **CRITICAL — every data operation uses `ae-cli` only.** Command patterns live in `references/adapters/ae-cli.md`. Never guess command names, flags, JSON payloads, project_id, event names, property names, or parameter formats.
> **CRITICAL — use the adapter for AE commands and model definitions.** The step files specify metric and query requirements and describe the local Python scripts where needed.
> **CRITICAL — documents are authored in English; artifacts are rendered in `{{output.language}}`.** See [Language Convention](#language-convention). Never treat the English strings in `references/` as the final customer-facing copy.

## When to Use

Use this skill to analyze a **subscription App that has already purchased the analytics platform plus the Agent**:

- **Subscription health**: active subscriptions, cancellations, trial conversion, subscription period mix
- **Conversion analysis**: activation → trial → paid → first renewal funnel and drop-off
- **Renewal and churn**: Nth-renewal retention, decay knee, churn timing
- **Revenue and unit economics**: ARPU / ARPPU / LTV / CAC / ROI / payback period / refund rate
- **Channel quality**: channel × cost × subscription-quality matrix
- **Subscription convention diagnosis**: customer reports "active subscriptions are zero / renewal rate does not reconcile / a channel vanished for a whole month / numbers disagree with our backend"

**Not applicable (route elsewhere)**:

| Situation | Route to |
|---|---|
| **Non-recurring subscription** (content purchase / consumable top-up / one-time purchase / pure IAA) | `ae-analysis` or the matching vertical skill |
| Casual IAA game version review | `puzzle-iaa-analytics` |
| Board and card game analytics | `qipai-analytics` |
| Short-drama content quality assessment | `drama-quality-assessment` |
| Game economy / ecology health inspection | `game-economy-inspection` |
| Single-metric pulls, ad-hoc queries | `ae-analysis-intent` / `ae-analysis` |
| Generic data-inconsistency triage (unrelated to subscription conventions) | `filter-result-deviation-troubleshooting` |
| Building data tables / dashboards / delivery documents | **Out of scope** — this skill emits a Markdown report only |

## Permissions and Requirements

Declare these before execution. This skill is deliberately narrow in what it touches.

| Capability | Scope | Notes |
|---|---|---|
| **Shell execution** | `ae-cli` and `python3` only | Never invoke arbitrary tooling. Never guess a command — read `references/adapters/ae-cli.md` first. |
| **Filesystem — read** | The skill package, plus `{{workspace_dir}}` | The skill package is read-only in practice; see the warning below. |
| **Filesystem — write** | `{{workspace_dir}}` **only** | Every intermediate artifact goes here. |
| **Network** | As reached through `ae-cli` | No direct HTTP calls, no ad-hoc API clients. |
| **Credentials** | None handled by this skill | Auth is owned by `ae-cli`. Never prompt for, echo, or persist a token. |
| **External side effects** | None | This skill writes no data tables, no dashboards, and sends no messages. It produces local Markdown only. |

> ⚠️ **Never write intermediate artifacts into the skill package directory.** At runtime the same package may be reachable through multiple paths; a write lands in one of them, may be overwritten by a reprojection, and becomes readable by other sessions in the same space. The session-scoped temp directory is the correct location.

## Global Conventions

### Working Directory

All intermediate artifacts are written to `{{workspace_dir}}`. Steps never depend on LLM memory to carry state between them.

After validating the numeric project ID, create a fresh private directory for the run using Python's `tempfile.mkdtemp(prefix=f"ae-subscription-{project_id}-", dir=base)`. Use an explicitly configured `SUBSCRIPTION_ANALYTICS_DIR` as the base directory. Otherwise use `tempfile.gettempdir()`, which honors `TMPDIR` and can fall back to the system temporary directory.

Resolve the base path and check it is outside the Skill package before creating the directory. Keep the resulting absolute path for this run, including any Step 08 branch. A new run or project scope uses a new directory. The package contains read-only templates.

| Artifact | Produced by |
|---|---|
| `project_profile.json` | 01 |
| `conventions.json` | 01 |
| `project_mapping_resolved.md` | 01 |
| `subscription_baseline.json` + `consistency_check.json` | 02 |
| `conversion_funnel.json` | 03 |
| `renewal_churn.json` | 04 |
| `unit_economics.json` | 05 |
| `channel_quality.json` | 06 |
| `final_report.md` | 07 |
| `diagnosis_report.md` | 08 |

### Script Invocation

Always invoke scripts with `python3`, from the **skill package root** — at runtime the agent's cwd for script execution is the package root, so relative paths resolve directly:

```bash
python3 scripts/consistency_check.py \
  --metrics "$WORKSPACE/metrics.json" \
  --conventions "$WORKSPACE/conventions.json" \
  --scope-id "$BASELINE_SCOPE_ID" \
  --output "$WORKSPACE/consistency_check.json"
```

Here `metrics.json` holds the count map for one population. Use the scope identifier recorded with that population in Step 02 for `BASELINE_SCOPE_ID`.

Two rules:

- **Use `python3`, never `python`** — the runtime only provides `python3`
- **Scripts only read inputs and write outputs; they never locate the working directory themselves** — the orchestration layer resolves it and passes it as an argument (see above). This keeps scripts stateless, unit-testable, and immune to cwd drift writing files to the wrong place.

### Status Codes

| Code | Meaning | Next action |
|---|---|---|
| `STEP_SUCCESS` | Completed with valid data | Continue |
| `STEP_EMPTY` | Completed, no matching data | Write an empty placeholder, continue |
| `STEP_ERROR` | Partially failed | Write an error placeholder, continue |
| `STEP_FATAL` | Precondition unmet | Halt, or branch to Step 08 |

### Degradation Strategy

- At least **4 of Steps 02-06** must be `STEP_SUCCESS` before Step 07 synthesis may run
- A missing or failed non-baseline module may be marked **Data Missing** when the remaining modules satisfy the Step 07 gate.
- **Step 01 self-check failure → `STEP_FATAL`, branch to Step 08**
- **Step 02 consistency-check failure → branch to Step 08.** After correction, rerun Step 02 and require a passing check for the current baseline before Step 07.
- Degrading is allowed when a convention divergence point cannot be confirmed, but it **must** be recorded in `degraded_items`

### User Confirmation (Mandatory Gate)

Step 01 is the only interactive window. Every confirmation uses a **text reply**: you list numbered options, the user types a number.

- Every final configuration value must be explicitly confirmed by the user typing a number
- Fuzzy matching only narrows the candidate set; the final mapping always requires user confirmation
- When a core concept has zero candidates, offer **"manual input" only — never "skip"**
- `project_profile.json` / `conventions.json` are persisted only after the 1.6 summary confirmation
- Step 01 unconfirmed → do not enter Steps 02-07
- **Never fabricate a user reply**

### Parallelism

The following are **dependencies**, not a mandated execution order:

- Steps 02, 03, 04 are mutually independent and **may run in any order** (run them concurrently if the runtime supports it; sequentially otherwise — the results are identical)
- Step 05 depends on Step 02 (for the user-count denominator)
- Step 06 depends on Steps 02 and 05
- Step 07 depends on Steps 02-06
- Step 08 is a **branch** and may be triggered independently of the main pipeline

Step 07's population **must be serial** (see 7.2 in that step) — the executive summary synthesizes all upstream data, and parallel population would let it miss sections that are not yet filled.

### Language Convention

**This skill separates the language of the documents from the language of the artifacts.**

- **Documents are authored in English.** Everything under `references/` and `templates/` is written in English by design. English here is the *source form of a template*, not the language the customer sees.
- **Artifacts are rendered in `{{output.language}}`** (configured in `config/project_mapping.md`; default Chinese).
- **Every user-facing string must be rendered into `{{output.language}}`** at runtime: report titles, section headings, table headers, column labels, judgment labels (`🟢 Healthy` / `🟡 Watch` / `🔴 Critical`), confirmation prompts, option text, and the report body. Treat the English strings in `references/` and `templates/` as placeholders to be localized, never as final copy.
- **Confirmation options must be bilingual in the rendered output**: `[N] <English canonical name> — <localized meaning>`. The English canonical name is preserved verbatim so that event and property names stay auditable across sessions; the localized half is what the user reads.
- `{{event.xxx}}` / `{{prop.xxx}}` are business-concept placeholders. Resolved field names come from `project_mapping_resolved.md` in the current run.
- **One deliberate exception**: the Chinese candidate keyword column in `references/config/concept_candidates.md` is matching *data*, not copy — it exists to match real Chinese tracking names in customer projects. It is never rendered and never translated.

### Metric Reference Convention

Every analysis step references a metric number in `references/subscription_metric_definitions.md` (for example, "execute §2 Active subscription scale").
The six-element template guarantees each metric is an independently verifiable mathematical formula.

Fetch the atomic counts and amounts needed to reproduce reported ratios. Compute unit economics with `unit_economics.py` and funnel and renewal rates from matched cohort counts using their metric definitions.

### Generality Red Line

**Neither SKILL.md nor `references/` may contain any specific customer's event names, property names, or field names.**
Keep customer-specific configuration in the run directory's `project_profile.json`, `project_mapping_resolved.md`, and `conventions.json`.

---

## Architecture

```
ae-subscription-app-analytics/
├── SKILL.md                                  ← Orchestrator (this file)
├── references/
│   ├── adapters/
│   │   └── ae-cli.md                         ← ae-cli command patterns (the only data-tool adapter)
│   ├── config/
│   │   ├── project_mapping.md                ← Sole bridge: concepts ↔ fields
│   │   └── concept_candidates.md             ← Concept → candidate keyword dictionary
│   ├── steps/
│   │   ├── 01_discover_and_confirm.md        ← 🛑 Mandatory gate
│   │   ├── 02_subscription_baseline.md
│   │   ├── 03_conversion_funnel.md
│   │   ├── 04_renewal_churn.md
│   │   ├── 05_revenue_unit_economics.md
│   │   ├── 06_channel_quality.md
│   │   ├── 07_synthesis_report.md            ← 🛑 Template-locked
│   │   └── 08_diagnosis_branch.md            ← 🛑 Branch (not main pipeline)
│   ├── templates/
│   │   ├── report_template.md                ← Sole output format
│   │   └── output_variants.md                ← Scenario-specific output variants
│   ├── subscription_models.md                ← Subscription model taxonomy & detection
│   ├── subscription_conventions.md           ← Convention divergence option library
│   ├── subscription_metric_definitions.md    ← Metric six-element definitions (§1-§20)
│   ├── methodology.md                        ← Judgment criteria + industry branches
│   ├── anomaly_patterns.md                   ← Six diagnostic patterns
│   └── case_notes.md                         ← Anonymized reference cases
└── scripts/
    ├── consistency_check.py                  ← Convention-driven consistency validation
    ├── period_resolver.py                    ← Natural period resolution + SQL CASE generation
    ├── state_machine_reference.py            ← State machine oracle (for comparison only)
    ├── renewal_ordinal.py                    ← Renewal ordinal normalization
    ├── unit_economics.py                     ← Atomic fields → ratios
    ├── curve_knee.py                         ← Knee-point detection
    ├── check_report_residue.py               ← Final report placeholder residue gate
    └── tests/
        └── test_regression.py                ← Regression suite (run after any script change)
```

---

## Step Overview

```
┌──────────────────────────────────────────────────┐
│  01 Discover & Confirm  🛑                        │
│  Model ID → tracking probe → convention confirm   │
│  → feasibility self-check                         │
└──────────────────────┬───────────────────────────┘
        ┌──────────────┼──────────────┐
        ▼              ▼              ▼
   ┌─────────┐   ┌─────────┐   ┌─────────┐
   │02 Scale │   │03 Funnel│   │04 Renew │
   │& Struct │   │         │   │& Churn  │
   └────┬────┘   └────┬────┘   └────┬────┘
        ▼              │              │
   ┌─────────┐        │              │
   │05 Unit  │        │              │
   │Economics│        │              │
   └────┬────┘        │              │
        ▼              │              │
   ┌─────────┐        │              │
   │06 Chan  │        │              │
   │Quality  │        │              │
   └────┬────┘        │              │
        └──────┬──────┴──────────────┘
               ▼
        ┌─────────────┐
        │07 Synthesis │  🛑
        └──────┬──────┘
               ▼
         final_report.md

   [Branch] 08 Diagnosis  🛑
   ← gate blocked / consistency check failed / user says "the numbers are wrong"
```

| Step | File | Depends | Metrics | Output | Gate |
|------|------|---------|---------|--------|------|
| 01 | [steps/01_discover_and_confirm.md](references/steps/01_discover_and_confirm.md) | None | — | `project_profile.json` + `conventions.json` | 🛑 Mandatory |
| 02 | [steps/02_subscription_baseline.md](references/steps/02_subscription_baseline.md) | 01 | §1 §2 §3 §4 §5 §6 | `subscription_baseline.json` | Consistency check |
| 03 | [steps/03_conversion_funnel.md](references/steps/03_conversion_funnel.md) | 01 | §7 §8 §9 | `conversion_funnel.json` | — |
| 04 | [steps/04_renewal_churn.md](references/steps/04_renewal_churn.md) | 01 | §10 §11 §12 §13 | `renewal_churn.json` | — |
| 05 | [steps/05_revenue_unit_economics.md](references/steps/05_revenue_unit_economics.md) | 02 | §14 §15 §16 §17 §18 §19 | `unit_economics.json` | — |
| 06 | [steps/06_channel_quality.md](references/steps/06_channel_quality.md) | 02, 05 | §20 | `channel_quality.json` | — |
| 07 | [steps/07_synthesis_report.md](references/steps/07_synthesis_report.md) | 02-06 | — | `final_report.md` | 🛑 Template-locked |
| 08 | [steps/08_diagnosis_branch.md](references/steps/08_diagnosis_branch.md) | Any | — | `diagnosis_report.md` | 🛑 Evidence chain |

---

## Core Index

### Metric Definitions → subscription_metric_definitions.md

| § | Metric | Domain | Step |
|---|------|-----|------|
| §1 | New subscription volume | Scale | 02 |
| §2 | Active subscription scale | Scale | 02 |
| §3 | Cancellation volume and rate | Scale | 02 |
| §4 | Subscription state distribution | Scale | 02 |
| §5 | Subscription period mix | Structure | 02 |
| §6 | Cohort size curve | Structure | 02 |
| §7 | Activation → trial conversion | Conversion | 03 |
| §8 | Trial → paid conversion | Conversion | 03 |
| §9 | Subscription conversion funnel | Conversion | 03 |
| §10 | Nth-renewal retention | Renewal | 04 |
| §11 | Renewal decay curve and knee | Renewal | 04 |
| §12 | Churn timing distribution | Churn | 04 |
| §13 | Subscription lifetime | Churn | 04 |
| §14 | Revenue structure and cumulative revenue | Revenue | 05 |
| §15 | ARPU / ARPPU | Revenue | 05 |
| §16 | LTV | Unit economics | 05 |
| §17 | CAC and payback period | Unit economics | 05 |
| §18 | ROI | Unit economics | 05 |
| §19 | Refund rate | Revenue | 05 |
| §20 | Channel quality comparison | Channel | 06 |

### Reference Documents

| Document | Purpose |
|------|------|
| [subscription_models.md](references/subscription_models.md) | Subscription model taxonomy and detection method (used by 1.2 in Step 01) |
| [subscription_conventions.md](references/subscription_conventions.md) | Convention divergence option library (used by 1.4 in Step 01) |
| [subscription_metric_definitions.md](references/subscription_metric_definitions.md) | Metric six-element definitions (§1-§20) |
| [methodology.md](references/methodology.md) | Judgment thresholds, metric causal logic, industry branches |
| [anomaly_patterns.md](references/anomaly_patterns.md) | Six diagnostic patterns (used by Step 08) |
| [case_notes.md](references/case_notes.md) | Anonymized reference cases — what the patterns look like in the field |
| [config/project_mapping.md](references/config/project_mapping.md) | Project configuration — the sole bridge between concepts and fields |
| [config/concept_candidates.md](references/config/concept_candidates.md) | Standard concept → candidate tracking keywords |

### Output Templates

| Template | Purpose |
|------|------|
| [templates/report_template.md](references/templates/report_template.md) | Report structure (eight chapters, written for the customer's business stakeholders) |
| [templates/output_variants.md](references/templates/output_variants.md) | Scenario-specific variants (single vs cross-project, trial vs no-trial, health review vs incident diagnosis) |

### Scripts

| Script | Purpose |
|------|------|
| `scripts/consistency_check.py` | Convention self-consistency validation (rules come from the customer's conventions, not hardcoded) |
| `scripts/period_resolver.py` | Natural period resolution + SQL CASE fragment generation |
| `scripts/state_machine_reference.py` | State machine oracle (**produces no report numbers**) |
| `scripts/renewal_ordinal.py` | Renewal ordinal normalization |
| `scripts/unit_economics.py` | Atomic fields → ratios (key-name contract in `subscription_metric_definitions.md`) |
| `scripts/curve_knee.py` | Knee-point detection |
| `scripts/check_report_residue.py` | Final placeholder-residue gate for the report (Step 07's hard gate) |
| `scripts/tests/test_regression.py` | Regression suite: `python3 scripts/tests/test_regression.py` (**run it after any script change**) |

### Tool Adapter

| Document | Purpose |
|------|------|
| [adapters/ae-cli.md](references/adapters/ae-cli.md) | ae-cli command patterns — the only data-tool adapter; load it before any data pull |

**If `ae-cli` is unavailable, or lacks a capability a step needs**, route that data pull to another platform Skill (`ae-analysis` to start with) and then continue the methodology unchanged — the step files are tool-independent by design, so a tool swap touches the adapter layer only. If no other Skill can serve the capability, raise `STEP_FATAL` and name what is missing. **Never substitute a second, ad-hoc tool protocol.**

---

## Verification

Every step file carries its own `## Acceptance Criteria` checklist — a step is not complete until every box is ticked. On top of that, the pipeline verifies at three levels: the data during execution, the report with the user at sign-off, and the customer's business after delivery.

### Data Verification (execution-time)

| Check | Method | Pass criterion |
|-------|--------|----------------|
| Gate order | Trace the artifact timestamps in `{{workspace_dir}}` | No Step 02-07 artifact predates the 1.6 confirmation |
| Atomic-field contract | Ratio inputs and script notes | Computable ratios use aligned, complete inputs. Unavailable ratios are labelled Data Missing with the reason. |
| Convention consistency | `consistency_check.json` | Step 02 succeeded and the required checks passed for the count atoms and scope of the baseline used in the report. |
| Placeholder residue | `check_report_residue.py` | Exit code 0 |
| Reproducibility | Recompute three ratios by hand from the appendix atomic fields | All three reproduce exactly |
| No silent zero | Scan the report for `0` where the input has `null` or a missing value | Every such cell reads `—` or Data Missing, never `0` |

### User-side Verification (report sign-off)

`final_report.md` is a **draft** until the customer's business stakeholders confirm it. Ask for all four before treating it as delivered:

1. **Spot-check key numbers** — pick 2-3 headline metrics and compare against the customer's own backend or dashboard. A mismatch goes back to the step that produced the number; in practice it is almost always a convention divergence, not an arithmetic error.
2. **Confirm the convention boundaries** — Chapter 7 lists every choice in `conventions.json` plus every `degraded_items` entry. The customer confirms each matches what their business actually does. A wrong convention invalidates every downstream number.
3. **Confirm the anomaly judgments** — for each 🟡/🔴 rating, the customer confirms the direction matches what they see in operations.
4. **Sign-off criteria** — the report is verified when (a) no critical metric is unexplained Data Missing, (b) every ratio is reproducible from the appendix, and (c) the customer confirms the convention boundaries and the ratings. Otherwise return to the failed step and re-run.

### Long-term Monitoring Metrics (post-delivery)

A report is a point-in-time picture. Hand the customer the short list worth watching monthly, so the analysis becomes an operating loop rather than a one-off document:

| Metric | Why it is worth watching | Watch signal |
|---|---|---|
| Active subscription scale (§2) | The headline health number; its as-of basis is already fixed in Chapter 7 | A drop not explained by the cohort curve — check the state machine's truncation convention first |
| First-period renewal rate (§10) | Determines the bulk of LTV | Below `{{threshold.renewal_rate_healthy}}` for two consecutive cohorts |
| Trial → paid conversion (§8) | Monetization efficiency of the acquisition spend | Read only alongside trial length — a 3-day and a 7-day trial are not comparable |
| Cancellation rate (§3) | A leading indicator, ahead of revenue | Above `{{threshold.churn_rate_warning}}` |
| LTV : CAC and payback period (§17) | Whether the acquisition spend is sustainable | Payback beyond `{{threshold.payback_days_warning}}` days |
| Self-reported vs attributed installs (§20) | Early warning of an upstream passback break | Unexpected change or a confirmed gap in source coverage. See Pattern 6 in `anomaly_patterns.md`. |

> ⚠️ **Keep the watch list short.** Six metrics the customer actually looks at beat twenty they do not. Every row must name the comparison that makes it actionable — a threshold, a previous cohort, or a channel baseline.

### A/B Verification (for a change the report recommends)

When the report recommends a change (pricing, trial length, paywall placement, a channel budget shift), **do not treat the post-change trend as proof**. State the experiment up front so the customer can run it:

1. **One variable at a time** — two simultaneous changes cannot be attributed.
2. **Fix the metric and the horizon before starting** — use the same metric the report uses (for example the §10 first-period renewal rate), with an observation window long enough to cover a full period. A monthly product needs at least one full billing cycle plus the decision window.
3. **Randomize and hold out** — a before/after comparison is contaminated by seasonality, channel mix and product version, all of which move these metrics on their own.
4. **Set the minimum sample in advance** — `{{threshold.small_sample_n}}` is the floor; a difference below it is not a result, however large it looks.
5. **Pre-commit the decision rule** — write down what result would make the customer keep, revert or extend the change, before seeing the data.
6. **Re-read the metric definition first** — a change can move a metric without changing behaviour. A pricing change moves ARPPU by construction; check `subscription_metric_definitions.md` before crediting the change.

> ⚠️ **A/B results feed back into the metric set.** When an experiment confirms a change, fold the winning variant into the baseline and re-baseline the watch list above — otherwise the next period is measured against a world that no longer exists.

---

## Start Execution

Read and execute [references/steps/01_discover_and_confirm.md](references/steps/01_discover_and_confirm.md).
