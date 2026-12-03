-- Closure test: does every data-quality check catch its ~400 planted defects?
select
	count(*)				as total_rows,
	sum(dq_duplicate::int)			as duplicates,
	sum(dq_missing_zone::int)		as missing_zone,
	sum(dq_negative_fare::int)		as negative_fare,
	sum(dq_dropoff_before_pickup::int)	as dropoff_before_pickup,
	sum(dq_zero_distance::int)		as zero_distance,
	sum(dq_on_scene_before_request::int)	as on_scene_before_request,
	round(avg(dq_passed::int) * 100, 2)	as pct_passed
from intermediate.int_trips_flagged;
