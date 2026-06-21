"""
visualization.py
Chart-ready data builders for the dashboard's visualization endpoints.

Every function returns REAL data taken from the uploaded dataset (large
columns are down-sampled for responsiveness), never random simulation.
Covers: histograms, scatter, correlation, pairplot, categorical bars,
QQ-plot, Pareto, category-vs-numeric groups, crosstab, PCA + KMeans,
parallel coordinates and bubble charts.
"""

import pandas as pd

MAX_CHART_POINTS = 2000   # downsample big columns for responsive charts


def _downsample(series):
    if len(series) > MAX_CHART_POINTS:
        return series.sample(MAX_CHART_POINTS, random_state=42)
    return series


def numeric_column_values(df, col):
    if col not in df.columns:
        return []
    s = pd.to_numeric(df[col], errors="coerce").dropna()
    return _downsample(s).tolist()


def scatter_values(df, x, y):
    if x not in df.columns or y not in df.columns:
        return [], []
    sub = df[[x, y]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) > MAX_CHART_POINTS:
        sub = sub.sample(MAX_CHART_POINTS, random_state=42)
    return sub[x].tolist(), sub[y].tolist()


def correlation_matrix(df):
    num = df.select_dtypes(include=["number"])
    if num.shape[1] < 2:
        return [], []
    corr = num.corr().round(3).fillna(0)
    return corr.columns.tolist(), corr.values.tolist()


def pairplot_data(df, max_cols=5):
    num = df.select_dtypes(include=["number"])
    cols = num.columns.tolist()[:max_cols]
    sub = num[cols].dropna()
    if len(sub) > 800:
        sub = sub.sample(800, random_state=42)
    return {c: sub[c].tolist() for c in cols}


def categorical_distribution(df, col, top=12):
    if col not in df.columns:
        return [], []
    vc = df[col].astype(str).value_counts().head(top)
    return vc.index.tolist(), vc.values.tolist()


def qq_data(df, col):
    """Normal QQ-plot points: theoretical quantiles vs ordered sample."""
    from scipy import stats as _ss
    if col not in df.columns:
        return {"theoretical": [], "sample": [], "line_x": [], "line_y": []}
    s = pd.to_numeric(df[col], errors="coerce").dropna()
    s = _downsample(s)
    if len(s) < 3:
        return {"theoretical": [], "sample": [], "line_x": [], "line_y": []}
    (osm, osr), (slope, intercept, _r) = _ss.probplot(s, dist="norm")
    lx = [float(osm.min()), float(osm.max())]
    ly = [slope * lx[0] + intercept, slope * lx[1] + intercept]
    return {
        "theoretical": [round(float(v), 4) for v in osm],
        "sample": [round(float(v), 4) for v in osr],
        "line_x": [round(v, 4) for v in lx],
        "line_y": [round(float(v), 4) for v in ly],
    }


def pareto_data(df, col, top=15):
    """Category counts sorted desc + cumulative percentage (Pareto)."""
    if col not in df.columns:
        return {"labels": [], "counts": [], "cumulative": []}
    vc = df[col].astype(str).value_counts().head(top)
    counts = vc.values.tolist()
    total = max(int(vc.sum()), 1)
    cum, running = [], 0
    for c in counts:
        running += c
        cum.append(round(running / total * 100, 2))
    return {"labels": vc.index.tolist(),
            "counts": [int(c) for c in counts], "cumulative": cum}


def cat_num_groups(df, cat_col, num_col, max_groups=12):
    """Per-category value lists of a numeric column (box/violin/strip/swarm)
    plus the per-category mean (grouped bar)."""
    if cat_col not in df.columns or num_col not in df.columns:
        return {"groups": [], "means": []}
    tmp = df[[cat_col, num_col]].copy()
    tmp[num_col] = pd.to_numeric(tmp[num_col], errors="coerce")
    tmp = tmp.dropna()
    if tmp.empty:
        return {"groups": [], "means": []}
    top_cats = tmp[cat_col].astype(str).value_counts().head(max_groups).index.tolist()
    groups, means = [], []
    for cat in top_cats:
        vals = tmp.loc[tmp[cat_col].astype(str) == cat, num_col]
        if len(vals) > 600:
            vals = vals.sample(600, random_state=42)
        v = vals.tolist()
        if not v:
            continue
        groups.append({"name": str(cat), "values": [round(float(x), 4) for x in v]})
        means.append({"name": str(cat), "mean": round(float(vals.mean()), 4)})
    return {"groups": groups, "means": means}


