-- Marketplace panel: one row per pickup zone and hour.

select
	pickup_zone_id,
	date_trunc('hour', requested_at)				as hour_start,
	request_date,
	request_hour,
	request_weekday,
	count(*)							as n_trips,
	avg(wait_minutes)						as avg_wait_minutes,
	percentile_cont(0.5) within group (order by wait_minutes)	as median_wait_minutes,
	percentile_cont(0.9) within group (order by wait_minutes)	as p90_wait_minutes,
	avg(passenger_fare)  	    	  	    			as avg_fare,
	avg(driver_pay)							as avg_driver_pay,
	sum(passenger_fare)						as gross_bookings
from {{ ref('fct_trips') }}
group by 1, 2, 3, 4, 5
