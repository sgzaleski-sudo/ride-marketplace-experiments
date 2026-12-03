-- Certified trips must run request -> pickup -> dropoff in that order.
select trip_id, requested_at, picked_up_at, dropped_off_at
from {{ ref('fct_trips') }}
where picked_up_at < requested_at
      or dropped_off_at <= picked_up_at