def crosstab_data(df, a, b, top=10):
    """Contingency table between two categorical columns."""
    if a not in df.columns or b not in df.columns:
        return {"rows": [], "cols": [], "matrix": []}
    ta = df[a].astype(str).value_counts().head(top).index.tolist()
    tb = df[b].astype(str).value_counts().head(top).index.tolist()
    sub = df[[a, b]].astype(str)
    sub = sub[sub[a].isin(ta) & sub[b].isin(tb)]
    ct = pd.crosstab(sub[a], sub[b])
    ct = ct.reindex(index=ta, columns=tb, fill_value=0)
    return {"rows": [str(x) for x in ct.index.tolist()],
            "cols": [str(x) for x in ct.columns.tolist()],
            "matrix": ct.values.astype(int).tolist()}


def pca_data(df, n_clusters=3, max_points=1500):
    """2-component PCA of all numeric columns + KMeans cluster labels."""
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler
    from sklearn.cluster import KMeans
    num = df.select_dtypes(include=["number"]).dropna()
    n_feat = int(num.shape[1])
    if n_feat < 2 or num.shape[0] < 3:
        if n_feat < 2:
            reason = "No suitable numerical columns available for PCA. Clustering requires at least 2 numerical features."
        else:
            reason = "Not enough complete rows for PCA / clustering (need at least 3 rows without missing values)."
        return {"x": [], "y": [], "clusters": [], "explained": [],
                "n_features": n_feat, "reason": reason}
    if len(num) > max_points:
        num = num.sample(max_points, random_state=42)
    Xs = StandardScaler().fit_transform(num.values)
    pca = PCA(n_components=2)
    pcs = pca.fit_transform(Xs)
    k = min(n_clusters, max(2, len(num) // 30)) if len(num) >= 60 else 2
    centroids, sizes = [], []
    try:
        km = KMeans(n_clusters=k, n_init=10, random_state=42)
        labels = km.fit_predict(pcs)
        # Centroid coordinates in the PCA plane + members per cluster
        for ci in range(k):
            cx = [float(pcs[i, 0]) for i in range(len(pcs)) if labels[i] == ci]
            cy = [float(pcs[i, 1]) for i in range(len(pcs)) if labels[i] == ci]
            if cx:
                centroids.append({"cluster": int(ci),
                                  "x": round(sum(cx) / len(cx), 4),
                                  "y": round(sum(cy) / len(cy), 4),
                                  "size": len(cx)})
                sizes.append({"cluster": int(ci), "size": len(cx)})
    except Exception:
        labels = [0] * len(pcs)
    return {
        "x": [round(float(v), 4) for v in pcs[:, 0]],
        "y": [round(float(v), 4) for v in pcs[:, 1]],
        "clusters": [int(c) for c in labels],
        "explained": [round(float(v) * 100, 2) for v in pca.explained_variance_ratio_[:2]],
        "n_features": int(num.shape[1]),
        "n_samples": int(len(num)),
        "k": int(k),
        "centroids": centroids,
        "cluster_sizes": sizes,
    }


def parallel_data(df, max_cols=6, max_points=800):
    """Dimensions for a parallel-coordinates plot (numeric columns)."""
    num = df.select_dtypes(include=["number"])
    cols = num.columns.tolist()[:max_cols]
    sub = num[cols].dropna()
    if sub.shape[1] < 2 or sub.empty:
        return {"dimensions": [], "color": [], "color_label": ""}
    if len(sub) > max_points:
        sub = sub.sample(max_points, random_state=42)
    dims = [{"label": str(c),
             "values": [round(float(v), 4) for v in sub[c].tolist()]} for c in cols]
    color_label = cols[-1]
    return {"dimensions": dims,
            "color": [round(float(v), 4) for v in sub[color_label].tolist()],
            "color_label": str(color_label)}


def missing_overview(df):
    """Per-column missing counts + percentages (for the Missing Value chart).

    Returns columns sorted by missing count (desc); only columns that actually
    have gaps are kept so the chart stays readable.
    """
    total = max(len(df), 1)
    miss = df.isnull().sum()
    out = []
    for col in df.columns:
        m = int(miss[col])
        if m > 0:
            out.append({"column": str(col), "missing": m,
                        "pct": round(m / total * 100, 2)})
    out.sort(key=lambda x: x["missing"], reverse=True)
    return {
        "columns": [o["column"] for o in out],
        "missing": [o["missing"] for o in out],
        "pct": [o["pct"] for o in out],
        "total_cells": int(total * df.shape[1]),
        "total_missing": int(miss.sum()),
    }


def outlier_overview(df):
    """Per numeric-column IQR outlier counts (for the Outlier Overview chart)."""
    num = df.select_dtypes(include=["number"])
    cols, counts, pcts = [], [], []
    total = max(len(df), 1)
    for col in num.columns:
        s = num[col].dropna()
        if len(s) == 0:
            continue
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        n = int(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).sum())
        cols.append(str(col))
        counts.append(n)
        pcts.append(round(n / total * 100, 2))
    return {"columns": cols, "counts": counts, "pct": pcts}


def all_numeric_values(df, max_cols=9):
    """Down-sampled values for every numeric column — small-multiple histograms."""
    num = df.select_dtypes(include=["number"])
    cols = num.columns.tolist()[:max_cols]
    out = []
    for c in cols:
        s = num[c].dropna()
        if s.empty:
            continue
        out.append({"column": str(c),
                    "values": [round(float(v), 4) for v in _downsample(s).tolist()]})
    return {"series": out, "total_numeric": int(num.shape[1])}


def all_categorical_distributions(df, max_cols=6, top=8):
    """Top-category counts for every categorical column — small-multiple bars."""
    cat = df.select_dtypes(exclude=["number", "datetime"])
    n_rows = max(1, len(df))
    # prefer "meaningful" categoricals (not identifiers / free text)
    cols = []
    for c in cat.columns:
        nun = cat[c].nunique(dropna=True)
        if 1 <= nun <= 50 and nun / n_rows < 0.6:
            cols.append(c)
    cols = cols[:max_cols] if cols else cat.columns.tolist()[:max_cols]
    out = []
    for c in cols:
        vc = cat[c].astype(str).value_counts().head(top)
        if vc.empty:
            continue
        out.append({"column": str(c),
                    "labels": vc.index.tolist(),
                    "values": [int(v) for v in vc.values.tolist()],
                    "unique": int(cat[c].nunique(dropna=True))})
    return {"series": out, "total_categorical": int(cat.shape[1])}


def distribution_summary(df, max_cols=9):
    """Standardized (z-score) values per numeric column for a comparative
    box-plot — lets all variables share one axis regardless of native scale."""
    num = df.select_dtypes(include=["number"])
    cols = num.columns.tolist()[:max_cols]
    out = []
    for c in cols:
        s = num[c].dropna()
        if len(s) < 2:
            continue
        std = s.std()
        if not std or std == 0:
            continue
        z = (_downsample(s) - s.mean()) / std
        out.append({"column": str(c),
                    "values": [round(float(v), 4) for v in z.tolist()]})
    return {"series": out}


def bubble_data(df, x, y, size=None, color=None, max_points=400):
    """Bubble chart from REAL columns: x, y, size (3rd numeric), color (4th)."""
    nums = df.select_dtypes(include=["number"]).columns.tolist()
    if x not in nums or y not in nums:
        return {"x": [], "y": [], "size": [], "color": [], "size_col": "", "color_col": ""}
    others = [c for c in nums if c not in (x, y)]
    size = size if size in nums else (others[0] if others else y)
    color = color if color in nums else (others[1] if len(others) > 1 else x)
    cols = list(dict.fromkeys([x, y, size, color]))
    sub = df[cols].apply(pd.to_numeric, errors="coerce").dropna()
    if sub.empty:
        return {"x": [], "y": [], "size": [], "color": [], "size_col": size, "color_col": color}
    if len(sub) > max_points:
        sub = sub.sample(max_points, random_state=42)
    return {
        "x": [round(float(v), 4) for v in sub[x].tolist()],
        "y": [round(float(v), 4) for v in sub[y].tolist()],
        "size": [round(float(v), 4) for v in sub[size].tolist()],
        "color": [round(float(v), 4) for v in sub[color].tolist()],
        "size_col": str(size), "color_col": str(color),
    }
