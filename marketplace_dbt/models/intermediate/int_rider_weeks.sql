-- One row per rider and week since sign-up, for every week fully inside the data.
-- Weeks without trips are kept (is_active = false): they belong in the retention denominator.

with riders as (
     select * from {{ ref('stg_riders') }}
),

weekly_trips as (
	     select
		rider_id,
		week_number,
		count(*)						  as n_trips,
		sum(passenger_fare)					  as revenue,
		avg(wait_minutes)					  as avg_wait_minutes,
		sum((wait_minutes > {{ var('long_wait_minutes') }})::int) as n_long_waits
	     from {{ ref('int_rider_trips') }}
	     where not dq_before_signup
	     group by rider_id, week_number
),

grid as (
     -- every rider x weeks 0...12, keeping only weeks that ended before the data ends
     select r.rider_id, r.cohort_week, r.acquisition_channel, w.week_number
     from riders r
     cross join generate_series(0, 12) as w(week_number)
     where r.signed_up_at + (w.week_number + 1) * interval '7 days'
           <= timestamp '{{ var("rider_data_end") }}'
)

select
	g.rider_id,
	g.cohort_week,
	g.acquisition_channel,
	g.week_number,
	coalesce(wt.n_trips, 0)		as n_trips,
	coalesce(wt.revenue, 0)		as revenue,
	wt.avg_wait_minutes,
	coalesce(wt.n_long_waits, 0)	as n_long_waits,
	coalesce(wt.n_trips, 0) > 0	as is_active
from grid g
left join weekly_trips wt
     on wt.rider_id = g.rider_id
     and wt.week_number = g.week_number
