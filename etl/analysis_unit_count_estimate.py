"""Write-up-only analysis: estimate SR-02's missing unit_count by fitting a
regression of monthly_dues and reserve_balance against unit_count for the
associations where all three are known, then inverting the fit for SR-02's
known dues/reserve figures.

This never writes to the database -- unit_count stays NULL for SR-02 and
SR-06 in the actual cleaning/loading script. This script only produces a
chart for docs/schema_rationale.md.
"""

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "docs", "unit_count_estimate.png")

# (hoa_code, unit_count, monthly_dues, reserve_balance) for the 8 associations
# with all three fields known -- from hoas_export.csv.
KNOWN = [
    ("SR-08", 28, 220.00, 44000),
    ("SR-05", 36, 255.00, 61200),
    ("SR-11", 40, 275.00, 88000),
    ("SR-01", 48, 285.00, 142500),
    ("SR-12", 66, 355.00, 201400),
    ("SR-07", 94, 390.00, 378900),
    ("SR-04", 120, 415.00, 512000),
    ("SR-10", 140, 460.00, 690250),
]

# SR-02: unit_count unknown, but dues and reserve are both known.
SR02_DUES = 310.00
SR02_RESERVE = 98750


def fit_and_invert(units, values, target_value, label):
    coeffs = np.polyfit(units, values, 2)  # quadratic fit: value ~ a*u^2 + b*u + c
    poly = np.poly1d(coeffs)

    # Solve poly(u) = target_value for u, keep the sensible positive root.
    roots = (poly - target_value).roots
    real_roots = [r.real for r in roots if abs(r.imag) < 1e-6 and 0 < r.real < 200]
    estimate = min(real_roots, key=lambda r: abs(r - 60)) if real_roots else None
    print(f"{label}: estimated unit_count ~= {estimate:.1f}" if estimate else f"{label}: no valid root found")
    return poly, estimate


def main():
    units = np.array([row[1] for row in KNOWN])
    dues = np.array([row[2] for row in KNOWN])
    reserves = np.array([row[3] for row in KNOWN])

    dues_poly, dues_estimate = fit_and_invert(units, dues, SR02_DUES, "From monthly_dues")
    reserve_poly, reserve_estimate = fit_and_invert(units, reserves, SR02_RESERVE, "From reserve_balance")

    x_smooth = np.linspace(20, 145, 200)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))

    ax1.scatter(units, dues, color="#2563eb", label="Known associations")
    ax1.plot(x_smooth, dues_poly(x_smooth), color="#2563eb", alpha=0.4, label="Quadratic fit")
    if dues_estimate:
        ax1.axhline(SR02_DUES, color="#dc2626", linestyle="--", linewidth=1)
        ax1.axvline(dues_estimate, color="#dc2626", linestyle="--", linewidth=1)
        ax1.scatter([dues_estimate], [SR02_DUES], color="#dc2626", zorder=5,
                    label=f"SR-02 (est. ~{dues_estimate:.0f} units)")
    ax1.set_xlabel("unit_count")
    ax1.set_ylabel("monthly_dues ($)")
    ax1.set_title("Monthly dues vs. unit count")
    ax1.legend(fontsize=8)

    ax2.scatter(units, reserves, color="#059669", label="Known associations")
    ax2.plot(x_smooth, reserve_poly(x_smooth), color="#059669", alpha=0.4, label="Quadratic fit")
    if reserve_estimate:
        ax2.axhline(SR02_RESERVE, color="#dc2626", linestyle="--", linewidth=1)
        ax2.axvline(reserve_estimate, color="#dc2626", linestyle="--", linewidth=1)
        ax2.scatter([reserve_estimate], [SR02_RESERVE], color="#dc2626", zorder=5,
                    label=f"SR-02 (est. ~{reserve_estimate:.0f} units)")
    ax2.set_xlabel("unit_count")
    ax2.set_ylabel("reserve_balance ($)")
    ax2.set_title("Reserve balance vs. unit count")
    ax2.legend(fontsize=8)

    fig.suptitle("Estimating SR-02's missing unit_count from its known financials\n"
                 "(analysis only -- not written to the database)")
    fig.tight_layout()
    fig.savefig(OUTPUT_PATH, dpi=150)
    print(f"\nSaved chart to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
