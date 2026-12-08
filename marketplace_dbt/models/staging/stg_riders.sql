select
	rider_id,
	signup_datetime					as signed_up_at,
	date_trunc('week', signup_datetime)::date	as cohort_week,   --Monday of the signup week
	acquisition_channel,
	home_zone_id
from {{ source('raw', 'riders') }}
