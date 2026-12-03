select extract(hour from request_datetime) as hour,
       count(*)	    	 		   as trips
from raw.trips
group by 1	-- "1" = the first column in the select list
order by 1;
