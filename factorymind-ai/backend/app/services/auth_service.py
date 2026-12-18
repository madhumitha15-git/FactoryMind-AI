from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.auth import TokenResponse, UserCreate, UserLogin, UserResponse
from app.services.audit_service import record_audit_log


def register_user(db: Session, payload: UserCreate, ip_address: str | None = None) -> TokenResponse:
    existing = db.execute(select(User).where(User.email == payload.email.lower())).scalar_one_or_none()
    if existing:
        raise AppError("An account with this email already exists.", status.HTTP_409_CONFLICT, "email_exists")

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.flush()

    record_audit_log(
        db,
        action="user.register",
        resource_type="user",
        resource_id=user.id,
        user_id=user.id,
        details={"email": user.email, "role": user.role},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id, role=user.role)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserResponse.model_validate(user),
    )


def authenticate_user(db: Session, payload: UserLogin, ip_address: str | None = None) -> TokenResponse:
    user = db.execute(select(User).where(User.email == payload.email.lower())).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise AppError("Invalid email or password.", status.HTTP_401_UNAUTHORIZED, "invalid_credentials")
    if not user.is_active:
        raise AppError("User account is inactive.", status.HTTP_403_FORBIDDEN, "inactive_user")

    record_audit_log(
        db,
        action="user.login",
        resource_type="user",
        resource_id=user.id,
        user_id=user.id,
        ip_address=ip_address,
    )
    db.commit()

    token = create_access_token(subject=user.id, role=user.role)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserResponse.model_validate(user),
    )
