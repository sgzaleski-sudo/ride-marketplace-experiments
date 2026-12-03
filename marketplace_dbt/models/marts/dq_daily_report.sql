-- Daily data-quality report: how many raw rows failed each check, the pass rate,
-- and whether the day meets the certification threshold.

select
	requested_at::date					as request_date,
	count(*)						as n_raw_rows,
	sum(dq_passed::int)					as n_certified_rows,
	sum(dq_duplicate::int)					as n_duplicate,
	sum(dq_missing_zone::int)				as n_missing_zone,
	sum(dq_negative_fare::int)				as n_negative_fare,
	sum(dq_dropoff_before_pickup::int)			as n_dropoff_before_pickup,
	sum(dq_zero_distance::int)				as n_zero_distance,
	sum(dq_on_scene_before_request::int)			as n_on_scene_before_request,
	round(avg(dq_passed::int), 4)				as pass_rate,
	avg(dq_passed::int) >= {{ var('dq_min_pass_rate') }}	as is_certified
from {{ ref('int_trips_flagged') }}
group by 1
order by 1
	
