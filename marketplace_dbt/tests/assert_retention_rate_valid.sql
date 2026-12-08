select * from {{ ref('agg_cohort_retention') }}
where retention_rate < 0 or retention_rate > 1 or riders_active > riders_observed
