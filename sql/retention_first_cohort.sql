-- Weekly retention of the first sign-up cohort (riders who signed up in the week of 5 Jan 2026)
-- "Week n" = days n*7 to n*7+6 after the rider\s own sign-up time.

with cohort as (

     select rider_id, signup_datetime
     from raw.riders
     where date_trunc('week', signup_datetime) = '2026-01-05'
),

activity as (

	 select distinct
	 	t.rider_id,
		floor(extract(epoch from t.request_datetime - c.signup_datetime) / (7 * 24 * 3600))::int
		    as week_number
	from raw.rider_trips t
	join cohort c on c.rider_id = t.rider_id
	
)

select
	week_number,
	count(*)							as active_riders,
	round(100.0 * count(*) / (select count(*) from cohort), 1)	as retention_pct
from activity
where week_number between 0 and 8
group by week_number
order by week_number;
