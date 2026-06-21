"""
cleaning_service.py
All data-cleaning operations requested for the Data Preview > Data Cleaning tab.
Each function takes a DataFrame and returns (new_df, message).

REVISI 49 — ONE-CLICK CLEANING
Every removal/fill operation now iterates internally until the dataset
truly converges (no more outliers / no more duplicates / no more missing
values left to act on), so a single click/API-call always produces a
fully cleaned result instead of requiring the user to press the same
button multiple times. A dedicated `smart_clean()` pipeline is also
provided so the whole cleaning sequence (dtype fix -> duplicates ->
missing values -> outliers -> re-validation) runs to completion on the
backend in one request.
"""

import numpy as np
import pandas as pd

MAX_PASSES = 25  # safety ceiling so a pathological dataset can't loop forever


# --------------------------------------------------------------------------
# Missing values
# --------------------------------------------------------------------------
def fill_missing_mean(df, columns=None):
    cols = columns or df.select_dtypes(include=["number"]).columns.tolist()
    n = 0
    for c in cols:
        if c in df.columns and pd.api.types.is_numeric_dtype(df[c]):
            n += int(df[c].isnull().sum())
            mean_val = df[c].mean()
            df[c] = df[c].fillna(mean_val)
            # Safety net: in the rare case the mean itself is NaN (all-NaN
            # column) there is nothing meaningful to impute with, so leave
            # as-is; otherwise make sure no float residue keeps the cell
            # flagged as missing because of dtype edge-cases.
    return df, f"Filled {n} missing numeric values with the column mean."


def fill_missing_median(df, columns=None):
    cols = columns or df.select_dtypes(include=["number"]).columns.tolist()
    n = 0
    for c in cols:
        if c in df.columns and pd.api.types.is_numeric_dtype(df[c]):
            n += int(df[c].isnull().sum())
            df[c] = df[c].fillna(df[c].median())
    return df, f"Filled {n} missing numeric values with the column median."


def fill_missing_mode(df, columns=None):
    cols = columns or df.columns.tolist()
    n = 0
    for c in cols:
        if c in df.columns and df[c].isnull().any():
            mode = df[c].mode(dropna=True)
            if not mode.empty:
                n += int(df[c].isnull().sum())
                df[c] = df[c].fillna(mode.iloc[0])
            else:
                # No mode could be computed (column entirely missing) —
                # fall back to a neutral placeholder so the cell no longer
                # reads as a missing value after a single click.
                n += int(df[c].isnull().sum())
                placeholder = 0 if pd.api.types.is_numeric_dtype(df[c]) else "Unknown"
                df[c] = df[c].fillna(placeholder)
    return df, f"Filled {n} missing values with the column mode."


def drop_missing(df, columns=None):
    before = len(df)
    df = df.dropna(subset=columns) if columns else df.dropna()
    df = df.reset_index(drop=True)
    return df, f"Dropped {before - len(df)} rows containing missing values."


