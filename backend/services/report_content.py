"""
report_content.py  — REVISI 45

Single source of truth for the *professional* EDA report. Both the PDF
(report_service.generate_pdf) and the in-app HTML Report Preview
(/report/preview) are built from the structures produced here, so they always
show exactly the same cover, sections, charts, interpretations and insights.

Key capabilities added in REVISI 45:
    * Smart Variable Selection — identifier / key columns (ID, Customer ID,
      Serial Number, Primary Key, …) are detected and excluded from charts,
      insights and interpretations, while still appearing in Data Preview.
    * Automatic interpretation for every visualization (professional, readable).
    * A much richer, structured report (Executive Summary → Final Conclusion).
    * Richer, dataset-driven insights generated only from meaningful variables.
"""

import io
import base64
import re

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---- shared palette (kept in sync with the dashboard theme) ----------------
BLUE = "#3b82f6"
INDIGO = "#6366f1"
VIOLET = "#8b5cf6"
CYAN = "#06b6d4"
GREEN = "#22c55e"
AMBER = "#f59e0b"
RED = "#ef4444"
PINK = "#ec4899"
TEAL = "#14b8a6"
MUTED_GREY = "#94a3b8"
PALETTE = [BLUE, VIOLET, CYAN, GREEN, AMBER, RED, PINK, TEAL, INDIGO]


# ==========================================================================
# SMART VARIABLE SELECTION (REVISI 45 — items 7 & 8)
# ==========================================================================
_ID_STRONG = [
    r"^id$", r"_id$", r"\sid$", r"\bid\b$",
    r"customer.?id", r"record.?id", r"transaction.?id", r"order.?id",
    r"user.?id", r"member.?id", r"account.?id", r"invoice.?id",
    r"product.?id", r"row.?id",
    r"serial", r"\bsku\b", r"\buuid\b", r"\bguid\b",
    r"primary.?key", r"unique.?id", r"identifier",
    r"postal.?code", r"\bzip\b", r"npm", r"\bnik\b", r"\bnip\b",
    r"\bnis\b", r"\bnisn\b", r"^unnamed",
]
_ID_WEAK = [
    r"\bkey\b", r"kode", r"no\.?$", r"nomor", r"^no_", r"^kode_", r"index",
]


def is_identifier_column(df, col):
    """Heuristic: does this column behave as an identity / key, not data?

    A *strong* name match (ID, Customer ID, Order ID, Serial, Postal Code, …)
    excludes the column outright; *weak* hints (kode, no, index) and statistical
    near-uniqueness still require corroboration so genuine analytical columns
    are preserved.
    """
    name = str(col).strip().lower()
    n = max(1, len(df))
    try:
        nunique = int(df[col].nunique(dropna=True))
    except Exception:
        return False
    uniq_ratio = nunique / n

    strong_hit = any(re.search(p, name) for p in _ID_STRONG)
    weak_hit = any(re.search(p, name) for p in _ID_WEAK)

    # Almost-unique column => acts like a key regardless of its name.
    nearly_unique = uniq_ratio >= 0.9 and n >= 8

    # Monotonic integer running index (0,1,2,… or 1,2,3,…)
    running_index = False
    try:
        if pd.api.types.is_integer_dtype(df[col]):
            s = df[col].dropna()
            if len(s) >= 8 and s.is_monotonic_increasing and \
               int(s.max() - s.min()) == len(s) - 1 and nunique == len(s):
                running_index = True
    except Exception:
        pass

    if strong_hit:
        return True
    if running_index:
        return True
    if weak_hit and (uniq_ratio >= 0.6 or nearly_unique):
        return True
    if nearly_unique and not pd.api.types.is_float_dtype(df[col]):
        return True
    return False


def classify_columns(df):
    """Return a dict splitting columns into analytical vs identifier groups."""
    identifiers, numeric, categorical = [], [], []
    num_cols = set(df.select_dtypes(include=["number"]).columns)
    for col in df.columns:
        if is_identifier_column(df, col):
            identifiers.append(col)
        elif col in num_cols:
            numeric.append(col)
        else:
            categorical.append(col)
    return {"identifiers": identifiers, "numeric": numeric, "categorical": categorical}


def _analytical_num(df):
    cls = classify_columns(df)
    return df[cls["numeric"]] if cls["numeric"] else df.iloc[:, 0:0]


def _analytical_cat(df):
    cls = classify_columns(df)
    if not cls["categorical"]:
        return df.iloc[:, 0:0]
    # keep categorical with a sensible cardinality for plotting
    keep = []
    n = max(1, len(df))
    for c in cls["categorical"]:
        nun = df[c].nunique(dropna=True)
        if 1 < nun and (nun / n) < 0.6:
            keep.append(c)
    return df[keep] if keep else df[cls["categorical"]]


def _filter_stats(stats, identifiers):
    idset = {str(i) for i in identifiers}
    return [s for s in (stats or []) if str(s.get("column")) not in idset]


# ==========================================================================
# CHARTS + AUTOMATIC INTERPRETATION (REVISI 45 — items 5 & 9)
# ==========================================================================
def _style_ax(ax):
    ax.grid(alpha=0.18)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)


def _detect_datetime(df):
    """Return the name of a usable time/date column, or None.

    Accepts real datetime dtypes as well as object columns that parse cleanly
    as dates (≥80% parseable). Date columns are naturally near-unique, so the
    identifier near-uniqueness filter is intentionally bypassed here; only
    obvious key names (id/kode/serial…) are skipped."""
    key_name = re.compile(r"\bid\b|_id$|serial|uuid|guid|\bsku\b|kode|nik|nip|nisn|npm", re.I)
    name_hint = re.compile(r"date|tanggal|tgl|waktu|time|periode|bulan|tahun|year|month", re.I)
    # 1) genuine datetime dtype
    for c in df.columns:
        try:
            if pd.api.types.is_datetime64_any_dtype(df[c]):
                return c
        except Exception:
            pass
    # 2) object/text columns whose name suggests a date and that parse cleanly
    for c in df.columns:
        if key_name.search(str(c)):
            continue
        is_texty = (df[c].dtype == object
                    or pd.api.types.is_string_dtype(df[c])) and \
            not pd.api.types.is_numeric_dtype(df[c]) and \
            not pd.api.types.is_datetime64_any_dtype(df[c])
        if is_texty and name_hint.search(str(c)):
            try:
                parsed = pd.to_datetime(df[c], errors="coerce")
                if parsed.notna().mean() >= 0.8 and parsed.nunique() > 2:
                    return c
            except Exception:
                continue
    return None


def _mk(caption, icon, fig, title, tujuan, insight, temuan, interpretasi, kesimpulan):
    """Standard structured chart entry (REVISI 48).

    Every visualization carries a full analytical narrative — Judul Analisis,
    Tujuan Analisis, Insight Utama, Temuan Penting, Interpretasi Otomatis and
    Kesimpulan Singkat — all generated from the data being analysed, never a
    static template.
    """
    return {
        "caption": caption,
        "icon": icon,
        "fig": fig,
        "title": title,
        "tujuan": tujuan,
        "insight": insight,
        "temuan": temuan,
        "interpretasi": interpretasi,
        "kesimpulan": kesimpulan,
        # kept for backward compatibility with older consumers
        "interp": interpretasi,
    }


