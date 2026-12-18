"""Download and verify the AI4I 2020 Predictive Maintenance Dataset into ml/datasets and data/raw."""

from io import BytesIO
from pathlib import Path
import shutil
import sys
import zipfile

import pandas as pd
import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ML_DATASET_CSV = PROJECT_ROOT / "ml" / "datasets" / "ai4i2020.csv"
RAW_DATA_CSV = PROJECT_ROOT / "data" / "raw" / "ai4i2020.csv"

UCI_DIRECT_CSV_URL = (
    "https://archive.ics.uci.edu/ml/machine-learning-databases/00601/ai4i2020.csv"
)
UCI_ZIP_URL = (
    "https://archive.ics.uci.edu/static/public/601/ai4i+2020+predictive+maintenance+dataset.zip"
)


def download_ai4i_dataset(force: bool = False) -> Path:
    ML_DATASET_CSV.parent.mkdir(parents=True, exist_ok=True)
    RAW_DATA_CSV.parent.mkdir(parents=True, exist_ok=True)

    if ML_DATASET_CSV.exists() and not force:
        print(f"Dataset already present at {ML_DATASET_CSV}")
        shutil.copy2(ML_DATASET_CSV, RAW_DATA_CSV)
        return ML_DATASET_CSV

    print("Downloading AI4I 2020 Predictive Maintenance Dataset from UCI Repository...")
    try:
        resp = requests.get(UCI_DIRECT_CSV_URL, timeout=30)
        resp.raise_for_status()
        ML_DATASET_CSV.write_bytes(resp.content)
    except requests.RequestException as exc:
        print(f"Direct fetch failed ({exc}), trying official UCI ZIP archive...")
        resp = requests.get(UCI_ZIP_URL, timeout=30)
        resp.raise_for_status()
        with zipfile.ZipFile(BytesIO(resp.content)) as zf:
            csv_members = [n for n in zf.namelist() if n.lower().endswith(".csv")]
            if not csv_members:
                raise RuntimeError("No CSV found in UCI ZIP archive.") from exc
            ML_DATASET_CSV.write_bytes(zf.read(csv_members[0]))

    shutil.copy2(ML_DATASET_CSV, RAW_DATA_CSV)
    df = pd.read_csv(ML_DATASET_CSV)
    print(f"Verified AI4I dataset: {len(df):,} rows x {len(df.columns)} columns")
    print(f"Failure positives: {int(df['Machine failure'].sum())} ({df['Machine failure'].mean()*100:.2f}%)")
    return ML_DATASET_CSV


if __name__ == "__main__":
    download_ai4i_dataset(force="--force" in sys.argv)
