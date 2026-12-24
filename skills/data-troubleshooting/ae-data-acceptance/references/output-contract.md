# Final Output Contract

The final report is written in the selected report language with five fixed sections (empty priority sections are omitted, but the overview must always show real zero counts):

1. **Overview**: three-row priority table (level / count / objects / direct conclusion). Count the objects in each level, including both event and user properties. Use the pass verdict only when all supplied tasks have comparable results and no anomalies. If any task lacks comparable results, explain the limitation.
2. **Required (must-fix: reported but unplanned)**: two sub-tables — 2.1 unplanned events (columns: event / display name / why it must be handled / actual evidence / direct action; the display name prefers the display name from Data Management events, left blank when unset); 2.2 unplanned props (columns: prop / why / evidence / action). Event evidence must come from a live latest-10 `#lib`/`#data_source` query; user props carry the acceptance error_type.
3. **Recommended (type mismatch)**: columns prop / blast radius / type difference / recommendation. Two localized notes follow the table: with historical data use a virtual property to convert to the planned type (and ensure future data passes coercion); during testing use the secondary-development tool to fix the type (historical values may become NULL).
4. **Optional (business-confirmed)**: three subsections — 4.1 null-rate props (prop / involved events / when to act, with a single summary row when every listed prop is at 100%); 4.2 planned-but-unreported events (grouped test/temporary vs business/system, fixed two-step action); 4.3 planned-but-unreported props (user props / event props).
5. **Appendix**: task UUIDs, acceptance window (write "No time range returned" when absent), null-rate threshold, empty-string policy, result statistics (total/success/abnormal/unreported), source-evidence note, interpretation reference (internal doc name, no link), and the read-only statement "No tracking plans or reported data were changed".

## Hard Format Rules

- Events render as `event_name(display_name)`; drop the parentheses when the display name is empty.
- Type difference format: `Planned <plan_type>, stored <report_type>`; append `, null rate <rate>%` when a null rate exists.
- The "when to act" column defaults to the localized advice string; the Agent may override it with a business-specific `action_hint`.
- The unreported-event action is fixed: step 1 check whether the event simply did not fire inside the acceptance window; step 2 confirm with engineering whether it is instrumented at all.
- Default must-fix actions: events — check the reporting side, add to the plan if needed or stop reporting; user props — confirm ownership, add to the plan if needed or stop reporting.
