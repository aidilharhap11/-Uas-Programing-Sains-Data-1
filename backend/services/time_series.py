"""
time_series.py
Datetime detection and time-series analysis.

Besides building the resampled series + rolling average used by the chart, this
module analyses the series to derive AUTOMATIC, data-driven insights about:
    * Trend         (increasing / decreasing / stable)
    * Seasonality   (monthly / weekday pattern detected or not)
    * Fluctuation   (high / medium / low variability)
    * Anomaly       (significant spikes / drops via z-score)
All results come from the real data — nothing is hard-coded.
"""

import numpy as np
import pandas as pd


def detect_datetime_columns(df):
    """Return a list of columns that look like dates/times."""
    dt_cols = []
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            dt_cols.append(col)
            continue
        if pd.api.types.is_numeric_dtype(df[col]):
            continue
        # object / string columns: sniff a sample for parseable dates
        sample = df[col].dropna().astype(str).head(25)
        if len(sample) == 0:
            continue
        try:
            parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
            if parsed.notna().mean() > 0.8:
                dt_cols.append(col)
        except Exception:
            pass
    return dt_cols


def _resample_series(df, date_col, value_col):
    """Internal: return a clean, time-indexed, resampled mean series."""
    if date_col not in df.columns or value_col not in df.columns:
        return None, None
    tmp = df[[date_col, value_col]].copy()
    tmp[date_col] = pd.to_datetime(tmp[date_col], errors="coerce")
    tmp[value_col] = pd.to_numeric(tmp[value_col], errors="coerce")
    tmp = tmp.dropna().sort_values(date_col)
    if tmp.empty:
        return None, None
    tmp = tmp.set_index(date_col)
    span_days = (tmp.index.max() - tmp.index.min()).days
    rule = "D" if span_days <= 90 else ("W" if span_days <= 730 else "ME")
    series = tmp[value_col].resample(rule).mean().dropna()
    return series, tmp


