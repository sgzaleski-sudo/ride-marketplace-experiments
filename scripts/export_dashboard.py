"""
Export dbt marts from Postgres to CSV files for Looker Studio.

Useage (from the project roo, after `dbt build`):
    python scripts/export_dashboard.py
"""

import os
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine

OUT = Path("data/dashboard")

QUERIES = {
    # one row per day: data-quality certification
    "dq_daily_report": "select * from marts.dq_daily_report order by request_date",

    # one row per zone and hour; total_wait_minutes lets the dashboard compute a
    # correctly weighted average wait (see the note on averages of averages)
    "zone_hour": """
         select a.*,
             a.avg_wait_minutes * a.n_trips as total_wait_minutes
         from marts.agg_zone_hour a
         order by a.hour_start, a.pickup_zone_id
    """,

}

def main():
    password = os.environ["DBT_PG_PASSWORD"]
    engine = create_engine(f"postgresql+psycopg2://ride:{password}@localhost:5432/rides")
    OUT.mkdir(parents=True, exist_ok=True)

    for name, query in QUERIES.items():
        df = pd.read_sql(query, engine)
        path = OUT / f"{name}.csv"
        df.to_csv(path, index=False)
        print(f"{name}: {len(df):,} rows -> {path}")

if __name__ == "__main__":
    main()
