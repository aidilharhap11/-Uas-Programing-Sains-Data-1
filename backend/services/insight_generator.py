"""
insight_generator.py
Automatic, data-driven insight generation.

Produces the bullet-point findings shown on the dashboard. Beyond the basic
dataset summary it now appends AUTOMATIC time-series insights (Trend,
Seasonality, Fluctuation, Anomaly) whenever a datetime + numeric pair exists,
using the analysis in `time_series.py`. None of these are static templates —
they are computed from the actual data.
"""

from backend.services.time_series import time_series_insights
from backend.services.report_content import classify_columns, _filter_stats


def _drop_identifiers(df, num_stats, cat_stats):
    """REVISI 45 — exclude identity/key columns from insight generation so
    findings are only produced from variables with analytical value."""
    ids = classify_columns(df)["identifiers"]
    return _filter_stats(num_stats, ids), _filter_stats(cat_stats, ids)


def generate_insights(df, num_stats, cat_stats, info):
    """Return a list of human-readable insight strings derived from the data."""
    num_stats, cat_stats = _drop_identifiers(df, num_stats, cat_stats)
    total_cells = max(df.shape[0] * df.shape[1], 1)
    ins = [
        f"Dataset contains {df.shape[0]} rows and {df.shape[1]} columns.",
        f"Missing values detected: {info['missing']} cells "
        f"({round(info['missing'] / total_cells * 100, 1)}% of total data).",
        f"Numeric columns: {info['numeric_cols']} | Categorical columns: {info['categorical_cols']}.",
        f"Duplicate rows detected: {info['duplicates']}.",
    ]
    if num_stats:
        top_mean = max(num_stats, key=lambda x: x["mean"])
        top_std = max(num_stats, key=lambda x: x["std"])
        top_out = max(num_stats, key=lambda x: x["outlier_count"])
        ins.append(f"Highest mean variable: '{top_mean['column']}' (mean = {top_mean['mean']}).")
        ins.append(f"Highest variance variable: '{top_std['column']}' (σ = {top_std['std']}).")
        if top_out["outlier_count"] > 0:
            ins.append(f"Most outliers in: '{top_out['column']}' "
                       f"({top_out['outlier_count']} outliers by IQR method).")
        most_missing = max(num_stats, key=lambda x: x["missing_count"])
        if most_missing["missing_count"] > 0:
            ins.append(f"Most missing values in: '{most_missing['column']}' "
                       f"({most_missing['missing_count']} missing).")
        normal = [s["column"] for s in num_stats if s["is_normal"]]
        if normal:
            ins.append(f"Approximately normal distribution: "
                       f"{', '.join(normal[:3])}{'…' if len(normal) > 3 else ''}.")
    if cat_stats:
        hi = max(cat_stats, key=lambda x: x["unique"])
        ins.append(f"Most diverse category: '{hi['column']}' with {hi['unique']} unique values.")

    # --- Automatic Time-Series insights (Trend / Seasonality / Fluctuation / Anomaly) ---
    if info.get("has_datetime"):
        ins.append("Datetime column detected — Time Series analysis is available.")
        ts = time_series_insights(df)
        if ts:
            ins.append(
                f"[Time Series] Analysing '{ts['value_col']}' over '{ts['date_col']}' "
                f"({ts['n_points']} periods):")
            ins.append(f"[Trend] {ts['trend']['text']} "
                       f"(net change ≈ {ts['trend']['change_pct']}%).")
            ins.append(f"[Seasonality] {ts['seasonality']['text']}")
            ins.append(f"[Fluctuation] {ts['fluctuation']['text']} "
                       f"(CV = {ts['fluctuation']['cv']}).")
            ins.append(f"[Anomaly] {ts['anomaly']['text']}")
    return ins


def _top_correlation(df):
    """Return the strongest (by |r|) numeric column pair, or None."""
    try:
        ids = classify_columns(df)["identifiers"]
        num_df = df.drop(columns=ids, errors="ignore").select_dtypes(include=["number"])
        if num_df.shape[1] < 2:
            return None
        corr = num_df.corr(numeric_only=True)
        best = None
        cols = list(corr.columns)
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                r = corr.iloc[i, j]
                if r != r:  # NaN
                    continue
                if best is None or abs(r) > abs(best[2]):
                    best = (cols[i], cols[j], float(round(r, 2)))
        return best
    except Exception:
        return None


