-- Warn if more than 1% of rider trips happen before the rider signed up.
{{ config(severity='warn') }}
select count(*) filter (where dq_before_signup) as n_before, count(*) as n_total
from {{ ref('int_rider_trips') }}
having count(*) filter (where dq_before_signup) > 0.01 * count(*)
