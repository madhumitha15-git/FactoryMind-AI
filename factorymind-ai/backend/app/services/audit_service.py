from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import redact_sensitive
from app.models.audit import AuditLog


def record_audit_log(
    db: Session,
    action: str,
    resource_type: str,
    resource_id: str | int | None = None,
    user_id: int | None = None,
    factory_id: int | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Persist an immutable audit log entry with sensitive fields redacted."""
    entry = AuditLog(
        user_id=user_id,
        factory_id=factory_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        details=redact_sensitive(details) if details else None,
        ip_address=ip_address,
    )
    db.add(entry)
    db.flush()
    return entry
