-- Weekly retention, overall and by acquisition channel (correctly weighted)
select
	week_number,
	round(100.0 * sum(riders_active) / sum(riders_observed), 1) as all_riders,
	round(100.0 * sum(riders_active) filter (where acquisition_channel = 'organic')
		    / sum(riders_observed) filter (where acquisition_channel = 'organic'), 1) as organic,
	round(100.0 * sum(riders_active) filter (where acquisition_channel = 'referral')
		    / sum(riders_observed) filter (where acquisition_channel = 'referral'), 1) as referral,
	round(100.0 * sum(riders_active) filter (where acquisition_channel = 'paid_promo')
		    / sum(riders_observed) filter (where acquisition_channel = 'paid_promo'), 1) as paid_promo
from marts.agg_cohort_retention
group by week_number
order by week_number;
