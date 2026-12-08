-- One row per activated rider who can be followed for 8 weeks.
-- Features: the first 14 days after sign-up (weeks 0-1).
-- Label: churned = no trip at all in weeks 4-7.

with weeks as (
     select * from {{ ref('int_rider_weeks') }}
),

followable as (
	   -- week 7 is fully inside the data, so weeks 4-7 can be judged
	   select rider_id from weeks where week_number = 7
),

early as (
      select
	rider_id,
	max(acquisition_channel)				   as acquisition_channel,
	sum(n_trips)						   as trips_first_2w,
	sum(is_active::int)					   as active_weeks_first_2w,
	sum(revenue)						   as revenue_first_2w,
	sum(n_long_waits)					   as long_waits_first_2w,
	sum(avg_wait_minutes * n_trips) / nullif(sum(n_trips), 0)  as avg_wait_first_2w
from weeks
where week_number in (0, 1)
group by rider_id
),

later as (

      select rider_id, sum(n_trips) as trips_weeks_4_7
      from weeks
      where week_number between 4 and 7
      group by rider_id
)

select
	e.*,
	l.trips_weeks_4_7 = 0 as churned
from early e
join followable f on f.rider_id = e.rider_id
join later l	  on l.rider_id = e.rider_id
where e.trips_first_2w > 0
