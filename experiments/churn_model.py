"""Retention Step 3: Which new riders will churn and why?

Features come from each rider's first 14 days (weeks 0-1 after sign-up); the label
is "no trip at all in weeks 4-7". Two models:
  * logistic regression: interpretable, every feature gets an odds ratio
  * gradient boosting: more flexible, checked with permutation importance
Then a business question: what if new riders had fewer long waits?

Usage (from the project root, after dbt build`):
    python -m experiments.churn_model
"""

import os
from pathlib import Path

import matplotlib
import matplotlib.ticker
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

OUT = Path("reports")
FEATURES = ["trips_first_2w", "active_weeks_first_2w", "revenue_first_2w",
            "long_waits_first_2w", "avg_wait_first_2w", "is_referral", "is_paid_promo"]

LABELS = {
    "trips_first_2w": "Trips in first 2 weeks",
    "active_weeks_first_2w": "Active weeks (of 2)",
    "revenue_first_2w": "Revenue in first 2 weeks ($)",
    "long_waits_first_2w": "Long waits (> 8min)",
    "avg_wait_first_2w": "Average wait (min)",
    "is_referral": "Channel: referral",
    "is_paid_promo": "Channel: paid promo",
}

def load_features():
    """One row per activated rider, from the dbt mart marts.fct_rider_churn_features."""
    from sqlalchemy import create_engine
    password = os.environ["DBT_PG_PASSWORD"]
    engine = create_engine(f"postgresql+psycopg2://ride:{password}@localhost:5432/rides")
    return pd.read_sql("select * from marts.fct_rider_churn_features", engine)

def prepare(df):
    df = df.copy()
    df["is_referral"] = (df["acquisition_channel"] == "referral").astype(int)
    df["is_paid_promo"] = (df["acquisition_channel"] == "paid_promo").astype(int)
    df["churned"] = df["churned"].astype(int)
    return df

def main():
    OUT.mkdir(exist_ok=True)
    df = prepare(load_features())
    X, y = df[FEATURES], df["churned"]
    print(f"{len(df):,} activated riders, {y.mean():.1%} churned (no trip in weeks 4-7)")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, stratify=y, random_state=42)

    # --- 1. two models, judged on riders they have never seen ----------

    logit = LogisticRegression(C=1e6, max_iter=5000).fit(X_train, y_train)   # C large = no penalty
    gbm = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05,
                                         random_state=42).fit(X_train, y_train)

    p_logit = logit.predict_proba(X_test)[:, 1]
    p_gbm = gbm.predict_proba(X_test)[:, 1]
    print("\n1. How well do the models rank the riders by churn risk? (ROC AUC on the test set)")
    print(f"   logistic regression : {roc_auc_score(y_test, p_logit):.3f}")
    print(f"   gradient boosting   : {roc_auc_score(y_test, p_gbm):.3f}")
    print("    (0.5 = coin flip, 1.0 = perfect)")

    top = np.argsort(-p_logit)[: len(p_logit) // 10]
    print(f"   the 10% of riders flagged as riskiest churn at {y_test.iloc[top].mean():.0%}"
          f"(average: {y_test.mean():.0%})")

    # --- 2. why? odds ratio from the logistic regression -----------------------
    odds = pd.Series(np.exp(logit.coef_[0]), index=FEATURES).rename(LABELS)
    print("\n2. Odds ratios (logistic regression): >1 raises churn risk, <1 lowers it")
    for name, value in odds.sort_values(ascending=False).items():
        print(f"   {name:30s} x{value:.2f}")

    # --- 3. the gradient-boosting view: which features matter most? ------
    imp = permutation_importance(gbm, X_test, y_test, scoring="roc_auc", n_repeats=10, random_state=42)
    importance = pd.Series(imp.importances_mean, index=FEATURES).rename(LABELS).sort_values()

    # --- 4. churn by long waits, compared among riders with similar usage -------
    # Heavy users meet more long waits AND are more loyal, so a raw comparison hides
    # the effect (confounding). Comparing within usage bands removes most of that.
    bands =pd.cut(df["trips_first_2w"], [0, 2, 4, np.inf], labels=["1-2 trips", "3-4 trips", "5+ trips"])
    waits = df["long_waits_first_2w"].clip(upper=2)
    table = df.groupby([bands, waits], observed=True)["churned"].agg(["mean", "size"])
    rates = table["mean"].unstack()
    print("'n3. Churn rate by long waits, among riders with similar usage in the first 2 weeks")
    print("  " + " " * 12 + "0 long waits    1 long wait    2+ long waits")
    for band, row in rates.iterrows():
        print(f"   {band:12s}" + "".join(f"{v:14.0%}" for v in row.values))

    # --- 5. what if? halve the long waits of new riders  ------------------------------------
    X_fix = X.copy()
    X_fix["long_waits_first_2w"] = np.floor(X_fix["long_waits_first_2w"] / 2)
    before = logit.predict_proba(X)[:, 1].mean()
    after = logit.predict_proba(X_fix)[:, 1].mean()
    print(f"\n4. Model-based what-if: halving new riders' long waits")
    print(f"   predicted churn {before:.1%} -> {after:.1%} "
          f"({(before - after) * len(df):,.0f} more riders retained out of {len(df):,})")
    print("   (assumes the effect is causal: the next step would be an experiment)")

    # ---- figures -------------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(7, 3.8))
    colors = ["#2471a3", "#d68910", "#c0392b"]
    width = 0.26
    xpos = np.arange(len(rates.index))
    for j, (col, color) in enumerate(zip(rates.columns, colors)):
        label = ["0 long waits", "1 long wait", "2+ long waits"][j]
        bars = ax.bar(xpos + (j - 1) * width, rates[col], width, color=color, label=label)
        for b, v in zip(bars, rates[col]):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.01, f"{v:.0%}", ha="center", fontsize=8)
    ax.set_xticks(xpos, [f"{b} in first 2 weeks" for b in rates.index])
    ax.set_ylabel("Churned by weeks 4-7")
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_ylim(0, rates.values.max() * 1.18)
    ax.legend(frameon=False, ncol=3, loc="upper right", fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("At every level of usage, long waits early on drive new riders away", loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "churn_by_long_waits.png", dpi=150)

    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    ax.barh(importance.index, importance.values, color="#2471a3")
    ax.set_xlabel("Drop in ROC AUC when the feature is shuffled")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("What the gradient-boosting model relies on", loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "churn_drivers.png", dpi=150)
    print(f"\nfigures -> {OUT / 'churn_by_long_waits.png'}, {OUT / 'churn_drivers.png'}")

if __name__ == "__main__":
    main()
    
