import hashlib
import os

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
UA = {"User-Agent": "uc-research-script/0.1"}


def h(value) -> str:
    """Short one-way hash so source ids are not stored in the clear."""
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()[:16]


def merge_save(df_new: pd.DataFrame, path: str, key: str) -> pd.DataFrame:
    """Merge with any existing CSV (safe re-runs), dedupe on key, newest first."""
    if os.path.exists(path):
        df_new = pd.concat([pd.read_csv(path), df_new], ignore_index=True)
    df = df_new.drop_duplicates(subset=key, keep="last")
    if "date" in df.columns:
        df = df.sort_values("date", ascending=False)
    df.to_csv(path, index=False, encoding="utf-8")
    return df
