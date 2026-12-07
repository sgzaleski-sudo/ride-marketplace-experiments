"""
Switchback experiments on ride-hailing trips: building blocks.

A switchback experiment randomizes (region x time block) units instead of
individual riders, because in a marketplace riders compete for the same drivers.
Everything here works on per-unit sums (n, sum, sum of square), so thousands of
simulated experiments run in seconds.
"""
import os

import numpy as np
import pandas as pd
from scipy import stats

def load_trips():
    """Certified trips from the dbt mart marts.fct_trips."""
    from sqlalchemy import create_engine
    password = os.environ["DBT_PG_PASSWORD"]
    engine = create_engine(f"postgresql+psycopg2://ride:{password}@localhost:5432/rides")
    query = "select pickup_zone_id, requested_at, wait_minutes from marts.fct_trips"
    return pd.read_sql(query, engine, parse_dates=["requested_at"])

def build_panel(trips, n_regions=12, block_hours=2, pre_days=14, seed=0):
    """Aggregate trips into experimental units: one row per (region, day, time block).

    Zones are grouped into regions at random. The first `pre_days` days are kept 
    aside as a pre-period (used for CUPED in next step); the rest is the experiment.
    """

    rng = np.random.default_rng(seed)
    zones = np.sort(trips["pickup_zone_id"].unique())
    region_of_zone = dict(zip(zones, rng.permutation(np.arange(len(zones)) % n_regions)))

    t = trips.copy()
    t["region"] = t["pickup_zone_id"].map(region_of_zone)
    first_day = t["requested_at"].min().normalize()
    t["day"] = (t["requested_at"].dt.normalize() - first_day).dt.days
    t["block"] = t["requested_at"].dt.hour // block_hours
    t["weekday"] = t["requested_at"].dt.dayofweek
    t["wait_sq"] = t["wait_minutes"] ** 2

    units = (t.groupby(["region", "day", "weekday", "block"], as_index=False)
             .agg(n=("wait_minutes", "size"),
                  s=("wait_minutes", "sum"),
                  ss=("wait_sq", "sum")))
    units["is_pre"] = units["day"] < pre_days
    return units


def randomise(units, rng):
    """Coin flip per unit: True = treatment, False = control."""
    return rng.uniform(size=len(units)) < 0.5

def apply_effect(units, treat, effect):
    """Multiply every treated trip's wait time by (1 + effect), e.g. effect=-0.05
    means 5% shorter waits. Exact on the per-unit sums."""
    f = np.where(treat, 1 + effect, 1.0)
    return units["n"].to_numpy(float), units["s"].to_numpy() * f, units["ss"].to_numpy() * f**2

def naive_trip_test(n, s, ss, treat):
    """Welch t-test treating every trip as an independent observation
    WRONG for switchbacks: trips in the same unit share drivers and conditions."""
    means, variances = [], []
    for g in (treat, ~treat):
        N, S, SS = n[g].sum(), s[g].sum(), ss[g].sum()
        mean = S / N
        var_of_mean = (SS / N - mean**2) * N / (N - 1) / N
        means.append(mean)
        variances.append(var_of_mean)
    diff = means[0] - means[1]
    se = np.sqrt(variances[0] + variances[1])
    p = 2 * stats.norm.sf(abs(diff / se))
    return diff / means[1], p                     # relative effect, p-value

def unit_test(n, s, treat):
    """Welch t-test on unit means: one observation per (region, time block) unit,
    the level at which we randomized. Correct for switchbacks."""

    y = s / n
    result = stats.ttest_ind(y[treat], y[~treat], equal_var=False)
    rel_effect = y[treat].mean() / y[~treat].mean() - 1
    return rel_effect, result.pvalue

# --------------Step 8 additions ---------------------------------------------------

def add_pre_covariate(units):
    """CUPED covariate: for each experimental unit, the average wait in the same
    region, same weekday and same time block during the pre-period.
    It cannot be affected by the treatment, because it happened before."""
    pre = units[units["is_pre"]]
    x = (pre.groupby(["region", "weekday", "block"])[["s", "n"]].sum()
         .assign(x_pre=lambda g: g["s"] / g["n"])[["x_pre"]]
         .reset_index())
    exp = units[~units["is_pre"]].merge(x, on=["region", "weekday", "block"], how="left")
    overall = pre["s"].sum() / pre["n"].sum()
    exp["x_pre"] = exp["x_pre"].fillna(overall)  # unit with no pre-period history
    return exp.reset_index(drop=True)

def cuped_test(n, s, treat, x_pre, block):
    """CUPED with time-of-day adjustment: a regression on unit means,
       y = a + tau * treated + b * x_pre + (one constant per time block) + noise,
    with robust (HC1) standard errors. tau is the treatment effect.
    The pre-period average and the time of day explain much of the unit-to-unit
    noise, so tau is estimated far more precisely."""
    y = s / n
    blocks = np.unique(block)
    X = np.column_stack(
        [np.ones_like(y), treat.astype(float), x_pre - x_pre.mean()]
        + [(block == b).astype(float) for b in blocks[1:]]  # time-of-day dummies
    )
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    n_obs, k = X.shape
    XtX_inv = np.linalg.inv(X.T @ X)
    cov = XtX_inv @ (X.T * resid**2) @ X @ XtX_inv * n_obs / (n_obs - k)
    tau, se = beta[1], np.sqrt(cov[1,1 ])
    p = 2 * stats.norm.sf(abs(tau / se))
    return tau / y[~treat].mean(), p
