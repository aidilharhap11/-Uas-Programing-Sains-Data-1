# Auto EDA Insight Dashboard

A Flask-based web application for **Automated Exploratory Data Analysis (EDA)**.
Upload a dataset (CSV / Excel / JSON / TXT) and the app produces descriptive
statistics, interactive visualizations, automatic insights (including
time-series trend / seasonality / fluctuation / anomaly), data cleaning tools,
and exportable reports (PDF, Excel, JSON, and a standalone HTML dashboard).

---

## Features

- **Authentication** — registration & login with hashed passwords (SQLite).
- **Dataset upload** — CSV, XLSX/XLS, JSON, TXT.
- **Descriptive statistics** — numerical (mean, median, mode, std, variance,
  skewness, kurtosis, IQR outliers, normality) and categorical (unique count,
  mode, frequency, missing).
- **Visualizations** — histogram, scatter, correlation heatmap, pairplot,
  categorical bars, QQ-plot, Pareto, box/violin by category, crosstab,
  PCA + KMeans clustering, parallel coordinates, bubble chart.
- **Automatic insights** — data-driven findings, including a dedicated
  Time-Series block: Trend, Seasonality, Fluctuation and Anomaly.
- **Data cleaning** — fill missing (mean/median/mode), drop missing, remove
  duplicates, remove outliers (IQR), dtype conversion.
- **Exports** — PDF report, Excel (with stats sheets), JSON, original/cleaned
  CSV, and a self-contained **HTML dashboard** (`dashboard_report.html`).

---

## Project Structure

```
project/
├── app.py                       # Flask app + routes (service/orchestration entry)
├── requirements.txt
├── backend/
│   ├── database/                # auth + SQLite models
│   ├── routes/                  # route blueprints (reserved)
│   ├── services/
│   │   ├── analysis_service.py      # ORCHESTRATOR — wires the modules below
│   │   ├── preprocessing.py         # loading, dataset info, preview, cleaning
│   │   ├── descriptive_stats.py     # numerical statistics
│   │   ├── categorical_analysis.py  # categorical statistics
│   │   ├── visualization.py         # chart-ready data builders
│   │   ├── time_series.py           # datetime detection + TS analysis
│   │   ├── insight_generator.py     # automatic insights (incl. time series)
│   │   ├── export_report.py         # HTML dashboard + export helpers + PDF
│   │   ├── report_service.py        # PDF report (reportlab + matplotlib)
│   │   ├── cleaning_service.py      # row-level cleaning operations
│   │   └── data_loader.py           # loader compatibility wrapper
│   └── utils/                   # constants, helpers, validators
├── frontend/
│   ├── templates/               # Jinja2 templates (dashboard SPA, auth, etc.)
│   └── static/                  # CSS / JS / assets
├── data/                        # raw / cleaned / processed datasets
├── outputs/                     # generated reports, charts, exports
├── docs/                        # documentation (this folder)
└── tests/                       # unit tests (unittest / pytest compatible)
```

### Architecture note
`analysis_service.py` is intentionally a **thin orchestrator**. All real logic
lives in single-responsibility modules (`descriptive_stats`, `categorical_analysis`,
`visualization`, `time_series`, `preprocessing`, `insight_generator`,
`export_report`). The orchestrator imports and re-exports them, so callers can
still use one stable entry point.

---

## Setup & Run

```bash
# 1. (optional) create a virtual environment
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# 2. install dependencies
pip install -r requirements.txt

# 3. run the app
python app.py
```

Then open <http://127.0.0.1:5000> in a browser, register an account, and upload
a dataset.

---

## Running the Tests

The tests use Python's built-in `unittest` and also run under `pytest`.

```bash
# from the project root
python -m unittest discover -s tests -v
# or, if pytest is installed
pytest tests/ -v
```

---

## Tech Stack

Flask · pandas · numpy · scipy · scikit-learn · matplotlib · reportlab ·
openpyxl · SQLite.
