"""
test_visualization.py
Unit tests for visualization/chart-data generation and report output files.

Covers:
    * chart-data builders return the expected structure from real data
    * the HTML dashboard export actually writes an output file with content

Runnable with either:
    python -m unittest tests/test_visualization.py
    pytest tests/test_visualization.py
"""

import os
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.services import visualization as viz
from backend.services import analysis_service as az
from backend.services import export_report as er


def _sample_df(n=80):
    rng = np.random.RandomState(0)
    return pd.DataFrame({
        "a": rng.normal(50, 10, n),
        "b": rng.normal(0, 1, n),
        "c": rng.uniform(0, 100, n),
        "cat": ["g1", "g2", "g3", "g4"] * (n // 4),
    })


class TestVisualizationGeneration(unittest.TestCase):
    def setUp(self):
        self.df = _sample_df()

    def test_numeric_column_values(self):
        vals = viz.numeric_column_values(self.df, "a")
        self.assertEqual(len(vals), len(self.df))

    def test_scatter_values_same_length(self):
        xs, ys = viz.scatter_values(self.df, "a", "b")
        self.assertEqual(len(xs), len(ys))
        self.assertGreater(len(xs), 0)

    def test_correlation_matrix_is_square(self):
        labels, matrix = viz.correlation_matrix(self.df)
        self.assertEqual(len(labels), 3)            # a, b, c
        self.assertEqual(len(matrix), len(labels))
        self.assertEqual(len(matrix[0]), len(labels))

    def test_categorical_distribution(self):
        labels, values = viz.categorical_distribution(self.df, "cat")
        self.assertEqual(set(labels), {"g1", "g2", "g3", "g4"})
        self.assertEqual(sum(values), len(self.df))

    def test_pca_structure(self):
        out = viz.pca_data(self.df)
        for key in ("x", "y", "clusters", "explained"):
            self.assertIn(key, out)
        self.assertEqual(len(out["x"]), len(out["y"]))


class TestReportOutputFile(unittest.TestCase):
    def test_html_dashboard_file_exists(self):
        df = _sample_df()
        analysis = az.full_analysis(df, "sample.csv")
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "dashboard_report.html")
            returned = er.generate_html_dashboard(df, analysis, out)

            # output file existence + non-trivial content
            self.assertTrue(os.path.exists(out))
            self.assertEqual(returned, out)
            self.assertGreater(os.path.getsize(out), 500)

            content = open(out, encoding="utf-8").read()
            self.assertIn("Dataset Information", content)
            self.assertIn("Statistics", content)
            self.assertIn("Visualizations", content)
            self.assertIn("Insights", content)


if __name__ == "__main__":
    unittest.main()
