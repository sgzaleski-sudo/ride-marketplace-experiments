with zone_wait as (
     select pulocationid as zone_id,
     	    avg(extract(epoch from on_scene_datetime - request_datetime) / 60) as avg_wait_min
     from raw.trips
     group by pulocationid
)
select round(corr(z.supply_tightness, w.avg_wait_min::float8)::numeric, 3) as correlation
from zone_wait w
join raw.zones z on z.locationid = w.zone_id;
