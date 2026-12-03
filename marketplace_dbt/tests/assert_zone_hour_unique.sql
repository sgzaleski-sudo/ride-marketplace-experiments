-- Grain check: exactly one row per zone and hour.
select pickup_zone_id, hour_start, count(*) as n
from {{ ref('agg_zone_hour') }}
group by 1, 2
having count(*) > 1