def generate_insight_table(df, num_stats, cat_stats, info):
    """Return interpretation rows as structured, bilingual dicts.

    Each row has: type_en, type_id, variable, result, interp_en, interp_id.
    Rendered by the dashboard as a formal table (REVISI 1)."""
    num_stats, cat_stats = _drop_identifiers(df, num_stats, cat_stats)
    rows = []

    def add(type_en, type_id, variable, result, interp_en, interp_id):
        rows.append({
            "type_en": type_en, "type_id": type_id,
            "variable": str(variable), "result": str(result),
            "interp_en": interp_en, "interp_id": interp_id,
        })

    total_cells = max(df.shape[0] * df.shape[1], 1)

    # Dataset size
    add("Dataset Size", "Ukuran Dataset", "All",
        f"{df.shape[0]} × {df.shape[1]}",
        f"The dataset contains {df.shape[0]} rows and {df.shape[1]} columns.",
        f"Dataset memiliki {df.shape[0]} baris dan {df.shape[1]} kolom.")

    # Missing values (overall)
    miss = info.get("missing", 0)
    miss_pct = round(miss / total_cells * 100, 1)
    add("Missing Value", "Nilai Hilang", "All",
        f"{miss} Missing ({miss_pct}%)",
        (f"There are no missing values in the dataset." if miss == 0
         else f"The data has {miss} missing cells ({miss_pct}% of total data)."),
        ("Tidak terdapat nilai hilang pada dataset." if miss == 0
         else f"Data memiliki nilai hilang sebesar {miss} sel ({miss_pct}% dari total data)."))

    # Per-column missing (top offender)
    if num_stats:
        mm = max(num_stats, key=lambda x: x["missing_count"])
        if mm["missing_count"] > 0:
            add("Missing Value", "Nilai Hilang", mm["column"],
                f"{mm['missing_count']} Missing",
                f"Column '{mm['column']}' has the most missing values ({mm['missing_count']}).",
                f"Kolom '{mm['column']}' memiliki nilai hilang terbanyak ({mm['missing_count']} data).")

    # Duplicates
    dup = info.get("duplicates", 0)
    add("Duplicate", "Duplikat", "All",
        f"{dup} Duplicates",
        (f"No duplicate rows were detected." if dup == 0
         else f"There are {dup} duplicate rows that should be reviewed."),
        ("Tidak ditemukan baris duplikat." if dup == 0
         else f"Terdapat {dup} baris duplikat yang perlu diperhatikan."))

    # Outliers (top offender)
    if num_stats:
        to = max(num_stats, key=lambda x: x["outlier_count"])
        if to["outlier_count"] > 0:
            add("Outlier", "Pencilan", to["column"],
                f"{to['outlier_count']} Outliers",
                f"There are {to['outlier_count']} outliers in '{to['column']}' (IQR method) that need attention.",
                f"Terdapat {to['outlier_count']} outlier pada '{to['column']}' (metode IQR) yang perlu diperhatikan.")

        # Highest mean
        tm = max(num_stats, key=lambda x: x["mean"])
        add("Central Tendency", "Tendensi Sentral", tm["column"],
            f"Mean = {tm['mean']}",
            f"Column '{tm['column']}' has the highest average value ({tm['mean']}).",
            f"Kolom '{tm['column']}' memiliki nilai rata-rata tertinggi ({tm['mean']}).")

        # Highest variability
        ts = max(num_stats, key=lambda x: x["std"])
        add("Dispersion", "Sebaran", ts["column"],
            f"σ = {ts['std']}",
            f"Column '{ts['column']}' has the highest variability (std = {ts['std']}).",
            f"Kolom '{ts['column']}' memiliki keragaman tertinggi (simpangan baku = {ts['std']}).")

        # Normality
        normal = [s["column"] for s in num_stats if s.get("is_normal")]
        if normal:
            shown = ", ".join(normal[:3]) + ("…" if len(normal) > 3 else "")
            add("Distribution", "Distribusi", shown,
                "Approx. Normal",
                f"Columns {shown} are approximately normally distributed.",
                f"Kolom {shown} memiliki distribusi yang mendekati normal.")

    # Correlation (strongest pair)
    corr = _top_correlation(df)
    if corr:
        a, b, r = corr
        if r >= 0.7:
            en, idn = "strong positive correlation", "korelasi positif kuat"
        elif r >= 0.4:
            en, idn = "moderate positive correlation", "korelasi positif sedang"
        elif r > 0:
            en, idn = "weak positive correlation", "korelasi positif lemah"
        elif r <= -0.7:
            en, idn = "strong negative correlation", "korelasi negatif kuat"
        elif r <= -0.4:
            en, idn = "moderate negative correlation", "korelasi negatif sedang"
        elif r < 0:
            en, idn = "weak negative correlation", "korelasi negatif lemah"
        else:
            en, idn = "no linear correlation", "tidak ada korelasi linear"
        add("Correlation", "Korelasi", f"{a} – {b}",
            f"{r}",
            f"'{a}' and '{b}' show a {en} (r = {r}).",
            f"'{a}' dan '{b}' menunjukkan {idn} (r = {r}).")

    # Categorical diversity
    if cat_stats:
        hi = max(cat_stats, key=lambda x: x["unique"])
        add("Cardinality", "Kardinalitas", hi["column"],
            f"{hi['unique']} Unique",
            f"Column '{hi['column']}' is the most diverse with {hi['unique']} unique categories.",
            f"Kolom '{hi['column']}' paling beragam dengan {hi['unique']} kategori unik.")

    # Time series
    if info.get("has_datetime"):
        ts = time_series_insights(df)
        if ts:
            add("Time Series", "Deret Waktu", ts["value_col"],
                ts["trend"]["text"],
                f"Trend of '{ts['value_col']}' over '{ts['date_col']}': {ts['trend']['text']} "
                f"(net change ≈ {ts['trend']['change_pct']}%).",
                f"Tren '{ts['value_col']}' terhadap '{ts['date_col']}': {ts['trend']['text']} "
                f"(perubahan bersih ≈ {ts['trend']['change_pct']}%).")

    return rows
