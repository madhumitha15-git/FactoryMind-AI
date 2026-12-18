from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import JSONB

# Native JSONB on PostgreSQL, standard JSON on other dialects (e.g., unit test SQLite)
JSONBVariant = JSON().with_variant(JSONB, "postgresql")
