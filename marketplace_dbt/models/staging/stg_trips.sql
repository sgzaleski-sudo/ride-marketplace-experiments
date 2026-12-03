with source as (
     select * from {{ source('raw', 'trips') }}
),
renamed as (
	select
		-- the raw data has no trip ID, so we number the rows ourselves
		row_number() over (
			     order by request_datetime, pickup_datetime, pulocationid, dolocationid
		)	     	      		as trip_id,
		case hvfhs_license_num
		     when 'HV0003' then 'uber'
		     when 'HV0005' then 'lyft'
		     else 'other'
		end				as platform,

                request_datetime		as requested_at,
		on_scene_datetime		as driver_on_scene_at,
		pickup_datetime			as picked_up_at,
		dropoff_datetime		as dropped_off_at,
		pulocationid			as pickup_zone_id,
		dolocationid			as dropoff_zone_id,
		trip_miles,
		trip_time			as trip_seconds,
		base_passenger_fare		as passenger_fare,
		tips,
		driver_pay
	from source

)

select * from renamed
