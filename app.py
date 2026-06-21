"""
Auto EDA Insight Dashboard — main Flask application.

Architecture (unchanged from the original project):
    Flask + server-rendered SPA dashboard + session state.
What changed in this revision:
    * Real user authentication (SQLite, hashed passwords)
    * Real data-cleaning pipeline (mean/median/mode/drop/dedup/outlier/dtype)
    * REAL visualizations driven by chart-data API endpoints (no more random data)
    * Working downloads: original CSV, cleaned CSV, Excel, JSON
    * PDF report generation (reportlab + matplotlib)
    * Profile / Security / Preferences settings with avatar upload
"""

import os
import json
import shutil
from functools import wraps
from flask import (
    Flask, render_template, request, redirect, session,
    jsonify, send_file, url_for, flash
)
import pandas as pd

from backend.database import auth_db
from backend.services import analysis_service as az
from backend.services import cleaning_service as cs
from backend.services import report_service as rs
from backend.services import export_report as er

# --------------------------------------------------------------------------
# App setup
# --------------------------------------------------------------------------
app = Flask(
    __name__,
    template_folder="frontend/templates",
    static_folder="frontend/static",
)
app.secret_key = "autoeda-secret-key-change-me"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_FOLDER = os.path.join(BASE_DIR, "data", "raw")
CLEAN_FOLDER = os.path.join(BASE_DIR, "data", "cleaned")
REPORT_FOLDER = os.path.join(BASE_DIR, "outputs", "reports")
EXPORT_FOLDER = os.path.join(BASE_DIR, "outputs", "exported_files")
AVATAR_FOLDER = os.path.join(BASE_DIR, "frontend", "static", "uploads", "avatars")
# PERBAIKAN 2 — per-account dataset store: each user's uploaded datasets are
# copied here under their own sub-folder so the history is durable and shared
# across devices (the DB row points at the file kept here).
DATASETS_FOLDER = os.path.join(BASE_DIR, "frontend", "static", "uploads", "datasets")
for d in (RAW_FOLDER, CLEAN_FOLDER, REPORT_FOLDER, EXPORT_FOLDER, AVATAR_FOLDER, DATASETS_FOLDER):
    os.makedirs(d, exist_ok=True)

auth_db.init_db()


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return redirect("/login")
        return f(*args, **kwargs)
    return wrapper


def current_user():
    uid = session.get("user_id")
    return auth_db.get_user(uid) if uid else None


@app.context_processor
def inject_user():
    """Make the logged-in user available in every template (topbar avatar)."""
    return {"user": current_user()}


def dashboard_extras():
    """Derive Data Quality Score + Missing Value overview from session state.

    Computed from the already-stored dataset_info / stats so it stays in sync
    with cleaning operations. Returns safe defaults when no dataset is loaded.
    """
    info = get_dataset_info()
    num_stats = get_numerical_stats()
    cat_stats = get_categorical_stats()

    rows = int(info.get("rows", 0) or 0)
    cols = int(info.get("columns", 0) or 0)
    missing = int(info.get("missing", 0) or 0)
    duplicates = int(info.get("duplicates", 0) or 0)

    total_cells = max(1, rows * cols)
    completeness = round(100 - (missing / total_cells * 100), 1)
    dup_pct = round((duplicates / max(1, rows)) * 100, 1)

    # Outlier penalty from numerical stats
    outlier_cols = sum(1 for s in num_stats if int(s.get("outlier_count", 0) or 0) > 0)
    outlier_penalty = min(15, outlier_cols * 3)

    score = completeness - (dup_pct * 0.5) - outlier_penalty
    score = int(max(0, min(100, round(score))))

    if score >= 85:
        grade, qcolor = "Excellent", "green"
    elif score >= 70:
        grade, qcolor = "Good", "blue"
    elif score >= 50:
        grade, qcolor = "Fair", "yellow"
    else:
        grade, qcolor = "Poor", "red"

    # Per-column missing overview (numeric + categorical), only columns w/ gaps
    overview = []
    for s in num_stats:
        mc = int(s.get("missing_count", 0) or 0)
        if mc > 0:
            overview.append({"column": s.get("column"), "missing": mc,
                             "pct": str(s.get("missing_pct", "0%"))})
    for s in cat_stats:
        mc = int(s.get("missing", 0) or 0)
        if mc > 0:
            overview.append({"column": s.get("column"), "missing": mc,
                             "pct": str(s.get("missing_pct", "0%"))})
    overview.sort(key=lambda x: x["missing"], reverse=True)

    quality = {
        "score": score, "grade": grade, "color": qcolor,
        "completeness": completeness, "dup_pct": dup_pct,
        "missing": missing, "duplicates": duplicates,
        "complete_cols": max(0, cols - len(overview)), "total_cols": cols,
    }
    return quality, overview[:8]


def compute_top_highlights():
    """Structured highlights for the dashboard 'Top Insights' panel:
    highest missing, highest outliers, strongest correlation, key column."""
    num_stats = get_numerical_stats()
    cat_stats = get_categorical_stats()
    highlights = []

    # Highest missing (across numeric + categorical)
    miss_pool = ([(s.get("column"), int(s.get("missing_count", 0) or 0)) for s in num_stats] +
                 [(s.get("column"), int(s.get("missing", 0) or 0)) for s in cat_stats])
    if miss_pool:
        col, val = max(miss_pool, key=lambda x: x[1])
        if val > 0:
            highlights.append({"icon": "fa-circle-xmark", "color": "red",
                               "title": "Highest Missing Values",
                               "text": f"{col} — {val} missing cells"})

    # Highest outliers
    if num_stats:
        top_out = max(num_stats, key=lambda s: int(s.get("outlier_count", 0) or 0))
        if int(top_out.get("outlier_count", 0) or 0) > 0:
            highlights.append({"icon": "fa-arrows-left-right-to-line", "color": "yellow",
                               "title": "Most Outliers",
                               "text": f"{top_out['column']} — {top_out['outlier_count']} outliers (IQR)"})

    # Strongest correlation (load df – cheap, cached CSV)
    try:
        df = load_working_df()
        if df is not None:
            labels, matrix = az.correlation_matrix(df)
            best = None
            for i in range(len(labels)):
                for j in range(i + 1, len(labels)):
                    v = matrix[i][j]
                    if best is None or abs(v) > abs(best[2]):
                        best = (labels[i], labels[j], v)
            if best and abs(best[2]) >= 0.1:
                highlights.append({"icon": "fa-link", "color": "blue",
                                   "title": "Strongest Correlation",
                                   "text": f"{best[0]} ↔ {best[1]} (r = {round(best[2], 2)})"})
    except Exception:
        pass

    # Key column = numeric column with highest variance (most informative)
    if num_stats:
        key = max(num_stats, key=lambda s: float(s.get("std", 0) or 0))
        highlights.append({"icon": "fa-key", "color": "green",
                           "title": "Most Variable Column",
                           "text": f"{key['column']} (σ = {key['std']})"})
    return highlights


def working_path():
    return session.get("work_file")


# In-memory cache for the parsed working DataFrame. Re-reading and re-parsing
# the working CSV on every chart request was the main cause of the sluggish
# post-upload "loading": one dashboard load fires ~10 chart calls, each of which
# previously re-parsed the whole file from disk. We cache the parsed frame keyed
# by (path, mtime, size); any cleaning op rewrites the file, changing its mtime
# and transparently invalidating the cache. Bounded to a few entries.
_WORKDF_CACHE = {}  # path -> ((mtime_ns, size), DataFrame)
_WORKDF_CACHE_MAX = 4


def _seed_workdf_cache(path, df):
    """Pre-warm the cache with an already-in-memory frame right after it is
    written to disk. This lets the very next dashboard load (and its chart
    calls) skip the CSV parse entirely — the single biggest post-upload speed
    win on large datasets."""
    if df is None:
        return
    try:
        st = os.stat(path)
        if len(_WORKDF_CACHE) >= _WORKDF_CACHE_MAX:
            for k in list(_WORKDF_CACHE.keys()):
                if k != path:
                    _WORKDF_CACHE.pop(k, None)
                    break
        _WORKDF_CACHE[path] = ((st.st_mtime_ns, st.st_size), df)
    except Exception:
        pass


