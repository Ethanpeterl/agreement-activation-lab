with config as (
    select {{ activation_timestamp("'" ~ var('as_of') ~ "'") }} as as_of
),
assignment as (
    select account_id, stratum, arm, {{ activation_timestamp('assigned_at') }} as assigned_at
    from {{ ref('assignments') }}
),
receipts as (
    select
        event_id, account_id, kind,
        {{ activation_timestamp('occurred_at') }} as occurred_at,
        {{ activation_timestamp('ingested_at') }} as ingested_at
    from {{ ref('events') }}
),
canonical as (
    select r.account_id, r.kind, r.occurred_at
    from receipts as r
    cross join config as c
    where r.ingested_at < c.as_of
    qualify row_number() over (partition by r.event_id order by r.ingested_at) = 1
),
mature as (
    select a.*, {{ activation_window('a.assigned_at', 14) }} as d14,
        {{ activation_window('a.assigned_at', 30) }} as d30,
        {{ activation_window('a.assigned_at', 60) }} as d60
    from assignment as a
    cross join config as c
    where {{ activation_window('a.assigned_at', 60) }} <= c.as_of
)
select
    a.account_id,
    a.stratum,
    a.arm,
    max(case when c.kind = 'onboarding_seen' and c.occurred_at < a.d14 then 1 else 0 end) as exposed,
    max(case when c.kind = 'draft_created' and c.occurred_at < a.d14 then 1 else 0 end) as draft,
    max(case when c.kind = 'envelope_sent' and c.occurred_at < a.d14 then 1 else 0 end) as sent,
    max(case when c.kind = 'envelope_completed' and c.occurred_at < a.d14 then 1 else 0 end) as activated,
    max(case when c.kind = 'support_contacted' and c.occurred_at < a.d30 then 1 else 0 end) as support,
    max(case when c.kind = 'account_canceled' and c.occurred_at < a.d60 then 1 else 0 end) as canceled
from mature as a
left join canonical as c on a.account_id = c.account_id
group by a.account_id, a.stratum, a.arm
