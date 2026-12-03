with daily as (
     select request_datetime::date as day,
     	    pulocationid	   as zone_id,
	    count(*)		   as trips
     from raw.trips
     group by 1, 2
),
ranked as (
       select day, zone_id, trips,
       	      rank() over (partition by day order by trips desc) as rnk
       from daily
)
select day, zone_id, trips
from ranked
where rnk = 1
order by day
limit 7;