def load_working_df():
    wp = working_path()
    if not wp or not os.path.exists(wp):
        return None
    try:
        st = os.stat(wp)
        stamp = (st.st_mtime_ns, st.st_size)
        cached = _WORKDF_CACHE.get(wp)
        if cached is not None and cached[0] == stamp:
            # Hand out a copy so callers (e.g. cleaning) can never mutate the
            # cached master in place. Copying a built frame is far cheaper than
            # re-parsing the CSV text from disk.
            return cached[1].copy()
        df = az.load_dataframe(wp)
        if df is not None:
            if len(_WORKDF_CACHE) >= _WORKDF_CACHE_MAX:
                # Evict an entry that isn't the current path.
                for k in list(_WORKDF_CACHE.keys()):
                    if k != wp:
                        _WORKDF_CACHE.pop(k, None)
                        break
            _WORKDF_CACHE[wp] = (stamp, df)
            return df.copy()
        return df
    except Exception:
        # Never let caching break the read path — fall back to a direct load.
        try:
            return az.load_dataframe(wp)
        except Exception:
            return None


# --------------------------------------------------------------------------
# Server-side analysis cache
# --------------------------------------------------------------------------
# The full analysis (preview rows + numeric/categorical stats + insights) is
# far too large to live in a signed-cookie session: browsers cap cookies at
# ~4 KB, so wide or text-heavy datasets silently lose their cookie and the
# dashboard renders empty. We therefore persist the heavy parts to a per-user
# JSON file on disk and keep only the small `dataset_info` in the session.
def _analysis_cache_path():
    uid = session.get("user_id", "anon")
    return os.path.join(CLEAN_FOLDER, f"analysis_{uid}.json")


