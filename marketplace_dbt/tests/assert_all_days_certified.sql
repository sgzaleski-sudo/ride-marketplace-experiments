-- Warn (don't fail) if a day falls below the certification threshold.
{{ config(severity='warn') }}
select request_date, pass_rate
from {{ ref('dq_daily_report') }}
where not is_certified
