"""Generate synthetic ride-hailing trips in the NYC TLC high-volume FHV format.

Useage:
       python scripts/generate_trips.py --n-trips 200000 --days 28
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

# Relative demand per hour of day (index 0 = midnight, 23 = 11pm)
WEEKDAY_HOURLY = np.array([0.35, 0.22, 0.15, 0.12, 0.15, 0.30, 0.60, 0.95, 1.20, 1.00, 0.85, 0.85, 0.90, 0.90, 0.95, 1.05, 1.15, 1.30, 1.40, 1.25, 1.10, 1.00, 0.85, 0.60])
WEEKEND_HOURLY = np.array([0.90, 0.85, 0.70, 0.50, 0.30, 0.20, 0.25, 0.35, 0.50, 0.70, 0.90, 1.00, 1.05, 1.05, 1.05, 1.05, 1.10, 1.15, 1.20, 1.20, 1.15, 1.15, 1.10, 1.00])
DAY_FACTOR = np.array([0.95, 0.97, 1.00, 1.03, 1.15, 1.20, 0.95]) # Mon...Sun
RUSH_HOURS = [7, 8, 9, 16, 17, 18, 19]
NIGHT_HOURS = [0, 1, 2, 3, 4, 5]

def make_zones(n_zones, rng):
    """One row per zone: position on a 20x20 mile map, popularity, supply tightness."""
    popularity = rng.lognormal(mean=0, sigma=0.7, size=n_zones)
    return pd.DataFrame({
        "LocationID": np.arange(1, n_zones + 1),
        "x": rng.uniform(0, 20, n_zones),
        "y": rng.uniform(0, 20, n_zones),
        "popularity": popularity / popularity.sum(),  # probabilities, sum to 1
        "supply_tightness": rng.normal(0, 0.25, n_zones),  # > 0 means fewer drivers --> longer waits
    })

def inject_dq_defects(trips, rate, rng):
    """Plant realistic data-quality defects. Each of the 6 types hits rate/6 of the rows.
       The dbt model int_trips_flagged must catch every one of them."""
    trips = trips.copy()
    n = len(trips)
    k = max(1, int(rate * n / 6))   # rows per defect type

    def pick():
        return rng.choice(n, size=k, replace=False)

    # 1. missing dropoff zone (Int64 = integer column that allows missing values)
    trips["DOLocationID"] = trips["DOLocationID"].astype("Int64")
    trips.loc[pick(), "DOLocationID"] = pd.NA
    # 2. negative fare (e.g. refunds booked as trips)
    i = pick()
    trips.loc[i, "base_passenger_fare"] = -trips.loc[i, "base_passenger_fare"]
    # 3. dropoff before pickup (clock errors)
    i = pick()
    trips.loc[i, "dropoff_datetime"] = (trips.loc[i, "pickup_datetime"] - pd.to_timedelta(rng.integers(60, 3600, k), unit="s"))
    # 4. zero distance on a long trip (GPS failure)
    i = pick()
    trips.loc[i, "trip_miles"] = 0.0
    # 5. drivere "arrives" before the ride was requested
    i = pick()
    trips.loc[i, "on_scene_datetime"] = (trips.loc[i, "request_datetime"] - pd.to_timedelta(rng.integers(60, 600, k), unit="s"))
    # 6. exact duplicate rows (the same record loaded twice)
    duplicates = trips.iloc[pick()]
    return pd.concat([trips, duplicates], ignore_index=True)

def generate(n_trips, days, n_zones, start, seed, dq_rate=0.0):
    rng = np.random.default_rng(seed)  # modern replacement for np.random.seed(...)
    zones = make_zones(n_zones, rng)
    start_ts = pd.Timestamp(start)

    #-------------------------------------------------------------------------
    # Demand weight for every (day, hour) "slot": a days x 24 matrix.
    weekday_of_day = (start_ts.dayofweek + np.arange(days)) % 7 # 0=Mon...6=Sun, per day
    is_weekend = weekday_of_day >= 5
    hourly = np.where(is_weekend[:, None], WEEKEND_HOURLY, WEEKDAY_HOURLY) # pick a profit per day
    slot_weight = (hourly * DAY_FACTOR[weekday_of_day][:, None]).ravel() # flatten to days*24
    # Draw a slot for every trip, proportional to demand
    slot = rng.choice(days * 24, size=n_trips, p=slot_weight / slot_weight.sum())
    day, hour = slot // 24, slot % 24
    demand = slot_weight[slot]          # how busy that hour was
    request = (start_ts
               + pd.to_timedelta(day, unit="D")
               + pd.to_timedelta(hour, unit="h")
               + pd.to_timedelta(rng.uniform(0, 3600, n_trips), unit="s"))

    #----------------------------------------------------------------------
    popularity = zones["popularity"].to_numpy()
    pickup_idx = rng.choice(n_zones, size=n_trips, p=popularity)

    x, y = zones["x"].to_numpy(), zones["y"].to_numpy()
    dist = np.hypot(x[:, None] - x[None, :], y[:, None] - y[None, :]) #n_zones x n_zones miles

    dropoff_prob = popularity[None, :] * np.exp(-dist / 2.0)  # far away zones less likely
    dropoff_prob /= dropoff_prob.sum(axis=1, keepdims=True)   # each row sums to 1

    cdf = dropoff_prob.cumsum(axis=1)
    u = rng.uniform(size=n_trips)
    dropoff_idx = (u[:, None] > cdf[pickup_idx]).sum(axis=1)  # inverse CDF sampling
    dropoff_idx = np.minimum(dropoff_idx, n_zones - 1)

    #--------------------------------------------------------------------------3. wait time
    tightness = zones["supply_tightness"].to_numpy()[pickup_idx]
    wait_scale = 1.6 * np.exp(tightness) * (0.7 + 0.5 * demand)
    wait_min = rng.gamma(shape=2.2, scale=wait_scale) + 0.5
    on_scene = request + pd.to_timedelta(wait_min * 60, unit="s")
    pickup_time = on_scene + pd.to_timedelta(rng.uniform(20, 150, n_trips), unit="s")

    #--------------------------------------------------------------------------4. distance, duration, money
    same_zone = pickup_idx == dropoff_idx
    miles = np.where(same_zone,
                      rng.uniform(0.4, 2.0, n_trips),
                      dist[pickup_idx, dropoff_idx] * 1.3 * rng.lognormal(0, 0.15, n_trips) + 0.3)

    base_speed = np.where(np.isin(hour, RUSH_HOURS), 9.0,
                          np.where(np.isin(hour, NIGHT_HOURS), 20.0, 13.0))

    speed_mph = base_speed * rng.lognormal(0, 0.18, n_trips)
    trip_seconds = np.round(miles / speed_mph * 3600 + 60).astype(int)
    dropoff_time = pickup_time + pd.to_timedelta(trip_seconds, unit="s")

    surge = np.clip(1 + 0.6 * np.maximum(0, demand - 1) + rng.normal(0, 0.05, n_trips), 1.0, 2.5)
    fare = np.maximum(7.5, (2.5 + 1.6 * miles + 0.55 * trip_seconds / 60) * surge).round(2)
    driver_pay = (fare * np.clip(rng.normal(0.72, 0.05, n_trips), 0.5, 0.9)).round(2)
    tips = np.where(rng.uniform(size=n_trips) < 0.2,
                    (fare * rng.uniform(0.08, 0.25, n_trips)).round(2), 0.0)

    #------------------------------------------------------------------------5. assemble
    location_id = zones["LocationID"].to_numpy()
    trips = pd.DataFrame({
        "hvfhs_license_num": np.where(rng.uniform(size=n_trips) < 0.72, "HV0003", "HV0005"),
        "request_datetime": request,
        "on_scene_datetime": on_scene,
        "pickup_datetime": pickup_time,
        "dropoff_datetime": dropoff_time,
        "PULocationID": location_id[pickup_idx],
        "DOLocationID": location_id[dropoff_idx],
        "trip_miles": miles.round(3),
        "trip_time": trip_seconds,
        "base_passenger_fare": fare,
        "tips": tips,
        "driver_pay": driver_pay,
    })

    for col in ["request_datetime", "on_scene_datetime", "pickup_datetime", "dropoff_datetime"]:
        trips[col] = trips[col].dt.floor("s")      # whole seconds, like the real data

    if dq_rate > 0:
        trips = inject_dq_defects(trips, dq_rate, rng)
    trips = trips.sort_values("request_datetime").reset_index(drop=True)
    return trips, zones

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--n-trips", type=int, default=200_000)
    p.add_argument("--days", type=int, default=28)
    p.add_argument("--n-zones", type=int, default=60)
    p.add_argument("--start", default="2026-01-05") # default to a Monday
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--dq-rate", type=float, default=0.012, help="share of rows with a data defect")
    p.add_argument("--out", default="data/raw/trips.csv")
    args = p.parse_args()

    trips, zones = generate(args.n_trips, args.days, args.n_zones, args.start, args.seed, args.dq_rate)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)   # create data/raw if missing
    trips.to_csv(out, index=False)
    zones.to_csv(out.parent / "zones.csv", index=False)
    print(f"wrote {len(trips):,} trips to {out} and {len(zones)} zones to {out.parent / 'zones.csv'}")
