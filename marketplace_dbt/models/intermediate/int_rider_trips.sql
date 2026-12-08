select
	t.rider_id,
	t.requested_at,
	t.pickup_zone_id,
	t.passenger_fare,
	r.signed_up_at,
	r.cohort_week,
	r.acquisition_channel,
	(extract(epoch from t.driver_on_scene_at - t.requested_at) / 60)::float	as wait_minutes,
	floor(extract(epoch from t.requested_at - r.signed_up_at) / (7 * 24 * 3600))::int as week_number,
	t.requested_at < r.signed_up_at		  		       	      		  as dq_before_signup
from {{ ref('stg_rider_trips') }} t
join {{ ref('stg_riders') }} r on r.rider_id = t.rider_id
