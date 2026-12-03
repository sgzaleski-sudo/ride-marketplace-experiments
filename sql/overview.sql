select count(*)			as trips,
       min(request_datetime)	as first_request,
       max(request_datetime)	as last_request
from raw.trips;
