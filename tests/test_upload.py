"""
test_upload.py
Unit tests for dataset upload / loading.

Verifies that the loader reads both CSV and XLSX files into a DataFrame with
the expected shape and columns. Runnable with either:
    python -m unittest tests/test_upload.py
    pytest tests/test_upload.py
"""

import os
import sys
import tempfile
import unittest

import pandas as pd

# Make the project root importable when run from anywhere.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.services import analysis_service as az


def _sample_df():
    return pd.DataFrame({
        "id": [1, 2, 3, 4],
        "name": ["a", "b", "c", "d"],
        "score": [10.5, 20.0, 30.25, 40.0],
    })


class TestUploadCSV(unittest.TestCase):
    def test_upload_csv(self):
        df_in = _sample_df()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "sample.csv")
            df_in.to_csv(path, index=False)

            df_out = az.load_dataframe(path)

            self.assertEqual(df_out.shape, (4, 3))
            self.assertListEqual(list(df_out.columns), ["id", "name", "score"])
            self.assertEqual(df_out["id"].tolist(), [1, 2, 3, 4])


class TestUploadXLSX(unittest.TestCase):
    def test_upload_xlsx(self):
        df_in = _sample_df()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "sample.xlsx")
            df_in.to_excel(path, index=False, engine="openpyxl")

            df_out = az.load_dataframe(path)

            self.assertEqual(df_out.shape, (4, 3))
            self.assertIn("score", df_out.columns)
            self.assertAlmostEqual(df_out["score"].iloc[0], 10.5)

    def test_unsupported_type_raises(self):
        with self.assertRaises(ValueError):
            az.load_dataframe("/tmp/whatever.unknownext")


if __name__ == "__main__":
    unittest.main()
