# SQL patterns and verification

## Map the subject, value and time

Use the queryable references returned for the target project. Verify the meaning and type of the tag-result key and the event key. User, visitor, account and custom entities can have several populated identifiers. For example, pair a result-side `#varchar_id` with an event-side `#distinct_id` only after confirming that both represent the same visitor. Cast a numeric ID to text before applying string functions. Produce one row per subject, with the entity identifier first and the native tag value second.

Check which result column actually holds the value. Common columns include `tag_value`, `tag_value_num`, `tag_value_tm`, `tag_value_bool` and `tag_value_array_varchar`. Use the declared type and distinguish SQL NULL from zero, false, an empty string and an empty array. Table names, column identifiers and cast types are part of SQL syntax. Resolve them before submission.

### Fixed-offset business day

For an unzoned local event timestamp with a source offset in hours, substitute the original tag’s verified fixed offset into the expression below. Verify the missing-event-offset rule independently before substituting its fallback. If the event timestamp already uses the target time basis, use it directly.

```sql
date_add('millisecond',
         CAST((<source_tag_utc_offset_hours> - COALESCE("#zone_offset", <missing_event_offset_hours>)) * 3600000 AS bigint),
         "#event_time") AS business_time
```

Use the selected parameter dates as business days in the tag timezone. The missing-source-offset fallback has an independent meaning. A named region observing daylight saving requires its zone rules at the relevant instant.

### Event-local business day

If the saved rule groups by the event's local clock time, use the verified local timestamp unchanged. When all regions use a common calculation date, use the task's explicit run date. `CURRENT_DATE` is suitable only when its session date matches that contract. For a rule based on each region's own yesterday, derive the run date for that region. A historical event offset alone cannot identify a user's current region.

For either mode, filter the half-open interval from midnight on D to midnight on D+1. Use an explicit D for replay. Physical partitions can contain events from a neighboring business date. Determine the required partition range from the partition definition, offset range and scheduler timezone. Verify both midnight boundaries against the old tag. If supported, inspect the query plan. A row count per partition establishes where matching rows occurred, not the bytes read.

## Worked example: first occurrence time

The following example assumes a user tag, an event field already stored in the fixed business timezone, aligned physical and business dates, and timestamp-valued results. Replace every angle-bracket token with verified identifiers or values. Apply the original filters in both event reads. In a cross-zone project, substitute the verified business-time expression and physical partition bounds. Keep event ordering, the returned timestamp and saved values consistent with the source definition.

**Initialization, once.** Build a baseline up to the first incremental day (exclusive). Using `${base_date:yyyy-MM-dd}` allows both initial creation and dated historical backfill via `ae-cli analysis history-tag refresh --refresh-date YYYY-MM-DD` (where `${base_date:yyyy-MM-dd}` expands to the requested run date). A verified old snapshot with the same coverage can instead provide the baseline directly. For a versioned source, select exactly the verified snapshot. Saving and comparing the result is part of initialization.

```sql
SELECT e."<event_subject>" AS entity_id,
       MIN(e."<event_time>") AS first_time
FROM <event_table> e
WHERE e."$part_event" = '<event_name>'
  AND e."$part_date" BETWEEN '<first_partition>' AND '${base_date:yyyy-MM-dd}'
  AND e."<event_time>" >= TIMESTAMP '<business_start_midnight>'
  AND e."<event_time>" < TIMESTAMP '${base_date:yyyy-MM-dd} 00:00:00'
  AND e."<event_subject>" IS NOT NULL
GROUP BY e."<event_subject>"
```

**Daily merge.** Use the editor's `part_date` parameter for a single business day D (`params: [{"name":"date1","type":"part_date","recent_day":"1-1"}]`). On AE 6.0 and 6.1, `history_tag_<project_id>` stores integer `"$tag_date"` (`yyyyMMdd`) equal to the **run date** covering business days through `run_date - 1`, and filters by `cluster_name = '<new_tag_name>'` (not `tag_id`). Therefore, when running on day `D+1` with `recent_day: "1-1"`, `date1` selects `D`, which matches `"$tag_date" = D` (covering through `D-1`) and supplies `d = DATE 'D'` as the single new business day to merge. Confirm this date mapping with an actual history version and a same-cutoff reference.

In projects with timezone view enabled (`tzTimeViewEnable: true`), `${PartDate:date1}` expands to predicates on both `"$part_date"` (`yyyy-MM-dd`) and `"@vpc_tz_#event_time"` (`timestamp`). Expose both columns from `"$tag_date"` via `CROSS JOIN LATERAL` so `${PartDate:date1}` binds the exact prior snapshot without a `MAX("$tag_date")` shortcut:

