"""Generate riders who come back week after week, or stop (churn).

Adds a rider-level data set next to the existing trips, so retention, cohorts
and churn can be analyzed. The existing trips file is not touched.

Built-in ground truth (so the analysis can be checked):
  * riders sign up in weekly cohorts during the first 9 weeks
  * three acquisition channels: organic, referral, paid_promo
  * churn becomes MORE likely after long waits (> 8 minutes), for paid_promo
    riders, and LESS likely the more trips a rider has already taken

Usage (from the project root):
    python scripts/generate+riders.py
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

# relative demand by hour of day (same shape as the trip generator, weekdays)
HOURLY = np.array([0.35, 0.22, 0.15, 0.12, 0.15, 0.30, 0.60, 0.95, 1.20, 1.00, 0.85, 0.85,
                   0.90, 0.90, 0.95, 1.05, 1.15, 1.30, 1.40, 1.25, 1.10, 1.00, 0.85, 0.60])
CHANNELS = ["organic", "referral", "paid_promo"]
CHANNEL_SHARE = [0.5, 0.2, 0.3]
BAD_WAIT_MINUTES = 8.0

def sigmoid(x):
    return 1 / (1 + np.exp(-x))

def generate(zones, n_riders, weeks, signup_weeks, start, seed):
    rng = np.random.default_rng(seed)
    start_ts = pd.Timestamp(start)
    n_zones = len(zones)
    popularity = zones["popularity"].to_numpy()
    tightness = zones["supply_tightness"].to_numpy()
    zone_ids = zones["LocationID"].to_numpy()
    x, y = zones["x"].to_numpy(), zones["y"].to_numpy()
    dist = np.hypot(x[:, None] - x[None, :], y[:, None] - y[None, :])

    # ------------------------------------------------------- riders
    signup_week = rng.integers(0, signup_weeks, n_riders)
    signup_offset_days = rng.uniform(0, 7, n_riders)
    channel_idx = rng.choice(3, size=n_riders, p=CHANNEL_SHARE)
    home_zone = rng.choice(n_zones, size=n_riders, p=popularity)
    trips_per_week = rng.lognormal(np.log(1.3), 0.6, n_riders) * np.where(channel_idx == 2, 0.8, 1.0)
    is_promo = (channel_idx == 2).astype(float)

    alive = np.ones(n_riders, dtype=bool)
    churn_week = np.full(n_riders, -1)
    cum_trips = np.zeros(n_riders)
    trip_parts = []

    # ------------------------------------------- week by week
    for w in range(weeks):
        active = alive & (signup_week <= w)
        # in the sign-up week, only the days after signing up count
        exposure = np.where(signup_week == w, (7 - signup_offset_days) / 7, 1.0)
        n_trips = np.where(active, rng.poisson(trips_per_week * exposure), 0)

        rider = np.repeat(np.arange(n_riders), n_trips)   # one entry per trip
        k = len(rider)
        if k:
            # time: a day in this week (after sign-up in the first week), an hour by demand
            earliest = np.where(signup_week[rider] == w, signup_offset_days[rider], 0.0)
            day = earliest + rng.uniform(0, 1, k) * (7 - earliest)
            hour = rng.choice(24, size=k, p=HOURLY / HOURLY.sum())
            request = (start_ts + pd.to_timedelta(w * 7 + np.floor(day), unit="D")
                       + pd.to_timedelta(hour * 3600 +rng.uniform(0, 3600, k), unit="s"))

            # where: usually the home zone, otherwise anywhere by popularity
            from_home = rng.uniform(size=k) < 0.6
            pickup = np.where(from_home, home_zone[rider], rng.choice(n_zones, size=k, p=popularity))
            dropoff_prob = popularity[None, :] * np.exp(-dist[pickup] / 2.0)
            cdf = (dropoff_prob / dropoff_prob.sum(axis=1,keepdims=True)).cumsum(axis=1)
            dropoff = np.minimum((rng.uniform(size=k)[:, None] > cdf).sum(axis=1), n_zones - 1)

            # wait time: same model as the trip generator (zone tightness x demand)

            demand = HOURLY[hour]
            wait_min = rng.gamma(2.2, 1.6 * np.exp(tightness[pickup]) * (0.7 + 0.5 * demand)) + 0.5
            miles = np.where(pickup == dropoff, rng.uniform(0.4, 2.0, k),
                             dist[pickup, dropoff] * 1.3 * rng.lognormal(0, 0.15, k) + 0.3)
            fare = np.maximum(7.5, 2.5 + 1.6 * miles + 0.55 * miles / 13 * 60).round(2)

            trip_parts.append(pd.DataFrame({
                "rider_id": rider + 1,
                "request_datetime": request.floor("s"),
                "on_scene_datetime": (request + pd.to_timedelta(wait_min * 60, unit="s")).floor("s"),
                "PULocationID": zone_ids[pickup],
                "DOLocationID": zone_ids[dropoff],
                "trip_miles": miles.round(3),
                "base_passeneger_fare": fare,
            }))
            bad_waits = np.bincount(rider, weights=(wait_min > BAD_WAIT_MINUTES), minlength=n_riders)
        else:
            bad_waits = np.zeros(n_riders)

        cum_trips += n_trips
        #churn at the end of the week: the ground-truth rule the analysis should recover
        logit = (-2.4 + 0.9 * bad_waits + 0.6 * is_promo
                 - 0.35 * np.log1p(cum_trips) + 0.4 * (n_trips == 0))
        churns = active & (rng.uniform(size=n_riders) < sigmoid(logit))
        churn_week[churns] = w
        alive &= ~churns

    riders = pd.DataFrame({
        "rider_id": np.arange(1, n_riders + 1),
        "signup_datetime": (start_ts + pd.to_timedelta(signup_week * 7 + signup_offset_days, unit="D")).floor("s"),
        "acquisition_channel": np.array(CHANNELS)[channel_idx],
        "home_zone_id": zone_ids[home_zone],
            })
    truth = pd.DataFrame({"rider_id": riders["rider_id"], "churn_wek": churn_week})
    trips = pd.concat(trip_parts, ignore_index=True).sort_values("request_datetime").reset_index(drop=True)
    return riders, trips, truth

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--n-riders", type=int, default=30_000)
    p.add_argument("--weeks", type=int, default=13)
    p.add_argument("--signup-weeks", type=int, default=9)
    p.add_argument("--start", default="2026-01-05")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--zones", default="data/raw/zones.csv")
    p.add_argument("--out-dir", default="data/raw")
    args = p.parse_args()

    zones = pd.read_csv(args.zones)
    riders, trips, truth = generate(zones, args.n_riders, args.weeks, args.signup_weeks,
                                    args.start, args.seed)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    riders.to_csv(out / "riders.csv", index=False)
    trips.to_csv(out / "rider_trips.csv", index=False)
    truth.to_csv(out / "riders_truth.csv", index=False)   # for checking the model.
    print(f"wrote {len(riders):,} riders and {len(trips):,} rider trips to {out}/")