def save_analysis_cache(result):
    try:
        with open(_analysis_cache_path(), "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False, default=str)
    except Exception as e:
        print("ANALYSIS CACHE SAVE ERROR:", e)


def load_analysis_cache():
    try:
        with open(_analysis_cache_path(), "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def clear_analysis_cache():
    try:
        os.remove(_analysis_cache_path())
    except Exception:
        pass


# --------------------------------------------------------------------------
# Dataset history (per-user) — REVISI 6
# --------------------------------------------------------------------------
# A small JSON ledger of every dataset a user has uploaded, so they can review
# past uploads and reload one without re-uploading. Persisted next to the
# analysis cache; only metadata + the original file path are stored.
def _human_size(num_bytes):
    try:
        n = float(num_bytes)
    except Exception:
        return "-"
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def _user_datasets_dir():
    """Per-user folder where uploaded datasets are physically kept."""
    uid = session.get("user_id", "anon")
    path = os.path.join(DATASETS_FOLDER, str(uid))
    os.makedirs(path, exist_ok=True)
    return path


def _dataset_to_entry(row):
    """Map a user_datasets DB row to the shape the frontend already expects.

    The existing dashboard/history UI reads: id, filename, uploaded, rows,
    columns, size_human and raw_path — so the database swap is transparent to
    every template and script that was already in the project.
    """
    return {
        "id": row.get("id"),
        "filename": row.get("filename"),
        "uploaded": row.get("uploaded_at"),
        "rows": int(row.get("rows") or 0),
        "columns": int(row.get("columns") or 0),
        "size_bytes": int(row.get("filesize") or 0),
        "size_human": _human_size(row.get("filesize") or 0),
        "raw_path": row.get("filepath"),
    }


def load_history():
    """Current user's dataset history, newest first (database-backed)."""
    uid = session.get("user_id")
    if not uid:
        return []
    return [_dataset_to_entry(r) for r in auth_db.list_datasets(uid)]


def record_history(filename, raw_path, df):
    """Persist the freshly uploaded dataset for this user.

    The file is copied into the user's own datasets folder and a row is written
    to the `user_datasets` table, so the history survives logout and is the same
    on any device the user signs in from. Older records for the same filename
    are pruned (keep the newest), and the ledger is capped per user.
    """
    from datetime import datetime
    uid = session.get("user_id")
    if not uid:
        return None

    try:
        size_bytes = os.path.getsize(raw_path) if raw_path and os.path.exists(raw_path) else 0
    except Exception:
        size_bytes = 0

    # Copy the raw file into the per-user datasets folder under a unique name.
    stamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
    safe_name = os.path.basename(filename) or "dataset"
    stored_path = os.path.join(_user_datasets_dir(), f"{stamp}_{safe_name}")
    try:
        shutil.copy2(raw_path, stored_path)
    except Exception as e:
        print("DATASET COPY ERROR:", e)
        stored_path = raw_path   # fall back to the raw path so reload still works

    uploaded = datetime.now().strftime("%d %b %Y, %H:%M")

    # De-duplicate: drop older records (and their files) with the same filename.
    for old in auth_db.list_datasets(uid):
        if old.get("filename") == filename:
            fp = auth_db.delete_dataset(uid, old.get("id"))
            if fp and fp != raw_path and os.path.exists(fp):
                try:
                    os.remove(fp)
                except Exception:
                    pass

    new_id = auth_db.add_dataset(
        uid, filename, stored_path, uploaded,
        rows=int(df.shape[0]), columns=int(df.shape[1]), filesize=int(size_bytes),
    )

    # Cap the ledger at 50 per user — remove the oldest beyond that.
    rows = auth_db.list_datasets(uid)
    for old in rows[50:]:
        fp = auth_db.delete_dataset(uid, old.get("id"))
        if fp and os.path.exists(fp):
            try:
                os.remove(fp)
            except Exception:
                pass

    return {
        "id": new_id,
        "filename": filename,
        "uploaded": uploaded,
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "size_bytes": int(size_bytes),
        "size_human": _human_size(size_bytes),
        "raw_path": stored_path,
    }


def _activate_dataset(entry):
    """Make a stored dataset the active one for the current session.

    Shared by the legacy /api/history/reload route and the new
    /api/load-dataset/<id> endpoint.
    """
    from datetime import datetime
    raw_path = entry.get("raw_path")
    if not raw_path or not os.path.exists(raw_path):
        return False, "Original file is no longer available."
    try:
        df = az.load_dataframe(raw_path)
    except Exception as e:
        return False, f"Could not read file: {e}"

    work_path = os.path.join(CLEAN_FOLDER, f"work_{session['user_id']}.csv")
    df.to_csv(work_path, index=False)
    _seed_workdf_cache(work_path, df)
    session["raw_file"] = raw_path
    session["work_file"] = work_path
    session["original_filename"] = entry.get("filename")
    session["dataset_info"] = {"filename": entry.get("filename"),
                               "uploaded": datetime.now().strftime("%d %b %Y, %H:%M")}
    refresh_analysis(df)
    return True, f"Reloaded {entry.get('filename')}."


# A dataset is only considered "loaded" for the current visitor if THIS session
# points to a working file that still exists on disk. Without this gate, the
# per-user disk cache (analysis_<uid>.json / work_<uid>.csv) left over from an
# earlier upload would resurface on the next login — making a dataset appear to
# be "already attached" even though the freshly logged-in user uploaded nothing.
def _session_dataset_active():
    wf = session.get("work_file")
    return bool(wf) and os.path.exists(wf)


# Convenience getters used across the routes (read from the disk cache, but only
# when the current session genuinely has a dataset loaded).
def get_dataset_info():
    if not _session_dataset_active():
        return {}
    return session.get("dataset_info") or load_analysis_cache().get("dataset_info") or {}


def get_numerical_stats():
    if not _session_dataset_active():
        return []
    return load_analysis_cache().get("numerical_stats", []) or []


def get_categorical_stats():
    if not _session_dataset_active():
        return []
    return load_analysis_cache().get("categorical_stats", []) or []


def get_preview_data():
    if not _session_dataset_active():
        return []
    return load_analysis_cache().get("preview_data", []) or []


def get_insights():
    if not _session_dataset_active():
        return []
    return load_analysis_cache().get("insights", []) or []


def get_insight_table():
    if not _session_dataset_active():
        return []
    cache = load_analysis_cache()
    table = cache.get("insight_table")
    if table:
        return table
    # Fallback for caches created before REVISI 1 — rebuild from stored stats.
    try:
        from backend.services.insight_generator import generate_insight_table
        import pandas as pd
        info = cache.get("dataset_info", {}) or {}
        num = cache.get("numerical_stats", []) or []
        cat = cache.get("categorical_stats", []) or []
        rows = []

        def _add(te, ti, v, r, ie, ii):
            rows.append({"type_en": te, "type_id": ti, "variable": str(v),
                         "result": str(r), "interp_en": ie, "interp_id": ii})

        _add("Dataset Size", "Ukuran Dataset", "All",
             f"{info.get('rows', 0)} × {info.get('columns', 0)}",
             f"The dataset contains {info.get('rows', 0)} rows and {info.get('columns', 0)} columns.",
             f"Dataset memiliki {info.get('rows', 0)} baris dan {info.get('columns', 0)} kolom.")
        miss = info.get("missing", 0)
        _add("Missing Value", "Nilai Hilang", "All", f"{miss} Missing",
             ("There are no missing values in the dataset." if miss == 0
              else f"The data has {miss} missing cells."),
             ("Tidak terdapat nilai hilang pada dataset." if miss == 0
              else f"Data memiliki nilai hilang sebesar {miss} sel."))
        dup = info.get("duplicates", 0)
        _add("Duplicate", "Duplikat", "All", f"{dup} Duplicates",
             ("No duplicate rows were detected." if dup == 0
              else f"There are {dup} duplicate rows that should be reviewed."),
             ("Tidak ditemukan baris duplikat." if dup == 0
              else f"Terdapat {dup} baris duplikat yang perlu diperhatikan."))
        if num:
            to = max(num, key=lambda x: x.get("outlier_count", 0))
            if to.get("outlier_count", 0) > 0:
                _add("Outlier", "Pencilan", to["column"], f"{to['outlier_count']} Outliers",
                     f"There are {to['outlier_count']} outliers in '{to['column']}' that need attention.",
                     f"Terdapat {to['outlier_count']} outlier pada '{to['column']}' yang perlu diperhatikan.")
            tm = max(num, key=lambda x: x.get("mean", 0))
            _add("Central Tendency", "Tendensi Sentral", tm["column"], f"Mean = {tm.get('mean')}",
                 f"Column '{tm['column']}' has the highest average value ({tm.get('mean')}).",
                 f"Kolom '{tm['column']}' memiliki nilai rata-rata tertinggi ({tm.get('mean')}).")
        if cat:
            hi = max(cat, key=lambda x: x.get("unique", 0))
            _add("Cardinality", "Kardinalitas", hi["column"], f"{hi.get('unique')} Unique",
                 f"Column '{hi['column']}' is the most diverse with {hi.get('unique')} unique categories.",
                 f"Kolom '{hi['column']}' paling beragam dengan {hi.get('unique')} kategori unik.")
        return rows
    except Exception:
        return []


def refresh_analysis(df):
    """Recompute analysis; keep only small metadata in the cookie session and
    persist the heavy parts (preview/stats/insights) to a per-user disk cache."""
    prev = session.get("dataset_info", {}) or {}
    filename = prev.get("filename", "dataset.csv")
    result = az.full_analysis(df, filename)
    info = result["dataset_info"]
    # carry over metadata that the recomputation doesn't know about
    if prev.get("uploaded"):
        info["uploaded"] = prev["uploaded"]
    result["dataset_info"] = info
    # Heavy payload -> disk (cookies can't hold it); only dataset_info -> cookie.
    save_analysis_cache(result)
    session["dataset_info"] = info
    return result


# --------------------------------------------------------------------------
# Public pages
# --------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


# --------------------------------------------------------------------------
# Authentication
# --------------------------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "")
        password = request.form.get("password", "")
        user = auth_db.verify_user(email, password)
        if user:
            session["user_id"] = user["id"]
            # Start every login with a clean slate — never inherit a dataset from
            # a previous session's lingering cookie or a stale per-user cache.
            for _k in ("work_file", "raw_file", "original_filename", "dataset_info"):
                session.pop(_k, None)
            clear_analysis_cache()
            return redirect("/dashboard?home=1")
        flash("Invalid email or password.", "error")
        return render_template("login.html", error="Invalid email or password.")
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email    = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm  = request.form.get("confirm_password", "")
        full_name = request.form.get("full_name", "").strip()
        is_xhr   = request.headers.get("X-Requested-With") == "XMLHttpRequest"

        def _err(msg):
            if is_xhr:
                return jsonify({"ok": False, "message": msg})
            return render_template("register.html", error=msg)

        # PERBAIKAN 11 — Gmail validation (backend)
        if not email.endswith("@gmail.com"):
            return _err("Email harus menggunakan @gmail.com")
        # PERBAIKAN 12 — Confirm password (backend)
        if password != confirm:
            return _err("Password dan Konfirmasi Password tidak sama")

        ok, msg = auth_db.create_user(full_name, email, password)
        if ok:
            if is_xhr:
                return jsonify({"ok": True, "message": msg})
            return render_template("login.html", success=msg)
        return _err(msg)
    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# --------------------------------------------------------------------------
# PERBAIKAN 14 — Forgot Password routes
# --------------------------------------------------------------------------
@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    return render_template("forgot_password.html")


@app.route("/forgot-password/reset", methods=["POST"])
def forgot_password_reset():
    """Reset password given email + new_password (token validated client-side)."""
    import json as _json
    try:
        data = request.get_json(force=True) or {}
        email = data.get("email", "").strip().lower()
        new_password = data.get("new_password", "").strip()
        if not email or not new_password:
            return jsonify({"ok": False, "message": "Data tidak lengkap."})
        user = auth_db.get_user_by_email(email)
        if not user:
            return jsonify({"ok": False, "message": "Email tidak terdaftar."})
        if len(new_password) < 8:
            return jsonify({"ok": False, "message": "Password minimal 8 karakter."})
        auth_db.update_password(user["id"], new_password)
        return jsonify({"ok": True, "message": "Password berhasil direset."})
    except Exception as e:
        return jsonify({"ok": False, "message": str(e)})


# --------------------------------------------------------------------------
# Dashboard (SPA)
# --------------------------------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    quality, missing_overview = dashboard_extras()
    return render_template(
        "dashboard.html",
        dataset_info=get_dataset_info(),
        preview_data=get_preview_data(),
        insights=get_insights(),
        insight_table=get_insight_table(),
        numerical_stats=get_numerical_stats(),
        categorical_stats=get_categorical_stats(),
        quality=quality,
        missing_overview=missing_overview,
        top_highlights=compute_top_highlights(),
    )


# --------------------------------------------------------------------------
# Upload
# --------------------------------------------------------------------------
@app.route("/upload")
@login_required
def upload():
    return render_template("upload.html")


@app.route("/upload_dataset", methods=["POST"])
@login_required
def upload_dataset():
    # When called via fetch/XHR we return a tiny JSON instead of a full-page
    # redirect. Following the redirect over XHR would download AND server-render
    # the entire dashboard once, then the browser navigation renders it again —
    # doubling the work and the perceived wait. JSON keeps the upload path lean.
    wants_json = (request.headers.get("X-Requested-With") == "XMLHttpRequest")

    file = request.files.get("dataset")
    if not file or file.filename == "":
        if wants_json:
            return jsonify({"ok": False, "message": "No file selected."}), 400
        return redirect("/upload")

    filename = file.filename
    raw_path = os.path.join(RAW_FOLDER, filename)
    file.save(raw_path)

    try:
        df = az.load_dataframe(raw_path)
    except Exception as e:
        print("UPLOAD ERROR:", e)
        if wants_json:
            return jsonify({"ok": False, "message": "Could not read the file."}), 400
        return redirect("/upload")

    # Create a working (cleaned) copy that all later operations edit.
    work_name = f"work_{session['user_id']}.csv"
    work_path = os.path.join(CLEAN_FOLDER, work_name)
    df.to_csv(work_path, index=False)
    _seed_workdf_cache(work_path, df)   # next dashboard load reads from memory

    session["raw_file"] = raw_path
    session["work_file"] = work_path
    session["original_filename"] = filename
    from datetime import datetime
    session["dataset_info"] = {"filename": filename,
                               "uploaded": datetime.now().strftime("%d %b %Y, %H:%M")}
    refresh_analysis(df)
    record_history(filename, raw_path, df)   # REVISI 6 — dataset history ledger
    if wants_json:
        return jsonify({"ok": True, "redirect": "/dashboard?uploaded=1"})
    return redirect("/dashboard?uploaded=1")


# --------------------------------------------------------------------------
# Full dataset viewer — legacy route now folded into the dashboard modal.
# Kept as a redirect so old links never leave the single-page dashboard.
# --------------------------------------------------------------------------
@app.route("/dataset")
@login_required
def dataset():
    return redirect("/dashboard")


# --------------------------------------------------------------------------
# Data cleaning API
# --------------------------------------------------------------------------
@app.route("/api/clean", methods=["POST"])
@login_required
def api_clean():
    df = load_working_df()
    if df is None:
        return jsonify({"ok": False, "message": "No dataset loaded."}), 400

    payload = request.get_json(silent=True) or {}
    op = payload.get("operation")
    columns = payload.get("columns") or None      # optional column subset
    method = payload.get("method")                 # mean/median/mode for fills

    try:
        if op == "fill_missing":
            # REVISI 49 — fill_missing() now iterates internally to full
            # convergence, so a single call always clears every targeted
            # missing cell (including edge-case columns) in one click.
            df, msg = cs.fill_missing(df, columns, method or "mean")
        elif op == "remove_outliers":
            # interactive panel may request IQR, Z-Score, or both (Smart
            # Cleaning toggle). All three now run to convergence internally.
            om = (payload.get("outlier_method") or "iqr").lower()
            if om == "zscore":
                df, msg = cs.remove_outliers_zscore(
                    df, columns, float(payload.get("threshold", 3) or 3))
            elif om == "all":
                df, msg = cs.remove_outliers_all_methods(
                    df, columns, float(payload.get("threshold", 3) or 3))
            else:
                df, msg = cs.remove_outliers_iqr(df, columns)
        elif op == "drop_missing":
            df, msg = cs.drop_missing(df, columns)
        elif op in cs.OPERATIONS:
            df, msg = cs.OPERATIONS[op](df)
        elif op == "convert_dtype":
            df, msg = cs.convert_dtype(df, payload.get("column"),
                                       payload.get("target_type"))
        else:
            return jsonify({"ok": False, "message": "Unknown operation."}), 400
    except Exception as e:
        return jsonify({"ok": False, "message": f"Error: {e}"}), 500

    df.to_csv(session["work_file"], index=False)
    _seed_workdf_cache(session["work_file"], df)
    result = refresh_analysis(df)
    # REVISI 32 — sertakan skor kualitas terbaru agar dashboard & panel statistik
    # dapat diperbarui seketika tanpa reload halaman.
    try:
        quality, _ = dashboard_extras()
    except Exception:
        quality = None
    return jsonify({"ok": True, "message": msg,
                    "dataset_info": result["dataset_info"],
                    "quality": quality})


# --------------------------------------------------------------------------
# REVISI 49 — SMART CLEAN: one-click full pipeline (server-side)
# Runs dtype fixing -> duplicate removal -> missing value handling ->
# outlier removal (IQR + Z-Score), each stage looping internally until the
# dataset converges, then re-validates the whole sequence again in case a
# later stage's side effects reopened an earlier one. Everything happens in
# ONE request/response so the frontend genuinely only needs a single click.
# --------------------------------------------------------------------------
@app.route("/api/clean/smart", methods=["POST"])
@login_required
def api_clean_smart():
    df = load_working_df()
    if df is None:
        return jsonify({"ok": False, "message": "No dataset loaded."}), 400

    try:
        df, summary, steps = cs.smart_clean(df)
    except Exception as e:
        return jsonify({"ok": False, "message": f"Error: {e}"}), 500

    df.to_csv(session["work_file"], index=False)
    _seed_workdf_cache(session["work_file"], df)
    result = refresh_analysis(df)
    try:
        quality, _ = dashboard_extras()
    except Exception:
        quality = None

    return jsonify({
        "ok": True,
        "message": summary,
        "steps": steps,
        "dataset_info": result["dataset_info"],
        "numerical_stats": result.get("numerical_stats", []),
        "categorical_stats": result.get("categorical_stats", []),
        "preview_data": result.get("preview_data", []),
        "insights": result.get("insights", []),
        "insight_table": result.get("insight_table", []),
        "quality": quality,
    })


# --------------------------------------------------------------------------
# Data cleaning DETAIL endpoints — REVISI 2 (interactive cleaning panels)
# Each returns the breakdown behind a KPI card so the user can inspect the
# problem, choose a method and clean directly from the dashboard.
# --------------------------------------------------------------------------
def _records(frame, limit=20):
    """JSON-safe preview records (NaN -> '')."""
    sub = frame.head(limit)
    return {
        "columns": [str(c) for c in frame.columns.tolist()],
        "rows": sub.fillna("").astype(object).values.tolist(),
        "shown": int(len(sub)),
    }


@app.route("/api/clean/missing_detail")
@login_required
def api_missing_detail():
    df = load_working_df()
    if df is None:
        return jsonify({"total": 0, "columns": []})
    miss = df.isnull().sum()
    total_rows = max(1, len(df))
    cols = []
    for c in df.columns:
        m = int(miss[c])
        if m > 0:
            is_num = pd.api.types.is_numeric_dtype(df[c])
            cols.append({
                "column": str(c),
                "missing": m,
                "pct": round(m / total_rows * 100, 2),
                "dtype": "numeric" if is_num else "categorical",
                "methods": (["mean", "median", "mode"] if is_num else ["mode"]),
            })
    cols.sort(key=lambda x: x["missing"], reverse=True)
    # REVISI 12 — preview of rows that actually contain missing values, so the
    # user can see the affected records (frontend highlights the empty cells).
    miss_cols = [c["column"] for c in cols]
    miss_rows = df[df[miss_cols].isnull().any(axis=1)] if miss_cols else df.iloc[0:0]
    return jsonify({"total": int(miss.sum()), "before": int(miss.sum()), "after": 0,
                    "columns": cols, "rows_total": int(len(df)),
                    "missing_columns": miss_cols,
                    "preview": _records(miss_rows, 20)})


@app.route("/api/clean/duplicates_detail")
@login_required
def api_duplicates_detail():
    df = load_working_df()
    if df is None:
        return jsonify({"total": 0, "preview": {"columns": [], "rows": [], "shown": 0}})
    dup_mask = df.duplicated(keep=False)
    dups = df[dup_mask]
    n_dup = int(df.duplicated().sum())
    return jsonify({
        "total": n_dup,
        "before": n_dup,           # REVISI 12 — before/after
        "after": 0,
        "rows_total": int(len(df)),
        "rows_after": int(len(df) - n_dup),
        "groups": int(dups.drop_duplicates().shape[0]) if not dups.empty else 0,
        "preview": _records(dups, 20),
    })


@app.route("/api/clean/outliers_detail")
@login_required
def api_outliers_detail():
    df = load_working_df()
    if df is None:
        return jsonify({"total": 0, "columns": [], "preview": {"columns": [], "rows": [], "shown": 0}})
    num = df.select_dtypes(include=["number"])
    total_rows = max(1, len(df))
    cols, outlier_idx = [], set()
    for c in num.columns:
        s = num[c].dropna()
        if s.empty:
            continue
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        mask = (num[c] < lo) | (num[c] > hi)
        n_iqr = int(mask.sum())
        mean, std = s.mean(), s.std()
        n_z = int(((s - mean).abs() / std > 3).sum()) if std and std > 0 else 0
        if n_iqr > 0 or n_z > 0:
            cols.append({
                "column": str(c),
                "iqr_count": n_iqr,
                "zscore_count": n_z,
                "pct": round(n_iqr / total_rows * 100, 2),
                "lower": round(float(lo), 4), "upper": round(float(hi), 4),
            })
            outlier_idx.update(df.index[mask.fillna(False)].tolist())
    cols.sort(key=lambda x: x["iqr_count"], reverse=True)
    preview = _records(df.loc[sorted(outlier_idx)], 20) if outlier_idx else \
        {"columns": [str(c) for c in df.columns], "rows": [], "shown": 0}
    total = sum(c["iqr_count"] for c in cols)
    # REVISI 12 — bounds map lets the frontend highlight the exact outlier cells
    bounds = {c["column"]: {"lower": c["lower"], "upper": c["upper"]} for c in cols}
    return jsonify({"total": int(total), "before": int(total), "after": 0,
                    "columns": cols, "preview": preview, "bounds": bounds})


@app.route("/api/clean/preview", methods=["POST"])
@login_required
def api_clean_preview():
    """Before/after preview for a missing-value fill on selected columns."""
    df = load_working_df()
    if df is None:
        return jsonify({"ok": False, "message": "No dataset loaded."}), 400
    payload = request.get_json(silent=True) or {}
    columns = payload.get("columns") or []
    method = (payload.get("method") or "mean").lower()
    rows = []
    for c in columns:
        if c not in df.columns:
            continue
        is_num = pd.api.types.is_numeric_dtype(df[c])
        if method == "mean" and is_num:
            fill = round(float(df[c].mean()), 4)
        elif method == "median" and is_num:
            fill = round(float(df[c].median()), 4)
        else:  # mode
            m = df[c].mode()
            fill = ("" if m.empty else m.iloc[0])
            if is_num and m.empty is False:
                try:
                    fill = round(float(fill), 4)
                except Exception:
                    pass
        rows.append({
            "column": str(c),
            "missing_before": int(df[c].isnull().sum()),
            "fill_value": str(fill),
            "missing_after": 0,
        })
    return jsonify({"ok": True, "method": method, "preview": rows})


# --------------------------------------------------------------------------
# Dataset history API — REVISI 6
# --------------------------------------------------------------------------
@app.route("/api/history")
@login_required
def api_history():
    return jsonify({"items": load_history()})


@app.route("/api/history/reload", methods=["POST"])
@login_required
def api_history_reload():
    payload = request.get_json(silent=True) or {}
    hid = payload.get("id")
    entry = next((it for it in load_history() if str(it.get("id")) == str(hid)), None)
    if not entry:
        return jsonify({"ok": False, "message": "History entry not found."}), 404
    ok, msg = _activate_dataset(entry)
    if not ok:
        return jsonify({"ok": False, "message": msg}), 404
    return jsonify({"ok": True, "message": msg, "redirect": "/dashboard"})


@app.route("/api/history/delete", methods=["POST"])
@login_required
def api_history_delete():
    payload = request.get_json(silent=True) or {}
    hid = payload.get("id")
    fp = auth_db.delete_dataset(session["user_id"], hid)
    if fp and os.path.exists(fp):
        try:
            os.remove(fp)
        except Exception:
            pass
    return jsonify({"ok": True, "items": load_history()})


# --------------------------------------------------------------------------
# PERBAIKAN 2 — explicit per-account dataset endpoints
# --------------------------------------------------------------------------
@app.route("/api/dataset-history")
@login_required
def api_dataset_history():
    """List every dataset that belongs to the logged-in user."""
    return jsonify({"items": load_history()})


@app.route("/api/load-dataset/<int:dataset_id>", methods=["POST"])
@login_required
def api_load_dataset(dataset_id):
    """Load one of the user's stored datasets as the active dataset."""
    row = auth_db.get_dataset(session["user_id"], dataset_id)
    if not row:
        return jsonify({"ok": False, "message": "Dataset not found."}), 404
    ok, msg = _activate_dataset(_dataset_to_entry(row))
    if not ok:
        return jsonify({"ok": False, "message": msg}), 404
    return jsonify({"ok": True, "message": msg, "redirect": "/dashboard"})


@app.route("/api/dataset/<int:dataset_id>", methods=["DELETE"])
@login_required
def api_delete_dataset(dataset_id):
    """Delete a dataset from the user's history and remove its physical file."""
    fp = auth_db.delete_dataset(session["user_id"], dataset_id)
    if fp is None:
        return jsonify({"ok": False, "message": "Dataset not found."}), 404
    if fp and os.path.exists(fp):
        try:
            os.remove(fp)
        except Exception:
            pass
    return jsonify({"ok": True, "items": load_history()})


# --------------------------------------------------------------------------
# Chart data API — REAL data (replaces random-simulated charts)
# --------------------------------------------------------------------------
@app.route("/api/columns")
@login_required
def api_columns():
    df = load_working_df()
    if df is None:
        return jsonify({"numeric": [], "categorical": [], "datetime": []})

    # REVISI 48 — Smart Variable Filtering: identity / technical key columns
    # (ID, Customer ID, Serial Number, Primary Key, …) carry no analytical
    # value, so they are hidden from every chart / insight selector while still
    # remaining available in Data Preview & Dataset Information elsewhere.
    from backend.services.report_content import classify_columns
    cls = classify_columns(df)
    identifiers = set(cls["identifiers"])

    num_cols = [c for c in df.select_dtypes(include=["number"]).columns.tolist()
                if c not in identifiers]
    cat_cols = [c for c in df.select_dtypes(exclude=["number", "datetime"]).columns.tolist()
                if c not in identifiers]
    n_rows = max(1, len(df))

    def cat_rank(c):
        nun = df[c].nunique(dropna=True)
        # meaningful categoricals (2..30 distinct, not an identifier) rank first
        meaningful = 0 if (2 <= nun <= 30 and nun / n_rows < 0.5) else 1
        return (meaningful, nun)

    cat_cols = sorted(cat_cols, key=cat_rank)
    return jsonify({
        "numeric": num_cols,
        "categorical": cat_cols,
        "datetime": az.detect_datetime_columns(df),
    })


@app.route("/api/chart/univariate")
@login_required
def api_univariate():
    df = load_working_df()
    col = request.args.get("col")
    if df is None:
        return jsonify({"values": []})
    return jsonify({"values": az.numeric_column_values(df, col), "column": col})


@app.route("/api/chart/bivariate")
@login_required
def api_bivariate():
    df = load_working_df()
    x, y = request.args.get("x"), request.args.get("y")
    if df is None:
        return jsonify({"x": [], "y": []})
    xs, ys = az.scatter_values(df, x, y)
    return jsonify({"x": xs, "y": ys, "xcol": x, "ycol": y})


@app.route("/api/chart/correlation")
@login_required
def api_correlation():
    df = load_working_df()
    if df is None:
        return jsonify({"labels": [], "matrix": []})
    labels, matrix = az.correlation_matrix(df)
    return jsonify({"labels": labels, "matrix": matrix})


@app.route("/api/chart/pairplot")
@login_required
def api_pairplot():
    df = load_working_df()
    if df is None:
        return jsonify({"data": {}})
    return jsonify({"data": az.pairplot_data(df)})


@app.route("/api/chart/categorical")
@login_required
def api_categorical():
    df = load_working_df()
    col = request.args.get("col")
    if df is None:
        return jsonify({"labels": [], "values": []})
    labels, values = az.categorical_distribution(df, col)
    return jsonify({"labels": labels, "values": values})


@app.route("/api/chart/timeseries")
@login_required
def api_timeseries():
    df = load_working_df()
    date_col = request.args.get("date")
    value_col = request.args.get("value")
    if df is None:
        return jsonify({"dates": [], "values": [], "rolling": []})
    if not date_col:
        dts = az.detect_datetime_columns(df)
        date_col = dts[0] if dts else None
    if not value_col:
        nums = df.select_dtypes(include=["number"]).columns.tolist()
        value_col = nums[0] if nums else None
    dates, vals, roll = az.time_series_data(df, date_col, value_col)
    return jsonify({"dates": dates, "values": vals, "rolling": roll,
                    "date_col": date_col, "value_col": value_col})


# ---- Extra chart endpoints (expanded EDA visualizations) ----
@app.route("/api/chart/qq")
@login_required
def api_qq():
    df = load_working_df()
    if df is None:
        return jsonify({"theoretical": [], "sample": []})
    return jsonify(az.qq_data(df, request.args.get("col")))


@app.route("/api/chart/pareto")
@login_required
def api_pareto():
    df = load_working_df()
    if df is None:
        return jsonify({"labels": [], "counts": [], "cumulative": []})
    return jsonify(az.pareto_data(df, request.args.get("col")))


@app.route("/api/chart/cat_num")
@login_required
def api_cat_num():
    df = load_working_df()
    if df is None:
        return jsonify({"groups": [], "means": []})
    return jsonify(az.cat_num_groups(df, request.args.get("cat"),
                                     request.args.get("num")))


@app.route("/api/chart/crosstab")
@login_required
def api_crosstab():
    df = load_working_df()
    if df is None:
        return jsonify({"rows": [], "cols": [], "matrix": []})
    return jsonify(az.crosstab_data(df, request.args.get("a"),
                                    request.args.get("b")))


@app.route("/api/chart/pca")
@login_required
def api_pca():
    df = load_working_df()
    if df is None:
        return jsonify({"x": [], "y": [], "clusters": [], "explained": []})
    return jsonify(az.pca_data(df))


@app.route("/api/chart/parallel")
@login_required
def api_parallel():
    df = load_working_df()
    if df is None:
        return jsonify({"dimensions": [], "color": []})
    return jsonify(az.parallel_data(df))


@app.route("/api/chart/bubble")
@login_required
def api_bubble():
    df = load_working_df()
    if df is None:
        return jsonify({"x": [], "y": [], "size": [], "color": []})
    return jsonify(az.bubble_data(df, request.args.get("x"), request.args.get("y"),
                                  request.args.get("size"), request.args.get("color")))


@app.route("/api/chart/seasonal")
@login_required
def api_seasonal():
    df = load_working_df()
    if df is None:
        return jsonify({"month_labels": [], "month_values": []})
    date_col = request.args.get("date")
    value_col = request.args.get("value")
    if not date_col:
        dts = az.detect_datetime_columns(df)
        date_col = dts[0] if dts else None
    if not value_col:
        nums = df.select_dtypes(include=["number"]).columns.tolist()
        value_col = nums[0] if nums else None
    return jsonify(az.seasonal_data(df, date_col, value_col))


# --------------------------------------------------------------------------
# Full dataset (JSON) — powers the in-dashboard "View Full Dataset" modal.
# Returns rows WITHOUT leaving the dashboard page (no redirect).
# --------------------------------------------------------------------------
@app.route("/api/full_dataset")
@login_required
def api_full_dataset():
    df = load_working_df()
    info = session.get("dataset_info") or {}
    if df is None:
        return jsonify({"columns": [], "rows": [], "total": 0, "shown": 0})
    cap = 5000  # keep the client-side table responsive
    sub = df.head(cap)
    return jsonify({
        "columns": [str(c) for c in df.columns.tolist()],
        "rows": sub.fillna("").astype(object).values.tolist(),
        "total": int(len(df)),
        "shown": int(len(sub)),
        "filename": info.get("filename", "dataset"),
    })


# --------------------------------------------------------------------------
# Overview visualization API — automatic charts (no column selection needed)
# --------------------------------------------------------------------------
@app.route("/api/overview/missing")
@login_required
def api_overview_missing():
    df = load_working_df()
    if df is None:
        return jsonify({"columns": [], "missing": [], "pct": []})
    return jsonify(az.missing_overview(df))


@app.route("/api/overview/outliers")
@login_required
def api_overview_outliers():
    df = load_working_df()
    if df is None:
        return jsonify({"columns": [], "counts": [], "pct": []})
    return jsonify(az.outlier_overview(df))


@app.route("/api/overview/numeric")
@login_required
def api_overview_numeric():
    df = load_working_df()
    if df is None:
        return jsonify({"series": [], "total_numeric": 0})
    return jsonify(az.all_numeric_values(df))


@app.route("/api/overview/categorical")
@login_required
def api_overview_categorical():
    df = load_working_df()
    if df is None:
        return jsonify({"series": [], "total_categorical": 0})
    return jsonify(az.all_categorical_distributions(df))


@app.route("/api/overview/distribution")
@login_required
def api_overview_distribution():
    df = load_working_df()
    if df is None:
        return jsonify({"series": []})
    return jsonify(az.distribution_summary(df))


# --------------------------------------------------------------------------
# Downloads
# --------------------------------------------------------------------------
@app.route("/download/<kind>")
@login_required
def download(kind):
    df = load_working_df()
    info = session.get("dataset_info")
    if df is None or not info:
        return redirect("/dashboard")
    base = os.path.splitext(info.get("filename", "dataset"))[0]

    if kind == "original":
        raw = session.get("raw_file")
        if raw and os.path.exists(raw):
            return send_file(raw, as_attachment=True,
                             download_name=info["filename"])
        return redirect("/dashboard")

    if kind == "cleaned":
        out = er.export_csv(df, os.path.join(EXPORT_FOLDER, f"{base}_cleaned.csv"))
        return send_file(out, as_attachment=True,
                         download_name=f"{base}_cleaned.csv")

    if kind == "excel":
        out = er.export_excel(
            df, os.path.join(EXPORT_FOLDER, f"{base}_cleaned.xlsx"),
            numerical_stats=get_numerical_stats(),
            categorical_stats=get_categorical_stats())
        return send_file(out, as_attachment=True,
                         download_name=f"{base}_cleaned.xlsx")

    if kind == "json":
        out = er.export_json(df, os.path.join(EXPORT_FOLDER, f"{base}_cleaned.json"))
        return send_file(out, as_attachment=True,
                         download_name=f"{base}_cleaned.json")

    if kind == "html":
        analysis = {
            "dataset_info": get_dataset_info(),
            "numerical_stats": get_numerical_stats(),
            "categorical_stats": get_categorical_stats(),
            "insights": get_insights(),
        }
        out = os.path.join(EXPORT_FOLDER, "dashboard_report.html")
        user = current_user()
        author = user["full_name"] if user else "Auto EDA Insight"
        er.generate_html_dashboard(df, analysis, out, author=author)
        return send_file(out, as_attachment=True,
                         download_name="dashboard_report.html")

    return redirect("/dashboard")


# --------------------------------------------------------------------------
# REVISI 15 — Export menyesuaikan format asli (CSV / XLSX / TXT)
# --------------------------------------------------------------------------
@app.route("/download/format/<fmt>")
@login_required
def download_format(fmt):
    df = load_working_df()
    info = session.get("dataset_info")
    if df is None or not info:
        return redirect("/dashboard")
    base = os.path.splitext(info.get("filename", "dataset"))[0]
    fmt = (fmt or "csv").lower()

    if fmt == "csv":
        out = os.path.join(EXPORT_FOLDER, f"{base}_cleaned.csv")
        df.to_csv(out, index=False)
        return send_file(out, as_attachment=True, download_name=f"{base}_cleaned.csv")
    if fmt in ("xlsx", "excel"):
        out = er.export_excel(
            df, os.path.join(EXPORT_FOLDER, f"{base}_cleaned.xlsx"),
            numerical_stats=get_numerical_stats(),
            categorical_stats=get_categorical_stats())
        return send_file(out, as_attachment=True, download_name=f"{base}_cleaned.xlsx")
    if fmt == "txt":
        out = os.path.join(EXPORT_FOLDER, f"{base}_cleaned.txt")
        # tab-separated text keeps the original "txt" feel and re-imports cleanly
        df.to_csv(out, index=False, sep="\t")
        return send_file(out, as_attachment=True, download_name=f"{base}_cleaned.txt")
    if fmt == "json":
        out = er.export_json(df, os.path.join(EXPORT_FOLDER, f"{base}_cleaned.json"))
        return send_file(out, as_attachment=True, download_name=f"{base}_cleaned.json")
    return redirect("/dashboard")


# --------------------------------------------------------------------------
# REVISI 14 — Download visualization (multi-select + PNG/JPG/SVG/PDF)
# --------------------------------------------------------------------------
# REVISI 35 — which visualizations are actually available for this dataset.
# The Download Visualization picker calls this and only renders options that
# can really be produced, so unavailable charts are hidden automatically.
# --------------------------------------------------------------------------
@app.route("/api/viz/available")
@login_required
def api_viz_available():
    df = load_working_df()
    if df is None:
        return jsonify({"ok": False, "available": []})
    num = df.select_dtypes(include=["number"])
    cat = df.select_dtypes(exclude=["number", "datetime"])
    n_num = int(num.shape[1])
    n_cat = int(cat.shape[1])
    has_dt = bool(az.detect_datetime_columns(df))
    has_missing = bool(df.isnull().sum().sum() > 0)

    rules = {
        "histogram": n_num >= 1,
        "boxplot": n_num >= 1,
        "kde": n_num >= 1,
        "violin": n_num >= 1,
        "qq": n_num >= 1,
        "distribution": n_num >= 1,
        "countplot": n_cat >= 1,
        "pie": n_cat >= 1,
        "pareto": n_cat >= 1,
        "scatter": n_num >= 2,
        "correlation": n_num >= 2,
        "heatmap": n_num >= 2,
        "timeseries": has_dt and n_num >= 1,
        "trend": n_num >= 1,
        "category_distribution": n_cat >= 1,
        "missing": has_missing,
    }
    available = [k for k, ok in rules.items() if ok]
    return jsonify({"ok": True, "available": available})


# --------------------------------------------------------------------------
# Renders the chosen charts server-side with matplotlib so PDF (and a single
# multi-chart PDF/zip) work without any extra browser libraries.
# --------------------------------------------------------------------------
@app.route("/api/viz/export", methods=["POST"])
@login_required
def api_viz_export():
    import io
    import zipfile
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    df = load_working_df()
    info = session.get("dataset_info") or {}
    if df is None:
        return jsonify({"ok": False, "message": "No dataset loaded."}), 400

    payload = request.get_json(silent=True) or {}
    charts = payload.get("charts") or []
    fmt = (payload.get("format") or "png").lower()
    if fmt == "jpg":
        fmt = "jpeg"
    if not charts:
        return jsonify({"ok": False, "message": "No visualization selected."}), 400

    num = df.select_dtypes(include=["number"])
    cat = df.select_dtypes(exclude=["number", "datetime"])
    base = os.path.splitext(info.get("filename", "dataset"))[0]

    # REVISI 35 — first datetime column (if any) shared by time-based charts
    _dt_cols = az.detect_datetime_columns(df)

    def _fig(kind):
        """Build one matplotlib figure for a chart kind, or None if N/A."""
        fig, ax = plt.subplots(figsize=(7.5, 5))
        try:
            if kind == "histogram" and num.shape[1]:
                ax.hist(num.iloc[:, 0].dropna(), bins=20, color="#3b82f6", edgecolor="white")
                ax.set_title(f"Histogram — {num.columns[0]}")
            elif kind == "boxplot" and num.shape[1]:
                cols = num.columns[:6]
                ax.boxplot([num[c].dropna() for c in cols], labels=list(cols))
                ax.set_title("Boxplot")
                plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
            # ---- REVISI 35 — additional visualizations ----
            elif kind == "kde" and num.shape[1]:
                from scipy.stats import gaussian_kde
                s = num.iloc[:, 0].dropna()
                if len(s) < 2 or s.nunique() < 2:
                    plt.close(fig); return None
                kde = gaussian_kde(s)
                xs = np.linspace(s.min(), s.max(), 200)
                ax.plot(xs, kde(xs), color="#22c55e", linewidth=2)
                ax.fill_between(xs, kde(xs), color="#22c55e", alpha=0.25)
                ax.set_title(f"KDE Plot — {num.columns[0]}")
            elif kind == "violin" and num.shape[1]:
                cols = num.columns[:6]
                data = [num[c].dropna() for c in cols]
                parts = ax.violinplot(data, showmeans=True, showmedians=True)
                for pc in parts["bodies"]:
                    pc.set_facecolor("#3b82f6"); pc.set_alpha(0.5)
                ax.set_xticks(range(1, len(cols) + 1))
                ax.set_xticklabels(list(cols), rotation=30, ha="right")
                ax.set_title("Violin Plot")
            elif kind == "qq" and num.shape[1]:
                from scipy import stats as _st
                s = num.iloc[:, 0].dropna()
                if len(s) < 3:
                    plt.close(fig); return None
                _st.probplot(s, dist="norm", plot=ax)
                ax.set_title(f"QQ Plot — {num.columns[0]}")
            elif kind == "distribution" and num.shape[1]:
                from scipy.stats import gaussian_kde
                s = num.iloc[:, 0].dropna()
                if len(s) < 2 or s.nunique() < 2:
                    plt.close(fig); return None
                ax.hist(s, bins=20, density=True, color="#3b82f6",
                        edgecolor="white", alpha=0.7)
                try:
                    kde = gaussian_kde(s)
                    xs = np.linspace(s.min(), s.max(), 200)
                    ax.plot(xs, kde(xs), color="#ef4444", linewidth=2)
                except Exception:
                    pass
                ax.set_title(f"Distribution Plot — {num.columns[0]}")
            elif kind == "countplot" and cat.shape[1]:
                vc = cat.iloc[:, 0].value_counts().head(12)
                ax.bar([str(x) for x in vc.index], vc.values, color="#06b6d4")
                ax.set_title(f"Count Plot — {cat.columns[0]}")
                plt.setp(ax.get_xticklabels(), rotation=35, ha="right", fontsize=8)
            elif kind == "pareto" and cat.shape[1]:
                vc = cat.iloc[:, 0].value_counts().head(12)
                if vc.empty:
                    plt.close(fig); return None
                cum = (vc.cumsum() / vc.sum() * 100)
                ax.bar([str(x) for x in vc.index], vc.values, color="#3b82f6")
                ax2 = ax.twinx()
                ax2.plot([str(x) for x in vc.index], cum.values,
                         color="#f59e0b", marker="o", linewidth=2)
                ax2.set_ylim(0, 105); ax2.set_ylabel("Cumulative %")
                ax.set_title(f"Pareto Chart — {cat.columns[0]}")
                plt.setp(ax.get_xticklabels(), rotation=35, ha="right", fontsize=8)
            elif kind == "category_distribution" and cat.shape[1]:
                vc = cat.iloc[:, 0].value_counts().head(12)
                ax.barh([str(x) for x in vc.index][::-1], vc.values[::-1],
                        color="#8b5cf6")
                ax.set_title(f"Category Distribution — {cat.columns[0]}")
            elif kind == "trend" and num.shape[1]:
                col = num.columns[0]
                if _dt_cols:
                    s = df[[_dt_cols[0], col]].dropna().copy()
                    s[_dt_cols[0]] = pd.to_datetime(s[_dt_cols[0]], errors="coerce")
                    s = s.dropna().sort_values(_dt_cols[0])
                    x = s[_dt_cols[0]]; y = s[col]
                    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
                else:
                    y = num[col].dropna().reset_index(drop=True)
                    x = range(len(y))
                if len(y) < 2:
                    plt.close(fig); return None
                ax.plot(x, y, color="#3b82f6", alpha=0.5, label="Value")
                try:
                    roll = pd.Series(list(y)).rolling(
                        max(2, len(y) // 10)).mean()
                    ax.plot(x, roll, color="#ef4444", linewidth=2,
                            label="Trend (moving avg)")
                    ax.legend()
                except Exception:
                    pass
                ax.set_title(f"Trend Analysis — {col}")
            elif kind == "missing":
                miss = df.isnull().sum()
                miss = miss[miss > 0].sort_values(ascending=False)
                if miss.empty:
                    plt.close(fig); return None
                ax.barh([str(c) for c in miss.index][::-1],
                        miss.values[::-1], color="#ef4444")
                ax.set_title("Missing Value Visualization")
                ax.set_xlabel("Missing cells")
            elif kind == "heatmap" and num.shape[1] > 1:
                corr = num.corr()
                im = ax.imshow(corr.values, cmap="RdBu", vmin=-1, vmax=1)
                ax.set_xticks(range(len(corr.columns)))
                ax.set_yticks(range(len(corr.columns)))
                ax.set_xticklabels(corr.columns, rotation=45, ha="right", fontsize=8)
                ax.set_yticklabels(corr.columns, fontsize=8)
                fig.colorbar(im, ax=ax, shrink=0.8)
                ax.set_title("Correlation Heatmap")
            elif kind == "correlation" and num.shape[1] > 1:
                corr = num.corr()
                im = ax.imshow(corr.values, cmap="viridis")
                ax.set_xticks(range(len(corr.columns)))
                ax.set_yticks(range(len(corr.columns)))
                ax.set_xticklabels(corr.columns, rotation=45, ha="right", fontsize=8)
                ax.set_yticklabels(corr.columns, fontsize=8)
                for i in range(len(corr)):
                    for j in range(len(corr)):
                        ax.text(j, i, f"{corr.values[i, j]:.2f}", ha="center",
                                va="center", color="white", fontsize=7)
                fig.colorbar(im, ax=ax, shrink=0.8)
                ax.set_title("Correlation Matrix")
            elif kind == "pie" and cat.shape[1]:
                vc = cat.iloc[:, 0].value_counts().head(8)
                ax.pie(vc.values, labels=[str(x) for x in vc.index], autopct="%1.1f%%")
                ax.set_title(f"Pie Chart — {cat.columns[0]}")
            elif kind == "scatter" and num.shape[1] > 1:
                ax.scatter(num.iloc[:, 0], num.iloc[:, 1], alpha=0.5, color="#06b6d4")
                ax.set_xlabel(num.columns[0]); ax.set_ylabel(num.columns[1])
                ax.set_title("Scatter Plot")
            elif kind == "timeseries":
                dts = az.detect_datetime_columns(df)
                if dts and num.shape[1]:
                    s = df[[dts[0], num.columns[0]]].dropna()
                    s = s.sort_values(dts[0])
                    ax.plot(pd.to_datetime(s[dts[0]], errors="coerce"), s[num.columns[0]],
                            color="#8b5cf6")
                    ax.set_title(f"Time Series — {num.columns[0]}")
                    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
                else:
                    plt.close(fig); return None
            else:
                plt.close(fig); return None
        except Exception:
            plt.close(fig); return None
        fig.tight_layout()
        return fig

    figs = [(k, _fig(k)) for k in charts]
    figs = [(k, f) for k, f in figs if f is not None]
    if not figs:
        return jsonify({"ok": False,
                        "message": "Selected visualizations are not available for this dataset."}), 400

    # Single multi-page PDF
    if fmt == "pdf":
        from matplotlib.backends.backend_pdf import PdfPages
        buf = io.BytesIO()
        with PdfPages(buf) as pdf:
            for _, f in figs:
                pdf.savefig(f); plt.close(f)
        buf.seek(0)
        return send_file(buf, as_attachment=True, mimetype="application/pdf",
                         download_name=f"{base}_visualizations.pdf")

    # One image -> return it directly; many -> bundle into a ZIP
    if len(figs) == 1:
        k, f = figs[0]
        buf = io.BytesIO()
        f.savefig(buf, format=fmt, dpi=130, bbox_inches="tight",
                  facecolor="white"); plt.close(f)
        buf.seek(0)
        ext = "jpg" if fmt == "jpeg" else fmt
        mime = {"png": "image/png", "jpeg": "image/jpeg", "svg": "image/svg+xml"}.get(fmt, "image/png")
        return send_file(buf, as_attachment=True, mimetype=mime,
                         download_name=f"{base}_{k}.{ext}")

    zbuf = io.BytesIO()
    ext = "jpg" if fmt == "jpeg" else fmt
    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
        for k, f in figs:
            ibuf = io.BytesIO()
            f.savefig(ibuf, format=fmt, dpi=130, bbox_inches="tight",
                      facecolor="white"); plt.close(f)
            zf.writestr(f"{base}_{k}.{ext}", ibuf.getvalue())
    zbuf.seek(0)
    return send_file(zbuf, as_attachment=True, mimetype="application/zip",
                     download_name=f"{base}_visualizations.zip")
@app.route("/report/preview")
@login_required
def report_preview():
    """REVISI 45 — Professional Report Preview shown before downloading.

    Renders the EXACT same content as the PDF (cover, all sections, charts +
    automatic interpretations, statistics table and insights) as a styled
    HTML page, so users can review the full report first."""
    df = load_working_df()
    info = session.get("dataset_info")
    if df is None or not info:
        return redirect("/dashboard")

    from backend.services import report_content as rc
    import datetime as _dt

    analysis = {
        "dataset_info": get_dataset_info(),
        "numerical_stats": get_numerical_stats(),
        "categorical_stats": get_categorical_stats(),
        "insights": get_insights(),
    }
    cls = rc.classify_columns(df)
    sections = rc.build_sections(df, analysis)
    charts = []
    for ch in rc.build_charts(df):
        item = dict(ch)
        item["img"] = rc.fig_to_base64(ch["fig"])
        item.pop("fig", None)
        charts.append(item)
    header, rows = rc.numeric_stats_table(df, analysis["numerical_stats"])
    score, grade = rc._quality(analysis["dataset_info"], analysis["numerical_stats"], df)
    summary = rc.cover_summary(df, analysis)
    user = current_user()
    author = user["full_name"] if user else "Auto EDA Insight"

    return render_template(
        "report_preview.html",
        info=analysis["dataset_info"], cls=cls, sections=sections,
        charts=charts, stat_header=header, stat_rows=rows,
        score=score, grade=grade, author=author, summary=summary,
        today=_dt.date.today().strftime("%d %B %Y"),
    )


@app.route("/report/generate")
@login_required
def report_generate():
    df = load_working_df()
    info = session.get("dataset_info")
    if df is None or not info:
        return redirect("/dashboard")
    analysis = {
        "dataset_info": get_dataset_info(),
        "numerical_stats": get_numerical_stats(),
        "categorical_stats": get_categorical_stats(),
        "insights": get_insights(),
    }
    base = os.path.splitext(info.get("filename", "dataset"))[0]
    out = os.path.join(REPORT_FOLDER, f"{base}_report.pdf")
    user = current_user()
    author = user["full_name"] if user else "Auto EDA Insight"
    rs.generate_pdf(df, analysis, out, author=author)
    return send_file(out, as_attachment=True,
                     download_name=f"{base}_EDA_Report.pdf")


# --------------------------------------------------------------------------
# Settings: Profile / Security / Preferences
# --------------------------------------------------------------------------
@app.route("/settings")
@app.route("/profile")
@login_required
def settings():
    user = auth_db.get_user(session["user_id"])
    return render_template("settings.html", user=user)


@app.route("/profile/update", methods=["POST"])
@login_required
def profile_update():
    uid = session["user_id"]
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip()
    photo_name = None

    photo = request.files.get("photo")
    if photo and photo.filename:
        ext = os.path.splitext(photo.filename)[1].lower()
        if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp"):
            photo_name = f"avatar_{uid}{ext}"
            photo.save(os.path.join(AVATAR_FOLDER, photo_name))

    ok, msg = auth_db.update_profile(uid, full_name, email, photo_name)
    return _settings_response(ok, msg)


@app.route("/security/password", methods=["POST"])
@login_required
def change_password():
    ok, msg = auth_db.change_password(
        session["user_id"],
        request.form.get("current_password", ""),
        request.form.get("new_password", ""),
    )
    return _settings_response(ok, msg)


@app.route("/preferences", methods=["POST"])
@login_required
def preferences():
    theme = request.form.get("theme", "dark")
    auth_db.set_theme(session["user_id"], theme)
    return _settings_response(True, "Preferences saved.")


# --------------------------------------------------------------------------
# REVISI 40 — Hapus Akun Permanen / Delete Account
# --------------------------------------------------------------------------
@app.route("/account/delete", methods=["POST"])
@login_required
def delete_account():
    uid = session["user_id"]
    password = request.form.get("confirm_password", "").strip()
    if not password:
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"ok": False, "message": "PASSWORD_REQUIRED"})
        flash("Password diperlukan untuk menghapus akun.", "error")
        return redirect("/settings?tab=delete-account")

    # Get user data before deletion for avatar cleanup
    user_data = auth_db.get_user(uid)

    ok, msg = auth_db.delete_account(uid, password)
    if ok:
        # Delete avatar file if exists
        if user_data and user_data.get("photo"):
            try:
                avatar_path = os.path.join(AVATAR_FOLDER, user_data["photo"])
                if os.path.exists(avatar_path):
                    os.remove(avatar_path)
            except Exception:
                pass
        session.clear()
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"ok": True, "message": "DELETED"})
        return redirect("/?deleted=1")
    else:
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"ok": False, "message": msg})
        flash("Password salah. Akun tidak dihapus.", "error")
        return redirect("/settings?tab=delete-account")


def _settings_response(ok, msg):
    """PERBAIKAN 1 — Settings now lives inside the SPA dashboard.

    When the form is submitted via fetch/XHR we answer with JSON so the panel
    can show an inline message without leaving the dashboard. A normal (no-JS)
    submit falls back to a redirect that re-opens the dashboard with the
    Settings panel active and the flash message rendered there.
    """
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"ok": bool(ok), "message": msg})
    flash(msg, "success" if ok else "error")
    return redirect("/dashboard?settings=1")


# --------------------------------------------------------------------------
# Misc / legacy redirects (SPA keeps everything on /dashboard)
# --------------------------------------------------------------------------
@app.route("/data_preview")
@app.route("/numerical_statistics")
@app.route("/categorical_statistics")
@app.route("/cleaning")
@app.route("/report")
@app.route("/activity")
@login_required
def spa_redirect():
    return redirect("/dashboard")


@app.route("/clear_session")
@login_required
def clear_session():
    uid = session.get("user_id")
    session.clear()
    session["user_id"] = uid   # keep the user logged in, drop only the dataset
    clear_analysis_cache()
    return redirect("/dashboard")


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