```sql
WITH previous AS (
    SELECT h."<snapshot_subject>" AS entity_id,
           h."<timestamp_value_column>" AS first_time,
           CAST("@vpc_tz_#event_time" AS date) AS d
    FROM "hive"."ta"."history_tag_<project_id>" h
    CROSS JOIN LATERAL (
        VALUES (
            date_format(date_parse(CAST(h."$tag_date" AS varchar), '%Y%m%d'), '%Y-%m-%d'),
            date_parse(CAST(h."$tag_date" AS varchar), '%Y%m%d')
        )
    ) AS version_day("$part_date", "@vpc_tz_#event_time")
    WHERE h.cluster_name = '<new_tag_name>'
      AND ${PartDate:date1}
),
target_day AS (
    SELECT min(d) AS d
    FROM previous
    HAVING count(DISTINCT d) = 1
),
daily AS (
    SELECT e."<event_subject>" AS entity_id,
           min(e."<event_time>") AS first_time
    FROM <event_table> e
    CROSS JOIN target_day t
    WHERE e."$part_event" = '<event_name>'
      AND e."$part_date" = CAST(t.d AS varchar)
      AND e."<event_subject>" IS NOT NULL
    GROUP BY e."<event_subject>"
),
candidates AS (
    SELECT entity_id, first_time FROM previous
    UNION ALL
    SELECT entity_id, first_time FROM daily
)
SELECT entity_id, min(first_time) AS first_time
FROM candidates
GROUP BY entity_id
UNION ALL
SELECT NULL, CAST(NULL AS timestamp)
FROM (SELECT count(DISTINCT d) AS version_count FROM previous) version_check
WHERE IF(
    version_count = 1,
    BIGINT '0',
    CAST(concat('Expected one completed prior version, found ', CAST(version_count AS varchar)) AS bigint)
) <> 0
```

For cross-zone projects, map the business interval `[D 00:00, D+1 00:00)` into the verified physical partition time basis. For fixed offsets with event-local partitions, the shift is event offset minus tag offset. Include the confirmed missing-offset fallback in the offset range. Use `floor(min_shift_hours / 24)` for the earliest partition day relative to D and `ceil(max_shift_hours / 24)` for the latest. Filter `e."$part_date"` between these shifted dates using `date_add('day', <shift_days>, t.d)` and retain the exact business-day filter `CAST(<business_time_expr> AS date) = t.d`. Use the same range calculation for the initialization scan boundaries.

The final `UNION ALL` branch raises an error in its filter when the input does not contain exactly one version day. Keep the error cast as `bigint` regardless of the subject type. For an empty completed version, derive `target_day` and the version check from a verified completion record independent of member rows. Validate a boundary event, a second date and a replay with the identical prior-version key. Keep independent full-history SQL in the verification or initialization step.

## Other aggregates

- **Last occurrence time.** Use MAX on daily timestamps and on the combined saved and daily candidates.
- **Property on the first or last event.** Use `min_by(property, event_order)` or `max_by(property, event_order)` for the candidate. Preserve the original tie-breaker and first-null behavior. A nullable winner may need a separate presence flag. For overlapping windows, persist and compare the winner's ordering key along with its property. Historical priority for first, or daily priority for last, works only for ordered, contiguous windows. A first-event property can be a city or channel, so its value cannot serve as the ordering key.
- **Min/max of a measured value.** Apply the same extremum across the two inputs. Replaying unchanged observations preserves the result. Correcting or deleting an old extremum can require recomputation.
- **Cumulative count or amount.** Start from the previous closed day's result. Combine it with the complete contribution for D. For example, 10 through D-1 plus 3 on D must give 13 on both the initial run and its retry. If only the already-updated total of 13 is available, adding 3 again gives 16. Bind the new tag’s verified D−1 version on both executions. Stop deployment when the available storage cannot provide the required retry guarantee.

## Reconciliation

Use two independent relations at the same cutoff: a full computation from the source rule, and the saved tag result. Check duplicate and null subject IDs independently on each side before joining. Align native value types and retain a separate presence marker if null values are valid. This query assumes unique non-null subject keys.

```sql
WITH expected AS (<full_query_returning_entity_id_and_tag_value>),
     saved AS (<saved_query_returning_entity_id_and_tag_value>)
SELECT count(e.entity_id) AS expected_subjects,
       count(s.entity_id) AS saved_subjects,
       count(e.tag_value) AS expected_non_null,
       count(s.tag_value) AS saved_non_null,
       count_if(s.entity_id IS NULL) AS expected_only,
       count_if(e.entity_id IS NULL) AS saved_only,
       count_if(e.entity_id IS NOT NULL AND s.entity_id IS NOT NULL
                AND e.tag_value IS DISTINCT FROM s.tag_value) AS unequal_values
FROM expected e FULL JOIN saved s ON e.entity_id = s.entity_id
```

Require both one-sided counts and unequal values to be zero, or document and resolve an explained source change before cutover. Compare the saved baseline, the saved result after switching definitions and the saved result after replay. An empty event day should preserve historical state. If SQL returns rows but the saved tag is empty, check entity identity, value type and refresh completion. Late writes between queries can create drift. Use a stable cutoff or repeat against the same snapshot to isolate it.

Test recovery against a controlled reference or a test tag. Keep an active consumer's source available throughout a migration. Record the last covered business day, the first missing day, and whether a result came from simulation, a manual refresh or a scheduled run.
