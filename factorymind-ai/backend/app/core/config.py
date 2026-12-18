from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "FactoryMind AI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Security & JWT
    SECRET_KEY: str = "change-this-to-a-long-random-64-char-secret-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    ALGORITHM: str = "HS256"

    # PostgreSQL (Primary Relational Database)
    DATABASE_URL: str = (
        "postgresql+psycopg2://factorymind:factorymind_pass@localhost:5432/factorymind_db"
    )

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    RATE_LIMIT_PER_MINUTE: int = 120
    CACHE_TTL_SECONDS: int = 60

    # Qdrant Vector Store
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_API_KEY: str = ""
    QDRANT_COLLECTION: str = "factorymind_knowledge"

    # CORS
    BACKEND_CORS_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"
    )

    # Storage & Uploads
    DATA_DIR: Path = PROJECT_ROOT / "data"
    ML_MODELS_DIR: Path = PROJECT_ROOT / "ml" / "models"
    MAX_UPLOAD_SIZE_MB: int = 25

    # LLM & Embeddings
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"

    # Documented Machine Health & Risk Thresholds (configurable)
    RISK_MEDIUM_PROB_THRESHOLD: float = 0.25
    RISK_HIGH_PROB_THRESHOLD: float = 0.55
    RISK_CRITICAL_PROB_THRESHOLD: float = 0.80
    ANOMALY_HIGH_SEVERITY_SCORE: float = 0.70
    TOOL_WEAR_WARNING_MIN: float = 150.0
    TOOL_WEAR_CRITICAL_MIN: float = 200.0

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.BACKEND_CORS_ORIGINS.split(",") if origin.strip()]

    @field_validator("DATA_DIR", "ML_MODELS_DIR", mode="before")
    @classmethod
    def resolve_path(cls, value: str | Path) -> Path:
        path = Path(value)
        if not path.is_absolute():
            path = (BACKEND_DIR / path).resolve()
        return path


settings = Settings()
