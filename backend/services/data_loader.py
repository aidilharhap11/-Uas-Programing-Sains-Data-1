"""
data_loader.py
Thin compatibility wrapper around the dataset loader.

The canonical implementation lives in `preprocessing.load_dataframe`; it is
re-exported here (also under the legacy name `load_dataset`) so either import
path works.
"""

from backend.services.preprocessing import load_dataframe

# Legacy alias
load_dataset = load_dataframe

__all__ = ["load_dataframe", "load_dataset"]
