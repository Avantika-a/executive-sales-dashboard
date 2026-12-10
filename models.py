"""What drives profit margin? OLS with robust errors + cross-validation, on the Power BI financial sample.

The sample has only 700 rows and is generated from fixed price lists, so the point is explanation
(effect sizes with confidence intervals), not prediction. Cross-validated R^2 is reported to show the
model is not just memorising rows.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.model_selection import KFold

from src.viz_style import plt, SERIES, INK_2, MUTED, finish

ROOT = Path(__file__).parent
RES, IMG = ROOT / "results", ROOT / "images"
RES.mkdir(exist_ok=True)


def main():
    d = pd.read_csv(ROOT / "data" / "clean" / "financials.csv")
    d["discount_band"] = d.discount_band.fillna("None")
    d["margin_pct"] = 100 * d.profit / d.net_sales
    f = ("margin_pct ~ C(discount_band, Treatment('None')) + C(segment, Treatment('Government')) "
         "+ C(product) + C(country)")
    m = smf.ols(f, d).fit(cov_type="HC3")
    ci = m.conf_int()
    coefs = pd.DataFrame({"term": m.params.index, "coef_pts": m.params.round(2), "ci_low": ci[0].round(2),
                          "ci_high": ci[1].round(2), "p_value": m.pvalues.round(4)})
    coefs.to_csv(RES / "margin_regression.csv", index=False)

    # 10-fold cross-validated R^2 for this specification and a segment-only baseline
    def cv(formula):
        scores = []
        for tr, te in KFold(10, shuffle=True, random_state=42).split(d):
            fit = smf.ols(formula, d.iloc[tr]).fit()
            y, p = d.margin_pct.iloc[te], fit.predict(d.iloc[te])
            scores.append(1 - ((y - p) ** 2).sum() / ((y - y.mean()) ** 2).sum())
        return round(float(np.mean(scores)), 4)
    out = {"n": len(d), "r2": round(m.rsquared, 4), "adj_r2": round(m.rsquared_adj, 4),
           "cv10_r2": cv(f), "cv10_r2_segment_only": cv("margin_pct ~ C(segment)"),
           "cv10_r2_discount_only": cv("margin_pct ~ C(discount_band)"),
           "note": "Explanatory model on a 700-row synthetic sample; effects are associations, not causal."}
    (RES / "model_metrics.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))
    print(coefs.to_string(index=False))

    # Coefficient plot for discount bands and segments
    keep = coefs[coefs.term.str.contains("discount_band|segment")].copy()
    keep["label"] = keep.term.str.extract(r"\[T\.(.+)\]")[0]
    keep["group"] = np.where(keep.term.str.contains("discount"), "Discount band (vs none)", "Segment (vs Government)")
    keep = keep.iloc[::-1]
    fig, ax = plt.subplots(figsize=(8.5, 4))
    y = np.arange(len(keep))
    colors = [SERIES[0] if g.startswith("Discount") else SERIES[1] for g in keep.group]
    ax.errorbar(keep.coef_pts, y, xerr=[keep.coef_pts - keep.ci_low, keep.ci_high - keep.coef_pts], fmt="none",
                ecolor=MUTED, elinewidth=1.5, capsize=3)
    ax.scatter(keep.coef_pts, y, color=colors, s=50, zorder=3)
    ax.axvline(0, color=INK_2, linewidth=0.8)
    ax.set_yticks(y, keep.label + "  (" + np.where(keep.group.str.startswith("Discount"), "discount", "segment") + ")")
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.set_xlabel("Effect on profit margin (percentage points), 95% CI")
    ax.set_title(f"What moves margin: OLS with product and country controls (CV R² {out['cv10_r2']:.2f})")
    finish(fig, IMG / "margin_drivers.png", "HC3 robust errors; 700 rows; associations, not causal effects.")


if __name__ == "__main__":
    main()
