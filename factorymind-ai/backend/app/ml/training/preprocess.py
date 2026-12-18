import math
from typing import Any

import numpy as np
import pandas as pd

TYPE_ENCODING = {"L": 0, "M": 1, "H": 2}

RAW_SENSOR_COLUMNS = [
    "air_temperature_k",
    "process_temperature_k",
    "rotational_speed_rpm",
    "torque_nm",
    "tool_wear_min",
]

FEATURE_COLUMNS = [
    "product_type_code",
    "air_temperature_k",
    "process_temperature_k",
    "rotational_speed_rpm",
    "torque_nm",
    "tool_wear_min",
    "temp_diff_k",
    "power_w",
    "torque_tool_wear",
]

TARGET_COLUMN = "machine_failure"

AI4I_RENAME_MAP = {
    "Type": "product_type",
    "Air temperature [K]": "air_temperature_k",
    "Process temperature [K]": "process_temperature_k",
    "Rotational speed [rpm]": "rotational_speed_rpm",
    "Torque [Nm]": "torque_nm",
    "Tool wear [min]": "tool_wear_min",
    "Machine failure": "machine_failure",
}


def normalize_ai4i_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize AI4I raw column names to canonical snake_case without target leakage columns."""
    renamed = df.rename(columns={k: v for k, v in AI4I_RENAME_MAP.items() if k in df.columns}).copy()
    if "product_type" not in renamed.columns:
        renamed["product_type"] = "M"
    renamed["product_type"] = renamed["product_type"].astype(str).str.strip().str.upper()
    return renamed


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Compute leak-free ML feature matrix from canonical sensor inputs."""
    work = normalize_ai4i_dataframe(df)
    features = pd.DataFrame(index=work.index)
    features["product_type_code"] = (
        work["product_type"].map(TYPE_ENCODING).fillna(1).astype(int)
    )
    features["air_temperature_k"] = work["air_temperature_k"].astype(float)
    features["process_temperature_k"] = work["process_temperature_k"].astype(float)
    features["rotational_speed_rpm"] = work["rotational_speed_rpm"].astype(float)
    features["torque_nm"] = work["torque_nm"].astype(float)
    features["tool_wear_min"] = work["tool_wear_min"].astype(float)

    # Physical domain features (strictly derived from sensor inputs)
    features["temp_diff_k"] = (
        features["process_temperature_k"] - features["air_temperature_k"]
    )
    features["power_w"] = (
        features["torque_nm"] * (features["rotational_speed_rpm"] * (2.0 * math.pi / 60.0))
    )
    features["torque_tool_wear"] = features["torque_nm"] * features["tool_wear_min"]
    return features[FEATURE_COLUMNS]


def single_reading_to_dataframe(reading: dict[str, Any]) -> pd.DataFrame:
    """Convert a single sensor reading dictionary into the exact FEATURE_COLUMNS DataFrame."""
    row = {
        "product_type": str(reading.get("product_type") or "M").upper(),
        "air_temperature_k": float(reading["air_temperature_k"]),
        "process_temperature_k": float(reading["process_temperature_k"]),
        "rotational_speed_rpm": float(reading["rotational_speed_rpm"]),
        "torque_nm": float(reading["torque_nm"]),
        "tool_wear_min": float(reading["tool_wear_min"]),
    }
    return engineer_features(pd.DataFrame([row]))


def extract_anomaly_features(df: pd.DataFrame) -> np.ndarray:
    """Extract the 5 physical sensor features used by Isolation Forest."""
    work = normalize_ai4i_dataframe(df)
    return work[RAW_SENSOR_COLUMNS].astype(float).to_numpy()