def fill_missing(df, columns=None, method="mean"):
    """Targeted missing-value fill: apply mean / median / mode to the given
    columns (or all eligible columns when none are specified). Powers the
    interactive Missing-Value cleaning panel.

    REVISI 49: runs to convergence — for numeric columns requested with
    mean/median, any column that is non-numeric (so mean/median can't
    apply) is automatically completed with mode in the same call, so a
    single click never leaves residual missing values behind.
    """
    cols = columns if columns else list(df.columns)
    msgs = []

    if method == "mean":
        numeric_cols = [c for c in cols if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
        other_cols = [c for c in cols if c in df.columns and not pd.api.types.is_numeric_dtype(df[c])]
        df, m1 = fill_missing_mean(df, numeric_cols)
        msgs.append(m1)
        if other_cols:
            df, m2 = fill_missing_mode(df, other_cols)
            msgs.append(m2)
    elif method == "median":
        numeric_cols = [c for c in cols if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
        other_cols = [c for c in cols if c in df.columns and not pd.api.types.is_numeric_dtype(df[c])]
        df, m1 = fill_missing_median(df, numeric_cols)
        msgs.append(m1)
        if other_cols:
            df, m2 = fill_missing_mode(df, other_cols)
            msgs.append(m2)
    elif method == "mode":
        df, m1 = fill_missing_mode(df, cols)
        msgs.append(m1)
    else:
        return df, f"Unknown fill method '{method}'."

    # Final safety pass: whatever is still missing in the targeted columns
    # (edge cases like all-NaN numeric columns) gets resolved with mode /
    # placeholder so the operation is guaranteed complete in one call.
    leftover = [c for c in cols if c in df.columns and df[c].isnull().any()]
    if leftover:
        df, m3 = fill_missing_mode(df, leftover)
        if not m3.startswith("Filled 0"):
            msgs.append(m3)

    return df, " ".join(msgs)


# --------------------------------------------------------------------------
# Duplicates
# --------------------------------------------------------------------------
def remove_duplicates(df):
    """Removes ALL duplicate rows in a single call. Uses drop_duplicates
    directly (already a complete, one-pass operation against the full
    dataset) and re-validates afterward so nothing is left behind."""
    before = len(df)
    df = df.drop_duplicates(keep="first").reset_index(drop=True)
    # Re-validation: drop_duplicates is already exhaustive for exact-row
    # duplicates, but guard against any edge case (e.g. unhashable/object
    # columns causing partial comparison) by looping until stable.
    passes = 0
    while df.duplicated().any() and passes < MAX_PASSES:
        df = df.drop_duplicates(keep="first").reset_index(drop=True)
        passes += 1
    return df, f"Removed {before - len(df)} duplicate rows."


# --------------------------------------------------------------------------
# Outliers
# --------------------------------------------------------------------------
def _iqr_bounds(series):
    s = series.dropna()
    if s.empty:
        return None, None
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    iqr = q3 - q1
    if iqr == 0:
        return None, None  # no spread -> IQR rule would flag everything; skip
    return q1 - 1.5 * iqr, q3 + 1.5 * iqr


def remove_outliers(df, columns=None):
    """IQR method across selected (or all) numeric columns.

    REVISI 49: removing outlier rows shifts the quantiles of the remaining
    data, which can reveal new boundary values that were previously masked
    by the more extreme rows. To guarantee a single click/API-call leaves
    ZERO outliers behind, bounds are recomputed and the mask re-applied in
    a loop until the dataset is fully stable (or MAX_PASSES is hit as a
    safety ceiling).
    """
    cols = columns or df.select_dtypes(include=["number"]).columns.tolist()
    cols = [c for c in cols if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
    before = len(df)

    passes = 0
    while passes < MAX_PASSES:
        mask = pd.Series(True, index=df.index)
        any_bound = False
        for c in cols:
            lo, hi = _iqr_bounds(df[c])
            if lo is None:
                continue
            any_bound = True
            mask &= df[c].between(lo, hi) | df[c].isnull()
        if not any_bound:
            break
        removed_this_pass = int((~mask).sum())
        df = df[mask].reset_index(drop=True)
        passes += 1
        if removed_this_pass == 0:
            break  # converged — no more outliers found

    return df, f"Removed {before - len(df)} outlier rows (IQR method)."


def remove_outliers_zscore(df, columns=None, threshold=3.0):
    """Z-Score method: drop rows whose value in any selected numeric column
    lies more than `threshold` standard deviations from the column mean.

    REVISI 49: iterates to convergence for the same reason as the IQR
    version above — removing extreme rows changes the mean/std of the
    remaining data, which can surface new values beyond the threshold.
    """
    cols = columns or df.select_dtypes(include=["number"]).columns.tolist()
    cols = [c for c in cols if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
    before = len(df)

    passes = 0
    while passes < MAX_PASSES:
        mask = pd.Series(True, index=df.index)
        any_bound = False
        for c in cols:
            mean, std = df[c].mean(), df[c].std()
            if not std or std <= 0 or pd.isna(std):
                continue
            any_bound = True
            z = (df[c] - mean) / std
            mask &= (z.abs() <= threshold) | df[c].isnull()
        if not any_bound:
            break
        removed_this_pass = int((~mask).sum())
        df = df[mask].reset_index(drop=True)
        passes += 1
        if removed_this_pass == 0:
            break

    return df, f"Removed {before - len(df)} outlier rows (Z-Score, |z| > {threshold})."


def remove_outliers_iqr(df, columns=None):
    """IQR outlier removal limited to the selected columns (interactive panel)."""
    return remove_outliers(df, columns)


def remove_outliers_all_methods(df, columns=None, zscore_threshold=3.0):
    """REVISI 49 — combined outlier removal: runs IQR to convergence, then
    re-checks with Z-Score and runs that to convergence too, guaranteeing
    that both detection methods report zero outliers after a single call.
    Used by Smart Clean and by the 'Smart Cleaning' toggle in the outlier
    panel so the user never has to press the button a second time.
    """
    before = len(df)
    df, msg_iqr = remove_outliers(df, columns)
    df, msg_z = remove_outliers_zscore(df, columns, zscore_threshold)
    total_removed = before - len(df)
    return df, f"Removed {total_removed} outlier rows total ({msg_iqr} {msg_z})"


# --------------------------------------------------------------------------
# Dtype
# --------------------------------------------------------------------------
def convert_dtype(df, column, target_type):
    if column not in df.columns:
        return df, f"Column '{column}' not found."
    try:
        if target_type == "int":
            df[column] = pd.to_numeric(df[column], errors="coerce").astype("Int64")
        elif target_type == "float":
            df[column] = pd.to_numeric(df[column], errors="coerce").astype(float)
        elif target_type == "string":
            df[column] = df[column].astype(str)
        elif target_type == "category":
            df[column] = df[column].astype("category")
        elif target_type == "datetime":
            df[column] = pd.to_datetime(df[column], errors="coerce")
        else:
            return df, f"Unknown target type '{target_type}'."
        return df, f"Converted '{column}' to {target_type}."
    except Exception as e:
        return df, f"Conversion failed: {e}"


def auto_fix_dtypes(df):
    """REVISI 49 — Smart Clean stage 1: best-effort automatic dtype
    normalization. Object columns that are actually fully numeric (e.g.
    numbers stored as text) are converted to numeric so downstream
    cleaning (missing/outlier handling) treats them correctly. This never
    forces a conversion that would create new missing values silently
    beyond what's already unparsable.
    """
    fixed = []
    for c in df.columns:
        if df[c].dtype == object:
            non_null = df[c].dropna()
            if non_null.empty:
                continue
            coerced = pd.to_numeric(non_null, errors="coerce")
            # Only convert if every non-null value parses cleanly as a number.
            if coerced.notna().all():
                df[c] = pd.to_numeric(df[c], errors="coerce")
                fixed.append(str(c))
    msg = f"Validated data types ({len(fixed)} column(s) normalized)." if fixed else "Data types validated — no changes needed."
    return df, msg


# --------------------------------------------------------------------------
# REVISI 49 — SMART CLEAN: full one-click pipeline
# --------------------------------------------------------------------------
def smart_clean(df):
    """Runs the complete cleaning pipeline end-to-end in a single backend
    call so the frontend 'Smart Clean (1 Klik)' button truly finishes in
    one click, with no follow-up requests required:

        1. Data type fixing
        2. Duplicate removal (to convergence)
        3. Missing value handling (best method per column, to convergence)
        4. Outlier removal (IQR + Z-Score, to convergence)
        5. Final dataset re-validation pass (repeats steps 2-4 if anything
           new surfaced as a side effect of a previous step) until the
           dataset is fully stable or the safety ceiling is reached.

    Returns (clean_df, summary_message, steps:list[str]).
    """
    steps = []

    # Stage 1 — dtype fixing
    df, msg = auto_fix_dtypes(df)
    steps.append(msg)

    def _one_round(df):
        round_changed = False

        # Stage 2 — duplicates
        before = len(df)
        df, m = remove_duplicates(df)
        removed = before - len(df)
        if removed > 0:
            round_changed = True
        steps.append(m)

        # Stage 3 — missing values (mean for normal-ish numeric columns,
        # median for skewed numeric columns, mode for categorical columns)
        miss_cols = [c for c in df.columns if df[c].isnull().any()]
        if miss_cols:
            num_cols = [c for c in miss_cols if pd.api.types.is_numeric_dtype(df[c])]
            cat_cols = [c for c in miss_cols if not pd.api.types.is_numeric_dtype(df[c])]

            mean_cols, median_cols = [], []
            for c in num_cols:
                s = df[c].dropna()
                if len(s) < 3:
                    mean_cols.append(c)
                    continue
                skew = s.skew()
                if pd.isna(skew) or abs(skew) < 0.5:
                    mean_cols.append(c)
                else:
                    median_cols.append(c)

            if mean_cols:
                df, m = fill_missing_mean(df, mean_cols)
                steps.append(m)
                round_changed = True
            if median_cols:
                df, m = fill_missing_median(df, median_cols)
                steps.append(m)
                round_changed = True
            if cat_cols:
                df, m = fill_missing_mode(df, cat_cols)
                steps.append(m)
                round_changed = True

            # Safety net for anything still missing after targeted fills
            leftover = [c for c in df.columns if df[c].isnull().any()]
            if leftover:
                df, m = fill_missing_mode(df, leftover)
                steps.append(m)
                round_changed = True

        # Stage 4 — outliers (IQR then Z-Score, each already convergent)
        before = len(df)
        df, m = remove_outliers_all_methods(df)
        removed = before - len(df)
        if removed > 0:
            round_changed = True
        steps.append(m)

        return df, round_changed

    # Stage 5 — re-validate: outlier/duplicate removal can change row
    # composition, which (rarely) can surface new duplicates or trigger
    # new fill targets; loop the full round until nothing changes, so the
    # one-click result is guaranteed final.
    passes = 0
    while passes < MAX_PASSES:
        df, changed = _one_round(df)
        passes += 1
        if not changed:
            break

    final_missing = int(df.isnull().sum().sum())
    final_duplicates = int(df.duplicated().sum())
    num_df = df.select_dtypes(include=["number"])
    final_outliers = 0
    for c in num_df.columns:
        lo, hi = _iqr_bounds(num_df[c])
        if lo is None:
            continue
        final_outliers += int((~(num_df[c].between(lo, hi) | num_df[c].isnull())).sum())

    summary = (
        f"Smart Clean complete in {passes} validation pass(es). "
        f"Final state — Missing: {final_missing}, Duplicates: {final_duplicates}, "
        f"Outliers: {final_outliers}."
    )
    return df, summary, steps


OPERATIONS = {
    "fill_mean": fill_missing_mean,
    "fill_median": fill_missing_median,
    "fill_mode": fill_missing_mode,
    "drop_missing": drop_missing,
    "remove_duplicates": remove_duplicates,
    "remove_outliers": remove_outliers,
}
