select request_date, n_raw_rows, n_certified_rows, pass_rate, is_certified
from marts.dq_daily_report
order by request_date
limit 7;
