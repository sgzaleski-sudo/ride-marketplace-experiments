-- Cohort retention: one row per sign-up week, acquisition channel and week since sign-up.
-- Overall retention = sum(riders_active) / sum(riders_observed), never an average of rates

select
	cohort_week,
	acquisition_channel,
	week_number,
	count(*)		as riders_observed,
	sum(is_active::int)	as riders_active,
	avg(is_active::int)	as retention_rate,
	sum(revenue)		as revenue
from {{ ref('int_rider_weeks') }}
group by 1, 2, 3
