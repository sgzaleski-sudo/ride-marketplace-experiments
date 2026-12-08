select
	rider_id,
	request_datetime	as requested_at,
	on_scene_datetime	as driver_on_scene_at,
	pulocationid		as pickup_zone_id,
	dolocationid		as dropoff_zone_id,
	trip_miles,
	base_passeneger_fare	as passenger_fare
from {{ source('raw', 'rider_trips') }}
