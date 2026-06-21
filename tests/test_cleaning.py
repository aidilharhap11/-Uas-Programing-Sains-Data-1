"""
test_cleaning.py
Unit tests for the data-cleaning operations.

Runnable with either:
    python -m unittest tests/test_cleaning.py
    pytest tests/test_cleaning.py
"""

import os
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.services import cleaning_service as cs


class TestCleaning(unittest.TestCase):
    def test_remove_duplicates(self):
        df = pd.DataFrame({"a": [1, 1, 2], "b": ["x", "x", "y"]})
        out, msg = cs.remove_duplicates(df)
        self.assertEqual(len(out), 2)
        self.assertIn("duplicate", msg.lower())

    def test_fill_missing_mean(self):
        df = pd.DataFrame({"a": [1.0, np.nan, 3.0]})
        out, _ = cs.fill_missing_mean(df)
        self.assertEqual(int(out["a"].isnull().sum()), 0)
        self.assertAlmostEqual(out["a"].iloc[1], 2.0)

    def test_remove_outliers(self):
        df = pd.DataFrame({"v": [1, 2, 3, 4, 5, 1000]})
        out, _ = cs.remove_outliers(df)
        self.assertLess(len(out), 6)

    def test_convert_dtype_to_string(self):
        df = pd.DataFrame({"n": [1, 2, 3]})
        out, msg = cs.convert_dtype(df, "n", "string")
        self.assertTrue(all(isinstance(v, str) for v in out["n"].tolist()))
        self.assertIn("string", msg.lower())


if __name__ == "__main__":
    unittest.main()
