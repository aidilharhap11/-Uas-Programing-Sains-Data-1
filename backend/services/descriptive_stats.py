"""
descriptive_stats.py
Numerical (quantitative) descriptive statistics.

For every numeric column it computes central tendency, dispersion, shape
(skewness / kurtosis), IQR-based outlier counts, missing-value counts and a
simple normality flag (Shapiro-Wilk for small samples, skewness heuristic for
large ones).
"""

import pandas as pd
from scipy import stats as scipy_stats


def numerical_statistics(df):
    """Return a list of per-column numeric summaries."""
    out = []
    num_df = df.select_dtypes(include=["number"])
    total = max(len(df), 1)
    for col in num_df.columns:
        s = num_df[col].dropna()
        if len(s) == 0:
            continue
        mode_s = s.mode()
        skew = float(round(s.skew(), 4)) if len(s) >= 3 else 0.0
        kurt = float(round(s.kurt(), 4)) if len(s) >= 4 else 0.0
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        outliers = int(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).sum())
        is_normal = False
        if len(s) >= 3:
            try:
                if len(s) <= 5000:
                    _, p = scipy_stats.shapiro(s.sample(min(len(s), 5000), random_state=42))
                    is_normal = bool(p > 0.05)
                else:
                    is_normal = bool(abs(skew) < 0.5)
            except Exception:
                is_normal = False
        miss = int(num_df[col].isnull().sum())
        out.append({
            "column": str(col),
            "mean": float(round(s.mean(), 4)),
            "median": float(round(s.median(), 4)),
            "mode": float(round(mode_s.iloc[0], 4)) if not mode_s.empty else 0.0,
            "std": float(round(s.std(), 4)),
            "variance": float(round(s.var(), 4)),
            "min": float(round(s.min(), 4)),
            "max": float(round(s.max(), 4)),
            "skewness": skew,
            "kurtosis": kurt,
            "missing_count": miss,
            "missing_pct": f"{round(miss / total * 100, 1)}%",
            "outlier_count": outliers,
            "is_normal": is_normal,
        })
    return out