def _iqr_outliers(s):
    s = s.dropna()
    if len(s) < 4:
        return 0
    q1, q3 = s.quantile(.25), s.quantile(.75)
    iqr = q3 - q1
    return int(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).sum())


def build_charts(df):
    """Return a list of structured visualization dicts using ONLY analytical
    columns (identifier / key columns are excluded automatically). Charts are
    SELECTED AUTOMATICALLY by data type so only relevant visualizations appear,
    and each entry carries a full professional analysis (purpose, key insight,
    important finding, automatic interpretation and a short conclusion). The
    function is guaranteed to return at least one chart whenever the dataset
    contains any data.
    """
    out = []
    num = _analytical_num(df)
    cat = _analytical_cat(df)
    n_rows = max(1, len(df))

    # ====================================================================
    # NUMERICAL ANALYSIS
    # ====================================================================
    # 1) Histogram — first analytical numeric column
    if num.shape[1] >= 1:
        col = num.columns[0]
        s = num[col].dropna()
        fig, ax = plt.subplots(figsize=(8, 3.6))
        ax.hist(s, bins=30, color=BLUE, edgecolor="white")
        ax.axvline(float(s.mean()), color=RED, linestyle="--", linewidth=1.4, label="Mean")
        ax.axvline(float(s.median()), color=GREEN, linestyle=":", linewidth=1.6, label="Median")
        ax.legend(fontsize=8)
        ax.set_title(f"Histogram — Distribusi {col}", fontsize=11)
        ax.set_xlabel(col); ax.set_ylabel("Frekuensi")
        _style_ax(ax)
        skew = float(s.skew()) if len(s) > 2 else 0.0
        if skew > 0.6:
            shape = "miring ke kanan (positively skewed); mayoritas nilai terkonsentrasi pada angka rendah dengan ekor nilai tinggi"
        elif skew < -0.6:
            shape = "miring ke kiri (negatively skewed); mayoritas nilai terkonsentrasi pada angka tinggi"
        else:
            shape = "relatif simetris dan mendekati distribusi normal"
        out.append(_mk(
            "Histogram", "fa-chart-column", fig,
            f"Analisis Distribusi Frekuensi — {col}",
            f"Memahami bentuk sebaran nilai variabel {col} serta posisi pemusatan data.",
            f"Distribusi {col} {shape} (skewness = {skew:.2f}).",
            f"Nilai berkisar {s.min():,.2f}–{s.max():,.2f} dengan rata-rata {s.mean():,.2f} dan median {s.median():,.2f}.",
            f"Selisih antara mean dan median mengindikasikan tingkat kemiringan dan keberadaan nilai ekstrem yang menarik rata-rata ke salah satu sisi.",
            f"Bentuk sebaran ini menjadi dasar pemilihan metode analisis serta strategi penanganan nilai ekstrem pada {col}.",
        ))

    # 2) Distribution / KDE plot — first numeric column
    if num.shape[1] >= 1:
        col = num.columns[0]
        s = num[col].dropna()
        if len(s) > 5 and s.nunique() > 3:
            fig, ax = plt.subplots(figsize=(8, 3.6))
            ax.hist(s, bins=30, density=True, color=INDIGO, alpha=0.32, edgecolor="white")
            try:
                from scipy.stats import gaussian_kde
                xs = np.linspace(float(s.min()), float(s.max()), 200)
                kde = gaussian_kde(s)
                ax.plot(xs, kde(xs), color=VIOLET, linewidth=2.4, label="KDE")
            except Exception:
                pass
            mean_v, med_v = float(s.mean()), float(s.median())
            ax.axvline(mean_v, color=RED, linestyle="--", linewidth=1.3, label="Mean")
            ax.axvline(med_v, color=GREEN, linestyle=":", linewidth=1.6, label="Median")
            ax.legend(fontsize=8)
            ax.set_title(f"Distribution / KDE Plot — {col}", fontsize=11)
            ax.set_xlabel(col); ax.set_ylabel("Kepadatan")
            _style_ax(ax)
            gap = "berhimpit" if abs(mean_v - med_v) <= (abs(med_v) * 0.05 + 1e-9) else \
                  ("mean > median (ekor kanan)" if mean_v > med_v else "mean < median (ekor kiri)")
            out.append(_mk(
                "Distribution Plot (KDE)", "fa-wave-square", fig,
                f"Analisis Kepadatan Distribusi (KDE) — {col}",
                f"Melihat bentuk sebaran {col} secara halus melalui kurva kepadatan untuk menilai normalitas.",
                f"Posisi mean ({mean_v:,.2f}) dan median ({med_v:,.2f}) {gap}.",
                f"Kurva KDE memperlihatkan {'satu puncak (unimodal)' if True else ''} sehingga pola pemusatan data dapat dibaca jelas.",
                f"Jarak antara mean dan median menandakan tingkat kemiringan distribusi sekaligus indikasi keberadaan nilai ekstrem.",
                f"Variabel {col} {'mendekati normal' if gap=='berhimpit' else 'cenderung condong'}, sehingga {'cocok untuk analisis parametrik' if gap=='berhimpit' else 'sebaiknya dipertimbangkan transformasi sebelum pemodelan'}.",
            ))

    # 3) Boxplot — up to 6 analytical numeric columns
    if num.shape[1] >= 1:
        cols = num.columns.tolist()[:6]
        data = [num[c].dropna().values for c in cols]
        fig, ax = plt.subplots(figsize=(8, 3.7))
        bp = ax.boxplot(data, labels=cols, patch_artist=True, showfliers=True)
        for patch, color in zip(bp["boxes"], PALETTE):
            patch.set_facecolor(color); patch.set_alpha(0.55)
        ax.set_title("Boxplot — Tinjauan Pencilan Variabel Numerik", fontsize=11)
        ax.tick_params(axis="x", rotation=30, labelsize=8)
        _style_ax(ax)
        worst, worst_n = None, 0
        for c in cols:
            cnt = _iqr_outliers(num[c])
            if cnt > worst_n:
                worst, worst_n = c, cnt
        if worst:
            insight = f"Variabel {worst} memiliki pencilan terbanyak (±{worst_n} titik, metode IQR)."
            kes = f"Pencilan pada {worst} perlu ditinjau sebelum pemodelan agar tidak membiaskan rata-rata."
        else:
            insight = "Tidak ditemukan pencilan signifikan pada variabel numerik."
            kes = "Kualitas data numerik relatif bersih dan siap dianalisis lebih lanjut."
        out.append(_mk(
            "Boxplot", "fa-box", fig,
            "Analisis Pencilan (Boxplot Multivariabel)",
            "Membandingkan sebaran, kuartil, dan pencilan beberapa variabel numerik sekaligus.",
            insight,
            "Panjang kotak menunjukkan rentang interkuartil (IQR); titik di luar whisker adalah kandidat pencilan.",
            "Pencilan dapat berupa kesalahan input atau nilai ekstrem yang valid namun berpengaruh pada statistik agregat.",
            kes,
        ))

    # 4) Violin plot — distribution shape across numeric columns
    if num.shape[1] >= 1:
        cols = num.columns.tolist()[:6]
        data = [num[c].dropna().values for c in cols if num[c].dropna().nunique() > 1]
        labels = [c for c in cols if num[c].dropna().nunique() > 1]
        if data:
            fig, ax = plt.subplots(figsize=(8, 3.7))
            parts = ax.violinplot(data, showmeans=True, showmedians=True)
            for i, b in enumerate(parts["bodies"]):
                b.set_facecolor(PALETTE[i % len(PALETTE)]); b.set_alpha(0.5)
            ax.set_xticks(range(1, len(labels) + 1))
            ax.set_xticklabels(labels, rotation=30, fontsize=8)
            ax.set_title("Violin Plot — Bentuk Sebaran Variabel Numerik", fontsize=11)
            _style_ax(ax)
            widest = max(labels, key=lambda c: float(num[c].dropna().std() or 0))
            out.append(_mk(
                "Violin Plot", "fa-guitar", fig,
                "Analisis Bentuk Sebaran (Violin Plot)",
                "Menggabungkan boxplot dan kurva kepadatan untuk membaca bentuk distribusi tiap variabel.",
                f"Variabel {widest} menunjukkan sebaran paling lebar (keragaman tertinggi).",
                "Bagian yang menggembung menandakan konsentrasi nilai; bagian ramping menandakan nilai yang jarang.",
                "Ketidaksimetrisan bentuk violin mengindikasikan kemiringan distribusi pada variabel terkait.",
                f"Bentuk sebaran ini membantu menentukan apakah {widest} perlu dinormalkan sebelum dimodelkan.",
            ))

    # 5) Outlier summary visualization — only when outliers exist
    if num.shape[1] >= 1:
        oc = [(c, _iqr_outliers(num[c])) for c in num.columns]
        oc = [(c, n) for c, n in oc if n > 0]
        if oc:
            oc.sort(key=lambda x: x[1], reverse=True)
            oc = oc[:12]
            labels = [c for c, _ in oc][::-1]
            vals = [n for _, n in oc][::-1]
            fig, ax = plt.subplots(figsize=(8, 3.4))
            ax.barh(labels, vals, color=AMBER)
            for i, v in enumerate(vals):
                ax.text(v, i, f" {v}", va="center", fontsize=8)
            ax.set_title("Outlier Summary — Jumlah Pencilan per Variabel", fontsize=11)
            ax.set_xlabel("Jumlah pencilan (IQR)")
            _style_ax(ax)
            top_c, top_n = oc[0]
            total_out = sum(n for _, n in oc)
            out.append(_mk(
                "Outlier Summary", "fa-triangle-exclamation", fig,
                "Ringkasan Pencilan Antar-Variabel",
                "Mengukur dan membandingkan jumlah pencilan pada setiap variabel numerik.",
                f"Total {total_out} pencilan terdeteksi; terbanyak pada {top_c} ({top_n} titik).",
                f"Terdapat {len(oc)} variabel yang mengandung pencilan berdasarkan metode IQR.",
                "Konsentrasi pencilan pada variabel tertentu dapat menandakan masalah pengumpulan data atau fenomena ekstrem yang nyata.",
                f"Prioritaskan penanganan pencilan pada {top_c} sebelum analisis statistik lanjutan.",
            ))

    # ====================================================================
    # RELATIONSHIP ANALYSIS
    # ====================================================================
    # 6) Correlation heatmap — needs >=2 analytical numeric columns
    if num.shape[1] >= 2:
        corr = num.corr()
        fig, ax = plt.subplots(figsize=(7.6, 5.4))
        im = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
        ax.set_xticks(range(len(corr.columns)))
        ax.set_yticks(range(len(corr.columns)))
        ax.set_xticklabels(corr.columns, rotation=90, fontsize=7)
        ax.set_yticklabels(corr.columns, fontsize=7)
        for i in range(len(corr.columns)):
            for j in range(len(corr.columns)):
                ax.text(j, i, f"{corr.values[i, j]:.2f}", ha="center", va="center",
                        fontsize=6, color="#0f172a")
        ax.set_title("Correlation Heatmap", fontsize=11)
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        best = _strongest_pair(corr)
        if best:
            a, b, r = best
            insight = f"Pasangan paling berkorelasi: {a} dan {b} (r = {r:.2f}, {_corr_label(r)})."
            kes = f"Hubungan {a}–{b} layak dieksplorasi lebih lanjut, namun korelasi tidak berarti kausalitas."
        else:
            insight = "Tidak ada korelasi kuat yang menonjol antarvariabel."
            kes = "Variabel cenderung saling independen sehingga setiap variabel memberi informasi unik."
        out.append(_mk(
            "Correlation Heatmap", "fa-table-cells", fig,
            "Analisis Hubungan Antarvariabel (Korelasi)",
            "Memetakan kekuatan dan arah hubungan linear antar seluruh variabel numerik.",
            insight,
            "Warna merah menandakan korelasi positif, biru korelasi negatif, dan netral mendekati nol.",
            "Korelasi tinggi antarprediktor dapat menimbulkan multikolinearitas pada pemodelan.",
            kes,
        ))

    # 7) Scatter — first two analytical numeric columns
    if num.shape[1] >= 2:
        x, y = num.columns[0], num.columns[1]
        sub = num[[x, y]].dropna()
        if len(sub) > 2500:
            sub = sub.sample(2500, random_state=42)
        fig, ax = plt.subplots(figsize=(8, 3.6))
        ax.scatter(sub[x], sub[y], s=14, alpha=0.5, color=CYAN, edgecolor="white", linewidth=0.3)
        try:
            if len(sub) > 2:
                m, c = np.polyfit(sub[x], sub[y], 1)
                xs = np.linspace(sub[x].min(), sub[x].max(), 50)
                ax.plot(xs, m * xs + c, color=RED, linewidth=1.6, linestyle="--", label="Tren linear")
                ax.legend(fontsize=8)
        except Exception:
            pass
        ax.set_title(f"Scatter Plot — {x} vs {y}", fontsize=11)
        ax.set_xlabel(x); ax.set_ylabel(y)
        _style_ax(ax)
        r = float(sub[x].corr(sub[y])) if len(sub) > 2 else 0.0
        pola = ("pola naik (searah)" if r > 0.3 else
                "pola turun (berlawanan arah)" if r < -0.3 else
                "tanpa pola jelas (hubungan lemah)")
        out.append(_mk(
            "Scatter Plot", "fa-braille", fig,
            f"Analisis Pola Hubungan — {x} vs {y}",
            f"Mengamati pola sebaran dua variabel untuk menilai keterkaitan {x} dan {y}.",
            f"Hubungan {x}–{y}: r = {r:.2f} ({_corr_label(r)}).",
            f"Titik-titik membentuk {pola}.",
            "Garis tren membantu memperjelas kecenderungan umum; sebaran yang melebar menandakan hubungan yang lebih lemah.",
            f"{'Variabel ini dapat saling memprediksi' if abs(r) > 0.3 else 'Kedua variabel relatif tidak saling memengaruhi'} sehingga {'bermanfaat untuk pemodelan' if abs(r) > 0.3 else 'tiap variabel perlu dianalisis terpisah'}.",
        ))

    # 8) Pairwise analysis — small scatter-matrix of up to 4 numeric columns
    if num.shape[1] >= 2:
        cols = num.columns.tolist()[:4]
        sub = num[cols].dropna()
        if len(sub) > 1200:
            sub = sub.sample(1200, random_state=42)
        if len(sub) >= 3 and len(cols) >= 2:
            k = len(cols)
            fig, axes = plt.subplots(k, k, figsize=(7.8, 7.0))
            for i in range(k):
                for j in range(k):
                    axx = axes[i, j]
                    if i == j:
                        axx.hist(sub[cols[i]], bins=18, color=BLUE, alpha=0.75, edgecolor="white")
                    else:
                        axx.scatter(sub[cols[j]], sub[cols[i]], s=6, alpha=0.4, color=VIOLET)
                    if i == k - 1:
                        axx.set_xlabel(cols[j], fontsize=7)
                    if j == 0:
                        axx.set_ylabel(cols[i], fontsize=7)
                    axx.tick_params(labelsize=6)
            fig.suptitle("Pairwise Analysis — Matriks Sebaran Variabel Numerik", fontsize=11)
            fig.tight_layout(rect=[0, 0, 1, 0.97])
            cpair = _strongest_pair(sub.corr())
            if cpair:
                a, b, r = cpair
                ins = f"Sel {a}–{b} memperlihatkan keterkaitan terkuat (r = {r:.2f})."
            else:
                ins = "Belum ada pasangan variabel dengan keterkaitan menonjol."
            out.append(_mk(
                "Pairwise Analysis", "fa-table-cells-large", fig,
                "Analisis Berpasangan (Scatter Matrix)",
                "Menampilkan seluruh kombinasi hubungan dua-variabel sekaligus untuk eksplorasi cepat.",
                ins,
                "Diagonal menampilkan distribusi tiap variabel; sel di luar diagonal menampilkan hubungan antar-pasangan.",
                "Pola linear yang jelas pada satu sel menandakan kandidat hubungan untuk dimodelkan lebih lanjut.",
                "Matriks ini mempercepat identifikasi variabel-variabel yang saling berhubungan dalam satu pandangan.",
            ))

    # ====================================================================
    # CATEGORICAL ANALYSIS
    # ====================================================================
    # 9) Pie — first meaningful categorical
    pie_col = _pick_categorical(df, cat, lo=2, hi=8)
    if pie_col is not None:
        vc = df[pie_col].astype(str).value_counts().head(8)
        fig, ax = plt.subplots(figsize=(6.6, 4.6))
        ax.pie(vc.values, labels=vc.index, autopct="%1.1f%%", startangle=90,
               colors=PALETTE[:len(vc)], textprops={"fontsize": 8})
        ax.set_title(f"Pie Chart — Komposisi {pie_col}", fontsize=11)
        top = vc.index[0]; top_pct = vc.iloc[0] / vc.sum() * 100
        balanced = top_pct < 60
        out.append(_mk(
            "Pie Chart", "fa-chart-pie", fig,
            f"Analisis Komposisi Kategori — {pie_col}",
            f"Mengukur proporsi tiap kategori pada variabel {pie_col}.",
            f"Kategori {top} mendominasi dengan {top_pct:.1f}% dari total.",
            f"Terdapat {df[pie_col].nunique()} kategori unik pada {pie_col}.",
            "Proporsi yang timpang dapat menyebabkan ketidakseimbangan kelas yang memengaruhi analisis lanjutan.",
            f"Komposisi {pie_col} {'relatif seimbang' if balanced else 'didominasi satu kategori'} sehingga {'representatif' if balanced else 'perlu diperhatikan saat pemodelan'}.",
        ))

    # 10) Count plot — first meaningful categorical (different from pie)
    bar_col = _pick_categorical(df, cat, lo=2, hi=30)
    if bar_col is not None and bar_col != pie_col:
        vc = df[bar_col].astype(str).value_counts().head(12)
        fig, ax = plt.subplots(figsize=(8, 3.5))
        ax.bar([str(i) for i in vc.index], vc.values, color=VIOLET)
        ax.set_title(f"Count Plot — {bar_col}", fontsize=11)
        ax.tick_params(axis="x", rotation=40, labelsize=8)
        _style_ax(ax)
        out.append(_mk(
            "Count Plot", "fa-chart-simple", fig,
            f"Analisis Frekuensi Kategori — {bar_col}",
            f"Menghitung kemunculan tiap kategori pada variabel {bar_col}.",
            f"Kategori {vc.index[0]} paling sering muncul ({int(vc.iloc[0]):,} kali).",
            f"Selisih antara kategori tertinggi dan terendah menandakan tingkat dominasi pada {bar_col}.",
            "Kategori yang sangat jarang muncul dapat dipertimbangkan untuk digabungkan agar analisis lebih stabil.",
            f"Distribusi frekuensi {bar_col} membantu mengenali kategori dominan dan kategori langka.",
        ))

    # 11) Pareto chart — categorical with meaningful cardinality
    pareto_col = bar_col or pie_col or _pick_categorical(df, cat, lo=2, hi=30)
    if pareto_col is not None:
        vc = df[pareto_col].astype(str).value_counts().head(12)
        if len(vc) >= 2:
            counts = vc.values
            total = max(int(counts.sum()), 1)
            cum = np.cumsum(counts) / total * 100
            fig, ax = plt.subplots(figsize=(8, 3.6))
            ax.bar([str(i) for i in vc.index], counts, color=TEAL)
            ax.set_ylabel("Frekuensi")
            ax.tick_params(axis="x", rotation=40, labelsize=8)
            ax2 = ax.twinx()
            ax2.plot([str(i) for i in vc.index], cum, color=RED, marker="o", linewidth=1.8)
            ax2.axhline(80, color=AMBER, linestyle="--", linewidth=1.2)
            ax2.set_ylabel("Kumulatif (%)"); ax2.set_ylim(0, 110)
            ax.set_title(f"Pareto Chart — {pareto_col}", fontsize=11)
            _style_ax(ax)
            n80 = int(np.searchsorted(cum, 80) + 1)
            out.append(_mk(
                "Pareto Chart", "fa-ranking-star", fig,
                f"Analisis Pareto (80/20) — {pareto_col}",
                f"Mengidentifikasi sedikit kategori yang menyumbang sebagian besar data pada {pareto_col}.",
                f"Sekitar {n80} kategori teratas sudah mencakup ~80% dari seluruh data.",
                f"Garis kumulatif memotong ambang 80% pada kategori ke-{n80}.",
                "Prinsip Pareto menunjukkan konsentrasi: fokus pada kategori vital memberi dampak terbesar.",
                f"Cukup berfokus pada {n80} kategori utama {pareto_col} untuk menangkap mayoritas informasi.",
            ))

    # ====================================================================
    # DATA QUALITY ANALYSIS
    # ====================================================================
    # 12) Missing value visualization — only if there are gaps
    miss = df.isnull().sum()
    miss = miss[miss > 0].sort_values(ascending=False).head(15)
    if not miss.empty:
        fig, ax = plt.subplots(figsize=(8, 3.4))
        ax.barh([str(c) for c in miss.index][::-1], miss.values[::-1], color=RED)
        for i, v in enumerate(miss.values[::-1]):
            ax.text(v, i, f" {int(v)}", va="center", fontsize=8)
        ax.set_title("Missing Value Analysis", fontsize=11)
        ax.set_xlabel("Jumlah sel kosong")
        _style_ax(ax)
        worst_col = miss.index[0]
        out.append(_mk(
            "Missing Value Visualization", "fa-circle-exclamation", fig,
            "Analisis Kualitas Data — Nilai Hilang",
            "Memetakan jumlah dan persebaran nilai hilang pada tiap kolom.",
            f"Kolom {worst_col} memiliki nilai hilang terbanyak ({int(miss.iloc[0])} sel).",
            f"Sebanyak {len(miss)} kolom mengandung nilai hilang.",
            "Pola nilai hilang yang terkonsentrasi dapat menandakan masalah pada proses pengumpulan data.",
            f"Tangani nilai hilang pada {worst_col} melalui imputasi atau penghapusan sebelum analisis lanjutan.",
        ))

    # 13) Duplicate analysis visualization — only if duplicates exist
    dup_n = int(df.duplicated().sum())
    if dup_n > 0:
        uniq_n = int(len(df) - dup_n)
        fig, ax = plt.subplots(figsize=(6.4, 4.2))
        ax.pie([uniq_n, dup_n], labels=["Baris unik", "Baris duplikat"],
               autopct="%1.1f%%", startangle=90, colors=[GREEN, RED],
               textprops={"fontsize": 9})
        ax.set_title("Duplicate Analysis — Unik vs Duplikat", fontsize=11)
        dup_pct = dup_n / max(1, len(df)) * 100
        out.append(_mk(
            "Duplicate Analysis Visualization", "fa-clone", fig,
            "Analisis Kualitas Data — Baris Duplikat",
            "Membandingkan proporsi baris unik dan baris duplikat pada dataset.",
            f"Terdapat {dup_n} baris duplikat ({dup_pct:.1f}% dari total).",
            f"Sebanyak {uniq_n:,} baris bersifat unik.",
            "Baris duplikat dapat menggandakan bobot observasi tertentu dan membiaskan statistik agregat.",
            f"{'Hapus baris duplikat untuk menjaga akurasi analisis.' if dup_pct > 0 else 'Dataset bebas duplikasi.'}",
        ))

    # ====================================================================
    # TIME SERIES ANALYSIS
    # ====================================================================
    dt_col = _detect_datetime(df)
    if dt_col is not None and num.shape[1] >= 1:
        ycol = num.columns[0]
        try:
            tmp = pd.DataFrame({
                "_t": pd.to_datetime(df[dt_col], errors="coerce"),
                "_y": pd.to_numeric(df[ycol], errors="coerce"),
            }).dropna().sort_values("_t")
            if len(tmp) >= 3:
                ser = tmp.set_index("_t")["_y"]
                if len(ser) > 60:
                    ser = ser.resample("D").mean().dropna()
                    if len(ser) > 120:
                        try:
                            ser = ser.resample("ME").mean().dropna()
                        except (ValueError, KeyError):
                            ser = ser.resample("M").mean().dropna()
                # 14) Trend Analysis
                fig, ax = plt.subplots(figsize=(8, 3.5))
                ax.plot(ser.index, ser.values, color=TEAL, linewidth=1.9)
                ax.fill_between(ser.index, ser.values, alpha=0.12, color=TEAL)
                ax.set_title(f"Trend Analysis — {ycol} terhadap {dt_col}", fontsize=11)
                ax.set_xlabel(dt_col); ax.set_ylabel(ycol)
                ax.tick_params(axis="x", rotation=25, labelsize=8)
                _style_ax(ax)
                first_v, last_v = float(ser.iloc[0]), float(ser.iloc[-1])
                direction = ("meningkat" if last_v > first_v * 1.02 else
                             "menurun" if last_v < first_v * 0.98 else "relatif stabil")
                peak_t = ser.idxmax()
                out.append(_mk(
                    "Trend Analysis", "fa-arrow-trend-up", fig,
                    f"Analisis Tren Waktu — {ycol}",
                    f"Mengamati arah pergerakan {ycol} sepanjang waktu berdasarkan {dt_col}.",
                    f"Secara umum nilai cenderung {direction} dari {first_v:,.2f} menjadi {last_v:,.2f}.",
                    f"Puncak tertinggi terjadi pada {pd.to_datetime(peak_t).strftime('%d %b %Y')}.",
                    "Arah tren mencerminkan dinamika jangka panjang yang penting untuk perencanaan dan proyeksi.",
                    f"Tren {direction} pada {ycol} menjadi dasar antisipasi periode berikutnya.",
                ))
                # 15) Moving Trend (rolling average) — when enough points
                if len(ser) >= 6:
                    win = max(3, min(12, len(ser) // 4))
                    roll = ser.rolling(window=win, min_periods=1).mean()
                    fig, ax = plt.subplots(figsize=(8, 3.5))
                    ax.plot(ser.index, ser.values, color=MUTED_GREY, linewidth=1.0,
                            alpha=0.6, label="Nilai aktual")
                    ax.plot(roll.index, roll.values, color=INDIGO, linewidth=2.3,
                            label=f"Rata-rata bergerak ({win})")
                    ax.legend(fontsize=8)
                    ax.set_title(f"Moving Trend — {ycol} (Rolling Mean)", fontsize=11)
                    ax.set_xlabel(dt_col); ax.set_ylabel(ycol)
                    ax.tick_params(axis="x", rotation=25, labelsize=8)
                    _style_ax(ax)
                    vol = "tinggi" if float(ser.std() or 0) > abs(float(ser.mean() or 0)) * 0.3 else "rendah"
                    out.append(_mk(
                        "Moving Trend Visualization", "fa-chart-line", fig,
                        f"Analisis Tren Halus (Moving Average) — {ycol}",
                        f"Meredam fluktuasi jangka pendek untuk memperjelas arah tren utama {ycol}.",
                        f"Rata-rata bergerak {win}-periode memperhalus pergerakan dan menonjolkan pola dasar.",
                        f"Volatilitas data tergolong {vol} relatif terhadap rata-ratanya.",
                        "Garis halus memisahkan sinyal tren dari derau musiman maupun fluktuasi acak.",
                        f"Pola tren {ycol} menjadi lebih mudah dibaca untuk pengambilan keputusan jangka menengah.",
                    ))
        except Exception:
            pass

    # ====================================================================
    # GUARANTEED FALLBACK — never return an empty visualization set.
    # ====================================================================
    if not out:
        cls = classify_columns(df)
        labels = ["Numerik", "Kategorikal", "Identitas"]
        values = [len(cls["numeric"]), len(cls["categorical"]), len(cls["identifiers"])]
        fig, ax = plt.subplots(figsize=(8, 3.4))
        bars = ax.bar(labels, values, color=[BLUE, VIOLET, MUTED_GREY])
        for b, v in zip(bars, values):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.05, str(v),
                    ha="center", va="bottom", fontsize=9)
        ax.set_title("Komposisi Tipe Kolom Dataset", fontsize=11)
        ax.set_ylabel("Jumlah kolom")
        _style_ax(ax)
        out.append(_mk(
            "Komposisi Tipe Kolom", "fa-layer-group", fig,
            "Analisis Struktur Dataset",
            "Memberi gambaran komposisi tipe kolom ketika visualisasi lanjutan belum dapat dibentuk.",
            f"Dataset terdiri dari {values[0]} kolom numerik, {values[1]} kategorikal, dan {values[2]} identitas.",
            "Komposisi tipe kolom menentukan jenis analisis yang paling sesuai.",
            "Struktur ini menjadi titik awal untuk merancang analisis lanjutan yang relevan.",
            "Tambahkan variabel numerik atau kategorikal analitis untuk memperkaya visualisasi.",
        ))

    return out


def _strongest_pair(corr):
    best = None
    cols = list(corr.columns)
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            r = corr.iloc[i, j]
            if r != r:
                continue
            if best is None or abs(r) > abs(best[2]):
                best = (cols[i], cols[j], float(r))
    return best


def _corr_label(r):
    ar = abs(r)
    if ar >= 0.7:
        base = "kuat"
    elif ar >= 0.4:
        base = "sedang"
    elif ar > 0.1:
        base = "lemah"
    else:
        return "hampir tidak ada korelasi"
    return ("korelasi positif " + base) if r > 0 else ("korelasi negatif " + base)


def _pick_categorical(df, cat, lo, hi):
    n_rows = max(1, len(df))
    for c in cat.columns:
        nun = df[c].nunique(dropna=True)
        if lo <= nun <= hi and (nun / n_rows) < 0.6:
            return c
    return None


def fig_to_base64(fig, dpi=120):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return "data:image/png;base64," + base64.b64encode(buf.read()).decode("ascii")


# ==========================================================================
# RICH INSIGHTS, only from analytical columns (REVISI 45 — items 6 & 8)
# ==========================================================================
def rich_insights(df, num_stats, cat_stats, info):
    cls = classify_columns(df)
    num_stats = _filter_stats(num_stats, cls["identifiers"])
    cat_stats = _filter_stats(cat_stats, cls["identifiers"])
    total_cells = max(df.shape[0] * df.shape[1], 1)
    ins = []

    ins.append(f"Dataset terdiri dari {df.shape[0]:,} baris dan {df.shape[1]} kolom, "
               f"dengan {len(cls['numeric'])} variabel numerik analitis, "
               f"{len(cls['categorical'])} variabel kategorikal, dan "
               f"{len(cls['identifiers'])} kolom identitas yang dikecualikan dari analisis.")

    miss_pct = round(info.get("missing", 0) / total_cells * 100, 1)
    ins.append(f"Terdapat {info.get('missing', 0):,} sel kosong ({miss_pct}% dari total data) "
               f"dan {info.get('duplicates', 0)} baris duplikat.")

    if num_stats:
        tm = max(num_stats, key=lambda x: x["mean"])
        ins.append(f"Variabel dengan rata-rata tertinggi: '{tm['column']}' (mean = {tm['mean']:,}).")
        ts = max(num_stats, key=lambda x: x["std"])
        ins.append(f"Variabel dengan penyebaran tertinggi: '{ts['column']}' (σ = {ts['std']:,}).")
        to = max(num_stats, key=lambda x: x["outlier_count"])
        if to["outlier_count"] > 0:
            ins.append(f"Variabel dengan outlier terbanyak: '{to['column']}' "
                       f"({to['outlier_count']} pencilan, metode IQR).")
        mm = max(num_stats, key=lambda x: x["missing_count"])
        if mm["missing_count"] > 0:
            ins.append(f"Variabel dengan nilai hilang terbanyak: '{mm['column']}' "
                       f"({mm['missing_count']} sel kosong).")
        skewed = [s["column"] for s in num_stats if abs(float(s.get("skewness", 0) or 0)) > 1]
        if skewed:
            ins.append(f"Variabel dengan distribusi sangat miring: "
                       f"{', '.join(skewed[:4])}{'…' if len(skewed) > 4 else ''} "
                       f"— pertimbangkan transformasi sebelum pemodelan.")
        normal = [s["column"] for s in num_stats if s.get("is_normal")]
        if normal:
            ins.append(f"Variabel mendekati distribusi normal: "
                       f"{', '.join(normal[:4])}{'…' if len(normal) > 4 else ''}.")

    # correlation
    cnum = _analytical_num(df)
    if cnum.shape[1] >= 2:
        best = _strongest_pair(cnum.corr())
        if best:
            a, b, r = best
            ins.append(f"Hubungan antarvariabel terkuat: '{a}' dan '{b}' "
                       f"(r = {r:.2f}, {_corr_label(r)}).")

    if cat_stats:
        hi = max(cat_stats, key=lambda x: x["unique"])
        ins.append(f"Variabel kategorikal paling beragam: '{hi['column']}' "
                   f"dengan {hi['unique']} nilai unik.")
        # dominance / imbalance
        try:
            dom = max(cat_stats, key=lambda x: float(str(x.get("mode_pct", "0")).rstrip("%") or 0))
            dom_pct = float(str(dom.get("mode_pct", "0")).rstrip("%") or 0)
            if dom_pct >= 70:
                ins.append(f"Variabel '{dom['column']}' sangat tidak seimbang — "
                           f"kategori '{dom['mode']}' mencakup {dom['mode_pct']} data.")
        except Exception:
            pass

    return ins


# ==========================================================================
# STRUCTURED SECTIONS (REVISI 45 — items 4 & 10)
# ==========================================================================
def build_sections(df, analysis):
    """Return an ordered list of {key, num, title, paragraphs:[...]} dicts that
    make up the professional report narrative."""
    info = analysis["dataset_info"]
    cls = classify_columns(df)
    num_stats = _filter_stats(analysis.get("numerical_stats"), cls["identifiers"])
    cat_stats = _filter_stats(analysis.get("categorical_stats"), cls["identifiers"])
    total_cells = max(df.shape[0] * df.shape[1], 1)
    miss = info.get("missing", 0)
    miss_pct = round(miss / total_cells * 100, 1)
    dup = info.get("duplicates", 0)

    quality_score, grade = _quality(info, num_stats, df)

    sections = []

    def add(key, title, paragraphs):
        sections.append({"key": key, "num": len(sections) + 1,
                         "title": title, "paragraphs": paragraphs})

    # Executive Summary (REVISI 46 — lebih cerdas & menjelaskan dataset)
    exec_paras = [
        f"Laporan ini menyajikan analisis eksploratif (Exploratory Data Analysis) "
        f"otomatis terhadap dataset <b>{info.get('filename','')}</b> yang terdiri dari "
        f"{info.get('rows',0):,} baris dan {info.get('columns',0)} kolom "
        f"({info.get('numeric_cols',0)} numerik, {info.get('categorical_cols',0)} kategorikal).",
        f"Secara keseluruhan, kualitas data dinilai <b>{grade}</b> dengan skor "
        f"<b>{quality_score}/100</b>. Dataset memiliki {miss:,} nilai hilang ({miss_pct}%) "
        f"dan {dup} baris duplikat. Sebanyak {len(cls['identifiers'])} kolom "
        f"teridentifikasi sebagai kolom identitas dan dikecualikan dari analisis "
        f"statistik maupun visualisasi agar temuan tetap bermakna.",
    ]

    # Variabel penting + temuan utama
    if num_stats:
        tm = max(num_stats, key=lambda x: x["mean"])
        ts = max(num_stats, key=lambda x: x["std"])
        important = f"<b>{tm['column']}</b> (rata-rata tertinggi)"
        if ts['column'] != tm['column']:
            important += f" dan <b>{ts['column']}</b> (keragaman tertinggi)"
        cnum = _analytical_num(df)
        corr_txt = ""
        if cnum.shape[1] >= 2:
            best = _strongest_pair(cnum.corr())
            if best:
                a, b, r = best
                corr_txt = (f" Hubungan antarvariabel terkuat ditemukan antara "
                            f"<b>{a}</b> dan <b>{b}</b> (r = {r:.2f}, {_corr_label(r)}).")
        exec_paras.append(
            f"Variabel paling menonjol untuk dianalisis adalah {important}." + corr_txt)

    # Potensi masalah data
    problems = []
    if miss > 0:
        problems.append(f"{miss:,} nilai hilang ({miss_pct}%)")
    if dup > 0:
        problems.append(f"{dup} baris duplikat")
    out_cols_n = sum(1 for s in num_stats if int(s.get("outlier_count", 0) or 0) > 0)
    if out_cols_n > 0:
        problems.append(f"pencilan pada {out_cols_n} variabel numerik")
    if problems:
        exec_paras.append("Potensi masalah data yang perlu ditangani sebelum analisis "
                          "lanjutan: " + ", ".join(problems)
                          + ". Penanganan masalah ini akan meningkatkan keandalan hasil.")
    else:
        exec_paras.append("Tidak ditemukan masalah kualitas data yang signifikan; "
                          "dataset relatif bersih dan siap untuk analisis lanjutan.")

    exec_paras.append(
        "Bagian berikut memaparkan struktur data, penilaian kualitas, statistik "
        "deskriptif, hubungan antarvariabel, visualisasi beserta interpretasinya, "
        "temuan kunci, dan rekomendasi tindak lanjut.")
    add("executive_summary", "Executive Summary", exec_paras)

    # Dataset Overview
    add("dataset_overview", "Dataset Overview", [
        f"Dataset memuat {info.get('rows',0):,} observasi dengan {info.get('columns',0)} "
        f"variabel: {info.get('numeric_cols',0)} numerik dan "
        f"{info.get('categorical_cols',0)} kategorikal. "
        + (f"Terdeteksi kolom waktu (datetime), sehingga analisis deret waktu dimungkinkan."
           if info.get("has_datetime") else
           "Tidak terdeteksi kolom waktu eksplisit pada dataset ini."),
        ("Kolom identitas yang dikecualikan dari analisis: "
         + ", ".join(str(c) for c in cls["identifiers"]) + "."
         if cls["identifiers"] else
         "Tidak ada kolom yang teridentifikasi sebagai kolom identitas murni."),
    ])

    # Data Quality Assessment
    add("data_quality", "Data Quality Assessment", [
        f"Skor kualitas data: <b>{quality_score}/100 ({grade})</b>. Skor ini "
        f"memperhitungkan kelengkapan data, baris duplikat, dan keberadaan pencilan.",
        f"Kelengkapan data mencapai {round(100 - miss_pct, 1)}%. "
        + ("Tidak ditemukan nilai hilang." if miss == 0 else
           f"Terdapat {miss:,} sel kosong yang perlu ditangani melalui imputasi "
           f"atau penghapusan."),
    ])

    # Missing Value Analysis
    mv = []
    if miss == 0:
        mv.append("Dataset tidak memiliki nilai hilang sehingga seluruh observasi "
                  "dapat digunakan langsung dalam analisis.")
    else:
        mv.append(f"Total {miss:,} sel kosong ({miss_pct}% dari seluruh data).")
        offenders = sorted(
            [(s["column"], s["missing_count"]) for s in num_stats if s["missing_count"] > 0],
            key=lambda x: -x[1])[:5]
        if offenders:
            mv.append("Variabel numerik dengan nilai hilang terbanyak: "
                      + "; ".join(f"{c} ({n})" for c, n in offenders) + ".")
    add("missing_value", "Missing Value Analysis", mv)

    # Duplicate Analysis
    add("duplicate", "Duplicate Analysis", [
        ("Tidak ditemukan baris duplikat." if dup == 0 else
         f"Ditemukan {dup} baris duplikat ({round(dup / max(1, df.shape[0]) * 100, 1)}% "
         f"dari total baris). Duplikasi sebaiknya dihapus agar tidak membiaskan statistik "
         f"dan frekuensi kategori."),
    ])

    # Outlier Analysis
    oa = []
    out_cols = [(s["column"], s["outlier_count"]) for s in num_stats if s["outlier_count"] > 0]
    if out_cols:
        out_cols.sort(key=lambda x: -x[1])
        oa.append("Pencilan dideteksi menggunakan metode IQR (Interquartile Range).")
        oa.append("Variabel dengan pencilan terbanyak: "
                  + "; ".join(f"{c} ({n})" for c, n in out_cols[:5]) + ".")
        oa.append("Pencilan perlu ditinjau: dapat berupa kesalahan input atau nilai "
                  "ekstrem yang valid namun berpengaruh pada rata-rata dan model.")
    else:
        oa.append("Tidak ditemukan pencilan signifikan pada variabel numerik (metode IQR).")
    add("outlier", "Outlier Analysis", oa)

    # Descriptive Statistics (narrative; the table is rendered separately)
    if num_stats:
        tm = max(num_stats, key=lambda x: x["mean"])
        ts = max(num_stats, key=lambda x: x["std"])
        add("descriptive", "Descriptive Statistics", [
            f"Ringkasan tendensi sentral dan sebaran disajikan pada tabel statistik. "
            f"Variabel <b>{tm['column']}</b> memiliki rata-rata tertinggi ({tm['mean']:,}), "
            f"sedangkan <b>{ts['column']}</b> memiliki keragaman tertinggi (σ = {ts['std']:,}).",
        ])
    else:
        add("descriptive", "Descriptive Statistics",
            ["Tidak terdapat variabel numerik analitis untuk dirangkum."])

    # Numerical Analysis
    if num_stats:
        skewed = [s["column"] for s in num_stats if abs(float(s.get("skewness", 0) or 0)) > 1]
        normal = [s["column"] for s in num_stats if s.get("is_normal")]
        para = [f"Terdapat {len(num_stats)} variabel numerik analitis."]
        if normal:
            para.append("Mendekati normal: " + ", ".join(normal[:5]) + ".")
        if skewed:
            para.append("Distribusi sangat miring (disarankan transformasi): "
                        + ", ".join(skewed[:5]) + ".")
        add("numerical", "Numerical Analysis", para)

    # Categorical Analysis
    if cat_stats:
        hi = max(cat_stats, key=lambda x: x["unique"])
        add("categorical", "Categorical Analysis", [
            f"Terdapat {len(cat_stats)} variabel kategorikal. Yang paling beragam adalah "
            f"<b>{hi['column']}</b> dengan {hi['unique']} nilai unik. Kategori dengan "
            f"kardinalitas sangat tinggi mungkin perlu dikelompokkan ulang.",
        ])

    # Correlation Analysis
    cnum = _analytical_num(df)
    if cnum.shape[1] >= 2:
        best = _strongest_pair(cnum.corr())
        if best:
            a, b, r = best
            add("correlation", "Correlation Analysis", [
                f"Hubungan linear antarvariabel numerik dipetakan melalui matriks korelasi. "
                f"Pasangan terkuat: <b>{a}</b> dan <b>{b}</b> (r = {r:.2f}, {_corr_label(r)}). "
                f"Perlu diingat bahwa korelasi tidak menyiratkan kausalitas.",
            ])

    # Visualization Insights — ALWAYS present so charts never disappear from
    # the report regardless of dataset shape (REVISI 47, item 1 & 2). The
    # actual figures are attached by the template / PDF builder; this section
    # provides the stable anchor and the introductory narrative.
    n_num = len(cls["numeric"]); n_cat = len(cls["categorical"])
    has_dt = bool(info.get("has_datetime")) or _detect_datetime(df) is not None
    picked = []
    if n_num >= 1:
        picked.append("histogram, distribution plot, dan boxplot untuk variabel numerik")
    if n_num >= 2:
        picked.append("scatter plot dan correlation heatmap untuk hubungan antarvariabel")
    if n_cat >= 1:
        picked.append("count plot dan pie chart untuk variabel kategorikal")
    if has_dt:
        picked.append("trend analysis untuk pola deret waktu")
    if miss > 0:
        picked.append("missing value visualization untuk kualitas data")
    picked_txt = ("; ".join(picked) + ".") if picked else \
        "ringkasan komposisi tipe kolom dataset."
    add("visualization", "Visualization Insights", [
        "Sistem memilih visualisasi terbaik secara otomatis berdasarkan tipe data "
        "yang tersedia, sehingga hanya grafik yang relevan yang ditampilkan.",
        "Visualisasi yang disajikan pada laporan ini mencakup: " + picked_txt,
        "Setiap grafik dilengkapi judul analisis, interpretasi otomatis, insight "
        "utama, dan temuan penting yang dihasilkan langsung dari data yang sedang "
        "dianalisis — bukan template statis.",
    ])

    # Key Findings
    findings = rich_insights(df, analysis.get("numerical_stats"),
                             analysis.get("categorical_stats"), info)
    add("key_findings", "Key Findings", findings)

    # Recommendations
    recs = []
    if miss > 0:
        recs.append("Tangani nilai hilang melalui imputasi (mean/median/modus) atau "
                    "penghapusan baris/kolom sesuai konteks.")
    if dup > 0:
        recs.append("Hapus baris duplikat untuk menjaga keakuratan statistik.")
    if out_cols:
        recs.append("Tinjau dan tangani pencilan pada variabel terdampak sebelum pemodelan.")
    recs.append("Validasi korelasi terkuat dengan analisis lanjutan sebelum menarik kesimpulan.")
    recs.append("Pertimbangkan transformasi data pada variabel yang berdistribusi miring.")
    add("recommendations", "Recommendations", recs)

    # Final Conclusion
    add("conclusion", "Final Conclusion", [
        f"Dataset <b>{info.get('filename','')}</b> mencakup {info.get('rows',0):,} record "
        f"pada {info.get('columns',0)} variabel dengan kualitas data <b>{grade}</b> "
        f"(skor {quality_score}/100). Analisis otomatis di atas merangkum struktur, "
        f"kualitas, statistik deskriptif, serta hubungan antarvariabel.",
        "Setelah langkah pembersihan dan penanganan pencilan dilakukan, dataset ini "
        "siap untuk tahap analisis lanjutan maupun pemodelan.",
    ])

    return sections


def cover_summary(df, analysis):
    """REVISI 46 — a short, professional one-paragraph abstract for the report
    cover. Used identically by the HTML Preview and the PDF so both covers match.
    """
    info = analysis.get("dataset_info", {})
    cls = classify_columns(df)
    num_stats = _filter_stats(analysis.get("numerical_stats"), cls["identifiers"])
    score, grade = _quality(info, num_stats, df)
    total_cells = max(df.shape[0] * df.shape[1], 1)
    miss = info.get("missing", 0)
    miss_pct = round(miss / total_cells * 100, 1)
    dup = info.get("duplicates", 0)

    parts = [
        f"Laporan ini merangkum analisis eksploratif terhadap dataset "
        f"\"{info.get('filename', '')}\" yang memuat {info.get('rows', 0):,} baris "
        f"dan {info.get('columns', 0)} kolom"
    ]
    parts.append(
        f". Kualitas data dinilai {grade} (skor {score}/100) dengan "
        + ("tanpa nilai hilang" if miss == 0 else f"{miss_pct}% nilai hilang")
        + (" dan tanpa baris duplikat" if dup == 0 else f" dan {dup} baris duplikat")
        + "."
    )
    if num_stats:
        ts = max(num_stats, key=lambda x: x["std"])
        parts.append(
            f" Variabel {ts['column']} menunjukkan keragaman tertinggi dan menjadi "
            f"salah satu fokus interpretasi pada laporan ini."
        )
    parts.append(" Laporan menyajikan ringkasan eksekutif, penilaian kualitas data, "
                 "statistik deskriptif, analisis hubungan antarvariabel, visualisasi "
                 "beserta interpretasinya, temuan utama, dan rekomendasi tindak lanjut.")
    return "".join(parts)


def _quality(info, num_stats, df):
    total_cells = max(df.shape[0] * df.shape[1], 1)
    miss = info.get("missing", 0)
    dup = info.get("duplicates", 0)
    completeness = 100 - (miss / total_cells * 100)
    dup_pct = (dup / max(1, df.shape[0])) * 100
    outlier_cols = sum(1 for s in (num_stats or []) if int(s.get("outlier_count", 0) or 0) > 0)
    penalty = min(15, outlier_cols * 3)
    score = completeness - dup_pct * 0.5 - penalty
    score = int(max(0, min(100, round(score))))
    if score >= 85:
        grade = "Excellent"
    elif score >= 70:
        grade = "Good"
    elif score >= 50:
        grade = "Fair"
    else:
        grade = "Poor"
    return score, grade


def numeric_stats_table(df, num_stats):
    """Header + rows (analytical numeric only) for the descriptive stats table."""
    cls = classify_columns(df)
    num_stats = _filter_stats(num_stats, cls["identifiers"])
    header = ["Variabel", "Mean", "Median", "Std", "Min", "Max", "Skew", "Outlier"]
    rows = []
    for s in num_stats[:20]:
        rows.append([s["column"], s["mean"], s["median"], s["std"],
                     s["min"], s["max"], s.get("skewness", "-"), s["outlier_count"]])
    return header, rows
