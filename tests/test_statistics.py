"""
test_statistics.py
Unit tests for numerical and categorical descriptive statistics.

Runnable with either:
    python -m unittest tests/test_statistics.py
    pytest tests/test_statistics.py
"""

import os
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.services.descriptive_stats import numerical_statistics
from backend.services.categorical_analysis import categorical_statistics


class TestNumericalStatistics(unittest.TestCase):
    def setUp(self):
        self.df = pd.DataFrame({
            "value": [1, 2, 3, 4, 5, 100],     # 100 is an outlier
            "even": [2, 4, 6, 8, 10, 12],
            "label": ["x", "y", "x", "z", "y", "x"],  # ignored by numeric stats
        })

    def test_returns_one_row_per_numeric_column(self):
        stats = numerical_statistics(self.df)
        cols = {s["column"] for s in stats}
        self.assertEqual(cols, {"value", "even"})

    def test_mean_and_minmax_are_correct(self):
        stats = {s["column"]: s for s in numerical_statistics(self.df)}
        self.assertAlmostEqual(stats["even"]["mean"], 7.0)
        self.assertEqual(stats["even"]["min"], 2.0)
        self.assertEqual(stats["even"]["max"], 12.0)

    def test_outlier_is_detected(self):
        stats = {s["column"]: s for s in numerical_statistics(self.df)}
        self.assertGreaterEqual(stats["value"]["outlier_count"], 1)

    def test_keys_present(self):
        s = numerical_statistics(self.df)[0]
        for key in ("mean", "median", "std", "variance", "skewness",
                    "kurtosis", "missing_count", "outlier_count", "is_normal"):
            self.assertIn(key, s)


class TestCategoricalStatistics(unittest.TestCase):
    def setUp(self):
        self.df = pd.DataFrame({
            "color": ["red", "red", "blue", "green", "red", None],
            "num": [1, 2, 3, 4, 5, 6],   # ignored by categorical stats
        })

    def test_returns_only_categorical_columns(self):
        stats = categorical_statistics(self.df)
        cols = {s["column"] for s in stats}
        self.assertEqual(cols, {"color"})

    def test_mode_and_unique_counts(self):
        s = categorical_statistics(self.df)[0]
        self.assertEqual(s["mode"], "red")
        self.assertEqual(s["mode_freq"], 3)
        self.assertEqual(s["unique"], 3)        # red, blue, green
        self.assertEqual(s["missing"], 1)


if __name__ == "__main__":
    unittest.main()
