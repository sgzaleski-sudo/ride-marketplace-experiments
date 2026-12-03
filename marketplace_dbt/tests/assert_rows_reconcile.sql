-- Row accounting: every raw row is either certified (in fct_trips) or counted
-- as failed in the daily report. Nothing may disappear silently.

with counts as (
     select
	(select count(*) from {{ source('raw', 'trips') }})				as n_raw,
	(select count(*) from {{ ref('fct_trips') }})					as n_certified,
	(select sum(n_raw_rows - n_certified_rows) from {{ ref('dq_daily_report') }})	as n_failed
)
select * from counts
where n_raw != n_certified + n_failed
