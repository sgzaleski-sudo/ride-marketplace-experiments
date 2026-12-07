"""Step 8: making experiments more sensitive (CUPED), deciding how long to run 
   them (power), and the cost of checking the results every day (peeking).

   Usage (from the project root):
      python -m experiments.step8_cuped_power_peeking
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.ticker
import matplotlib.pyplot as plt
import numpy as np

from experiments.switchback import (add_pre_covariate, apply_effect, build_panel,
                                    cuped_test, load_trips, randomise, unit_test)

ALPHA = 0.05
OUT = Path("reports")

def run_both(exp, treat, effect):
    """Analyze one simulated experiment with both methods; return estimates and p-value."""
    n, s, _ = apply_effect(exp, treat, effect)
    x, block = exp["x_pre"].to_numpy(), exp["block"].to_numpy()
    est_u, p_u = unit_test(n, s, treat)
    est_c, p_c = cuped_test(n, s, treat, x, block)
    return est_u, p_u, est_c, p_c

def main():
    OUT.mkdir(exist_ok=True)
    exp = add_pre_covariate(build_panel(load_trips()))
    print(f"{len(exp):,} experimental units, pre-period covariate attached")

    # ------- 1. CUPED: same validity, less noise ------------------------------
    rng = np.random.default_rng(1)
    sims = np.array([run_both(exp, randomise(exp, rng), 0.0) for _ in range(1000)])
    est_u, p_u, est_c, p_c = sims.T
    var_reduction = 1 - est_c.var() / est_u.var()
    print("\n1. A/A tests (no real effect, 1000 simulations)")
    print(f"   unit-level t-test : {np.mean(p_u < ALPHA):5.1%} false positives, "
          f"spread of estimate {est_u.std():.2%}")
    print(f"   CUPED + time of day: {np.mean(p_c < ALPHA):5.1%} false positives, "
          f"spread of estimate {est_c.std():.2%}")
    print(f"   -> CUPED removes {var_reduction:.0%} of the variance")

    # --------- 2. power: how small an effect can we detect? ---------------------

    effects = [-0.01, -0.02, -0.03, -0.05, -0.08]
    power_u, power_c = [], []
    for e in effects:
        rng = np.random.default_rng(int(abs(e) * 1000))
        sims = np.array([run_both(exp, randomise(exp, rng), e) for _ in range(300)])
        power_u.append(np.mean(sims[:, 1] < ALPHA))
        power_c.append(np.mean(sims[:, 3] < ALPHA))
    print("\n2. Power (share of experiments that detect the effect), 300 simulations each")
    print("   effect   unit-level   CUPED")
    for e, pu, pc in zip(effects, power_u, power_c):
        print(f"   {e:+.0%}   {pu:6.0%}   {pc:6.0%}")

    fig, ax = plt.subplots(figsize=(6.5, 4))
    x = [-100 * e for e in effects]
    ax.plot(x, power_u, marker="o", color="#2471a3", label="Unit-level t-test")
    ax.plot(x, power_c, marker="o", color="#1e8449", label="CUPED + time of day")
    ax.axhline(0.8, color="black", ls=":", lw=1)
    ax.text(0.8, 0.81, "80% power", ha="right", va="bottom", fontsize=9)
    ax.set_xlabel("True reduction in wait time (%)")
    ax.set_ylabel("Power")
    ax.set_ylim(0, 1.02)
    ax.legend(frameon=False, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("Same data, same 14 days: CUPED detects smaller effects", loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "power_curves.png", dpi=150)
    
    # ------------- 3. peeking: checking every day and stopping at the first p < 0.05 --------
    
    n, s = exp["n"].to_numpy(float), exp["s"].to_numpy()
    day = exp["day"].to_numpy()
    days = np.sort(np.unique(day))[1:]  # need >= 2 days of data
    rng = np.random.default_rng(3)
    min_p, final_p = [], []
    for _ in range(1000):
        treat = randomise(exp, rng)
        p_daily = [unit_test(n[day <= d], s[day <= d], treat[day <= d])[1] for d in days]
        min_p.append(min(p_daily))
        final_p.append(p_daily[-1])
    min_p, final_p = np.array(min_p), np.array(final_p)
    # calibrate a stricter per-look threshold on half the simulation, check it on the other half
    threshold = np.quantile(min_p[:500], ALPHA)
    print(f"\n3. Peeking ({len(days)} daily looks, A/A tests)")
    print(f"   look once at the end                   : {np.mean(final_p < ALPHA):5.1%} false positives")
    print(f"   look daily, stop at first p<0.05       : {np.mean(min_p < ALPHA):5.1%} false positives")
    print(f"   look daily with p < {threshold:.4f} : {np.mean(min_p[500:] < threshold):5.1%} "
          f"false positives (checked on held-out simulation)")

    fig, ax =plt.subplots(figsize=(6.5, 3))
    labels = ["Look once\nat the end", "Look daily, \nstop at p < 0.05", f"Look daily, \nstop at p < {threshold:.3f}"]
    values = [np.mean(final_p < ALPHA), np.mean(min_p < ALPHA), np.mean(min_p[500:] < threshold)]
    ax.bar(labels, values, color=["#2471a3", "#c0392b", "#1e8449"], width=0.6)
    ax.axhline(ALPHA, color="black", ls="--", lw=1, label="5% target")
    for i, v in enumerate(values):
        ax.text(i, v / 2, f"{v:.0%}", ha="center", va="center", color="white",
                fontsize=11, fontweight="bold")
    ax.set_ylim(0, max(values) * 1.15)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.legend(frameon=False, loc="upper right")
    ax.set_ylabel("False-positive rate")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("Checking results every day inflates false positives", loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "peeking.png", dpi=150)
    print(f"\nfigures -> {OUT / 'power_curves.png'}, {OUT / 'peeking.png'}")

if __name__ == "__main__":
    main()
    
            
