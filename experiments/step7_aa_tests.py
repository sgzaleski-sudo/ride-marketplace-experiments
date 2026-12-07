"""Step 7: why the obvious t-test is wrong for a switchback experiment.

1. A/A tests: randomize units with NO real effect, many times. A valid test
   should call ~5% of them "significant" at p < 0.05.
2. One experiment with a real 5% improvement injected, analyzed both ways.

Usage (from the project root):
    python -m experiments.step7_aa_tests
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from experiments.switchback import (apply_effect, build_panel, load_trips,
                                    naive_trip_test, randomise, unit_test)

N_SIMS = 1000
ALPHA = 0.05

def main():
    trips = load_trips()
    units = build_panel(trips)
    exp = units[~units["is_pre"]].reset_index(drop=True)  #experiment period only
    print(f"{len(trips):,} trips -> {len(exp):,}, experimental units "
          f"(12 regions x 2-hour blocks x 14 days), {int(exp['n'].sum()):,} trips in them")

    #----------- 1. A/A test -----------------------------------------------
    rng = np.random.default_rng(1)
    p_naive, p_unit = [], []
    for _ in range(N_SIMS):
        treat = randomise(exp, rng)
        n, s, ss = apply_effect(exp, treat, 0.0)     # no effect at all
        p_naive.append(naive_trip_test(n, s, ss, treat)[1])
        p_unit.append(unit_test(n, s, treat)[1])
    p_naive, p_unit = np.array(p_naive), np.array(p_unit)

    print(f"\nA/A tests ({N_SIMS} simulated experiments, no real effect):")
    print(f"  naive trips-level t-test : {np.mean(p_naive < ALPHA):6.1%} called significant (should be {ALPHA:.0%})")
    print(f"  unit-level t-test        : {np.mean(p_unit < ALPHA):6.1%} called significant")

    #------------- 2. one experiment with a real effect --------------------

    treat = randomise(exp, np.random.default_rng(2026))
    n, s, ss = apply_effect(exp, treat, -0.05)
    for name, (est, p) in [("naive trip-level", naive_trip_test(n, s, ss, treat)),
                           ("unit-level", unit_test(n, s, treat))]:
        print(f"   {name:17s}: estimated change {est:+.1%}, p = {p:.2g}")

    # -----figure: p-value distribution ------------------------------------
    out = Path("reports"); out.mkdir(exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4), sharey=True)
    bins = np.linspace(0, 1, 21)
    for ax, p, title, color in [(axes[0], p_naive, "Naive trip-level t-test", "#c0392b"),
                                (axes[1], p_unit, "Unit-level t-test", "#2471a3")]:
        ax.hist(p, bins=bins, color=color, alpha=0.85)
        ax.axhline(N_SIMS / 20, color="black", ls="--", lw=1, label="expected if valid")
        ax.set_title(f"{title}\n{np.mean(p < ALPHA):.0%} false positives", loc="left")
        ax.set_xlabel("p-value in A/A tests")
        ax.spines[["top", "right"]].set_visible(False)

    axes[0].set_ylabel("Simulated experiments")
    axes[1].legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out / "aa_pvalues.png", dpi=150)
    print(f"\nfigure -> {out / 'aa_pvalues.png'}")

if __name__ == "__main__":
    main()
