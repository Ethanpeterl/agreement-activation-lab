-- One row per randomized account, whether or not it generated a user event.
WITH canonical_events AS (
    SELECT event_id, account_id, kind, occurred_at
    FROM raw_events
    WHERE ingested_at < $as_of
    QUALIFY row_number() OVER (PARTITION BY event_id ORDER BY ingested_at) = 1
)
SELECT
    a.account_id,
    a.stratum,
    a.arm,
    a.assigned_at,
    CAST(count(*) FILTER (WHERE e.kind = 'onboarding_seen'
        AND e.occurred_at < a.assigned_at + INTERVAL 14 DAY) > 0 AS INTEGER) AS exposed,
    CAST(count(*) FILTER (WHERE e.kind = 'draft_created'
        AND e.occurred_at < a.assigned_at + INTERVAL 14 DAY) > 0 AS INTEGER) AS draft,
    CAST(count(*) FILTER (WHERE e.kind = 'envelope_sent'
        AND e.occurred_at < a.assigned_at + INTERVAL 14 DAY) > 0 AS INTEGER) AS sent,
    CAST(count(*) FILTER (WHERE e.kind = 'envelope_completed'
        AND e.occurred_at < a.assigned_at + INTERVAL 14 DAY) > 0 AS INTEGER) AS activated,
    CAST(count(*) FILTER (WHERE e.kind = 'support_contacted'
        AND e.occurred_at < a.assigned_at + INTERVAL 30 DAY) > 0 AS INTEGER) AS support,
    CAST(count(*) FILTER (WHERE e.kind = 'account_canceled'
        AND e.occurred_at < a.assigned_at + INTERVAL 60 DAY) > 0 AS INTEGER) AS canceled
FROM assignments AS a
LEFT JOIN canonical_events AS e ON e.account_id = a.account_id
WHERE a.assigned_at + INTERVAL 60 DAY <= $as_of
GROUP BY a.account_id, a.stratum, a.arm, a.assigned_at
ORDER BY a.account_id
