select trip_id, passenger_fare, tips, driver_pay
from {{ ref('fct_trips') }}
where passenger_fare < 0 or tips < 0 or driver_pay < 0
