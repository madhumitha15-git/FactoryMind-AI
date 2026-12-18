"""Download and verify the AI4I 2020 Predictive Maintenance Dataset locally."""

from io import BytesIO
from pathlib import Path
import sys
import zipfile

import pandas as pd
import requests

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
TARGET_CSV = RAW_DIR / "ai4i2020.csv"

UCI_DIRECT_CSV_URL = (
    "https://archive.ics.uci.edu/ml/machine-learning-databases/00601/ai4i2020.csv"
)
UCI_ZIP_URL = (
    "https://archive.ics.uci.edu/static/public/601/ai4i+2020+predictive+maintenance+dataset.zip"
)

EXPECTED_COLUMNS = [
    "UDI",
    "Product ID",
    "Type",
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]",
    "Machine failure",
    "TWF",
    "HDF",
    "PWF",
    "OSF",
    "RNF",
]


def download_ai4i_dataset(destination: Path = TARGET_CSV, force: bool = False) -> Path:
    """Download AI4I 2020 dataset from UCI ML Repository and validate its schema."""
    destination.parent.mkdir(parents=True, exist_ok=True)

    if destination.exists() and not force:
        print(f"Dataset already exists at: {destination}")
        verify_dataset(destination)
        return destination

    print("Downloading AI4I 2020 Predictive Maintenance Dataset from UCI Repository...")
    try:
        resp = requests.get(UCI_DIRECT_CSV_URL, timeout=30)
        resp.raise_for_status()
        destination.write_bytes(resp.content)
        print(f"Saved CSV from direct UCI endpoint -> {destination}")
    except requests.RequestException as exc:
        print(f"Direct CSV fetch failed ({exc}). Trying official UCI ZIP archive...")
        resp = requests.get(UCI_ZIP_URL, timeout=30)
        resp.raise_for_status()
        with zipfile.ZipFile(BytesIO(resp.content)) as zf:
            csv_members = [name for name in zf.namelist() if name.lower().endswith(".csv")]
            if not csv_members:
                raise RuntimeError("No CSV file found inside UCI dataset archive.") from exc
            destination.write_bytes(zf.read(csv_members[0]))
        print(f"Extracted {csv_members[0]} -> {destination}")

    verify_dataset(destination)
    return destination


def verify_dataset(csv_path: Path) -> None:
    """Validate row count, column names, and basic summary of the downloaded CSV."""
    df = pd.read_csv(csv_path)
    missing_cols = [col for col in EXPECTED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Dataset missing expected columns: {missing_cols}")

    failure_rate = df["Machine failure"].mean() * 100
    print(f"Verified dataset: {len(df):,} rows x {len(df.columns)} columns")
    print(f"Columns: {list(df.columns)}")
    print(f"Machine failure positives: {int(df['Machine failure'].sum())} ({failure_rate:.2f}%)")


if __name__ == "__main__":
    force_flag = "--force" in sys.argv
    download_ai4i_dataset(force=force_flag)
