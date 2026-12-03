-- Certified trips only (all data-quality checks passed), with the metrics analysts use.

with certified as (
     select * from {{ ref('int_trips_flagged') }}
     where dq_passed
)

select
	trip_id,
	platform,
	requested_at,
	driver_on_scene_at,
	picked_up_at,
	dropped_off_at,
	pickup_zone_id,
	dropoff_zone_id,
	trip_miles,
	trip_seconds,
	passenger_fare,
	tips,
	driver_pay,

	-- time dimensions for grouping
	requested_at::date			                             as request_date,
	extract(hour from requested_at)::int				     as request_hour,
	extract(isodow from requested_at)::int				     as request_weekday, -- 1 = Monday

	-- derived metrics
	(extract(epoch from driver_on_scene_at - requested_at) / 60)::float8 as wait_minutes,
	trip_miles / nullif(trip_seconds / 3600.0::float8, 0)  	 	     as speed_mph,
	passenger_fare / nullif(trip_miles, 0)		   		     as fare_per_mile,
	driver_pay / nullif(passenger_fare, 0)				     as driver_pay_share

from certified
