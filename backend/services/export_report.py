"""
export_report.py
Export and reporting layer.

* generate_html_dashboard() -> a self-contained `dashboard_report.html` with
  Dataset Information, Statistics, Visualizations (embedded charts) and
  Insights. (Feature: "Download HTML Dashboard".)
* export_csv / export_excel / export_json -> dataset export helpers used by the
  download endpoints.
* generate_pdf is re-exported from report_service so all "export & reporting"
  entry points are reachable from one module.
"""

import io
import os
import html
import base64
import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

# Re-export the PDF generator so reporting lives behind this single module.
from backend.services.report_service import generate_pdf  # noqa: F401


# ---------------------------------------------------------------------------
# Dataset export helpers
# ---------------------------------------------------------------------------
def export_csv(df, out_path):
    df.to_csv(out_path, index=False)
    return out_path


def export_excel(df, out_path, numerical_stats=None, categorical_stats=None):
    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Data")
        if numerical_stats:
            pd.DataFrame(numerical_stats).to_excel(
                writer, index=False, sheet_name="Numerical Stats")
        if categorical_stats:
            pd.DataFrame(categorical_stats).to_excel(
                writer, index=False, sheet_name="Categorical Stats")
    return out_path


def export_json(df, out_path):
    df.to_json(out_path, orient="records", indent=2)
    return out_path


# ---------------------------------------------------------------------------
# HTML dashboard report
# ---------------------------------------------------------------------------
def _fig_to_base64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("ascii")


def _build_chart_images(df):
    """Return [(caption, base64_png), ...] built from the REAL dataframe."""
    images = []
    num = df.select_dtypes(include=["number"])

    if num.shape[1] >= 1:
        col = num.columns[0]
        fig, ax = plt.subplots(figsize=(7, 3.2))
        ax.hist(num[col].dropna(), bins=30, color="#3b82f6", edgecolor="white")
        ax.set_title(f"Distribution of {col}", fontsize=11)
        ax.set_xlabel(col); ax.set_ylabel("Frequency")
        ax.grid(alpha=0.2)
        images.append((f"Distribution of {col}", _fig_to_base64(fig)))

    if num.shape[1] >= 2:
        corr = num.corr()
        fig, ax = plt.subplots(figsize=(7, 5.5))
        im = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
        ax.set_xticks(range(len(corr.columns)))
        ax.set_yticks(range(len(corr.columns)))
        ax.set_xticklabels(corr.columns, rotation=90, fontsize=6)
        ax.set_yticklabels(corr.columns, fontsize=6)
        ax.set_title("Correlation Heatmap", fontsize=11)
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        images.append(("Correlation Heatmap", _fig_to_base64(fig)))

    cat = df.select_dtypes(exclude=["number", "datetime"])
    col = None
    n_rows = max(1, len(df))
    for c in cat.columns:
        nun = df[c].nunique(dropna=True)
        if 2 <= nun <= 30 and (nun / n_rows) < 0.5:
            col = c
            break
    if col is None and cat.shape[1] >= 1:
        col = min(cat.columns, key=lambda c: df[c].nunique(dropna=True))
    if col is not None:
        vc = df[col].astype(str).value_counts().head(10)
        fig, ax = plt.subplots(figsize=(7, 3.2))
        ax.bar(vc.index, vc.values, color="#8b5cf6")
        ax.set_title(f"Top categories — {col}", fontsize=11)
        ax.tick_params(axis="x", rotation=45, labelsize=7)
        ax.grid(alpha=0.2, axis="y")
        images.append((f"Top categories — {col}", _fig_to_base64(fig)))

    return images


def _info_rows_html(info):
    rows = [
        ("Dataset", info.get("filename", "-")),
        ("Format", info.get("filetype", "-")),
        ("Rows", f"{info.get('rows', 0):,}"),
        ("Columns", info.get("columns", 0)),
        ("Numeric Columns", info.get("numeric_cols", 0)),
        ("Categorical Columns", info.get("categorical_cols", 0)),
        ("Missing Values", f"{info.get('missing', 0):,}"),
        ("Duplicate Rows", info.get("duplicates", 0)),
        ("Datetime Column", "Yes" if info.get("has_datetime") else "No"),
    ]
    return "".join(
        f"<tr><th>{html.escape(str(k))}</th><td>{html.escape(str(v))}</td></tr>"
        for k, v in rows)


def _num_table_html(num_stats):
    if not num_stats:
        return "<p class='muted'>No numeric columns available.</p>"
    head = ["Column", "Mean", "Median", "Std", "Min", "Max", "Outliers", "Missing"]
    th = "".join(f"<th>{h}</th>" for h in head)
    body = ""
    for s in num_stats:
        body += ("<tr>"
                 f"<td>{html.escape(str(s['column']))}</td>"
                 f"<td>{s['mean']}</td><td>{s['median']}</td><td>{s['std']}</td>"
                 f"<td>{s['min']}</td><td>{s['max']}</td>"
                 f"<td>{s['outlier_count']}</td><td>{s['missing_count']}</td>"
                 "</tr>")
    return f"<table class='grid'><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"


def _cat_table_html(cat_stats):
    if not cat_stats:
        return "<p class='muted'>No categorical columns available.</p>"
    head = ["Column", "Unique", "Mode", "Mode Freq", "Mode %", "Missing"]
    th = "".join(f"<th>{h}</th>" for h in head)
    body = ""
    for s in cat_stats:
        body += ("<tr>"
                 f"<td>{html.escape(str(s['column']))}</td>"
                 f"<td>{s['unique']}</td><td>{html.escape(str(s['mode']))}</td>"
                 f"<td>{s['mode_freq']}</td><td>{html.escape(str(s['mode_pct']))}</td>"
                 f"<td>{s['missing']}</td>"
                 "</tr>")
    return f"<table class='grid'><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"


