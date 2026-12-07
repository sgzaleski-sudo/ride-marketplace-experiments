-- Raw landing tables: one column per CSV column, in the same order
create schema if not exists raw;

drop table if exists raw.trips cascade;
create table raw.trips(
       hvfhs_license_num	text,
       request_datetime		timestamp,
       on_scene_datetime	timestamp,
       pickup_datetime		timestamp,
       dropoff_datetime		timestamp,
       pulocationid		integer,
       dolocationid		integer,
       trip_miles		double precision,
       trip_time		integer,
       base_passenger_fare	double precision,
       tips			double precision,
       driver_pay		double precision
       
);

drop table if exists raw.zones cascade;
create table raw.zones (
       locationid	integer primary key,
       x	       	double precision,
       y	       	double precision,
       popularity      	double precision,
       supply_tightness	double precision
);

drop table if exists raw.riders cascade;
create table raw.riders (
       rider_id			integer primary key,
       signup_datetime		timestamp,
       acquisition_channel	text,
       home_zone_id		integer
);

drop table if exists raw.rider_trips cascade;
create table raw.rider_trips (
       rider_id			integer,
       request_datetime		timestamp,
       on_scene_datetime	timestamp,
       pulocationid		integer,
       dolocationid		integer,
       trip_miles		double precision,
       base_passeneger_fare	double precision
);
