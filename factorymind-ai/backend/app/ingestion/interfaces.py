from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ValidatedReadingRow:
    udi: int | None
    product_id: str | None
    product_type: str
    air_temperature_k: float
    process_temperature_k: float
    rotational_speed_rpm: float
    torque_nm: float
    tool_wear_min: float
    machine_failure: bool | None = None
    twf: bool | None = None
    hdf: bool | None = None
    pwf: bool | None = None
    osf: bool | None = None
    rnf: bool | None = None
    is_simulated: bool = False
    source: str = "csv"
    extra_metadata: dict[str, Any] | None = None


@dataclass
class ValidationReport:
    total_rows: int = 0
    valid_rows: list[ValidatedReadingRow] = field(default_factory=list)
    duplicate_rows: int = 0
    invalid_rows: int = 0
    errors: list[dict[str, Any]] = field(default_factory=list)


class TelemetryIngestor(ABC):
    """Modular base interface for CSV, REST API, Simulated IoT, and future MQTT ingestion."""

    source_type: str

    @abstractmethod
    def parse_and_validate(self, raw_payload: Any) -> ValidationReport:
        """Validate schema, types, missing values, and duplicates."""
        raise NotImplementedError
