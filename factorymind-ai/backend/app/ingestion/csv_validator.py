from io import BytesIO
from typing import Any

import pandas as pd

from app.core.exceptions import AppError
from app.ingestion.interfaces import TelemetryIngestor, ValidatedReadingRow, ValidationReport

CANONICAL_COLUMN_MAP = {
    "udi": "udi",
    "uid": "udi",
    "product id": "product_id",
    "product_id": "product_id",
    "type": "product_type",
    "product_type": "product_type",
    "air temperature [k]": "air_temperature_k",
    "air temperature": "air_temperature_k",
    "air_temperature_k": "air_temperature_k",
    "process temperature [k]": "process_temperature_k",
    "process temperature": "process_temperature_k",
    "process_temperature_k": "process_temperature_k",
    "rotational speed [rpm]": "rotational_speed_rpm",
    "rotational speed": "rotational_speed_rpm",
    "rotational_speed_rpm": "rotational_speed_rpm",
    "torque [nm]": "torque_nm",
    "torque": "torque_nm",
    "torque_nm": "torque_nm",
    "tool wear [min]": "tool_wear_min",
    "tool wear": "tool_wear_min",
    "tool_wear_min": "tool_wear_min",
    "machine failure": "machine_failure",
    "machine_failure": "machine_failure",
    "twf": "twf",
    "hdf": "hdf",
    "pwf": "pwf",
    "osf": "osf",
    "rnf": "rnf",
}

REQUIRED_SENSOR_COLUMNS = {
    "product_type",
    "air_temperature_k",
    "process_temperature_k",
    "rotational_speed_rpm",
    "torque_nm",
    "tool_wear_min",
}


def _to_optional_bool(val: Any) -> bool | None:
    if pd.isna(val):
        return None
    if isinstance(val, bool):
        return val
    if isinstance(val, int | float):
        return bool(int(val))
    text = str(val).strip().lower()
    if text in {"1", "true", "yes"}:
        return True
    if text in {"0", "false", "no"}:
        return False
    return None


class AI4ICSVIngestor(TelemetryIngestor):
    """Validates and cleans AI4I 2020 predictive maintenance CSV uploads."""

    source_type = "csv"

    def parse_and_validate(self, raw_payload: bytes) -> ValidationReport:
        try:
            df = pd.read_csv(BytesIO(raw_payload))
        except Exception as exc:
            raise AppError(f"Unable to parse CSV file: {exc}", 400, "invalid_csv") from exc

        if df.empty:
            raise AppError("CSV file contains no data rows.", 400, "empty_csv")

        # Normalize column headers
        rename_map: dict[str, str] = {}
        for col in df.columns:
            norm = str(col).strip().lower()
            if norm in CANONICAL_COLUMN_MAP:
                rename_map[col] = CANONICAL_COLUMN_MAP[norm]
        df = df.rename(columns=rename_map)

        missing_cols = sorted(REQUIRED_SENSOR_COLUMNS - set(df.columns))
        if missing_cols:
            raise AppError(
                f"CSV missing required columns: {', '.join(missing_cols)}",
                400,
                "invalid_csv_schema",
            )

        report = ValidationReport(total_rows=len(df))
        seen_keys: set[tuple[Any, ...]] = set()

        for idx, row in df.iterrows():
            row_num = int(idx) + 2  # 1-indexed + header row

            # Missing value check for mandatory sensor features
            missing_fields = [col for col in REQUIRED_SENSOR_COLUMNS if pd.isna(row.get(col))]
            if missing_fields:
                report.invalid_rows += 1
                if len(report.errors) < 50:
                    report.errors.append(
                        {"row": row_num, "error": f"Missing required values: {missing_fields}"}
                    )
                continue

            product_type = str(row["product_type"]).strip().upper()
            if product_type not in {"L", "M", "H"}:
                report.invalid_rows += 1
                if len(report.errors) < 50:
                    report.errors.append(
                        {"row": row_num, "error": f"Invalid Type '{product_type}'. Expected L, M, or H."}
                    )
                continue

            try:
                air_temp = float(row["air_temperature_k"])
                proc_temp = float(row["process_temperature_k"])
                rpm = float(row["rotational_speed_rpm"])
                torque = float(row["torque_nm"])
                tool_wear = float(row["tool_wear_min"])
                udi = int(row["udi"]) if "udi" in df.columns and not pd.isna(row.get("udi")) else None
            except (TypeError, ValueError):
                report.invalid_rows += 1
                if len(report.errors) < 50:
                    report.errors.append({"row": row_num, "error": "Non-numeric sensor field value."})
                continue

            # Physical sanity bounds
            if not (200.0 <= air_temp <= 400.0 and 200.0 <= proc_temp <= 450.0):
                report.invalid_rows += 1
                if len(report.errors) < 50:
                    report.errors.append({"row": row_num, "error": "Temperature out of physical bounds (200-450 K)."})
                continue
            if rpm < 0 or torque < 0 or tool_wear < 0:
                report.invalid_rows += 1
                if len(report.errors) < 50:
                    report.errors.append({"row": row_num, "error": "Negative speed, torque, or tool wear."})
                continue

            product_id = (
                str(row["product_id"]).strip()
                if "product_id" in df.columns and not pd.isna(row.get("product_id"))
                else None
            )

            dedup_key = (
                udi,
                product_id,
                product_type,
                round(air_temp, 4),
                round(proc_temp, 4),
                round(rpm, 4),
                round(torque, 4),
                round(tool_wear, 4),
            )
            if dedup_key in seen_keys:
                report.duplicate_rows += 1
                continue
            seen_keys.add(dedup_key)

            report.valid_rows.append(
                ValidatedReadingRow(
                    udi=udi,
                    product_id=product_id,
                    product_type=product_type,
                    air_temperature_k=air_temp,
                    process_temperature_k=proc_temp,
                    rotational_speed_rpm=rpm,
                    torque_nm=torque,
                    tool_wear_min=tool_wear,
                    machine_failure=_to_optional_bool(row.get("machine_failure"))
                    if "machine_failure" in df.columns
                    else None,
                    twf=_to_optional_bool(row.get("twf")) if "twf" in df.columns else None,
                    hdf=_to_optional_bool(row.get("hdf")) if "hdf" in df.columns else None,
                    pwf=_to_optional_bool(row.get("pwf")) if "pwf" in df.columns else None,
                    osf=_to_optional_bool(row.get("osf")) if "osf" in df.columns else None,
                    rnf=_to_optional_bool(row.get("rnf")) if "rnf" in df.columns else None,
                    is_simulated=False,
                    source="csv",
                    extra_metadata={"csv_row": row_num, "timestamp_note": "Original AI4I row without event timestamp"},
                )
            )

        return report