def generate_html_dashboard(df, analysis, output_path, author="Auto EDA Insight"):
    """Create a standalone HTML dashboard report. Returns the path."""
    info = analysis.get("dataset_info", {}) or {}
    num_stats = analysis.get("numerical_stats", []) or []
    cat_stats = analysis.get("categorical_stats", []) or []
    insights = analysis.get("insights", []) or []

    charts_html = ""
    try:
        from backend.services import report_content as rc
        smart = rc.build_charts(df)
    except Exception:
        smart = []
    if smart:
        for caption, fig, interp in smart:
            b64 = _fig_to_base64(fig)
            charts_html += (
                f"<figure><img src='data:image/png;base64,{b64}' alt='{html.escape(caption)}'/>"
                f"<figcaption><b>{html.escape(caption)}</b></figcaption>"
                f"<p class='interp'>{interp}</p></figure>")
    else:
        for caption, b64 in _build_chart_images(df):
            charts_html += (
                f"<figure><img src='data:image/png;base64,{b64}' alt='{html.escape(caption)}'/>"
                f"<figcaption>{html.escape(caption)}</figcaption></figure>")
    if not charts_html:
        charts_html = "<p class='muted'>No charts could be generated for this dataset.</p>"

    insights_html = "".join(f"<li>{html.escape(str(i))}</li>" for i in insights) \
        or "<li class='muted'>No insights available.</li>"

    generated = datetime.datetime.now().strftime("%d %b %Y, %H:%M")

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>EDA Dashboard Report — {html.escape(str(info.get('filename', '')))}</title>
<style>
  :root {{ --primary:#3b82f6; --dark:#1e293b; --muted:#64748b; --light:#f1f5f9; }}
  * {{ box-sizing:border-box; }}
  body {{ font-family:'Segoe UI',Arial,sans-serif; margin:0; background:#f8fafc;
         color:#334155; line-height:1.55; }}
  header {{ background:linear-gradient(135deg,#3b82f6,#6366f1); color:#fff;
           padding:32px 28px; }}
  header h1 {{ margin:0 0 6px; font-size:26px; }}
  header p {{ margin:0; opacity:.9; font-size:14px; }}
  main {{ max-width:980px; margin:24px auto; padding:0 18px; }}
  section {{ background:#fff; border:1px solid #e2e8f0; border-radius:12px;
            padding:22px 24px; margin-bottom:22px; }}
  h2 {{ color:var(--primary); font-size:18px; margin:0 0 14px;
       border-bottom:2px solid var(--light); padding-bottom:8px; }}
  table {{ border-collapse:collapse; width:100%; font-size:13px; }}
  table.info th {{ text-align:left; background:var(--light); color:var(--dark);
                  width:230px; }}
  table.info th, table.info td {{ border:1px solid #e2e8f0; padding:8px 10px; }}
  table.grid th {{ background:var(--primary); color:#fff; padding:7px 8px;
                  font-size:12px; }}
  table.grid td {{ border:1px solid #e2e8f0; padding:6px 8px; font-size:12px; }}
  table.grid tbody tr:nth-child(even) {{ background:var(--light); }}
  .scroll {{ overflow-x:auto; }}
  figure {{ margin:0 0 22px; text-align:center; }}
  figure img {{ max-width:100%; border:1px solid #e2e8f0; border-radius:8px; }}
  figcaption {{ font-size:13px; color:var(--dark); margin-top:8px; font-weight:600; }}
  figure .interp {{ font-size:12.5px; color:#475569; margin:6px auto 0; max-width:760px;
                   text-align:justify; background:#f8fafc; border:1px solid #e2e8f0;
                   border-radius:8px; padding:10px 14px; }}
  figure .interp b {{ color:var(--primary); }}
  ul.insights {{ margin:0; padding-left:20px; }}
  ul.insights li {{ margin-bottom:7px; font-size:14px; }}
  .muted {{ color:var(--muted); }}
  footer {{ text-align:center; font-size:12px; color:var(--muted);
           padding:18px; }}
</style>
</head>
<body>
<header>
  <h1>Auto EDA Insight — Dashboard Report</h1>
  <p>{html.escape(str(info.get('filename', '')))} &middot; generated {generated}</p>
</header>
<main>
  <section>
    <h2>1. Dataset Information</h2>
    <table class="info"><tbody>{_info_rows_html(info)}</tbody></table>
  </section>

  <section>
    <h2>2. Statistics</h2>
    <h3 style="font-size:14px;color:#475569;">Numerical Summary</h3>
    <div class="scroll">{_num_table_html(num_stats)}</div>
    <h3 style="font-size:14px;color:#475569;margin-top:18px;">Categorical Summary</h3>
    <div class="scroll">{_cat_table_html(cat_stats)}</div>
  </section>

  <section>
    <h2>3. Visualizations</h2>
    {charts_html}
  </section>

  <section>
    <h2>4. Insights</h2>
    <ul class="insights">{insights_html}</ul>
  </section>
</main>
<footer>Generated automatically by {html.escape(str(author))} &middot; Auto EDA Insight Dashboard</footer>
</body>
</html>"""

    with open(output_path, "w", encoding="utf-8") as fh:
        fh.write(doc)
    return output_path
