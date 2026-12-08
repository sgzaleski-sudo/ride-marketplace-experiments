# Ride-hailing marketplace analytics

An end-to-end analytics project on ride-hailing trip data: a dbt + PostgreSQL pipeline with automated data-quality certification, a Looker Studio dashboard, and an analysis of how to run A/B tests correctly in a two-sided marketplace.

**Dashboard:** [Looker Studio report](https://datastudio.google.com/u/0/reporting/5db7f20f-072b-4b81-85d7-7e9e93688175/page/L9yEG/edit?projectNumber=1023684646485)

## What's in it

| Part | What it shows |
|---|---|
| `scripts/generate_trips.py` | Synthetic trips in the NYC TLC Uber/Lyft format, with known effects and six kinds of planted data defects |
| `marketplace_dbt/` | dbt models in three layers (staging -> intermediate -> marts), 22 automated tests |
| Data-quality certification | Six checks flag every defective row: a daily report certifies each day against a 95 % threshold; a reconciliation test proves raw rows = certified + rejected (200,400 = 198,011 + 2,389) |
| Dashboard | Marketplace health (demand, wait times by zone and hour) and data quality (daily pass rate, rejections by check) |
| `experiments/` | Switchback A/B testing: a trip-level t-test gives 27% false positives instead of 5%; CUPED with time-of-day adjustment removes 66% of the variance (detectable effect 3% → 2%); checking results daily inflates false positives to 20% |

![A/A p-values](reports/aa_pvalues.png)
![Power curves](reports/power_curves.png)
![Peeking](reports/peeking.png)

## Why synthetic data?

The ground truth is known. Every planted defect and effect can be checked:
the six data-quality checks catch exactly the ~400 rows planted for each, and the
analysis recovers the planted zone effect on wait times (correlation 0.99).
The pipeline also runs on the real NYC TLC data, which uses the same column names.

## Retention and churn
**Data:** 30,000 synthetic riders signing up over 9 weeks, from three acquisition
channels (organic, referral, paid promo), with 250,000 trips. Weekly churn
behavior is planted in the generator, so every finding can be checked against
the known truth (closure test).

**Pipeline (dbt):** `stg_rider_trips` -> `int_rider_trips`
(wait times, week since sign-up, data-quality flag for trips logged before
sign-up) -> `int_rider_weeks` (one row per rider and week, including inactive
weeks; censored at the end of the data) -> `agg_cohort_retention` and
`fct_rider_churn_features`. Tests check uniqueness, valid retention rates and the share of flagged trips.

**Cohort retention:** paid-promo riders retain far worse than organic or
referred riders (22% vs 38% still active in week 8).

**Churn model:** predicts, from a new rider's first 14 days, whether they take no trip in weeks 4-7 (13,108 activated riders, 33% churn).

| | |
|---|---|
| ROC AUC (test set) | 0.66 logistic regression, 0.64 gradient boosting |
| Riskiest 10% of riders | churn at 58% vs 33% on average |
| Odds ratio | paid promo x1.89, each long wait (> 8 min) x1.41, each active week x0.49 |

![Churn by long wiats](reports/churn_by_long_waits.png)

**Confounding:** heavy users meet more long waits *and* are more loyal, so the
raw comparison hides the effect. Among riders with similar usage, churn rises
from 24% to 41% (3-4 trips) as long waits go from 0 to 2+.

**What-if:** halving new riders' long wait would cut predicted churn from 33.4%
to 30.9% (about 320 more riders retained). This assumes the effect is causal; the
next step would be a dispatch-priority experiment for new riders, analyzed with
the above switchback framework.

Run: `python scripts/generate_riders.py`, `bash scripts/load_raw.sh`,
`dbt build`, then `python -m experiments.churn_model`.

## Run it

   python -m venv .venv && source .venv/bin/activate
   pip install pandas numpy scipy matplotlib sqlalchemy psycopg2-binary dbt-postgres

   python scripts/generate_trips.py  	     		#200,400 trips with planted defects
   ./scripts/load_raw.sh				# load int PostgreSQL (schema raw)
   cd marketplace_dbt && dbt build --profiles-dir . && cd ..
   python scripts/export_dashboard.py		        # CSVs for Looker Studio

Requires a local PostgreSQL database `rides` (user `ride`) and the environment
variable `DBT_PG_PASSWORD`.