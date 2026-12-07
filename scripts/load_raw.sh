#!/usr/bin/env bash
# Create the raw tables and bulk-load the CSV files into Postgres
set -euo pipefail     # stop at first error

DB="psql -h localhost -U ride -d rides -v ON_ERROR_STOP=1"

$DB -f scripts/create_raw_tables.sql
$DB -c "\copy raw.trips from 'data/raw/trips.csv' with (format csv, header true)"
$DB -c "\copy raw.zones from 'data/raw/zones.csv' with (format csv, header true)"
$DB -c "select count(*) as trips from raw.trips;"
$DB -c "\copy raw.riders from 'data/raw/riders.csv' with (format csv, header true)"
$DB -c "\copy raw.rider_trips from 'data/raw/rider_trips.csv' with (format csv, header true)"
