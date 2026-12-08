-- Grain check: one row per rider and week.
select rider_id, week_number, count(*) as n
from {{ ref('in_rider_weeks') }}
group by 1, 2
having count(*) > 1
