-- One boolean flag per data-quality check, plus dq_passed = "passed all checks".
-- Every row is kept, so the quality report can account for 100% of the input.

with trips as (
     select * from {{ ref('stg_trips') }}
),

ranked as (
       -- number of identical rows 1, 2, 3, ...: anything after the first copy is a duplicate
       select
	*,
	row_number() over (
		     partition by platform, requested_at, picked_up_at, dropped_off_at,
		     	       	  pickup_zone_id, dropoff_zone_id, trip_miles, passenger_fare
		     order by trip_id
	) as duplicate_rank
       from trips
),

flagged as (
	select
		*,
		duplicate_rank > 1					as dq_duplicate,
		(pickup_zone_id is null or dropoff_zone_id is null)	as dq_missing_zone,
		coalesce(passenger_fare < 0, true)	      		as dq_negative_fare,
		coalesce(dropped_off_at <= picked_up_at, true)		as dq_dropoff_before_pickup,
		coalesce(trip_miles <= 0 and trip_seconds > 120, false) as dq_zero_distance,
		coalesce(driver_on_scene_at < requested_at, false)	as dq_on_scene_before_request
	from ranked
)

select
	*,
	not (
	    dq_duplicate or dq_missing_zone or dq_negative_fare
	    or dq_dropoff_before_pickup or dq_zero_distance or dq_on_scene_before_request
	) as dq_passed
from flagged
