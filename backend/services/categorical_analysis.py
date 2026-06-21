"""
categorical_analysis.py
Categorical (qualitative) descriptive statistics.

For every non-numeric / non-datetime column it reports the number of unique
values, the modal (most frequent) category with its frequency and share, and
missing-value counts.
"""


def categorical_statistics(df):
    """Return a list of per-column categorical summaries."""
    out = []
    cat_df = df.select_dtypes(exclude=["number", "datetime"])
    total = max(len(df), 1)
    for col in cat_df.columns:
        s = cat_df[col]
        vc = s.value_counts(dropna=True)
        mode_val = str(vc.index[0]) if len(vc) else "-"
        mode_freq = int(vc.iloc[0]) if len(vc) else 0
        miss = int(s.isnull().sum())
        out.append({
            "column": str(col),
            "unique": int(s.nunique()),
            "mode": mode_val,
            "mode_freq": mode_freq,
            "mode_pct": f"{round(mode_freq / total * 100, 1)}%",
            "missing": miss,
            "missing_pct": f"{round(miss / total * 100, 1)}%",
        })
    return out
