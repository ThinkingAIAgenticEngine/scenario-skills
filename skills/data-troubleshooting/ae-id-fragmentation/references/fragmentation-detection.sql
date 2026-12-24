-- Confirm fragmentation between account-only and visitor-only identities using the exact query.
-- Example tables ta.v_event_2 and ta.v_user_2 only illustrate project suffixes.
-- Use scripts/build_queries.py to insert the exact identifiers discovered for the current project.
-- Never execute the query with example suffixes copied from another project.
WITH
co_occur AS (
    SELECT
        "#account_id" AS acc,
        "#distinct_id" AS dis,
        COUNT(*) AS co_occur_count,
        MIN({{EVENT_TIME_COLUMN}}) AS first_co_occur_time,
        MAX({{EVENT_TIME_COLUMN}}) AS last_co_occur_time
    FROM {{EVENT_TABLE}}
    WHERE "$part_date" BETWEEN {{START_DATE}} AND {{END_DATE}}
      AND "#account_id" IS NOT NULL AND "#account_id" <> ''
      AND "#distinct_id" IS NOT NULL AND "#distinct_id" <> ''
    GROUP BY "#account_id", "#distinct_id"
),
user_acc AS (
    SELECT
        u1."#account_id" AS acc,
        u1."#user_id" AS acc_user_id,
        u1."#reg_time" AS acc_reg_time,
        u1."#active_time" AS acc_active_time
    FROM {{USER_TABLE}} u1
    WHERE u1."#account_id" IS NOT NULL AND u1."#account_id" <> ''
      {{REG_TIME_FILTER}}
      AND (u1."#distinct_id" IS NULL OR u1."#distinct_id" = '')
      AND NOT EXISTS (
          SELECT 1 FROM {{USER_TABLE}} u2
          WHERE u2."#account_id" = u1."#account_id"
            AND u2."#distinct_id" IS NOT NULL AND u2."#distinct_id" <> ''
      )
),
user_dis AS (
    SELECT
        u1."#distinct_id" AS dis,
        u1."#user_id" AS dis_user_id,
        u1."#active_time" AS dis_active_time
    FROM {{USER_TABLE}} u1
    WHERE u1."#distinct_id" IS NOT NULL AND u1."#distinct_id" <> ''
      AND (u1."#account_id" IS NULL OR u1."#account_id" = '')
      AND NOT EXISTS (
          SELECT 1 FROM {{USER_TABLE}} u2
          WHERE u2."#distinct_id" = u1."#distinct_id"
            AND u2."#account_id" IS NOT NULL AND u2."#account_id" <> ''
      )
)
SELECT
    b.acc AS account_id,
    b.dis AS distinct_id,
    ua.acc_user_id AS acc_side_user_id,
    ud.dis_user_id AS dis_side_user_id,
    ua.acc_reg_time AS acc_side_reg_time,
    ua.acc_active_time AS acc_side_active_time,
    ud.dis_active_time AS dis_side_active_time,
    b.co_occur_count,
    b.first_co_occur_time,
    b.last_co_occur_time
FROM co_occur b
JOIN user_acc ua ON ua.acc = b.acc
JOIN user_dis ud ON ud.dis = b.dis
WHERE ua.acc_user_id <> ud.dis_user_id
ORDER BY b.acc, b.dis