def time_series_data(df, date_col, value_col, freq="auto"):
    """Return (dates, values, rolling_average) for the line chart."""
    series, _ = _resample_series(df, date_col, value_col)
    if series is None or series.empty:
        return [], [], []
    window = max(2, min(7, len(series) // 4))
    rolling = series.rolling(window=window, min_periods=1).mean()
    dates = [d.strftime("%Y-%m-%d") for d in series.index]
    return dates, series.round(3).tolist(), rolling.round(3).tolist()


def seasonal_data(df, date_col, value_col):
    """Average value by month and by weekday — a simple seasonal view."""
    if date_col not in df.columns or value_col not in df.columns:
        return {"month_labels": [], "month_values": [], "weekday_labels": [], "weekday_values": []}
    tmp = df[[date_col, value_col]].copy()
    tmp[date_col] = pd.to_datetime(tmp[date_col], errors="coerce")
    tmp[value_col] = pd.to_numeric(tmp[value_col], errors="coerce")
    tmp = tmp.dropna()
    if tmp.empty:
        return {"month_labels": [], "month_values": [], "weekday_labels": [], "weekday_values": []}
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
              "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    wd = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    by_m = tmp.groupby(tmp[date_col].dt.month)[value_col].mean()
    by_w = tmp.groupby(tmp[date_col].dt.weekday)[value_col].mean()
    return {
        "month_labels": [months[m - 1] for m in by_m.index],
        "month_values": [round(float(v), 3) for v in by_m.values],
        "weekday_labels": [wd[w] for w in by_w.index],
        "weekday_values": [round(float(v), 3) for v in by_w.values],
    }


# ---------------------------------------------------------------------------
# Automatic time-series insight analysis (Trend / Seasonality / Fluctuation /
# Anomaly) — every conclusion is derived from the real resampled series.
# ---------------------------------------------------------------------------
def analyze_trend(series):
    """Linear least-squares slope over the series -> direction + strength."""
    n = len(series)
    if n < 3:
        return {"direction": "stable", "slope": 0.0, "change_pct": 0.0,
                "text": "Not enough data points to determine a trend."}
    y = series.values.astype(float)
    x = np.arange(n)
    slope, intercept = np.polyfit(x, y, 1)
    start = intercept
    end = intercept + slope * (n - 1)
    denom = abs(start) if abs(start) > 1e-9 else 1.0
    change_pct = (end - start) / denom * 100.0
    spread = float(np.std(y)) if np.std(y) > 1e-9 else 1.0
    # normalise slope against variability to decide "stable" vs trending
    rel = (slope * (n - 1)) / spread
    if rel > 0.5:
        direction, text = "increasing", "Trend meningkat (increasing trend) over the observed period."
    elif rel < -0.5:
        direction, text = "decreasing", "Trend menurun (decreasing trend) over the observed period."
    else:
        direction, text = "stable", "Trend stabil (stable / flat trend) over the observed period."
    return {"direction": direction, "slope": round(float(slope), 4),
            "change_pct": round(float(change_pct), 1), "text": text}


def analyze_seasonality(full_indexed):
    """Detect monthly / weekday pattern by comparing group-mean spread to the
    overall standard deviation."""
    if full_indexed is None or full_indexed.empty:
        return {"detected": False, "text": "No seasonality could be evaluated."}
    value_col = full_indexed.columns[0]
    s = full_indexed[value_col].dropna()
    if len(s) < 12:
        return {"detected": False, "text": "Tidak ada seasonality (series too short to assess)."}
    overall_std = float(s.std()) or 1.0
    idx = full_indexed.index
    monthly = s.groupby(idx.month).mean()
    weekday = s.groupby(idx.weekday).mean()
    month_strength = float(monthly.std()) / overall_std if len(monthly) > 1 else 0.0
    weekday_strength = float(weekday.std()) / overall_std if len(weekday) > 1 else 0.0
    detected = month_strength > 0.15 or weekday_strength > 0.15
    if detected:
        which = "monthly" if month_strength >= weekday_strength else "weekday"
        text = f"Pola musiman terdeteksi (seasonality detected, strongest at the {which} level)."
    else:
        text = "Tidak ada seasonality yang signifikan (no significant seasonal pattern)."
    return {"detected": bool(detected),
            "month_strength": round(month_strength, 3),
            "weekday_strength": round(weekday_strength, 3),
            "text": text}


def analyze_fluctuation(series):
    """Coefficient of variation -> high / medium / low fluctuation."""
    if len(series) < 3:
        return {"level": "low", "cv": 0.0, "text": "Not enough data to assess fluctuation."}
    mean = float(series.mean())
    std = float(series.std())
    cv = abs(std / mean) if abs(mean) > 1e-9 else 0.0
    if cv > 0.5:
        level, text = "high", "Variasi tinggi (high fluctuation / volatility) in the values."
    elif cv > 0.2:
        level, text = "medium", "Variasi sedang (moderate fluctuation) in the values."
    else:
        level, text = "low", "Variasi rendah (low fluctuation / stable values)."
    return {"level": level, "cv": round(cv, 3), "text": text}


def analyze_anomalies(series, z_thresh=2.5):
    """Flag points whose z-score exceeds a threshold as spikes / drops."""
    n = len(series)
    if n < 4:
        return {"count": 0, "spikes": 0, "drops": 0, "text": "Not enough data to detect anomalies."}
    y = series.values.astype(float)
    mean, std = float(np.mean(y)), float(np.std(y))
    if std < 1e-9:
        return {"count": 0, "spikes": 0, "drops": 0,
                "text": "No anomalies detected (values are essentially constant)."}
    z = (y - mean) / std
    spikes = int(np.sum(z > z_thresh))
    drops = int(np.sum(z < -z_thresh))
    count = spikes + drops
    if count == 0:
        text = "No significant anomalies detected."
    else:
        parts = []
        if spikes:
            parts.append(f"{spikes} lonjakan signifikan (significant spike{'s' if spikes > 1 else ''})")
        if drops:
            parts.append(f"{drops} penurunan signifikan (significant drop{'s' if drops > 1 else ''})")
        text = "Anomaly detected: " + " and ".join(parts) + "."
    return {"count": count, "spikes": spikes, "drops": drops, "text": text}


def time_series_insights(df, date_col=None, value_col=None):
    """Top-level: build the series and return a dict of automatic insights for
    Trend, Seasonality, Fluctuation and Anomaly. Returns None if no usable
    datetime + numeric pair exists."""
    if not date_col:
        dts = detect_datetime_columns(df)
        date_col = dts[0] if dts else None
    if not value_col:
        nums = df.select_dtypes(include=["number"]).columns.tolist()
        value_col = nums[0] if nums else None
    if not date_col or not value_col:
        return None

    series, full = _resample_series(df, date_col, value_col)
    if series is None or series.empty or len(series) < 3:
        return None

    return {
        "date_col": str(date_col),
        "value_col": str(value_col),
        "n_points": int(len(series)),
        "trend": analyze_trend(series),
        "seasonality": analyze_seasonality(full),
        "fluctuation": analyze_fluctuation(series),
        "anomaly": analyze_anomalies(series),
    }
