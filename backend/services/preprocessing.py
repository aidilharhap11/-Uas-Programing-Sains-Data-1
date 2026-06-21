"""
preprocessing.py
Data loading and preprocessing utilities for the Auto EDA Insight dashboard.

Responsibilities
----------------
* Read a dataset from disk into a pandas DataFrame (CSV / Excel / JSON / TXT).
* Build the high-level "dataset information" summary card.
* Produce a small JSON-safe preview of the data.
* Re-export the row-level cleaning operations from `cleaning_service`
  so that all cleaning + preprocessing lives behind one module.
"""

import os
import io
import csv as _csv
import json as _json

import numpy as np
import pandas as pd

# Cleaning operations belong to preprocessing as well — re-export them so the
# whole "clean + prepare" surface is reachable from a single module.
from backend.services.cleaning_service import (  # noqa: F401
    fill_missing_mean,
    fill_missing_median,
    fill_missing_mode,
    drop_missing,
    remove_duplicates,
    remove_outliers,
    convert_dtype,
    OPERATIONS,
)
# detect_datetime_columns lives in time_series (it drives time-series features)
from backend.services.time_series import detect_datetime_columns


_DELIMS = [",", ";", "\t", "|"]


def _decode_bytes(raw):
    """Decode raw file bytes to text, never raising.

    Handles UTF-16 (with or without BOM), UTF-8 (incl. BOM), Windows-1252 and
    Latin-1.  Latin-1 with `errors="replace"` is the final fallback because it
    can decode *any* byte sequence, so this function always returns a string.
    """
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            return raw.decode("utf-16")
        except Exception:
            pass
    # No BOM but lots of NUL bytes near the start -> almost certainly UTF-16.
    head = raw[:4000]
    if head and head.count(b"\x00") > len(head) // 4:
        for enc in ("utf-16", "utf-16-le", "utf-16-be"):
            try:
                return raw.decode(enc)
            except Exception:
                continue
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("latin-1", errors="replace")


def _sniff_delimiter(sample):
    """Best-effort delimiter guess. Returns a single char, or None if the data
    looks like a single column (no consistent delimiter)."""
    try:
        return _csv.Sniffer().sniff(sample, delimiters="".join(_DELIMS)).delimiter
    except Exception:
        pass
    lines = [ln for ln in sample.splitlines() if ln.strip()][:20]
    best, best_score = None, 0
    for cand in _DELIMS:
        counts = [ln.count(cand) for ln in lines]
        if counts and min(counts) >= 1:        # appears on every sampled line
            score = sum(counts)
            if score > best_score:
                best, best_score = cand, score
    return best


def _read_one(text, sep, engine, header="infer"):
    return pd.read_csv(
        io.StringIO(text),
        sep=sep,
        engine=engine,
        header=header,
        on_bad_lines="skip",     # tolerate malformed / ragged rows
        skip_blank_lines=True,
    )


def _read_csv_robust(filepath, sep=None):
    """Read a delimited file (CSV/TXT/TSV/…) as resiliently as possible.

    Strategy: decode bytes with encoding fallbacks, strip leading blank lines
    that confuse delimiter sniffers, sniff the delimiter, then try a series of
    parse attempts (fast C engine first, python engine + explicit candidate
    delimiters as fallbacks) and keep the most plausible table.  An empty or
    whitespace-only file yields an empty DataFrame rather than an error.
    """
    with open(filepath, "rb") as fh:
        raw = fh.read()
    if not raw.strip():
        return pd.DataFrame()

    text = _decode_bytes(raw)
    lines = text.split("\n")
    # Drop leading fully-blank lines (csv.Sniffer chokes on them).
    i = 0
    while i < len(lines) and lines[i].strip() == "":
        i += 1
    lines = lines[i:]
    nonblank = [ln for ln in lines if ln.strip() != ""]
    if not nonblank:
        return pd.DataFrame()
    text = "\n".join(lines)

    detected = sep if sep not in (None, False) else _sniff_delimiter(
        "\n".join(nonblank[:50])
    )

    # Ordered parse attempts: trust the detected delimiter first (fast C engine,
    # then python engine for tricky quoting), then pandas' own sniffer, then
    # each candidate delimiter explicitly.
    attempts = []
    if detected:
        attempts += [(detected, "c"), (detected, "python")]
    attempts += [(None, "python")]
    attempts += [(d, "c") for d in _DELIMS]

    candidates = []
    for s, eng in attempts:
        try:
            df = _read_one(text, s, eng)
        except Exception:
            continue
        if df.shape[1] >= 1:
            candidates.append(df)
            # Trust the detected delimiter the moment it yields a real table.
            if df.shape[1] > 1 and df.shape[0] > 0:
                break

    if candidates:
        # Prefer something tabular *with* rows, then more columns.
        df = max(
            candidates,
            key=lambda d: (d.shape[1] > 1 and d.shape[0] > 0,
                           d.shape[0] > 0, d.shape[1]),
        )
    else:
        # Nothing parsed — treat every non-blank line as one text column.
        df = pd.DataFrame({"column": nonblank})

    # If parsing produced no data rows but the file clearly had content (e.g. a
    # single value with no header, or a broken-quote line that got skipped),
    # re-read treating the first line as data instead of a header.
    if df.shape[0] == 0 and nonblank:
        retry_order = ([(detected, "c"), (detected, "python")] if detected else [])
        retry_order += [(None, "python")] + [(d, "c") for d in _DELIMS]
        recovered = None
        for s, eng in retry_order:
            try:
                r = _read_one(text, s, eng, header=None)
            except Exception:
                continue
            if r.shape[0] > 0:
                if recovered is None or r.shape[1] > recovered.shape[1]:
                    recovered = r
                if r.shape[1] >= 1:
                    break
        df = recovered if (recovered is not None and recovered.shape[0] > 0) \
            else pd.DataFrame({"column": nonblank})

    return df


