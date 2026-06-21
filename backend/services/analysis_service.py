"""
analysis_service.py
Service / orchestration layer for the Auto EDA Insight dashboard.

This module no longer contains the analysis logic itself. That logic now lives
in focused modules:

    preprocessing.py        -> data loading, dataset info, preview, cleaning
    descriptive_stats.py    -> numerical statistics
    categorical_analysis.py -> categorical statistics
    visualization.py        -> chart-ready data builders
    time_series.py          -> datetime detection + time-series analysis
    insight_generator.py    -> automatic insights (incl. time series)

`analysis_service` wires those together via `full_analysis()` and re-exports
the public functions so existing callers (e.g. app.py using `az.<fn>`) keep
working unchanged.
"""

# --- Preprocessing / loading -------------------------------------------------
from backend.services.preprocessing import (
    load_dataframe,
    build_dataset_info,
    preview_records,
)

# --- Statistics --------------------------------------------------------------
from backend.services.descriptive_stats import numerical_statistics
from backend.services.categorical_analysis import categorical_statistics

# --- Time series -------------------------------------------------------------
from backend.services.time_series import (
    detect_datetime_columns,
    time_series_data,
    seasonal_data,
    time_series_insights,
)

# --- Insights ----------------------------------------------------------------
from backend.services.insight_generator import generate_insights, generate_insight_table

# --- Visualization chart data ------------------------------------------------
from backend.services.visualization import (
    MAX_CHART_POINTS,
    numeric_column_values,
    scatter_values,
    correlation_matrix,
    pairplot_data,
    categorical_distribution,
    qq_data,
    pareto_data,
    cat_num_groups,
    crosstab_data,
    pca_data,
    parallel_data,
    bubble_data,
    missing_overview,
    outlier_overview,
    all_numeric_values,
    all_categorical_distributions,
    distribution_summary,
)

__all__ = [
    "load_dataframe", "build_dataset_info", "preview_records",
    "numerical_statistics", "categorical_statistics",
    "detect_datetime_columns", "time_series_data", "seasonal_data",
    "time_series_insights", "generate_insights", "generate_insight_table",
    "numeric_column_values", "scatter_values", "correlation_matrix",
    "pairplot_data", "categorical_distribution", "qq_data", "pareto_data",
    "cat_num_groups", "crosstab_data", "pca_data", "parallel_data",
    "bubble_data", "MAX_CHART_POINTS", "full_analysis",
    "missing_overview", "outlier_overview", "all_numeric_values",
    "all_categorical_distributions", "distribution_summary",
]


def full_analysis(df, filename):
    """Compute everything the dashboard needs in one pass (orchestration)."""
    info = build_dataset_info(df, filename)
    num = numerical_statistics(df)
    cat = categorical_statistics(df)
    return {
        "dataset_info": info,
        "numerical_stats": num,
        "categorical_stats": cat,
        "preview_data": preview_records(df),
        "insights": generate_insights(df, num, cat, info),
        "insight_table": generate_insight_table(df, num, cat, info),
    }
