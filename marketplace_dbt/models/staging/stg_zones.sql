select
	locationid	as zone_id,
	x		as x_miles,
	y		as y_miles,
	popularity,
	supply_tightness
from {{ source('raw', 'zones') }}