def _stringify_unhashable(df):
    """Convert list/dict/set cells (common in nested JSON) into JSON strings so
    downstream ops like duplicated(), value_counts() and mode() — which require
    hashable values — never raise `unhashable type`."""
    for col in df.columns:
        if df[col].dtype != object:
            continue
        sample = df[col].dropna().head(200)
        if any(isinstance(v, (dict, list, set, tuple)) for v in sample):
            df[col] = df[col].map(
                lambda v: _json.dumps(v, ensure_ascii=False, default=str)
                if isinstance(v, (dict, list, set, tuple)) else v
            )
    return df


def load_dataframe(filepath):
    """Read a dataset from disk, flexibly, based on its file extension.

    Designed to handle a wide range of valid datasets — small or large, many
    rows or many columns, in CSV, XLSX/XLS, JSON or TXT form, and tolerant of
    non-UTF-8 encodings and non-comma delimiters.  This function is built to be
    robust: any genuinely unreadable input degrades to an empty DataFrame
    instead of raising, so the upload flow never hard-fails.
    """
    try:
        return _load_dataframe_inner(filepath)
    except Exception:
        # Last-resort fallbacks so an upload never crashes the request.
        try:
            return _read_csv_robust(filepath, sep=None)
        except Exception:
            return pd.DataFrame()


def _load_dataframe_inner(filepath):
    ext = os.path.splitext(str(filepath))[1].lower()

    if ext == ".csv":
        df = _read_csv_robust(filepath, sep=None)
    elif ext in (".xlsx", ".xls", ".xlsm", ".xlsb"):
        try:
            df = pd.read_excel(filepath)            # openpyxl/xlrd pick the engine
        except Exception:
            # Some "xls" files are really HTML/CSV in disguise, or the engine is
            # missing — fall back to delimited-text parsing.
            df = _read_csv_robust(filepath, sep=None)
    elif ext == ".json":
        df = _read_json_robust(filepath)
    elif ext in (".txt", ".tsv", ".dat", ".psv", ""):
        # tab/space/semicolon/pipe — let the sniffer figure out the delimiter
        df = _read_csv_robust(filepath, sep=None)
    else:
        # Unknown extension: make a best effort as a delimited text file.
        df = _read_csv_robust(filepath, sep=None)

    if df is None:
        df = pd.DataFrame()

    # Normalise column names so downstream code never trips on stray whitespace.
    df.columns = [str(c).strip() for c in df.columns]
    # Convert nested JSON containers to strings (keeps the frame hashable).
    df = _stringify_unhashable(df)
    # Drop completely empty columns/rows that some exports leave behind.
    df = df.dropna(axis=1, how="all").dropna(axis=0, how="all")
    df = df.reset_index(drop=True)
    return df


def _read_json_robust(filepath):
    """Read JSON in any of its common shapes (records array, line-delimited,
    column dict, single object, or nested) without raising."""
    try:
        return pd.read_json(filepath)
    except ValueError:
        pass
    try:
        return pd.read_json(filepath, lines=True)
    except ValueError:
        pass
    with open(filepath, "rb") as fh:
        text = _decode_bytes(fh.read())
    try:
        data = _json.loads(text)
    except Exception:
        # Maybe line-delimited records that pandas couldn't sniff.
        rows = [
            _json.loads(ln) for ln in text.splitlines() if ln.strip()
        ]
        data = rows
    if isinstance(data, dict):
        # Either a column-oriented dict or a single record.
        try:
            return pd.json_normalize(data)
        except Exception:
            return pd.DataFrame([data])
    if isinstance(data, list):
        if data and all(isinstance(x, dict) for x in data):
            return pd.json_normalize(data)
        return pd.DataFrame({"value": data})
    # Scalar / anything else.
    return pd.DataFrame({"value": [data]})


def build_dataset_info(df, filename):
    """Summarise shape, missing values and column types for the info card."""
    dt_cols = detect_datetime_columns(df)
    _ext = str(filename).split(".")[-1].upper() if "." in str(filename) else "CSV"
    return {
        "filename": str(filename),
        "filetype": _ext,
        "original_format": _ext,   # REVISI 15 — format asli dataset saat upload
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "missing": int(df.isnull().sum().sum()),
        "numeric_cols": int(len(df.select_dtypes(include=["number"]).columns)),
        "categorical_cols": int(len(df.select_dtypes(exclude=["number", "datetime"]).columns)),
        "duplicates": int(df.duplicated().sum()),
        "has_datetime": bool(len(dt_cols) > 0),
        "datetime_cols": dt_cols,
    }


def preview_records(df, n=10):
    """Return the first `n` rows as JSON-safe records (NaN -> None)."""
    return df.head(n).replace({np.nan: None}).to_dict(orient="records")
